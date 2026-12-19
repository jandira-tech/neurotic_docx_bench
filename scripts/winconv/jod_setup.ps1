# jodconverter-cli 5.1.1 on the VM: the same GitHub release zip the Mac's container used (sha256 9def3e0b..., checked
# here), run with the VM's Java (C:\ndbwin\tc\jdk) and LibreOffice (C:\ndbwin\tools\lo). docs/WINCONVERT.md.
$ErrorActionPreference = "Stop"; $ProgressPreference = "SilentlyContinue"
$zip = "\\Mac\ndb\out\winword\winconv\dl\jodconverter-cli-5.1.1.zip"; $T = "C:\ndbwin\tools"
$h = (Get-FileHash -Algorithm SHA256 $zip).Hash.ToLower()
if ($h -ne "9def3e0b9dc0b1bfbde5fd4d1e09e02bf16b804b493a1986a716d6137a41fb46") { throw "jodconverter zip sha256 $h" }
if (-not (Test-Path "$T\jodconverter-cli-5.1.1\bin")) { Expand-Archive -Force $zip $T }
$env:JAVA_HOME = "C:\ndbwin\tc\jdk"
& "$T\jodconverter-cli-5.1.1\bin\jodconverter-cli.bat" --help 2>&1 | Select-Object -First 45
"--- LibreOffice"; & "$T\lo\program\soffice.com" --version
