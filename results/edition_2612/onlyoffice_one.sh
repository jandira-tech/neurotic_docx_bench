#!/bin/zsh
# ONLYOFFICE Docs Community Edition (docker onlyoffice/documentserver:10.0.0.1) and its fork Euro-Office DocumentServer:
# one DOCX -> PDF through the documented Conversion API, POST /converter with {"async": false, "filetype": "docx",
# "outputtype": "pdf", "key", "title", "url"} and no other options (api.onlyoffice.com, Docs API > Conversion API).
# Usage: OO_CONTAINER=<name> onlyoffice_one.sh <in.docx> <out.pdf>
# The server is started by convert.sh (--network none, JWT off, private addresses allowed so the converter may
# fetch from loopback). The Conversion API takes a document URL, not an upload, so the document goes in on stdin of
# `docker exec`, is saved under a plain name in the directory a loopback http.server (started by convert.sh on
# 127.0.0.1:8765 inside the container) serves, and curl asks localhost/converter; the PDF comes back on stdout.
set -e
c=${OO_CONTAINER:?set OO_CONTAINER}
t=$(mktemp -d); trap 'rm -rf $t' EXIT
docker exec -i $c sh -c '
  id=$(head -c 12 /dev/urandom | od -An -tx1 | tr -d " \n"); d=/srv/ndb/$id
  mkdir -p $d; trap "rm -rf $d" EXIT
  cat > $d/document.docx
  r=$(curl -s --max-time 320 -H "Content-Type: application/json" -H "Accept: application/json" \
    -d "{\"async\":false,\"filetype\":\"docx\",\"key\":\"$id\",\"outputtype\":\"pdf\",\"title\":\"document.docx\",\"url\":\"http://127.0.0.1:8765/$id/document.docx\"}" \
    http://localhost/converter)
  u=$(printf "%s" "$r" | python3 -c "import json,sys; d=json.load(sys.stdin); print(d[\"fileUrl\"] if d.get(\"endConvert\") and d.get(\"fileUrl\") else \"\")" 2>/dev/null)
  if [ -z "$u" ]; then echo "converter: $(printf "%s" "$r" | head -c 300)" >&2; exit 1; fi
  curl -sf --max-time 60 "$u"' < "$1" > $t/out.pdf
head -c 5 $t/out.pdf | grep -q '%PDF-' || { echo "$c: response is not a PDF" >&2; exit 1; }
mv $t/out.pdf "$2"
