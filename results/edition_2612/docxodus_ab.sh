#!/bin/zsh
# A/B of the bench's docxodus DOCX->PDF call on 40 documents of convert_1000 (seeded, by state):
#   A current: --review-profile markup --markup-presentation word --comments margin
#              --comment-column-placement balloons (+ --markup-mode default: mixed) --font-directory <substitutes>
#   B inline:  A + --markup-mode inline (Word's oracle draws revisions inline: no "Formatted:" balloons)
#   C fonts:   B + --font-directory <Word's DFonts without the East Asian families: 83 MB, under docxodus's 128 MB fontTotalBytes cap> first
# Each config's PDFs are scored with `bench docx-to-pdf --score-only --no-store`.
cd ${0:A:h}/../..
E=results/edition_2612; W=$E/work/docxodus_ab; DX=$E/bin/docxodus-export-17.1.0/node_modules/.bin/docxodus
SUB=$HOME/.cache/neurotic-docx-bench/docxodus-fonts; DF=$HOME/.cache/neurotic-docx-bench/docxodus-word-fonts
.venv/bin/python - > $W/sample.csv <<'PY'
import csv, random
rows = list(csv.DictReader(open('results/sets/convert_1000.csv')))
rng = random.Random(20261203); out = []
for st, k in (('clean', 16), ('tracking_without_comments', 16), ('with_comments_tracking', 6), ('with_comments_clean', 2)):
    pool = sorted((r for r in rows if r['state'] == st), key=lambda r: r['stem']); out += rng.sample(pool, k)
for r in out: print(f"{r['stem']},{r['docx']}")
PY
base=(--to pdf --review-profile markup --markup-presentation word --comments margin --comment-column-placement balloons --timeout 180000)
for cfg in ${=CFGS:-A B C}; do
  mkdir -p $W/$cfg
  case $cfg in A) extra=(--font-directory $SUB);; B) extra=(--markup-mode inline --font-directory $SUB);;
               C) extra=(--markup-mode inline --font-directory $DF --font-directory $SUB);; esac
  while IFS=, read -r stem docx; do
    [[ -s $W/$cfg/$stem.pdf ]] || $DX convert $docx --output $W/$cfg/$stem.pdf ${base[@]} ${extra[@]} > $W/$cfg/$stem.log 2>&1
  done < $W/sample.csv
  F=(); while IFS=, read -r stem docx; do F+=(--files-list $docx); done < $W/sample.csv
  uv run bench docx-to-pdf --score-only --tool docxodus --location-to-score $W/$cfg --origin list ${F[@]} \
    --json $W/score_$cfg.json --work-dir $W/work_$cfg --jobs 7 --no-store > $W/score_$cfg.log 2>&1
  .venv/bin/python -c "import json;t=json.load(open('$W/score_$cfg.json'))['tools']['docxodus'];print('$cfg', 'pdfs', len(__import__('glob').glob('$W/$cfg/*.pdf')), 'scored', t['n_scored'], 'mean', t['mean'], 'median', t['median'])"
done
