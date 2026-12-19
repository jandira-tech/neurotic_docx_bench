# Edition 2612 status (2026-12-06 02:45 UTC)

> Snapshot of 2026-12-06, kept as it was. The final tables are [REPORT.md](REPORT.md) (Word for Mac) and
> [../edition_2612_winword/REPORT.md](../edition_2612_winword/REPORT.md) (Word for Windows).

## Redlines (redline_1000)

| lane | redlines | generate failures | Word PDFs | reused PDFs | score |
|---|---|---|---|---|---|
| jubarte-0.21.0-cli | 1000 | 0 | 994 | 659 | mean 75.83345177331678, median 84.30488681427124 |
| docxodus-17.1.0 | 1000 | 0 | 975 | 0 | mean 73.27078915658564, median 81.67174439729604 |
| jubarte-0.21.0-wasm-node | 1000 | 0 | 991 | 3 | mean 76.1977445074341, median 84.24402071335658 |
| jubarte-0.21.0-python | 1000 | 0 | 993 | 3 | mean 75.76427212257228, median 84.20758101185862 |
| stemma-0.9.0 | 269 | 731 | 269 | 0 | mean 72.08295147167924, median 73.2650488765684 |
| safe-docx-0.26.1 | 517 | 483 | 469 | 0 | mean 58.137019213325566, median 55.65469871213914 |
| redlines-0.6.2 | 986 | 14 | 986 | 0 | mean 39.579264798330655, median 39.36855640540895 |
| folio-0.89.0 | 448 |  | 440 | 0 | mean 61.571661808013076, median 62.286897144269325 |
| docxodus-csharp-17.1.0 | 1000 | 0 | 975 | 2 | mean 73.29518455627625, median 81.67554456593413 |
| jubarte-js-0.2.0-lossless | 1000 | 0 | 985 | 1 | mean 69.83659147344109, median 74.12968241069562 |
| jubarte-js-0.2.0-ast | 1000 | 0 | 818 | 0 | mean 63.764372107591825, median 63.90357995711902 |
| jubarte-js-0.2.0-mcp | 1000 | 0 | 985 | 28 | mean 69.88171252982254, median 74.28572388312995 |
| jubarte-0.21.0-wasm-browser | 1000 | 0 | 994 | 991 | mean 76.14666257735392, median 84.22556121691173 |
| jubarte-js-0.2.0-lossless-browser | 1000 | 0 | 985 | 0 | mean 69.84468741118131, median 74.12968241069562 |
| jubarte-js-0.2.0-ast-browser | 1000 | 0 | 828 | 3 | mean 63.96528729172897, median 64.03547011569536 |
| docxodus-17.1.0-browser | 1000 | 0 | 975 | 975 | mean 73.27078915658564, median 81.67174439729604 |
| jubarte-0.21.0-mcp-python | 1000 | 0 | 994 | 993 | mean 75.67636858627687, median 84.18266061621482 |
| safe-docx-0.26.1-mcp | 457 | 543 | 416 | 0 | mean 58.914662145957635, median 56.79191707950679 |
| wordcraft-0.19.1 | 1000 | 0 | 966 | 0 | mean 47.75440109064977, median 43.32050323805869 |
| jubarte-0.21.0-inproc | 1000 | 0 | 994 | 994 | mean 75.67636858627687, median 84.18266061621482 |
| jubarte-0.21.0-mcp-rust | 1000 | 0 | 994 | 994 | mean 75.83374144445425, median 84.30488681427124 |
| superdoc-2.34.0 | 136 | 864 | 136 | 0 | mean 64.85611513254061, median 62.56874515095703 |
| superdoc-node-2.34.0 | 136 | 864 | 136 | 5 | mean 65.00663059112888, median 62.54119210101308 |
| docx-redline-js-0.11.3 | 864 | 136 | 864 | 0 | mean 41.74997027289073, median 41.4020117957325 |
| null-baseline | 1000 |  | 1000 | 3 | mean 38.29756119525035, median 38.44845991281865 |
| word-identity | 1000 |  | 977 | 0 | mean 87.06172347065723, median 84.99355559108372 |
| python-redlines-3.0.0-docxodus | 1000 | 0 | 975 | 2 | mean 73.24848991421351, median 81.94659021652467 |
| python-redlines-3.0.0-ooxmlpowertools | 980 | 20 | 965 | 0 | mean 47.2384380252628, median 42.2978261030682 |
| superdoc-rust-2.34.0 | 136 | 864 | 136 | 5 | mean 64.85611513254061, median 62.56874515095703 |
| docx-editor-2.42.1 | 914 | 86 | 888 | 0 | mean 60.657736823097586, median 56.11809410114492 |
| genoffice-0.14.96 | 1000 | 0 | 290 | 3 | mean 63.04478454331264, median 62.63286302528252 |
| adeu-4.2.1 | 608 | 392 | 606 | 0 | mean 48.08659324010357, median 48.32977118134333 |
| unoserver-3.7 | 823 | 177 | 801 | 0 | mean 53.12764580040301, median 49.841646039412225 |
| betteroffice-0.6.1 | 0 | 1000 | 0 | 0 |  |
| paper-docx-0.2.1 | 2 | 998 | 2 | 0 | mean 86.40768832689923, median 86.40768832689923 |
| folio-0.89.0-emit | 899 |  | 866 | 440 | mean 50.87132136592279, median 46.70357417800156 |

