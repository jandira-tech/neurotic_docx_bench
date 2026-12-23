#!/bin/zsh
# Convert and score set convert_1000 with one DOCX→PDF lane (results/edition_2612/RUN.md).
#   results/edition_2612/convert.sh <lane>     (from the bench root)
# Every lane goes through `bench docx-to-pdf --origin list` (one --files-list per fixture),
# intent-to-treat over the 1000, Word's PDFs as the oracle. The report is
# results/docx_to_pdf_<lane>_set-convert_1000.json and its line is appended to
# results/converters.jsonl. Candidate PDFs stay in results/edition_2612/work/convert/<lane>/
# (git-ignored); the scorer's rasters are temporary.
set -u
# one math thread per scoring worker (7 workers x default thread pools pushed load past 90)
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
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
# at most ${CONVERT_MAX:-2} lanes at once (each scores with 7 jobs; three lanes froze the machine and Word):
# wait for a slot, then take the lane's lock under a short mutex
while true; do
  if mkdir $E/work/convert/.slot.mutex 2>/dev/null; then
    [[ -d $E/work/convert/$lane.lock ]] && { rmdir $E/work/convert/.slot.mutex; echo "$lane is running elsewhere; skipped"; exit 0; }
    running=($E/work/convert/*.lock(N/))
    if (( ${#running} < ${CONVERT_MAX:-2} )); then
      mkdir $E/work/convert/$lane.lock; rmdir $E/work/convert/.slot.mutex; break
    fi
    rmdir $E/work/convert/.slot.mutex
  fi
  sleep 60
done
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
    superdoc-editor-2.37.0|superdoc-editor-2.37.0-default|folio-react-0.42.8|docxodus-viewer-0.8.0|docxodus-viewer-0.8.0-default|docx-preview-0.4.1)
      # a web editor in Chromium printing its laid-out pages (editors/README.md); the runner resumes
      ver="$lane (browser editor, editors/README.md)"
      [[ $lane == *-default ]] || uv run python $E/editors/run_editor_lane.py $lane >> $log 2>&1 ;;
    moalhaddar-docx-to-pdf-b532f3a|docx2pdf-converter-2.1.1|docx2pdf-converter-2.1.1-linux)
      # lanes_docx2pdf_tools.md: moalhaddar/docx-to-pdf (LibreOffice 7.4.7 in its pinned image), npm docx2pdf-converter
      [[ $lane == moalhaddar* ]] && ver="moalhaddar/docx-to-pdf b532f3a (image sha256:279d0b47, LibreOffice 7.4.7)" \
        || ver="docx2pdf-converter 2.1.1 (npm; macOS path: textutil)"
      [[ $lane == *-linux ]] && ver="docx2pdf-converter 2.1.1 (npm; Linux path: unoconv, Debian bookworm LibreOffice 7.4.7)"
      uv run python $E/lanes_docx2pdf_tools.py run $lane >> $log 2>&1 ;;
    docx-editor-2.42.1|docx-editor-2.42.1-best-effort)
      # lanes_docx_editor.md: @docx-editor.dev/docx-to-pdf 2.42.1 exportPdf (defaults: strict; -best-effort unranked)
      [[ $lane == *best-effort ]] && { ver="@docx-editor.dev/docx-to-pdf 2.42.1 (fidelityPolicy best-effort)"; be=(--best-effort); } \
        || { ver="@docx-editor.dev/docx-to-pdf 2.42.1 (defaults: strict)"; be=(); }
      node $E/lanes_docx_editor.mjs convert ${be[@]} >> $log 2>&1 ;;
    ranuts-document-0.0.9)  # lanes_ranuts_document.md: its embed API's PDF export (OnlyOffice x2t in Chromium), image by digest
      ver="ranuts/document 0.0.9 (ghcr image sha256:fd71a0a4; OnlyOffice 2.5.565.0)"
      uv run python $E/lanes_ranuts_document.py convert >> $log 2>&1 ;;
    docboss-0.3.0)  # docboss_pdf.py: its page renderer at 144 dpi, pages packed 1:1 into a PDF (no text layer)
      ver="docboss 0.3.0 (PyPI wheel, render_pages scale 2, PNG pages in a PDF)"
      $B/docboss-0.3.0/bin/python -P $E/docboss_pdf.py $lane >> $log 2>&1 ;;
    rdocx-0.17.0-markup)  # the CLI's documented --revision-view tracked (default accepted); plain style
      ver="rdocx-cli 0.17.0 (crates.io), convert --to pdf --revision-view tracked"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 6 --timeout 300 -- \
        $C/rdocx-cli-0.17.0/bin/rdocx convert {input} --to pdf -o @OUT@ --revision-view tracked >> $log 2>&1 ;;
    docxide-pdf-0.23.0-markup)  # the CLI's documented --markup (Word's All Markup; default final text)
      ver="docxide-pdf 0.23.0 (crates.io), --markup"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 6 --timeout 300 -- \
        $C/docxide-pdf-0.23.0/bin/docxide-pdf --markup {input} @OUT@ >> $log 2>&1 ;;
    docxodus-17.1.0-docxodus-style)  # docxodus's own markup presentation (margin comments); --markup-mode needs
      # the Word presentation with balloons, so this style takes none (docxodus refuses it). Same fonts as docxodus-17.1.0.
      ver="docxodus 17.1.0 (@docxodus/export), --review-profile markup --markup-presentation docxodus --comments margin"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- \
        $B/docxodus-export-17.1.0/node_modules/.bin/docxodus convert {input} --to pdf --output {out} \
        --review-profile markup --markup-presentation docxodus --comments margin --timeout 180000 \
        --font-directory $HOME/.cache/neurotic-docx-bench/docxodus-fonts >> $log 2>&1 ;;
    minipdf-0.43.2)  # NuGet MiniPdf.Cli 0.43.2 (github.com/mini-software/MiniPdf), its README's `minipdf convert <in> -o <out>`, defaults
      ver="MiniPdf.Cli 0.43.2 (.NET 10 tool, defaults)"
      PATH=$HOME/.dotnet:$PATH DOTNET_ROOT=$HOME/.dotnet .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- \
        $B/minipdf-0.43.2/minipdf convert {input} -o @OUT@ >> $log 2>&1 ;;
    officeimo-3.6.2)  # NuGet OfficeIMO.Word.Pdf 3.6.2: its README's WordDocument.Load(path).SaveAsPdf(out), defaults
      # (officeimo-3.6.2/Program.cs, one long-lived .NET 10 process, 180 s per document)
      ver="OfficeIMO.Word.Pdf 3.6.2 (.NET 10, WordDocument.Load + SaveAsPdf, defaults)"
      mkdir -p $P; .venv/bin/python -c "import csv;[print(r['stem']+chr(9)+r['docx']) for r in csv.DictReader(open('results/sets/convert_1000.csv'))]" > $P/../list.tsv
      PATH=$HOME/.dotnet:$PATH DOTNET_ROOT=$HOME/.dotnet $B/officeimo-3.6.2/officeimo $P/../list.tsv $P $P/.. >> $log 2>&1 ;;
    calibre-9.19.0)  # github.com/kovidgoyal/calibre v9.19.0 notarized macOS dmg (sha256 207c80d8): the manual's `ebook-convert in.docx out.pdf`,
      # page size and margins from the document's first section (--custom-size, --pdf-page-margin-*), --docx-no-cover,
      # --disable-font-rescaling, --minimum-line-height 0 (calibre_one.py)
      ver="calibre 9.19.0 (ebook-convert, macOS app; document page setup, no cover/font rescaling/min line height)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 300 -- .venv/bin/python -I $E/calibre_one.py {input} @OUT@ >> $log 2>&1 ;;
    calibre-9.19.0-default)  # the same app, `ebook-convert in.docx out.pdf` with no options (calibre's own defaults), config kept in bin/
      ver="calibre 9.19.0 (ebook-convert, macOS app, defaults)"
      CALIBRE_CONFIG_DIRECTORY=$B/calibre-9.19.0/config .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 300 -- \
        $B/calibre-9.19.0/calibre.app/Contents/MacOS/ebook-convert {input} @OUT@ >> $log 2>&1 ;;
    phpword-1.4.0-mpdf)  # PHPOffice/PHPWord 1.4.0 (docker ndb/phpword:1.4.0, PHP 8.4.28, mpdf 8.3.2): docs/usage/writers.md's
      # Settings::setPdfRenderer(MPDF) + IOFactory::load + createWriter($phpWord, 'PDF')->save, defaults (docker/phpword/convert.php)
      ver="PHPWord 1.4.0 (docker, PHP 8.4.28, PDF writer via mPDF 8.3.2, defaults)"
      mkdir -p $E/work/convert/phpword-stage; docker rm -f ndb-phpword >/dev/null 2>&1
      docker run -d --name ndb-phpword --network none --cpus 2 -v $PWD/corpus:$PWD/corpus:ro -v $PWD/$E/work/convert/phpword-stage:/out ndb/phpword:1.4.0 sleep infinity >/dev/null
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 300 -- $E/phpword_one.sh mpdf {input} @OUT@ >> $log 2>&1
      docker rm -f ndb-phpword >/dev/null 2>&1 ;;
    shiva-1.4.9)  # github.com/igumnoff/shiva 1.4.9 (cli/ at 2ef25a52, the README's "Shiva CLI": `shiva <in> <out>`, no options)
      ver="shiva 1.4.9 (CLI from git 2ef25a52, typst PDF writer)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 300 -- $E/shiva_one.sh {input} @OUT@ >> $log 2>&1 ;;
    edentext-0.16.0)  # github.com/stffnb/edentext 0.16.0 (npm @edentext/app + @edentext/embed), README "Embedding": new EdenTextFrame(el,{ai:false});
      # ed.load(bytes,name); ed.export('pdf') (the editor's raster PDF, the embed API's only PDF), headless Chromium, localhost only
      ver="EdenText 0.16.0 (embed API, export('pdf') raster, headless Chromium)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 300 -- node $E/edentext_one.mjs {input} @OUT@ >> $log 2>&1 ;;
    edentext-0.16.0-vector)  # github.com/stffnb/edentext v0.16.0 desktop release (EdenText-0.16.0-arm64.dmg, sha256 1f4f124e): File > "Vector PDF (beta)"
      # (Chromium printToPDF of its print HTML), driven by Playwright _electron, hidden window, network off (edentext_vector_one.mjs)
      ver="EdenText 0.16.0 (desktop app, Vector PDF beta)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 300 -- node $E/edentext_vector_one.mjs {input} @OUT@ >> $log 2>&1 ;;
    vibeoffice-2026.11.22)  # github.com/tcchen2026/VibeOffice v2026.11.22-6657e9 (tag tarball, sha256 0030b340): README/docs/testing.md "plain HTML+JS,
      # serve public/"; Quire File > Open, File > Export to PDF (300-dpi page pictures + text layer), headless Chromium, localhost only
      ver="VibeOffice Quire v2026.11.22-6657e9 (web app, Export to PDF, headless Chromium)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 300 -- node $E/vibeoffice_one.mjs {input} @OUT@ >> $log 2>&1 ;;
    abiword-3.0.8)  # AbiWord's documented command-line conversion (abiword(1)): `abiword --to=pdf --to-name=<out> <in>`, defaults;
      # Alpine edge abiword-3.0.8-r0 + abiword-plugin-openxml in Docker (docker/abiword, image ndb-abiword:3.0.8), --network none
      ver="AbiWord 3.0.8 (Alpine edge package in Docker, --to=pdf)"
      $E/abiword_one.sh start
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 300 -- $E/abiword_one.sh {input} @OUT@ >> $log 2>&1
      $E/abiword_one.sh stop ;;
    calligra-26.08.3)  # calligraconverter (KDE/calligra extras/converter): `calligraconverter --batch --mimetype application/pdf <in> <out>`,
      # QT_QPA_PLATFORM=offscreen, no --print-* options; Alpine edge calligra-26.08.3-r0 in Docker (docker/calligra), --network none
      ver="Calligra 26.08.3 (Alpine edge package in Docker, calligraconverter to application/pdf)"
      $E/calligra_one.sh start
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 300 -- $E/calligra_one.sh {input} @OUT@ >> $log 2>&1
      $E/calligra_one.sh stop ;;
    stirling-pdf-3.5.0)  # README API route POST /api/v1/convert/file/pdf (form field fileInput, no options); since 3.5.0 this runs
      # Stirling Office Convert 0.5.0 (in-process Java), not the image's LibreOffice; login off (on by default since 3.5), no account,
      # no network; office-convert timeout 30 -> 5 min to match the bench budget (stirling_one.sh: curl inside the container)
      ver="Stirling-PDF 3.5.0 (docker 3.5.0-fat, Stirling Office Convert 0.5.0, /api/v1/convert/file/pdf defaults)"
      docker rm -f ndb-stirling >/dev/null 2>&1
      docker run -d --rm --name ndb-stirling --network none --cpus 2 -e SECURITY_ENABLELOGIN=false -e PROCESSEXECUTOR_TIMEOUTMINUTES_OFFICECONVERTTIMEOUTMINUTES=5 stirlingtools/stirling-pdf:3.5.0-fat >/dev/null
      until docker exec ndb-stirling curl -sf http://localhost:8080/api/v1/info/status >/dev/null 2>&1; do sleep 2; done
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 330 -- $E/stirling_one.sh {input} @OUT@ >> $log 2>&1
      docker rm -f ndb-stirling >/dev/null 2>&1 ;;
    convertx-0.20.0)  # the requests its own page sends (/upload, /convert convert_to=pdf,libreoffice, /progress, /download); anonymous
      # session via ALLOW_UNAUTHENTICATED (no account); one document at a time (soffice shares one profile); no network (convertx_one.sh)
      ver="ConvertX 0.20.0 (docker, LibreOffice 26.8.1.1, web flow upload -> convert pdf,libreoffice)"
      docker rm -f ndb-convertx >/dev/null 2>&1
      docker run -d --rm --name ndb-convertx --network none --cpus 2 -e ALLOW_UNAUTHENTICATED=true -e HTTP_ALLOWED=true c4illin/convertx:v0.20.0 >/dev/null
      until docker exec ndb-convertx curl -sf http://localhost:3000/healthcheck >/dev/null 2>&1; do sleep 2; done
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 1 --timeout 330 -- $E/convertx_one.sh {input} @OUT@ >> $log 2>&1
      docker rm -f ndb-convertx >/dev/null 2>&1 ;;
    onlyoffice-docs-10.0.0.1|euro-office-9.3.8)  # Conversion API POST /converter {async false, filetype docx, outputtype pdf, key,
      # title, url}, no other options (api.onlyoffice.com Docs API > Conversion API); JWT off and private addresses allowed so the
      # converter may fetch the document from a loopback http.server inside the container; no network, no account (onlyoffice_one.sh)
      case $lane in
        onlyoffice-docs-10.0.0.1) c=ndb-onlyoffice; img=onlyoffice/documentserver:10.0.0.1
          ver="ONLYOFFICE Docs Community 10.0.0.1 (docker onlyoffice/documentserver:10.0.0.1 sha256:ca17889f, Conversion API docx -> pdf defaults)";;
        *) c=ndb-eurooffice; img=ghcr.io/euro-office/documentserver@sha256:0f19cb676d48f85b826e199ac9e773ea12130f7d32bfc9a45e86aea320441b8a
          ver="Euro-Office DocumentServer 9.3.8 (docker ghcr.io/euro-office/documentserver sha256:0f19cb67, x2t 2.5.565.0, Conversion API docx -> pdf defaults)";;
      esac
      docker rm -f $c >/dev/null 2>&1
      docker run -d --rm --name $c --network none --cpus 2 -e JWT_ENABLED=false -e ALLOW_PRIVATE_IP_ADDRESS=true $img >/dev/null
      until docker exec $c curl -sf http://localhost/healthcheck >/dev/null 2>&1; do sleep 3; done
      docker exec -d $c sh -c 'mkdir -p /srv/ndb && cd /srv/ndb && exec python3 -m http.server 8765 --bind 127.0.0.1'
      sleep 2
      OO_CONTAINER=$c .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 330 -- $E/onlyoffice_one.sh {input} @OUT@ >> $log 2>&1
      docker rm -f $c >/dev/null 2>&1 ;;
    collabora-code-26.04.6.2)  # documented conversion route POST /cool/convert-to/pdf (form field data, no options); TLS off on
      # loopback; no network; the image has no shell or curl, so requests go through the ndb-code-cli sidecar (code_one.sh)
      ver="Collabora Online CODE 26.04.6.2 (docker collabora/code sha256:a2f5d4e8, Collabora Office 26.04.6.2, /cool/convert-to/pdf defaults)"
      docker rm -f ndb-code-cli ndb-code >/dev/null 2>&1
      docker run -d --rm --name ndb-code --network none --cpus 2 -e "extra_params=--o:ssl.enable=false" collabora/code@sha256:a2f5d4e88addd46033d8440f7a13b82f7e6fe444bf8c6b5a3eadc789f0b5342b >/dev/null
      docker run -d --rm --name ndb-code-cli --network container:ndb-code --entrypoint sleep ndb-curl:1 infinity >/dev/null
      until docker exec ndb-code-cli curl -sf http://localhost:9980/hosting/discovery >/dev/null 2>&1; do sleep 3; done
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 2 --timeout 330 -- $E/code_one.sh {input} @OUT@ >> $log 2>&1
      docker rm -f ndb-code-cli ndb-code >/dev/null 2>&1 ;;
    carbone-5.18.0|carbone-5.18.0-ice|carbone-5.18.0-onlyoffice)  # Carbone CE 5.18.0, one lane per documented converter (L default, I = ICE, O)
      # README / carbone-converter.js call: POST /render/template?download=true, base64 DOCX template, data {}, convertTo pdf;
      # internal-only network (no route out) + a curl client container; max generation time 60 s -> 300 s (bench budget)
      case $lane in carbone-5.18.0) conv=L; eng="LibreOffice 26.2.7.1 (Carbone build)";; carbone-5.18.0-ice) conv=I; eng="Carbone ICE";; *) conv=O; eng="OnlyOffice 9.0.4";; esac
      ver="Carbone 5.18.0 CE (docker full-5.18.0-L26.2-O9.0-C156, converter $conv: $eng, /render/template convertTo pdf)"
      docker rm -f ndb-carbone ndb-carbone-client >/dev/null 2>&1; docker network create --internal ndb-carbone-net >/dev/null 2>&1
      docker run -d --rm --name ndb-carbone --network ndb-carbone-net --cpus 2 -e CARBONE_MAX_GENERATION_TIME=300000 carbone/carbone-ee:full-5.18.0-L26.2-O9.0-C156 >/dev/null
      docker run -d --rm --name ndb-carbone-client --network ndb-carbone-net node:24.14.0-bookworm sleep infinity >/dev/null
      docker exec ndb-carbone-client curl -s -o /dev/null --retry 30 --retry-connrefused --retry-delay 2 http://ndb-carbone:4000/status
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 1 --timeout 330 -- $E/carbone_one.sh {input} @OUT@ $conv >> $log 2>&1
      docker rm -f ndb-carbone ndb-carbone-client >/dev/null 2>&1; docker network rm ndb-carbone-net >/dev/null 2>&1 ;;
    jodconverter-5.1.1)  # README: bin/jodconverter-cli document.docx document.pdf; -t 300 raises its 120 s task timeout to the bench budget;
      # one at a time (the CLI owns LibreOffice on port 2002); no network; image built from docker/jodconverter (no current official image)
      ver="jodconverter-cli 5.1.1 (docker ndb/jodconverter:5.1.1, Debian LibreOffice 26.8.3.1, defaults + -t 300)"
      docker rm -f ndb-jodconverter >/dev/null 2>&1
      docker run -d --rm --name ndb-jodconverter --hostname localhost --network none --cpus 2 ndb/jodconverter:5.1.1 >/dev/null
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 1 --timeout 330 -- $E/jodconverter_one.sh {input} @OUT@ >> $log 2>&1
      docker rm -f ndb-jodconverter >/dev/null 2>&1 ;;
    ibisoffice-0.8.10)  # github.com/ibisjp/ibis-office v0.8.10 macOS release (sha256 8a8a3953): `ibisOffice --export pdf`, defaults
      ver="ibisOffice 0.8.10 (macOS release, --export pdf)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- $E/ibisoffice_one.sh {input} @OUT@ >> $log 2>&1 ;;
    gotenberg-9.11.1|gotenberg-9.11.1-markup)
      # one container; --api-timeout raised from its 30 s default to the bench's 300 s per-document budget.
      # -markup: the route's documented showTrackedChanges=true (its default false converts as if every
      # change were accepted; Word's oracle PDFs show the markup).
      gx=(); ver="gotenberg 9.11.1 (docker, LibreOffice 26.8.3.1, /forms/libreoffice/convert defaults)"
      [[ $lane == *-markup ]] && { gx=(showTrackedChanges=true); ver="gotenberg 9.11.1 (docker, LibreOffice 26.8.3.1, /forms/libreoffice/convert showTrackedChanges=true)"; }
      docker rm -f ndb-gotenberg >/dev/null 2>&1
      docker run -d --rm --name ndb-gotenberg --cpus 2 -p 127.0.0.1:3130:3000 gotenberg/gotenberg:9.11.1 gotenberg --api-timeout=300s >/dev/null
      until curl -sf http://127.0.0.1:3130/health >/dev/null; do sleep 2; done
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 1 --timeout 330 -- $E/gotenberg_one.sh {input} @OUT@ $gx >> $log 2>&1
      docker rm -f ndb-gotenberg >/dev/null 2>&1 ;;
    docx4j-17.3.7)  ver="docx4j 17.3.7 (export-fo via Apache FOP, Docx4J.toPDF defaults, OpenJDK 27)"
      mkdir -p $P; .venv/bin/python -c "import csv;[print(r['stem']+chr(9)+r['docx']) for r in csv.DictReader(open('results/sets/convert_1000.csv'))]" > $P/../list.tsv
      /opt/homebrew/opt/openjdk/bin/java -cp "$E/docx4j-17.3.7/target/docx4j-lane-1.jar:$E/docx4j-17.3.7/target/lib/*" Lane $P/../list.tsv $P $P/.. >> $log 2>&1 ;;
    xdocreport-2.2.0)  ver="XDocReport 2.2.0 (fr.opensagres.poi.xwpf.converter.pdf: POI XWPF + iText 2.1.7, PdfOptions.create() defaults, OpenJDK 27)"
      mkdir -p $P; .venv/bin/python -c "import csv;[print(r['stem']+chr(9)+r['docx']) for r in csv.DictReader(open('results/sets/convert_1000.csv'))]" > $P/../list.tsv
      /opt/homebrew/opt/openjdk/bin/java -cp "$E/xdocreport-2.2.0/target/xdocreport-lane-1.jar:$E/xdocreport-2.2.0/target/lib/*" Lane $P/../list.tsv $P $P/.. >> $log 2>&1 ;;
    genoffice-0.14.96)  ver="GenOffice 0.14.96 (macOS arm64 release, its genoffice CLI: convert --to pdf, defaults)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 3 --timeout 300 -- $B/genoffice-0.14.96/app/GenOffice.app/Contents/Resources/cli/genoffice convert {input} --to pdf --out {out} --force >> $log 2>&1 ;;
    doc-ops-mcp-0.3.8)  ver="doc-ops-mcp 0.3.8 (npm MCP server: convert_docx_to_pdf, then playwright-mcp's page.pdf defaults, as it instructs)"
      .venv/bin/python $E/doc_ops_mcp_pdf.py $lane >> $log 2>&1 ;;
    libreoffice-wasm-2.7.2)  ver="@matbee/libreoffice-converter 2.7.2 (LibreOffice WASM, bentopdf 2.8.12's Word-to-PDF engine; Node worker, defaults)"
      node $E/lo_wasm_pdf.mjs $lane >> $log 2>&1 ;;
    f-office-0.4.2)  # github.com/osolmaz/f-office v0.4.2 macOS arm64 release (SHA256SUMS checked): README "Quick CLI examples"
      # `foffice convert report.docx --to pdf --out out/report.pdf`, defaults (target word-win, its bundled Compatifont fonts)
      ver="f-office 0.4.2 (foffice CLI, GitHub release, convert --to pdf, defaults)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- $B/f-office-0.4.2/foffice convert {input} --to pdf --out @OUT@ --format quiet >> $log 2>&1 ;;
    f-office-0.4.2-mcp)  # the same release binary's MCP server (`foffice mcp --allow <root>`, README "register as an MCP server"),
      # tools/call convert {file, to pdf, out} per document, defaults
      ver="f-office 0.4.2 (foffice mcp, tool convert to pdf, defaults)"
      .venv/bin/python $E/mcp_client.py convert --lane $lane --tool convert --args '{"file":"{input}","to":"pdf","out":"{out}"}' \
        -- $B/f-office-0.4.2/foffice mcp --allow $PWD >> $log 2>&1 ;;
    f-office-core-0.4.2-node)  # npm @f-office/core 0.4.2 (WebAssembly) in Node 24, its README Quickstart with @compatifont/fonts 0.2.2
      # served from a local sync of every family (f_office_core_one.mjs); one process per document
      ver="@f-office/core 0.4.2 (npm, WebAssembly in Node; loadFontsFor + @compatifont/fonts 0.2.2, openDocx word-win, writePdf)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- node $E/f_office_core_one.mjs {input} @OUT@ >> $log 2>&1 ;;
    f-office-core-0.4.2-browser)  # the same npm package's browser entry in Chromium (browser/f-office.html: README Quickstart,
      # fonts from a same-origin mirror via @compatifont/fonts fontFetcher baseUrl, its "Self-hosting fonts")
      ver="@f-office/core 0.4.2 (npm, WebAssembly in Chromium; loadFontsFor + @compatifont/fonts 0.2.2 self-hosted, writePdf)"
      node $E/browser/run.mjs f-office convert $lane >> $log 2>&1 ;;
    weavon-0.2.0)  # github.com/weavon/weavon v0.2.0 macOS arm64 release (SHA256 checked), a Rust reimplementation of Pandoc:
      # README `weavon in.docx -o out.pdf --pdf-engine=embedded` (its built-in PDF writer; the default engine is pdflatex,
      # which this machine does not have, as the pandoc lane uses typst for the same reason)
      ver="weavon 0.2.0 (CLI, GitHub release, --pdf-engine=embedded, defaults)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- $B/weavon-0.2.0/weavon-v0.2.0-aarch64-apple-darwin/weavon {input} -o @OUT@ --pdf-engine=embedded >> $log 2>&1 ;;
    weavon-0.2.0-mcp)  # the same binary's MCP server (`weavon mcp --root <dir>`), tools/call convert {path, to: pdf}; the tool
      # returns the PDF as an embedded resource blob (mcp_client.py --save-blob); --timeout 300 = the bench's per-document budget
      ver="weavon 0.2.0 (weavon mcp, tool convert to pdf, built-in engine)"
      .venv/bin/python $E/mcp_client.py convert --lane $lane --tool convert --save-blob --args '{"path":"{input}","to":"pdf"}' \
        -- $B/weavon-0.2.0/weavon-v0.2.0-aarch64-apple-darwin/weavon mcp --root $PWD --timeout 300 >> $log 2>&1 ;;
    weavon-0.3.0)  # github.com/weavon/weavon v0.3.0 macOS arm64 release (SHA256 checked against SHA256SUMS.txt and the asset digest), as 0.2.0:
      # README `weavon in.docx -o out.pdf --pdf-engine=embedded` (its built-in PDF writer; the default engine is pdflatex,
      # which this machine does not have, as the pandoc lane uses typst for the same reason)
      ver="weavon 0.3.0 (CLI, GitHub release, --pdf-engine=embedded, defaults)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- $B/weavon-0.3.0/weavon-v0.3.0-aarch64-apple-darwin/weavon {input} -o @OUT@ --pdf-engine=embedded >> $log 2>&1 ;;
    weavon-0.3.0-mcp)  # the same binary's MCP server (`weavon mcp --root <dir>`), tools/call convert {path, to: pdf}; the tool
      # returns the PDF as an embedded resource blob (mcp_client.py --save-blob); --timeout 300 = the bench's per-document budget
      ver="weavon 0.3.0 (weavon mcp, tool convert to pdf, built-in engine)"
      .venv/bin/python $E/mcp_client.py convert --lane $lane --tool convert --save-blob --args '{"path":"{input}","to":"pdf"}' \
        -- $B/weavon-0.3.0/weavon-v0.3.0-aarch64-apple-darwin/weavon mcp --root $PWD --timeout 300 >> $log 2>&1 ;;
    pandoc-3.14)  # Homebrew pandoc 3.14: `pandoc <in.docx> --pdf-engine=typst -o <out.pdf>`; pandoc's default engine is
      # LaTeX (no TeX here), so its supported typst engine (Homebrew typst 0.15.1); other options defaults (--track-changes accept)
      ver="pandoc 3.14 (--pdf-engine typst 0.15.1)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- pandoc {input} --pdf-engine=typst -o @OUT@ >> $log 2>&1 ;;
    pandoc-3.14-tectonic)  # pandoc's LaTeX route (its default engine family) through Homebrew Tectonic 0.17.0, a
      # self-contained XeTeX that pandoc supports as --pdf-engine=tectonic; pandoc's default LaTeX template, defaults
      ver="pandoc 3.14 (--pdf-engine tectonic 0.17.0)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- pandoc {input} --pdf-engine=tectonic -o @OUT@ >> $log 2>&1 ;;
    pandoc-3.14-weasyprint)  # pandoc's HTML route: --pdf-engine=weasyprint (Homebrew WeasyPrint 70.0), pandoc's default
      # HTML template and CSS, defaults
      ver="pandoc 3.14 (--pdf-engine weasyprint 70.0)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- pandoc {input} --pdf-engine=weasyprint -o @OUT@ >> $log 2>&1 ;;
    # ---- versions the maintainers asked for on 2026-12-16 (docs/REQUESTS_20261216.md); each beside the old lane ----
    rdocx-0.18.0-sysfonts|rdocx-0.18.0-sysfonts-markup)  # the maintainer's ask: 0.18.0 with --system-fonts (discover the
      # machine's fonts instead of the bundled omission tier); -markup adds --revision-view tracked, as rdocx-0.17.0-markup
      rx=(); ver="rdocx-cli 0.18.0 (crates.io), convert --to pdf --system-fonts"
      [[ $lane == *-markup ]] && { rx=(--revision-view tracked); ver="rdocx-cli 0.18.0 (crates.io), convert --to pdf --system-fonts --revision-view tracked"; }
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 6 --timeout 300 -- \
        $C/rdocx-cli-0.18.0/bin/rdocx convert {input} --to pdf -o @OUT@ --system-fonts $rx >> $log 2>&1 ;;
    docxide-pdf-0.23.2-fonts|docxide-pdf-0.23.2-fonts-markup)  # the maintainer's ask (docxide-pdf#188): --fonts with Word's own
      # font folders, its bundled DFonts first, then the Office cloud-font cache; -markup adds --markup, as the 0.23.0 markup lane
      dx=(); ver="docxide-pdf 0.23.2 (crates.io), --fonts Word.app DFonts + Office CloudFonts"
      [[ $lane == *-markup ]] && { dx=(--markup); ver="docxide-pdf 0.23.2 (crates.io), --markup, --fonts Word.app DFonts + Office CloudFonts"; }
      fd=("/Applications/Microsoft Word.app/Contents/Resources/DFonts" $HOME/Library/Group\ Containers/UBF8T346G9.Office/FontCache/*/CloudFonts(N/))
      fx=(); for d in $fd; do fx+=(--fonts "$d"); done
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 6 --timeout 300 -- \
        $C/docxide-pdf-0.23.2/bin/docxide-pdf $dx $fx {input} @OUT@ >> $log 2>&1 ;;
    genoffice-0.14.953)  ver="GenOffice 0.14.953 (macOS arm64 release, its genoffice CLI: convert --to pdf, defaults)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 3 --timeout 300 -- $B/genoffice-0.14.953/app/GenOffice.app/Contents/Resources/cli/genoffice convert {input} --to pdf --out {out} --force >> $log 2>&1 ;;
    weavon-0.3.1)  ver="weavon 0.3.1 (CLI, GitHub release, --pdf-engine=embedded, defaults)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- $B/weavon-0.3.1/weavon-v0.3.1-aarch64-apple-darwin/weavon {input} -o @OUT@ --pdf-engine=embedded >> $log 2>&1 ;;
    weavon-0.3.1-mcp)  ver="weavon 0.3.1 (weavon mcp, tool convert to pdf, built-in engine)"
      .venv/bin/python $E/mcp_client.py convert --lane $lane --tool convert --save-blob --args '{"path":"{input}","to":"pdf"}' \
        -- $B/weavon-0.3.1/weavon-v0.3.1-aarch64-apple-darwin/weavon mcp --root $PWD --timeout 300 >> $log 2>&1 ;;
    ibisoffice-0.8.12)  ver="ibisOffice 0.8.12 (macOS release, --export pdf)"
      IBIS_VER=0.8.12 .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- $E/ibisoffice_one.sh {input} @OUT@ >> $log 2>&1 ;;
    docx4j-17.3.9)  ver="docx4j 17.3.9 (export-fo via Apache FOP, Docx4J.toPDF defaults, OpenJDK 27)"
      mkdir -p $P; .venv/bin/python -c "import csv;[print(r['stem']+chr(9)+r['docx']) for r in csv.DictReader(open('results/sets/convert_1000.csv'))]" > $P/../list.tsv
      /opt/homebrew/opt/openjdk/bin/java -cp "$E/docx4j-17.3.9/target/docx4j-lane-1.jar:$E/docx4j-17.3.9/target/lib/*" Lane $P/../list.tsv $P $P/.. >> $log 2>&1 ;;
    gotenberg-9.15.0|gotenberg-9.15.0-markup)  # as the 9.11.1 lanes, on the 9.15.0 image (B8 fixed in 9.13.0)
      gx=(); ver="gotenberg 9.15.0 (docker, /forms/libreoffice/convert defaults)"
      [[ $lane == *-markup ]] && { gx=(showTrackedChanges=true); ver="gotenberg 9.15.0 (docker, /forms/libreoffice/convert showTrackedChanges=true)"; }
      docker rm -f ndb-gotenberg >/dev/null 2>&1
      docker run -d --rm --name ndb-gotenberg --cpus 2 -p 127.0.0.1:3130:3000 gotenberg/gotenberg:9.15.0 gotenberg --api-timeout=300s >/dev/null
      until curl -sf http://127.0.0.1:3130/health >/dev/null; do sleep 2; done
      ver="$ver, $(docker exec ndb-gotenberg sh -c 'soffice --version 2>/dev/null | head -1' | tr -s ' ' | cut -c1-60)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 1 --timeout 330 -- $E/gotenberg_one.sh {input} @OUT@ $gx >> $log 2>&1
      docker rm -f ndb-gotenberg >/dev/null 2>&1 ;;
    docx2pdf-converter-c13fb94-linux)  ver="docx2pdf-converter commit c13fb94 (Linux container: Debian bookworm soffice, its run-libreoffice.js 120 s deadline)"
      uv run python $E/lanes_docx2pdf_c13fb94.py run $lane >> $log 2>&1 ;;
    pymupdf-office-2.2)  ver="PyMuPDF Office 2.2 (PyPI pymupdf-office, unlicensed)"
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 4 --timeout 300 -- $B/pymupdf-office-2.2/bin/python $E/pymupdf_office_one.py {input} @OUT@ >> $log 2>&1 ;;
    # ---- versions promised to maintainers on 2026-12-22; each beside the old lane ----
    officeimo-4.0.1)  # as the 3.6.2 lane (officeimo-4.0.1/Program.cs): WordDocument.Load(path).SaveAsPdf(out), defaults
      # (4.x draws comments and tracked changes by default, WordPdfMarkupView.AllMarkup)
      ver="OfficeIMO.Word.Pdf 4.0.1 (.NET 10, WordDocument.Load + SaveAsPdf, defaults)"
      mkdir -p $P; .venv/bin/python -c "import csv;[print(r['stem']+chr(9)+r['docx']) for r in csv.DictReader(open('results/sets/convert_1000.csv'))]" > $P/../list.tsv
      PATH=$HOME/.dotnet:$PATH DOTNET_ROOT=$HOME/.dotnet $B/officeimo-4.0.1/officeimo $P/../list.tsv $P $P/.. >> $log 2>&1 ;;
    docx4j-17.3.9-configured)  # plutext's settings for the Word for Mac oracle (plutext/docx4j#709, 2026-12-19): docx4j.properties
      # first on -cp, never in a jar; a new font cache per run; plus docx4j-export-fo-fonts-theme2023 and fop-hyph 2.0
      ver="docx4j 17.3.9 (Docx4J.toPDF, configured by its maintainer for Word for Mac: target=mac, comment balloons, byAuthor colours, Word's font folders)"
      mkdir -p $P $P/../conf; .venv/bin/python -c "import csv;[print(r['stem']+chr(9)+r['docx']) for r in csv.DictReader(open('results/sets/convert_1000.csv'))]" > $P/../list.tsv
      sed "s#@HOME@#$HOME#" $E/docx4j-17.3.9-configured/conf-mac/docx4j.properties.in > $P/../conf/docx4j.properties
      rm -f $P/../fonts.cache
      /opt/homebrew/opt/openjdk/bin/java -Ddocx4j.fonts.fontcache=$P/../fonts.cache \
        -cp "$P/../conf:$E/docx4j-17.3.9-configured/target/docx4j-lane-1.jar:$E/docx4j-17.3.9-configured/target/lib/*" Lane $P/../list.tsv $P $P/.. >> $log 2>&1 ;;
    carbone-5.20.0|carbone-5.20.0-ice|carbone-5.20.0-onlyoffice|carbone-5.20.0-ice-fonts)  # as the 5.18.0 lanes, on the 5.20.0 image;
      # -ice-fonts: the same release's own `-fonts` image (Carbone's point about fonts, carboneio/carbone#267)
      img=carbone/carbone-ee:full-5.20.0-L26.2-O9.0-C156
      case $lane in carbone-5.20.0) conv=L; eng="LibreOffice (Carbone build)";; carbone-5.20.0-onlyoffice) conv=O; eng="OnlyOffice 9.0";; *) conv=I; eng="Carbone ICE";; esac
      [[ $lane == *-fonts ]] && img=$img-fonts
      ver="Carbone 5.20.0 CE (docker ${img#*:}, converter $conv: $eng, /render/template convertTo pdf)"
      docker rm -f ndb-carbone ndb-carbone-client >/dev/null 2>&1; docker network create --internal ndb-carbone-net >/dev/null 2>&1
      docker run -d --rm --name ndb-carbone --network ndb-carbone-net --cpus 2 -e CARBONE_MAX_GENERATION_TIME=300000 $img >/dev/null
      docker run -d --rm --name ndb-carbone-client --network ndb-carbone-net node:24.14.0-bookworm sleep infinity >/dev/null
      docker exec ndb-carbone-client curl -s -o /dev/null --retry 30 --retry-connrefused --retry-delay 2 http://ndb-carbone:4000/status
      .venv/bin/python $E/cli_lanes.py convert $lane --jobs 1 --timeout 330 -- $E/carbone_one.sh {input} @OUT@ $conv >> $log 2>&1
      docker rm -f ndb-carbone ndb-carbone-client >/dev/null 2>&1; docker network rm ndb-carbone-net >/dev/null 2>&1 ;;
    *) echo "unknown lane $lane" >&2; exit 2 ;;
  esac
  uv run bench docx-to-pdf --score-only --tool $lane --tool-version "$ver" --location-to-score $P \
    --origin list ${F[@]} --json results/docx_to_pdf_${lane}_set-convert_1000.json \
    --work-dir $E/work/convert/$lane/score --jobs 6 2>&1 | grep -v -E "DeprecationWarning|swigvarlink|Swig" >> $log
  rc=${pipestatus[1]}
fi
echo "$lane exit $rc $(date -u +%FT%TZ)" | tee -a $log
exit $rc
