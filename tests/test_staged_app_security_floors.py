"""Staged apps outside the pnpm workspace keep the workspace's security floors.

pnpm-workspace.yaml lifts vulnerable transitive ranges with `overrides`, but pnpm
reads those only for workspace members. utils/folio-current and
harness/folio-viewer-current are staged apps installed ad hoc, outside the
workspace and without a committed lockfile, so their own manifests must ask for
the patched release directly. Floors are read from pnpm-workspace.yaml, never
hardcoded, so raising one there makes this test check the staged apps too.
"""

from __future__ import annotations

import json
import re

import pytest
import yaml
from helpers import REPO_ROOT

STAGED_MANIFESTS = [
    "src/neurotic_docx_bench/utils/folio-current/package.json",
    "harness/folio-viewer-current/package.json",
]
# `"name@>=A <B": ^B` lifts every version below B to B.
FLOOR_SELECTOR = re.compile(r"^(?P<name>@?[^@]+)@.*<(?P<floor>\d+\.\d+\.\d+)$")
CARET_OR_TILDE = re.compile(r"^[\^~]?(?P<version>\d+\.\d+\.\d+)$")


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def _workspace_floors() -> dict[str, str]:
    overrides = yaml.safe_load((REPO_ROOT / "pnpm-workspace.yaml").read_text())[
        "overrides"
    ]
    floors: dict[str, str] = {}
    for selector in overrides:
        match = FLOOR_SELECTOR.match(selector)
        if match:
            floors[match["name"]] = match["floor"]
    return floors


def _floor_cases() -> list[tuple[str, str, str]]:
    floors = _workspace_floors()
    cases = []
    for manifest in STAGED_MANIFESTS:
        data = json.loads((REPO_ROOT / manifest).read_text())
        deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
        for name, floor in floors.items():
            if name in deps:
                cases.append((manifest, name, floor))
    return cases


def test_staged_manifests_exist() -> None:
    for manifest in STAGED_MANIFESTS:
        assert (REPO_ROOT / manifest).is_file(), manifest


def test_workspace_floor_for_fast_xml_parser_is_found() -> None:
    assert _workspace_floors().get("fast-xml-parser") == "5.12.1"


@pytest.mark.parametrize(("manifest", "name", "floor"), _floor_cases())
def test_staged_manifest_range_starts_at_the_workspace_floor(
    manifest: str, name: str, floor: str
) -> None:
    data = json.loads((REPO_ROOT / manifest).read_text())
    spec = {**data.get("dependencies", {}), **data.get("devDependencies", {})}[name]
    match = CARET_OR_TILDE.match(spec)
    assert match, (
        f"{manifest}: {name} {spec!r} is not a plain ^/~ range this test can read"
    )
    assert _version(match["version"]) >= _version(floor), (
        f"{manifest} asks for {name} {spec}, below the workspace floor {floor}; "
        "pnpm overrides do not reach apps outside the workspace"
    )
