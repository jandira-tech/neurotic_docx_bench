r"""Run one convert lane of edition 2026-12 on the Windows VM (docs/WINCONVERT.md).

    python \\Mac\ndb\scripts\winconv\lanes.py <lane> [--limit N] [--fresh]

Runs the edition's own driver for the lane (cli_lanes_win.py, the Windows copy of cli_lanes.py, or
mcp_client.py) with the Mac lane's command and options, pointed at the Windows build of the same version,
in C:\ndbwin\root (setup_root.py). Then copies the lane's outputs to the share, at
results/edition_2612_winword/work/convert/<lane>/ (pdf/, generate_failures.json, generate_timings.json), and
writes provenance.json there: the argv, each executable's sha256 and version output, the Windows build,
start and end times, and the counts. --limit N runs the first N documents only (a trial; its outputs go to
the share under <lane>.trial/). --fresh deletes the lane's local outputs first.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(r"C:\ndbwin\root")
T = Path(r"C:\ndbwin\tools")
E = ROOT / "results/edition_2612"
SHARE_OUT = Path(r"\\?\UNC\Mac\ndb\results\edition_2612_winword\work\convert")
PY = sys.executable

LO = T / r"lo\program\soffice.com"
CAL = T / r"calibre\PFiles64\Calibre2\ebook-convert.exe"
JUB = T / r"jubarte\jubarte-0.21.0-windows-x86_64\jubarte.exe"
FOF = T / r"f-office-0.4.2\foffice.exe"
WV2 = T / r"weavon-0.2.0\weavon-v0.2.0-x86_64-pc-windows-msvc\weavon.exe"
WV3 = T / r"weavon-0.3.0\weavon-v0.3.0-x86_64-pc-windows-msvc\weavon.exe"
WC = T / r"wordcraft-0.19.1\wordcraft-0.19.1-windows-arm64-portable\wordcraft-cli.exe"
GEN = T / r"genoffice-0.14.96\resources\cli\genoffice.cmd"
IBIS = T / r"ibisoffice-0.8.10\ibisOffice\ibisOffice.exe"
PAN = T / r"pandoc-3.14\pandoc-3.14\pandoc.exe"
TYPST = T / r"typst-0.15.1\typst-aarch64-pc-windows-msvc"
TECTONIC = T / r"tectonic-0.17.0"
WEASY = T / r"weasyprint-70.0\onedir\weasyprint"
JMCP = T / r"jubarte-mcp-0.21.0\skills\jubarte\bin\jubarte.exe"  # the release's Windows MCP bundle (jubarte_mcpb_setup.ps1): crates.io jubarte-cli 0.21.0 is a library
O2P = T / r"office2pdf-0.11.1\office2pdf-v0.11.1-x86_64-pc-windows-msvc\office2pdf.exe"
NODE = Path(r"C:\ndbwin\tc\node\node.exe")
JAVA = Path(r"C:\ndbwin\tc\jdk\bin\java.exe")
STIRLING = T / "stirling-pdf-3.5.0"
DOTNET = Path(r"C:\ndbwin\tc\dotnet")
JJS = Path(r"C:\ndbwin\jubarte-first")  # jubarte-js 0.2.0 at 1b3a4614, built on the Mac (scripts/winconv/jjs_setup.ps1)
# native ARM64 Edge for the Python-Playwright Chromium lanes (editors, ranuts): Playwright's Chromium builds are x64,
# emulated here (4x slower, same PDFs: out/winword/winconv/ab_browser.py, 2026-12-16). Not for docxodus-export 17.1.0:
# its playwright-core 1.57 cannot launch Edge 159 ("DevTools remote debugging requires a non-default data directory").
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
LPY = T / r"lanes-py\Scripts\python.exe"  # Python + playwright 1.61.0, the Mac .venv's version (scripts/winconv/lanes_py.ps1)
B = E / "bin"
CB = T / "cargo"
DXF = T / "docxodus-fonts"
DOCXODUS = B / r"docxodus-export-17.1.0\node_modules\.bin\docxodus.cmd"


def cli(argv, jobs, timeout=300, env=None, exes=(), version=None, server=None):
    """server: {"argv", "ready" (a URL that answers 200 once it is up), "cwd", "env", "wait"} for a lane whose tool is a
    local server the per-document client talks to: started before the lane, its process tree killed after."""
    return {"kind": "cli", "argv": [str(a) for a in argv], "jobs": jobs, "timeout": timeout, "env": env or {},
            "exes": [str(x) for x in exes], "version": version, "server": server}


def start_server(srv, env, log: Path):
    """Start the lane's server and wait until its ready URL answers 200 (or fail after srv["wait"] seconds)."""
    import urllib.request
    log.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.Popen([str(a) for a in srv["argv"]], cwd=srv.get("cwd"), env=dict(env, **srv.get("env", {})),
                            stdout=open(log, "ab"), stderr=subprocess.STDOUT)
    deadline = time.time() + srv.get("wait", 600)
    while time.time() < deadline:
        if proc.poll() is not None:
            raise SystemExit(f"server exited {proc.returncode} before it was ready (log {log})")
        try:
            with urllib.request.urlopen(srv["ready"], timeout=10) as r:
                if r.status == 200:
                    return proc
        except OSError:
            pass
        time.sleep(3)
    stop_server(proc)
    raise SystemExit(f"server not ready after {srv.get('wait', 600)} s (log {log})")


