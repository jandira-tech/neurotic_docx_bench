# ONLYOFFICE Docs Community 10.0.0 for Windows (GitHub release v10.0.0, onlyoffice-documentserver.exe, sha256 5106656f as
# the release lists it), the Windows build of the Mac lane's docker onlyoffice/documentserver:10.0.0.1. Silent install on
# port 8090 (documented /SILENT /DS_PORT), then the Mac lane's two container settings in config\local.json: JWT off
# (JWT_ENABLED=false) and private addresses allowed (ALLOW_PRIVATE_IP_ADDRESS=true), so the converter may fetch the
# document from a loopback http.server. Runs as SYSTEM (prlctl exec without --current-user): the installer needs admin.
$ErrorActionPreference = "Stop"; $ProgressPreference = "SilentlyContinue"
$dl = "C:\ndbwin\dl"; New-Item -ItemType Directory -Force $dl | Out-Null
$exe = "$dl\onlyoffice-documentserver-10.0.0.exe"; $log = "C:\ndbwin\tc\onlyoffice_setup.log"
function Log($m) { "$(Get-Date -Format s) $m" | Tee-Object -Append $log }
$want = "5106656fe128828f17d636bd784c2a24ae1be5d95563635df7fcce1e531d1cc5"
if (-not (Test-Path $exe) -or (Get-FileHash -Algorithm SHA256 $exe).Hash.ToLower() -ne $want) {
  Log "downloading"
  & C:\Windows\System32\curl.exe -sSL -o $exe https://github.com/ONLYOFFICE/DocumentServer/releases/download/v10.0.0/onlyoffice-documentserver.exe
  $h = (Get-FileHash -Algorithm SHA256 $exe).Hash.ToLower(); if ($h -ne $want) { Log "sha256 $h"; throw "bad sha256" }
}
Log "sha256 ok; installing"
$p = Start-Process -FilePath $exe -ArgumentList "/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/DS_PORT=8090", "/LOG=C:\ndbwin\tc\onlyoffice_install.log" -Wait -PassThru
Log "installer exit $($p.ExitCode)"
$D = "C:\Program Files\ONLYOFFICE\DocumentServer"
$local = "$D\config\local.json"
$j = Get-Content -Raw $local | ConvertFrom-Json
function Ensure($o, $name) { if (-not ($o.PSObject.Properties.Name -contains $name)) { $o | Add-Member -NotePropertyName $name -NotePropertyValue ([pscustomobject]@{}) }; $o.$name }
$co = Ensure (Ensure $j "services") "CoAuthoring"
$tok = Ensure $co "token"; $en = Ensure $tok "enable"; $rq = Ensure $en "request"
$en | Add-Member -Force -NotePropertyName browser -NotePropertyValue $false
$rq | Add-Member -Force -NotePropertyName inbox -NotePropertyValue $false
$rq | Add-Member -Force -NotePropertyName outbox -NotePropertyValue $false
$rfa = Ensure $co "request-filtering-agent"
$rfa | Add-Member -Force -NotePropertyName allowPrivateIPAddress -NotePropertyValue $true
$rfa | Add-Member -Force -NotePropertyName allowMetaIPAddress -NotePropertyValue $true
$j | ConvertTo-Json -Depth 20 | Set-Content -Encoding utf8 $local
Log "local.json: JWT off, private addresses allowed"
Get-Service | Where-Object { $_.Name -like "ds*" } | ForEach-Object { Restart-Service -Force $_.Name -ErrorAction SilentlyContinue; Log "restarted $($_.Name) $($_.Status)" }
Start-Sleep 20
try { Log ("healthcheck: " + (Invoke-WebRequest -UseBasicParsing http://localhost:8090/healthcheck).Content) } catch { Log "healthcheck failed: $_" }
Get-ChildItem "$D\server\FileConverter\bin" -Filter x2t.exe -ErrorAction SilentlyContinue | ForEach-Object { Log ("x2t " + $_.VersionInfo.FileVersion) }
Log "ONLYOFFICE SETUP DONE"
