r"""results/edition_2612/ibisoffice_one.sh on Windows: `ibisOffice --export pdf --out-dir <fresh dir> <file>`
(its docs/cli-options.md, defaults), then the PDF it names after the input is moved to <out>.
    python ibisoffice_one_win.py <in.docx> <out.pdf>"""
import shutil, subprocess, sys, tempfile
from pathlib import Path

import os
X = rf"C:\ndbwin\tools\ibisoffice-{os.environ.get('IBIS_VER', '0.8.10')}\ibisOffice\ibisOffice.exe"  # IBIS_VER picks the release (default 0.8.10)
src, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
with tempfile.TemporaryDirectory(prefix="ibis-", ignore_cleanup_errors=True) as d:
    p = subprocess.run([X, "--export", "pdf", "--out-dir", d, str(src)], capture_output=True, text=True, errors="replace")
    pdf = Path(d) / (src.stem + ".pdf")
    if not pdf.is_file():
        sys.exit(f"ibisOffice exit {p.returncode}, no PDF: {(p.stderr or p.stdout)[-300:]}")
    shutil.move(pdf, out)
