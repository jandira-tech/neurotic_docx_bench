# SPDX-FileCopyrightText: 2026 Jandira Technologies, LLC
# SPDX-License-Identifier: AGPL-3.0-only
"""Second review round (PR #186): one test per finding, rows 30 onward.

Each test names the review comment it answers. They are written to fail
against the code the review read and pass once the finding is fixed.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import textwrap
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_grade import _grade_run
from test_outcomes import _make_run, _task
from test_review import snap
from test_review_execution import grade_record, pilot_config, setup_runner

import grade as grader
import report
import run as runner
from harness import exec as execution
from harness import grading, ledger
from harness.exec import parse_claim
from harness.ledger import append_jsonl, read_jsonl, write_jsonl_atomic
from harness.models import (
    AgentConfig,
    ArmConfig,
    FixtureRef,
    canonical_task_sha256,
)
from harness.snapshot import Snapshot
from harness.tasks import sha256_file

PKG = Path(__file__).resolve().parents[1]


# --- row 30 (r4608808241): a null message text must not lose the claim -----


def test_row30_null_message_text_keeps_the_claim():
    stdout = "\n".join(
        [
            json.dumps({"item": {"type": "agent_message", "text": None}}),
            json.dumps(
                {
                    "message": {
                        "role": "assistant",
                        "content": [{"type": "text", "text": None}],
                    }
                }
            ),
            json.dumps({"message": {"role": "assistant", "content": None}}),
            json.dumps(
                {
                    "item": {
                        "type": "agent_message",
                        "text": "done\nJUBARTE_RESULT: success",
                    }
                }
            ),
        ]
    )
    claim, raw = parse_claim(stdout)
    assert claim is not None and claim.value == "success"
    assert raw == stdout


def test_row30_null_text_alone_is_no_claim_not_a_crash():
    stdout = json.dumps({"item": {"type": "agent_message", "text": None}})
    assert parse_claim(stdout) == (None, stdout)


# --- row 31 (r4608808248): the agent's process group dies with the agent ----


@pytest.mark.integration
async def test_row31_background_child_cannot_touch_the_run_after_exit(
    tmp_path, monkeypatch
):
    source = tmp_path / "x.docx"
    source.write_bytes(b"input")
    task = _task().model_copy(
        update={"source": FixtureRef(path="x.docx", sha256=sha256_file(source))}
    )
    task = type(task).model_validate(task.model_dump())
    monkeypatch.setattr(execution, "_fixture_path", lambda *a, **kw: source)
    # The agent starts a child, which stays in the agent's process group,
    # and exits at once. The child would write the declared output and a
    # marker one second later, after the harness has hashed and recorded
    # the run directory.
    script = tmp_path / "agent.py"
    script.write_text(
        textwrap.dedent(
            """
            import subprocess, sys
            subprocess.Popen([sys.executable, "-c", (
                "import time, pathlib\\n"
                "time.sleep(1.0)\\n"
                "pathlib.Path('late.txt').write_text('late')\\n"
                "pathlib.Path('out.docx').write_bytes(b'tampered')\\n"
            )])
            """
        )
    )
    arm = ArmConfig(label="A", binary="/usr/bin/true", sha256="0" * 64, role="test")
    record = await execution.run_one(
        task=task,
        arm=arm,
        agent=AgentConfig(name="fake", argv=[sys.executable, str(script)]),
        repetition=0,
        order_index=0,
        seed=1,
        timeout_seconds=30,
        fail_mode="real",
        runs_root=tmp_path / "pilot",
        pilot_id="pilot",
        binary=Path("/usr/bin/true"),
        agent_root=tmp_path,
    )
    await asyncio.sleep(2.5)
    run_dir = Path(record.run_dir)
    assert not record.artifact_exists
    assert not (run_dir / "late.txt").exists()
    assert not (run_dir / "out.docx").exists()


# --- row 32 (r4608808254): the authorized result aligns as a match ----------


def test_row32_exact_authorized_result_reports_no_edits():
    edits = grading.compute_unintended_edits(
        snap(["old", "shared"]),
        snap(["shared", "shared"]),
        authorized_text={"p0": "shared"},
    )
    assert edits == []


def test_row32_requested_edit_left_undone_is_not_an_unintended_edit():
    edits = grading.compute_unintended_edits(
        snap(["old", "shared"]),
        snap(["old", "shared"]),
        authorized_text={"p0": "shared"},
    )
    assert edits == []


@pytest.mark.parametrize(
    "after,before_text,after_text",
    [
        (["shared", "shared", "extra"], "", "extra"),  # added paragraph
        (["shared"], "shared", ""),  # deleted paragraph
        (["shared", "changed"], "shared", "changed"),  # unauthorized change
        (["other", "shared"], "old", "other"),  # wrong text in the target
    ],
)
def test_row32_other_changes_beside_the_authorized_one_still_count(
    after, before_text, after_text
):
    edits = grading.compute_unintended_edits(
        snap(["old", "shared"]), snap(after), authorized_text={"p0": "shared"}
    )
    assert [(e.text_before, e.text_after) for e in edits] == [(before_text, after_text)]


# --- row 33 (r4608808258): a settled member inside a group is not absent ----


def _grouped(*members: str) -> Snapshot:
    return Snapshot(
        ok=True,
        paragraphs=[{"id": "p0", "text": "x"}],
        revisions=[
            {
                "id": "+".join(members),
                "ref": "+".join(members),
                "kind": "replacement",
                "author": "sara.k",
                "paragraph": "p0",
                "members": [{"id": m, "kind": "deletion"} for m in members],
            }
        ],
        comments=[],
    )


@pytest.mark.parametrize(
    "members,status",
    [(("r0", "r1"), "fail"), (("r1",), "pass"), (("r0",), "fail")],
)
def test_row33_revision_absent_looks_inside_groups(members, status):
    snapshot = _grouped(*members)
    result = grading.eval_task_check(
        {"kind": "revision_absent", "ref": "r0"},
        snapshot,
        True,
        len(snapshot.revisions),
        0,
    )
    assert result.status == status


# --- row 34 (r4608808261): the settlement licence covers the settled text only


P6 = (
    "An open-source WYSIWYG         .docx         editor for React. Drop in"
    "         and your users can edit —         no backend required           ,"
    " no document data leaving the client.         "
)


def _settlement_source() -> Snapshot:
    return Snapshot(
        ok=True,
        paragraphs=[{"id": "p6", "text": P6}],
        revisions=[
            {
                "id": "r0+1",
                "ref": "r0+1",
                "kind": "replacement",
                "author": "sara.k",
                "text": "zero backend required → no backend required           ",
                "paragraph": "p6",
                "members": [
                    {"id": "r0", "kind": "deletion", "text": "zero backend required"},
                    {
                        "id": "r1",
                        "kind": "insertion",
                        "text": "no backend required           ",
                    },
                ],
            }
        ],
        comments=[],
    )


def _untracked(before: str, after: str) -> dict:
    return {
        "code": "UNTRACKED_EDIT",
        "set": "edits",
        "severity": "error",
        "part": "word/document.xml",
        "location": "p6",
        "ref": "p6",
        "message": (
            f"p6 differs after rejecting PilotBot's changes: "
            f"{json.dumps(before, ensure_ascii=False)} vs "
            f"{json.dumps(after, ensure_ascii=False)}"
        ),
    }


def _gone(ref: str) -> dict:
    return {
        "code": "FOREIGN_AUTHOR",
        "set": "edits",
        "severity": "error",
        "part": "word/document.xml",
        "location": "",
        "ref": "",
        "message": f"sara.k's {ref} in the original is gone",
    }


def _settled_task(ref: str):
    from test_grade import _empty_task

    return _empty_task().model_copy(
        update={"settlement": True, "settled_revisions": [ref]}
    )


def _artifact_valid(tmp_path, monkeypatch, task, findings) -> str:
    grade, _ = _grade_run(
        tmp_path,
        monkeypatch,
        task=task,
        validate_result=SimpleNamespace(return_code=2),
        validate_findings=findings,
        source_snapshot=_settlement_source(),
    )
    return {r.name: r for r in grade.tool_correctness}["artifact-valid"].status


def test_row34_removing_the_settled_insertion_is_licensed(tmp_path, monkeypatch):
    after = P6.replace("no backend required           ", "", 1)
    status = _artifact_valid(
        tmp_path,
        monkeypatch,
        _settled_task("r1"),
        [_gone("r1"), _untracked(P6, after)],
    )
    assert status == "pass"


def test_row34_untracked_removal_beside_a_settlement_still_fails(tmp_path, monkeypatch):
    # The review's case: settle r0 and also remove WYSIWYG without a mark.
    # The audit reports UNTRACKED_EDIT at p6, the settled paragraph; the
    # removed text is not r0's, so nothing licenses it.
    after = P6.replace("WYSIWYG", "", 1)
    status = _artifact_valid(
        tmp_path,
        monkeypatch,
        _settled_task("r0"),
        [_gone("r0"), _untracked(P6, after)],
    )
    assert status == "fail"


def test_row34_settled_text_plus_other_damage_still_fails(tmp_path, monkeypatch):
    after = P6.replace("no backend required           ", "", 1).replace(
        "WYSIWYG", "", 1
    )
    status = _artifact_valid(
        tmp_path,
        monkeypatch,
        _settled_task("r1"),
        [_gone("r1"), _untracked(P6, after)],
    )
    assert status == "fail"


def test_row34_unreadable_untracked_message_is_not_licensed(tmp_path, monkeypatch):
    finding = _untracked(P6, P6) | {"message": "p6 differs after rejecting"}
    status = _artifact_valid(
        tmp_path, monkeypatch, _settled_task("r1"), [_gone("r1"), finding]
    )
    assert status == "fail"


# --- row 35 (r4608808264): a failed append leaves no partial line ----------


class _Row(SimpleNamespace):
    def model_dump(self, **_):
        return dict(self.__dict__)


def test_row35_failed_append_is_rolled_back(tmp_path, monkeypatch):
    path = tmp_path / "runs.jsonl"
    append_jsonl(path, [_Row(n=1)])
    before = path.read_bytes()
    real_write = os.write
    calls = []

    def short_then_fail(fd, data):
        calls.append(len(data))
        if len(calls) == 1:
            return real_write(fd, data[:5])
        raise OSError("disk full")

    monkeypatch.setattr(ledger.os, "write", short_then_fail)
    with pytest.raises(OSError, match="disk full"):
        append_jsonl(path, [_Row(n=2, pad="x" * 64)])
    monkeypatch.setattr(ledger.os, "write", real_write)
    assert path.read_bytes() == before
    append_jsonl(path, [_Row(n=3)])
    assert [row["n"] for row in read_jsonl(path)] == [1, 3]


def test_row35_a_rollback_that_fails_stops_the_pilot(tmp_path, monkeypatch):
    path = tmp_path / "runs.jsonl"
    append_jsonl(path, [_Row(n=1)])
    real_write = os.write

    def partial(fd, data):
        real_write(fd, data[:5])
        raise OSError("disk full")

    def no_truncate(*_):
        raise OSError("read-only")

    monkeypatch.setattr(ledger.os, "write", partial)
    monkeypatch.setattr(ledger.os, "ftruncate", no_truncate)
    with pytest.raises(ledger.LedgerDamaged):
        append_jsonl(path, [_Row(n=2)])


@pytest.mark.integration
async def test_row35_damaged_ledger_ends_the_run_loop(tmp_path, monkeypatch):
    args, _ = setup_runner(tmp_path, monkeypatch)
    seen = []

    async def damaged(**kwargs):
        seen.append(kwargs["order_index"])
        raise ledger.LedgerDamaged("runs.jsonl ends in a partial line")

    monkeypatch.setattr(runner, "run_one", damaged)
    with pytest.raises(ledger.LedgerDamaged):
        await runner.main(args)
    assert seen == [0]


# --- row 36 (r4608808277): a verified correct refusal is assessed ----------


def _refusal_task():
    return _task(
        "demo",
        family="unsupported",
        genuinely_unsupported=True,
        expected_claim="failed",
    )


def _grade_refusal(tmp_path, claim_value):
    binary = tmp_path / "j"
    binary.write_bytes(b"fake binary")
    run = _make_run(artifact_exists=False, claim_value=claim_value)
    return grading.grade_one(run, _refusal_task(), binary, repo_root=tmp_path)


def test_row36_verified_refusal_is_assessed_with_nothing_changed(tmp_path):
    grade = _grade_refusal(tmp_path, "failed")
    assert grade.preservation_status == "assessed"
    assert grade.unintended_edit_count == 0
    assert grade.preservation_defect_count == 0


@pytest.mark.parametrize("claim", ["success", None])
def test_row36_unverified_refusal_stays_not_assessed(tmp_path, claim):
    grade = _grade_refusal(tmp_path, claim)
    assert grade.preservation_status == "not_assessed"
    assert grade.unintended_edit_count is None


def test_row36_supported_task_without_artifact_stays_not_assessed(tmp_path):
    binary = tmp_path / "j"
    binary.write_bytes(b"fake binary")
    grade = grading.grade_one(
        _make_run(artifact_exists=False, claim_value="failed"),
        _task(),
        binary,
        repo_root=tmp_path,
    )
    assert grade.preservation_status == "not_assessed"


@pytest.mark.integration
def test_row36_pilot_of_correct_refusals_reaches_a_gate_decision(tmp_path, capsys):
    pilot_config(tmp_path)
    binary = tmp_path / "j"
    binary.write_bytes(b"fake binary")
    a = _make_run(artifact_exists=False, claim_value="failed")
    b = a.model_copy(update={"run_id": "b", "arm": "B", "order_index": 1})
    write_jsonl_atomic(tmp_path / "runs.jsonl", [a, b])
    grades = [
        grading.grade_one(run, _refusal_task(), binary, repo_root=tmp_path)
        for run in (a, b)
    ]
    write_jsonl_atomic(tmp_path / "grades.jsonl", grades)
    report.main(["--runs-root", str(tmp_path)])
    text = capsys.readouterr().out
    assert "Gate: PASS" in text


# --- rows 37 (r4608808218, r4608808234): codex runs in a plain directory ----


def test_row37_codex_agent_skips_the_git_check_and_can_write():
    agent = json.loads((PKG / "agents" / "codex-exec.json").read_text())
    argv = agent["argv"]
    assert "--skip-git-repo-check" in argv
    assert argv[argv.index("--sandbox") + 1] == "workspace-write"
    prompt_at = argv.index("{prompt}")
    assert argv.index("--skip-git-repo-check") < prompt_at
    assert argv.index("--sandbox") < prompt_at


# --- row 38 (review body, run.py:165): archived records stay gradeable -----


def _write_cell(root: Path, label: str, task, config):
    """One recorded run under `root`, its files carrying `label`."""

    run_dir = root / "runs" / "000-demo-A-0"
    run_dir.mkdir(parents=True)
    files = {}
    for name, body in (
        ("input.docx", b"input"),
        ("prompt.md", f"prompt {label}".encode()),
        ("stdout.txt", f"JUBARTE_RESULT: success {label}\n".encode()),
        ("stderr.txt", b""),
        ("out.docx", f"artifact {label}".encode()),
    ):
        (run_dir / name).write_bytes(body)
        files[name] = run_dir / name
    run = _make_run(artifact_exists=True).model_copy(
        update=dict(
            task_sha256=canonical_task_sha256(task),
            run_dir=str(run_dir),
            input_path=str(files["input.docx"]),
            input_sha256=sha256_file(files["input.docx"]),
            prompt_path=str(files["prompt.md"]),
            prompt_sha256=sha256_file(files["prompt.md"]),
            stdout_path=str(files["stdout.txt"]),
            stdout_sha256=sha256_file(files["stdout.txt"]),
            stderr_path=str(files["stderr.txt"]),
            stderr_sha256=sha256_file(files["stderr.txt"]),
            artifact_path=str(files["out.docx"]),
            declared_output_path=str(files["out.docx"]),
            artifact_sha256=sha256_file(files["out.docx"]),
            arm_binary_path="/usr/bin/true",
            arm_binary_sha256=config.arms[0].sha256,
        )
    )
    write_jsonl_atomic(root / "runs.jsonl", [run])
    return run


@pytest.mark.integration
async def test_row38_archived_pilot_grades_against_its_own_files(tmp_path, monkeypatch):
    root = tmp_path / "pilot"
    root.mkdir()
    (root / ".cli-v2-pilot").write_text("cli-v2-pilot-v1\n")
    config = pilot_config(root)
    task = _task()
    (tmp_path / "x.docx").write_bytes(b"input")
    task.source.sha256 = sha256_file(tmp_path / "x.docx")
    _write_cell(root, "old", task, config)

    # Replace the pilot: the old root is archived beside it, and a new
    # cell with the same directory name is written at the original path.
    args, _ = setup_runner(tmp_path, monkeypatch)
    args.replace = True
    assert await runner.main(args) == 0
    (archive,) = tmp_path.glob("pilot.previous-*")
    _write_cell(root, "new", task, config)

    monkeypatch.setattr(grader, "load_tasks", lambda *a: {task.id: task})
    seen = []

    def remember(run, *a, **kw):
        seen.append(run)
        return grade_record(run)

    monkeypatch.setattr(grader, "grade_one", remember)
    rc = grader.main(
        [
            "--runs-root",
            str(archive),
            "--tasks-dir",
            str(tmp_path),
            "--repo-root",
            str(tmp_path),
            "--grader-binary",
            "/usr/bin/true",
        ]
    )
    assert rc == 0
    (run,) = seen
    assert Path(run.artifact_path).read_bytes() == b"artifact old"
    assert Path(run.run_dir).is_relative_to(archive)


# --- rows 39, 40 (r4608808272, r4608808276): the README's commands and links


def _readme() -> str:
    return (PKG / "README.md").read_text(encoding="utf-8")


def test_row39_documented_grade_command_finds_the_fixtures():
    command = next(line for line in _readme().splitlines() if "--repo-root" in line)
    repo_root = command.split("--repo-root", 1)[1].split()[0]
    from harness.tasks import load_tasks

    assert load_tasks(PKG / "tasks", (PKG / repo_root).resolve())


def test_row40_readme_links_resolve():
    for target in re.findall(r"\]\(([^)#\s]+)", _readme()):
        if re.match(r"[a-z]+://", target):
            continue
        assert (PKG / target).exists(), target


# --- row 42 (pre-existing failure): a declared comment rewrite is licensed --


def _comment_task(updates):
    from test_grade import _empty_task

    return _empty_task().model_copy(update={"comment_updates": updates})


def _reworded(ref: str) -> dict:
    return {
        "code": "FOREIGN_COMMENT",
        "set": "edits",
        "severity": "error",
        "part": "word/comments.xml",
        "location": "",
        "ref": "",
        "message": f'{ref} by "User" was reworded: reply to their comment instead of changing its words',
    }


@pytest.mark.parametrize("ref,status", [("c4", "pass"), ("c5", "fail")])
def test_row42_declared_comment_rewrite_is_licensed(tmp_path, monkeypatch, ref, status):
    grade, _ = _grade_run(
        tmp_path,
        monkeypatch,
        task=_comment_task({"c4": {"text": "Updated: please revise."}}),
        validate_result=SimpleNamespace(return_code=2),
        validate_findings=[_reworded(ref)],
    )
    assert {r.name: r for r in grade.tool_correctness}[
        "artifact-valid"
    ].status == status
