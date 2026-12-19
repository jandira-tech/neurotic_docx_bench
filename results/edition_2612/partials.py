"""Write results/edition_2612/PARTIALS.md: the edition's scored lanes so far, figures as "scored (ITT)".

    uv run python results/edition_2612/partials.py

Conversions from bench docx-to-pdf's reports, redlines from REPORT.md's table (report.py); nothing recomputed but
the scored-only mean/median of a conversion (per_doc without its generate failures).
"""
import glob, json, re, statistics as st
from datetime import UTC, datetime
from pathlib import Path

E = Path('results/edition_2612')
meta = {x['lane']: x for x in json.loads((E / 'lanes_meta.json').read_text())}
out = [f"# Edition 2026-12: consolidated partials ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)\n",
       "Figures are **scored (ITT)**: scored = over what the tool produced; ITT counts every failure as 0. Ranked by ITT mean.\n"]
rows = []
for f in glob.glob('results/docx_to_pdf_*_set-convert_1000.json'):
    lane = re.match(r'results/docx_to_pdf_(.*)_set-convert_1000.json', f)[1]
    if lane not in meta:
        continue
    tools = json.load(open(f))['tools']
    # built-in lanes (bench docx-to-pdf --tool <name>) store the report under the tool's short name
    t = tools.get(lane) or (next(iter(tools.values())) if len(tools) == 1 else None)
    if not t:
        continue
    fails = {g['doc'] for g in t.get('generate_failures') or []}
    sc = [v for k, v in t['per_doc'].items() if k not in fails]
    rows.append((t['mean'], lane, st.mean(sc) if sc else 0, st.median(sc) if sc else 0, t['median'], t['failures'], meta[lane].get('runtime', '')))
rows.sort(reverse=True)
out += [f"## DOCX -> PDF (convert_1000, vs Word's PDFs): {len(rows)} lanes scored\n",
        "| # | lane | runtime | mean | median | failures |", "|---|---|---|---|---|---|"]
out += [f"| {i} | {r[1]} | {r[6]} | {r[2]:.2f} ({r[0]:.2f}) | {r[3]:.2f} ({r[4]:.2f}) | {r[5]} |" for i, r in enumerate(rows, 1)]
rep = (E / 'REPORT.md').read_text().split('## Redlines')[1].split('\n## ')[0]
red, waiting = [], 0
for line in rep.splitlines():
    c = [x.strip() for x in line.strip('|').split('|')]
    if len(c) > 10 and c[1] == 'scored':
        red.append(c)
    elif len(c) > 10 and c[1] not in ('status', '---'):
        waiting += 1
out += ['', f"## Redlines vs Word's compare (redline_1000): {len(red)} lanes scored\n",
        "| # | lane | redlines written | Word PDFs (reused) | mean | median | <50 (ITT) |", "|---|---|---|---|---|---|---|"]
out += [f"| {i} | {c[0]} | {c[2]} | {c[4]} | {c[6] or '—'} | {c[7] or '—'} | {c[10]} |" for i, c in enumerate(red, 1)]
out += ['', f"Not scored yet: {waiting} redline lanes (waiting for Word's PDFs or scoring), then the accept/reject tracks. Detail: [REPORT.md](REPORT.md), method: [RUN.md](RUN.md)."]
(E / 'PARTIALS.md').write_text('\n'.join(out) + '\n')
print(f'{len(rows)} conversion lanes, {len(red)} redline lanes -> {E}/PARTIALS.md')
