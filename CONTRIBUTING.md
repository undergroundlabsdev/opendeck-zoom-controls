# Contributing

Bug reports, Zoom-version breakages and pull requests are welcome.

## Reporting a problem

Most breakages come from Zoom renaming a button. Please include:

- Zoom version (Zoom → Settings → About), OpenDeck version, distribution and desktop
- the key and what it did versus what you expected
- the output of the helper run by hand (see
  [docs/troubleshooting.md](docs/troubleshooting.md#run-the-helper-by-hand))

Before posting helper output or a screenshot, check it for meeting titles, names or
phone numbers you do not want public.

## Development setup

```sh
sudo apt install python3-pyatspi accerciser   # accerciser is optional, for browsing Zoom's UI
git clone https://github.com/undergroundlabsdev/opendeck-zoom-controls.git
cd opendeck-zoom-controls
./install.sh                                  # copy into OpenDeck's plugin folder
```

Restart OpenDeck after each `./install.sh`. Start Zoom with the **Open Zoom** key
so accessibility is on.

There is no build step and no dependencies to install: `ws` is bundled in
`node_modules/`, and the helper uses only the Python standard library plus `pyatspi`.

[docs/architecture.md](docs/architecture.md) explains how the pieces fit together
and walks through adding a new control.

## Guidelines

- Keep the plugin local: no network connections, no telemetry.
- Never pass user input through a shell. Speed-dial values are validated in both
  `plugin.js` and `zoom_helper.py`; keep it that way.
- Hang Up must never end a meeting for everyone; that is what the separate
  **End all** control is for.
- Test against a real Zoom meeting and, if you can, a Zoom Phone call. Mention the
  Zoom version you tested with in the pull request.
- Key images are 144×144 PNG in `imgs/`, named `z<prefix>-<state>.png`.

## Releasing

1. Update `Version` in `com.undergroundlabs.zoomcontrols.sdPlugin/manifest.json` and add a
   section to `CHANGELOG.md`.
2. Commit, then tag: `git tag v1.0.0 && git push --tags`.
3. On GitHub, the release workflow builds the zip and attaches it to a release. To build
   it by hand, run `./build.sh` and upload `dist/com.undergroundlabs.zoomcontrols.sdPlugin.zip`.
