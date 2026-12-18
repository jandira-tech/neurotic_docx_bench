"""Browser-editor DOCX→PDF lanes for edition 2026-12 (results/edition_2612/editors/README.md).

    uv run python results/edition_2612/editors/run_editor_lane.py <lane> [--limit N] [--jobs 2]

Each lane is a web editor/viewer (pinned npm package, built into
results/edition_2612/editors/<lane>/dist by Vite) opened in Playwright's Chromium. For every
DOCX of results/sets/convert_1000.csv the runner does what the bench's
``neurotic_docx_bench.render.playwright.PlaywrightRenderer._render_one`` does: open the
harness → upload through ``#fileInput`` → wait for the harness's ready flag **or** its error
flag → blank-content check → ``page.pdf(print_background=True)``. Two deliberate differences,
both recorded in the README: ``prefer_css_page_size=True`` (the harness gives every laid-out
page box a named @page of its own size, so A4/landscape/mixed documents are not squeezed onto
Letter paper), and a hard 120 s budget per document (timeout or error = failure, never retried
with other settings). Requests to any host other than the harness server are aborted (the lane
is hermetic; the count of aborted requests is logged).

Outputs (resumable: an existing PDF or a recorded failure is skipped):
    results/edition_2612/work/convert/<lane>/src/<stem>.docx   (symlinks to the corpus)
    results/edition_2612/work/convert/<lane>/pdf/<stem>.pdf
    results/edition_2612/work/convert/<lane>/generate_failures.json  [{doc, stage, error}]
    results/edition_2612/work/convert/<lane>/generate_timings.json   {stem: seconds}
"""

from __future__ import annotations

