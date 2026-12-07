"""DOCX→PDF evaluation track: Word-exported oracles vs independent converters.

Scores candidate PDFs against Microsoft Word's own PDFs, pinned with their sha256 in
``docx_to_pdf_pins/<track>.tsv`` (paths under ``corpus/``), using the shipped visual
pipeline (``score_folders_plain`` / ``match_by_plain_stem``). Convert crashes
and non-PDF output are generate failures scored as 0 (intent-to-treat). Does
not wrap soffice as a converter-under-test and does not touch ``score.py`` /
``diff.py`` / ``raster.py``.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import os
import re
import shutil
import statistics
import subprocess
import threading
import time
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from neurotic_docx_bench import kernels, pipeline
from neurotic_docx_bench.page_scores import per_page_scores

REPO_ROOT = Path(__file__).resolve().parents[2]
CORPUS = REPO_ROOT / "corpus"
# Pin files: one row per fixture, its DOCX and Word PDF under corpus/ and the PDF's sha256.
PINS = Path(__file__).resolve().parent / "docx_to_pdf_pins"
WORD_PDF_TOOLS = (
    "rdocx",
    "office2pdf",
    "pdfitdown",
    "doxx",
    "libreoffice_convert_rust",
    "dxpdf",
    "docxide-pdf",
    "pymupdf-pro",
    "genoffice",
    "docxodus",
    "apryse",
)

REQUIRED_FEATURES = frozenset(
    {"body_text", "table", "numbering", "image", "header_or_footer"},
)

DEFAULT_CONVERTER = (  # linked by scripts/link_engines.sh
    Path(__file__).resolve().parent / "utils" / "jubarte" / "jubarte-redlines" / "target" / "release" / "jubarte"
)
# PyMuPDF Pro pins its own PyMuPDF, so it runs from an isolated venv (see its pyproject).
PYMUPDF_PRO_CONVERTER = Path(__file__).resolve().parent / "utils" / "pymupdf-pro" / "pymupdf-pro-convert"

# Apryse converts through apryse-sdk's OfficeToPDF in the repo venv (#100); see apryse_gen.
APRYSE_CONVERTER = Path(__file__).resolve().parent / "utils" / "apryse" / "apryse-convert"

# Docxodus converts through @docxodus/export (pinned Chromium printing its paginated HTML);
# the exact versions live in that folder's package.json and lockfile (#89).
DOCXODUS_CONVERTER_DIR = Path(__file__).resolve().parent / "utils" / "docxodus-export"
DOCXODUS_CONVERTER = DOCXODUS_CONVERTER_DIR / "node_modules" / ".bin" / "docxodus"
# Without --font-directory docxodus prints with whatever the browser falls back to. It gets
# the metric-compatible faces LibreOffice renders with (Carlito, Caladea, Liberation), the
# substitute set docxodus documents, staged alone: docxodus refuses a folder that holds a
# variable font, and LibreOffice's does.
DOCXODUS_FONT_SOURCES: tuple[Path, ...] = (
    Path("/Applications/LibreOffice.app/Contents/Resources/fonts/truetype"),
    Path("/usr/lib/libreoffice/share/fonts/truetype"),
)
DOCXODUS_FONT_STAGE = Path.home() / ".cache" / "neurotic-docx-bench" / "docxodus-fonts"
_DOCXODUS_FONT_LOCK = threading.Lock()
_DOCXODUS_FONT_DIR: Path | None = None
_METRIC_FONT_PREFIXES = ("Carlito-", "Caladea-", "Liberation")
CONVERT_TIMEOUT_S = 180.0

_TOOL_BINARIES: dict[str, tuple[str, ...]] = {
    "rdocx": ("rdocx", "rdocx-cli"),
    "office2pdf": ("office2pdf",),
    "pdfitdown": ("pdfitdown",),
    "doxx": ("doxx",),
    "jubarte": ("jubarte",),
    "libreoffice_convert_rust": ("libreoffice_convert", "libreoffice_convert_rust"),
    "dxpdf": ("dxpdf",),
    "docxide-pdf": ("docxide-pdf",),
    "pymupdf-pro": ("pymupdf-pro-convert",),
    "genoffice": ("genoffice",),
    "apryse": ("apryse-convert",),
}

RANKING_END = "<!-- RANKING-END -->"


@dataclass(frozen=True)
class Track:
    """One DOCX→PDF measurement set: its pin file (DOCX + Word PDF + sha256 per row)."""

    name: str
    title: str
    kinds: tuple[str, ...]
    fixture_list: Path
    readme_start: str
    readme_end: str
    caption: str


REDLINE_TRACK = Track(
    name="docx_to_pdf",
    title="docx_to_pdf — DOCX to PDF vs Word export",
    kinds=("accepted", "redline_randomized"),
    fixture_list=PINS / "docx_to_pdf.tsv",
    readme_start="<!-- DOCX-TO-PDF-START -->",
    readme_end="<!-- DOCX-TO-PDF-END -->",
    caption="pinned Word-export PDFs (Word's accept-all of the word_based compares and the randomized compares)",
)

NO_REDLINE_TRACK = Track(
    name="docx_to_pdf_no_redline_docs",
    title="docx_to_pdf_no_redline_docs — source DOCX to PDF vs Word export",
    kinds=("source", "source_randomized"),
    fixture_list=PINS / "docx_to_pdf_no_redline_docs.tsv",
    readme_start="<!-- DOCX-TO-PDF-NO-REDLINE-START -->",
    readme_end="<!-- DOCX-TO-PDF-NO-REDLINE-END -->",
    caption="pinned Word-export PDFs (the word_based source documents and their randomized versions)",
)

TRACKS: dict[str, Track] = {
    REDLINE_TRACK.name: REDLINE_TRACK,
    NO_REDLINE_TRACK.name: NO_REDLINE_TRACK,
}

# Backward-compatible aliases for the redline/accepted track.
FIXTURE_LIST = REDLINE_TRACK.fixture_list
README_START = REDLINE_TRACK.readme_start
README_END = REDLINE_TRACK.readme_end


def resolve_track(track: Track | str | None = None) -> Track:
    if track is None:
        return REDLINE_TRACK
    if isinstance(track, Track):
        return track
    if track not in TRACKS:
        raise ValueError(f"unknown DOCX→PDF track {track!r}; known: {sorted(TRACKS)}")
    return TRACKS[track]


@dataclass(frozen=True)
class Fixture:
    """One pinned DOCX plus its Word-exported oracle PDF, keyed uniquely."""

    stem: str
    kind: str
    original_stem: str
    docx: Path
    oracle: Path
    oracle_sha256: str = ""
    legacy_stem: str = ""  # the pool-era name, the one results/ written before 2026-10-11 use


@dataclass(frozen=True)
class PinRow:
    kind: str
    stem: str
    docx: str  # relative to corpus/
    pdf: str  # relative to corpus/
    pdf_sha256: str
    original_stem: str = ""


def load_pin_rows(path: Path | None = None, *, track: Track | str | None = None) -> list[PinRow]:
    """The pin file's rows (``#`` comment lines skipped)."""
    path = path or resolve_track(track).fixture_list
    lines = [ln for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    return [
        PinRow(r["kind"], r["stem"], r["docx"], r["pdf"], r["pdf_sha256"], r.get("original_stem", ""))
        for r in csv.DictReader(lines, delimiter="\t")
    ]


def load_fixture_rows(path: Path | None = None, *, track: Track | str | None = None) -> list[tuple[str, str]]:
    """``(kind, stem)`` per pinned row."""
    return [(r.kind, r.stem) for r in load_pin_rows(path, track=track)]


def load_fixture_stems(path: Path | None = None, *, track: Track | str | None = None) -> list[str]:
    """Unique staging stems (``{kind}__{stem}``) from the pin file."""
    return [f"{kind}__{stem}" for kind, stem in load_fixture_rows(path, track=track)]


def load_fixtures(
    path: Path | None = None, *, track: Track | str | None = None, root: Path = CORPUS,
) -> list[Fixture]:
    """Each pinned row as its DOCX and Word oracle PDF under ``root`` (corpus/)."""
    return [
        Fixture(
            stem=f"{r.kind}__{r.stem}",
            kind=r.kind,
            original_stem=r.stem,
            docx=root / r.docx,
            oracle=root / r.pdf,
            oracle_sha256=r.pdf_sha256,
            legacy_stem=f"{r.kind}__{r.original_stem}" if r.original_stem else "",
        )
        for r in load_pin_rows(path, track=track)
    ]


def oracle_pdf_dirs(root: Path = CORPUS, *, track: Track | str | None = None) -> list[Path]:
    """The folders the track's Word-export PDFs live in."""
    return sorted({(root / r.pdf).parent for r in load_pin_rows(track=track)})


def verify_oracle_sha_manifest(
    path: Path | None = None, root: Path = CORPUS, *, track: Track | str | None = None,
) -> None:
    """Abort if any pinned oracle PDF is missing or has a different sha256 than its pin."""
    from neurotic_docx_bench.oracle_manifest import ManifestDrift, _sha256

    rows = load_pin_rows(path, track=track)
    missing = sorted(r.pdf for r in rows if not (root / r.pdf).is_file())
    changed = sorted(r.pdf for r in rows if (root / r.pdf).is_file() and _sha256(root / r.pdf) != r.pdf_sha256)
    drift = ManifestDrift(changed=changed, missing=missing, extra=[])
    if not drift.clean:
        hint = " (corpus files absent? uv run bench fixtures download)" if missing else ""
        raise RuntimeError(f"DOCX→PDF oracle PDF drift{hint}: {drift.summary()}")


def docx_features(docx: Path) -> set[str]:
    """Feature tags from package XML (not from the redline coverage map)."""
    tags: set[str] = set()
    with zipfile.ZipFile(docx) as zf:
        names = set(zf.namelist())
        blobs: list[str] = []
        if "word/document.xml" in names:
            blobs.append(zf.read("word/document.xml").decode("utf-8", "replace"))
        for name in names:
            if name.startswith("word/header") and name.endswith(".xml"):
                tags.add("header")
                blobs.append(zf.read(name).decode("utf-8", "replace"))
            elif name.startswith("word/footer") and name.endswith(".xml"):
                tags.add("footer")
                blobs.append(zf.read(name).decode("utf-8", "replace"))
        xml = "\n".join(blobs)
    if "<w:t" in xml or "</w:t>" in xml:
        tags.add("body_text")
    if "<w:tbl" in xml:
        tags.add("table")
    if "<w:numPr" in xml or "<w:ilvl" in xml:
        tags.add("numbering")
    if "<w:drawing" in xml or "<a:blip" in xml or "<w:pict" in xml or "<v:imagedata" in xml:
        tags.add("image")
    if "header" in tags or "footer" in tags:
        tags.add("header_or_footer")
    return tags


def feature_coverage(fixtures: Iterable[Fixture]) -> set[str]:
    """Union of :func:`docx_features` across ``fixtures``."""
    found: set[str] = set()
    for item in fixtures:
        found |= docx_features(item.docx)
    return found


def aggregate(scores: dict[str, float]) -> dict[str, float | int]:
    """Mean / median / min / max / n over finite per-document scores."""
    vals = [v for v in scores.values() if isinstance(v, (int, float)) and math.isfinite(v)]
    if not vals:
        return {"n": 0}
    return {
        "mean": round(statistics.mean(vals), 4),
        "median": round(statistics.median(vals), 4),
        "min": round(min(vals), 4),
        "max": round(max(vals), 4),
        "n": len(vals),
    }


def _overall_map(full: dict[str, pipeline.ScoreResult]) -> dict[str, float]:
    return {key: pipeline.overall_from_result(result) for key, result in full.items()}


def score_folder_pair(
    oracle_dir: Path,
    candidate_dir: Path,
    work_dir: Path,
    *,
    dpi: int = 144,
    jobs: int = 8,
    checkpoint: Path | None = None,
) -> dict[str, pipeline.ScoreResult]:
    """Score two PDF folders with the shipped plain-stem visual path."""
    return pipeline.score_folders_plain(
        oracle_dir, candidate_dir, work_dir, dpi=dpi, jobs=jobs, checkpoint=checkpoint,
    )


def docxodus_font_dir() -> Path:
    """Stage the metric faces once; tests can reset ``_DOCXODUS_FONT_DIR`` to None."""
    global _DOCXODUS_FONT_DIR
    with _DOCXODUS_FONT_LOCK:
        if _DOCXODUS_FONT_DIR is not None:
            return _DOCXODUS_FONT_DIR
        for source in DOCXODUS_FONT_SOURCES:
            faces = sorted(p for p in source.glob("*.ttf") if p.name.startswith(_METRIC_FONT_PREFIXES)) if source.is_dir() else []
            if not faces:
                continue
            DOCXODUS_FONT_STAGE.mkdir(parents=True, exist_ok=True)
            selected = {face.name for face in faces}
            for cached in DOCXODUS_FONT_STAGE.glob("*.ttf"):
                if not cached.name.startswith(".") and cached.name not in selected and (cached.is_file() or cached.is_symlink()):
                    cached.unlink(missing_ok=True)  # another process may have pruned it
            for face in faces:
                dest = DOCXODUS_FONT_STAGE / face.name
                if dest.is_file() and hashlib.sha256(dest.read_bytes()).digest() == hashlib.sha256(face.read_bytes()).digest():
                    continue
                tmp = dest.with_name(f".{face.name}.{os.getpid()}.{threading.get_ident()}.tmp")
                shutil.copyfile(face, tmp)
                os.replace(tmp, dest)
            _DOCXODUS_FONT_DIR = DOCXODUS_FONT_STAGE
            return _DOCXODUS_FONT_DIR
    raise FileNotFoundError(
        f"docxodus metric fonts not found in {', '.join(map(str, DOCXODUS_FONT_SOURCES))}",
    )


def convert_command(tool: str, src: Path, dest: Path, *, binary: Path) -> list[str]:
    """Argv for one vendor's own headless convert entry. No substitute pipelines."""
    if tool == "rdocx":
        return [str(binary), "convert", str(src), "--to", "pdf", "-o", str(dest)]
    if tool == "office2pdf":
        return [str(binary), str(src), "-o", str(dest)]
    if tool == "pdfitdown":
        return [str(binary), "-i", str(src), "-o", str(dest)]
    if tool == "doxx":
        # Upstream export formats are markdown/text/csv/json/ansi. Requesting PDF
        # is the honest convert attempt; a non-PDF result is a generate failure.
        return [str(binary), str(src), "--export", "pdf"]
    if tool == "jubarte":
        # Paint tracked changes the way Microsoft Word's Save as PDF does; deflate the
        # streams so a full-corpus pass does not fill the disk (same pixels).
        return [
            str(binary),
            "convert",
            str(src),
            "-o",
            str(dest),
            "--force",
            "--revisions",
            "word",
            "--compress",
        ]
    if tool == "libreoffice_convert_rust":
        return [str(binary), str(src), str(dest), "pdf"]
    if tool == "dxpdf":
        return [str(binary), str(src), "-o", str(dest)]
    if tool in ("docxide-pdf", "pymupdf-pro", "apryse"):
        return [str(binary), str(src), str(dest)]
    if tool == "genoffice":
        return [str(binary), "convert", str(src), "--to", "pdf", "--out", str(dest), "--force"]
    if tool == "docxodus":
        # Tracked changes and comments as Word's All Markup print draws them (the
        # oracle is Word's Save as PDF); its timeout is the same per-document budget.
        # Word draws revisions inline (formatting changes get no "Formatted:" balloon);
        # docxodus's default --markup-mode is mixed, which adds those balloons.
        return [
            str(binary), "convert", str(src), "--to", "pdf", "--output", str(dest),
            "--review-profile", "markup", "--markup-presentation", "word", "--markup-mode", "inline",
            "--comments", "margin", "--comment-column-placement", "balloons",
            "--timeout", str(int(CONVERT_TIMEOUT_S * 1000)),
            "--font-directory", str(docxodus_font_dir()),
        ]
    raise ValueError(f"unknown DOCX→PDF tool {tool!r}")


def resolve_tool_binary(tool: str, override: Path | None = None) -> Path:
    """Resolve a converter binary: ``override``, ``JUBARTE_BIN``, PATH, then ``~/.cargo/bin``."""
    if tool == "docxodus":
        docxodus_font_dir()
    if override is not None:
        return override
    env_bin = os.environ.get("JUBARTE_BIN") if tool == "jubarte" else None
    if env_bin:
        env_path = Path(env_bin).expanduser()
        if not env_path.is_file():
            raise FileNotFoundError(f"JUBARTE_BIN points to a missing file: {env_path}")
        return env_path
    if tool == "jubarte" and DEFAULT_CONVERTER.is_file():
        return DEFAULT_CONVERTER
    if tool == "pymupdf-pro" and PYMUPDF_PRO_CONVERTER.is_file():
        return PYMUPDF_PRO_CONVERTER
    if tool == "apryse" and APRYSE_CONVERTER.is_file():
        return APRYSE_CONVERTER
    if tool == "docxodus":
        if DOCXODUS_CONVERTER.is_file():
            return DOCXODUS_CONVERTER
        raise FileNotFoundError(
            f"docxodus converter not installed at {DOCXODUS_CONVERTER} "
            f"(cd {DOCXODUS_CONVERTER_DIR} && npm ci)",
        )
    names = _TOOL_BINARIES.get(tool, (tool,))
    for name in names:
        found = shutil.which(name)
        if found:
            return Path(found)
    cargo_bin = Path.home() / ".cargo" / "bin"
    for name in names:
        candidate = cargo_bin / name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(
        f"{tool} binary not found (looked for {', '.join(names)} on PATH and {cargo_bin})",
    )


def _is_pdf(path: Path) -> bool:
    return path.is_file() and path.stat().st_size > 0 and path.read_bytes()[:5] == b"%PDF-"


def _unreadable_pdf(path: Path) -> str | None:
    """Why a file with a PDF header is still no PDF to score (#89), or None when it opens with pages."""
    import pymupdf

    try:
        with pymupdf.open(path) as doc:
            if doc.page_count < 1:
                return "unreadable PDF: no pages"
            for page in range(doc.page_count):
                doc.load_page(page)
    except Exception as exc:  # any parser refusal is the converter's failure
        return f"unreadable PDF: {exc}"
    return None


def try_convert_fixture(
    tool: str,
    binary: Path,
    fixture: Fixture,
    dest_pdf: Path,
    *,
    resume: bool = False,
    timeout_s: float | None = CONVERT_TIMEOUT_S,
) -> dict[str, object] | None:
    """Run one convert. Return a generate-failure record, or None on a real PDF.

    Never raises for converter crashes, empty output, or non-PDF bytes.
    """
    dest_pdf.parent.mkdir(parents=True, exist_ok=True)
    if resume and _is_pdf(dest_pdf) and _unreadable_pdf(dest_pdf) is None:
        return None
    if dest_pdf.exists() or dest_pdf.is_symlink():
        dest_pdf.unlink()
    cmd = convert_command(tool, fixture.docx, dest_pdf, binary=binary)
    if tool == "docxodus" and timeout_s == CONVERT_TIMEOUT_S:
        timeout_s += 15  # let the converter's own timeout stop it cleanly
    try:
        proc = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout_s,
        )
    except FileNotFoundError as exc:
        return {
            "doc": fixture.stem,
            "stage": "generate",
            "error": f"converter not found: {exc}",
            "cmd": cmd,
        }
    except subprocess.TimeoutExpired as exc:
        dest_pdf.unlink(missing_ok=True)  # whatever it half-wrote is not this document's PDF
        return {
            "doc": fixture.stem,
            "stage": "generate",
            "error": f"timeout after {exc.timeout}s",
            "cmd": cmd,
        }
    stderr = (proc.stderr or proc.stdout or "").strip()
    if proc.returncode != 0 or not _is_pdf(dest_pdf):
        header = b""
        if dest_pdf.is_file():
            header = dest_pdf.read_bytes()[:5]
            dest_pdf.unlink(missing_ok=True)
        detail = stderr or f"exit {proc.returncode}"
        if header and header != b"%PDF-":
            detail = f"output is not a PDF ({header!r}); {detail}"
        elif not dest_pdf.is_file():
            detail = f"no PDF written; {detail}"
        return {
            "doc": fixture.stem,
            "stage": "generate",
            "error": detail,
            "cmd": cmd,
        }
    broken = _unreadable_pdf(dest_pdf)
    if broken is not None:
        dest_pdf.unlink(missing_ok=True)
        return {"doc": fixture.stem, "stage": "generate", "error": broken, "cmd": cmd}
    return None


