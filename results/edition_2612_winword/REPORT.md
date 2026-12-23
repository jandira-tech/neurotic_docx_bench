# Edition 2026-12 against Word for Windows (2026-12-23 03:30 UTC)

The same tool outputs as the Mac edition ([REPORT.md](../edition_2612/REPORT.md)), scored against **Microsoft Word for Microsoft 365 on Windows 11** (Parallels VM, Word 16.0.20625) instead of Word for Mac. Only Word's work was redone: its PDFs of the convert set, its compares of the redline set, its PDFs of every lane's redline and its Accept/Reject All. The Mac scores are unchanged and stay the primary publication; this page offers both side by side. Δ is Windows minus Mac.

Word's compare is the same call on both machines: `Document.Compare` (AppleScript `compare` on the Mac, COM on Windows), new document, format changes detected, author "1". An earlier Windows run used `Application.CompareDocuments`, which lays out a replaced block deletion-first and so differs from the Mac oracle by construction; it was redone on 2026-12-14 and its outputs are kept under `results/compare_winword/*_comparedocuments`.

Fonts: every font embedded in the Windows PDFs is the VM's own (Arial 7.07, Calibri 6.27, Times New Roman 7.13, Segoe UI; Office cloud fonts such as Aptos 2.01 from the VM's Office font cache), against the Mac's Arial 5.01, Calibri 6.20 and no Segoe UI. All fonts are embedded, so scoring on the Mac never substitutes a Mac font.

## DOCX → PDF (convert_1000)

Where the tool ran: **Windows** = the tool's Windows build of the same version, run on the VM (docs/WINCONVERT.md); **Linux container** = no Windows build exists, so the PDFs are the Mac-hosted container's, whose fonts come from its image.

91 of 91 lanes scored: 71 Windows; 20 Linux container.

