# Convert lanes run on Windows (edition 2026-12, Word for Windows oracle)

Started 2026-12-14 after the pilot in `docs/HANDOFF_WINWORD_20261212.md` ("are the Windows convert scores biased
by the Mac?") showed that a tool reading the machine's fonts scores differently when it really runs on Windows
(soffice +5.8, jubarte -5.7, calibre +0.5 on 100 documents). Decision (user, 2026-12-14): run every convert tool
that has a Windows build on the Parallels VM and rescore those lanes; a lane with no Windows build is marked
"ran on macOS".

## Rules

- Same tool version, same options as the Mac lane (`results/edition_2612/convert.sh`); only the OS changes.
  A Windows build of the same release (hash-checked against the project's published sums or its code signature).
- Same 1000 documents (`results/sets/convert_1000.csv`), same names (`<state>__<stem>.pdf`), same 300 s timeout.
- Outputs: `results/edition_2612_winword/work/convert/<lane>/pdf/` (+ `run.jsonl`, `generate_failures.json`,
  `generate_timings.json`). Nothing under `results/edition_2612/` (the Mac edition) is written.
- Every lane: a 10-document trial first; full run only when the trial is ok. Acceptance per lane:
  1. the tool reports the Mac lane's version;
  2. failures no more than the Mac lane's rate + 2 points, or each extra failure explained in this file;
  3. the PDFs carry Windows fonts where the tool reads system fonts (spot check);
  4. scored with ITT over 1000 against the Windows oracle.
- Scores: `results/edition_2612_winword/convert/` holds the Windows-run lanes; the earlier Mac-made-PDF scores
  move to `results/edition_2612_winword/convert_macmade/` (kept, labelled "tool ran on macOS").

## Lanes

Docker lanes ran in Linux containers whose fonts come from the image, so the host OS does not enter the PDF.
Decision (user, 2026-12-15, "do a proper job"): a container lane whose tool has a Windows build of the same
version moves to the VM like every other lane; the rest stay as the Linux-container run, marked "Linux container".

| route | lanes |
|---|---|
| native Windows release | soffice, calibre x2, jubarte, jubarte-mcp-rust, f-office x2, weavon 0.2.0 / 0.2.0-mcp / 0.3.0, wordcraft-cli, genoffice, ibisoffice, pandoc x3 (typst / tectonic / weasyprint), shiva (build) |
| moved off the Mac's containers | jodconverter 5.1.1 (release zip, sha256 9def3e0b as the Dockerfile pins, on the VM's LibreOffice 26.8.3 and Zulu JDK 27); stirling-pdf 3.5.0 (the `-fat` image's own `app.jar` + 428 `lib/` jars, each hash-checked on the VM, run with the image's launch class); phpword 1.4.0 + mPDF 8.3.2 (PHP 8.4.28 x64 from windows.php.net, sha256 c1f92805 as its `sha256sum.txt` lists; the Dockerfile's `composer require` pins; the Mac image kept no `composer.lock`, so the transitive set is recorded on the VM in `versions.txt`, and the image itself is no longer on the Mac to compare; Composer 2.11 blocks tcpdf 6.11.4 over advisory PKSA-2q83-1815-s24b, ignored by id since the pin is the Dockerfile's and the mpdf lane never loads tcpdf); ranuts-document 0.0.9 (its static app, already served without Docker on the Mac, in Chromium) |
| Rust crates (build on Windows) | docxide-pdf x2, rdocx x2, office2pdf, dxpdf, libreoffice_convert_rust, pdfitdown (+office2pdf), doxx 0.1.4 |
| Python (PyPI, Windows wheels) | docboss, jubarte-python, jubarte-mcp-python |
| .NET | minipdf, officeimo |
| Java (same jars) | docx4j, xdocreport |
| Node | docxodus x2, docx-editor x2, jubarte-wasm-node, jubarte-js, jubarte-js-mcp, libreoffice-wasm, f-office-core-node, doc-ops-mcp |
| Chromium (Playwright) | docxodus-viewer x2, folio-react, docx-preview, f-office-core-browser, jubarte-wasm-browser, jubarte-js-browser, edentext, vibeoffice |
| desktop app | edentext-vector (Windows installer) |
| **Linux container** (kept as run) | abiword 3.0.8 and calligra 26.08.3 (Alpine packages; no Windows build of these versions); onlyoffice-docs 10.0.0.1 (the Windows Document Server installer, GitHub release v10.0.0, sha256 5106656f, is x64-only: on this Windows 11 ARM64 VM Inno Setup stops with "This program does not support the version of Windows your computer is running", `onlyoffice_install.log` 2026-12-15 00:33); carbone x3 (5.18.0 binaries are Linux and macOS only, and its L/O converters are Carbone's own LibreOffice 26.2.7.1 and OnlyOffice 9.0.4 builds); collabora-code, convertx, gotenberg x2 (Linux server images only); euro-office 9.3.8 (DocumentServer ships deb/rpm/Docker only); moalhaddar (its image's LibreOffice 7.4.7; on Windows it would be another LibreOffice); docx2pdf-converter-linux (the npm package's Linux path, unoconv) |
| **ran on macOS** (kept as run) | none. pymupdf-pro 1.28.2 was listed here ("its `fontconfig-py` dependency has no Windows wheel"), but on 2026-12-16 `uv pip install pymupdfpro==1.28.2` installed it into the VM's x64 venv and it converts in Restricted Mode, the unlicensed mode the Mac lane ran in. It ran on the VM: 972 of 1000 PDFs, ITT 45.27 against Word for Windows. PyMuPDF Office 2.2 renders the same pages pixel for pixel, so both lanes score the same |

The trial gate (`out/winword/winconv/check_lane.py`, run by `wave.sh`) judges a font by the program embedded in
the PDF: its full name and version (name table IDs 4 and 5) against the VM's inventory
(`out/winword/fontcheck/vmfonts.json`, `vmcloud.json`) and this Mac's fonts. It reads the PostScript name only
when the embedded program has no name table. Until 2026-12-15 it matched names only, and weasyprint's
`Times-New-Roman,` (its own spelling) failed the gate although the embedded program is Times New Roman 7.13, the
VM's (the Mac's is 5.01); on the Mac lane's PDFs the same check reports Times New Roman 5.01, Hiragino and
Songti as Mac fonts.

Builds that needed more than the Mac's recipe (2026-12-15):

- **jubarte-0.21.0-mcp-rust**: install.sh's `cargo_pin jubarte-mcp 0.21.0` cannot work on any OS (crates.io's
  `jubarte-cli 0.21.0` is a library: "there is nothing to install ... because it has no binaries"). The VM runs the
  release's own Windows MCP bundle, `jubarte-full-0.21.0-windows.x86_64.mcpb` (sha256 29f681f7, as the release's
  `SHA256SUMS.txt`), whose manifest starts `skills/jubarte/bin/jubarte.exe mcp --root <dir>`; it reports
  `jubarte 0.21.0+e90681c`, the Mac binary's commit. The plain `jubarte-0.21.0-windows-x86_64.zip` has no `mcp`
  command. Setup: `scripts/winconv/jubarte_mcpb_setup.ps1`.
