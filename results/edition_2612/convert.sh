#!/bin/zsh
# Convert and score set convert_1000 with one DOCX→PDF lane (results/edition_2612/RUN.md).
#   results/edition_2612/convert.sh <lane>     (from the bench root)
# Every lane goes through `bench docx-to-pdf --origin list` (one --files-list per fixture),
# intent-to-treat over the 1000, Word's PDFs as the oracle. The report is
# results/docx_to_pdf_<lane>_set-convert_1000.json and its line is appended to
# results/converters.jsonl. Candidate PDFs stay in results/edition_2612/work/convert/<lane>/
# (git-ignored); the scorer's rasters are temporary.
set -u
lane=$1
E=results/edition_2612
B=$PWD/$E/bin
C=$B/cargo
F=()
for d in $(tail -n +2 results/sets/convert_1000.csv | cut -d, -f3); do F+=(--files-list $d); done
(( ${#F[@]} == 2000 )) || { echo "convert_1000 should give 1000 fixtures, got $(( ${#F[@]} / 2 ))"; exit 2; }
common=(--origin list ${F[@]} --json results/docx_to_pdf_${lane}_set-convert_1000.json
        --work-dir $E/work/convert/$lane --jobs 12 --convert-workers 8)
log=$E/logs/convert_$lane.log
echo "$lane start $(date -u +%FT%TZ)" | tee -a $log
case $lane in
  jubarte-0.21.0)          uv run bench docx-to-pdf --converter $B/jubarte-0.21.0/jubarte ${common[@]} ;;
  docxide-pdf-0.23.0)      uv run bench docx-to-pdf --tool docxide-pdf --converter $C/docxide-pdf-0.23.0/bin/docxide-pdf ${common[@]} ;;
  rdocx-0.17.0)            uv run bench docx-to-pdf --tool rdocx --converter $C/rdocx-cli-0.17.0/bin/rdocx ${common[@]} ;;
  dxpdf-0.8.1)             uv run bench docx-to-pdf --tool dxpdf --converter $C/dxpdf-0.8.1/bin/dxpdf ${common[@]} ;;
  doxx-0.1.4)              uv run bench docx-to-pdf --tool doxx --converter $C/doxx-0.1.4/bin/doxx ${common[@]} ;;
  office2pdf-0.11.1)       uv run bench docx-to-pdf --tool office2pdf --converter $C/office2pdf-cli-0.11.1/bin/office2pdf ${common[@]} ;;
  libreoffice_convert_rust-0.1.0)
                           uv run bench docx-to-pdf --tool libreoffice_convert_rust --converter $C/libreoffice_convert_rust-0.1.0/bin/libreoffice_convert ${common[@]} ;;
  pdfitdown-4.2.0)         PATH=$C/office2pdf-cli-0.11.1/bin:$PATH uv run bench docx-to-pdf --tool pdfitdown --converter $B/pdfitdown-4.2.0/bin/pdfitdown ${common[@]} ;;
  docxodus-17.1.0)         uv run bench docx-to-pdf --tool docxodus --converter $B/docxodus-export-17.1.0/node_modules/.bin/docxodus ${common[@]} ;;
  pymupdf-pro-1.28.2)      uv run bench docx-to-pdf --tool pymupdf-pro ${common[@]} ;;
  *) echo "unknown lane $lane" >&2; exit 2 ;;
esac 2>&1 | grep -v -E "DeprecationWarning|swigvarlink|Swig" >> $log
rc=${pipestatus[1]}
echo "$lane exit $rc $(date -u +%FT%TZ)" | tee -a $log
exit $rc
