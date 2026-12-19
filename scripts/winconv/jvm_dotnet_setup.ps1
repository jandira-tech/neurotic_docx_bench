# Java and .NET lanes on the VM (docs/WINCONVERT.md). docx4j and XDocReport: the Mac lanes' own jars
# (target/, bytecode, platform-neutral) copied beside the edition; they run on the VM's Zulu JDK 27.0.1.1.
# MiniPdf: `dotnet tool install MiniPdf.Cli --version 0.43.2`, as install.sh. OfficeIMO: the lane's project
# (results/edition_2612/officeimo-3.6.2) published with the VM's .NET SDK 10.0.404, as install.sh.
$ErrorActionPreference = "Continue"; $ProgressPreference = "SilentlyContinue"
$S = "\\Mac\ndb\results\edition_2612"; $E = "C:\ndbwin\root\results\edition_2612"; $log = "C:\ndbwin\tc\jvm_dotnet.log"
function Log($m) { "$(Get-Date -Format s) $m" | Tee-Object -Append $log }
foreach ($j in "docx4j-17.3.7", "xdocreport-2.2.0") {
  if (-not (Test-Path "$E\$j\target")) { New-Item -ItemType Directory -Force "$E\$j" | Out-Null; Copy-Item -Recurse "$S\$j\target" "$E\$j\target" }
  Log "$j jars: $((Get-ChildItem -Recurse "$E\$j\target" -Filter *.jar).Count)"
}
$env:DOTNET_ROOT = "C:\ndbwin\tc\dotnet"; $env:PATH = "C:\ndbwin\tc\dotnet;$env:PATH"; $env:DOTNET_CLI_TELEMETRY_OPTOUT = "1"
if (-not (Test-Path "$E\bin\minipdf-0.43.2\minipdf.exe")) {
  dotnet tool install MiniPdf.Cli --version 0.43.2 --tool-path "$E\bin\minipdf-0.43.2" *>> "C:\ndbwin\tc\dotnet_minipdf.log"; Log "minipdf exit $LASTEXITCODE"
}
if (-not (Test-Path "$E\bin\officeimo-3.6.2\officeimo.exe")) {
  New-Item -ItemType Directory -Force "C:\ndbwin\tools\officeimo-src" | Out-Null
  Copy-Item "$S\officeimo-3.6.2\officeimo.csproj", "$S\officeimo-3.6.2\Program.cs" "C:\ndbwin\tools\officeimo-src\"
  dotnet publish "C:\ndbwin\tools\officeimo-src" -c Release -o "$E\bin\officeimo-3.6.2" *>> "C:\ndbwin\tc\dotnet_officeimo.log"; Log "officeimo exit $LASTEXITCODE"
}
Log "JVM DOTNET DONE"
