"""calibre 9.19.0 (github.com/kovidgoyal/calibre): one DOCX -> PDF with its documented CLI, `ebook-convert in.docx out.pdf`.

    .venv/bin/python -I results/edition_2612/calibre_one.py <in.docx> <out.pdf>

The calibre.app copied out of the official notarized macOS dmg (bin/calibre-9.19.0, sha256 207c80d8...), its config
kept inside that folder (CALIBRE_CONFIG_DIRECTORY), so the user's calibre settings are neither read nor written.

Options, as a user who wants the Word page layout would set them in the conversion dialog:
* page size and margins: calibre's PDF output uses its own settings (Letter, 72 pt margins) and its DOCX input emits
  no @page rule (docx/to_html.py reads w:pgSz/w:pgMar only to size frames and images), so --pdf-use-document-margins
  has nothing to use. The first section's w:pgSz and w:pgMar are read here and passed as --custom-size WxH
  --unit point and --pdf-page-margin-left/right/top/bottom (the documented options, values from the document; a
  missing value keeps calibre's default).
* --docx-no-cover: otherwise a large image at the start is lifted out of the text and made the cover.
* --disable-font-rescaling: otherwise font sizes are rescaled to the output profile's base size (flatcss.py).
* --minimum-line-height 0: otherwise every line is at least 120 % of its font size whatever the document says.
Everything else is calibre's default.
"""

from __future__ import annotations

import os
import sys
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

APP = Path(__file__).resolve().parent / 'bin/calibre-9.19.0'
EBOOK_CONVERT = APP / 'calibre.app/Contents/MacOS/ebook-convert'
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def first_section(docx: str) -> ET.Element | None:
    """The sectPr of the document's first section: the first paragraph-level one, else the body's."""
    with zipfile.ZipFile(docx) as z:
        name = next((n for n in z.namelist() if n.lower() == 'word/document.xml'), None)
        if name is None:
            return None
        root = ET.fromstring(z.read(name))
    body = root.find(f'{W}body')
    if body is None:
        return None
    for p in body.iter(f'{W}p'):
        ppr = p.find(f'{W}pPr')
        if ppr is not None and (s := ppr.find(f'{W}sectPr')) is not None:
            return s
    return body.find(f'{W}sectPr')


def pts(el: ET.Element | None, attr: str) -> float | None:
    v = None if el is None else el.get(f'{W}{attr}')
    try:
        return abs(float(v)) / 20 if v is not None else None  # twips; Word stores a negative top/bottom as 'exact'
    except ValueError:
        return None


def main() -> None:
    src, out = sys.argv[1], sys.argv[2]
    args = [str(EBOOK_CONVERT), src, out, '--docx-no-cover', '--disable-font-rescaling', '--minimum-line-height', '0']
    try:
        sect = first_section(src)
    except Exception as e:  # a package calibre may still read; it then gets its own defaults
        print(f'calibre_one: page setup not read ({type(e).__name__}: {e})', file=sys.stderr)
        sect = None
    if sect is not None:
        sz, mar = sect.find(f'{W}pgSz'), sect.find(f'{W}pgMar')
        w, h = pts(sz, 'w'), pts(sz, 'h')
        if w and h:
            args += ['--custom-size', f'{w:g}x{h:g}', '--unit', 'point']
        for side in ('left', 'right', 'top', 'bottom'):
            m = pts(mar, side)
            if m is not None:
                args += [f'--pdf-page-margin-{side}', f'{m:g}']
    env = dict(os.environ, CALIBRE_CONFIG_DIRECTORY=str(APP / 'config'))
    os.execve(args[0], args, env)


if __name__ == '__main__':
    main()
