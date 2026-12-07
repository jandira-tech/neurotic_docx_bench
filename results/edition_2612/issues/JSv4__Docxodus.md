[![Best in-browser redline: docxodus](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-04-browser-redline-docxodus.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![Best WASM redline: docxodus](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-10-wasm-redline-docxodus.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![DOCX→PDF: 2 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-pdf-2.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![redline: 3 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-redline-3.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/) [![neurotic_docx_bench: BENCHED!](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/benched-shield.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)

# docxodus was benched in neurotic_docx_bench 2026-12

Hi! We maintain [neurotic_docx_bench](https://github.com/jandira-tech/neurotic_docx_bench), an open benchmark of DOCX tools against Microsoft Word itself: every output is printed or compared the way Word does it and scored page by page against Word's own PDF. docxodus is in the 2026-12 edition, at its latest release, on 1000 documents for DOCX→PDF and 1000 document pairs for redlines (all public, linked below).

**Awards this edition:**
- 🏆 **Best in-browser redline**: 71.44
- 🏆 **Best WASM redline**: 71.44

**Stars:** DOCX→PDF ★★☆; redline ★★★

## What we ran

| Lane | Track | Package | Runs in | Mean: scored (ITT) | Median: scored (ITT) | Scored |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `docxodus-17.1.0` | DOCX→PDF | docxodus 17.1.0 (npm, .NET in WASM, Node) | node | 59.23 (58.82) | 55.80 (55.42) | 993/1000 |
| `docxodus-17.1.0-docxodus-style` | DOCX→PDF | docxodus 17.1.0 (npm, docxodus style) | node | 55.65 (55.26) | 49.47 (49.19) | 993/1000 |
| `docxodus-17.1.0` | redline | docxodus 17.1.0 (npm, .NET in WASM, Node) | node | 73.27 (71.44) | 81.67 (81.24) | 975/1000 |
| `docxodus-17.1.0-browser` | redline | docxodus 17.1.0 (npm, .NET in WASM, browser) | browser | 73.27 (71.44) | 81.67 (81.24) | 975/1000 |
| `docxodus-csharp-17.1.0` | redline | Docxodus 17.1.0 (NuGet, .NET) | dotnet | 73.30 (71.46) | 81.68 (81.26) | 975/1000 |
| `docxodus-csharp-17.1.0-readme-api` | redline | Docxodus 17.1.0 (NuGet, README API) | dotnet | 73.27 (71.44) | 81.68 (81.24) | 975/1000 |

Each figure reads `scored (ITT)`: over the documents your tool produced, then (in brackets) over the whole set, a failure or a missing output counting 0. Awards and stars use the ITT mean. Scores are 0-100 against Word; the method is in the README.


## How we arrived at docxodus's configuration (please check us)

We went back and forth on docxodus more than on any other tool in this edition, and we would rather show you the whole
trail than just a number. Every step below is in [RUN.md](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/results/edition_2612/RUN.md).

1. **Where you came from.** 14.2.0 scored 57.50 in an earlier edition, on a different (2925-document) corpus. On the
   497 documents both versions converted, 17.1.0 goes from 49.09 to 61.36 with the same call. Congratulations on a
   twelve-point jump between releases.
2. **First 17.1.0 run, your CLI's defaults for markup.** Our reference is Word's own *Save as PDF* with *All Markup*,
   and Word draws revisions inline: none of the 410 documents with formatting changes gets a "Formatted:" balloon.
   The default `--markup-mode` (mixed) drew those balloons on 397 of the 410, which our scorer counts as layout that
   is not on Word's page. That run scored 53.16; it is kept on disk, not ranked.
3. **An A/B on 40 documents** (same scorer): the default call 48.98; `--markup-mode inline` 53.67; inline plus Word's
   own Latin fonts 53.91 vs 53.94 on the 39 both converted, so no gain from the fonts. (Word's font folder is 516 MB,
   over the 128 MB `fontTotalBytes` cap, and docxodus refuses a symlinked font folder, so we stage the metric-compatible
   faces Carlito, Caladea and Liberation in a plain folder.)
4. **What the edition runs:** `docxodus convert IN --to pdf --output OUT --review-profile markup
   --markup-presentation word --markup-mode inline --comments margin --comment-column-placement balloons
   --timeout 180000 --font-directory <staged faces>` (`@docxodus/export` 17.1.0). Over the 1000 documents:
   **58.82** (ITT; failures count 0), 7 documents not converted.

   <details><summary>the documents it did not convert</summary>

   - `clean__18b67cc11e_17c3e72cc7f16277427d79c33c20a8ce2322c714a50b5072`
   - `clean__67f497f378_03a7fb6a57b0d73f9c73c2d5556fe93c751bbe991f3a84ec`
   - `tracking_without_comments__1edf67e1e5_8f213f720f5776de6384d10633123cb37b9d1f64abde5fe1__vs__8d793b3df9_8389849ea8c3fee8dacbb8135dd4ac68bf50809dba47953b_redline_ec0b7a80fd`
   - `tracking_without_comments__432bf1c280_010684299d3c5523897eb69efb8c1c743c0a7623137d64fe__vs__1424386e9b_017447de83753a0e3b7afc659df038ef56972925336c6a5b_redline_c323b1ce8e`
   - `with_comments_clean__37c6c62345_3f296ffac9c17a92962156ff41f2b079eb687cd440513fe3`
   - `with_comments_tracking__756fb54224_potpourritest__vs__f7d8cdf9a9_product_roadmap_2026_suggesting_insertions_redline_c6d6371812`
   - `with_comments_tracking__bc85714262_file_170__vs__15b6035cc0_file_171_redline_89c44edb8b`

   </details>

   docxodus's own presentation (`--markup-presentation docxodus --comments margin`) is benched as a separate lane.
5. **Redline.** `compareDocuments(base, next)` from npm `docxodus` 17.1.0 with its defaults (17 has one engine, so
   there is nothing to pin): **71.44** ITT over 1000 pairs. The same call in
   Chromium writes byte-identical DOCX to Node on 1000/1000 pairs, so the browser lane equals the Node lane.
6. **C# / NuGet.** We also run the NuGet `Docxodus` 17.1.0 package in-process, and separately your README's call
   `DocxCompare.Compare(new WmlDocument(a), new WmlDocument(b)).SaveAs(out)`: 975 of 1000 outputs are canonically
   identical to our worker's, and the 25 that differ (document.xml / styles.xml details) are scored as their own lane.
7. **react-docxodus-viewer 0.8.0** is ranked with `renderTrackedChanges: true, commentMode: "margin"` (what Word's
   All Markup shows); its defaults hide all markup and are benched as a separate `-default` lane.
8. **python-redlines 3.0.0** bundles Docxodus 17.0.0; it is benched under JSv4/Python-Redlines.

We settled on this configuration because we believe it is the most favorable one for docxodus on this task. You know
docxodus better than we do, though, and we would really appreciate a review: is `inline` + Word presentation the right
way to match Word's All Markup print? Is there a font setting we should use instead of the staged faces? Is there a
`compareDocuments` option (authors, dates, granularity) a real user would set? If anything is off, we re-run and
publish the corrected numbers.

## Hostile inputs

This edition adds a hostile-input track: 54 malformed or malicious packages (ZIP bombs, size lies, entity expansion, deep nesting, external references, floods), one ordinary custom XML part at half weight, and two ordinary controls, each run in a disposable sandbox with a 300 s and 6 GiB budget, no network but a loopback sink. A refusal that names the problem or a verified, bounded output earns full marks, a generic error exit 0.75; a crash, hang, memory blow-up or unverified output earns none. The cases and the method are in [docs/bombs.md](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/docs/bombs.md), every cell in [RESULTS.md](https://github.com/jandira-tech/neurotic_docx_bench/blob/main/results/bombs_2612/RESULTS.md). The seven cases that name a network reference are withheld from the public report for every tool alike until 2027-03-07, so the scores below leave them out.

| Lane | Operation | Status | Score | crashes | timeouts | memory guard | OOM | disk guard |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `docxodus-17.1.0` | convert | adapter broken |  | 0 | 0 | 0 | 0 | 0 |
| `docxodus-17.1.0` | convert | controls unmeasured |  | 0 | 0 | 0 | 0 | 0 |
| `docxodus-17.1.0` | convert | complete | 91.6 | 2 | 0 | 0 | 0 | 0 |
| `docxodus-17.1.0-docxodus-style` | convert | adapter broken |  | 0 | 0 | 0 | 0 | 0 |
| `docxodus-17.1.0-docxodus-style` | convert | controls unmeasured |  | 0 | 0 | 0 | 0 | 0 |
| `docxodus-17.1.0-docxodus-style` | convert | complete | 91.6 | 2 | 0 | 0 | 0 | 0 |
| `docxodus-17.1.0` | redline | complete | 91.3 | 0 | 4 | 0 | 0 | 0 |
| `docxodus-17.1.0-browser` | redline | complete | 80.8 | 0 | 4 | 0 | 0 | 0 |
| `docxodus-csharp-17.1.0` | redline | complete | 94.2 | 0 | 0 | 0 | 0 | 0 |

*Adapter broken* means the lane did not give a verified output for the two ordinary controls, so its hostile cells are not scored: that may well be our harness, and we would welcome a pointer.

## Reproduce it (and tell us where we are wrong)

The fixtures are public on Hugging Face: [arthrod/neurotic_docx_bench-fixtures](https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures) (ODC-By). One script downloads exactly the files a lane is scored on, checks each against its sha256, runs the lane as the edition did and prints your score next to ours:

```sh
git clone https://github.com/jandira-tech/neurotic_docx_bench && cd neurotic_docx_bench && uv sync
uv run python scripts/reproduce/reproduce.py --lane docxodus-17.1.0 --track convert
uv run python scripts/reproduce/reproduce.py --lane docxodus-17.1.0-docxodus-style
uv run python scripts/reproduce/reproduce.py --lane docxodus-17.1.0 --track redline
uv run python scripts/reproduce/reproduce.py --lane docxodus-17.1.0-browser
uv run python scripts/reproduce/reproduce.py --lane docxodus-csharp-17.1.0
uv run python scripts/reproduce/reproduce.py --lane docxodus-csharp-17.1.0-readme-api
```

Redlines are scored after Microsoft Word prints them (macOS); without Word, add `--no-score` and send us the DOCX. If a number differs from ours, a document is unfair to your tool, or the lane is not configured the way you would configure it, please [open an issue](https://github.com/jandira-tech/neurotic_docx_bench/issues) or reply here: we fix the bench, re-run the lane and credit you in the CHANGELOG.

## A badge for your README

You earned it: docxodus is **BENCHED!** Plenty of tools say they are Word-compatible; very few have a public, reproducible number against Word to back it. The badge links to the edition's results, so your users can check the claim in one click. Any of these works:

```markdown
[![Best in-browser redline: docxodus](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-04-browser-redline-docxodus.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![Best WASM redline: docxodus](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/winners/award-10-wasm-redline-docxodus.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![DOCX→PDF: 2 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-pdf-2.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![redline: 3 of 3 stars](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/stars-redline-3.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
[![neurotic_docx_bench: BENCHED!](https://raw.githubusercontent.com/jandira-tech/neurotic_docx_bench/main/docs/badges/v2/benched-shield.svg)](https://jandira-tech.github.io/neurotic_docx_bench/edition-2026-12/)
```

More styles (light, dark, legal blackline, WordprocessingML) are in [docs/badges/v2](https://github.com/jandira-tech/neurotic_docx_bench/tree/main/docs/badges/v2). If you like, we can open a tiny PR that adds the badges to your README; just say so.

Thanks for building and maintaining docxodus!
