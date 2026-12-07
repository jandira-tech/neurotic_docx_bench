"""docboss 0.3.0 (PyPI wheel, github.com/4thel00z/docboss) converting set convert_1000 for scoring.

    results/edition_2612/bin/docboss-0.3.0/bin/python -P results/edition_2612/docboss_pdf.py <lane> [--limit N]

docboss has no PDF writer: its renderer gives page images (`Document.render_pages`, all cores).
Each page is rendered as PNG at scale 2 (pixels per point, i.e. 144 dpi, the scorer's raster
resolution) and placed unscaled on a PDF page of the rendered size in points (pixels / 2), so the
scorer's 144-dpi raster of the PDF is docboss's own pixels. The PDF has no text layer, so the
text-boundary side metric has nothing to read for this lane (the headline score is visual).

Outputs results/edition_2612/work/convert/<lane>/pdf/<stem>.pdf plus generate_failures.json and
generate_timings.json beside pdf/. Each document runs in its own child process (``--one``), so a
document that raises, crashes the native engine (the first run died at document 172 with no
Python error) or exceeds TIMEOUT seconds is a failure and the lane goes on. A rerun skips the PDFs
already written and keeps the failures and timings already recorded. The timing covers docboss's
open, layout and render, not the PNG-to-PDF packing.
"""
import csv
import json
import struct
import subprocess
import sys
import time
from pathlib import Path

SCALE = 2.0  # pixels per point: 144 dpi
TIMEOUT = 300  # seconds per document, as the other conversion lanes


def one(docx: str, dest: Path) -> None:
    """Convert one document in this (child) process; print its render time on success."""
    import docboss
    import pymupdf

    t0 = time.perf_counter()
    pngs = docboss.Document(docx).render_pages(scale=SCALE, format='png')
    took = time.perf_counter() - t0
    if not pngs:
        sys.exit('ValueError: docboss laid out no pages')
    pdf = pymupdf.open()
    for png in pngs:
        w, h = struct.unpack('>II', png[16:24])  # the IHDR's pixel size (pymupdf would apply the PNG's dpi)
        page = pdf.new_page(width=w / SCALE, height=h / SCALE)
        page.insert_image(page.rect, stream=png)
    tmp = dest.with_suffix('.pdf.tmp')
    pdf.save(tmp, deflate=True)
    tmp.rename(dest)
    print(f'TIME {took}')


if '--one' in sys.argv:
    one(sys.argv[2], Path(sys.argv[3]))
    sys.exit(0)

lane = sys.argv[1]
limit = int(sys.argv[sys.argv.index('--limit') + 1]) if '--limit' in sys.argv else None
out = Path('results/edition_2612/work/convert') / lane / 'pdf'
out.mkdir(parents=True, exist_ok=True)
fail_p, time_p = out.parent / 'generate_failures.json', out.parent / 'generate_timings.json'
failures = {f['doc']: f for f in (json.loads(fail_p.read_text()) if fail_p.is_file() else [])}
timings = json.loads(time_p.read_text()) if time_p.is_file() else {}
with open('results/sets/convert_1000.csv') as f:
    rows = list(csv.DictReader(f))[:limit]


def save() -> None:
    fail_p.write_text(json.dumps(list(failures.values()), indent=2))
    time_p.write_text(json.dumps(timings))


for i, r in enumerate(rows, 1):
    stem = r['stem']
    dest = out / f'{stem}.pdf'
    if dest.is_file() or stem in failures:
        continue
    try:
        cp = subprocess.run([sys.executable, '-P', __file__, '--one', r['docx'], str(dest)],
                            check=False, capture_output=True, text=True, timeout=TIMEOUT)
        if cp.returncode == 0 and dest.is_file():
            timings[stem] = float(cp.stdout.rsplit('TIME ', 1)[1])
        else:
            err = (cp.stderr.strip().splitlines() or [f'exit {cp.returncode}'])[-1]
            if cp.returncode < 0:
                err = f'engine crashed (signal {-cp.returncode}); {err}'
            failures[stem] = {'doc': stem, 'stage': 'generate', 'error': err[:600]}
    except subprocess.TimeoutExpired:
        failures[stem] = {'doc': stem, 'stage': 'generate', 'error': f'timeout after {TIMEOUT}s'}
    dest.with_suffix('.pdf.tmp').unlink(missing_ok=True)
    if i % 50 == 0:
        save()
        print(f'{i}/{len(rows)}, {len(failures)} failed', flush=True)
save()
print(f'[{lane}] {len(rows) - len(failures)} of {len(rows)} written, {len(failures)} failed')
