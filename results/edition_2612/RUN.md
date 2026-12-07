# Edition 2026-12 — every tool the bench ever measured, at its newest release, on 1000 + 1000

Started 2026-12-02. One run of the whole field, so the numbers sit side by side: every tool the
stores ever named, each at the newest version its registry listed on 2026-12-02, through every
interface it ships (library, CLI, long-lived worker, WebAssembly in Node, WebAssembly in a real
browser, MCP server), on

* **redline_1000** (`results/sets/redline_1000.csv`): `redline_600` plus 400 compares drawn by
  the same seeded balanced draw from the 2611-pair Word pool — every compare has Word's own
  redline (Word for Mac) as the oracle;
* **convert_1000** (`results/sets/convert_1000.csv`): `convert_860` plus 140 corpus documents in
  the same state mix — every document has Word's own PDF as the oracle.

Both are supersets (`sets_1000.json`), so each lane can also be read on the 600 / 860 subsets the
older lanes were scored on. Built by `neurotic_docx_bench.fixed_sets_1000` (tests:
`tests/test_fixed_sets_1000.py`).

## Rules (the bench's own, nothing new)

* Word renders both sides of a redline: each tool's redline DOCX is exported to PDF by Word for
  Mac (`scripts/word_pdf.py`, the watchdog driver) and scored against Word's compare
  (`results/redlines_0929_full/measure.py --fresh … --sample-csv set-redline_1000.csv`).
* Intent-to-treat: a pair or document a tool refuses, crashes on, times out on, or whose output
  Word cannot open, scores 0. Both ITT and scored-only figures are printed.
* Same flags for every lane, jubarte included (`word_queue.sh`: `--crash-limit 1 --nudge-after 5
  --nudge-wait 1 --empty-limit 10 --timeout 300`, then one osascript-per-document pass).
* A Word PDF is reused only for a byte-identical redline (sha256 of the DOCX), the content cache's
  rule; every reuse is a line in `<lane>/reused.jsonl`.
* Tools run as their users get them: the published package at its newest version, its default
  options, its own refusals kept (never retried with other settings).
* Rasters are temporary; candidate PDFs and DOCX stay in git-ignored folders until the hub upload.

## How to run a lane

| step | command (from the bench root) |
|---|---|
| install | `results/edition_2612/install.sh <name>` (pins, isolated folders under `bin/`) |
| redline | `results/edition_2612/gen.sh <lane>` → `results/redlines_0929_full/<lane>/docx` |
| Word | append `<lane>` to `word_queue.txt`; `word_queue.sh` (one driver, one lane at a time) |
| score redlines | `uv run python results/redlines_0929_full/measure.py --fresh results/compare_regen/out --regen-list results/compare_regen/regen_list.csv --device mps --sample-csv results/redlines_0929_full/set-redline_1000.csv <lane>` |
| convert + score | `results/edition_2612/convert.sh <lane>` → `results/docx_to_pdf_<lane>_set-convert_1000.json` |

Interfaces beyond the generators already in `scripts/generate-native-redlines.ts`:
`mcp_client.py` (one MCP server per lane, `tools/call` per document), `browser/run.mjs` (the
engine in Playwright's Chromium, bytes in and out of the page), `jubarte_js.mjs` (jubarte-js's
Node library, the calls its MCP server makes), `folio_redlines.ts` (folio's own compare-benchmark
call, strict and `onUnverified: "emit"`).

## Versions (newest on 2026-12-02)

| tool | version | channel |
|---|---|---|
| jubarte (Rust) | 0.21.0 (`e90681c`; main is 0.21.0 + MCP packaging only) | GitHub release asset (SHA256SUMS checked), crates.io, npm `jubarte-wasm`, PyPI `jubarte-docx` |
| jubarte-js (`../jubarte-first`) | 0.2.0 at `1b3a4614` (HEAD) | the checkout, built with `pnpm run build` |
| docxodus | 17.1.0 | npm `docxodus` / `@docxodus/export`, NuGet `Docxodus` |
| folio | `@stll/folio-core` 0.89.0, `@stll/folio-react` 0.42.8 | npm |
| SuperDoc | `superdoc-sdk` 2.34.0, `@superdoc/sdk` 2.34.0, `superdoc` 2.37.0 (editor), `@superdoc/cli` 0.57.0, `@superdoc/mcp` 1.21.0 (re-checked 2026-12-02 21:15 UTC) | PyPI, npm |
| stemma | 0.9.0 | crates.io `stemma-cli` |
| safe-docx | 0.26.1 | npm `@usejunior/docx-compare`, `@usejunior/safe-docx` (MCP) |
| redlines | 0.6.2 (+ nupunkt 0.8.0) | PyPI |
| docxide-pdf | 0.23.0 | crates.io |
| rdocx | 0.17.0 | crates.io `rdocx-cli` |
| office2pdf | 0.11.1 | crates.io `office2pdf-cli` |
| pdfitdown | 4.2.0 | PyPI |
| dxpdf | 0.8.1 | crates.io |
| doxx | 0.1.4 | crates.io |
| libreoffice_convert_rust | 0.1.0 | crates.io |
| LibreOffice (soffice) | 26.8.3 | Homebrew cask |
| PyMuPDF Pro | 1.28.2 (unlicensed: first 3 pages) | PyPI |
| Wordcraft | 0.19.1 | GitHub release |
| docx-redline-js | 0.11.3 | npm `@ansonlai/docx-redline-js` |
| react-docxodus-viewer | 0.8.0 | npm |
| python-redlines (JSv4) | 3.0.0 (Docxodus 17.0.0 bundled; also Open-XML-PowerTools' WmlComparer) | PyPI `python-redlines[all]` |
| f-office (late addition, 2026-12-06; 49 stars, below the 100-star bar, included on request) | 0.4.2 (released 2026-12-05) | GitHub release `foffice` (SHA256SUMS checked: CLI and MCP), npm `@f-office/core` 0.4.2 + `@compatifont/fonts` 0.2.2 (Node and Chromium) |
| weavon (late addition, 2026-12-06; 722 stars) | 0.2.0 and 0.3.0 (released 2026-12-07) | GitHub release `weavon` (SHA-256 checked): CLI convert, MCP convert, CLI `diff` redline, each version its own lanes. The npm `weavon` WebAssembly build (0.2.0 and 0.3.0 alike) reads Markdown/HTML/JSON/PDF only ("Unknown input format 'docx'"; the Node-API addon that reads DOCX is not published on npm), so it has no Node or browser lane |
| Apryse SDK | 12.3.0 | pypi.apryse.com; needs `APRYSE_API_KEY` (a demo key watermarks; not on this machine) |

## Lanes

Status is kept in `STATUS.md` (regenerated by `status.py`).

## Notes from the run

* **SuperDoc** is measured only through SuperDoc's own packages (the owner's call, 2026-12-02): the
  Python SDK and the Node SDK (the same `diff capture/compare/apply` host the CLI exposes), and the
  editor in the browser for rendering. yuch85/superdoc-redlines is not part of the edition. SuperDoc's
  MCP server (1.21.0) has editing tools but no compare and no PDF export, and SuperDoc has no PDF
  export at all: not applicable to either task, never 0-ranked for it.
* **Byte identity across interfaces.** jubarte-wasm in Chromium writes the same bytes as in Node on
  1000/1000 pairs, and docxodus 17.1.0 in Chromium the same as in Node on 1000/1000: their Word PDFs
  are reused (`reused.jsonl`). Interfaces that stamp the current time (jubarte-js, the MCP servers
  without a date) differ byte-wise, so each is exported by Word on its own.
* **Adapter facts found on the way**: safe-docx 0.26 refuses the `engine` option (one engine now);
  the PyPI jubarte wheel names its binding `jubarte`; jubarte-js ships ESM only and its browser build
  needs bundling (esbuild, as a web app would) and takes `{arrayBuffer}`; `jubarte mcp` refuses
  absolute paths (root-relative ones work); `wordcraft-cli run --cmd` does nothing when stdin is at
  EOF, so the lane passes the same parameters as `run --script FILE`; stemma refuses 731 of 1000
  pairs on its own (`UnsupportedEdit`), counted 0 under ITT.
