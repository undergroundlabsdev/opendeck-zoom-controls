#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (C) 2026 alienbaby <undergroundlabsdev at protonmail dot com>
"""Zoom Controls helper: reads and presses Zoom Workplace's own buttons through AT-SPI.

Zoom for Linux has no API for its mute state or meeting controls, but its Qt UI
publishes every button to the Linux accessibility bus (AT-SPI) when started with
QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1. This helper watches those buttons and presses
them on request. plugin.js talks to it over stdin/stdout.

Protocol
  stdout: one JSON object per line whenever something changes:
          {"zoom": "meeting|nomeeting|noa11y|closed|nopyatspi", "<control id>": "<state>", ...}
          ("nopyatspi": the python3 AT-SPI bindings are not installed)
          Every control in CONTROLS has a state; "na" means not available right now.
  stdin:  "press <control id>"   press that control
          "window <show|max|full|min>"   raise / maximize / full-screen / minimize Zoom (KDE)
          "launch"               start Zoom with accessibility on (or raise it)
          "dial phone <number>"  speed dial a phone number through Zoom Phone
          "dial meeting <id> [passcode]"   join a meeting by ID
          "state"                re-send the current state

Zoom names buttons after what pressing them does: "Unmute" means you are muted,
"Lower hand" means your hand is up. Labels are English; other UI languages are not
supported.

Speed: Zoom's main window holds ~900 buttons. Walking all of them takes ~1.6 s, so
it is walked through visible parts only (~0.04 s). Phone-call buttons are remembered
once seen, so a call stays tracked when its view is hidden.
"""
import json
import os
import re
import select
import shutil
import subprocess
import sys
import tempfile
import time

try:
    import pyatspi
except ImportError:
    # Without the AT-SPI bindings nothing can be read or pressed; report "nopyatspi" so the
    # keys say what to install. Open Zoom, Speed Dial and Zoom Window still work.
    pyatspi = None
    print("zoom_helper: python3 AT-SPI bindings missing; install python3-pyatspi "
          "(Arch: python-atspi)", file=sys.stderr, flush=True)

POLL_S = 1.0
MAIN_PREFIX = "Zoom Workplace -"         # main window title starts with this
ZOOM_BIN = "/opt/zoom/zoom"

