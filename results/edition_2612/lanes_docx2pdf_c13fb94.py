"""docx2pdf-converter at commit c13fb949 (the maintainer's request, 2026-12-16, docs/REQUESTS_20261216.md item 3),
on Linux, beside the npm 2.1.1 Linux lane, which stays as it was.

Same Debian bookworm image, same container shape and same call as ``docx2pdf-converter-2.1.1-linux`` in
``lanes_docx2pdf_tools.py``; only the package differs: a clone of github.com/Bansnetsajak007/docx2pdf-converter at
c13fb949a381a3ef068b9d1f355b32ccd9087511 (``npm ci --omit=dev``) in bin/docx2pdf-converter-c13fb94, mounted read-only
as /pkg. At that commit the Linux path runs ``soffice`` directly with its own 120 s deadline (run-libreoffice.js,
DOCX2PDF_TIMEOUT_MS left at its default), not unoconv.
    python results/edition_2612/lanes_docx2pdf_c13fb94.py run docx2pdf-converter-c13fb94-linux
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lanes_docx2pdf_tools as t  # noqa: E402

t.D2PL_LANE = 'docx2pdf-converter-c13fb94-linux'
t.D2P_DIR = t.BIN / 'docx2pdf-converter-c13fb94'
t.D2PL_CONTAINER = 'ndb-docx2pdf-converter-c13fb94'
t.D2PL_STAGE = t.E / 'work/convert' / t.D2PL_LANE / 'stage'

if __name__ == '__main__':
    t.main()
