#!/bin/zsh
# Generate one edition lane's redlines of set redline_1000 (results/edition_2612/RUN.md).
#   results/edition_2612/gen.sh <lane>       (from the bench root)
# Every lane writes results/redlines_0929_full/<lane>/{docx,generate_failures.json,generate_timings.json};
# its log is results/edition_2612/logs/<lane>.generate.log.
set -u
lane=$1
R=results/redlines_0929_full
E=results/edition_2612
M=(--manifest $R/set-redline_1000_pairs.csv --source-dir corpus/word)
O=(--out $R/$lane/docx --run-dir $R/$lane --tool $lane)
mkdir -p $R/$lane/docx
log=$E/logs/$lane.generate.log
echo "$lane start $(date -u +%FT%TZ)" | tee -a $log
case $lane in
  jubarte-0.21.0-cli)
    node --import tsx scripts/generate-native-redlines.ts --method jubarte-rust --dist $E/bin/jubarte-0.21.0 $M $O >>$log 2>&1 ;;
  docxodus-17.1.0)  # npm/WASM, the root pin tree (package.json docxodus 17.1.0)
    WORKER_REPLY_TIMEOUT_MS=120000 node --import tsx scripts/generate-native-redlines.ts --method docxodus $M $O >>$log 2>&1 ;;
  jubarte-0.21.0-wasm-node)  # npm jubarte-wasm 0.21.0, its node target
    node --import tsx scripts/generate-native-redlines.ts --method jubarte-wasm --dist $E/bin/jubarte-wasm-0.21.0/node_modules/jubarte-wasm/node $M $O >>$log 2>&1 ;;
  jubarte-0.21.0-python)  # PyPI jubarte-docx 0.21.0 (module `jubarte`), the long-lived worker
    node --import tsx scripts/generate-native-redlines.ts --method jubarte-python --dist $E/bin/jubarte-py-0.21.0 $M $O >>$log 2>&1 ;;
  stemma-0.9.0)  # crates.io stemma-cli 0.9.0
    mkdir -p $E/bin/stemma-0.9.0 && ln -sf $PWD/$E/bin/cargo/stemma-cli-0.9.0/bin/stemma $E/bin/stemma-0.9.0/stemma
    node --import tsx scripts/generate-native-redlines.ts --method stemma --dist $E/bin/stemma-0.9.0 $M $O >>$log 2>&1 ;;
  safe-docx-0.26.1)  # npm @usejunior/docx-compare 0.26.1 (the published tarball): the generator's call, one process per
    # pair under the 300 s limit (one pair runs for hours in-process)
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 6 --timeout 300 -- node $E/safe_docx_one.mjs @BASE@ @NEXT@ @OUT@ >>$log 2>&1 ;;
  redlines-0.6.2)  # PyPI redlines 0.6.2 + nupunkt 0.8.0
    $E/bin/redlines-0.6.2/bin/python -P src/neurotic_docx_bench/redlines_gen.py --out $R/$lane/docx --tool $lane $M >>$log 2>&1 ;;
  folio-0.89.0)  # npm @stll/folio-core 0.89.0, compareDocx strict and emit (lanes folio-0.89.0, folio-0.89.0-emit)
    mkdir -p $R/folio-0.89.0-emit/docx
    node --import tsx $E/folio_redlines.ts --folio-dir $E/bin/folio-0.89.0 --version 0.89.0 --jobs 8 --timeout 300 >>$log 2>&1 ;;
  docxodus-csharp-17.1.0)  # NuGet Docxodus 17.1.0, the C# inproc worker (results/edition_2612/docxodus-csharp-17.1.0)
    PATH=$HOME/.dotnet:$PATH DOTNET_ROOT=$HOME/.dotnet WORKER_REPLY_TIMEOUT_MS=120000 node --import tsx scripts/generate-native-redlines.ts \
      --method docxodus-csharp-inproc --dist $E/bin/docxodus-csharp-17.1.0 $M $O >>$log 2>&1 ;;
  jubarte-js-0.2.0-lossless)  # ../jubarte-first at HEAD (0.2.0, 1b3a4614): the Node library, WmlComparer port
    node $E/jubarte_js.mjs redline lossless $lane >>$log 2>&1 ;;
  jubarte-js-0.2.0-ast)  # ../jubarte-first at HEAD: the Node library, AST comparer
    node $E/jubarte_js.mjs redline ast $lane >>$log 2>&1 ;;
  jubarte-js-0.2.0-mcp)  # ../jubarte-first at HEAD: its MCP server (bin/jubarte-js-mcp.js), compare_docx, default engine
    uv run python $E/mcp_client.py redline --lane $lane --tool compare_docx \
      --args '{"original":"{base}","modified":"{next}","output":"{out}"}' -- node ../jubarte-first/bin/jubarte-js-mcp.js --root $PWD >>$log 2>&1 ;;
  jubarte-0.21.0-wasm-browser)  # npm jubarte-wasm 0.21.0, `web` target, in Chromium (browser/run.mjs)
    node $E/browser/run.mjs jubarte-wasm redline $lane >>$log 2>&1 ;;
  jubarte-js-0.2.0-lossless-browser)  # ../jubarte-first browser build in Chromium, WmlComparer port
    node $E/browser/run.mjs jubarte-js redline $lane engine=lossless >>$log 2>&1 ;;
  jubarte-js-0.2.0-ast-browser)  # ../jubarte-first browser build in Chromium, AST comparer
    node $E/browser/run.mjs jubarte-js redline $lane engine=ast >>$log 2>&1 ;;
  docxodus-17.1.0-browser)  # npm docxodus 17.1.0 (.NET in WebAssembly) in Chromium
    node $E/browser/run.mjs docxodus redline $lane >>$log 2>&1 ;;
  jubarte-0.21.0-mcp-python)  # PyPI jubarte-docx[mcp] 0.21.0: its MCP server (jubarte-mcp), docx_compare
    uv run python $E/mcp_client.py redline --lane $lane --tool docx_compare \
      --args '{"original":"{base}","modified":"{next}","out":"{out}","author":"Redline","date":"1970-01-01T00:00:00Z","overwrite":true}' \
      -- $E/bin/jubarte-py-0.21.0/bin/jubarte-mcp --root $PWD >>$log 2>&1 ;;
  safe-docx-0.26.1-mcp)  # npm @usejunior/safe-docx 0.26.1: its MCP server, compare_documents
    uv run python $E/mcp_client.py redline --lane $lane --tool compare_documents \
      --args '{"original_file_path":"{base}","revised_file_path":"{next}","save_to_local_path":"{out}","author":"safe-docx"}' \
      -- $E/bin/safe-docx-mcp-0.26.1/node_modules/.bin/safe-docx >>$log 2>&1 ;;
  wordcraft-0.19.1)  # GitHub release wordcraft-cli 0.19.1 (SHA256SUMS checked): review.compare, the 2026-10-14 cohort's
    # parameters, given as a `run --script FILE` (the --cmd form does nothing when stdin is at EOF, as in any batch job)
    WC=$E/bin/wordcraft-0.19.1/wordcraft-cli-0.19.1-macos-universal/wordcraft-cli
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 8 \
      --script-json '{"file":"{base}","commands":[{"command":"review.compare","params":{"path":"{next}","author":"Redline","showIn":"original","level":"word","formatting":true,"caseChanges":true,"whiteSpace":true}}],"save":["{out}"]}' \
      -- $WC run --script @SCRIPT@ >>$log 2>&1 ;;
  jubarte-0.21.0-inproc)  # the long-lived worker (jubarte-rust-inproc at tag v0.21.0), the speed lanes' engine
    node --import tsx scripts/generate-native-redlines.ts --method jubarte-rust-inproc --dist $E/bin/jubarte-inproc-0.21.0 $M $O >>$log 2>&1 ;;
  jubarte-0.21.0-mcp-rust)  # `jubarte mcp` (the CLI at tag v0.21.0 built with --features mcp), docx_compare, the CLI lane's date
    .venv/bin/python $E/mcp_client.py redline --lane $lane --tool docx_compare --relative \
      --args '{"original":"{base}","revised":"{next}","out":"{out}","datetime":"1970-01-01T00:00:00Z"}' \
      -- $E/bin/jubarte-mcp-0.21.0/jubarte mcp --root $PWD --quiet >>$log 2>&1 ;;
  superdoc-2.34.0)  # PyPI superdoc-sdk 2.34.0 (newest on 2026-12-02): diff capture/compare/apply, tracked; 6 shards, each
    # its own process and folder (the 0929 run sharded the same way), merged into the lane folder afterwards
    W=$E/work/$lane; mkdir -p $W
    .venv/bin/python -c "