# ---------------------------------------------------------------- controls
# kind:
#   meeting       button in the meeting window; labels map button name -> state
#   meeting_more  button in the meeting window, or in its "More" menu when hidden
#   meeting_check host-tools check box (in the Host tools panel; opened when needed)
#   phone         phone-call button in the main window; labels map name -> state
#   phone_more    item in the phone call's "More" menu
#   incoming      button on the incoming-call pop-up
#   main          button in the main window when not in a meeting
# Special handling: mute (meeting or phone), hangup, endall, newmeeting, chat.
CONTROLS = {
    # meeting toolbar
    "mute":          {"kind": "meeting", "labels": {"Unmute": "muted", "Mute": "live"}},
    "video":         {"kind": "meeting", "labels": {"Start video": "off", "Stop video": "on"}},
    "hand":          {"kind": "meeting", "labels": {"Raise hand": "down", "Lower hand": "up"}},
    "chat":          {"kind": "meeting", "labels": {"Chat": "closed"}},
    "participants":  {"kind": "meeting", "labels": {"Participants": "ready"}},
    "react":         {"kind": "meeting", "labels": {"React": "ready"}},
    "share":         {"kind": "meeting", "labels": {"Share": "ready"}},
    "view":          {"kind": "meeting", "labels": {"View": "ready"}},
    "meetinginfo":   {"kind": "meeting", "labels": {"Meeting information": "ready"}},
    "security":      {"kind": "meeting", "labels": {"Meeting security": "ready"}},
    "notes":         {"kind": "meeting", "labels": {"My Notes": "ready"}},
    "aicompanion":   {"kind": "meeting", "labels": {"AI features are enabled": "ready"}},
    "audiosettings": {"kind": "meeting", "labels": {"Audio Settings": "ready"}},
    "videosettings": {"kind": "meeting", "labels": {"Video Settings, menu item": "ready"}},
    "moremeeting":   {"kind": "meeting", "labels": {"More meeting controls": "ready"}},
    # meeting "More" menu (sometimes shown on the toolbar when the window is wide)
    "record":        {"kind": "meeting_more", "name": "Record"},
    "transcript":    {"kind": "meeting_more", "name": "Transcript"},
    "whiteboards":   {"kind": "meeting_more", "name": "Whiteboards"},
    "breakout":      {"kind": "meeting_more", "name": "Breakout rooms"},
    "hosttools":     {"kind": "meeting_more", "name": "Host tools"},
    "docs":          {"kind": "meeting_more", "name": "Docs"},
    "settings":      {"kind": "meeting_more", "name": "Settings"},
    # host tools check boxes
    "lock":          {"kind": "meeting_check", "name": "Lock meeting"},
    "waitingroom":   {"kind": "meeting_check", "name": "Waiting room"},
    # leaving
    "hangup":        {"kind": "special"},    # meeting: Leave meeting; phone: End call
    "endall":        {"kind": "special"},    # meeting: End meeting for all
    # main window
    "newmeeting":    {"kind": "special"},    # New meeting, then Start on the preview
    "schedule":      {"kind": "main", "name": "Schedule"},
    "sharescreen":   {"kind": "main", "name": "Share screen"},
    # incoming call
    "answer":        {"kind": "incoming", "name": "Accept"},
    "decline":       {"kind": "incoming", "name": "Decline"},
    # phone call
    "hold":          {"kind": "phone", "labels": {"Unhold": "held", "Hold": "active"}},
    "keypad":        {"kind": "phone", "labels": {"Keypad": "ready"}},
    "transfer":      {"kind": "phone", "labels": {"Transfer": "ready"}},
    "addcall":       {"kind": "phone", "labels": {"Add call": "ready"}},
    "meet":          {"kind": "phone", "labels": {"Meet": "ready"}},
    "phonerecord":   {"kind": "phone", "labels": {"Record": "ready"}},
    "phoneaudio":    {"kind": "phone", "labels": {"Audio": "ready"}},
    "phoneai":       {"kind": "phone", "labels": {"AI": "ready"}},
    "park":          {"kind": "phone_more", "name": "Park Call"},
    "mobile":        {"kind": "phone_more", "name": "Switch to mobile carrier"},
    "e2ee":          {"kind": "phone_more", "name": "End-to-end encryption"},
    "invite":        {"kind": "phone_more", "name": "Invite to meeting"},
}
PHONE_MUTE = {"Unmute": "muted", "Mute": "live"}
PHONE_NAMES = ({n for c in CONTROLS.values() if c["kind"] == "phone" for n in c["labels"]}
               | set(PHONE_MUTE) | {"End call"})

phone_cache = {}          # button name -> accessible, kept for the length of a phone call
phone_more = None         # the phone call's "More" button


# ---------------------------------------------------------------- AT-SPI helpers
def zoom_running():
    for pid in os.listdir("/proc"):
        if pid.isdigit():
            try:
                if os.readlink(f"/proc/{pid}/exe") == ZOOM_BIN:
                    return True
            except OSError:
                pass
    return False


def zoom_app():
    desk = pyatspi.Registry.getDesktop(0)
    for i in range(desk.childCount):
        a = desk.getChildAtIndex(i)
        if a is not None and a.name == "zoom":
            return a
    return None


def frames():
    if pyatspi is None:
        return None
    app = zoom_app()
    if app is None:
        return None
    return [f for f in (app.getChildAtIndex(i) for i in range(app.childCount)) if f is not None]


def showing(acc):
    try:
        return acc.getState().contains(pyatspi.STATE_SHOWING)
    except Exception:
        return False


def enabled(acc):
    try:
        return acc.getState().contains(pyatspi.STATE_ENABLED)
    except Exception:
        return False


CLICKABLE = ("push button", "button", "menu item", "check box", "toggle button")