def convert_fixture(converter: Path, fixture: Fixture, dest_pdf: Path) -> None:
    """Legacy jubarte-shaped convert; raises on failure."""
    fail = try_convert_fixture("jubarte", converter, fixture, dest_pdf, resume=False)
    if fail is not None:
        raise RuntimeError(f"converter failed for {fixture.stem}: {fail['error']}")


def try_convert_fixtures(
    tool: str,
    binary: Path,
    fixtures: list[Fixture],
    dest_dir: Path,
    *,
    resume: bool = True,
    workers: int = 1,
    timeout_s: float | None = CONVERT_TIMEOUT_S,
    seconds: dict[str, float] | None = None,
) -> list[dict[str, object]]:
    """Convert every fixture; never abort on a failure. Time only documents converted this run."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    total = len(fixtures)

    def one(item: Fixture) -> dict[str, object] | None:
        dest = dest_dir / f"{item.stem}.pdf"
        if resume and _is_pdf(dest) and _unreadable_pdf(dest) is None:
            return None
        start = time.perf_counter()
        fail = try_convert_fixture(
            tool,
            binary,
            item,
            dest,
            resume=False,
            timeout_s=timeout_s,
        )
        if seconds is not None:
            seconds[item.stem] = round(time.perf_counter() - start, 3)
        return fail

    failures: list[dict[str, object]] = []
    if workers <= 1 or total <= 1:
        for idx, item in enumerate(fixtures, 1):
            fail = one(item)
            if fail is not None:
                failures.append(fail)
            if idx == total or idx % 10 == 0:
                print(f"{tool} converted {idx}/{total} ({len(failures)} failures)", flush=True)
        return failures

    done = 0
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, item) for item in fixtures]
        for fut in as_completed(futures):
            fail = fut.result()
            if fail is not None:
                failures.append(fail)
            done += 1
            if done == total or done % 10 == 0:
                print(f"{tool} converted {done}/{total} ({len(failures)} failures)", flush=True)
    return failures


def link_or_copy(src: Path, target: Path) -> None:
    """Hardlink ``src`` onto ``target``, or copy the bytes when the link fails."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() or target.is_symlink():
        target.unlink()
    try:
        if _same_fs(src, target.parent):
            target.hardlink_to(src)
            return
    except OSError:
        pass
    _copy(src, target)


