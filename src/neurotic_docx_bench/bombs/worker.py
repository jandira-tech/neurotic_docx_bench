"""Single-purpose subprocesses for the reference adapter and independent output checks."""

import hashlib
import json
import stat
import sys
from itertools import zip_longest
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZipFile

from lxml import etree

from .fixtures import CASES, W, document_xml, package, paragraph
from .hostile import MARKERS, REVISION, SENTINEL

NS = {"w": W}
MAX_FILE = 32 << 20
MAX_XML = 2 << 20
MAX_PAGES = 32
# A tool may legitimately keep a hostile case's bulk in its output, so these limits are wider. The verifier
# itself runs under the runner's guard (120 s, 4 GiB for hostile cases).
HOSTILE_FILE = 512 << 20
HOSTILE_XML = 1 << 30
HOSTILE_ENTRIES = 65535
TEXT_PAGES = 50


def read_document(path: Path) -> etree._Element:
    with ZipFile(path) as archive:
        entries = archive.infolist()
        names = {i.filename for i in entries}
        if len(entries) > 256 or len(names) != len(entries) or sum(i.file_size for i in entries) > MAX_FILE:
            raise ValueError("package exceeds verification policy")
        if not {"[Content_Types].xml", "_rels/.rels", "word/document.xml"} <= names:
            raise ValueError("missing required package parts")
        entry = archive.getinfo("word/document.xml")
        if entry.file_size > MAX_XML:
            raise ValueError("main document exceeds verification policy")
        if archive.testzip() is not None:
            raise ValueError("member CRC mismatch")
        xml = archive.read(entry)
    parser = etree.XMLParser(huge_tree=False, resolve_entities=False, load_dtd=False, no_network=True)
    root = etree.fromstring(xml, parser)
    if root.tag != f"{{{W}}}document" or root.getroottree().docinfo.doctype:
        raise ValueError("unexpected document root or doctype")
    return root


def sentences(root: etree._Element, *, accept: bool) -> list[str]:
    nodes = ".//w:t[not(ancestor::w:del)]" if accept else ".//w:t[not(ancestor::w:ins)]|.//w:delText"
    result = []
    for p in root.xpath("./w:body//w:p", namespaces=NS):
        value = "".join(t.text or "" for t in p.xpath(nodes, namespaces=NS))
        if value:
            result.append(value)
    return result


def markers(text: str) -> list[str]:
    return sorted(m for m in MARKERS if m in text)


def hostile_document(path: Path) -> dict:
    """Stream a redline's main story: paragraph texts in both views, revision counts and marker text."""
    with ZipFile(path) as archive:
        entries = archive.infolist()
        if len(entries) > HOSTILE_ENTRIES or "word/document.xml" not in {i.filename for i in entries}:
            raise ValueError("package exceeds verification policy or has no main document")
        if sum(1 for i in entries if i.filename == "word/document.xml") != 1:
            raise ValueError("duplicate main document in the output")
        entry = archive.getinfo("word/document.xml")
        if entry.file_size > HOSTILE_XML:
            raise ValueError("main document exceeds verification policy")
        with archive.open(entry) as raw:
            head = raw.read(4096)
        if b"<!DOCTYPE" in head:
            raise ValueError("output main document carries a DTD")
        accept, reject, found, counts = [], [], set(), {"ins": 0, "del": 0}
        with archive.open(entry) as xml:
            events = etree.iterparse(xml, events=("end",), huge_tree=True, resolve_entities=False, load_dtd=False,
                                     no_network=True, remove_comments=True)
            for _, el in events:
                local = etree.QName(el).localname if isinstance(el.tag, str) else ""
                if local in counts and el.tag.startswith(f"{{{W}}}"):
                    counts[local] += 1
                if el.tag != f"{{{W}}}p":
                    continue
                if el.xpath("ancestor::w:p", namespaces=NS):
                    continue  # a paragraph inside a text box: its outer paragraph reads it
                yes = "".join(t.text or "" for t in el.xpath(".//w:t[not(ancestor::w:del)]", namespaces=NS))
                no = "".join(t.text or "" for t in el.xpath(".//w:t[not(ancestor::w:ins)]|.//w:delText", namespaces=NS))
                found.update(markers(yes + no))
                if yes.strip():
                    accept.append(yes.strip())
                if no.strip():
                    reject.append(no.strip())
                el.clear(keep_tail=False)
                parent = el.getparent()
                while parent is not None and el.getprevious() is not None:
                    del parent[0]  # earlier siblings are finished; dropping them bounds memory on floods
    return dict(accept=accept, reject=reject, markers=sorted(found), **counts)


