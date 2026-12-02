"""The accepted and rejected tracks of the edition: Word accepts / rejects every change of a lane's redline.

    uv run python results/edition_2612/tracks.py select            # writes the two selections (once)
    uv run python results/edition_2612/tracks.py stage <lane>       # copies the lane's redlines in
    uv run python results/edition_2612/tracks.py score <lane> [accepted|rejected]

Selections: every compare of set redline_1000 that Word itself accepted (``corpus/word/accept_all``,
107) or rejected (``corpus/word/reject_all``, 105) — the oracle is Word's own compare with every change
accepted / rejected by Word and exported by Word. Written to
``results/redlines_0929_full/set-redline_1000_{accepted,rejected}.csv`` (id, key, first key, oracle).

``stage`` copies the lane's redline of each selected compare's pair
(``<lane>/docx/<first key>_<lane>.docx``) to ``<lane>/{accepted,rejected}/src/<id>.docx``. Word then
accepts / rejects every change (``word_queue.sh`` entries ``accept:<lane>`` / ``reject:<lane>``:
``scripts/word_pdf.py --accept-all|--reject-all``, output ``<id>_<track>_<lane>.pdf`` in
``<lane>/<track>/by_word``). ``score`` matches candidate to oracle by compare id and scores with
``pipeline.score_folders_plain`` (the 0928 track scorer's call), intent-to-treat over the whole
selection: a compare with no Word output, whatever the reason, is 0. Writes
``results/redlines_0929_full/scores_<track>_<lane>_set-redline_1000.json``.
"""

from __future__ import annotations

import csv
import json
import re
import shutil
import statistics
import sys
import tempfile
from pathlib import Path

from neurotic_docx_bench import pipeline
from neurotic_docx_bench.word_outputs import find_output

R = Path('results/redlines_0929_full')
CORPUS = Path('corpus/word')
TRACKS = {'accepted': 'accept_all', 'rejected': 'reject_all'}


def sel_path(track: str) -> Path:
    return R / f'set-redline_1000_{track}.csv'


def select() -> None:
    rows = list(csv.DictReader(open(R / 'set-redline_1000.csv')))
    first = {(r['base'], r['next']): r['key'] for r in csv.DictReader(open(R / 'set-redline_1000_pairs.csv'))}
    for track, state in TRACKS.items():
        by_id = {}
        for pdf in sorted((CORPUS / state / 'pdf').glob('*.pdf')):
            m = re.search(r'redline_([0-9a-f]{10})$', pdf.stem)
            if m and (CORPUS / state / 'docx' / f'{pdf.stem}.docx').is_file():
                by_id[m.group(1)] = pdf
        out = [{'id': r['id'], 'key': r['key'], 'first_key': first[(r['base'], r['next'])],
                'state': r['state'], 'oracle_pdf': str(by_id[r['id']])}
               for r in rows if r['id'] in by_id]
        with sel_path(track).open('w', newline='') as fh:
            w = csv.DictWriter(fh, fieldnames=list(out[0]), lineterminator='\n')
            w.writeheader()
            w.writerows(out)
        print(f'{track}: {len(out)} compares -> {sel_path(track)}')


def stage(lane: str) -> None:
    for track in TRACKS:
        src = R / lane / track / 'src'
        src.mkdir(parents=True, exist_ok=True)
        n = missing = 0
        for r in csv.DictReader(open(sel_path(track))):
            redline = R / lane / 'docx' / f'{r["first_key"]}_{lane}.docx'
            if redline.is_file():
                shutil.copyfile(redline, src / f'{r["id"]}.docx')
                n += 1
            else:
                missing += 1
        print(f'{lane} {track}: {n} staged, {missing} without a redline (0 under ITT)')


def score(lane: str, tracks: list[str]) -> None:
    for track in tracks:
        sel = list(csv.DictReader(open(sel_path(track))))
        suffix = f'_{track}_{lane}'
        by_word = R / lane / track / 'by_word'
        kind = TRACKS[track]
        with tempfile.TemporaryDirectory(prefix=f'tracks-{track}-{lane}.') as tmp:
            o, c, work = (Path(tmp) / d for d in ('oracle', 'candidate', 'work'))
            for d in (o, c, work):
                d.mkdir()
            for r in sel:
                (o / f'{r["id"]}.pdf').symlink_to(Path(r['oracle_pdf']).resolve())
                pdf = find_output(by_word, f'{r["id"]}.docx', kind=kind, ext='.pdf', suffix=suffix) \
                    if by_word.is_dir() else None
                if pdf is not None:
                    (c / f'{r["id"]}.pdf').symlink_to(pdf.resolve())
            rows = pipeline.score_folders_plain(o, c, work)
        scores = {}
        for r in sel:
            res = rows.get(r['id'])
            scores[r['id']] = pipeline.overall_from_result(res) if res else None
        scored = [v for v in scores.values() if v is not None]
        itt = [v if v is not None else 0.0 for v in scores.values()]
        summary = {'n': len(sel), 'n_scored': len(scored),
                   'mean': round(statistics.mean(scored), 4) if scored else None,
                   'median': round(statistics.median(scored), 4) if scored else None,
                   'itt_mean': round(statistics.mean(itt), 4), 'itt_median': round(statistics.median(itt), 4),
                   'exact_100': sum(v >= 100 for v in scored), 'at_least_90': sum(v >= 90 for v in scored),
                   'below_50': sum(v < 50 for v in scored)}
        out = R / f'scores_{track}_{lane}_set-redline_1000.json'
        scalars = {k: {f: v for f, v in res.items() if isinstance(v, (int, float, str, bool)) or v is None}
                   for k, res in rows.items()}
        out.write_text(json.dumps({'lane': lane, 'track': track, 'summary': summary, 'scores': scores,
                                   'rows': scalars, 'keys': [r['id'] for r in sel]}, indent=1))
        print(f'{lane} {track}: {summary}')


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'select':
        select()
    elif cmd == 'stage':
        stage(sys.argv[2])
    elif cmd == 'score':
        score(sys.argv[2], sys.argv[3:] or list(TRACKS))
