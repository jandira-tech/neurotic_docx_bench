# /// script
# requires-python = ">=3.12"
# dependencies = ["pywin32==311", "psutil==7.1.3"]
# ///
"""Word for Windows batch driver: the Windows counterpart of scripts/word_pdf.py and scripts/word_redline.py.

Runs ON Windows (the Parallels VM, `scripts/winword.py` launches it through `prlctl exec --current-user`):

    uv run --script word_windows.py <jobs.jsonl> <results.jsonl> [--workers 4] [--timeout 300] [--attempts 2]

Each line of jobs.jsonl is one job; paths are Windows paths (the repo is the Parallels share \\\\Mac\\ndb):

    {"id": "...", "kind": "pdf",     "src": "...docx", "out_pdf": "...pdf"}
    {"id": "...", "kind": "compare", "src": "base.docx", "rev": "next.docx", "out_docx": "...", "out_pdf": "..."}
    {"id": "...", "kind": "accept"|"reject", "src": "...docx", "out_docx": "...", "out_pdf": "..."}

Same rules as the Mac drivers, in Word for Windows' own COM terms:

* every Word is a fresh hidden instance (DispatchEx), alerts off, macros forced off, a dummy password so an
  encrypted file fails instead of prompting; a document that loads with no paragraphs is refused;
* before every PDF the document's window shows revisions inline (MarkupMode wdInLineRevisions), All Markup,
  Final view (the Mac drivers' ``--revisions-view inline``), and the PDF is exported with markup, optimised
  for print ("Best for printing");
* compare = Word's Compare Documents with format changes detected, every warning ignored, revisions authored
  "Comparison" (what Word for Mac writes); the result is saved as .docx, then that .docx is opened again and
  exported like any other redline;
* accept / reject = Word's Accept All / Reject All, saved as .docx and exported to PDF.

Inputs are copied to a local folder first and outputs copied back (Word on the share is slow and a crash
there can leave a half-written file); an output lands under its final name only by rename. A job that runs
past --timeout, or whose Word dies, is killed with exactly its own WINWORD.EXE and retried up to --attempts
times in total (the Mac's crash-limit 1 batch pass plus its one-document retry pass). results.jsonl gets one
line per finished job (ok or failed for good); a rerun skips every id already there.
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import os
import queue
import shutil
import subprocess
import sys
import time
import traceback
from contextlib import suppress
from datetime import UTC, datetime
from pathlib import Path

LOCAL = Path(os.environ.get("NDB_WINWORD_LOCAL", r"C:\ndbwin"))
PW = "ndb-no-password"
wdFormatXMLDocument, wdFormatPDF = 12, 17
wdExportDocumentWithMarkup, wdExportOptimizeForPrint = 7, 0
wdInLineRevisions, wdRevisionsMarkupAll, wdRevisionsViewFinal = 1, 2, 0
wdCompareDestinationNew, wdGranularityWordLevel = 2, 1
wdCompareTargetNew = 2


def _start_word(tag: str):
    import pythoncom
    import win32com.client
    import win32gui
    import win32process

    pythoncom.CoInitialize()
    for attempt in range(5):
        try:
            word = win32com.client.DispatchEx("Word.Application")
            break
        except pythoncom.com_error:
            # several Words launched in the same second: COM answers "Server execution failed" (seen 2026-12-11)
            if attempt == 4:
                raise
            time.sleep(3 + 2 * attempt)
    word.Caption = tag
    pid = None
    hwnd = win32gui.FindWindow("OpusApp", tag)
    if hwnd:
        pid = win32process.GetWindowThreadProcessId(hwnd)[1]
    word.Visible = False
    word.DisplayAlerts = 0
    word.AutomationSecurity = 3
    word.ScreenUpdating = False
    with suppress(Exception):
        word.Options.CheckSpellingAsYouType = False
        word.Options.CheckGrammarAsYouType = False
        word.Options.SaveInterval = 0
    return word, pid


def _open(word, path: Path):
    doc = word.Documents.Open(FileName=str(path), ConfirmConversions=False, ReadOnly=True, AddToRecentFiles=False,
                              PasswordDocument=PW, PasswordTemplate=PW, Revert=True, WritePasswordDocument=PW,
                              WritePasswordTemplate=PW, Format=0, Visible=False, OpenAndRepair=False,
                              NoEncodingDialog=True)
    if doc is None:
        raise RuntimeError("open produced no document")
    if doc.Paragraphs.Count == 0:
        doc.Close(SaveChanges=0)
        raise RuntimeError("document loaded empty (Word could not read it)")
    return doc


def _named_docs(word) -> list:
    """(FullName, document) for every open document that has a name; nameless helper documents are skipped."""
    out = []
    for i in range(1, word.Documents.Count + 1):
        try:
            d = word.Documents(i)
            nm = d.FullName
        except Exception:
            continue
        if nm:
            out.append((nm, d))
    return out


def _doc_names(word) -> set:
    return {nm for nm, _ in _named_docs(word)}


def _export_pdf(doc, out: Path) -> None:
    # Word for Windows' factory default is mixed (formatting in balloons). Setting inline on a fresh instance's first
    # document reads back as inline but is not laid out before the export (seen 2026-12-11: "Style Definition"
    # balloons in the PDF), so the mode is switched to balloons and back, and the document repaginated, every time.
    view = doc.Windows(1).View
    view.ShowRevisionsAndComments = True
    view.RevisionsFilter.View = wdRevisionsViewFinal
    view.RevisionsFilter.Markup = wdRevisionsMarkupAll
    view.MarkupMode = 0
    view.MarkupMode = wdInLineRevisions
    try:
        doc.Repaginate()
    except Exception:
        # a document protected for editing refuses Repaginate (seen 2026-12-11, 2 of convert_1000); the export
        # lays it out anyway, and the priming (prime_inline) already made inline the mode it opened in
        pass
    doc.ExportAsFixedFormat(OutputFileName=str(out), ExportFormat=wdFormatPDF, OpenAfterExport=False,
                            OptimizeFor=wdExportOptimizeForPrint, Range=0, Item=wdExportDocumentWithMarkup,
                            IncludeDocProps=True, KeepIRM=True, CreateBookmarks=0, DocStructureTags=True,
                            BitmapMissingFonts=True, UseISO19005_1=False)


def _long(p: str) -> str:
    """Prefix a Windows path so it may pass MAX_PATH (260 characters)."""
    p = str(p)
    if os.name != "nt" or p.startswith("\\\\?\\"):
        return p
    if p.startswith("\\\\"):
        return "\\\\?\\UNC\\" + p[2:]
    return "\\\\?\\" + os.path.abspath(p)


def _place(tmp: Path, final: str) -> None:
    dest = Path(_long(final))
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    shutil.copyfile(tmp, part)
    os.replace(part, dest)


def _run_job(word, job: dict, work: Path) -> dict:
    for p in work.iterdir():
        with suppress(OSError):
            p.unlink() if p.is_file() else shutil.rmtree(p)
    kind = job["kind"]
    src = work / ("A_" + Path(job["src"]).name[-80:])
    shutil.copyfile(_long(job["src"]), src)
    info: dict = {}
    pdf = work / "out.pdf"
    if kind == "pdf":
        doc = _open(word, src)
        try:
            _export_pdf(doc, pdf)
        finally:
            doc.Close(SaveChanges=0)
    elif kind in ("accept", "reject"):
        docx = work / "out.docx"
        doc = _open(word, src)
        try:
            info["revisions_before"] = doc.Revisions.Count
            (doc.Revisions.AcceptAll if kind == "accept" else doc.Revisions.RejectAll)()
            doc.SaveAs2(FileName=str(docx), FileFormat=wdFormatXMLDocument, AddToRecentFiles=False)
            _export_pdf(doc, pdf)
        finally:
            doc.Close(SaveChanges=0)
        _place(docx, job["out_docx"])
    elif kind == "compare":
        rev = work / ("B_" + Path(job["rev"]).name[-80:])
        shutil.copyfile(_long(job["rev"]), rev)
        docx = work / "out.docx"
        # Document.Compare, the call behind the Mac driver's AppleScript `compare` (word_redline.py: target a new
        # document, detect format changes, ignore comparison warnings, author "1"). Application.CompareDocuments,
        # used here until 2026-12-14, is the legal-blackline engine: same revisions, different layout (it puts a
        # replaced block's deletion before its insertion where Document.Compare puts the insertion first), so
        # every Windows oracle differed from the Mac's by construction.
        base = _open(word, src)
        try:
            before = _doc_names(word)
            # AuthorName is required here: without it Word for Windows answers "Command failed" (seen 2026-12-14).
            # "1" is the author the Mac compares carry (corpus/word/tracking_without_comments/docx).
            base.Compare(Name=str(rev), AuthorName="1", CompareTarget=wdCompareTargetNew, DetectFormatChanges=True,
                         IgnoreAllComparisonWarnings=True, AddToRecentFiles=False)
            # Document.Compare on a hidden Word leaves nameless helper documents beside its result; touching them
            # raises "The object invoked has disconnected from its clients" (seen 2026-12-14), so only named
            # documents count.
            new = [d for nm, d in _named_docs(word) if nm not in before]
            if len(new) != 1:
                for d in new:
                    d.Close(SaveChanges=0)
                raise RuntimeError(f"compare produced {len(new)} new documents; refusing to guess")
            cmp = new[0]
            try:
                info["revisions"] = cmp.Revisions.Count
                cmp.SaveAs2(FileName=str(docx), FileFormat=wdFormatXMLDocument, AddToRecentFiles=False)
            finally:
                cmp.Close(SaveChanges=0)
        finally:
            base.Close(SaveChanges=0)
        _place(docx, job["out_docx"])
        doc = _open(word, docx)
        try:
            _export_pdf(doc, pdf)
        finally:
            doc.Close(SaveChanges=0)
    else:
        raise ValueError(f"unknown kind {kind!r}")
    if not pdf.is_file() or pdf.stat().st_size == 0:
        raise RuntimeError("Word reported success but wrote no PDF")
    _place(pdf, job["out_pdf"])
    return info


def worker(slot: int, jobs: mp.Queue, events: mp.Queue) -> None:
    work = LOCAL / f"w{slot}"
    work.mkdir(parents=True, exist_ok=True)
    tag = f"ndb-winword-{slot}-{os.getpid()}"
    time.sleep(1.5 * (slot % 8))  # stagger the Word launches
    word, pid = _start_word(tag)
    events.put(("word", slot, pid, word.Build))
    while True:
        job = jobs.get()
        if job is None:
            break
        events.put(("start", slot, job["id"], time.time()))
        t = time.perf_counter()
        try:
            info = _run_job(word, job, work)
            events.put(("done", slot, job["id"], {"status": "ok", "seconds": time.perf_counter() - t, **info}))
        except Exception as exc:  # noqa: BLE001 - every failure is the document's record
            ei = getattr(exc, "excepinfo", None)
            detail = ei[2] if ei and len(ei) > 2 and ei[2] else str(exc)
            events.put(("done", slot, job["id"], {"status": "failed", "seconds": time.perf_counter() - t,
                                                  "error": f"{type(exc).__name__}: {detail}"[:2000]}))
            # A Word that no longer answers (RPC gone) poisons the next job: start a fresh one.
            alive = True
            try:
                _ = word.Documents.Count
                for i in range(word.Documents.Count, 0, -1):
                    word.Documents(i).Close(SaveChanges=0)
            except Exception:  # noqa: BLE001
                alive = False
            if not alive:
                _kill(pid)
                word, pid = _start_word(tag + "r")
                events.put(("word", slot, pid, word.Build))
    with suppress(Exception):
        word.Quit(SaveChanges=0)


def prime_inline() -> int:
    """Make inline revisions Word's saved default, the way the Mac oracle was printed, and check it took.

    The view mode a document opens with is Word's saved default, and Word saves it only when it quits. A setting
    made on a document's view just before export does not lay out every page again (comment documents kept their
    "Style Definition" balloons), so every batch starts by making inline the default: set it on a blank document,
    quit, then confirm a fresh Word opens documents inline. Returns the mode a fresh Word reads (1 = inline).
    """
    word, pid = _start_word("ndb-winword-prime")
    try:
        doc = word.Documents.Add()
        doc.Windows(1).View.MarkupMode = wdInLineRevisions
        doc.Close(SaveChanges=0)
    finally:
        with suppress(Exception):
            word.Quit(SaveChanges=0)
    time.sleep(2)
    word, pid = _start_word("ndb-winword-check")
    try:
        doc = word.Documents.Add()
        mode = doc.Windows(1).View.MarkupMode
        doc.Close(SaveChanges=0)
    finally:
        with suppress(Exception):
            word.Quit(SaveChanges=0)
    return mode


def _kill(pid: int | None) -> None:
    if pid:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs", type=Path)
    ap.add_argument("results", type=Path)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--timeout", type=float, default=300)
    ap.add_argument("--attempts", type=int, default=2)
    ap.add_argument("--retry-failed", action="store_true",
                    help="run again the jobs whose last line is failed (a new line is appended; the old one stays)")
    a = ap.parse_args()

    all_jobs = [json.loads(ln) for ln in a.jobs.read_text(encoding="utf-8").splitlines() if ln.strip()]
    done = set()
    if a.results.is_file():
        last = {}
        for ln in a.results.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                rec = json.loads(ln)
                last[rec["id"]] = rec["status"]
        done = {k for k, v in last.items() if v == "ok" or not a.retry_failed}
    pending = [j for j in all_jobs if j["id"] not in done]
    print(f"[winword] {len(all_jobs)} jobs, {len(done)} already recorded, {len(pending)} to run, "
          f"{a.workers} workers, timeout {a.timeout:.0f} s", flush=True)
    if not pending:
        return 0
    # one driver at a time (as on the Mac, WordLock): a second one would share Word's saved defaults and the work dirs
    import msvcrt

    LOCAL.mkdir(parents=True, exist_ok=True)
    lock = open(LOCAL / "driver.lock", "a+")
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        print(f"[winword] another driver holds {LOCAL / 'driver.lock'}; refusing to start", flush=True)
        return 4
    mode = prime_inline()
    if mode != wdInLineRevisions:
        print(f"[winword] Word's default revisions mode is {mode}, not inline (1); refusing to export", flush=True)
        return 3
    print("[winword] Word's default revisions mode is inline", flush=True)
    by_id = {j["id"]: j for j in pending}
    attempts: dict[str, int] = {}
    errors: dict[str, list[str]] = {}
    events: mp.Queue = mp.Queue()
    todo = list(pending)
    slots: dict[int, dict] = {}
    build = None

    def spawn(slot: int) -> None:
        q: mp.Queue = mp.Queue()
        p = mp.Process(target=worker, args=(slot, q, events), daemon=True)
        p.start()
        slots[slot] = {"proc": p, "q": q, "job": None, "since": None, "pid": None}

    def feed(slot: int) -> None:
        s = slots[slot]
        if s["job"] is None and todo:
            j = todo.pop(0)
            s["job"], s["since"] = j["id"], None
            s["q"].put(j)

    out = a.results.open("a", encoding="utf-8")
    finished, ok, t0 = 0, 0, time.time()

    def record(jid: str, res: dict) -> None:
        nonlocal finished, ok
        j = by_id[jid]
        line = {"id": jid, "kind": j["kind"], "src": j["src"], "rev": j.get("rev"), "out_pdf": j["out_pdf"],
                "out_docx": j.get("out_docx"), "tool": "word-windows", "word_build": build,
                "attempts": attempts.get(jid, 0), "run_at": datetime.now(UTC).isoformat(), **res}
        if res["status"] != "ok" and errors.get(jid):
            line["errors"] = errors[jid]
        out.write(json.dumps(line) + "\n")
        out.flush()
        finished += 1
        ok += res["status"] == "ok"
        if finished % 25 == 0 or finished == len(pending):
            rate = finished / max(time.time() - t0, 1e-9)
            print(f"[winword] {finished}/{len(pending)} done, {ok} ok, {rate:.2f}/s, "
                  f"eta {(len(pending) - finished) / max(rate, 1e-9) / 60:.0f} min", flush=True)

    def retry_or_fail(jid: str, err: str) -> None:
        errors.setdefault(jid, []).append(err)
        if attempts[jid] < a.attempts:
            todo.append(by_id[jid])  # to the back, like the Mac driver's retried files
        else:
            record(jid, {"status": "failed", "error": err, "seconds": None})

    for i in range(min(a.workers, len(pending))):
        spawn(i)
        feed(i)
    while finished < len(pending):
        try:
            ev = events.get(timeout=1)
        except queue.Empty:
            ev = None
        if ev:
            kind, slot = ev[0], ev[1]
            s = slots.get(slot)
            if kind == "word":
                s["pid"] = ev[2]
                build = build or ev[3]
            elif kind == "start" and s and s["job"] == ev[2]:
                s["since"] = ev[3]
                attempts[ev[2]] = attempts.get(ev[2], 0) + 1
            elif kind == "done" and s and s["job"] == ev[2]:
                jid, res = ev[2], ev[3]
                s["job"] = s["since"] = None
                if res["status"] == "ok":
                    record(jid, res)
                else:
                    retry_or_fail(jid, res["error"])
                feed(slot)
        now = time.time()
        for slot, s in list(slots.items()):
            dead = not s["proc"].is_alive()
            hung = s["since"] is not None and now - s["since"] > a.timeout
            if s["job"] is not None and (dead or hung):
                jid = s["job"]
                attempts.setdefault(jid, 1)
                _kill(s["pid"])
                with suppress(Exception):
                    s["proc"].kill()
                print(f"[winword] slot {slot}: {'timeout' if hung else 'worker died'} on {jid}; Word "
                      f"{s['pid']} killed", flush=True)
                retry_or_fail(jid, "timeout/hang" if hung else "Word or its worker died")
                spawn(slot)
                feed(slot)
            elif s["job"] is None and dead and todo:
                spawn(slot)
                feed(slot)
    for s in slots.values():
        with suppress(Exception):
            s["q"].put(None)
    for s in slots.values():
        s["proc"].join(timeout=30)
        if s["proc"].is_alive():
            _kill(s["pid"])
            s["proc"].kill()
    print(f"[winword] finished: {ok}/{len(pending)} ok in {(time.time() - t0) / 60:.1f} min", flush=True)
    return 0


if __name__ == "__main__":
    mp.freeze_support()
    sys.exit(main())
