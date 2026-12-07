"""Two GitHub DOCX->PDF converters on convert_1000, as published (notes: lanes_docx2pdf_tools.md).

    uv run python results/edition_2612/lanes_docx2pdf_tools.py install            # pins, under bin/
    uv run python results/edition_2612/lanes_docx2pdf_tools.py run <lane> [--limit 5] [--jobs 2]
    uv run python results/edition_2612/lanes_docx2pdf_tools.py check <lane> [--limit 5]  # PyMuPDF text check

Lanes
* ``moalhaddar-docx-to-pdf-b532f3a``: moalhaddar/docx-to-pdf (no releases; master b532f3a, Cargo
  3.0.0), the HTTP service as published on Docker Hub (``moalhaddar/docx-to-pdf:3.0.0-15`` = ``latest``,
  built by the repo's workflow run #15 from b532f3a; pinned by digest). POST ``/pdf`` with the
  ``document`` field, as the README's cURL sample; service defaults except ``pool.size=4``.
  The engine is LibreOffice 7.4.7 (Debian bookworm) through LibreOfficeKit, inside the image.
* ``docx2pdf-converter-2.1.1``: npm ``docx2pdf-converter`` 2.1.1 (newest on npm), the README's
  library call ``convert(input, output)``; on macOS that runs the package's ``convert.sh``.
* ``docx2pdf-converter-2.1.1-linux``: the same npm package and call on Linux, where it runs ``unoconv -f pdf``
  (LibreOffice through UNO): a Debian bookworm container (``bin/docx2pdf-converter-linux/Dockerfile``, arm64,
  Debian's unoconv and LibreOffice, Liberation/Carlito/Caladea/DejaVu fonts), the package mounted read-only. One
  long-lived container, one ``docker exec node -e convert(...)`` per document, one at a time (unoconv's listener).

Per item: one request / one process, at most ``--jobs`` (default 2; the first full pass used 4) at a time, ``--timeout`` 120 s; at the
end one retry for timeouts only (client timeouts and the service's own 504 deadline). Resumable:
existing PDFs are kept, recorded refusals are not re-run, interrupted items are.
Outputs: ``results/edition_2612/work/convert/<lane>/pdf/<stem>.pdf``, ``generate_failures.json``
([{doc, stage, error}]) and ``generate_timings.json`` ({stem: seconds}) beside ``pdf/``.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E = ROOT / 'results/edition_2612'
BIN = E / 'bin'

MOAL_LANE = 'moalhaddar-docx-to-pdf-b532f3a'
MOAL_IMAGE = 'moalhaddar/docx-to-pdf@sha256:279d0b47c4b3189c634e104907481b8dd57be067333404ffdbb793e8c8570ca9'
MOAL_CONTAINER = 'ndb-moalhaddar-docx-to-pdf'
MOAL_PORT = 18080

D2P_LANE = 'docx2pdf-converter-2.1.1'
D2P_DIR = BIN / 'docx2pdf-converter-2.1.1'
D2P_INTEGRITY = 'sha512-XUxY4D6HGuWVdOXuEygko1TyA1y2vejqY6iv7KrKT2St99UxreokeP/ic70XcGQuZRXTwWo5GY0haiq9HCHU4Q=='
# the README's library call; keepActive left at its default (false)
D2PL_LANE = 'docx2pdf-converter-2.1.1-linux'
D2PL_IMAGE = 'ndb-docx2pdf-converter-linux'
D2PL_CONTAINER = 'ndb-docx2pdf-converter-linux'
D2PL_STAGE = E / 'work/convert' / D2PL_LANE / 'stage'
D2P_JS = ("const c=require(process.argv[1]);"
          "c.convert(process.argv[2], process.argv[3]);")

TIMEOUT_RE = re.compile(r'timeout|timed out|HTTP 504', re.I)


def sh(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


# ---------------------------------------------------------------- install

def install() -> None:
    # docx2pdf-converter: npm 2.1.1, no install scripts run (it has none; adm-zip has none either)
    D2P_DIR.mkdir(parents=True, exist_ok=True)
    if not (D2P_DIR / 'package.json').exists():
        sh(['npm', 'init', '-y'], cwd=D2P_DIR)
    p = sh(['npm', 'install', '--ignore-scripts', '--no-audit', '--no-fund', '--save-exact',
            'docx2pdf-converter@2.1.1'], cwd=D2P_DIR)
    print(p.stdout.strip(), p.stderr.strip())
    lock = json.loads((D2P_DIR / 'package-lock.json').read_text())
    got = lock['packages']['node_modules/docx2pdf-converter']
    assert got['version'] == '2.1.1' and got['integrity'] == D2P_INTEGRITY, got
    print('docx2pdf-converter', got['version'], 'integrity ok')
    # moalhaddar/docx-to-pdf: the published image, by digest (linux/amd64 only; runs under Rosetta)
    p = sh(['docker', 'pull', '--platform', 'linux/amd64', MOAL_IMAGE])
    print(p.stdout.strip().splitlines()[-1:] or p.stderr)


# ---------------------------------------------------------------- moalhaddar service

def moal_running() -> bool:
    p = sh(['docker', 'inspect', '-f', '{{.State.Running}}', MOAL_CONTAINER])
    return p.returncode == 0 and p.stdout.strip() == 'true'


def moal_healthy() -> bool:
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{MOAL_PORT}/health', timeout=5) as r:
            return r.status == 200
    except Exception:
        return False


def moal_start(pool: int) -> None:
    if not moal_running():
        sh(['docker', 'rm', '-f', MOAL_CONTAINER])
        # the README's docker run (read-only root, no caps, bounded /tmp), pool.size=<jobs>,
        # bound to localhost only; /tmp is larger than the README's 512m for 4 workers
        cmd = ['docker', 'run', '-d', '--name', MOAL_CONTAINER, '--platform', 'linux/amd64',
               '--read-only', '--cap-drop=ALL', '--security-opt=no-new-privileges',
               '--tmpfs', '/tmp:rw,nosuid,nodev,noexec,size=2g,mode=1777',
               '-p', f'127.0.0.1:{MOAL_PORT}:8080', '-e', f'pool.size={pool}', MOAL_IMAGE]
        p = sh(cmd)
        if p.returncode:
            sys.exit(f'docker run failed: {p.stderr}')
    for _ in range(180):
        if moal_healthy():
            return
        time.sleep(1)
    sys.exit('docx-to-pdf service did not become healthy:\n' + sh(['docker', 'logs', '--tail', '40', MOAL_CONTAINER]).stderr)


def moal_stop() -> None:
    sh(['docker', 'stop', '-t', '10', MOAL_CONTAINER])
    sh(['docker', 'rm', '-f', MOAL_CONTAINER])


def moal_one(src: Path, part: Path, timeout: float) -> str | None:
    """POST the document as the README's cURL does; None on success, else the error."""
    boundary = uuid.uuid4().hex
    body = (f'--{boundary}\r\nContent-Disposition: form-data; name="document"; filename="{src.name}"\r\n'
            'Content-Type: application/vnd.openxmlformats-officedocument.wordprocessingml.document\r\n\r\n'
            ).encode() + src.read_bytes() + f'\r\n--{boundary}--\r\n'.encode()
    req = urllib.request.Request(f'http://127.0.0.1:{MOAL_PORT}/pdf', data=body, method='POST',
                                 headers={'Content-Type': f'multipart/form-data; boundary={boundary}'})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            data = r.read()
    except urllib.error.HTTPError as e:
        text = e.read().decode('utf-8', 'replace')[:400]
        return f'HTTP {e.code}: {text}'
    except TimeoutError:
        return f'timeout after {timeout:.0f} s'
    except urllib.error.URLError as e:
        if isinstance(e.reason, TimeoutError) or 'timed out' in str(e.reason):
            return f'timeout after {timeout:.0f} s'
        return f'connection error: {e.reason}'
    except Exception as e:  # connection reset while a worker died, and so on
        return f'{type(e).__name__}: {e}'
    if not data.startswith(b'%PDF'):
        return f'not a PDF ({len(data)} bytes): {data[:120]!r}'
    part.write_bytes(data)
    return None


