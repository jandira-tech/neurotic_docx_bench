"""Write results/edition_2612/STATUS.md: where every lane of the edition stands.

    uv run python results/edition_2612/status.py
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

E = Path('results/edition_2612')
R = Path('results/redlines_0929_full')


def lanes() -> list[str]:
    names = re.findall(r'^\s{2}([A-Za-z0-9_.+-]+)\)', (E / 'gen.sh').read_text(), re.M)
    return [n for n in names if n != '*'] + ['folio-0.89.0-emit']


def jcount(path: Path) -> int | None:
    try:
        return len(json.loads(path.read_text()))
    except (OSError, ValueError):
        return None


def redline_row(lane: str) -> str:
    d = R / lane
    docx = len(list((d / 'docx').glob('*.docx'))) if (d / 'docx').is_dir() else 0
    fails = jcount(d / 'generate_failures.json')
    pdfs = len(list((d / 'pdf_by_word').glob('*.pdf'))) if (d / 'pdf_by_word').is_dir() else 0
    reused = sum(1 for _ in (d / 'reused.jsonl').open()) if (d / 'reused.jsonl').is_file() else 0
    score = R / f'scores_{lane}_set-redline_1000.json'
    summary = ''
    if score.is_file():
        s = json.loads(score.read_text()).get('summary', {})
        overall = s.get('overall', s)
        summary = ', '.join(f'{k} {overall[k]}' for k in ('n_scored', 'mean', 'median', 'itt_mean', 'itt_median')
                            if k in overall)
    return f'| {lane} | {docx} | {"" if fails is None else fails} | {pdfs} | {reused} | {summary} |'


def convert_row(path: Path) -> str:
    d = json.loads(path.read_text())
    lane = path.name.removeprefix('docx_to_pdf_').removesuffix('_set-convert_1000.json')
    rows = []
    for name, t in (d.get('tools') or {}).items():
        rows.append(f'| {lane} | {t.get("version")} | {t.get("n_scored")} | {t.get("failures")} | '
                    f'{t.get("mean")} | {t.get("median")} |')
    return '\n'.join(rows)


def main() -> None:
    out = [f'# Edition 2612 status ({datetime.now(UTC):%Y-%m-%d %H:%M} UTC)', '',
           '## Redlines (redline_1000)', '',
           '| lane | redlines | generate failures | Word PDFs | reused PDFs | score |',
           '|---|---|---|---|---|---|']
    out += [redline_row(lane) for lane in lanes()]
    out += ['', '## Conversions (convert_1000, ITT over 1000)', '',
            '| lane | version | scored | failures | mean | median |', '|---|---|---|---|---|---|']
    out += [convert_row(p) for p in sorted(Path('results').glob('docx_to_pdf_*_set-convert_1000.json'))]
    queue = (E / 'word_queue.txt').read_text().split() if (E / 'word_queue.txt').is_file() else []
    done = (E / 'word_done.txt').read_text().split() if (E / 'word_done.txt').is_file() else []
    out += ['', f'Word queue: {", ".join(q for q in queue if q not in done) or "empty"}; '
                f'done: {", ".join(done) or "none"}', '']
    (E / 'STATUS.md').write_text('\n'.join(out))
    print('\n'.join(out))


if __name__ == '__main__':
    main()
