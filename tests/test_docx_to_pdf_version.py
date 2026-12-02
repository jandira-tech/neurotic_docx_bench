"""tool_version reads a cargo install root's own record when the binary has no --version."""

import json
from pathlib import Path

from neurotic_docx_bench import docx_to_pdf


def test_version_from_the_binarys_own_cargo_root(tmp_path: Path) -> None:
    root = tmp_path / "cargo-root"
    (root / "bin").mkdir(parents=True)
    exe = root / "bin" / "docxide-pdf"
    exe.write_text("#!/bin/sh\nexit 2\n")  # no --version: exits non-zero
    exe.chmod(0o755)
    (root / ".crates2.json").write_text(json.dumps({"installs": {
        "docxide-pdf 0.23.0 (registry+https://github.com/rust-lang/crates.io-index)": {"bins": ["docxide-pdf"]},
        "other 1.0.0 (registry+https://github.com/rust-lang/crates.io-index)": {"bins": ["other"]},
    }}))
    assert docx_to_pdf.tool_version(exe) == "docxide-pdf 0.23.0"


def test_no_cargo_root_record_falls_through(tmp_path: Path, monkeypatch) -> None:
    exe = tmp_path / "bin" / "x"
    exe.parent.mkdir()
    exe.write_text("#!/bin/sh\nexit 2\n")
    exe.chmod(0o755)
    monkeypatch.setattr(docx_to_pdf, "_version_from_cargo_install_list", lambda name: None)
    assert docx_to_pdf.tool_version(exe) is None
