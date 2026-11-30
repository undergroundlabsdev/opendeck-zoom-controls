# Security

Zoom Controls runs entirely on your computer. It makes no network connections; it
talks only to OpenDeck (a WebSocket on localhost), to Zoom through the session's
accessibility bus, and to KWin over D-Bus for the Zoom Window action.

What it can do:

- read Zoom's on-screen interface, including the names and numbers shown in Zoom Phone's
  call history (only when you press **Load from Zoom call history** in a Speed Dial key's
  settings; the list is kept in that settings page and not saved)
- press Zoom's buttons
- start Zoom, or hand it a `zoomphonecall://` or `zoommtg://` link

Speed Dial settings (label, number, meeting ID, passcode) are stored by OpenDeck in its
profile files, like any other key setting. Meeting passcodes are stored in plain text
there.

## Reporting a vulnerability

Please report security problems privately rather than in a public issue: on GitHub, use
**Report a vulnerability** under the repository's Security tab.
