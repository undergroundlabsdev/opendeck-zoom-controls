#!/bin/sh
# SPDX-License-Identifier: MIT
# Copyright (C) 2026 alienbaby <undergroundlabsdev at protonmail dot com>
# Copy the plugin into OpenDeck's plugin folder (restart OpenDeck afterwards).
set -e
cd "$(dirname "$0")"
NAME=com.undergroundlabs.zoomcontrols.sdPlugin
DEST="${XDG_CONFIG_HOME:-$HOME/.config}/opendeck/plugins/$NAME"
rm -rf "$DEST"
mkdir -p "$DEST"
cp -r "$NAME"/. "$DEST"/
find "$DEST" -name '__pycache__' -prune -exec rm -rf {} +
echo "Installed to $DEST. Restart OpenDeck to load it."
