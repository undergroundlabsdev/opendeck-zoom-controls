// SPDX-License-Identifier: MIT
// Copyright (C) 2026 alienbaby <undergroundlabsdev at protonmail dot com>

// Shared property-inspector glue: fills <select id="choice"> and saves it as settings[KEY].
let websocket = null, uuid = null, settings = {};
function connectElgatoStreamDeckSocket(inPort, inUUID, inRegisterEvent, inInfo, inActionInfo) {
    uuid = inUUID;
    try { settings = (JSON.parse(inActionInfo).payload || {}).settings || {}; } catch (e) { settings = {}; }
    const select = document.getElementById("choice");
    select.value = settings[KEY] || DEFAULT;
    websocket = new WebSocket("ws://localhost:" + inPort);
    websocket.onopen = () => websocket.send(JSON.stringify({ event: inRegisterEvent, uuid: inUUID }));
    select.onchange = () => {
        settings[KEY] = select.value;
        websocket.send(JSON.stringify({ event: "setSettings", context: uuid, payload: settings }));
    };
}
