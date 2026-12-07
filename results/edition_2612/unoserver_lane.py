"""unoserver 3.7 (github.com/unoconv/unoserver) redlining set redline_1000 with its `unocompare` CLI.

    results/edition_2612/unoserver_lane.sh            (from the bench root; runs this in Docker)

Runs inside the image results/edition_2612/bin/unoserver-3.7/Dockerfile (Debian, LibreOffice
26.8.3, PyPI unoserver 3.7) with the bench root mounted at /bench. Each shard starts its own
`unoserver` (one LibreOffice) and calls `unocompare <base> <next> <out.docx>` once per pair, the
project's documented use, defaults otherwise. The pair is first copied to a writable temporary folder:
from a read-only mount LibreOffice's compare silently returns the new document unchanged (it needs
to write a lock file beside the files). A pair over 300 s, a non-zero exit or no output is a
generate failure; the server is restarted after a timeout or when LibreOffice died. Writes
results/redlines_0929_full/unoserver-3.7/{docx,generate_failures.<shard>.json,generate_timings.<shard>.json}.
"""
import csv
import json
import os
import signal
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

LANE = 'unoserver-3.7'
shard, shards = int(sys.argv[1]), int(sys.argv[2])
R = Path('/bench/results/redlines_0929_full')
out = R / LANE / 'docx'
out.mkdir(parents=True, exist_ok=True)
port = 2003 + 2 * shard


def stop(p):  # unoserver and the LibreOffice it started
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    p.wait()
    time.sleep(2)


def start():
    p = subprocess.Popen(['unoserver', '--port', str(port), '--uno-port', str(port + 1)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(120):
        try:
            socket.create_connection(('127.0.0.1', port), 1).close()
            return p
        except OSError:
            time.sleep(1)
    raise SystemExit('unoserver did not start')


rows = [r for i, r in enumerate(csv.DictReader(open(R / 'set-redline_1000_pairs.csv'))) if i % shards == shard]
failures, timings = [], {}
server = start()
for n, r in enumerate(rows, 1):
    dest = out / f'{r["key"]}_{LANE}.docx'
    if dest.is_file():
        continue
    part = dest.with_suffix('.part.docx')
    t0 = time.perf_counter()
    try:
        tmp = Path(f'/tmp/pair{shard}')
        shutil.rmtree(tmp, ignore_errors=True)
        tmp.mkdir()
        shutil.copyfile(f'/bench/corpus/word/{r["base"]}.docx', tmp / 'base.docx')
        shutil.copyfile(f'/bench/corpus/word/{r["next"]}.docx', tmp / 'next.docx')
        proc = subprocess.run(['unocompare', '--port', str(port), '--file-type', 'docx',
                               str(tmp / 'base.docx'), str(tmp / 'next.docx'), str(part)],
                              capture_output=True, text=True, timeout=300)
        ok = proc.returncode == 0 and part.is_file() and part.stat().st_size > 0
        err = (proc.stderr or proc.stdout).strip().splitlines()[-1:] if not ok else []
    except subprocess.TimeoutExpired:
        ok, err = False, ['timeout after 300 s']
        stop(server)
        server = start()
    if not ok:
        try:
            socket.create_connection(('127.0.0.1', port), 2).close()
            alive = server.poll() is None and subprocess.run(['unoping', '--port', str(port)], capture_output=True, timeout=30).returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            alive = False
        if not alive:
            stop(server)
            server = start()
    if ok:
        part.replace(dest)
        timings[r['key']] = time.perf_counter() - t0
    else:
        part.unlink(missing_ok=True)
        failures.append({'doc': r['key'], 'stage': 'generate', 'error': ' '.join(err)[:600] or 'no output'})
    if n % 50 == 0:
        print(f'shard {shard}: {n}/{len(rows)}, {len(failures)} failed', flush=True)
stop(server)
(R / LANE / f'generate_failures.{shard}.json').write_text(json.dumps(failures, indent=2))
(R / LANE / f'generate_timings.{shard}.json').write_text(json.dumps(timings))
print(f'shard {shard}: {len(rows) - len(failures)} of {len(rows)} written, {len(failures)} failed', flush=True)
