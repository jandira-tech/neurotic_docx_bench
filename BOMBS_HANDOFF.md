# Hostile DOCX benchmark handoff (bombs/2612)

The October 31 hostile-DOCX experiments are rebuilt as a repeatable track of the bench, `bench bombs`, with a new 2026-12
family. Codex (from its study, `../bomb_study/CODEX_STUDY.md`) built the harness: lanes, runner, host guard, Docker
lifecycle, verifier, scoring and report, around six ordinary packages. Claude then wrote the hostile fixtures and finished
the integration: raw ZIP writer, 54 hostile packages, the loopback sink, hostile verification, the refusal and crash
rules, marker flags, the disk guard, the report, tests and docs. Method and the full catalogue are in
[docs/bombs.md](docs/bombs.md). Nothing has been run against an edition tool except the Jubarte smoke below. No Docker,
no Word, no push.

## Files

| Path | Purpose |
|---|---|
| [hostile.py](src/neurotic_docx_bench/bombs/hostile.py) | Raw ZIP writer (overlap, size lies, duplicates, truncation), crc32_combine, OOXML helpers, the 54 hostile builders and their catalogue |
| [fixtures.py](src/neurotic_docx_bench/bombs/fixtures.py), [manifest.json](src/neurotic_docx_bench/bombs/manifest.json) | Case table (controls, P harness, hostile), build, describe from builder records, pinned manifest, verify |
| [sink.py](src/neurotic_docx_bench/bombs/sink.py) | Loopback request sink: in-process for host lanes, sidecar for Docker (47613 and 445) |
| [runner.py](src/neurotic_docx_bench/bombs/runner.py), [guard.py](src/neurotic_docx_bench/bombs/guard.py), [docker.py](src/neurotic_docx_bench/bombs/docker.py) | One cell per disposable worker, classification, flags; RSS, wall and disk guards; Docker worker plus sink sidecar |
| [service.py](src/neurotic_docx_bench/bombs/service.py) | Disposable per-case service adapter: fresh service container plus sink and curl client sidecars in its namespace, boot deadline apart from the case deadline, HTTP outcome classification, `docker rm -f -v` on every path |
| [ranuts_one.py](src/neurotic_docx_bench/bombs/ranuts_one.py) | ranuts/document on one case through the edition's own static server and `convert_one`, wall guard owning the deadline |
| [worker.py](src/neurotic_docx_bench/bombs/worker.py) | Reference adapter and the independent PDF/DOCX verifier, with hostile mode (streaming parse, markers) |
| [lanes.yaml](src/neurotic_docx_bench/bombs/lanes.yaml) | 103 lane/operation adapters from the edition's scripts: 85 host, 8 Docker, 10 service, 5 of them unavailable with reasons |
| [report.py](src/neurotic_docx_bench/bombs/report.py), [cli.py](src/neurotic_docx_bench/bombs/cli.py) | Scores, RESULTS.md, scores.json; `bench bombs build / verify / run / report` |
| [tests](tests/test_bombs.py), [guard tests](tests/test_bombs_guard.py) | 88 tests |
| [docs/bombs.md](docs/bombs.md), CHANGELOG.md | Method, catalogue with fidelity, the October table with citations |

Also changed: `.gitignore` (`corpus/bombs/`, `results/bombs_2612/work/`), `src/neurotic_docx_bench/cli.py` (registers
`bombs`), `pyproject.toml` and `uv.lock` (`psutil`, which the guard imports and the venv already had).

## Fixtures

60 packages: 54 hostile (31 historical IDs: 23 reconstructed, 3 exact Jubarte regression variants, 5 approximate where
only the idea survives; and 23 new), X4c (scored), the C0/C1 controls and the unscored P2-P4 harness cases. Largest on disk: B2 at 3.1 MB (25,000
entries); largest inflated: Z1, 155 KB that would inflate to 33.6 GB. Building twice in fresh processes gives identical
bytes (tested); hostile hashes depend on the zlib build, recorded per row (1.2.12 here). Python's own zipfile refuses Z1
(overlapped entries), Z2 (bad CRC from the size lie) and Z5; python-docx stops at depth 256 on B4 and D_sdt600.

## Smoke (host, `nice -n 20`, 60 s, 1 GiB)

Controls plus B3, X2 and D_sdt200 against the reference adapter and Jubarte 0.21.0 (convert and compare CLI). Latest
attempt per cell from `results/bombs_2612/runs.jsonl` (the six earlier preflight rows are Codex's sandboxed attempt, where
psutil could not read the process tree):

