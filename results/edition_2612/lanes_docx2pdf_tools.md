# Two GitHub DOCX→PDF converters on convert_1000 (edition 2026-12)

Runner: `results/edition_2612/lanes_docx2pdf_tools.py` (install / run / check). Outputs:
`results/edition_2612/work/convert/<lane>/pdf/<stem>.pdf`, `generate_failures.json`,
`generate_timings.json` beside `pdf/`. The full pass ran 4 at a time (pool.size=4, 4 client threads);
the runner now defaults to 2 (`--jobs 2`, the coordinator's cap under load ~170, 2026-12-02), 120 s per item, one retry at the end for
timeouts only (client timeouts and the service's own HTTP 504 deadline), resumable (existing PDFs
kept; recorded refusals not re-run; interrupted items re-run). Installs only under
`results/edition_2612/bin/` (git-ignored). The upstream sources were cloned to
`bin/src_review/` and read before anything ran.

```
uv run python results/edition_2612/lanes_docx2pdf_tools.py install
uv run python results/edition_2612/lanes_docx2pdf_tools.py run docx2pdf-converter-2.1.1
uv run python results/edition_2612/lanes_docx2pdf_tools.py run moalhaddar-docx-to-pdf-b532f3a
uv run python results/edition_2612/lanes_docx2pdf_tools.py check <lane> [--limit 5]   # PyMuPDF opens, has text
```

## moalhaddar/docx-to-pdf → lane `moalhaddar-docx-to-pdf-b532f3a`

* **What it is**: an HTTP microservice (Rust, axum + tokio; v3.0.0 "rewrite in Rust on top of
  LibreOfficeKit", 2026-10-21). `POST /pdf` with a multipart `document` field returns the PDF. A
  supervisor keeps a pool of pre-warmed worker processes that `dlopen` LibreOffice's
  `libsofficeapp.so`/`libmergedlo.so` and call `documentLoad` then `saveAs(out, "pdf", NULL)`
  (`src/lok.rs`). It is a **wrapper around LibreOffice**: no rendering of its own.
* **Engine it delegates to**: LibreOffice **7.4.7** (Debian bookworm `libreoffice-core-nogui` /
  `libreoffice-writer-nogui` `4:7.4.7-1+deb12u14`, `versionrc` buildid 40) inside the image, with the
  image's fonts (DejaVu, Liberation 1.07.4, Noto core, Carlito, Caladea, the repo's custom fonts).
  Not the host's LibreOffice 26.8.3: the service only looks for Linux `.so` names under
  `/usr/lib*/libreoffice/program`, so the published container is how it runs on this Mac.
* **Version and how verified**: no GitHub releases or tags. Newest commit on `master`:
  `b532f3a9fd57ce23731fd8d448ec44436364a048` (2026-10-25; Cargo.toml `version = "3.0.0"`). The repo's
  "Docker Image CI" workflow run #15 built that sha (`gh run list --workflow docker-image.yml`:
  headSha b532f3a, success) and pushed `moalhaddar/docx-to-pdf:3.0.0-15` and `:latest`; both resolve to
  `sha256:279d0b47c4b3189c634e104907481b8dd57be067333404ffdbb793e8c8570ca9` (linux/amd64 only;
  runs under Rosetta in OrbStack). The runner pins that digest.
* **Command**: the README's `docker run` (`--read-only --cap-drop=ALL --security-opt=no-new-privileges`,
  tmpfs `/tmp`), bound to `127.0.0.1:18080`, `-e pool.size=4`; then one POST per document, as the
  README's cURL sample (`--form document=@file`).
