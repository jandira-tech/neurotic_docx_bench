"""Word's review settings in `manifest.jsonl` (#214, point 2).

Each batch writes one `kind: "word_settings"` line before its documents: Word's
version, and the revision options `word-endpoint/scripts/mac-review-view.applescript`
reads (marks and colours for insertions, deletions, format changes, moves,
changed lines, comments and table cells), plus the `--revisions-view` the driver
applies. The script is run as it is; there is one copy of it.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from test_word_pdf import _fake_batch_osa, _touch, _verified_session, wp

pytestmark = pytest.mark.usefixtures("no_live_word")

sys.modules.setdefault("word_pdf", wp)

# The redline test plants `PK` placeholders; that module's fixture lets them through.
from test_word_redline import _folder, placeholders_pass_the_identity_check, wr  # noqa: F401

# What Word for Mac 16.115 printed on 2026-11-24 (word-endpoint/docs/review-view.md).
OPTIONS_OUT = (
    "options: inserted text mark=inserted text mark underline; inserted text color=by author; "
    "deleted text mark=deleted text mark strike through; deleted text color=by author; "
    "revised properties mark=revised properties mark none; revised properties color=by author; "
    "revised lines mark=revised lines mark outside border; revised lines color=auto; "
    "comments color=by author; move from text mark=move from text mark double strike through; "
    "move from text color=green; move to text mark=move to text mark double underline; "
    "move to text color=green; inserted cell color=cell color light blue; "
    "deleted cell color=cell color pink; merged cell color=cell color light yellow; "
    "split cell color=cell color light orange; \n"
)


@pytest.fixture(autouse=True)
def _private_word_lock(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(wp, "WORD_LOCK_PATH", tmp_path / "word_driver.lock")


def _lines(path: Path) -> list[dict]:
    return [
        json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln
    ]


def _settings_osa(
    *, version: tuple = (0, "16.115.2", ""), options: tuple = (0, OPTIONS_OUT, "")
):
    """A fake `run_osascript` that answers the version query and the review-view script."""
    seen: list[str] = []

    def fake(script, *args, timeout=60.0):
        seen.append(script)
        if script == wp.WORD_VERSION_SCRIPT:
            return version
        if script == wp.REVIEW_VIEW_SCRIPT.read_text(encoding="utf-8"):
            assert args == (), (
                "no document is opened: the options are Word's, not a document's"
            )
            return options
        raise AssertionError(f"unexpected script: {script[:60]!r}")

    fake.seen = seen  # type: ignore[attr-defined]
    return fake


# ─── parsing ─────────────────────────────────────────────────────────────────


def test_parse_review_options_keeps_every_option_by_words_own_name() -> None:
    parsed = wp.parse_review_options(OPTIONS_OUT)
    assert len(parsed) == 17
    assert parsed["inserted text mark"] == "inserted text mark underline"
    assert parsed["deleted text color"] == "by author"
    assert parsed["revised properties mark"] == "revised properties mark none"
    assert parsed["split cell color"] == "cell color light orange"
    assert next(iter(parsed)) == "inserted text mark", "in the script's order"


def test_parse_review_options_keeps_an_unnamed_enumerator_as_a_question_mark() -> None:
    assert wp.parse_review_options("options: comments color=?; \n") == {
        "comments color": "?"
    }


@pytest.mark.parametrize(
    "bad", ["", "nothing here", "options: comments color by author; "]
)
def test_parse_review_options_refuses_output_it_does_not_recognise(bad: str) -> None:
    with pytest.raises(ValueError, match="review-view"):
        wp.parse_review_options(bad)


# ─── one batch line ──────────────────────────────────────────────────────────


def test_word_settings_line_records_version_options_view_and_the_script(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(wp, "run_osascript", _settings_osa())
    token = wp._revisions_view.set("inline")
    try:
        line = wp.word_settings_line(tmp_path / "src")
    finally:
        wp._revisions_view.reset(token)

    assert line["kind"] == "word_settings"
    assert line["status"] == "ok" and line["error"] == ""
    assert (
        line["original_filename"] == ""
        and line["converted_filename"] == ""
        and line["path_out"] == ""
    )
    assert line["path_origin"] == str(tmp_path / "src")
    assert line["word_version"] == "16.115.2"
    assert line["revisions_view"] == "inline"
    assert line["review_options"] == wp.parse_review_options(OPTIONS_OUT)
    script = wp.REVIEW_VIEW_SCRIPT
    assert (
        line["review_view_script"]
        == "word-endpoint/scripts/mac-review-view.applescript"
    )
    assert (
        line["review_view_script_sha256"]
        == hashlib.sha256(script.read_bytes()).hexdigest()
    )


def test_word_settings_line_says_word_chooses_the_view_when_the_driver_does_not(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(wp, "run_osascript", _settings_osa())
    assert wp.word_settings_line(tmp_path)["revisions_view"] == "word default"


def test_a_failed_options_read_is_recorded_with_its_reason_and_the_version_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        wp, "run_osascript", _settings_osa(options=(1, "", "Word got an error: -1728"))
    )
    line = wp.word_settings_line(tmp_path)
    assert line["status"] == "failed"
    assert line["word_version"] == "16.115.2"
    assert line["review_options"] == {}
    assert "review options" in line["error"] and "-1728" in line["error"]


def test_a_failed_version_read_is_recorded_and_the_options_kept(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        wp, "run_osascript", _settings_osa(version=(None, "", "osascript timed out"))
    )
    line = wp.word_settings_line(tmp_path)
    assert line["status"] == "failed"
    assert line["word_version"] == ""
    assert len(line["review_options"]) == 17
    assert "version" in line["error"] and "timed out" in line["error"]


def test_a_word_that_is_not_running_is_not_started(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    fake = _settings_osa(version=(0, "", ""))
    monkeypatch.setattr(wp, "run_osascript", fake)
    line = wp.word_settings_line(tmp_path)
    assert fake.seen == [wp.WORD_VERSION_SCRIPT], (
        "only the is-running check: nothing that launches Word"
    )
    assert line["status"] == "failed" and "not running" in line["error"]
    assert "is running" in wp.WORD_VERSION_SCRIPT


def test_a_missing_script_is_recorded_not_raised(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(wp, "REVIEW_VIEW_SCRIPT", tmp_path / "gone.applescript")
    monkeypatch.setattr(
        wp, "run_osascript", lambda script, *a, timeout=60.0: (0, "16.115.2", "")
    )
    line = wp.word_settings_line(tmp_path)
    assert line["status"] == "failed"
    assert line["review_view_script_sha256"] == ""
    assert "gone.applescript" in line["error"]


def test_a_reader_that_raises_never_stops_the_batch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def boom(script, *args, timeout=60.0):
        raise IndexError("a stub that expected batch arguments")

    monkeypatch.setattr(wp, "run_osascript", boom)
    line = wp.word_settings_line(tmp_path)
    assert line["status"] == "failed"
    assert "IndexError" in line["error"]


# ─── in a batch ──────────────────────────────────────────────────────────────


def test_convert_folder_writes_one_settings_line_before_its_documents(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(wp, "CONTAINER_TMP", tmp_path / "container")
    src, out = tmp_path / "src", tmp_path / "out"
    _touch(src / "a.docx")
    _touch(src / "b.docx")
    settings = _settings_osa()
    monkeypatch.setattr(wp, "osa", _fake_batch_osa())
    monkeypatch.setattr(wp, "run_osascript", settings)
    session = _verified_session()
    monkeypatch.setattr(session, "warm", lambda: True)

    results = wp.convert_folder(src, out, session=session, one_osascript=True)
    assert all(r.ok for r in results)

    rows = _lines(out / "manifest.jsonl")
    assert [r["kind"] for r in rows] == ["word_settings", "pdf", "pdf"]
    assert rows[0]["word_version"] == "16.115.2" and rows[0]["status"] == "ok"
    assert rows[0]["path_origin"] == str(src)
    # The readers that look documents up in the manifest still find them.
    assert wp_find_output(out, "a.docx") == out / "a_byword.pdf"

    # A second run that skips everything never asks Word anything, so it records no Word.
    settings.seen.clear()  # type: ignore[attr-defined]
    wp.convert_folder(src, out, session=session, one_osascript=True)
    assert settings.seen == []  # type: ignore[attr-defined]
    kinds = [r["kind"] for r in _lines(out / "manifest.jsonl")]
    assert kinds == ["word_settings", "pdf", "pdf", "pdf", "pdf"]

    # A forced run asks again.
    wp.convert_folder(src, out, session=session, one_osascript=True, force=True)
    kinds = [r["kind"] for r in _lines(out / "manifest.jsonl")]
    assert kinds == [
        "word_settings",
        "pdf",
        "pdf",
        "pdf",
        "pdf",
        "word_settings",
        "pdf",
        "pdf",
    ]


def test_no_settings_line_when_word_is_never_reached(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A run that holds no lock reads nothing from Word, so it records nothing about it."""
    src, out = tmp_path / "src", tmp_path / "out"
    _touch(src / "a.docx")
    settings = _settings_osa()
    monkeypatch.setattr(wp, "run_osascript", settings)
    holder = wp.WordLock(label="someone else", wait=0)
    holder.__enter__()
    try:
        session = _verified_session()
        results = wp.convert_folder(
            src, out, session=session, one_osascript=True, lock_wait=0.1
        )
    finally:
        holder.__exit__(None, None, None)
    assert results and not results[0].ok
    manifest = out / "manifest.jsonl"
    kinds = [r["kind"] for r in _lines(manifest)] if manifest.exists() else []
    assert "word_settings" not in kinds
    assert settings.seen == []  # type: ignore[attr-defined]