| lane | tool ran on | Windows-oracle mean | median | scored | Mac-oracle mean | median | scored | Δ mean | scorer |
|---|---|---|---|---|---|---|---|---|---|
| docx4j-17.3.9-configured | Windows | 77.25 | 82.16 | 1000 | 78.52 | 83.15 | 1000 | -1.27 | torch-mps |
| docxide-pdf-0.23.2-fonts-markup | Windows | 74.76 | 81.98 | 1000 | 72.73 | 79.98 | 1000 | +2.03 | torch-mps |
| docxide-pdf-0.23.0-markup | Windows | 73.09 | 81.17 | 1000 | 62.21 | 60.93 | 1000 | +10.88 | torch-mps |
| docx-editor-2.42.1-best-effort | Windows | 72.75 | 80.21 | 999 | 79.43 | 84.19 | 996 | -6.68 | torch-mps |
| docx4j-17.3.9 | Windows | 72.01 | 81.23 | 1000 | 70.46 | 77.79 | 1000 | +1.55 | torch-mps |
| officeimo-4.0.1 | Windows | 67.56 | 68.60 | 999 | 70.58 | 74.83 | 1000 | -3.02 | torch-mps |
| wordcraft-cli-0.19.1 | Windows | 67.44 | 73.27 | 1000 | 61.14 | 58.86 | 1000 | +6.31 | torch-mps |
| f-office-0.4.2 | Windows | 67.20 | 67.01 | 1000 | 59.45 | 60.29 | 1000 | +7.75 | torch-mps |
| f-office-0.4.2-mcp | Windows | 67.20 | 67.01 | 1000 | 59.45 | 60.29 | 1000 | +7.75 | torch-mps |
| jubarte-0.21.0-mcp-python | Windows | 67.10 | 66.82 | 1000 | 76.80 | 80.82 | 1000 | -9.69 | torch-mps |
| jubarte-0.21.0 | Windows | 66.91 | 66.66 | 1000 | 78.29 | 81.88 | 1000 | -11.38 | torch-mps |
| jubarte-0.21.0-mcp-rust | Windows | 66.91 | 66.66 | 1000 | 78.35 | 81.88 | 1000 | -11.45 | torch-mps |
| jubarte-0.21.0-python | Windows | 66.91 | 66.66 | 1000 | 78.35 | 81.88 | 1000 | -11.45 | torch-mps |
| onlyoffice-docs-10.0.0.1 | Linux container | 66.11 | 69.84 | 1000 | 66.01 | 67.94 | 1000 | +0.11 | torch-mps |
| ibisoffice-0.8.12 | Windows | 66.05 | 67.36 | 999 | 62.66 | 60.81 | 999 | +3.39 | torch-mps |
| carbone-5.20.0-onlyoffice | Linux container | 65.54 | 68.58 | 1000 | 65.85 | 67.58 | 1000 | -0.30 | torch-mps |
| carbone-5.18.0-onlyoffice | Linux container | 65.54 | 68.58 | 1000 | 65.85 | 67.58 | 1000 | -0.30 | torch-cuda |
| docx4j-17.3.7 | Windows | 65.19 | 66.45 | 993 | 63.62 | 62.73 | 998 | +1.57 | torch-mps |
| libreoffice_convert_rust-0.1.0 | Windows | 64.66 | 68.25 | 1000 | 58.80 | 57.04 | 1000 | +5.86 | torch-mps |
| soffice-26.8.3 | Windows | 64.66 | 68.23 | 1000 | 58.80 | 57.04 | 1000 | +5.86 | torch-mps |
| jubarte-0.21.0-wasm-browser | Windows | 64.42 | 63.58 | 1000 | 66.43 | 68.58 | 1000 | -2.01 | torch-mps |
| jubarte-0.21.0-wasm-node | Windows | 64.42 | 63.58 | 1000 | 66.43 | 68.58 | 1000 | -2.01 | torch-mps |
| jodconverter-5.1.1 | Windows | 64.25 | 67.81 | 995 | 54.67 | 55.87 | 880 | +9.58 | torch-mps |
| euro-office-9.3.8 | Linux container | 62.94 | 63.79 | 1000 | 62.96 | 62.33 | 1000 | -0.02 | torch-mps |
| f-office-core-0.4.2-browser | Windows | 62.67 | 63.93 | 1000 | 60.46 | 63.52 | 1000 | +2.21 | torch-mps |
| f-office-core-0.4.2-node | Windows | 62.67 | 63.93 | 1000 | 60.46 | 63.52 | 1000 | +2.21 | torch-mps |
| ranuts-document-0.0.9 | Windows | 62.63 | 63.80 | 1000 | 62.64 | 62.37 | 1000 | -0.02 | torch-mps |
| ibisoffice-0.8.10 | Windows | 61.96 | 58.17 | 999 | 60.64 | 56.80 | 999 | +1.32 | torch-mps |
| carbone-5.18.0 | Linux container | 61.52 | 59.31 | 1000 | 61.84 | 59.04 | 1000 | -0.32 | torch-mps |
| carbone-5.20.0 | Linux container | 61.52 | 59.31 | 1000 | 61.84 | 59.04 | 1000 | -0.32 | torch-mps |
| docxide-pdf-0.23.2-fonts | Windows | 60.94 | 62.76 | 1000 | 59.03 | 61.83 | 1000 | +1.91 | torch-mps |
| stirling-pdf-3.5.0 | Windows | 60.78 | 61.21 | 1000 | 59.03 | 59.84 | 1000 | +1.75 | torch-mps |
| collabora-code-26.04.6.2 | Linux container | 59.79 | 56.28 | 1000 | 59.91 | 56.50 | 1000 | -0.12 | torch-mps |
| docxide-pdf-0.23.0 | Windows | 59.76 | 61.39 | 1000 | 52.33 | 51.40 | 1000 | +7.43 | torch-mps |
| gotenberg-9.15.0-markup | Linux container | 59.26 | 55.22 | 999 | 59.49 | 55.53 | 999 | -0.23 | torch-mps |
| rdocx-0.18.0-sysfonts-markup | Windows | 59.13 | 54.23 | 999 | 60.75 | 59.11 | 999 | -1.63 | torch-mps |
| gotenberg-9.11.1-markup | Linux container | 58.98 | 54.73 | 1000 | 59.18 | 55.24 | 1000 | -0.20 | torch-mps |
| libreoffice-wasm-2.7.2 | Windows | 58.73 | 54.13 | 999 | 58.97 | 53.47 | 999 | -0.24 | torch-mps |
| carbone-5.20.0-ice-fonts | Linux container | 58.36 | 53.78 | 1000 | 59.30 | 55.14 | 1000 | -0.95 | torch-mps |
| carbone-5.20.0-ice | Linux container | 58.26 | 53.82 | 1000 | 59.05 | 54.65 | 1000 | -0.79 | torch-mps |
| docx2pdf-converter-c13fb94-linux | Linux container | 58.01 | 53.37 | 1000 | 57.98 | 53.41 | 1000 | +0.03 | torch-mps |
| convertx-0.20.0 | Linux container | 56.30 | 53.20 | 1000 | 56.42 | 53.34 | 1000 | -0.13 | torch-mps |
| docxodus-17.1.0 | Windows | 56.14 | 52.44 | 993 | 58.82 | 55.42 | 993 | -2.68 | torch-mps |
| carbone-5.18.0-ice | Linux container | 55.62 | 50.18 | 993 | 56.17 | 50.68 | 993 | -0.55 | torch-cuda |
| vibeoffice-2026.11.22 | Windows | 55.44 | 51.59 | 1000 | 58.09 | 54.17 | 1000 | -2.65 | torch-mps |
| rdocx-0.17.0-markup | Windows | 54.43 | 48.56 | 989 | 54.48 | 48.35 | 989 | -0.04 | torch-mps |
| jubarte-js-0.2.0 | Windows | 53.71 | 46.76 | 1000 | 54.32 | 46.81 | 1000 | -0.62 | torch-mps |
| jubarte-js-0.2.0-mcp | Windows | 53.71 | 46.76 | 1000 | 54.32 | 46.81 | 1000 | -0.62 | torch-mps |
| folio-react-0.42.8 | Windows | 53.49 | 49.06 | 997 | 56.51 | 51.06 | 997 | -3.02 | torch-mps |
| jubarte-js-0.2.0-browser | Windows | 52.90 | 46.47 | 1000 | 53.30 | 46.50 | 1000 | -0.40 | torch-mps |
| docx2pdf-converter-2.1.1-linux | Linux container | 52.89 | 53.27 | 879 | 52.76 | 53.13 | 879 | +0.13 | torch-mps |
| gotenberg-9.15.0 | Linux container | 52.58 | 49.26 | 999 | 52.75 | 49.66 | 999 | -0.17 | torch-mps |
| docxodus-17.1.0-docxodus-style | Windows | 52.34 | 47.81 | 992 | 55.26 | 49.19 | 993 | -2.92 | torch-mps |
| gotenberg-9.11.1 | Linux container | 52.33 | 49.02 | 999 | 52.48 | 49.27 | 999 | -0.15 | torch-mps |
| moalhaddar-docx-to-pdf-b532f3a | Linux container | 52.31 | 52.27 | 878 | 52.21 | 51.87 | 878 | +0.11 | torch-mps |
| genoffice-0.14.96 | Windows | 51.21 | 47.63 | 997 | 55.68 | 48.80 | 1000 | -4.47 | torch-mps |
| rdocx-0.18.0-sysfonts | Windows | 51.11 | 47.54 | 1000 | 51.98 | 48.15 | 999 | -0.87 | torch-mps |
| genoffice-0.14.953 | Windows | 50.97 | 47.73 | 970 | 56.42 | 49.12 | 999 | -5.44 | torch-mps |
| docxodus-viewer-0.8.0 | Windows | 50.59 | 46.36 | 998 | 51.05 | 47.21 | 1000 | -0.46 | torch-mps |
| officeimo-3.6.2 | Windows | 49.10 | 46.71 | 898 | 49.79 | 46.97 | 912 | -0.69 | torch-mps |
| docboss-0.3.0 | Windows | 49.06 | 45.59 | 999 | 50.97 | 47.13 | 999 | -1.91 | torch-mps |
| rdocx-0.17.0 | Windows | 48.23 | 45.79 | 989 | 48.21 | 45.71 | 989 | +0.02 | torch-mps |
| office2pdf-0.11.1 | Windows | 47.36 | 43.42 | 1000 | 47.66 | 43.61 | 1000 | -0.30 | torch-mps |
| superdoc-editor-2.37.0-default | Windows | 47.04 | 46.61 | 1000 | 48.87 | 47.33 | 1000 | -1.83 | torch-mps |
| docxodus-viewer-0.8.0-default | Windows | 46.91 | 45.61 | 1000 | 47.51 | 46.23 | 1000 | -0.60 | torch-mps |
| superdoc-editor-2.37.0 | Windows | 46.52 | 46.25 | 1000 | 48.95 | 47.33 | 1000 | -2.43 | torch-mps |
| pymupdf-office-2.2 | Windows | 45.27 | 46.24 | 972 | 45.17 | 46.13 | 972 | +0.09 | torch-mps |
| pymupdf-pro-1.28.2 | Windows | 45.27 | 46.24 | 972 | 45.17 | 46.13 | 972 | +0.10 | torch-mps |
| dxpdf-0.8.1 | Windows | 44.03 | 45.89 | 819 | 38.95 | 43.69 | 819 | +5.08 | torch-mps |
| docx-editor-2.42.1 | Windows | 43.11 | 53.80 | 549 | 55.08 | 78.64 | 656 | -11.96 | torch-mps |
| xdocreport-2.2.0 | Windows | 42.98 | 41.00 | 959 | 41.58 | 40.76 | 957 | +1.39 | torch-mps |
| calligra-26.08.3 | Linux container | 42.55 | 41.19 | 976 | 42.62 | 41.15 | 976 | -0.07 | torch-cuda |
| calibre-9.19.0 | Windows | 41.36 | 40.83 | 997 | 40.92 | 40.47 | 996 | +0.44 | torch-mps |
| edentext-0.16.0-vector | Windows | 41.16 | 40.09 | 998 | 41.55 | 40.07 | 999 | -0.39 | torch-mps |
| minipdf-0.43.2 | Windows | 40.07 | 41.09 | 1000 | 39.67 | 40.89 | 1000 | +0.40 | torch-mps |
| abiword-3.0.8 | Linux container | 40.06 | 40.47 | 973 | 40.11 | 40.37 | 973 | -0.05 | torch-mps |
| weavon-0.3.1 | Windows | 38.26 | 37.91 | 1000 | 38.20 | 37.87 | 1000 | +0.06 | torch-mps |
| calibre-9.19.0-default | Windows | 38.23 | 37.44 | 979 | 39.15 | 37.80 | 998 | -0.92 | torch-mps |
| pandoc-3.14-weasyprint | Windows | 37.90 | 37.89 | 1000 | 37.83 | 37.72 | 1000 | +0.07 | torch-mps |
| weavon-0.2.0 | Windows | 37.89 | 38.06 | 1000 | 37.76 | 37.88 | 1000 | +0.14 | torch-mps |
| weavon-0.3.1-mcp | Windows | 37.80 | 37.99 | 999 | 37.71 | 37.84 | 1000 | +0.09 | torch-mps |
| weavon-0.3.0 | Windows | 37.80 | 37.93 | 1000 | 37.68 | 37.79 | 1000 | +0.12 | torch-mps |
| weavon-0.2.0-mcp | Windows | 37.77 | 38.06 | 996 | 37.64 | 37.88 | 996 | +0.14 | torch-mps |
| docx-preview-0.4.1 | Windows | 36.73 | 37.09 | 1000 | 36.84 | 37.01 | 1000 | -0.11 | torch-mps |
| pdfitdown-4.2.0 | Windows | 36.31 | 37.26 | 995 | 36.20 | 37.27 | 995 | +0.11 | torch-mps |
| pandoc-3.14 | Windows | 36.18 | 37.39 | 974 | 36.07 | 37.04 | 974 | +0.11 | torch-mps |
| phpword-1.4.0-mpdf | Windows | 35.88 | 36.80 | 908 | 35.90 | 36.73 | 908 | -0.01 | torch-mps |
| doc-ops-mcp-0.3.8 | Windows | 35.70 | 35.15 | 1000 | 35.89 | 35.43 | 1000 | -0.19 | torch-mps |
| pandoc-3.14-tectonic | Windows | 34.78 | 37.03 | 937 | 34.65 | 36.80 | 937 | +0.13 | torch-mps |
| edentext-0.16.0 | Windows | 28.42 | 36.19 | 547 | 29.74 | 36.83 | 547 | -1.33 | torch-mps |
| shiva-1.4.9 | Windows | 15.46 | 3.19 | 525 | 15.45 | 3.28 | 525 | +0.01 | torch-mps |

