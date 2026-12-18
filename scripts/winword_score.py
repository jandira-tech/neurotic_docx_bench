"""Score the edition's lanes against Word for Windows (scripts/winword.py made the Windows oracle and exports).

    uv run python scripts/winword_score.py convert [lane ...]   # every DOCX->PDF lane of convert_1000
    uv run python scripts/winword_score.py redline [lane ...]   # every redline lane of redline_1000
    uv run python scripts/winword_score.py tracks  [lane ...]   # accept all / reject all

Same scorers, same sets, same ITT rule as the Word for Mac edition; only the oracle (and, for redlines, the
printer of the tools' DOCX) is Word for Windows. Nothing here writes over a Word for Mac file:

* convert: ``bench docx-to-pdf --score-only --config bench.winword.yaml --no-store`` on each lane's own PDFs
  (``results/edition_2612/work/convert/<lane>``, made once for the Mac edition), report in
  ``results/edition_2612_winword/convert/docx_to_pdf_<lane>.json``;
* redline: ``measure.py --fresh results/compare_winword/out --fresh-only --tag winword --cand-dir
  <lane>/pdf_by_wordwin`` → ``results/redlines_0929_full/scores_<lane>_set-redline_1000_winword.json``;
* tracks: the edition's track scorer (``pipeline.score_folders_plain``) on ``<lane>/<track>/by_wordwin`` against
  Word for Windows' own compare accepted / rejected by Word for Windows →
  ``results/edition_2612_winword/tracks/scores_<track>_<lane>.json``.

Rasters live in a work folder removed after each lane (the repo rule: rasters deleted after each tool).
"""

from __future__ import annotations

import csv
import json
import os
import shutil
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results/edition_2612_winword"
R = ROOT / "results/redlines_0929_full"
WORK = ROOT / "out/winword/score"
LANE_DIRS = ROOT / "out/winword/convert_lane_dirs.json"


WIN_RUNS = OUT / "work/convert"  # lanes run again on the Windows VM (docs/WINCONVERT.md, scripts/winconv/lanes.py)


def convert_lanes() -> dict[str, dict]:
    """lane -> {tool, version, dir, ran_on}. A lane run in full on the Windows VM (its provenance.json there, with no
    trial limit) is scored from those PDFs; any other lane from the PDFs its Mac run made, marked ran_on macos."""
    dirs = json.loads(LANE_DIRS.read_text())
    got = {}
    for f in sorted(ROOT.glob("results/docx_to_pdf_*_set-convert_1000.json")):
        lane = f.name[len("docx_to_pdf_"):-len("_set-convert_1000.json")]
        d = json.loads(f.read_text())
        (tool, t), = d["tools"].items()
        prov = WIN_RUNS / lane / "provenance.json"
        if prov.is_file() and json.loads(prov.read_text()).get("limit") is None:
            got[lane] = {"tool": tool, "version": t.get("version"), "dir": str((WIN_RUNS / lane / "pdf").relative_to(ROOT)),
                         "ran_on": "windows"}
        else:
            got[lane] = {"tool": tool, "version": t.get("version"), "dir": (dirs.get(lane) or [None])[0], "ran_on": "macos"}
    # A lane the Mac edition ran but never scored (pandoc-3.14-tectonic, pandoc-3.14-weasyprint, weavon-0.3.0: no
    # results/docx_to_pdf_<lane>_set-convert_1000.json) is still scored when the VM ran it in full; it has no Mac
    # score to sit beside, so its tool is the lane name.
    for prov in sorted(WIN_RUNS.glob("*/provenance.json")):
        lane = prov.parent.name
        if lane in got or lane.endswith(".trial") or ".prev-" in lane or ".failed-" in lane or json.loads(prov.read_text()).get("limit") is not None:
            continue
        got[lane] = {"tool": lane, "version": None, "dir": str((WIN_RUNS / lane / "pdf").relative_to(ROOT)),
                     "ran_on": "windows"}
    return got


def score_convert(only: list[str]) -> None:
    files = []
    for r in csv.DictReader(open(ROOT / "results/sets/convert_1000.csv")):
        rel = Path(r["docx"]).relative_to("corpus/word")
        files += ["--files-list", str(Path("corpus/word_windows") / rel)]
    (OUT / "convert").mkdir(parents=True, exist_ok=True)
    for lane, info in convert_lanes().items():
        if only and lane not in only:
            continue
        if os.environ.get("NDB_RAN_ON") and info["ran_on"] != os.environ["NDB_RAN_ON"]:
            continue  # NDB_RAN_ON=windows: only the lanes the VM ran again
        out = OUT / "convert" / f"docx_to_pdf_{lane}.json"
        if out.is_file():
            print(f"{lane}: done already ({out.name})", flush=True)
            continue
        if not info["dir"] or not any((ROOT / info["dir"]).glob("*.pdf")):
            # no PDF at all: the lane failed every document, 0 under ITT (as in the Mac report)
            out.write_text(json.dumps({"lane": lane, "oracle": "microsoft_word_windows", "n": 1000, "tools": {
                info["tool"]: {"tool": info["tool"], "version": info["version"], "mean": 0.0, "median": 0.0,
                               "n_scored": 0, "itt_n": 1000, "failures": 1000, "per_doc": {}}}}, indent=1))
            print(f"{lane}: no PDFs, ITT 0", flush=True)
            continue
        work = WORK / f"convert-{lane}"
        shutil.rmtree(work, ignore_errors=True)
        cmd = ["uv", "run", "bench", "docx-to-pdf", "--score-only", "--tool", info["tool"],
               "--tool-version", info["version"] or lane, "--location-to-score", info["dir"],
               "--origin", "list", *files, "--config", "bench.winword.yaml", "--no-store",
               "--json", str(out), "--work-dir", str(work), "--jobs", os.environ.get("NDB_SCORE_JOBS", "8")]
        print(f"{lane}: scoring {info['dir']}", flush=True)
        rc = subprocess.call(cmd, cwd=ROOT, stdout=open(WORK / f"convert-{lane}.log", "w"), stderr=subprocess.STDOUT)
        shutil.rmtree(work, ignore_errors=True)
        if rc or not out.is_file():
            print(f"{lane}: FAILED rc={rc} (log {WORK / f'convert-{lane}.log'})", flush=True)
            continue
        d = json.loads(out.read_text())
        d["lane"], d["oracle"] = lane, "microsoft_word_windows"
        d["candidates_ran_on"], d["candidates_dir"] = info["ran_on"], info["dir"]
        out.write_text(json.dumps(d, indent=1))
        t = next(iter(d["tools"].values()))
        print(f"{lane}: ITT mean {t['mean']:.2f}, median {t['median']:.2f}, scored {t['n_scored']}/{t['itt_n']}",
              flush=True)


