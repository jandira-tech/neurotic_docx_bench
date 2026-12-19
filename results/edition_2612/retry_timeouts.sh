#!/bin/zsh
# Re-run, one lane at a time, the lanes whose generation lost items to a timeout or a host watchdog
# while the machine was overloaded (load 40-90 during the first pass). A re-run attempts only items
# without an output (refusals are deterministic and refuse again). Each re-run is a line in
# results/edition_2612/retries.jsonl with the failures before and after. folio logs per pair, so its
# timeout lines are moved to logs/folio_redlines.timeouts.jsonl first (kept, not deleted).
#   screen -dmS ndb-retry zsh results/edition_2612/retry_timeouts.sh
cd ${0:A:h}/../..
E=results/edition_2612; R=results/redlines_0929_full
count() { .venv/bin/python -c "
import json,sys,re
try: f=json.load(open('$R/$1/generate_failures.json'))
except Exception: f=[]
print(len(f), sum(1 for x in f if re.search(r'timeout|timed out|watchdog|no answer', x.get('error',''), re.I)))"; }
for l in ${=@:-folio-0.89.0 jubarte-0.21.0-inproc jubarte-js-0.2.0-mcp python-redlines-3.0.0-ooxmlpowertools safe-docx-0.26.1 superdoc-2.34.0 superdoc-node-2.34.0}; do
  if [[ $l == folio-0.89.0 ]]; then
    .venv/bin/python - <<'PY'
import json, pathlib
log = pathlib.Path('results/edition_2612/logs/folio_redlines.jsonl')
keep, moved = [], []
for line in log.read_text().splitlines():
    r = json.loads(line)
    (moved if 'timeout' in (r.get('strict', {}).get('status'), r.get('emit', {}).get('status')) else keep).append(line)
if moved:
    with open('results/edition_2612/logs/folio_redlines.timeouts.jsonl', 'a') as fh:
        fh.write('\n'.join(moved) + '\n')
    log.write_text('\n'.join(keep) + '\n')
print('folio timeouts moved aside:', len(moved))
PY
    before="$(.venv/bin/python -c "print(sum(1 for l in open('$E/logs/folio_redlines.timeouts.jsonl')))") timeouts moved"
  else
    before=$(count $l)
  fi
  t0=$(date -u +%FT%TZ)
  $E/gen.sh $l > /dev/null 2>&1
  after=$(count $l)
  [[ $l == folio-0.89.0 ]] && after="$(ls $R/folio-0.89.0/docx | wc -l | tr -d ' ') strict / $(ls $R/folio-0.89.0-emit/docx | wc -l | tr -d ' ') emit redlines"
  echo "{\"lane\": \"$l\", \"started\": \"$t0\", \"ended\": \"$(date -u +%FT%TZ)\", \"before\": \"$before\", \"after\": \"$after\", \"load\": \"$(uptime | sed 's/.*averages: //')\"}" >> $E/retries.jsonl
done
