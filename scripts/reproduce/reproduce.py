"""Reproduce one lane of the neurotic docx bench (edition 2026-12) from a fresh clone, for the tool's maintainers.

    uv run python scripts/reproduce/reproduce.py --list                     # every lane, its tool and track
    uv run python scripts/reproduce/reproduce.py --lane wordcraft-cli-0.19.1 --fetch-only
    uv run python scripts/reproduce/reproduce.py --lane wordcraft-cli-0.19.1  # fetch, run, score
    uv run python scripts/reproduce/reproduce.py --lane docxodus-17.1.0 --track redline

What it does, in order:

1. Downloads the fixtures the lane is scored on from the public dataset
   https://huggingface.co/datasets/arthrod/neurotic_docx_bench-fixtures (ODC-By; no login): for a conversion
   lane the 1000 DOCX of ``results/sets/convert_1000.csv`` and Word's PDF of each (the oracle); for a redline
   lane the 1000 base/next pairs of ``results/sets/redline_1000.csv`` and Word's compare of each pair. It also
   fetches the corpus documents that came from the tool's own repository (``--origin``; see ORIGINS), so you can
   check us on files you know. Every file is checked against the sha256 the set records; a mismatch stops the run.
2. Runs the lane exactly as the edition did: ``results/edition_2612/convert.sh <lane>`` or
   ``results/edition_2612/gen.sh <lane>`` (the tool must be installed as RUN.md describes for that lane;
   ``install.sh`` holds the pinned installs).
3. Scores it. Conversions: ``bench docx-to-pdf --score-only`` against Word's PDFs (convert.sh does this).
   Redlines: Microsoft Word on macOS prints each redline to PDF (``scripts/word_pdf.py``; Word is the only
   renderer that draws tracked changes as Word does), then ``results/redlines_0929_full/measure.py``. Without Word,
   stop after ``--no-score`` and send us the DOCX: we print them and send the scores back.
4. Prints the ITT mean (failures count 0) beside the edition's published figure, and the mean over the fixtures from
   your repository.

If a number differs from ours, or a lane is configured worse than your tool allows, please open an issue on
https://github.com/jandira-tech/neurotic_docx_bench with the command and its output: we fix the bench, re-run the
lane and credit the report in the CHANGELOG.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E = ROOT / 'results/edition_2612'
R = ROOT / 'results/redlines_0929_full'
FIXTURES_REPO = 'arthrod/neurotic_docx_bench-fixtures'

# Corpus documents that came from a tool's own repository, matched on their origin names (corpus/word/documents.csv,
# column ``names``) or their set (column ``sets``).
ORIGINS = {
    'superdoc/docx-editor': (r'^super_editor__|superdoc', 'word_redlines_superdoc'),
    'eigenpal/docx-editor': (r'^eigenpal', None),
}


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def meta() -> list[dict]:
    return json.loads((E / 'lanes_meta.json').read_text())


def wanted(track: str, repo: str | None) -> tuple[dict[str, str], set[str]]:
    """{corpus path: sha256} the lane needs, and the stems/keys that come from ``repo``."""
    need: dict[str, str] = {}
    if track == 'convert':
        for r in csv.DictReader((ROOT / 'results/sets/convert_1000.csv').open()):
            need[r['docx']] = r['docx_sha256']
            need[r['word_pdf']] = r['word_pdf_sha256']
    else:
        for r in csv.DictReader((ROOT / 'results/sets/redline_1000.csv').open()):
            for col in ('base', 'next', 'docx', 'pdf'):
                if r[col].startswith('corpus/'):
                    need[r[col]] = r[f'{col}_sha256']
    own: set[str] = set()
    if repo in ORIGINS:
        pat, set_name = ORIGINS[repo]
        for d in csv.DictReader((ROOT / 'corpus/word/documents.csv').open()):
            names, sets = d['names'].split(';'), d['sets'].split(';')
            if any(re.search(pat, n) for n in names) or (set_name and set_name in sets):
                need[f"corpus/word/{d['docx']}"] = d['sha256']
                if d['pdf']:
                    need.setdefault(f"corpus/word/{d['pdf']}", '')  # the manifest check covers it
                own.add(Path(d['docx']).stem)
    return need, own


def fetch(need: dict[str, str], revision: str | None) -> None:
    from huggingface_hub import snapshot_download

    todo = sorted(p for p, h in need.items() if not (ROOT / p).is_file() or (h and sha256(ROOT / p) != h))
    print(f'{len(need)} fixtures needed, {len(todo)} to download from {FIXTURES_REPO}')
    for i in range(0, len(todo), 400):  # corpus/word/X lives at word/X in the dataset
        snapshot_download(FIXTURES_REPO, repo_type='dataset', revision=revision, local_dir=ROOT / 'corpus',
                          allow_patterns=[p.removeprefix('corpus/') for p in todo[i:i + 400]])
    bad = [p for p, h in need.items() if not (ROOT / p).is_file() or (h and sha256(ROOT / p) != h)]
    if bad:
        sys.exit(f'refused: {len(bad)} fixtures missing or not matching their sha256, e.g. {bad[:3]}')
    print('all fixtures present and sha256-verified')


def run(cmd: list[str], **kw) -> None:
    print('$', ' '.join(cmd), flush=True)
    rc = subprocess.call(cmd, cwd=ROOT, **kw)
    if rc:
        sys.exit(f'exit {rc}: {" ".join(cmd)}')


def ours(lane: str, track: str) -> tuple[Path, float | None, dict[str, float]]:
    if track == 'convert':
        p = ROOT / f'results/docx_to_pdf_{lane}_set-convert_1000.json'
    else:
        p = R / f'scores_{lane}_set-redline_1000.json'
    if not p.is_file():
        return p, None, []
    d = json.loads(p.read_text())
    if track == 'convert':
        t = next(iter((d.get('tools') or {}).values()), {})
        return p, t.get('mean'), dict(t.get('per_doc') or {})  # stem -> score
    from neurotic_docx_bench import pipeline  # the per-pair score measure.py averages

    return p, d['summary'].get('overall_itt', {}).get('mean'), {
        k: pipeline.overall_from_result(r) for k, r in (d.get('rows') or {}).items()}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--lane', help='a lane name (see --list)')
    ap.add_argument('--track', choices=('convert', 'redline'), help='needed when a lane name is in both tracks')
    ap.add_argument('--list', action='store_true', help='list the lanes and exit')
    ap.add_argument('--revision', help='a commit or tag of the fixtures dataset (default: main)')
    ap.add_argument('--fetch-only', action='store_true', help='download and verify the fixtures, run nothing')
    ap.add_argument('--no-score', action='store_true', help='make the PDFs or redlines but do not score them')
    a = ap.parse_args(argv)
    rows = meta()
    if a.list or not a.lane:
        for r in rows:
            print(f"{r['track']:8} {r['lane']:42} {r['tool']} ({r['repo'] or 'calibration'})")
        return 0
    hits = [r for r in rows if r['lane'] == a.lane and (not a.track or r['track'] == a.track)]
    if len(hits) != 1:
        sys.exit(f'{a.lane}: {"no such lane" if not hits else "in both tracks; pass --track"}')
    lane = hits[0]
    track = lane['track']
    print(f"{lane['lane']} [{track}]: {lane['package']} ({lane['repo']})")

    need, own = wanted(track, lane['repo'])
    fetch(need, a.revision)
    if own:
        print(f'{len(own)} corpus documents come from {lane["repo"]}')
    if track == 'redline' and not (ROOT / 'results/compare_regen/regen_list.csv').is_file():
        from neurotic_docx_bench import (
            hub,  # Word's fresh compares, which measure.py prefers as the oracle
        )

        ids = hub.fetch_compare_regen(ROOT / hub.DEFAULT_COMPARE_REGEN, api=hub.default_api())
        print(f'{len(ids)} fresh Word compares fetched into results/compare_regen')
    if a.fetch_only:
        return 0

    published_path, published, _ = ours(lane['lane'], track)
    if published_path.is_file():  # keep the edition's figures to compare against; the run writes a fresh file
        keep = published_path.with_suffix('.published.json')
        keep.write_bytes(published_path.read_bytes())
        published_path.unlink()
    if track == 'convert':
        run(['zsh', str(E / 'convert.sh'), lane['lane']])
    else:
        run(['zsh', str(E / 'gen.sh'), lane['lane']])
        if a.no_score:
            print(f"redlines in {R / lane['lane'] / 'docx'}")
            return 0
        if sys.platform != 'darwin':
            sys.exit('scoring redlines needs Microsoft Word on macOS (scripts/word_pdf.py); rerun with --no-score '
                     'and send us the DOCX')
        run(['uv', 'run', '--script', 'scripts/word_pdf.py', '--src', str(R / lane['lane'] / 'docx'),
             '--out', str(R / lane['lane'] / 'pdf_by_word'), '--timeout', '300'])
        run(['uv', 'run', 'python', str(R / 'measure.py'), '--fresh', 'results/compare_regen/out',
             '--regen-list', 'results/compare_regen/regen_list.csv', '--jobs', '4',
             '--sample-csv', str(R / 'set-redline_1000.csv'), lane['lane']])

    _, mine, scored = ours(lane['lane'], track)
    print(f"\n{lane['lane']}: ITT mean {mine if mine is None else round(mine, 2)} "
          f"(edition 2026-12 published: {published if published is None else round(published, 2)})")
    if own and scored:
        vals = [v or 0.0 for k, v in scored.items() if any(o in k for o in own)]
        if vals:
            print(f'over the {len(vals)} scored fixtures from {lane["repo"]}: mean {sum(vals) / len(vals):.2f}')
        else:
            print(f'none of the {len(own)} documents from {lane["repo"]} is in this set; they are downloaded for '
                  'you to inspect')
    print('\nIf anything here disagrees with the edition, or the lane is not configured the way you would '
          'configure it, open an issue at https://github.com/jandira-tech/neurotic_docx_bench')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
