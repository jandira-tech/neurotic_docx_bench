#!/bin/zsh
# word_queue3 (2026-12-18 15:20Z): word_queue2.sh over word_queue_maint.txt only (the maintainers' lanes, then their Accept/Reject tracks, queued 2026-12-18),
# their Accept/Reject tracks left for later, at the user's word), exiting once every one is in word_done.txt.
# word_queue2 (2026-12-18): word_queue.sh plus extra batch passes with a Word restart (see below).
# The edition's one Word driver: export every queued lane's redlines to PDF, one lane at a time.
#   nohup results/edition_2612/word_queue.sh >> results/edition_2612/logs/word_queue.log 2>&1 &
# A lane is queued by appending its name to results/edition_2612/word_queue.txt; a finished lane
# goes to word_done.txt. Per lane: prep_word.py (reuse the PDF of a byte-identical docx, stage the
# rest), then scripts/word_pdf.py — the watchdog driver — in one batch, then one more pass with
# one osascript per document for whatever the batch left. The same flags for every lane, jubarte
# included: --crash-limit 1 (a document that crashes Word gets one pass), --nudge-after 5
# --nudge-wait 1 --empty-limit 10 (#107), --timeout 300. Logs: logs/<lane>.word_pdf*.log.
# Touch results/edition_2612/word_queue.stop to stop after the current lane.
set -u
E=results/edition_2612
R=results/redlines_0929_full
touch $E/word_queue_maint.txt $E/word_done.txt
while true; do
  [[ -e $E/word_queue.stop ]] && { echo "$(date -u +%FT%TZ) stop file seen"; exit 0; }
  # the first queued lane that is ready: its generation finished (the generate log ends in an exit
  # line); a track (accept:/reject:) once its lane has been exported
  lane=""
  for c in $(grep -v -x -F -f $E/word_done.txt $E/word_queue_maint.txt | grep -v '^\s*$'); do
    case $c in
      accept:*|reject:*) grep -q -x -F "${c#*:}" $E/word_done.txt && { lane=$c; break; } ;;
      *) tail -1 $E/logs/$c.generate.log 2>/dev/null | grep -q " exit 0 " && { lane=$c; break; } ;;
    esac
  done
  if [[ -z $lane ]]; then
    [[ -z $(grep -v -x -F -f $E/word_done.txt $E/word_queue_maint.txt | grep -v '^\s*$') ]] && { echo "$(date -u +%FT%TZ) word_queue3: every maintainer lane exported"; exit 0; }
    sleep 60; continue
  fi
  # tracks (2026-12-18, evening): run under the Word lock another session's wb.sh uses, so the two take turns
  case $lane in
    accept:*|reject:*)
      MK=/private/tmp/claude-501/s/202848147176/scratchpad/mk
      while pgrep -f "scripts/word_pdf.py" >/dev/null; do
        echo "$(date -u +%FT%TZ) another session is running word_pdf.py; waiting"; sleep 300
      done
      if [[ -d $MK ]]; then
        own=0; idle=0
        while true; do
          mkdir $MK/word.lock 2>/dev/null && { own=1; break; }
          # a word.lock left with no wb.sh alive for 10 min is stale: go on with the kernel lock alone
          if pgrep -f "scratchpad/mk/wb.sh" >/dev/null; then idle=0; else idle=$((idle+15)); fi
          (( idle >= 600 )) && { echo "$(date -u +%FT%TZ) $lane: word.lock left with no wb.sh for 10 min; using the kernel lock alone"; break; }
          sleep 15
        done
        echo "$(date -u +%FT%TZ) $lane: holding the shared Word lock"
        /usr/bin/lockf -t 86400 $MK/word.flock zsh $E/track_one.sh $lane; rc=$?
        (( own )) && rmdir $MK/word.lock 2>/dev/null
      else
        zsh $E/track_one.sh $lane; rc=$?
      fi
      if (( rc == 1 )); then
        echo "$(date -u +%FT%TZ) Word's revisions display is not the oracle's; queue stopped"; touch $E/word_queue.stop; exit 3
      elif (( rc != 0 )); then
        echo "$(date -u +%FT%TZ) $lane: canary got no PDF (rc $rc); retrying in 10 min"; sleep 600
      fi
      continue ;;
  esac
  # one Word driver at a time: between lanes this queue runs none, so any word_pdf.py now is another
  # session's (e.g. a baseline export); wait until it is gone
  # 2026-12-18: another session drives Word through its own wb.sh with no WordLock; so also wait while
  # Word holds any document other than a blank DocumentN (this queue leaves Word with none between lanes)
  while pgrep -f "scripts/word_pdf.py|scratchpad/mk/wb.sh" >/dev/null || \
        timeout 20 osascript -e 'if application "Microsoft Word" is running then tell application "Microsoft Word" to get name of every document' 2>/dev/null | tr ',' '\n' | sed 's/^ *//' | grep -v -E '^(Document[0-9]+)?$' | grep -q .; do
    echo "$(date -u +%FT%TZ) another session is driving Word (word_pdf.py / wb.sh, or Word holds its documents); waiting"
    sleep 300
  done
  # a real Apple event (`version` is answered locally by osascript): wait until Word takes one
  until timeout 20 osascript -e 'tell application "Microsoft Word" to count documents' >/dev/null 2>&1; do
    echo "$(date -u +%FT%TZ) Word does not answer Apple events (an Automation prompt pending?); waiting"
    sleep 300
  done
  # Word must draw revisions as it drew the oracle (inline, no balloons): checked before every lane
  # exit 1 = balloons (stop: Word's display must be reset by hand); exit 2 = no PDF (Word busy or
  # unanswering, e.g. under heavy load on 2026-12-03): wait and ask again
  $E/word_canary.sh >> $E/logs/word_queue.log 2>&1; rc=$?
  if (( rc == 1 )); then
    echo "$(date -u +%FT%TZ) Word's revisions display is not the oracle's; queue stopped (see word_canary.sh)"
    touch $E/word_queue.stop; exit 3
  elif (( rc != 0 )); then
    echo "$(date -u +%FT%TZ) canary got no PDF (Word busy?); retrying in 10 min"; sleep 600; continue
  fi
  case $lane in
    accept:*|reject:*)  # a track: Word accepts / rejects every change of the lane's staged redlines (tracks.py)
      t=${lane%%:*}; l=${lane#*:}; [[ $t == accept ]] && track=accepted || track=rejected
      [[ $t == accept ]] && mode=(--accept-all --accept-suffix _${track}_$l) || mode=(--reject-all --reject-suffix _${track}_$l)
      uv run python $E/tracks.py stage $l 2>&1 | grep -v Warning
      for pass in 1 2; do
        echo "$(date -u +%FT%TZ) $lane: batch pass $pass"
        uv run --script scripts/word_pdf.py --src $R/$l/$track/src --out $R/$l/$track/by_word ${mode[@]} \
          --timeout 300 --crash-limit 1 --nudge-after 5 --nudge-wait 1 --empty-limit 10 --label ${t}-$l --revisions-view inline \
          --no-check-preset --lock-wait 86400 --log $E/logs/$l.$track.word_pdf.$pass.log > $E/logs/$l.$track.word_pdf.$pass.out 2>&1
        echo "$(date -u +%FT%TZ) $lane: pass $pass exit $?"
      done
      echo $lane >> $E/word_done.txt
      continue ;;
  esac
  echo "$(date -u +%FT%TZ) lane $lane: prep"
  uv run python $E/prep_word.py $lane 2>&1 | grep -v Warning
  src=$E/work/$lane/word_src
  # word_queue3: hold back the files Word for Windows could not render (rdocx-0.18.0, 2026-12-18: such files hang
  # Word for Mac and each hang loses ~10 healthy files; with them held back the batch exported 154 in one pass).
  # Applied only once the lane's Windows renders are linked (pdf_by_wordwin holds at least half the lane).
  uv run python $E/hold_suspects.py $lane 2>&1 | grep -v Warning
  flags=(--out $R/$lane/pdf_by_word --timeout 300 --crash-limit 1 --nudge-after 5 --nudge-wait 1
         --empty-limit 10 --label $lane --revisions-view inline --no-check-preset --lock-wait 86400)
  echo "$(date -u +%FT%TZ) lane $lane: batch ($(ls $src | wc -l | tr -d ' ') staged)"
  uv run --script scripts/word_pdf.py --src $src ${flags[@]} --log $E/logs/$lane.word_pdf.log \
    > $E/logs/$lane.word_pdf.out 2>&1
  echo "$(date -u +%FT%TZ) lane $lane: batch exit $?"
  uv run --script scripts/word_pdf.py --src $src ${flags[@]} --no-one-osascript \
    --log $E/logs/$lane.word_pdf.retry.log > $E/logs/$lane.word_pdf.retry.out 2>&1
  echo "$(date -u +%FT%TZ) lane $lane: retry exit $?"
  # 2026-12-18 (word_queue2): some lanes' files hang Word for Mac (rdocx 0.18.0: an open that never returns;
  # after the AppleEvent timeout Word answers but opens nothing until it is restarted), so the batch loses
  # ~10 files per hang and the serial retry, which never restarts Word, loses the rest. While a pass still
  # exports something, quit Word and run the batch again over the same staged folder (word_pdf.py skips
  # what is already exported; prep_word is not rerun here, so trimmed names are never staged twice).
  ndocx=$(ls $R/$lane/docx/*.docx 2>/dev/null | wc -l | tr -d ' ')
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
  uv run python $E/prep_word.py $lane 2>&1 | grep -v Warning
  # word_pdf.py exits 0 when Word never answers (90 s warm-up); such a lane exported nothing and must
  # not be marked done, or the score queue would count every redline as a failure (2026-12-04, mcp)
  if grep -q "Word did not become responsive" $E/logs/$lane.word_pdf.out $E/logs/$lane.word_pdf.retry.out 2>/dev/null \
     && grep -q "Word did not become responsive" $E/logs/$lane.word_pdf.retry.out; then
    echo "$(date -u +%FT%TZ) lane $lane: Word never answered; not marked done, retrying in 10 min"; sleep 600; continue
  fi
  echo $lane >> $E/word_done.txt
done
