# How it works

Zoom Workplace for Linux has no API for its meeting or phone controls. It is a Qt
application, though, and Qt publishes every widget to the Linux accessibility bus
(AT-SPI) when the environment variable `QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1` is set.
This plugin reads that tree to learn Zoom's state and calls each button's accessible
"press" action to operate it. It is the same channel a screen reader uses.

```
 OpenDeck ──WebSocket── plugin.js ──stdin/stdout (JSON lines)── zoom_helper.py ──AT-SPI── Zoom
   keys,                  draws keys,                              scans Zoom once a second,
   settings pages         routes presses                           presses buttons
```

## Files

| File | Role |
|---|---|
| `manifest.json` | OpenDeck/Stream Deck SDK v2 manifest: actions, icons, settings pages |
| `plugin.js` | Node.js process OpenDeck starts. Registers over the WebSocket, starts the helper, turns state into key images and titles, sends presses to the helper |
| `zoom_helper.py` | Python process that does all AT-SPI work. Scans Zoom, reports state, presses controls, launches Zoom, dials, reads call history, drives KWin |
| `controls.json` | Display data for each control: title, settings-page group, icon prefix |
| `pi/` | Settings pages (property inspectors) for the Zoom Button, Zoom Window and Speed Dial actions |
| `imgs/` | Key images. `z<prefix>-<state>.png`, for example `zu-muted.png` |
| `node_modules/ws` | Bundled WebSocket library (MIT), so there is no `npm install` step |

## Reading state

Zoom names its buttons after what pressing them would do. A button called **Unmute**
means you are muted; **Lower hand** means your hand is up. `CONTROLS` in
`zoom_helper.py` maps each control id to the button labels it looks for and the state
each label means:

```python
"mute": {"kind": "meeting", "labels": {"Unmute": "muted", "Mute": "live"}},
```

Each scan finds Zoom's windows by title:

- **Meeting window**: titled `Meeting`, or `Meeting (Locked)` while the meeting is
  locked. It is small, so the whole tree is walked, including hidden toolbar overflow
  items.
- **Main window**: title starts with `Zoom Workplace -`. It holds around 900 buttons, so
  only the visible parts are walked (about 0.04 s instead of 1.6 s). Phone-call buttons
  are cached once seen, so a call stays tracked while you look at another tab.
- **Incoming window**: the ringing pop-up with Accept / Decline.

The helper prints one JSON line whenever the state changes:

```json
{"zoom": "meeting", "mute": "muted", "video": "off", "hand": "down", "answer": "idle", ...}
```

`zoom` is `meeting`, `nomeeting`, `noa11y` (Zoom is running without accessibility),
`closed`, or `nopyatspi` (the Python AT-SPI bindings are not installed; the helper keeps
running so Open Zoom, Speed Dial and Zoom Window still work). If `python3` itself cannot be
started, `plugin.js` sets `nopython`. Every control has a state; `na` means not available
right now.

If Zoom redraws while it is being walked, objects vanish mid-scan. The helper then
reports nothing for that cycle, so the keys keep their last good state instead of
flickering grey.

## Helper protocol

`plugin.js` writes one command per line to the helper's stdin:

| Command | Effect |
|---|---|
| `press <control id>` | Press that control, then report state |
| `window <show\|max\|full\|min>` | Raise, maximize, full-screen or minimize Zoom (KDE Plasma, through a temporary KWin script) |
| `launch` | Start Zoom with accessibility on, or bring it to the front |
| `dial phone <number>` | Open `zoomphonecall://<number>` |
| `dial meeting <id> [passcode]` | Open `zoommtg://zoom.us/join?confno=<id>&pwd=<passcode>` |
| `contacts <request id>` | Reply with `{"type":"contacts","for":<id>,"contacts":[{"name","number"}]}` from Zoom Phone's call history |
| `state` | Re-send the current state |

Speed-dial values are cleaned twice: `plugin.js` strips everything but digits, `+`
and letters before writing the line, and `zoom_helper.py` validates again before
building the link. Zoom is always started with an argument list, never through a shell.

## Drawing keys

`plugin.js` picks an image for each key from `imgs/`, trying in order:

1. `<prefix>-<state>.png` (for example `zh-up.png`)
2. `<prefix>-na` / `<prefix>-idle` for idle states, `<prefix>-ready` / `<prefix>-active` otherwise
3. The generic `zg-na.png` or `zg-ready.png`

Titles come from `STATE_TITLES` in `plugin.js` (such as "Muted" / "Live"), falling back
to the title in `controls.json`. Meeting keys show "No meeting", or "Restart Zoom" when
Zoom is running without accessibility. Every Zoom key shows "Install pyatspi" or
"Install python3" when that is missing. A key is only redrawn when its image or title
actually changes.

Pressing a key that has nothing to do (for example Answer when nothing is ringing)
shows OpenDeck's alert icon instead of sending a press.

## Adding a control

1. Find the button's accessible name. Start Zoom with accessibility on and browse it with
   [Accerciser](https://gitlab.gnome.org/GNOME/accerciser) (`sudo apt install accerciser`),
   or walk it from Python:

   ```python
   import pyatspi
   desk = pyatspi.Registry.getDesktop(0)
   zoom = next(a for a in desk if a and a.name == "zoom")
   def show(n, d=0):
       for c in n:
           if c is None: continue
           if c.name: print("  " * d + f"{c.getRoleName()}: {c.name}")
           show(c, d + 1)
   show(zoom)
   ```

2. Add an entry to `CONTROLS` in `zoom_helper.py` with the right `kind` (see the comment
   above `CONTROLS`).
3. Add the same id to `controls.json` with a title, group and (optionally) an icon prefix.
4. Add an `<option>` to `pi/button.html` so it can be chosen on the Zoom Button key.
5. For a dedicated action, add it to `manifest.json` with UUID
   `com.undergroundlabs.zoomcontrols.<id>`, and add state titles to `STATE_TITLES` in `plugin.js`.
6. Run `./install.sh` and restart OpenDeck.
