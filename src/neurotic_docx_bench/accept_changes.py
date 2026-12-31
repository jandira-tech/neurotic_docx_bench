"""Accept / reject tracked changes in DOCX files, on the XML tree of ``word/document.xml``.

Until #232 this wrapped docx-revisions, which resolves only ``w:ins``/``w:del`` that are direct
children of a paragraph python-docx yields. Revisions inside a hyperlink, a content control, a
smart tag, a simple field or a text box stayed in place, and a valid redline failed the reject check.

`bench accept <in_folder> --out <out_folder>` walks a folder of tracked-change DOCX and
writes an accepted (or rejected) copy of each, e.g. to turn the Word redline corpus into
its accepted form (comparable to corpus/word/accept_all/docx).
"""

from __future__ import annotations

import shutil
import zipfile
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

#: Every entry in a written DOCX gets this timestamp. python-docx's ``save()`` stamps the
#: wall clock into each zip entry, so accepting the same input twice produced byte-different
#: files with identical content. ``bench accept`` runs on every ``--generate``, which meant
#: 232 phantom modifications in ``git status`` after every run — noise that hides real
#: diffs. ``pdf_accepted_word`` is rendered from this corpus AND is pinned in
#: oracle_manifest.json, so the churn was one re-render away from tripping the oracle gate
#: exactly as ``pdf_source`` already did.
FIXED_ZIP_DATE_TIME = (2024, 1, 1, 0, 0, 0)


def _normalize_zip(path: Path) -> None:
    """Rewrite ``path``'s zip container so identical content yields identical bytes.

    Entry ORDER and payloads are preserved verbatim — only the per-entry timestamp and
    compression settings are normalized. Order matters: OPC expects ``[Content_Types].xml``
    first, and re-sorting a DOCX is a gratuitous risk for zero benefit.
    """
    with zipfile.ZipFile(path) as src:
        entries = [(info, src.read(info.filename)) for info in src.infolist()]

    tmp = path.with_name(path.name + ".norm")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as dst:
        for info, data in entries:
            entry = zipfile.ZipInfo(info.filename, date_time=FIXED_ZIP_DATE_TIME)
            entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = info.external_attr
            entry.create_system = info.create_system
            dst.writestr(entry, data)
    tmp.replace(path)


def _resolve_revisions(root, *, accept: bool) -> None:
    """Accept or reject every ``w:ins``/``w:del`` under ``root``, at any depth, in place.

    The dropped side goes with its whole content (a deletion nested in a rejected insertion
    goes with it); the kept side loses only its wrapper. Paragraph-glyph and table-row markers
    are empty elements, so either way only the marker goes and the text stays.

    LIMITATIONS: a *deleted* paragraph mark, fully accepted, should MERGE its paragraph with the
    next, and an inserted (deleted) table row should go on reject (accept); here only the marker is
    removed (docx-revisions left the row's marker in place; the row stayed either way). Moves
    (``w:moveFrom``/``w:moveTo``), formatting changes (``w:rPrChange``, ``w:pPrChange``) and the
    parts outside ``word/document.xml`` (headers, footers, notes, comments) are not resolved.
    """
    drop, keep = ("w:del", "w:ins") if accept else ("w:ins", "w:del")
    for el in list(root.iter(qn(drop))):
        el.getparent().remove(el)
    for el in list(root.iter(qn(keep))):
        if not accept:  # only text a deletion wraps comes back; a stray w:delText is no tracked change
            for deleted, live in (("w:delText", "w:t"), ("w:delInstrText", "w:instrText")):
                for text in list(el.iter(qn(deleted))):
                    text.tag = qn(live)
        parent = el.getparent()
        at = parent.index(el)
        for offset, child in enumerate(list(el)):
            parent.insert(at + offset, child)
        parent.remove(el)


@dataclass(frozen=True)
class ChangeResult:
    source: Path
    out: Path | None
    ok: bool
    error: str | None = None


def accept_all(in_path: Path | str, out_path: Path | str) -> Path:
    """Accept every tracked change in ``in_path``, saving to ``out_path``."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(in_path, out)
    doc = Document(str(out))
    _resolve_revisions(doc.element, accept=True)
    doc.save(str(out))
    _normalize_zip(out)
    return out


def reject_all(in_path: Path | str, out_path: Path | str) -> Path:
    """Reject every tracked change in ``in_path``, saving to ``out_path``."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(in_path, out)
    doc = Document(str(out))
    _resolve_revisions(doc.element, accept=False)
    doc.save(str(out))
    _normalize_zip(out)
    return out


def _process_one(args: tuple[Path, Path, bool]) -> ChangeResult:
    """Worker for process_folder — accept/reject a single DOCX (process-safe).

    Must be a module-level function so ProcessPoolExecutor can pickle it.
    """
    docx, out, reject = args
    if docx.name.startswith("~$"):  # skip Word lock/temp files
        return ChangeResult(source=docx, out=None, ok=False, error="skipped (lock file)")
    try:
        apply = reject_all if reject else accept_all
        apply(docx, out)
        return ChangeResult(source=docx, out=out, ok=True)
    except Exception as exc:
        return ChangeResult(source=docx, out=None, ok=False, error=str(exc))


def process_folder(
    in_dir: Path | str,
    out_dir: Path | str,
    *,
    reject: bool = False,
    jobs: int = 12,
) -> list[ChangeResult]:
    """Accept (or reject) tracked changes for every ``*.docx`` in ``in_dir`` → ``out_dir``.

    Uses a process pool (``jobs`` workers) because ``python-docx`` / lxml
    operations are CPU-bound and the GIL would serialize them under threads.
    """
    in_dir = Path(in_dir)
    out_dir = Path(out_dir)
    if not in_dir.is_dir():
        raise NotADirectoryError(f"input is not a directory: {in_dir}")
    out_dir.mkdir(parents=True, exist_ok=True)

    docs = sorted(
        d for d in in_dir.glob("*.docx") if not d.name.startswith("~$")
    )
    if not docs:
        return []

    tasks = [(docx, out_dir / docx.name, reject) for docx in docs]
    if jobs and jobs > 1 and len(tasks) > 1:
        with ProcessPoolExecutor(max_workers=jobs) as pool:
            return list(pool.map(_process_one, tasks))
    return [_process_one(t) for t in tasks]
