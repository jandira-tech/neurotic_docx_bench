#!/bin/zsh
# gotenberg 9.11.1 (docker gotenberg/gotenberg:9.11.1, LibreOffice 26.8.3.1): one DOCX -> PDF through its
# documented route POST /forms/libreoffice/convert. Usage: gotenberg_one.sh <in.docx> <out.pdf> [field=value ...]
# Extra arguments are documented form fields, sent with --form-string (none = the route's defaults).
# The server is started by convert.sh (container ndb-gotenberg on 127.0.0.1:3130). The input is copied to a plain
# file name first so curl's form syntax never sees the corpus path.
set -e
t=$(mktemp -d); trap 'rm -rf $t' EXIT
cp "$1" $t/document.docx
extra=(); for kv in "${@:3}"; do extra+=(--form-string "$kv"); done
code=$(curl -s -o $t/out.pdf -w '%{http_code}' --max-time 320 -F "files=@$t/document.docx" "${extra[@]}" http://127.0.0.1:3130/forms/libreoffice/convert)
if [[ $code != 200 ]]; then echo "gotenberg HTTP $code: $(head -c 300 $t/out.pdf)" >&2; exit 1; fi
mv $t/out.pdf "$2"
