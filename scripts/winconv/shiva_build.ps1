# shiva 1.4.9 (git rev 2ef25a52, as the Mac lane) on the VM. The first try (cargo_build.ps1, 2026-12-14) failed in
# ring 0.17.14's build script: on aarch64-pc-windows-msvc ring compiles its assembly with clang, and cc-rs did not
# find "clang". Here CC for that target is the LLVM clang by full path, for this build only.
$ErrorActionPreference = "Continue"
$env:RUSTUP_HOME = "C:\ndbwin\tc\rustup"; $env:CARGO_HOME = "C:\ndbwin\tc\cargo"
$env:PATH = "$env:CARGO_HOME\bin;C:\Program Files\LLVM\bin;$env:PATH"
$env:CC_aarch64_pc_windows_msvc = "C:\Program Files\LLVM\bin\clang.exe"
$env:AR_aarch64_pc_windows_msvc = "C:\Program Files\LLVM\bin\llvm-lib.exe"
$log = "C:\ndbwin\tc\shiva_build.log"
function Log($m) { "$(Get-Date -Format s) $m" | Tee-Object -FilePath $log -Append }
Log "clang: $(& 'C:\Program Files\LLVM\bin\clang.exe' --version | Select-Object -First 1)"
$root = "C:\ndbwin\tools\shiva-1.4.9"
cargo install --locked --git https://github.com/igumnoff/shiva --rev 2ef25a52e5f723a09231343a684d53831e097a94 --root $root cli *>> "C:\ndbwin\tc\cargo_shiva2.log"
Log "shiva exit $LASTEXITCODE"
Get-ChildItem "$root\bin" -ErrorAction SilentlyContinue | ForEach-Object { Log "bin: $($_.Name) $($_.Length)" }
Log "SHIVA DONE"
