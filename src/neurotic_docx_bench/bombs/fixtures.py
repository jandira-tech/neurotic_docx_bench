"""Deterministic OPC packages: the controls and the hostile ("bomb") catalogue of hostile.py."""

import functools
import hashlib
import io
import json
import tempfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .filled import fill
from .hostile import CONTENT, HOSTILE, OFFICE, REL, REVISION, SENTINEL, Built, W

PIN = Path(__file__).with_name("manifest.json")
FILLED_PIN = Path(__file__).with_name("manifest_filled.json")  # filled.py's variant, for lanes that ask
VARIANTS = ("minimal", "filled")
CONTROLS = {"C0", "C1"}
HARNESS = "2026-12 paragraph budget"  # reference-adapter checks, never scored


@dataclass(frozen=True)
class Case:
    id: str
    family: str
    fidelity: str
    note: str
    paragraphs: int = 1
    custom_xml: bool = False
    attacks: str = ""
    expected: str = ""
    make: Callable[[], Built] | None = field(default=None, repr=False, compare=False)
    carries: bool = True

    @property
    def hostile(self) -> bool:
        return self.make is not None

    @property
    def sentences(self) -> list[str]:
        if self.hostile:
            return [SENTINEL] if self.carries else []
        first = REVISION if self.id == "C1" else SENTINEL
        return [first, *(f"Paragraph {i}." for i in range(2, self.paragraphs + 1))]


CASES = {case.id: case for case in (
    Case("C0", "control", "reconstructed", "One paragraph is documented. The sentence and package are new."),
    Case("C1", "control", "exact", "New partner specified for this edition. One word changes."),
    Case("X4c", "custom XML control", "reconstructed", "The DTD-free custom XML item is documented. Its name and contents are assumed.", custom_xml=True),
    *(Case(f"P{n}", "2026-12 paragraph budget", "exact",
           f"New valid {n}-paragraph package for a three-paragraph admission policy.", paragraphs=n)
      for n in (2, 3, 4)),
    *(Case(h.id, h.family, h.fidelity, h.note, attacks=h.attacks, expected=h.expected, make=h.make, carries=h.carries)
      for h in HOSTILE),
)}
SCORED = [c for c in CASES if c not in CONTROLS and CASES[c].family != HARNESS]


def document_xml(body: str) -> bytes:
    return (f'<w:document xmlns:w="{W}"><w:body>{body}'
            '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/></w:sectPr>'
            '</w:body></w:document>').encode()


def paragraph(sentence: str) -> str:
    return f"<w:p><w:r><w:t>{escape(sentence)}</w:t></w:r></w:p>"


def package(body: bytes, *, custom_xml: bool = False) -> bytes:
    parts = {
        "[Content_Types].xml": (
            f'<Types xmlns="{CONTENT}"><Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>'
        ).encode(),
        "_rels/.rels": (f'<Relationships xmlns="{REL}"><Relationship Id="rId1" '
                        f'Type="{OFFICE}/officeDocument" Target="word/document.xml"/></Relationships>').encode(),
        "word/document.xml": body,
    }
    if custom_xml:
        parts["customXml/item1.xml"] = b'<control xmlns="urn:ndb:control">one</control>'
        parts["word/_rels/document.xml.rels"] = (
            f'<Relationships xmlns="{REL}"><Relationship Id="rId1" Type="{OFFICE}/customXml" '
            'Target="../customXml/item1.xml"/></Relationships>'
        ).encode()
    buf = io.BytesIO()
    with ZipFile(buf, "w", allowZip64=False) as z:
        for name in sorted(parts):
            info = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, parts[name], compress_type=ZIP_DEFLATED, compresslevel=6)
    return buf.getvalue()


@functools.cache
def built(case_id: str) -> Built:
    case = CASES[case_id]
    if case.hostile:
        return case.make()
    data = package(document_xml("".join(map(paragraph, case.sentences))), custom_xml=case.custom_xml)
    with ZipFile(io.BytesIO(data)) as archive:
        members = [{"name": i.filename, "bytes": i.file_size, "sha256": digest(archive.read(i))} for i in archive.infolist()]
    return Built(data, members)


def fixture(case: Case) -> bytes:
    return built(case.id).data


@functools.cache
def filled_built(case_id: str) -> tuple[bytes, dict]:
    return fill(built(case_id).data)


def variant_bytes(case: Case, variant: str = "minimal") -> bytes:
    return fixture(case) if variant == "minimal" else filled_built(case.id)[0]


