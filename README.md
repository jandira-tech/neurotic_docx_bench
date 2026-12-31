> **Latest results: [edition 2026-12](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)**  
> Every DOCX tool at its newest release: 1000 conversions to PDF and 1000 redlines, scored against Microsoft Word
> visually and semantically, with awards and a hostile-input track. Tables: [`RESULTS.md`](RESULTS.md).

# neurotic_docx_bench

Scores of DOCX tools against Microsoft Word: visual (page by page against Word's
own output) and semantic (accept and reject every tracked change of a redline and
check the text). Neurotic: it refuses to round, to drop failures, or to trust a
renderer it has not pinned.

## Who maintains this

Maintained by Arthur Souza Rodrigues (Jandira Technologies), who also writes
Jubarte, one of the ranked tools. Jubarte rows are marked † and follow the same
rules. Every place the harness touches another tool's code is listed in
[`docs/VENDOR_NOTES.md`](docs/VENDOR_NOTES.md).

| | |
| --- | --- |
| **Scores** | 0 to 100 per document |
| **Redline oracle** | Word renders both sides: Word's render of the candidate DOCX against Word's render of Word's own compare. Only Word-rendered rows are ranked; LibreOffice-rendered rows are history |
| **DOCX to PDF oracle** | SHA-pinned Word-export PDFs (`pdf_accepted_word`, `pdf_redlines_randomized`, `pdf_source`, `pdf_source_randomized`) |
| **Second lens** | `docxide_metrics`: docxide-pdf's own Jaccard / text-boundary metrics on the same fixtures, and the same two columns on every redline row |
| **Stores** | `results/bench.jsonl` (fidelity), `results/converters.jsonl` (DOCX to PDF), `results/speed.jsonl` + `results/redline_speed_bench/` (speed), `results/archive/` (history only) |
| **Semantic score** | Redlines only: the bench accepts (rejects) every change with its own neutral machinery and checks the text equals the revised (original) document ([`results/edition_2612/FUNCTIONAL.md`](results/edition_2612/FUNCTIONAL.md)) |
| **Results** | [`RESULTS.md`](RESULTS.md) (the newest edition's headline tables) and [`RESULTS_DETAILED.md`](RESULTS_DETAILED.md) (every column), both generated from `results/edition_<yymm>/`; earlier results are in git history |
| **Visual report** | `runs/<run>/report.html` |
| **Speed** | [`docs/SPEED.md`](docs/SPEED.md) |

Each edition runs every tool at its newest release, each interface (CLI, library, MCP, browser, WASM) as its own lane, on the same fixed sets: 1000 conversions and 1000 redline pairs. No best pin, no best-of-N. Author-affiliated tools (jubarte, jubarte-js) are marked † and follow the same rules, but win no awards.

```bash
uv run bench report            # regenerates RESULTS.md, RESULTS_DETAILED.md, scores.json and the vendor table below
uv run bench report --check    # exit 1 when those page views are stale (CI)
uv run scripts/release_views.py --check  # also checks the git-ignored results/release/ bundle
```

`bench-ops` is a pinned dependency only of the release-views script's PEP 723
environment. It is not installed in the repository's own environment, so the
`bench` command here always belongs to `neurotic-docx-bench`.

For the ranked redline benchmarks Word renders both the candidate and the oracle DOCX, so the score compares like with like. Legacy rows rendered with LibreOffice 26.2.4.2 stay in the history; for those, re-rendering the same DOCX is byte-identical on one build (`results/noise_floor.json`). The `oracle-identity` calibration row (`bench calibrate`) is Word's own DOCX through the candidate pipeline and must score 100; the `null-baseline` row is the base document unchanged, the floor a redline tool must beat.

Ranked today: the newest edition's conversions, redlines (visual and semantic) and accept/reject tracks; the hostile-input track is in [`results/bombs_2612/RESULTS.md`](results/bombs_2612/RESULTS.md).

## Limitations

- The visual score is pixel similarity to Microsoft Word's output. It has not
  been validated against human judgment of redline quality. A redline can be
  correct and still lay out differently from Word's compare; the semantic score
  catches that case, but it reads text only, so it cannot see formatting changes
  (the 11 formatting-only pairs are excluded from it).
- The oracle is one build of Word for Mac. Word-rendered rows can only be
  reproduced on a machine with Word; CI cannot regenerate them. A fresh Word
  for Mac does not export the way the oracle did (it puts revisions in balloons
  and shows formatting changes), and those defaults move a redline's score more
  than most tool differences do. The review settings and view the oracle used,
  read from Word 16.115, are in
  [`word-endpoint/docs/review-view.md`](word-endpoint/docs/review-view.md);
  set them before rendering (each Word batch now records the ones it ran with
  in its `manifest.jsonl`, a `word_settings` line), and check your setup against the
  `word-identity` calibration row (Word's own compare re-exported: ITT mean
  85.06 on Word for Mac and 85.08 on Word for Windows, edition 2026-12, where
  Word's per-session author colours cap it below 100). Edition 2026-12 also
  scores every lane against Word for Windows:
  [`results/edition_2612_winword/REPORT.md`](results/edition_2612_winword/REPORT.md).
- Adapters for other tools are written by the Jubarte author. A low score can be
  the adapter's fault; [`docs/VENDOR_NOTES.md`](docs/VENDOR_NOTES.md) records
  the known cases, including adapter failures first found by a tool's maintainer.
- Failures count as zero. That mixes "the tool could not run on this file" with
  "the tool ran badly"; both the ITT and scored-only columns are printed for
  that reason.
- Corpus: DOCX files from [superdoc-dev/docx-corpus](https://huggingface.co/datasets/superdoc-dev/docx-corpus),
  collected from the public web and made available under ODC-By 1.0. ODC-By
  covers the collection, not copyright in the individual files. A rights holder
  who wants a document removed can write to contact@arthur.law; it is removed
  from the fixtures and future runs.
- The sealed holdout has never been run.

## Disputing a score

Open an issue. A harness fix that raises a competitor's score ships with the
same urgency as one that raises Jubarte's (standing rule 3 in
[`docs/VENDOR_NOTES.md`](docs/VENDOR_NOTES.md)).

## Results visibility

[`RESULTS.md`](RESULTS.md) shows the newest edition alone: its awards, every redline lane (visual ITT mean and median, colour-free mean, semantic ok %) and every conversion lane. [`RESULTS_DETAILED.md`](RESULTS_DETAILED.md) is the same edition with every column (the edition's `REPORT.md`). Both are generated by `uv run bench report` from `results/edition_<yymm>/` (`report.json`, `awards.json`, `functional_summary.json`); `results/scores.json` still carries the older stores' contract. Earlier results live in git history and the `RESULTS_v*.md` snapshots. The edition page on the site is written by `results/edition_2612/site_page.py`; the site's root forwards to it. The three-way [`renderer corpus`](corpus/no_comments_pdf_was_generated_by_word/renderer_corpus/README.md) contains Word, Jubarte, and docxide-pdf PDFs for the same 398 source DOCX files.


## Benchmarks

Compare vendors only within one table. LibreOffice scores and Playwright scores are separate measurements.

| Benchmark | Input | Oracle |
| --- | --- | --- |
| **`script_redlines`** | `base.docx` + `next.docx` → tool redline DOCX | Word redline PDF |
| **`accepted_changes`** | Accept all `w:ins`/`w:del` on the tool redline | Word redline with changes accepted |
| **`roundtrip`** | Self-diff or the tool’s roundtrip path | Original source PDF (identity = 100) |
| **`visual_rendering`** | Source DOCX in the vendor web editor | `pdf_source` |
| **`visual_redlines`** | Word redline DOCX in the vendor web editor | `pdf_redlines_word` |
| **`visual_accepted_changes`** | Accepted Word redline in the vendor web editor | `pdf_accepted_word` |
| **`docx_to_pdf`** | Accepted Word redline DOCX + randomized redline DOCX | SHA-pinned `pdf_accepted_word` + `pdf_redlines_randomized` |
| **`docx_to_pdf_no_redline_docs`** | Source DOCX + randomized source DOCX | SHA-pinned `pdf_source` + `pdf_source_randomized` |
| **`docxide_metrics`** | The `docx_to_pdf_no_redline_docs` inputs, scored with docxide-pdf's Jaccard / text-boundary metrics at 150 DPI | Same SHA-pinned `pdf_source` + `pdf_source_randomized` |

`visual_*` loads Word's DOCX in the editor, not the tool's own redline. Generator package and editor package are separate pins.

Pins: [`bench.yaml`](bench.yaml). Tool identities: [`bench.registry.yaml`](bench.registry.yaml) (the table below is generated from it).

<!-- VENDORS-START -->
| Tool | Role | Engine | Author-affiliated | Note |
| --- | --- | --- | --- | --- |
| [Wordcraft CLI](https://github.com/storytold/wordcraft) | generator | wordcraft-cli |  |  |
| [jubarte 0.11.0](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-redlines | yes |  |
| [jubarte 0.12.0](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-redlines | yes |  |
| [jubarte 0.9.3](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-redlines | yes |  |
| [jubarte 0.10.1](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-redlines | yes |  |
| [jubarte 0.14.0](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-redlines | yes |  |
| [jubarte 0.17.0](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-redlines | yes |  |
| [jubarte 0.20.0](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-redlines | yes |  |
| [docxodus 12.6.5](https://github.com/JSv4/docxodus) | generator | docxodus |  |  |
| [Wordcraft CLI 0.7.0](https://github.com/storytold/wordcraft) | generator | wordcraft-cli |  |  |
| [docxodus 13.0.0](https://github.com/JSv4/docxodus) | generator | docxodus |  |  |
| [folio-core 0.60.0](https://github.com/stella/folio) | generator | @stll/folio-core |  |  |
| [stemma 0.6.0](https://github.com/stemma-sh/stemma) | generator | stemma |  |  |
| [superdoc-sdk 2.20.0](https://github.com/Harbour-Enterprises/SuperDoc) | generator | superdoc-sdk |  |  |
| [docxide-pdf 0.18.4](https://github.com/sverrejb/docxide-pdf) | converter | docxide-pdf |  |  |
| [rdocx 0.16.0](https://github.com/tensorbee/rdocx) | converter | rdocx |  |  |
| [office2pdf 0.8.1](https://github.com/developer0hye/office2pdf) | converter | office2pdf (Typst) |  |  |
| [pdfitdown 4.2.0](https://github.com/AstraBert/PdfItDown) | converter | office2pdf (Typst) |  | Delegates Office formats to office2pdf; same engine, listed for completeness. |
| [libreoffice_convert_rust 0.1.0](https://gitcode.com/dnrops/libreoffice_convert_rust) | converter | LibreOffice |  |  |
| [PyMuPDF Pro 1.28.2](https://pymupdf.io/pro) | converter | pymupdf-pro |  | Unlicensed (Restricted Mode): converts only the first 3 pages, so it is scored on the at-most-3-page set. |
| [LibreOffice 26.8.3](https://www.libreoffice.org/) | converter | LibreOffice |  |  |
| [Wordcraft CLI 0.19.1](https://github.com/storytold/wordcraft) | converter | wordcraft-cli |  |  |
| [jubarte 0.21.0 (Python)](https://github.com/jandira-tech/jubarte-redlines) | converter | jubarte-redlines | yes |  |
| [jubarte 0.21.0 (WASM, Node)](https://github.com/jandira-tech/jubarte-redlines) | converter | jubarte-redlines | yes |  |
| [jubarte 0.21.0 (WASM, browser)](https://github.com/jandira-tech/jubarte-redlines) | converter | jubarte-redlines | yes |  |
| [jubarte 0.21.0 (MCP, Python)](https://github.com/jandira-tech/jubarte-redlines) | converter | jubarte-redlines | yes |  |
| [jubarte 0.21.0 (MCP, Rust)](https://github.com/jandira-tech/jubarte-redlines) | converter | jubarte-redlines | yes |  |
| [jubarte-js 0.2.0 (Node)](https://github.com/arthrod/jubarte-first) | converter | jubarte-js | yes |  |
| [jubarte-js 0.2.0 (browser)](https://github.com/arthrod/jubarte-first) | converter | jubarte-js | yes |  |
| [jubarte-js 0.2.0 (MCP)](https://github.com/arthrod/jubarte-first) | converter | jubarte-js | yes |  |
| [SuperDoc editor 2.37.0 (browser, markup shown)](https://github.com/Harbour-Enterprises/SuperDoc) | editor | superdoc |  |  |
| [SuperDoc editor 2.37.0 (browser, default view)](https://github.com/Harbour-Enterprises/SuperDoc) | editor | superdoc |  |  |
| [folio-react 0.42.8 (browser)](https://github.com/stella/folio) | editor | @stll/folio-react |  |  |
| [react-docxodus-viewer 0.8.0 (browser, markup shown)](https://github.com/JSv4/react-docxodus-viewer) | editor | react-docxodus-viewer |  |  |
| [react-docxodus-viewer 0.8.0 (browser, default view)](https://github.com/JSv4/react-docxodus-viewer) | editor | react-docxodus-viewer |  |  |
| [moalhaddar/docx-to-pdf b532f3a](https://github.com/moalhaddar/docx-to-pdf) | converter | LibreOffice 7.4.7 |  |  |
| [docx2pdf-converter 2.1.1](https://github.com/Bansnetsajak007/docx2pdf-converter) | converter | textutil (macOS) |  |  |
| [docx-editor 2.42.1 (exportPdf, strict default)](https://github.com/eigenpal/docx-editor) | converter | @docx-editor.dev/docx-to-pdf |  |  |
| [docx-editor 2.42.1 (exportPdf, best-effort)](https://github.com/eigenpal/docx-editor) | converter | @docx-editor.dev/docx-to-pdf |  |  |
| [ranuts/document 0.0.9 (browser, OnlyOffice)](https://github.com/ranuts/document) | editor | OnlyOffice x2t (WASM) |  |  |
| [ibisOffice 0.8.10 (macOS release)](https://github.com/ibisjp/ibis-office) | converter | ibisOffice |  |  |
| [calibre 9.19.0 (ebook-convert, macOS)](https://github.com/kovidgoyal/calibre) | converter | calibre (DOCX input -> Qt WebEngine PDF output) |  |  |
| [calibre 9.19.0 (ebook-convert, macOS, defaults)](https://github.com/kovidgoyal/calibre) | converter | calibre (DOCX input -> Qt WebEngine PDF output) |  |  |
| [PHPWord 1.4.0 (Docker, mPDF renderer)](https://github.com/PHPOffice/PHPWord) | converter | PHPWord HTML writer -> mPDF 8.3.2 |  |  |
| [shiva 1.4.9 (Rust CLI)](https://github.com/igumnoff/shiva) | converter | shiva DOCX parser -> Typst 0.11 |  |  |
| [EdenText 0.16.0 (embed API, raster PDF)](https://github.com/stffnb/edentext) | converter | EdenText |  |  |
| [EdenText 0.16.0 (desktop app, Vector PDF beta)](https://github.com/stffnb/edentext) | converter | EdenText |  |  |
| [VibeOffice Quire v2026.11.22 (web app, Export to PDF)](https://github.com/tcchen2026/VibeOffice) | converter | VibeOffice Quire |  |  |
| [AbiWord 3.0.8 (Alpine package, Docker)](https://gitlab.gnome.org/World/AbiWord) | converter | AbiWord |  |  |
| [Calligra 26.08.3 (Alpine package, Docker)](https://invent.kde.org/office/calligra) | converter | Calligra Words |  |  |
| [Stirling-PDF 3.5.0 (Docker)](https://github.com/Stirling-Tools/Stirling-PDF) | converter | Stirling Office Convert 0.5.0 (Stirling-PDF 3.5.0-fat image) |  |  |
| [ConvertX 0.20.0 (Docker)](https://github.com/C4illin/ConvertX) | converter | LibreOffice 26.8.1.1 (ConvertX 0.20.0 image) |  |  |
| [Carbone 5.18.0 CE (Docker, LibreOffice)](https://github.com/carboneio/carbone) | converter | LibreOffice 26.2.7.1 (Carbone build, carbone-ee full-5.18.0 image) |  |  |
| [Carbone 5.18.0 CE (Docker, Carbone ICE)](https://github.com/carboneio/carbone) | converter | Carbone ICE (carbone-ee full-5.18.0 image) |  |  |
| [Carbone 5.18.0 CE (Docker, OnlyOffice)](https://github.com/carboneio/carbone) | converter | OnlyOffice 9.0.4 (carbone-ee full-5.18.0 image) |  |  |
| [Carbone 5.20.0 CE (Docker, LibreOffice)](https://github.com/carboneio/carbone) | converter | LibreOffice (carbone-ee full-5.20.0 image) |  |  |
| [Carbone 5.20.0 CE (Docker, Carbone ICE)](https://github.com/carboneio/carbone) | converter | Carbone ICE (carbone-ee full-5.20.0 image) |  |  |
| [Carbone 5.20.0 CE (Docker -fonts image, Carbone ICE)](https://github.com/carboneio/carbone) | converter | Carbone ICE (carbone-ee full-5.20.0-fonts image) |  |  |
| [Carbone 5.20.0 CE (Docker, OnlyOffice)](https://github.com/carboneio/carbone) | converter | OnlyOffice (carbone-ee full-5.20.0 image) |  |  |
| [jodconverter-cli 5.1.1 (Docker)](https://github.com/jodconverter/jodconverter) | converter | LibreOffice 26.8.3.1 (Debian trixie, ndb/jodconverter:5.1.1 image) |  |  |
| [ONLYOFFICE Docs Community 10.0.0.1 (Docker)](https://github.com/ONLYOFFICE/DocumentServer) | converter | ONLYOFFICE x2t 10.0.0.169 (onlyoffice/documentserver:10.0.0.1 image) |  |  |
| [Collabora Online CODE 26.04.6.2 (Docker)](https://github.com/CollaboraOnline/online) | converter | Collabora Office 26.04.6.2 (collabora/code image) |  |  |
| [Euro-Office DocumentServer 9.3.8 (Docker)](https://github.com/Euro-Office/DocumentServer) | converter | Euro-Office x2t 2.5.565.0 (ghcr.io/euro-office/documentserver image) |  |  |
| [docboss 0.3.0 (PyPI)](https://github.com/4thel00z/docboss) | converter | docboss |  |  |
| [gotenberg 9.11.1 (Docker)](https://github.com/gotenberg/gotenberg) | converter | LibreOffice (gotenberg 9.11.1 image) |  |  |
| [gotenberg 9.11.1 (Docker, showTrackedChanges=true)](https://github.com/gotenberg/gotenberg) | converter | LibreOffice (gotenberg 9.11.1 image) |  |  |
| [rdocx-cli 0.17.0 (--revision-view tracked)](https://github.com/tensorbee/rdocx) | converter | rdocx |  |  |
| [docxide-pdf 0.23.0 (--markup)](https://github.com/sverrejb/docxide-pdf) | converter | docxide-pdf |  |  |
| [docx2pdf-converter 2.1.1 (npm, Linux: unoconv)](https://github.com/Bansnetsajak007/docx2pdf-converter) | converter | LibreOffice 7.4.7 via unoconv (Debian bookworm) |  |  |
| [docx2pdf-converter c13fb94 (git, Linux: run-libreoffice.js)](https://github.com/Bansnetsajak007/docx2pdf-converter) | converter | LibreOffice 7.4.7 (Debian bookworm) |  |  |
| [rdocx-cli 0.18.0 (--system-fonts)](https://github.com/tensorbee/rdocx) | converter | rdocx |  |  |
| [rdocx-cli 0.18.0 (--system-fonts, --revision-view tracked)](https://github.com/tensorbee/rdocx) | converter | rdocx |  |  |
| [docxide-pdf 0.23.2 (--fonts Word's font folders)](https://github.com/sverrejb/docxide-pdf) | converter | docxide-pdf |  |  |
| [docxide-pdf 0.23.2 (--markup, --fonts Word's font folders)](https://github.com/sverrejb/docxide-pdf) | converter | docxide-pdf |  |  |
| [GenOffice 0.14.953 (macOS release, CLI)](https://github.com/genspark-ai/genoffice) | converter | GenOffice |  |  |
| [weavon 0.3.1 (CLI, embedded PDF engine)](https://github.com/weavon/weavon) | converter | weavon 0.3.1 |  |  |
| [weavon 0.3.1 (weavon mcp)](https://github.com/weavon/weavon) | converter | weavon 0.3.1 |  |  |
| [ibisOffice 0.8.12 (macOS release)](https://github.com/ibisjp/ibis-office) | converter | ibisOffice |  |  |
| [docx4j 17.3.9 (Maven Central)](https://github.com/plutext/docx4j) | converter | docx4j |  |  |
| [docx4j 17.3.9 (configured by its maintainer)](https://github.com/plutext/docx4j) | converter | docx4j |  |  |
| [gotenberg 9.15.0 (Docker)](https://github.com/gotenberg/gotenberg) | converter | LibreOffice (gotenberg 9.15.0 image) |  |  |
| [gotenberg 9.15.0 (Docker, showTrackedChanges=true)](https://github.com/gotenberg/gotenberg) | converter | LibreOffice (gotenberg 9.15.0 image) |  |  |
| [PyMuPDF Office 2.2](https://pymupdf.io/office) | converter | pymupdf-office |  | Unlicensed (Restricted Mode): converts only the first 3 pages, so it is scored on the at-most-3-page set. Formerly PyMuPDF Pro. |
| [@matbee/libreoffice-converter 2.7.2 (npm; bentopdf 2.8.12 engine)](https://github.com/matbeedotcom/libreoffice-document-converter) | converter | LibreOffice (WASM, bentopdf 2.8.12) |  |  |
| [MiniPdf.Cli 0.43.2 (NuGet)](https://github.com/mini-software/MiniPdf) | converter | MiniPdf |  |  |
| [OfficeIMO.Word.Pdf 3.6.2 (NuGet)](https://github.com/EvotecIT/OfficeIMO) | converter | OfficeIMO |  |  |
| [OfficeIMO.Word.Pdf 4.0.1 (NuGet)](https://github.com/EvotecIT/OfficeIMO) | converter | OfficeIMO |  |  |
| [docx4j 17.3.7 (Maven Central)](https://github.com/plutext/docx4j) | converter | docx4j |  |  |
| [fr.opensagres.poi.xwpf.converter.pdf 2.2.0 (Maven Central)](https://github.com/opensagres/xdocreport) | converter | XDocReport |  |  |
| [pandoc 3.14 + typst 0.15.1](https://github.com/jgm/pandoc) | converter | pandoc 3.14 + typst 0.15.1 |  |  |
| [pandoc 3.14 + Tectonic 0.17.0](https://github.com/jgm/pandoc) | converter | pandoc 3.14 + Tectonic 0.17.0 |  |  |
| [pandoc 3.14 + WeasyPrint 70.0](https://github.com/jgm/pandoc) | converter | pandoc 3.14 + WeasyPrint 70.0 |  |  |
| [f-office 0.4.2 (foffice CLI)](https://github.com/osolmaz/f-office) | converter | f-office 0.4.2 |  |  |
| [f-office 0.4.2 (foffice mcp)](https://github.com/osolmaz/f-office) | converter | f-office 0.4.2 |  |  |
| [@f-office/core 0.4.2 (WebAssembly, Node)](https://github.com/osolmaz/f-office) | converter | f-office 0.4.2 |  |  |
| [@f-office/core 0.4.2 (WebAssembly, Chromium)](https://github.com/osolmaz/f-office) | converter | f-office 0.4.2 |  |  |
| [weavon 0.2.0 (CLI, embedded PDF engine)](https://github.com/weavon/weavon) | converter | weavon 0.2.0 |  |  |
| [weavon 0.2.0 (weavon mcp)](https://github.com/weavon/weavon) | converter | weavon 0.2.0 |  |  |
| [weavon 0.3.0 (CLI, embedded PDF engine)](https://github.com/weavon/weavon) | converter | weavon 0.3.0 |  |  |
| [weavon 0.3.0 (weavon mcp)](https://github.com/weavon/weavon) | converter | weavon 0.3.0 |  |  |
| [GenOffice 0.14.96 (macOS release, CLI)](https://github.com/genspark-ai/genoffice) | converter | GenOffice |  |  |
| [docxodus 17.1.0 (npm, docxodus style)](https://github.com/JSv4/Docxodus) | converter | docxodus (WASM) |  |  |
| [docx-preview 0.4.1 (npm, browser)](https://github.com/VolodymyrBaydalka/docxjs) | editor | docx-preview |  |  |
| [doc-ops-mcp 0.3.8 (npm MCP; HTML printed by Chromium)](https://github.com/Tele-AI/doc-ops-mcp) | converter | doc-ops-mcp HTML, printed by Chromium |  |  |
| [jubarte (lossless)](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-final | yes |  |
| [jubarte (ast)](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-final | yes |  |
| [jubarte-rust](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-redlines | yes |  |
| [jubarte-wasm](https://github.com/jandira-tech/jubarte-redlines) | generator | jubarte-redlines | yes |  |
| [docxodus](https://github.com/JSv4/docxodus) | generator | docxodus |  |  |
| [docxodus (C#)](https://github.com/JSv4/docxodus) | generator | docxodus |  | C# build of docxodus; speed benchmark only. |
| [folio](https://github.com/stella/folio) | generator | @stll/folio-core |  |  |
| [superdoc](https://github.com/Harbour-Enterprises/SuperDoc) | generator | superdoc-sdk |  |  |
| [redlines](https://github.com/houfu/redlines) | generator | redlines |  |  |
| [superdoc-redlines](https://github.com/yuch85/superdoc-redlines) | generator | superdoc-redlines |  |  |
| [stemma](https://github.com/stemma-sh/stemma) | generator | stemma |  |  |
| [safe-docx](https://github.com/UseJunior/safe-docx) | generator | safe-docx |  |  |
| [docxodus (viewer)](https://github.com/JSv4/react-docxodus-viewer) | editor | react-docxodus-viewer |  |  |
| [folio (viewer)](https://github.com/stella/folio) | editor | @stll/folio-react |  |  |
| [superdoc (editor)](https://github.com/Harbour-Enterprises/SuperDoc) | editor | superdoc |  |  |
| [jubarte](https://github.com/jandira-tech/jubarte-redlines) | converter | jubarte-redlines | yes |  |
| [rdocx](https://github.com/tensorbee/rdocx) | converter | rdocx |  |  |
| [office2pdf](https://github.com/developer0hye/office2pdf) | converter | office2pdf (Typst) |  |  |
| [pdfitdown](https://github.com/AstraBert/PdfItDown) | converter | office2pdf (Typst) |  | Delegates Office formats to office2pdf; same engine, listed for completeness. |
| [doxx](https://github.com/bgreenwell/doxx) | converter | doxx |  | No PDF export; listed as not applicable, never ranked. |
| [libreoffice_convert_rust](https://gitcode.com/dnrops/libreoffice_convert_rust) | converter | LibreOffice |  |  |
| [soffice](https://www.libreoffice.org/) | converter | LibreOffice |  |  |
| [Apryse SDK](https://apryse.com/products/core-sdk) | converter | apryse-sdk |  |  |
| [dxpdf](https://github.com/nerdy-pro/dxpdf) | converter | dxpdf |  |  |
| [docxide-pdf](https://github.com/sverrejb/docxide-pdf) | converter | docxide-pdf |  |  |
| [PyMuPDF Pro](https://pymupdf.io/pro) | converter | pymupdf-pro |  | Unlicensed (Restricted Mode): converts only the first 3 pages, so it is scored on the at-most-3-page set. |
<!-- VENDORS-END -->

---

## Install

Version 1.0.0 is built for PyPI as `neurotic-docx-bench` but not uploaded yet; until it is, install
from a checkout (`uv tool install .`, or `pip install .`). macOS and Linux only (the hub download locks
files with `fcntl`).

```bash
pip install neurotic-docx-bench            # once 1.0.0 is on PyPI; or: uv tool install neurotic-docx-bench
bench fixtures list v1                     # the fixture set, its hub commit, cases per test
bench fixtures get v1                      # 14,513 files (2.5 GB) into corpus/word, each sha256-checked
bench fixtures get v1 --test redline       # one test's files only (the corpus tables always come along)
```

Version 1 of the package carries fixture set **v1**: every file on the hub dataset
[`arthrod/neurotic_docx_bench-fixtures`](https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures)
whose oracle Microsoft Word made, for every test the bench runs, pinned to dataset commit
`984e64d869803abea841e66364f7b82bb30b3a70`:

| test | a case is | cases |
|---|---|---:|
| `docx_to_pdf` | a document and Word's PDF of it | 2,925 |
| `redline` | base and next documents, Word's compare of them and Word's PDF of the compare | 3,502 |
| `accept_all` | a Word compare, Word's Accept All of it and Word's PDF of the result | 400 |
| `reject_all` | a Word compare, Word's Reject All of it and Word's PDF of the result | 400 |

The wheel ships the set's manifest (`neurotic_docx_bench/data/fixture_sets/v1.csv.gz`: test, case,
state, role, path, sha256, size, git blob id), never the documents. `bench fixtures get` reads exactly
those files at the pinned commit, checks the hub's listing against the manifest before downloading,
and every downloaded file against its sha256 after. From Python: `neurotic_docx_bench.fixture_sets`
(`load`, `rows`, `files`, `get`). LibreOffice renders, superseded Word renders and the one compare
Word left without a PDF are not in v1. Generators for the competitor tools are the `competitors`
extra (`pip install 'neurotic-docx-bench[competitors]'`).

A second set, **`windows-v1`**, holds the Windows oracle of edition 2026-12. It covers the 1,000
`docx_to_pdf` cases of convert_1000: the same documents as v1, each with the PDF that Word for
Microsoft 365 on Windows 11 made of it. They live under `word_windows/` of the same dataset, and
`bench fixtures get windows-v1` puts them in `corpus/word_windows`. The scores against this oracle are in
[`results/edition_2612_winword/REPORT.md`](results/edition_2612_winword/REPORT.md), beside the Mac scores.

## Quick start (from a checkout)

Python 3.14 (`uv`), Node 26 + pnpm, LibreOffice 26.2.4.2 on `PATH`.

```bash
uv sync
pnpm install --frozen-lockfile   # workspace: root pin tree + the utils/ engine fallbacks + live-bench frontend
# (only for the visual_* playwright benchmarks:) cd harness/folio-viewer && bun install

uv run bench run --only jubarte-final-lossless --limit 5
uv run bench run
uv run bench docx-to-pdf --tool jubarte --tool rdocx --tool office2pdf --tool pdfitdown --tool doxx
```

Each `bench run`: resolve `tool_version` → generate → render → score → append `results/bench.jsonl` → gate vs snapshot.

```bash
uv run bench run --only docxodus --limit 5 --no-emit
uv run bench accept-scores jubarte
uv run bench render <docx-dir> <work-dir> -b soffice
uv run bench compare <candidate-pdfs> <oracle-pdfs> --tool name
```

### Try one fixture with your own tool

`bench try` scores any tool on one fixture of the tryout set (100 pairs drawn from the Word-exported corpus, `corpus/tryout/tryout_100.csv`) against the Word oracle, next to jubarte's precomputed output for the same pair. Nothing is written under `results/`.

```bash
uv run bench try list
uv run bench try run --random --task redline --tool "mytool {base} {next} -o {out}" --json out/try.json
uv run bench try run --fixture <pair_stem> --task convert --tool "mytool {input} -o {out}" --renderer soffice
uv run bench try fetch <pair_stem> --dest tryout_dl && uv run bench try run --root tryout_dl --fixture <pair_stem> --tool "..."
```

`--renderer passthrough` (default) expects the tool to write the PDF itself; `soffice` and `word` render a `.docx` output first. `--against` takes another command template or a PDF path instead of jubarte. `--seed` repeats a random pick. `scripts/tryout_jubarte.py` regenerates jubarte's outputs for the set (`bench try build-set` redraws it).

### The Word corpus

Word is the source of truth for PDFs. Everything Word produced lives under `corpus/word/`, tracked in this repository (docx and PDFs included) and the one source of truth. It was built by copy (`bench corpus build --origins`) from Word's working folders and, with `--fixtures`, from the jubarte-first `_fixtures` folder; those folders are not part of the repository. Only what Word finished is in: docx Word could not open, blacklisted stems and the compares touching them, rejected compares and, in the sets that are Word render runs, documents Word did not render to PDF are left out and listed per set in `PROVENANCE.json`. A PDF whose producer is not Word (LibreOffice, a tool's own writer) is refused.

The tree is laid out by provider and by the state of the docx, read from its XML:

```
corpus/word/
  clean/                      docx/  pdf/  pdf_prior/
  tracking_without_comments/  docx/  pdf/  pdf_prior/
  with_comments_clean/        docx/  pdf/  pdf_prior/
  with_comments_tracking/     docx/  pdf/  pdf_prior/
  documents.csv  comparisons.csv  pools/  notices/  PROVENANCE.json  README.md  MANIFEST.sha256.json
```

`pdf/` holds the current Word render of each docx, `pdf_prior/` the render an earlier Word build made of the same docx, under the same name. A comparison lives in the state of the compared docx.

Every file carries the id of the docx it represents, the first 10 hex digits of the sha256 of the docx bytes. A document is `<id>_<name>`; a Word compare of two documents is `<idA>_<a>__vs__<idB>_<b>_redline_<idC>`, idC being the compare's own id; the Word PDF shares its docx's stem. A tool's output for either is the Word stem plus `_<tool>`, and the scorer keys a candidate by stripping that suffix (`pipeline.redline_key`, `pipeline.render_key`). Names are lower-cased, folded to `[a-z0-9_-]` and cut at 48 characters; the original names are kept in `notices/RENAMED.csv` and in the `names` column of the tables. Byte-identical docx from several origins are one file with every origin name and set recorded on it; two different docx sharing an id fail the build.

| set | what |
| --- | --- |
| `sources_500` | docx-corpus documents with their Word PDF; the stems a later Word build re-rendered keep the earlier render under `pdf_prior/` |
| `en_pairs_500` | the English base/next documents; the first Word pass is the reference, the second pass only fills the stems the first lacks (`filled` in the provenance) |
| `redlines_a100_b10`, `redlines_en_500` | Word compares of those documents (`<base>__vs__<next>`) with the Word PDF of each compared document |
| `word_based`, `word_based_randomized`, `word_redlines_superdoc` | the documents of those folders and Word's compares of their pairs (resolved through `centralized_mapping.csv`) with the September 2026 Word renders of the compares |
| `word_based_0926`, `word_based_randomized_0926`, `word_redlines_superdoc_0926` | the September 2026 compare run: fresh compares of the same pairs with their Word PDFs, other bytes, so other documents |
| `nocomments`, `nocomments_randomized` | the July 2026 Word run with comments stripped: documents and compares with their Word PDFs |
| `fixtures_originals`, `fixtures_word_compares` | the jubarte-first fixtures and Word's compares of them (no Word PDF exists of either); built only with `--fixtures` |

`documents.csv` and `comparisons.csv` list every entry with its id, state, paths, sets, names, sha256 and PDF producer; `comparisons.csv` also carries `key`, `base_id` and `next_id`. `pools/<set>_pairs.csv` (key, base, next, docx, pdf, state) and `pools/<set>_renders.csv` are what `bench.yaml` points a run at. `notices/` holds the rename record, the naming note, the ODC-By-1.0 license and the origins' own notes and logs. `PROVENANCE.json` records origins, counts, what was left out and why, states and the docset id of each set; the tree is pinned by `MANIFEST.sha256.json`. docx and PDF files are gitignored and travel with `bench fixtures upload`; the tables, pools, notices, provenance and manifest are tracked.

```bash
uv run bench corpus build --dry-run     # plan against the origins, copy nothing
uv run bench corpus build               # copy (a clone on APFS), write tables, pools, notices, provenance, manifest
uv run bench corpus build --fixtures /path/to/jubarte-first/_fixtures   # the fixtures sets too
uv run bench corpus check               # verify corpus/word against its manifest (exit 1 on drift)
uv run bench corpus list                # the sets with counts, docset ids and what was left out
```

A destination file whose bytes changed is refused unless `--force`; `--only <set>` builds a subset (a comparison set needs its sources set in the selection).

---

## Scoring

1. Match candidate PDF to oracle PDF by `<base>_<next>` (redlines) or plain stem (`docx_to_pdf`, roundtrip). The denominator is the oracle document set (`results/docsets.json`); a document with no candidate output enters at 0 (intent-to-treat).
2. Raster each page at 144 DPI.
3. Score each page 0 to 100 as a weighted sum: SSIM 40, ink F1 20, edge IoU 15, colour 15, blob 10. A document scores 0.7 times its page mean plus 0.3 times its worst page; "Perfect (100)" counts documents within 1e-6 of 100.

Scoring core is a verbatim lift of [superdoc-visual-benchmarks](https://github.com/superdoc-dev/superdoc-visual-benchmarks); `tests/test_parity.py` checks byte-identical behaviour. Pages present on only one side enter at 0, ink-weighted (`pagefair-v2`), for script_redlines, accepted_changes and roundtrip; the visual_* benchmarks rank on the raw score because cross-engine repagination is expected there. Rank ties: adjacent rows tie when the paired bootstrap interval of their median difference includes 0.

Regression gate (CI tooling, not methodology): 100 always passes; a per-document drop vs the accepted snapshot warns; an aggregate mean or median drop beyond `eps = max(1e-4, 3 sigma)` from `results/noise_floor.json` fails. Promote with `uv run bench accept-scores <tool>`.

### Content cache

`bench run` reuses renders, page rasters and scored rows across runs from `.bench-cache/` (next to `results/`, git-ignored). Entries are keyed by content, never by path: candidate sha256, oracle sha256 (and base sha256 when a base PDF joins the row), DPI, renderer id, and a scorer fingerprint (sha256 over `score.py`, `score_v2.py`, `page_metrics.py`, `pipeline.py`, `raster.py`, the MuPDF build and the cache schema). Editing any scoring source or upgrading PyMuPDF invalidates every score entry on its own; nothing needs clearing by hand.

A row restored from the cache carries `cached: true` and no `raster_ns`/`score_ns`; a restored render has `cached: true` and no `duration_ns`. Timings (`render_s`, `raster_s`, `score_s`, the `visual_*` render-speed stats) therefore come only from fresh work. Rasters are still written under the run's work dir so galleries and diagnostics read them as before.

```bash
uv run bench run --no-cache        # score everything fresh (BENCH_NO_CACHE=1 does the same)
BENCH_CACHE_DIR=/fast/disk uv run bench run
uv run bench cache                 # root, entry counts, size, scorer fingerprint
uv run bench cache --clear
```

`bench compare` never reads the cache.

### Profiling the pipeline

`bench profile` times every stage (generate, render, raster, score) on a seeded sample of documents and prints, per run and benchmark, each stage's count, total, mean, median, p95, max and share of the run, plus the run's wall time and renderer. It is one uncached pass and never a result: nothing is appended to `results/bench.jsonl`, no gate runs, and recorded runs are not skipped.

```bash
uv run bench profile --run jubarte                     # 10 documents, seed 0
uv run bench profile --run jubarte --sample 25 --seed 3 --json out/profile.json
uv run bench profile --roundtrip --accept-compare      # time those stages too
```

The same `--sample` and `--seed` pick the same documents, so two profiles (before and after a scorer change, or CPU against a torch device) compare like for like.

### Torch backend for the scorer kernels

The scorer's two heaviest kernels, the CIEDE2000 colour distance and SSIM, have a torch port behind `--device` on `bench run`, `bench profile` and `bench compare` (the `gpu` extra: `uv sync --extra gpu`). The default is the skimage path, which the parity tests lock byte for byte; the torch path reproduces it within float32 tolerance and is checked against it by `tests/test_kernels.py`.

```bash
uv run bench profile --run jubarte --device mps      # Apple silicon
uv run bench run --device auto                       # cuda, then mps, else the numpy path
```

`auto` is silent when no GPU is present; `cpu`, `mps` and `cuda` fall back to the numpy path with one warning when torch or that device is unavailable. The device is exported as `BENCH_DEVICE` for the command's duration only, so worker processes inherit it; the backend id (`numpy`, `torch-mps`, ...) is part of the content-cache score key, the profile report (`scorer_backend`) and the hardware stamp on every result. On CPU the torch kernels are no faster per core than skimage (each pool worker is limited to its share of the cores), so `--device cpu` is for parity checks; the gain is on a GPU.

---

## Speed methodology

Data: `results/speed.jsonl`, `results/redline_speed_bench/`. Detail: [`docs/SPEED.md`](docs/SPEED.md).

| Mode | Measures |
| --- | --- |
| Warm in-process (`*-inproc`) | Compare work in one long-lived process |
| CLI | Process spawn + init + compare |
| WASM | In-process after load |
| Microbench | Small N × reps |

Large-N (`scripts/redline_speed_bench.ts`): up to 1000 unique `.docx` → 5000 pairs (Mulberry32 seed 42), warmup, `performance.now()`, failures excluded.

```bash
node --import tsx scripts/speed-bench.ts --pairs 30 --reps 3 --out results/speed.jsonl
pnpm run redline-speed-bench:warm
```

---

## Project map

```
bench.yaml                 # runs, pins, oracles
corpus/word/               # what Word produced, by document state (bench corpus build)
corpus/word_based/         # redline DOCX + LibreOffice oracle PDFs
corpus/no_comments_pdf_was_generated_by_word/  # Word-exported PDFs (docx_to_pdf)
corpus/no_comments_pdf_was_generated_by_word/renderer_corpus/  # Word/Jubarte/docxide PDFs
bench.registry.yaml        # tool identities (one id per spelling in every store)
results/bench.jsonl        # fidelity store (LFS)
results/converters.jsonl   # DOCX to PDF store (one line per report and tool)
results/docsets.json       # document set per benchmark (the ITT denominators)
results/retractions.jsonl  # runs that must never be ranked, with reasons
results/archive/           # legacy rows and their manifest (history only)
src/neurotic_docx_bench/
src/neurotic_docx_bench/ledger/         # registry, rows, policy, stats, tables, build (`bench report`)
scripts/release_views.py               # PEP 723 release-view build/check (includes results/release/)
scripts/
```

[`AGENTS.md`](AGENTS.md) · [`CONTRIBUTING.md`](CONTRIBUTING.md)

---

## Credits

This bench exists because these projects publish their work. Every tool is measured as published, at the version pinned in [`bench.yaml`](bench.yaml); a score is a measurement, not an endorsement. Licenses are as each project's repository states them on 2026-10-28.

### Tools measured

| Project | Author | License | What the bench uses it for |
| --- | --- | --- | --- |
| [jubarte-redlines](https://github.com/jandira-tech/jubarte-redlines) | Jandira Tech (author-affiliated) | AGPL-3.0 | redline generator (native CLI, WASM, lossless and AST lanes); DOCX→PDF converter |
| [Wordcraft CLI](https://github.com/storytold/wordcraft) | storytold (ArtCraft) | Apache-2.0 | redline generator |
| [docxodus](https://github.com/JSv4/docxodus) | JSv4 | MIT | redline generator (WASM `compareDocuments`, and its C# build in the speed lane) |
| [react-docxodus-viewer](https://github.com/JSv4/react-docxodus-viewer) | JSv4 | MIT | viewer for the `visual_*` benchmarks |
| [folio](https://github.com/stella/folio) (`@stll/folio-core`, `@stll/folio-react`) | stella | Apache-2.0 | redline generator; viewer for the `visual_*` benchmarks |
| [SuperDoc](https://github.com/Harbour-Enterprises/SuperDoc) (`superdoc-sdk`, `superdoc`) | Harbour Enterprises | AGPL-3.0 | redline generator (Python SDK); editor for the `visual_*` benchmarks |
| [superdoc-redlines](https://github.com/yuch85/superdoc-redlines) | yuch85 | Apache-2.0 | redline generator (SuperDoc headless extract→align→apply) |
| [docx-redline-js](https://github.com/AnsonLai/docx-redline-js) | AnsonLai | MIT | dropped in #88 (2026-10-28): migration-kit sibling dependency unavailable; historical results retained |
| [redlines](https://github.com/houfu/redlines) | Houfu Ang | MIT | text-diff redline baseline |
| [stemma](https://github.com/stemma-sh/stemma) | stemma-sh | Apache-2.0 | redline generator (`stemma compare`) |
| [safe-docx](https://github.com/UseJunior/safe-docx) | UseJunior | Apache-2.0 | redline generator (`compareDocuments`) |
| [docxide-pdf](https://github.com/sverrejb/docxide-pdf) | Sverre Johann Bjørke (sverrejb) | Apache-2.0 | DOCX→PDF converter; source of the second scorer's metrics (below) |
| [rdocx](https://github.com/tensorbee/rdocx) | tensorbee | MIT | DOCX→PDF converter |
| [office2pdf](https://github.com/developer0hye/office2pdf) | Yonghye Kwon (developer0hye) | Apache-2.0 | DOCX→PDF converter (Typst) |
| [PdfItDown](https://github.com/AstraBert/PdfItDown) | Clelia (Astra) Bertelli | MIT | DOCX→PDF converter (delegates to office2pdf) |
| [dxpdf](https://github.com/nerdy-pro/dxpdf) | Nerdy Production | MIT | DOCX→PDF converter |
| [doxx](https://github.com/bgreenwell/doxx) | Brandon Greenwell | MIT | listed converter; it has no PDF export, so it is never ranked |
| [libreoffice_convert_rust](https://gitcode.com/dnrops/libreoffice_convert_rust) | dnrops | MIT OR Apache-2.0 | DOCX→PDF converter (drives LibreOffice) |
| [PyMuPDF Pro](https://pymupdf.io/pro) | Artifex | commercial | DOCX→PDF converter, run unlicensed (first 3 pages only) |
| [LibreOffice](https://www.libreoffice.org/) | The Document Foundation | MPL-2.0 | the pinned renderer of the soffice lane and a converter |

### What the bench is built on

| Project | Author | License | What the bench uses it for |
| --- | --- | --- | --- |
| [superdoc-visual-benchmarks](https://github.com/superdoc-dev/superdoc-visual-benchmarks) | SuperDoc | AGPL-3.0 | the scoring core (`score.py`, `diff.py`, `raster.py`, reports), lifted verbatim |
| [docxide-pdf `tests/common/`](https://github.com/sverrejb/docxide-pdf) | sverrejb | Apache-2.0 | Jaccard and text-boundary page metrics, ported to `page_metrics.py` and held to upstream's frozen numbers by `tests/test_page_metrics.py` |
| [docx-revisions](https://github.com/balalofernandez/docx-revisions) | Alvaro Fernandez Moreno | MIT | Accept All / Reject All (`bench accept` / `reject`) until #232; edition 2026-12's first semantic scores were made with it |
| [nupunkt](https://github.com/alea-institute/nupunkt) | ALEA Institute | MIT | sentence segmentation for the `redlines` lane |
| [docx-corpus](https://huggingface.co/datasets/superdoc-dev/docx-corpus) | SuperDoc | see the dataset card | source documents for `bench try remote` and the corpus |
| [PyMuPDF](https://github.com/pymupdf/PyMuPDF) | Artifex | AGPL-3.0 | PDF rasterisation for both scorers |
| [scikit-image](https://scikit-image.org/) | the scikit-image team | BSD-3-Clause | CIEDE2000 and SSIM in the scorer |
| Microsoft Word | Microsoft | proprietary | the oracle: every reference redline, Accept/Reject and PDF. Word is a Microsoft trademark |

## License

Scoring core derived from [superdoc-visual-benchmarks](https://github.com/superdoc-dev/superdoc-visual-benchmarks). Those files stay **AGPL-3.0-only** and are listed in [`NOTICE`](NOTICE). Everything else in this repository is **Apache-2.0**. See [`LICENSE`](LICENSE). The scoring runs on the AGPL files, so a copy of the package that includes them has to meet the AGPL's terms as a whole.

Published scores are measurements, not endorsements. Microsoft Word is a trademark of Microsoft.