def stop_server(proc) -> None:
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)


def mcp(client_args, server, exes=(), version=None, timeout=None):
    return {"kind": "mcp", "client": client_args, "server": [str(a) for a in server], "env": {},
            "exes": [str(x) for x in exes], "version": version, "timeout": timeout}


def script(argv, env=None, exes=(), version=None, list_tsv=False, limit_arg=None, files=None, clear=()):
    """The lane's own driver run as is from C:\ndbwin\root. limit_arg: how the driver takes a trial limit
    (None: it has no limit, so a trial runs it over a 10-row copy of the set). files: {path under the lane's work
    folder: text} written before every run; clear: paths under it deleted before every run."""
    return {"kind": "script", "argv": [str(a) for a in argv], "env": env or {}, "exes": [str(x) for x in exes],
            "version": version, "list_tsv": list_tsv, "limit_arg": limit_arg, "files": files or {}, "clear": list(clear)}


def path_with(*dirs):
    return {"PATH": os.pathsep.join([str(d) for d in dirs] + [os.environ["PATH"]])}


GEN953 = T / r"genoffice-0.14.953\resources\cli\genoffice.cmd"
WV31 = T / r"weavon-0.3.1\weavon-v0.3.1-x86_64-pc-windows-msvc\weavon.exe"
RD18 = CB / r"rdocx-cli-0.18.0\bin\rdocx.exe"
DX232 = CB / r"docxide-pdf-0.23.2\bin\docxide-pdf.exe"
WORD_FONTS = ["--fonts", r"C:\Windows\Fonts", "--fonts", r"C:\Program Files\Microsoft Office\root\vfs\Fonts\private",
              "--fonts", r"C:\Users\arthrod\AppData\Local\Microsoft\FontCache\4\CloudFonts"]
# docx4j 17.3.9 with its settings for Word for Windows' output (plutext/docx4j#709), as the docx4j.properties the
# configured lane puts first on -cp, kept out of the lane jar. target stays at its default, Windows. docx4j finds
# C:\Windows\Fonts and the per-user font folder itself, so the font list adds the docxide --fonts lanes' other two
# folders (Office's private fonts and its cloud-font cache), joined with ';', docx4j's separator on Windows. Forward
# slashes, because a backslash is an escape character in a .properties file.
DOCX4J_WIN_PROPERTIES = "".join(f"{k}={v}\n" for k, v in (
    ("docx4j.convert.out.fo.comments", "balloons"),
    ("docx4j.convert.out.fo.revisions.colour", "byAuthor"),
    ("docx4j.fonts.PhysicalFonts.additionalDirectories",
     ";".join(d.replace("\\", "/") for d in WORD_FONTS[1::2] if d != r"C:\Windows\Fonts")),
))


