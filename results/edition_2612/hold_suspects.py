"""word_queue3 helper: move a lane's staged docx whose Windows render is missing out of word_src.

    uv run python results/edition_2612/hold_suspects.py <lane>

A staged ``word_src/<stem>.docx`` whose ``<lane>/pdf_by_wordwin/<stem>.pdf`` does not exist moves to
``word_src_held/``; it is never exported on the Mac and counts as a Word failure there, as on Windows. Does
nothing while ``pdf_by_wordwin`` holds fewer than half the lane's docx (Windows not linked yet). Prints counts.
"""
import shutil, sys
from pathlib import Path
lane = sys.argv[1]
R = Path('results/redlines_0929_full') / lane
src = Path('results/edition_2612/work') / lane / 'word_src'
held = src.parent / 'word_src_held'
win = {p.stem for p in (R / 'pdf_by_wordwin').glob('*.pdf')} if (R / 'pdf_by_wordwin').is_dir() else set()
ndocx = len(list((R / 'docx').glob('*.docx')))
if len(win) * 2 < ndocx:
    print(f'{lane}: {len(win)} Windows renders of {ndocx}; nothing held back')
    sys.exit(0)
held.mkdir(exist_ok=True)
moved = 0
for f in sorted(src.glob('*.docx')):
    if f.stem not in win:
        shutil.move(str(f), held / f.name)
        moved += 1
print(f'{lane}: held back {moved} staged docx with no Windows render ({len(win)} of {ndocx} rendered there)')
