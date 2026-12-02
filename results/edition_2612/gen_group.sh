#!/bin/zsh
# All lanes named in results/edition_2612/work/gen_group.txt, each in a screen session of its own
# (ndb-gen-<lane>), so every gen.sh outlives this script and logs its own exit line (restart.sh gen).
cd ${0:A:h}/../..
while read -r l; do
  [[ -n $l ]] && screen -dmS ndb-gen-$l zsh -c "results/edition_2612/gen.sh $l > /dev/null 2>&1"
done < results/edition_2612/work/gen_group.txt