LANES = {
    "soffice-26.8.3": cli([PY, E / "soffice_one_win.py", "{input}", "@OUT@"], jobs=8, timeout=600, exes=[LO],
                          version=[LO, "--version"]),
    "calibre-9.19.0": cli([PY, E / "calibre_one_win.py", "{input}", "@OUT@"], jobs=2, exes=[CAL],
                          version=[CAL, "--version"]),
    "calibre-9.19.0-default": cli([CAL, "{input}", "@OUT@"], jobs=2, exes=[CAL], version=[CAL, "--version"],
                                  env={"CALIBRE_CONFIG_DIRECTORY": str(T / "calibre_cfg_default")}),
    "jubarte-0.21.0": cli([JUB, "convert", "{input}", "-o", "@OUT@", "--force", "--revisions", "word", "--compress"],
                          jobs=6, exes=[JUB], version=[JUB, "--version"]),
    "jubarte-0.21.0-mcp-rust": mcp(["--tool", "docx_convert", "--relative", "--args",
                                    '{"file":"{input}","out":"{out}","to":"pdf","revisions":"word"}'],
                                   [JMCP, "mcp", "--root", ROOT, "--quiet"], exes=[JMCP], version=[JMCP, "--version"]),
    "f-office-0.4.2": cli([FOF, "convert", "{input}", "--to", "pdf", "--out", "@OUT@", "--format", "quiet"], jobs=4,
                          exes=[FOF], version=[FOF, "--version"]),
    "f-office-0.4.2-mcp": mcp(["--tool", "convert", "--args", '{"file":"{input}","to":"pdf","out":"{out}"}'],
                              [FOF, "mcp", "--allow", ROOT], exes=[FOF], version=[FOF, "--version"]),
    "weavon-0.2.0": cli([WV2, "{input}", "-o", "@OUT@", "--pdf-engine=embedded"], jobs=4, exes=[WV2],
                        version=[WV2, "--version"]),
    "weavon-0.2.0-mcp": mcp(["--tool", "convert", "--save-blob", "--args", '{"path":"{input}","to":"pdf"}'],
                            [WV2, "mcp", "--root", ROOT, "--timeout", "300"], exes=[WV2], version=[WV2, "--version"]),
    "weavon-0.3.0": cli([WV3, "{input}", "-o", "@OUT@", "--pdf-engine=embedded"], jobs=4, exes=[WV3],
                        version=[WV3, "--version"]),
    # ---- 2026-12-16 maintainer requests (docs/REQUESTS_20261216.md; scripts/winconv/install_requests_win.ps1) ----
    "weavon-0.3.1": cli([WV31, "{input}", "-o", "@OUT@", "--pdf-engine=embedded"], jobs=4, exes=[WV31],
                        version=[WV31, "--version"]),
    "weavon-0.3.1-mcp": mcp(["--tool", "convert", "--save-blob", "--args", '{"path":"{input}","to":"pdf"}'],
                            [WV31, "mcp", "--root", ROOT, "--timeout", "300"], exes=[WV31], version=[WV31, "--version"]),
    "genoffice-0.14.953": cli([GEN953, "convert", "{input}", "--to", "pdf", "--out", "{out}", "--force"], jobs=3,
                              exes=[GEN953], version=[GEN953, "--version"]),
    "ibisoffice-0.8.12": cli([PY, E / "ibisoffice_one_win.py", "{input}", "@OUT@"], jobs=4, env={"IBIS_VER": "0.8.12"},
                             exes=[T / r"ibisoffice-0.8.12\ibisOffice\ibisOffice.exe"]),
    "rdocx-0.18.0-sysfonts": cli([RD18, "convert", "{input}", "--to", "pdf", "-o", "@OUT@", "--system-fonts"], jobs=6,
                                 exes=[RD18], version=[RD18, "--version"]),
    "rdocx-0.18.0-sysfonts-markup": cli([RD18, "convert", "{input}", "--to", "pdf", "-o", "@OUT@", "--system-fonts",
                                         "--revision-view", "tracked"], jobs=6, exes=[RD18], version=[RD18, "--version"]),
    # --fonts with the folders Word for Windows draws from: the system fonts, Office's private fonts and its cloud-font
    # cache (the Mac lane passes Word.app's DFonts and the Office cloud-font cache, as the maintainer asked on #188).
    "docxide-pdf-0.23.2-fonts": cli([DX232, *WORD_FONTS, "{input}", "@OUT@"], jobs=6, exes=[DX232]),
    "docxide-pdf-0.23.2-fonts-markup": cli([DX232, "--markup", *WORD_FONTS, "{input}", "@OUT@"], jobs=6, exes=[DX232]),
    "pymupdf-office-2.2": cli([B / r"pymupdf-office-2.2\Scripts\python.exe", E / "pymupdf_office_one.py", "{input}", "@OUT@"],
                              jobs=4, exes=[B / r"pymupdf-office-2.2\Scripts\python.exe"]),
    "wordcraft-cli-0.19.1": cli([WC, "convert", "{input}", "{out}", "--markup"], jobs=8, exes=[WC],
                                version=[WC, "--version"]),
    "genoffice-0.14.96": cli([GEN, "convert", "{input}", "--to", "pdf", "--out", "{out}", "--force"], jobs=3,
                             exes=[GEN], version=[GEN, "--version"]),
    "ibisoffice-0.8.10": cli([PY, E / "ibisoffice_one_win.py", "{input}", "@OUT@"], jobs=4, exes=[IBIS]),
    "pandoc-3.14": cli([PAN, "{input}", "--pdf-engine=typst", "-o", "@OUT@"], jobs=4, env=path_with(TYPST),
                       exes=[PAN, TYPST / "typst.exe"], version=[PAN, "--version"]),
    "pandoc-3.14-tectonic": cli([PAN, "{input}", "--pdf-engine=tectonic", "-o", "@OUT@"], jobs=4,
                                env=path_with(TECTONIC), exes=[PAN, TECTONIC / "tectonic.exe"],
                                version=[PAN, "--version"]),
    "pandoc-3.14-weasyprint": cli([PAN, "{input}", "--pdf-engine=weasyprint", "-o", "@OUT@"], jobs=4,
                                  env=path_with(WEASY), exes=[PAN, WEASY / "weasyprint.exe"],
                                  version=[PAN, "--version"]),
    "office2pdf-0.11.1": cli([O2P, "{input}", "-o", "@OUT@"], jobs=6, exes=[O2P], version=[O2P, "--version"]),
    # --- crates.io builds (scripts/winconv/cargo_build.ps1), bench docx_to_pdf.convert_command's argv, 6 jobs
    "docxide-pdf-0.23.0": cli([CB / r"docxide-pdf-0.23.0\bin\docxide-pdf.exe", "{input}", "@OUT@"], jobs=6,
                              exes=[CB / r"docxide-pdf-0.23.0\bin\docxide-pdf.exe"]),
    "docxide-pdf-0.23.0-markup": cli([CB / r"docxide-pdf-0.23.0\bin\docxide-pdf.exe", "--markup", "{input}", "@OUT@"],
                                     jobs=6, exes=[CB / r"docxide-pdf-0.23.0\bin\docxide-pdf.exe"]),
    # bench convert_command: doxx has no PDF export (markdown/text/csv/json/ansi); asking for one is the honest attempt
    "doxx-0.1.4": cli([CB / r"doxx-0.1.4\bin\doxx.exe", "{input}", "--export", "pdf"], jobs=6, exes=[CB / r"doxx-0.1.4\bin\doxx.exe"],
                      version=[CB / r"doxx-0.1.4\bin\doxx.exe", "--version"]),
    # jodconverter-cli 5.1.1 release zip (sha256 9def3e0b, jod_setup.ps1), as its README runs it, with the Mac lane's one
    # option -t 300; -i names the VM's LibreOffice 26.8.3.1 (the container's auto-detect found its packaged one); port
    # 2002 belongs to the CLI, so one document at a time
    "jodconverter-5.1.1": cli([T / r"jodconverter-cli-5.1.1\bin\jodconverter-cli.bat", "-i", LO.parent.parent, "-t", "300",
                               "{input}", "@OUT@"], jobs=1, timeout=330, env={"JAVA_HOME": str(JAVA.parent.parent)},
                              exes=[JAVA, LO], version=[LO, "--version"]),
    # Stirling-PDF 3.5.0: app.jar and lib/ copied byte for byte from the Mac lane's image stirlingtools/stirling-pdf:3.5.0-fat
    # (sha256:a1e32cc6, stirling_setup.ps1), started as its init script starts it (java -cp app.jar;lib/* SPDFApplication) with
    # the Mac lane's two settings (login off, office-convert timeout 5 min); one document goes to POST
    # /api/v1/convert/file/pdf (Stirling Office Convert 0.5.0, in-process Java), two at a time as on the Mac
    "stirling-pdf-3.5.0": cli([PY, E / "stirling_one_win.py", "{input}", "@OUT@"], jobs=2, timeout=330,
                              exes=[JAVA, STIRLING / "app.jar", STIRLING / r"lib\stirling-office-convert-0.5.0.jar"],
                              version=[JAVA, "-version"],
                              server={"argv": [JAVA, "-cp", f"{STIRLING / 'app.jar'};{STIRLING / 'lib'}\\*",
                                               "stirling.software.SPDF.SPDFApplication"],
                                      "cwd": str(STIRLING), "ready": "http://localhost:8080/api/v1/info/status",
                                      "wait": 900, "env": {"SECURITY_ENABLELOGIN": "false",
                                                           "PROCESSEXECUTOR_TIMEOUTMINUTES_OFFICECONVERTTIMEOUTMINUTES": "5"}}),
    # PHPWord 1.4.0 with mPDF 8.3.2 on PHP 8.4.28 x64 (phpword_setup.ps1 rebuilds the Mac lane's Dockerfile on Windows):
    # convert.php mpdf <in> <out>, two at a time, 300 s, as convert.sh runs it in the container
    "phpword-1.4.0-mpdf": cli([T / r"php-8.4.28\php.exe", "-c", T / r"php-8.4.28\php.ini", T / r"phpword-1.4.0\convert.php",
                               "mpdf", "{input}", "@OUT@"], jobs=2, timeout=300,
                              exes=[T / r"php-8.4.28\php.exe", T / r"phpword-1.4.0\composer.lock"],
                              version=[T / r"php-8.4.28\php.exe", "-v"]),
    "rdocx-0.17.0": cli([CB / r"rdocx-cli-0.17.0\bin\rdocx.exe", "convert", "{input}", "--to", "pdf", "-o", "@OUT@"],
                        jobs=6, exes=[CB / r"rdocx-cli-0.17.0\bin\rdocx.exe"],
                        version=[CB / r"rdocx-cli-0.17.0\bin\rdocx.exe", "--version"]),
    "rdocx-0.17.0-markup": cli([CB / r"rdocx-cli-0.17.0\bin\rdocx.exe", "convert", "{input}", "--to", "pdf", "-o", "@OUT@",
                                "--revision-view", "tracked"], jobs=6, exes=[CB / r"rdocx-cli-0.17.0\bin\rdocx.exe"],
                               version=[CB / r"rdocx-cli-0.17.0\bin\rdocx.exe", "--version"]),
    "dxpdf-0.8.1": cli([CB / r"dxpdf-0.8.1\bin\dxpdf.exe", "{input}", "-o", "@OUT@"], jobs=6,
                       exes=[CB / r"dxpdf-0.8.1\bin\dxpdf.exe"], version=[CB / r"dxpdf-0.8.1\bin\dxpdf.exe", "--version"]),
    "libreoffice_convert_rust-0.1.0": cli([CB / r"libreoffice_convert_rust-0.1.0\bin\libreoffice_convert.exe", "{input}",
                                           "@OUT@", "pdf"], jobs=6, timeout=900,
                                          # its own fresh LibreOffice profile per document (lib.rs: -env:UserInstallation
                                          # in a temp dir): Windows takes 3.5-5.5 min to build one under load (2026-12-17
                                          # test: 214 s and 328 s for a single document), past the 300 s default
                                          # find_soffice reads LIBRE_OFFICE_EXE before its fixed Program Files paths
                                          env=dict(path_with(LO.parent), LIBRE_OFFICE_EXE=str(LO)),
                                          exes=[CB / r"libreoffice_convert_rust-0.1.0\bin\libreoffice_convert.exe"]),
    "shiva-1.4.9": cli([PY, E / "shiva_one_win.py", "{input}", "@OUT@"], jobs=2,
                       exes=[T / r"shiva-1.4.9\bin\shiva.exe"]),
    # --- Python venvs (scripts/winconv/py_setup.ps1)
    "pdfitdown-4.2.0": cli([B / r"pdfitdown-4.2.0\Scripts\pdfitdown.exe", "-i", "{input}", "-o", "@OUT@"], jobs=6,
                           env=path_with(CB / r"office2pdf-cli-0.11.1\bin"),
                           exes=[B / r"pdfitdown-4.2.0\Scripts\pdfitdown.exe", CB / r"office2pdf-cli-0.11.1\bin\office2pdf.exe"]),
    "pymupdf-pro-1.28.2": cli([T / r"pymupdf-pro\.venv\Scripts\python.exe", T / r"pymupdf-pro\convert.py", "{input}", "@OUT@"],
                              jobs=6, exes=[T / r"pymupdf-pro\convert.py"]),
    "docboss-0.3.0": script([B / r"docboss-0.3.0\Scripts\python.exe", "-P", E / "docboss_pdf.py", "@LANE@"],
                            limit_arg="--limit", exes=[B / r"docboss-0.3.0\Scripts\python.exe"]),
    "jubarte-0.21.0-python": script([B / r"jubarte-py-0.21.0\Scripts\python.exe", "-P", E / "jubarte_py_pdf.py", "@LANE@"],
                                    exes=[B / r"jubarte-py-0.21.0\Scripts\python.exe"]),
    "jubarte-0.21.0-mcp-python": script([PY, E / "mcp_python_pdf_win.py", "@LANE@"], limit_arg="--limit",
                                        exes=[B / r"jubarte-py-0.21.0\Scripts\jubarte-mcp.exe"]),
    "doc-ops-mcp-0.3.8": script([LPY, E / "doc_ops_mcp_pdf_win.py", "@LANE@"], limit_arg="--limit",
                                env={"NODE_EXE": str(NODE)}, exes=[LPY]),
    # --- Node (C:\ndbwin\tc\node, Node 26.14.0)
    "jubarte-0.21.0-wasm-node": script([NODE, E / "jubarte_wasm_pdf.mjs", "@LANE@"], exes=[NODE]),
    "libreoffice-wasm-2.7.2": script([NODE, E / "lo_wasm_pdf.mjs", "@LANE@"], limit_arg="--limit", exes=[NODE]),
    "docx-editor-2.42.1": script([NODE, E / "lanes_docx_editor.mjs", "convert"], limit_arg="--limit", exes=[NODE]),
    "docx-editor-2.42.1-best-effort": script([NODE, E / "lanes_docx_editor.mjs", "convert", "--best-effort"],
                                             limit_arg="--limit", exes=[NODE]),
    "f-office-core-0.4.2-node": cli([NODE, E / "f_office_core_one_win.mjs", "{input}", "@OUT@"], jobs=4, exes=[NODE]),
    "jubarte-js-0.2.0": script([NODE, E / "jubarte_js.mjs", "convert", "pdf", "@LANE@"], env={"JUBARTE_JS": str(JJS)},
                               exes=[NODE]),
    "jubarte-js-0.2.0-mcp": mcp(["--tool", "docx_to_pdf", "--args", '{"path":"{input}","output":"{out}"}'],
                                [NODE, JJS / r"bin\jubarte-js-mcp.js", "--root", ROOT], exes=[NODE],
                                # 2026-12-17: the server took ~16 min to answer its first call on the loaded VM, and
                                # the 10-document check lost its first 2 calls to the 300 s default
                                timeout=900),
    "docxodus-17.1.0": cli([DOCXODUS, "convert", "{input}", "--to", "pdf", "--output", "@OUT@", "--review-profile", "markup",
                            "--markup-presentation", "word", "--markup-mode", "inline", "--comments", "margin",
                            "--comment-column-placement", "balloons", "--timeout", "300000", "--font-directory", DXF],
                           # jobs 2 (was 6): at 6, beside two other queues, Chromium missed its 40 s shutdown limit and
                           # the trial wrote 8 of 10 (2026-12-16)
                           jobs=2, timeout=315, exes=[NODE], version=[DOCXODUS, "--version"]),
    "docxodus-17.1.0-docxodus-style": cli([DOCXODUS, "convert", "{input}", "--to", "pdf", "--output", "@OUT@",
                                           "--review-profile", "markup", "--markup-presentation", "docxodus",
                                           "--comments", "margin", "--timeout", "180000", "--font-directory", DXF],
                                          # jobs 2 (was 4): pdf_print timed out under load, 5 of 10 (2026-12-16)
                                          jobs=2, exes=[NODE], version=[DOCXODUS, "--version"]),
    # --- Chromium (Playwright 1.64.1's build) and Electron
    "jubarte-js-0.2.0-browser": script([NODE, E / r"browser\run.mjs", "jubarte-js", "convert", "@LANE@", "engine=pdf"],
                                       env={"JUBARTE_JS": str(JJS)}, exes=[NODE]),
    "jubarte-0.21.0-wasm-browser": script([NODE, E / r"browser\run.mjs", "jubarte-wasm", "convert", "@LANE@"], exes=[NODE]),
    "f-office-core-0.4.2-browser": script([NODE, E / r"browser\run.mjs", "f-office", "convert", "@LANE@"], exes=[NODE]),
    "edentext-0.16.0": cli([NODE, E / "edentext_one.mjs", "{input}", "@OUT@"], jobs=2, exes=[NODE]),
    "edentext-0.16.0-vector": cli([NODE, E / "edentext_vector_one_win.mjs", "{input}", "@OUT@"], jobs=2,
                                  exes=[T / r"edentext-0.16.0-vector\EdenText.exe"]),
    # ranuts/document 0.0.9: the Mac lane's runner as is (its default --server static: the image's app layer served by
    # Python, no Docker), with the VM's root and Playwright 1.64.1's Windows Chromium (lanes_ranuts_document_win.py)
    "ranuts-document-0.0.9": script([LPY, E / "lanes_ranuts_document_win.py", "convert"], limit_arg="--limit", exes=[LPY],
                                     env={"NDB_RANUTS_BUDGET_S": "900"}),  # x64 Chromium emulated on ARM: see the driver
    "vibeoffice-2026.11.22": cli([NODE, E / "vibeoffice_one.mjs", "{input}", "@OUT@"], jobs=2, exes=[NODE]),
    **{lane: script([LPY, E / r"editors\run_editor_lane_win.py", "@LANE@"], limit_arg="--limit", exes=[LPY])
       for lane in ("superdoc-editor-2.37.0", "superdoc-editor-2.37.0-default", "folio-react-0.42.8",
                    "docxodus-viewer-0.8.0", "docxodus-viewer-0.8.0-default", "docx-preview-0.4.1")},
    # --- JVM (Zulu JDK 27) and .NET 10: the edition's own lane programs, built on the Mac
    "docx4j-17.3.7": script([JAVA, "-cp", f"{E}\\docx4j-17.3.7\\target\\docx4j-lane-1.jar;{E}\\docx4j-17.3.7\\target\\lib\\*",
                             "Lane", "@W@\\list.tsv", "@P@", "@W@"], list_tsv=True, exes=[JAVA], version=[JAVA, "-version"]),
    # requested 2026-12-16 (docs/REQUESTS_20261216.md #7): the same lane program, 17.3.9's jars copied from the Mac
    # by install_requests_win.ps1 (63 jars on the VM, 2026-12-17)
    "docx4j-17.3.9": script([JAVA, "-cp", f"{E}\\docx4j-17.3.9\\target\\docx4j-lane-1.jar;{E}\\docx4j-17.3.9\\target\\lib\\*",
                             "Lane", "@W@\\list.tsv", "@P@", "@W@"], list_tsv=True, exes=[JAVA], version=[JAVA, "-version"]),
    # asked for on plutext/docx4j#709 (2026-12-22): the same lane program, 17.3.9 plus docx4j-export-fo-fonts-theme2023
    # (install_requests_20261216.sh docx4j-configured, jars copied by install_requests_win.ps1), configured by
    # DOCX4J_WIN_PROPERTIES in conf\ first on -cp, with a new font cache each run
    "docx4j-17.3.9-configured": script([JAVA, "-Ddocx4j.fonts.fontcache=@W@\\fonts.cache", "-cp",
                                        (f"@W@\\conf;{E}\\docx4j-17.3.9-configured\\target\\docx4j-lane-1.jar;"
                                         f"{E}\\docx4j-17.3.9-configured\\target\\lib\\*"),
                                        "Lane", "@W@\\list.tsv", "@P@", "@W@"], list_tsv=True, exes=[JAVA],
                                       version=[JAVA, "-version"], files={r"conf\docx4j.properties": DOCX4J_WIN_PROPERTIES},
                                       clear=["fonts.cache"]),
    "xdocreport-2.2.0": script([JAVA, "-cp",
                                f"{E}\\xdocreport-2.2.0\\target\\xdocreport-lane-1.jar;{E}\\xdocreport-2.2.0\\target\\lib\\*",
                                "Lane", "@W@\\list.tsv", "@P@", "@W@"], list_tsv=True, exes=[JAVA], version=[JAVA, "-version"]),
    "minipdf-0.43.2": cli([B / r"minipdf-0.43.2\minipdf.exe", "convert", "{input}", "-o", "@OUT@"], jobs=4,
                          env={"DOTNET_ROOT": str(DOTNET)}, exes=[B / r"minipdf-0.43.2\minipdf.exe"]),
    "officeimo-3.6.2": script([B / r"officeimo-3.6.2\officeimo.exe", "@W@\\list.tsv", "@P@", "@W@"], list_tsv=True,
                              env={"DOTNET_ROOT": str(DOTNET)}, exes=[B / r"officeimo-3.6.2\officeimo.exe"]),
}


