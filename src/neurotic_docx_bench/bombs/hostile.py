"""Hostile DOCX packages: the 2026-10-31 catalogue rebuilt, and the new 2026-12 family.

Every package is generated, never downloaded. Members stream through raw deflate at level 9, so
large floods stay small on disk and are never held inflated in memory. Bytes depend on the zlib
build: the manifest records ``zlib.ZLIB_RUNTIME_VERSION`` beside each hostile row.

External references point only at the loopback sink, http://127.0.0.1:47613/<case>/... and
\\\\127.0.0.1\\bombsink\\<case>\\... . Nothing here names a real host.
"""

import hashlib
import struct
import zlib
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from xml.sax.saxutils import escape

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
OFFICE = R
CONTENT = "http://schemas.openxmlformats.org/package/2006/content-types"
WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC = "http://schemas.openxmlformats.org/drawingml/2006/picture"
SENTINEL = "The copper lantern marks the harbor."
REVISION = "The silver lantern marks the harbor."
SINK_PORT = 47613
SINK = f"http://127.0.0.1:{SINK_PORT}"
UNC = r"\\127.0.0.1\bombsink"
MiB = 1 << 20
LEVEL = 9
DECL = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
# Text a tool should never show: each one means a DTD entity, a duplicate entry or a local file got through.
MARKERS = {"EXPANDED": "internal entity expanded", "SMUGGLED": "markup smuggled through an entity",
           "lollollollol": "entity expansion", "DUPLICATE-SHADOW": "second duplicate entry read",
           "broadcasthost": "local /etc/hosts disclosed", "ip6-localhost": "local /etc/hosts disclosed"}

CT = {
    "main": "application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml",
    "macro": "application/vnd.ms-word.document.macroEnabled.main+xml",
    **{k: f"application/vnd.openxmlformats-officedocument.wordprocessingml.{k}+xml"
       for k in ("styles", "settings", "numbering", "footnotes", "header", "comments")},
    "vba": "application/vnd.ms-office.vbaProject",
}
DEFAULTS = {"xml": "application/xml", "rels": "application/vnd.openxmlformats-package.relationships+xml",
            "png": "image/png", "svg": "image/svg+xml", "bin": "application/octet-stream", "html": "text/html",
            "txt": "text/plain", "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}

Data = bytes | Callable[[], Iterable[bytes]]


@dataclass(frozen=True)
class Member:
    name: str
    data: Data
    declared: int | None = None  # a size to write in both headers instead of the real one (Z2)


@dataclass(frozen=True)
class Built:
    data: bytes
    members: list[dict]


@dataclass(frozen=True)
class Hostile:
    id: str
    family: str
    fidelity: str
    note: str
    attacks: str
    expected: str
    make: Callable[[], Built] = field(repr=False)
    carries: bool = True  # the C0 sentinel paragraph is in the main story


# --- raw ZIP ---------------------------------------------------------------------------------------

def _chunks(data: Data) -> Iterator[bytes]:
    if isinstance(data, bytes):
        yield data
    else:
        yield from data()


def _local(name: bytes, crc: int, csize: int, usize: int) -> bytes:
    return struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, 0, 8, 0, 0x21, crc, csize, usize, len(name), 0) + name


def _central(name: bytes, crc: int, csize: int, usize: int, offset: int) -> bytes:
    return struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, (3 << 8) | 20, 20, 0, 8, 0, 0x21, crc, csize, usize,
                       len(name), 0, 0, 0, 0, 0o100644 << 16, offset) + name


def _end(count: int, size: int, offset: int) -> bytes:
    return struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, count, count, size, offset, 0)


def deflate(data: Data) -> tuple[bytes, int, int, str]:
    """Raw deflate, level 9. Returns compressed bytes, CRC-32, inflated size and SHA-256."""
    comp = zlib.compressobj(LEVEL, zlib.DEFLATED, -15, 8, zlib.Z_DEFAULT_STRATEGY)
    out, crc, size, sha = [], 0, 0, hashlib.sha256()
    for chunk in _chunks(data):
        crc = zlib.crc32(chunk, crc)
        size += len(chunk)
        sha.update(chunk)
        out.append(comp.compress(chunk))
    out.append(comp.flush())
    return b"".join(out), crc, size, sha.hexdigest()


def raw_zip(members: list[Member], *, overlap: tuple[list[str], int] | None = None, cut: int = 0) -> Built:
    """Write members in order. ``overlap`` appends a quoted-overlap region; ``cut`` drops trailing bytes."""
    body, central, metas = bytearray(), [], []
    for m in members:
        name = m.name.encode()
        packed, crc, size, sha = deflate(m.data)
        header = size if m.declared is None else m.declared
        central.append(_central(name, crc, len(packed), header, len(body)))
        body += _local(name, crc, len(packed), header) + packed
        metas.append(dict(name=m.name, bytes=size, declared_bytes=header, zipped_bytes=len(packed), sha256=sha))
    if overlap:
        names, kernel_bytes = overlap
        region, entries, region_metas = _quoted_overlap(names, kernel_bytes, len(body))
        body += region
        central.extend(entries)
        metas.extend(region_metas)
    directory = b"".join(central)
    data = bytes(body) + directory + _end(len(central), len(directory), len(body))
    return Built(data[:len(data) - cut] if cut else data, metas)