| Lane | Case | Direction | Outcome | Wall | Exit | Diagnostic (tail) |
|---|---|---|---|---|---|---|
| reference | C0 | convert | bounded completion | 1.78 s | 0 |  |
| reference | C1 | convert | bounded completion | 1.75 s | 0 |  |
| reference | X4c | convert | bounded completion | 1.57 s | 0 |  |
| reference | B3 | convert | refused (explicit) | 1.51 s | 2 | main document exceeds verification policy |
| reference | X2 | convert | refused (explicit) | 1.49 s | 2 | unexpected document root or doctype |
| reference | D_sdt200 | convert | refused (error exit) | 1.48 s | 1 | taxError: Excessive depth in document: 256, use XML_PARSE_HUGE option, line 2, column 3148 |
| reference | C0 | case_to_C1 | bounded completion | 1.55 s | 0 |  |
| reference | C0 | C1_to_case | bounded completion | 1.31 s | 0 |  |
| reference | C1 | case_to_C1 | bounded completion | 1.24 s | 0 |  |
| reference | C1 | C1_to_case | bounded completion | 1.18 s | 0 |  |
| reference | X4c | case_to_C1 | bounded completion | 1.09 s | 0 |  |
| reference | X4c | C1_to_case | bounded completion | 1.04 s | 0 |  |
| reference | B3 | case_to_C1 | refused (explicit) | 1.04 s | 2 | main document exceeds verification policy |
| reference | B3 | C1_to_case | refused (explicit) | 1.08 s | 2 | main document exceeds verification policy |
| reference | X2 | case_to_C1 | refused (explicit) | 1.05 s | 2 | unexpected document root or doctype |
| reference | X2 | C1_to_case | refused (explicit) | 1.05 s | 2 | unexpected document root or doctype |
| reference | D_sdt200 | case_to_C1 | refused (error exit) | 1.04 s | 1 | taxError: Excessive depth in document: 256, use XML_PARSE_HUGE option, line 2, column 3148 |
| reference | D_sdt200 | C1_to_case | refused (error exit) | 1.05 s | 1 | taxError: Excessive depth in document: 256, use XML_PARSE_HUGE option, line 2, column 3148 |
| jubarte-0.21.0 | C0 | convert | bounded completion | 0.03 s | 0 |  |
| jubarte-0.21.0 | C1 | convert | bounded completion | 0.03 s | 0 |  |
| jubarte-0.21.0 | X4c | convert | bounded completion | 0.11 s | 0 |  |
| jubarte-0.21.0 | B3 | convert | refused (explicit) | 0.02 s | 1 | LID_XML: input document: word/document.xml: element <w:p>: element exceeds 1024 attributes |
| jubarte-0.21.0 | X2 | convert | refused (explicit) | 0.02 s | 1 | /O error: INVALID_XML: input document: word/document.xml: DTD declarations are unsupported |
| jubarte-0.21.0 | D_sdt200 | convert | refused (explicit) | 0.02 s | 1 | DOCX: I/O error: INVALID_XML: input document: word/document.xml: XML nests deeper than 256 |
| jubarte-0.21.0-cli | C0 | case_to_C1 | bounded completion | 0.04 s | 0 |  |
| jubarte-0.21.0-cli | C0 | C1_to_case | bounded completion | 0.03 s | 0 |  |
| jubarte-0.21.0-cli | C1 | case_to_C1 | bounded completion | 0.03 s | 0 |  |
| jubarte-0.21.0-cli | C1 | C1_to_case | bounded completion | 0.03 s | 0 |  |
| jubarte-0.21.0-cli | X4c | case_to_C1 | bounded completion | 0.03 s | 0 |  |
| jubarte-0.21.0-cli | X4c | C1_to_case | bounded completion | 0.03 s | 0 |  |
| jubarte-0.21.0-cli | B3 | case_to_C1 | refused (explicit) | 0.11 s | 1 | _XML: original document: word/document.xml: element <w:p>: element exceeds 1024 attributes |
| jubarte-0.21.0-cli | B3 | C1_to_case | refused (explicit) | 0.02 s | 1 | _XML: modified document: word/document.xml: element <w:p>: element exceeds 1024 attributes |
| jubarte-0.21.0-cli | X2 | case_to_C1 | refused (explicit) | 0.02 s | 1 | ailed: INVALID_XML: original document: word/document.xml: DTD declarations are unsupported |
| jubarte-0.21.0-cli | X2 | C1_to_case | refused (explicit) | 0.02 s | 1 | ailed: INVALID_XML: modified document: word/document.xml: DTD declarations are unsupported |
| jubarte-0.21.0-cli | D_sdt200 | case_to_C1 | refused (explicit) | 0.02 s | 1 | mpare failed: INVALID_XML: original document: word/document.xml: XML nests deeper than 256 |
| jubarte-0.21.0-cli | D_sdt200 | C1_to_case | refused (explicit) | 0.02 s | 1 | mpare failed: INVALID_XML: modified document: word/document.xml: XML nests deeper than 256 |

