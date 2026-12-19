r"""LibreOffice DOCX -> PDF for one document on Windows, as render/soffice.py's convert_one does it on the Mac:
a fresh user profile per call, --headless --norestore --nofirststartwizard --convert-to pdf, 300 s per attempt
(docx_to_pdf.CONVERT_TIMEOUT_S), one retry after a non-timeout failure, success = exit 0 and the PDF.
    python soffice_one_win.py <in.docx> <out.pdf>"""
import shutil, subprocess, sys, tempfile
from pathlib import Path

SOFFICE = r"C:\ndbwin\tools\lo\program\soffice.com"
src, out = Path(sys.argv[1]), Path(sys.argv[2])
err = "soffice failed"
for attempt in range(2):
    with tempfile.TemporaryDirectory(prefix="lo-", ignore_cleanup_errors=True) as tmp:
        prof, od = Path(tmp) / "profile", Path(tmp) / "out"
        od.mkdir()
        p = subprocess.Popen([SOFFICE, "-env:UserInstallation=" + prof.as_uri(), "--headless", "--norestore",
                              "--nofirststartwizard", "--convert-to", "pdf", "--outdir", str(od), str(src)],
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace",
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        try:
            so, se = p.communicate(timeout=300)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
            p.communicate()
            sys.exit("soffice timeout after 300 s")
        pdf = od / (src.stem + ".pdf")
        if p.returncode == 0 and pdf.is_file() and pdf.stat().st_size:
            shutil.move(pdf, out)
            sys.exit(0)
        err = f"soffice exit {p.returncode}: {(se or so)[-300:]}"
sys.exit(err)
