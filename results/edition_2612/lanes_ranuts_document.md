# ranuts/document 0.0.9 (edition 2026-12)

[ranuts/document](https://github.com/ranuts/document) (AGPL-3.0) is a local-first browser editor
built on a vendored OnlyOffice build (sdkjs + web-apps, x2t compiled to WebAssembly); every
conversion happens in the browser. Runner: `results/edition_2612/lanes_ranuts_document.py`.

| task | lane | result |
|---|---|---|
| A. DOCX→PDF, `convert_1000` | `ranuts-document-0.0.9` | **1000 / 1000 PDFs, 0 failures** (897 with Word's page count; every PDF opens in PyMuPDF and has text) |
| B. redline, `set-redline_1000_pairs` | `ranuts-document-0.0.9` | **not applicable** (the build's Compare cannot convert the revised document; evidence below) |

## Version and how it was verified

* Newest release on 2026-12-02: `gh api repos/ranuts/document/releases` → `v0.0.9` (2026-11-02),
  tag commit `cf4e9a7f10fd8581740f453c33c01900e94dbfdf`.
* Run as its users self-host it: the published Docker image, pinned by digest, never `:latest`:
  `ghcr.io/ranuts/document@sha256:fd71a0a4a82d2ba0bd9338f5b0cfae3609314763d3b1d4e35e7b2e5c89c297be`
  (tag `0.0.9`; its label `org.opencontainers.image.revision` is `cf4e9a7f…`, i.e. the v0.0.9 tag;
  `org.opencontainers.image.version` = `0.0.9`). The image is static-web-server 2.42.0 serving
  the built app. The editor reports itself as `ONLYOFFICE/2.5.565.0` in the PDFs' producer field.
* The source at the tag (read only, for the evidence below) is cloned at
  `results/edition_2612/bin/ranuts-document-0.0.9/src` (git-ignored; `git describe` = `v0.0.9`).
* Two ways to serve the same bytes (`--server`):
  * `docker`: the runner starts the image itself (`docker run -d --rm --name
    ranuts-document-0.0.9-bench -p 127.0.0.1:<free port>:80 <image@digest>`) and stops it at the end;
  * `static` (the default now): the image's app layer, `/public`, fetched from ghcr.io by digest
    (arm64 manifest `sha256:d06361c6cfabeadf2808bc393c02d4f338c61a348c7cb8bfdedc29af85e4c0ad`, layer
    `sha256:4893f734347fc912af039a3e1058d4d91d40d169c7a680d7c556ce05b67cbe48`, sha256 checked; the
    index/manifest JSON are kept beside it) and extracted to
    `results/edition_2612/bin/ranuts-document-0.0.9/image/public` (git-ignored), served on
    127.0.0.1 by a Python server that sends the headers of the image's own `sws.toml` (COOP
    `same-origin`, COEP `require-corp`, `Content-Encoding: gzip` on `x2t.wasm.br`, `font/ttf` for
    `/fonts/*`) and maps `/editor` to `editor.html` as static-web-server does.
  * Why two: the OrbStack Docker VM restarted twice under the machine's memory pressure during the
    run (~20:12 and ~20:15 EST, not caused by this lane). Equivalence was checked before switching:
    5 documents (rows 1, 301, 451, 521, 561) exported through `static` gave PDFs with identical
    text and identical 40-DPI rasters on every page to their `docker` exports.
  * Rows done through `docker`: the first 581 in set order minus the 44 below; through `static`: the
    other 419 (including those 44).
* Browser: the edition's Chromium 156.0.8078.4 (`chromium_headless_shell-1248`, Playwright 1.64.1),
  driven by the repo venv's Python Playwright via `executable_path`, as `editors/run_editor_lane.py`.

## Task A: DOCX→PDF

Per document (fresh browser context, at most 2 at once):

1. open the tool's own iframe host page `/embed-demo.html` (it embeds `<iframe id=editorFrame
   src="/editor?embed=1">`) and wait for the iframe's `document:ready` (the page shows `ready`);
2. from the parent page, the documented embed API (`docs/embed-api.md`):
   `document:open-buffer {fileName: <the corpus file name>.docx, buffer, readonly: false}` → `document:opened`,
   then `document:save {targetExt: "PDF"}` → `document:saved {file}`;
3. the returned `File` (must start with `%PDF`) is written to `pdf/<stem>.pdf` (via `.part` + rename).

The PDF is the tool's own export: sdkjs lays out the pages and the in-browser x2t writes the PDF
(`asc_DownloadAs(PDF)` → `x2t.convertFromBin`, `lib/onlyoffice/save-stream.ts`).

**Options.** All defaults. The embed API (and the WebMCP `save_document` tool) take only
`targetExt`; there is no markup or comments option. The editor's review display mode is already
**`Edit` = markup** (`Asc.c_oAscDisplayModeInReview` = `{Edit:0, Final:1, Original:2, Simple:3}`):
the runner reads `Asc.editor.asc_GetDisplayModeInReview()` after each export and records it in
`generate_meta.json` (`0` for 1000 of 1000). So tracked changes print as markup (coloured underline /
strike-through; tracked paragraph marks are drawn as coloured `¶`, as the editor shows them).
Comments are **not** printed: the editor's PDF export has no comment option (no print-comments
setting exists in its sdkjs), so the comment balloons Word's All Markup PDF shows are absent.
Nothing was changed in the editor's state.

Rules as in `editors/README.md`: 120 s budget per document (load host page → open → export →
bytes back), a timeout or error is a failure; every **timeout** gets exactly one more attempt at the
end of the lane (both attempts in `generate_retries.json`, and in `attempts` of a final failure);
other errors are final. Requests to any host other than the local container are aborted (counted in
the log). Resumable: an existing PDF or a recorded failure is skipped.

Outputs in `results/edition_2612/work/convert/ranuts-document-0.0.9/`: `pdf/<stem>.pdf`,
`generate_failures.json` (`[{doc, stage: "generate", error}]`), `generate_timings.json`
(`{stem: seconds}`), `generate_retries.json`, `generate_meta.json`
(`{stem: {review_display_mode, open_s, save_s}}`). Log: `results/edition_2612/editors/logs/ranuts-document-0.0.9.log`.

```bash
# from the repo root; resumable
uv run python results/edition_2612/lanes_ranuts_document.py convert --limit 5            # smoke test
uv run python results/edition_2612/lanes_ranuts_document.py convert                      # all 1000, static server
uv run python results/edition_2612/lanes_ranuts_document.py convert --server docker      # same, through the image
# options: --jobs (default/max 2), --no-retry, --retry-failures, --keep-container
# the static tree comes from the image's app layer (see above); with Docker up it can also be had by
# docker create <image@digest>; docker cp <id>:/public results/edition_2612/bin/ranuts-document-0.0.9/image/public
```

Smoke test (first 5 rows): 5/5 PDFs, all open in PyMuPDF with text, page counts 4/4/2/3/2 vs Word's
4/3/2/3/2, 4.9-7.0 s each.

### Results (convert_1000)

Finished 2026-12-02 21:22 EST.

| written | failed | timed out (retried) | page count = Word's | per-doc seconds median / p95 / max | review display mode |
|---|---|---|---|---|---|
| 1000 | 0 | 0 | 897 | 8.47 / 14.18 / 96.2 | `Edit` (markup) on 1000 |

* Top failure reasons: none (0 failures; `generate_failures.json` is `[]`, `generate_retries.json` `[]`).
* No request left the local server (no aborted off-host requests).
* Infrastructure incident, recorded in `generate_infra_reruns.json`: when the Docker VM went away at
  ~20:12 EST the lane recorded 44 failures that were the container's absence, not the tool's
  (42 `net::ERR_CONNECTION_REFUSED` on loading the host page, 2 timeouts whose console shows the
  same refused connections). They were removed from `generate_failures.json`, kept in that file
  with a note, and all 44 converted fine on the rerun (same settings, `static` server). The runner
  now stops the lane, recording nothing, when the server stops answering.
* Per-document time is wall time on a shared machine (load 25-170 on 18 cores during the run),
  host-page load + editor boot + import + export included; not a speed measurement.

## Task B: redline — not applicable

The editor exposes Compare in its UI (Collaboration → Compare; `appOptions.canFeatureComparison=!0`
in `web-apps/apps/documenteditor/main/app.js`) and in its sdkjs API (`asc_CompareDocumentFile`,
`asc_CompareDocumentUrl`), but in this serverless build the comparison never starts, for a human or
for automation:

* the button's handler (`onCompareClick('file')`) calls `api.asc_CompareDocumentFile(new
  AscCommonWord.ComparisonOptions().putWords(true))`; in a browser `isLocalMode()` is false
  (it needs `AscDesktopEditor`, `sdk-all-min.js` line 2481), so it opens the file picker and calls
  `_CompareDocument` (line 3191) → `_ConvertDocuments` (line 3189), which expects a document server
  to convert the revised file to the editor's binary: `downloadAs(asc_CDownloadOptions(CANVAS_WORD))`
  with `isGetTextFromUrl`, the result going to `insertDocumentUrlsData.convertCallback` →
  `AscCommonWord.CompareBinary`;
* the build replaces the server round trip with `_downloadAsFromLocal` (line 3795), which converts
  the **open** document with the in-browser x2t and ignores `isGetTextFromUrl`; x2t refuses the
  request (`Couldn't recognize conversion direction from an argument`, `Conversion failed with
  code: 88`, `x2t_helper.js` line 774), the editor raises `asc_onError -25` (EditingError), and
  `convertCallback` / `CompareBinary` never run;
* the embed API (`lib/embed-api.ts` line 183 switch; `docs/embed-api.md` message reference) and the
  WebMCP tools (`lib/web-mcp.ts` lines 112-261: open_document_url, open_document_buffer,
  create_document, save_document, get_document_text, set_readonly, get_document_state) have no
  compare command, and the docs never mention comparison.

Live check (`uv run python results/edition_2612/lanes_ranuts_document.py redline-probe`, output in
`results/redlines_0929_full/ranuts-document-0.0.9/compare_probe.json`): pair 1 of the set, base
opened through the embed API, the editor's own compare call with the GUI's default options, the
file picker answered with the revised DOCX → `asc_onError [-25, 0]`, x2t code 88, no revisions in the
document. File paths and lines are listed in
`results/redlines_0929_full/ranuts-document-0.0.9/not_applicable.json`. Making it work would mean
writing the missing glue (convert the revised file with the tool's x2t ourselves and feed
`AscCommonWord.CompareBinary`), i.e. building a compare the tool does not ship, so the lane is
recorded as not applicable (like SuperDoc's PDF export), not ranked 0. No `docx/` outputs exist.

## For reviewers

* Judgement call (A): the embed API is the integration the project documents; the WebMCP
  `save_document` tool calls the same `requestSaveDocument`, so the output would be identical.
* Judgement call (B): asc_CompareDocumentFile was called directly (the same call the toolbar button
  makes) rather than clicking the toolbar; the failure is in the conversion step both share.
* Comments are absent from these PDFs by the tool's design (no option), unlike Word's oracle.
* Judgement call (A, serving): after the Docker VM's restarts, the remaining 419 rows were served
  from the image's own app layer by a local server with the image's headers, checked byte-for-byte
  equivalent in output on 5 documents first (see above). Re-running any row with `--server docker`
  is possible once Docker is stable.
* The upstream clone was first placed under `editors/` and moved to `bin/` (git-ignored) before the
  runs; nothing of it is tracked. Nothing was installed outside `bin/ranuts-document-0.0.9/`.