def redline_lanes() -> list[str]:
    return [ln.strip() for ln in open(ROOT / "results/edition_2612/word_queue.txt") if ln.strip() and ":" not in ln]


def score_redline(only: list[str]) -> None:
    for lane in redline_lanes():
        if only and lane not in only:
            continue
        cand = R / lane / "pdf_by_wordwin"
        cand.mkdir(parents=True, exist_ok=True)
        cmd = ["uv", "run", "python", str(R / "measure.py"), "--fresh", "results/compare_winword/out", "--fresh-only",
               "--tag", "winword", "--cand-dir", str(cand), "--sample-csv", str(R / "set-redline_1000.csv"),
               "--device", "mps", "--jobs", "8", lane]
        print(f"{lane}: measuring", flush=True)
        subprocess.call(cmd, cwd=ROOT)


def score_tracks(only: list[str]) -> None:
    """tracks.py's ``score`` with Word for Windows on both sides: the oracle is Windows Word's Accept/Reject All of
    its own compare, the candidate Windows Word's Accept/Reject All of the lane's redline. A compare the Windows
    Word could not make has no oracle and leaves the selection (``no_oracle``); a missing candidate is 0 (ITT)."""
    from neurotic_docx_bench import pipeline

    (OUT / "tracks").mkdir(parents=True, exist_ok=True)
    for track in ("accepted", "rejected"):
        sel_all = list(csv.DictReader(open(R / f"set-redline_1000_{track}.csv")))
        odir = ROOT / f"results/compare_winword/{track}"
        sel = [r for r in sel_all if (odir / f"{r['id']}_{track}.pdf").is_file()]
        no_oracle = [r["id"] for r in sel_all if r not in sel]
        for lane in redline_lanes():
            if only and lane not in only:
                continue
            src = odir if lane == "word-identity" else R / lane / track / "by_wordwin"
            name = (lambda i: f"{i}_{track}.pdf") if lane == "word-identity" else (lambda i: f"{i}_{track}_{lane}.pdf")
            with tempfile.TemporaryDirectory(prefix=f"wintrack-{track}-{lane}.", dir=WORK) as tmp:
                o, c, work = (Path(tmp) / d for d in ("oracle", "candidate", "work"))
                for d in (o, c, work):
                    d.mkdir()
                for r in sel:
                    (o / f"{r['id']}.pdf").symlink_to((odir / f"{r['id']}_{track}.pdf").resolve())
                    if (src / name(r["id"])).is_file():
                        (c / f"{r['id']}.pdf").symlink_to((src / name(r["id"])).resolve())
                rows = pipeline.score_folders_plain(o, c, work)
            scores = {r["id"]: (pipeline.overall_from_result(rows[r["id"]]) if rows.get(r["id"]) else None) for r in sel}
            scored = [v for v in scores.values() if v is not None]
            itt = [v if v is not None else 0.0 for v in scores.values()]
            summary = {"n": len(sel), "n_scored": len(scored), "no_oracle": len(no_oracle),
                       "mean": round(statistics.mean(scored), 4) if scored else None,
                       "median": round(statistics.median(scored), 4) if scored else None,
                       "itt_mean": round(statistics.mean(itt), 4) if itt else None,
                       "itt_median": round(statistics.median(itt), 4) if itt else None,
                       "exact_100": sum(v >= 100 for v in scored), "at_least_90": sum(v >= 90 for v in scored),
                       "below_50": sum(v < 50 for v in scored)}
            scalars = {k: {f: v for f, v in res.items() if isinstance(v, (int, float, str, bool)) or v is None}
                       for k, res in rows.items()}
            out = OUT / "tracks" / f"scores_{track}_{lane}_set-redline_1000_winword.json"
            out.write_text(json.dumps({"lane": lane, "track": track, "oracle": "microsoft_word_windows",
                                       "summary": summary, "scores": scores, "rows": scalars,
                                       "keys": [r["id"] for r in sel], "no_oracle": no_oracle}, indent=1))
            print(f"{lane} {track}: {summary}", flush=True)


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    what, only = sys.argv[1], sys.argv[2:]
    {"convert": score_convert, "redline": score_redline, "tracks": score_tracks}[what](only)


if __name__ == "__main__":
    main()