def walk(node, visible_only, parent_name="", out=None):
    """List (accessible, parent name) for clickable controls. visible_only skips hidden subtrees."""
    out = [] if out is None else out
    for i in range(node.childCount):
        try:
            c = node.getChildAtIndex(i)
        except Exception:
            continue
        if c is None or (visible_only and not showing(c)):
            continue
        if c.name and c.getRoleName() in CLICKABLE:
            out.append((c, parent_name))
        walk(c, visible_only, c.name or "", out)
    return out


def press(acc):
    if acc is None:
        return False
    try:
        acc.queryAction().doAction(0)
        return True
    except Exception:
        return False


def wait_for(frame_test, name, timeout):
    """Wait up to `timeout` s for a visible control `name` in a frame whose title passes frame_test."""
    end = time.time() + timeout
    while True:
        for f in frames() or []:
            if showing(f) and frame_test(f.name or ""):
                for c, _ in walk(f, True):
                    if c.name == name:
                        return c
        if time.time() >= end:
            return None
        time.sleep(0.25)


def find_more_near(button):
    """Find the "More" button closest to `button` (walk up a few levels)."""
    node = button
    for _ in range(4):
        try:
            node = node.parent
        except Exception:
            return None
        if node is None:
            return None
        for c, _ in walk(node, False):
            if c.name == "More":
                return c
    return None


# ---------------------------------------------------------------- scanning
def is_meeting_frame(f):
    """The meeting window is titled "Meeting", or "Meeting (Locked)" while locked."""
    name = f.name or ""
    return f.getRoleName() == "frame" and (name == "Meeting" or name.startswith("Meeting ("))


def blank():
    s = {cid: "na" for cid in CONTROLS}
    s.update({"answer": "idle", "decline": "idle", "hangup": "idle", "phone": "none"})
    return s


