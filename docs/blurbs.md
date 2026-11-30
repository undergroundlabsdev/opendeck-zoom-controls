# Blurbs

Ready-to-paste text about the project, from shortest to longest.

## Tagline

> Stream Deck keys for Zoom on Linux that show Zoom's real mute, camera and call state.

## Repository description (GitHub / Forgejo "About")

The OpenAction plugin catalogue requires its entry's description to match the GitHub
description character for character, so change both together:

> Stream Deck keys for Zoom Workplace on Linux that show Zoom's real state (muted, camera, hand, calls) and press Zoom's own buttons, through AT-SPI

## Topics / tags

`openaction` (required for the OpenDeck plugin store) `opendeck` `stream-deck` `streamdeck-plugin` `zoom` `zoom-workplace` `zoom-phone`
`linux` `at-spi` `accessibility` `kde-plasma`

## One paragraph

Zoom Controls is an OpenDeck plugin that turns a Stream Deck into a real control
surface for Zoom Workplace on Linux. Zoom for Linux has no API for its meeting
controls, and hotkey-based plugins can only guess whether you are muted. This plugin
reads Zoom's interface through AT-SPI, the accessibility bus screen readers use, so
every key shows exactly what Zoom shows and stays in sync when you click in Zoom
itself. Mute, camera, raise hand, chat, leave, Zoom Phone calls (answer, decline,
hold, hang up), speed dial, and more than 40 other controls.

## OpenDeck plugin listing

**Zoom Controls**: Keys that show Zoom Workplace's real state and press its own
buttons on Linux: mute, camera, raise hand, chat, meetings, Zoom Phone calls, speed
dial and more. Works by reading Zoom's accessibility tree (AT-SPI); nothing leaves
your computer.

## Announcement post (forum / Reddit / blog)

**Zoom Controls for OpenDeck: Stream Deck keys that actually know if you're muted (Linux)**

If you use a Stream Deck on Linux with OpenDeck, you have probably noticed that Zoom
keys are just hotkeys: press, hope, and glance at Zoom to check whether it worked.

Zoom Controls is different. Zoom for Linux publishes its whole interface to the
accessibility bus (AT-SPI) when started with accessibility on. The plugin reads that
once a second, so:

- **Mute** is red "Muted" or green "Live", and flips when you click in Zoom too
- **Answer / Decline** light up only while a Zoom Phone call is ringing
- **Hang Up** leaves the meeting (never ends it for everyone) or ends the phone call
- **Speed Dial** calls a number or joins a meeting ID, with a picker filled from
  your Zoom Phone call history
- A generic **Zoom Button** key can be any of 40+ controls: participants, share,
  record, breakout rooms, lock meeting, waiting room, transfer, park call...
- Meeting keys turn grey and say "No meeting" when there is nothing to press

It is MIT licensed, makes no network connections, and needs only Python's AT-SPI
bindings. Tested with Zoom Workplace 7.2.1 (English UI) on KDE Plasma.

## Short social post

> Made a Stream Deck plugin for Zoom on Linux (OpenDeck) that reads Zoom's real
> state through the accessibility bus: the mute key is red when you're muted, even
> if you clicked in Zoom. Answer/decline/hold Zoom Phone calls, speed dial, 40+
> controls. MIT.
