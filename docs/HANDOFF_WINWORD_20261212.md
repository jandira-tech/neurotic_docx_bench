# Handoff: Word for Windows results, edition 2026-12 (2026-12-12, 10:20 UTC)

Goal: score edition 2026-12 against **Word for Windows** as the oracle, alongside the Mac
results. The Mac results stay as they are; both are published. Only Word's own work is
redone (its PDFs, compares and accept/reject runs). The tools' outputs are reused as they
are. Nothing is committed yet.

## Outcome (2026-12-18)

This handoff is the 2026-12-12 snapshot; everything it lists as running or queued has finished.
Committed on `edition/2026-12` in dbd75444, with the maintainer replies recorded in 94a94a14
(`docs/REQUESTS_20261216.md`). The Windows results page is
[`results/edition_2612_winword/REPORT.md`](../results/edition_2612_winword/REPORT.md):

- DOCX to PDF: 85 of 85 lanes scored against Word for Windows. 69 ran the tool's Windows build on
  the VM (`docs/WINCONVERT.md`); 16 have no Windows build and use the Linux container's PDFs.
- Redlines: 42 lanes scored against Word for Windows' own compare. Accept all and Reject all: 42
  lanes each (weavon-0.3.1 and genoffice-0.14.953 were scored on the evening of 2026-12-18).
