"""Compute the edition's awards and stars from lanes_meta.json and the score files: results/edition_2612/awards.json.

    uv run python results/edition_2612/awards.py

Metric: ITT mean over the whole set (a lane's failures and missing outputs count as 0) -- conversion
``tools[*].mean`` of results/docx_to_pdf_<lane>_set-convert_1000.json, redline ``summary.overall_itt.mean`` of
results/redlines_0929_full/scores_<lane>_set-redline_1000.json. A tool is ranked by its best lane.

Awards (never to jubarte or jubarte-js, never to a calibration lane):
  01 best conversion to PDF            any conversion lane
  02 best redline, JS/TS without WASM  redline, lang ts, no WASM engine, own engine
  03 best in-browser conversion        conversion, runtime browser, lang ts, no WASM engine, own engine
  04 best in-browser redline           redline, runtime browser
  05 best Python                       runtime python (a PyPI package), one holder per track
  06 best Rust (not WASM)              lang rust, no WASM, own engine, one holder per track
  07 best WASM conversion              conversion, WASM engine
  08 best Node conversion, JS/TS       conversion, runtime node, lang ts, no WASM engine, own engine
  09 best Node redline, JS/TS          redline, runtime node, lang ts, no WASM engine, own engine
  10 best WASM redline                 redline, WASM engine
Stars, per track, jubarte included, calibration excluded: the top 3 tools get 3 stars; of the rest the upper half
(rounded up) gets 2 and the lower half 1; tools tied on the rounded score share the better count. A tool that
produced nothing (score 0: doxx has no PDF export) is listed without stars.
"""

from __future__ import annotations

import json
from pathlib import Path

E = Path('results/edition_2612')
R = Path('results/redlines_0929_full')


def score(row: dict) -> float | None:
    lane = row['lane']
    if row['track'] == 'convert':
        p = Path(f'results/docx_to_pdf_{lane}_set-convert_1000.json')
        if not p.is_file():
            return None
        tools = json.loads(p.read_text()).get('tools') or {}
        return max((t['mean'] for t in tools.values() if t.get('mean') is not None), default=None)
    p = R / f'scores_{lane}_set-redline_1000.json'
    if not p.is_file():
        return None
    return json.loads(p.read_text())['summary'].get('overall_itt', {}).get('mean')


def ts_own(r: dict) -> bool:
    return r['lang'] == 'ts' and not r['wasm'] and r['engine'] == 'own'


AWARDS = [
    ('01', 'Best conversion to PDF', ['convert'], lambda r: True),
    ('02', 'Best redline (JS/TS, no WASM)', ['redline'], ts_own),
    ('03', 'Best in-browser conversion (JS/TS, no WASM)', ['convert'], lambda r: r['runtime'] == 'browser' and ts_own(r)),
    ('04', 'Best in-browser redline', ['redline'], lambda r: r['runtime'] == 'browser'),
    ('05', 'Best Python', ['convert', 'redline'], lambda r: r['runtime'] == 'python'),
    ('06', 'Best Rust (not WASM)', ['convert', 'redline'],
     lambda r: r['lang'] == 'rust' and not r['wasm'] and r['engine'] == 'own'),
    ('07', 'Best WASM conversion to PDF', ['convert'], lambda r: r['wasm']),
    ('08', 'Best Node conversion to PDF (JS/TS, no WASM)', ['convert'], lambda r: r['runtime'] == 'node' and ts_own(r)),
    ('09', 'Best Node redline (JS/TS, no WASM)', ['redline'], lambda r: r['runtime'] == 'node' and ts_own(r)),
    ('10', 'Best WASM redline', ['redline'], lambda r: r['wasm']),
]


def best_by_tool(rows: list[dict]) -> list[dict]:
    best: dict[str, dict] = {}
    for r in rows:
        if r['score'] is not None and (r['tool'] not in best or r['score'] > best[r['tool']]['score']):
            best[r['tool']] = r
    return sorted(best.values(), key=lambda r: -r['score'])


def main() -> None:
    meta = json.loads((E / 'lanes_meta.json').read_text())
    for r in meta:
        r['score'] = score(r)
    pending = sorted(r['lane'] + ' (' + r['track'] + ')' for r in meta if r['score'] is None and not r['calibration'])
    out: dict = {'metric': 'ITT mean', 'pending_lanes': pending, 'awards': [], 'stars': {}}
    for num, title, tracks, pred in AWARDS:
        for track in tracks:
            pool = [r for r in meta if r['track'] == track and not r['jubarte'] and not r['calibration'] and pred(r)]
            ranked = best_by_tool(pool)
            out['awards'].append({
                'award': num, 'title': title, 'track': track,
                'winner': ranked[0]['tool'] if ranked else None,
                'lane': ranked[0]['lane'] if ranked else None,
                'repo': ranked[0]['repo'] if ranked else None,
                'score': round(ranked[0]['score'], 2) if ranked else None,
                'runner_up': [(r['tool'], round(r['score'], 2)) for r in ranked[1:3]],
                'eligible_pending': sorted({r['tool'] for r in pool if r['score'] is None}),
            })
    for track in ('convert', 'redline'):
        ranked = best_by_tool([r for r in meta if r['track'] == track and not r['calibration']])
        none = [r for r in ranked if r['score'] == 0]  # produced nothing (doxx: no PDF export at all)
        ranked = [r for r in ranked if r['score'] > 0]
        two = (len(ranked) - 3 + 1) // 2
        rows = []
        for i, r in enumerate(ranked):
            n = 3 if i < 3 else (2 if i - 3 < two else 1)
            if rows and round(r['score'], 2) == rows[-1]['score']:  # a tie shares the better star count
                n = rows[-1]['stars']
            rows.append({'rank': i + 1, 'tool': r['tool'], 'lane': r['lane'], 'repo': r['repo'],
                         'score': round(r['score'], 2), 'stars': n})
        rows += [{'rank': None, 'tool': r['tool'], 'lane': r['lane'], 'repo': r['repo'], 'score': 0.0, 'stars': 0}
                 for r in none]
        out['stars'][track] = rows
    (E / 'awards.json').write_text(json.dumps(out, indent=1) + '\n')
    for a in out['awards']:
        print(f"{a['award']} {a['title']} [{a['track']}]: {a['winner']} {a['score']} ({a['lane']}); "
              f"next {a['runner_up']}; pending {a['eligible_pending']}")
    for track, rows in out['stars'].items():
        print(f'\nstars {track}: ' + ', '.join(f"{r['tool']} {r['score']} {'*' * r['stars']}" for r in rows))
    print(f'\n{len(pending)} lanes not scored yet')


if __name__ == '__main__':
    main()
