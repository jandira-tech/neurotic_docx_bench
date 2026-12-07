"""The "filled-out" fixture variant: the same 60 packages plus the ordinary parts almost every real .docx carries.

Some tools cannot open the bench's minimal package (no styles, no document relationships), so every case fails for
them before any attack is reached. For those lanes only, each case gets the parts it lacks: word/styles.xml,
word/settings.xml, word/fontTable.xml and word/_rels/document.xml.rels pointing at them.

This works on the raw ZIP records, never by re-zipping: every existing entry's local record (header, compressed
data, any lying sizes) is copied byte for byte, and its central record is copied with only its offset changed. The
two index parts that must list the new parts, [Content_Types].xml and an existing word/_rels/document.xml.rels, are
rewritten with the new entries added before their closing tag and the rest of their text unchanged. A part the case
already has (a hostile styles.xml, settings.xml, ...) is never added or replaced. A case whose container is itself
the attack (no end record, overlapping entries, a name that would need editing twice) is kept unchanged.
"""

import struct
import zlib

from .hostile import OFFICE, REL, W

DECL = b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
NS = f'xmlns:w="{W}"'
PARTS = {  # name -> (relationship type, content type, body)
    "word/styles.xml": (
        f"{OFFICE}/styles", "application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml",
        DECL + (f'<w:styles {NS}><w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Liberation Serif" '
                'w:hAnsi="Liberation Serif"/><w:sz w:val="24"/></w:rPr></w:rPrDefault><w:pPrDefault/></w:docDefaults>'
                '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/></w:style>'
                '<w:style w:type="character" w:default="1" w:styleId="DefaultParagraphFont">'
                '<w:name w:val="Default Paragraph Font"/></w:style></w:styles>').encode()),
    "word/settings.xml": (
        f"{OFFICE}/settings", "application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml",
        DECL + f'<w:settings {NS}><w:defaultTabStop w:val="720"/><w:compat/></w:settings>'.encode()),
    "word/fontTable.xml": (
        f"{OFFICE}/fontTable", "application/vnd.openxmlformats-officedocument.wordprocessingml.fontTable+xml",
        DECL + f'<w:fonts {NS}><w:font w:name="Liberation Serif"><w:family w:val="roman"/></w:font></w:fonts>'.encode()),
}
RELS = "word/_rels/document.xml.rels"
TYPES = "[Content_Types].xml"
EOCD, CEN, LOC = b"PK\x05\x06", b"PK\x01\x02", b"PK\x03\x04"


class Unchanged(Exception):
    """The container itself is the attack, or cannot be extended without touching it."""


def _entries(data: bytes) -> tuple[list[dict], bytes]:
    at = data.rfind(EOCD, max(0, len(data) - 65_557))
    if at < 0 or len(data) < at + 22:
        raise Unchanged("no end of central directory record")
    _, _, _, total, size, start, clen = struct.unpack("<HHHHIIH", data[at + 4:at + 22])
    comment = data[at + 22:at + 22 + clen]
    if start + size > at:
        raise Unchanged("central directory overlaps the end record")
    entries, pos = [], start
    for _ in range(total):
        if data[pos:pos + 4] != CEN:
            raise Unchanged("central directory record is not where it says")
        method = struct.unpack("<H", data[pos + 10:pos + 12])[0]
        csize = struct.unpack("<I", data[pos + 20:pos + 24])[0]
        nlen, xlen, klen = struct.unpack("<HHH", data[pos + 28:pos + 34])
        offset = struct.unpack("<I", data[pos + 42:pos + 46])[0]
        end = pos + 46 + nlen + xlen + klen
        entries.append({'name': data[pos + 46:pos + 46 + nlen].decode("utf-8", "replace"), 'central': data[pos:end],
                            'offset': offset, 'method': method, 'csize': csize})
        pos = end
    ordered = sorted(entries, key=lambda e: e["offset"])
    for this, nxt in zip(ordered, [*ordered[1:], None]):
        stop = nxt["offset"] if nxt else start
        if this["offset"] >= stop or data[this["offset"]:this["offset"] + 4] != LOC:
            raise Unchanged("entries overlap or do not start with a local record")
        nlen, xlen = struct.unpack("<HH", data[this["offset"] + 26:this["offset"] + 30])
        if this["offset"] + 30 + nlen + xlen + this["csize"] > stop:
            raise Unchanged("entry data runs into the next record")
        this["local"] = data[this["offset"]:stop]  # header, data and any descriptor, verbatim
    return entries, comment


