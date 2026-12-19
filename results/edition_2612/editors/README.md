# Browser-editor DOCX→PDF lanes (edition 2026-12)

Three editors, five lanes, render every DOCX of `results/sets/convert_1000.csv` (1000 rows) inside a web
editor/viewer running in Playwright's Chromium and print the laid-out pages with `page.pdf()`.
Outputs, per lane, in `results/edition_2612/work/convert/<lane>/`:

* `pdf/<stem>.pdf` — one PDF per document that rendered;
* `generate_failures.json` — `[{doc: <stem>, stage: "generate", error}]`;
* `generate_timings.json` — `{<stem>: seconds}` (open page → upload → ready → `page.pdf`, per document);
* `generate_retries.json` — both attempts of each timed-out document retried at the end of the lane;
* `src/<stem>.docx` — symlinks to the corpus DOCX, so the PDFs carry the `<stem>` names.

## Lanes

Word's oracle is Save as PDF with **All Markup**, and the bench asks every other converter for the
same (jubarte `--revisions word`, `@docxodus/export --review-profile markup --comments margin`).
So the lanes under the plain names show tracked changes and comments as markup with each editor's
own documented options; the `-default` lanes keep the editor's own viewing defaults (first run,
kept for the record; docxodus's hides markup, superdoc's turned out to show it, see Results).

| lane (`work/convert/<lane>`) | harness folder | harness URL | markup options |
|---|---|---|---|
| `superdoc-editor-2.37.0` | `superdoc-editor-2.37.0/` | `index.html?variant=markup` | `viewing: { trackedChanges: "markup", comments: true }` |
| `superdoc-editor-2.37.0-default` | `superdoc-editor-2.37.0/` | `index.html` | none (viewing defaults; typed as `trackedChanges: "original"`, `comments: false`, but markup is drawn anyway — see Results) |
| `folio-react-0.42.8` | `folio-react-0.42.8/` | `index.html` | none needed: read-only default `reviewDisplayMode: "all-markup"` |
| `docxodus-viewer-0.8.0` | `docxodus-viewer-0.8.0/` | `index.html?variant=markup` | `defaultSettings: { renderTrackedChanges: true, commentMode: "margin" }` |
| `docxodus-viewer-0.8.0-default` | `docxodus-viewer-0.8.0/` | `index.html` | none (`DEFAULT_SETTINGS`: `renderTrackedChanges: false`, `commentMode: "disabled"`) |

Comments, as each editor draws them in its view:

* superdoc: `viewing.comments: true` is the documented switch for viewing mode. It draws the
  comment anchors (highlighted ranges) inside the page; the threads go in SuperDoc's comments
  sidebar beside the pages, which is not part of a page box, so the PDF has the highlights but not
  the thread text. SuperDoc documents no option that lays comments out in the page margin.