## Redlines vs Word's compare (redline_1000)

| lane | scored | mean (scored) | ITT mean | ITT median | Mac ITT mean | Mac ITT median | Δ ITT mean |
|---|---|---|---|---|---|---|---|
| word-identity | 998 | 85.08 | 85.08 | 84.86 | 85.06 | 84.99 | +0.02 |
| jubarte-0.21.0-inproc | 998 | 74.64 | 74.64 | 84.31 | 75.22 | 84.15 | -0.58 |
| jubarte-0.21.0-mcp-python | 998 | 74.64 | 74.64 | 84.31 | 75.22 | 84.15 | -0.58 |
| jubarte-0.21.0-python | 998 | 74.64 | 74.64 | 84.31 | 75.23 | 84.16 | -0.60 |
| jubarte-0.21.0-wasm-browser | 998 | 74.52 | 74.52 | 83.84 | 75.69 | 84.22 | -1.17 |
| jubarte-0.21.0-wasm-node | 998 | 74.52 | 74.52 | 83.84 | 75.51 | 84.22 | -1.00 |
| jubarte-0.21.0-cli | 998 | 73.33 | 73.33 | 83.78 | 75.38 | 84.28 | -2.05 |
| jubarte-0.21.0-mcp-rust | 998 | 73.33 | 73.33 | 83.78 | 75.38 | 84.28 | -2.05 |
| docxodus-csharp-17.1.0 | 998 | 71.49 | 71.49 | 80.98 | 71.46 | 81.26 | +0.02 |
| docxodus-csharp-17.1.0-readme-api | 998 | 71.46 | 71.46 | 80.81 | 71.44 | 81.24 | +0.02 |
| docxodus-17.1.0-browser | 998 | 71.41 | 71.41 | 80.93 | 71.44 | 81.24 | -0.03 |
| docxodus-17.1.0 | 998 | 71.41 | 71.41 | 80.93 | 71.44 | 81.24 | -0.03 |
| python-redlines-3.0.0-docxodus | 998 | 70.97 | 70.97 | 80.60 | 71.42 | 81.31 | -0.45 |
| jubarte-js-0.2.0-lossless | 998 | 67.93 | 67.93 | 72.85 | 68.79 | 73.53 | -0.86 |
| jubarte-js-0.2.0-mcp | 998 | 67.84 | 67.84 | 72.55 | 68.83 | 73.50 | -0.99 |
| jubarte-js-0.2.0-lossless-browser | 998 | 67.82 | 67.82 | 72.62 | 68.80 | 73.53 | -0.98 |
| docx-editor-2.42.1 | 906 | 61.03 | 55.41 | 52.80 | 53.86 | 51.43 | +1.54 |
| jubarte-js-0.2.0-ast | 859 | 63.03 | 54.25 | 54.53 | 52.16 | 52.66 | +2.09 |
| jubarte-js-0.2.0-ast-browser | 859 | 62.96 | 54.19 | 54.13 | 52.96 | 53.19 | +1.23 |
| genoffice-0.14.953 | 998 | 51.22 | 51.22 | 47.41 | 51.24 | 47.10 | -0.02 |
| wordcraft-0.19.1 | 965 | 47.68 | 46.10 | 42.63 | 46.13 | 42.43 | -0.03 |
| python-redlines-3.0.0-ooxmlpowertools | 967 | 46.99 | 45.53 | 41.57 | 45.59 | 41.78 | -0.06 |
| folio-0.89.0-emit | 884 | 50.32 | 44.57 | 42.90 | 44.05 | 42.90 | +0.52 |
| unoserver-3.7 | 811 | 52.73 | 42.85 | 44.67 | 42.56 | 44.74 | +0.30 |
| weavon-0.3.1 | 998 | 41.81 | 41.81 | 40.20 | 41.76 | 40.17 | +0.05 |
| weavon-0.2.0 | 989 | 41.57 | 41.19 | 40.03 | 41.18 | 40.11 | +0.01 |
| rdocx-0.18.0-best-effort | 927 | 44.10 | 40.96 | 39.47 | 40.77 | 39.48 | +0.20 |
| redlines-0.6.2 | 984 | 39.72 | 39.16 | 39.47 | 39.03 | 39.24 | +0.13 |
| null-baseline | 998 | 38.19 | 38.19 | 38.78 | 38.30 | 38.45 | -0.10 |
| docx-redline-js-0.11.3 | 863 | 41.76 | 36.11 | 38.28 | 36.07 | 38.12 | +0.04 |
| adeu-4.2.1 | 606 | 47.85 | 29.05 | 33.32 | 29.14 | 33.37 | -0.09 |
| safe-docx-0.26.1 | 469 | 58.02 | 27.27 | 0.00 | 27.27 | 0.00 | +0.00 |
| folio-0.89.0 | 440 | 61.33 | 27.04 | 0.00 | 27.09 | 0.00 | -0.05 |
| safe-docx-0.26.1-mcp | 416 | 58.74 | 24.49 | 0.00 | 24.51 | 0.00 | -0.02 |
| stemma-0.9.0 | 269 | 72.11 | 19.44 | 0.00 | 19.39 | 0.00 | +0.05 |
| genoffice-0.14.96 | 290 | 63.61 | 18.48 | 0.00 | 18.28 | 0.00 | +0.20 |
| rdocx-0.18.0 | 176 | 62.26 | 10.98 | 0.00 | 10.98 | 0.00 | -0.00 |
| superdoc-node-2.34.0 | 136 | 64.72 | 8.82 | 0.00 | 8.84 | 0.00 | -0.02 |
| superdoc-rust-2.34.0 | 136 | 64.68 | 8.81 | 0.00 | 8.82 | 0.00 | -0.01 |
| superdoc-2.34.0 | 136 | 64.67 | 8.81 | 0.00 | 8.82 | 0.00 | -0.01 |
| paper-docx-0.2.1 | 2 | 78.35 | 0.16 | 0.00 | 0.17 | 0.00 | -0.02 |
| betteroffice-0.6.1 | 0 |  | 0.00 | 0.00 | 0.00 | 0.00 | +0.00 |

