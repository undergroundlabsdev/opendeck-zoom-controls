// SPDX-License-Identifier: MIT
// Copyright (C) 2026 alienbaby <undergroundlabsdev at protonmail dot com>

// Workaround for an OpenDeck/WebKitGTK bug: text fields in plugin settings frames stop
// redrawing after the first keystroke (the text is there, it just isn't drawn). Moving focus
// away and back forces a redraw, so do that after every keystroke, keeping the cursor/selection.
(function () {
    let busy = false;
    document.addEventListener("input", e => {
        const el = e.target;
        if (busy || !(el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement)) return;
        busy = true;
        const start = el.selectionStart, end = el.selectionEnd, dir = el.selectionDirection;
        // a timer, not requestAnimationFrame: animation frames may not fire while the frame is stuck
        setTimeout(() => {
            el.blur();
            el.focus({ preventScroll: true });
            try { el.setSelectionRange(start, end, dir); } catch (err) { /* some input types have no selection */ }
            busy = false;
        }, 0);
    }, true);
})();
