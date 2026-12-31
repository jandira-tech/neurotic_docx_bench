"""Write summary.json beside this file: the edition's Word for Windows means, one entry per lane, for the pages.

    python3 results/edition_2612_winword/summary.py

Reads only the stored score files REPORT.md is made of. Nothing is rescored, and a lane that has no Windows score is
left out instead of being given a zero. A failed document counts as 0 (ITT), as on the Mac.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORACLE = 'Microsoft Word for Microsoft 365 on Windows 11 (Word 16.0.20625)'
SUFFIX = '_set-redline_1000_winword.json'


def _means(s: dict, n: int, scored: int) -> dict:
    return {'itt_mean': s['mean'], 'itt_median': s['median'], 'n': n, 'scored': scored}


def conversions(win: Path) -> dict[str, dict]:
    """The tool's own Windows build where one ran; otherwise its Linux container's PDFs (docs/WINCONVERT.md)."""
    out: dict[str, dict] = {}
    for folder, ran_on in (('convert_macmade', 'Linux container'), ('convert', 'Windows')):
        for p in sorted((win / folder).glob('docx_to_pdf_*.json')):
            d = json.loads(p.read_text())
            if folder == 'convert' and d.get('candidates_ran_on', 'windows') != 'windows':
                continue
            t = next(iter(d['tools'].values()))
            out[p.stem.removeprefix('docx_to_pdf_')] = {**_means(t, t['itt_n'], t['n_scored']), 'ran_on': ran_on}
    return out


def redlines(red: Path) -> dict[str, dict]:
    out = {}
    for p in sorted(red.glob(f'scores_*{SUFFIX}')):
        lane = p.name.removeprefix('scores_').removesuffix(SUFFIX)
        if not lane.startswith(('accepted_', 'rejected_')):
            s = json.loads(p.read_text())['summary']
            out[lane] = _means(s['overall_itt'], s['pairs'], s['scored'])
    return out


def tracks(win: Path) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for track in ('accepted', 'rejected'):
        for p in sorted((win / 'tracks').glob(f'scores_{track}_*{SUFFIX}')):
            s = json.loads(p.read_text())['summary']
            lane = p.name.removeprefix(f'scores_{track}_').removesuffix(SUFFIX)
            out.setdefault(lane, {})[track] = {'itt_mean': s['itt_mean'], 'itt_median': s['itt_median'], 'n': s['n'],
                                               'scored': s['n_scored']}
    return out


def build(root: Path = ROOT) -> dict:
    win = root / 'results/edition_2612_winword'
    return {'oracle': ORACLE, 'conversions': conversions(win), 'redlines': redlines(root / 'results/redlines_0929_full'),
            'tracks': tracks(win)}


def text(root: Path = ROOT) -> str:
    return json.dumps(build(root), indent=1, sort_keys=True) + '\n'


if __name__ == '__main__':
    out = ROOT / 'results/edition_2612_winword/summary.json'
    out.write_text(text())
    print(f'wrote {out}')
