"""Stirling-PDF 3.5.0 on the VM, one DOCX -> PDF, as results/edition_2612/stirling_one.sh does it in the Mac's container:
POST /api/v1/convert/file/pdf with the document as form field fileInput (no other options exist) to the server
lanes.py started on localhost:8080. The document is copied to a plain name first so the form never sees the corpus
path. Usage: stirling_one_win.py <in.docx> <out.pdf>"""
import shutil, subprocess, sys, tempfile
from pathlib import Path

src, out = Path(sys.argv[1]), Path(sys.argv[2])
with tempfile.TemporaryDirectory() as d:
    doc, pdf = Path(d) / "document.docx", Path(d) / "out.pdf"
    shutil.copyfile(src, doc)
    r = subprocess.run([r"C:\Windows\System32\curl.exe", "-s", "-o", str(pdf), "-w", "%{http_code}", "--max-time", "320",
                        "-F", f"fileInput=@{doc}", "http://localhost:8080/api/v1/convert/file/pdf"],
                       capture_output=True, text=True)
    if r.stdout.strip() != "200":
        body = pdf.read_bytes()[:300] if pdf.exists() else b""
        sys.exit(f"stirling-pdf HTTP {r.stdout.strip() or r.returncode}: {body!r}")
    if pdf.read_bytes()[:5] != b"%PDF-":
        sys.exit("stirling-pdf: response is not a PDF")
    shutil.move(pdf, out)
