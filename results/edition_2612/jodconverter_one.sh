#!/bin/zsh
# jodconverter-cli 5.1.1 (GitHub release, docker image ndb/jodconverter:5.1.1 from docker/jodconverter/Dockerfile,
# Debian trixie LibreOffice 26.8.3.1): one DOCX -> PDF exactly as its README shows,
#   jodconverter-cli document.docx document.pdf
# with one documented option: -t 300 raises its per-conversion limit from the 120 s default to the bench's 300 s
# budget. The CLI starts its own LibreOffice on port 2002 and kills any office already on that port (its default
# --existing-process-action), so the lane runs one document at a time. Usage: jodconverter_one.sh <in.docx> <out.pdf>
# The container (ndb-jodconverter, --network none) is started by convert.sh; the document goes in on stdin and the PDF
# comes back on stdout (the CLI's own log goes to stderr).
set -e
t=$(mktemp -d); trap 'rm -rf $t' EXIT
docker exec -i ndb-jodconverter sh -c '
  d=$(mktemp -d); trap "rm -rf $d" EXIT
  cat > $d/document.docx
  jodconverter-cli -t 300 $d/document.docx $d/document.pdf >&2 || exit 1
  [ -s $d/document.pdf ] || { echo "jodconverter: no PDF written" >&2; exit 1; }
  cat $d/document.pdf' < "$1" > $t/out.pdf
head -c 5 $t/out.pdf | grep -q '%PDF-' || { echo "jodconverter: output is not a PDF" >&2; exit 1; }
mv $t/out.pdf "$2"
