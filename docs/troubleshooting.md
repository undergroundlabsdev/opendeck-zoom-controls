# Troubleshooting

## Keys say "Restart Zoom"

Zoom is running but was started without accessibility, so it publishes no buttons.
Quit Zoom completely (including the tray icon) and start it again with the **Open
Zoom** key, or set up the desktop file from the README so every launch has
accessibility on.

Check what the running Zoom was started with:

```sh
tr '\0' '\n' < /proc/$(pgrep -f /opt/zoom/zoom | head -1)/environ | grep QT_LINUX_ACCESSIBILITY
```

## Every key is grey and says "Open Zoom" or nothing happens

- Is Zoom installed at `/opt/zoom/zoom`? The helper looks for that path to tell
  whether Zoom is running.
- Are the AT-SPI Python bindings installed? Run `python3 -c "import pyatspi"`; if
  it fails, install `python3-pyatspi` (Debian/Ubuntu/Fedora) or `python-atspi` (Arch).
- Is the accessibility bus running? On most desktops it starts on its own. If
  `busctl --user list | grep a11y` shows nothing, install `at-spi2-core`.

## Run the helper by hand

The helper prints Zoom's state as JSON once something changes, which shows exactly
what the plugin sees:

```sh
python3 ~/.config/opendeck/plugins/com.undergroundlabs.zoomcontrols.sdPlugin/zoom_helper.py
```

Type `state` and Enter to print the state again, or `press mute` to press a control.
Ctrl+C to stop.

## A key stopped working after a Zoom update

The plugin finds controls by their English labels. Zoom sometimes renames buttons
between versions. Please open an issue with:

- your Zoom version (Zoom → Settings → About)
- which key, and what you expected
- the helper's output (see above)

## Zoom in another language

Not supported yet: labels such as "Unmute" and "Lower hand" are matched in English.

## Zoom Window key does nothing

That action drives KWin, so it only works on KDE Plasma. Check that `gdbus` is
installed (`libglib2.0-bin` on Debian/Ubuntu).

## Speed Dial

- **Phone calls** need a Zoom Phone licence.
- **The picker is empty**: it reads Zoom Phone's call history, so Zoom must be open with
  accessibility on, and the account needs Zoom Phone. Loading it may switch Zoom to its
  Phone tab.
- **Contacts are missing**: Zoom's Contacts tab is a web view that publishes nothing to
  accessibility, so only people from the call history can be listed. Type any other
  number by hand.

## Text fields in a key's settings do not update

OpenDeck's settings panel (WebKitGTK) can stop drawing typed text even though the text
is there. The plugin works around this by moving focus out of the field and back after
each keystroke. If a field still looks stale, click outside it and back in, which forces
the same redraw. Settings are saved when a field loses focus or you press Enter.
