# Edition 2026-12: every tool, its newest release, every interface (2026-12-31 05:47 UTC)

Sets: redline_1000 (Word for Mac compares; Word renders both sides) and convert_1000 (Word's own PDFs).
Method, versions and rules: [RUN.md](RUN.md). ITT counts every missing redline, Word export or PDF as 0;
"scored" figures are over what was scored. Calibration rows are not tools.
redline_1000 is redline_600 plus 400 compares drawn from the rest of the pool; the 600 hold the 234
curated jubarte.pro cases and score higher for every tool, so both subsets are shown.
Primary scores are unchanged. The last redline column and the last tracks column are a secondary,
colour-free score: the same scorer with the colour term (weight 0.15) taken out of every page score.
Word colours revisions by author per session, so revision colour in a redline is partly a lottery;
see RUN.md, "Revision colour is a lottery in redline scores". Conversions carry no revisions and keep one score.
Semantic: the bench accepts (rejects) every change of the redline with its own neutral machinery and checks the
text equals the next (base) document; "semantic ok" is the share of pairs where both hold (ITT, n = 989;
per-lane detail in [FUNCTIONAL.md](FUNCTIONAL.md)). Known limits: the neutral resolver and functional lens cover w:ins and w:del in word/document.xml only; they do not resolve moves (w:moveFrom/w:moveTo), inserted or deleted table rows, merged or split paragraphs, or formatting changes, so valid redlines using those constructs (including Word's own compares) can fail. Parts outside word/document.xml (headers, footers, notes, comments) are not scored and may be wrong even when body-text redlines pass. Headline semantic *_ok scores collapse whitespace (only strict comparison preserves boundary whitespace, and even strict comparison ignores whitespace-only paragraphs because the extractor drops them before comparison), so whitespace-only differences at run or paragraph boundaries pass, whereas missing separators still fail.

## Redlines vs Word's compare (redline_1000)

| lane | status | redlines | gen. failures | Word PDFs (reused) | scored | mean: scored (ITT) | median: scored (ITT) | =100 | >=90 | <50 (ITT) | ink Jaccard med. | ITT mean, 600 subset | ITT mean, 400 added | gen. s (median) | colour-free ITT mean (median) | semantic ok % (accept / reject) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| jubarte-0.21.0-wasm-browser | scored | 1000 | 0 | 994 (991) | 994 | 76.15 (75.69) | 84.23 (84.22) | 99 | 208 | 164 | 0.944 | 74.99 | 76.74 | 0.093 | 85.18 (97.94) | 97.2 (97.7 / 99.0) |
| jubarte-0.21.0-wasm-node | scored | 1000 | 0 | 991 (3) | 991 | 76.20 (75.51) | 84.24 (84.22) | 95 | 206 | 164 | 0.944 | 74.87 | 76.47 | 0.098 | 85.04 (97.94) | 97.2 (97.7 / 99.0) |
| jubarte-0.21.0-mcp-rust | scored | 1000 | 0 | 994 (994) | 994 | 75.83 (75.38) | 84.30 (84.28) | 96 | 209 | 175 | 0.944 | 75.55 | 75.12 | 0.174 | 84.77 (98.06) | 97.2 (97.7 / 99.0) |
| jubarte-0.21.0-cli | scored | 1000 | 0 | 994 (659) | 994 | 75.83 (75.38) | 84.30 (84.28) | 96 | 209 | 175 | 0.944 | 75.55 | 75.12 | 0.047 | 84.77 (98.06) | 97.2 (97.7 / 99.0) |
| jubarte-0.21.0-python | scored | 1000 | 0 | 993 (3) | 993 | 75.76 (75.23) | 84.21 (84.16) | 79 | 183 | 164 | 0.936 | 74.61 | 76.17 | 0.062 | 85.06 (97.92) | 97.2 (97.7 / 99.0) |
| jubarte-0.21.0-mcp-python | scored | 1000 | 0 | 994 (993) | 994 | 75.68 (75.22) | 84.18 (84.15) | 73 | 176 | 163 | 0.936 | 74.66 | 76.07 | 0.297 | 85.16 (97.94) | 97.2 (97.7 / 99.0) |
| jubarte-0.21.0-inproc | scored | 1000 | 0 | 994 (994) | 994 | 75.68 (75.22) | 84.18 (84.15) | 73 | 176 | 163 | 0.936 | 74.66 | 76.07 | 4.305 | 85.16 (97.94) | 97.2 (97.7 / 99.0) |
| docxodus-csharp-17.1.0 | scored | 1000 | 0 | 975 (2) | 975 | 73.30 (71.46) | 81.68 (81.26) | 76 | 180 | 218 | 0.857 | 70.69 | 72.62 | 0.081 | 80.70 (94.56) | 98.3 (99.3 / 98.8) |
| docxodus-csharp-17.1.0-readme-api | scored | 1000 | 0 | 975 (975) | 975 | 73.27 (71.44) | 81.68 (81.24) | 75 | 179 | 218 | 0.852 | 70.61 | 72.68 | 0.204 | 80.69 (94.47) | 98.3 (99.2 / 98.9) |
| docxodus-17.1.0 | scored | 1000 | 0 | 975 (0) | 975 | 73.27 (71.44) | 81.67 (81.24) | 75 | 179 | 218 | 0.852 | 70.62 | 72.67 | 0.071 | 80.69 (94.47) | 98.3 (99.2 / 98.9) |
| docxodus-17.1.0-browser | scored | 1000 | 0 | 975 (975) | 975 | 73.27 (71.44) | 81.67 (81.24) | 75 | 179 | 218 | 0.852 | 70.62 | 72.67 | 0.131 | 80.69 (94.47) | 98.3 (99.2 / 98.9) |
| python-redlines-3.0.0-docxodus | scored | 1000 | 0 | 975 (2) | 975 | 73.25 (71.42) | 81.95 (81.31) | 75 | 177 | 218 | 0.859 | 70.59 | 72.66 | 3.689 | 80.72 (94.55) | 98.3 (99.2 / 98.9) |
| jubarte-js-0.2.0-mcp | scored | 1000 | 0 | 985 (28) | 985 | 69.88 (68.83) | 74.29 (73.50) | 65 | 144 | 241 | 0.694 | 67.92 | 70.20 | 72.291 | 78.03 (84.77) | 91.4 (94.3 / 96.9) |
| jubarte-js-0.2.0-lossless-browser | scored | 1000 | 0 | 985 (0) | 985 | 69.84 (68.80) | 74.13 (73.53) | 65 | 141 | 241 | 0.694 | 67.86 | 70.20 | 0.263 | 78.03 (84.77) | 91.4 (94.3 / 96.9) |
| jubarte-js-0.2.0-lossless | scored | 1000 | 0 | 985 (1) | 985 | 69.84 (68.79) | 74.13 (73.53) | 65 | 141 | 242 | 0.695 | 67.85 | 70.20 | 1.369 | 78.02 (84.76) | 91.4 (94.3 / 96.9) |
| docx-editor-2.42.1 | scored | 914 | 86 | 888 (0) | 888 | 60.66 (53.86) | 56.12 (51.43) | 12 | 48 | 474 | 0.299 | 51.67 | 57.15 | 0.220 | 62.37 (60.39) | 89.8 (90.7 / 90.7) |
| jubarte-js-0.2.0-ast-browser | scored | 1000 | 0 | 828 (3) | 828 | 63.97 (52.96) | 64.04 (53.19) | 13 | 73 | 448 | 0.425 | 50.85 | 56.14 | 0.044 | 60.99 (62.41) | 88.9 (94.0 / 91.8) |
| jubarte-js-0.2.0-ast | scored | 1000 | 0 | 818 (0) | 818 | 63.76 (52.16) | 63.90 (52.66) | 12 | 66 | 456 | 0.414 | 50.07 | 55.30 | 0.197 | 60.13 (61.83) | 88.9 (94.0 / 91.8) |
| genoffice-0.14.953 | scored | 1000 | 0 | 999 (4) | 999 | 51.30 (51.24) | 47.12 (47.10) | 3 | 11 | 560 | 0.128 | 50.19 | 52.82 | 0.691 | 59.96 (55.38) | 86.7 (95.2 / 90.7) |
| wordcraft-0.19.1 | scored | 1000 | 0 | 966 (0) | 966 | 47.75 (46.13) | 43.32 (42.43) | 4 | 8 | 649 | 0.087 | 44.19 | 49.04 | 0.347 | 54.06 (49.92) | 85.0 (92.6 / 90.8) |
| python-redlines-3.0.0-ooxmlpowertools | scored | 980 | 20 | 965 (0) | 965 | 47.24 (45.59) | 42.30 (41.78) | 0 | 14 | 706 | 0.072 | 43.59 | 48.57 |  | 53.32 (49.16) | 87.3 (94.1 / 89.8) |
| folio-0.89.0-emit | scored | 899 | 0 | 866 (440) | 866 | 50.87 (44.05) | 46.70 (42.90) | 5 | 24 | 626 | 0.108 | 42.62 | 46.20 |  | 51.38 (50.47) | 72.6 (76.2 / 82.9) |
| unoserver-3.7 | scored | 823 | 177 | 801 (0) | 801 | 53.13 (42.56) | 49.84 (44.74) | 0 | 14 | 601 | 0.180 | 35.25 | 53.51 | 0.551 | 49.75 (52.63) | 53.1 (71.9 / 59.9) |
| weavon-0.3.1 | scored | 1000 | 0 | 996 (0) | 996 | 41.92 (41.76) | 40.26 (40.17) | 0 | 0 | 770 | 0.054 | 40.78 | 43.23 | 0.017 | 49.12 (47.25) | 74.9 (90.8 / 80.4) |
| weavon-0.2.0 | scored | 1000 | 0 | 989 (0) | 989 | 41.64 (41.18) | 40.25 (40.11) | 0 | 0 | 768 | 0.053 | 40.20 | 42.66 | 0.216 | 48.45 (47.19) | 62.5 (78.5 / 76.3) |
| rdocx-0.18.0-best-effort | scored | 956 | 44 | 923 (174) | 923 | 44.17 (40.77) | 40.55 (39.48) | 3 | 5 | 735 | 0.068 | 38.51 | 44.15 | 0.209 | 47.84 (46.45) | 92.6 (95.2 / 92.9) |
| redlines-0.6.2 | scored | 986 | 14 | 986 (0) | 986 | 39.58 (39.03) | 39.37 (39.24) | 0 | 0 | 831 | 0.031 | 37.98 | 40.59 | 0.015 | 45.90 (46.16) | 33.3 (58.0 / 49.5) |
| docx-redline-js-0.11.3 | scored | 864 | 136 | 864 (0) | 864 | 41.75 (36.07) | 41.40 (38.12) | 0 | 5 | 748 | 0.063 | 34.59 | 38.29 | 0.124 | 42.37 (44.78) | 28.6 (33.5 / 69.7) |
| adeu-4.2.1 | scored | 608 | 392 | 606 (0) | 606 | 48.09 (29.14) | 48.33 (33.37) | 0 | 2 | 732 | 0.080 | 26.82 | 32.62 | 1.922 | 34.22 (39.26) | 24.4 (27.7 / 53.8) |
| safe-docx-0.26.1 | scored | 517 | 483 | 469 (0) | 469 | 58.14 (27.27) | 55.65 (0.00) | 4 | 8 | 668 | 0.165 | 24.56 | 31.33 |  | 31.89 (0.00) | 45.1 (50.6 / 45.1) |
| folio-0.89.0 | scored | 448 | 0 | 440 (0) | 440 | 61.57 (27.09) | 62.29 (0.00) | 5 | 23 | 683 | 0.216 | 25.88 | 28.90 |  | 31.46 (0.00) | 40.2 (41.9 / 41.4) |
| safe-docx-0.26.1-mcp | scored | 457 | 543 | 416 (0) | 416 | 58.91 (24.51) | 56.79 (0.00) | 4 | 7 | 693 | 0.165 | 21.89 | 28.43 | 0.364 | 28.67 (0.00) | 39.1 (44.5 / 39.1) |
| stemma-0.9.0 | scored | 269 | 731 | 269 (0) | 269 | 72.08 (19.39) | 73.27 (0.00) | 3 | 15 | 737 | 0.446 | 17.38 | 22.40 | 0.023 | 22.60 (0.00) | 24.1 (26.7 / 24.2) |
| genoffice-0.14.96 | scored | 1000 | 0 | 290 (3) | 290 | 63.04 (18.28) | 62.63 (0.00) | 1 | 7 | 755 | 0.276 | 17.37 | 19.65 | 1.703 | 21.30 (0.00) | 32.9 (35.1 / 33.2) |
| rdocx-0.18.0 | scored | 200 | 800 | 176 (0) | 176 | 62.39 (10.98) | 60.91 (0.00) | 3 | 5 | 835 | 0.189 | 8.92 | 14.07 | 0.068 | 12.84 (0.00) | 17.3 (19.6 / 17.3) |
| superdoc-node-2.34.0 | scored | 136 | 864 | 136 (5) | 136 | 65.01 (8.84) | 62.54 (0.00) | 2 | 6 | 868 | 0.212 | 7.75 | 10.48 |  | 10.29 (0.00) | 12.2 (13.2 / 12.3) |
| superdoc-2.34.0 | scored | 136 | 864 | 136 (0) | 136 | 64.86 (8.82) | 62.57 (0.00) | 2 | 5 | 868 | 0.212 | 7.73 | 10.45 | 1.548 | 10.28 (0.00) | 12.2 (13.2 / 12.3) |
| superdoc-rust-2.34.0 | scored | 136 | 864 | 136 (5) | 136 | 64.86 (8.82) | 62.57 (0.00) | 2 | 5 | 868 | 0.212 | 7.73 | 10.45 | 2.358 | 10.28 (0.00) | 12.2 (13.2 / 12.3) |
| paper-docx-0.2.1 | scored | 2 | 998 | 2 (0) | 2 | 86.41 (0.17) | 86.41 (0.00) | 0 | 0 | 998 | 0.909 | 0.15 | 0.21 | 0.495 | 0.19 (0.00) | 0.1 (0.1 / 0.1) |
| betteroffice-0.6.1 | scored | 0 | 1000 | 0 (0) | 0 |  (0.00) |  (0.00) |  |  | 1000 |  | 0.00 | 0.00 |  | 0.00 (0.00) | 0.0 (0.0 / 0.0) |
| word-identity (calibration) | scored | 1000 | 0 | 977 (0) | 977 | 87.06 (85.06) | 84.99 (84.99) | 76 | 232 | 32 | 0.976 | 84.00 | 86.65 |  | 96.14 (99.76) | 91.2 (93.6 / 93.3) |
| null-baseline (calibration) | scored | 1000 | 0 | 1000 (3) | 1000 | 38.30 (38.30) | 38.45 (38.45) | 0 | 4 | 743 | 0.053 | 37.36 | 39.70 |  | 44.91 (45.21) | 0.0 (0.0 / 89.5) |

## Accepted / rejected tracks (Word accepts / rejects every change of the lane's redline)

Against Word's own compare accepted (107 compares) / rejected (105) by Word.

| lane | accepted ITT mean | accepted ITT median | accepted scored | rejected ITT mean | rejected ITT median | rejected scored | colour-free ITT mean: accepted / rejected |
|---|---|---|---|---|---|---|---|
| jubarte-0.21.0-cli | 89.64 | 99.97 | 107/107 | 86.78 | 97.83 | 105/105 | 93.42 / 91.47 |
| paper-docx-0.2.1 | 0.00 | 0.00 | 0/107 | 0.00 | 0.00 | 0/105 | 0.00 / 0.00 |
| docxodus-17.1.0 | 89.70 | 99.09 | 107/107 | 82.22 | 92.15 | 105/105 | 93.87 / 87.33 |
| docxodus-17.1.0-browser | 89.70 | 99.09 | 107/107 | 82.22 | 92.15 | 105/105 | 93.87 / 87.33 |
| jubarte-0.21.0-wasm-node | 89.64 | 99.97 | 107/107 | 86.77 | 97.83 | 105/105 | 93.41 / 91.47 |
| jubarte-0.21.0-wasm-browser | 89.18 | 99.77 | 107/107 | 88.03 | 97.83 | 105/105 | 92.95 / 91.83 |
| jubarte-0.21.0-python | 90.01 | 99.77 | 107/107 | 87.44 | 97.83 | 105/105 | 93.15 / 91.73 |
| docxodus-csharp-17.1.0 | 89.66 | 98.61 | 107/107 | 82.57 | 91.82 | 105/105 | 93.83 / 87.41 |
| jubarte-0.21.0-mcp-python | 89.07 | 99.77 | 107/107 | 87.05 | 93.83 | 105/105 | 92.84 / 91.56 |
| wordcraft-0.19.1 | 59.41 | 51.23 | 99/107 | 67.30 | 69.23 | 98/105 | 65.82 / 74.65 |
| stemma-0.9.0 | 31.13 | 0.00 | 35/107 | 33.73 | 0.00 | 37/105 | 31.85 / 34.57 |
| redlines-0.6.2 | 44.30 | 47.75 | 101/107 | 44.50 | 47.70 | 100/105 | 51.95 / 52.19 |
| jubarte-js-0.2.0-ast | 76.44 | 85.72 | 100/107 | 70.37 | 75.82 | 100/105 | 81.95 / 76.19 |
| jubarte-js-0.2.0-ast-browser | 76.43 | 86.43 | 100/107 | 70.37 | 75.82 | 100/105 | 82.04 / 76.19 |
| jubarte-js-0.2.0-lossless-browser | 86.70 | 94.27 | 107/107 | 80.28 | 84.81 | 105/105 | 91.71 / 85.94 |
| docx-redline-js-0.11.3 | 39.47 | 45.29 | 94/107 | 62.08 | 72.33 | 85/105 | 45.86 / 67.49 |
| jubarte-0.21.0-inproc | 89.52 | 99.85 | 107/107 | 87.56 | 95.74 | 105/105 | 93.25 / 91.93 |
| jubarte-js-0.2.0-lossless | 86.70 | 94.27 | 107/107 | 80.28 | 84.81 | 105/105 | 91.71 / 85.94 |
| jubarte-js-0.2.0-mcp | 86.70 | 94.27 | 107/107 | 80.28 | 84.81 | 105/105 | 91.71 / 85.94 |
| jubarte-0.21.0-mcp-rust | 89.52 | 99.85 | 107/107 | 87.56 | 95.74 | 105/105 | 93.25 / 91.93 |
| folio-0.89.0 | 47.44 | 48.07 | 67/107 | 57.11 | 83.63 | 65/105 | 50.45 / 59.11 |
| folio-0.89.0-emit | 64.66 | 55.46 | 99/107 | 76.69 | 93.83 | 92/105 | 70.06 / 80.49 |
| safe-docx-0.26.1 | 51.49 | 60.92 | 68/107 | 45.12 | 51.03 | 60/105 | 55.52 / 48.56 |
| safe-docx-0.26.1-mcp | 46.32 | 53.35 | 61/107 | 43.05 | 47.85 | 56/105 | 49.91 / 46.12 |
| superdoc-2.34.0 | 6.90 | 0.00 | 8/107 | 12.06 | 0.00 | 13/105 | 7.04 / 12.28 |
| superdoc-node-2.34.0 | 6.90 | 0.00 | 8/107 | 12.06 | 0.00 | 13/105 | 7.04 / 12.28 |
| python-redlines-3.0.0-docxodus | 90.99 | 99.12 | 107/107 | 83.84 | 96.25 | 105/105 | 94.05 / 87.65 |
| python-redlines-3.0.0-ooxmlpowertools | 65.00 | 57.50 | 101/107 | 63.22 | 52.99 | 102/105 | 70.70 / 69.98 |
| superdoc-rust-2.34.0 | 6.90 | 0.00 | 8/107 | 12.06 | 0.00 | 13/105 | 7.04 / 12.28 |
| docx-editor-2.42.1 | 77.57 | 92.57 | 96/107 | 75.23 | 93.83 | 95/105 | 81.32 / 78.74 |
| null-baseline | 41.52 | 46.87 | 107/107 | 84.59 | 91.59 | 105/105 | 48.64 / 89.72 |
| word-identity | 96.28 | 100.00 | 107/107 | 98.43 | 100.00 | 105/105 | 98.66 / 99.36 |
| adeu-4.2.1 | 37.02 | 45.18 | 73/107 | 61.65 | 87.14 | 74/105 | 42.39 / 64.37 |
| unoserver-3.7 | 40.73 | 40.89 | 55/107 | 33.33 | 39.69 | 57/105 | 43.60 / 38.06 |
| genoffice-0.14.96 | 28.89 | 0.00 | 38/107 | 31.18 | 0.00 | 47/105 | 30.72 / 33.39 |
| docxodus-csharp-17.1.0-readme-api | 90.31 | 99.12 | 107/107 | 82.81 | 93.83 | 105/105 | 94.15 / 87.33 |
| weavon-0.2.0 | 49.41 | 48.05 | 107/107 | 50.35 | 48.20 | 105/105 | 58.13 / 59.05 |
| rdocx-0.18.0 | 16.49 | 0.00 | 19/107 | 19.60 | 0.00 | 21/105 | 16.85 / 19.83 |
| rdocx-0.18.0-best-effort | 48.77 | 47.44 | 91/107 | 62.82 | 56.05 | 95/105 | 53.78 / 67.80 |
| weavon-0.3.1 | 50.07 | 48.18 | 107/107 | 51.13 | 48.20 | 105/105 | 58.86 / 59.81 |
| genoffice-0.14.953 | 75.19 | 80.64 | 107/107 | 58.48 | 48.23 | 105/105 | 80.79 / 64.40 |

## DOCX to PDF vs Word's PDF (convert_1000, ITT over 1000)

Mean and median read `scored (ITT)`: over the documents the lane converted, then (in brackets) over all 1000 with each failure counted as 0. Lanes are ranked by the ITT mean.

| lane | version | scored | failures | mean: scored (ITT) | median: scored (ITT) | =100 | scorer |
|---|---|---|---|---|---|---|---|
| docx-editor-2.42.1-best-effort | @docx-editor.dev/docx-to-pdf 2.42.1 (fidelityPolicy best-effort) | 996 | 4 | 79.75 (79.43) | 84.20 (84.19) | 3 | torch-mps |
| docx4j-17.3.9-configured | docx4j 17.3.9 (Docx4J.toPDF, configured by its maintainer for Word for Mac: target=mac, comment balloons, byAuthor colours, Word's font folders) | 1000 | 0 | 78.52 (78.52) | 83.15 (83.15) | 2 | torch-mps |
| jubarte-0.21.0-mcp-rust | jubarte 0.21.0 (jubarte mcp, docx_convert to pdf, revisions word) | 1000 | 0 | 78.35 (78.35) | 81.88 (81.88) | 2 | torch-mps |
| jubarte-0.21.0-python | jubarte-docx 0.21.0 (PyPI), jubarte.docx_to_pdf | 1000 | 0 | 78.35 (78.35) | 81.88 (81.88) | 2 | torch-mps |
| jubarte-0.21.0 | jubarte 0.21.0+e90681c | 1000 | 0 | 78.29 (78.29) | 81.88 (81.88) | 2 | torch-mps |
| jubarte-0.21.0-mcp-python | jubarte-docx[mcp] 0.21.0 (jubarte-mcp, docx_render pdf) | 1000 | 0 | 76.80 (76.80) | 80.82 (80.82) | 2 | torch-mps |
| docxide-pdf-0.23.2-fonts-markup | docxide-pdf 0.23.2 (crates.io), --markup, --fonts Word.app DFonts + Office CloudFonts | 1000 | 0 | 72.73 (72.73) | 79.98 (79.98) | 0 | torch-mps |
| officeimo-4.0.1 | OfficeIMO.Word.Pdf 4.0.1 (.NET 10, WordDocument.Load + SaveAsPdf, defaults) | 1000 | 0 | 70.58 (70.58) | 74.83 (74.83) | 1 | torch-mps |
| docx4j-17.3.9 | docx4j 17.3.9 (export-fo via Apache FOP, Docx4J.toPDF defaults, OpenJDK 27) | 1000 | 0 | 70.46 (70.46) | 77.79 (77.79) | 0 | torch-mps |
| jubarte-0.21.0-wasm-browser | jubarte-wasm 0.21.0 (npm), web target in Chromium | 1000 | 0 | 66.43 (66.43) | 68.58 (68.58) | 0 | torch-mps |
| jubarte-0.21.0-wasm-node | jubarte-wasm 0.21.0 (npm), node target | 1000 | 0 | 66.43 (66.43) | 68.58 (68.58) | 0 | torch-mps |
| onlyoffice-docs-10.0.0.1 | ONLYOFFICE Docs Community 10.0.0.1 (docker onlyoffice/documentserver:10.0.0.1 sha256:ca17889f, Conversion API docx -> pdf defaults) | 1000 | 0 | 66.01 (66.01) | 67.94 (67.94) | 0 | torch-mps |
| carbone-5.18.0-onlyoffice | Carbone 5.18.0 CE (docker full-5.18.0-L26.2-O9.0-C156, converter O: OnlyOffice 9.0.4, /render/template convertTo pdf) | 1000 | 0 | 65.85 (65.85) | 67.58 (67.58) | 0 | torch-mps |
| carbone-5.20.0-onlyoffice | Carbone 5.20.0 CE (docker full-5.20.0-L26.2-O9.0-C156, converter O: OnlyOffice 9.0, /render/template convertTo pdf) | 1000 | 0 | 65.85 (65.85) | 67.58 (67.58) | 0 | torch-mps |
| docx4j-17.3.7 | docx4j 17.3.7 (export-fo via Apache FOP, Docx4J.toPDF defaults, OpenJDK 27) | 998 | 2 | 63.75 (63.62) | 62.85 (62.73) | 0 | torch-mps |
| euro-office-9.3.8 | Euro-Office DocumentServer 9.3.8 (docker ghcr.io/euro-office/documentserver sha256:0f19cb67, x2t 2.5.565.0, Conversion API docx -> pdf defaults) | 1000 | 0 | 62.96 (62.96) | 62.33 (62.33) | 0 | torch-mps |
| ibisoffice-0.8.12 | ibisOffice 0.8.12 (macOS release, --export pdf) | 999 | 1 | 62.72 (62.66) | 60.84 (60.81) | 0 | torch-mps |
| ranuts-document-0.0.9 | ranuts/document 0.0.9 (ghcr image sha256:fd71a0a4; OnlyOffice 2.5.565.0) | 1000 | 0 | 62.64 (62.64) | 62.37 (62.37) | 0 | torch-mps |
| docxide-pdf-0.23.0-markup | docxide-pdf 0.23.0 (crates.io), --markup | 1000 | 0 | 62.21 (62.21) | 60.93 (60.93) | 0 | torch-mps |
| carbone-5.18.0 | Carbone 5.18.0 CE (docker full-5.18.0-L26.2-O9.0-C156, converter L: LibreOffice 26.2.7.1 (Carbone build), /render/template convertTo pdf) | 1000 | 0 | 61.84 (61.84) | 59.04 (59.04) | 0 | torch-mps |
| carbone-5.20.0 | Carbone 5.20.0 CE (docker full-5.20.0-L26.2-O9.0-C156, converter L: LibreOffice (Carbone build), /render/template convertTo pdf) | 1000 | 0 | 61.84 (61.84) | 59.04 (59.04) | 0 | torch-mps |
| wordcraft-cli-0.19.1 | wordcraft-cli 0.19.1 | 1000 | 0 | 61.14 (61.14) | 58.86 (58.86) | 0 | torch-mps |
| rdocx-0.18.0-sysfonts-markup | rdocx-cli 0.18.0 (crates.io), convert --to pdf --system-fonts --revision-view tracked | 999 | 1 | 60.82 (60.75) | 59.14 (59.11) | 0 | torch-mps |
| ibisoffice-0.8.10 | ibisOffice 0.8.10 (macOS release, --export pdf) | 999 | 1 | 60.70 (60.64) | 56.86 (56.80) | 0 | torch-mps |
| f-office-core-0.4.2-browser | @f-office/core 0.4.2 (npm, WebAssembly in Chromium; loadFontsFor + @compatifont/fonts 0.2.2 self-hosted, writePdf) | 1000 | 0 | 60.46 (60.46) | 63.52 (63.52) | 0 | torch-mps |
| f-office-core-0.4.2-node | @f-office/core 0.4.2 (npm, WebAssembly in Node; loadFontsFor + @compatifont/fonts 0.2.2, openDocx word-win, writePdf) | 1000 | 0 | 60.46 (60.46) | 63.52 (63.52) | 0 | torch-mps |
| collabora-code-26.04.6.2 | Collabora Online CODE 26.04.6.2 (docker collabora/code sha256:a2f5d4e8, Collabora Office 26.04.6.2, /cool/convert-to/pdf defaults) | 1000 | 0 | 59.91 (59.91) | 56.50 (56.50) | 0 | torch-mps |
| gotenberg-9.15.0-markup | gotenberg 9.15.0 (docker, /forms/libreoffice/convert showTrackedChanges=true), LibreOffice 26.8.3.1 680(Build:1) | 999 | 1 | 59.55 (59.49) | 55.53 (55.53) | 0 | torch-mps |
| f-office-0.4.2-mcp | f-office 0.4.2 (foffice mcp, tool convert to pdf, defaults) | 1000 | 0 | 59.45 (59.45) | 60.29 (60.29) | 0 | torch-mps |
| f-office-0.4.2 | f-office 0.4.2 (foffice CLI, GitHub release, convert --to pdf, defaults) | 1000 | 0 | 59.45 (59.45) | 60.29 (60.29) | 0 | torch-mps |
| carbone-5.20.0-ice-fonts | Carbone 5.20.0 CE (docker full-5.20.0-L26.2-O9.0-C156-fonts, converter I: Carbone ICE, /render/template convertTo pdf) | 1000 | 0 | 59.30 (59.30) | 55.14 (55.14) | 1 | torch-mps |
| gotenberg-9.11.1-markup | gotenberg 9.11.1 (docker, LibreOffice 26.8.3.1, /forms/libreoffice/convert showTrackedChanges=true) | 1000 | 0 | 59.18 (59.18) | 55.24 (55.24) | 0 | torch-mps |
| carbone-5.20.0-ice | Carbone 5.20.0 CE (docker full-5.20.0-L26.2-O9.0-C156, converter I: Carbone ICE, /render/template convertTo pdf) | 1000 | 0 | 59.05 (59.05) | 54.65 (54.65) | 1 | torch-mps |
| stirling-pdf-3.5.0 | Stirling-PDF 3.5.0 (docker 3.5.0-fat, Stirling Office Convert 0.5.0, /api/v1/convert/file/pdf defaults) | 1000 | 0 | 59.03 (59.03) | 59.84 (59.84) | 0 | torch-mps |
| docxide-pdf-0.23.2-fonts | docxide-pdf 0.23.2 (crates.io), --fonts Word.app DFonts + Office CloudFonts | 1000 | 0 | 59.03 (59.03) | 61.83 (61.83) | 0 | torch-mps |
| libreoffice-wasm-2.7.2 | @matbee/libreoffice-converter 2.7.2 (LibreOffice WASM, bentopdf 2.8.12's Word-to-PDF engine; Node worker, defaults) | 999 | 1 | 59.03 (58.97) | 53.50 (53.47) | 0 | torch-mps |
| docxodus-17.1.0 | @docxodus/export 17.1.0 (docxodus 17.1.0) | 993 | 7 | 59.23 (58.82) | 55.80 (55.42) | 0 | torch-mps |
| libreoffice_convert_rust-0.1.0 | LibreOffice Convert Rust v0.1.0 | 1000 | 0 | 58.80 (58.80) | 57.04 (57.04) | 0 | torch-mps |
| soffice-26.8.3 | LibreOffice 26.8.3 | 1000 | 0 | 58.80 (58.80) | 57.04 (57.04) | 0 | torch-mps |
| vibeoffice-2026.11.22 | VibeOffice Quire v2026.11.22-6657e9 (web app, Export to PDF, headless Chromium) | 1000 | 0 | 58.09 (58.09) | 54.17 (54.17) | 0 | torch-mps |
| docx2pdf-converter-c13fb94-linux | docx2pdf-converter commit c13fb94 (Linux container: Debian bookworm soffice, its run-libreoffice.js 120 s deadline) | 1000 | 0 | 57.98 (57.98) | 53.41 (53.41) | 0 | torch-mps |
| folio-react-0.42.8 | folio-react-0.42.8 (browser editor, editors/README.md) | 997 | 3 | 56.68 (56.51) | 51.45 (51.06) | 0 | torch-mps |
| convertx-0.20.0 | ConvertX 0.20.0 (docker, LibreOffice 26.8.1.1, web flow upload -> convert pdf,libreoffice) | 1000 | 0 | 56.42 (56.42) | 53.34 (53.34) | 0 | torch-mps |
| genoffice-0.14.953 | GenOffice 0.14.953 (macOS arm64 release, its genoffice CLI: convert --to pdf, defaults) | 999 | 1 | 56.47 (56.42) | 49.15 (49.12) | 0 | torch-mps |
| carbone-5.18.0-ice | Carbone 5.18.0 CE (docker full-5.18.0-L26.2-O9.0-C156, converter I: Carbone ICE, /render/template convertTo pdf) | 993 | 7 | 56.56 (56.17) | 50.78 (50.68) | 1 | torch-mps |
| genoffice-0.14.96 | GenOffice 0.14.96 (macOS arm64 release, its genoffice CLI: convert --to pdf, defaults) | 1000 | 0 | 55.68 (55.68) | 48.80 (48.80) | 0 | torch-mps |
| docxodus-17.1.0-docxodus-style | docxodus 17.1.0 (@docxodus/export), --review-profile markup --markup-presentation docxodus --comments margin | 993 | 7 | 55.65 (55.26) | 49.47 (49.19) | 0 | torch-mps |
| docx-editor-2.42.1 | @docx-editor.dev/docx-to-pdf 2.42.1 (defaults: strict) | 656 | 344 | 83.96 (55.08) | 86.14 (78.64) | 3 | torch-mps |
| jodconverter-5.1.1 | jodconverter-cli 5.1.1 (docker ndb/jodconverter:5.1.1, Debian LibreOffice 26.8.3.1, defaults + -t 300) | 880 | 120 | 62.12 (54.67) | 61.56 (55.87) | 0 | torch-mps |
| rdocx-0.17.0-markup | rdocx-cli 0.17.0 (crates.io), convert --to pdf --revision-view tracked | 989 | 11 | 55.08 (54.48) | 48.69 (48.35) | 0 | torch-mps |
| jubarte-js-0.2.0-mcp | jubarte-js 0.2.0 (1b3a4614), MCP docx_to_pdf | 1000 | 0 | 54.32 (54.32) | 46.81 (46.81) | 0 | torch-mps |
| jubarte-js-0.2.0 | jubarte-js 0.2.0 (1b3a4614), Node library docxToPdf | 1000 | 0 | 54.32 (54.32) | 46.81 (46.81) | 0 | torch-mps |
| jubarte-js-0.2.0-browser | jubarte-js 0.2.0 (1b3a4614), browser build in Chromium | 1000 | 0 | 53.30 (53.30) | 46.50 (46.50) | 0 | torch-mps |
| docx2pdf-converter-2.1.1-linux | docx2pdf-converter 2.1.1 (npm; Linux path: unoconv, Debian bookworm LibreOffice 7.4.7) | 879 | 121 | 60.02 (52.76) | 56.69 (53.13) | 0 | torch-mps |
| gotenberg-9.15.0 | gotenberg 9.15.0 (docker, /forms/libreoffice/convert defaults), LibreOffice 26.8.3.1 680(Build:1) | 999 | 1 | 52.81 (52.75) | 49.68 (49.66) | 0 | torch-mps |
| gotenberg-9.11.1 | gotenberg 9.11.1 (docker, LibreOffice 26.8.3.1, /forms/libreoffice/convert defaults) | 999 | 1 | 52.53 (52.48) | 49.27 (49.27) | 0 | torch-mps |
| docxide-pdf-0.23.0 | docxide-pdf 0.23.0 | 1000 | 0 | 52.33 (52.33) | 51.40 (51.40) | 0 | torch-mps |
| moalhaddar-docx-to-pdf-b532f3a | moalhaddar/docx-to-pdf b532f3a (image sha256:279d0b47, LibreOffice 7.4.7) | 878 | 122 | 59.46 (52.21) | 55.85 (51.87) | 0 | torch-mps |
| rdocx-0.18.0-sysfonts | rdocx-cli 0.18.0 (crates.io), convert --to pdf --system-fonts | 999 | 1 | 52.03 (51.98) | 48.21 (48.15) | 0 | torch-mps |
| docxodus-viewer-0.8.0 | docxodus-viewer-0.8.0 (browser editor, editors/README.md) | 1000 | 0 | 51.05 (51.05) | 47.21 (47.21) | 0 | torch-mps |
| docboss-0.3.0 | docboss 0.3.0 (PyPI wheel, render_pages scale 2, PNG pages in a PDF) | 999 | 1 | 51.02 (50.97) | 47.15 (47.13) | 0 | torch-mps |
| officeimo-3.6.2 | OfficeIMO.Word.Pdf 3.6.2 (.NET 10, WordDocument.Load + SaveAsPdf, defaults) | 912 | 88 | 54.59 (49.79) | 48.79 (46.97) | 0 | torch-mps |
| superdoc-editor-2.37.0 | superdoc-editor-2.37.0 (browser editor, editors/README.md) | 1000 | 0 | 48.95 (48.95) | 47.33 (47.33) | 0 | torch-mps |
| superdoc-editor-2.37.0-default | superdoc-editor-2.37.0-default (browser editor, editors/README.md) | 1000 | 0 | 48.87 (48.87) | 47.33 (47.33) | 0 | torch-mps |
| rdocx-0.17.0 | rdocx 0.17.0 | 989 | 11 | 48.75 (48.21) | 45.87 (45.71) | 0 | torch-mps |
| office2pdf-0.11.1 | office2pdf 0.11.1 | 1000 | 0 | 47.66 (47.66) | 43.61 (43.61) | 0 | torch-mps |
| docxodus-viewer-0.8.0-default | docxodus-viewer-0.8.0-default (browser editor, editors/README.md) | 1000 | 0 | 47.51 (47.51) | 46.23 (46.23) | 0 | torch-mps |
| pymupdf-office-2.2 | PyMuPDF Office 2.2 (PyPI pymupdf-office, unlicensed) | 972 | 28 | 46.47 (45.17) | 46.59 (46.13) | 0 | torch-mps |
| pymupdf-pro-1.28.2 | pymupdf-pro 1.28.2 (unlicensed, first 3 pages) | 972 | 28 | 46.47 (45.17) | 46.59 (46.13) | 0 | torch-mps |
| calligra-26.08.3 | Calligra 26.08.3 (Alpine edge package in Docker, calligraconverter to application/pdf) | 976 | 24 | 43.67 (42.62) | 41.37 (41.15) | 0 | torch-mps |
| xdocreport-2.2.0 | XDocReport 2.2.0 (fr.opensagres.poi.xwpf.converter.pdf: POI XWPF + iText 2.1.7, PdfOptions.create() defaults, OpenJDK 27) | 957 | 43 | 43.45 (41.58) | 41.11 (40.76) | 0 | torch-mps |
| edentext-0.16.0-vector | EdenText 0.16.0 (desktop app, Vector PDF beta) | 999 | 1 | 41.59 (41.55) | 40.14 (40.07) | 0 | torch-mps |
| calibre-9.19.0 | calibre 9.19.0 (ebook-convert, macOS app; document page setup, no cover/font rescaling/min line height) | 996 | 4 | 41.08 (40.92) | 40.51 (40.47) | 0 | torch-mps |
| abiword-3.0.8 | AbiWord 3.0.8 (Alpine edge package in Docker, --to=pdf) | 973 | 27 | 41.22 (40.11) | 40.70 (40.37) | 0 | torch-mps |
| minipdf-0.43.2 | MiniPdf.Cli 0.43.2 (.NET 10 tool, defaults) | 1000 | 0 | 39.67 (39.67) | 40.89 (40.89) | 0 | torch-mps |
| calibre-9.19.0-default | calibre 9.19.0 (ebook-convert, macOS app, defaults) | 998 | 2 | 39.23 (39.15) | 37.83 (37.80) | 0 | torch-mps |
| dxpdf-0.8.1 | dxpdf 0.8.1 | 819 | 181 | 47.55 (38.95) | 46.68 (43.69) | 0 | torch-mps |
| weavon-0.3.1 | weavon 0.3.1 (CLI, GitHub release, --pdf-engine=embedded, defaults) | 1000 | 0 | 38.20 (38.20) | 37.87 (37.87) | 0 | torch-mps |
| pandoc-3.14-weasyprint | pandoc 3.14 (--pdf-engine weasyprint 70.0) | 1000 | 0 | 37.83 (37.83) | 37.72 (37.72) | 0 | torch-mps |
| weavon-0.2.0 | weavon 0.2.0 (CLI, GitHub release, --pdf-engine=embedded, defaults) | 1000 | 0 | 37.76 (37.76) | 37.88 (37.88) | 0 | torch-mps |
| weavon-0.3.1-mcp | weavon 0.3.1 (weavon mcp, tool convert to pdf, built-in engine) | 1000 | 0 | 37.71 (37.71) | 37.84 (37.84) | 0 | torch-mps |
| weavon-0.3.0 | weavon 0.3.0 (CLI, GitHub release, --pdf-engine=embedded, defaults) | 1000 | 0 | 37.68 (37.68) | 37.79 (37.79) | 0 | torch-mps |
| weavon-0.2.0-mcp | weavon 0.2.0 (weavon mcp, tool convert to pdf, built-in engine) | 996 | 4 | 37.79 (37.64) | 37.92 (37.88) | 0 | torch-mps |
| docx-preview-0.4.1 | docx-preview-0.4.1 (browser editor, editors/README.md) | 1000 | 0 | 36.84 (36.84) | 37.01 (37.01) | 0 | torch-mps |
| pdfitdown-4.2.0 | pdfitdown 4.0.0 | 995 | 5 | 36.38 (36.20) | 37.35 (37.27) | 0 | torch-mps |
| pandoc-3.14 | pandoc 3.14 (--pdf-engine typst 0.15.1) | 974 | 26 | 37.03 (36.07) | 37.24 (37.04) | 0 | torch-mps |
| phpword-1.4.0-mpdf | PHPWord 1.4.0 (docker, PHP 8.4.28, PDF writer via mPDF 8.3.2, defaults) | 908 | 92 | 39.53 (35.90) | 37.53 (36.73) | 0 | torch-mps |
| doc-ops-mcp-0.3.8 | doc-ops-mcp 0.3.8 (npm MCP server: convert_docx_to_pdf, then playwright-mcp's page.pdf defaults, as it instructs) | 1000 | 0 | 35.89 (35.89) | 35.43 (35.43) | 0 | torch-mps |
| pandoc-3.14-tectonic | pandoc 3.14 (--pdf-engine tectonic 0.17.0) | 937 | 63 | 36.98 (34.65) | 37.34 (36.80) | 0 | torch-mps |
| edentext-0.16.0 | EdenText 0.16.0 (embed API, export('pdf') raster, headless Chromium) | 547 | 453 | 54.38 (29.74) | 53.27 (36.83) | 0 | torch-mps |
| shiva-1.4.9 | shiva 1.4.9 (CLI from git 2ef25a52, typst PDF writer) | 525 | 475 | 29.42 (15.45) | 31.75 (3.28) | 0 | torch-mps |
| doxx-0.1.4 | doxx 0.1.4 | 0 | 1000 |  (0.00) |  (0.00) | 0 | torch-mps |

## Same engine, other interface: byte-identical redlines

| lane | vs | identical | of common pairs |
|---|---|---|---|
| jubarte-0.21.0-wasm-browser | jubarte-0.21.0-wasm-node | 1000 | 1000 |
| docxodus-17.1.0-browser | docxodus-17.1.0 | 1000 | 1000 |
| jubarte-js-0.2.0-ast-browser | jubarte-js-0.2.0-ast | 4 | 1000 |
| jubarte-js-0.2.0-lossless-browser | jubarte-js-0.2.0-lossless | 1 | 1000 |
| jubarte-js-0.2.0-mcp | jubarte-js-0.2.0-lossless | 28 | 1000 |
| jubarte-0.21.0-mcp-rust | jubarte-0.21.0-cli | 1000 | 1000 |
| jubarte-0.21.0-inproc | jubarte-0.21.0-cli | 3 | 1000 |
| jubarte-0.21.0-python | jubarte-0.21.0-cli | 3 | 1000 |
| jubarte-0.21.0-mcp-python | jubarte-0.21.0-cli | 3 | 1000 |
| docxodus-csharp-17.1.0 | docxodus-17.1.0 | 2 | 1000 |
| superdoc-node-2.34.0 | superdoc-2.34.0 | 5 | 136 |
| safe-docx-0.26.1-mcp | safe-docx-0.26.1 | 0 | 457 |
| folio-0.89.0-emit | folio-0.89.0 | 448 | 448 |
