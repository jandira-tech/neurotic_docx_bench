#!/bin/zsh
# 2026-12-18: after word_queue3.sh exports Word for Mac's Accept/Reject All of the four maintainer redline lanes,
# score each track (tracks.py scores in a temporary folder, so no rasters stay) and rebuild both edition reports.
cd /Users/arthrod/_projects/neurotic_docx_bench
E=results/edition_2612
lanes=(rdocx-0.18.0 rdocx-0.18.0-best-effort weavon-0.3.1 genoffice-0.14.953)
need=(); for l in $lanes; do need+=(accept:$l reject:$l); done
until (( $(grep -c -x -F -f <(print -l $need) $E/word_done.txt) == ${#need} )); do sleep 600; done
echo "$(date -u +%FT%TZ) all ${#need} track exports done; scoring"
for l in $lanes; do
  uv run python $E/tracks.py score $l accepted rejected 2>&1 | grep -v Warning
done
uv run python $E/report.py 2>&1 | tail -2
uv run python scripts/winword_report.py 2>&1 | tail -2
echo "$(date -u +%FT%TZ) score_maint_tracks: done"