import csv; rows=list(csv.DictReader(open('$R/set-redline_1000_pairs.csv')))
for i in range(6):
    w=csv.DictWriter(open('$W/shard%d.csv'%i,'w',newline=''),fieldnames=['key','base','next'],lineterminator='\\n'); w.writeheader(); w.writerows(rows[i::6])"
    for i in 0 1 2 3 4 5; do
      $E/bin/superdoc-py-2.34.0/bin/python -P src/neurotic_docx_bench/superdoc_gen.py --out $W/shard$i/docx --tool $lane \
        --manifest $W/shard$i.csv --source-dir corpus/word > $E/logs/$lane.shard$i.log 2>&1 &
    done
    wait
    .venv/bin/python -c "
import json,shutil,pathlib
W=pathlib.Path('$W'); out=pathlib.Path('$R/$lane'); (out/'docx').mkdir(parents=True,exist_ok=True); fails=[]; times={}
for i in range(6):
    d=W/f'shard{i}'
    for f in (d/'docx').glob('*.docx'): shutil.copy2(f, out/'docx'/f.name)
    if (d/'generate_failures.json').is_file(): fails+=json.load(open(d/'generate_failures.json'))
    if (d/'generate_timings.json').is_file(): times.update(json.load(open(d/'generate_timings.json')))
