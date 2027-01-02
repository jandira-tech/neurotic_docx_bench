"""A correction to a published edition is dated, credited, and shows the old value beside the new one."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from neurotic_docx_bench.ledger import edition

ROOT = Path(__file__).resolve().parent.parent
E = ROOT / "results/edition_2612"
KEYS = ("both_ok", "accept_ok", "reject_ok")


def _records() -> list[dict]:
    return json.loads((E / "corrections.json").read_text())


def test_the_new_values_are_the_ones_every_result_file_carries() -> None:
    now = {lane: v["now"] for lane, v in _records()[-1]["lanes"].items()}
    lanes = json.loads((E / "functional_summary.json").read_text())["lanes"]
    assert now == {lane: [f[k] for k in KEYS] for lane, f in lanes.items()}
    report = json.loads((E / "report.json").read_text())["redlines"]
    assert now == {r["lane"]: [r[f"semantic_{k}"] for k in KEYS] for r in report}


def test_report_md_carries_the_corrected_values() -> None:
    table = (E / "REPORT.md").read_text().split("## Redlines vs")[1].split("\n## ")[0]
    for r in json.loads((E / "report.json").read_text())["redlines"]:
        row = next(ln for ln in table.splitlines() if ln.startswith((f"| {r['lane']} |", f"| {r['lane']} (cal")))
        assert row.endswith(f"| {r['semantic_both_ok']:.1f} ({r['semantic_accept_ok']:.1f} / {r['semantic_reject_ok']:.1f}) |")


def test_edition_page_shows_old_and_new_and_credits_the_reporters(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(ROOT)
    spec = importlib.util.spec_from_file_location("site_page_corr", E / "site_page.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main(tmp_path)
    page = (tmp_path / "edition-2026-12/index.html").read_text()
    part = page.split('id="corrections"')[1].split("</section>")[0]
    assert "2026-12-31" in part
    assert "@batistalucasv" in part and "/issues/232" in part
    assert "@reubgr" in part and "/issues/233" in part
    row = next(t for t in part.split("<tr>") if ">wordcraft-0.19.1<" in t)
    assert ">58.4<" in row and ">85.0<" in row
    assert 'href="#corrections"' in page.split('id="corrections"')[0]


def test_the_merged_reject_rule_was_checked_on_every_lane() -> None:
    """#234 merged a narrower reject rule than the one the lanes were rescored with; the check covers every redline."""
    check = json.loads((E / "final_rule_check.json").read_text())
    lanes = json.loads((E / "functional_summary.json").read_text())["lanes"]
    assert set(check["lanes"]) == set(lanes)
    for lane, c in check["lanes"].items():
        stored = json.loads((E / "functional" / f"{lane}.json").read_text())["verdicts"]
        assert c["redlines"] == len(stored)
        assert c["unreadable"] == sum(1 for v in stored.values() if v["error"])
        assert c["stray_deltext"] == c["verdicts_changed"] == 0
    assert check["verdicts"] == sum(c["redlines"] for c in check["lanes"].values())


def test_the_notes_say_the_merged_rule_changes_no_verdict() -> None:
    text = " ".join(_records()[-1]["text"])
    changelog = (ROOT / "CHANGELOG.md").read_text()
    for note in (text, " ".join(changelog.split())):
        assert "2027-01-02" in note and "33,331 verdicts" in note
        assert "not recomputed" not in note


def test_results_md_says_what_was_corrected_and_when() -> None:
    md = edition.results_md(edition.newest(ROOT), note="", stamp="", bench_version="1.2.0")
    head = md.split("## Awards")[0]
    assert "Corrected on 2026-12-31" in head
    assert "issues/232" in head and "issues/233" in head
    assert "edition-2026-12/#corrections" in head


def test_an_edition_without_corrections_mentions_none(tmp_path: Path) -> None:
    d = tmp_path / "results/edition_2701"
    d.mkdir(parents=True)
    (d / "report.json").write_text(json.dumps({"generated": "2027-01-01", "redlines": [], "tracks": [], "conversions": []}))
    assert "orrect" not in edition.results_md(edition.newest(tmp_path), note="", stamp="", bench_version="1").split("##")[0]
