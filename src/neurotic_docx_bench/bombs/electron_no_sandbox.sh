#!/bin/sh
# Start an Electron app without Chromium's own process sandbox, which cannot be set up inside the harness's
# macOS sandbox-exec ("sandbox initialization failed"). The harness sandbox (no network, writes limited to the
# workspace and the user temp folder) still applies to the whole process tree.
exec "$NDB_ELECTRON_APP" --no-sandbox "$@"
