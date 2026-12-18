# Edition 2026-12: consolidated partials (2026-12-06 02:45 UTC)

> Snapshot of 2026-12-06, kept as it was. The final tables are [REPORT.md](REPORT.md) (Word for Mac) and
> [../edition_2612_winword/REPORT.md](../edition_2612_winword/REPORT.md) (Word for Windows).

Figures are **scored (ITT)**: scored = over what the tool produced; ITT counts every failure as 0. Ranked by ITT mean.

## DOCX -> PDF (convert_1000, vs Word's PDFs): 64 lanes scored

| # | lane | runtime | mean | median | failures |
|---|---|---|---|---|---|
| 1 | docx-editor-2.42.1-best-effort | node | 79.75 (79.43) | 84.20 (84.19) | 4 |
| 2 | jubarte-0.21.0-python | python | 78.35 (78.35) | 81.88 (81.88) | 0 |
| 3 | jubarte-0.21.0-mcp-rust | native | 78.35 (78.35) | 81.88 (81.88) | 0 |
| 4 | jubarte-0.21.0 | native | 78.29 (78.29) | 81.88 (81.88) | 0 |
| 5 | jubarte-0.21.0-mcp-python | python | 76.80 (76.80) | 80.82 (80.82) | 0 |
| 6 | jubarte-0.21.0-wasm-node | node | 66.43 (66.43) | 68.58 (68.58) | 0 |
| 7 | jubarte-0.21.0-wasm-browser | browser | 66.43 (66.43) | 68.58 (68.58) | 0 |
| 8 | onlyoffice-docs-10.0.0.1 | docker | 66.01 (66.01) | 67.94 (67.94) | 0 |
| 9 | carbone-5.18.0-onlyoffice | docker | 65.85 (65.85) | 67.58 (67.58) | 0 |
| 10 | docx4j-17.3.7 | java | 63.75 (63.62) | 62.85 (62.73) | 2 |
| 11 | euro-office-9.3.8 | docker | 62.96 (62.96) | 62.33 (62.33) | 0 |
| 12 | ranuts-document-0.0.9 | browser | 62.64 (62.64) | 62.37 (62.37) | 0 |
| 13 | docxide-pdf-0.23.0-markup | native | 62.21 (62.21) | 60.93 (60.93) | 0 |
| 14 | carbone-5.18.0 | docker | 61.84 (61.84) | 59.04 (59.04) | 0 |
| 15 | wordcraft-cli-0.19.1 | native | 61.14 (61.14) | 58.86 (58.86) | 0 |
| 16 | ibisoffice-0.8.10 | native | 60.70 (60.64) | 56.86 (56.80) | 1 |
| 17 | collabora-code-26.04.6.2 | docker | 59.91 (59.91) | 56.50 (56.50) | 0 |
| 18 | gotenberg-9.11.1-markup | docker | 59.18 (59.18) | 55.24 (55.24) | 0 |
| 19 | stirling-pdf-3.5.0 | docker | 59.03 (59.03) | 59.84 (59.84) | 0 |
| 20 | libreoffice-wasm-2.7.2 | node | 59.03 (58.97) | 53.50 (53.47) | 1 |
| 21 | docxodus-17.1.0 | node | 59.23 (58.82) | 55.80 (55.42) | 7 |
| 22 | soffice-26.8.3 | native | 58.80 (58.80) | 57.04 (57.04) | 0 |
| 23 | libreoffice_convert_rust-0.1.0 | native | 58.80 (58.80) | 57.04 (57.04) | 0 |
| 24 | vibeoffice-2026.11.22 | browser | 58.09 (58.09) | 54.17 (54.17) | 0 |
| 25 | folio-react-0.42.8 | browser | 56.68 (56.51) | 51.45 (51.06) | 3 |
| 26 | convertx-0.20.0 | docker | 56.42 (56.42) | 53.34 (53.34) | 0 |
| 27 | carbone-5.18.0-ice | docker | 56.56 (56.17) | 50.78 (50.68) | 7 |
| 28 | genoffice-0.14.96 | electron | 55.68 (55.68) | 48.80 (48.80) | 0 |
| 29 | docxodus-17.1.0-docxodus-style | node | 55.65 (55.26) | 49.47 (49.19) | 7 |
| 30 | docx-editor-2.42.1 | node | 83.96 (55.08) | 86.14 (78.64) | 344 |
| 31 | jodconverter-5.1.1 | java | 62.12 (54.67) | 61.56 (55.87) | 120 |
| 32 | rdocx-0.17.0-markup | native | 55.08 (54.48) | 48.69 (48.35) | 11 |
| 33 | jubarte-js-0.2.0-mcp | node | 54.32 (54.32) | 46.81 (46.81) | 0 |
| 34 | jubarte-js-0.2.0 | node | 54.32 (54.32) | 46.81 (46.81) | 0 |
| 35 | jubarte-js-0.2.0-browser | browser | 53.30 (53.30) | 46.50 (46.50) | 0 |
| 36 | docx2pdf-converter-2.1.1-linux | node | 60.02 (52.76) | 56.69 (53.13) | 121 |
| 37 | gotenberg-9.11.1 | docker | 52.53 (52.48) | 49.27 (49.27) | 1 |
| 38 | docxide-pdf-0.23.0 | native | 52.33 (52.33) | 51.40 (51.40) | 0 |
| 39 | moalhaddar-docx-to-pdf-b532f3a | docker | 59.46 (52.21) | 55.85 (51.87) | 122 |
| 40 | docxodus-viewer-0.8.0 | browser | 51.05 (51.05) | 47.21 (47.21) | 0 |
| 41 | docboss-0.3.0 | python | 51.02 (50.97) | 47.15 (47.13) | 1 |
| 42 | officeimo-3.6.2 | dotnet | 54.59 (49.79) | 48.79 (46.97) | 88 |
| 43 | superdoc-editor-2.37.0 | browser | 48.95 (48.95) | 47.33 (47.33) | 0 |
| 44 | superdoc-editor-2.37.0-default | browser | 48.87 (48.87) | 47.33 (47.33) | 0 |
| 45 | rdocx-0.17.0 | native | 48.75 (48.21) | 45.87 (45.71) | 11 |
| 46 | office2pdf-0.11.1 | native | 47.66 (47.66) | 43.61 (43.61) | 0 |
| 47 | docxodus-viewer-0.8.0-default | browser | 47.51 (47.51) | 46.23 (46.23) | 0 |
| 48 | pymupdf-pro-1.28.2 | python | 46.47 (45.17) | 46.59 (46.13) | 28 |
| 49 | calligra-26.08.3 | docker | 43.67 (42.62) | 41.37 (41.15) | 24 |
| 50 | xdocreport-2.2.0 | java | 43.45 (41.58) | 41.11 (40.76) | 43 |
| 51 | edentext-0.16.0-vector | electron | 41.59 (41.55) | 40.14 (40.07) | 1 |
| 52 | calibre-9.19.0 | native | 41.08 (40.92) | 40.51 (40.47) | 4 |
| 53 | abiword-3.0.8 | docker | 41.22 (40.11) | 40.70 (40.37) | 27 |
| 54 | minipdf-0.43.2 | dotnet | 39.67 (39.67) | 40.89 (40.89) | 0 |
| 55 | calibre-9.19.0-default | native | 39.23 (39.15) | 37.83 (37.80) | 2 |
| 56 | dxpdf-0.8.1 | native | 47.55 (38.95) | 46.68 (43.69) | 181 |
| 57 | docx-preview-0.4.1 | browser | 36.84 (36.84) | 37.01 (37.01) | 0 |
| 58 | pdfitdown-4.2.0 | python | 36.38 (36.20) | 37.35 (37.27) | 5 |
| 59 | pandoc-3.14 | native | 37.03 (36.07) | 37.24 (37.04) | 26 |
| 60 | phpword-1.4.0-mpdf | docker | 39.53 (35.90) | 37.53 (36.73) | 92 |
| 61 | doc-ops-mcp-0.3.8 | node | 35.89 (35.89) | 35.43 (35.43) | 0 |
| 62 | edentext-0.16.0 | browser | 54.38 (29.74) | 53.27 (36.83) | 453 |
| 63 | shiva-1.4.9 | native | 29.42 (15.45) | 31.75 (3.28) | 475 |
| 64 | doxx-0.1.4 | native | 0.00 (0.00) | 0.00 (0.00) | 1000 |