(out/'generate_failures.json').write_text(json.dumps(fails,indent=2)); (out/'generate_timings.json').write_text(json.dumps(times))
print('merged', len(list((out/'docx').glob('*.docx'))), 'redlines,', len(fails), 'failures')" >>$log 2>&1 ;;
  superdoc-node-2.34.0)  # npm @superdoc/sdk 2.34.0 (the Node SDK, lockstep with the PyPI one): the same diff flow
    SUPERDOC_SDK_DIR=$PWD/$E/bin/superdoc-node-2.34.0/node_modules/@superdoc/sdk \
      node --import tsx scripts/generate-native-redlines.ts --method superdoc-ts $M $O >>$log 2>&1 ;;
  docx-redline-js-0.11.3)  # npm @ansonlai/docx-redline-js 0.11.3, the bench's former adapter (text reconciliation)
    node $E/docx_redline_js.mjs $lane >>$log 2>&1 ;;
  null-baseline)  # calibration: the base document unchanged, the floor a redline tool must beat
    .venv/bin/python -c "
import csv,shutil,pathlib
d=pathlib.Path('$R/$lane/docx')
for r in csv.DictReader(open('$R/set-redline_1000_pairs.csv')): shutil.copyfile(f'corpus/word/{r[\"base\"]}.docx', d/f'{r[\"key\"]}_$lane.docx')
" >>$log 2>&1 ;;
  word-identity)  # calibration: Word's own compare DOCX of the pair's first key through the same Word export (about 100)
    .venv/bin/python -c "
