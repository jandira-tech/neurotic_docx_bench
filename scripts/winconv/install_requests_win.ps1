# The 2026-12-16 maintainer requests (docs/REQUESTS_20261216.md) on the VM, beside the older versions (nothing replaced):
# release assets checked against GitHub's recorded sha256, the Rust CLIs built with cargo_build.ps1's pinned toolchain,
# docx4j 17.3.9's lane jars copied from the Mac (bytecode), PyMuPDF Office 2.2 in an x64 venv with the Mac venv's pins.
$ErrorActionPreference = "Continue"; $ProgressPreference = "SilentlyContinue"
$T = "C:\ndbwin\tools"; $dl = "C:\ndbwin\tc\dl"; $log = "C:\ndbwin\tc\install_requests.log"
function Log($m) { "$(Get-Date -Format s) $m" | Tee-Object -Append $log }
$assets = @(
 @("weavon-0.3.1", "https://github.com/weavon/weavon/releases/download/v0.3.1/weavon-v0.3.1-x86_64-pc-windows-msvc.zip", "cb9502f9d928cff9c946f84203c508c08a7b5a6a25e6d35936691f5b72c73710"),
 @("ibisoffice-0.8.12", "https://github.com/ibisjp/ibis-office/releases/download/v0.8.12/ibisOffice-0.8.12-Windows-arm64.zip", "24b2c78bca391bed504c65a157cc8c1580cf299687fd091b2ce8100263b57abb"),
 @("genoffice-0.14.953", "https://github.com/genspark-ai/genoffice/releases/download/v0.14.953/GenOfficeSetup-v0.14.953-arm64.exe", "cfe6f4226e31c4decf2d9f6b0bbc86a95b555e6b8def0c13c6d40651d6beac66")
)
foreach ($a in $assets) {
  $name, $url, $sha = $a
  $file = "$dl\" + [IO.Path]::GetFileName([Uri]::UnescapeDataString($url))
  if (-not (Test-Path $file)) { Invoke-WebRequest -UseBasicParsing $url -OutFile $file }
  $h = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
  if ($h -ne $sha) { Remove-Item $file; Log "$name sha256 $h != $sha"; continue }
  $dest = "$T\$name"
  # an installer that aborts (GenOffice's exits 2 while another GenOffice runs) leaves no app: only a dest with files counts
  if ((Test-Path $dest) -and @(Get-ChildItem $dest -Recurse -File -EA SilentlyContinue).Count -gt 5) { Log "$name already installed"; continue }
  if ($file.EndsWith(".zip")) { Expand-Archive $file $dest }
  else { $p = Start-Process $file -ArgumentList "/S", "/D=$dest" -Wait -PassThru; Log "$name installer exit $($p.ExitCode)" }
  Log "$name ok ($sha)"
}
$env:RUSTUP_HOME = "C:\ndbwin\tc\rustup"; $env:CARGO_HOME = "C:\ndbwin\tc\cargo"
$env:PATH = "$env:CARGO_HOME\bin;C:\Program Files\LLVM\bin;$env:PATH"
foreach ($c in @(@("docxide-pdf","0.23.2"), @("rdocx-cli","0.18.0"))) {
  $root = "$T\cargo\$($c[0])-$($c[1])"
  if (Test-Path "$root\bin") { Log "$($c[0]) $($c[1]) already built"; continue }
  Log "building $($c[0]) $($c[1])"
  cargo install --locked --root $root $c[0] --version $c[1] *>> "C:\ndbwin\tc\cargo_$($c[0])-$($c[1]).log"
  Log "$($c[0]) $($c[1]) exit $LASTEXITCODE"
}
$S = "\\Mac\ndb\results\edition_2612"; $E = "C:\ndbwin\root\results\edition_2612"
if (-not (Test-Path "$E\docx4j-17.3.9\target")) { New-Item -ItemType Directory -Force "$E\docx4j-17.3.9" | Out-Null; Copy-Item -Recurse "$S\docx4j-17.3.9\target" "$E\docx4j-17.3.9\target" }
Log "docx4j-17.3.9 jars: $((Get-ChildItem -Recurse "$E\docx4j-17.3.9\target" -Filter *.jar).Count)"
# the configured lane's jars (plutext/docx4j#709): 17.3.9 plus docx4j-export-fo-fonts-theme2023, built on the Mac
if (-not (Test-Path "$E\docx4j-17.3.9-configured\target")) { New-Item -ItemType Directory -Force "$E\docx4j-17.3.9-configured" | Out-Null; Copy-Item -Recurse "$S\docx4j-17.3.9-configured\target" "$E\docx4j-17.3.9-configured\target" }
Log "docx4j-17.3.9-configured jars: $((Get-ChildItem -Recurse "$E\docx4j-17.3.9-configured\target" -Filter *.jar).Count)"
Copy-Item "$S\pymupdf_office_one.py" "$E\pymupdf_office_one.py" -Force
Copy-Item "\\Mac\ndb\scripts\winconv\ibisoffice_one_win.py" "$E\ibisoffice_one_win.py" -Force
$uv = "C:\Users\arthrod\.local\bin\uv.exe"; $V = "$E\bin\pymupdf-office-2.2"
if (-not (Test-Path "$V\Scripts\python.exe")) {
  & $uv venv --python cpython-3.14-windows-x86_64-none $V *>> "C:\ndbwin\tc\py_pymupdf-office.log"
  & $uv pip install --python "$V\Scripts\python.exe" -r "\\Mac\ndb\scripts\winconv\req\pymupdf-office-2.2-win.txt" *>> "C:\ndbwin\tc\py_pymupdf-office.log"
  Log "pymupdf-office-2.2 pip exit $LASTEXITCODE"
}
foreach ($x in "$T\weavon-0.3.1", "$T\ibisoffice-0.8.12", "$T\genoffice-0.14.953", "$T\cargo\docxide-pdf-0.23.2\bin", "$T\cargo\rdocx-cli-0.18.0\bin", "$V\Scripts") {
  Log "$x : $((Get-ChildItem -Recurse $x -Filter *.exe -EA SilentlyContinue | Select-Object -First 3 | ForEach-Object { $_.FullName }) -join ', ')"
}
Log "DONE"