- Calibration: `word-identity` (Word's compare re-exported) has ITT mean 85.08 on Windows and 85.06
  on the Mac. Accept/Reject identity is 100.00 on Windows (96.28 and 98.43 on the Mac).
- Colab is stopped. The background scripts named below exited; nothing of theirs is running.

The rest of this file is the record of 2026-12-12, kept as it was.

## Where things stand

| Phase | State |
|---|---|
| Word convert (oracle PDFs of convert_1000) | 1000/1000 → `corpus/word_windows/<state>/{docx,pdf}` |
| Word compare (redline oracle) | 1000/1000 → `results/compare_winword/out` |
| Word identity | 1000/1000 |
| Word renders of lane redlines | 20457 ok, 1627 failed. Of the failures, 469 are a path-length bug (fixed below) and 1158 are files Word will not open ("appears to be corrupted" / "error trying to open"), which stay failures. |
| Word accept/reject tracks | 4770 ok, 266 failed; the retry pass is running |
| Convert scoring | 27 of 73 lanes in `results/edition_2612_winword/convert/docx_to_pdf_<lane>.json`; 46 to go |
| Redline / tracks scoring | not started (queued, see below) |
| Windows results page | not written |

**Colab is stopped** (`colab stop -s ndb-score`; 69.30 compute units left). Its three
finished lanes are in the convert folder: calligra, carbone-ice and carbone-onlyoffice.
calibre came from the earlier A100 run. carbone-5.18.0 was cut off mid-lane and is
left to the Mac.

## Running in the background on this Mac (nohup, survive the session)

- `scripts/winword_score.py convert $(cat out/winword/lanes_mac.txt)` (pid 45087), log
  `out/winword/logs/score_convert_mac.log`. This is the Mac half, 39 lanes; it is on
  jubarte-js-0.2.0.
- `out/winword/mac_then_colab_lanes.sh` (pid 69396), log
  `out/winword/logs/score_convert_mac_tail.log`. When the Mac half finishes, it scores
  Colab's lanes (`out/winword/lanes_colab.txt`) in reverse order and skips every JSON that
  already exists. So it finishes all 73 on its own, at about 25 to 30 minutes a lane
  (8 jobs, torch-mps).
- `out/winword/queue.sh` (pid 37000), log `out/winword/logs/queue.log`. The Word queue on
  the VM, now in its tracks retry, then `link tracks` and `status`.
- `out/winword/after_queue.sh` (pid 94808), log `out/winword/logs/after_queue.log`. It
  waits for queue.sh, then runs `run lanes --retry-failed` (picks up the 469 long-path
  jobs), `link lanes`, `status`, `winword_score.py redline`, `winword_score.py tracks`.
  Redline scoring will run alongside the convert scoring; they compete for CPU but don't
  conflict.

To stop everything: `pkill -f after_queue.sh; pkill -f mac_then_colab; pkill -f winword_score.py; pkill -f out/winword/queue.sh`.
Every step resumes: a JSON that exists is skipped, and a Word job marked ok is not redone.
The unrelated screen session `ndb-wordq` (`results/edition_2612/word_queue.sh`) belongs to
another task; leave it alone.

## Files (all uncommitted)

- `scripts/word_windows.py` runs **on Windows**, driving Word through COM. Inline markup
  priming; PDF export with ExportFormat 17, OptimizeFor print, Item 7 (with markup);
  CompareDocuments with RevisedAuthor "Comparison"; AcceptAll and RejectAll. It holds an
  msvcrt lock at `C:\ndbwin\driver.lock` (one driver at a time). It has `--retry-failed`.
  **New today:** `_long()` adds the `\\?\UNC\` prefix to the paths it reads and writes on
  the `\\Mac\ndb` share. The `python-redlines-3.0.0-ooxmlpowertools` names (up to 186
  characters) pushed those paths past MAX_PATH and gave FileNotFoundError. Tested on the
  VM with a 266-character path.
- `scripts/winword.py` is the Mac orchestrator: `jobs|run|link|status`, with job and
  result files in `out/winword/jobs/`.
- `scripts/winword_score.py` scores `convert|redline|tracks` against the Windows oracle
  (`bench.winword.yaml`) with `--no-store`. It sets `NDB_SCORE_JOBS` (default 8) and
  deletes the work dir after each lane, so rasters go once a lane is scored.
- `bench.winword.yaml` points `oracle_roots.word` and `word_pdf.root` at `corpus/word_windows`.
- `results/redlines_0929_full/measure.py` gained `--tag` and `--fresh-only` (used with
  `--tag winword`).
- `.gitignore` and `RESULTS_v1.0.0.md` were already changed before this work and are not part of it.

The stores (`results/bench.jsonl`, `converters.jsonl`, `speed.jsonl`) were **not** touched.

## Checks done

- **The oracle really is Windows.** For soffice-26.8.3, Windows mean 58.81 / median 57.02
  against Mac 58.80 / 57.04. Per document they differ by 1.62 on average (largest 34.25),
  and no document scores the same, so the scorer read the Windows PDFs.
- **The fonts are Windows fonts.** The Windows PDFs are made by "Microsoft Word for
  Microsoft 365". The font versions embedded in them match the VM's `C:\Windows\Fonts`:
  Arial 7.07, Calibri 6.27, Times New Roman 7.13, Segoe UI Bold 5.72. The Mac has Arial
  5.01.2x, Calibri 6.20 and no Segoe UI.
- **CUDA scores match MPS.** calibre on the A100: 40.82 / 40.44 (996 of 1000 scored);
  the Mac edition gives 40.92.

## Left to do

1. Let the background jobs finish. The convert lanes are the long pole, about 46 lanes ×
   about 27 minutes, roughly 20 hours on the Mac alone. To speed it up, restart a Colab T4:
   `colab new -s ndb-score --gpu T4 --high-mem`, then upload the bundle in
   `/private/tmp/claude-501/s/062039232593/scratchpad/colab_bundle/` and run
   `colab_boot.py` there (`BENCH_DEVICE=cuda`, `NDB_SCORE_JOBS=8`). Give it the lanes
   still missing, and restart `out/winword/colab_sync.sh`. The scratchpad may have been
   cleared; if so, rebuild the bundle as described in the script.
2. Check `out/winword/logs/after_queue.log`. Lanes should end with about 1158 failures,
   all of them Word refusing broken files. Then check the redline and tracks scores.
3. Write the Windows results page beside the Mac one. Note there: the fonts check above;
   compare ordering and author colours; the inline markup priming; documents Word locks or
   will not open; and the calibration against the Mac oracle.
4. Commit only when asked; leave out `out/`, `corpus/word_windows` binaries and other
   sessions' changes.

**Update 2026-12-18.** The `corpus/word_windows` binaries are published as fixture set `windows-v1`
(fixtures dataset commit `eca24929`). `bench fixtures get windows-v1` restores them and checks every
file's hash. `corpus/word_windows/README.md` says how the PDFs were made.

## 2026-12-14: the Windows redline oracle was redone with `Document.Compare`

**What was wrong.** `scripts/word_windows.py` built Word for Windows' compare with
`Application.CompareDocuments` (the legal-blackline call). The Mac oracle comes from AppleScript's
`compare` (`scripts/word_redline.py`), which is `Document.Compare`. The two produce the same revisions in
a different layout: for a replaced block, `CompareDocuments` puts the deletion first, `Document.Compare`
the insertion. So every Windows oracle differed from the Mac's by construction, and lane scores fell
for that reason, not because of Windows: jubarte-0.21.0-cli scored 52.54 on Windows against 75.83 on the
Mac. Seen on pair `c666af0e39`: page 1 of the Windows oracle began with the deleted Polish text, page 1
of the Mac oracle and of the lane's redline with the inserted Russian text.

**Measured before the redo** (20 pairs, words of every page against the Mac oracle's, difflib ratio):
`Document.Compare` 1.000 on 15 of 19, 0.83 to 0.998 on 3, and one pair with no text layer; the old
`CompareDocuments` output 0.47 to 0.94.

**Driver changes** (`scripts/word_windows.py`, compare kind):
- `base.Compare(Name=rev, AuthorName="1", CompareTarget=new, DetectFormatChanges=True,
  IgnoreAllComparisonWarnings=True)`. `AuthorName` is required: without it Word for Windows answers
  "Command failed". `"1"` is the author the Mac compares carry.
- The result is found by exclusion among *named* documents (`_named_docs`). `Document.Compare` on a
  hidden Word leaves nameless helper documents whose properties raise "The object invoked has
  disconnected from its clients".

**Kept, not deleted:**
- `results/compare_winword/out_comparedocuments/`, `accepted_comparedocuments/` and
  `rejected_comparedocuments/` (the old oracle and its tracks);
- `out/winword/jobs_backup/` (the old compare results and tracks results);
- `results/redlines_0929_full/winword_comparedocuments_scores/` (the three redline lanes scored against
  the old oracle).

**What reran:** the 1000 compares (`out/winword/redo_compare.sh`, screen `ndb-winword-compare`, log
`out/winword/logs/redo_compare.log`), then Accept/Reject All of the oracle only (212 jobs; the lanes'
own tracks do not depend on the oracle and were kept). `out/winword/after_redo.sh` (screen
`ndb-winword-redline`) waits for "COMPARE REDONE", suspends the VM, and runs `score_red_tracks.sh`.
Lane PDFs and the convert lane (`corpus/word_windows`) are untouched.

### 2026-12-14 21:15 UTC: the redo checked

- Compare redo: 998/1000 ok (2 time out even at 600 s; recorded failures). Oracle accept/reject: 212/212 ok. The 266 old track failures failed again on the last retry and are final (4770/5036).
- VM suspended at 21:04 UTC; redline scoring started (`out/winword/logs/score_red_tracks.log`).
- First 250 jubarte-0.21.0-cli pairs against the new oracle: Windows 74.61, Mac 77.27 on the same 247 pairs, per-pair median difference -0.25. Against the old `CompareDocuments` oracle the same pairs scored 54.85. The fix holds.
- paper-docx-0.2.1 has 2 outputs on both machines: Windows 78.35, Mac 86.41.

## 2026-12-14: are the Windows convert scores biased by the Mac? Pilot

The convert lanes reuse the PDFs each tool made **on the Mac** (Mac fonts), scored against Word for Windows.
At the user's request convert scoring was stopped on the Mac and on Colab (53 of 73 lane JSONs kept in
`results/edition_2612_winword/convert/`, Colab session terminated) and a pilot measured the effect.

- Sample: 100 of convert_1000 (`random.Random(20261214)`), `out/winword/pilot/sample.csv`.
- On the VM (ARM64): LibreOffice 26.8.3 aarch64 MSI (sha256 matches TDF, signature valid), calibre 9.19.0 64-bit
  MSI (Authenticode valid, Kovid Goyal), jubarte 0.21.0 windows-x86_64 (sha256 matches the release's SHA256SUMS;
  `jubarte 0.21.0+e90681c`, same build as the Mac binary). Admin installs under `C:\ndbwin\tools`.
  Driver `out/winword/pilot/pilot_run.py` (same options as the Mac lanes); 100/100 ok for all three.
- Scored both PDF sets on the same 100 against the Windows oracle (`bench docx-to-pdf --score-only
  --config bench.winword.yaml`), reports `out/winword/pilot/score_<lane>_{win,mac}made.json`.

| lane | VM-made vs Win oracle | Mac-made vs Win oracle | Mac-made vs Mac oracle | per-doc median VM-Mac | VM better on |
|---|---:|---:|---:|---:|---:|
| soffice-26.8.3 | 66.36 | 60.58 | 60.47 | +1.45 | 82/100 |
| calibre-9.19.0 | 43.10 | 42.64 | 42.90 | +0.07 | 54/100 |
| jubarte-0.21.0 | 69.26 | 75.00 | 80.42 | -0.24 | 7/100 |

- soffice on Windows uses the real Calibri/Arial/Times; on the Mac it substituted Carlito/Liberation. The Mac
  made it look 5.8 points worse than it is on Windows.
- jubarte's drop is 21 documents losing more than 10 points. Same fonts and sizes, but the Windows build sets
  Verdana 8 pt narrower (the word "Temel": 22 pt wide on the VM, 24 on the Mac, 25 in Word) and lines tighter:
  a Windows-specific text-measurement difference in jubarte, worth an upstream look.
