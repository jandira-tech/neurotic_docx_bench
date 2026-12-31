"""functional_scores.py: a lane with stored verdicts is skipped, unless --force scores it again;
--force never replaces a score when redlines that were scored are gone from this machine."""

from __future__ import annotations

import csv
import importlib.util
import json
import shutil
import sys
from pathlib import Path

import docx
import pytest
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

SCRIPT = Path(__file__).resolve().parents[1] / "results/edition_2612/functional_scores.py"
W = nsdecls("w")
STALE = {"accept_ok": True, "reject_ok": False, "accept_strict": True, "reject_strict": False, "error": None, "blind": False}


def _write(path: Path, inner: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = docx.Document()
    doc.element.body.sectPr.addprevious(parse_xml(f"<w:p {W}>{inner}</w:p>"))
    doc.save(str(path))


@pytest.fixture
def edition(tmp_path: Path) -> Path:
    e = tmp_path / "results/edition_2612"
    (e / "functional").mkdir(parents=True)
    shutil.copy(SCRIPT, e / SCRIPT.name)
    lane = tmp_path / "results/redlines_0929_full/tool-1"
    _write(tmp_path / "corpus/word/b.docx", "<w:r><w:t>old</w:t></w:r>")
    _write(tmp_path / "corpus/word/n.docx", "<w:r><w:t>new</w:t></w:r>")
    _write(
        lane / "docx/k_tool-1.docx",
        '<w:hyperlink w:anchor="x"><w:del w:id="1" w:author="A"><w:r><w:delText>old</w:delText></w:r></w:del>'
        '<w:ins w:id="2" w:author="A"><w:r><w:t>new</w:t></w:r></w:ins></w:hyperlink>',
    )
    with (lane.parent / "set-redline_1000_pairs.csv").open("w", newline="") as fh:
        csv.writer(fh).writerows([["key", "base", "next"], ["k", "b", "n"]])
    (e / "functional/tool-1.json").write_text(
        json.dumps({"lane": "tool-1", "pairs": 1, "missing": [], "verdicts": {"k": STALE}})
    )
    return e


def _run(edition: Path, monkeypatch, *args: str) -> dict:
    spec = importlib.util.spec_from_file_location("functional_scores_copy", edition / SCRIPT.name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(sys, "argv", ["functional_scores.py", "--jobs", "1", *args, "tool-1"])
    module.main()
    return json.loads((edition / "functional_summary.json").read_text())["lanes"]["tool-1"]


def _refused(edition: Path, monkeypatch, *args: str) -> None:
    """A refused lane ends the run with a failing exit code that names it."""
    with pytest.raises(SystemExit) as stop:
        _run(edition, monkeypatch, "--force", *args)
    assert "tool-1" in str(stop.value.code)


def test_stored_lane_is_skipped_by_default(edition, monkeypatch):
    assert _run(edition, monkeypatch)["both_ok"] == 0.0


def test_force_scores_the_lane_again(edition, monkeypatch):
    summary = _run(edition, monkeypatch, "--force")
    assert (summary["both_ok"], summary["reject_ok"], summary["missing"]) == (100.0, 100.0, 0)


def test_force_keeps_the_stored_score_when_a_scored_redline_is_gone(edition, monkeypatch, capsys):
    before = (edition / "functional/tool-1.json").read_text()
    (edition.parent / "redlines_0929_full/tool-1/docx/k_tool-1.docx").unlink()
    _refused(edition, monkeypatch)
    assert (edition / "functional/tool-1.json").read_text() == before
    assert "NOT rescored: 1 redlines" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["b", "n"])
def test_force_keeps_the_stored_score_when_a_corpus_document_is_gone(edition, monkeypatch, capsys, name):
    before = (edition / "functional/tool-1.json").read_text()
    (edition.parents[1] / f"corpus/word/{name}.docx").unlink()
    _refused(edition, monkeypatch)
    assert (edition / "functional/tool-1.json").read_text() == before
    assert "NOT rescored: 1 pairs" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["results/redlines_0929_full/tool-1/docx/k_tool-1.docx", "corpus/word/b.docx", "corpus/word/n.docx"])
@pytest.mark.parametrize("keep", [0, 0.5])
def test_force_keeps_the_stored_score_when_a_file_cannot_be_read(edition, monkeypatch, capsys, name, keep):
    before = (edition / "functional/tool-1.json").read_text()
    path = edition.parents[1] / name
    path.write_bytes(path.read_bytes()[: int(path.stat().st_size * keep)])
    _refused(edition, monkeypatch)
    assert (edition / "functional/tool-1.json").read_text() == before
    assert "NOT rescored: 1 pairs scored before" in capsys.readouterr().out


def test_force_keeps_the_stored_score_when_the_pair_list_is_cut(edition, monkeypatch):
    with (edition.parent / "redlines_0929_full/set-redline_1000_pairs.csv").open("w", newline="") as fh:
        csv.writer(fh).writerows([["key", "base", "next"], ["other", "b", "n"]])
    stored = json.loads((edition / "functional/tool-1.json").read_text())
    stored["missing"] = ["other"]
    (edition / "functional/tool-1.json").write_text(json.dumps(stored))
    _refused(edition, monkeypatch)
    assert json.loads((edition / "functional/tool-1.json").read_text()) == stored


def test_force_rescores_a_lane_whose_redline_was_already_missing(edition, monkeypatch):
    with (edition.parent / "redlines_0929_full/set-redline_1000_pairs.csv").open("a", newline="") as fh:
        csv.writer(fh).writerow(["never", "b", "n"])
    stored = json.loads((edition / "functional/tool-1.json").read_text())
    stored["missing"] = ["never"]
    (edition / "functional/tool-1.json").write_text(json.dumps(stored))
    summary = _run(edition, monkeypatch, "--force")
    assert (summary["both_ok"], summary["missing"]) == (50.0, 1)


def test_a_failed_write_leaves_the_stored_lane_whole(edition, monkeypatch):
    before = (edition / "functional/tool-1.json").read_text()
    real = Path.write_text

    def cut(self, data, *a, **k):
        if "tool-1" in self.name:
            real(self, data[: len(data) // 2], *a, **k)
            raise OSError("disk full")
        return real(self, data, *a, **k)

    monkeypatch.setattr(Path, "write_text", cut)
    with pytest.raises(OSError, match="disk full"):
        _run(edition, monkeypatch, "--force")
    assert (edition / "functional/tool-1.json").read_text() == before


@pytest.mark.parametrize("arg", ["--jobs=2", "--forced", "tool-2"])
def test_an_unknown_argument_stops_before_anything_is_written(edition, monkeypatch, arg):
    with pytest.raises(SystemExit) as stop:
        _run(edition, monkeypatch, arg)
    assert arg in str(stop.value.code)
    assert sorted(f.name for f in (edition / "functional").iterdir()) == ["tool-1.json"]
    assert not (edition / "functional_summary.json").exists()
