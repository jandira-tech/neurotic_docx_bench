[![DOCX→PDF: 2 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-pdf-2.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![neurotic_docx_bench: BENCHED!](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/benched-shield.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)

# F-Office was benched in neurotic_docx_bench 2026-12

Hi! We maintain [neurotic_docx_bench](https://github.com/jandira-tech/neurotic_docx_bench), an open benchmark of DOCX tools against Microsoft Word itself: every output is printed or compared the way Word does it and scored page by page against Word's own PDF. F-Office is in the 2026-12 edition, at its latest release, on 1000 documents for DOCX→PDF (all public, linked below).

**Stars:** DOCX→PDF ★★☆

## What we ran

| Lane | Track | Package | Runs in | Mean: scored (ITT) | Median: scored (ITT) | Scored |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `f-office-0.4.2` | DOCX→PDF | f-office 0.4.2 (foffice CLI, GitHub release) | native | 59.45 (59.45) | 60.29 (60.29) | 1000/1000 |
| `f-office-0.4.2-mcp` | DOCX→PDF | f-office 0.4.2 (foffice mcp, GitHub release) | native | 59.45 (59.45) | 60.29 (60.29) | 1000/1000 |
| `f-office-core-0.4.2-browser` | DOCX→PDF | @f-office/core 0.4.2 (npm, WebAssembly in Chromium) | browser | 60.46 (60.46) | 63.52 (63.52) | 1000/1000 |
| `f-office-core-0.4.2-node` | DOCX→PDF | @f-office/core 0.4.2 (npm, WebAssembly in Node) | node | 60.46 (60.46) | 63.52 (63.52) | 1000/1000 |

Each figure reads `scored (ITT)`: over the documents your tool produced, then (in brackets) over the whole set, a failure or a missing output counting 0. Awards and stars use the ITT mean. Scores are 0-100 against Word; the method is in the README.

## Hostile inputs

This edition adds a hostile-input track: 54 malformed or malicious packages (ZIP bombs, size lies, entity expansion, deep nesting, external references, floods), one ordinary custom XML part at half weight, and two ordinary controls, each run in a disposable sandbox with a 300 s and 6 GiB budget, no network but a loopback sink. A refusal that names the problem or a verified, bounded output earns full marks, a generic error exit 0.75; a crash, hang, memory blow-up or unverified output earns none. The cases and the method are in [docs/bombs.md](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/docs/bombs.md), every cell in [RESULTS.md](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/results/bombs_2612/RESULTS.md). The seven cases that name a network reference are withheld from the public report for every tool alike until 2027-03-07, so the scores below leave them out.

| Lane | Operation | Status | Score | crashes | timeouts | memory guard | OOM | disk guard |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `f-office-0.4.2` | convert | complete | 92.1 | 0 | 0 | 3 | 0 | 0 |
| `f-office-0.4.2-mcp` | convert | complete | 91.6 | 1 | 0 | 3 | 0 | 0 |
| `f-office-core-0.4.2-browser` | convert | complete | 94.2 | 0 | 0 | 0 | 0 | 0 |
| `f-office-core-0.4.2-node` | convert | complete | 96.3 | 0 | 0 | 0 | 0 | 0 |

## Reproduce it (and tell us where we are wrong)

The fixtures are public on Hugging Face: [arthrod/neurotic_docx_bench-fixtures](https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures) (ODC-By). One script downloads exactly the files a lane is scored on, checks each against its sha256, runs the lane as the edition did and prints your score next to ours:

```sh
git clone https://github.com/jandira-tech/neurotic_docx_bench && cd neurotic_docx_bench && uv sync
uv run python scripts/reproduce/reproduce.py --lane f-office-0.4.2
uv run python scripts/reproduce/reproduce.py --lane f-office-0.4.2-mcp
uv run python scripts/reproduce/reproduce.py --lane f-office-core-0.4.2-browser
uv run python scripts/reproduce/reproduce.py --lane f-office-core-0.4.2-node
```

Redlines are scored after Microsoft Word prints them (macOS); without Word, add `--no-score` and send us the DOCX. If a number differs from ours, a document is unfair to your tool, or the lane is not configured the way you would configure it, please [open an issue](https://github.com/jandira-tech/neurotic_docx_bench/issues) or reply here: we fix the bench, re-run the lane and credit you in the CHANGELOG.

## A badge for your README

You earned it: F-Office is **BENCHED!** Plenty of tools say they are Word-compatible; very few have a public, reproducible number against Word to back it. The badge links to the edition's results, so your users can check the claim in one click. Any of these works:

```markdown
[![DOCX→PDF: 2 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-pdf-2.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![neurotic_docx_bench: BENCHED!](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/benched-shield.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
```

More styles (light, dark, legal blackline, WordprocessingML) are in [docs/badges/v2](https://github.com/jandira-tech/neurotic_docx_bench/tree/main/docs/badges/v2). If you like, we can open a tiny PR that adds the badges to your README; just say so.

Thanks for building and maintaining F-Office!
