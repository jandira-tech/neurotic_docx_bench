# docxodus-export 17.1.0 on the VM: `npm ci` from the Mac's package.json + package-lock.json, as node_setup.ps1 does for
# the other Node lanes, alone and with Playwright's download log on. Its dependency @playwright/browser-chromium 1.57.0
# downloads that Playwright's pinned Chromium in a postinstall step; the first attempt (inside node_setup.ps1) sat
# without output for an hour and was killed, so this one logs pw:install and is bounded by the download timeout.
$ErrorActionPreference = "Continue"; $ProgressPreference = "SilentlyContinue"
$env:PATH = "C:\ndbwin\tc\node;$env:PATH"; $env:DEBUG = "pw:install"; $env:PLAYWRIGHT_DOWNLOAD_CONNECTION_TIMEOUT = "120000"
$d = "docxodus-export-17.1.0"; $dst = "C:\ndbwin\root\results\edition_2612\bin\$d"; $log = "C:\ndbwin\tc\node_setup.log"
function Log($m) { "$(Get-Date -Format s) $m" | Tee-Object -Append $log }
Remove-Item -Force "$env:LOCALAPPDATA\ms-playwright\__dirlock" -ErrorAction SilentlyContinue
Remove-Item -Recurse -Force "$dst\node_modules" -ErrorAction SilentlyContinue
Push-Location $dst
npm ci --no-audit --no-fund *>> "C:\ndbwin\tc\npm_$d.log"
Log "$d npm ci (pw:install logged) exit $LASTEXITCODE"
& node_modules\.bin\docxodus.cmd --version 2>&1 | Tee-Object -Append $log
Pop-Location
