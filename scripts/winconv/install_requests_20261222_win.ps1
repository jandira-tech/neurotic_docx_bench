# Versions promised to maintainers on 2026-12-22, on the VM beside the older ones (nothing replaced): OfficeIMO 4.0.1
# published with the VM's .NET SDK as jvm_dotnet_setup.ps1 did 3.6.2; docx4j 17.3.9 configured, the Mac-built jars
# (bytecode) plus plutext's docx4j.properties for Word for Windows in its own folder, never in a jar.
$ErrorActionPreference = "Continue"; $ProgressPreference = "SilentlyContinue"
$S = "\\Mac\ndb\results\edition_2612"; $E = "C:\ndbwin\root\results\edition_2612"
$env:DOTNET_ROOT = "C:\ndbwin\tc\dotnet"; $env:PATH = "$env:DOTNET_ROOT;$env:PATH"
if (-not (Test-Path "$E\bin\officeimo-4.0.1\officeimo.exe")) {
  $src = "C:\ndbwin\tools\officeimo-4.0.1-src"; New-Item -ItemType Directory -Force $src | Out-Null
  Copy-Item "$S\officeimo-4.0.1\officeimo.csproj", "$S\officeimo-4.0.1\Program.cs" $src
  dotnet publish $src -c Release -o "$E\bin\officeimo-4.0.1" 2>&1 | Select-Object -Last 4
}
"officeimo: $(Test-Path "$E\bin\officeimo-4.0.1\officeimo.exe")"
$D = "$E\docx4j-17.3.9-configured"
New-Item -ItemType Directory -Force "$D\conf" | Out-Null
if (-not (Test-Path "$D\target")) { Copy-Item -Recurse "$S\docx4j-17.3.9-configured\target" "$D\target" }
$u = $env:USERPROFILE.Replace("\", "/")
$t = (Get-Content -Raw "$S\docx4j-17.3.9-configured\conf-win\docx4j.properties.in").Replace("@HOME@", $u)
[IO.File]::WriteAllText("$D\conf\docx4j.properties", $t)
Get-Content "$D\conf\docx4j.properties"
"jars: $(@(Get-ChildItem -Recurse "$D\target" -Filter *.jar).Count)"
$cf = "$env:LOCALAPPDATA\Microsoft\FontCache\4\CloudFonts"; "cloud fonts: $(@(Get-ChildItem -Recurse $cf -File -EA SilentlyContinue).Count)"
"inputs: $(@(Import-Csv C:\ndbwin\root\results\sets\convert_1000.csv).Count); free GB: $([math]::Round((Get-PSDrive C).Free/1GB,1))"
"DONE"