## Redlines vs Word's compare (redline_1000): 37 lanes scored

| # | lane | redlines written | Word PDFs (reused) | mean | median | <50 (ITT) |
|---|---|---|---|---|---|---|
| 1 | jubarte-0.21.0-wasm-browser | 1000 | 994 (991) | 76.15 (75.69) | 84.23 (84.22) | 164 |
| 2 | jubarte-0.21.0-wasm-node | 1000 | 991 (3) | 76.20 (75.51) | 84.24 (84.22) | 164 |
| 3 | jubarte-0.21.0-mcp-rust | 1000 | 994 (994) | 75.83 (75.38) | 84.30 (84.28) | 175 |
| 4 | jubarte-0.21.0-cli | 1000 | 994 (659) | 75.83 (75.38) | 84.30 (84.28) | 175 |
| 5 | jubarte-0.21.0-python | 1000 | 993 (3) | 75.76 (75.23) | 84.21 (84.16) | 164 |
| 6 | jubarte-0.21.0-mcp-python | 1000 | 994 (993) | 75.68 (75.22) | 84.18 (84.15) | 163 |
| 7 | jubarte-0.21.0-inproc | 1000 | 994 (994) | 75.68 (75.22) | 84.18 (84.15) | 163 |
| 8 | docxodus-csharp-17.1.0 | 1000 | 975 (2) | 73.30 (71.46) | 81.68 (81.26) | 218 |
| 9 | docxodus-csharp-17.1.0-readme-api | 1000 | 975 (975) | 73.27 (71.44) | 81.68 (81.24) | 218 |
| 10 | docxodus-17.1.0 | 1000 | 975 (0) | 73.27 (71.44) | 81.67 (81.24) | 218 |
| 11 | docxodus-17.1.0-browser | 1000 | 975 (975) | 73.27 (71.44) | 81.67 (81.24) | 218 |
| 12 | python-redlines-3.0.0-docxodus | 1000 | 975 (2) | 73.25 (71.42) | 81.95 (81.31) | 218 |
| 13 | jubarte-js-0.2.0-mcp | 1000 | 985 (28) | 69.88 (68.83) | 74.29 (73.50) | 241 |
| 14 | jubarte-js-0.2.0-lossless-browser | 1000 | 985 (0) | 69.84 (68.80) | 74.13 (73.53) | 241 |
| 15 | jubarte-js-0.2.0-lossless | 1000 | 985 (1) | 69.84 (68.79) | 74.13 (73.53) | 242 |
| 16 | docx-editor-2.42.1 | 914 | 888 (0) | 60.66 (53.86) | 56.12 (51.43) | 474 |
| 17 | jubarte-js-0.2.0-ast-browser | 1000 | 828 (3) | 63.97 (52.96) | 64.04 (53.19) | 448 |
| 18 | jubarte-js-0.2.0-ast | 1000 | 818 (0) | 63.76 (52.16) | 63.90 (52.66) | 456 |
| 19 | wordcraft-0.19.1 | 1000 | 966 (0) | 47.75 (46.13) | 43.32 (42.43) | 649 |
| 20 | python-redlines-3.0.0-ooxmlpowertools | 980 | 965 (0) | 47.24 (45.59) | 42.30 (41.78) | 706 |
| 21 | folio-0.89.0-emit | 899 | 866 (440) | 50.87 (44.05) | 46.70 (42.90) | 626 |
| 22 | unoserver-3.7 | 823 | 801 (0) | 53.13 (42.56) | 49.84 (44.74) | 601 |
| 23 | redlines-0.6.2 | 986 | 986 (0) | 39.58 (39.03) | 39.37 (39.24) | 831 |
| 24 | docx-redline-js-0.11.3 | 864 | 864 (0) | 41.75 (36.07) | 41.40 (38.12) | 748 |
| 25 | adeu-4.2.1 | 608 | 606 (0) | 48.09 (29.14) | 48.33 (33.37) | 732 |
| 26 | safe-docx-0.26.1 | 517 | 469 (0) | 58.14 (27.27) | 55.65 (0.00) | 668 |
| 27 | folio-0.89.0 | 448 | 440 (0) | 61.57 (27.09) | 62.29 (0.00) | 683 |
| 28 | safe-docx-0.26.1-mcp | 457 | 416 (0) | 58.91 (24.51) | 56.79 (0.00) | 693 |
| 29 | stemma-0.9.0 | 269 | 269 (0) | 72.08 (19.39) | 73.27 (0.00) | 737 |
| 30 | genoffice-0.14.96 | 1000 | 290 (3) | 63.04 (18.28) | 62.63 (0.00) | 755 |
| 31 | superdoc-node-2.34.0 | 136 | 136 (5) | 65.01 (8.84) | 62.54 (0.00) | 868 |
| 32 | superdoc-2.34.0 | 136 | 136 (0) | 64.86 (8.82) | 62.57 (0.00) | 868 |
| 33 | superdoc-rust-2.34.0 | 136 | 136 (5) | 64.86 (8.82) | 62.57 (0.00) | 868 |
| 34 | paper-docx-0.2.1 | 2 | 2 (0) | 86.41 (0.17) | 86.41 (0.00) | 998 |
| 35 | betteroffice-0.6.1 | 0 | 0 (0) | (0.00) | (0.00) | 1000 |
| 36 | word-identity (calibration) | 1000 | 977 (0) | 87.06 (85.06) | 84.99 (84.99) | 32 |
| 37 | null-baseline (calibration) | 1000 | 1000 (3) | 38.30 (38.30) | 38.45 (38.45) | 743 |

Not scored yet: 0 redline lanes (waiting for Word's PDFs or scoring), then the accept/reject tracks. Detail: [REPORT.md](REPORT.md), method: [RUN.md](RUN.md).
