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
    docboss)      venv_pin $B/docboss-0.3.0 docboss==0.3.0 pymupdf ;;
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
    unoserver)    docker build -t ndb/unoserver:3.7 $B/unoserver-3.7 ;;  # PyPI unoserver 3.7 + Debian LibreOffice 26.8.3 (Dockerfile)
    minipdf)      PATH=$HOME/.dotnet:$PATH DOTNET_ROOT=$HOME/.dotnet dotnet tool install MiniPdf.Cli --version 0.43.2 --tool-path $B/minipdf-0.43.2 ;;
    officeimo)    PATH=$HOME/.dotnet:$PATH DOTNET_ROOT=$HOME/.dotnet dotnet publish $E/officeimo-3.6.2 -c Release -o $B/officeimo-3.6.2 ;;  # NuGet OfficeIMO.Word.Pdf 3.6.2
    ibisoffice)   mkdir -p $B/ibisoffice-0.8.10/dl && curl -sSL -o $B/ibisoffice-0.8.10/dl/i.zip https://github.com/ibisjp/ibis-office/releases/download/v0.8.10/ibisOffice-0.8.10-macOS.zip \
                    && [[ $(shasum -a 256 $B/ibisoffice-0.8.10/dl/i.zip | cut -c1-64) == 8a8a3953f5458256214a7dc1c4f47280e8d120c2d7236a3d5a6c41b0995692a3 ]] \
                    && ditto -x -k $B/ibisoffice-0.8.10/dl/i.zip $B/ibisoffice-0.8.10/app ;;
    pandoc)       brew install pandoc typst tectonic weasyprint ;;  # pandoc 3.14, typst 0.15.1 (2026-12-03); Tectonic 0.17.0, WeasyPrint 70.0 (2026-12-07)
    adeu)         venv_pin $B/adeu-4.2.1 adeu==4.2.1 ;;  # PyPI adeu 4.2.1 (github.com/dealfluence/adeu, MIT)
    betteroffice) npm_pin $B/betteroffice-0.6.1 @betteroffice/docx@0.6.1 ;;  # npm @betteroffice/docx 0.6.1 (github.com/openooxml/betteroffice, Apache-2.0)
    paper-docx)   venv_pin $B/paper-docx-0.2.1 paper-docx==0.2.1 ;;  # PyPI paper-docx 0.2.1 (github.com/paper-instruments/paper-docx, MIT; ships module docx: never beside python-docx)
    calibre)      mkdir -p $B/calibre-9.19.0/dl $B/calibre-9.19.0/config && curl -sSL -o $B/calibre-9.19.0/dl/calibre-9.19.0.dmg https://github.com/kovidgoyal/calibre/releases/download/v9.19.0/calibre-9.19.0.dmg \
                    && [[ $(shasum -a 256 $B/calibre-9.19.0/dl/calibre-9.19.0.dmg | cut -c1-64) == 207c80d80ace59cb21a4c52fa1c40843a8e860de100304e590da664db3abfb3f ]] \
                    && m=$(mktemp -d) && hdiutil attach -nobrowse -readonly -noautoopen -mountpoint $m $B/calibre-9.19.0/dl/calibre-9.19.0.dmg \
                    && ditto $m/calibre.app $B/calibre-9.19.0/calibre.app; hdiutil detach $m; codesign --verify --deep --strict $B/calibre-9.19.0/calibre.app ;;
    phpword)      docker build -t ndb/phpword:1.4.0 $E/docker/phpword ;;  # PHPWord 1.4.0 + dompdf 3.1.6 / mpdf 8.3.2 / tcpdf 6.11.4, PHP 8.4.28 (Dockerfile)
    shiva)        cargo install --locked --git https://github.com/igumnoff/shiva --rev 2ef25a52e5f723a09231343a684d53831e097a94 --root $B/shiva-1.4.9 cli \
                    && mkdir -p $B/shiva-1.4.9/fonts && cp ~/.cargo/git/checkouts/shiva-*/2ef25a5/lib/fonts/* $B/shiva-1.4.9/fonts/ ;;  # no Cargo.lock published
    edentext)     npm_pin $B/edentext-0.16.0 --ignore-scripts @edentext/app@0.16.0 @edentext/embed@0.16.0 && (cd $B/edentext-0.16.0 && node node_modules/@edentext/app/bin.mjs site/edentext) ;;  # npm @edentext/app+embed 0.16.0 (github.com/stffnb/edentext, AGPL-3.0); edentext-copy = README's static-site step
    edentext-vector) mkdir -p $B/edentext-0.16.0-vector/dl && curl -sSL -o $B/edentext-0.16.0-vector/dl/EdenText-0.16.0-arm64.dmg https://github.com/stffnb/edentext/releases/download/v0.16.0/EdenText-0.16.0-arm64.dmg \
                    && [[ $(shasum -a 256 $B/edentext-0.16.0-vector/dl/EdenText-0.16.0-arm64.dmg | cut -c1-64) == 1f4f124e1f3a81253e1cfc4a142714bbbe2aa47f77b82f1232b428bb9fa4595f ]] \
                    && M=$(mktemp -d) && hdiutil attach -nobrowse -readonly -mountpoint $M $B/edentext-0.16.0-vector/dl/EdenText-0.16.0-arm64.dmg \
                    && ditto $M/EdenText.app $B/edentext-0.16.0-vector/app/EdenText.app; hdiutil detach $M ;;
    vibeoffice)   mkdir -p $B/vibeoffice-2026.11.22/dl $B/vibeoffice-2026.11.22/src && curl -sSL -o $B/vibeoffice-2026.11.22/dl/VibeOffice-v2026.11.22-6657e9.tar.gz https://github.com/tcchen2026/VibeOffice/archive/refs/tags/v2026.11.22-6657e9.tar.gz \
                    && [[ $(shasum -a 256 $B/vibeoffice-2026.11.22/dl/VibeOffice-v2026.11.22-6657e9.tar.gz | cut -c1-64) == 0030b340828ff377025df7e3e969a8000e5933e7bc40b41b195b551a4d0e8960 ]] \
                    && tar -xzf $B/vibeoffice-2026.11.22/dl/VibeOffice-v2026.11.22-6657e9.tar.gz -C $B/vibeoffice-2026.11.22/src --strip-components=1 ;;  # Apache-2.0; web app, no build step
    abiword)   docker build --platform linux/arm64 -t ndb-abiword:3.0.8 $E/docker/abiword ;;  # Alpine edge abiword 3.0.8-r0 + openxml plugin, fonts (Dockerfile)
    calligra)  docker build --platform linux/arm64 -t ndb-calligra:26.08.3 $E/docker/calligra ;;  # Alpine edge calligra 26.08.3-r0 (Qt 6.12), fonts (Dockerfile)
    stirling)     docker pull stirlingtools/stirling-pdf:3.5.0-fat && [[ $(docker image inspect stirlingtools/stirling-pdf:3.5.0-fat --format '{{index .RepoDigests 0}}') == *a1e32cc644f03969997f3396089e63131ac8ac3bb15ad8c559047d39f996d91a ]] ;;  # Stirling-PDF 3.5.0 fat image
    convertx)     docker pull c4illin/convertx:v0.20.0 && [[ $(docker image inspect c4illin/convertx:v0.20.0 --format '{{index .RepoDigests 0}}') == *6259e0c1e063120b1ddbc6937372a83be58182b2c9dc82264f58e100907b3e51 ]] ;;  # ConvertX 0.20.0, LibreOffice 26.8.1.1
    carbone)      docker pull carbone/carbone-ee:full-5.18.0-L26.2-O9.0-C156 && docker pull node:24.14.0-bookworm \
                    && [[ $(docker image inspect carbone/carbone-ee:full-5.18.0-L26.2-O9.0-C156 --format '{{index .RepoDigests 0}}') == *664dbbad3fa91df9c1e4037cf011f3527bba5f9658c831c2c531ae95805b76f7 ]] \
                    && [[ $(docker image inspect node:24.14.0-bookworm --format '{{index .RepoDigests 0}}') == *5a593d74b632d1c6f816457477b6819760e13624455d587eef0fa418c8d0777b ]] ;;  # Carbone CE 5.18.0 (LO 26.2.7 / OnlyOffice 9.0.4 / ICE) + curl client
    jodconverter) docker build -t ndb/jodconverter:5.1.1 $E/docker/jodconverter ;;  # jodconverter-cli 5.1.1 release zip (sha256-checked) + Debian LibreOffice 26.8.3 + OpenJDK 21 (Dockerfile)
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
