"""Before Word: reuse the PDF of a byte-identical redline, stage the rest for scripts/word_pdf.py.

    uv run python results/edition_2612/prep_word.py <lane> [--from LANE ...]

For every ``results/redlines_0929_full/<lane>/docx/<key>_<lane>.docx`` that has no PDF yet
(``word_outputs.find_output``, measure.py's own lookup):

* if a docx with the same sha256 exists in another lane (``--from``, default every lane folder
  of redlines_0929_full holding both ``docx/`` and ``pdf_by_word/``) and Word has exported
  that docx, its PDF is copied to ``<lane>/pdf_by_word/<key>_<lane>.pdf`` — Word rendered
  those exact bytes already, which is the content cache's rule (a render is keyed by its
  input's sha256) — and one line goes to ``<lane>/reused.jsonl`` (docx, sha256, source PDF
  and its sha256);
* otherwise the docx is copied into ``results/edition_2612/work/<lane>/word_src/`` for the
  Word batch (copies, so word_pdf.py's long-name trim renames the copy, never the lane's own
  file).

Prints how many were reused, staged and already done. Idempotent.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from neurotic_docx_bench.word_outputs import find_output

R = Path('results/redlines_0929_full')
WORK = Path('results/edition_2612/work')


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def lane_pdf(lane_dir: Path, docx_name: str) -> Path | None:
    return find_output(lane_dir / 'pdf_by_word', docx_name, kind='pdf', ext='.pdf')


def index(lanes: list[Path]) -> dict[str, Path]:
    """sha256 of a docx -> the PDF Word made of it, over the given lane folders."""
    out: dict[str, Path] = {}
    for lane_dir in lanes:
        if not (lane_dir / 'pdf_by_word').is_dir():
            continue
        for docx in sorted((lane_dir / 'docx').glob('*.docx')):
            pdf = lane_pdf(lane_dir, docx.name)
            if pdf is not None and pdf.stat().st_size > 0:
                out.setdefault(sha(docx), pdf)
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('lane')
    ap.add_argument('--from', dest='sources', action='append', default=[],
                    help='a lane to reuse PDFs from (repeatable; default every lane)')
    args = ap.parse_args()
    target = R / args.lane
    pdf_dir = target / 'pdf_by_word'
    pdf_dir.mkdir(parents=True, exist_ok=True)
    stage = WORK / args.lane / 'word_src'
    stage.mkdir(parents=True, exist_ok=True)
    sources = [R / s for s in args.sources] or [
        p for p in sorted(R.iterdir()) if p.is_dir() and p.name != args.lane and (p / 'docx').is_dir()]
    known = index(sources)
    done = reused = staged = 0
    with (target / 'reused.jsonl').open('a') as log:
        for docx in sorted((target / 'docx').glob('*.docx')):
            if lane_pdf(target, docx.name) is not None:
                done += 1
                continue
            digest = sha(docx)
            src = known.get(digest)
            if src is not None:
                dest = pdf_dir / f'{docx.stem}.pdf'
                shutil.copyfile(src, dest)
                log.write(json.dumps({'docx': docx.name, 'docx_sha256': digest, 'from_pdf': str(src),
                                      'pdf_sha256': sha(dest), 'at': datetime.now(UTC).isoformat()}) + '\n')
                reused += 1
            else:
                dest = stage / docx.name
                if not dest.exists():
                    shutil.copyfile(docx, dest)
                staged += 1
    print(f'{args.lane}: {done} already exported, {reused} reused from identical docx, '
          f'{staged} staged for Word in {stage}')


if __name__ == '__main__':
    main()