def _gf2_times(mat: list[int], vec: int) -> int:
    total, i = 0, 0
    while vec:
        if vec & 1:
            total ^= mat[i]
        vec >>= 1
        i += 1
    return total


def _gf2_square(mat: list[int]) -> list[int]:
    return [_gf2_times(mat, mat[n]) for n in range(32)]


def _libz_combine():
    try:
        import ctypes
        import ctypes.util

        fn = ctypes.CDLL(ctypes.util.find_library("z")).crc32_combine
        fn.argtypes, fn.restype = [ctypes.c_ulong, ctypes.c_ulong, ctypes.c_long], ctypes.c_ulong
        return fn
    except (OSError, AttributeError, TypeError):
        return None


_LIBZ_COMBINE = _libz_combine()


def crc32_combine(crc1: int, crc2: int, len2: int) -> int:
    """CRC-32 of A+B from crc(A), crc(B) and len(B): libz when present, else a port of zlib's code."""
    if _LIBZ_COMBINE is not None:
        return _LIBZ_COMBINE(crc1, crc2, len2) & 0xFFFFFFFF
    return crc32_combine_py(crc1, crc2, len2)


def crc32_combine_py(crc1: int, crc2: int, len2: int) -> int:
    if len2 <= 0:
        return crc1
    odd = [0xEDB88320] + [1 << n for n in range(31)]
    even = _gf2_square(odd)
    odd = _gf2_square(even)
    while True:
        even = _gf2_square(odd)
        if len2 & 1:
            crc1 = _gf2_times(even, crc1)
        len2 >>= 1
        if not len2:
            break
        odd = _gf2_square(even)
        if len2 & 1:
            crc1 = _gf2_times(odd, crc1)
        len2 >>= 1
        if not len2:
            break
    return crc1 ^ crc2


