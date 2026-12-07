# docx-editor (eigenpal/docx-editor) 2.42.1 — edition 2026-12 lanes

Runner: `results/edition_2612/lanes_docx_editor.mjs` (Node library lanes, like `jubarte_js.mjs`; no browser).
Logs: `results/edition_2612/logs/lane_docx-editor-2.42.1{,-best-effort}_{convert,redline}.log` (git-ignored).

## Version and how it was verified

* Newest release on 2026-12-02: **2.42.1** — GitHub release/tag `v2.42.1` (2026-12-01, the repo
  releases every package together as `@docx-editor.dev/<pkg>@2.42.1`), npm `latest` = 2.42.1 for
  `@docx-editor.dev/core`, `docx-to-pdf`, `pro`, `react`, `editor-api` (only a
  `2.43.0-canary.*` dist-tag is newer; canaries are not releases). npm `gitHead` of
  `@docx-editor.dev/pro@2.42.1` = `a104b4a547e553c79d88cc005ac119f257b0b3bc`, the commit the
  `v2.42.1` tag points to (cloned and read at that commit).
* Installed under `results/edition_2612/bin/docx-editor-2.42.1/` (git-ignored), exact pins:

  ```sh
  mkdir -p results/edition_2612/bin/docx-editor-2.42.1 && cd results/edition_2612/bin/docx-editor-2.42.1
  echo '{"name":"pin","private":true,"type":"module"}' > package.json
  npm install --no-audit --no-fund --save-exact @docx-editor.dev/docx-to-pdf@2.42.1 \
    @docx-editor.dev/core@2.42.1 @docx-editor.dev/pro@2.42.1 @docx-editor.dev/fonts-cjk@2.42.1
  ```

  Resolved (package-lock): core, docx-to-pdf, pro, fonts, fonts-cjk, i18n all 2.42.1. Node v26.14.0, npm 11.21.3.
  `install.sh` was not edited (outside the lane's files); the command above is the install.
* `@docx-editor.dev/fonts-cjk` is the converter's documented optional peer for CJK text ("install
  the optional package … The converter finds the package without configuration"), the same kind
  of documented font step the superdoc editor lane follows. `@docx-editor.dev/fonts` comes as a
  dependency of docx-to-pdf.

## Task A — DOCX→PDF: lane `docx-editor-2.42.1`

The tool has its own PDF export, a Node library: `exportPdf(bytes, options)` from
`@docx-editor.dev/docx-to-pdf` (no browser involved). Called with **no options** (defaults):

| option | default used | meaning |
|---|---|---|
| `displayMode` | (session default) → **`all-markup`** | tracked insertions/deletions drawn as markup. `result.displayMode` was `all-markup` for 656/656 PDFs (`generate_info.json`). The package README says the default is `all-markup`; its `docs/api.md` table says `proposed` — the code (`export-pdf.ts:109,143`) uses the session's default projection, which reports `all-markup`. |
| `comments` | **`true`** | comments drawn in a Word-like markup pane on the right of each page (balloons + connectors, `markup-pane.ts`) plus native PDF annotations; 63/63 `with_comments_*` PDFs carry annotations. |
| `fidelityPolicy` | `strict` | refuses (throws `PdfFidelityError`) any document whose output would have an `unsupported`/`approximation` diagnostic. Kept: the bench runs tools at their defaults and keeps their refusals. |
| `timeoutMs` | 60000 | the converter's own deadline (`ExportResourceError` `timedOut`), counted as a timeout. |
| `useSystemFonts` | true | macOS font directories (Word's private fonts are not in them). |

So the markup the bench asks for (All Markup, comments shown) is the tool's default; no option was passed.

Output: `results/edition_2612/work/convert/docx-editor-2.42.1/pdf/<stem>.pdf`, with
`generate_failures.json`, `generate_timings.json`, `generate_info.json` (pageCount, displayMode,
diagnostic counts), `generate_retries.json`.

**Counts (convert_1000): 656 written, 344 failed** (all 344 are the converter's own strict
refusals, `PdfFidelityError fidelityUnsupported`). By state: tracking_without_comments 205,
clean 80, with_comments_tracking 54, with_comments_clean 5. Per-doc seconds median 1.0 / p95 5.3 /
max 47.9. Every PDF opens in PyMuPDF with ≥1 page and text.

Top failure reasons (diagnostic codes, a document can have several):

1. `unsupported:font-substitution` — 240 docs (a font the document names is not available, e.g.
   "Times New Roman CYR", "Poppins", "標楷體"; strict refuses the generic substitute).
2. `unsupported:review-presentation` — 130 docs (e.g. "Unsupported revision presentation:
   paragraphMark"; a tracked change it cannot draw in All Markup). This is why tracked documents
   fail most.
3. `unsupported:core-unsupported-style-separator` — 9; then `equation-fallback` 7,
   `core-legacy-textbox` 4, `missing-glyph` 3.

Timeouts: 2 documents timed out in the first pass (one hit the converter's 60 s deadline at 103 s
wall under load, one our 120 s budget); both were retried once at the end: the first converted
(47.9 s), the second ended in a strict refusal (`review-presentation`), recorded with both attempts.

### Second lane: `docx-editor-2.42.1-best-effort` (the tool's ranked lane)

Same call with `fidelityPolicy: "best-effort"` (the option the tool's own refusal message names),
everything else default, to show what the converter draws when it does not refuse. Scored
2026-12-03: **ITT 79.43, median 84.19** (strict default: ITT 55.08, median 78.64). A tool is ranked by its
best lane (`awards.py`), the same rule that ranks docxodus by its `--markup-mode inline` lane: the option
is the tool's own, documented, and the one its refusal message tells the user to pass. Both lanes are
published side by side. Checked before accepting it: 40 of 40 sampled PDFs carry producer
"EigenPal docx-editor.dev 2.42.1"; against jubarte-0.21.0-python it scores higher on 613 of 1000 documents. Output in
`results/edition_2612/work/convert/docx-editor-2.42.1-best-effort/`.
Counts: **996 written, 4 failed** — 3 timeouts after their end-of-lane retry (2 the converter's
own 60 s `timedOut` deadline, 1 our 120 s budget; all three are large tracked documents, two of
them the same two that timed out in the strict lane first time; the machine was at load 85–170) and 1
`PdfDocumentOpenError documentOpenFailed no-main-document`. Per-doc seconds median 2.1 / p95 8.1 /
max 42.9. All 996 PDFs open in PyMuPDF with text.

## Task B — redline: lane `docx-editor-2.42.1`

Applicable: the tool has its own compare. `compareDocuments(original, revised, options)` from
`@docx-editor.dev/pro` (`packages/pro/src/compare/compare-documents.ts:106`; documented in
`docs/site/content/pro/compare-documents.mdx`, "To compare two files without an editor, call
`compareDocuments`. It returns DOCX bytes"). The same engine backs the editor's
`compareDocuments` command, the Review → Compare documents dialog, and `editor-api`'s
`Document.compareFromBase64`. Synchronous, DOM-free, Node.

Called as `compareDocuments(base, next)` with **default options**: `authorName` = the revised
document's last author (`cp:lastModifiedBy`, then `dc:creator`, else "Comparison");
`detectFormatChanges: true`; dates written (`removeDateAndTime: false`, date = now truncated to the
minute, so outputs are not byte-reproducible across runs). A `{ok:false}` result is the tool's
refusal and is recorded as a failure with its `code`/`reason`. When `changed` is false the tool
returns the original bytes and they are written as its output (0 such pairs in this run).

Output: `results/redlines_0929_full/docx-editor-2.42.1/docx/<key>_docx-editor-2.42.1.docx`, with
`generate_failures.json`, `generate_timings.json`, `generate_info.json` (revisionCount, changed),
`generate_retries.json`.

**Counts (redline_1000): 914 written, 86 failed.** Per-pair seconds median 0.22 / p95 1.33 / max 4.6;
no timeouts. 907 of 914 have `w:ins`/`w:del` in `word/document.xml`; the other 7 hold only
formatting revisions (`rPrChange`/`pPrChange`/`tblPrChange`/`tcPrChange`/`sectPrChange`), and one
of those 7 reports `revisionCount: 0, changed: true` (the tool's output, kept).

Top failure reasons (all the tool's own refusals or reader errors):

1. `unsupportedContent (headerFooter)` — 33: "A header or footer of an earlier section differs, and
   that section has no m[atching …]".
2. `unsupportedContent (untrackedContent)` — 15: block content with no tracked-change form (e.g.
   an embedded file); then `unrecordedSettings` 10 and `lockedContent` 10.
3. Unreadable input — `invalidRevised` 8 / `invalidOriginal` 7 (`no-main-document`, e.g. the
   Strict-OOXML `strict01` documents, `invalid-name`), plus 2 thrown `undeclared-prefix` errors and
   1 `unsupportedContent (unverified)` (its self-check: "The compare result does not reproduce both
   documents").

## Commands (from the bench root; resumable — existing outputs and recorded failures are skipped)

```sh
node results/edition_2612/lanes_docx_editor.mjs convert                 # Task A, ranked lane
node results/edition_2612/lanes_docx_editor.mjs redline                 # Task B
node results/edition_2612/lanes_docx_editor.mjs convert --best-effort   # extra, unranked
# options: --limit N (smoke test on the first N rows), --jobs N (default/max 2),
#          --no-retry (skip the end-of-lane timeout retry), --retry-failures (forget recorded failures)
```

Then, as for every lane: `convert.sh docx-editor-2.42.1` to score the PDFs; append
`docx-editor-2.42.1` to `word_queue.txt` for the Word export of the redlines, then `measure.py`.
Those steps were not run here (Word and scorers belong to other jobs).

Runner mechanics: each document runs in a `worker_thread` (≤ 2 at once; the library is loaded once
per worker). 120 s hard budget per item: past it the worker is terminated and the item fails as
`timeout after 120 s`. Errors whose text starts with `timeout` (ours, or the converter's own
`timedOut` deadline) get exactly one more attempt with the same settings at the end of the lane
(`generate_retries.json`; a final failure carries `attempts`). Outputs are written as `.part` and
renamed. Smoke test (first 5 rows each) was run first: 4 PDFs + 1 strict refusal, 5 redlines with
`w:ins`/`w:del`.

## What a reviewer must know

* **License.** `@docx-editor.dev/pro` and `@docx-editor.dev/docx-to-pdf` are under the "EigenPal
  Pro Evaluation License 1.0": internal, non-production evaluation is permitted; production use and
  distributing/publishing *the Software* are not. No license key is needed (`pro/src/license.ts`:
  "honor system … no network request is made for licensing, ever"); none was passed. The package
  itself must stay out of any upload (it lives in git-ignored `bin/`). Whether publishing the
  generated PDFs/redlines in the hub upload is fine is the owner's call; they are outputs, not the
  Software.
* Strict is the converter's default and refuses 34 % of convert_1000; that lane keeps those refusals
  (ITT 0). The tool is ranked by its better lane, `-best-effort` (see above); the strict lane stays published.
* The default `displayMode` is documented inconsistently (README `all-markup`, docs/api.md
  `proposed`); the result field confirms `all-markup` on every PDF.
* The machine was shared (load 85–170). Mid-run the coordinator asked for ≤ 2 processes: the
  best-effort lane (started in parallel at that moment) was stopped and restarted after the strict
  lane, alone; its 3 PDFs written after the last record save were deleted and redone, so every PDF
  has a timing record. The redline and strict convert lanes overlapped earlier (4 worker threads in
  total for ~25 min).
* No network: `@docx-editor.dev/telemetry` is not installed (not a dependency of these packages);
  the only `fetch` in the installed dist is the Emscripten WebAssembly loader for its own bundled
  `.wasm` (read from disk under Node).
