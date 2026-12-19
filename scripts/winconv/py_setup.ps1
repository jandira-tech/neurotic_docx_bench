# Python lanes on the VM (docs/WINCONVERT.md): each venv of results/edition_2612/bin recreated under
# C:\ndbwin\root with CPython 3.14 and the Mac venv's exact pins (scripts/winconv/req/<name>.txt, from uv pip freeze);
# pymupdf-pro from its own uv.lock (src/neurotic_docx_bench/utils/pymupdf-pro), as on the Mac.
# PyMuPDF publishes no Windows ARM64 wheel (its sdist needs a full MSVC MuPDF build), so the venvs that need it
# (docboss, pymupdf-pro) use the x64 CPython 3.14 under Windows' x64 emulation, like the x64 f-office/weavon releases.
$ErrorActionPreference = "Continue"; $ProgressPreference = "SilentlyContinue"
$uv = "C:\Users\arthrod\.local\bin\uv.exe"; $B = "C:\ndbwin\root\results\edition_2612\bin"; $log = "C:\ndbwin\tc\py_setup.log"
function Log($m) { "$(Get-Date -Format s) $m" | Tee-Object -Append $log }
$X64 = "cpython-3.14-windows-x86_64-none"
# docboss is a maturin (Rust) package with no Windows wheel: maturin must find the pinned toolchain (cargo_build.ps1's
# rustup, with the x86_64-pc-windows-msvc std added for this x64 venv), or it fetches a bare temporary Rust whose
# x64 build fails at `can't find crate for core` (seen 2026-12-14).
$env:RUSTUP_HOME = "C:\ndbwin\tc\rustup"; $env:CARGO_HOME = "C:\ndbwin\tc\cargo"; $env:PATH = "C:\ndbwin\tc\cargo\bin;$env:PATH"
# On this ARM64 host an x64 target is a cross build for PyO3, which then links python3.lib only from
# PYO3_CROSS_LIB_DIR: without it docboss failed with LNK1181 "cannot open input file 'python3.lib'" (2026-12-15).
$x64py = & $uv python find $X64
$env:PYO3_CROSS_LIB_DIR = Join-Path (Split-Path $x64py) "libs"; $env:PYO3_CROSS_PYTHON_VERSION = "3.14"
$venvs = [ordered]@{ "docboss-0.3.0" = $X64; "jubarte-py-0.21.0" = "3.14"; "pdfitdown-4.2.0" = "3.14" }
$mods = @{ "docboss-0.3.0" = "docboss"; "jubarte-py-0.21.0" = "jubarte"; "pdfitdown-4.2.0" = "pdfitdown" }
foreach ($n in $venvs.Keys) {
  if (Test-Path "$B\$n\Scripts\python.exe") {
    & "$B\$n\Scripts\python.exe" -c "import $($mods[$n])" 2>$null
    if ($LASTEXITCODE -eq 0) { Log "$n already installed (import $($mods[$n]) ok)"; continue }
  }
  Remove-Item -Recurse -Force "$B\$n" -ErrorAction SilentlyContinue
  & $uv venv -q --python $venvs[$n] "$B\$n" *>> "C:\ndbwin\tc\py_$n.log"
  & $uv pip install -q --python "$B\$n\Scripts\python.exe" -r "\\Mac\ndb\scripts\winconv\req\$n.txt" *>> "C:\ndbwin\tc\py_$n.log"
  $rc = $LASTEXITCODE
  Log "$n ($($venvs[$n])) exit $rc"
}
if ($env:NDB_PY_ONLY_VENVS) { Log "PY DONE (venvs only)"; exit 0 }
$P = "C:\ndbwin\tools\pymupdf-pro"; New-Item -ItemType Directory -Force $P | Out-Null
Copy-Item "\\Mac\ndb\src\neurotic_docx_bench\utils\pymupdf-pro\pyproject.toml", "\\Mac\ndb\src\neurotic_docx_bench\utils\pymupdf-pro\uv.lock", "\\Mac\ndb\src\neurotic_docx_bench\utils\pymupdf-pro\convert.py" $P
Remove-Item -Recurse -Force "$P\.venv" -ErrorAction SilentlyContinue
& $uv sync --frozen --project $P --python $X64 *>> "C:\ndbwin\tc\py_pymupdf-pro.log"
Log "pymupdf-pro ($X64) exit $LASTEXITCODE"
Log "PY DONE"
