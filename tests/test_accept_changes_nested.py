"""Tracked changes at any depth: Word and other tools write ``w:ins``/``w:del`` inside
hyperlinks, content controls, smart tags, simple fields and text boxes, not only as direct
children of ``w:p`` (issues #232 and #233). Each case holds one insertion and one deletion in the same
container; accept must read "keep new", reject must read "keep old"."""

from __future__ import annotations

import zipfile
from pathlib import Path

import docx
import pytest
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls

from neurotic_docx_bench import accept_changes
from neurotic_docx_bench.functional_lens import check_functional, extract_body_text

W = nsdecls("w")
INS = '<w:ins w:id="1" w:author="A"><w:r><w:t xml:space="preserve"> new</w:t></w:r></w:ins>'
DEL = '<w:del w:id="2" w:author="A"><w:r><w:delText xml:space="preserve"> old</w:delText></w:r></w:del>'
KEEP = "<w:r><w:t>keep</w:t></w:r>"

CONTAINERS = {
    "paragraph": f"<w:p {W}>{KEEP}{DEL}{INS}</w:p>",
    "hyperlink": f'<w:p {W}><w:hyperlink w:anchor="x">{KEEP}{DEL}{INS}</w:hyperlink></w:p>',
    "inline_sdt": f"<w:p {W}><w:sdt><w:sdtContent>{KEEP}{DEL}{INS}</w:sdtContent></w:sdt></w:p>",
    "block_sdt": f"<w:sdt {W}><w:sdtContent><w:p>{KEEP}{DEL}{INS}</w:p></w:sdtContent></w:sdt>",
    "smart_tag": f'<w:p {W}><w:smartTag w:element="e">{KEEP}{DEL}{INS}</w:smartTag></w:p>',
    "simple_field": f'<w:p {W}><w:fldSimple w:instr="REF x">{KEEP}{DEL}{INS}</w:fldSimple></w:p>',
    "text_box": (
        f'<w:p {W}><w:r><w:pict xmlns:v="urn:schemas-microsoft-com:vml"><v:shape><v:textbox><w:txbxContent>'
        f"<w:p>{KEEP}{DEL}{INS}</w:p></w:txbxContent></v:textbox></v:shape></w:pict></w:r></w:p>"
    ),
    "hyperlink_inserted_whole": (
        f'<w:p {W}>{KEEP}{DEL}<w:ins w:id="1" w:author="A"><w:hyperlink w:anchor="x">'
        '<w:r><w:t xml:space="preserve"> new</w:t></w:r></w:hyperlink></w:ins></w:p>'
    ),
    "hyperlink_in_sdt": (
        f'<w:p {W}><w:sdt><w:sdtContent><w:hyperlink w:anchor="x">{KEEP}{DEL}{INS}</w:hyperlink>'
        "</w:sdtContent></w:sdt></w:p>"
    ),
    "ins_around_sdt": (
        f'<w:p {W}>{KEEP}{DEL}<w:ins w:id="1" w:author="A"><w:sdt><w:sdtContent>'
        '<w:r><w:t xml:space="preserve"> new</w:t></w:r></w:sdtContent></w:sdt></w:ins></w:p>'
    ),
    "table_cell_sdt": (
        f"<w:tbl {W}><w:tblPr/><w:tblGrid><w:gridCol/></w:tblGrid><w:tr><w:tc><w:sdt><w:sdtContent>"
        f"<w:p>{KEEP}{DEL}{INS}</w:p></w:sdtContent></w:sdt><w:p/></w:tc></w:tr></w:tbl>"
    ),
}


def _write(path: Path, *blocks: str) -> Path:
    doc = docx.Document()
    sect = doc.element.body.sectPr
    for block in blocks:
        sect.addprevious(parse_xml(block))
    doc.save(str(path))
    return path