import argparse
import collections
import csv
import functools
import http.server
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(r'C:\ndbwin\root')
EDITORS = ROOT / 'results/edition_2612/editors'
CONVERT = ROOT / 'results/edition_2612/work/convert'
SET_CSV = ROOT / 'results/sets/convert_1000.csv'
# Playwright 1.64.1's Chromium build (the repo's node_modules); the venv's Python playwright
# (1.61) drives it through executable_path.
# The native ARM64 Edge, not Playwright's x64 chrome-headless-shell, which runs emulated on this ARM64 VM.
# A/B of 2026-12-16 on 6 docxodus-viewer documents (out/winword/winconv/ab_browser.py): Edge 159 averaged 17 s,
# headless-shell 156 averaged 67 s; the PDFs had the same pages and text, pixels identical on 5 of 6 (0.4% on the
# sixth). NDB_CHROMIUM picks another browser.
CHROMIUM = Path(os.environ.get('NDB_CHROMIUM') or r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe')
BUDGET_S = 120.0
# The end-of-lane retry of a timed-out document gets a longer budget (default 600 s), one page at a time: on the
# shared ARM VM a document the Mac renders in under 45 s can pass 120 s under load (2026-12-17, docxodus-viewer).
RETRY_BUDGET_S = float(os.environ.get('NDB_RETRY_BUDGET_S', '600'))

# `query` selects the harness variant: `variant=markup` shows tracked changes + comments as markup
# (Word's oracle is All Markup); the `-default` lanes keep the editor's own viewing defaults.
_DX_PAGE = '#pagination-container > .page-box[data-page-number]'
LANES = {
    'superdoc-editor-2.37.0': {'dir': 'superdoc-editor-2.37.0', 'page_selector': '.superdoc-page',
                               'query': 'variant=markup'},
    'superdoc-editor-2.37.0-default': {'dir': 'superdoc-editor-2.37.0', 'page_selector': '.superdoc-page',
                                       'query': ''},
    'folio-react-0.42.8': {'dir': 'folio-react-0.42.8', 'page_selector': '.layout-page', 'query': ''},
    'docxodus-viewer-0.8.0': {'dir': 'docxodus-viewer-0.8.0', 'page_selector': _DX_PAGE, 'query': 'variant=markup'},
    'docxodus-viewer-0.8.0-default': {'dir': 'docxodus-viewer-0.8.0', 'page_selector': _DX_PAGE, 'query': ''},
    'docx-preview-0.4.1': {'dir': 'docx-preview-0.4.1', 'page_selector': 'section.docx', 'query': ''},
}
READY_JS = 'window.__editorReady === true'
ERROR_JS = 'window.__editorError'
CONTENT_JS = 'window.__editorHasContent === true'

MIME = {'.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript',
        '.css': 'text/css', '.json': 'application/json', '.wasm': 'application/wasm',
        '.woff2': 'font/woff2', '.woff': 'font/woff', '.ttf': 'font/ttf', '.otf': 'font/otf',
        '.svg': 'image/svg+xml', '.png': 'image/png', '.map': 'application/json',
        '.dat': 'application/octet-stream', '.dll': 'application/octet-stream',
        '.pdb': 'application/octet-stream', '.blat': 'application/octet-stream'}


class _Server(http.server.ThreadingHTTPServer):
    request_queue_size = 256  # 4 pages fetching ~100 runtime files at once
    daemon_threads = True


class _Handler(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, **MIME}

    def log_message(self, *args: object) -> None:  # quiet
        pass

    def end_headers(self) -> None:
        self.send_header('Cache-Control', 'no-store')
        super().end_headers()


def start_server(dist: Path) -> tuple[_Server, str]:
    handler = functools.partial(_Handler, directory=str(dist))
    srv = _Server(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{srv.server_address[1]}/index.html'


def render_one(page, url: str, docx: Path, pdf: Path, page_selector: str) -> tuple[bool, str, float]:
    """PlaywrightRenderer._render_one's sequence, with the 120 s budget and CSS page sizes."""
    t0 = time.perf_counter()
    left = lambda: max(1000, int((BUDGET_S - (time.perf_counter() - t0)) * 1000))  # noqa: E731
    console: list[str] = []
    errors: list[str] = []
    page.on('console', lambda m: console.append(f'{m.type}: {m.text}'[:400]) if m.type in ('error', 'warning') else None)
    page.on('pageerror', lambda e: errors.append(str(e)[:400]))
    try:
        page.goto(url, wait_until='load', timeout=left())
        page.set_input_files('#fileInput', str(docx), timeout=left())
        tag = page.wait_for_function(
            f"() => {{ const e = ({ERROR_JS}); if (e) return 'error'; if ({READY_JS}) return 'ready'; return false; }}",
            timeout=left(),
        ).json_value()
        if tag == 'error':
            raise RuntimeError(f"viewer error: {page.evaluate(f'String({ERROR_JS} || \"\")') or 'unknown'}")
        if not page.evaluate(CONTENT_JS):
            raise RuntimeError('blank render: page chrome present but no text/media content')
        if time.perf_counter() - t0 > BUDGET_S:
            raise TimeoutError(f'over {BUDGET_S:.0f} s before printing')
        part = pdf.with_suffix('.part')
        page.pdf(path=str(part), print_background=True, prefer_css_page_size=True)
        seconds = time.perf_counter() - t0
        if seconds > BUDGET_S:
            part.unlink(missing_ok=True)
            raise TimeoutError(f'over {BUDGET_S:.0f} s (printing finished at {seconds:.0f} s)')
        part.replace(pdf)
        return True, '', seconds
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
        return False, detail, time.perf_counter() - t0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('lane', choices=sorted(LANES))
    ap.add_argument('--limit', type=int, default=0, help='first N rows of the set (smoke test)')
    ap.add_argument('--jobs', type=int, default=2)
    ap.add_argument('--rebuild', action='store_true', help='rebuild the harness (vite build)')
    ap.add_argument('--retry-failures', action='store_true', help='do not skip recorded failures')
    ap.add_argument('--no-retry', action='store_true', help='skip the end-of-lane retry of timeouts')
    ap.add_argument('--headed', action='store_true')
    opts = ap.parse_args()
    jobs = max(1, min(2, opts.jobs))  # never more than 2 browser pages at once (machine is shared)
    cfg = LANES[opts.lane]
    lane_dir = EDITORS / cfg['dir']
    dist = lane_dir / 'dist'
    if opts.rebuild or not (dist / 'index.html').is_file():
        subprocess.run(['npx', 'vite', 'build', '--logLevel', 'warn'], cwd=lane_dir, check=True)

    out = CONVERT / opts.lane
    src_dir, pdf_dir = out / 'src', out / 'pdf'
    src_dir.mkdir(parents=True, exist_ok=True)
    pdf_dir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(SET_CSV.open()))
    if opts.limit:
        rows = rows[: opts.limit]
    fail_path, time_path = out / 'generate_failures.json', out / 'generate_timings.json'
    failures: list[dict] = json.loads(fail_path.read_text()) if fail_path.is_file() else []
    timings: dict[str, float] = json.loads(time_path.read_text()) if time_path.is_file() else {}
    if opts.retry_failures:
        failures = []
    failed = {f['doc'] for f in failures}

    todo: queue.Queue[tuple[str, Path]] = queue.Queue()
    n_skip = 0
    for r in rows:
        stem = r['stem']
        link = src_dir / f'{stem}.docx'
        target = (ROOT / r['docx']).resolve()
        if not link.is_file():  # Windows: a copy, not a symlink (symlinks need a privilege here)
            import shutil
            shutil.copyfile(target, link)
        if (pdf_dir / f'{stem}.pdf').is_file() or stem in failed:
            n_skip += 1
            continue
        todo.put((stem, link))
    total = todo.qsize()  # (timeouts recorded without a second attempt are retried at the end)
    print(f'[{opts.lane}] {len(rows)} rows, {n_skip} already done/failed, {total} to render, {jobs} workers',
          flush=True)

    lock = threading.Lock()
    blocked: collections.Counter[str] = collections.Counter()
    retry_path = out / 'generate_retries.json'
    retries: list[dict] = json.loads(retry_path.read_text()) if retry_path.is_file() else []
    progress = {'done': 0, 'total': total}

    def save() -> None:
        fail_path.write_text(json.dumps(failures, indent=2))
        time_path.write_text(json.dumps(timings, indent=0))
        retry_path.write_text(json.dumps(retries, indent=2))

    srv, url = start_server(dist)
    if cfg['query']:
        url += '?' + cfg['query']
    print(f'[{opts.lane}] serving {dist} at {url}; browser {CHROMIUM}', flush=True)

    def worker(q: queue.Queue, retry: bool) -> None:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as pw:
            browser = None
            while True:
                try:
                    item = q.get_nowait()
                except queue.Empty:
                    break
                stem, docx = item[0], item[1]
                if browser is None or not browser.is_connected():
                    # x64 Chromium runs emulated on this ARM VM: a launch has taken over 180 s under load, and an
                    # exception here used to end the worker, leaving its queued documents with neither a PDF nor a
                    # failure record (docxodus-viewer-0.8.0's trial, 2026-12-15). Three tries of up to 600 s each;
                    # after that the document is recorded as failed and the next one tries again.
                    browser, launch_err = None, ''
                    for _attempt in range(3):
                        try:
                            browser = pw.chromium.launch(executable_path=str(CHROMIUM), headless=not opts.headed,
                                                         timeout=600_000)
                            break
                        except Exception as exc:  # noqa: BLE001
                            launch_err = f'{exc}'.splitlines()[0][:300]
                    if browser is None:
                        with lock:
                            failures.append({'doc': stem, 'stage': 'generate',
                                             'error': f'browser launch failed 3 times: {launch_err}'})
                            save()
                        continue
                context = browser.new_context()
                context.set_default_timeout(BUDGET_S * 1000)

                def route(r, _ctx=context):
                    host = urlparse(r.request.url).hostname
                    if host in ('127.0.0.1', None) or r.request.url.startswith(('data:', 'blob:')):
                        r.continue_()
                    else:
                        with lock:
                            blocked[host] += 1
                        r.abort()

                context.route('**/*', route)
                try:
                    page = context.new_page()
                    ok, err, secs = render_one(page, url, docx, pdf_dir / f'{stem}.pdf', cfg['page_selector'])
                except Exception as exc:  # browser died mid-document
                    ok, err, secs = False, f'browser: {exc}'.splitlines()[0][:500], 0.0
                finally:
                    try:
                        context.close()
                    except Exception:  # noqa: BLE001
                        pass
                with lock:
                    if retry:
                        first = item[2]
                        retries.append({'doc': stem, 'attempt_1': first,
                                        'attempt_2': {'ok': ok, 'error': err, 'seconds': round(secs, 3)}})
                    if ok:
                        timings[stem] = round(secs, 3)
                    elif retry:
                        failures.append({'doc': stem, 'stage': 'generate', 'error': err,
                                         'attempts': [first, {'error': err, 'seconds': round(secs, 3)}]})
                    else:
                        failures.append({'doc': stem, 'stage': 'generate', 'error': err,
                                         'seconds': round(secs, 3)})
                    progress['done'] += 1
                    d, t = progress['done'], progress['total']
                    if d % 10 == 0 or d == t:
                        save()
                    if d % 25 == 0 or d == t or not ok or retry:
                        tag = 'retry ' if retry else ''
                        print(f'{tag}{d}/{t} {stem} {"ok" if ok else "FAIL " + err[:200]} '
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
        # A timeout may be the machine's load, not the editor: every timed-out document that has
        # not had its second attempt gets exactly one more, same settings, at the end of the lane.
        # Both attempts are recorded (generate_retries.json, and `attempts` on a final failure).
        if not opts.no_retry:
            rq: queue.Queue = queue.Queue()
            keep = []
            for f in failures:
                if f['error'].startswith('timeout') and 'attempts' not in f and f['doc'] in {r['stem'] for r in rows}:
                    rq.put((f['doc'], src_dir / f"{f['doc']}.docx",
                            {'error': f['error'], 'seconds': f.get('seconds')}))
                else:
                    keep.append(f)
            if rq.qsize():
                with lock:
                    failures[:] = keep
                    progress.update(done=0, total=rq.qsize())
                global BUDGET_S
                BUDGET_S = RETRY_BUDGET_S
                print(f'[{opts.lane}] retrying {rq.qsize()} timed-out document(s) once, {BUDGET_S:.0f} s each, one page at a time',
                      flush=True)
                threads = [threading.Thread(target=worker, args=(rq, True))]
                for t in threads:
                    t.start()
                for t in threads:
                    t.join()
    finally:
        with lock:
            save()
        srv.shutdown()
        srv.server_close()
    written = sum(1 for r in rows if (pdf_dir / f"{r['stem']}.pdf").is_file())
    print(f'[{opts.lane}] {written} of {len(rows)} PDFs present, {len(failures)} failures recorded', flush=True)
    if blocked:
        print(f'[{opts.lane}] aborted off-host requests: {dict(blocked)}', flush=True)


if __name__ == '__main__':
    sys.exit(main())
