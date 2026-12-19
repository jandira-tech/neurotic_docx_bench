"""Word for Windows edition: redo only what Word itself made, on Windows, beside the Word for Mac results.

    uv run python scripts/winword.py jobs  convert|compare|lanes|identity|tracks   # write the phase's job list
    uv run python scripts/winword.py run   <phase> [--workers 4]                    # drive Word in the VM
    uv run python scripts/winword.py link  lanes|tracks                             # place shared outputs per lane
    uv run python scripts/winword.py status

The tools' own outputs do not depend on Word and are reused as they are: each converter's PDFs
(``results/edition_2612/work/convert/<lane>``) and each redline lane's DOCX
(``results/redlines_0929_full/<lane>/docx``). Only Word's own work is made again, by Word for Windows in the
Parallels VM (``scripts/word_windows.py``, driven through ``prlctl exec --current-user``; the repo is the VM's
host share ``\\\\Mac\\ndb``):

* convert  — Word's PDF of every convert_1000 document  → ``corpus/word_windows/<state>/{docx,pdf}``
             (the docx are hard links to corpus/word; ``bench.winword.yaml`` points ``word_pdf.root`` here);
* compare  — Word's compare of every redline_1000 pair, its .docx and PDF
             → ``results/compare_winword/out/<id>__vs__<id>.{docx,pdf}`` (``measure.py --fresh … --fresh-only``);
* lanes    — Word's PDF of every lane's redline DOCX, once per distinct DOCX (sha256)
             → ``results/redlines_winword/by_sha/<sha>.pdf``, linked by ``link lanes`` to
             ``results/redlines_0929_full/<lane>/pdf_by_wordwin/<first key>_<lane>.pdf`` (``measure.py --cand-dir``);
* identity — the ``word-identity`` lane on Windows: Word's own Windows compare exported again;
* tracks   — Word's Accept All / Reject All of Word's Windows compare (the oracle) and of every lane's redline,
             for the accept/reject selections of the Mac edition.

Nothing of Word for Mac is moved or overwritten: every Windows file sits in its own folder or under its own name.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VM = os.environ.get("NDB_WINWORD_VM", "Windows 11")
SHARE = r"\\Mac\ndb"
UV = r"C:\Users\arthrod\.local\bin\uv.exe"
JOBS = ROOT / "out/winword/jobs"
R = ROOT / "results/redlines_0929_full"
CORPUS_WIN = ROOT / "corpus/word_windows"
COMPARE_OUT = ROOT / "results/compare_winword/out"
BY_SHA = ROOT / "results/redlines_winword/by_sha"
TRACK_SHA = ROOT / "results/redlines_winword/tracks"
TRACKS = {"accepted": "accept", "rejected": "reject"}


def win(p: Path) -> str:
    return SHARE + "\\" + str(Path(p).resolve().relative_to(ROOT)).replace("/", "\\")


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def lanes() -> list[str]:
    return [ln.strip() for ln in open(ROOT / "results/edition_2612/word_queue.txt")
            if ln.strip() and ":" not in ln and ln.strip() != "word-identity"]


def pairs() -> list[dict]:
    """redline_1000 rows with the pair's first key (the lanes' DOCX file names)."""
    first: dict = {}
    for r in csv.DictReader(open(R / "set-redline_1000_pairs.csv")):
        first.setdefault((r["base"], r["next"]), r["key"])
    rows = list(csv.DictReader(open(R / "set-redline_1000.csv")))
    for r in rows:
        r["first"] = first[(r["base"], r["next"])]
    return rows


def write(phase: str, jobs: list[dict]) -> None:
    JOBS.mkdir(parents=True, exist_ok=True)
    with open(JOBS / f"{phase}.jsonl", "w") as f:
        for j in jobs:
            f.write(json.dumps(j) + "\n")
    print(f"{phase}: {len(jobs)} jobs -> {JOBS / f'{phase}.jsonl'}")


def jobs_convert() -> list[dict]:
    out = []
    for r in csv.DictReader(open(ROOT / "results/sets/convert_1000.csv")):
        docx = ROOT / r["docx"]
        rel = docx.relative_to(ROOT / "corpus/word")
        state, stem = rel.parts[0], docx.stem
        link = CORPUS_WIN / state / "docx" / f"{stem}.docx"
        link.parent.mkdir(parents=True, exist_ok=True)
        if not link.exists():
            os.link(docx, link)
        out.append({"id": f"convert/{state}/{stem}", "kind": "pdf", "src": win(docx),
                    "out_pdf": win(CORPUS_WIN / state / "pdf") + f"\\{stem}.pdf"})
    return out


def jobs_compare() -> list[dict]:
    COMPARE_OUT.mkdir(parents=True, exist_ok=True)
    return [{"id": f"compare/{r['id']}", "kind": "compare",
             "src": win(ROOT / "corpus/word" / f"{r['base']}.docx"),
             "rev": win(ROOT / "corpus/word" / f"{r['next']}.docx"),
             "out_docx": win(COMPARE_OUT) + f"\\{r['id']}__vs__{r['id']}.docx",
             "out_pdf": win(COMPARE_OUT) + f"\\{r['id']}__vs__{r['id']}.pdf"} for r in pairs()]


def lane_docx() -> list[tuple[str, str, Path, str]]:
    """(lane, first key, docx, sha256) of every lane redline of redline_1000."""
    got = []
    for lane in lanes():
        for r in pairs():
            d = R / lane / "docx" / f"{r['first']}_{lane}.docx"
            if d.is_file():
                got.append((lane, r["first"], d, sha(d)))
    return got


def jobs_lanes() -> list[dict]:
    BY_SHA.mkdir(parents=True, exist_ok=True)
    seen, out = set(), []
    for _lane, _k, d, h in lane_docx():
        if h not in seen:
            seen.add(h)
            out.append({"id": f"lane/{h}", "kind": "pdf", "src": win(d), "out_pdf": win(BY_SHA) + f"\\{h}.pdf"})
    return out


def jobs_identity() -> list[dict]:
    dest = R / "word-identity" / "pdf_by_wordwin"
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    for r in pairs():
        d = COMPARE_OUT / f"{r['id']}__vs__{r['id']}.docx"
        if d.is_file():
            out.append({"id": f"identity/{r['id']}", "kind": "pdf", "src": win(d),
                        "out_pdf": win(dest) + f"\\{r['first']}_word-identity.pdf"})
    return out


def jobs_tracks() -> list[dict]:
    out, seen = [], set()
    for track, kind in TRACKS.items():
        sel = list(csv.DictReader(open(R / f"set-redline_1000_{track}.csv")))
        odir = ROOT / f"results/compare_winword/{track}"
        odir.mkdir(parents=True, exist_ok=True)
        for r in sel:
            d = COMPARE_OUT / f"{r['id']}__vs__{r['id']}.docx"
            if d.is_file():
                out.append({"id": f"oracle-{track}/{r['id']}", "kind": kind, "src": win(d),
                            "out_docx": win(odir) + f"\\{r['id']}_{track}.docx",
                            "out_pdf": win(odir) + f"\\{r['id']}_{track}.pdf"})
            for lane in lanes():
                ld = R / lane / "docx" / f"{r['first_key']}_{lane}.docx"
                if ld.is_file():
                    h = sha(ld)
                    if (kind, h) not in seen:
                        seen.add((kind, h))
                        t = TRACK_SHA / track
                        t.mkdir(parents=True, exist_ok=True)
                        out.append({"id": f"{track}/{h}", "kind": kind, "src": win(ld),
                                    "out_docx": win(t) + f"\\{h}.docx", "out_pdf": win(t) + f"\\{h}.pdf"})
    return out


def run(phase: str, workers: int, timeout: int, retry_failed: bool = False) -> int:
    res = JOBS / f"{phase}.results.jsonl"
    cmd = (f"cd /d C:\\ && {UV} run --quiet --script {SHARE}\\scripts\\word_windows.py "
           f"{win(JOBS / f'{phase}.jsonl')} {win(res)} --workers {workers} --timeout {timeout}"
           + (" --retry-failed" if retry_failed else ""))
    print(f"prlctl exec {VM!r}: {cmd}", flush=True)
    lost = 0
    while True:
        rc = subprocess.call(["prlctl", "exec", VM, "--current-user", "cmd", "/c", cmd])
        if rc in (0, 3):
            return rc
        if rc == 4:
            # a driver is running (e.g. one whose launch prlctl reported lost): wait for it, then resume its work
            print("[winword] another driver is running; checking again in 60 s", flush=True)
            time.sleep(60)
            continue
        # prlctl sometimes loses the launch ("PrlJob_GetResult: Invalid argument", rc 255)
        lost += 1
        if lost >= 4:
            return rc
        print(f"[winword] prlctl returned {rc}; relaunching in 15 s", flush=True)
        time.sleep(15)
        print(f"[winword] prlctl returned {rc}; relaunching in 15 s", flush=True)
        time.sleep(15)
    return rc


def link(phase: str) -> None:
    n = Counter()
    if phase == "lanes":
        for lane, k, _d, h in lane_docx():
            src = BY_SHA / f"{h}.pdf"
            dst = R / lane / "pdf_by_wordwin" / f"{k}_{lane}.pdf"
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.is_file():
                if dst.exists():
                    dst.unlink()
                os.link(src, dst)
                n[lane] += 1
    elif phase == "tracks":
        for track in TRACKS:
            for r in csv.DictReader(open(R / f"set-redline_1000_{track}.csv")):
                for lane in lanes():
                    ld = R / lane / "docx" / f"{r['first_key']}_{lane}.docx"
                    if ld.is_file():
                        src = TRACK_SHA / track / f"{sha(ld)}.pdf"
                        dst = R / lane / track / "by_wordwin" / f"{r['id']}_{track}_{lane}.pdf"
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        if src.is_file():
                            if dst.exists():
                                dst.unlink()
                            os.link(src, dst)
                            n[f"{track}:{lane}"] += 1
    for k, v in sorted(n.items()):
        print(f"{k}: {v}")


def status() -> None:
    for f in sorted(JOBS.glob("*.jsonl")):
        if f.name.endswith(".results.jsonl"):
            continue
        total = sum(1 for _ in open(f))
        res = f.with_name(f.stem + ".results.jsonl")
        last = {}
        if res.is_file():
            for ln in open(res):
                rec = json.loads(ln)
                last[rec["id"]] = rec["status"]
        c = Counter(last.values())
        print(f"{f.stem:10s} {total:6d} jobs  ok {c['ok']:6d}  failed {c['failed']:5d}  todo {total - sum(c.values()):6d}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["jobs", "run", "link", "status"])
    ap.add_argument("phase", nargs="?")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--retry-failed", action="store_true")
    a = ap.parse_args()
    if a.cmd == "jobs":
        write(a.phase, {"convert": jobs_convert, "compare": jobs_compare, "lanes": jobs_lanes,
                        "identity": jobs_identity, "tracks": jobs_tracks}[a.phase]())
    elif a.cmd == "run":
        sys.exit(run(a.phase, a.workers, a.timeout, a.retry_failed))
    elif a.cmd == "link":
        link(a.phase)
    else:
        status()


if __name__ == "__main__":
    main()
