# MR Office lanes (edition 2026-12): blocked, not run

**Status (2026-12-02): neither lane has run. 0 PDFs and 0 redlines written.** MR Office can do
both tasks with its own engine, but only through its hosted embed API. That API needs an MR Office
account and an embed-app secret key, the 2000 jobs need a paid plan, and every corpus document
would be uploaded to mroffice.ai. Those are the owner's decisions. Like the Apryse lanes, these
lanes wait for a key. The runner is ready, refuses to run without the key, and writes nothing.

## What the tool is

* Repository: https://github.com/XinaTian/MROffice (AGPL-3.0 plus NOTICE.md terms), TypeScript.
  It is "the open-source editors of MR Office": five React/Tiptap editors (`packages/docs`,
  `sheets`, `slides`, `pdf`, `code`, sharing `packages/core`), a browser playground
  (`apps/playground`), an Electron desktop shell (`apps/desktop`) and an MCP server (`apps/mcp`,
  npm `mroffice-mcp` 0.2.0). The repository is exported from the closed "MR Note" monorepo
  (commit message "Exported from MR Note 88a6b393cc").
* Distribution: GitHub releases ship the closed MR Office desktop app (Electron, notarized DMG/zip
  for macOS, Windows installer), plus a separate closed "MR Office component" (`component-0.1.3`).
  npm ships `mroffice-mcp`, `mroffice-embed` (hosted-embed SDK) and the editor packages. MR Office's
  Word engine is closed. It runs on mroffice.ai and inside the desktop app's compiled component
  (a local Python API, a web server and file engines).
* **Pinned: release `v0.1.10`** (published 2026-12-01T18:05:03Z) = commit
  **`77a57b8c22a8bc50cc14b43671fb1ae95e4cff75`**, which is also `main` HEAD.
  Verified with `gh api repos/XinaTian/MROffice/git/ref/tags/v0.1.10` and
  `gh api repos/XinaTian/MROffice/commits/main`. Cloned with `--depth 1 --branch v0.1.10` into
  `bin/mroffice-0.1.10/src` (git-ignored); `git rev-parse HEAD` = 77a57b8c… The desktop app's
  `latest-mac.yml` for v0.1.10 (sha512 of each DMG/zip) is saved beside it. Nothing from the clone
  was built or run. No install or build script was needed, because nothing in the open-source tree
  can do either task.
* The hosted engine has no version that can be pinned. Its responses carry no version header
  (`bin/mroffice-0.1.10/formats.headers`). The API docs used are the snapshot
  `bin/mroffice-0.1.10/embed.md` (https://mroffice.ai/developers/embed.md, fetched 2026-12-03 00:14 UTC,
  sha256 `780e8e14…1261`).

## Evidence: the open-source code cannot do either task

| claim | where (in `bin/mroffice-0.1.10/src`) |
|---|---|
| The document editor refuses `.docx` | `packages/docs/src/index.tsx:47-48`: `throw new Error("Word files (.docx) open free in MR Office: online … or in the desktop app; the open-source editor opens .mrdoc, HTML, Markdown and text.")` |
| The editors have no Office reader or writer | `apps/mcp/src/engine.ts:1-12` ("The open editors have no Office reader or writer; MR Office's API does"; it is "reached as an account … never anonymously"); `README.md:110`; `AGENTS.md:12-13`; `apps/desktop/README.md` (Word files need the closed component) |
| The MCP server cannot export a document to PDF | `apps/mcp/src/server.ts:579-580`: `"PDF export of documents and spreadsheets is not in this version"`. It has no compare tool (tools: create/open/update/get/render_page/export/list) |
| The Compare panel is not in the open-source export | `packages/docs/src/web/components/console/editor/DocumentToolbar.tsx:7720-7765` keeps the open/close state, but no component renders it. Its import `@/lib/document/sourceDocuments` (line 865) is absent from the tree. No docx diff code exists (only PDF and code compare views) |
| The desktop app's automation endpoint is closed | `apps/desktop/src/classic/ai-screen.ts:7-10`: "drives the editors through MR Office's automation runtime, which the open-source editors do not carry. This build answers as an app that has it switched off." |
| The desktop app has no headless conversion | `apps/desktop/src/classic/main.ts:220-221` and `editors/main.ts:76-83`: argv only opens files in windows. PDF export runs through the GUI's print jobs (`classic/printer.ts`) |

## Where MR Office does the tasks: the hosted embed API (closed)

From `embed.md` ("Conversion API", "Document compare", "Limits and billing"):

* `POST /api/v1/embed/convert`: `.docx` → `pdf` "with MR Office's own readers and writers … so a
  PDF looks as the editor prints it". "A document's tracked changes are accepted in PDF … (options.revisions:
  "preserve" keeps them)". **This lane's markup option: `options: {revisions: "preserve"}`.** No
  option for comments in the PDF is documented.
* `POST /api/v1/embed/compare`: `original` + `revised` `.docx` → "the revised document with every
  difference recorded as a tracked change". Defaults are used (author "MR Office", date now,
  granularity word, `output_format: "docx"`). The docs say headers, footers, footnotes, comments,
  formatting-only changes and moves are not compared.
