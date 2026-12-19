#!/bin/zsh
# One Accept/Reject track for word_queue3.sh, run while holding the Word lock another session's wb.sh takes
# (lockf on its mk/word.flock, plus its mk/word.lock directory), so the two never drive Word at once
# (2026-12-18: polling for wb.sh raced it and the canary opened beside its documents).
# usage: track_one.sh accept:<lane>|reject:<lane>; exit 0 = exported (lane appended to word_done.txt),
# 1 = balloons (stop), 2 = canary got no PDF (retry later).
cd ${0:A:h}/../..
set -u
E=results/edition_2612; R=results/redlines_0929_full
lane=$1; t=${lane%%:*}; l=${lane#*:}; [[ $t == accept ]] && track=accepted || track=rejected
$E/word_canary.sh >> $E/logs/word_queue.log 2>&1; rc=$?
(( rc == 0 )) || exit $rc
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
