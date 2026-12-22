#!/bin/zsh
# Installs the versions the maintainers asked for on 2026-12-16 (docs/REQUESTS_20261216.md), each in its own folder
# under results/edition_2612/bin/ beside the version the edition already ran; nothing earlier is removed or replaced.
#   results/edition_2612/install_requests_20261216.sh <name>...   (or: all)   from the bench root
# Every download is checked against the SHA-256 the release itself publishes (GitHub asset digest or SHA256SUMS).
set -u
E=$PWD/results/edition_2612
B=$E/bin
mkdir -p $B $E/logs

cargo_pin() { cargo install --locked --root $B/cargo/$1-$2 $1 --version $2; }
fetch() {  # fetch <url> <dest> <sha256>
  curl -fsSL -o $2 $1 && [[ $(shasum -a 256 $2 | cut -c1-64) == $3 ]] || { echo "sha256 mismatch or download failed: $1"; return 1; }
}

one() {
  case $1 in
    rdocx)      cargo_pin rdocx-cli 0.18.0 ;;
    docxide)    cargo_pin docxide-pdf 0.23.2 ;;
    weavon)     mkdir -p $B/weavon-0.3.1 && cd $B/weavon-0.3.1 \
                  && fetch https://github.com/weavon/weavon/releases/download/v0.3.1/weavon-v0.3.1-aarch64-apple-darwin.tar.gz w.tgz \
                       ff06b0c17c39e03f6f21f310fca0bd9b12ad2398bc0a3d42a90e56f87545b509 \
                  && tar xzf w.tgz && rm w.tgz; cd - >/dev/null ;;
    genoffice)  mkdir -p $B/genoffice-0.14.953/app && fetch https://github.com/genspark-ai/genoffice/releases/download/v0.14.953/GenOffice-0.14.953-arm64.dmg \
                       $B/genoffice-0.14.953/g.dmg 592e028a9b363f6ff1b11b145d924a417452fb7df0b4b0ca4e4053cc59775cda \
                  && mnt=$(hdiutil attach -nobrowse -readonly $B/genoffice-0.14.953/g.dmg | awk -F'\t' '/Volumes/{print $NF}') \
                  && ditto "$mnt/GenOffice.app" $B/genoffice-0.14.953/app/GenOffice.app && hdiutil detach "$mnt" >/dev/null \
                  && rm $B/genoffice-0.14.953/g.dmg ;;
    ibisoffice) mkdir -p $B/ibisoffice-0.8.12/dl && fetch https://github.com/ibisjp/ibis-office/releases/download/v0.8.12/ibisOffice-0.8.12-macOS.zip \
                       $B/ibisoffice-0.8.12/dl/i.zip cc27755cf6417f36166884beb1ea9118b11ee0b5dd3c7b6f3fa485763a9f1d49 \
                  && ditto -x -k $B/ibisoffice-0.8.12/dl/i.zip $B/ibisoffice-0.8.12/app ;;
    docx4j)     # the 17.3.7 lane's Maven project at 17.3.9, the newest release (17.3.8 carries GHSA-f54w-7x3c-3fvv's fix)
                rm -rf $E/docx4j-17.3.9 && mkdir -p $E/docx4j-17.3.9 && cp -R $E/docx4j-17.3.7/pom.xml $E/docx4j-17.3.7/src $E/docx4j-17.3.9/ \
                  && sed -i '' 's#<version>17.3.7</version>#<version>17.3.9</version>#g' $E/docx4j-17.3.9/pom.xml \
                  && (cd $E/docx4j-17.3.9 && mvn -q -B package dependency:copy-dependencies -DoutputDirectory=target/lib) ;;
    docx4j-configured)  # asked for on plutext/docx4j#709 (2026-12-22): the 17.3.9 lane's Maven project plus
                # docx4j-export-fo-fonts-theme2023 (Intos Display, metric-compatible with Aptos Display); Lane.java unchanged.
                # Its settings are not in the jar: convert.sh and scripts/winconv/lanes.py write the docx4j.properties.
                rm -rf $E/docx4j-17.3.9-configured && mkdir -p $E/docx4j-17.3.9-configured \
                  && cp -R $E/docx4j-17.3.7/pom.xml $E/docx4j-17.3.7/src $E/docx4j-17.3.9-configured/ \
                  && sed -i '' -e 's#<version>17.3.7</version>#<version>17.3.9</version>#g' \
                       -e 's#</dependencies>#<dependency><groupId>org.docx4j</groupId><artifactId>docx4j-export-fo-fonts-theme2023</artifactId><version>17.3.9</version></dependency></dependencies>#' \
                       $E/docx4j-17.3.9-configured/pom.xml \
                  && (cd $E/docx4j-17.3.9-configured && mvn -q -B package dependency:copy-dependencies -DoutputDirectory=target/lib) ;;
    pymupdf-office) uv venv -q --python 3.14 --allow-existing $B/pymupdf-office-2.2 && uv pip install -q --python $B/pymupdf-office-2.2/bin/python pymupdf-office==2.2 ;;
    gotenberg)  docker pull gotenberg/gotenberg:9.15.0 ;;
    *) echo "unknown: $1"; return 2 ;;
  esac
}

names=("$@"); [[ ${names[1]:-} == all ]] && names=(rdocx docxide weavon genoffice ibisoffice docx4j pymupdf-office gotenberg)
for n in $names; do
  echo "== $n $(date -u +%FT%TZ)"
  one $n > $E/logs/install_req_$n.log 2>&1 && echo "ok $n" || { echo "FAILED $n: $(tail -3 $E/logs/install_req_$n.log)"; }
done
