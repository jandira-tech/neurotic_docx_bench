[![DOCX→PDF: 1 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-pdf-1.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![redline: 2 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-redline-2.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![neurotic_docx_bench: BENCHED!](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/benched-shield.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)

# Weavon was benched in neurotic_docx_bench 2026-12

Hi! We maintain [neurotic_docx_bench](https://github.com/jandira-tech/neurotic_docx_bench), an open benchmark of DOCX tools against Microsoft Word itself: every output is printed or compared the way Word does it and scored page by page against Word's own PDF. Weavon is in the 2026-12 edition, at its latest release, on 1000 documents for DOCX→PDF and 1000 document pairs for redlines (all public, linked below).

**Stars:** DOCX→PDF ★☆☆; redline ★★☆

## What we ran

| Lane | Track | Package | Runs in | Mean: scored (ITT) | Median: scored (ITT) | Scored |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `weavon-0.2.0` | DOCX→PDF | weavon 0.2.0 (CLI, GitHub release, embedded PDF engine) | native | 37.76 (37.76) | 37.88 (37.88) | 1000/1000 |
| `weavon-0.2.0-mcp` | DOCX→PDF | weavon 0.2.0 (weavon mcp, GitHub release) | native | 37.79 (37.64) | 37.92 (37.88) | 996/1000 |
| `weavon-0.2.0` | redline | weavon 0.2.0 (CLI `weavon diff`, GitHub release) | native | 41.64 (41.18) | 40.25 (40.11) | 989/1000 |

Each figure reads `scored (ITT)`: over the documents your tool produced, then (in brackets) over the whole set, a failure or a missing output counting 0. Awards and stars use the ITT mean. Scores are 0-100 against Word; the method is in the README.

## Hostile inputs

This edition adds a hostile-input track: 54 malformed or malicious packages (ZIP bombs, size lies, entity expansion, deep nesting, external references, floods), one ordinary custom XML part at half weight, and two ordinary controls, each run in a disposable sandbox with a 300 s and 6 GiB budget, no network but a loopback sink. A refusal that names the problem or a verified, bounded output earns full marks, a generic error exit 0.75; a crash, hang, memory blow-up or unverified output earns none. The cases and the method are in [docs/bombs.md](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/docs/bombs.md), every cell in [RESULTS.md](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/results/bombs_2612/RESULTS.md). The seven cases that name a network reference are withheld from the public report for every tool alike until 2027-03-07, so the scores below leave them out.

| Lane | Operation | Status | Score | crashes | timeouts | memory guard | OOM | disk guard |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `weavon-0.2.0` | convert | complete | 98.4 | 0 | 0 | 0 | 0 | 0 |
| `weavon-0.2.0-mcp` | convert | complete | 98.4 | 0 | 0 | 0 | 0 | 0 |
| `weavon-0.2.0` | redline | complete | 98.4 | 0 | 0 | 0 | 0 | 0 |

## Reproduce it (and tell us where we are wrong)

The fixtures are public on Hugging Face: [arthrod/neurotic_docx_bench-fixtures](https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures) (ODC-By). One script downloads exactly the files a lane is scored on, checks each against its sha256, runs the lane as the edition did and prints your score next to ours:

```sh
git clone https://github.com/jandira-tech/neurotic_docx_bench && cd neurotic_docx_bench && uv sync
uv run python scripts/reproduce/reproduce.py --lane weavon-0.2.0 --track convert
uv run python scripts/reproduce/reproduce.py --lane weavon-0.2.0-mcp
uv run python scripts/reproduce/reproduce.py --lane weavon-0.2.0 --track redline
```

Redlines are scored after Microsoft Word prints them (macOS); without Word, add `--no-score` and send us the DOCX. If a number differs from ours, a document is unfair to your tool, or the lane is not configured the way you would configure it, please [open an issue](https://github.com/jandira-tech/neurotic_docx_bench/issues) or reply here: we fix the bench, re-run the lane and credit you in the CHANGELOG.

## A badge for your README

You earned it: Weavon is **BENCHED!** Plenty of tools say they are Word-compatible; very few have a public, reproducible number against Word to back it. The badge links to the edition's results, so your users can check the claim in one click. Any of these works:

```markdown
[![DOCX→PDF: 1 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-pdf-1.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![redline: 2 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-redline-2.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![neurotic_docx_bench: BENCHED!](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/benched-shield.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
```

More styles (light, dark, legal blackline, WordprocessingML) are in [docs/badges/v2](https://github.com/jandira-tech/neurotic_docx_bench/tree/main/docs/badges/v2). If you like, we can open a tiny PR that adds the badges to your README; just say so.

Thanks for building and maintaining Weavon!
