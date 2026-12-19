"""jubarte's Python MCP server (jubarte-docx[mcp] 0.21.0) converting set convert_1000 to PDF.

    .venv/bin/python results/edition_2612/mcp_python_pdf.py <lane>

The server has no convert tool; its PDF comes from `docx_render` with `pdf: true`, which writes
render.pdf (every page) plus the page PNGs `pages` selects (page 1 only, 12 DPI, to keep the PNG
work small) under `out_dir`. The tool exposes no revision-style option, so the PDF is the
server's default rendering. render.pdf is moved to work/convert/<lane>/pdf/<state>__<stem>.pdf;
failures and timings are recorded as in mcp_client.py.
"""
import csv
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from mcp_client import Server  # noqa: E402

lane = sys.argv[1]
# --limit N: a trial over the set's first N rows, run in the real root (a trial root reaches in/ through a junction,
# which jubarte's Python server cannot read: 'cannot read file', 2026-12-16)
limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else 0
root = Path.cwd()
out = root / 'results/edition_2612/work/convert' / lane / 'pdf'
out.mkdir(parents=True, exist_ok=True)
server = Server([str(root / 'results/edition_2612/bin/jubarte-py-0.21.0/Scripts/jubarte-mcp.exe'), '--root', 'C:\\'])
failures, timings = [], {}
rows = list(csv.DictReader(open('results/sets/convert_1000.csv')))
if limit:
    rows = rows[:limit]
with tempfile.TemporaryDirectory(prefix='mcp-render-') as tmp:
    for i, r in enumerate(rows, 1):
        dest = out / f'{r["stem"]}.pdf'
        if dest.is_file():
            continue
        work = Path(tmp) / str(i)
        t0 = time.perf_counter()
        try:
            server.call('docx_render', {'path': str(root / r['docx']), 'out_dir': str(work), 'pdf': True,
                                        'pages': [1], 'dpi': 12, 'overwrite': True}, timeout=300)
            if not (work / 'render.pdf').is_file():
                raise RuntimeError('docx_render answered but wrote no render.pdf')
            shutil.move(work / 'render.pdf', dest)
            timings[r['stem']] = time.perf_counter() - t0
        except TimeoutError as e:
            failures.append({'doc': r['stem'], 'stage': 'generate', 'error': str(e)})
            server.restart()
        except Exception as e:  # noqa: BLE001
            failures.append({'doc': r['stem'], 'stage': 'generate', 'error': str(e)[:600]})
            if server.proc.poll() is not None:
                server.restart()
        shutil.rmtree(work, ignore_errors=True)
        if i % 100 == 0:
            print(f'{i}/{len(rows)}, {len(failures)} failed', flush=True)
server.close()
(out.parent / 'generate_failures.json').write_text(json.dumps(failures, indent=2))
(out.parent / 'generate_timings.json').write_text(json.dumps(timings))
print(f'[{lane}] {len(rows) - len(failures)} of {len(rows)} written, {len(failures)} failed')
