#!/bin/zsh
# Calligra 26.08.3 (newest stable; Alpine edge calligra-26.08.3-r0, image ndb-calligra:26.08.3 from
# docker/calligra/Dockerfile): one DOCX -> PDF with Calligra's command-line converter, as `calligraconverter --help` gives it:
#   calligraconverter --batch --mimetype application/pdf <in.docx> <out.pdf>     (QT_QPA_PLATFORM=offscreen)
# No --print-papersize / --print-orientation, so Calligra Words keeps each document's own page layout; --print-margin
# left at its default (0.2 pt printer margin).
#   calligra_one.sh start | stop             one long-lived container ndb-calligra, --network none, read-only root
#   calligra_one.sh <in.docx> <out.pdf>      one document through `docker exec` (290 s cap inside the container)
set -eu
lane=calligra-26.08.3 image=ndb-calligra:26.08.3 C=ndb-calligra
R=${0:A:h:h:h}
S=$R/results/edition_2612/work/convert/$lane/stage
case $1 in
  start) docker rm -f $C >/dev/null 2>&1 || true; mkdir -p $S
    docker run -d --rm --init --name $C --platform linux/arm64 --cpus 2 --network none --cap-drop ALL \
      --security-opt no-new-privileges --read-only --tmpfs /tmp --tmpfs /home/conv:uid=1000,gid=1000 \
      -e QT_QPA_PLATFORM=offscreen -v $R/corpus/word:$R/corpus/word:ro -v $S:/out $image sleep infinity >/dev/null
    exit 0 ;;
  stop) docker rm -f $C >/dev/null 2>&1 || true; exit 0 ;;
esac
n=$(uuidgen).pdf
trap "rm -f $S/$n" EXIT
docker exec $C timeout -s KILL 290 calligraconverter --batch --mimetype application/pdf ${1:A} /out/$n
[[ -s $S/$n ]] || { echo "calligraconverter: no PDF written" >&2; exit 1; }
mv $S/$n $2
