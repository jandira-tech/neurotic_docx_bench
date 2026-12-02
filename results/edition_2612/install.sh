#!/bin/zsh
# Install every tool of the 2026-12 edition at its newest release, each in its own folder under
# results/edition_2612/bin/ (git-ignored). Run from the bench root:
#   results/edition_2612/install.sh <name>...      (or: all)
# Versions are the newest the registries listed on 2026-12-02 (RUN.md, "Versions"); every
# install is pinned exactly, and its log is logs/install_<name>.log.
set -u
E=$PWD/results/edition_2612
B=$E/bin
mkdir -p $B $E/logs

npm_pin() {  # npm_pin <dir> <spec>...
  local d=$1; shift
  mkdir -p $d && cd $d && { [[ -f package.json ]] || echo '{"name":"pin","private":true,"type":"module"}' > package.json; } \
    && npm install --no-audit --no-fund --save-exact "$@"; local rc=$?; cd - >/dev/null; return $rc
}
venv_pin() {  # venv_pin <dir> <spec>...
  local d=$1; shift
  uv venv -q --python 3.14 --allow-existing $d && uv pip install -q --python $d/bin/python "$@"
}
cargo_pin() {  # cargo_pin <crate> <version> [extra args]
  local c=$1 v=$2; shift 2
  cargo install --locked --root $B/cargo/$c-$v $c --version $v "$@"
}

one() {
  case $1 in
    folio)        npm_pin $B/folio-0.89.0 @stll/folio-core@0.89.0 ;;
    safe-docx)    npm_pin $B/safe-docx-0.26.1 @usejunior/docx-compare@0.26.1 ;;
    safe-docx-mcp) npm_pin $B/safe-docx-mcp-0.26.1 @usejunior/safe-docx@0.26.1 ;;
    jubarte-wasm) npm_pin $B/jubarte-wasm-0.21.0 jubarte-wasm@0.21.0 ;;
    superdoc-node) npm_pin $B/superdoc-node-2.34.0 @superdoc/sdk@2.34.0 ;;
    superdoc-editor) npm_pin $B/superdoc-editor-2.37.0 superdoc@2.37.0 ;;
    superdoc-mcp) npm_pin $B/superdoc-mcp-1.21.0 @superdoc/mcp@1.21.0 ;;
    docxodus-viewer) npm_pin $B/docxodus-viewer-0.8.0 react-docxodus-viewer@0.8.0 docxodus@17.1.0 react react-dom --legacy-peer-deps ;;
    folio-react)  npm_pin $B/folio-react-0.42.8 @stll/folio-react@0.42.8 @stll/folio-core@0.89.0 ;;
    docxodus-export) npm_pin $B/docxodus-export-17.1.0 @docxodus/export@17.1.0 docxodus@17.1.0 ;;
    superdoc-cli) npm_pin $B/superdoc-cli-0.57.0 @superdoc/cli@0.57.0 ;;
    superdoc-py)  venv_pin $B/superdoc-py-2.34.0 superdoc-sdk==2.34.0 ;;
    jubarte-py)   venv_pin $B/jubarte-py-0.21.0 'jubarte-docx[mcp]==0.21.0' ;;
    redlines)     venv_pin $B/redlines-0.6.2 redlines==0.6.2 python-docx ;;
    pdfitdown)    venv_pin $B/pdfitdown-4.2.0 pdfitdown==4.2.0 ;;
    stemma)       cargo_pin stemma-cli 0.9.0 ;;
    docxide-pdf)  cargo_pin docxide-pdf 0.23.0 ;;
    rdocx)        cargo_pin rdocx-cli 0.17.0 || cargo_pin rdocx 0.17.0 ;;
    office2pdf)   cargo_pin office2pdf-cli 0.11.1 ;;
    dxpdf)        cargo_pin dxpdf 0.8.1 ;;
    doxx)         cargo_pin doxx 0.1.4 ;;
    lor)          cargo_pin libreoffice_convert_rust 0.1.0 ;;
    jubarte-mcp)  cargo_pin jubarte-mcp 0.21.0 ;;
    *) echo "unknown: $1"; return 2 ;;
  esac
}

names=("$@")
[[ ${names[1]:-} == all ]] && names=(folio safe-docx safe-docx-mcp jubarte-wasm superdoc-node superdoc-editor
  superdoc-mcp docxodus-viewer folio-react docxodus-export superdoc-py jubarte-py redlines pdfitdown stemma
  docxide-pdf rdocx office2pdf dxpdf doxx lor jubarte-mcp)
for n in $names; do
  echo "== $n $(date -u +%FT%TZ)"
  one $n > $E/logs/install_$n.log 2>&1
  echo "== $n exit $?"
done