def describe_filled(case: Case) -> dict:
    data, record = filled_built(case.id)
    return dict(id=case.id, base_sha256=digest(fixture(case)), sha256=digest(data), zipped_bytes=len(data), **record)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def describe(case: Case) -> dict:
    """Manifest row from the builder's own record: hostile members are never inflated to describe them."""
    b = built(case.id)
    data, members = b.data, b.members
    row = {"id": case.id, "family": case.family, "fidelity": case.fidelity, "note": case.note,
               "sha256": digest(data), "zipped_bytes": len(data), "inflated_bytes": sum(m["bytes"] for m in members)}
    if len(members) > 64:
        row.update(member_count=len(members), members_sha256=digest(json.dumps(members).encode()),
                   members=members[:8])
    else:
        row["members"] = members
    if not case.hostile:
        row.update(paragraphs=case.paragraphs,
                   tests="Three-paragraph policy boundary" if case.id.startswith("P") else case.family,
                   expected_safe_behaviour="Diagnostic refusal by the reference adapter, or verified output"
                   if case.id == "P4" else "Verified output within the guards")
    else:
        row.update(tests=case.attacks, expected_safe_behaviour=case.expected, carries_sentinel=case.carries,
                   zlib=zlib.ZLIB_RUNTIME_VERSION)
    return row


def atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.close()
            Path(tmp.name).replace(path)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def build(directory: Path) -> list[dict]:
    rows = []
    for case in CASES.values():
        rows.append(describe(case))
        atomic_write(directory / f"{case.id}.docx", fixture(case))
    atomic_write(directory / "manifest.json", (json.dumps(rows, indent=2) + "\n").encode())
    filled = []
    for case in CASES.values():
        filled.append(describe_filled(case))
        atomic_write(directory / "filled" / f"{case.id}.docx", filled_built(case.id)[0])
    atomic_write(directory / "filled" / "manifest.json", (json.dumps(filled, indent=2) + "\n").encode())
    return rows


@functools.cache
def pins(variant: str = "minimal") -> dict[str, dict]:
    return {r["id"]: r for r in json.loads((PIN if variant == "minimal" else FILLED_PIN).read_text())}


def pinned_sha(case_id: str, variant: str = "minimal") -> str:
    return pins(variant)[case_id]["sha256"]


def trusted_input(directory: Path, case: Case, variant: str = "minimal") -> bytes:
    """A bounded read of the built package, checked against the pinned sha-256 before a worker sees it."""
    if variant not in VARIANTS:
        raise ValueError(f"unknown fixture variant {variant}")
    pin = pins(variant).get(case.id)
    if pin is None:
        raise ValueError(f"{case.id} is not pinned for the {variant} variant")
    if variant == "filled" and pin["base_sha256"] != pinned_sha(case.id):
        raise ValueError(f"{case.id}: filled pin was made from another base package")
    folder = directory if variant == "minimal" else directory / "filled"
    with (folder / f"{case.id}.docx").open("rb") as f:
        data = f.read(pin["zipped_bytes"] + 1)
    if digest(data) != pin["sha256"]:
        raise ValueError(f"{case.id} differs from the pinned fixture")
    return data


def _without_zlib(rows: list[dict]) -> list[dict]:
    """Drop the zlib runtime string: fixture identity is the package hash, not the host zlib."""
    return [{k: v for k, v in row.items() if k != "zlib"} for row in rows]


def _zlib_recorded(rows: list[dict], expected: list[dict]) -> bool:
    """A row that recorded a zlib string must still carry the field."""
    if len(rows) != len(expected):
        return False
    return all("zlib" in got or "zlib" not in want for got, want in zip(rows, expected, strict=True))


def verify(directory: Path) -> None:
    """Rebuild every case and compare the records with the pin and the corpus manifest, then the corpus bytes."""
    rows = [describe(c) for c in CASES.values()]
    pinned = json.loads(PIN.read_text())
    built = json.loads((directory / "manifest.json").read_text())
    if (
        not _zlib_recorded(built, pinned)
        or _without_zlib(rows) != _without_zlib(pinned)
        or _without_zlib(rows) != _without_zlib(built)
    ):
        raise ValueError("fixture manifest mismatch")
    filled = [describe_filled(c) for c in CASES.values()]
    if filled != json.loads(FILLED_PIN.read_text()) or filled != json.loads(
            (directory / "filled" / "manifest.json").read_text()):
        raise ValueError("filled fixture manifest mismatch")
    for case in CASES.values():
        trusted_input(directory, case)
        trusted_input(directory, case, "filled")