* **Options**: none exist per request (the `saveAs` filter options are NULL). Service defaults kept:
  60 s conversion deadline (HTTP 504), 30 s borrow timeout, 10 MiB upload limit (no convert_1000
  document is over it; the largest is 5.1 MB). Changed: `pool.size=4` (a deployment knob, so 4
  documents convert at once; output is the same) and `/tmp` tmpfs 2 GiB instead of the README's
  512 MiB (four workers' profiles). Tracked changes / comments: no choice is offered, so LibreOffice's
  own defaults apply: recorded changes show as markup when the document is set to show them (LO's
  default), and comments are not exported to the PDF (LO's `ExportNotes` default is false).
* **Counts**: **878 of 1000 written, 122 failed** (all 878 open in PyMuPDF with text). By state:
  clean 442/442, tracking_without_comments 435/436, with_comments_clean 1/26,
  with_comments_tracking 0/96. Median 0.58 s per document, max 21.2 s (through Rosetta, 4 at once).
  Markup check: on 40 tracking documents with deleted runs of 12+ characters, the deleted text is in
  the PDF on 40 (LibreOffice shows recorded changes by default).
* **Top failure reasons**: 1. `HTTP 422: documentLoad failed: loadComponentFromURL returned an empty reference` — 121, every
     one a document with comments (25 of 26 `with_comments_clean`, all 96 `with_comments_tracking`).
     Deterministic: re-sent one at a time to a fresh 2-worker container, the same documents are refused
     in 0.2–1.6 s while controls convert. It is the wrapper's LibreOfficeKit load path, not the engine:
     the image's own `soffice --headless --convert-to pdf` (same LibreOffice 7.4.7) converts
     `with_comments_clean__04a44a5b5d_bc6f8076f9_accepted_tracking`, which the service refuses. The
     comment parts present do not explain it (the one converted comment document has
     comments/commentsExtended/commentsIds like 31 refused ones). Kept as the tool's refusals (ITT 0).
  2. `HTTP 504: Document conversion timed out` — 1 (`tracking_without_comments__af2ea13761_…_redline_5d8e97b0c5`),
     the service's own 60 s deadline; retried once at the end, timed out again.
  3. (none other)

## Bansnetsajak007/docx2pdf-converter → lane `docx2pdf-converter-2.1.1`

* **What it is**: an npm package (`docx2pdf-converter`) whose `convert(input, output)` dispatches by
  platform (`index.js`): **Windows** runs `convert.ps1`, which drives **Microsoft Word** over COM
  (`New-Object -ComObject Word.Application`, `SaveAs(..., 17)`); **Linux** runs `unoconv -f pdf`
  (LibreOffice); **macOS** runs `convert.sh`, which calls Apple's `textutil -convert pdf`. It has no
  engine of its own.
* **Needs Word?** Only on Windows. On this Mac the published code path is `textutil`, not Word, so it
  was run (Word was never started; `convert.sh` has no osascript/Word call). `textutil` cannot write
  PDF (`textutil -help`: formats txt, rtf, rtfd, html, doc, docx, odt, wordml, webarchive) and prints
  `Invalid output format.`; `convert.sh` then echoes "Conversion failed." on stdout and still exits 0,
  and `execSync` swallows it, so `convert()` returns normally with no PDF. Engine on this platform:
  macOS `textutil` (Cocoa text system) of macOS 27.2.1.
* **Version and how verified**: npm `docx2pdf-converter@2.1.1` (2024-12-11, newest on npm; integrity
  `sha512-XUxY4D6H…HCHU4Q==` checked against `package-lock.json`; its gitHead `99daa96` is not on
  GitHub). GitHub has releases v2.0.1 (2024-08-10) and v1.1.2 (flagged "Latest"), and `master` is at
  `fac2b28c8be9f027201eb20ae60d88c85a2576ff` (2025-07-18, unpublished, package.json says 2.1.0). The
  npm package is what users install, so it is the pin. `convert.sh` is byte-identical (CR stripped) in
  v1.1.2, v2.0.1, npm 2.1.1 and master, so the macOS result does not depend on the choice.
* **Command**: `node -e "require(pkg).convert(input, output)"` (the README's library call;
  `keepActive` default false), one process per document.
* **Options**: none beyond `keepActive`; no markup / comments choice.
* **Counts**: **0 of 1000 written, 1000 failed.**
* **Top failure reasons**: 1. `exit 0: Invalid output format. (no PDF written)` — 1000 of 1000: `textutil` has no PDF
     writer; the package reports success anyway. Platform-structural, not per document.
  2. (none other)

### Lane `docx2pdf-converter-2.1.1-linux` (ranked; the macOS lane above is kept for the record, not ranked)

The macOS path cannot write a PDF at all, and the Windows path *is* Microsoft Word (the oracle), so the
fair lane is the package's Linux path, the one non-Word engine it ships:

* **Where**: a Debian bookworm container, `linux/arm64` native, `--network none`
  (`bin/docx2pdf-converter-linux/Dockerfile`: `node:22-bookworm-slim` + `unoconv`,
  `libreoffice-writer-nogui`, Liberation 2, Carlito, Caladea, DejaVu). Image `ndb-docx2pdf-converter-linux`.
* **Versions** (`work/convert/docx2pdf-converter-2.1.1-linux/versions.txt`): unoconv 0.7-2,
  libreoffice-core-nogui 4:7.4.7-1+deb12u14, Node v22.23.5; the npm package as above, mounted read-only.
* **Command**: `docker exec <c> node -e "require(pkg).convert(src, out)"`, one document at a time (unoconv
  shares one LibreOffice listener, so jobs are forced to 1); on a timeout `pkill -9 -f 'soffice|unoconv'`
  inside the container. The corpus is mounted read-only at its own path.
* **Smoke test** (3 documents): 3 of 3 written, producer "LibreOffice 7.4".
