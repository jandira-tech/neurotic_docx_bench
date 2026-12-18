#!/bin/zsh
# The maintainers' requested versions (docs/REQUESTS_20261216.md), each a new lane beside the old one; nothing old is
# rerun or replaced. Two streams, matching convert.sh's two slots; both gotenberg lanes share the ndb-gotenberg
# container and port 3130, so they sit in the same stream. Each lane is skipped if its report already exists.
cd /Users/arthrod/_projects/neurotic_docx_bench
E=results/edition_2612
run() { for l in "$@"; do
  [[ -f $E/results/docx_to_pdf_${l}_set-convert_1000.json ]] && { echo "$l done already"; continue; }
  echo "$l queued $(date -u +%FT%TZ)"; $E/convert.sh $l; echo "$l exit $? $(date -u +%FT%TZ)"; done; }
run rdocx-0.18.0-sysfonts docxide-pdf-0.23.2-fonts genoffice-0.14.953 weavon-0.3.1 ibisoffice-0.8.12 pymupdf-office-2.2 > $E/logs/queue_requests_A.log 2>&1 &
run rdocx-0.18.0-sysfonts-markup docxide-pdf-0.23.2-fonts-markup weavon-0.3.1-mcp docx4j-17.3.9 gotenberg-9.15.0 gotenberg-9.15.0-markup > $E/logs/queue_requests_B.log 2>&1 &
wait
