#!/bin/zsh
# ConvertX 0.20.0 (docker c4illin/convertx:v0.20.0, LibreOffice 26.8.1.1): one DOCX -> PDF through the product's own
# web interface, the same three requests its page sends: GET / (anonymous session + job cookie, ALLOW_UNAUTHENTICATED),
# POST /upload (multipart field "file"), POST /convert (form convert_to=pdf,libreoffice, file_names=["document.docx"]),
# then POST /progress/<job> until the file's row says Done and GET /download/<user>/<job>/document.pdf.
# ConvertX's LibreOffice converter runs `soffice --headless --convert-to pdf <file>` (src/converters/libreoffice.ts).
# Usage: convertx_one.sh <in.docx> <out.pdf>. The server is started by convert.sh (container ndb-convertx,
# --network none); curl runs inside the container against localhost:3000, the document goes in on stdin and the PDF
# comes back on stdout. The input is saved under a plain name (document.docx) so no corpus path reaches a form.
# ConvertX has no conversion timeout of its own: if the 320 s budget runs out, the soffice it started is killed so
# the next document does not queue behind it (the lane runs one document at a time).
set -e
t=$(mktemp -d); trap 'rm -rf $t' EXIT
rc=0; docker exec -i ndb-convertx sh -c '
  d=$(mktemp -d); trap "rm -rf $d" EXIT; c=$d/cookies; u=http://localhost:3000
  cat > $d/document.docx
  curl -s -c $c -b $c -o /dev/null $u/
  job=$(awk "\$6==\"jobId\"{print \$7}" $c)
  [ -n "$job" ] || { echo "convertx: no job cookie" >&2; exit 1; }
  curl -s -f -c $c -b $c -o /dev/null -F "file=@$d/document.docx" $u/upload || { echo "convertx: upload failed" >&2; exit 1; }
  code=$(curl -s -c $c -b $c -o /dev/null -w "%{http_code}" --data-urlencode "convert_to=pdf,libreoffice" \
    --data-urlencode "file_names=[\"document.docx\"]" $u/convert)
  [ "$code" = 302 ] || { echo "convertx: /convert HTTP $code" >&2; exit 1; }
  end=$(( $(date +%s) + 320 ))
  while :; do
    curl -s -c $c -b $c -X POST $u/progress/$job > $d/p.html
    grep -q "<td[^>]*>document.pdf</td>" $d/p.html && break
    [ $(date +%s) -lt $end ] || { echo "convertx: no result after 320 s" >&2; exit 3; }
    sleep 0.3
  done
  status=$(grep -o "<td>[^<]*</td>" $d/p.html | head -1 | sed "s/<[^>]*>//g")
  [ "$status" = Done ] || { echo "convertx status: $status" >&2; exit 1; }
  href=$(grep -o "href=\"[^\"]*/download/[^\"]*\"" $d/p.html | head -1 | sed "s/^href=\"//; s/\"$//")
  code=$(curl -s -c $c -b $c -o $d/out.pdf -w "%{http_code}" "$u$href")
  [ "$code" = 200 ] || { echo "convertx download HTTP $code: $(head -c 300 $d/out.pdf)" >&2; exit 1; }
  user=$(echo "$href" | cut -d/ -f3); [ -n "$user" ] && rm -rf "/app/data/uploads/$user" "/app/data/output/$user"
  cat $d/out.pdf' < "$1" > $t/out.pdf || rc=$?
if [[ $rc != 0 ]]; then [[ $rc == 3 ]] && docker exec ndb-convertx pkill -9 -f soffice >/dev/null 2>&1; exit 1; fi
head -c 5 $t/out.pdf | grep -q '%PDF-' || { echo "convertx: download is not a PDF" >&2; exit 1; }
mv $t/out.pdf "$2"