* **docx-redline-js** was retired in #88 only because its workspace package pointed at an unavailable
  sibling repository; the npm package 0.11.3 has no such dependency, so it is back, through the
  bench's own former adapter (text reconciliation, as before).
* **Apryse 12.3.0** refuses to start without a license key; the edition's Apryse lanes wait for one.
* Word for Mac crashes on some redlines (`Connection is invalid`); `word_pdf.py` recovers and goes on,
  and a document that crashes it again is a failure (`--crash-limit 1`), as for every lane.
* Jobs run in detached `screen` sessions (`restart.sh`); every one resumes from disk.
* **Browser editors** (`editors/README.md`): SuperDoc 2.37.0, folio-react 0.42.8 and
  react-docxodus-viewer 0.8.0 (on docxodus 17.1.0) render each document in Chromium and print their
  laid-out pages (`prefer_css_page_size`, so A4 and mixed page sizes print as laid out). Word's oracle
  shows All Markup, and the bench asks every converter for that, so the ranked lanes use each editor's
  own markup options (SuperDoc `viewing: {trackedChanges: "markup", comments: true}`; docxodus viewer
  `renderTrackedChanges: true, commentMode: "margin"`; folio shows markup by default). The editors'
  defaults are kept as `-default` lanes: SuperDoc's differ from markup on 63 of 1000 (comment
  highlights; its comment threads sit in an unprinted sidebar), docxodus's hide all markup.
  folio refuses 3 documents (`CanonicalSessionRefusalError`); no editor timed out.
* **MROffice** (XinaTian/MROffice v0.1.10, `77a57b8c`, `lanes_mroffice.md`): the open-source repository
  holds browser editors that refuse `.docx`, with no PDF export and no compare; MR Office's Word engine is
  closed and reachable only through mroffice.ai's paid hosted API (`/embed/convert`, `/embed/compare`),
  which needs an account key and uploads every document. Both lanes wait on the owner's decision; the
  runner (`lanes_mroffice.py`) is ready and has not been run against the service.
