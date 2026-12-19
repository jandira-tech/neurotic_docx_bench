"""The .gitignore allowlist for results/ (PR #225): what is synced to git and what stays local.

Paths are checked with `git check-ignore --no-index`, so they need not exist and a tracked
file of the same name does not hide the rule's verdict.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None or not (REPO / ".git").exists(),
    reason="needs git and the repository checkout",
)


def _ignored(path: str) -> bool:
    proc = subprocess.run(
        ["git", "check-ignore", "-q", "--no-index", path],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode not in (0, 1):
        raise AssertionError(f"git check-ignore failed for {path}: {proc.stderr}")
    return proc.returncode == 0


SYNCED = [
    "results/bench.jsonl",
    "results/scores.json",
    "results/lane/scores_x_set-redline_1000.json",
    "results/detail/run__script_redlines__only.json.gz",
    "results/lane/pairs.csv",
    "results/lane/advisories.tsv",
    "results/lane/REPORT.md",
    "results/lane/notes.txt",
    "results/lane/MANIFEST.sha256",
    "results/lane/measure.py",
    "results/lane/run.sh",
    "results/lane/driver.mjs",
    "results/lane/driver.js",
    "results/lane/driver.ts",
    "results/lane/pdf_by_word/manifest.jsonl",
]

LOCAL = [
    # documents, rasters, binaries, logs
    "results/lane/out.pdf",
    "results/lane/out.docx",
    "results/lane/page-1.png",
    "results/lane/tool.jar",
    "results/lane/tool.dll",
    "results/lane/run.log",
    "results/lane/bench.jsonl.lock",
    "results/lane/tool",
    # work trees, whatever the file is called
    "results/lane/work/summary.json",
    "results/edition_2612_winword/work/convert/x/provenance.json",
    "results/release_0.21.0_evidence/convert_work/scores.json",
    # build output of the tools under test
    "results/lane/obj/project.assets.json",
    "results/lane/bin/Release/app.json",
    "results/lane/bundle/app.browser.js",
    "results/lane/dist/bundle.js",
    "results/lane/editors/x/dist/assets/app.js",
    # release bundle and embargoed files keep their earlier rules
    "results/release/speed.json",
    "results/edition_2612/advisories/vendor.md",
    "results/bombs_2612/runs.jsonl",
    "results/bombs_2612/RESULTS.full.md",
    "results/bombs_2612/scores.full.json",
]


@pytest.mark.parametrize("path", SYNCED)
def test_record_kinds_are_synced(path: str) -> None:
    assert not _ignored(path), f"{path} should be synced to git"


@pytest.mark.parametrize("path", LOCAL)
def test_everything_else_stays_local(path: str) -> None:
    assert _ignored(path), f"{path} should stay local"