## Conversions (convert_1000, ITT over 1000)

| lane | version | scored | failures | mean | median |
|---|---|---|---|---|---|
| abiword-3.0.8 | AbiWord 3.0.8 (Alpine edge package in Docker, --to=pdf) | 973 | 27 | 40.1091 | 40.3737 |
| calibre-9.19.0-default | calibre 9.19.0 (ebook-convert, macOS app, defaults) | 998 | 2 | 39.1478 | 37.8048 |
| calibre-9.19.0 | calibre 9.19.0 (ebook-convert, macOS app; document page setup, no cover/font rescaling/min line height) | 996 | 4 | 40.9205 | 40.47 |
| calligra-26.08.3 | Calligra 26.08.3 (Alpine edge package in Docker, calligraconverter to application/pdf) | 976 | 24 | 42.6217 | 41.152 |
| carbone-5.18.0-ice | Carbone 5.18.0 CE (docker full-5.18.0-L26.2-O9.0-C156, converter I: Carbone ICE, /render/template convertTo pdf) | 993 | 7 | 56.1685 | 50.6793 |
| carbone-5.18.0-onlyoffice | Carbone 5.18.0 CE (docker full-5.18.0-L26.2-O9.0-C156, converter O: OnlyOffice 9.0.4, /render/template convertTo pdf) | 1000 | 0 | 65.8474 | 67.578 |
| carbone-5.18.0 | Carbone 5.18.0 CE (docker full-5.18.0-L26.2-O9.0-C156, converter L: LibreOffice 26.2.7.1 (Carbone build), /render/template convertTo pdf) | 1000 | 0 | 61.8384 | 59.0364 |
| collabora-code-26.04.6.2 | Collabora Online CODE 26.04.6.2 (docker collabora/code sha256:a2f5d4e8, Collabora Office 26.04.6.2, /cool/convert-to/pdf defaults) | 1000 | 0 | 59.9089 | 56.5028 |
| convertx-0.20.0 | ConvertX 0.20.0 (docker, LibreOffice 26.8.1.1, web flow upload -> convert pdf,libreoffice) | 1000 | 0 | 56.4217 | 53.3397 |
| doc-ops-mcp-0.3.8 | doc-ops-mcp 0.3.8 (npm MCP server: convert_docx_to_pdf, then playwright-mcp's page.pdf defaults, as it instructs) | 1000 | 0 | 35.8946 | 35.4303 |
| docboss-0.3.0 | docboss 0.3.0 (PyPI wheel, render_pages scale 2, PNG pages in a PDF) | 999 | 1 | 50.9708 | 47.1274 |
| docx-editor-2.42.1-best-effort | @docx-editor.dev/docx-to-pdf 2.42.1 (fidelityPolicy best-effort) | 996 | 4 | 79.4298 | 84.1861 |
| docx-editor-2.42.1 | @docx-editor.dev/docx-to-pdf 2.42.1 (defaults: strict) | 656 | 344 | 55.0761 | 78.6355 |
| docx-preview-0.4.1 | docx-preview-0.4.1 (browser editor, editors/README.md) | 1000 | 0 | 36.8399 | 37.0121 |
| docx2pdf-converter-2.1.1-linux | docx2pdf-converter 2.1.1 (npm; Linux path: unoconv, Debian bookworm LibreOffice 7.4.7) | 879 | 121 | 52.7619 | 53.1335 |
| docx4j-17.3.7 | docx4j 17.3.7 (export-fo via Apache FOP, Docx4J.toPDF defaults, OpenJDK 27) | 998 | 2 | 63.6202 | 62.7332 |
| docxide-pdf-0.23.0-markup | docxide-pdf 0.23.0 (crates.io), --markup | 1000 | 0 | 62.2103 | 60.9343 |
| docxide-pdf-0.23.0 | docxide-pdf 0.23.0 | 1000 | 0 | 52.3349 | 51.3969 |
| docxodus-17.1.0-docxodus-style | docxodus 17.1.0 (@docxodus/export), --review-profile markup --markup-presentation docxodus --comments margin | 993 | 7 | 55.2566 | 49.1901 |
| docxodus-17.1.0 | @docxodus/export 17.1.0 (docxodus 17.1.0) | 993 | 7 | 58.8196 | 55.4173 |
| docxodus-viewer-0.8.0-default | docxodus-viewer-0.8.0-default (browser editor, editors/README.md) | 1000 | 0 | 47.5067 | 46.2315 |
| docxodus-viewer-0.8.0 | docxodus-viewer-0.8.0 (browser editor, editors/README.md) | 1000 | 0 | 51.0495 | 47.2112 |
| doxx-0.1.4 | doxx 0.1.4 | 0 | 1000 | 0.0 | 0.0 |
| dxpdf-0.8.1 | dxpdf 0.8.1 | 819 | 181 | 38.945 | 43.6897 |
| edentext-0.16.0-vector | EdenText 0.16.0 (desktop app, Vector PDF beta) | 999 | 1 | 41.5472 | 40.071 |
| edentext-0.16.0 | EdenText 0.16.0 (embed API, export('pdf') raster, headless Chromium) | 547 | 453 | 29.7439 | 36.8308 |
| euro-office-9.3.8 | Euro-Office DocumentServer 9.3.8 (docker ghcr.io/euro-office/documentserver sha256:0f19cb67, x2t 2.5.565.0, Conversion API docx -> pdf defaults) | 1000 | 0 | 62.9618 | 62.3272 |
| folio-react-0.42.8 | folio-react-0.42.8 (browser editor, editors/README.md) | 997 | 3 | 56.5098 | 51.0619 |
| genoffice-0.14.96 | GenOffice 0.14.96 (macOS arm64 release, its genoffice CLI: convert --to pdf, defaults) | 1000 | 0 | 55.6805 | 48.8003 |
| gotenberg-9.11.1-markup | gotenberg 9.11.1 (docker, LibreOffice 26.8.3.1, /forms/libreoffice/convert showTrackedChanges=true) | 1000 | 0 | 59.1759 | 55.2413 |
| gotenberg-9.11.1 | gotenberg 9.11.1 (docker, LibreOffice 26.8.3.1, /forms/libreoffice/convert defaults) | 999 | 1 | 52.4795 | 49.2741 |
| ibisoffice-0.8.10 | ibisOffice 0.8.10 (macOS release, --export pdf) | 999 | 1 | 60.6429 | 56.8018 |
| jodconverter-5.1.1 | jodconverter-cli 5.1.1 (docker ndb/jodconverter:5.1.1, Debian LibreOffice 26.8.3.1, defaults + -t 300) | 880 | 120 | 54.6658 | 55.8674 |
| jubarte-0.21.0-mcp-python | jubarte-docx[mcp] 0.21.0 (jubarte-mcp, docx_render pdf) | 1000 | 0 | 76.7959 | 80.8168 |
| jubarte-0.21.0-mcp-rust | jubarte 0.21.0 (jubarte mcp, docx_convert to pdf, revisions word) | 1000 | 0 | 78.3521 | 81.8829 |
| jubarte-0.21.0-python | jubarte-docx 0.21.0 (PyPI), jubarte.docx_to_pdf | 1000 | 0 | 78.3521 | 81.8829 |
| jubarte-0.21.0-wasm-browser | jubarte-wasm 0.21.0 (npm), web target in Chromium | 1000 | 0 | 66.4323 | 68.5841 |
| jubarte-0.21.0-wasm-node | jubarte-wasm 0.21.0 (npm), node target | 1000 | 0 | 66.4323 | 68.5841 |
| jubarte-0.21.0 | jubarte 0.21.0+e90681c | 1000 | 0 | 78.2856 | 81.8829 |
| jubarte-js-0.2.0-browser | jubarte-js 0.2.0 (1b3a4614), browser build in Chromium | 1000 | 0 | 53.3025 | 46.5024 |
| jubarte-js-0.2.0-mcp | jubarte-js 0.2.0 (1b3a4614), MCP docx_to_pdf | 1000 | 0 | 54.3214 | 46.8122 |
| jubarte-js-0.2.0 | jubarte-js 0.2.0 (1b3a4614), Node library docxToPdf | 1000 | 0 | 54.3214 | 46.8122 |
| libreoffice-wasm-2.7.2 | @matbee/libreoffice-converter 2.7.2 (LibreOffice WASM, bentopdf 2.8.12's Word-to-PDF engine; Node worker, defaults) | 999 | 1 | 58.967 | 53.4727 |
| libreoffice_convert_rust-0.1.0 | LibreOffice Convert Rust v0.1.0 | 1000 | 0 | 58.7956 | 57.0432 |
| minipdf-0.43.2 | MiniPdf.Cli 0.43.2 (.NET 10 tool, defaults) | 1000 | 0 | 39.6681 | 40.8949 |
| moalhaddar-docx-to-pdf-b532f3a | moalhaddar/docx-to-pdf b532f3a (image sha256:279d0b47, LibreOffice 7.4.7) | 878 | 122 | 52.2062 | 51.8703 |
| office2pdf-0.11.1 | office2pdf 0.11.1 | 1000 | 0 | 47.6609 | 43.6079 |
| officeimo-3.6.2 | OfficeIMO.Word.Pdf 3.6.2 (.NET 10, WordDocument.Load + SaveAsPdf, defaults) | 912 | 88 | 49.7899 | 46.9701 |
| onlyoffice-docs-10.0.0.1 | ONLYOFFICE Docs Community 10.0.0.1 (docker onlyoffice/documentserver:10.0.0.1 sha256:ca17889f, Conversion API docx -> pdf defaults) | 1000 | 0 | 66.0053 | 67.9425 |
| pandoc-3.14 | pandoc 3.14 (--pdf-engine typst 0.15.1) | 974 | 26 | 36.0701 | 37.0362 |
| pdfitdown-4.2.0 | pdfitdown 4.0.0 | 995 | 5 | 36.2025 | 37.2728 |
| phpword-1.4.0-mpdf | PHPWord 1.4.0 (docker, PHP 8.4.28, PDF writer via mPDF 8.3.2, defaults) | 908 | 92 | 35.8968 | 36.729 |
| pymupdf-pro-1.28.2 | pymupdf-pro 1.28.2 (unlicensed, first 3 pages) | 972 | 28 | 45.1704 | 46.134 |
| ranuts-document-0.0.9 | ranuts/document 0.0.9 (ghcr image sha256:fd71a0a4; OnlyOffice 2.5.565.0) | 1000 | 0 | 62.6419 | 62.3676 |
| rdocx-0.17.0-markup | rdocx-cli 0.17.0 (crates.io), convert --to pdf --revision-view tracked | 989 | 11 | 54.4785 | 48.3506 |
| rdocx-0.17.0 | rdocx 0.17.0 | 989 | 11 | 48.2096 | 45.7081 |
| shiva-1.4.9 | shiva 1.4.9 (CLI from git 2ef25a52, typst PDF writer) | 525 | 475 | 15.4479 | 3.2831 |
| soffice-26.8.3 | LibreOffice 26.8.3 | 1000 | 0 | 58.7956 | 57.0432 |
| stirling-pdf-3.5.0 | Stirling-PDF 3.5.0 (docker 3.5.0-fat, Stirling Office Convert 0.5.0, /api/v1/convert/file/pdf defaults) | 1000 | 0 | 59.0347 | 59.8407 |
| superdoc-editor-2.37.0-default | superdoc-editor-2.37.0-default (browser editor, editors/README.md) | 1000 | 0 | 48.8678 | 47.3257 |
| superdoc-editor-2.37.0 | superdoc-editor-2.37.0 (browser editor, editors/README.md) | 1000 | 0 | 48.9489 | 47.3257 |
| vibeoffice-2026.11.22 | VibeOffice Quire v2026.11.22-6657e9 (web app, Export to PDF, headless Chromium) | 1000 | 0 | 58.0938 | 54.1689 |
| wordcraft-cli-0.19.1 | wordcraft-cli 0.19.1 | 1000 | 0 | 61.1375 | 58.8615 |
| xdocreport-2.2.0 | XDocReport 2.2.0 (fr.opensagres.poi.xwpf.converter.pdf: POI XWPF + iText 2.1.7, PdfOptions.create() defaults, OpenJDK 27) | 957 | 43 | 41.5834 | 40.7626 |

Word queue: empty; done: jubarte-0.21.0-cli, docxodus-17.1.0, docxodus-17.1.0-browser, jubarte-0.21.0-wasm-node, jubarte-0.21.0-wasm-browser, jubarte-0.21.0-python, docxodus-csharp-17.1.0, jubarte-0.21.0-mcp-python, wordcraft-0.19.1, stemma-0.9.0, redlines-0.6.2, jubarte-js-0.2.0-ast, betteroffice-0.6.1, paper-docx-0.2.1, jubarte-js-0.2.0-ast-browser, jubarte-js-0.2.0-lossless-browser, docx-redline-js-0.11.3, jubarte-0.21.0-inproc, jubarte-js-0.2.0-lossless, jubarte-js-0.2.0-mcp, jubarte-0.21.0-mcp-rust, folio-0.89.0, folio-0.89.0-emit, safe-docx-0.26.1, safe-docx-0.26.1-mcp, superdoc-2.34.0, superdoc-node-2.34.0, python-redlines-3.0.0-docxodus, python-redlines-3.0.0-ooxmlpowertools, superdoc-rust-2.34.0, docx-editor-2.42.1, null-baseline, word-identity, accept:jubarte-0.21.0-cli, reject:jubarte-0.21.0-cli, accept:docxodus-17.1.0, reject:docxodus-17.1.0, accept:docxodus-17.1.0-browser, reject:docxodus-17.1.0-browser, accept:jubarte-0.21.0-wasm-node, reject:jubarte-0.21.0-wasm-node, accept:jubarte-0.21.0-wasm-browser, reject:jubarte-0.21.0-wasm-browser, accept:jubarte-0.21.0-python, reject:jubarte-0.21.0-python, accept:docxodus-csharp-17.1.0, reject:docxodus-csharp-17.1.0, accept:jubarte-0.21.0-mcp-python, reject:jubarte-0.21.0-mcp-python, accept:wordcraft-0.19.1, reject:wordcraft-0.19.1, accept:stemma-0.9.0, reject:stemma-0.9.0, accept:redlines-0.6.2, reject:redlines-0.6.2, accept:jubarte-js-0.2.0-ast, reject:jubarte-js-0.2.0-ast, accept:jubarte-js-0.2.0-ast-browser, reject:jubarte-js-0.2.0-ast-browser, accept:jubarte-js-0.2.0-lossless-browser, reject:jubarte-js-0.2.0-lossless-browser, accept:docx-redline-js-0.11.3, reject:docx-redline-js-0.11.3, accept:jubarte-0.21.0-inproc, reject:jubarte-0.21.0-inproc, accept:jubarte-js-0.2.0-lossless, reject:jubarte-js-0.2.0-lossless, accept:jubarte-js-0.2.0-mcp, reject:jubarte-js-0.2.0-mcp, accept:jubarte-0.21.0-mcp-rust, reject:jubarte-0.21.0-mcp-rust, accept:folio-0.89.0, reject:folio-0.89.0, accept:folio-0.89.0-emit, reject:folio-0.89.0-emit, accept:safe-docx-0.26.1, reject:safe-docx-0.26.1, accept:safe-docx-0.26.1-mcp, reject:safe-docx-0.26.1-mcp, accept:superdoc-2.34.0, reject:superdoc-2.34.0, accept:superdoc-node-2.34.0, reject:superdoc-node-2.34.0, accept:null-baseline, reject:null-baseline, accept:word-identity, reject:word-identity, accept:python-redlines-3.0.0-docxodus, reject:python-redlines-3.0.0-docxodus, accept:python-redlines-3.0.0-ooxmlpowertools, reject:python-redlines-3.0.0-ooxmlpowertools, accept:superdoc-rust-2.34.0, reject:superdoc-rust-2.34.0, accept:docx-editor-2.42.1, reject:docx-editor-2.42.1, adeu-4.2.1, accept:adeu-4.2.1, reject:adeu-4.2.1, unoserver-3.7, accept:unoserver-3.7, reject:unoserver-3.7, genoffice-0.14.96, accept:genoffice-0.14.96, reject:genoffice-0.14.96, accept:paper-docx-0.2.1, reject:paper-docx-0.2.1, docxodus-csharp-17.1.0-readme-api, accept:docxodus-csharp-17.1.0-readme-api, reject:docxodus-csharp-17.1.0-readme-api
