# The Python that drives the Playwright lanes on the VM (doc-ops-mcp, the browser editors): CPython 3.14 with
# playwright 1.61.0, the version in the Mac's .venv; it drives Playwright 1.64.1's Chromium by executable_path, as on the Mac.
$ErrorActionPreference = "Continue"; $ProgressPreference = "SilentlyContinue"
$uv = "C:\Users\arthrod\.local\bin\uv.exe"; $V = "C:\ndbwin\tools\lanes-py"
if (-not (Test-Path "$V\Scripts\python.exe")) { & $uv venv -q --python 3.14 $V }
& $uv pip install -q --python "$V\Scripts\python.exe" "playwright==1.61.0"
"lanes-py exit $LASTEXITCODE"
& "$V\Scripts\python.exe" -c "import importlib.metadata as m, platform; print('playwright', m.version('playwright'), platform.machine())"
