"""ranuts/document (v0.0.9) lanes for edition 2026-12 — see lanes_ranuts_document.md.

    uv run python results/edition_2612/lanes_ranuts_document.py convert [--limit N] [--jobs 2]
    uv run python results/edition_2612/lanes_ranuts_document.py redline-probe   # re-checks task B

ranuts/document is a local-first browser editor built on a vendored OnlyOffice build (sdkjs +
web-apps + x2t compiled to WebAssembly). It is run exactly as its users self-host it: the
published Docker image, pinned by digest (never :latest), serving the static app on 127.0.0.1.

Task A (DOCX->PDF), lane ``ranuts-document-0.0.9``: for every row of results/sets/convert_1000.csv
the runner opens the tool's own iframe host page ``/embed-demo.html`` (its ``<iframe
src="/editor?embed=1">``) in Playwright's Chromium and drives the documented iframe embed API
(docs/embed-api.md) from the parent page:

    document:open-buffer {fileName, buffer, readonly: false}  ->  document:opened
    document:save {targetExt: "PDF"}                          ->  document:saved {file}

The PDF bytes are the tool's own export (sdkjs renders its laid-out pages, the tool's x2t
WebAssembly writes the PDF). Options: the API's defaults. The API offers no markup option; the
editor's review display mode after open is read back per document (``Asc.editor.
asc_GetDisplayModeInReview()``, 0 = ``Edit`` = markup) and recorded in generate_meta.json.

Outputs (resumable: an existing PDF or a recorded failure is skipped):
    results/edition_2612/work/convert/<lane>/pdf/<stem>.pdf
    results/edition_2612/work/convert/<lane>/generate_failures.json  [{doc, stage, error}]
    results/edition_2612/work/convert/<lane>/generate_timings.json   {stem: seconds}
    results/edition_2612/work/convert/<lane>/generate_retries.json   both attempts of retried timeouts
    results/edition_2612/work/convert/<lane>/generate_meta.json      {stem: {review_display_mode}}

Task B (redline): not applicable — the build's Compare feature cannot convert the revised
document (see lanes_ranuts_document.md); ``redline-probe`` reproduces that on one pair.
"""

from __future__ import annotations