def stage_oracles(fixtures: list[Fixture], dest_dir: Path) -> Path:
    """Copy Word oracles into ``dest_dir`` under their unique staging stems."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    for item in fixtures:
        link_or_copy(item.oracle, dest_dir / f"{item.stem}.pdf")
    return dest_dir


def stage_candidates(fixtures: list[Fixture], sources: dict[str, Path], dest_dir: Path) -> list[dict[str, object]]:
    """Stage score-only PDFs under each fixture stem. Missing sources are failures."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    failures: list[dict[str, object]] = []
    for item in fixtures:
        src = sources.get(item.stem)
        if src is None or not src.is_file():
            (dest_dir / f"{item.stem}.pdf").unlink(missing_ok=True)  # a reused work dir's stale copy (#86)
            failures.append(
                {
                    "doc": item.stem,
                    "stage": "generate",
                    "error": "no PDF to score",
                    "cmd": [],
                },
            )
            continue
        link_or_copy(src, dest_dir / f"{item.stem}.pdf")
    return failures


def _same_fs(src: Path, dest_dir: Path) -> bool:
    try:
        return src.stat().st_dev == dest_dir.stat().st_dev
    except OSError:
        return False


def _copy(src: Path, dest: Path) -> None:
    dest.write_bytes(src.read_bytes())