def _records(name: str, body: bytes, offset: int) -> tuple[bytes, bytes]:
    packer = zlib.compressobj(6, zlib.DEFLATED, -15)
    raw = packer.compress(body) + packer.flush()
    crc, encoded = zlib.crc32(body), name.encode()
    common = struct.pack("<HHHHHIIIHH", 20, 0x800, 8, 0, 0x0021, crc, len(raw), len(body), len(encoded), 0)  # 1980-01-01
    local = LOC + common + encoded + raw
    central = CEN + struct.pack("<H", 0x031E) + common + struct.pack("<HHHII", 0, 0, 0, 0o100644 << 16, offset) + encoded
    return local, central


def _insert(text: bytes, closing: bytes, items: bytes) -> bytes:
    at = text.rfind(closing)
    if at < 0:
        raise Unchanged(f"no {closing.decode()} to extend")
    return text[:at] + items + text[at:]


def fill(data: bytes) -> tuple[bytes, dict]:
    """Return (package, record). The record lists added and extended parts, or why the case is unchanged."""
    try:
        entries, comment = _entries(data)
        names = [e["name"] for e in entries]
        add = [n for n in PARTS if n not in names]
        if not add:
            return data, {'variant': "unchanged", 'reason': "already carries every filled-out part"}
        for name in (TYPES, RELS):
            if names.count(name) > 1:
                raise Unchanged(f"{name} appears more than once")
        if TYPES not in names:
            raise Unchanged("no [Content_Types].xml to extend")
        by_name = {e["name"]: e for e in entries}

        def body(entry: dict) -> bytes:
            local = entry["local"]
            nlen, xlen = struct.unpack("<HH", local[26:30])
            raw = local[30 + nlen + xlen:30 + nlen + xlen + entry["csize"]]
            if entry["method"] == 0:
                return raw
            if entry["method"] != 8:
                raise Unchanged(f"{entry['name']} uses compression method {entry['method']}")
            inflater = zlib.decompressobj(-15)
            text = inflater.decompress(raw, 1 << 20)
            if inflater.unconsumed_tail:  # an index part over 1 MiB is an attack of its own: leave the case alone
                raise Unchanged(f"{entry['name']} inflates past 1 MiB")
            return text

        overrides = b"".join(f'<Override PartName="/{n}" ContentType="{PARTS[n][1]}"/>'.encode() for n in add)
        rels = b"".join(f'<Relationship Id="rIdNdbFill{i}" Type="{PARTS[n][0]}" Target="{n.split("/", 1)[1]}"/>'.encode()
                        for i, n in enumerate(add, 1))
        edited = {TYPES: _insert(body(by_name[TYPES]), b"</Types>", overrides)}
        if RELS in by_name:
            edited[RELS] = _insert(body(by_name[RELS]), b"</Relationships>", rels)
        else:
            edited[RELS] = DECL + f'<Relationships xmlns="{REL}">'.encode() + rels + b"</Relationships>"
        new_parts = {n: PARTS[n][2] for n in add}
        if RELS not in by_name:
            new_parts[RELS] = edited.pop(RELS)
        out, central = bytearray(), bytearray()
        for entry in entries:
            if entry["name"] in edited:
                local, cen = _records(entry["name"], edited[entry["name"]], len(out))
            else:
                local = entry["local"]
                cen = entry["central"][:42] + struct.pack("<I", len(out)) + entry["central"][46:]
            out += local
            central += cen
        for name, part in new_parts.items():
            local, cen = _records(name, part, len(out))
            out += local
            central += cen
        count = len(entries) + len(new_parts)
        start = len(out)
        out += central + EOCD + struct.pack("<HHHHIIH", 0, 0, count, count, len(central), start, len(comment)) + comment
        record = {'variant': "filled", 'added': sorted(new_parts), 'extended': sorted(edited)}
        return bytes(out), record
    except Unchanged as why:
        return data, {'variant': "unchanged", 'reason': str(why)}
    except (struct.error, zlib.error, UnicodeError) as exc:
        return data, {'variant': "unchanged", 'reason': f"unreadable container: {type(exc).__name__}"}


__all__ = ["PARTS", "fill"]
