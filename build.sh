#!/bin/sh
# SPDX-License-Identifier: MIT
# Copyright (C) 2026 alienbaby <undergroundlabsdev at protonmail dot com>
# Build the release zip (dist/com.undergroundlabs.zoomcontrols.sdPlugin.zip) for GitHub releases.
set -e
cd "$(dirname "$0")"
NAME=com.undergroundlabs.zoomcontrols.sdPlugin
rm -rf dist && mkdir dist
find "$NAME" -name '__pycache__' -prune -exec rm -rf {} +
zip -qr "dist/$NAME.zip" "$NAME" -x '*.pyc'
echo "dist/$NAME.zip ($(du -h "dist/$NAME.zip" | cut -f1))"