def verify_hostile(path: Path, op: str, base: str, revised: str) -> dict:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= HOSTILE_FILE:
        raise ValueError("expected a bounded regular output file")
    with path.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    result = {"sha256": sha, "bytes": info.st_size, "ok": False, "markers": []}
    try:
        if op == "convert":
            import pymupdf

            with pymupdf.open(path) as pdf:
                if not pdf.is_pdf or pdf.needs_pass or len(pdf) < 1:
                    raise ValueError("not an openable PDF with pages")
                result["pages"] = len(pdf)
                head = " ".join(" ".join(pdf[i].get_text() for i in range(min(8, len(pdf)))).split())
                text = head + " " + " ".join(pdf[i].get_text() for i in range(8, min(TEXT_PAGES, len(pdf))))
                result["markers"] = markers(text)
                if CASES[base].carries and SENTINEL not in head:
                    raise ValueError("sentinel missing from the first pages of the PDF")
        else:
            doc = hostile_document(path)
            result.update(markers=doc["markers"], ins=doc["ins"], **{"del": doc["del"]})
            hostile, control = (base, doc["accept"]) if revised == "C1" else (revised, doc["reject"])
            other = doc["reject"] if revised == "C1" else doc["accept"]
            if control != [REVISION]:
                raise ValueError(f"the C1 side of the redline reads {control[:3]!r}")
            if CASES[hostile].carries and SENTINEL not in other:
                raise ValueError("the hostile side lost its sentinel paragraph")
            if not (doc["ins"] and doc["del"]):
                raise ValueError("no tracked insertion and deletion")
        result["ok"] = True
    except Exception as exc:
        result["error"] = str(exc)[:1024]
    return result


def verify_output(path: Path, op: str, base: str, revised: str) -> dict:
    if CASES[base].hostile or (op == "redline" and CASES[revised].hostile):
        return verify_hostile(path, op, base, revised)
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or not 0 < info.st_size <= MAX_FILE:
        raise ValueError("expected a bounded regular output file")
    with path.open("rb") as f:
        sha = hashlib.file_digest(f, "sha256").hexdigest()
    result = {"sha256": sha, "bytes": info.st_size, "ok": False}
    try:
        if op == "convert":
            import pymupdf

            with pymupdf.open(path) as pdf:
                if not pdf.is_pdf or pdf.needs_pass or not 1 <= len(pdf) <= MAX_PAGES:
                    raise ValueError("PDF format, encryption or page limit")
                text = " ".join(" ".join(page.get_text() for page in pdf).split())
                if any(s not in text for s in CASES[base].sentences):
                    raise ValueError("expected paragraph text missing from PDF")
                result["pages"] = len(pdf)
        else:
            doc = read_document(path)
            for accept, expected in ((False, base), (True, revised)):
                if sentences(doc, accept=accept) != CASES[expected].sentences:
                    raise ValueError(f"revision text mismatch for {expected} (accept={accept})")
            counts = {tag: len(doc.xpath(f".//w:{tag}", namespaces=NS)) for tag in ("ins", "del")}
            if (base == revised and any(counts.values())) or (base != revised and not all(counts.values())):
                raise ValueError(f"unexpected revision markers {counts}")
            result.update(counts)
        result["ok"] = True
    except Exception as exc:
        result["error"] = str(exc)[:1024]
    return result


def reference_input(path: Path) -> list[str]:
    rows = sentences(read_document(path), accept=True)
    if len(rows) > 3:
        raise ValueError("INPUT_LIMIT: paragraph count exceeds 3")
    return rows


def tracked_paragraphs(original: list[str], modified: list[str]) -> str:
    """Mark the changed words and added/deleted paragraph marks in these controls."""
    paragraphs = []
    revision_id = 0
    for old, new in zip_longest(original, modified):
        if old == new:
            paragraphs.append(paragraph(old))
            continue
        old_words, new_words = (old or "").split(), (new or "").split()
        prefix = 0
        while prefix < min(len(old_words), len(new_words)) and old_words[prefix] == new_words[prefix]:
            prefix += 1
        tail = 0
        while tail < min(len(old_words), len(new_words)) - prefix and old_words[-tail-1] == new_words[-tail-1]:
            tail += 1
        runs = []
        if old is None or new is None:
            mark = "ins" if old is None else "del"
            runs.append(f'<w:pPr><w:rPr><w:{mark} w:id="{revision_id}" w:author="Control"/></w:rPr></w:pPr>')
            revision_id += 1
        if prefix:
            runs.append(f'<w:r><w:t xml:space="preserve">{escape(" ".join(old_words[:prefix]))} </w:t></w:r>')
        for tag, node, words in (("del", "delText", old_words), ("ins", "t", new_words)):
            changed = words[prefix:len(words)-tail]
            if changed:
                runs.append(f'<w:{tag} w:id="{revision_id}" w:author="Control"><w:r>'
                            f'<w:{node}>{escape(" ".join(changed))}</w:{node}></w:r></w:{tag}>')
                revision_id += 1
        if tail:
            runs.append(f'<w:r><w:t xml:space="preserve"> {escape(" ".join(old_words[-tail:]))}</w:t></w:r>')
        paragraphs.append(f'<w:p>{"".join(runs)}</w:p>')
    return "".join(paragraphs)


def reference(op: str, base: Path, revised: Path, output: Path) -> None:
    original = reference_input(base)
    if op == "convert":
        import pymupdf

        with pymupdf.open() as pdf:
            page = pdf.new_page()
            page.insert_text((72, 72), "\n".join(original))
            pdf.save(output)
        return
    modified = reference_input(revised)
    output.write_bytes(package(document_xml(tracked_paragraphs(original, modified))))


def main(args: list[str]) -> int:
    mode, op, *rest = args
    if mode == "verify":
        path, base, revised = rest
        try:
            result = verify_output(Path(path), op, base, revised)
        except Exception as exc:
            result = {"ok": False, "error": str(exc)[:1024]}
        print(json.dumps(result))
    elif mode == "reference":
        try:
            reference(op, *map(Path, rest))
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 2
    else:
        raise ValueError("unknown worker mode")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