* docxodus: `commentMode` is one of `disabled | endnote | inline | margin`; `margin` (comment
  balloons in a column at the page's right edge, inside the page box) is Word's layout and
  matches the bench's `@docxodus/export --comments margin`. `showDeletedContent` (default true)
  keeps deletions visible as struck text.
* folio: the default all-markup view shows its comment highlights (`showCommentHighlights`
  default true); its comments sidebar is outside the page boxes, as with superdoc.

The variant is chosen by the query string in the harness (`?variant=markup`), so one build serves
both lanes of an editor; `run_editor_lane.py` maps each lane name to its folder and query.

## Versions (read from the installed `package.json` files)

| harness folder (lanes) | package(s) | also installed |
|---|---|---|
| `superdoc-editor-2.37.0` (+ `-default`) | `superdoc` 2.37.0 | `@superdoc/fonts` 0.8.0 (see Fonts), `react` 19.3.1 (auto-installed peer), `vite` 8.4.1 (build only) |
| `folio-react-0.42.8` | `@stll/folio-react` 0.42.8, `@stll/folio-core` 0.89.0 | `@stll/folio-fonts` 0.1.0 (folio-react's own dependency), `react`/`react-dom` 19.3.1, `vite` 8.4.1 |
| `docxodus-viewer-0.8.0` (+ `-default`) | `react-docxodus-viewer` 0.8.0, `docxodus` 17.1.0 | `react`/`react-dom` 19.3.1, `vite` 8.4.1 |

Each lane is its own npm project with exact pins: `<lane>/package.json`, `package-lock.json`,
`node_modules/` (npm 11.21.3, Node v26.14.0). `react-docxodus-viewer` 0.8.0 declares the peer
`docxodus: 17.0.0` (exact); the lane pins `docxodus` 17.1.0 as asked, so it was installed with
`npm install --legacy-peer-deps` (the optional `@docxodus/export` peer is only used by the
package's `/server` entry, which the harness does not import).

Browser: Chromium 156.0.8078.4, the `chromium_headless_shell-1248` build that the repo's
Playwright 1.64.1 (`node_modules`) installs. The repo venv's Python Playwright is 1.61.0, whose own
build (1228) is not installed, so the runner launches the 1.64.1 build via `executable_path`.

## Harnesses

Each lane folder holds `index.html` (an `<input type=file id=fileInput>` and the editor mount),
`src/main.js` and `vite.config.js`; `npx vite build` writes the static page to `<lane>/dist/`,
which the runner serves from a local Python HTTP server on `127.0.0.1` (random port) and stops at
the end. The shared `shared/capture.js` waits for the pages to settle and installs the print rules.

Editor options are the packages' defaults except as listed (plus the markup options above for the
plain-named superdoc and docxodus lanes):

| lane | mount | non-default options |
|---|---|---|
| superdoc | `new SuperDoc({selector, document: file, ...})`, `superdoc/style.css` | `documentMode: "viewing"`; `fonts: superdocFonts`; `telemetry: {enabled: false}`; `layoutEngineOptions.virtualization.enabled: false` |
| folio | `renderAsync(buffer, host, ...)`, `@stll/folio-react/editor.css` | `readOnly: true`, `mode: "viewing"` |
| docxodus | `<DocumentViewer file wasmBasePath .../>`, `react-docxodus-viewer/styles.css` | `defaultZoom: 1` (default 0.8) |

Why those: viewing / read-only mode is each editor's viewer mode. SuperDoc's page
virtualization (default: mount only ~5 pages near the viewport) would leave most pages out of
the DOM, so it is off; layout is unchanged. SuperDoc telemetry only posts a document-open event.
docxodus at zoom 0.8 would lay pages out at 80 % size; at 1 the page boxes are the page size.
superdoc (default 100 %) and folio (default 1.0) already lay out at 100 %.

docxodus runtime: the package's documented step (`npx rdv-copy-runtime public/docxodus`) throws
unless Docxodus is exactly 17.0.0, so `docxodus-viewer-0.8.0/copy-runtime.mjs` does the same
copy for 17.1.0 (every asset still verified against 17.1.0's own `export-assets.json`, byte
length + sha256) into `public/docxodus/`, which Vite copies into `dist/`. The conversion worker
(`useWorker`, default on) is used.

### Fonts

* superdoc: the package itself ships no document families (only a core-symbol face). Its font
  guide (docs.superdoc.dev/editor/fonts) documents installing `@superdoc/fonts` and passing
  `fonts: superdocFonts` (Carlito for Calibri, Caladea for Cambria, Liberation Serif for Times
  New Roman, …). That documented step is followed; the WOFF2 files are served locally.
* folio: `@stll/folio-react/editor.css` `@import`s `@stll/folio-fonts` (a dependency of the
  package: Carlito, Caladea, Arimo, Tinos, Cousine, Lato, Source Sans 3, Noto Sans Arabic). Nothing added.
* docxodus: the package documents no font setup; nothing added (system fonts only).

### Readiness rule per lane (`window.__editorReady === true`, error `window.__editorError`)

All three end with the same settle step (`shared/capture.js:settleAndPrepare`): the page
elements exist, their count + total text length + media count are unchanged for 1 s (polled
every 200 ms), `document.fonts.status === "loaded"`, two animation frames, and the count is
still unchanged; then the print rules go in and the flag is set.

* superdoc — starts after `onReady`; pages are `.superdoc-page`. Error: `onContentError`, or an
  `onException` before `onReady` that is a store-init (`stage`) or `PARSE_ERROR` failure (other
  exceptions — unsupported feature, toolbar, … — are logged and the document goes on).
* folio — starts right after `renderAsync()` is called (its promise resolves on the editor's
  first `onChange`, which a read-only viewer never emits for an untouched document, so it cannot
  be the ready signal); pages are `.layout-page`. Error: `renderAsync` rejects or `onError`.
* docxodus — starts at `onPaginationComplete`; pages are
  `#pagination-container > .page-box[data-page-number]` inside the viewer's open shadow root
  (the staging copy of the content also carries `data-page-number` and is excluded). Error:
  `onError`, or the viewer's own `.rdv-message--error` text (runtime init failures surface only there).

Blank check: `window.__editorHasContent` (any text, or an `img/svg/canvas/table/video`, inside the
page elements) must be true, otherwise the document fails as `blank render`.

### Printing (`shared/capture.js:installPrintRules`)

`@media print` rules only, nothing on screen changes: every page element gets `break-after:
page` and a named `@page` whose `size` is that element's own laid-out box in CSS px (margin 0),
so A4, Letter, landscape and mixed-size documents each print one PDF page per laid-out page at
its own size; the page elements' ancestors become plain unclipped blocks (no padding, gaps,
transforms, scroll boxes) and every ancestor-level sibling that contains no page (toolbars,
rulers, sidebars, overlays, the docxodus staging copy) is `display: none`.

## Runner

```bash
# from the repo root; one lane at a time; resumable (existing PDFs and recorded failures are skipped)
uv run python results/edition_2612/editors/run_editor_lane.py superdoc-editor-2.37.0
uv run python results/edition_2612/editors/run_editor_lane.py folio-react-0.42.8
uv run python results/edition_2612/editors/run_editor_lane.py docxodus-viewer-0.8.0
# the viewing-defaults variants (already run; outputs in work/convert/<lane>-default)
uv run python results/edition_2612/editors/run_editor_lane.py superdoc-editor-2.37.0-default
uv run python results/edition_2612/editors/run_editor_lane.py docxodus-viewer-0.8.0-default
# options: --limit N (smoke test on the first N rows), --jobs (default/max 2), --rebuild (vite build),
#          --no-retry (skip the end-of-lane timeout retry), --retry-failures (forget recorded failures)
```

`run_editor_lane.py` is an equivalent loop to `PlaywrightRenderer._render_one`
(`src/neurotic_docx_bench/render/playwright.py`): fresh browser context per document →
`goto` harness → `set_input_files("#fileInput", <stem>.docx)` → wait for ready **or** error →
blank-content check → `page.pdf(print_background=True)`. Differences, on purpose:

1. `page.pdf(..., prefer_css_page_size=True)` so the per-page `@page` sizes above are used (the
   renderer's default prints on Letter, which would split every A4 page; 40 % of convert_1000 is A4,
   6 % mixes page sizes).
2. One 120 s budget per document covers load, upload, readiness and printing; past it the
   document is a failure (`timeout after 120 s`). Failures are never retried with other settings.
   Because the machine was shared with Word exports (load ~75-90 on 18 cores), every document
   that **timed out** gets exactly one more attempt, same settings, at the end of the lane: both
   attempts are in `generate_retries.json` (`attempt_1`, `attempt_2`), and a document that fails
   both is in `generate_failures.json` with `attempts: [first, second]`. Other errors are final.
3. 2 worker threads (`--jobs`, capped at 2), each with its own Chromium: at most 2 pages at once.
   (The first ~190 PDFs of `superdoc-editor-2.37.0-default` were made with 4 workers before the
   cap was lowered; settings were otherwise identical.)
4. Requests to any host other than the local harness server are aborted (none were seen).
5. The PDF is written as `<stem>.part` and renamed, so an interrupted run leaves no partial PDF.

Logs of the full runs: `results/edition_2612/editors/logs/<lane>.log`.

## Results (convert_1000)

All runs finished 2026-12-02 (default lanes and folio by 17:43 EST, markup lanes by 18:43 EST). No document
timed out in any lane, so the end-of-lane retry had nothing to retry (`generate_retries.json` is
`[]` everywhere). Every PDF has ≥ 1 page and text.

| lane | PDFs written | failed | page count = Word's | per-doc seconds median / p95 / max |
|---|---|---|---|---|
| `superdoc-editor-2.37.0` (markup) | 1000 | 0 | 719 | 2.79 / 3.58 / 8.6 |
| `superdoc-editor-2.37.0-default` | 1000 | 0 | 720 | 2.72 / 3.54 / 7.9 |
| `folio-react-0.42.8` (default = all markup) | 997 | 3 | 839 | 1.95 / 2.45 / 12.6 |
| `docxodus-viewer-0.8.0` (markup) | 1000 | 0 | 739 | 2.65 / 3.88 / 43.4 |
| `docxodus-viewer-0.8.0-default` | 1000 | 0 | 641 | 2.71 / 4.00 / 28.0 |

Failure reasons:

* folio (3, all one reason): `CanonicalSessionRefusalError: Canonical editing cannot attribute a
  comment mark transition to its source.` (raised through `onError` / `renderAsync`) on
  `with_comments_clean__1672057675_485599b4e9_rejected_tracking`,
  `with_comments_tracking__66dcec3e49_file_175__vs__8f47b1dc90_file_176_redline_485599b4e9`,
  `with_comments_tracking__66dcec3e49_file_175__vs__8f47b1dc90_file_176_redline_acccebf575`.
* superdoc and docxodus, both variants: none.

### What the markup options changed

* docxodus: every tracked document differs from `-default` (40 of 40 checked by text): the
  default shows no revision markup, the markup lane shows insertions/deletions and margin comments.
* superdoc: **viewing mode in 2.37.0 already draws tracked-change markup without any option**,
  although its type docs say `viewing.trackedChanges` defaults to `original` (first-page rasters
  of the first 40 tracked documents are identical between the two lanes, and the `-default`
  PDFs visibly show struck deletions and coloured insertions). Comparing every page of all 1000
  at 30 DPI, the two superdoc lanes are identical for 937 documents and differ for 63: 50 of the
  122 documents with comments (the comment highlights from `viewing.comments: true`), 10
  `tracking_without_comments` and 3 `clean`. The `trackedChanges: "markup"` option therefore
  mostly restates the behaviour; `comments: true` is the visible change.

## docx-preview 0.4.1 (added 2026-12-03)

`docx-preview-0.4.1/` (lane `docx-preview-0.4.1`, page selector `section.docx`): npm `docx-preview` 0.4.1
(github.com/VolodymyrBaydalka/docxjs, with `jszip` 3.10.2), `renderAsync(buf, host, null, {renderChanges: true,
renderComments: true, ignoreLastRenderedPageBreak: false})`, every other option its default. The two render
switches are its documented (experimental) markup options, as for the other editors; `ignoreLastRenderedPageBreak:
false` is the README's own advice when page breaking matters: docx-preview does no layout-time pagination and
breaks only at explicit breaks, section changes and Word's saved `lastRenderedPageBreak` marks. A page whose
content overflows is laid out taller than the paper size, and printed so.
