#!/bin/zsh
# unoserver 3.7 redline lane (unoserver_lane.py), 2 shards, each its own container and LibreOffice.
#   results/edition_2612/unoserver_lane.sh      (from the bench root; image: bin/unoserver-3.7/Dockerfile)
set -u
docker image inspect ndb/unoserver:3.7 >/dev/null 2>&1 || docker build -q -t ndb/unoserver:3.7 results/edition_2612/bin/unoserver-3.7
for s in 0 1; do
  docker run --rm --cpus 1.5 -v $PWD:/bench ndb/unoserver:3.7 python3 /bench/results/edition_2612/unoserver_lane.py $s 2 &
done
wait
python3 - <<'PY'
import json,glob
R='results/redlines_0929_full/unoserver-3.7'
f=[x for p in sorted(glob.glob(R+'/generate_failures.*.json')) for x in json.load(open(p))]
t={k:v for p in sorted(glob.glob(R+'/generate_timings.*.json')) for k,v in json.load(open(p)).items()}
json.dump(f,open(R+'/generate_failures.json','w'),indent=2); json.dump(t,open(R+'/generate_timings.json','w'))
print(len(t),'written',len(f),'failed')
PY
