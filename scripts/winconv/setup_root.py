r"""Build the VM-local mirror the edition's own lane drivers run in (docs/WINCONVERT.md).

Run on the Windows VM:  python \\Mac\ndb\scripts\winconv\setup_root.py
C:\ndbwin\root gets: in\NNNN.docx (the 1000 documents of results/sets/convert_1000.csv, copied once,
sha256-checked against the csv), results\sets\convert_1000.csv with its docx column pointing at them,
and a copy of the edition's lane drivers (results/edition_2612/*.py, *.mjs, browser/). The drivers read
<cwd>/results/sets/convert_1000.csv and write <cwd>/results/edition_2612/work/convert/<lane>/pdf, so running
them with cwd C:\ndbwin\root keeps every input and output on the VM's own disk."""
import csv, hashlib, shutil, sys
from pathlib import Path

SHARE = Path(r"\\Mac\ndb")
ROOT = Path(r"C:\ndbwin\root")
rows = list(csv.DictReader(open(SHARE / "results/sets/convert_1000.csv", newline="")))
assert len(rows) == 1000, len(rows)
(ROOT / "in").mkdir(parents=True, exist_ok=True)
for i, r in enumerate(rows):
    dst = ROOT / "in" / f"{i:04d}.docx"
    if not dst.is_file() or hashlib.sha256(dst.read_bytes()).hexdigest() != r["docx_sha256"]:
        shutil.copyfile(SHARE / r["docx"], dst)
        if hashlib.sha256(dst.read_bytes()).hexdigest() != r["docx_sha256"]:
            sys.exit(f"sha256 mismatch for {r['docx']}")
    r["docx"] = f"in/{i:04d}.docx"
(ROOT / "results/sets").mkdir(parents=True, exist_ok=True)
with open(ROOT / "results/sets/convert_1000.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
E = ROOT / "results/edition_2612"; E.mkdir(parents=True, exist_ok=True)
src = SHARE / "results/edition_2612"
for p in list(src.glob("*.py")) + list(src.glob("*.mjs")):
    shutil.copyfile(p, E / p.name)
shutil.copytree(src / "browser", E / "browser", dirs_exist_ok=True)
for name in ("cli_lanes_win.py", "mcp_client_win.py", "soffice_one_win.py", "calibre_one_win.py", "ibisoffice_one_win.py",
             "f_office_core_one_win.mjs", "edentext_vector_one_win.mjs", "doc_ops_mcp_pdf_win.py", "mcp_python_pdf_win.py",
             "shiva_one_win.py", "stirling_one_win.py", "lanes_ranuts_document_win.py"):
    shutil.copyfile(SHARE / "scripts/winconv" / name, E / name)
# the browser-editor lanes: each harness's built dist/ (the same bundle the Mac lanes served) and the shared capture
# script; node_modules stay on the Mac (the bundle carries the editor). run_editor_lane_win.py is the Windows driver.
for d in ("docx-preview-0.4.1", "docxodus-viewer-0.8.0", "folio-react-0.42.8", "superdoc-editor-2.37.0"):
    shutil.copytree(src / "editors" / d / "dist", E / "editors" / d / "dist", dirs_exist_ok=True)
shutil.copytree(src / "editors/shared", E / "editors/shared", dirs_exist_ok=True)
shutil.copyfile(SHARE / "scripts/winconv/run_editor_lane_win.py", E / "editors/run_editor_lane_win.py")
# VibeOffice is a static site (the release tag's src/public), served as is
shutil.copytree(src / "bin/vibeoffice-2026.11.22/src/public", E / "bin/vibeoffice-2026.11.22/src/public", dirs_exist_ok=True)
# docxodus's --font-directory: the same 24 metric fonts the Mac lane staged (out/winword/winconv/docxodus-fonts.sha256)
fd = Path(r"C:\ndbwin\tools\docxodus-fonts"); fd.mkdir(parents=True, exist_ok=True)
for line in (SHARE / "out/winword/winconv/docxodus-fonts.sha256").read_text().splitlines():
    h, name = line.split(maxsplit=1)
    shutil.copyfile(SHARE / "out/winword/winconv/docxodus-fonts" / name, fd / name)
    assert hashlib.sha256((fd / name).read_bytes()).hexdigest() == h, name
print("root ready:", ROOT, "1000 documents")
