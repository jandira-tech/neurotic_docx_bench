[![Best conversion to PDF: EigenPal docx-editor](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-01-pdf-conversion-eigenpal-docx-editor.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![Best redline (JS/TS, no WASM): EigenPal docx-editor](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-02-js-redline-eigenpal-docx-editor.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![Best Node conversion to PDF (JS/TS, no WASM): EigenPal docx-editor](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-08-node-pdf-eigenpal-docx-editor.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![Best Node redline (JS/TS, no WASM): EigenPal docx-editor](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-09-node-redline-eigenpal-docx-editor.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![DOCX→PDF: 3 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-pdf-3.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![redline: 2 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-redline-2.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![neurotic_docx_bench: BENCHED!](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/benched-shield.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)

# EigenPal docx-editor was benched in neurotic_docx_bench 2026-12

Hi! We maintain [neurotic_docx_bench](https://github.com/jandira-tech/neurotic_docx_bench), an open benchmark of DOCX tools against Microsoft Word itself: every output is printed or compared the way Word does it and scored page by page against Word's own PDF. EigenPal docx-editor is in the 2026-12 edition, at its latest release, on 1000 documents for DOCX→PDF and 1000 document pairs for redlines (all public, linked below).

**Awards this edition:**
- 🏆 **Best conversion to PDF**: 79.43
- 🏆 **Best redline (JS/TS, no WASM)**: 53.86
- 🏆 **Best Node conversion to PDF (JS/TS, no WASM)**: 79.43
- 🏆 **Best Node redline (JS/TS, no WASM)**: 53.86

**Stars:** DOCX→PDF ★★★; redline ★★☆

## What we ran

| Lane | Track | Package | Runs in | Mean: scored (ITT) | Median: scored (ITT) | Scored |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `docx-editor-2.42.1` | DOCX→PDF | @docx-editor.dev/docx-to-pdf 2.42.1 exportPdf (npm, Node; strict default) | node | 83.96 (55.08) | 86.14 (78.64) | 656/1000 |
| `docx-editor-2.42.1-best-effort` | DOCX→PDF | @docx-editor.dev/docx-to-pdf 2.42.1 exportPdf (npm, Node; fidelityPolicy best-effort) | node | 79.75 (79.43) | 84.20 (84.19) | 996/1000 |
| `docx-editor-2.42.1` | redline | @docx-editor.dev/pro 2.42.1 compareDocuments | node | 60.66 (53.86) | 56.12 (51.43) | 888/1000 |

Each figure reads `scored (ITT)`: over the documents your tool produced, then (in brackets) over the whole set, a failure or a missing output counting 0. Awards and stars use the ITT mean. Scores are 0-100 against Word; the method is in the README.

**Your own fixtures.** 4 documents of our corpus come from eigenpal/docx-editor. 
On the 2 documents of the set built from them, `docx-editor-2.42.1` scores 0.00.
On the 2 documents of the set built from them, `docx-editor-2.42.1-best-effort` scores 66.79.
On the 4 pairs of the set built from them, `docx-editor-2.42.1` scores 66.21.
The reproduction script downloads all of them for you to inspect.

## How we configured it (please check)

`exportPdf` refuses, by default (`fidelityPolicy: "strict"`), any document it cannot draw without an approximation: 344 of the 1000. We ran it both ways and rank you by the better one, `best-effort`, the option your own refusal message names (the same rule ranks docxodus by its `--markup-mode inline` lane); the strict lane is published beside it. Every other option is your default (`all-markup`, comments on, system fonts, `@docx-editor.dev/fonts-cjk` installed as your README suggests). If you would rather be ranked on strict, or there is a setting we missed, tell us.

## Hostile inputs

This edition adds a hostile-input track: 54 malformed or malicious packages (ZIP bombs, size lies, entity expansion, deep nesting, external references, floods), one ordinary custom XML part at half weight, and two ordinary controls, each run in a disposable sandbox with a 300 s and 6 GiB budget, no network but a loopback sink. A refusal that names the problem or a verified, bounded output earns full marks, a generic error exit 0.75; a crash, hang, memory blow-up or unverified output earns none. The cases and the method are in [docs/bombs.md](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/docs/bombs.md), every cell in [RESULTS.md](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/results/bombs_2612/RESULTS.md). The seven cases that name a network reference are withheld from the public report for every tool alike until 2027-03-07, so the scores below leave them out.

| Lane | Operation | Status | Score | crashes | timeouts | memory guard | OOM | disk guard |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `docx-editor-2.42.1` | convert | complete | 87.4 | 0 | 0 | 0 | 0 | 0 |
| `docx-editor-2.42.1-best-effort` | convert | complete | 87.4 | 0 | 0 | 0 | 0 | 0 |
| `docx-editor-2.42.1` | redline | complete | 93.7 | 0 | 0 | 0 | 0 | 0 |

## Reproduce it (and tell us where we are wrong)

The fixtures are public on Hugging Face: [arthrod/neurotic_docx_bench-fixtures](https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures) (ODC-By). One script downloads exactly the files a lane is scored on, checks each against its sha256, runs the lane as the edition did and prints your score next to ours:

```sh
git clone https://github.com/jandira-tech/neurotic_docx_bench && cd neurotic_docx_bench && uv sync
uv run python scripts/reproduce/reproduce.py --lane docx-editor-2.42.1 --track convert
uv run python scripts/reproduce/reproduce.py --lane docx-editor-2.42.1-best-effort
uv run python scripts/reproduce/reproduce.py --lane docx-editor-2.42.1 --track redline
```

Redlines are scored after Microsoft Word prints them (macOS); without Word, add `--no-score` and send us the DOCX. If a number differs from ours, a document is unfair to your tool, or the lane is not configured the way you would configure it, please [open an issue](https://github.com/jandira-tech/neurotic_docx_bench/issues) or reply here: we fix the bench, re-run the lane and credit you in the CHANGELOG.

## A badge for your README

You earned it: EigenPal docx-editor is **BENCHED!** Plenty of tools say they are Word-compatible; very few have a public, reproducible number against Word to back it. The badge links to the edition's results, so your users can check the claim in one click. Any of these works:

```markdown
[![Best conversion to PDF: EigenPal docx-editor](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-01-pdf-conversion-eigenpal-docx-editor.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![Best redline (JS/TS, no WASM): EigenPal docx-editor](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-02-js-redline-eigenpal-docx-editor.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![Best Node conversion to PDF (JS/TS, no WASM): EigenPal docx-editor](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-08-node-pdf-eigenpal-docx-editor.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![Best Node redline (JS/TS, no WASM): EigenPal docx-editor](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-09-node-redline-eigenpal-docx-editor.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![DOCX→PDF: 3 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-pdf-3.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![redline: 2 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-redline-2.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![neurotic_docx_bench: BENCHED!](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/benched-shield.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
```

More styles (light, dark, legal blackline, WordprocessingML) are in [docs/badges/v2](https://github.com/jandira-tech/neurotic_docx_bench/tree/main/docs/badges/v2). If you like, we can open a tiny PR that adds the badges to your README; just say so.

Thanks for building and maintaining EigenPal docx-editor!
