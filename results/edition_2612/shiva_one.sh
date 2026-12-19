#!/bin/zsh
# shiva 1.4.9 (github.com/igumnoff/shiva): its CLI as the README's "Shiva CLI" section shows: `shiva <in> <out>`, the
# output format taken from the extension (no options exist). Built from the repo's cli/ crate at the 1.4.9 commit
# 2ef25a52 (the CLI is not on crates.io; see install.sh). Usage: shiva_one.sh <in.docx> <out.pdf>
# The PDF writer (typst) loads ./fonts from the working directory and, if that folder is missing, creates it and
# downloads the repo's lib/fonts from GitHub; so it runs from the install dir, whose fonts/ holds the same 25 files
# copied from the pinned checkout (no network, no folder created elsewhere).
set -eu
D=${0:A:h}/bin/shiva-1.4.9
in=${1:A}; out=${2:A}
cd $D
exec ./bin/shiva $in $out
