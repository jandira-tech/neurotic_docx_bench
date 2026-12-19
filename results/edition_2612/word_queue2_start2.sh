#!/bin/zsh
# 2026-12-18 15:10Z, second hand-over (replaces word_queue2_start.sh, which ran one extra pass with no gain).
# rdocx-0.18.0's Mac export: the 3 files that timed out on the Mac are among the 24 Word for Windows could not
# render either, and each hang costs the batch ~10 healthy files. So the 176 files Word for Windows rendered go
# first (word_src_winok), with a Word restart before every pass while a pass still adds PDFs, then the 24 others
# (word_src_winfail), each still tried. Then word_queue2.sh runs the rest of the queue.
set -u
E=results/edition_2612; R=results/redlines_0929_full
lane=rdocx-0.18.0
ndocx=$(ls $R/$lane/docx/*.docx | wc -l | tr -d ' ')
for part in winok winfail; do
  src=$E/work/$lane/word_src_$part
  flags=(--out $R/$lane/pdf_by_word --timeout 300 --crash-limit 1 --nudge-after 5 --nudge-wait 1
         --empty-limit 10 --label $lane --revisions-view inline --no-check-preset --lock-wait 86400)
  for extra in 1 2 3 4 5 6 7 8 9 10 11 12; do
    before=$(find $R/$lane/pdf_by_word -name '*.pdf' | wc -l | tr -d ' ')
    (( before >= ndocx )) && break
    echo "$(date -u +%FT%TZ) lane $lane: $part pass $extra ($before of $ndocx PDFs); restarting Word first"
    timeout 30 osascript -e 'tell application "Microsoft Word" to quit saving no' >/dev/null 2>&1
    sleep 5; pkill -x 'Microsoft Word'; sleep 5; pkill -9 -x 'Microsoft Word'; sleep 3
    open -g -a '/Applications/Microsoft Word.app'; sleep 15
    uv run --script scripts/word_pdf.py --src $src ${flags[@]} --log $E/logs/$lane.word_pdf.$part$extra.log \
      > $E/logs/$lane.word_pdf.$part$extra.out 2>&1
    after=$(find $R/$lane/pdf_by_word -name '*.pdf' | wc -l | tr -d ' ')
    echo "$(date -u +%FT%TZ) lane $lane: $part pass $extra exit, $after of $ndocx PDFs"
    (( after <= before )) && break
  done
done
exec zsh $E/word_queue2.sh
