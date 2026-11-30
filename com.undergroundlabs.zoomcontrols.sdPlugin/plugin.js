// SPDX-License-Identifier: MIT
// Copyright (C) 2026 alienbaby <undergroundlabsdev at protonmail dot com>

// Zoom Controls for OpenDeck (Linux).
// Keys that show Zoom Workplace's real state and press its own buttons. A Python helper
// (zoom_helper.py) reads Zoom through AT-SPI accessibility; this file talks to OpenDeck.

const WebSocket = require("ws");
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");

const PREFIX = "com.undergroundlabs.zoomcontrols.";
const args = {};
for (let i = 2; i < process.argv.length; i += 2) args[process.argv[i].replace(/^-/, "")] = process.argv[i + 1];
if (!args.port || !args.pluginUUID || !args.registerEvent) {
    console.error("missing -port/-pluginUUID/-registerEvent");
    process.exit(1);
}
if (!process.env.DBUS_SESSION_BUS_ADDRESS && process.getuid) {
    process.env.DBUS_SESSION_BUS_ADDRESS = `unix:path=/run/user/${process.getuid()}/bus`;
}

// ------------------------------------------------------------------ images and labels
const IMG_DIR = path.join(__dirname, "imgs");
const imgCache = new Map();
function img(name) {
    if (!imgCache.has(name)) {
        const file = path.join(IMG_DIR, name + ".png");
        imgCache.set(name, fs.existsSync(file) ? "data:image/png;base64," + fs.readFileSync(file).toString("base64") : null);
    }
    return imgCache.get(name);
}
const CONTROLS = Object.fromEntries(JSON.parse(fs.readFileSync(path.join(__dirname, "controls.json"))).map(c => [c.id, c]));

// state-specific labels; anything else uses the title from controls.json
const STATE_TITLES = {
    mute: { live: "Live", muted: "Muted" },
    video: { on: "Cam on", off: "Cam off" },
    hand: { up: "Hand up", down: "Raise" },
    hold: { held: "On hold" },
    lock: { locked: "Locked", unlocked: "Lock mtg" },
    waitingroom: { on: "Waiting on", off: "Waiting off" },
};
const IDLE = new Set(["na", "idle", "none"]);
// keys that cannot be pressed in these states
const PRESSABLE = {
    answer: ["ringing"], decline: ["ringing"], hangup: ["active"], newmeeting: ["ready"],
};
const ZOOM_NOTE = { nomeeting: "No meeting", noa11y: "Restart\nZoom", nopyatspi: "Install\npyatspi", nopython: "Install\npython3" };
const MEETING_GROUPS = new Set(["Meeting", "Meeting (More menu)", "Host tools"]);
// missing software: every Zoom-state key says so, not just meeting keys
const SETUP_NEEDED = new Set(["nopyatspi", "nopython"]);

function look(control, value) {
    const c = CONTROLS[control] || { title: control, icon: null, group: "" };
    const p = c.icon;
    const names = [];
    if (p) {
        names.push(`${p}-${value}`);
        if (IDLE.has(value)) names.push(`${p}-na`, `${p}-idle`);
        else names.push(`${p}-ready`, `${p}-active`);
    }
    names.push(IDLE.has(value) ? "zg-na" : "zg-ready");
    const image = names.map(img).find(Boolean);
    let title = (STATE_TITLES[control] || {})[value] || c.title;
    if (IDLE.has(value) && ZOOM_NOTE[state.zoom] && (MEETING_GROUPS.has(c.group) || SETUP_NEEDED.has(state.zoom)))
        title = ZOOM_NOTE[state.zoom];
    return { image, title };
}

const WINDOW_MODES = {
    show: { image: "zw-show", title: "Show" }, max: { image: "zw-max", title: "Maximize" },
    full: { image: "zw-full", title: "Full scr." }, min: { image: "zw-min", title: "Minimize" },
};

// ------------------------------------------------------------------ keys
// context -> { action, settings }
const keys = new Map();
const contactRequests = new Map();   // request id -> { action, context } of the asking settings panel
let nextRequest = 1;
const lastDrawn = new Map();
let state = { zoom: "closed" };
let helper = null;

function controlFor(k) {
    const id = k.action.slice(PREFIX.length);
    if (id === "button") return (k.settings && k.settings.control) || "participants";
    return CONTROLS[id] ? id : null;
}

