"""MR Office lanes (edition 2026-12): DOCX->PDF and base+next->redline through MR Office's own engine.

    uv run python results/edition_2612/lanes_mroffice.py convert [--limit 5]
    uv run python results/edition_2612/lanes_mroffice.py redline [--limit 5]
    uv run python results/edition_2612/lanes_mroffice.py verify convert|redline

Why the hosted API (see lanes_mroffice.md): the open-source repository XinaTian/MROffice (v0.1.10,
77a57b8c) has no Word reader or writer (packages/docs/src/index.tsx refuses .docx) and no compare;
MR Office reads, prints and compares Word files only in its closed engine, reachable without a GUI
only as the documented embed API (POST /api/v1/embed/convert, POST /api/v1/embed/compare). That API
needs an MR Office account's embed-app secret key (mro_sk_...) in MROFFICE_SECRET_KEY, and it
uploads every document to mroffice.ai: running this is the owner's decision, so without the key
the runner writes nothing and exits 2. The Free plan allows 50 jobs a month, 10 a minute and 2 at
once (embed.md "Limits and billing"); a full lane is 1000 jobs, so it needs a paid plan.

Options: convert asks for markup (options.revisions "preserve": the API's PDF otherwise accepts
tracked changes; it documents no comments option). Compare uses the API's defaults.
One job per item, at most --jobs (default 2) at once, at most --per-minute (default 10) submitted a
minute, a 120 s budget per item (submit, wait/poll, download); every timed-out item gets one more
attempt at the end of the lane. Resumable: existing outputs are kept, recorded failures are not
retried (except timeouts) unless --retry-failures.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LANE = 'mroffice-0.1.10'
API = os.environ.get('MROFFICE_API_URL', 'https://mroffice.ai').rstrip('/') + '/api/v1/embed'
ROOT = Path(__file__).resolve().parents[2]
TIMEOUT = 120.0


class Fatal(Exception):
    """Stops the lane (bad key, monthly quota reached)."""


class ItemTimeout(Exception):
    pass


def items(mode: str) -> tuple[Path, list[tuple[str, dict, Path]]]:
    if mode == 'redline':
        out_dir = ROOT / 'results/redlines_0929_full' / LANE / 'docx'
        rows = csv.DictReader(open(ROOT / 'results/redlines_0929_full/set-redline_1000_pairs.csv'))
        return out_dir, [(r['key'], {'base': ROOT / 'corpus/word' / f'{r["base"]}.docx',
                                     'next': ROOT / 'corpus/word' / f'{r["next"]}.docx'},
                          out_dir / f'{r["key"]}_{LANE}.docx') for r in rows]
    out_dir = ROOT / 'results/edition_2612/work/convert' / LANE / 'pdf'
    rows = csv.DictReader(open(ROOT / 'results/sets/convert_1000.csv'))
    return out_dir, [(r['stem'], {'input': ROOT / r['docx']}, out_dir / f'{r["stem"]}.pdf') for r in rows]


class Client:
    def __init__(self, key: str, per_minute: float) -> None:
        self.key = key
        self.gap = 60.0 / per_minute
        self.lock = threading.Lock()
        self.next_submit = 0.0

    def _req(self, method: str, url: str, body: dict | None, deadline: float, headers: dict | None = None):
        left = deadline - time.monotonic()
        if left <= 0:
            raise ItemTimeout()
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            'Authorization': f'Bearer {self.key}', **({'Content-Type': 'application/json'} if data else {}),
            **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=left) as r:
                return r.status, dict(r.headers), r.read()
        except urllib.error.HTTPError as e:
            return e.code, dict(e.headers), e.read()
        except TimeoutError as e:
            raise ItemTimeout() from e
        except urllib.error.URLError as e:
            if isinstance(e.reason, TimeoutError):
                raise ItemTimeout() from e
            raise

    def run_job(self, path: str, body: dict, idem: str) -> bytes:
        """Submit (waiting out rate limits before the item's clock starts), poll, download."""
        while True:
            with self.lock:  # at most --per-minute submissions a minute
                wait = self.next_submit - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                self.next_submit = time.monotonic() + self.gap
            deadline = time.monotonic() + TIMEOUT
            status, headers, raw = self._req('POST', f'{API}/{path}', body, deadline, {'Idempotency-Key': idem})
            if status == 429:
                code = _code(raw)
                if code == 'embed_monthly_conversions_reached':
                    raise Fatal(f'429 {code}: the plan has no jobs left this month')
                time.sleep(float(headers.get('Retry-After') or 10))
                continue
            break
        if status in (401, 403):
            raise Fatal(f'{status} {_code(raw)}: the key is refused')
        if status not in (200, 202):
            raise RuntimeError(f'{status} {_code(raw)}: {_message(raw)}')
        job = json.loads(raw)
        while job.get('status') in ('queued', 'running'):
            time.sleep(min(2.0, max(0.0, deadline - time.monotonic())))
            status, _, raw = self._req('GET', f'{API}/jobs/{job["id"]}', None, deadline)
            if status != 200:
                raise RuntimeError(f'poll {status} {_code(raw)}: {_message(raw)}')
            job = json.loads(raw)
        if job.get('status') != 'succeeded':
            err = job.get('error') or {}
            raise RuntimeError(f'job {job.get("status")}: {err.get("code")}: {err.get("message")}')
        status, _, content = self._req('GET', f'{API}/jobs/{job["id"]}/content', None, deadline)
        if status != 200 or not content:
            raise RuntimeError(f'download {status} {_code(content)}')
        return content


def _code(raw: bytes) -> str:
    try:
        err = json.loads(raw).get('error')
        return err.get('code', '') if isinstance(err, dict) else str(err or '')
    except Exception:
        return ''


def _message(raw: bytes) -> str:
    try:
        err = json.loads(raw).get('error')
        return (err.get('message', '') if isinstance(err, dict) else str(err or ''))[:400]
    except Exception:
        return raw[:200].decode('utf-8', 'replace')


def b64file(p: Path) -> dict:
    return {'data_base64': base64.b64encode(p.read_bytes()).decode(), 'name': p.name}


def generate(mode: str, opts: argparse.Namespace) -> int:
    key = os.environ.get('MROFFICE_SECRET_KEY', '')
    if not key:
        print('MROFFICE_SECRET_KEY is not set: MR Office converts and compares Word files only on its hosted '
              'embed API (see lanes_mroffice.md). Nothing written.', file=sys.stderr)
        return 2
    out_dir, todo = items(mode)
    if opts.limit:
        todo = todo[:opts.limit]
    out_dir.mkdir(parents=True, exist_ok=True)
    fpath, tpath, rpath = (out_dir.parent / n for n in
                           ('generate_failures.json', 'generate_timings.json', 'generate_retries.json'))
    old_fail = {f['doc']: f for f in json.loads(fpath.read_text())} if fpath.is_file() else {}
    timings = json.loads(tpath.read_text()) if tpath.is_file() else {}
    retries = json.loads(rpath.read_text()) if rpath.is_file() else []
    keep = {d: f for d, f in old_fail.items()
            if not opts.retry_failures and not f['error'].startswith('timeout')}
    todo = [t for t in todo if not (t[2].is_file() and t[2].stat().st_size > 0) and t[0] not in keep]
    client = Client(key, opts.per_minute)
    failures: dict[str, dict] = {}
    stop = threading.Event()

    def one(item: tuple[str, dict, Path], attempt: int) -> None:
        doc, src, out = item
        if stop.is_set():
            return
        idem = hashlib.sha256(f'{LANE}:{mode}:{doc}:{attempt}'.encode()).hexdigest()[:64]
        if mode == 'convert':
            path, body = 'convert', {'file': b64file(src['input']), 'output_format': 'pdf',
                                     'options': {'revisions': 'preserve'}}
        else:
            path, body = 'compare', {'original': b64file(src['base']), 'revised': b64file(src['next']),
                                     'output_format': 'docx'}
        t0 = time.monotonic()
        try:
            content = client.run_job(path, body, idem)
        except Fatal as e:
            stop.set()
            print(f'stopping: {e}', file=sys.stderr)
            return
        except ItemTimeout:
            failures[doc] = {'doc': doc, 'stage': 'generate', 'error': f'timeout after {TIMEOUT:.0f} s'}
            return
        except Exception as e:  # the tool's refusal or error, kept as it came
            failures[doc] = {'doc': doc, 'stage': 'generate', 'error': f'{type(e).__name__}: {e}'[:600]}
            return
        part = out.with_suffix(out.suffix + '.part')
        part.write_bytes(content)
        part.replace(out)
        timings[doc] = round(time.monotonic() - t0, 3)
        failures.pop(doc, None)

    with ThreadPoolExecutor(min(opts.jobs, 4)) as pool:
        for i, _ in enumerate(pool.map(lambda t: one(t, 1), todo), 1):
            if i % 50 == 0:
                print(f'{i}/{len(todo)}, {len(failures)} failed', flush=True)
    timed_out = [t for t in todo if t[0] in failures and failures[t[0]]['error'].startswith('timeout')]
    if timed_out and not opts.no_retry and not stop.is_set():
        first = {t[0]: failures[t[0]] for t in timed_out}
        with ThreadPoolExecutor(min(opts.jobs, 4)) as pool:
            list(pool.map(lambda t: one(t, 2), timed_out))
        for doc, f1 in first.items():
            second = failures.get(doc)
            retries.append({'doc': doc, 'attempt_1': f1['error'], 'attempt_2': second['error'] if second else 'ok'})
            if second:
                second['attempts'] = [f1['error'], second['error']]
    merged = {**keep, **failures}
    fpath.write_text(json.dumps(list(merged.values()), indent=2))
    tpath.write_text(json.dumps(timings))
    rpath.write_text(json.dumps(retries, indent=2))
    written = sum(1 for _, _, o in items(mode)[1] if o.is_file())
    print(f'[{LANE} {mode}] {written} outputs on disk, {len(merged)} failed{" (stopped early)" if stop.is_set() else ""}')
    return 1 if stop.is_set() else 0


def verify(mode: str) -> int:
    """Smoke check: PDFs open in PyMuPDF with text; redlines hold w:ins / w:del."""
    import zipfile
    out_dir, todo = items(mode)
    bad = ok = 0
    for doc, _, out in todo:
        if not out.is_file():
            continue
        try:
            if mode == 'convert':
                import fitz
                with fitz.open(out) as pdf:
                    good = pdf.page_count > 0 and any(p.get_text().strip() for p in pdf)
            else:
                xml = zipfile.ZipFile(out).read('word/document.xml')
                good = b'<w:ins ' in xml or b'<w:del ' in xml
        except Exception as e:
            good = False
            print(f'{doc}: {e}')
        ok += good
        bad += not good
        if not good:
            print(f'FAIL {doc}')
    print(f'{ok} ok, {bad} bad')
    return 1 if bad else 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['convert', 'redline', 'verify'])
    ap.add_argument('what', nargs='?', choices=['convert', 'redline'])
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--jobs', type=int, default=2, help='jobs at once (the Free plan allows 2; capped at 4)')
    ap.add_argument('--per-minute', type=float, default=10, help='submissions a minute (Free plan: 10)')
    ap.add_argument('--no-retry', action='store_true')
    ap.add_argument('--retry-failures', action='store_true')
    opts = ap.parse_args()
    if opts.mode == 'verify':
        return verify(opts.what or 'convert')
    return generate(opts.mode, opts)


if __name__ == '__main__':
    sys.exit(main())
