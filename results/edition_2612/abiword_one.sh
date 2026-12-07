#!/bin/zsh
# AbiWord 3.0.8 (newest release; Alpine edge abiword-3.0.8-r0 + abiword-plugin-openxml-3.0.8-r0, image ndb-abiword:3.0.8
# from docker/abiword/Dockerfile): one DOCX -> PDF with AbiWord's documented command-line conversion (abiword(1), --to):
#   abiword --to=pdf --to-name=<out.pdf> <in.docx>      (no other options; it needs no display)
#   abiword_one.sh start | stop             one long-lived container ndb-abiword, --network none, read-only root
#   abiword_one.sh <in.docx> <out.pdf>      one document through `docker exec` (290 s cap inside the container)
# The corpus is mounted read-only at its own path; the PDF is written to work/convert/<lane>/stage and moved to <out>.
set -eu
lane=abiword-3.0.8 image=ndb-abiword:3.0.8 C=ndb-abiword
R=${0:A:h:h:h}
S=$R/results/edition_2612/work/convert/$lane/stage
case $1 in
  start) docker rm -f $C >/dev/null 2>&1 || true; mkdir -p $S
    docker run -d --rm --init --name $C --platform linux/arm64 --cpus 2 --network none --cap-drop ALL \
      --security-opt no-new-privileges --read-only --tmpfs /tmp --tmpfs /home/conv:uid=1000,gid=1000 \
      -v $R/corpus/word:$R/corpus/word:ro -v $S:/out $image sleep infinity >/dev/null
    exit 0 ;;
  stop) docker rm -f $C >/dev/null 2>&1 || true; exit 0 ;;
esac
n=$(uuidgen).pdf
trap "rm -f $S/$n" EXIT
docker exec $C timeout -s KILL 290 abiword --to=pdf --to-name=/out/$n ${1:A}
[[ -s $S/$n ]] || { echo "abiword: no PDF written" >&2; exit 1; }
mv $S/$n $2
