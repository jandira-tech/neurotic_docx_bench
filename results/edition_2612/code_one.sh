#!/bin/zsh
# Collabora Online Development Edition (docker collabora/code, coolwsd and Collabora Office 26.04.6.2): one DOCX -> PDF
# through its documented conversion route POST /cool/convert-to/pdf with the file in form field `data`, no options
# (sdk.collaboraonline.com, "Conversion API"). Usage: code_one.sh <in.docx> <out.pdf>
# The server is started by convert.sh (container ndb-code, --network none, TLS off on its loopback port). The image
# ships no shell or curl, so requests go through the ndb-code-cli sidecar (docker/curl), which shares the server's
# network namespace and has no network of its own: the document goes in on stdin of `docker exec`, curl posts it to
# localhost:9980, the PDF comes back on stdout. The input is saved as document.docx so curl never sees the corpus path.
set -e
t=$(mktemp -d); trap 'rm -rf $t' EXIT
docker exec -i ndb-code-cli sh -c '
  d=$(mktemp -d); trap "rm -rf $d" EXIT
  cat > $d/document.docx
  code=$(curl -s -o $d/out.pdf -w "%{http_code}" --max-time 320 -F "data=@$d/document.docx" \
    http://localhost:9980/cool/convert-to/pdf)
  if [ "$code" != 200 ]; then echo "collabora HTTP $code: $(head -c 300 $d/out.pdf)" >&2; exit 1; fi
  cat $d/out.pdf' < "$1" > $t/out.pdf
head -c 5 $t/out.pdf | grep -q '%PDF-' || { echo "collabora: response is not a PDF" >&2; exit 1; }
mv $t/out.pdf "$2"
