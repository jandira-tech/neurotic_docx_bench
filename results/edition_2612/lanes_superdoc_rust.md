# SuperDoc Rust SDK lane (edition 2026-12): `superdoc-rust-2.34.0`

**Status (2026-12-03 00:31 UTC): the full 1000-pair run is in progress** (started 00:30:31 UTC, 2 SDK
clients, detached). The 5-pair smoke test passed. Counts below are filled in from the run's records
when it ends. Until then, read them with the "check" command.

## Version and runtime

* Crate: **`superdoc-sdk` 2.34.0** on crates.io, its newest version on 2026-12-02. crates.io
  `max_version` = `newest_version` = 2.34.0, published 2026-12-02T12:19:57Z, MSRV 1.85, AGPL-3.0.
  Pinned `=2.34.0` in `bin/superdoc-rust-2.34.0/Cargo.toml`. `Cargo.lock` is beside it (tokio 1.54.1,
  serde_json 1.0.154). Built with cargo 1.100.1 (release build: about 13 minutes, mostly the 327k-line
  generated `types.rs`).
* Runtime: `RuntimeManifest::pinned()` → `resolve` (on a miss, `install`) into
  `bin/superdoc-rust-2.34.0/.superdoc-runtime`. Pinned runtime **`rust-2.34.0-92855515c8c6c44f2bea50d52f1548994473f275`**,
  target `darwin-arm64`, archive sha256 `d1dd55d7…b179` (46 MB tar.gz, about 123 MB unpacked). It is
  downloaded from `github.com/superdoc/docx-editor/releases/download/sdk-runtime-rust-2.34.0-92855515…`
  and verified by the SDK (archive digest, then a per-file inventory).
* **Same engine as the Python and Node lanes.** The runtime's `superdoc` executable is byte-identical
  to the one bundled by PyPI `superdoc-sdk-cli-darwin-arm64` 2.34.0 (Python lane) and npm
  `@superdoc/sdk-darwin-arm64` 2.34.0 (Node lane). All three have sha256
  `c42faea9b044e080a5dbbdede95310d3b1c155326dd96e40800431ec003e9cbb`, 123,112,784 bytes, and all
  three report `--version` 0.57.0. The Rust manifest names the runtime by a git commit
  (`92855515…`). The Python and Node packages name it by the SDK version (2.34.0).

## Flow (the Python lane's, `src/neurotic_docx_bench/superdoc_gen.py`)

`bin/superdoc-rust-2.34.0/src/main.rs` runs this flow for each pair:

1. Open base, then target.
2. `target.api().diff().capture({})`, then close target.
3. `base.diff().compare({targetSnapshot})`.
4. `base.diff().apply({diff, changeMode: "tracked"})`.
5. `base.save({out, force: true})`, then close base.

Every close is `{discard: true}` under a 10 s guard. Closes sit in finally-style paths, so a failed
step never leaks a session.

* Identity: `ClientOptions{user_name: "superdoc", user_email: "bench@example.com"}`, the same as the
  Python lane (`AsyncSuperDocClient(user={"name": "superdoc", ...})`, its default `--author`).
* One long-lived `Client` per worker. The coordinator capped the lane at **2 workers** because the
  machine was overloaded (the brief allowed 4).
* Each pair gets 120 s (`tokio::time::timeout`). On a timeout, the lane records
  `timeout after 120s`, shuts the client down (20 s guard) and connects a fresh one. It also
  reconnects after errors that can retire the connection: `TIMEOUT`, `HOST_*`,
  `DOCUMENT_STATE_UNKNOWN`, `DOCUMENT_CLOSED`, `outcome_unknown`.
* Per-request timeout: the SDK default (`hostDefaultRequestTimeoutMs` = 30 s). The Python SDK's
  default watchdog is 35 s.
* Output paths:
  * redlines: `results/redlines_0929_full/superdoc-rust-2.34.0/docx/<key>_superdoc-rust-2.34.0.docx`.
    Each is saved first to `.partial/`, then renamed, so a killed run never leaves a truncated DOCX.
  * failures: `generate_failures.json`, as `[{doc, stage: "generate", error: "<SDK code>: <host message>"}]`.
  * timings: `generate_timings.json`, as `{key: seconds}`.
  * Both records are rewritten every 10 pairs and at the end.
* Resumable: a pair whose output exists is skipped. Earlier failures of pairs that are not retried
  are kept.

## Commands (from the bench root)

* Build: `CARGO_BUILD_JOBS=4 cargo build --release -j 4 --locked --manifest-path results/edition_2612/bin/superdoc-rust-2.34.0/Cargo.toml`
* Runtime only: `results/edition_2612/bin/superdoc-rust-2.34.0/target/release/superdoc-rust-lane --lane superdoc-rust-2.34.0 --cache results/edition_2612/bin/superdoc-rust-2.34.0/.superdoc-runtime --install-only`
* Run or resume the lane: `results/edition_2612/bin/superdoc-rust-2.34.0/run.sh`. Its log is
  `logs/superdoc-rust-2.34.0.generate.log`, and it ends with gen.sh's `<lane> exit <rc> …: N docx`
  line, so `report.py`'s `gen_done` can read it.
* Check: `ls results/redlines_0929_full/superdoc-rust-2.34.0/docx | wc -l; python3 -c "import json,collections as c; f=json.load(open('results/redlines_0929_full/superdoc-rust-2.34.0/generate_failures.json')); print(len(f)); print(c.Counter(x['error'][:100] for x in f).most_common(8))"`

## Smoke test (5 pairs: 3 the Python lane wrote, 2 it refused)

The smoke run wrote 3 redlines and 2 refusals in 22 s.

* Redlines: `w:ins`/`w:del` counts were 3/3, 3/3 and 11/4. They are identical to the Python lane's.
  `word/document.xml` is byte-identical to the Python lane's once `w:date` is removed. Authors match:
  `superdoc`, plus `Online User`, which was already in the source document.
* Refusals: both carry the Python lane's exact message, prefixed by the SDK code
  `CAPABILITY_UNSUPPORTED`. One is "tracked shared definition replacement is not supported". The
  other is "cannot apply the complete diff because changed families [body (blocked: …)]".

## Outcome counts vs the Python lane (superdoc-2.34.0)

| lane | redlines | refusals / failures |
|---|---|---|
| superdoc-2.34.0 (PyPI) | 132 | 868 (864 records in its `generate_failures.json`) |
| superdoc-rust-2.34.0 (crates.io) | *pending: run in progress* | *pending* |

The Python lane's refusals, all `diff.apply` refusals before mutation:

| refusal | count |
|---|---|
| tracked shared definition replacement | 558 |
| section count changes need a verified section topology plan | 132 |
| comment replay is unsafe | 119 |
| changed families blocked (body) | 32 |
| tracked table row replay is unsafe | 17 |
| host watchdog timeouts | 6 |

The engine is the same binary, so the Rust lane is expected to give the same refusals. Watchdog or
timeout cases may differ (30 s request default, a 120 s pair limit, 2 clients on a loaded machine).

## Reviewer notes

* The Rust SDK routes the error's host text to `Error.host_message`. Its Debug/Display deliberately
  omit that text, so the lane records `code: host_message` explicitly.
* `Installation::host_options()` re-hashes every runtime file (about 123 MB). The lane calls it once
  and clones the `HostOptions` for each reconnect.
* The diff payloads are passed through as JSON. Capture result → `targetSnapshot` and compare result
  → `diff` are re-typed via serde, because the generated types have hashed names.
