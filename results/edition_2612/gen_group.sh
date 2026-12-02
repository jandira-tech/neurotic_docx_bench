#!/bin/zsh
# All lanes named in results/edition_2612/work/gen_group.txt, generated at once (restart.sh gen).
cd ${0:A:h}/../..
while read -r l; do [[ -n $l ]] && results/edition_2612/gen.sh $l > /dev/null 2>&1 & done < results/edition_2612/work/gen_group.txt
wait
echo "gen group done $(date -u +%FT%TZ)"