# ---------------------------------------------------------------- docx2pdf-converter

def d2p_one(src: Path, part: Path, timeout: float) -> str | None:
    pkg = str(D2P_DIR / 'node_modules/docx2pdf-converter')
    try:
        p = subprocess.run(['node', '-e', D2P_JS, pkg, str(src), str(part)], capture_output=True,
                           text=True, timeout=timeout, stdin=subprocess.DEVNULL, cwd=part.parent)
    except subprocess.TimeoutExpired:
        return f'timeout after {timeout:.0f} s'
    if p.returncode == 0 and part.is_file() and part.stat().st_size > 0:
        return None
    msg = ' '.join((p.stderr or p.stdout or '').strip().splitlines()[-3:])[:600]
    return f'exit {p.returncode}: {msg or "no output"}' + ('' if p.returncode else ' (no PDF written)')


def d2pl_start() -> None:
    sh(['docker', 'rm', '-f', D2PL_CONTAINER])
    D2PL_STAGE.mkdir(parents=True, exist_ok=True)
    corpus = str(ROOT / 'corpus')
    r = sh(['docker', 'run', '-d', '--name', D2PL_CONTAINER, '--platform', 'linux/arm64', '--network', 'none',
            '-v', f'{corpus}:{corpus}:ro', '-v', f'{D2P_DIR}:/pkg:ro', '-v', f'{D2PL_STAGE}:/out',
            D2PL_IMAGE, 'sleep', 'infinity'])
    if r.returncode:
        sys.exit(f'docker run failed: {r.stderr}')
    lo = sh(['docker', 'exec', D2PL_CONTAINER, 'sh', '-c',
             'unoconv --version | head -3; dpkg-query -W libreoffice-core-nogui unoconv; node --version'])
    (D2PL_STAGE.parent / 'versions.txt').write_text(lo.stdout + lo.stderr)
    print(lo.stdout.strip())


