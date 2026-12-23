"""Write results/edition_2612_winword/REPORT.md: edition 2026-12 scored against Word for Windows, beside the
Mac (Word for Mac) scores of the same tool outputs. Reads only finished score files; rerun at any time.

  uv run python scripts/winword_report.py
"""
from __future__ import annotations

import datetime as dt
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "results/edition_2612_winword"
R = ROOT / "results/redlines_0929_full"


def _load(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def _f(v, nd=2) -> str:
    return "" if v is None else f"{v:.{nd}f}"


def _d(a, b) -> str:
    return "" if a is None or b is None else f"{a - b:+.2f}"


# Convert lanes whose tool has no Windows build of the edition's version (docs/WINCONVERT.md): their PDFs are the
# Mac-hosted run's, scored against the Windows oracle. A Linux container takes its fonts from its image, not the host.
LINUX_CONTAINER = {"abiword-3.0.8", "calligra-26.08.3", "carbone-5.18.0", "carbone-5.18.0-ice", "carbone-5.18.0-onlyoffice",
                   "carbone-5.20.0", "carbone-5.20.0-ice", "carbone-5.20.0-ice-fonts", "carbone-5.20.0-onlyoffice",
                   "collabora-code-26.04.6.2", "convertx-0.20.0", "gotenberg-9.11.1", "gotenberg-9.11.1-markup",
                   "euro-office-9.3.8", "moalhaddar-docx-to-pdf-b532f3a", "docx2pdf-converter-2.1.1-linux",
                   "onlyoffice-docs-10.0.0.1", "docx2pdf-converter-c13fb94-linux",
                   "gotenberg-9.15.0", "gotenberg-9.15.0-markup"}
RAN_ON_MACOS = {"pymupdf-pro-1.28.2"}


def convert_lanes() -> list[str]:
    dirs = json.loads((ROOT / "out/winword/convert_lane_dirs.json").read_text())
    # the 73 lanes of the edition; an entry such as docxodus-17.1.0.markup_mixed_20261202 is a dated side run
    return sorted(lane for lane in dirs if not re.search(r"\.[a-z_]+_\d{8}$", lane))


def convert_rows() -> tuple[list[str], dict[str, int]]:
    rows, count = [], {"Windows": 0, "Linux container": 0, "macOS": 0, "macOS, Windows run pending": 0}
    for lane in convert_lanes():
        w = _load(OUT / "convert" / f"docx_to_pdf_{lane}.json")
        if w and w.get("candidates_ran_on", "windows") == "windows":
            where = "Windows"
        else:
            w = _load(OUT / "convert_macmade" / f"docx_to_pdf_{lane}.json")
            where = ("Linux container" if lane in LINUX_CONTAINER else "macOS" if lane in RAN_ON_MACOS
                     else "macOS, Windows run pending")
        if not w:
            continue
        count[where] += 1
        m = _load(ROOT / f"results/docx_to_pdf_{lane}_set-convert_1000.json")
        wt = next(iter(w["tools"].values()))
        mt = next(iter(m["tools"].values())) if m else {}
        rows.append((wt["mean"], f"| {lane} | {where} | {_f(wt['mean'])} | {_f(wt['median'])} | {wt.get('n_scored', '')} "
                     f"| {_f(mt.get('mean'))} | {_f(mt.get('median'))} | {mt.get('n_scored', '')} "
                     f"| {_d(wt['mean'], mt.get('mean'))} | {w.get('scorer_backend', '')} |"))
    return [r for _, r in sorted(rows, key=lambda x: -x[0])], count


def redline_rows() -> list[str]:
    rows = []
    for p in sorted(R.glob("scores_*_set-redline_1000_winword.json")):
        lane = p.name[len("scores_"):-len("_set-redline_1000_winword.json")]
        if lane.startswith(("accepted_", "rejected_")):
            continue
        w, m = _load(p), _load(R / f"scores_{lane}_set-redline_1000.json")
        if not w:
            continue
        ws, ms = w["summary"], (m or {}).get("summary", {})
        wi, mi = ws.get("overall_itt", {}), ms.get("overall_itt", {})
        wo = ws.get("overall", {})
        rows.append((wi.get("mean") or 0, f"| {lane} | {ws.get('scored', '')} | {_f(wo.get('mean'))} "
                     f"| {_f(wi.get('mean'))} | {_f(wi.get('median'))} | {_f(mi.get('mean'))} | {_f(mi.get('median'))} "
                     f"| {_d(wi.get('mean'), mi.get('mean'))} |"))
    return [r for _, r in sorted(rows, key=lambda x: -x[0])]


def track_rows(track: str) -> list[str]:
    rows = []
    for p in sorted((OUT / "tracks").glob(f"scores_{track}_*_set-redline_1000_winword.json")):
        lane = p.name[len(f"scores_{track}_"):-len("_set-redline_1000_winword.json")]
        w, m = _load(p), _load(R / f"scores_{track}_{lane}_set-redline_1000.json")
        if not w:
            continue
        ws, ms = w["summary"], (m or {}).get("summary", {})
        rows.append((ws.get("itt_mean") or 0, f"| {lane} | {ws['n']} | {ws['n_scored']} | {ws.get('no_oracle', '')} "
                     f"| {_f(ws.get('itt_mean'))} | {_f(ws.get('itt_median'))} | {_f(ms.get('itt_mean'))} "
                     f"| {_d(ws.get('itt_mean'), ms.get('itt_mean'))} |"))
    return [r for _, r in sorted(rows, key=lambda x: -x[0])]


def main() -> None:
    now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%d %H:%M UTC")
    (conv, where), red = convert_rows(), redline_rows()
    acc, rej = track_rows("accepted"), track_rows("rejected")
    L = [f"# Edition 2026-12 against Word for Windows ({now})", "",
         "The same tool outputs as the Mac edition ([REPORT.md](../edition_2612/REPORT.md)), scored against "
         "**Microsoft Word for Microsoft 365 on Windows 11** (Parallels VM, Word 16.0.20625) instead of Word for Mac. "
         "Only Word's work was redone: its PDFs of the convert set, its compares of the redline set, its PDFs of "
         "every lane's redline and its Accept/Reject All. The Mac scores are unchanged and stay the primary "
         "publication; this page offers both side by side. Δ is Windows minus Mac.", "",
         "Word's compare is the same call on both machines: `Document.Compare` (AppleScript `compare` on the Mac, "
         "COM on Windows), new document, format changes detected, author \"1\". An earlier Windows run used "
         "`Application.CompareDocuments`, which lays out a replaced block deletion-first and so differs from the "
         "Mac oracle by construction; it was redone on 2026-12-14 and its outputs are kept under "
         "`results/compare_winword/*_comparedocuments`.", "",
         "Fonts: every font embedded in the Windows PDFs is the VM's own (Arial 7.07, Calibri 6.27, Times New Roman "
         "7.13, Segoe UI; Office cloud fonts such as Aptos 2.01 from the VM's Office font cache), against the Mac's "
         "Arial 5.01, Calibri 6.20 and no Segoe UI. All fonts are embedded, so scoring on the Mac never substitutes "
         "a Mac font.", ""]
    # the legend explains only the places some lane actually ran
    legend = {
        "Windows": "**Windows** = the tool's Windows build of the same version, run on the VM (docs/WINCONVERT.md)",
        "Linux container": "**Linux container** = no Windows build exists, so the PDFs are the Mac-hosted "
                           "container's, whose fonts come from its image",
        "macOS": "**macOS** = no Windows build, the Mac's run",
        "macOS, Windows run pending": "**macOS, Windows run pending** = a lane still waiting for its VM run, "
                                      "scored meanwhile from its Mac PDFs",
    }
    L += ["## DOCX → PDF (convert_1000)", "",
          "Where the tool ran: " + "; ".join(text for k, text in legend.items() if where.get(k)) + ".", "",
          f"{len(conv)} of {len(convert_lanes())} lanes scored: " + "; ".join(f"{n} {k}" for k, n in where.items() if n) + ".", "",
          "| lane | tool ran on | Windows-oracle mean | median | scored | Mac-oracle mean | median | scored | Δ mean | scorer |",
          "|---|---|---|---|---|---|---|---|---|---|", *conv, ""]
    L += ["## Redlines vs Word's compare (redline_1000)", ""]
    L += (["| lane | scored | mean (scored) | ITT mean | ITT median | Mac ITT mean | Mac ITT median | Δ ITT mean |",
           "|---|---|---|---|---|---|---|---|", *red] if red else ["Not scored yet."]) + [""]
    for name, rows in (("Accept all", acc), ("Reject all", rej)):
        L += [f"## {name} (redline_1000)", ""]
        L += (["| lane | pairs | scored | no Windows oracle | ITT mean | ITT median | Mac ITT mean | Δ ITT mean |",
               "|---|---|---|---|---|---|---|---|", *rows] if rows else ["Not scored yet."]) + [""]
    (OUT / "REPORT.md").write_text("\n".join(L))
    print(f"wrote {OUT / 'REPORT.md'}: convert {len(conv)}, redline {len(red)}, accepted {len(acc)}, rejected {len(rej)}")


if __name__ == "__main__":
    main()
