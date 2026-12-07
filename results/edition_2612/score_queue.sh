#!/bin/zsh
# Score every lane Word has finished (word_done.txt): redlines with results/redlines_0929_full/measure.py
# on set redline_1000 (Word's fresh compares where Word made them again, as the release lanes), tracks
# with tracks.py. A lane already scored is skipped; the loop polls until stopped (score_queue.stop).
#   screen -dmS ndb-score zsh results/edition_2612/score_queue.sh
cd ${0:A:h}/../..
E=results/edition_2612; R=results/redlines_0929_full
# one math thread per scoring worker (6 workers x default thread pools pushed load past 90)
export OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 NUMEXPR_NUM_THREADS=1
while [[ ! -e $E/score_queue.stop ]]; do
  for d in $(cat $E/word_done.txt 2>/dev/null); do
    case $d in
      accept:*|reject:*)
        l=${d#*:}; [[ ${d%%:*} == accept ]] && t=accepted || t=rejected
        [[ -s $R/scores_${t}_${l}_set-redline_1000.json ]] && continue
        echo "$(date -u +%FT%TZ) score $t $l"
        uv run python $E/tracks.py score $l $t 2>&1 | grep -v -E "Warning|swig|Swig" >> $E/logs/score_tracks.log ;;
      *)
        [[ -s $R/scores_${d}_set-redline_1000.json ]] && continue
        echo "$(date -u +%FT%TZ) measure $d"
        BENCH_DEVICE=mps uv run python $R/measure.py --fresh results/compare_regen/out \
          --regen-list results/compare_regen/regen_list.csv --device mps --jobs 6 \
          --sample-csv $R/set-redline_1000.csv $d > $E/logs/measure_$d.log 2>&1
        echo "$(date -u +%FT%TZ) measure $d exit $?" ;;
    esac
  done
  sleep 120
done