import argparse
import base64
import collections
import csv
import json
import os
import socket
import subprocess
import sys
import threading
import queue
import time
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(r'C:\ndbwin\root')  # Windows copy (scripts/winconv/lanes_ranuts_document_win.py): run from the VM's mirror
VERSION = '0.0.9'
LANE = f'ranuts-document-{VERSION}'
# ghcr.io/ranuts/document:0.0.9 (image index digest; label org.opencontainers.image.revision =
# cf4e9a7f10fd8581740f453c33c01900e94dbfdf = tag v0.0.9)
IMAGE = 'ghcr.io/ranuts/document@sha256:fd71a0a4a82d2ba0bd9338f5b0cfae3609314763d3b1d4e35e7b2e5c89c297be'
CONTAINER = f'ranuts-document-{VERSION}-bench'
CONVERT = ROOT / 'results/edition_2612/work/convert'
SET_CSV = ROOT / 'results/sets/convert_1000.csv'
PAIRS_CSV = ROOT / 'results/redlines_0929_full/set-redline_1000_pairs.csv'
# The native ARM64 Edge, not Playwright's x64 chrome-headless-shell, which runs emulated on this ARM64 VM.
# A/B of 2026-12-16 on 6 docxodus-viewer documents (out/winword/winconv/ab_browser.py): Edge 159 averaged 17 s,
# headless-shell 156 averaged 67 s; the PDFs had the same pages and text, pixels identical on 5 of 6 (0.4% on the
# sixth). NDB_CHROMIUM picks another browser.
CHROMIUM = Path(os.environ.get('NDB_CHROMIUM') or r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
# Windows on ARM runs this x64 headless shell under emulation, about 10x slower than the Mac (5-8 s a document there,
# 24-113 s here on the 10-document trial of 2026-12-15), so the VM run may raise the per-document budget; the lane
# records the value it ran with in provenance.json (env NDB_RANUTS_BUDGET_S). Default: the Mac lane's 120 s.
BUDGET_S = float(os.environ.get("NDB_RANUTS_BUDGET_S", "120"))

# Runs in the tool's own embed host page. The embed API answers each command with the same id.
EMBED_JS = r'''
async ([b64, name, targetExt, budgetMs]) => {
  const frame = document.getElementById('editorFrame');
  const pending = new Map();
  let n = 0;
  window.addEventListener('message', (e) => {
    if (e.origin !== location.origin) return;
    const {id, type, payload} = e.data || {};
    if (!id || !pending.has(id)) return;
    const p = pending.get(id); pending.delete(id);
    if (type === 'document:error') p.reject(new Error('document:error: ' + (payload && payload.message)));
    else p.resolve({type, payload});
  });
  const post = (type, payload = {}) => {
    const id = 'bench-' + (++n);
    frame.contentWindow.postMessage({id, type, payload}, location.origin);
    return new Promise((resolve, reject) => pending.set(id, {resolve, reject}));
  };
  const deadline = new Promise((_, reject) =>
    setTimeout(() => reject(new Error('Timeout: no answer within the budget')), budgetMs));
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  const t0 = performance.now();
  await Promise.race([post('document:open-buffer', {fileName: name, buffer: bytes.buffer, readonly: false}), deadline]);
  const t1 = performance.now();
  const saved = await Promise.race([post('document:save', {targetExt}), deadline]);
  const out = new Uint8Array(await saved.payload.file.arrayBuffer());
  let s = '';
  for (let i = 0; i < out.length; i += 0x8000) s += String.fromCharCode.apply(null, out.subarray(i, i + 0x8000));
  let mode = null;
  try { mode = frame.contentDocument.querySelector('iframe[name="frameEditor"]').contentWindow.Asc.editor.asc_GetDisplayModeInReview(); } catch (e) {}
  return {fileName: saved.payload.fileName, mimeType: saved.payload.mimeType, b64: btoa(s),
          open_ms: t1 - t0, save_ms: performance.now() - t1, review_display_mode: mode};
}
'''


def free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def start_container() -> tuple[str, bool]:
    """Reuse our own container if it is running, else start it. Returns (base_url, started_here)."""
    r = subprocess.run(['docker', 'port', CONTAINER, '80/tcp'], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip():
        hostport = r.stdout.strip().splitlines()[0]
        return f'http://{hostport}', False
    port = free_port()
    subprocess.run(['docker', 'run', '-d', '--rm', '--name', CONTAINER, '-p', f'127.0.0.1:{port}:80', IMAGE],
                   check=True, capture_output=True)
    base = f'http://127.0.0.1:{port}'
    for _ in range(60):
        try:
            import urllib.request
            urllib.request.urlopen(base + '/embed-demo.html', timeout=2).read(10)
            break
        except Exception:  # noqa: BLE001
            time.sleep(0.5)
    return base, True


def stop_container() -> None:
    subprocess.run(['docker', 'stop', CONTAINER], capture_output=True)


# The same bytes without Docker: /public of the image's app layer (arm64 manifest
# sha256:d06361c6cfabeadf2808bc393c02d4f338c61a348c7cb8bfdedc29af85e4c0ad, layer
# sha256:4893f734347fc912af039a3e1058d4d91d40d169c7a680d7c556ce05b67cbe48), fetched from ghcr.io by
# digest and checked, served with the headers of the image's own sws.toml.
STATIC_ROOT = ROOT / 'results/edition_2612/bin/ranuts-document-0.0.9/image/public'


def start_static() -> tuple[object, str]:
    import functools
    import http.server

    class Handler(http.server.SimpleHTTPRequestHandler):
        extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map,
                          '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm',
                          '.json': 'application/json', '.css': 'text/css', '.svg': 'image/svg+xml'}

        def log_message(self, *a):  # quiet
            pass

        def translate_path(self, path):
            fs = super().translate_path(path)
            p = Path(fs)
            # static-web-server serves /editor from editor.html (as the image does)
            if not p.exists() and Path(fs + '.html').is_file():
                return fs + '.html'
            return fs

        def guess_type(self, path):
            path = str(path)
            if '/fonts/' in path and not Path(path).suffix:
                return 'font/ttf'
            return super().guess_type(path)

        def end_headers(self):  # sws.toml: every path, plus the x2t wasm's encoding
            self.send_header('Cross-Origin-Opener-Policy', 'same-origin')
            self.send_header('Cross-Origin-Embedder-Policy', 'require-corp')
            self.send_header('Cache-Control', 'no-cache')
            if self.path.split('?')[0].endswith('/sdkjs/common/wasm/x2t/x2t.wasm.br'):
                self.send_header('Content-Encoding', 'gzip')
            super().end_headers()

    class Server(http.server.ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 256

    srv = Server(('127.0.0.1', 0), functools.partial(Handler, directory=str(STATIC_ROOT)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_address[1]}'


def open_host(page, base: str, left) -> None:
    page.goto(base + '/embed-demo.html', wait_until='load', timeout=left())
    # the demo page logs the iframe's document:ready message (sent on the editor page's load)
    page.wait_for_function("(document.getElementById('status')||{}).textContent === 'ready'", timeout=left())


def convert_one(page, base: str, docx: Path, pdf: Path) -> tuple[bool, str, float, dict]:
    t0 = time.perf_counter()
    left = lambda: max(1000, int((BUDGET_S - (time.perf_counter() - t0)) * 1000))  # noqa: E731
    console: list[str] = []
    errors: list[str] = []
    page.on('console', lambda m: console.append(f'{m.type}: {m.text}'[:400]) if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append(str(e)[:400]))
    try:
        open_host(page, base, left)
        res = page.evaluate(EMBED_JS, [base64.b64encode(docx.read_bytes()).decode(), docx.name, 'PDF', left()])
        data = base64.b64decode(res['b64'])
        if not data.startswith(b'%PDF'):
            raise RuntimeError(f'save returned {res["fileName"]} ({res["mimeType"]}, {len(data)} bytes), not a PDF')
        seconds = time.perf_counter() - t0
        if seconds > BUDGET_S:
            raise TimeoutError(f'over {BUDGET_S:.0f} s (export finished at {seconds:.0f} s)')
        part = pdf.with_suffix('.part')
        part.write_bytes(data)
        part.replace(pdf)
        return True, '', seconds, {'review_display_mode': res['review_display_mode'],
                                   'open_s': round(res['open_ms'] / 1000, 3), 'save_s': round(res['save_ms'] / 1000, 3)}
    except Exception as exc:  # one bad document never stops the lane
        detail = str(exc).splitlines()[0][:500] if str(exc) else type(exc).__name__
        if 'Timeout' in type(exc).__name__ or 'Timeout' in detail:
            detail = f'timeout after {BUDGET_S:.0f} s: {detail}'
        extras = []
        if errors:
            extras.append('pageerror=' + errors[-1])
        if console:
            extras.append('console=' + console[-1])
        if extras:
            detail += ' | ' + ' | '.join(extras)
        return False, detail[:1500], time.perf_counter() - t0, {}


def run_convert(opts) -> None:
    jobs = max(1, min(2, opts.jobs))  # never more than 2 browser pages at once (machine is shared)
    out = CONVERT / LANE
    pdf_dir = out / 'pdf'
    pdf_dir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(SET_CSV.open()))
    if opts.limit:
        rows = rows[: opts.limit]
    fail_path, time_path = out / 'generate_failures.json', out / 'generate_timings.json'
    retry_path, meta_path = out / 'generate_retries.json', out / 'generate_meta.json'
    load = lambda p, d: json.loads(p.read_text()) if p.is_file() else d  # noqa: E731
    failures: list[dict] = [] if opts.retry_failures else load(fail_path, [])
    timings: dict[str, float] = load(time_path, {})
    retries: list[dict] = load(retry_path, [])
    meta: dict[str, dict] = load(meta_path, {})
    failed = {f['doc'] for f in failures}

    todo: queue.Queue = queue.Queue()
    n_skip = 0
    for r in rows:
        if (pdf_dir / f"{r['stem']}.pdf").is_file() or r['stem'] in failed:
            n_skip += 1
            continue
        todo.put((r['stem'], ROOT / r['docx']))
    total = todo.qsize()
    print(f'[{LANE}] {len(rows)} rows, {n_skip} already done/failed, {total} to convert, {jobs} workers', flush=True)

    srv = None
    started = False
    if opts.server == 'docker':
        base, started = start_container()
        print(f'[{LANE}] {IMAGE} at {base} (started here: {started})', flush=True)
    else:
        srv, base = start_static()
        print(f'[{LANE}] {IMAGE} app layer ({STATIC_ROOT}) served at {base}', flush=True)
    lock = threading.Lock()
    blocked: collections.Counter[str] = collections.Counter()
    progress = {'done': 0, 'total': total}
    local_host = urlparse(base).hostname

    def save() -> None:
        fail_path.write_text(json.dumps(failures, indent=2))
        time_path.write_text(json.dumps(timings, indent=0))
        retry_path.write_text(json.dumps(retries, indent=2))
        meta_path.write_text(json.dumps(meta, indent=0))

    halted: list[str] = []

    def server_alive() -> bool:
        import urllib.request
        try:
            urllib.request.urlopen(base + '/embed-demo.html', timeout=5).read(10)
            return True
        except Exception:  # noqa: BLE001
            return False

    def worker(q: queue.Queue, retry: bool) -> None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = None
            while not halted:
                try:
                    item = q.get_nowait()
                except queue.Empty:
                    break
                stem, docx = item[0], item[1]
                if browser is None or not browser.is_connected():
                    browser = pw.chromium.launch(executable_path=str(CHROMIUM), headless=True)
                context = browser.new_context(accept_downloads=False)
                context.set_default_timeout(BUDGET_S * 1000)

                def route(r):
                    host = urlparse(r.request.url).hostname
                    if host in (local_host, None) or r.request.url.startswith(('data:', 'blob:')):
                        r.continue_()
                    else:
                        with lock:
                            blocked[host] += 1
                        r.abort()

                context.route('**/*', route)
                try:
                    page = context.new_page()
                    ok, err, secs, info = convert_one(page, base, docx, pdf_dir / f'{stem}.pdf')
                except Exception as exc:  # browser died mid-document
                    ok, err, secs, info = False, f'browser: {exc}'.splitlines()[0][:500], 0.0, {}
                finally:
                    try:
                        context.close()
                    except Exception:  # noqa: BLE001
                        pass
                if not ok and 'ERR_CONNECTION_REFUSED' in err and not server_alive():
                    # the container is gone (e.g. the Docker VM restarted): not the tool's failure.
                    # Record nothing for this document and stop the lane; a rerun resumes.
                    with lock:
                        halted.append(stem)
                    break
                with lock:
                    if retry:
                        first = item[2]
                        retries.append({'doc': stem, 'attempt_1': first,
                                        'attempt_2': {'ok': ok, 'error': err, 'seconds': round(secs, 3)}})
                    if ok:
                        timings[stem] = round(secs, 3)
                        meta[stem] = info
                    elif retry:
                        failures.append({'doc': stem, 'stage': 'generate', 'error': err,
                                         'attempts': [first, {'error': err, 'seconds': round(secs, 3)}]})
                    else:
                        failures.append({'doc': stem, 'stage': 'generate', 'error': err, 'seconds': round(secs, 3)})
                    progress['done'] += 1
                    d, t = progress['done'], progress['total']
                    if d % 10 == 0 or d == t:
                        save()
                    if d % 25 == 0 or d == t or not ok or retry:
                        print(f'{"retry " if retry else ""}{d}/{t} {stem} {"ok" if ok else "FAIL " + err[:200]} '
                              f'({secs:.1f}s; {len(failures)} failed)', flush=True)
            if browser is not None:
                try:
                    browser.close()
                except Exception:  # noqa: BLE001
                    pass

    def run_pass(q: queue.Queue, retry: bool) -> None:
        threads = [threading.Thread(target=worker, args=(q, retry)) for _ in range(jobs)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

    try:
        run_pass(todo, retry=False)
        if halted:
            raise SystemExit(f'[{LANE}] the container at {base} stopped answering (at {halted[0]}); '
                             'nothing was recorded for that document. Re-run to resume.')
        # one more attempt, same settings, for every timeout without a second attempt (machine load)
        if not opts.no_retry:
            stems = {r['stem'] for r in rows}
            rq: queue.Queue = queue.Queue()
            keep = []
            for f in failures:
                if f['error'].startswith('timeout') and 'attempts' not in f and f['doc'] in stems:
                    docx = ROOT / next(r['docx'] for r in rows if r['stem'] == f['doc'])
                    rq.put((f['doc'], docx, {'error': f['error'], 'seconds': f.get('seconds')}))
                else:
                    keep.append(f)
            if rq.qsize():
                with lock:
                    failures[:] = keep
                    progress.update(done=0, total=rq.qsize())
                print(f'[{LANE}] retrying {rq.qsize()} timed-out document(s) once', flush=True)
                run_pass(rq, retry=True)
    finally:
        with lock:
            save()
        if started and not opts.keep_container:
            stop_container()
        if srv is not None:
            srv.shutdown()
            srv.server_close()
    written = sum(1 for r in rows if (pdf_dir / f"{r['stem']}.pdf").is_file())
    print(f'[{LANE}] {written} of {len(rows)} PDFs present, {len(failures)} failures recorded', flush=True)
    modes = collections.Counter(str(m.get('review_display_mode')) for m in meta.values())
    print(f'[{LANE}] review display mode after open (0 = Edit/markup): {dict(modes)}', flush=True)
    if blocked:
        print(f'[{LANE}] aborted off-host requests: {dict(blocked)}', flush=True)


PROBE_JS = r'''
async ([b64, name]) => {
  const frame = document.getElementById('editorFrame');
  const pending = new Map(); let n = 0;
  window.addEventListener('message', (e) => {
    const {id, type, payload} = e.data || {};
    if (id && pending.has(id)) { const p = pending.get(id); pending.delete(id);
      type === 'document:error' ? p.reject(new Error(payload.message)) : p.resolve({type, payload}); }
  });
  const post = (type, payload = {}) => { const id = 'probe-' + (++n);
    frame.contentWindow.postMessage({id, type, payload}, location.origin);
    return new Promise((resolve, reject) => pending.set(id, {resolve, reject})); };
  const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
  await post('document:open-buffer', {fileName: name, buffer: bytes.buffer, readonly: false});
  return true;
}
'''


def run_redline_probe(opts) -> None:
    """Task B evidence: the editor's own Compare (the call its Collaboration > Compare > 'Document
    from file' button makes) on the first pair of the set, answering the file picker with Playwright."""
    from playwright.sync_api import sync_playwright

    row = next(csv.DictReader(PAIRS_CSV.open()))
    base_docx = ROOT / 'corpus/word' / f"{row['base']}.docx"
    next_docx = ROOT / 'corpus/word' / f"{row['next']}.docx"
    base, started = start_container()
    report: dict = {'pair': row['key'], 'image': IMAGE}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=str(CHROMIUM), headless=True)
            page = browser.new_page()
            console: list[str] = []
            page.on('console', lambda m: console.append(f'{m.type}: {m.text}'[:300]) if m.type == 'error' else None)
            open_host(page, base, lambda: 60000)
            page.evaluate(PROBE_JS, [base64.b64encode(base_docx.read_bytes()).decode(), base_docx.name])
            page.wait_for_function("[...document.querySelectorAll('iframe')].length > 0")
            fr = None
            for _ in range(100):
                fr = next((f for f in page.frames if '/documenteditor/' in f.url), None)
                if fr:
                    break
                page.wait_for_timeout(200)
            fr.wait_for_function('() => window.Asc && Asc.editor && Asc.editor.isDocumentLoadComplete && '
                                 'Asc.editor.isLoadFullApi && !Asc.editor.isLongAction()', timeout=60000)
            fr.evaluate("""() => { window.__ev = [];
                for (const n of ['asc_onError', 'asc_onAcceptChangesBeforeCompare', 'asc_onStartAction', 'asc_onEndAction'])
                  Asc.editor.asc_registerCallback(n, (...a) => __ev.push([n, JSON.stringify(a).slice(0, 200)])); }""")
            with page.expect_file_chooser(timeout=20000) as fci:
                # web-apps onCompareClick('file'): new AscCommonWord.ComparisonOptions, putWords(true), asc_CompareDocumentFile
                fr.evaluate('() => { const o = new AscCommonWord.ComparisonOptions(); o.putWords(true);'
                            ' setTimeout(() => Asc.editor.asc_CompareDocumentFile(o), 1); }')
            fci.value.set_files(str(next_docx))
            page.wait_for_timeout(15000)
            report['editor_events'] = fr.evaluate('() => __ev')
            report['has_revisions_after_compare'] = fr.evaluate('() => Asc.editor.asc_HaveRevisionsChanges()')
            report['console_errors'] = console[-6:]
            browser.close()
    finally:
        if started and not opts.keep_container:
            stop_container()
    print(json.dumps(report, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('task', choices=['convert', 'redline-probe'])
    ap.add_argument('--limit', type=int, default=0, help='first N rows of the set (smoke test)')
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--retry-failures', action='store_true', help='do not skip recorded failures')
    ap.add_argument('--no-retry', action='store_true', help='skip the end-of-lane retry of timeouts')
    ap.add_argument('--keep-container', action='store_true', help='leave the Docker container running')
    ap.add_argument('--server', choices=['static', 'docker'], default='static',
                    help="static: the image's app layer served locally with its sws.toml headers (default); "
                         'docker: the image itself')
    opts = ap.parse_args()
    if opts.task == 'convert':
        run_convert(opts)
    else:
        run_redline_probe(opts)


if __name__ == '__main__':
    sys.exit(main())
