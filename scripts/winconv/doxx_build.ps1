# doxx 0.1.4 (crates.io, `cargo install --locked doxx --version 0.1.4` as install.sh's cargo_pin) on the VM. It is in
# cargo_build.ps1's list, but the 2026-12-14 run had started before doxx was added; this builds it alone.
$ErrorActionPreference = "Continue"
$env:RUSTUP_HOME = "C:\ndbwin\tc\rustup"; $env:CARGO_HOME = "C:\ndbwin\tc\cargo"
$env:PATH = "$env:CARGO_HOME\bin;C:\Program Files\LLVM\bin;$env:PATH"
$env:CC_aarch64_pc_windows_msvc = "C:\Program Files\LLVM\bin\clang.exe"
$log = "C:\ndbwin\tc\doxx_build.log"
function Log($m) { "$(Get-Date -Format s) $m" | Tee-Object -FilePath $log -Append }
$root = "C:\ndbwin\tools\cargo\doxx-0.1.4"  # cargo_build.ps1's root, where lanes.py looks
cargo install --locked --root $root doxx --version 0.1.4 *>> "C:\ndbwin\tc\cargo_doxx.log"
Log "doxx exit $LASTEXITCODE"
Get-ChildItem "$root\bin" -ErrorAction SilentlyContinue | ForEach-Object { Log "bin: $($_.Name) $($_.Length)" }
Log "DOXX DONE"
