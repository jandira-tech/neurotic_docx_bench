#!/bin/zsh
# Installs, on the Mac, the versions promised to maintainers on 2026-12-22 whose sources are in this folder, each beside
# the version the edition already ran (scripts/winconv/install_requests_20261222_win.ps1 is the Windows half).
#   results/edition_2612/install_requests_20261222.sh <name>...   (or: all)   from the bench root
# Carbone 5.20.0 needs no install: convert.sh runs its docker images by tag.
set -u
E=$PWD/results/edition_2612
B=$E/bin
mkdir -p $B $E/logs

one() {
  case $1 in
    officeimo)  PATH=$HOME/.dotnet:$PATH DOTNET_ROOT=$HOME/.dotnet dotnet publish $E/officeimo-4.0.1 -c Release -o $B/officeimo-4.0.1 ;;
    docx4j-configured)  # target/lib is the class path convert.sh gives the lane
                (cd $E/docx4j-17.3.9-configured && mvn -q -B package dependency:copy-dependencies -DoutputDirectory=target/lib) ;;
    *) echo "unknown: $1"; return 2 ;;
  esac
}

names=("$@"); [[ ${names[1]:-} == all ]] && names=(officeimo docx4j-configured)
for n in $names; do
  echo "== $n $(date -u +%FT%TZ)"
  one $n > $E/logs/install_req22_$n.log 2>&1 && echo "ok $n" || { echo "FAILED $n: $(tail -3 $E/logs/install_req22_$n.log)"; }
done