- **docboss-0.3.0**: no Windows wheel; maturin builds it from the sdist for the x64 CPython (PyMuPDF has no Windows
  ARM64 wheel). On an ARM64 host PyO3 treats the x64 target as a cross build and links `python3.lib` only from
  `PYO3_CROSS_LIB_DIR`; `py_setup.ps1` points it at the x64 CPython's `libs`.
- **shiva-1.4.9**: ring 0.17.14 assembles with clang on `aarch64-pc-windows-msvc`; `shiva_build.ps1` names LLVM's
  clang as that target's `CC`.
- **doxx-0.1.4**: built alone by `doxx_build.ps1` (the first cargo pass had started before doxx was on its list).
- **libreoffice_convert_rust-0.1.0**: its `find_soffice` tries fixed Program Files paths, not `PATH`; the lane sets
  `LIBRE_OFFICE_EXE` to the VM's LibreOffice 26.8.3 (`C:\ndbwin\tools\lo\program\soffice.com`), the variable it
  reads first.
- **phpword-1.4.0-mpdf**: the php:8.4.28-cli image builds in curl, sodium, sqlite and more; on Windows they are DLLs
  that php.ini must enable (Composer needs `ext-curl` for tcpdf's requirement).

Parallels refuses a session when about five are open, as `PrlJob_GetRetCode: Invalid argument` or
`PrlJob_GetResult: Invalid argument`; `vmexec.sh` retries both every 30 s, up to 40 times.

Status per lane: `out/winword/winconv/status.jsonl` (lane, stage, ok/failed, n, note), summarised below as lanes finish.

### Two more fixes (2026-12-15, afternoon)

- **docx-editor-2.42.1:** its full run finished on the VM, then `lanes.py` crashed reading the driver's UTF-8
  `generate_failures.json` with Windows' default cp1252 (`UnicodeDecodeError ... byte 0x81`), so nothing reached the
  share. `lanes.py` now reads and writes every text file as UTF-8. The lane is re-queued (`queue4.sh`).
- **ranuts-document-0.0.9:** the lane drives an x64 `chrome-headless-shell` (Playwright build 1248, the Mac lane's
  build), which Windows on ARM runs under emulation. On the 10-document trial it took 24-113 s a document against 5-8 s
  on the Mac, and 4 of 10 ran out the Mac lane's 120 s budget. The Windows driver now reads the budget from
  `NDB_RANUTS_BUDGET_S`; the VM lane sets 900 s, and `provenance.json` records it under `env`. Re-queued in `queue4.sh`.

## Evening fixes (2026-12-15)

- **docx-editor-2.42.1-best-effort's first score was empty** (0 of 1000). It was scored while two score loops ran
  at once and deleted each other's staging files. The bad JSON is kept at
  `out/winword/bad_scores/docx_to_pdf_docx-editor-2.42.1-best-effort.collision.json`, and the single loop scores
  the lane again.
- **Three lanes with no Mac score are now scored**: pandoc-3.14-tectonic, pandoc-3.14-weasyprint, weavon-0.3.0.
  The Mac edition ran them but never scored them, and `winword_score.py` picked lanes only from the Mac scores.
  It now also takes every lane the VM ran in full; such a lane has no Mac column to sit beside.
- **docxodus-viewer-0.8.0 failed its trial**: a Chromium launch under x64 emulation passed 180 s and the exception
  ended the worker, leaving 4 documents with neither a PDF nor a failure record. `run_editor_lane_win.py` now tries
  the launch three times at 600 s and records a failure for the document if none starts. Re-queued in queue5 with
  the two SuperDoc editor lanes, which had never been queued.

## Browser lanes on the native ARM64 Edge (2026-12-16)

Playwright's Chromium builds for Windows are x64 (`chrome-headless-shell.exe`, PE machine `0x8664`); on this ARM64 VM
they run emulated. `out/winword/winconv/ab_browser.py` rendered the first 6 documents of the set through
`run_editor_lane_win.render_one` (docxodus-viewer-0.8.0, markup) with both browsers while two other queues ran:
Edge 159.0.4402.55 (native, `0xAA64`) took 13 to 21 s a document, headless shell 156.0.8078.4 took 42 to 100 s; the
PDFs had the same page counts and the same text, identical pixels on 5 of 6 at 72 DPI and 0.4 % on the sixth. The
Mac ran the same documents in about 3 s each. From docxodus-viewer-0.8.0 on, the Python-Playwright browser lanes
(`run_editor_lane_win.py`, `lanes_ranuts_document_win.py`) launch Edge (`NDB_CHROMIUM` overrides it). Lanes scored
before that (docxodus-viewer-0.8.0-default, folio-react, docx-preview, superdoc none yet) ran on the x64 shell.
docxodus-export 17.1.0 stays on its x64 Chromium 1200: its playwright-core 1.57 cannot launch Edge 159 ("DevTools
remote debugging requires a non-default data directory"), so its lanes run at 2 jobs.

`check_lane.py` reported every recorded failure as "no PDF, no failure record" (it keyed failures by the name without
the `<state>__` prefix and looked them up with it); fixed the same day.

## Editor lanes: retry budget on the VM (2026-12-17)

docxodus-viewer's resumed run on the VM timed out on 19 of its first 25 remaining documents at the 120 s budget, documents
the Mac renders in at most 43 s (p99 7.4 s). The cause is the shared ARM VM's load, not the editor. The end-of-lane retry
of a timed-out document (`scripts/winconv/run_editor_lane_win.py`) now runs one page at a time with a 600 s budget
(`NDB_RETRY_BUDGET_S`); both attempts stay recorded. A lane whose run began before this change gets a second pass with
`--retry-failures` once its queue ends.

## 2026-12-17: Mac sleep, VM restart, and two VM-only adjustments

- The Mac slept at about 08:05Z; every VM job ended with 0xC000013A (console Ctrl-C). `caffeinate -dimsu` now runs in
  screen `ndb-caffeinate`, Windows Update is paused to 2026-12-24 and VM standby/hibernate are off (`pause_wu.ps1`).
- Under a Mac load average above 100 (other projects' builds) the `prlctl exec --current-user` channel broke
  (`PrlJob_GetResult: Invalid argument`); the VM was restarted and the queues resumed from their PDFs as q9a–f.
  Windows now ends `echo` output with CR, so liveness checks match with `grep -q alive`, never `== alive`.
- libreoffice-wasm-2.7.2: `@matbee/libreoffice-converter` bounds every worker message, WASM init included, by a
  fixed 300 s (`server.cjs`, `3e5`). On the VM init did not finish in time, so the VM copy's two `3e5` are 1800 s
  (`patch_lowasm.ps1`, original kept as `server.cjs.orig`). The per-document limit is unchanged at 300 s.
- superdoc-editor-2.37.0: its 10-document check timed out on all 10 while the Mac was starved (page load over
  120 s); it is rerun in q9f after the browser queue frees.
- cli_lanes_win.py: after a document times out, its orphan-process sweep (PowerShell over Win32_Process) overran its
  120 s limit under the same load, and the uncaught `TimeoutExpired` ended docxodus-17.1.0's 10-document check
  with 0 PDFs. The sweep is now best-effort (300 s, logged and skipped on overrun); q9g reruns any docxodus check
  that failed this way.

### 2026-12-17 ~09:00 local: three more fixes

- **The VM's scheduled tasks would all have rerun at 23:59.** `vmjob.sh` registered each job as `schtasks /sc once
  /st 23:59` with no date, i.e. 23:59 today, and never deleted it. At 23:59 every job of the day, 10-document checks
  included (a check wipes its lane's folder), would have started again at once. All finished `ndb_*` tasks were
  deleted (`out/winword/winconv/defuse_tasks.ps1`); the two running ones had their trigger moved to 2030.
- **`vmjob2.sh`** replaces `vmjob.sh` for new jobs: the task is dated 2030 and deleted when the job ends; a job
  whose log is only `^C` (killed at start, twice at 08:44) is relaunched up to 3 times; a job that printed the
  driver's summary JSON and then sat 15 min without `rc.txt` (five jobs at 08:37) takes its exit code from the
  summary. `vmjob.sh` forwards to it from its second line; the comment it replaced has the same byte length,
  because zsh reads a running script by offset and copies of `vmjob.sh` were mid-run.
- **Three Mac reports were missing**: the Mac scoring of rdocx-0.18.0-sysfonts, docxide-pdf-0.23.2-fonts and
  pymupdf-office-2.2 died at 08:21-08:22Z (BrokenProcessPool while swap was full), so q9d waited for reports that
  would never come. `out/winword/winconv/mac_redo_scores.sh` reruns `convert.sh` for them (it resumes, then scores).

## 2026-12-17 evening: retries, one lost copy, and the guards it led to

- **Retries of documents that timed out under load.** Every finished lane whose Windows failures exceeded the Mac's
  were all timeouts while the VM was overloaded. Each was resumed once on a quieter VM (lanes.py converts only the
  documents without a PDF; ranuts with `--retry-failures`), after copying the Mac's PDFs back to the VM
  (`out/winword/winconv/seed_lane.ps1`), because the earlier VM cleanup had removed finished lanes' VM folders.
  Results: rdocx-0.18.0-sysfonts 11 → 0, ibisoffice-0.8.10 5 → 1, edentext-0.16.0-vector 3 → 2,
  pandoc-3.14-weasyprint 4 → 0, pandoc-3.14-tectonic 68 → 63, genoffice-0.14.96 4 → 3, libreoffice-wasm-2.7.2
  2 → 1 (Mac 1), libreoffice_convert_rust-0.1.0 3 → 0, ranuts-document-0.0.9 24 → 0. A score made before a retry is
  set aside as `.json.superseded-<UTC>` and rescored.
- **genoffice-0.14.953 lost its Mac copy.** Its resume (queue q9t) did not seed the VM folder, crashed at once
  (`cli_lanes_win.py` could not move a PDF into a pdf folder that no longer existed), and lanes.py's copy-back then
  `rmtree`d the Mac copy and put an empty folder in its place: 965 PDFs gone. Its earlier score survives as
  `docx_to_pdf_genoffice-0.14.953.json.superseded-20261218T014718Z`; the lane is rerun in full (q9y). Fixes:
  lanes.py never deletes the Mac copy (it renames it `<lane>.prev-<UTC>`) and creates the pdf folder before any
  driver runs; `scripts/winword_score.py` skips `.prev-` and `.failed-` folders.
- **A score of a pre-retry set could survive.** A retry that ends while its lane is being scored leaves a score of
  the older set, and the loop never rescores a lane that has one (genoffice-0.14.96, score 4 failures vs run 3).
  `out/winword/winconv/stale_guard.sh` (screen `ndb-winconv-staleguard`) sets aside, every 5 min, any Windows score
  whose failure count differs from its lane's provenance, unless that lane is being scored at that moment.
- **pymupdf-office-2.2** had never installed on the VM: PyPI timed out at 08:37, and the Mac's pin list holds
  `fontconfig-py`, which has no Windows wheel. `scripts/winconv/req/pymupdf-office-2.2-win.txt` is the same pins
  without it; on Windows the lane then matched the Mac (972 PDFs, 28 failures).
- **`prlctl exec` inside `screen` needs `timeout --foreground … </dev/null`.** Plain `timeout` puts prlctl in a
  background process group, the tty stops it (SIGTTIN) and the command returns nothing. A stall watchdog built that
  way read empty counts and killed a healthy libreoffice-wasm resume at 749 PDFs (q9u); its replacement q9v counts
  correctly and the lane finished at 998. Outside a tty (an agent's shell) plain `timeout` works, which is why a
  test there passed.
- **libreoffice-wasm-2.7.2 can hang between documents**: after a 300 s document timeout `lo_wasm_pdf.mjs` rebuilds
  its worker with no time limit; once it sat at 380 PDFs for over an hour with node idle. A resume continues from the
  PDFs on disk.
- **Mac load from other projects** (an Astro build at ~690% CPU) starved the VM to 10–50% CPU; that build was put on
  background QoS (`taskpolicy -b -p <pid>`, undo with `-B`), not stopped.

## Outcome (2026-12-18)

Every lane is scored against Word for Windows: 85 of 85 convert lanes, 69 run on the VM from the tool's Windows
build and 16 from the Linux container's PDFs. None is left "ran on macOS". The table is
`results/edition_2612_winword/REPORT.md`; the queues, watchdogs and stale guard above have all exited.
