"""The root lockfile stays past the 2026-12-31 npm advisories (#239)."""

from __future__ import annotations

import json
import re

import yaml
from helpers import REPO_ROOT

LOCK = (REPO_ROOT / "pnpm-lock.yaml").read_text()
WORKSPACE = yaml.safe_load((REPO_ROOT / "pnpm-workspace.yaml").read_text())
PACKAGE = json.loads((REPO_ROOT / "package.json").read_text())

# Advisory → first patched release this PR is meant to keep installed.
REQUIRED_FLOORS = {
    "hono": "4.13.26",
    "ws": "8.23.4",
    "sanitize-html": "2.18.2",
    "domutils": "4.1.0",
    "parse5": "8.1.1",
}
LOCK_PACKAGE = re.compile(r"^  (?P<name>@?[^@\n]+)@(?P<version>\d+\.\d+\.\d+):", re.M)


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def _locked_versions(name: str) -> list[str]:
    return [match["version"] for match in LOCK_PACKAGE.finditer(LOCK) if match["name"] == name]


def test_workspace_overrides_keep_the_advisory_floors() -> None:
    overrides = WORKSPACE["overrides"]
    joined = "\n".join(f"{key}: {value}" for key, value in overrides.items())
    assert "hono@>=4.0.0 <4.13.26" in joined
    assert "ws@>=8.0.0 <8.23.4" in joined
    assert "sanitize-html@>=2.0.0 <2.18.2" in joined
    assert "domutils@>=4.0.0 <4.1.0" in joined
    assert "parse5@>=7.0.0 <8.1.1" in joined
    assert "css-select@>=6 <7" in joined


def test_direct_es_toolkit_asks_for_the_patched_release() -> None:
    spec = PACKAGE["dependencies"]["es-toolkit"]
    assert spec.startswith("^")
    assert _version(spec[1:]) >= _version("1.53.1")


def test_lockfile_resolves_advisory_packages_at_or_above_the_floor() -> None:
    for name, floor in REQUIRED_FLOORS.items():
        versions = _locked_versions(name)
        assert versions, f"{name} is missing from pnpm-lock.yaml"
        too_old = [version for version in versions if _version(version) < _version(floor)]
        assert too_old == [], f"{name} still resolves below {floor}: {too_old}"
    css_select = _locked_versions("css-select")
    assert css_select, "css-select is missing from pnpm-lock.yaml"
    assert all(_version(version) >= _version("7.0.0") for version in css_select)
    es_toolkit = _locked_versions("es-toolkit")
    assert es_toolkit, "es-toolkit is missing from pnpm-lock.yaml"
    assert all(_version(version) >= _version("1.53.1") for version in es_toolkit)
