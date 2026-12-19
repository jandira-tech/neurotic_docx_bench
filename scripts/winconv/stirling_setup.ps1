# Stirling-PDF 3.5.0 on the VM: app.jar and lib\ exactly as in the Mac lane's image stirlingtools/stirling-pdf:3.5.0-fat
# (sha256:a1e32cc6...), copied out with docker cp into out\winword\winconv\dl\stirling-pdf-3.5.0 with SHA256SUMS.txt;
# every jar is checked against that list here. docs/WINCONVERT.md.
$ErrorActionPreference = "Stop"
$S = "\\Mac\ndb\out\winword\winconv\dl\stirling-pdf-3.5.0"; $D = "C:\ndbwin\tools\stirling-pdf-3.5.0"
Remove-Item -Recurse -Force $D -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Force "$D\lib" | Out-Null
Copy-Item "$S\app.jar" $D; Copy-Item "$S\lib\*" "$D\lib"
$bad = 0
foreach ($line in Get-Content "$S\SHA256SUMS.txt") {
  $h, $f = $line -split '\s+', 2
  if ((Get-FileHash -Algorithm SHA256 (Join-Path $D $f)).Hash.ToLower() -ne $h) { "MISMATCH $f"; $bad++ }
}
"stirling jars checked, mismatches: $bad"
