# jubarte-0.21.0-mcp-rust on the VM: crates.io's jubarte-cli 0.21.0 is a library (`cargo install` has nothing to install),
# so the server is the release's own Windows MCP bundle, jubarte-full-0.21.0-windows.x86_64.mcpb (GitHub release v0.21.0
# of jandira-tech/jubarte-redlines, sha256 29f681f7 as its SHA256SUMS.txt lists). Its manifest runs
# skills/jubarte/bin/jubarte.exe mcp --root <dir>, the Mac lane's command.
$ErrorActionPreference = "Stop"
$S = "\\Mac\ndb\out\winword\winconv\dl\jubarte-mcpb-0.21.0"; $T = "C:\ndbwin\tools\jubarte-mcp-0.21.0"
$h = (Get-FileHash -Algorithm SHA256 "$S\jubarte-full-0.21.0-windows.x86_64.mcpb").Hash.ToLower()
if ($h -ne "29f681f7cb813eac895905c192ff501f99bcf5b63e6fd89df001dead1ca0d0e9") { throw "mcpb sha256 $h" }
Remove-Item -Recurse -Force $T -ErrorAction SilentlyContinue; New-Item -ItemType Directory -Force $T | Out-Null
Copy-Item "$S\jubarte-full-0.21.0-windows.x86_64.mcpb" "$T\bundle.zip"
Expand-Archive -Force "$T\bundle.zip" $T; Remove-Item "$T\bundle.zip"
& "$T\skills\jubarte\bin\jubarte.exe" --version
"exe sha256 " + (Get-FileHash -Algorithm SHA256 "$T\skills\jubarte\bin\jubarte.exe").Hash.ToLower()