## Accept all (redline_1000)

| lane | pairs | scored | no Windows oracle | ITT mean | ITT median | Mac ITT mean | Δ ITT mean |
|---|---|---|---|---|---|---|---|
| word-identity | 107 | 107 | 0 | 100.00 | 100.00 | 96.28 | +3.72 |
| jubarte-0.21.0-wasm-browser | 107 | 107 | 0 | 90.70 | 99.06 | 89.18 | +1.52 |
| jubarte-0.21.0-wasm-node | 107 | 107 | 0 | 90.70 | 99.06 | 89.64 | +1.06 |
| jubarte-0.21.0-cli | 107 | 107 | 0 | 90.29 | 98.27 | 89.64 | +0.65 |
| jubarte-0.21.0-mcp-rust | 107 | 107 | 0 | 90.29 | 98.27 | 89.52 | +0.78 |
| jubarte-0.21.0-inproc | 107 | 107 | 0 | 90.02 | 98.74 | 89.52 | +0.50 |
| jubarte-0.21.0-mcp-python | 107 | 107 | 0 | 90.02 | 98.74 | 89.07 | +0.95 |
| jubarte-0.21.0-python | 107 | 107 | 0 | 90.02 | 98.74 | 90.01 | +0.00 |
| docxodus-csharp-17.1.0-readme-api | 107 | 107 | 0 | 89.82 | 97.63 | 90.31 | -0.49 |
| docxodus-17.1.0-browser | 107 | 107 | 0 | 89.53 | 97.88 | 89.70 | -0.17 |
| docxodus-17.1.0 | 107 | 107 | 0 | 89.53 | 97.88 | 89.70 | -0.17 |
| docxodus-csharp-17.1.0 | 107 | 107 | 0 | 89.19 | 97.58 | 89.66 | -0.48 |
| python-redlines-3.0.0-docxodus | 107 | 107 | 0 | 88.92 | 97.63 | 90.99 | -2.07 |
| jubarte-js-0.2.0-lossless | 107 | 107 | 0 | 88.01 | 96.54 | 86.70 | +1.31 |
| jubarte-js-0.2.0-mcp | 107 | 107 | 0 | 87.35 | 94.41 | 86.70 | +0.66 |
| jubarte-js-0.2.0-lossless-browser | 107 | 107 | 0 | 87.28 | 95.38 | 86.70 | +0.58 |
| docx-editor-2.42.1 | 107 | 96 | 0 | 77.71 | 89.37 | 77.57 | +0.14 |
| genoffice-0.14.953 | 107 | 106 | 0 | 76.35 | 86.93 | 75.19 | +1.16 |
| jubarte-js-0.2.0-ast-browser | 107 | 99 | 0 | 75.00 | 80.45 | 76.43 | -1.43 |
| jubarte-js-0.2.0-ast | 107 | 99 | 0 | 74.78 | 80.01 | 76.44 | -1.66 |
| python-redlines-3.0.0-ooxmlpowertools | 107 | 101 | 0 | 66.05 | 55.16 | 65.00 | +1.05 |
| folio-0.89.0-emit | 107 | 99 | 0 | 65.33 | 56.78 | 64.66 | +0.67 |
| wordcraft-0.19.1 | 107 | 99 | 0 | 62.12 | 51.94 | 59.41 | +2.71 |
| safe-docx-0.26.1 | 107 | 68 | 0 | 52.89 | 62.80 | 51.49 | +1.40 |
| weavon-0.3.1 | 107 | 106 | 0 | 51.03 | 48.26 | 50.07 | +0.95 |
| rdocx-0.18.0-best-effort | 107 | 91 | 0 | 49.70 | 47.75 | 48.77 | +0.93 |
| weavon-0.2.0 | 107 | 106 | 0 | 49.53 | 48.25 | 49.41 | +0.12 |
| folio-0.89.0 | 107 | 67 | 0 | 48.86 | 48.27 | 47.44 | +1.42 |
| safe-docx-0.26.1-mcp | 107 | 61 | 0 | 48.24 | 59.54 | 46.32 | +1.92 |
| redlines-0.6.2 | 107 | 101 | 0 | 44.63 | 48.20 | 44.30 | +0.33 |
| null-baseline | 107 | 107 | 0 | 42.54 | 47.57 | 41.52 | +1.02 |
| unoserver-3.7 | 107 | 55 | 0 | 41.54 | 40.36 | 40.73 | +0.81 |
| docx-redline-js-0.11.3 | 107 | 94 | 0 | 40.51 | 46.31 | 39.47 | +1.04 |
| adeu-4.2.1 | 107 | 71 | 0 | 37.36 | 45.34 | 37.02 | +0.34 |
| stemma-0.9.0 | 107 | 35 | 0 | 31.87 | 0.00 | 31.13 | +0.74 |
| genoffice-0.14.96 | 107 | 38 | 0 | 30.93 | 0.00 | 28.89 | +2.03 |
| rdocx-0.18.0 | 107 | 19 | 0 | 16.96 | 0.00 | 16.49 | +0.47 |
| superdoc-2.34.0 | 107 | 8 | 0 | 7.35 | 0.00 | 6.90 | +0.45 |
| superdoc-node-2.34.0 | 107 | 8 | 0 | 7.35 | 0.00 | 6.90 | +0.45 |
| superdoc-rust-2.34.0 | 107 | 8 | 0 | 7.35 | 0.00 | 6.90 | +0.45 |
| betteroffice-0.6.1 | 107 | 0 | 0 | 0.00 | 0.00 |  |  |
| paper-docx-0.2.1 | 107 | 0 | 0 | 0.00 | 0.00 | 0.00 | +0.00 |

