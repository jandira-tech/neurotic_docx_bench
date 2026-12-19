"""Windows copy of results/edition_2612/cli_lanes.py (docs/WINCONVERT.md): the same driver, except that a
timed-out tool is killed with its process tree by taskkill /T /F (Windows has no process groups to SIGKILL).

Run a command-line tool once per pair (redline) or per document (convert), in parallel.

    uv run python results/edition_2612/cli_lanes.py redline <lane> --jobs 8 -- <argv with {base} {next} {out}>
    uv run python results/edition_2612/cli_lanes.py convert <lane> --jobs 8 -- <argv with {input} {out}>

One process per item, as the tool's own CLI is used; ``--timeout`` seconds each (default 300).
A non-zero exit, a timeout or no output is a generate failure, recorded like the other
generators' (``generate_failures.json``, ``generate_timings.json`` beside ``docx/`` or ``pdf/``).
Outputs: ``results/redlines_0929_full/<lane>/docx/<first key>_<lane>.docx`` or
``results/edition_2612/work/convert/<lane>/pdf/<state>__<stem>.pdf``. Existing outputs are kept.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def main() -> None:
    argv = sys.argv[1:]
    split = argv.index('--')
    ap = argparse.ArgumentParser()
    ap.add_argument('mode', choices=['redline', 'convert'])
    ap.add_argument('lane')
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--timeout', type=float, default=300)
    ap.add_argument('--out-suffix', default=None, help='output extension (default .docx / .pdf)')
    ap.add_argument('--limit', type=int, default=0, help='only the first N items (a smoke test)')
    ap.add_argument('--script-json', default=None,
                    help='a JSON template written per item to a temporary file whose path replaces @SCRIPT@ (or {script}) in argv')
    opts = ap.parse_args(argv[:split])
    template = argv[split + 1:]
    root = Path.cwd()
    if opts.mode == 'redline':
        out_dir = root / 'results/redlines_0929_full' / opts.lane / 'docx'
        rows = list(csv.DictReader(open('results/redlines_0929_full/set-redline_1000_pairs.csv')))
        items = [(r['key'], {'base': str(root / 'corpus/word' / f'{r["base"]}.docx'),
                             'next': str(root / 'corpus/word' / f'{r["next"]}.docx')},
                  out_dir / f'{r["key"]}_{opts.lane}{opts.out_suffix or ".docx"}') for r in rows]
    else:
        out_dir = root / 'results/edition_2612/work/convert' / opts.lane / 'pdf'
        rows = list(csv.DictReader(open('results/sets/convert_1000.csv')))
        items = [(r['stem'], {'input': str(root / r['docx'])}, out_dir / f'{r["stem"]}{opts.out_suffix or ".pdf"}')
                 for r in rows]
    if opts.limit:
        items = items[:opts.limit]
    out_dir.mkdir(parents=True, exist_ok=True)
    failures: list[dict] = []
    timings: dict[str, float] = {}

    def one(item: tuple[str, dict, Path]) -> None:
        doc, values, out = item
        if out.is_file() and out.stat().st_size > 0:
            return
        with tempfile.TemporaryDirectory(prefix='cli-lane-', ignore_cleanup_errors=True) as tmp:
            part = Path(tmp) / out.name  # written aside, moved in whole
            def fill(a: str) -> str:
                # {out} or @OUT@ (and so on): zsh takes a bare {word} right before a redirection as a
                # file-descriptor variable and drops it, so shell callers use the @...@ spelling
                for k, v in (('out', str(part)), ('base', values.get('base', '')),
                             ('next', values.get('next', '')), ('input', values.get('input', ''))):
                    a = a.replace('{' + k + '}', v).replace('@' + k.upper() + '@', v)
                return a

            if opts.script_json:
                script = Path(tmp) / 'script.json'
                script.write_text(fill(opts.script_json))
                values = {**values, 'script': str(script)}
            # @SCRIPT@: zsh drops a bare {script} word in some positions
            cmd = [fill(a).replace('{script}', values.get('script', '')).replace('@SCRIPT@', values.get('script', ''))
                   for a in template]
            t0 = time.perf_counter()
            # its own process group, so a timeout kills what the tool spawned too (python-redlines
            # runs a .NET binary that otherwise outlives its wrapper for hours)
            child = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                     encoding='utf-8', errors='replace', stdin=subprocess.DEVNULL,
                                     creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            try:
                so, se = child.communicate(timeout=opts.timeout)  # not `out`: that is the item's output path
            except subprocess.TimeoutExpired:
                subprocess.run(['taskkill', '/T', '/F', '/PID', str(child.pid)], capture_output=True)
                # taskkill /T misses a grandchild whose parent already exited (calibre's ebook-convert ->
                # calibre-parallel), and that orphan keeps our pipes open: a bare communicate() then waited
                # 13 h on 2026-12-16. Kill whatever still names this item's temp folder, then wait bounded.
                # Best effort: under heavy host load (2026-12-17) this sweep itself overran 120 s and the
                # uncaught TimeoutExpired ended the whole lane. A slow sweep must never stop the run.
                try:
                    subprocess.run(['powershell', '-NoProfile', '-Command',
                                    "Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -and "
                                    f"$_.CommandLine.Contains('{tmp}') }} | ForEach-Object {{ "
                                    "Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"],
                                   capture_output=True, timeout=300)
                except subprocess.TimeoutExpired:
                    print(f'[{opts.lane}] orphan sweep for {tmp} overran 300 s; continuing', flush=True)
                try:
                    child.communicate(timeout=60)
                except subprocess.TimeoutExpired:
                    for pipe in (child.stdout, child.stderr):
                        try:
                            pipe.close()
                        except OSError:
                            pass
                failures.append({'doc': doc, 'stage': 'generate', 'error': f'timeout after {opts.timeout:.0f} s'})
                return
            proc = subprocess.CompletedProcess(cmd, child.returncode, so, se)
            seconds = time.perf_counter() - t0
            if proc.returncode != 0 or not part.is_file() or part.stat().st_size == 0:
                msg = (proc.stderr or proc.stdout or '').strip().splitlines()
                # the line that names the error, not a stack trace's tail (Node prints the
                # throw site, the error, its fields, the stack, then its own version)
                named = [m for m in msg if re.search(r'\b\w*(Error|Exception)\b.*:', m) and not m.lstrip().startswith('at ')]
                if named:
                    msg = named[:1] + [m for m in msg if m.strip().startswith(('checks', 'reason', 'code'))][:2]
                failures.append({'doc': doc, 'stage': 'generate',
                                 'error': f'exit {proc.returncode}: {" ".join(msg[-3:])[:600] or "no output"}',
                                 'cmd': [c.replace(str(root) + os.sep, '') for c in cmd]})
                return
            part.replace(out)
            timings[doc] = seconds

    with ThreadPoolExecutor(opts.jobs) as pool:
        for i, _ in enumerate(pool.map(one, items), 1):
            if i % 100 == 0:
                print(f'{i}/{len(items)}, {len(failures)} failed', flush=True)
    (out_dir.parent / 'generate_failures.json').write_text(json.dumps(failures, indent=2))
    (out_dir.parent / 'generate_timings.json').write_text(json.dumps(timings))
    print(f'[{opts.lane}] {len(items) - len(failures)} of {len(items)} written, {len(failures)} failed')


if __name__ == '__main__':
    main()