import csv,shutil,pathlib
d=pathlib.Path('$R/$lane/docx'); g={r['key']:r for r in csv.DictReader(open('$R/gen_pairs.csv'))}
for r in csv.DictReader(open('$R/set-redline_1000_pairs.csv')): shutil.copyfile('corpus/word/'+g[r['key']]['docx'], d/f'{r[\"key\"]}_$lane.docx')
" >>$log 2>&1 ;;
  python-redlines-3.0.0-docxodus)  # PyPI python-redlines[docxodus] 3.0.0 (Docxodus 17.0.0 bundled), one process per pair
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 6 --timeout 300 -- $E/bin/python-redlines-3.0.0/bin/python -P \
      $E/python_redlines_one.py docxodus @BASE@ @NEXT@ @OUT@ >>$log 2>&1 ;;
  python-redlines-3.0.0-ooxmlpowertools)  # PyPI python-redlines[ooxmlpowertools] 3.0.0: Open-XML-PowerTools' WmlComparer
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 6 --timeout 300 -- $E/bin/python-redlines-3.0.0/bin/python -P \
      $E/python_redlines_one.py ooxmlpowertools @BASE@ @NEXT@ @OUT@ >>$log 2>&1 ;;
  superdoc-rust-2.34.0)  # crates.io superdoc-sdk 2.34.0 (lanes_superdoc_rust.md): the same diff flow, 2 long-lived clients
    $E/bin/superdoc-rust-2.34.0/run.sh >>$log 2>&1 ;;
  docx-editor-2.42.1)  # @docx-editor.dev/pro 2.42.1 compareDocuments (lanes_docx_editor.md), defaults
    node $E/lanes_docx_editor.mjs redline >>$log 2>&1 ;;
  genoffice-0.14.96)  # GenOffice 0.14.96 (macOS arm64 release, sha256 055bfd89…): its CLI `genoffice docs compare <original> <revised> --out <out.docx>`, defaults (author GenOffice, word granularity)
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 3 --timeout 300 -- $E/bin/genoffice-0.14.96/app/GenOffice.app/Contents/Resources/cli/genoffice docs compare @BASE@ @NEXT@ --out @OUT@ >>$log 2>&1 ;;
  genoffice-0.14.953)  # the current release (genoffice#3114: compare fixes shipped in v0.14.625 and v0.14.835, "rerun on a current version"); same CLI and defaults
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 3 --timeout 300 -- $E/bin/genoffice-0.14.953/app/GenOffice.app/Contents/Resources/cli/genoffice docs compare @BASE@ @NEXT@ --out @OUT@ >>$log 2>&1 ;;
  adeu-4.2.1)  # PyPI adeu 4.2.1: its CLI `adeu diff <base> <next> -o <out.docx>`, defaults (compare-clean); author fixed to 'adeu'
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 4 --timeout 300 -- $E/bin/adeu-4.2.1/bin/adeu diff --author adeu @BASE@ @NEXT@ -o @OUT@ >>$log 2>&1 ;;
  unoserver-3.7)  # PyPI unoserver 3.7 `unocompare` on LibreOffice 26.8.3 in Docker (unoserver_lane.py), defaults
    $E/unoserver_lane.sh >>$log 2>&1 ;;
  betteroffice-0.6.1)  # npm @betteroffice/docx 0.6.1: compareDocx(original, revised, {author, date}) per its README
    # "Compare documents" / docs.betteroffice.dev#compare-docx-files-into-tracked-changes; word granularity, unsupported
    # 'fail' (the default; 'report' never returns a document either), limits at their v1 ceilings (raising them is refused)
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 4 --timeout 300 -- node $E/betteroffice_one.mjs @BASE@ @NEXT@ @OUT@ >>$log 2>&1 ;;
  weavon-0.2.0)  # github.com/weavon/weavon v0.2.0 release: its CLI `weavon diff OLD NEW -o out.docx` (tracked changes), defaults
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 4 --timeout 300 -- $E/bin/weavon-0.2.0/weavon-v0.2.0-aarch64-apple-darwin/weavon diff @BASE@ @NEXT@ -o @OUT@ >>$log 2>&1 ;;
  weavon-0.3.0)  # github.com/weavon/weavon v0.3.0 release: its CLI `weavon diff OLD NEW -o out.docx` (tracked changes), defaults
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 4 --timeout 300 -- $E/bin/weavon-0.3.0/weavon-v0.3.0-aarch64-apple-darwin/weavon diff @BASE@ @NEXT@ -o @OUT@ >>$log 2>&1 ;;
  weavon-0.3.1)  # v0.3.1 release (weavon#22: `weavon diff` now keeps images from both inputs), same CLI and defaults as 0.3.0
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 4 --timeout 300 -- $E/bin/weavon-0.3.1/weavon-v0.3.1-aarch64-apple-darwin/weavon diff @BASE@ @NEXT@ -o @OUT@ >>$log 2>&1 ;;
  paper-docx-0.2.1)  # PyPI paper-docx 0.2.1 (own venv: it ships a `docx` package): its README's
    # `from docx.package import compare; compare(a, b, author=...).document.save(out)`, word granularity, materialize='accept'
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 4 --timeout 300 -- $E/bin/paper-docx-0.2.1/bin/python -I \
      $E/paper_docx_one.py @BASE@ @NEXT@ @OUT@ >>$log 2>&1 ;;
  rdocx-0.18.0|rdocx-0.18.0-best-effort)  # crates.io rdocx-cli 0.18.0 `rdocx compare`, its defaults (run granularity, strict custody); the two
    # required flags fixed: author "rdocx", one RFC 3339 timestamp for every pair (rdocx#456 asked for a redline score)
    # -best-effort adds --best-effort (body-level fallback when strict custody refuses; strict refused 8 of the first 10)
    be=(); [[ $lane == *-best-effort ]] && be=(--best-effort)
    .venv/bin/python $E/cli_lanes.py redline $lane --jobs 4 --timeout 300 -- $E/bin/cargo/rdocx-cli-0.18.0/bin/rdocx compare $be \
      --author rdocx --timestamp 2026-12-18T00:00:00Z --output @OUT@ @BASE@ @NEXT@ >>$log 2>&1 ;;
  *) echo "unknown lane $lane" >&2; exit 2 ;;
esac
rc=$?
echo "$lane exit $rc $(date -u +%FT%TZ): $(ls $R/$lane/docx | wc -l | tr -d ' ') docx" | tee -a $log
exit $rc
