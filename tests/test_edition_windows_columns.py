"""The edition pages show the stored Word for Windows means beside the Word for Mac ones."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

from neurotic_docx_bench.ledger import edition

ROOT = Path(__file__).resolve().parent.parent
WIN = ROOT / "results/edition_2612_winword"


def _module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem + "_under_test", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _summary() -> dict:
    return json.loads((WIN / "summary.json").read_text())


def _report_tables() -> list[dict[str, list[str]]]:
    """REPORT.md's four tables (conversion, redline, accept, reject) as {lane: cells}."""
    tables = []
    for part in (WIN / "REPORT.md").read_text().split("\n## ")[1:]:
        rows = [[c.strip() for c in ln.strip("|").split("|")] for ln in part.splitlines() if ln.startswith("| ")]
        tables.append({r[0]: r for r in rows[1:]})
    return tables


def test_summary_json_is_what_the_stored_scores_give() -> None:
    assert (WIN / "summary.json").read_text() == _module(WIN / "summary.py").text(ROOT)


def test_summary_agrees_with_the_published_windows_report() -> None:
    s, (conv, red, acc, rej) = _summary(), _report_tables()
    assert {k: (v["ran_on"], f"{v['itt_mean']:.2f}") for k, v in s["conversions"].items() if k in conv} == {
        k: (c[1], c[2]) for k, c in conv.items()
    }
    assert {k: f"{v['itt_mean']:.2f}" for k, v in s["redlines"].items()} == {k: c[3] for k, c in red.items()}
    assert {k: f"{v['accepted']['itt_mean']:.2f}" for k, v in s["tracks"].items()} == {k: c[4] for k, c in acc.items()}
    assert {k: f"{v['rejected']['itt_mean']:.2f}" for k, v in s["tracks"].items()} == {k: c[4] for k, c in rej.items()}


def _cells(md: str, heading: str, lane: str) -> dict[str, str]:
    part = md.split(f"\n## {heading}")[1].split("\n## ")[0]
    lines = [ln for ln in part.splitlines() if ln.startswith("| ")]
    head = [c.strip() for c in lines[0].strip("|").split("|")]
    row = next(ln for ln in lines if ln.startswith(f"| `{lane}`"))
    return dict(zip(head, (c.strip() for c in row.strip().strip("|").split("|")), strict=True))


def test_results_md_shows_windows_beside_mac() -> None:
    ed = edition.newest(ROOT)
    md = edition.results_md(ed, note="", stamp="", bench_version="1.2.0")
    assert "Word 16.0.20625" in md and "results/edition_2612_winword/REPORT.md" in md
    c = _cells(md, "DOCX to PDF", "docx4j-17.3.9-configured")
    assert (c["ITT mean"], c["Windows ITT mean"]) == ("78.52", "77.25")
    r = _cells(md, "Redlines vs", "docxodus-17.1.0")
    assert (r["ITT mean"], r["Windows ITT mean"]) == ("71.44", "71.41")
    t = _cells(md, "Accept all", "wordcraft-0.19.1")
    assert (t["Windows accepted ITT mean"], t["Windows rejected ITT mean"]) == ("62.12", "61.41")


def test_a_lane_that_failed_everywhere_is_zero_and_an_unscored_one_is_blank() -> None:
    ed = edition.newest(ROOT)
    md = edition.results_md(ed, note="", stamp="", bench_version="1.2.0")
    # doxx has no PDF export: 1000 recorded failures on both machines
    c = _cells(md, "DOCX to PDF", "doxx-0.1.4")
    assert (c["ITT mean"], c["Windows ITT mean"]) == ("0.00", "0.00")
    del ed.windows["conversions"]["doxx-0.1.4"]
    md = edition.results_md(ed, note="", stamp="", bench_version="1.2.0")
    assert _cells(md, "DOCX to PDF", "doxx-0.1.4")["Windows ITT mean"] == ""


def test_an_edition_without_windows_scores_keeps_its_columns(tmp_path: Path) -> None:
    d = tmp_path / "results/edition_2701"
    d.mkdir(parents=True)
    (d / "report.json").write_text(json.dumps({"generated": "2027-01-01", "redlines": [], "tracks": [], "conversions": []}))
    md = edition.results_md(edition.newest(tmp_path), note="", stamp="", bench_version="1")
    assert "Windows" not in md


def test_edition_page_shows_windows_beside_mac(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(ROOT)
    _module(ROOT / "results/edition_2612/site_page.py").main(tmp_path)
    page = (tmp_path / "edition-2026-12/index.html").read_text()
    assert "Word 16.0.20625" in page

    def row(section: str, lane: str) -> dict[str, str]:
        part = page.split(f'id="{section}"')[1].split("</section>")[0]
        head = re.findall(r"<th[^>]*>(.*?)</th>", part)
        tr = next(t for t in re.findall(r"<tr[^>]*>(.*?)</tr>", part) if f">{lane}<" in t)
        return dict(zip(head, re.findall(r"<td[^>]*>(.*?)</td>", tr), strict=True))

    assert row("conversion", "wordcraft-cli-0.19.1")["Windows ITT mean"] == "67.44"
    assert row("conversion", "doxx-0.1.4")["Windows ITT mean"] == "0.00"
    assert row("redline", "wordcraft-0.19.1")["Windows ITT mean"] == "46.10"
    t = row("tracks", "docxodus-17.1.0")
    assert (t["Windows accept all: ITT mean"], t["Windows reject all: ITT mean"]) == ("89.53", "83.31")
