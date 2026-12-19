#!/bin/zsh
# PHPWord 1.4.0 (github.com/PHPOffice/PHPWord): one DOCX -> PDF as docs/usage/writers.md shows: Settings::setPdfRenderer,
# IOFactory::load, IOFactory::createWriter($phpWord, 'PDF')->save (docker/phpword/convert.php, renderer options at
# PHPWord's defaults). Usage: phpword_one.sh <dompdf|mpdf|tcpdf> <in.docx> <out.pdf>
# Runs in the long-lived container ndb-phpword (image ndb/phpword:1.4.0, --network none) that convert.sh starts with the
# corpus mounted read-only at its own path and work/convert/phpword-stage mounted at /out; the PDF is written there
# under a fresh name and moved to <out>.
set -eu
s=${0:A:h}/work/convert/phpword-stage
n=$(uuidgen).pdf
trap "rm -f $s/$n" EXIT
docker exec ndb-phpword php /app/convert.php $1 ${2:A} /out/$n
[[ -s $s/$n ]] || { echo "phpword: no PDF written" >&2; exit 1; }
mv $s/$n $3
