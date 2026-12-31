---
license: odc-by
pretty_name: neurotic_docx_bench results (DOCX tools scored against Microsoft Word)
language:
- en
- multilingual
task_categories:
- other
tags:
- docx
- ooxml
- pdf
- benchmark
- redline
- tracked-changes
- document-comparison
- document-rendering
- docx-to-pdf
- microsoft-word
- legal
source_datasets:
- superdoc-dev/docx-corpus
---

# neurotic_docx_bench results

Results of [neurotic_docx_bench](https://github.com/jandira-tech/neurotic_docx_bench), an open
benchmark that scores DOCX tools against Microsoft Word's own output. Two tasks are measured:

- **DOCX → PDF**: each tool converts the same documents, and every page is compared with the PDF
  Word itself prints from that document.
- **Redlines**: each tool produces a tracked-changes DOCX from the same document pairs; Word renders
  that redline, and every page is compared with Word's render of Word's own *Compare*. The bench also
  accepts and rejects every change and checks the text against the revised and the original
  document (the semantic score).

Scores run from 0 to 100 per document. A failure or a missing output counts as 0 in the ITT
(intent-to-treat) mean, which is the ranking figure; the mean over produced outputs is shown beside
it. The inputs and Word's reference outputs are in the companion dataset
[arthrod/neurotic_docx_bench-fixtures](https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures).

**Author's own tools.** The bench is maintained by Arthur Souza Rodrigues (Jandira Technologies),
who also writes jubarte and jubarte-js, two of the ranked tools. Their rows are marked †, run under
the same rules, and win no awards. Every place the harness touches another tool's code is listed in
[`docs/VENDOR_NOTES.md`](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/docs/VENDOR_NOTES.md).

## Editions

| Edition | What | Where |
|---|---|---|
| **2026-12** (latest) | Every tool at its newest release, each interface (CLI, library, MCP, browser, WASM, Python, Rust, .NET) as its own lane: 86 conversion lanes on 1000 documents and 42 redline lanes on 1000 pairs, from 56 third-party tools plus jubarte and jubarte-js; a hostile-input track | [edition page](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/), [report against Word for Mac](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/results/edition_2612/REPORT.md), [report against Word for Windows](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/results/edition_2612_winword/REPORT.md) |
| 1.2.0 (2026-12-07) | Result stores of bench version 1.2.0 | `v1.2.0/` in this dataset |
| 1.0.0 (2026-10-28) | Result stores of bench version 1.0.0 | `v1.0.0/` in this dataset |

## Two references: Word for Mac and Word for Windows

The primary oracle is Microsoft Word for Mac. For edition 2026-12 the same tool outputs were also
scored against Microsoft Word for Microsoft 365 on Windows 11 (Word 16.0.20625, run in a VM): Word's
PDFs of the conversion set, its compares of the redline set, its PDFs of every lane's redline and its
Accept All / Reject All were redone on Windows for 85 of the 86 conversion lanes (doxx produced no
output) and all 42 redline lanes, and each tool ran on its Windows build where one exists. The Windows report shows both scores side by side; the Mac scores stay the primary
publication. Word for Windows' reference files are under `word_windows/` in the fixtures dataset.

## Method in brief

- Fixed sets: `convert_1000` and `redline_1000`, listed with sha256 in the repository
  (`results/sets/`) and in the fixtures dataset.
- Page scores combine pixel similarity, ink overlap, drift-tolerant SSIM and text boundaries; full
  method in the repository README and `results/edition_2612/RUN.md`.
- `word-identity` (Word against Word) and `null-baseline` (the base document unchanged) are
  calibration rows, not tools.
- Known limits: the visual score has not been validated against human judgment of redline quality;
  revision colour varies between Word sessions, so a colour-free companion score is reported beside
  each redline score; Word-rendered rows can only be reproduced on a machine with Word.
- Any lane can be reproduced with `scripts/reproduce/reproduce.py`, which downloads exactly the
  scored fixtures, checks each sha256, runs the lane and prints the result beside the published one.

## What is in this dataset

Per bench version (`v<version>/`): the result stores (`bench.jsonl`, `converters.jsonl`,
`docsets.json`, `detail/`, `archive/`), the published pages (`RESULTS.md`, `RESULTS_DETAILED.md`),
the tool registry and `fixtures-used.json`, which lists every oracle file each document set was
scored against with its sha256. Each version folder carries a `MANIFEST.sha256.json` covering the
files uploaded with it. `release/ndb-v*/` holds the release bundles the result sites are built from;
raw run outputs, when uploaded, are under `outputs/`.

## Licence

The database (this collection, its selection and arrangement) is under the
[ODC Attribution License 1.0](LICENSE-ODC-BY-1.0.txt). It contains information from
[superdoc-dev/docx-corpus](https://huggingface.co/datasets/superdoc-dev/docx-corpus), also ODC-By;
see `NOTICE`. ODC-By does not license copyright in the individual `.docx` files, which were collected
from the public web and may have their own rights. The benchmark code is Apache-2.0,
except the scoring files derived from SuperDoc, which are AGPL-3.0-only (listed in its `NOTICE`).

## How to cite

```bibtex
@misc{souzarodrigues2026neuroticdocxbench,
  author       = {Souza Rodrigues, Arthur},
  title        = {neurotic\_docx\_bench: {DOCX} Conversion and Redlining Measured Against {Microsoft Word}},
  year         = {2026},
  note         = {Edition 2026-12, scored against Word for Mac and Word for Windows},
  organization = {Jandira Technologies},
  howpublished = {\url{https://github.com/jandira-tech/neurotic_docx_bench}},
  url          = {https://huggingface.co/datasets/arthrod/neurotic_docx_bench}
}
```

Please also cite the source corpus as `superdoc-dev/docx-corpus`. To cite the code itself, use the
repository's [`CITATION.cff`](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/CITATION.cff)
(GitHub's "Cite this repository" button).

## Links

- Code and method: [jandira-tech/neurotic_docx_bench](https://github.com/jandira-tech/neurotic_docx_bench)
- Fixtures: [arthrod/neurotic_docx_bench-fixtures](https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures)
- Edition 2026-12: [jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
- Interactive case browser and leaderboard: [benchmarks.law/neurotic-docx-bench/](https://benchmarks.law/neurotic-docx-bench/)
- Report a wrong number or an unfair document: [issues](https://github.com/jandira-tech/neurotic_docx_bench/issues)
