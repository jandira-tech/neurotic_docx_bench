#!/bin/zsh
# ibisOffice ${IBIS_VER:-0.8.10} (github.com/ibisjp/ibis-office; IBIS_VER picks the installed release, default 0.8.10) headless export of one DOCX, as docs/cli-options.md shows:
#   ibisOffice --export pdf --out-dir <dir> <file>        (defaults: vector PDF)
# It names the PDF after the input inside --out-dir, so it exports into a fresh folder and moves the PDF to <out>.
#   ibisoffice_one.sh <in.docx> <out.pdf>
set -eu
X=${0:A:h}/bin/ibisoffice-${IBIS_VER:-0.8.10}/app/ibisOffice.app/Contents/MacOS/ibisOffice
d=$(mktemp -d)
trap "rm -rf $d" EXIT
$X --export pdf --out-dir $d $1
mv $d/${1:t:r}.pdf $2
