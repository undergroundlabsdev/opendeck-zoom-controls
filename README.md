# Zoom Controls for OpenDeck

Stream Deck keys for **Zoom Workplace on Linux** that show Zoom's real state and press
Zoom's own buttons: mute, camera, raise hand, chat, meetings, phone calls and more.

Zoom for Linux has no API for any of this. This plugin reads Zoom's user interface
through the Linux accessibility bus (AT-SPI), the same interface screen readers use,
so a key shows exactly what Zoom shows and stays in sync when you click in Zoom itself.

Works with [OpenDeck](https://github.com/nekename/OpenDeck). Linux only.

![Key icons: Muted, Live, Cam on, Hand up, Chat, New meeting, Answer, Decline, Hang up, On hold, a speed-dial key, and a greyed-out key outside a meeting](docs/keys.png)

## Actions

| Action | Shows | Press |
|---|---|---|
| **Mute** | Red "Muted" / green "Live" (meeting or phone call) | Mute / unmute |
| **Camera** | "Cam on" / "Cam off" | Start / stop video |
| **Raise Hand** | Yellow while your hand is up | Raise / lower |
| **Chat** | Blue while the meeting chat is open | Open / close chat |
| **New Meeting** | Orange when available | Start an instant meeting (skips the preview) |
| **Answer Call** | Green while a call is ringing | Accept |
| **Decline Call** | Red while a call is ringing | Decline |
| **Hang Up** | Red in a meeting or call | Meeting: *Leave meeting* (never ends it for everyone). Phone: *End call* |
| **Hold Call** | Yellow "On hold" | Hold / unhold a phone call |
| **Speed Dial** | Your label | Call a phone number or extension through Zoom Phone, or join a meeting by ID. The key settings can pick a person from Zoom Phone's call history |
| **Zoom Button** | Lit when available | Any control below, chosen in the key's settings |
| **Zoom Window** | | Bring to front, toggle maximize, toggle full screen, minimize (KDE Plasma) |
| **Open Zoom** | | Start Zoom with accessibility on, or bring it to the front |

Outside a meeting, meeting keys turn grey and say "No meeting". Pressing a key that
has nothing to do flashes the alert icon.

### Controls available on the Zoom Button

- **Meeting:** Mute, Camera, Raise hand, Chat, Participants, React, Share, View, Meeting
  information, Meeting security, My Notes, AI Companion, Audio settings, Video settings,
  More
- **Meeting "More" menu:** Record, Transcript, Whiteboards, Breakout rooms, Host tools,
  Docs, Settings
- **Host tools:** Lock meeting (shows locked state), Waiting room
- **Leave:** Hang up, End meeting for all
- **Main window:** New meeting, Schedule, Share screen
- **Incoming call:** Answer, Decline
- **Phone call:** Hold, Keypad, Transfer, Add call, Meet (turn into a meeting), Record,
  Audio, AI, and from the call's "More" menu: Park call, Switch to mobile carrier,
  End-to-end encryption, Invite to meeting

## Requirements

- Linux with OpenDeck
- Zoom Workplace for Linux, English UI (tested with 7.2.1)
- Python 3 with the AT-SPI bindings: `sudo apt install python3-pyatspi`
  (Fedora: `python3-pyatspi`, Arch: `python-atspi`)
- Node.js (used by OpenDeck to run the plugin)
- KDE Plasma for the **Zoom Window** action (it uses a KWin script); everything else
  works on any desktop

## Install

1. **Install Python's accessibility bindings.** The plugin reads Zoom through them, and
   OpenDeck does not install them for you:

   ```sh
   sudo apt install python3-pyatspi     # Debian, Ubuntu, Mint, Pop!_OS
   sudo dnf install python3-pyatspi     # Fedora
   sudo pacman -S python-atspi          # Arch, Manjaro
   ```

   Without them every Zoom key says **"Install pyatspi"**.

2. **Install the plugin**, one of:
   - From a [release](https://github.com/undergroundlabsdev/opendeck-zoom-controls/releases):
     download `com.undergroundlabs.zoomcontrols.sdPlugin.zip` and install it from
     OpenDeck's Plugins tab.
   - From source:

     ```sh
     ./install.sh      # copies the plugin into ~/.config/opendeck/plugins, then restart OpenDeck
     ./build.sh        # builds dist/com.undergroundlabs.zoomcontrols.sdPlugin.zip
     ```

3. **Start Zoom with accessibility on**: press the **Open Zoom** key, or set it up
   permanently as described in the next section.

## Setup: start Zoom with accessibility on

Zoom only publishes its buttons when started with `QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1`.
If Zoom was started without it, keys say **"Restart Zoom"**.

- Easiest: start Zoom with the **Open Zoom** key.
- Or make it permanent for your app menu and meeting links:

  ```sh
  mkdir -p ~/.local/share/applications
  sed 's|^Exec=/usr/bin/zoom|Exec=env QT_LINUX_ACCESSIBILITY_ALWAYS_ON=1 /usr/bin/zoom|' \
      /usr/share/applications/Zoom.desktop > ~/.local/share/applications/Zoom.desktop
  ```

  This only affects Zoom; it does not turn on accessibility for other apps.

## How it works

`plugin.js` talks to OpenDeck. It runs `zoom_helper.py`, which checks Zoom's
accessibility tree once a second (about 0.06 s per check) and presses buttons on
request. Zoom names its buttons after what pressing them does ("Unmute" means you are
muted), which is how state is read. Nothing leaves your computer; the plugin makes no
network connections.

## Limits

- Depends on Zoom's button labels. A Zoom update or a non-English UI can break a key;
  please open an issue with the Zoom version.
- Items from Zoom's "More" menus are pressed through their hidden toolbar copies; a few
  open Zoom panels that still need the mouse (Keypad, Transfer, React, Share).
- The Camera key is untested on a machine with a camera.
- Speed Dial phone calls need a Zoom Phone licence; they use Zoom's `zoomphonecall://` link.
- The Speed Dial picker reads Zoom Phone's call history. Zoom's Contacts tab is drawn by its
  built-in web view, which publishes nothing to accessibility, so the full contact list cannot be read.

## Documentation

- [Troubleshooting](docs/troubleshooting.md): "Restart Zoom", grey keys, running the
  helper by hand, Speed Dial
- [How it works](docs/architecture.md): architecture, the helper protocol, adding a
  control
- [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Security](SECURITY.md)

## License

MIT. Bundles [ws](https://github.com/websockets/ws) (MIT).

This project is not affiliated with or endorsed by Zoom Video Communications.
