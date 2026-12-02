#!/bin/zsh
# The conversion lanes named in results/edition_2612/work/convert_group.txt, one at a time; a lane whose
# report exists is skipped (restart.sh convert).
cd ${0:A:h}/../..
while read -r l; do
  [[ -z $l || -s results/docx_to_pdf_${l}_set-convert_1000.json ]] && continue
  results/edition_2612/convert.sh $l < /dev/null
done < results/edition_2612/work/convert_group.txt
echo "convert group done $(date -u +%FT%TZ)"
