# Windows release builds of the convert-lane tools (docs/WINCONVERT.md), each the same version as the Mac lane,
# checked against the sha256 GitHub records for the release asset. Installs under C:\ndbwin\tools\<name>.
$ErrorActionPreference = "Stop"; $ProgressPreference = "SilentlyContinue"
$T = "C:\ndbwin\tools"; $dl = "C:\ndbwin\tc\dl"; New-Item -ItemType Directory -Force $T, $dl | Out-Null
$assets = @(
 @("f-office-0.4.2", "https://github.com/osolmaz/f-office/releases/download/v0.4.2/foffice-v0.4.2-x86_64-pc-windows-msvc.zip", "1f88bd58377291af76965b78d8908acdaba173a7b00c60066575886232090fd1"),
 @("weavon-0.2.0", "https://github.com/weavon/weavon/releases/download/v0.2.0/weavon-v0.2.0-x86_64-pc-windows-msvc.zip", "8c90513a7afa66f3ac919afbbcf997f1da1b83e3e981dfba6e7bdf9eb86fa1ea"),
 @("weavon-0.3.0", "https://github.com/weavon/weavon/releases/download/v0.3.0/weavon-v0.3.0-x86_64-pc-windows-msvc.zip", "489b347f1c4f491e0e9ed57233ed7da7e370b9ecca9f497ec75b83f7fedd6361"),
 @("wordcraft-0.19.1", "https://github.com/storytold/wordcraft/releases/download/v0.19.1/wordcraft-0.19.1-windows-arm64-portable.zip", "279e1707f1ffdef26cde0dfd601e3566c618be012f551bc4075a417b4f55078d"),
 @("ibisoffice-0.8.10", "https://github.com/ibisjp/ibis-office/releases/download/v0.8.10/ibisOffice-0.8.10-Windows-arm64.zip", "f345bdd604a4701c65754f567f05e67bc18735af5e49a6c44b5fd35489284bcf"),
 @("genoffice-0.14.96", "https://github.com/genspark-ai/genoffice/releases/download/v0.14.96/GenOfficeSetup-v0.14.96-arm64.exe", "82d52567847231e3a7f8205a422debaa5d8ac8612d08720d6333370bafd97616"),
 @("pandoc-3.14", "https://github.com/jgm/pandoc/releases/download/3.14/pandoc-3.14-windows-x86_64.zip", "0144b96e8c7b023fd382ec5ef5bdc475e873f1019d6fa72502492df2c9a94a3b"),
 @("typst-0.15.1", "https://github.com/typst/typst/releases/download/v0.15.1/typst-aarch64-pc-windows-msvc.zip", "4ab28e1b71ec3184d38d580ab797f499b6770d952b6b19167be5cea5c2662e14"),
 @("tectonic-0.17.0", "https://github.com/tectonic-typesetting/tectonic/releases/download/tectonic%400.17.0/tectonic-0.17.0-x86_64-pc-windows-msvc.zip", "f61ce51f0b0ade1015b7de7ef368541c5424e9756ecbd0d7af97d6d48030845f"),
 @("weasyprint-70.0", "https://github.com/Kozea/WeasyPrint/releases/download/v70.0/weasyprint-windows-onedir.zip", "ab1151f210b4e6bb7aa7a79e91a67e8ddb760094c107bfda55241b6aaefe7d53"),
 @("office2pdf-0.11.1", "https://github.com/developer0hye/office2pdf/releases/download/v0.11.1/office2pdf-v0.11.1-x86_64-pc-windows-msvc.zip", "3a82aa6449c8c8411cec727d25f38bc885d11d9cf8cfde3df116f8c0388d3816"),
 @("edentext-0.16.0-vector", "https://github.com/stffnb/edentext/releases/download/v0.16.0/EdenText-Setup-0.16.0.exe", "9bbe6a28f97c3d38a848e1f4b629e4c9e82cbdbfddc6a2446fdc4c39acf15ea4")
)
foreach ($a in $assets) {
  $name, $url, $sha = $a
  $file = "$dl\" + [IO.Path]::GetFileName([Uri]::UnescapeDataString($url))
  if (-not (Test-Path $file)) { Invoke-WebRequest -UseBasicParsing $url -OutFile $file }
  $h = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
  if ($h -ne $sha) { Remove-Item $file; throw "$name sha256 $h != $sha" }
  $dest = "$T\$name"
  if (Test-Path $dest) { "$name already installed"; continue }
  if ($file.EndsWith(".zip")) { Expand-Archive $file $dest }
  else { $p = Start-Process $file -ArgumentList "/S", "/D=$dest" -Wait -PassThru; "$name installer exit $($p.ExitCode)" }
  "$name ok ($sha)"
}