def wp_find_output(folder: Path, name: str) -> Path | None:
    from neurotic_docx_bench.word_outputs import find_output

    return find_output(folder, name, kind="pdf", ext=".pdf")


# ─── redline batches ─────────────────────────────────────────────────────────


@pytest.mark.usefixtures("placeholders_pass_the_identity_check")
def test_redline_batch_records_the_word_it_compared_with(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:

    monkeypatch.setattr(wp, "CONTAINER_TMP", tmp_path / "container")
    a = _folder(tmp_path / "A", "deal.docx")
    b = _folder(tmp_path / "B", "deal.docx")
    out = tmp_path / "out"

    def fake_compare(base, rev, staged_out, *, timeout=300.0):
        _touch(staged_out, b"PK-redline")
        return True, 4, ""

    def fake_export(src, dst, *, timeout=180.0):
        _touch(dst, b"%PDF-1.7")
        return True, ""

    monkeypatch.setattr(wr, "compare_pair", fake_compare)
    monkeypatch.setattr(wr, "export_pdf", fake_export)
    # word_redline binds to whichever copy of word_pdf was loaded last: patch that one.
    # In that copy `osa` runs through `run_osascript` too, so any other script (the
    # watchdog's polls) gets the quiet answer of a Word with nothing to say.
    answer = _settings_osa()
    driver = wr.settings_lines.__globals__
    # ...and takes that copy's lock: keep it off the real one.
    monkeypatch.setitem(driver, "WORD_LOCK_PATH", tmp_path / "word_driver.lock")
    settings_scripts = {
        driver["WORD_VERSION_SCRIPT"],
        driver["REVIEW_VIEW_SCRIPT"].read_text(encoding="utf-8"),
    }

    def quiet_word(script, *args, timeout=60.0):
        if script in settings_scripts:
            return answer(script, *args, timeout=timeout)
        return 0, "", ""

    monkeypatch.setitem(driver, "run_osascript", quiet_word)
    session = _verified_session()
    monkeypatch.setattr(session, "warm", lambda: True)
    monkeypatch.setattr(session, "recycle", lambda *f: True)
    monkeypatch.setattr(session, "quit_if_ours", lambda: None)

    (r,) = wr.redline_folders(a, b, out, session=session, one_osascript=False)
    assert r.ok
    rows = _lines(out / "manifest.jsonl")
    assert rows[0]["kind"] == "word_settings" and rows[0]["path_origin"] == str(a)
    assert (
        rows[0]["word_version"] == "16.115.2" and len(rows[0]["review_options"]) == 17
    )
    assert [x["kind"] for x in rows[1:]] and "word_settings" not in [
        x["kind"] for x in rows[1:]
    ]
