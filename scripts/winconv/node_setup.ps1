# Node lanes on the VM (docs/WINCONVERT.md): each tool folder of results/edition_2612/bin that the Mac installed
# with npm is recreated under C:\ndbwin\root from the Mac's own package.json + package-lock.json by `npm ci`
# (the same resolved versions; native optional packages resolve for Windows). Playwright 1.64.1 (the repo's pin)
# and its Chromium go in C:\ndbwin\root, where the edition's drivers resolve `playwright`.
$ErrorActionPreference = "Continue"; $ProgressPreference = "SilentlyContinue"
$env:PATH = "C:\ndbwin\tc\node;C:\ndbwin\tc\git\cmd;$env:PATH"
$R = "C:\ndbwin\root"; $S = "\\Mac\ndb\results\edition_2612\bin"; $log = "C:\ndbwin\tc\node_setup.log"
function Log($m) { "$(Get-Date -Format s) $m" | Tee-Object -Append $log }
$dirs = @{ "doc-ops-mcp-0.3.8" = ""; "docx-editor-2.42.1" = ""; "docxodus-export-17.1.0" = "";
           "docxodus-viewer-0.8.0" = "--legacy-peer-deps"; "edentext-0.16.0" = "--ignore-scripts";
           "f-office-core-0.4.2" = ""; "folio-react-0.42.8" = ""; "jubarte-wasm-0.21.0" = "";
           "libreoffice-converter-2.7.2" = ""; "superdoc-editor-2.37.0" = "" }
foreach ($d in $dirs.Keys) {
  $dst = "$R\results\edition_2612\bin\$d"
  if (Test-Path "$dst\node_modules") { Log "$d already installed"; continue }
  New-Item -ItemType Directory -Force $dst | Out-Null
  Copy-Item "$S\$d\package.json", "$S\$d\package-lock.json" $dst
  Push-Location $dst
  $extra = $dirs[$d]
  if ($extra) { npm ci --no-audit --no-fund $extra *>> "C:\ndbwin\tc\npm_$d.log" } else { npm ci --no-audit --no-fund *>> "C:\ndbwin\tc\npm_$d.log" }
  Log "$d npm ci exit $LASTEXITCODE"
  Pop-Location
}
# edentext: the README's static-site step, as install.sh runs it
$ed = "$R\results\edition_2612\bin\edentext-0.16.0"
if (-not (Test-Path "$ed\site\edentext")) { Push-Location $ed; node node_modules/@edentext/app/bin.mjs site/edentext *>> "C:\ndbwin\tc\npm_edentext-site.log"; Log "edentext site exit $LASTEXITCODE"; Pop-Location }
# f-office-core: the Mac lane's fonts folder (Compatifont, copied from the Mac install: same files)
if (-not (Test-Path "$R\results\edition_2612\bin\f-office-core-0.4.2\fonts")) { Copy-Item -Recurse "$S\f-office-core-0.4.2\fonts" "$R\results\edition_2612\bin\f-office-core-0.4.2\fonts"; Log "f-office-core fonts copied" }
# playwright at the root
Push-Location $R
if (-not (Test-Path "$R\node_modules\playwright")) {
  if (-not (Test-Path "$R\package.json")) { '{"name":"ndbwin-root","private":true}' | Set-Content -Encoding ascii "$R\package.json" }
  npm install --no-audit --no-fund --save-exact playwright@1.64.1 *>> "C:\ndbwin\tc\npm_playwright.log"; Log "playwright install exit $LASTEXITCODE"
}
npx playwright install chromium *>> "C:\ndbwin\tc\npm_playwright.log"; Log "chromium install exit $LASTEXITCODE"
Pop-Location
Log "NODE DONE"
