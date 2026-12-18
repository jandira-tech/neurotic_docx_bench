#!/bin/zsh
# 2026-12-18: hand-over from word_queue.sh to word_queue2.sh. Waits for the old queue (screen ndb-wordq-rdocx,
# stopped by word_queue.stop after rdocx-0.18.0), gives rdocx-0.18.0 the extra batch passes word_queue2 gives
# every lane (it was already marked done by the old queue), then runs word_queue2 for the rest of the queue.
set -u
E=results/edition_2612; R=results/redlines_0929_full
while screen -ls | grep -q ndb-wordq-rdocx; do sleep 30; done
rm -f $E/word_queue.stop
lane=rdocx-0.18.0; src=$E/work/$lane/word_src
flags=(--out $R/$lane/pdf_by_word --timeout 300 --crash-limit 1 --nudge-after 5 --nudge-wait 1
       --empty-limit 10 --label $lane --revisions-view inline --no-check-preset --lock-wait 86400)
ndocx=$(ls $R/$lane/docx/*.docx | wc -l | tr -d ' ')
for extra in 1 2 3 4 5 6 7 8 9 10 11 12; do
  before=$(find $R/$lane/pdf_by_word -name '*.pdf' | wc -l | tr -d ' ')
  (( before >= ndocx )) && break
  echo "$(date -u +%FT%TZ) lane $lane: extra pass $extra ($before of $ndocx PDFs); restarting Word first"
  timeout 30 osascript -e 'tell application "Microsoft Word" to quit saving no' >/dev/null 2>&1
  sleep 5; pkill -x 'Microsoft Word'; sleep 5; pkill -9 -x 'Microsoft Word'; sleep 3
  open -g -a '/Applications/Microsoft Word.app'; sleep 15
  uv run --script scripts/word_pdf.py --src $src ${flags[@]} --log $E/logs/$lane.word_pdf.extra$extra.log \
    > $E/logs/$lane.word_pdf.extra$extra.out 2>&1
  after=$(find $R/$lane/pdf_by_word -name '*.pdf' | wc -l | tr -d ' ')
  echo "$(date -u +%FT%TZ) lane $lane: extra pass $extra exit, $after of $ndocx PDFs"
  (( after <= before )) && break
done
exec zsh $E/word_queue2.sh
