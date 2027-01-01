"""RESULTS.md and RESULTS_DETAILED.md from the newest edition's own records.

An edition (``results/edition_<yymm>/``) measures every tool at its newest release on the fixed
sets and writes ``report.json`` (``report.py``), ``awards.json`` (``awards.py``),
``functional_summary.json`` (``functional_scores.py``) and ``REPORT.md``. When one exists, the
published pages show that edition only: older stores stay in git history, not on the page.
Nothing is computed here; the figures are the edition's, read verbatim.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SITE = "https://jandira-tech.github.io/neurotic_docx_bench/"
REPO = "https://github.com/jandira-tech/neurotic_docx_bench"
SEMANTIC_LIMITS_NOTE = (
    "Known limits: the neutral resolver and functional lens cover w:ins and w:del in "
    "word/document.xml only; they do not resolve moves (w:moveFrom/w:moveTo), inserted or "
    "deleted table rows, merged or split paragraphs, or formatting changes, so valid redlines "
    "using those constructs (including Word's own compares) can fail. Parts outside "
    "word/document.xml (headers, footers, notes, comments) are not scored and may be wrong "
    "even when body-text redlines pass. Headline semantic *_ok scores collapse whitespace "
    "(only strict comparison preserves boundary whitespace, and even strict comparison ignores "
    "whitespace-only paragraphs because the extractor drops them before comparison), so "
    "whitespace-only differences at run or paragraph boundaries pass, whereas missing "
    "separators still fail."
)


@dataclass(frozen=True)
class Edition:
    folder: Path  # relative to the repository root, e.g. results/edition_2612
    slug: str  # e.g. 2026-12
    report: dict
    awards: dict | None
    report_md: str
    corrections: tuple[dict, ...] = ()  # corrections.json: dated, with the old and the new values
    windows: dict | None = None  # results/<edition>_winword/summary.json: the same outputs against Word for Windows


def newest(root: Path) -> Edition | None:
    """The newest edition folder with a report.json, or None."""
    root = Path(root)
    found = sorted(p.parent for p in (root / "results").glob("edition_*/report.json"))
    if not found:
        return None
    folder = found[-1]
    m = re.fullmatch(r"edition_(\d\d)(\d\d)", folder.name)
    slug = f"20{m.group(1)}-{m.group(2)}" if m else folder.name.removeprefix("edition_")

    def load(name: str) -> Any:
        p = folder / name
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    md = folder / "REPORT.md"
    win = folder.with_name(folder.name + "_winword") / "summary.json"
    return Edition(
        folder=folder.relative_to(root),
        slug=slug,
        report=load("report.json") or {},
        awards=load("awards.json"),
        report_md=md.read_text(encoding="utf-8") if md.is_file() else "",
        corrections=tuple(load("corrections.json") or ()),
        windows=json.loads(win.read_text(encoding="utf-8")) if win.is_file() else None,
    )


def _f(x: object, nd: int = 2) -> str:
    if x is None:
        return ""
    if isinstance(x, float):
        return f"{x:.{nd}f}"
    return str(x)


def _lane(lane: str, calibration: bool = False) -> str:
    """A lane cell: † on the bench author's own tools, (calibration) on calibration rows."""
    mark = " †" if lane.startswith("jubarte") else ""
    return f"`{lane}`{mark}" + (" (calibration)" if calibration else "")


def _links(ed: Edition) -> str:
    d = ed.folder.as_posix()
    return (
        f"Edition page: [{SITE}edition-{ed.slug}/]({SITE}edition-{ed.slug}/) · every column: "
        f"[RESULTS_DETAILED.md](RESULTS_DETAILED.md) · semantic detail: [{d}/FUNCTIONAL.md]({d}/FUNCTIONAL.md) · "
        f"method and versions: [{d}/RUN.md]({d}/RUN.md) · hostile inputs: "
        "[results/bombs_2612/RESULTS.md](results/bombs_2612/RESULTS.md)."
    )


def _windows(ed: Edition, table: str, lane: str, track: str | None = None) -> str:
    """A lane's stored Word for Windows ITT mean; blank when it was not scored there."""
    cell = ((ed.windows or {}).get(table) or {}).get(lane) or {}
    if track:
        cell = cell.get(track) or {}
    return _f(cell.get("itt_mean"))


def _windows_note(ed: Edition) -> str:
    d = ed.folder.as_posix() + "_winword"
    return (
        f"Unless a column says Windows, the oracle is Word for Mac. The Windows columns score the lanes against "
        f"{ed.windows['oracle']}. Redlines are the same files on both. For the PDFs, each tool's Windows build ran "
        "where one exists, and otherwise its Linux container. The two redline pairs that Word for Windows gave no "
        "reference for are left out of its redline means. "
        f"Method: [{d}/REPORT.md]({d}/REPORT.md)."
    )


