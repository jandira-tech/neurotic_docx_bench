#!/bin/zsh
# Carbone 5.18.0 Community Edition (docker carbone/carbone-ee:full-5.18.0-L26.2-O9.0-C156, no licence): one DOCX ->
# PDF through its documented HTTP API, POST /render/template?download=true with the DOCX as a base64 "template",
# "data": {} and "convertTo": "pdf" -- the call Carbone's README and its own document-converter-benchmark
# (carbone-converter.js) use for plain conversion. Converter: $3 = L (LibreOffice 26.2, Carbone's build, the
# documented default), I (Carbone ICE, Carbone's own engine) or O (OnlyOffice 9.0). Usage: carbone_one.sh <in.docx> <out.pdf> [L|I|O]
# The server is started by convert.sh: container ndb-carbone on the internal-only docker network ndb-carbone-net (no
# route out; an internal network cannot publish ports), plus a client container ndb-carbone-client on the same
# network that has curl (the Carbone image has none). The document goes in on stdin, the PDF comes back on stdout.
set -e
conv=${3:-L}
[[ $conv == (L|I|O) ]] || { echo "carbone_one.sh: converter must be L, I or O" >&2; exit 2; }
t=$(mktemp -d); trap 'rm -rf $t' EXIT
docker exec -i -e CONV=$conv ndb-carbone-client sh -c '
  d=$(mktemp -d); trap "rm -rf $d" EXIT
  cat > $d/document.docx
  { printf "{\"data\":{},\"convertTo\":\"pdf\",\"converter\":\"%s\",\"template\":\"data:application/vnd.openxmlformats-officedocument.wordprocessingml.document;base64," "$CONV"
    base64 -w0 $d/document.docx; printf "\"}"; } > $d/body.json
  code=$(curl -s -o $d/out.pdf -w "%{http_code}" --max-time 320 -H "Content-Type: application/json" \
    --data-binary @$d/body.json "http://ndb-carbone:4000/render/template?download=true")
  if [ "$code" != 200 ]; then echo "carbone HTTP $code: $(head -c 300 $d/out.pdf)" >&2; exit 1; fi
  cat $d/out.pdf' < "$1" > $t/out.pdf
head -c 5 $t/out.pdf | grep -q '%PDF-' || { echo "carbone: response is not a PDF: $(head -c 300 $t/out.pdf)" >&2; exit 1; }
mv $t/out.pdf "$2"
