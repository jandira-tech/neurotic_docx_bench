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
        --work-dir $E/work/convert/$lane --jobs 6 --convert-workers 6)
log=$E/logs/convert_$lane.log
# one run per lane: a lane started by hand is skipped by the queue while it runs (and scored after)
mkdir -p $E/work/convert
mkdir $E/work/convert/$lane.lock 2>/dev/null || { echo "$lane is running elsewhere; skipped"; exit 0; }
trap "rmdir $E/work/convert/$lane.lock" EXIT
echo "$lane start $(date -u +%FT%TZ)" | tee -a $log
builtin=(jubarte-0.21.0 docxide-pdf-0.23.0 rdocx-0.17.0 dxpdf-0.8.1 doxx-0.1.4 office2pdf-0.11.1
         libreoffice_convert_rust-0.1.0 pdfitdown-4.2.0 docxodus-17.1.0 pymupdf-pro-1.28.2)
(( ${builtin[(Ie)$lane]} )) || external=1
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
  *) ;;
esac 2>&1 | grep -v -E "DeprecationWarning|swigvarlink|Swig" >> $log
rc=${pipestatus[1]}
if (( ${external:-0} )); then
  # Lanes the bench cannot invoke itself: make the PDFs through the lane's own interface into
  # work/convert/<lane>/pdf (generate_failures.json / generate_timings.json beside it), then
  # score them with `bench docx-to-pdf --score-only` under the lane's registry label (a missing
  # PDF is a failure, 0 in the ITT figures).
  P=$E/work/convert/$lane/pdf
  WC=$B/wordcraft-0.19.1/wordcraft-cli-0.19.1-macos-universal/wordcraft-cli
  case $lane in
    soffice-26.8.3)  ver="LibreOffice 26.8.3"
      # scripts/convert_candidates.py, the bench's LibreOffice converter (render/soffice.py), into <out>/candidate
      mkdir -p $E/work/convert/$lane; tail -n +2 results/sets/convert_1000.csv | cut -d, -f3 > $E/work/convert/$lane/files.txt
      uv run python scripts/convert_candidates.py --engine soffice --out $E/work/convert/$lane --jobs 8 \
        --files-list $E/work/convert/$lane/files.txt >> $log 2>&1
      P=$E/work/convert/$lane/candidate ;;
    wordcraft-cli-0.19.1)  ver="wordcraft-cli 0.19.1"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 8 -- $WC convert {input} {out} --markup >> $log 2>&1 ;;
    jubarte-js-0.2.0)  ver="jubarte-js 0.2.0 (1b3a4614), Node library docxToPdf"
      node $E/jubarte_js.mjs convert pdf $lane >> $log 2>&1 ;;
    jubarte-js-0.2.0-browser)  ver="jubarte-js 0.2.0 (1b3a4614), browser build in Chromium"
      node $E/browser/run.mjs jubarte-js convert $lane engine=pdf >> $log 2>&1 ;;
    jubarte-js-0.2.0-mcp)  ver="jubarte-js 0.2.0 (1b3a4614), MCP docx_to_pdf"
      uv run python $E/mcp_client.py convert --lane $lane --tool docx_to_pdf --args '{"path":"{input}","output":"{out}"}' \
        -- node ../jubarte-first/bin/jubarte-js-mcp.js --root $PWD >> $log 2>&1 ;;
    jubarte-0.21.0-wasm-browser)  ver="jubarte-wasm 0.21.0 (npm), web target in Chromium"
      node $E/browser/run.mjs jubarte-wasm convert $lane >> $log 2>&1 ;;
    jubarte-0.21.0-wasm-node)  ver="jubarte-wasm 0.21.0 (npm), node target"
      node $E/jubarte_wasm_pdf.mjs $lane >> $log 2>&1 ;;
    jubarte-0.21.0-python)  ver="jubarte-docx 0.21.0 (PyPI), jubarte.docx_to_pdf"
      $B/jubarte-py-0.21.0/bin/python -P $E/jubarte_py_pdf.py $lane >> $log 2>&1 ;;
    jubarte-0.21.0-mcp-rust)  ver="jubarte 0.21.0 (jubarte mcp, docx_convert to pdf, revisions word)"
      .venv/bin/python $E/mcp_client.py convert --lane $lane --tool docx_convert --relative \
        --args '{"file":"{input}","out":"{out}","to":"pdf","revisions":"word"}' \
        -- $B/jubarte-mcp-0.21.0/jubarte mcp --root $PWD --quiet >> $log 2>&1 ;;
    jubarte-0.21.0-mcp-python)  ver="jubarte-docx[mcp] 0.21.0 (jubarte-mcp, docx_render pdf)"
      .venv/bin/python $E/mcp_python_pdf.py $lane >> $log 2>&1 ;;
    superdoc-editor-2.37.0|superdoc-editor-2.37.0-default|folio-react-0.42.8|docxodus-viewer-0.8.0|docxodus-viewer-0.8.0-default)
      # a web editor in Chromium printing its laid-out pages (editors/README.md); the runner resumes
      ver="$lane (browser editor, editors/README.md)"
      [[ $lane == *-default ]] || uv run python $E/editors/run_editor_lane.py $lane >> $log 2>&1 ;;
    moalhaddar-docx-to-pdf-b532f3a|docx2pdf-converter-2.1.1)
      # lanes_docx2pdf_tools.md: moalhaddar/docx-to-pdf (LibreOffice 7.4.7 in its pinned image), npm docx2pdf-converter
      [[ $lane == moalhaddar* ]] && ver="moalhaddar/docx-to-pdf b532f3a (image sha256:279d0b47, LibreOffice 7.4.7)" \
        || ver="docx2pdf-converter 2.1.1 (npm; macOS path: textutil)"
      uv run python $E/lanes_docx2pdf_tools.py run $lane >> $log 2>&1 ;;
    docx-editor-2.42.1|docx-editor-2.42.1-best-effort)
      # lanes_docx_editor.md: @docx-editor.dev/docx-to-pdf 2.42.1 exportPdf (defaults: strict; -best-effort unranked)
      [[ $lane == *best-effort ]] && { ver="@docx-editor.dev/docx-to-pdf 2.42.1 (fidelityPolicy best-effort)"; be=(--best-effort); } \
        || { ver="@docx-editor.dev/docx-to-pdf 2.42.1 (defaults: strict)"; be=(); }
      node $E/lanes_docx_editor.mjs convert ${be[@]} >> $log 2>&1 ;;
    ranuts-document-0.0.9)  # lanes_ranuts_document.md: its embed API's PDF export (OnlyOffice x2t in Chromium), image by digest
      ver="ranuts/document 0.0.9 (ghcr image sha256:fd71a0a4; OnlyOffice 2.5.565.0)"
      uv run python $E/lanes_ranuts_document.py convert >> $log 2>&1 ;;
    *) echo "unknown lane $lane" >&2; exit 2 ;;
  esac
  uv run bench docx-to-pdf --score-only --tool $lane --tool-version "$ver" --location-to-score $P \
    --origin list ${F[@]} --json results/docx_to_pdf_${lane}_set-convert_1000.json \
    --work-dir $E/work/convert/$lane/score --jobs 6 2>&1 | grep -v -E "DeprecationWarning|swigvarlink|Swig" >> $log
  rc=${pipestatus[1]}
fi
echo "$lane exit $rc $(date -u +%FT%TZ)" | tee -a $log
exit $rc
