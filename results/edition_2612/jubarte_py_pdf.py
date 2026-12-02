"""jubarte's PyPI wheel (jubarte-docx 0.21.0) converting set convert_1000 to PDF in one process.

    results/edition_2612/bin/jubarte-py-0.21.0/bin/python -P results/edition_2612/jubarte_py_pdf.py <lane>

The CLI convert's options (--revisions word --compress). Outputs
results/edition_2612/work/convert/<lane>/pdf/<state>__<stem>.pdf plus generate_failures.json and
generate_timings.json beside pdf/. A document that raises is a failure; the lane goes on.
"""
import csv
import json
import sys
import time
from pathlib import Path

from jubarte import _native

lane = sys.argv[1]
out = Path('results/edition_2612/work/convert') / lane / 'pdf'
out.mkdir(parents=True, exist_ok=True)
failures, timings = [], {}
rows = list(csv.DictReader(open('results/sets/convert_1000.csv')))
for i, r in enumerate(rows, 1):
    dest = out / f'{r["stem"]}.pdf'
    if dest.is_file():
        continue
    data = Path(r['docx']).read_bytes()
    t0 = time.perf_counter()
    try:
        pdf = _native.docx_to_pdf(data, compress=True, revisions='word')
        dest.write_bytes(pdf)
        timings[r['stem']] = time.perf_counter() - t0
    except Exception as e:  # noqa: BLE001 - the engine's refusal is this document's result
        failures.append({'doc': r['stem'], 'stage': 'generate', 'error': f'{type(e).__name__}: {e}'[:600]})
    if i % 100 == 0:
        print(f'{i}/{len(rows)}, {len(failures)} failed', flush=True)
(out.parent / 'generate_failures.json').write_text(json.dumps(failures, indent=2))
(out.parent / 'generate_timings.json').write_text(json.dumps(timings))
print(f'[{lane}] {len(rows) - len(failures)} of {len(rows)} written, {len(failures)} failed')