def d2pl_one(src: Path, part: Path, timeout: float) -> str | None:
    name = f'{uuid.uuid4().hex}.pdf'
    try:
        p = subprocess.run(['docker', 'exec', D2PL_CONTAINER, 'node', '-e', D2P_JS,
                            '/pkg/node_modules/docx2pdf-converter', str(src), f'/out/{name}'],
                           capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        sh(['docker', 'exec', D2PL_CONTAINER, 'pkill', '-9', '-f', 'soffice|unoconv'])
        (D2PL_STAGE / name).unlink(missing_ok=True)
        return f'timeout after {timeout:.0f} s'
    staged = D2PL_STAGE / name
    if p.returncode == 0 and staged.is_file() and staged.stat().st_size > 0:
        staged.replace(part)
        return None
    staged.unlink(missing_ok=True)
    msg = ' '.join((p.stderr or p.stdout or '').strip().splitlines()[-3:])[:600]
    return f'exit {p.returncode}: {msg or "no output"}' + ('' if p.returncode else ' (no PDF written)')


# ---------------------------------------------------------------- generic loop

def run(lane: str, jobs: int, timeout: float, limit: int, keep_server: bool) -> None:
    one = {MOAL_LANE: moal_one, D2P_LANE: d2p_one, D2PL_LANE: d2pl_one}[lane]
    if lane == D2PL_LANE:
        jobs = 1  # unoconv starts one LibreOffice listener on a fixed port
    lane_dir = E / 'work/convert' / lane
    out_dir = lane_dir / 'pdf'
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = list(csv.DictReader(open(ROOT / 'results/sets/convert_1000.csv')))
    if limit:
        rows = rows[:limit]
    fail_path, time_path = lane_dir / 'generate_failures.json', lane_dir / 'generate_timings.json'
    failures = {f['doc']: f for f in (json.loads(fail_path.read_text()) if fail_path.exists() else [])}
    timings = json.loads(time_path.read_text()) if time_path.exists() else {}
    lock = threading.Lock()

    def save() -> None:
        order = {r['stem']: i for i, r in enumerate(csv.DictReader(open(ROOT / 'results/sets/convert_1000.csv')))}
        fail_path.write_text(json.dumps(sorted(failures.values(), key=lambda f: order.get(f['doc'], 0)), indent=2))
        time_path.write_text(json.dumps(timings))

    def todo(retry: bool) -> list[dict]:
        out = []
        for r in rows:
            pdf = out_dir / f'{r["stem"]}.pdf'
            if pdf.is_file() and pdf.stat().st_size > 0:
                continue
            f = failures.get(r['stem'])
            if f is None:
                if not retry:
                    out.append(r)
            elif retry and TIMEOUT_RE.search(f['error']) and not f.get('retried'):
                out.append(r)
        return out

    def do(r: dict, retry: bool) -> None:
        stem = r['stem']
        out = out_dir / f'{stem}.pdf'
        with tempfile.TemporaryDirectory(prefix='d2p-lane-') as tmp:
            part = Path(tmp) / out.name  # written aside, moved in whole
            t0 = time.perf_counter()
            err = one(ROOT / r['docx'], part, timeout)
            seconds = time.perf_counter() - t0
            with lock:
                if err is None:
                    part.replace(out)
                    timings[stem] = round(seconds, 3)
                    failures.pop(stem, None)
                else:
                    rec = {'doc': stem, 'stage': 'generate', 'error': err}
                    if retry:
                        rec['retried'] = True
                        rec['first_error'] = failures.get(stem, {}).get('error')
                    failures[stem] = rec
                    timings.pop(stem, None)

    if lane == MOAL_LANE:
        moal_start(jobs)
    if lane == D2PL_LANE:
        d2pl_start()
    try:
        for retry in (False, True):
            items = todo(retry)
            print(f'[{lane}] {"retry of timeouts" if retry else "pass"}: {len(items)} items', flush=True)
            with ThreadPoolExecutor(jobs) as pool:
                for i, _ in enumerate(pool.map(lambda r: do(r, retry), items), 1):
                    if i % 25 == 0:
                        with lock:
                            save()
                        print(f'  {i}/{len(items)}, {len(failures)} failed so far', flush=True)
            with lock:
                save()
            if lane == MOAL_LANE and not moal_healthy():
                print('service unhealthy after pass:', sh(['docker', 'logs', '--tail', '20', MOAL_CONTAINER]).stderr)
    finally:
        if lane == D2PL_LANE:
            sh(['docker', 'rm', '-f', D2PL_CONTAINER])
        if lane == MOAL_LANE:
            if not keep_server:
                (lane_dir / 'service.log').write_text(sh(['docker', 'logs', MOAL_CONTAINER]).stderr[-2_000_000:])
                moal_stop()
    written = sum(1 for r in rows if (out_dir / f'{r["stem"]}.pdf').is_file())
    print(f'[{lane}] {written} of {len(rows)} written, {len(failures)} failed')


def check(lane: str, limit: int) -> None:
    import fitz  # PyMuPDF
    out_dir = E / 'work/convert' / lane / 'pdf'
    rows = list(csv.DictReader(open(ROOT / 'results/sets/convert_1000.csv')))
    if limit:
        rows = rows[:limit]
    bad = 0
    for r in rows:
        pdf = out_dir / f'{r["stem"]}.pdf'
        if not pdf.is_file():
            print('missing', r['stem'])
            bad += 1
            continue
        try:
            with fitz.open(pdf) as d:
                chars = sum(len(p.get_text()) for p in d)
                print(f'{r["stem"][:60]:60} pages={d.page_count:3} chars={chars}')
                bad += chars == 0
        except Exception as e:
            print('unreadable', r['stem'], e)
            bad += 1
    print(f'{len(rows) - bad} of {len(rows)} open with text')


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['install', 'run', 'check'])
    ap.add_argument('lane', nargs='?', choices=[MOAL_LANE, D2P_LANE, D2PL_LANE])
    ap.add_argument('--jobs', type=int, default=2)  # 2 since the coordinator's load cap (2026-12-02); the full pass ran with 4
    ap.add_argument('--timeout', type=float, default=120)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--keep-server', action='store_true', help='leave the docx-to-pdf container running')
    a = ap.parse_args()
    if a.jobs > 4:
        sys.exit('at most 4 parallel processes on this machine')
    if a.cmd == 'install':
        install()
    elif a.cmd == 'run':
        run(a.lane, a.jobs, a.timeout, a.limit, a.keep_server)
    else:
        check(a.lane, a.limit)


if __name__ == '__main__':
    main()