def scan():
    """Return (state, targets). targets maps control id -> accessible to press."""
    global phone_more
    if pyatspi is None:
        return {"zoom": "nopyatspi", **blank()}, {}
    try:
        fs = frames()
        if fs is None:
            phone_cache.clear()
            return {"zoom": "noa11y" if zoom_running() else "closed", **blank()}, {}
        state, targets = {"zoom": "nomeeting", **blank()}, {}

        # incoming call pop-up
        for f in fs:
            if f.name == "Incoming window" and showing(f):
                for c, _ in walk(f, True):
                    for cid in ("answer", "decline"):
                        if c.name == CONTROLS[cid]["name"]:
                            state[cid], targets[cid] = "ringing", c

        # main window (visible parts only)
        main = next((f for f in fs if (f.name or "").startswith(MAIN_PREFIX) and showing(f)), None)
        if main is not None:
            seen = {}
            for c, _ in walk(main, True):
                if c.name == "New meeting" and enabled(c):
                    state["newmeeting"], targets["newmeeting"] = "ready", c
                for cid in ("schedule", "sharescreen"):
                    if c.name == CONTROLS[cid]["name"] and enabled(c):
                        state[cid], targets[cid] = "ready", c
                if c.name in PHONE_NAMES and c.getRoleName() in ("push button", "button"):
                    seen[c.name] = c
            if "End call" in seen:
                if phone_cache.get("End call") is not seen["End call"]:
                    phone_more = find_more_near(seen["End call"])
                phone_cache.clear()
                phone_cache.update(seen)

        # phone call (from the cache, valid while its End call button exists)
        if phone_cache:
            try:
                alive = phone_cache["End call"].name == "End call"
            except Exception:
                alive = False
            if not alive:
                phone_cache.clear()
                phone_more = None
        if phone_cache:
            current = {}
            for b in phone_cache.values():
                try:
                    current[b.name] = b
                except Exception:
                    pass
            state.update({"phone": "call", "hangup": "active"})
            targets["phonehangup"] = phone_cache["End call"]
            for cid, c in CONTROLS.items():
                if c["kind"] == "phone":
                    for label, meaning in c["labels"].items():
                        b = current.get(label)
                        if b is not None and enabled(b):
                            state[cid], targets[cid] = meaning, b
                            break
                elif c["kind"] == "phone_more" and phone_more is not None:
                    state[cid] = "ready"
            for label, meaning in PHONE_MUTE.items():
                if label in current:
                    state["mute"], targets["mute"] = meaning, current[label]
                    break

        # meeting window (small: walk all of it so hidden overflow items are known)
        meeting = next((f for f in fs if is_meeting_frame(f)), None)
        if meeting is not None:
            state.update({"zoom": "meeting", "hangup": "active", "endall": "ready"})
            # buttons and host-tools check boxes share names ("Chat", "Start video"): keep apart
            names, checks, new_chat_visible = {}, {}, False
            for c, parent in walk(meeting, False):
                role = c.getRoleName()
                if role == "check box":
                    checks.setdefault(c.name, c)
                    continue
                if role not in ("push button", "button"):
                    continue
                in_tile = parent.startswith("video item")
                if c.name not in names or (not in_tile and names[c.name][1]):
                    names[c.name] = (c, in_tile)
                if c.name == "New chat" and showing(c):
                    new_chat_visible = True
            for cid, c in CONTROLS.items():
                if c["kind"] == "meeting":
                    for label, meaning in c["labels"].items():
                        if label in names:
                            state[cid], targets[cid] = meaning, names[label][0]
                            break
                elif c["kind"] == "meeting_more":
                    # overflow buttons stay on the toolbar, hidden; pressing them works,
                    # pressing the copy in the "More" pop-up menu does not
                    state[cid] = "ready"
                    if c["name"] in names:
                        targets[cid] = names[c["name"]][0]
                elif c["kind"] == "meeting_check":
                    state[cid] = "ready"
                    box = checks.get(c["name"])
                    if box is not None and showing(box):
                        targets[cid] = box
            if "chat" in targets:
                chat_window = any(f.name == "Meeting chat" and showing(f) for f in fs)
                state["chat"] = "open" if (new_chat_visible or chat_window) else "closed"
            if "End" in names:
                targets["end"] = names["End"][0]
            if "More meeting controls" in names:
                targets["moremenu"] = names["More meeting controls"][0]
            state["lock"] = "locked" if "(Locked)" in (meeting.name or "") else "unlocked"
            box = checks.get("Waiting room")
            if box is not None and showing(box):
                state["waitingroom"] = "on" if box.getState().contains(pyatspi.STATE_CHECKED) else "off"
        return state, targets
    except Exception:
        # Zoom was mid-redraw (objects vanished while walking): report "unknown" so the
        # caller keeps the last good state instead of flickering every key to grey
        return None, {}


# ---------------------------------------------------------------- actions
def do_press(cid, targets):
    c = CONTROLS.get(cid)
    if c is None:
        return
    kind = c["kind"]
    if cid == "newmeeting":
        if press(targets.get("newmeeting")):
            press(wait_for(lambda n: n.endswith("Zoom Meeting"), "Start", 10))
    elif cid == "hangup":
        if not press(targets.get("phonehangup")) and press(targets.get("end")):
            press(wait_for(lambda n: n == "Leave meeting panel", "Leave meeting", 3))
    elif cid == "endall":
        if press(targets.get("end")):
            press(wait_for(lambda n: n == "Leave meeting panel", "End meeting for all", 3))
    elif kind == "meeting_more":
        if not press(targets.get(cid)) and press(targets.get("moremenu")):
            press(wait_for(lambda n: n == "Toolbar Menu", c["name"], 3))
    elif kind == "meeting_check":
        # Lock meeting / Waiting room live in the Host tools panel of the meeting window
        target = targets.get(cid)
        if target is None and press(targets.get("hosttools")):
            target = wait_for(lambda n: n == "Meeting" or n.startswith("Meeting ("), c["name"], 3)
        if target is not None and target.getRoleName() == "check box":
            press(target)
    elif kind == "phone_more":
        if press(phone_more):
            press(wait_for(lambda n: n == "menu window", c["name"], 3))
    else:
        press(targets.get(cid))
        time.sleep(0.3)      # give Zoom a moment to relabel the button


