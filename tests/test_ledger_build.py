"""bench report: every view from the stores, idempotent, refuses unmapped lines."""

from __future__ import annotations

import importlib
import json
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from neurotic_docx_bench.cli import app
from neurotic_docx_bench.ledger import build as bd

README = (
    "# repo\n\nintro\n\n<!-- VENDORS-START -->\nold\n<!-- VENDORS-END -->\n\ntail\n"
)
BENCH_OPS_PIN = (
    "bench-ops @ git+https://github.com/arthrod/bench-ops@"
    "6478817465f67726c1450dbeaf090a9fa7ca44b2"
)


def test_cases_ref_import_does_not_need_bench_ops(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """`bench cases snapshot-upload` stays a plain ndb command: recording the
    pointer needs none of the release-contract models (#134)."""
    monkeypatch.delitem(sys.modules, "bench_ops", raising=False)
    monkeypatch.delitem(sys.modules, "neurotic_docx_bench.ledger.cases", raising=False)
    monkeypatch.delitem(
        sys.modules, "neurotic_docx_bench.ledger.cases_ref", raising=False
    )
    monkeypatch.setitem(sys.modules, "bench_ops", None)

    cases_ref = importlib.import_module("neurotic_docx_bench.ledger.cases_ref")

    assert cases_ref.local_snapshot(tmp_path) is None


def test_release_views_pep723_block_is_pinned_and_minimal() -> None:
    """bench-ops is absent from the project environment and lives only in the
    release script's isolated PEP 723 environment. The explicit distributions
    are exactly the third-party imports reached by ledger.build on that path;
    the optional torch scorer is not reached (#134)."""
    repo = Path(__file__).resolve().parents[1]
    project = tomllib.loads((repo / "pyproject.toml").read_text(encoding="utf-8"))
    assert not any(
        dep.startswith("bench-ops ") for dep in project["project"]["dependencies"]
    )
    lock = tomllib.loads((repo / "uv.lock").read_text(encoding="utf-8"))
    assert not any(pkg["name"] == "bench-ops" for pkg in lock["package"])

    lines = (repo / "scripts" / "release_views.py").read_text(encoding="utf-8").splitlines()
    start = lines.index("# /// script") + 1
    end = lines.index("# ///", start)
    payload = "\n".join(
        line[2:] if line.startswith("# ") else line[1:] for line in lines[start:end]
    )
    metadata = tomllib.loads(payload)
    assert metadata["requires-python"] == ">=3.14"
    dependencies = metadata["dependencies"]
    assert BENCH_OPS_PIN in dependencies
    assert not any(dep.startswith("neurotic-docx-bench") for dep in dependencies)
    roots = {
        dep.split("@", 1)[0].split("[", 1)[0].split("<", 1)[0].split(">", 1)[0]
        .split("=", 1)[0]
        .strip()
        .lower()
        for dep in dependencies
    }
    assert roots == {
        "aiofiles",
        "bench-ops",
        "huggingface-hub",
        "numpy",
        "pillow",
        "pydantic",
        "pymupdf",
        "pyyaml",
        "scikit-image",
        "scipy",
        "typer",
    }


def _line(
    vendor: str,
    median: float,
    ts: str,
    *,
    n: int = 25,
    version: str = "1.0",
    benchmark: str = "script_redlines",
    docset: str = "dset1",
) -> dict:
    scores = {f"doc{i}": median for i in range(n)}
    return {
        "id_run": f"run-{vendor}-{ts}",
        "vendor": vendor,
        "benchmark": benchmark,
        "n_docs": n,
        "overall_mean": median,
        "overall_median": median,
        "exact_100": 0,
        "scores": scores,
        "failures": [],
        "n_failures": 0,
        "itt_n_docs": n,
        "itt_mean": median,
        "itt_median": median,
        "tool_version": version,
        "timestamp": ts,
        "corpus_revision": "rev1",
        "scorer": "pagefair-v2",
        "holdout_mode": "excluded",
        "docset_id": docset,
        "renderer_id": "word-16.101.1",
        "environment_config": {"runs": [{"name": vendor, "render": "word"}]},
    }


def _gate_lines(*vendors: str, benchmark: str = "script_redlines") -> str:
    """A passing gate run per vendor plus the null-baseline row on the gate set."""
    ts = "2026-08-31T00:00:00+00:00"
    lines = [
        _line(v, 90.0, ts, n=2, benchmark=benchmark, docset="gset1") for v in vendors
    ]
    lines.append(
        _line("null-baseline", 10.0, ts, n=2, benchmark=benchmark, docset="gset1")
    )
    return "".join(json.dumps(x) + "\n" for x in lines)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    (tmp_path / "results").mkdir()
    (tmp_path / "bench.registry.yaml").write_text(
        yaml.safe_dump(
            {
                "schema_version": 1,
                "tools": [
                    {
                        "id": "a",
                        "vendor": "a",
                        "display": "acme",
                        "role": "generator",
                        "engine": "a",
                        "run_names": ["a"],
                        "bench_vendors": ["a"],
                        "speed_tools": ["a"],
                        "url": "https://example.com/a",
                    },
                    {
                        "id": "b",
                        "vendor": "b",
                        "display": "bravo",
                        "role": "generator",
                        "engine": "b",
                        "run_names": ["b"],
                        "bench_vendors": ["b"],
                        "affiliated": True,
                    },
                    {
                        "id": "null-baseline",
                        "vendor": "bench",
                        "display": "null baseline",
                        "role": "calibration",
                        "engine": "pipeline",
                        "run_names": ["null-baseline"],
                        "bench_vendors": ["null-baseline"],
                    },
                ],
            }
        )
    )
    (tmp_path / "results" / "bench.jsonl").write_text(
        json.dumps(_line("a", 80.0, "2026-09-01T00:00:00+00:00"))
        + "\n"
        + json.dumps(_line("b", 90.0, "2026-09-02T00:00:00+00:00"))
        + "\n"
        + _gate_lines("a", "b")
    )
    (tmp_path / "results" / "docsets.json").write_text(
        json.dumps(
            {
                "dset1": {"benchmark": "script_redlines", "n": 25},
                "gset1": {"benchmark": "script_redlines", "n": 2, "gate_of": "dset1"},
            }
        )
    )
    (tmp_path / "results" / "speed.jsonl").write_text(
        json.dumps(
            {
                "kind": "speed_redlines",
                "tool": "a",
                "runtime": "rust",
                "run_ts": "2026-09-01T00:00:00Z",
                "fixture_count": 1000,
                "pair_count": 5000,
                "n": 5000,
                "failures": 0,
                "unit": "ms_per_redline",
                "mean": 20.0,
                "median": 6.0,
                "p95": 100.0,
                "tool_version": "1.0",
                "hardware": {"cpu": "x", "cores": 8},
            }
        )
        + "\n"
    )
    (tmp_path / "README.md").write_text(README)
    (tmp_path / "RESULTS.md").write_text("stale\n")
    return tmp_path


def test_build_produces_all_views(repo: Path) -> None:
    bundle = bd.build(repo, now=datetime(2026, 9, 27, tzinfo=UTC))
    assert "### script_redlines" in bundle.results_md
    assert "| 1 | bravo †" in bundle.results_md and "| 2 | acme |" in bundle.results_md
    assert "### speed_redlines" in bundle.results_md
    assert (
        "## History" in bundle.detailed_md
        and "## Paired comparisons" in bundle.detailed_md
    )
    assert "## Methodology" in bundle.detailed_md
    assert "| [acme](https://example.com/a) |" in bundle.readme_vendor_table
    assert "Generated 2026-09-27" in bundle.results_md
    # every tool passed its gate here, so the section is absent
    assert "## Below the gate" not in bundle.detailed_md


def test_detailed_page_lists_tools_below_the_gate(repo: Path) -> None:
    with (repo / "results" / "bench.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(_line("c", 85.0, "2026-09-03T00:00:00+00:00")) + "\n")
        fh.write(
            json.dumps(
                _line("c", 15.0, "2026-08-31T00:00:00+00:00", n=2, docset="gset1")
            )
            + "\n"
        )
    reg = yaml.safe_load((repo / "bench.registry.yaml").read_text())
    reg["tools"].append(
        {
            "id": "c",
            "vendor": "c",
            "display": "charlie",
            "role": "generator",
            "engine": "c",
            "run_names": ["c"],
            "bench_vendors": ["c"],
        }
    )
    (repo / "bench.registry.yaml").write_text(yaml.safe_dump(reg))
    bundle = bd.build(repo, now=datetime(2026, 9, 27, tzinfo=UTC))
    assert (
        "charlie"
        not in bundle.results_md.split("### speed_redlines")[0].split("Not ranked")[0]
    )
    assert "## Below the gate" in bundle.detailed_md
    assert (
        "| charlie | 1.0 | 2026-08-31 | 15.00 | 10.00 | [15.00, 15.00] | `gset1` | "
        "below the gate: median 15.00 vs null 10.00, needs +10.00 |"
    ) in bundle.detailed_md


def test_results_md_carries_no_exclusion_lists(repo: Path) -> None:
    bundle = bd.build(repo, now=datetime(2026, 9, 27, tzinfo=UTC))
    for text in ("Not ranked", "Not applicable", "No eligible rows", "listed under History"):
        assert text not in bundle.results_md


def test_write_replaces_readme_block_and_is_idempotent(repo: Path) -> None:
    now = datetime(2026, 9, 27, tzinfo=UTC)
    written = bd.write(repo, bd.build(repo, now=now))
    assert {p.name for p in written} == {
        "RESULTS.md",
        "RESULTS_DETAILED.md",
        "README.md",
        "scores.json",
    }
    readme = (repo / "README.md").read_text()
    assert (
        "old" not in readme
        and readme.startswith("# repo\n\nintro")
        and readme.endswith("tail\n")
    )
    first = (repo / "RESULTS.md").read_text()
    bd.write(repo, bd.build(repo, now=now))
    assert (repo / "RESULTS.md").read_text() == first
    assert (
        bd.changed_files(repo, bd.build(repo, now=datetime(2026, 9, 28, tzinfo=UTC)))
        == []
    )


def test_unmapped_line_is_an_error(repo: Path) -> None:
    with (repo / "results" / "bench.jsonl").open("a") as fh:
        fh.write(json.dumps(_line("ghost", 50.0, "2026-09-03T00:00:00+00:00")) + "\n")
    with pytest.raises(ValueError, match="ghost"):
        bd.build(repo)


def test_readme_without_markers_is_an_error(repo: Path) -> None:
    (repo / "README.md").write_text("no markers\n")
    with pytest.raises(ValueError, match="VENDORS-START"):
        bd.write(repo, bd.build(repo))


def test_build_is_the_pages_only(repo: Path) -> None:
    """`build` must not touch bench-ops (#134): the release bundle is added by
    `add_release_views`, behind scripts/release_views.py's PEP 723 environment."""
    bundle = bd.build(repo, now=datetime(2026, 9, 27, tzinfo=UTC))
    assert bundle.results_md and bundle.detailed_md and bundle.scores_json
    assert bundle.release_cases == {}
    assert bundle.release_speed is None


def test_report_writes_only_the_pages(repo: Path, monkeypatch) -> None:
    """`bench report` runs in a venv without bench-ops, so it must never reach
    the release emitters (a speed_10k store would) nor create results/release/;
    the release views are scripts/release_views.py's (#134)."""
    (repo / "results" / "speed_10k" / "redlines").mkdir(parents=True)
    monkeypatch.chdir(repo)
    r = CliRunner().invoke(app, ["report"])
    assert r.exit_code == 0, r.output
    assert "RESULTS.md" in r.output
    assert not (repo / "results" / "release").exists()


def test_cli_report_and_check(repo: Path, monkeypatch) -> None:
    monkeypatch.chdir(repo)
    r = CliRunner().invoke(app, ["report"])
    assert r.exit_code == 0, r.output
    assert "RESULTS.md" in r.output
    r = CliRunner().invoke(app, ["report", "--check"])
    assert r.exit_code == 0, r.output
    (repo / "RESULTS.md").write_text("drift\n")
    r = CliRunner().invoke(app, ["report", "--check"])
    assert r.exit_code == 1
    assert "RESULTS.md" in r.output


def test_report_check_ignores_the_release_views(repo: Path, monkeypatch) -> None:
    """The release bundle belongs to scripts/release_views.py now: a stale
    results/release/ file must not make the page-only `bench report --check`
    fail (#134)."""
    monkeypatch.chdir(repo)
    assert CliRunner().invoke(app, ["report"]).exit_code == 0
    release = repo / "results" / "release"
    release.mkdir()
    (release / "speed.json").write_text('{"tampered":true}\n', encoding="utf-8")

    result = CliRunner().invoke(app, ["report", "--check"])

    assert result.exit_code == 0, result.output


# ---- frozen pages: RESULTS_v{bench_version}.md, written once when the version moves ----

T1 = datetime(2026, 9, 20, 12, 0, tzinfo=UTC)
T2 = datetime(2026, 9, 27, 9, 30, tzinfo=UTC)


def test_results_page_states_its_provenance(repo: Path) -> None:
    bundle = bd.build(repo, now=T1, version="0.7.0")
    prov = bd.provenance(bundle.results_md)
    assert prov == bd.Provenance(
        bench_version="0.7.0",
        docsets=("dset1",),
        scorers=("pagefair-v2",),
        renderers=("word-16.101.1",),
    )
    assert bd.provenance("# Benchmark results\n\nlegacy\n") is None


def test_provenance_round_trips_empty_lists() -> None:
    prov = bd.Provenance(bench_version="0.7.0", docsets=(), scorers=(), renderers=())
    assert bd.provenance(prov.line() + "\n") == prov


def test_freeze_writes_previous_page_once(repo: Path) -> None:
    bd.write(repo, bd.build(repo, now=T1, version="0.6.0"))
    old_page = (repo / "RESULTS.md").read_text()
    new = bd.build(repo, now=T2, version="0.7.0")
    frozen = bd.freeze(repo, new, now=T2)
    assert frozen == repo / "RESULTS_v0.6.0.md"
    text = frozen.read_text()
    assert text.startswith(bd.FROZEN_NOTE)
    assert "# Benchmark results, frozen at bench 0.6.0" in text
    assert "Frozen 2026-09-27 09:30 UTC when the bench moved to 0.7.0." in text
    assert "Docsets: dset1." in text
    assert "Scorers: pagefair-v2." in text
    assert "Renderers: word-16.101.1." in text
    assert bd.GENERATED_NOTE not in text
    body = old_page[old_page.index("# Benchmark results") :]
    assert body.strip() in text
    # Nothing to freeze once RESULTS.md carries the current version.
    bd.write(repo, new)
    assert bd.freeze(repo, new, now=T2) is None
    # A frozen page is never overwritten.
    (repo / "RESULTS.md").write_text(old_page)
    frozen.write_text("kept\n")
    assert bd.freeze(repo, new, now=T2) is None
    assert frozen.read_text() == "kept\n"


def test_freeze_of_unmarked_page_is_the_pre_stamp_version(repo: Path) -> None:
    (repo / "RESULTS.md").write_text("# Benchmark results\n\n| legacy | table |\n")
    new = bd.build(repo, now=T2, version="0.7.0")
    frozen = bd.freeze(repo, new, now=T2)
    assert frozen is not None and frozen.name == "RESULTS_v0.6.0.md"
    text = frozen.read_text()
    assert "frozen at bench 0.6.0" in text
    assert "| legacy | table |" in text
    # Metadata comes from the stores when the old page did not state it.
    assert "Docsets: dset1." in text
    assert "Renderers: word-16.101.1." in text


def test_freeze_skips_unknown_versions(repo: Path) -> None:
    from neurotic_docx_bench.version import UNKNOWN

    bd.write(repo, bd.build(repo, now=T1, version="0.6.0"))
    assert bd.freeze(repo, bd.build(repo, now=T2, version=UNKNOWN), now=T2) is None
    bd.write(repo, bd.build(repo, now=T1, version=UNKNOWN))
    assert bd.freeze(repo, bd.build(repo, now=T2, version="0.7.0"), now=T2) is None
    assert not list(repo.glob("RESULTS_v*.md"))


def test_cli_report_freezes_when_the_version_moves(repo: Path, monkeypatch) -> None:
    from neurotic_docx_bench import version as ver

    monkeypatch.chdir(repo)
    monkeypatch.setattr(ver, "bench_version", lambda: "0.6.0")
    r = CliRunner().invoke(app, ["report"])
    assert r.exit_code == 0, r.output
    assert "froze" not in r.output
    monkeypatch.setattr(ver, "bench_version", lambda: "0.7.0")
    r = CliRunner().invoke(app, ["report", "--check"])
    assert r.exit_code == 1, r.output  # the page still says 0.6.0
    assert not (repo / "RESULTS_v0.6.0.md").exists()  # --check never writes
    r = CliRunner().invoke(app, ["report"])
    assert r.exit_code == 0, r.output
    assert "froze RESULTS_v0.6.0.md" in r.output
    assert (repo / "RESULTS_v0.6.0.md").is_file()
    r = CliRunner().invoke(app, ["report", "--check"])
    assert r.exit_code == 0, r.output


def test_redline_split_scores_reach_both_pages(repo: Path) -> None:
    run = repo / "results" / "redlines_z"
    run.mkdir(parents=True)
    (run / "scores.jsonl").write_text(json.dumps({
        "tool": "acme", "action": "reject_all", "pairs": 2, "scored": 2, "itt_mean": 50.0, "itt_median": 50.0,
        "overall": {"exact_100": 0, "at_least_90": 0, "below_50": 0}, "timestamp": "2026-09-29T00:00:00+00:00",
    }) + "\n")
    bundle = bd.build(repo, now=datetime(2026, 9, 29, tzinfo=UTC))
    for page in (bundle.results_md, bundle.detailed_md):
        assert "### redlines accepted or rejected by Word" in page and "| acme | unknown | reject_all | 2/2 |" in page


def test_a_rewrite_that_changes_only_the_stamp_leaves_the_page_alone(repo: Path) -> None:
    """#180: bench publish refuses a tracked change left by its before commands; a views
    write an hour later must not dirty a page whose content did not move."""
    bd.write(repo, bd.build(repo, now=datetime(2026, 9, 27, tzinfo=UTC)))
    first = (repo / "RESULTS.md").read_text()
    written = bd.write(repo, bd.build(repo, now=datetime(2026, 9, 28, 5, tzinfo=UTC)))
    assert (repo / "RESULTS.md").read_text() == first
    assert repo / "RESULTS.md" not in written


def test_write_corrects_a_scores_json_whose_generated_date_is_wrong(repo: Path) -> None:
    """codex on #181: scores.json's ``generated`` is the newest row's date (data, not a
    clock); write() must rewrite it, or --check stays stale after bench report."""
    bundle = bd.build(repo, now=datetime(2026, 9, 27, tzinfo=UTC))
    bd.write(repo, bundle)
    path = repo / "results" / "scores.json"
    obj = json.loads(path.read_text())
    obj["generated"] = "1999-01-01"
    path.write_text(json.dumps(obj))
    assert path in bd.changed_files(repo, bundle)
    assert path in bd.write(repo, bundle)
    assert bd.changed_files(repo, bundle) == []


# ---- edition pages: RESULTS.md / RESULTS_DETAILED.md show the newest edition alone ----


def _edition(root, *, folder="edition_2612", lane="tool-1.0", sem=91.25):
    e = root / "results" / folder
    e.mkdir(parents=True)
    rep = {
        "generated": "2026-12-06 16:13 UTC",
        "redlines": [
            {"lane": lane, "calibration": False, "redlines": 1000, "scored": 990, "itt_mean": 70.0,
             "itt_median": 71.0, "nocolor_itt_mean": 80.0, "semantic_both_ok": sem,
             "semantic_accept_ok": 95.0, "semantic_reject_ok": 92.0},
            {"lane": "jubarte-9.9.9-cli", "calibration": False, "redlines": 1000, "scored": 1000,
             "itt_mean": 60.0, "itt_median": 61.0},
            {"lane": "word-identity", "calibration": True, "redlines": 1000, "scored": 1000,
             "itt_mean": 99.0, "itt_median": 99.5},
        ],
        "tracks": [],
        "conversions": [
            {"lane": "conv-2.0", "version": "Conv 2.0", "scored": 999, "failures": 1,
             "itt_mean": 55.5, "itt_median": 56.6, "mean": 55.6},
        ],
        "identity": [],
    }
    (e / "report.json").write_text(json.dumps(rep), encoding="utf-8")
    (e / "REPORT.md").write_text("# Edition\n\nSee [RUN.md](RUN.md) and [site](https://x.example/).\n",
                                 encoding="utf-8")
    return e


def test_edition_newest_picks_the_latest_folder(tmp_path) -> None:
    from neurotic_docx_bench.ledger import edition

    assert edition.newest(tmp_path) is None
    _edition(tmp_path, folder="edition_2611")
    _edition(tmp_path, folder="edition_2612")
    ed = edition.newest(tmp_path)
    assert ed is not None and ed.slug == "2026-12" and ed.folder.as_posix() == "results/edition_2612"


def test_edition_results_md_shows_only_the_edition(tmp_path) -> None:
    from neurotic_docx_bench.ledger import edition

    _edition(tmp_path)
    ed = edition.newest(tmp_path)
    md = edition.results_md(ed, note="<!-- n -->", stamp="Generated now.", bench_version="9.9.9")
    # the provenance line stays parseable, so freeze() reads the version
    prov = bd.provenance(md)
    assert prov is not None and prov.bench_version == "9.9.9"
    assert "# Benchmark results: edition 2026-12" in md
    assert "| `tool-1.0` | 1000 | 990 | 70.00 | 71.00 | 80.00 | 91.2 | 95.0 | 92.0 |" in md
    assert "`jubarte-9.9.9-cli` †" in md
    assert "`word-identity` (calibration)" in md
    assert "| `conv-2.0` | Conv 2.0 | 999 | 1 | 55.50 | 56.60 | 55.60 |" in md
    # calibration rows sort after the tools
    assert md.index("jubarte-9.9.9-cli") < md.index("word-identity")


def test_edition_detailed_md_roots_relative_links(tmp_path) -> None:
    from neurotic_docx_bench.ledger import edition

    _edition(tmp_path)
    md = edition.detailed_md(edition.newest(tmp_path), note="<!-- n -->", stamp="Generated now.")
    assert "[RUN.md](results/edition_2612/RUN.md)" in md
    assert "(https://x.example/)" in md
    assert "\n## Edition\n" in md