def _version_from_cargo_install_list(binary_name: str) -> str | None:
    """Parse ``cargo install --list`` for the package owning ``binary_name``."""
    try:
        proc = subprocess.run(
            ["cargo", "install", "--list"],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    current: str | None = None
    for line in (proc.stdout or "").splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if not line.startswith(" ") and line.startswith(" ") is False:
            # Package header line: "<name> v<version>:"
            if stripped.endswith(":"):
                header = stripped[:-1]
                if " v" in header:
                    current = header
        if stripped == binary_name:
            return current
    return None


def tool_version(binary: Path | None) -> str | None:
    """Best-effort ``--version`` line for a converter binary."""
    if binary is None or not Path(binary).is_file():
        return None
    binary_name = Path(binary).name
    if binary_name == "docxodus" and Path(binary).parent.name == ".bin":
        return _docxodus_export_version(Path(binary).parent.parent)
    if Path(binary).resolve() == APRYSE_CONVERTER.resolve():
        # In-process: the shim's --version starts Python and loads PDFNet, which can run
        # past the 10 s probe on a loaded machine and leave the row without a version.
        from neurotic_docx_bench import apryse_gen

        return apryse_gen.version()
    try:
        proc = subprocess.run(
            [str(binary), "--version"],
            check=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode == 0:
        text = (proc.stdout or "").strip()
        if text:
            return text.splitlines()[0]
    return _version_from_cargo_root(Path(binary)) or _version_from_cargo_install_list(binary_name)


def _version_from_cargo_root(binary: Path) -> str | None:
    """``<name> <version>`` from the ``.crates2.json`` of the cargo install root the binary sits in
    (``cargo install --root R`` puts it in ``R/bin``); ``cargo install --list`` sees only the default root."""
    record = binary.parent.parent / ".crates2.json"
    try:
        installs = json.loads(record.read_text()).get("installs", {})
    except (OSError, ValueError, AttributeError):
        return None
    for key, info in installs.items():
        if binary.name in (info or {}).get("bins", []):
            parts = key.split()
            return " ".join(parts[:2]) if len(parts) >= 2 else None
    return None


def _docxodus_export_version(node_modules: Path) -> str | None:
    """The versions node actually loads next to the CLI, not the pin someone wrote down (#89)."""
    found = {}
    for pkg in ("@docxodus/export", "docxodus"):
        try:
            found[pkg] = json.loads((node_modules / pkg / "package.json").read_text(encoding="utf-8"))["version"]
        except (OSError, ValueError, KeyError):
            return None
    return f"@docxodus/export {found['@docxodus/export']} (docxodus {found['docxodus']})"


def _tool_report(
    tool: str,
    converter: Path | None,
    stems: list[str],
    scores: dict[str, float],
    failures: list[dict[str, object]],
    *,
    version: str | None = None,
    score_rows: Mapping[str, Mapping[str, object]] | None = None,
) -> dict:
    failed = {str(item["doc"]) for item in failures}
    per_doc: dict[str, float] = {}
    per_page: dict[str, list[float]] = {}
    rows = score_rows or {}
    for stem in stems:
        if stem in scores and stem not in failed:
            per_doc[stem] = scores[stem]
            pages = per_page_scores(rows.get(stem, {}))
            if pages:
                per_page[stem] = pages
        else:
            per_doc[stem] = 0.0
    vals = list(per_doc.values())
    return {
        "tool": tool,
        "converter": None if converter is None else str(converter),
        "version": version,
        "n_scored": len(scores),
        "itt_n": len(stems),
        "mean": round(statistics.mean(vals), 4) if vals else 0.0,
        "median": round(statistics.median(vals), 4) if vals else 0.0,
        "perfects": sum(1 for value in vals if value >= 100.0 - 1e-9),
        "failures": len(failed),
        "per_doc": per_doc,
        # One score per matched page, in document order (#144): a document the
        # tool never produced has no entry, and a page that was never scored
        # has no value.
        "per_page": per_page,
        **pipeline.page_metrics_summary({
            stem: row for stem, row in rows.items()
            if stem in scores and stem in per_doc and stem not in failed
        }),
        "generate_failures": failures,
        "aggregate": aggregate(scores),
    }


def _carry_conversion_record(tool_block: dict, source: Mapping[str, object]) -> None:
    """The conversion record of the run a score-only re-score replaces.

    A score-only run converts nothing: it has no converter, no conversion
    time and no vendor's reason for refusing a document.  The report it
    replaces has all three, and the release case shards read the per-document
    seconds from it, so they are carried over — the re-score adds the scores,
    it does not drop the conversion.

    The refusals are carried over only when they name the same documents the
    re-score found missing: otherwise the two runs are not about the same
    lane, and a refusal that no longer holds would be a lie.
    """
    if "converter" in source and tool_block.get("converter") is None:
        tool_block["converter"] = source["converter"]
    if "convert_seconds" in source and "convert_seconds" not in tool_block:
        tool_block["convert_seconds"] = source["convert_seconds"]
    failures = source.get("generate_failures")
    if isinstance(failures, list) and failures:
        missing = {str(item.get("doc")) for item in tool_block.get("generate_failures") or []}
        refused = {str(item.get("doc")) for item in failures if isinstance(item, Mapping)}
        if refused != missing:
            raise ValueError(
                "the conversion record names "
                f"{len(refused - missing)} document(s) the re-score did not find missing "
                f"and misses {len(missing - refused)}: it is not this lane's record",
            )
        tool_block["generate_failures"] = failures


def carry_conversion_record(report: dict, source: Mapping[str, object], tool: str) -> None:
    """Carry the conversion record of ``source`` into ``report`` for ``tool``.

    The lane must be the one the re-score measured: a record carried into
    another lane would be a lie.
    """
    source_tools = source.get("tools") or {}
    if tool not in source_tools:
        raise ValueError(f"no {tool!r} lane to carry the conversion record from")
    report_tools = report.get("tools") or {}
    if tool not in report_tools:
        raise ValueError(f"the report has no {tool!r} lane to carry the conversion record into")
    _carry_conversion_record(report_tools[tool], source_tools[tool])
    # The selection is the same one the conversion run made: its warnings stay.
    if "warnings" in source:
        report["warnings"] = source["warnings"]


def run_eval(
    json_out: Path,
    *,
    converter: Path | None = None,
    tools: Sequence[str] | None = None,
    jobs: int = 8,
    dpi: int = 144,
    work_dir: Path | None = None,
    limit: int | None = None,
    fixtures: list[Fixture] | None = None,
    resume: bool = True,
    convert_workers: int = 8,
    track: Track | str | None = None,
    check_pins: bool = True,
    score_only: bool = False,
    candidates: dict[str, Path] | None = None,
    warnings: Sequence[str] | None = None,
) -> dict:
    """Convert the pin list with each tool and score against Word oracles.

    Convert failures do not abort the rest of the set. Missing candidates are
    ITT-scored as 0. Returns the report dict and writes it to ``json_out``.

    ``check_pins`` is for the SHA-pinned Word sets. Corpus selections pass
    ``fixtures`` and ``check_pins=False``. ``score_only`` skips every converter
    and scores ``candidates`` (fixture stem to PDF) instead.

    A score-only re-score knows the scores, not the conversion:
    :func:`carry_conversion_record` puts the conversion record of the report it
    replaces back into it.
    """
    if fixtures is None:
        spec = resolve_track(track)
        items = load_fixtures(track=spec)
    else:
        spec = resolve_track(track) if check_pins else None
        items = list(fixtures)
    if tools is None:
        tools = ("jubarte",) if converter is not None else WORD_PDF_TOOLS
    if limit is not None:
        items = items[:limit]
    if not items:
        raise RuntimeError("no docx-to-pdf fixtures to evaluate")
    if check_pins:
        if spec is None:
            spec = resolve_track(track)
        verify_oracle_sha_manifest(track=spec)
        for item in items:
            oracle = item.oracle.resolve()
            allowed = {d.resolve() for d in oracle_pdf_dirs(track=spec)}
            if oracle.parent not in allowed:
                raise RuntimeError(f"oracle {oracle} is not in the pinned Word-export folders")

    root = work_dir if work_dir is not None else json_out.parent / "docx_to_pdf_work"
    oracle_dir = stage_oracles(items, root / "oracle")
    stems = [item.stem for item in items]
    track_name = spec.name if spec is not None else (track if isinstance(track, str) else "word")
    report: dict = {
        "track": track_name,
        "oracle": "microsoft_word",
        "generated_at": datetime.now(UTC).isoformat(),
        "scorer_backend": kernels.backend_id(),  # the process that scores, not a later reader
        "n": len(items),
        "stems": stems,
        "warnings": list(warnings or []),
        "tools": {},
    }
    if limit is not None:
        report["limit"] = limit  # the warnings predate the cut; itt_complete_listed refuses it (#86)

    for tool in tools:
        if score_only:
            print(f"scoring {tool} vs Word oracle ({len(items)} docs)", flush=True)
            cand_dir = root / tool / "candidate"
            failures = stage_candidates(items, candidates or {}, cand_dir)
            score_dir = root / tool / "score"
            cand_full = score_folder_pair(
                oracle_dir, cand_dir, score_dir, dpi=dpi, jobs=jobs,
                checkpoint=root / tool / "scores.checkpoint.jsonl",
            )
            cand_scores = _overall_map(cand_full)
            shutil.rmtree(score_dir, ignore_errors=True)
            report["tools"][tool] = _tool_report(
                tool, None, stems, cand_scores, failures, version=None, score_rows=cand_full,
            )
            continue
        print(f"converting with {tool} ({len(items)} docs)", flush=True)
        cand_full: dict[str, pipeline.ScoreResult] = {}
        try:
            binary: Path | None = resolve_tool_binary(tool, converter if len(list(tools)) == 1 else None)
        except FileNotFoundError as exc:
            binary = None
            gap: str | None = str(exc)  # our setup, not the vendor's output: never ranked (#89)
            seconds: dict[str, float] = {}
            failures: list[dict[str, object]] = [
                {
                    "doc": item.stem,
                    "stage": "generate",
                    "error": str(exc),
                    "cmd": [tool],
                }
                for item in items
            ]
            cand_dir = root / tool / "candidate"
            cand_dir.mkdir(parents=True, exist_ok=True)
            cand_scores: dict[str, float] = {}
        else:
            if len(list(tools)) == 1 and converter is not None:
                binary = converter
            gap = None
            seconds = {}
            cand_dir = root / tool / "candidate"
            failures = try_convert_fixtures(
                tool, binary, items, cand_dir, resume=resume, workers=convert_workers, seconds=seconds,
            )
            print(f"scoring {tool} vs Word oracle ({len(items)} docs)", flush=True)
            score_dir = root / tool / "score"
            cand_full = score_folder_pair(
                oracle_dir, cand_dir, score_dir, dpi=dpi, jobs=jobs,
                checkpoint=root / tool / "scores.checkpoint.jsonl",
            )
            cand_scores = _overall_map(cand_full)
            shutil.rmtree(score_dir, ignore_errors=True)

        report["tools"][tool] = _tool_report(
            tool,
            binary,
            stems,
            cand_scores,
            failures,
            version=tool_version(binary),
            score_rows=cand_full,
        )
        report["tools"][tool]["convert_seconds"] = dict(sorted(seconds.items()))
        if gap is not None:
            report["tools"][tool]["adapter_gap"] = gap

    json_out.parent.mkdir(parents=True, exist_ok=True)
    json_out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report


_DROPPED = re.compile(r"^no PDF to score for (?P<pdf>.+?); skipped$")


def itt_complete_listed(report: dict) -> tuple[dict, list[str]]:
    """``report`` with every listed document it dropped scored 0 under ITT (#69).

    Before the fix a listed score-only run left out a document whose conversion
    crashed and only warned ``no PDF to score for <word pdf>; skipped``. Those
    warnings name the dropped documents exactly; each comes back as a
    ``generate`` failure with 0 in ``per_doc``, and the summary is recomputed
    from the stored scores (nothing is scored again). Returns the completed
    copy and the stems added; a report with nothing to add comes back equal.
    """
    if not str(report.get("track") or "").endswith(":list"):
        raise ValueError(f"only a listed track drops documents it should keep; this one is {report.get('track')!r}")
    if report.get("limit") is not None:
        raise ValueError(f"the run kept only its first {report['limit']} documents (--limit); its warnings may "
                         "name documents it never took, so it cannot be completed")
    done = json.loads(json.dumps(report))
    stems = list(done.get("stems") or [])
    added = []
    for warning in done.get("warnings") or []:
        m = _DROPPED.match(str(warning))
        if m is None:
            continue
        pdf = Path(m["pdf"])
        stem = f"{pdf.parent.parent.name}__{pdf.stem}"
        if stem not in stems and stem not in added:
            added.append(stem)
    if not added:
        return done, []
    stems = sorted(stems + added) if stems == sorted(stems) else stems + added
    for tool, data in done["tools"].items():
        failures = list(data.get("generate_failures") or [])
        failed = {str(f["doc"]) for f in failures}
        scores = {s: v for s, v in (data.get("per_doc") or {}).items() if s not in failed}
        failures += [{"doc": s, "stage": "generate", "error": "no PDF to score", "cmd": []} for s in added]
        rebuilt = _tool_report(str(data.get("tool") or tool), None, stems, scores, failures,
                               version=data.get("version"), score_rows={
                                   s: {"ink_jaccard": row.get("jaccard"), "ssim": row.get("ssim"),
                                       "text_boundary": row.get("text_boundary")}
                                   for s, row in (data.get("page_metrics") or {}).items()
                               })
        # The per-page scores of the documents already scored survive (#144): the
        # completion adds the dropped documents, it does not restate the others.
        rebuilt["per_page"] = {**(data.get("per_page") or {}), **(rebuilt.get("per_page") or {})}
        rebuilt["converter"] = data.get("converter")
        done["tools"][tool] = data | rebuilt
    done["stems"] = stems
    done["n"] = len(stems)
    done["itt_completed"] = {
        "added": sorted(added),
        "rule": "listed documents the run dropped as 'no PDF to score … skipped' are failures scored 0 (#69)",
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    return done, added