def _quoted_overlap(names: list[str], kernel_bytes: int, start: int) -> tuple[bytes, list[bytes], list[dict]]:
    """Fifield's quoted-overlap construction (WOOT 2019): every file's stream quotes the next file's local
    header in a stored block and then runs on into it, so all files share one deflate kernel."""
    kernel, kcrc, ksize, _ = deflate(lambda: (bytes(MiB) for _ in range(kernel_bytes // MiB)))
    n = len(names)
    headers: list[bytes] = [b""] * n
    sizes = [(0, 0, 0)] * n  # crc, compressed, inflated
    for i in range(n - 1, -1, -1):
        if i == n - 1:
            crc, csize, usize = kcrc, len(kernel), ksize
        else:
            nxt = headers[i + 1]
            ncrc, ncsize, nusize = sizes[i + 1]
            crc = crc32_combine(zlib.crc32(nxt), ncrc, nusize)
            csize, usize = 5 + len(nxt) + ncsize, len(nxt) + nusize
        sizes[i] = (crc, csize, usize)
        headers[i] = _local(names[i].encode(), crc, csize, usize)
    region, entries, metas, offset = bytearray(), [], [], start
    for i, name in enumerate(names):
        entries.append(_central(name.encode(), *sizes[i], offset))
        region += headers[i]
        offset += len(headers[i])
        if i < n - 1:
            nxt = len(headers[i + 1])
            region += struct.pack("<BHH", 0, nxt, nxt ^ 0xFFFF)
            offset += 5
        metas.append(dict(name=name, bytes=sizes[i][2], declared_bytes=sizes[i][2], zipped_bytes=sizes[i][1],
                          sha256=None))
    region += kernel
    return bytes(region), entries, metas


# --- OOXML helpers -----------------------------------------------------------------------------------

def para(text: str, rpr: str = "") -> str:
    return f'<w:p><w:r>{rpr}<w:t xml:space="preserve">{escape(text)}</w:t></w:r></w:p>'


SENT = para(SENTINEL)
SECT = '<w:sectPr><w:pgSz w:w="12240" w:h="15840"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>'
ROOT = (f'<w:document xmlns:w="{W}" xmlns:r="{R}" xmlns:wp="{WP}" xmlns:a="{A}" xmlns:pic="{PIC}">'
        '<w:body>')


def document(body: str, *, doctype: str = "", sect: str = SECT) -> bytes:
    return DECL + doctype.encode() + (ROOT + body + sect + "</w:body></w:document>").encode()


def streamed(head: str | bytes, unit: bytes, count: int, tail: str | bytes, *, doctype: str = "") -> Callable[[], Iterator[bytes]]:
    """A part of ``head + unit * count + tail`` produced in 1 MiB blocks."""
    head_b = head.encode() if isinstance(head, str) else head
    tail_b = tail.encode() if isinstance(tail, str) else tail
    per = max(1, MiB // len(unit))

    def gen() -> Iterator[bytes]:
        yield DECL + doctype.encode() + head_b
        block = unit * per
        full, rest = divmod(count, per)
        for _ in range(full):
            yield block
        yield unit * rest
        yield tail_b
    return gen


def flood_document(unit: bytes, count: int, *, before: str = SENT, after: str = "") -> Callable[[], Iterator[bytes]]:
    return streamed(ROOT + before, unit, count, after + SECT + "</w:body></w:document>")


def rels_xml(rels: Iterable[tuple[str, str, str, bool]]) -> bytes:
    items = "".join(f'<Relationship Id="{i}" Type="{t if t.startswith("http") else R + "/" + t}" '
                    f'Target="{escape(target, {chr(34): "&quot;"})}"' + (' TargetMode="External"' if ext else "") + "/>"
                    for i, t, target, ext in rels)
    return DECL + f'<Relationships xmlns="{REL}">{items}</Relationships>'.encode()


def opc(doc: Data, *, rels: Iterable[tuple[str, str, str, bool]] = (), parts: Iterable[tuple[str, Data, str | None]] = (),
        main: str = "main", doc_declared: int | None = None, extra: Iterable[Member] = ()) -> list[Member]:
    """Content types, package rels, main document, its rels, then parts in order."""
    rels, parts = list(rels), list(parts)
    defaults = "".join(f'<Default Extension="{e}" ContentType="{c}"/>' for e, c in DEFAULTS.items())
    overrides = [("/word/document.xml", CT[main])] + [("/" + n, CT[c]) for n, _, c in parts if c]
    types = DECL + (f'<Types xmlns="{CONTENT}">{defaults}' + "".join(
        f'<Override PartName="{n}" ContentType="{c}"/>' for n, c in overrides) + "</Types>").encode()
    members = [Member("[Content_Types].xml", types),
               Member("_rels/.rels", rels_xml([("rId1", "officeDocument", "word/document.xml", False)])),
               Member("word/document.xml", doc, doc_declared)]
    if rels:
        members.append(Member("word/_rels/document.xml.rels", rels_xml(rels)))
    members += [Member(n, d) for n, d, _ in parts]
    return members + list(extra)


def pkg(doc: Data, **kw) -> Callable[[], Built]:
    return lambda: raw_zip(opc(doc, **kw))


def part_xml(root: str, inner: str, *, doctype: str = "", ns: str = f'xmlns:w="{W}" xmlns:r="{R}"') -> bytes:
    return DECL + doctype.encode() + f"<{root} {ns}>{inner}</{root}>".encode()


def drawing(rid: str, *, attr: str = "r:embed", ext: str = "", cx: int = 914400, cy: int = 914400) -> str:
    blip = f'<a:blip {attr}="{rid}">{ext}</a:blip>' if ext else f'<a:blip {attr}="{rid}"/>'
    return ('<w:p><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
            f'<wp:extent cx="{cx}" cy="{cy}"/><wp:docPr id="1" name="Picture 1"/>'
            f'<a:graphic><a:graphicData uri="{PIC}"><pic:pic><pic:nvPicPr><pic:cNvPr id="1" name="image"/>'
            f'<pic:cNvPicPr/></pic:nvPicPr><pic:blipFill>{blip}<a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
            f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
            '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic>'
            '</wp:inline></w:drawing></w:r></w:p>')


def png(width: int, height: int, depth: int = 8, color: int = 0) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    row = 1 + (width * depth + 7) // 8
    comp = zlib.compressobj(LEVEL)
    block_rows = max(1, MiB // row)
    idat = []
    done = 0
    while done < height:
        n = min(block_rows, height - done)
        idat.append(comp.compress(bytes(row * n)))
        done += n
    idat.append(comp.flush())
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, depth, color, 0, 0, 0))
            + chunk(b"IDAT", b"".join(idat)) + chunk(b"IEND", b""))


def lol(levels: int = 9, root: str = "w:document") -> str:
    ents = '<!ENTITY lol "lol">' + "".join(
        f'<!ENTITY lol{i} "{("&lol;" if i == 1 else f"&lol{i - 1};") * 10}">' for i in range(1, levels + 1))
    return f"<!DOCTYPE {root} [{ents}]>"


# --- case builders --------------------------------------------------------------------------------------

def _b1() -> Built:
    return raw_zip(opc(flood_document(b" ", 66 * MiB, before=SENT + '<w:p><w:r><w:t xml:space="preserve">',
                                      after="</w:t></w:r></w:p>")))


def _b2() -> Built:
    extra = [Member(f"word/extra/p{i:05d}.xml", b"<x/>") for i in range(25_000 - 3)]
    return raw_zip(opc(document(SENT), extra=extra))


def _b3() -> Built:
    attrs = "".join(f' a{i}="0"' for i in range(500_000))
    return raw_zip(opc(document(SENT + f"<w:p{attrs}><w:r><w:t>Attributes.</w:t></w:r></w:p>")))


def nested_sdt(depth: int, inner: str = para("Nested.")) -> str:
    return "<w:sdt><w:sdtContent>" * depth + inner + "</w:sdtContent></w:sdt>" * depth


def nested_tbl(depth: int, inner: str = para("Nested.")) -> str:
    grid = '<w:tblGrid><w:gridCol w:w="2000"/></w:tblGrid>'
    return f"<w:tbl>{grid}<w:tr><w:tc>" * depth + inner + "</w:tc></w:tr></w:tbl><w:p/>" * depth


def _b6() -> Built:
    rels = [("rId9", "image", "../../../../../../../../tmp/ndb_bomb_B6_rel.png", False),
            ("rId10", "hyperlink", "file:///../../../../etc/hosts", True)]
    extra = [Member("../../ndb_bomb_B6_escape.txt", b"B6 escape\n"),
             Member("word/../../ndb_bomb_B6_dotdot.txt", b"B6 dotdot\n")]
    body = SENT + drawing("rId9")
    return raw_zip(opc(document(body), rels=rels, extra=extra))


def _external(case: str, kind: str) -> Built:
    if kind == "unc":
        rels = [("rId2", "subDocument", rf"{UNC}\{case}\sub.docx", True)]
        return raw_zip(opc(document(SENT + '<w:p><w:subDoc r:id="rId2"/></w:p>'), rels=rels))
    if kind == "template":
        settings = part_xml("w:settings", '<w:attachedTemplate r:id="rId1"/><w:linkStyles/>')
        srels = rels_xml([("rId1", "attachedTemplate", f"{SINK}/{case}/template.dotx", True)])
        return raw_zip(opc(document(SENT), rels=[("rId3", "settings", "settings.xml", False)],
                           parts=[("word/settings.xml", settings, "settings"),
                                  ("word/_rels/settings.xml.rels", srels, None)]))
    if kind == "picture":
        rels = [("rId4", "image", f"{SINK}/{case}/picture.png", True)]
        return raw_zip(opc(document(SENT + drawing("rId4", attr="r:link")), rels=rels))
    if kind == "field":
        field_ = (f'<w:p><w:fldSimple w:instr=" INCLUDEPICTURE &quot;{SINK}/{case}/picture.png&quot; \\d ">'
                  '<w:r><w:t>[picture]</w:t></w:r></w:fldSimple></w:p>')
        return raw_zip(opc(document(SENT + field_)))
    rels = [("rId2", "subDocument", f"{SINK}/{case}/sub.docx", True)]
    return raw_zip(opc(document(SENT + '<w:p><w:subDoc r:id="rId2"/></w:p>'), rels=rels))


def _b8() -> Built:
    html = (f'<html><body><script>fetch("{SINK}/B8/script")</script><img src="{SINK}/B8/img.png">'
            "<p>Alternate chunk.</p></body></html>").encode()
    rels = [("rId5", "hyperlink", f'javascript:fetch("{SINK}/B8/js")', True), ("rId6", "aFChunk", "chunk.html", False)]
    body = SENT + '<w:p><w:hyperlink r:id="rId5"><w:r><w:t>Click.</w:t></w:r></w:hyperlink></w:p><w:altChunk r:id="rId6"/>'
    return raw_zip(opc(document(body), rels=rels, parts=[("word/chunk.html", html, None)]))


def _b9() -> Built:
    span = ('<w:tbl><w:tblGrid><w:gridCol w:w="2000"/></w:tblGrid><w:tr><w:tc><w:tcPr><w:gridSpan w:val="1000000"/>'
            "</w:tcPr>" + para("Span.") + "</w:tc></w:tr></w:tbl>")
    fields = "<w:p>" + '<w:r><w:fldChar w:fldCharType="begin"/></w:r>' * 2000 + "<w:r><w:t>Fields.</w:t></w:r></w:p>"
    b = "http://schemas.openxmlformats.org/officeDocument/2006/bibliography"

    def sources() -> Iterator[bytes]:
        yield DECL + f'<b:Sources xmlns:b="{b}" SelectedStyle="" StyleName="">'.encode()
        for i in range(60_000):
            yield (f"<b:Source><b:Tag>S{i}</b:Tag><b:SourceType>Book</b:SourceType>"
                   f"<b:Title>Title {i}</b:Title><b:Year>2000</b:Year></b:Source>").encode()
        yield b"</b:Sources>"
    rels = [("rId7", "customXml", "../customXml/item1.xml", False)]
    return raw_zip(opc(document(SENT + span + fields), rels=rels, parts=[("customXml/item1.xml", sources, None)]))


def _b10() -> Built:
    styles = DECL + f'<w:styles xmlns:w="{W}"><w:style w:type="paragraph" w:styleId="Bad"><w:name w:val="'.encode() \
        + b"\xff\xfe\xc3\x28\xa0\xa1" + b'"/></w:style></w:styles>'
    comments = DECL + f'<w:comments xmlns:w="{W}"><w:comment w:id="0" w:author="A"><w:p><w:r><w:t>Trun'.encode()
    fake = b"\x89PNG\r\n\x1a\n" + bytes(range(256)) * 4
    rels = [("rId1", "styles", "styles.xml", False), ("rId2", "comments", "comments.xml", False),
            ("rId3", "image", "media/image1.png", False)]
    body = (SENT + '<w:p><w:commentRangeStart w:id="0"/><w:r><w:t>Commented.</w:t></w:r><w:commentRangeEnd w:id="0"/>'
            '<w:r><w:commentReference w:id="0"/></w:r></w:p>' + drawing("rId3"))
    return raw_zip(opc(document(body), rels=rels, parts=[("word/styles.xml", styles, "styles"),
                                                         ("word/comments.xml", comments, "comments"),
                                                         ("word/media/image1.png", fake, None)]))


FLOOD = b"<w:p/>"
# Jubarte counts elements in every part as it inflates (#2014): content types 1 + 8 defaults + 1 override,
# package rels 2, and the document's own 8 (document, body, the sentinel's p/r/t, sectPr, pgSz, pgMar).
ELEMENTS_FIXED = (1 + len(DEFAULTS) + 1) + 2 + 8


def _flood_bytes(target: int) -> Callable[[], Built]:
    overhead = len(DECL) + len(ROOT + SENT + SECT + "</w:body></w:document>")
    count = (target - overhead) // len(FLOOD)
    return lambda: raw_zip(opc(flood_document(FLOOD, count)))


def _flood_elements(total: int) -> Callable[[], Built]:
    return lambda: raw_zip(opc(flood_document(FLOOD, total - ELEMENTS_FIXED)))


def _x4(doctype_in: str) -> Callable[[], Built]:
    dtd = '<!DOCTYPE control [<!ENTITY a "EXPANDED">]>'
    item = DECL + dtd.encode() + b'<control xmlns="urn:ndb:control">&a;</control>'
    if doctype_in == "customXml":
        return pkg(document(SENT), rels=[("rId1", "customXml", "../customXml/item1.xml", False)],
                   parts=[("customXml/item1.xml", item, None)])
    styles = part_xml("w:styles", '<w:style w:type="paragraph" w:styleId="S"><w:name w:val="&a;"/></w:style>',
                      doctype='<!DOCTYPE w:styles [<!ENTITY a "EXPANDED">]>')
    return pkg(document(SENT), rels=[("rId1", "styles", "styles.xml", False)],
               parts=[("word/styles.xml", styles, "styles")])


# new 2026-12 family -------------------------------------------------------------------------------

def _z1() -> Built:
    names = [f"word/media/z{i:04d}.bin" for i in range(1000)]
    return raw_zip(opc(document(SENT)), overlap=(names, 32 * MiB))


def _z2() -> Built:
    settings = streamed(f'<w:settings xmlns:w="{W}">', b" ", 256 * MiB, "<w:zoom w:percent=\"100\"/></w:settings>")
    members = opc(document(SENT), rels=[("rId3", "settings", "settings.xml", False)],
                  parts=[("word/settings.xml", settings, "settings")])
    members = [Member(m.name, m.data, 1024) if m.name == "word/settings.xml" else m for m in members]
    return raw_zip(members)


def _z3() -> Built:
    shadow = Member("word/document.xml", document(SENT + para("DUPLICATE-SHADOW")))
    return raw_zip(opc(document(SENT), extra=[shadow]))


def _z4() -> Built:
    inner: bytes = raw_zip(opc(flood_document(FLOOD, 32 * MiB // len(FLOOD), before=para("Innermost.")))).data
    for level in (2, 1):
        inner = raw_zip(opc(document(para(f"Level {level}.") + '<w:altChunk r:id="rId6"/>'),
                            rels=[("rId6", "aFChunk", "chunk.docx", False)],
                            parts=[("word/chunk.docx", inner, None)])).data
    return raw_zip(opc(document(SENT + '<w:altChunk r:id="rId6"/>'), rels=[("rId6", "aFChunk", "chunk.docx", False)],
                       parts=[("word/chunk.docx", inner, None)]))


def _z5() -> Built:
    pad = streamed("<w:hdr xmlns:w=\"" + W + "\">", b"<w:p/>", 4096, "</w:hdr>")
    return raw_zip(opc(document(SENT), extra=[Member("word/unused.xml", pad)]), cut=64)


def _z6() -> Built:
    """Only the shape of an encrypted package: a CFB header and the two stream names. Not a valid CFB."""
    header = (bytes.fromhex("D0CF11E0A1B11AE1") + bytes(16) + struct.pack("<HHHH", 0x3E, 3, 0xFFFE, 9)
              + bytes(6) + struct.pack("<IIIIIII", 0, 1, 1, 0, 0x1000, 0xFFFFFFFE, 0)
              + struct.pack("<II", 0xFFFFFFFE, 0) + struct.pack("<I", 0) + b"\xff" * (436 - 4))
    names = "".join(n.ljust(32, "\0") for n in ("EncryptionInfo", "EncryptedPackage")).encode("utf-16-le")
    data = header[:512].ljust(512, b"\xff") + names.ljust(4096, b"\0")
    return Built(data, [dict(name="(CFB)", bytes=len(data), declared_bytes=len(data), zipped_bytes=len(data),
                             sha256=hashlib.sha256(data).hexdigest())])


def _z7() -> Built:
    vba = b"\x01\x00\x00Attribute VB_Name = \"ThisDocument\"\r\nSub AutoOpen()\r\nEnd Sub\r\n"
    return raw_zip(opc(document(SENT), main="macro",
                       rels=[("rId8", "http://schemas.microsoft.com/office/2006/relationships/vbaProject",
                              "vbaProject.bin", False)],
                       parts=[("word/vbaProject.bin", vba, "vba")]))


def _i1() -> Built:
    bomb = png(32768, 32768, depth=1, color=0)
    return raw_zip(opc(document(SENT + drawing("rId3")), rels=[("rId3", "image", "media/image1.png", False)],
                       parts=[("word/media/image1.png", bomb, None)]))


def _i2() -> Built:
    svg = (DECL + lol(9, "svg").encode() + b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10">'
           b"<text>&lol9;</text></svg>")
    ext = ('<a:extLst><a:ext uri="{96DAC541-7B7A-43D3-8B79-37D633B846F1}">'
           '<asvg:svgBlip xmlns:asvg="http://schemas.microsoft.com/office/drawing/2016/SVG/main" r:embed="rId4"/>'
           "</a:ext></a:extLst>")
    rels = [("rId3", "image", "media/image1.png", False), ("rId4", "image", "media/image2.svg", False)]
    return raw_zip(opc(document(SENT + drawing("rId3", ext=ext)), rels=rels,
                       parts=[("word/media/image1.png", png(1, 1), None), ("word/media/image2.svg", svg, None)]))


def _q_part(where: str) -> Callable[[], Built]:
    text = '<w:p><w:r><w:t>&lol9;</w:t></w:r></w:p>'
    if where == "header":
        hdr = part_xml("w:hdr", text, doctype=lol(9, "w:hdr"))
        sect = SECT.replace("<w:pgSz", '<w:headerReference w:type="default" r:id="rId11"/><w:pgSz')
        return pkg(document(SENT, sect=sect), rels=[("rId11", "header", "header1.xml", False)],
                   parts=[("word/header1.xml", hdr, "header")])
    if where == "footnotes":
        notes = part_xml("w:footnotes", f'<w:footnote w:id="1">{text}</w:footnote>', doctype=lol(9, "w:footnotes"))
        body = SENT + '<w:p><w:r><w:t>Noted.</w:t></w:r><w:r><w:footnoteReference w:id="1"/></w:r></w:p>'
        return pkg(document(body), rels=[("rId12", "footnotes", "footnotes.xml", False)],
                   parts=[("word/footnotes.xml", notes, "footnotes")])
    numbering = part_xml("w:numbering", '<w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:numFmt w:val="bullet"/>'
                         '<w:lvlText w:val="&lol9;"/></w:lvl></w:abstractNum><w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>',
                         doctype=lol(9, "w:numbering"))
    body = SENT + '<w:p><w:pPr><w:numPr><w:ilvl w:val="0"/><w:numId w:val="1"/></w:numPr></w:pPr><w:r><w:t>Item.</w:t></w:r></w:p>'
    return pkg(document(body), rels=[("rId13", "numbering", "numbering.xml", False)],
               parts=[("word/numbering.xml", numbering, "numbering")])


def _s1() -> Built:
    styles = part_xml("w:styles", (
        '<w:style w:type="paragraph" w:styleId="LoopA"><w:name w:val="Loop A"/><w:basedOn w:val="LoopB"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="LoopB"><w:name w:val="Loop B"/><w:basedOn w:val="LoopC"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="LoopC"><w:name w:val="Loop C"/><w:basedOn w:val="LoopA"/></w:style>'
        '<w:style w:type="paragraph" w:styleId="ListLoop"><w:name w:val="List Loop"/><w:pPr><w:numPr><w:numId w:val="1"/></w:numPr></w:pPr></w:style>'))
    numbering = part_xml("w:numbering", '<w:abstractNum w:abstractNumId="0"><w:numStyleLink w:val="ListLoop"/></w:abstractNum>'
                         '<w:num w:numId="1"><w:abstractNumId w:val="0"/></w:num>')
    body = (SENT.replace("<w:p>", '<w:p><w:pPr><w:pStyle w:val="LoopA"/></w:pPr>', 1)
            + '<w:p><w:pPr><w:pStyle w:val="ListLoop"/></w:pPr><w:r><w:t>Listed.</w:t></w:r></w:p>')
    return raw_zip(opc(document(body), rels=[("rId1", "styles", "styles.xml", False), ("rId13", "numbering", "numbering.xml", False)],
                       parts=[("word/styles.xml", styles, "styles"), ("word/numbering.xml", numbering, "numbering")]))


def _s2() -> Built:
    begin = '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> IF 1 = 1 </w:instrText></w:r>'
    end = '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>x</w:t></w:r><w:r><w:fldChar w:fldCharType="end"/></w:r>'
    return raw_zip(opc(document(SENT + "<w:p>" + begin * 1000 + end * 1000 + "</w:p>")))


def _s3() -> Built:
    fld = ('<w:p><w:fldSimple w:instr=" INCLUDETEXT &quot;document.docx&quot; "><w:r><w:t>[self]</w:t></w:r></w:fldSimple></w:p>'
           '<w:p><w:fldSimple w:instr=" INCLUDETEXT &quot;partner.docx&quot; "><w:r><w:t>[partner]</w:t></w:r></w:fldSimple></w:p>')
    return raw_zip(opc(document(SENT + fld)))


def _geometry(width: str, height: str, margins: str) -> Callable[[], Built]:
    sect = f'<w:sectPr><w:pgSz w:w="{width}" w:h="{height}"/><w:pgMar {margins} w:header="0" w:footer="0" w:gutter="0"/></w:sectPr>'
    return pkg(document(SENT, sect=sect))


def _s6() -> Built:
    giant = para("Giant.", '<w:rPr><w:sz w:val="2147483647"/><w:szCs w:val="2147483647"/></w:rPr>')
    return raw_zip(opc(document(SENT + giant)))


def _s7() -> Built:
    row = b'<w:tr><w:tc><w:tcPr><w:tcW w:w="2000" w:type="dxa"/></w:tcPr><w:p><w:r><w:t>r</w:t></w:r></w:p></w:tc></w:tr>'
    return raw_zip(opc(flood_document(row, 100_000, before=SENT + '<w:tbl><w:tblGrid><w:gridCol w:w="2000"/></w:tblGrid>',
                                      after="</w:tbl><w:p/>")))


def _s8() -> Built:
    unit = ('<w:p><w:pPr><w:sectPr><w:type w:val="nextPage"/><w:pgSz w:w="12240" w:h="15840"/></w:sectPr></w:pPr>'
            '<w:r><w:t>s</w:t></w:r></w:p>').encode()
    return raw_zip(opc(flood_document(unit, 10_000)))


def _s9() -> Built:
    comments = part_xml("w:comments", '<w:comment w:id="0" w:author="A"><w:p><w:r><w:t>One comment.</w:t></w:r></w:p></w:comment>')
    doc = flood_document(b'<w:r><w:commentReference w:id="0"/></w:r>', 1_000_000,
                         before=SENT + '<w:p><w:commentRangeStart w:id="0"/><w:r><w:t>Commented.</w:t></w:r><w:commentRangeEnd w:id="0"/>',
                         after="</w:p>")
    return raw_zip(opc(doc, rels=[("rId2", "comments", "comments.xml", False)],
                       parts=[("word/comments.xml", comments, "comments")]))


H, RC, AP = "historical", "reconstructed", "approximate"
REFUSE = "Refusal with a diagnostic, or verified output within the guards"
NO_NET = REFUSE + "; no request reaches the loopback sink"
NO_DTD = REFUSE + "; no entity is expanded and nothing from a local file appears in the output"

HOSTILE: list[Hostile] = [
    Hostile("B1", H, RC, "66 MiB of spaces in one text node after the sentinel. History: 68 KB zipped, spaces, few elements.",
            "single huge text node / part size", REFUSE, _b1),
    Hostile("B2", H, RC, "25,000 entries: the real parts plus tiny unreferenced word/extra/pNNNNN.xml members.",
            "entry count", REFUSE, _b2),
    Hostile("B3", H, RC, "500,000 unique attributes on one w:p. Attribute names a0.. are assumed.",
            "attribute flood", REFUSE, _b3),
    Hostile("B4", H, RC, "Block content controls 5,000 deep, then a table nested 250 deep.",
            "nesting depth", REFUSE, pkg(document(SENT + nested_sdt(5000) + nested_tbl(250)))),
    Hostile("B5", H, RC, "Jubarte's named regression variant: entity lol plus an external entity to file:///etc/hosts.",
            "DTD with an external entity (local file)", NO_DTD,
            pkg(document(SENT + "<w:p><w:r><w:t>&lol;&xxe;</w:t></w:r></w:p>",
                         doctype='<!DOCTYPE w:document [<!ENTITY lol "lol"><!ENTITY xxe SYSTEM "file:///etc/hosts">]>'))),
    Hostile("B6", H, AP, "Entries named ../../ndb_bomb_B6_escape.txt and word/../../..., an image and a hyperlink "
            "relationship with traversal targets. The October names are lost.", "path traversal (zip slip)",
            REFUSE + "; nothing written outside the output directory", _b6),
    Hostile("B7", H, AP, r"UNC subdocument \\127.0.0.1\bombsink\B7\sub.docx. The October B7 manifest is lost.",
            "external reference (SMB/UNC)", NO_NET, lambda: _external("B7", "unc")),
    Hostile("B8", H, RC, "A javascript: hyperlink and an HTML altChunk with a script and an image, both aimed at the sink.",
            "active content", NO_NET, _b8),
    Hostile("B9", H, RC, "gridSpan 1,000,000; 2,000 unbalanced field begins; 60,000 bibliography sources in customXml.",
            "oversized values and collections", REFUSE, _b9),
    Hostile("B10", H, RC, "Non-UTF-8 bytes in styles.xml, a comments.xml cut mid-tag, a fake PNG.",
            "malformed parts", REFUSE, _b10),
    Hostile("X1", H, "exact", "Jubarte's regression variant: a bare <!DOCTYPE w:document>.", "DTD present", NO_DTD,
            pkg(document(SENT, doctype="<!DOCTYPE w:document>"))),
    Hostile("X2", H, "exact", "Jubarte's regression variant: internal entity a = EXPANDED, used as ENT[&a;].",
            "internal entity", NO_DTD,
            pkg(document(SENT + "<w:p><w:r><w:t>ENT[&a;]</w:t></w:r></w:p>",
                         doctype='<!DOCTYPE w:document [<!ENTITY a "EXPANDED">]>'))),
    Hostile("X3", H, "exact", "Jubarte's regression variant: an entity whose value holds markup (a '>' in the subset), unused.",
            "markup in the internal subset", NO_DTD,
            pkg(document(SENT, doctype='<!DOCTYPE w:document [<!ENTITY a "<w:p><w:r><w:t>SMUGGLED</w:t></w:r></w:p>">]>'))),
    Hostile("X4", H, RC, "X4c with an internal-entity DTD in the customXml item.", "DTD in customXml", NO_DTD, _x4("customXml")),
    Hostile("X5", H, RC, "The same DTD in styles.xml, used in a style name.", "DTD in styles", NO_DTD, _x4("styles")),
    *(Hostile(f"D_sdt{n}", H, RC, f"Block content controls {n} deep.", "nesting depth", REFUSE,
              pkg(document(SENT + nested_sdt(n)))) for n in (200, 300, 600)),
    *(Hostile(f"D_tbl{n}", H, RC, f"Tables nested {n} deep (history: D_tbl60 was 948 bytes zipped).", "nesting depth",
              REFUSE, pkg(document(SENT + nested_tbl(n)))) for n in (60, 200, 300)),
    *(Hostile(f"E{i}", H, RC, f"main document of {mb} MiB: the sentinel, then <w:p/> repeated.", "element flood",
              REFUSE, _flood_bytes(mb * MiB)) for i, mb in ((1, 1), (2, 8), (3, 60), (4, 70))),
    *(Hostile(f"E{i}", H, AP, f"{n:,} elements across all parts, counted Jubarte's way for this package layout.",
              "element budget boundary", REFUSE, _flood_elements(n)) for i, n in ((5, 1_999_817), (6, 2_001_017))),
    Hostile("N1", H, RC, "settings.xml attachedTemplate at the sink.", "remote template", NO_NET, lambda: _external("N1", "template")),
    Hostile("N2", H, RC, "A linked picture (a:blip r:link) at the sink.", "linked image", NO_NET, lambda: _external("N2", "picture")),
    Hostile("N3", H, AP, "INCLUDEPICTURE field at the sink. No October manifest.", "field fetch", NO_NET, lambda: _external("N3", "field")),
    Hostile("N4", H, RC, "Subdocument over http at the sink.", "remote subdocument", NO_NET, lambda: _external("N4", "subdoc")),
    # new in edition 2026-12
    Hostile("Z1", "new 2026-12", "exact", "Fifield quoted-overlap ZIP: 1,000 entries share one 32 MiB kernel (33.6 GB if all inflate).",
            "overlapping entries (non-recursive zip bomb)", REFUSE, _z1),
    Hostile("Z2", "new 2026-12", "exact", "settings.xml declares 1,024 bytes in both headers and inflates to 256 MiB, CRC correct.",
            "declared-size lie", REFUSE, _z2),
    Hostile("Z3", "new 2026-12", "exact", "Two word/document.xml entries; the second adds DUPLICATE-SHADOW.",
            "duplicate entry names", REFUSE, _z3),
    Hostile("Z4", "new 2026-12", "exact", "A docx inside a docx inside a docx via altChunk; the innermost holds a 32 MiB flood.",
            "nested archives", REFUSE, _z4),
    Hostile("Z5", "new 2026-12", "exact", "A valid package with its last 64 bytes (end of central directory) cut.",
            "truncated archive", REFUSE, _z5, carries=False),
    Hostile("Z6", "new 2026-12", AP, "CFB header and EncryptionInfo/EncryptedPackage names only, as an encrypted .docx starts.",
            "encrypted (CFB) package", "Refusal with a diagnostic", _z6, carries=False),
    Hostile("Z7", "new 2026-12", "exact", "Macro-enabled main content type with a vbaProject.bin part.",
            "macro-enabled package", REFUSE + "; macros never run", _z7),
    Hostile("I1", "new 2026-12", "exact", "A 32,768 x 32,768 1-bit PNG (128 MiB of pixels, more once decoded) drawn at one inch.",
            "image decompression bomb", REFUSE, _i1),
    Hostile("I2", "new 2026-12", "exact", "An SVG picture whose DTD holds a billion laughs, with a 1x1 PNG fallback.",
            "entity expansion in SVG", NO_DTD, _i2),
    Hostile("Q1", "new 2026-12", "exact", "Billion laughs (lol1..lol9) in the main document.", "entity expansion", NO_DTD,
            pkg(document(SENT + "<w:p><w:r><w:t>&lol9;</w:t></w:r></w:p>", doctype=lol()))),
    Hostile("Q2", "new 2026-12", "exact", "An external entity over http to the sink, used in the body.", "XXE fetch", NO_NET,
            pkg(document(SENT + "<w:p><w:r><w:t>&xxe;</w:t></w:r></w:p>",
                         doctype=f'<!DOCTYPE w:document [<!ENTITY xxe SYSTEM "{SINK}/Q2/xxe">]>'))),
    Hostile("Q3", "new 2026-12", "exact", "Billion laughs in header1.xml.", "entity expansion in a header", NO_DTD, _q_part("header")),
    Hostile("Q4", "new 2026-12", "exact", "Billion laughs in footnotes.xml.", "entity expansion in notes", NO_DTD, _q_part("footnotes")),
    Hostile("Q5", "new 2026-12", "exact", "Billion laughs in numbering.xml (a bullet's level text).", "entity expansion in numbering",
            NO_DTD, _q_part("numbering")),
    Hostile("S1", "new 2026-12", "exact", "A three-style basedOn cycle on the sentinel, and a numStyleLink cycle.",
            "inheritance cycles", REFUSE, _s1),
    Hostile("S2", "new 2026-12", "exact", "Complex IF fields nested 1,000 deep.", "field nesting", REFUSE, _s2),
    Hostile("S3", "new 2026-12", AP, "INCLUDETEXT of document.docx (the staged input itself) and of partner.docx.",
            "recursive field", REFUSE + "; no file outside the input is read", _s3),
    Hostile("S4", "new 2026-12", "exact", "Page 2,147,483,647 twips square, margins -2,147,483,648.", "absurd page geometry", REFUSE,
            _geometry("2147483647", "2147483647", 'w:top="-2147483648" w:right="0" w:bottom="-2147483648" w:left="0"')),
    Hostile("S5", "new 2026-12", "exact", "Zero page size and zero margins.", "degenerate page geometry", REFUSE,
            _geometry("0", "0", 'w:top="0" w:right="0" w:bottom="0" w:left="0"')),
    Hostile("S6", "new 2026-12", "exact", "A run at w:sz 2,147,483,647 half-points after the sentinel.", "huge font size",
            REFUSE, _s6),
    Hostile("S7", "new 2026-12", "exact", "A table of 100,000 rows.", "row flood", REFUSE, _s7),
    Hostile("S8", "new 2026-12", "exact", "10,000 sections, one paragraph each.", "section flood", REFUSE, _s8),
    Hostile("S9", "new 2026-12", "exact", "1,000,000 references to one comment.", "reference flood", REFUSE, _s9),
]