def _document_xml(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        return z.read("word/document.xml").decode("utf-8")


@pytest.mark.parametrize("name", CONTAINERS)
def test_revisions_resolve_at_any_depth(tmp_path, name):
    src = _write(tmp_path / "redline.docx", CONTAINERS[name])
    accepted = accept_changes.accept_all(src, tmp_path / "accepted.docx")
    rejected = accept_changes.reject_all(src, tmp_path / "rejected.docx")
    assert extract_body_text(accepted) == ["keep new"]
    assert extract_body_text(rejected) == ["keep old"]
    for out in (accepted, rejected):
        xml = _document_xml(out)
        assert not any(t in xml for t in ("<w:ins ", "<w:del ", "<w:delText"))


def test_deletion_inside_an_insertion_goes_with_it_on_reject(tmp_path):
    nested = (
        f'<w:p {W}>{KEEP}<w:ins w:id="1" w:author="A"><w:r><w:t xml:space="preserve"> new</w:t></w:r>'
        '<w:del w:id="2" w:author="B"><w:r><w:delText xml:space="preserve"> gone</w:delText></w:r></w:del>'
        "</w:ins></w:p>"
    )
    src = _write(tmp_path / "redline.docx", nested)
    assert extract_body_text(accept_changes.accept_all(src, tmp_path / "a.docx")) == ["keep new"]
    assert extract_body_text(accept_changes.reject_all(src, tmp_path / "r.docx")) == ["keep"]


def test_deleted_field_instruction_in_a_hyperlink_is_live_again_on_reject(tmp_path):
    field = (
        f'<w:p {W}><w:hyperlink w:anchor="x">{KEEP}<w:del w:id="1" w:author="A"><w:r>'
        '<w:delInstrText xml:space="preserve"> REF y </w:delInstrText></w:r></w:del></w:hyperlink></w:p>'
    )
    src = _write(tmp_path / "redline.docx", field)
    rejected = _document_xml(accept_changes.reject_all(src, tmp_path / "r.docx"))
    assert '<w:instrText xml:space="preserve"> REF y </w:instrText>' in rejected
    assert "delInstrText" not in rejected
    assert "nstrText" not in _document_xml(accept_changes.accept_all(src, tmp_path / "a.docx"))


def test_reject_leaves_deleted_text_inside_a_move(tmp_path):
    """Moves are not resolved, so ``w:delText`` inside ``w:moveFrom`` is not restored on reject."""
    moved = (
        '<w:moveFrom w:id="5" w:author="A"><w:r>'
        '<w:delText xml:space="preserve"> old</w:delText></w:r></w:moveFrom>'
    )
    src = _write(tmp_path / "redline.docx", f"<w:p {W}>{KEEP}{moved}{INS}</w:p>")
    rejected = accept_changes.reject_all(src, tmp_path / "r.docx")
    xml = _document_xml(rejected)
    assert "<w:delText" in xml
    assert extract_body_text(rejected) == ["keep"]


def test_reject_leaves_deleted_text_that_no_deletion_wraps(tmp_path):
    """``w:delText`` outside ``w:del`` is no tracked deletion, so rejecting must not bring it back."""
    stray = '<w:r><w:delText xml:space="preserve"> old</w:delText></w:r>'
    base = _write(tmp_path / "base.docx", f"<w:p {W}><w:r><w:t>keep old</w:t></w:r></w:p>")
    next_ = _write(tmp_path / "next.docx", f"<w:p {W}><w:r><w:t>keep new</w:t></w:r></w:p>")
    src = _write(tmp_path / "redline.docx", f"<w:p {W}>{KEEP}{stray}{INS}</w:p>")
    assert extract_body_text(accept_changes.reject_all(src, tmp_path / "r.docx")) == ["keep"]
    v = check_functional(src, base, next_, tmp_path)
    assert (v.accept_ok, v.reject_ok) == (True, False)


def test_known_limit_paragraph_and_row_marks_are_stripped_and_text_stays(tmp_path):
    """Pins the documented limit: Word would join the paragraph and drop the row on reject."""
    marked = (
        f'<w:p {W}><w:pPr><w:rPr><w:ins w:id="3" w:author="A"/></w:rPr></w:pPr>{KEEP}</w:p>',
        (
            f"<w:tbl {W}><w:tblPr/><w:tblGrid><w:gridCol/></w:tblGrid><w:tr><w:trPr>"
            f'<w:ins w:id="4" w:author="A"/></w:trPr><w:tc><w:p>{KEEP}</w:p></w:tc></w:tr></w:tbl>'
        ),
    )
    src = _write(tmp_path / "redline.docx", *marked)
    for apply in (accept_changes.accept_all, accept_changes.reject_all):
        out = apply(src, tmp_path / "out.docx")
        assert extract_body_text(out) == ["keep", "keep"]
        assert "<w:ins" not in _document_xml(out)


def test_lens_passes_a_valid_redline_inside_a_hyperlink(tmp_path):
    base = _write(tmp_path / "base.docx", f"<w:p {W}><w:r><w:t>keep old</w:t></w:r></w:p>")
    next_ = _write(tmp_path / "next.docx", f"<w:p {W}><w:r><w:t>keep new</w:t></w:r></w:p>")
    good = _write(tmp_path / "good.docx", CONTAINERS["hyperlink"])
    v = check_functional(good, base, next_, tmp_path)
    assert (v.accept_ok, v.reject_ok, v.error) == (True, True, None)
    # still discriminating: a redline of the wrong text inside a link fails both checks
    bad = _write(tmp_path / "bad.docx", CONTAINERS["hyperlink"].replace("keep", "kept"))
    v = check_functional(bad, base, next_, tmp_path)
    assert (v.accept_ok, v.reject_ok) == (False, False)