def results_md(ed: Edition, *, note: str, stamp: str, bench_version: str) -> str:
    rep = ed.report
    L = [
        note,
        # the provenance line build.provenance() parses (freeze() reads the version from it)
        f"<!-- provenance: bench_version={bench_version}; docsets=edition-{ed.slug}:convert_1000,"
        f"edition-{ed.slug}:redline_1000; scorers=v1; renderers=oracle:microsoft_word -->",
        f"# Benchmark results: edition {ed.slug}",
        "",
        stamp,
        "",
        "Every tool at its newest release, every interface as its own lane, on 1000 conversions and 1000 "
        "redline pairs. Microsoft Word is the oracle. ITT: a failed document counts as 0. Calibration rows "
        "are not tools. † jubarte and jubarte-js are made by the bench's author; same rules, no awards.",
        "",
        _links(ed),
        "",
    ]
    if ed.windows:
        L += [_windows_note(ed), ""]
    for c in ed.corrections:
        who = " and ".join(f"{r['name']} ([#{r['issue']}]({REPO}/issues/{r['issue']}))" for r in c["reported_by"])
        L += [
            f"Corrected on {c['date']}: {', '.join(c['columns'])}. Reported by {who}. Old and new values: "
            f"[{SITE}edition-{ed.slug}/#corrections]({SITE}edition-{ed.slug}/#corrections).",
            "",
        ]
    if ed.awards:
        L += ["## Awards", "", f"Decided on the {ed.awards.get('metric', 'ITT mean')} of the tool's best eligible lane.", "",
              "| # | Award | Winner | Lane | Score | Runner-up |", "| --- | --- | --- | --- | --- | --- |"]
        for a in ed.awards.get("awards", []):
            ru = "; ".join(f"{n} ({_f(s)})" for n, s in (a.get("runner_up") or [])[:2])
            L.append(f"| {a['award']} | {a['title']} | {a['winner']} | `{a['lane']}` | {_f(a['score'])} | {ru} |")
        L.append("")
    red = sorted(rep.get("redlines", []), key=lambda r: (r.get("calibration", False), -(r.get("itt_mean") or -1)))
    L += [
        "## Redlines vs Word's compare (redline_1000)",
        "",
        "Visual: the tool's redline printed by Word against Word's own compare, per page (ITT mean and median). "
        "Semantic: the bench accepts and rejects every change with its own neutral machinery; *semantic ok* is the "
        "share of the 989 text-changing pairs where both results equal the right document. "
        f"{SEMANTIC_LIMITS_NOTE}",
        "",
        "| Lane | Redlines | Scored | ITT mean | ITT median | Colour-free ITT mean | "
        + ("Windows ITT mean | " if ed.windows else "")
        + "Semantic ok % | Accept ok % | Reject ok % |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |" + (" --- |" if ed.windows else ""),
    ]
    for r in red:
        name = _lane(r["lane"], bool(r.get("calibration")))
        L.append(
            f"| {name} | {r['redlines']} | {r['scored']} | {_f(r.get('itt_mean'))} | {_f(r.get('itt_median'))} | "
            f"{_f(r.get('nocolor_itt_mean'))} | "
            + (f"{_windows(ed, 'redlines', r['lane'])} | " if ed.windows else "")
            + f"{_f(r.get('semantic_both_ok'), 1)} | "
            f"{_f(r.get('semantic_accept_ok'), 1)} | {_f(r.get('semantic_reject_ok'), 1)} |"
        )
    tracks = [t for t in rep.get("tracks", []) if t.get("accepted") or t.get("rejected")]
    if tracks:
        L += ["", "## Accept all / reject all, printed by Word", "",
              "Word accepts (rejects) every change of the lane's redline; the result is scored against Word's own "
              "compare accepted (107 compares) or rejected (105).", "",
              "| Lane | Accepted ITT mean | Rejected ITT mean |"
              + (" Windows accepted ITT mean | Windows rejected ITT mean |" if ed.windows else ""),
              "| --- | --- | --- |" + (" --- | --- |" if ed.windows else "")]
        for t in sorted(tracks, key=lambda t: -((t.get("accepted") or {}).get("itt_mean") or 0)):
            L.append(f"| {_lane(t['lane'])} | {_f((t.get('accepted') or {}).get('itt_mean'))} | "
                     f"{_f((t.get('rejected') or {}).get('itt_mean'))} |"
                     + (f" {_windows(ed, 'tracks', t['lane'], 'accepted')} | "
                        f"{_windows(ed, 'tracks', t['lane'], 'rejected')} |" if ed.windows else ""))
    conv = sorted(rep.get("conversions", []), key=lambda c: -(c.get("itt_mean") or 0))
    L += ["", "## DOCX to PDF vs Word's PDF (convert_1000)", "",
          "| Lane | Version | Scored | Failures | ITT mean | ITT median | Mean (scored) |"
          + (" Windows ITT mean |" if ed.windows else ""),
          "| --- | --- | --- | --- | --- | --- | --- |" + (" --- |" if ed.windows else "")]
    for c in conv:
        L.append(f"| {_lane(c['lane'])} | {c.get('version') or ''} | {c['scored']} | {c['failures']} | "
                 f"{_f(c.get('itt_mean'))} | {_f(c.get('itt_median'))} | {_f(c.get('mean'))} |"
                 + (f" {_windows(ed, 'conversions', c['lane'])} |" if ed.windows else ""))
    return "\n".join(L).rstrip() + "\n"


def detailed_md(ed: Edition, *, note: str, stamp: str) -> str:
    """The edition's REPORT.md (every column), its relative links made repository-rooted."""
    d = ed.folder.as_posix()
    body = re.sub(r"\]\((?!https?:|#|/)([^)]+)\)", lambda m: f"]({d}/{m.group(1)})", ed.report_md)
    body = re.sub(r"^# ", "## ", body, count=1, flags=re.M)
    head = [note, f"# Benchmark results, detailed: edition {ed.slug}", "", stamp, "", _links(ed), "", ""]
    return "\n".join(head) + body.rstrip() + "\n"