KWIN_JS = """
var mode = "%s", pick = null, main = null, list = workspace.windowList();
for (var i = 0; i < list.length; i++) {
    var w = list[i];
    if (!w.normalWindow || String(w.resourceClass).toLowerCase() !== "zoom") continue;
    if (/Meeting/.test(w.caption) && !/Zoom Workplace/.test(w.caption)) { pick = w; break; }
    if (!main) main = w;
}
pick = pick || main;
if (pick) {
    if (mode === "min") { pick.minimized = true; }
    else {
        pick.minimized = false;
        workspace.activeWindow = pick;
        if (mode === "max") { var m = pick.maximizeMode === 3; pick.setMaximize(!m, !m); }
        if (mode === "full") { pick.fullScreen = !pick.fullScreen; }
    }
}
"""


def window(mode):
    """Raise / maximize / full-screen / minimize Zoom through a KWin script (KDE Plasma)."""
    if mode not in ("show", "max", "full", "min"):
        return
    gdbus = shutil.which("gdbus")
    if gdbus is None:
        return
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False) as js:
        js.write(KWIN_JS % mode)
        path = js.name
    name = f"zoomcontrols-{os.getpid()}-{time.time_ns()}"
    try:
        out = subprocess.run([gdbus, "call", "--session", "--dest", "org.kde.KWin", "--object-path", "/Scripting",
                              "--method", "org.kde.kwin.Scripting.loadScript", path, name],
                             capture_output=True, text=True, timeout=5).stdout
        script_id = out.strip().strip("(),")
        if script_id.lstrip("-").isdigit() and int(script_id) >= 0:
            subprocess.run([gdbus, "call", "--session", "--dest", "org.kde.KWin", "--object-path",
                            f"/Scripting/Script{script_id}", "--method", "org.kde.kwin.Script.run"],
                           capture_output=True, timeout=5)
            time.sleep(0.3)
        subprocess.run([gdbus, "call", "--session", "--dest", "org.kde.KWin", "--object-path", "/Scripting",
                        "--method", "org.kde.kwin.Scripting.unloadScript", name], capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass
    finally:
        os.unlink(path)


def launch():
    """Start Zoom with accessibility on, or bring it forward if it is already running."""
    if zoom_running():
        window("show")
        return
    exe = shutil.which("zoom") or ZOOM_BIN
    env = dict(os.environ, QT_LINUX_ACCESSIBILITY_ALWAYS_ON="1")
    subprocess.Popen([exe], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


DIRECTION = re.compile(r"\s(incoming|outgoing)\b")
NUMBER = re.compile(r"\(?\+?\d[\d\s()+.-]*\d\)?")


def call_history_rows(main):
    """Phone tab call-history rows. Each row's name summarises the call:
    "<name> <number, digits spaced> [<caller location>] incoming|outgoing [Missed] <date> ..."
    """
    rows = []

    def walk_rows(node, depth=0):
        for i in range(node.childCount):
            try:
                c = node.getChildAtIndex(i)
            except Exception:
                continue
            if c is None:
                continue
            if c.childCount > 4 and DIRECTION.search(c.name or ""):
                rows.append(c)
                continue
            if depth < 30:
                walk_rows(c, depth + 1)

    walk_rows(main)
    return rows


def parse_history_row(summary):
    """("Jane Doe | Sales 2 4 3  incoming ...") -> ("Jane Doe | Sales", "243"); None if no number."""
    m = DIRECTION.search(summary)
    head = summary[:m.start()] if m else summary
    for num in NUMBER.finditer(head):
        digits = "".join(ch for ch in num.group() if ch.isdigit() or ch == "+")
        if len(digits.lstrip("+")) < 3:
            continue
        name = head[:num.start()].strip()
        if not name:                                  # outside caller: show the formatted number
            d = digits.lstrip("+")
            if len(d) == 11 and d.startswith("1"):
                d = d[1:]
            name = f"({d[:3]}) {d[3:6]}-{d[6:]}" if len(d) == 10 else digits
            location = head[num.end():].strip()
            if location and location.upper() != "WIRELESS CALLER":
                name += f" ({location.title()})"
        return name, digits
    return None


def read_contacts():
    """People from Zoom Phone's call history as [{"name", "number"}], for the Speed Dial picker.

    Zoom's Contacts tab is drawn by its built-in web view, which publishes nothing to
    accessibility, so the Phone tab's call history (regular Qt) is the readable source.
    Opens the Phone tab if its history is not loaded yet.
    """
    fs = frames() or []
    main = next((f for f in fs if (f.name or "").startswith(MAIN_PREFIX)), None)
    if main is None:
        return []
    rows = call_history_rows(main)
    if not rows:
        tab = next((c for c, _ in walk(main, True) if c.name == "Phone" and c.getRoleName() in ("push button", "button")), None)
        if press(tab):
            time.sleep(2.5)
            rows = call_history_rows(main)
    seen, out = set(), []
    for row in rows:
        try:
            parsed = parse_history_row(row.name or "")
        except Exception:
            parsed = None
        if parsed and parsed[1] not in seen:
            seen.add(parsed[1])
            out.append({"name": parsed[0], "number": parsed[1]})
    return sorted(out, key=lambda c: c["name"].lower())


def dial_url(kind, target, passcode=""):
    """Build the Zoom link for a speed dial, or None if the input is not valid.

    phone:   zoomphonecall://+15551234567   (digits, optional leading +; spaces, dots,
             dashes and brackets are ignored)
    meeting: zoommtg://zoom.us/join?confno=<meeting ID>[&pwd=<passcode>]
    """
    if kind == "phone":
        number = "".join(ch for ch in target if ch.isdigit() or ch == "+")
        if not number or "+" in number[1:] or not 3 <= len(number.lstrip("+")) <= 15:
            return None
        return f"zoomphonecall://{number}"
    if kind == "meeting":
        confno = "".join(ch for ch in target if ch.isdigit())
        if not 9 <= len(confno) <= 12:
            return None
        url = f"zoommtg://zoom.us/join?confno={confno}"
        if passcode:
            if not passcode.isalnum():
                return None
            url += f"&pwd={passcode}"
        return url
    return None


def dial(kind, target, passcode=""):
    """Speed dial: hand Zoom a call / join link. Zoom starts if needed (with accessibility on)."""
    url = dial_url(kind, target, passcode)
    if url is None:
        return
    exe = shutil.which("zoom") or ZOOM_BIN
    env = dict(os.environ, QT_LINUX_ACCESSIBILITY_ALWAYS_ON="1")
    # passed as an argument list, never through a shell
    subprocess.Popen([exe, url], env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


# ---------------------------------------------------------------- main loop
def main():
    last = None

    def emit(state, force=False):
        nonlocal last
        line = json.dumps(state, sort_keys=True)
        if force or line != last:
            last = line
            print(line, flush=True)

    def emit_scan(force=False):
        state = scan()[0]
        if state is not None:
            emit(state, force)

    emit_scan(force=True)
    while True:
        ready, _, _ = select.select([sys.stdin], [], [], POLL_S)
        if not ready:
            emit_scan()
            continue
        line = sys.stdin.readline()
        if not line:              # plugin went away
            return
        cmd = line.split()
        if len(cmd) == 2 and cmd[0] == "press":
            do_press(cmd[1], scan()[1])
            emit_scan()
        elif len(cmd) == 2 and cmd[0] == "window":
            window(cmd[1])
        elif cmd == ["launch"]:
            launch()
        elif len(cmd) in (3, 4) and cmd[0] == "dial":
            dial(*cmd[1:])
        elif len(cmd) == 2 and cmd[0] == "contacts":
            # reply tagged with the asking key's id so plugin.js can route it back
            print(json.dumps({"type": "contacts", "for": cmd[1], "contacts": read_contacts()}), flush=True)
        elif cmd == ["state"]:
            emit_scan(force=True)


if __name__ == "__main__":
    main()
