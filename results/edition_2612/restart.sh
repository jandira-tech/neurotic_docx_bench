#!/bin/zsh
# (Re)start the edition's three job groups as detached screen sessions, so they outlive the
# shell that starts them. Every job resumes from what is on disk. From the bench root:
#   results/edition_2612/restart.sh [word] [gen] [convert]      (default: all three)
#   screen -ls                                                  (ndb-word, ndb-gen, ndb-convert)
set -u
E=results/edition_2612
groups=("$@"); (( ${#groups[@]} )) || groups=(word gen convert score)
# the redline lanes still generating, all at once (each is one process, or six shards)
GEN=(${=GEN_LANES:-safe-docx-0.26.1 safe-docx-0.26.1-mcp folio-0.89.0 jubarte-js-0.2.0-lossless jubarte-js-0.2.0-mcp
     jubarte-0.21.0-inproc jubarte-0.21.0-mcp-rust superdoc-2.34.0 superdoc-node-2.34.0})
# conversion lanes in order, one at a time (scoring uses every core)
CONV=(${=CONV_LANES:-jubarte-0.21.0 docxide-pdf-0.23.0 rdocx-0.17.0 dxpdf-0.8.1 doxx-0.1.4 office2pdf-0.11.1
      pdfitdown-4.2.0 libreoffice_convert_rust-0.1.0 docxodus-17.1.0 soffice-26.8.3 pymupdf-pro-1.28.2
      wordcraft-cli-0.19.1 jubarte-0.21.0-python jubarte-0.21.0-wasm-node jubarte-0.21.0-wasm-browser
      jubarte-0.21.0-mcp-rust jubarte-0.21.0-mcp-python jubarte-js-0.2.0 jubarte-js-0.2.0-browser jubarte-js-0.2.0-mcp})
for g in $groups; do
  screen -S ndb-$g -X quit >/dev/null 2>&1
  case $g in
    word)    # never under a running export (its staged PDFs are collected only at the end of the run)
             if pgrep -f "scripts/word_pdf.py" >/dev/null; then echo "a Word export is running; not restarting ndb-word"; continue; fi
             pkill -f "results/edition_2612/word_queue.sh"; rm -f $E/word_queue.stop; screen -dmS ndb-word zsh -c "$E/word_queue.sh >> $E/logs/word_queue.log 2>&1" ;;
    gen)     print -l -- $GEN > $E/work/gen_group.txt
             screen -dmS ndb-gen zsh $E/gen_group.sh ;;
    score)   rm -f $E/score_queue.stop; screen -dmS ndb-score zsh -c "$E/score_queue.sh >> $E/logs/score_queue.log 2>&1" ;;
    convert) print -l -- $CONV > $E/work/convert_group.txt
             screen -dmS ndb-convert zsh -c "$E/convert_group.sh >> $E/logs/convert_queue.log 2>&1" ;;
  esac
  echo "started ndb-$g"
done
screen -ls | grep ndb- || true