* Auth: `Authorization: Bearer mro_sk_…` (an embed app created in the developer console under an MR
  Office account). Unauthenticated `POST /compare` answers 401 (checked). `GET /formats` is public
  and lists `docx → pdf` (saved as `formats.json`).
* Limits: the Free plan allows **50 jobs a month**, 10 a minute and 2 at once. Paid plans start at
  US$29 a month for 5,000 sessions, and each job counts as one session. One lane is 1000 jobs.

Not chosen, and left for the owner:

* **The closed desktop app (v0.1.10 DMG, 946 MB).** It is a GUI app: it opens Word files and
  exports PDF through File > Export, and has Review > Compare. There is no CLI. Its local API sits
  behind per-launch secrets. Its MCP "AI screen" is closed and asks the person in-app before an AI
  app may use it. Running it means executing unreviewable compiled code (a Python runtime, Node,
  engines, `usage-report.ts`) and writing outside `bin/` (`~/Library/Application Support/MR Office`).
  Automating it means either clicking through a GUI 2000 times or calling undocumented internal
  endpoints. Neither is "the tool as its users get it" through a non-GUI interface.
* **`mroffice-mcp`.** It still needs the account (OAuth sign-in in a browser), and it has no
  document PDF export and no compare.

The redline task is **not "not applicable"**: MR Office has its own base+next → redline
(`/embed/compare`) without a GUI. It is blocked on the account, key and quota.

## Lanes and commands (once `MROFFICE_SECRET_KEY` is set)

| task | lane | output |
|---|---|---|
| A. DOCX→PDF | `mroffice-0.1.10` | `results/edition_2612/work/convert/mroffice-0.1.10/pdf/<stem>.pdf` |
| B. redline | `mroffice-0.1.10` | `results/redlines_0929_full/mroffice-0.1.10/docx/<key>_mroffice-0.1.10.docx` |

The lane name follows the pinned release. The hosted engine itself is unversioned (see above).

```bash
# from the repo root; MROFFICE_SECRET_KEY=mro_sk_… in the environment (never on the command line or in a file here)
uv run python results/edition_2612/lanes_mroffice.py convert --limit 5     # smoke
uv run python results/edition_2612/lanes_mroffice.py verify convert        # PDFs open in PyMuPDF with text
uv run python results/edition_2612/lanes_mroffice.py redline --limit 5     # smoke
uv run python results/edition_2612/lanes_mroffice.py verify redline        # redlines hold w:ins / w:del
uv run python results/edition_2612/lanes_mroffice.py convert               # all 1000 (resumable)
uv run python results/edition_2612/lanes_mroffice.py redline               # all 1000 (resumable)
# options: --jobs N (default 2 = the Free plan's limit, capped at 4), --per-minute N (default 10),
#          --no-retry, --retry-failures
```

How the runner works (`lanes_mroffice.py`, Python standard library only):

* One job per item. Documents are sent as `data_base64` with their file names.
* Each item has a 120 s budget covering submit, the server's own wait (up to 25 s, then 202), polling
  `GET /jobs/{id}` every 2 s, and the download from `GET /jobs/{id}/content`.
* A 429 `rate_limited` or `embed_jobs_busy` waits out `Retry-After` before the item's clock starts.
  A 429 `embed_monthly_conversions_reached` or a 401/403 stops the lane cleanly.
* A timed-out item gets one more attempt, with the same settings, at the end of the lane. Both
  attempts go in `generate_retries.json`.
* Each attempt sends its own `Idempotency-Key`, so a retry is a real second job and a resent
  request is never billed twice.
* Outputs are written as `.part` and renamed. Existing outputs are kept, and recorded non-timeout
  failures are not retried (`--retry-failures` changes this).
* It writes `generate_failures.json` (`[{doc, stage: "generate", error}]`),
  `generate_timings.json` (`{doc: seconds}`) and `generate_retries.json` beside `pdf/` or `docx/`.
* Tested here only without a key (exits 2, writes nothing) and against a local mock of the API
  (submit/poll/download, a 422 refusal kept as the error, the item timeout). It has never been run
  against mroffice.ai.

## Counts and failure reasons

| lane | written | failed | top failure reasons |
|---|---|---|---|
| convert `mroffice-0.1.10` | 0 / 1000 | not run | blocked: no `MROFFICE_SECRET_KEY` (account, embed app, plan) |
| redline `mroffice-0.1.10` | 0 / 1000 | not run | blocked: no `MROFFICE_SECRET_KEY` (account, embed app, plan) |

## Reviewer notes

* Running these lanes uploads the 1000 convert documents and the 2000 sides of the redline pairs
  to mroffice.ai. The docs say inputs are deleted when a job ends and outputs after 24 h. Whether
  the corpus may leave the machine is the owner's call.
* Under intent-to-treat a blocked lane is not scored as 0s. It is simply absent, as with Apryse.
* Comments in the PDF: the convert API documents only `revisions`. If its PDFs show no comment
  balloons, that is the tool's own behaviour, as with superdoc's sidebar.
* If the owner prefers the desktop app over the hosted API, that needs a GUI-automation lane and
  permission to run the closed app outside `bin/`. Nothing here does that.
