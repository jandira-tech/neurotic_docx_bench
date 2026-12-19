#!/bin/zsh
# Stirling-PDF 3.5.0 (docker stirlingtools/stirling-pdf:3.5.0-fat): one DOCX -> PDF through its documented API route
# POST /api/v1/convert/file/pdf (form field fileInput, no other options exist). Since 3.5.0 that route runs
# "Stirling Office Convert" 0.5.0 (in-process Java, MIT) -- LibreOffice 26.2.6.3 is still in the image but no
# longer used for Office -> PDF. Usage: stirling_one.sh <in.docx> <out.pdf>
# The server is started by convert.sh (container ndb-stirling, --network none, login disabled). The container has
# no published port, so the document goes in on stdin of `docker exec` and curl runs inside the container against
# localhost:8080; the PDF comes back on stdout. The input is saved under a plain name (document.docx) first so
# curl's form syntax never sees the corpus path.
set -e
t=$(mktemp -d); trap 'rm -rf $t' EXIT
docker exec -i ndb-stirling sh -c '
  d=$(mktemp -d); trap "rm -rf $d" EXIT
  cat > $d/document.docx
  code=$(curl -s -o $d/out.pdf -w "%{http_code}" --max-time 320 -F "fileInput=@$d/document.docx" \
    http://localhost:8080/api/v1/convert/file/pdf)
  if [ "$code" != 200 ]; then echo "stirling-pdf HTTP $code: $(head -c 300 $d/out.pdf)" >&2; exit 1; fi
  cat $d/out.pdf' < "$1" > $t/out.pdf
head -c 5 $t/out.pdf | grep -q '%PDF-' || { echo "stirling-pdf: response is not a PDF" >&2; exit 1; }
mv $t/out.pdf "$2"