def sha256(p: Path) -> str | None:
    try:
        return hashlib.sha256(Path(p).read_bytes()).hexdigest()
    except OSError:
        return None


def version_of(argv) -> str | None:
    if not argv:
        return None
    try:
        p = subprocess.run([str(a) for a in argv], capture_output=True, text=True, errors="replace", timeout=120)
        return ((p.stdout or "") + (p.stderr or "")).strip()[:400]
    except Exception as e:  # recorded, never fatal
        return f"version check failed: {type(e).__name__}: {e}"


def trial_root(rows, lane: str) -> Path:
    """C:\ndbwin\trial, one folder per lane: results/sets/convert_1000.csv with the trial's rows; in/, node_modules/ and
    results/edition_2612/ are junctions to the real root's, so the driver writes where a full run writes.
    One folder per lane (2026-12-16), so two queues running side by side never share a trial's set."""
    tr = Path(r"C:\ndbwin\trial") / lane
    (tr / "results/sets").mkdir(parents=True, exist_ok=True)
    for rel in ("in", "node_modules", r"results\edition_2612"):
        if not (tr / rel).exists():
            subprocess.run(["cmd", "/c", "mklink", "/J", str(tr / rel), str(ROOT / rel)], check=True,
                           capture_output=True)
    with open(tr / "results/sets/convert_1000.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    return tr


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("lane")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--fresh", action="store_true")
    ap.add_argument("--retry-failures", action="store_true", help="editor lanes: retry the recorded failures too")
    o = ap.parse_args()
    spec = LANES[o.lane]
    local = E / "work/convert" / o.lane
    if o.fresh or o.limit:
        shutil.rmtree(local, ignore_errors=True)
    (local / "pdf").mkdir(parents=True, exist_ok=True)  # a driver writes into it; a cleaned VM folder crashed one run
    env = dict(os.environ, PYTHONUTF8="1")
    env["PATH"] = os.pathsep.join([str(NODE.parent), str(DOTNET), env["PATH"]])
    env.update(spec["env"])
    if spec["kind"] == "cli":
        cmd = [PY, str(E / "cli_lanes_win.py"), "convert", o.lane, "--jobs", str(spec["jobs"]),
               "--timeout", str(spec["timeout"])]
        if o.limit:
            cmd += ["--limit", str(o.limit)]
        cmd += ["--"] + spec["argv"]
    elif spec["kind"] == "script":
        cwd = ROOT
        (local / "pdf").mkdir(parents=True, exist_ok=True)
        rows = list(csv.DictReader(open(ROOT / "results/sets/convert_1000.csv", newline="", encoding="utf-8")))
        if o.limit:
            rows = rows[:o.limit]
        if spec["list_tsv"]:  # the JVM/.NET lanes' input list, as convert.sh writes it: stem<TAB>docx
            (local / "list.tsv").write_text("".join(f"{r['stem']}\t{r['docx']}\n" for r in rows), newline="\n", encoding="utf-8")
        for name in spec.get("clear", ()):
            (local / name).unlink(missing_ok=True)
        for name, text in spec.get("files", {}).items():
            (local / name).parent.mkdir(parents=True, exist_ok=True)
            (local / name).write_text(text, newline="\n", encoding="utf-8")
        cmd = [a.replace("@LANE@", o.lane).replace("@P@", str(local / "pdf")).replace("@W@", str(local))
               for a in spec["argv"]]
        if o.retry_failures:
            cmd += ["--retry-failures"]
        if o.limit and spec["limit_arg"]:
            cmd += [spec["limit_arg"], str(o.limit)]
        elif o.limit and not spec["list_tsv"]:
            cwd = trial_root(rows, o.lane)  # the driver has no limit: it reads a 10-row set in a root that shares the rest
    else:
        cmd = [PY, str(E / "mcp_client_win.py"), "convert", "--lane", o.lane] + spec["client"]
        if spec.get("timeout"):
            cmd += ["--timeout", str(spec["timeout"])]
        if o.limit:
            cmd += ["--limit", str(o.limit)]
        cmd += ["--"] + spec["server"]
    t0 = time.time()
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    # an MCP lane's "server" is the MCP server's argv, run by the client; only a cli lane's is a server to start here
    server = start_server(spec["server"], env, local / "server.log") if spec["kind"] == "cli" and spec.get("server") else None
    try:
        p = subprocess.run(cmd, cwd=cwd if spec["kind"] == "script" else ROOT, env=env)
    finally:
        if server:
            stop_server(server)
    finished = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    pdfs = sorted((local / "pdf").glob("*.pdf")) if (local / "pdf").is_dir() else []
    fails = json.loads((local / "generate_failures.json").read_text(encoding="utf-8")) if (local / "generate_failures.json").is_file() else None
    dest = SHARE_OUT / (o.lane + (".trial" if o.limit else ""))
    if dest.exists():
        # Never delete the copy already on the Mac: on 2026-12-17 a resume that crashed at once (its VM folder had been
        # cleaned, so nothing was seeded) replaced genoffice-0.14.953's 965 PDFs with an empty folder. The previous
        # copy is kept beside it as <lane>.prev-<UTC>; the scorer reads only <lane>.
        dest.rename(dest.with_name(dest.name + time.strftime(".prev-%Y%m%dT%H%M%SZ", time.gmtime())))
    (dest / "pdf").mkdir(parents=True)
    for f in pdfs:
        shutil.copyfile(f, dest / "pdf" / f.name)
    for name in ("generate_failures.json", "generate_timings.json", "server.log"):
        if (local / name).is_file():
            shutil.copyfile(local / name, dest / name)
    prov = {
        "lane": o.lane, "ran_on": "windows", "machine": platform.platform(), "arch": platform.machine(),
        "driver_argv": cmd, "driver_exit": p.returncode, "started": started, "finished": finished,
        "seconds": round(time.time() - t0, 1), "limit": o.limit or None, "pdfs": len(pdfs),
        "failures": None if fails is None else len(fails),
        "executables": {x: sha256(Path(x)) for x in spec["exes"]}, "version_output": version_of(spec["version"]),
        "env": spec["env"],
    }
    (dest / "provenance.json").write_text(json.dumps(prov, indent=2), encoding="utf-8")
    print(json.dumps({k: prov[k] for k in ("lane", "pdfs", "failures", "seconds", "driver_exit")}))


if __name__ == "__main__":
    main()
