"""doc-ops-mcp 0.3.8 (npm; github.com/Tele-AI/doc-ops-mcp) converting set convert_1000, as an agent runs it.

    .venv/bin/python results/edition_2612/doc_ops_mcp_pdf.py <lane> [--limit N]

doc-ops-mcp's `convert_docx_to_pdf` (defaults: only `docxPath`) writes a styled HTML file into OUTPUT_DIR and
answers with the playwright-mcp steps that finish the PDF: `browser_navigate(file://...html)`,
`browser_wait_for({time: 3})`, `browser_pdf_save({filename})`, then doc-ops-mcp's own
`process_pdf_post_conversion` (moves the PDF to its target; adds a watermark or QR code only when asked).
This runner does exactly that: the doc-ops-mcp server over stdio (mcp_client.Server), and for the playwright-mcp
steps a Chromium page (Playwright's headless shell) that opens the HTML, waits 3 s and calls `page.pdf(path=...)`
with no options, which is what playwright-mcp's `browser_pdf_save` does. A tool error, a missing HTML or PDF, or
more than 300 s is a failure. Writes work/convert/<lane>/{pdf,html,generate_failures.json,generate_timings.json}.
"""
import csv
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from mcp_client import Server  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CHROMIUM = Path(os.environ['LOCALAPPDATA']) / 'ms-playwright/chromium_headless_shell-1248/chrome-headless-shell-win64/chrome-headless-shell.exe'
SERVER = [os.environ.get('NODE_EXE', 'node'), str(ROOT / 'results/edition_2612/bin/doc-ops-mcp-0.3.8/node_modules/doc-ops-mcp/dist/index.cjs')]

lane = sys.argv[1]
limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else None
run = ROOT / 'results/edition_2612/work/convert' / lane
pdf_dir, html_dir = run / 'pdf', run / 'html'
pdf_dir.mkdir(parents=True, exist_ok=True)
html_dir.mkdir(parents=True, exist_ok=True)
os.environ['OUTPUT_DIR'] = str(html_dir)
for k in ('WATERMARK_IMAGE', 'QR_CODE_IMAGE'):
    os.environ.pop(k, None)

rows = list(csv.DictReader(open(ROOT / 'results/sets/convert_1000.csv')))[:limit]
failures, timings = [], {}
server = Server(SERVER)
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=str(CHROMIUM))
    for i, r in enumerate(rows, 1):
        dest = pdf_dir / f'{r["stem"]}.pdf'
        if dest.is_file():
            continue
        t0 = time.perf_counter()
        try:
            res = server.call('convert_docx_to_pdf', {'docxPath': str(ROOT / r['docx'])}, 300)
            info = json.loads(''.join(c.get('text', '') for c in res.get('content', []) if c.get('type') == 'text'))
            html = Path(info['currentMcp']['htmlFile'])
            if not html.is_file():
                raise RuntimeError(f'no HTML: {json.dumps(info)[:300]}')
            tmp = html_dir / f'{r["stem"]}.playwright.pdf'
            page = browser.new_page()
            try:
                page.goto(html.as_uri(), timeout=120_000)
                page.wait_for_timeout(3000)
                page.pdf(path=str(tmp))
            finally:
                page.close()
            server.call('process_pdf_post_conversion', {'playwrightPdfPath': str(tmp), 'targetPath': str(dest)}, 120)
            if not dest.is_file() or dest.stat().st_size == 0:
                raise RuntimeError('process_pdf_post_conversion wrote no PDF')
            timings[r['stem']] = time.perf_counter() - t0
            html.unlink(missing_ok=True)
        except Exception as e:  # noqa: BLE001 - the tool's refusal is this document's result
            failures.append({'doc': r['stem'], 'stage': 'generate', 'error': f'{type(e).__name__}: {e}'[:600]})
            if 'timed out' in str(e).lower() or server.proc.poll() is not None:
                server.restart()
        if i % 50 == 0:
            print(f'{i}/{len(rows)}, {len(failures)} failed', flush=True)
    browser.close()
server.close()
(run / 'generate_failures.json').write_text(json.dumps(failures, indent=2))
(run / 'generate_timings.json').write_text(json.dumps(timings))
print(f'[{lane}] {len(rows) - len(failures)} of {len(rows)} written, {len(failures)} failed')
