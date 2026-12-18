# PHPWord 1.4.0 lane on the VM, rebuilt from results/edition_2612/docker/phpword/Dockerfile:
#  - PHP 8.4.28 (windows.php.net nts-Win32-vs17-x64 zip, sha256 c1f92805 as its sha256sum.txt lists; php.net builds no
#    Windows ARM64 PHP, so it runs under Windows' x64 emulation) with the extensions the Dockerfile adds, gd and zip
#    (dom, xml and json are built in, as in the php:8.4.28-cli image; mbstring is built into that image too)
#  - the extensions the php:8.4.28-cli image builds in that Windows ships as DLLs: mbstring, openssl, fileinfo, curl,
#    sodium, pdo_sqlite, sqlite3 (composer needs curl for tcpdf's requirement ext-curl)
#  - memory_limit = 4096M, as the image's conf.d/ndb.ini
#  - Composer 2.11.3 (sha256 04f8b003, getcomposer.org's .sha256sum), the same `composer require` pins:
#    phpoffice/phpword:1.4.0 dompdf/dompdf:3.1.6 mpdf/mpdf:8.3.2 tecnickcom/tcpdf:6.11.4. The Mac image's composer.lock was
#    not kept, so transitive packages resolve today; composer.lock and versions.txt here record them.
$ErrorActionPreference = "Stop"; $ProgressPreference = "SilentlyContinue"
$S = "\\Mac\ndb\out\winword\winconv\dl"; $P = "C:\ndbwin\tools\php-8.4.28"; $A = "C:\ndbwin\tools\phpword-1.4.0"
function Check($f, $want) { $h = (Get-FileHash -Algorithm SHA256 $f).Hash.ToLower(); if ($h -ne $want) { throw "$f sha256 $h" } }
Check "$S\php-8.4.28-nts-Win32-vs17-x64.zip" "c1f9280588b7b6ad7b518969022f0b0175f106fab9d0639ad0e4ce7cd47ac1ed"
Check "$S\composer-2.11.3.phar" "04f8b003da4e3a2459056591fbfebd02b4dc3e5adeb158616b90cf55a65113ec"
if (-not (Test-Path "$P\php.exe")) { Expand-Archive -Force "$S\php-8.4.28-nts-Win32-vs17-x64.zip" $P }
@"
extension_dir = "$P\ext"
extension=gd
extension=zip
extension=mbstring
extension=openssl
extension=fileinfo
extension=curl
extension=sodium
extension=pdo_sqlite
extension=sqlite3
memory_limit = 4096M
"@ | Set-Content -Encoding ascii "$P\php.ini"
& "$P\php.exe" -v
& "$P\php.exe" -m | Select-String -Pattern '^(gd|zip|mbstring|dom|xml|json)$'
New-Item -ItemType Directory -Force $A | Out-Null
Copy-Item "$S\composer-2.11.3.phar" "$A\composer.phar" -Force
Copy-Item "\\Mac\ndb\scripts\winconv\phpword_convert_win.php" "$A\convert.php" -Force
Push-Location $A
# composer writes its progress to stderr, which PowerShell turns into an error under "Stop": native calls run under Continue
$ErrorActionPreference = "Continue"
$env:COMPOSER_HOME = "$A\.composer"
# Composer 2.11 refuses tcpdf 6.11.4 (advisory PKSA-2q83-1815-s24b, published after the Mac image was built). The pin
# is the Dockerfile's and the mpdf lane never loads tcpdf, so this one advisory id is ignored, by id, nothing else.
if ($true) {  # always: a failed require leaves its own composer.json behind
  '{"config":{"policy":{"advisories":{"ignore-id":["PKSA-2q83-1815-s24b"]}}}}' | Set-Content -Encoding ascii composer.json
}
& "$P\php.exe" composer.phar require --no-interaction --no-progress --prefer-dist --update-no-dev `
    phpoffice/phpword:1.4.0 dompdf/dompdf:3.1.6 mpdf/mpdf:8.3.2 tecnickcom/tcpdf:6.11.4 *> C:\ndbwin\tc\composer.log; Get-Content C:\ndbwin\tc\composer.log | Select-Object -Last 40
"composer exit $LASTEXITCODE"
if ($LASTEXITCODE -ne 0) { throw "composer require failed" }
& "$P\php.exe" composer.phar show --locked | Set-Content versions.txt
Get-Content versions.txt
Pop-Location
