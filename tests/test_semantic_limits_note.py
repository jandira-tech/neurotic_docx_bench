"""Semantic column views disclose the neutral resolver's known limits (#237)."""

from __future__ import annotations

import html
import importlib.util
import json
from pathlib import Path

from neurotic_docx_bench.ledger import edition

ROOT = Path(__file__).resolve().parents[1]


def _make_edition(tmp_path: Path) -> edition.Edition:
    folder = tmp_path / "results" / "edition_2612"
    folder.mkdir(parents=True)
    report = {
        "generated": "2026-12-31 00:00 UTC",
        "redlines": [
            {
                "lane": "word-identity",
                "calibration": True,
                "redlines": 1000,
                "scored": 977,
                "itt_mean": 85.06,
                "itt_median": 84.99,
                "nocolor_itt_mean": 96.14,
                "semantic_both_ok": 91.2,
                "semantic_accept_ok": 93.6,
                "semantic_reject_ok": 93.3,
            }
        ],
        "tracks": [],
        "conversions": [],
    }
    (folder / "report.json").write_text(json.dumps(report), encoding="utf-8")
    (folder / "REPORT.md").write_text("# Edition 2026-12\n", encoding="utf-8")
    ed = edition.newest(tmp_path)
    assert ed is not None
    return ed


def test_semantic_limits_note_covers_remaining_limits() -> None:
    note = edition.SEMANTIC_LIMITS_NOTE
    for phrase in (
        "cover w:ins and w:del in word/document.xml only",
        "do not resolve moves (w:moveFrom/w:moveTo), inserted or deleted table rows, "
        "merged or split paragraphs, or formatting changes",
        "Parts outside word/document.xml (headers, footers, notes, comments) are not scored",
        "may be wrong even when body-text redlines pass",
        "Headline semantic *_ok scores collapse whitespace",
        "only strict comparison preserves boundary whitespace, and even strict comparison ignores "
        "whitespace-only paragraphs because the extractor drops them before comparison",
        "whitespace-only differences at run or paragraph boundaries pass, "
        "whereas missing separators still fail",
    ):
        assert phrase in note


def test_results_md_places_limits_note_beside_semantic_column(tmp_path: Path) -> None:
    ed = _make_edition(tmp_path)
    md = edition.results_md(ed, note="<!-- n -->", stamp="Generated now.", bench_version="1.2.0")
    redline_section = md.split("## Redlines vs Word's compare (redline_1000)")[1].split("| Lane |")[0]
    assert edition.SEMANTIC_LIMITS_NOTE in redline_section


def test_site_page_places_limits_note_in_redline_section(tmp_path: Path) -> None:
    spec = importlib.util.spec_from_file_location(
        "edition_2612_site_page", ROOT / "results" / "edition_2612" / "site_page.py"
    )
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main(tmp_path)
    page = (tmp_path / "edition-2026-12" / "index.html").read_text(encoding="utf-8")
    redline_html = page.split('id="redline"')[1].split("</section>")[0]
    assert html.escape(edition.SEMANTIC_LIMITS_NOTE) in redline_html


def test_checked_in_edition_2612_views_include_limits_note() -> None:
    for rel in (
        "RESULTS.md",
        "RESULTS_DETAILED.md",
        "results/edition_2612/REPORT.md",
        "results/edition_2612/FUNCTIONAL.md",
    ):
        text = (ROOT / rel).read_text(encoding="utf-8")
        assert edition.SEMANTIC_LIMITS_NOTE in text, rel