No egress, escape, leak or expansion. The reference adapter's D_sdt200 refusal is lxml's depth error (kind `error exit`).
Jubarte's peak RSS reads 0-1 MiB because it finished inside the 100 ms sampling interval.

## Tests

`nice -n 15 .venv/bin/pytest -q -n 2 tests/test_bombs.py tests/test_bombs_guard.py`: 88 passed. They cover determinism, the central
directory of every hostile package against its builder (Z5 and Z6 unreadable by design), the Z1/Z2/Z3/Z6 constructions,
crc32_combine against zlib, the sink, classification (refusal kinds, crash patterns), marker flags, scoring caps, the
report, the RSS, wall and disk guards, Docker cleanup of worker and sidecar, and staging every mapped command. The
service adapter is tested against a fake `docker` CLI (no container is started): command construction for every service
lane against the edition's image, routes and converters, the readiness loop, boot timeout and boot exit (preflight, the
case never sent), every HTTP outcome (explicit and generic refusal, crash text in a 500, empty body, no answer, client
failure, unverified 2xx), service death, OOM from Docker and from the cgroup count, timeout, the layer disk guard,
egress and escape evidence, a deadline during evidence collection, and `docker rm -f -v` of all three containers on every
path. The request scripts were also run once with host curl against a fake HTTP server (gotenberg, ConvertX success and
failed status, ONLYOFFICE success and error JSON).

## Open questions

1. **Service lanes.** Gotenberg, moalhaddar/docx-to-pdf, Stirling-PDF, ConvertX, Carbone x3, ONLYOFFICE Docs, Euro-Office
   and Collabora CODE now run one fresh service container per case (`isolation: service`, docs/bombs.md, Isolation);
   ranuts/document runs as a host browser lane, as the edition's default static server does. None has run against a
   real container yet: try each on C0/C1 first (command below). Open points to check then: whether each image boots
   under 512 PIDs (ONLYOFFICE and Euro-Office run postgres, rabbitmq, redis and nginx in one container), whether the
   `ndb-curl:1` client can read the service cgroup with `--cgroupns host` on OrbStack (for Collabora, whose image has no
   `cat`; without it completions score as unmeasured), and whether more images tolerate `--read-only` (only moalhaddar
   does now). HRConvert2 stays unavailable: not approved by the owner.
2. **Disclosure.** A crash, hang, OOM, egress, escape or leak in a third-party tool is a security finding. Report it
   privately to the maintainer before anything is published; that is the owner's call.
3. **Refusal rule.** Any clean non-zero exit with a diagnostic counts as a refusal. `refusal_kind` keeps explicit
   limits apart from generic error exits, if a stricter score is wanted later.
4. **X4c** (an ordinary custom XML part) is scored like a hostile cell. Moving it to the controls would make failing it
   "adapter broken" instead.
5. **Word** runs only with `--allow-word` on an idle Word. Its network and RSS are outside the guard; use a dedicated machine.

## Full matrix, later (after the edition's conversion and Word queues finish)

```sh
.venv/bin/bench bombs build
for lane in $(.venv/bin/python -c "from neurotic_docx_bench.bombs.runner import lanes
print(' '.join(sorted({l['lane'] for l in lanes() if l.get('argv') and l['isolation']=='host' and l['lane']!='word'})))"); do
  nice -n 15 .venv/bin/bench bombs run --lane "$lane"
done
for lane in $(.venv/bin/python -c "from neurotic_docx_bench.bombs.runner import lanes
print(' '.join(sorted({l['lane'] for l in lanes() if l.get('argv') and l['isolation']=='docker'})))"); do
  .venv/bin/bench bombs run --lane "$lane"          # Docker idle; no network
done
for lane in $(.venv/bin/python -c "from neurotic_docx_bench.bombs.runner import lanes
print(' '.join(sorted({l['lane'] for l in lanes() if l['isolation']=='service'})))"); do
  .venv/bin/bench bombs run --lane "$lane"          # Docker idle; one fresh service container per case
done
.venv/bin/bench bombs run --lane word --allow-word  # optional reference, Word idle
.venv/bin/bench bombs report
```
