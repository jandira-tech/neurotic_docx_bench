# The Rust lanes' tools, built on the VM the way results/edition_2612/install.sh builds them on the Mac:
# `cargo install --locked --root <dir> <crate> --version <v>` (shiva: --git at its pinned rev), with the Mac's rustc 1.100.1.
$ErrorActionPreference = "Continue"; $ProgressPreference = "SilentlyContinue"
$T = "C:\ndbwin\tools\cargo"; $dl = "C:\ndbwin\tc\dl"; New-Item -ItemType Directory -Force $T, $dl | Out-Null
$env:RUSTUP_HOME = "C:\ndbwin\tc\rustup"; $env:CARGO_HOME = "C:\ndbwin\tc\cargo"
$log = "C:\ndbwin\tc\cargo_build.log"
function Log($m) { "$(Get-Date -Format s) $m" | Tee-Object -Append $log }
if (-not (Test-Path "$env:CARGO_HOME\bin\cargo.exe")) {
  Invoke-WebRequest -UseBasicParsing "https://static.rust-lang.org/rustup/dist/aarch64-pc-windows-msvc/rustup-init.exe" -OutFile "$dl\rustup-init.exe"
  $want = ([Text.Encoding]::ASCII.GetString((Invoke-WebRequest -UseBasicParsing "https://static.rust-lang.org/rustup/dist/aarch64-pc-windows-msvc/rustup-init.exe.sha256").Content)).Split(" ")[0].Trim()
  if ((Get-FileHash "$dl\rustup-init.exe").Hash.ToLower() -ne $want) { throw "rustup-init sha256 mismatch" }
  & "$dl\rustup-init.exe" -y --no-modify-path --default-toolchain 1.100.1 --profile minimal 2>&1 | Out-Null
}
$env:PATH = "$env:CARGO_HOME\bin;C:\Program Files\LLVM\bin;$env:PATH"
Log "rustc: $(rustc --version)"
$crates = @(@("docxide-pdf","0.23.0"), @("rdocx-cli","0.17.0"), @("office2pdf-cli","0.11.1"), @("dxpdf","0.8.1"),
            @("libreoffice_convert_rust","0.1.0"), @("doxx","0.1.4"))
# jubarte-mcp: install.sh's `cargo_pin jubarte-mcp 0.21.0` cannot work (that crate is a library); the Mac's
# bin/jubarte-mcp-0.21.0/jubarte reports 0.21.0+e90681c5 (the crates.io source) and the release binary's commands plus
# `mcp`, i.e. jubarte-cli 0.21.0 with the release's features and mcp. That is what is built here.
foreach ($c in $crates) {
  $root = "$T\$($c[0])-$($c[1])"
  if (Test-Path "$root\bin") { Log "$($c[0]) already built"; continue }
  Log "building $($c[0]) $($c[1])"
  cargo install --locked --root $root $c[0] --version $c[1] *>> "C:\ndbwin\tc\cargo_$($c[0]).log"
  Log "$($c[0]) exit $LASTEXITCODE"
}
$root = "$T\jubarte-mcp-0.21.0"
if (-not (Test-Path "$root\bin")) {
  Log "building jubarte-cli 0.21.0 --features mcp,render,embedded-fonts,self-update"
  cargo install --locked --root $root jubarte-cli --version 0.21.0 --features "mcp render embedded-fonts self-update" *>> "C:\ndbwin\tc\cargo_jubarte-cli.log"
  Log "jubarte-cli exit $LASTEXITCODE"
}
$root = "C:\ndbwin\tools\shiva-1.4.9"
if (-not (Test-Path "$root\bin")) {
  Log "building shiva 2ef25a52"
  cargo install --locked --git https://github.com/igumnoff/shiva --rev 2ef25a52e5f723a09231343a684d53831e097a94 --root $root cli *>> "C:\ndbwin\tc\cargo_shiva.log"
  Log "shiva exit $LASTEXITCODE"
  New-Item -ItemType Directory -Force "$root\fonts" | Out-Null
  $co = Get-ChildItem "$env:CARGO_HOME\git\checkouts" -Directory -Filter "shiva-*" | ForEach-Object { Get-ChildItem $_.FullName -Directory -Filter "2ef25a5*" } | Select-Object -First 1
  if ($co) { Copy-Item "$($co.FullName)\lib\fonts\*" "$root\fonts\"; Log "shiva fonts: $((Get-ChildItem "$root\fonts").Count)" }
}
Log "CARGO DONE"