* **Word's revisions display (2026-12-02).** Another session's Word driver set `revisions mode` to
  mixed (balloons) and Word kept it as its default; every redline Word exported that day carried a
  balloon pane the oracle (and the Nov 30 exports) do not have — formatting changes showed as
  "Formatted:" balloons in 262 of 275 such redlines, none of 491 before. Those exports (jubarte CLI's
  336, docxodus's 976) are set aside in `<lane>/pdf_by_word.balloons_20261202/` with the score made
  from them, and are redone once Word is back to inline revisions. `word_canary.sh` now checks this
  before every lane and stops the queue on a balloon.
* **doc-ops-mcp parse fault, 2026-12-03 13:36-14:00Z (rerun, nothing scored from it):** for most documents doc-ops-mcp 0.3.8 prints its own log lines (not JSON) on stdout, the MCP channel, and `mcp_client.py` stopped on the first one (`JSONDecodeError`), which failed 71 of the first 100 documents. The MCP SDK clients report such a line and keep reading; `mcp_client.py` now skips any stdout line that is not a JSON-RPC message, and 8 of 8 documents that had failed then converted. The faulty run was stopped before scoring, its PDFs deleted (its log is kept as `logs/convert_doc-ops-mcp-0.3.8.parse_fault_20261203.log`) and the lane rerun from scratch (screen ndb-convert-dops, log `logs/convert_queue3.log`). The jubarte MCP lanes, scored earlier with the same client, never print to stdout, so the change does not touch them.
* **Stale lane list, 2026-12-03 12:36Z (nothing scored from it):** `convert_group.sh` reads `work/convert_group.txt` through one open file, so the second runner (started 2026-12-02) still saw the docx4j line as `docx4j-11.5.3` after it was renamed to `docx4j-17.3.7`, and stopped with "unknown lane". docx4j-17.3.7 runs on its own (`convert.sh docx4j-17.3.7`, screen ndb-convert-docx4j, log `logs/convert_queue3.log`) under the same slot limit; a fresh `convert_group.sh` pass at the end picks up any other lane a stale list missed.
* **Conversion queue fault, 2026-12-03 09:36-09:45Z (fixed, nothing scored from it):** four lanes passed
  `{out} >> $log` to `cli_lanes.py`; zsh reads a bare `{word}` before a redirection as a file-descriptor
  variable and drops it, so minipdf, ibisOffice and pandoc ran without an output path and failed every
  document (gotenberg had the same line but had not run). They now use the `@OUT@` spelling the script
  documents. docboss, docxodus-style and officeimo converted but their `--score-only` labels were missing
  from `bench.registry.yaml`, so scoring refused them; the 14 externally converted lanes are registered now.
  No report was written for any of them; each lane is rerun from the start (the PDFs already made are kept).
* **docboss 0.3.0** (`docboss_pdf.py`): the first run died silently at document 172 (172 of 1000; docboss
  spun on it for more than 300 s on all cores). Each document now runs in its own child process under the
  300 s limit every lane has, so a timeout or a native crash is that document's failure and the lane goes on.
* **ranuts/document 0.0.9** (`lanes_ranuts_document.md`): DOCX→PDF through its own embed API in
  Chromium (OnlyOffice x2t, image pinned by digest), 1000/1000; tracked changes as markup, comments
  not printable (no option). Redline not applicable: its Compare needs a document-server conversion the
  server-less build reroutes to x2t, which refuses (error -25, x2t code 88), in the GUI as well; evidence
  in `redlines_0929_full/ranuts-document-0.0.9/not_applicable.json`.
* **eigenpal/docx-editor 2.42.1** (`lanes_docx_editor.md`): `compareDocuments` (914 redlines) and
  `exportPdf` (strict default: 656 PDFs, 344 own refusals; `-best-effort`: 996, ITT 79.43, the tool's ranked lane since a tool is ranked by its best lane). Evaluation
  licence: packages kept out of git; outputs' publication is the owner's call.
* **moalhaddar/docx-to-pdf** (b532f3a, LibreOffice 7.4.7 in its image) and **docx2pdf-converter** 2.1.1
  (macOS path is `textutil`, which writes no PDF: 0/1000, not ranked; Windows path is Word itself, the oracle; ranked lane `docx2pdf-converter-2.1.1-linux` runs its Linux path, unoconv + Debian's LibreOffice 7.4.7, in a container) — `lanes_docx2pdf_tools.md`.
  Its 121 failures ("exit 1 ... Node.js") are the package's own path: `unoconv` loses LibreOffice mid-import ("Office probably died. Binary URP bridge disposed"), the same on every retry; `soffice --convert-to pdf` in the same container converts the documents we checked, but the package does not call it, so they count 0 under ITT.
* **SuperDoc Rust SDK** 2.34.0 (`lanes_superdoc_rust.md`): its runtime binary is byte-identical to the
  Python and Node SDKs' (sha256 c42faea9, `superdoc` 0.57.0).
* **pdfitdown**: the installed distribution is 4.2.0 (PyPI, newest), but its CLI's `--version` prints
  `pdfitdown 4.0.0` (a stale string upstream), which is what its `converters.jsonl` line records.
* **docxodus DOCX→PDF: inline revisions (2026-12-03).** Word's oracle draws revisions inline (0 of 410
  documents with formatting changes carry a "Formatted:" balloon); docxodus's default `--markup-mode`
  is mixed, which drew such balloons in 397 of them. On 40 documents of convert_1000 (`docxodus_ab.sh`,
  same scorer): the former call 48.98, `--markup-mode inline` 53.67, inline plus Word's own Latin fonts
  53.91 vs 53.94 on the 39 both converted (no gain; one more refusal; Word's whole font folder is
  516 MB, over docxodus's 128 MB `fontTotalBytes` cap, and docxodus refuses symlinked font folders).
  The bench's docxodus call now passes `--markup-mode inline` (`docx_to_pdf.convert_command`, tested);
  the first 1000-document run (53.16) is kept as `*.markup_mixed_20261202*` and its converters.jsonl
  line stays (append-only). Earlier docxodus figures were on other sets: 14.2.0's 57.50 is the 2925
  corpus; on the 497 documents both scored, 14.2.0 49.09 vs 17.1.0 61.36 (former call).
* **Load (2026-12-03).** Three conversion lanes scoring at once (27 MPS workers) froze the machine and
  left Word unanswering (the canary got no PDF and stopped the Word queue). Scoring now uses `--jobs 7`
  (the owner's setting), `convert.sh` runs at most `CONVERT_MAX` (2) lanes at once, every edition job
  runs at nice 20, and a canary without a PDF makes the Word queue wait and retry (only a balloon stops it).
* **doxx 0.1.4** has no PDF export (`--export` takes markdown, text, csv, json, ansi): 0/1000, as in the
  August and September runs. **pymupdf-pro 1.28.2**: the first run found its isolated env missing (an
  adapter gap, 0/1000, kept as `*.no_env_20261203*`); the env was created from its lock and the lane re-run.
* **soffice 26.8.3 and libreoffice_convert_rust 0.1.0** score the same (58.80 / 57.04): the crate drives
  the same installed LibreOffice (998 of 1000 per-document scores identical).

## Word revisions view enforced per document (2026-12-03)

The once-per-lane canary was not enough: another job on the same Word switched its revisions view
to mixed/balloons mid-lane, and 221 of the 994 jubarte-0.21.0-cli PDFs exported after 2026-12-01
carry balloons ("Formatted:"/"Deleted:" text; every other lane's Word PDFs of this edition: none).
scripts/word_pdf.py gained `--revisions-view inline`: right before each save as PDF (one-document
export, batch, accept/reject batches) it sets that document's window to in line revisions; unset,
the scripts are byte-identical to before (tests/test_word_pdf.py). Checked live: with Word left in
balloon revisions, the canary exported without the flag had balloons, with it inline. word_queue.sh
(lanes and tracks) and word_canary.sh pass it. The 221 balloon PDFs moved to
redlines_0929_full/jubarte-0.21.0-cli/pdf_by_word.balloons_20261203/ and the lane was taken out of
word_done.txt, so the queue re-exports them.

## jubarte-wasm conversion: embedded fonts only (2026-12-03)

jubarte-0.21.0-wasm-node: 1000/1000 scored, mean 66.43, median 68.58, vs 78.29 for the native CLI
on the same set. Not a harness setting: `docxToPdf` takes no font input; its docs say fonts come from
the embedded Carlito / Liberation set and the native system/cloud font overrides are no-ops under
wasm (no filesystem). The native CLI draws the documents' own fonts (Calibri, Times New Roman, ...)
from the system, the wasm build their metric-compatible stand-ins, and the scorer sees the glyphs.
The lane is scored as the package ships.
jubarte-0.21.0-wasm-browser (web target in Chromium): 1000/1000, mean 66.43, median 68.58, the same
as wasm-node (same embedded fonts). jubarte-0.21.0-cli re-export with `--revisions-view inline`: back
to 994 PDFs, none with balloons.

## Word driver listed folded copies twice (2026-12-03)

prep_word.py stages each lane's redlines under their long names; scripts/word_pdf.py trims names over
80 characters and, when last run's trimmed copy with the same bytes is already there, folds the
long copy into it. The folder listing held both names, so the folded document stayed in the batch
twice: docxodus-17.1.0 started a 1992-item batch for 1000 redlines (each exported twice, the second
time over the first). trim_long_names now returns each document once (test in
tests/test_word_pdf_manifest.py); the lane was stopped 20 items in and restarted: documents=1000.
The "(N staged)" in word_queue.log counts the folder before the fold and still reads 1992.
Earlier lanes lost only time to it (the same PDF written twice).

## jubarte-js-0.2.0-browser: fonts served beside the bundle (2026-12-03)
The first two runs wrote 0 of 1000: the browser build fetches its Carlito faces from `fonts/` next to the bundle
(`new URL("./fonts/…", import.meta.url)`, as the package's README describes for esbuild bundles), and
`browser/bundle/` had no `fonts/`. Copied the package's own `dist/fonts/*.ttf` (sha256-identical) into
`browser/bundle/fonts/` and requeued the lane.

## Redline lanes with many generate failures: audited as the tools' own refusals (2026-12-03)
Checked every lane with more than 5% failures (generate_failures.json grouped by message) before Word:
- superdoc 2.34.0 (py, node, rust; 864/1000 each): `diff.apply` refuses (tracked shared definition replacement 558,
  section count changes 132, comment replay 119, ...) and points to "the versioned document review session's
  applyTarget". In @superdoc/sdk 2.34.0 that is `runTrackedComparisonReview`, whose `reviewSession.applyTarget` is
  supplied by the integrating application (its own versioned review service), not implemented by the SDK
  (dist/tracked-review-route.js). The SDK's own redline of a complete DOCX pair is capture/compare/apply, as benched.
- safe-docx 0.26.1 CLI/MCP (483/543): its publication safety checks (formattingFidelity, accept/rejectParagraphProperties)
  and unsupported text-box revisions, by design.
- stemma 0.9.0 (731): `UnsupportedEdit` (e.g. "package reconciliation cannot switch active style 'Normal'").
- docx-redline-js 0.11.3 (136): its own output validation (comments rel missing, numbering part missing, id conflicts).
- docx-editor 2.42.1 (86): `compare refused: unsupportedContent` (header/footer of an unmatched section, locked content, ...).
- folio 0.89.0 strict (552): CompareDocxRoundTripError refusals and 300 s timeouts; the emit lane has 899.
- betteroffice 0.6.1 and paper-docx 0.2.1 (discovery round 2): both redline text edits between two packages that are
  otherwise the same, by design, and refuse anything else. betteroffice refuses any differing non-body part
  (`opaque-part-change: [Content_Types].xml differs`), existing tracked changes, paragraph add/remove, formatting,
  tables and fields; its `limits` can only tighten (a raised `maxChanges` is refused as `invalid-options`), so its
  defaults are used. paper-docx refuses package-part additions/changes (`docProps/core.xml`, which Word rewrites on
  every save, differs in 989 of the 1000 pairs) and formatting changes; `materialize="accept"` (documented; its own
  refusal names it) resolves pending revisions as Word's Compare does. Of the 1000 pairs only 6 have every part
  outside `word/` identical, so nearly every pair is refused. Both were checked on a one-word edit of a corpus
  document: correct `w:ins`/`w:del` by Redline.
A refusal is that tool's result (0 in the ITT figures, excluded from scored-only); none is a harness error.

BetterOffice audit (2026-12-03, `diagnostics/betteroffice_diag.mjs`, output beside it). Every pair was compared twice
more: (A) the real pair with `unsupported: "report"`, which lists every blocking condition, and (B) a body-only pair,
the original package with only the revised `word/document.xml` swapped in, so that no difference outside the body
remains. A: 0 of 1000 accepted; 990 are blocked inside the body (formatting-change 747, structure-change 596,
out-of-scope-change 434, table-change 328, existing-revisions 197, paragraph insertion/deletion 122/108,
ambiguous-alignment 99, limit-exceeded 44, ...); only 10 are blocked by package-part differences alone. B: 10 of 1000
accepted, the same 10; the other 990 are still refused for body content. So the refusals are not Word's metadata
rewrites: redline_1000 mostly compares different documents, and documents that already carry tracked changes, which
compareDocx's documented scope (text edits in otherwise unchanged paragraphs, "never a partial redline") excludes. The
official lane is the real pair, as for every tool; its ITT stays 0.

## jubarte-js-0.2.0-ast redlines: 182 that Word will not open (2026-12-03)

All 1000 pairs generated, but Word printed 818. The batch pass failed 364. Most of those failures read "Word experienced
an error trying to open the file" (84), "unreadable content" (7 files) or followed a Word crash (14), and 19 were lost
connections. A serial retry pass (`--no-one-osascript`) printed 182 of them. Word's replay then opened each of the other
182 alone and still failed ("still failing, so it is the file"). The "couldn't find your file" dialogs in the retry log
are Word's second dialog after a failed open. They are not a staging fault: all 1182 staged files are present. The 182
count 0 in the ITT figures: scored mean 63.8 over 818, ITT mean 52.2.

## Discovery round 2 (2026-12-03): tools with at least 100 GitHub stars

Added after a search for further DOCX→PDF and DOCX redline tools; each runs with its own CLI or API, defaults.
- **adeu 4.2.1** (PyPI; redline): `adeu diff --author adeu <base> <next> -o <out.docx>`. 608/1000 written; its own
  refusals: `BatchValidationError` 290, non-XML characters 20, "could not extract text" 13, and image/part-layout
  guards (`⚠️ A text change overlapping an added/removed inline image was skipped`, 25 in all).
- **unoserver 3.7** (PyPI; redline): `unocompare --file-type docx <base> <next> <out>` against one `unoserver`
  per shard, LibreOffice 26.8.3 on Debian in Docker (`bin/unoserver-3.7/Dockerfile`, `unoserver_lane.py`). The pair
  is copied to a writable folder first: from a read-only mount LibreOffice's compare silently returns the new
  document unchanged. A crashed LibreOffice ("Binary URP bridge disposed") is restarted and the pair counts failed.
- **MiniPdf.Cli 0.43.2** (.NET tool; PDF): `minipdf convert <in> -o <out>`.
- **OfficeIMO.Word.Pdf 3.6.2** (.NET; PDF): `WordDocument.Load(path)` then `SaveAsPdf` (`officeimo-3.6.2/Program.cs`).
- **ibisOffice 0.8.10** (macOS release; PDF): `ibisOffice --export pdf --out-dir <dir> <in>`, sha256-checked zip.
- **pandoc 3.14** (PDF): `pandoc <in> --pdf-engine=typst -o <out>` (typst 0.15.1); pandoc has no PDF writer of its
  own, typst is its dependency-free engine. pandoc reads document content, not page layout, so its score is
  expected low; it is benched because it is the most-starred tool that turns DOCX into PDF.
- **calibre 9.19.0** (notarized macOS dmg, sha256 207c80d8…, run from `bin/`, its config kept there): two lanes.
  `calibre-9.19.0-default` is the manual's `ebook-convert in.docx out.pdf` with no options. `calibre-9.19.0`
  (`calibre_one.py`) sets what a user wanting Word's layout sets in the conversion dialog: calibre's DOCX input emits no
  `@page` rule (it reads `w:pgSz`/`w:pgMar` only to size frames and images), so the PDF would otherwise be Letter with
  72 pt margins; the first section's page size and margins go in as `--custom-size WxH --unit point` and
  `--pdf-page-margin-*`, plus `--docx-no-cover`, `--disable-font-rescaling`, `--minimum-line-height 0`. calibre does
  not render headers or footers. The tool is ranked by its better lane.
- **PHPWord 1.4.0** (Docker `ndb/phpword:1.4.0`, PHP 8.4.28, `--network none`): `IOFactory::load`, then
  `createWriter($phpWord, 'PDF')->save` with `Settings::setPdfRenderer(MPDF)` (mPDF 8.3.2), defaults
  (`phpword_one.sh`, `docker/phpword/convert.php`). Of the three renderers PHPWord documents, mPDF is its docs' own
  example and on the smoke set the only one that rendered non-Latin text (dompdf and TCPDF print "?"; dompdf also
  clipped text at the left margin). PHPWord writes HTML that the renderer paginates, so Word's breaks are not
  reproduced. `memory_limit` raised to 4 GB (the image ships no php.ini; 128 MB default).
  Result: 92 of 1000 fail inside PHPWord or mPDF (uncaught PHP errors): 36 TypeError in the Word2007 reader's setCommentReference, 22 InvalidImageException, 15 "Cannot add Title in Footer", 9 mPDF "HTML code size is larger than pcre.backtrack_limit" (PHP's default limit; mPDF's docs suggest raising it, which at most adds those 9), 4 invalid colour, 2 unimplemented OMML math, 4 other. Those count 0.
- **shiva 1.4.9** (CLI built from `cli/` at the 1.4.9 commit 2ef25a52; not published to crates.io): the README's
  `shiva <in> <out>`, no options, run from its install folder because its Typst writer reads `./fonts` (and downloads
  them from GitHub when missing; the pinned commit's fonts are copied there). Its DOCX parser keeps only paragraphs
  styled Heading1/Heading2/Normal/BodyText and lists with numId 2 or 3, drops tables and unstyled paragraphs, and
  panics on Typst compile errors ("number must be positive", "unclosed delimiter"), so it scores low by design.
  Result: 475 of 1000 fail inside shiva (exit 101, a Rust panic on `unwrap()` of Typst diagnostics): shiva writes Typst markup its own pinned Typst rejects, 407 with "number must be positive", the rest "unclosed delimiter/label" or unknown variables. Its build and Typst are as its lockfile pins them; those count 0.
- **EdenText 0.16.0** (AGPL-3.0): two lanes. `edentext-0.16.0` runs the README's embed API (npm `@edentext/app` +
  `@edentext/embed`, site copied with `edentext-copy`) in headless Chromium on localhost: `new EdenTextFrame(el,
  {ai:false})`, `load(bytes, name)`, `export('pdf')`, after pagination settles (`edentext_one.mjs`). That is the
  editor's default "Raster PDF" (JPEG pages near 192 dpi plus an invisible jsPDF text layer whose standard font garbles
  Cyrillic/CJK text), the embed API's only PDF. `edentext-0.16.0-vector` drives the desktop release (sha256-checked dmg)
  with Playwright `_electron`: the document is opened as from the file manager and File > "Vector PDF (beta)" (Chromium
  printToPDF of its print HTML; the app labels it beta, "problems with tables") is taken at its test seam
  `__edentextPdfSink`, fresh profile per document, hidden window, network off (`edentext_vector_one.mjs`). Ranked by its
  better lane.
  Raster result: 453 of 1000 fail, 452 with html2canvas' "Attempting to parse an unsupported color function 'color'": every one a document with tracked changes or comments (334 of 436 tracking, 95 of 96 comments+tracking, 23 of 26 comments). EdenText draws revision and comment marks with CSS `color-mix(in srgb, var(--rev-color) 14%, ...)`, which Chromium computes to a `color()` value html2canvas cannot parse; its export CSS already neutralizes this for the selection highlight (its own comment says so) but not for revision marks. Reproduced alone (2.6 s, same error), so it is the shipped behaviour in Chromium, not the harness. The vector lane prints with Chromium, not html2canvas.
  Vector lane: the first pass lost 46 documents, 38 of them to the harness: those documents open the app's first-use "Your name" dialog (author for comments and recorded changes), which blocks the menu bar, and the wrapper did not answer it. The wrapper now presses Cancel there (name unset, document unchanged), as a user would, and the failed documents were converted again (cli_lanes keeps the PDFs already written); the first pass's score is kept in `work/convert/edentext-0.16.0-vector/score_before_name_dialog_fix.json`. Result after the fix: 999 of 1000, mean 41.55, median 40.07 (first pass 40.21 / 39.95 with 46 failures). The one left is EdenText's own refusal, "Not a Word document (no w:body)" (`with_comments_tracking__ab85c77154_file_115`), counted 0.
- **VibeOffice Quire v2026.11.22-6657e9** (Apache-2.0, tag source): no CLI, package or API, and its Tauri desktop app runs
  on WKWebView, so the lane runs the web app as its README and docs/testing.md describe: `public/` served on localhost in
  headless Chromium, File > Open, File > "Export to PDF..." (`vibeoffice_one.mjs`), defaults, service worker blocked. Its
  only PDF is page pictures (300 dpi JPEG) with an invisible text layer, links and outline (docs/quire.md).
- **AbiWord 3.0.8** (GitHub mirror 181 stars; upstream GNOME GitLab): Alpine edge's package (+ openxml plugin) in Docker
  (`docker/abiword`), `abiword --to=pdf --to-name=<out> <in>`, no other options (`abiword_one.sh`, one long-lived
  `--network none` container). Cairo PDF writer; fonts Liberation, Carlito, Caladea, DejaVu, Noto CJK. Alpine edge drops old
  versions, so a rebuild may need the pins updated.
  Result: 27 of 1000 fail inside AbiWord: 18 abort (exit 134) after GLib "g_object_unref: assertion G_IS_OBJECT failed", 9 exit 255 (8 the same assertion, 1 libgsf "gsf_open_pkg_rel_get_target: rel != NULL"). Those count 0.
- **Calligra 26.08.3** (210 stars): Alpine edge's package in Docker (`docker/calligra`), `calligraconverter --batch
  --mimetype application/pdf <in> <out>`, `QT_QPA_PLATFORM=offscreen`, no `--print-*` options so each document keeps its
  page layout (`calligra_one.sh`, `--network none`). DOCX import is the msooxml docx2odt filter. Qt does not apply
  fontconfig's metric aliases, so Arial/Times/Calibri come out in DejaVu Sans. Exits 2 "The conversion failed!" when a
  document will not open (e.g. media parts outside `word/`).
  Result: 24 of 1000 fail inside Calligra. 12 are docx2odt "The conversion failed!" and 9 crash in
  `TextTool::shapeAddedToCanvas`. One each is a layout hang in `KoTextDocumentLayout` and a docx2odt XML stream error,
  and the last is a hang while waiting for a shape to be ready. Those count 0: mean 43.7 (42.6), median 41.4 (41.2).
- **Stirling-PDF 3.5.0** (98k stars; `stirlingtools/stirling-pdf:3.5.0-fat`, sha256 a1e32cc6): `POST /api/v1/convert/file/pdf`
  with only `fileInput` (`stirling_one.sh`, curl inside the `--network none` container), two at a time. Since 3.5.0 this
  route runs Stirling's own in-process Java engine, Stirling Office Convert 0.5.0, not the image's LibreOffice 26.2.6.3
  (release notes, PR #8939); the DOCX passes its OfficeDocumentSanitizer and the PDF is re-saved by PDFBox. Login (on by
  default since 3.5) is off, no account; the office timeout is set to 5 min by a Spring env override.
- **ConvertX 0.20.0** (19.8k stars; `c4illin/convertx:v0.20.0`, sha256 6259e0c1, LibreOffice 26.8.1.1): the upload,
  convert (`convert_to=pdf,libreoffice`), progress and download requests its own page sends (`convertx_one.sh`), one
  document at a time, anonymous session (`ALLOW_UNAUTHENTICATED`). The image ships no CJK fonts, so CJK text prints blank:
  the product as shipped. Result: 1000 of 1000, no failures.
- **Carbone 5.18.0 Community Edition** (2.1k stars; `carbone/carbone-ee:full-5.18.0-L26.2-O9.0-C156`, sha256 664dbbad,
  free, no licence; the README's recommended edition, npm carbone 3.9.2 being a major behind): `POST
  /render/template?download=true`, DOCX as base64 template, `data: {}`, `convertTo: "pdf"` (`carbone_one.sh`), three lanes,
  one per documented `converter`: L (its LibreOffice 26.2.7.1 build, the default), I (Carbone ICE, its own closed-source
  engine, lang `closed` so it stays out of the language awards) and O (OnlyOffice 9.0.4). MS core fonts are bundled.
  Generation time limit 60 s -> 300 s. Being a template engine, `{d.…}` tags in a document render empty. The server sits
  on an internal-only network; a node:24.14.0 container on it runs curl.
  Results: L (LibreOffice) 1000 of 1000, no failures. I (ICE) 993 of 1000: the 7 others are ICE's own refusal (HTTP 500,
  code `w101`, "The generated DOCX document is invalid and cannot be converted to PDF format"; one is the corpus's
  `nested_table_rowspan`), counted 0. O (OnlyOffice 9.0.4) 1000 of 1000, no failures: mean 65.85, median 67.58,
  Carbone's best lane (L 61.84 / 59.04, I 56.56 (56.17) / 50.78 (50.68)).
- **jodconverter 5.1.1** (1.6k stars; release `jodconverter-cli-5.1.1.zip`, sha256 9def3e0b): the README's
  `jodconverter-cli document.docx document.pdf` (`jodconverter_one.sh`) with `-t 300` instead of its 120 s default, one at
  a time. No current official image exists, so `docker/jodconverter` builds one: Debian trixie LibreOffice 26.8.3.1 and
  OpenJDK 21, the unoserver lane's fonts plus Noto CJK (as gotenberg ships).
  Result: 880 of 1000, mean 62.12 (54.67), median 61.56 (55.87), scored (ITT). The 120 without a PDF are every
  document with comments in the set (96 with comments and tracking, 24 with comments only): 96 fail in jodconverter's
  default `RefreshFilter` ("Could not apply filter org.jodconverter.local.filter.RefreshFilter"), which it runs before
  every export, and 24 lose the LibreOffice connection during it (`JobQueue.removeJob ... InterruptedException`, `EOF
  reached`). The same documents convert with LibreOffice's own `soffice --convert-to pdf` (lane soffice-26.8.3, same
  release), so it is jodconverter's default filter chain, not LibreOffice. Because they come last in the queue they
  looked like a crash cascade; the 120 were converted again in a fresh container and failed again, identically (first
  pass kept in `work/convert/jodconverter-5.1.1/generate_failures_first_pass.json`), so they are counted 0.
- Not benched: **kkFileView** 5.0.3 (14.9k stars) has no runnable image (Docker Hub stops at 4.1.0 amd64; its 5.0 base image
  needs a login; no release assets), is a previewer, and converts through jodconverter, benched above. **transmute** 2.2.0
  (1.5k stars) refuses guest use until an admin account exists (the bench creates no accounts); its DOCX path is Pandoc +
  WeasyPrint. **FlyingMouse Format** 0.8.3 (7.4k stars) ships only a 1.6 GB Windows x64 installer; its source omits the
  engines.
- **Discovery round 3 (2026-12-03), document servers.** Three self-hosted office servers convert DOCX to PDF without
  an account or licence key, so they are benched through their documented conversion APIs with no options, each in
  `--network none`, two documents at a time, 330 s per document:
  - **ONLYOFFICE Docs Community 10.0.0.1** (ONLYOFFICE/DocumentServer, 7.2k stars; `onlyoffice/documentserver:10.0.0.1`,
    sha256 ca17889f; the PDF producer reads `onlyoffice/10.0.0.169`): Conversion API `POST /converter` with
    `{"async": false, "filetype": "docx", "outputtype": "pdf", "key", "title", "url"}` (`onlyoffice_one.sh`). The API
    takes a URL, not an upload, so the document is served by a loopback `python3 -m http.server` inside the container;
    JWT is off and `ALLOW_PRIVATE_IP_ADDRESS=true` lets the converter fetch from loopback. Community Edition carries no
    watermark (checked). Its engine is ONLYOFFICE's own x2t (the Carbone `O` lane runs an older 9.0.4 build of it).
    First pass: 973 of 1000; the 27 others were all nginx's own error page (the server's front end) on 27 consecutive
    documents, i.e. the server was briefly unavailable, not 27 bad documents (list kept in
    `work/convert/onlyoffice-docs-10.0.0.1/generate_failures_first_pass.json`). Converted again in the same image, the 27 all
    succeeded. Result: 1000 of 1000, mean 66.01, median 67.94, the best non-Jubarte server lane.
  - **Euro-Office DocumentServer 9.3.8** (Euro-Office/DocumentServer, 1.9k stars; an ONLYOFFICE fork;
    `ghcr.io/euro-office/documentserver`, arm64 sha256 0f19cb67, package `euro-office-documentserver 9.3.8-0`, producer
    `euro-office/2.5.565.0`): the same Conversion API and wrapper, engine recorded as `onlyoffice`.
    Result: 1000 of 1000, no failures, mean 62.96, median 62.33 (ONLYOFFICE Docs 10.0.0.1, which it forks, 66.01 / 67.94).
  - **Collabora Online CODE 26.04.6.2** (CollaboraOnline/online, 3.4k stars; `collabora/code`, sha256 a2f5d4e8, coolwsd
    and Collabora Office 26.04.6.2): `POST /cool/convert-to/pdf` with the file in form field `data` (`code_one.sh`),
    TLS off on loopback. Collabora Office is a separately maintained LibreOffice fork, engine recorded as `libreoffice`.
    The image has no shell or curl, so a sidecar (`docker/curl`, alpine + curl) shares the server's network namespace
    and has none of its own. Result: 1000 of 1000, no failures, mean 59.91, median 56.50.
  Not benched in round 3, with reasons: **unioffice** (4.9k stars) needs a licence key from a cloud account;
  **OfficeCLI** (33.8k stars) has PDF only through an exporter plugin of which none is published, native Word rendering
  only on Windows, and no compare; **Open-XML-PowerTools WmlComparer** (642 stars) is NuGet 4.5.3.2, net45-only from
  2017, and its engine is already benched (lane `python-redlines-3.0.0-ooxmlpowertools`, and Docxodus is its maintained
  fork); LibreOffice wrappers (gotenberg-php, libreconv, doxswap, Office-Word-MCP-Server and others) add nothing over the
  LibreOffice lanes; dangerzone rasterizes pages by design; commercial SDKs (Xceed, Univer's paid export, Syncfusion,
  GemBox, Spire) need licences; reamkit, Oxi and docx-to-pdf-wasm are under 100 stars; @silurus/ooxml, vue-office and
  file-viewer are viewers with no PDF or compare output. `@docx-editor.dev/docx-to-pdf` changed its licence to
  `LicenseRef-EigenPal-Pro-Evaluation-1.0`; that lane stays as measured, noted for the owner.
- **ONLYOFFICE DocumentBuilder 10.0.0** (macOS arm64 release, sha256 a54f6672…; PDF and redline through its
  documented `Api.CompareDocuments`): not benched. Without a licence it prints "license is invalid!" and stamps an
  "Unregistered Version" watermark diagonally across every PDF page and into the compare result's header
  (`word/header1.xml`), which would score the watermark, not the engine. Waits on the owner's licence decision,
  as Apryse and MROffice do. (ranuts/document, benched above, uses OnlyOffice's x2t engine for PDF.)
- **docxodus README API** (`DocxCompare.Compare(new WmlDocument(a), new WmlDocument(b)).SaveAs(out)`, NuGet
  Docxodus 17.1.0): checked against lane `docxodus-csharp-17.1.0` (the bench's in-process C# worker) on all 1000
  pairs: 975 canonically identical DOCX (XML parts equal once rsid, id, date, author, paraId, textId and durableId
  attributes are set aside; the authors are in fact equal too, "Docxodus"), 25 differ (document.xml or styles.xml
  details). Scored as lane `docxodus-csharp-17.1.0-readme-api`: the 25 are the README call's own output; the 975
  are the C# lane's bytes, so Word's PDF of each is reused and only the 25 go to Word. Timings are the README run's
  own (all 1000).
- **docx-preview 0.4.1** (2.2k stars; browser, JS): in the editors harness (`editors/README.md`), its documented
  markup switches `renderChanges`/`renderComments` on and `ignoreLastRenderedPageBreak: false` (its README's advice
  when page breaks matter; it does no layout-time pagination).
- **gotenberg 9.11.1** (13.7k stars; Docker `gotenberg/gotenberg:9.11.1`, sha256 a27a92b9…, LibreOffice 26.8.3.1
  on Linux with the image's fonts): `POST /forms/libreoffice/convert`, no form options (`gotenberg_one.sh`), one
  request at a time; the server's `--api-timeout` raised from its 30 s default to the bench's 300 s budget.
- **docx4j 17.3.7** (2.4k stars; Java, `docx4j-JAXB-ReferenceImpl` + `docx4j-export-fo`, Apache FOP 2.12 as docx4j repackages it (`docx4j-fo-renderer 2.12-docx4j.2`), OpenJDK
  27 from Homebrew, native so it sees the same system fonts as the other native lanes): `WordprocessingMLPackage.load`
  then `Docx4J.toPDF` (`docx4j-17.3.7/src/main/java/Lane.java`). Its default font mapper has no mapping for fonts
  missing on the machine (e.g. MS Mincho), so CJK text prints FOP's `#` missing glyph; that is the default as
  shipped. Redline not applicable: open-source docx4j has no document compare (it is in the commercial Docx4j
  Enterprise).
- **GenOffice 0.14.96** (genspark-ai/genoffice, 13.3k stars; macOS arm64 release dmg, sha256 055bfd89…, Electron):
  its bundled `genoffice` CLI, headless, defaults. PDF: `genoffice convert <in> --to pdf --out <out> --force`.
  Redline: `genoffice docs compare <original> <revised> --out <out.docx>` (author "GenOffice", word granularity).
- **doc-ops-mcp 0.3.8** (Tele-AI, 140 stars; npm MCP server): its `convert_docx_to_pdf` writes styled HTML and
  hands the PDF to playwright-mcp (`browser_navigate`, `browser_wait_for` 3 s, `browser_pdf_save`) and then to its
  own `process_pdf_post_conversion` (no watermark unless asked); `doc_ops_mcp_pdf.py` runs those steps, with
  Chromium's `page.pdf()` and no options for `browser_pdf_save`.
- **Not benched, with reasons:** AlJohri/docx2pdf (600 stars) drives Microsoft Word itself, i.e. the oracle;
  allotropia/zetajs (232) is LibreOffice compiled to WebAssembly, the same family as the lane below.
- **bentopdf 2.8.12** (16.6k stars; browser PDF toolkit): its Word to PDF runs `@matbee/libreoffice-converter`
  (LibreOffice compiled to WebAssembly; bentopdf depends on `^2.5.0`, which resolves to 2.7.2, and passes no fonts
  or filter options). Benched as lane `libreoffice-wasm-2.7.2` through that package's Node worker
  (`createWorkerConverter`, `convert(buf, {outputFormat: 'pdf', inputFormat: 'docx'})`, `lo_wasm_pdf.mjs`): the
  same WASM engine and data file as bentopdf's browser path, without driving bentopdf's upload page.
- **unoserver 3.7 redline result**: 823 of 1000 written, 177 failed (128 `illegal object given`, 25 + 23 LibreOffice
  bridge deaths, 1 timeout). The failures are scattered through both shards, not bunched after a crash. Three of them,
  rerun one per fresh server (`unoserver` + `unocompare`, same image), failed again in the same way, so they are the
  engine's result rather than the harness's.
- **XDocReport 2.2.0** (opensagres/xdocreport, 1.3k stars; Java, Maven Central `fr.opensagres.poi.xwpf.converter.pdf`
  2.2.0 with the Apache POI 5.2.0 and iText 2.1.7 its pom pins, OpenJDK 27, native): `new XWPFDocument(in)` then
  `PdfConverter.getInstance().convert(doc, out, PdfOptions.create())`, the project's documented example, defaults
  (`xdocreport-2.2.0/src/main/java/Lane.java`). With those defaults iText's font encoding is Latin-only, so non-Latin
  text (e.g. Cyrillic) is dropped from the PDF; the project offers `PdfOptions.fontEncoding(...)` as an opt-in. As
  with docx4j's font mapper, the bench keeps the default and notes it here for the maintainers to review. No redline:
  XDocReport is a templating and conversion library with no compare.
- **docx4j version note**: the lane was first built on 11.5.3, which search.maven.org reported as latest; Maven
  Central's `maven-metadata.xml` lists 17.3.7 (2026-11-28) as the release, so the lane was rebuilt on 17.3.7 before it ran.

## Awards, stars and the maintainers' drafts (2026-12-03)

- **Metric**: the ITT mean over the whole set (a failure or a missing output counts 0); a tool is ranked by its best
  lane. `lanes_meta.py` records each lane's tool, repository, runtime, language, engine and whether the engine is
  WASM; `awards.py` writes `awards.json`.
- **Awards** never go to jubarte or jubarte-js (ours) or a calibration lane: 01 best DOCX→PDF; 02 best redline in
  JS/TS without a WASM engine; 03 best in-browser conversion, JS/TS, no WASM; 04 best in-browser redline; 05 best
  Python and 06 best Rust (not WASM), one holder per track; 07 best WASM conversion; 08 best Node conversion, JS/TS,
  no WASM; 09 best Node redline, JS/TS, no WASM; 10 best WASM redline. "No WASM" means the engine: a WASM helper
  (folio's text shaper, docx-editor's harfbuzz, SuperDoc's openjpeg) does not count, and folio's compare and export
  import only `@stll/docx-core`'s TypeScript model, never its WASM projection kernel.
- **Stars**, per track, jubarte included: the top 3 tools get 3 stars; of the rest the upper half (rounded up) gets 2,
  the lower half 1; a tie on the rounded score shares the better count. A tool that produced nothing (doxx has no PDF
  export) gets none.
- **Badges**: `docs/badges/v2/make_badges.py` (stdlib); `issue_drafts.py` renders each winner's award into
  `docs/badges/v2/winners/` (05 and 06 name the track: "Best Python PDF", "Best Rust redline").
- **Maintainers**: `issue_drafts.py` writes one draft per repository into `issues/` (index: `issues/INDEX.md`):
  earned badges first, the lanes and their configuration, the one-command reproduction
  (`scripts/reproduce/reproduce.py --lane X`, which fetches the scored fixtures and the maintainer's own from the
  Hugging Face dataset and verifies their sha256), an invitation to report mistakes, the BENCHED! badge and an offer
  of a README PR. Nothing is posted without the owner's go-ahead.

## Word driver exited 0 when Word never answered (2026-12-04)

At 03:29Z jubarte-js-0.2.0-mcp's batch and retry both logged "Word did not become responsive" after the 90 s warm-up,
exported nothing, and `scripts/word_pdf.py` still exited 0, so the queue appended the lane to `word_done.txt` and the
score queue would have counted every redline as a failure. The lane was taken off the list at 03:40:17Z and re-exported
04:03-05:29Z (985 PDFs). `word_queue.sh` now refuses to mark a lane done when both its batch and retry logs carry that
line (it waits 10 minutes and tries again); the running loop kept its parsed copy, so a watcher took any such lane off
`word_done.txt` until the queue's next start. Lanes that logged the same line once (jubarte-0.21.0-cli, wasm-node,
wasm-browser) had recovered within the pass and hold 991-994 PDFs. Fast batches since are checked by counting
`pdf_by_word/*.pdf` and grepping "did not answer".

## folio-0.89.0-emit: reuse arithmetic (2026-12-04)

899 redlines written, 866 Word PDFs: 440 are folio-0.89.0's own PDFs, reused because the redline's sha256 is
byte-identical (`reused.jsonl`), the rest exported by Word for this lane. The two lanes differ only where `--emit`
changes the package.

## SuperDoc: no PDF export in its packages (2026-12-04)

Checked again: `superdoc` 2.37.0 types `ExportType = 'docx'` and `SuperDoc.export()` refuses any other type; the CLI
0.57.0 exposes `export.toDocx` only; the pdf.js adapter in the package is a viewer for PDF input. Its conversion lanes
(superdoc-editor-2.37.0 and -default, 48.95 and 48.87) are the editor printed to PDF by Chromium, as for the other
browser editors (see Notes). Its redline lanes are the SDKs' `diff.apply` (Node, Python, Rust; one runtime).

## jubarte-js conversion and fonts (2026-12-04)

`docxToPdf(input, options)` takes `options.fonts` (regular, bold, italic, bold italic faces replacing the bundled
Carlito body set). Under Node it also reads the installed Word faces by itself (`useInstalledWordFaces`, from
`/Applications/Microsoft Word.app/Contents/Resources/DFonts` and `/System/Library/Fonts/Supplemental`: Calibri, Times
New Roman, Arial, Cambria, Aptos and others), and those files are present, so the Node lanes draw the documents' own
fonts with no option. In the browser that lookup returns nothing and the lane draws Carlito: 53.30 against 54.32 for
Node. jubarte-js is ranked by its best lane (Node), so no font-supplied browser lane was added. jubarte-wasm 0.21.0
(the Rust engine) has no font input at all (see above).

## Calibration lanes (2026-12-04)

null-baseline returns each pair's original document unchanged; word-identity is Word's own compare re-exported. Both go
through the same Word export and scorer as the tools. null-baseline: 1000/1000, 38.30 (38.30) mean, 38.45 median, 743
documents under 50. word-identity: 977/1000 (23 that Word would not export in two passes), 87.06 (85.06) mean, 84.99
median, 32 under 50. A tool near 38 does about what an untouched document does; about 87 is the scorer's practical
ceiling. Neither lane is ranked or awarded.

## Word paused at the owner's request (2026-12-04 17:53Z)

`word_queue.stop` after the word-identity reject track; scoring of the remaining lanes resumes with `--jobs 6`
(`score_queue.sh`). Left for Word: the accept/reject tracks of python-redlines (both backends), superdoc-rust and
docx-editor, and the adeu-4.2.1, unoserver-3.7, genoffice-0.14.96 and docxodus-csharp-17.1.0-readme-api lanes with
their tracks. Restart from the repository root: `rm results/edition_2612/word_queue.stop; screen -dmS ndb-word zsh -c
'results/edition_2612/word_queue.sh >> results/edition_2612/logs/word_queue.log 2>&1'` (and the watcher above).

## Gotenberg hid tracked changes by default (2026-12-04)

gotenberg-9.11.1 scored 52.53 against soffice-26.8.3's 58.80 although both run LibreOffice 26.8.3.1 with the
same Carlito/Liberation faces. Paired per document the gap is all in tracked-changes fixtures:
tracking_without_comments -13.59 (n=436), with_comments_tracking -8.96 (n=96), with_comments_clean -3.11,
clean +1.25. The worst fixture (file_22 vs file_23 redline) is 20 pages from Gotenberg, 116 from soffice and
116 in Word's oracle: /forms/libreoffice/convert defaults to showTrackedChanges=false, which converts "as if
every change were accepted" (gotenberg.dev/docs/libreoffice/convert). Under the bench's rule (a tool gets its
documented markup option, as Docxodus --markup-mode inline and wordcraft --markup) a second lane,
gotenberg-9.11.1-markup, sends showTrackedChanges=true (smoke test: 113 pages). The default lane stays
published; tools rank by their best lane. gotenberg_one.sh now takes extra documented form fields, sent with
--form-string. convert.sh scores with 6 jobs (owner's setting while the computer is in use).

A sweep of every conversion lane (tracking_without_comments mean minus clean mean; typical gap -3 to -5)
flagged the other lanes below -10 for the same check: edentext, docx-editor default (best-effort lane exists),
stirling-pdf, genoffice, docxide-pdf, carbone ice, office2pdf, dxpdf, minipdf, rdocx, docxodus-viewer default
(markup lane exists), docxodus-style. Each gets a markup lane only where its own docs name an option.

Option check (read from each project's docs/source): documented markup switches exist for rdocx-cli
(`--revision-view tracked`, default accepted) and docxide-pdf (`--markup`, default final text), so
rdocx-0.17.0-markup and docxide-pdf-0.23.0-markup were added (worst fixture: 119 and 113 pages vs Word's 116).
Already showing markup by default: docx-editor (displayMode 'all-markup' since 2.34.0), genoffice (GUI 'all'),
edentext (display 'all', print markup on; no documented switch). No option: Stirling-PDF 3.5.0 (Stirling Office
Convert, defaults only), Carbone ICE (docs: tracked changes rendered accepted), office2pdf (flattens),
dxpdf (README: tracked changes unsupported), MiniPdf. docxodus-17.1.0-docxodus-style is docxodus's own
presentation by design; the docxodus-17.1.0 lane already uses --markup-presentation word --markup-mode inline.
Their tracked-fixture gaps stand as measured.

Incident (18:33Z): the first docxide-pdf-0.23.0-markup run passed `{out}` right before a `>>` redirect, which
zsh drops (cli_lanes.py's own note: use @OUT@), so docxide wrote its default <input>.pdf beside each source
into corpus/word/*/docx/ (git-ignored). The 1000 strays matched generate_failures.json's inputs one for one and
were moved out of the corpus (session scratchpad); the lane's work folder was removed and the lane rerun with
@OUT@. Both markup lanes also needed bench.registry.yaml entries (score-only labels), added with
gotenberg-9.11.1-markup.

Markup lanes, scored (ITT), default -> markup: gotenberg 52.53 (52.48) -> 59.18 (59.18); docxide-pdf
52.33 -> 62.21; rdocx 48.75 (48.21) -> 55.08 (54.48), same 11 failures. Each tool ranks by its better lane.

partials.py fix: built-in lanes (`bench docx-to-pdf --tool <name>`: jubarte-0.21.0, docxodus-17.1.0,
docxide-pdf-0.23.0, rdocx-0.17.0, dxpdf, doxx, office2pdf, libreoffice_convert_rust, pdfitdown, pymupdf-pro)
store their report under the tool's short name, so PARTIALS.md had silently left those 10 lanes out (55 shown
of 65). It now falls back to a file's only tool. report.py/REPORT.md always read them.

## Revision colour is a lottery in redline scores (2026-12-04, disclosed, scores unchanged)

word-identity (Word's own compare DOCX re-exported through the same Word export) has median 84.99 where an identity
should be near 100. Codex's read-only investigation (investigations/word_identity_low/FINDINGS.md) and a page-1 sample
agree on the cause: Word colours revisions by author per session, so the same DOCX exported in July and in December comes
out blue then purple, green then purple, brown then red. 861 of 977 identity exports have identical text, font and origin
with a different PDF text colour. The scorer gives colour similarity 15% (zero at mean ΔE 20). Page-1 sample (72 dpi,
40 documents a lane), mean colour_sim and the score with the colour term removed and the rest re-weighted:

| lane | page 1 | colour term removed | mean colour_sim |
|---|---:|---:|---:|
| word-identity | 84.60 | 98.54 | 0.06 |
| jubarte-0.21.0-cli | 78.21 | 88.63 | 0.19 |
| docx-redline-js-0.11.3 | 44.84 | 52.26 | 0.03 |
| null-baseline | 43.26 | 50.78 | 0.01 |

About 95% of redline pages score near 0 on colour in every lane, so the term mostly lowers everyone by a similar
amount; where a tool's fixed revision colour happens to match the oracle's (Jubarte's red, sometimes), it earns a few
points of luck (about 2-3 for jubarte-0.21.0-cli on this sample). The owner's decision: keep the scores as they are
(redlines, tracks and conversion) and disclose this. Read redline and track scores with that in mind: about 85, not
100, is Word-vs-Word agreement under this scorer.

Other findings from the same investigation: of the 32 identity documents under 50 (ITT), 23 are Word export failures
(crash, then error -609 "Connection is invalid" on the retry) and 9 scored low; 7 of those 9 use a "fresh" oracle (a
separate Word compare that differs in content or pages from the archived one). 122 identity pairs copy the pair's first
archived compare rather than the selected one (2 across comparison states), so word-identity is not a strict identity
there. Calibration only; neither lane is ranked.

## genoffice-0.14.96 writes malformed document.xml (2026-12-05)

Word asks for its Text Recovery converter on most genoffice redlines (493 times in the first 90 minutes of the batch).
The zips are intact; `word/document.xml` is not well-formed in 138 of the first 200 (sorted) outputs: the compare closes
a paragraph and then writes that paragraph's properties after it (`...</w:del></w:p><w:pPr>...`, "mismatched tag").
The lane runs through Word like every other: a document Word does not open counts 0 under ITT. No pre-filtering, so
the batch is slow (about 274 documents in 90 minutes).

### genoffice-0.14.96: second Word pass stopped at the user's request (2026-12-05)

The first `word_pdf.py` pass (01:22–05:13Z) exported 291 of 997 staged redlines (3 more reused from
identical docx). The second pass (`--no-one-osascript`) reached 199/997 by 06:17Z with nearly every
document failing the same way: Word opens no document from genoffice's malformed `document.xml`
(see the entry above). At the user's request it was stopped with SIGINT at 06:17Z; the queue went on
as normal (prep_word, mark done). The documents without a PDF are scored 0, which is what the
remaining hours of the pass would have produced. Same driver, same flags; no document was skipped
before Word had a try at it in the first pass.

### f-office (added 2026-12-06)

Four conversion lanes, one engine (osolmaz/f-office 0.4.2, MIT, Rust): `f-office-0.4.2` (the `foffice` CLI,
`convert --to pdf`, defaults; it uses installed system fonts and falls back to its bundled Compatifont fonts),
`f-office-0.4.2-mcp` (the same binary's MCP server, tool `convert`), `f-office-core-0.4.2-node` and
`f-office-core-0.4.2-browser` (npm `@f-office/core`, WebAssembly, with the README's font source: `@compatifont/fonts`
`fontFetcher` over a local `sync` of every family, so no document downloads anything). Default target `word-win`
(its only target); the oracle is Word for Mac's PDF, as for every lane. No redline lane: f-office has no
compare-to-tracked-changes output (`foffice diff` draws changed page regions as images; `edit` applies edit lists).
The bombs run all four lanes on every case after the main chain.
`foffice diff` was checked again on request: it accepts no `--to`/`--out` ("unexpected argument '--to'"); its outputs
are a list of changed pages and PNG region images. `foffice edit` writes no tracked changes ("A file with tracked
changes takes no range of text"). So f-office stays convert-only.

### weavon (added 2026-12-06)

weavon/weavon 0.2.0 (MIT OR Apache-2.0, Rust; a reimplementation of Pandoc, "compatible with Pandoc 3.13"), the
GitHub release binary for macOS arm64. Three lanes:

- `weavon-0.2.0` convert: `weavon <in.docx> -o <out.pdf> --pdf-engine=embedded`, its built-in PDF writer. The default
  engine is pdflatex, which this machine does not have; the pandoc lane uses typst for the same reason.
- `weavon-0.2.0-mcp` convert: `weavon mcp --root <bench> --timeout 300`, tools/call `convert {path, to: "pdf"}`. The
  tool returns the PDF as an embedded resource blob rather than writing a file; `mcp_client.py --save-blob` saves that
  blob as the output (an opt-in flag used only by this lane). `--timeout 300` matches the bench's 300 s per-document
  budget; weavon's default is 30 s. The server refused 4 of 1000 documents with its own default safety limit ("DOCX
  XML DOM allocation exceeded limit"); the CLI converted the same 4. They are failures scored 0, as for any lane
  (mean 37.64 ITT vs the CLI's 37.76; median 37.88 for both).
- `weavon-0.2.0` redline: `weavon diff <base> <next> -o <out.docx>`, defaults (word-level, block by block). Like any
  Pandoc writer, it writes a new document from the parsed model. Media is not carried over, and `diff` warns "Could
  not fetch resource media/…". Word for Mac exports the redline to PDF through the edition's one Word queue, as for
  every redline lane.

The MCP `diff` tool takes the two documents as inline strings (`{old, new, from, to}`), so it compares text, not DOCX
files; it has no lane. The npm WebAssembly build has no DOCX reader, so it has no Node or browser lane. The bombs
run both convert lanes and the redline lane after f-office's.
