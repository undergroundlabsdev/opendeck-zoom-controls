# Changelog

All notable changes to this project are listed here. Versions follow
[Semantic Versioning](https://semver.org/).

## [1.0.1] - 2026-11-30

- Keys say **"Install pyatspi"** when Python's AT-SPI bindings are missing, instead of
  staying grey with no explanation. Open Zoom, Speed Dial and Zoom Window keep working.
- Keys say **"Install python3"** when `python3` cannot be found, and the plugin no
  longer risks crashing in that case.
- README: installing the AT-SPI bindings is now the first install step, with commands
  for Debian/Ubuntu, Fedora and Arch.

## [1.0.0] - 2026-11-30

First release.

- Keys that read Zoom Workplace's state through AT-SPI: Mute (meeting or phone call),
  Camera, Raise Hand, Chat, New Meeting, Answer Call, Decline Call, Hang Up, Hold Call
- **Zoom Button**: any of 40+ controls from the meeting toolbar, its "More" menu, host
  tools (lock meeting, waiting room), the main window, the incoming-call pop-up and
  Zoom Phone calls
- **Speed Dial**: call a number or extension through Zoom Phone, or join a meeting by
  ID with an optional passcode; pick a person from Zoom Phone's call history
- **Zoom Window**: bring to front, toggle maximize, toggle full screen, minimize (KDE
  Plasma)
- **Open Zoom**: start Zoom with accessibility on, or bring it to the front
- Meeting keys show "No meeting" outside a meeting and "Restart Zoom" when Zoom was
  started without accessibility
- Settings pages follow the system light/dark theme