## Reject all (redline_1000)

| lane | pairs | scored | no Windows oracle | ITT mean | ITT median | Mac ITT mean | Δ ITT mean |
|---|---|---|---|---|---|---|---|
| word-identity | 105 | 105 | 0 | 100.00 | 100.00 | 98.43 | +1.57 |
| jubarte-0.21.0-inproc | 105 | 104 | 0 | 86.88 | 94.86 | 87.56 | -0.67 |
| jubarte-0.21.0-mcp-python | 105 | 104 | 0 | 86.88 | 94.86 | 87.05 | -0.17 |
| jubarte-0.21.0-python | 105 | 104 | 0 | 86.88 | 94.86 | 87.44 | -0.56 |
| jubarte-0.21.0-cli | 105 | 104 | 0 | 86.77 | 96.43 | 86.78 | -0.00 |
| jubarte-0.21.0-mcp-rust | 105 | 104 | 0 | 86.77 | 96.43 | 87.56 | -0.78 |
| jubarte-0.21.0-wasm-browser | 105 | 104 | 0 | 86.75 | 96.21 | 88.03 | -1.28 |
| jubarte-0.21.0-wasm-node | 105 | 104 | 0 | 86.75 | 96.21 | 86.77 | -0.01 |
| null-baseline | 105 | 105 | 0 | 85.50 | 93.75 | 84.59 | +0.91 |
| python-redlines-3.0.0-docxodus | 105 | 104 | 0 | 83.47 | 98.25 | 83.84 | -0.37 |
| docxodus-17.1.0-browser | 105 | 104 | 0 | 83.31 | 97.32 | 82.22 | +1.08 |
| docxodus-17.1.0 | 105 | 104 | 0 | 83.31 | 97.32 | 82.22 | +1.08 |
| docxodus-csharp-17.1.0-readme-api | 105 | 104 | 0 | 82.63 | 97.32 | 82.81 | -0.18 |
| docxodus-csharp-17.1.0 | 105 | 104 | 0 | 82.63 | 97.73 | 82.57 | +0.06 |
| jubarte-js-0.2.0-mcp | 105 | 103 | 0 | 80.18 | 89.23 | 80.28 | -0.10 |
| jubarte-js-0.2.0-lossless-browser | 105 | 103 | 0 | 80.12 | 89.60 | 80.28 | -0.15 |
| jubarte-js-0.2.0-lossless | 105 | 103 | 0 | 79.53 | 84.09 | 80.28 | -0.74 |
| folio-0.89.0-emit | 105 | 92 | 0 | 77.83 | 97.60 | 76.69 | +1.14 |
| docx-editor-2.42.1 | 105 | 95 | 0 | 75.76 | 92.61 | 75.23 | +0.53 |
| jubarte-js-0.2.0-ast-browser | 105 | 99 | 0 | 71.21 | 76.92 | 70.37 | +0.84 |
| jubarte-js-0.2.0-ast | 105 | 99 | 0 | 71.20 | 78.73 | 70.37 | +0.83 |
| docx-redline-js-0.11.3 | 105 | 85 | 0 | 63.62 | 74.09 | 62.08 | +1.54 |
| python-redlines-3.0.0-ooxmlpowertools | 105 | 101 | 0 | 63.01 | 51.34 | 63.22 | -0.21 |
| rdocx-0.18.0-best-effort | 105 | 95 | 0 | 62.96 | 54.50 | 62.82 | +0.13 |
| adeu-4.2.1 | 105 | 74 | 0 | 62.50 | 85.05 | 61.65 | +0.85 |
| wordcraft-0.19.1 | 105 | 90 | 0 | 61.41 | 66.43 | 67.30 | -5.89 |
| genoffice-0.14.953 | 105 | 105 | 0 | 60.01 | 48.92 | 58.48 | +1.53 |
| folio-0.89.0 | 105 | 65 | 0 | 57.49 | 85.05 | 57.11 | +0.38 |
| weavon-0.3.1 | 105 | 97 | 0 | 47.17 | 47.83 | 51.13 | -3.95 |
| weavon-0.2.0 | 105 | 98 | 0 | 47.12 | 47.85 | 50.35 | -3.24 |
| redlines-0.6.2 | 105 | 100 | 0 | 45.41 | 48.05 | 44.50 | +0.91 |
| safe-docx-0.26.1 | 105 | 59 | 0 | 45.28 | 52.65 | 45.12 | +0.16 |
| safe-docx-0.26.1-mcp | 105 | 56 | 0 | 43.76 | 50.58 | 43.05 | +0.72 |
| unoserver-3.7 | 105 | 57 | 0 | 33.29 | 39.80 | 33.33 | -0.04 |
| stemma-0.9.0 | 105 | 36 | 0 | 33.20 | 0.00 | 33.73 | -0.53 |
| genoffice-0.14.96 | 105 | 47 | 0 | 32.58 | 0.00 | 31.18 | +1.40 |
| rdocx-0.18.0 | 105 | 21 | 0 | 19.53 | 0.00 | 19.60 | -0.06 |
| superdoc-2.34.0 | 105 | 13 | 0 | 12.08 | 0.00 | 12.06 | +0.01 |
| superdoc-node-2.34.0 | 105 | 13 | 0 | 11.84 | 0.00 | 12.06 | -0.22 |
| superdoc-rust-2.34.0 | 105 | 13 | 0 | 11.84 | 0.00 | 12.06 | -0.22 |
| betteroffice-0.6.1 | 105 | 0 | 0 | 0.00 | 0.00 |  |  |
| paper-docx-0.2.1 | 105 | 0 | 0 | 0.00 | 0.00 | 0.00 | +0.00 |
