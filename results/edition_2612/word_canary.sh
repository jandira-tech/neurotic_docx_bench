#!/bin/zsh
# Is Word drawing revisions the way it drew the oracle (inline: no balloon pane)? Exports a redline that
# holds a formatting change (w:rPrChange) and fails when its PDF carries a "Formatted:" balloon — the
# sign that Word's markup display was switched to balloons (as another session's driver did on
# 2026-12-02, making every export of that day differ from the oracle). Exit 0 = inline, 1 = balloons,
# 2 = no PDF. Run by word_queue.sh before every lane. It exports with --revisions-view inline, as the
# queue does, so it checks that what the queue exports is inline whatever view another job left Word in.
cd ${0:A:h}/../..
E=results/edition_2612
rm -f $E/canary/out/*.pdf(N) $E/canary/out/manifest.jsonl(N)
uv run --script scripts/word_pdf.py --src $E/canary/src --out $E/canary/out --timeout 300 --label canary --revisions-view inline \
  --no-check-preset --lock-wait 86400 --log $E/logs/word_canary.log > /dev/null 2>&1
pdf=($E/canary/out/*.pdf(N))
(( ${#pdf} )) || { echo "canary: no PDF"; exit 2; }
.venv/bin/python -c "
import sys, pymupdf
t=''.join(p.get_text() for p in pymupdf.open(sys.argv[1]))
sys.exit(1 if 'Formatted:' in t else 0)" $pdf[1] && { echo "canary: inline (as the oracle)"; exit 0; }
echo "canary: BALLOONS - Word's revisions display differs from the oracle's"; exit 1