function draw(context, force = false) {
    const k = keys.get(context);
    if (!k) return;
    const id = k.action.slice(PREFIX.length);
    let shown;
    if (id === "window") {
        const m = WINDOW_MODES[(k.settings && k.settings.mode) || "show"] || WINDOW_MODES.show;
        shown = { image: img(m.image), title: m.title };
    } else if (id === "speeddial") {
        const st = k.settings || {};
        const label = (st.label || "").trim() || (st.kind === "meeting" ? "Meeting" : "Speed dial");
        shown = { image: img(st.kind === "meeting" ? "zsd-meeting" : "zsd-phone"), title: label };
    } else if (id === "open") {
        shown = { image: img("zl-ready"), title: state.zoom === "closed" || SETUP_NEEDED.has(state.zoom) ? "Open Zoom" : "Zoom" };
    } else {
        const control = controlFor(k);
        if (!control) return;
        shown = look(control, state[control] || "na");
    }
    const sig = shown.title + "|" + (shown.image || "").length + "|" + (shown.image || "").slice(-40);
    if (!force && lastDrawn.get(context) === sig) return;
    lastDrawn.set(context, sig);
    if (shown.image) send({ event: "setImage", context, payload: { image: shown.image, target: 0 } });
    send({ event: "setTitle", context, payload: { title: shown.title, target: 0 } });
}
const drawAll = () => keys.forEach((_, c) => draw(c));

function onPress(context) {
    const k = keys.get(context);
    if (!k || !helper) return send({ event: "showAlert", context });
    const id = k.action.slice(PREFIX.length);
    if (id === "window") return helper.stdin.write(`window ${(k.settings && k.settings.mode) || "show"}\n`);
    if (id === "open") return helper.stdin.write("launch\n");
    if (id === "speeddial") {
        const cmd = speedDialCommand(k.settings || {});
        return cmd ? helper.stdin.write(cmd + "\n") : send({ event: "showAlert", context });
    }
    const control = controlFor(k);
    const value = state[control] || "na";
    const ok = PRESSABLE[control] ? PRESSABLE[control].includes(value) : !IDLE.has(value);
    if (!control || !ok) return send({ event: "showAlert", context });
    helper.stdin.write(`press ${control}\n`);
}

// Speed dial settings -> helper command (tokens cleaned so they cannot break the line protocol)
function speedDialCommand(st) {
    if (st.kind === "meeting") {
        const id = String(st.meetingId || "").replace(/\D/g, "");
        const pwd = String(st.passcode || "").replace(/[^A-Za-z0-9]/g, "");
        return id ? `dial meeting ${id}${pwd ? " " + pwd : ""}` : null;
    }
    const number = String(st.number || "").replace(/[^0-9+]/g, "");
    return number ? `dial phone ${number}` : null;
}

// ------------------------------------------------------------------ helper process
function startHelper() {
    const child = spawn("python3", ["-u", path.join(__dirname, "zoom_helper.py")], { stdio: ["pipe", "pipe", "inherit"] });
    helper = child;
    // a write to a helper that has just died must not crash the plugin
    child.stdin.on("error", () => {});
    let buf = "";
    child.stdout.on("data", chunk => {
        buf += chunk;
        let nl;
        while ((nl = buf.indexOf("\n")) >= 0) {
            const line = buf.slice(0, nl).trim();
            buf = buf.slice(nl + 1);
            let msg;
            try { msg = JSON.parse(line); } catch { continue; }
            if (msg.type === "contacts") {
                // reply to a Speed Dial settings panel that asked for the call-history list
                const req = contactRequests.get(String(msg.for));
                contactRequests.delete(String(msg.for));
                if (req) send({ event: "sendToPropertyInspector", action: req.action, context: req.context,
                                payload: { type: "contacts", contacts: msg.contacts || [] } });
                continue;
            }
            state = msg;
            drawAll();
        }
    });
    // restart if it ever dies; "error" (python3 not found) may come with or without "exit"
    const gone = zoom => {
        if (helper !== child) return;
        helper = null;
        state = { zoom };
        drawAll();
        setTimeout(startHelper, 3000);
    };
    child.on("exit", () => gone("closed"));
    child.on("error", err => gone(err.code === "ENOENT" ? "nopython" : "closed"));
}

// ------------------------------------------------------------------ OpenDeck connection
const ws = new WebSocket(`ws://localhost:${args.port}`);
function send(obj) { if (ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify(obj)); }

ws.on("open", () => {
    send({ event: args.registerEvent, uuid: args.pluginUUID });
    startHelper();
});

ws.on("message", data => {
    let msg;
    try { msg = JSON.parse(data); } catch { return; }
    const { event, context, action, payload } = msg;
    if (event === "willAppear" || event === "didReceiveSettings") {
        keys.set(context, { action, settings: (payload && payload.settings) || {} });
        draw(context, true);
    } else if (event === "willDisappear") {
        keys.delete(context);
        lastDrawn.delete(context);
    } else if (event === "keyUp") {
        onPress(context);
    } else if (event === "sendToPlugin" && payload && payload.cmd === "contacts") {
        if (!helper) {
            send({ event: "sendToPropertyInspector", action, context, payload: { type: "contacts", contacts: [], error: "not running" } });
            return;
        }
        const id = String(nextRequest++);
        contactRequests.set(id, { action, context });
        helper.stdin.write(`contacts ${id}\n`);
    }
});

ws.on("close", () => { if (helper) helper.kill(); process.exit(0); });
ws.on("error", err => { console.error("websocket error:", err.message); process.exit(1); });
