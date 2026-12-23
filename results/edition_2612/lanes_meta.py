"""Write results/edition_2612/lanes_meta.json: what each lane of the edition is, for the awards and stars.

    uv run python results/edition_2612/lanes_meta.py

One row per lane: the tool it belongs to (a tool with several lanes is ranked by its best lane),
the upstream repository and its GitHub stars (read 2026-12-03), and the classes the awards use:

* ``runtime``: where the lane runs -- native (a compiled binary or library called natively), node,
  browser (Chromium, as a web page), python (a PyPI package called from Python), dotnet, java,
  docker (a server image), electron (a desktop app's CLI).
* ``lang``: the language of the engine that does the DOCX work (not of a wrapper):
  rust, ts (JavaScript or TypeScript), csharp, java, cpp, haskell, python, c, php.
  ``closed`` when the engine's source is not public (Carbone ICE), which keeps it out of the language awards.
* ``wasm``: the DOCX engine runs as WebAssembly. Helper WASM does not count: folio's text shaper (its compare and
  PDF export import @stll/docx-core's pure-TS model/ops/zip, never its WASM ./projection kernel), docx-editor's
  harfbuzz, SuperDoc's openjpeg/jbig2.
* ``engine``: ``own`` unless the lane drives another product's engine (``libreoffice``,
  ``onlyoffice``, ``superdoc-runtime``, ``docxodus``, ``ooxmlpowertools``, ``typst``).

Award rules (awards.py reads them from here): jubarte and calibration lanes never win an award but
are ranked for stars. JS/TS awards need lang ts, no WASM and engine own; the Rust award needs lang
rust, no WASM and engine own; the Python award takes any PyPI package (what a Python user installs),
engine noted; WASM awards need wasm true.
"""

from __future__ import annotations

import json
from pathlib import Path

REPO_STARS = {
    'Stirling-Tools/Stirling-PDF': 98019, 'ONLYOFFICE/DocumentServer': 7191, 'Euro-Office/DocumentServer': 1920, 'CollaboraOnline/online': 3412, 'C4illin/ConvertX': 19823, 'carboneio/carbone': 2149, 'jodconverter/jodconverter': 1597, 'zelon88/HRConvert2': 1401,
    'AbiWord/abiword': 181, 'KDE/calligra': 210,
    'stffnb/edentext': 684, 'tcchen2026/VibeOffice': 1470,
    'kovidgoyal/calibre': 26617, 'PHPOffice/PHPWord': 7586, 'igumnoff/shiva': 441,
    'openooxml/betteroffice': 395, 'paper-instruments/paper-docx': 139,
    'jandira-tech/jubarte': 9, 'JSv4/Docxodus': 124, 'JSv4/react-docxodus-viewer': 24, 'JSv4/Python-Redlines': 142,
    'stella/folio': 36, 'superdoc/docx-editor': 1168, 'eigenpal/docx-editor': 616, 'UseJunior/safe-docx': 52,
    'AnsonLai/docx-redline-js': 27, 'VolodymyrBaydalka/docxjs': 2168, 'Tele-AI/doc-ops-mcp': 140,
    'matbeedotcom/libreoffice-document-converter': 37, 'alam00000/bentopdf': 16591, 'sverrejb/docxide-pdf': 30,
    'tensorbee/rdocx': 44, 'developer0hye/office2pdf': 153, 'nerdy-pro/dxpdf': 57, 'bgreenwell/doxx': 3798,
    'stemma-sh/stemma': 25, 'storytold/wordcraft': 18901, 'AstraBert/PdfItDown': 253, 'houfu/redlines': 162,
    '4thel00z/docboss': 5, 'dealfluence/adeu': 175, 'unoconv/unoserver': 948, 'pymupdf/PyMuPDF': 11241,
    'EvotecIT/OfficeIMO': 754, 'mini-software/MiniPdf': 518, 'ibisjp/ibis-office': 640, 'moalhaddar/docx-to-pdf': 83,
    'Bansnetsajak007/docx2pdf-converter': 33, 'ranuts/document': 2047, 'gotenberg/gotenberg': 13708,
    'plutext/docx4j': 2387, 'opensagres/xdocreport': 1305, 'genspark-ai/genoffice': 13289, 'jgm/pandoc': 47165, 'osolmaz/f-office': 49, 'weavon/weavon': 722,
    'LibreOffice/core': 4731, 'gitcode.com/dnrops/libreoffice_convert_rust': None,
}

# (lane, track, tool, package@version, repo, runtime, lang, wasm, engine)
C, RL = 'convert', 'redline'
L = [
    # conversion
    ('docxide-pdf-0.23.0', C, 'docxide-pdf', 'docxide-pdf 0.23.0 (crates.io)', 'sverrejb/docxide-pdf', 'native', 'rust', False, 'own'),
    ('docxide-pdf-0.23.0-markup', C, 'docxide-pdf', 'docxide-pdf 0.23.0 (crates.io; --markup)', 'sverrejb/docxide-pdf', 'native', 'rust', False, 'own'),
    ('rdocx-0.17.0', C, 'rdocx', 'rdocx-cli 0.17.0 (crates.io)', 'tensorbee/rdocx', 'native', 'rust', False, 'own'),
    ('rdocx-0.17.0-markup', C, 'rdocx', 'rdocx-cli 0.17.0 (crates.io; --revision-view tracked)', 'tensorbee/rdocx', 'native', 'rust', False, 'own'),
    ('office2pdf-0.11.1', C, 'office2pdf', 'office2pdf-cli 0.11.1 (crates.io)', 'developer0hye/office2pdf', 'native', 'rust', False, 'own'),
    ('dxpdf-0.8.1', C, 'dxpdf', 'dxpdf 0.8.1 (crates.io)', 'nerdy-pro/dxpdf', 'native', 'rust', False, 'own'),
    ('doxx-0.1.4', C, 'doxx', 'doxx 0.1.4 (crates.io)', 'bgreenwell/doxx', 'native', 'rust', False, 'own'),
    ('libreoffice_convert_rust-0.1.0', C, 'libreoffice_convert_rust', 'libreoffice_convert_rust 0.1.0 (crates.io)', 'gitcode.com/dnrops/libreoffice_convert_rust', 'native', 'rust', False, 'libreoffice'),
    ('wordcraft-cli-0.19.1', C, 'wordcraft', 'wordcraft-cli 0.19.1 (GitHub release)', 'storytold/wordcraft', 'native', 'rust', False, 'own'),
    ('calibre-9.19.0', C, 'calibre', 'calibre 9.19.0 (macOS release, ebook-convert, document page setup)', 'kovidgoyal/calibre', 'native', 'python', False, 'own'),
    ('calibre-9.19.0-default', C, 'calibre', 'calibre 9.19.0 (macOS release, ebook-convert, defaults)', 'kovidgoyal/calibre', 'native', 'python', False, 'own'),
    ('phpword-1.4.0-mpdf', C, 'PHPWord', 'phpoffice/phpword 1.4.0 (Packagist) + mpdf 8.3.2', 'PHPOffice/PHPWord', 'docker', 'php', False, 'own'),
    ('shiva-1.4.9', C, 'shiva', 'shiva 1.4.9 (CLI built from git 2ef25a52)', 'igumnoff/shiva', 'native', 'rust', False, 'typst'),
    ('edentext-0.16.0', C, 'EdenText', '@edentext/app 0.16.0 (embed API, raster PDF)', 'stffnb/edentext', 'browser', 'ts', False, 'own'),
    ('edentext-0.16.0-vector', C, 'EdenText', 'EdenText 0.16.0 desktop (Vector PDF beta)', 'stffnb/edentext', 'electron', 'ts', False, 'own'),
    ('vibeoffice-2026.11.22', C, 'VibeOffice', 'VibeOffice Quire v2026.11.22-6657e9 (web app)', 'tcchen2026/VibeOffice', 'browser', 'ts', False, 'own'),
    ('abiword-3.0.8', C, 'AbiWord', 'AbiWord 3.0.8 (Alpine edge package, Docker)', 'AbiWord/abiword', 'docker', 'cpp', False, 'own'),
    ('calligra-26.08.3', C, 'Calligra', 'Calligra 26.08.3 (Alpine edge package, Docker)', 'KDE/calligra', 'docker', 'cpp', False, 'own'),
    ('stirling-pdf-3.5.0', C, 'Stirling-PDF', 'Stirling-PDF 3.5.0 (Docker, fat; Stirling Office Convert 0.5.0)', 'Stirling-Tools/Stirling-PDF', 'docker', 'java', False, 'own'),
    ('convertx-0.20.0', C, 'ConvertX', 'ConvertX 0.20.0 (Docker)', 'C4illin/ConvertX', 'docker', 'cpp', False, 'libreoffice'),
    ('carbone-5.18.0', C, 'Carbone', 'Carbone 5.18.0 CE (Docker, LibreOffice)', 'carboneio/carbone', 'docker', 'cpp', False, 'libreoffice'),
    ('carbone-5.18.0-ice', C, 'Carbone', 'Carbone 5.18.0 CE (Docker, Carbone ICE)', 'carboneio/carbone', 'docker', 'closed', False, 'own'),
    ('carbone-5.18.0-onlyoffice', C, 'Carbone', 'Carbone 5.18.0 CE (Docker, OnlyOffice 9.0)', 'carboneio/carbone', 'docker', 'cpp', False, 'onlyoffice'),
    ('onlyoffice-docs-10.0.0.1', C, 'ONLYOFFICE Docs', 'ONLYOFFICE Docs Community 10.0.0.1 (Docker, Conversion API)', 'ONLYOFFICE/DocumentServer', 'docker', 'cpp', False, 'own'),
    ('euro-office-9.3.8', C, 'Euro-Office', 'Euro-Office DocumentServer 9.3.8 (Docker, Conversion API; ONLYOFFICE fork)', 'Euro-Office/DocumentServer', 'docker', 'cpp', False, 'onlyoffice'),
    ('collabora-code-26.04.6.2', C, 'Collabora Online', 'Collabora Online CODE 26.04.6.2 (Docker, convert-to API; LibreOffice-based)', 'CollaboraOnline/online', 'docker', 'cpp', False, 'libreoffice'),
    ('jodconverter-5.1.1', C, 'jodconverter', 'jodconverter-cli 5.1.1 (LibreOffice 26.8.3)', 'jodconverter/jodconverter', 'java', 'cpp', False, 'libreoffice'),
    ('ibisoffice-0.8.10', C, 'ibisOffice', 'ibisOffice 0.8.10 (macOS release)', 'ibisjp/ibis-office', 'native', 'rust', False, 'own'),
    ('pdfitdown-4.2.0', C, 'pdfitdown', 'pdfitdown 4.2.0 (PyPI)', 'AstraBert/PdfItDown', 'python', 'rust', False, 'own'),
    ('docboss-0.3.0', C, 'docboss', 'docboss 0.3.0 (PyPI)', '4thel00z/docboss', 'python', 'rust', False, 'own'),
    ('pymupdf-pro-1.28.2', C, 'PyMuPDF Office', 'pymupdfpro 1.28.2 (PyPI, unlicensed: first 3 pages)', 'pymupdf/PyMuPDF', 'python', 'c', False, 'own'),
    ('soffice-26.8.3', C, 'LibreOffice', 'LibreOffice 26.8.3 (soffice --convert-to pdf)', 'LibreOffice/core', 'native', 'cpp', False, 'own'),
    ('gotenberg-9.11.1', C, 'gotenberg', 'gotenberg 9.11.1 (Docker)', 'gotenberg/gotenberg', 'docker', 'cpp', False, 'libreoffice'),
    ('gotenberg-9.11.1-markup', C, 'gotenberg', 'gotenberg 9.11.1 (Docker; showTrackedChanges=true)', 'gotenberg/gotenberg', 'docker', 'cpp', False, 'libreoffice'),
    ('moalhaddar-docx-to-pdf-b532f3a', C, 'moalhaddar/docx-to-pdf', 'docx-to-pdf b532f3a (Docker)', 'moalhaddar/docx-to-pdf', 'docker', 'cpp', False, 'libreoffice'),
    # docx2pdf-converter-2.1.1 (its macOS path, textutil) writes no PDF at all: 0/1000 by platform, not ranked;
    # its Linux path (unoconv) is the lane. Its Windows path drives Word itself, the oracle.
    ('docx2pdf-converter-2.1.1-linux', C, 'docx2pdf-converter', 'docx2pdf-converter 2.1.1 (npm, Linux: unoconv)', 'Bansnetsajak007/docx2pdf-converter', 'node', 'ts', False, 'libreoffice'),
    ('libreoffice-wasm-2.7.2', C, 'libreoffice-converter (bentopdf)', '@matbee/libreoffice-converter 2.7.2 (npm; bentopdf 2.8.12 engine)', 'matbeedotcom/libreoffice-document-converter', 'node', 'cpp', True, 'libreoffice'),
    ('minipdf-0.43.2', C, 'MiniPdf', 'MiniPdf.Cli 0.43.2 (NuGet)', 'mini-software/MiniPdf', 'dotnet', 'csharp', False, 'own'),
    ('officeimo-3.6.2', C, 'OfficeIMO', 'OfficeIMO.Word.Pdf 3.6.2 (NuGet)', 'EvotecIT/OfficeIMO', 'dotnet', 'csharp', False, 'own'),
    ('docx4j-17.3.7', C, 'docx4j', 'docx4j 17.3.7 (Maven Central)', 'plutext/docx4j', 'java', 'java', False, 'own'),
    ('xdocreport-2.2.0', C, 'XDocReport', 'fr.opensagres.poi.xwpf.converter.pdf 2.2.0 (Maven Central)', 'opensagres/xdocreport', 'java', 'java', False, 'own'),
    ('pandoc-3.14', C, 'pandoc', 'pandoc 3.14 + typst 0.15.1', 'jgm/pandoc', 'native', 'haskell', False, 'typst'),
    ('pandoc-3.14-tectonic', C, 'pandoc', 'pandoc 3.14 + Tectonic 0.17.0', 'jgm/pandoc', 'native', 'haskell', False, 'tectonic'),
    ('pandoc-3.14-weasyprint', C, 'pandoc', 'pandoc 3.14 + WeasyPrint 70.0', 'jgm/pandoc', 'native', 'haskell', False, 'weasyprint'),
    ('f-office-0.4.2', C, 'F-Office', 'f-office 0.4.2 (foffice CLI, GitHub release)', 'osolmaz/f-office', 'native', 'rust', False, 'own'),
    ('f-office-0.4.2-mcp', C, 'F-Office', 'f-office 0.4.2 (foffice mcp, GitHub release)', 'osolmaz/f-office', 'native', 'rust', False, 'own'),
    ('f-office-core-0.4.2-node', C, 'F-Office', '@f-office/core 0.4.2 (npm, WebAssembly in Node)', 'osolmaz/f-office', 'node', 'rust', True, 'own'),
    ('f-office-core-0.4.2-browser', C, 'F-Office', '@f-office/core 0.4.2 (npm, WebAssembly in Chromium)', 'osolmaz/f-office', 'browser', 'rust', True, 'own'),
    ('weavon-0.2.0', C, 'Weavon', 'weavon 0.2.0 (CLI, GitHub release, embedded PDF engine)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    # next edition (2027-01), not benched yet: ('weavon-0.3.0', C, 'Weavon', 'weavon 0.3.0 (CLI, GitHub release, embedded PDF engine)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    ('weavon-0.2.0-mcp', C, 'Weavon', 'weavon 0.2.0 (weavon mcp, GitHub release)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    # next edition (2027-01), not benched yet: ('weavon-0.3.0-mcp', C, 'Weavon', 'weavon 0.3.0 (weavon mcp, GitHub release)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    ('genoffice-0.14.96', C, 'GenOffice', 'GenOffice 0.14.96 (macOS release, CLI)', 'genspark-ai/genoffice', 'electron', 'ts', False, 'own'),
    # requested versions, added 2026-12-17/18 (docs/REQUESTS_20261216.md); same classes as the tool's earlier lanes
    ('docxide-pdf-0.23.2-fonts', C, 'docxide-pdf', 'docxide-pdf 0.23.2 (crates.io; --fonts Word.app DFonts + Office CloudFonts)', 'sverrejb/docxide-pdf', 'native', 'rust', False, 'own'),
    ('docxide-pdf-0.23.2-fonts-markup', C, 'docxide-pdf', 'docxide-pdf 0.23.2 (crates.io; --markup, --fonts Word.app DFonts + Office CloudFonts)', 'sverrejb/docxide-pdf', 'native', 'rust', False, 'own'),
    ('rdocx-0.18.0-sysfonts', C, 'rdocx', 'rdocx-cli 0.18.0 (crates.io; --system-fonts)', 'tensorbee/rdocx', 'native', 'rust', False, 'own'),
    ('rdocx-0.18.0-sysfonts-markup', C, 'rdocx', 'rdocx-cli 0.18.0 (crates.io; --system-fonts, --revision-view tracked)', 'tensorbee/rdocx', 'native', 'rust', False, 'own'),
    ('ibisoffice-0.8.12', C, 'ibisOffice', 'ibisOffice 0.8.12 (macOS release)', 'ibisjp/ibis-office', 'native', 'rust', False, 'own'),
    ('pymupdf-office-2.2', C, 'PyMuPDF Office', 'pymupdf-office 2.2 (PyPI, unlicensed: first 3 pages)', 'pymupdf/PyMuPDF', 'python', 'c', False, 'own'),
    ('gotenberg-9.15.0', C, 'gotenberg', 'gotenberg 9.15.0 (Docker)', 'gotenberg/gotenberg', 'docker', 'cpp', False, 'libreoffice'),
    ('gotenberg-9.15.0-markup', C, 'gotenberg', 'gotenberg 9.15.0 (Docker; showTrackedChanges=true)', 'gotenberg/gotenberg', 'docker', 'cpp', False, 'libreoffice'),
    ('docx2pdf-converter-c13fb94-linux', C, 'docx2pdf-converter', 'docx2pdf-converter c13fb94 (git, Linux: run-libreoffice.js)', 'Bansnetsajak007/docx2pdf-converter', 'node', 'ts', False, 'libreoffice'),
    ('docx4j-17.3.9', C, 'docx4j', 'docx4j 17.3.9 (Maven Central)', 'plutext/docx4j', 'java', 'java', False, 'own'),
    # promised in the replies of 2026-12-22 (officeimo#4317, carbone#267, docx4j#709)
    ('docx4j-17.3.9-configured', C, 'docx4j', "docx4j 17.3.9 (its maintainer's settings)", 'plutext/docx4j', 'java', 'java', False, 'own'),
    ('officeimo-4.0.1', C, 'OfficeIMO', 'OfficeIMO.Word.Pdf 4.0.1 (NuGet)', 'EvotecIT/OfficeIMO', 'dotnet', 'csharp', False, 'own'),
    ('carbone-5.20.0', C, 'Carbone', 'Carbone 5.20.0 CE (Docker, LibreOffice)', 'carboneio/carbone', 'docker', 'cpp', False, 'libreoffice'),
    ('carbone-5.20.0-ice', C, 'Carbone', 'Carbone 5.20.0 CE (Docker, Carbone ICE)', 'carboneio/carbone', 'docker', 'closed', False, 'own'),
    ('carbone-5.20.0-ice-fonts', C, 'Carbone', 'Carbone 5.20.0 CE (Docker, Carbone ICE, -fonts image)', 'carboneio/carbone', 'docker', 'closed', False, 'own'),
    ('carbone-5.20.0-onlyoffice', C, 'Carbone', 'Carbone 5.20.0 CE (Docker, OnlyOffice)', 'carboneio/carbone', 'docker', 'cpp', False, 'onlyoffice'),
    ('weavon-0.3.0', C, 'Weavon', 'weavon 0.3.0 (CLI, GitHub release, embedded PDF engine)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    ('weavon-0.3.1', C, 'Weavon', 'weavon 0.3.1 (CLI, GitHub release, embedded PDF engine)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    ('weavon-0.3.1-mcp', C, 'Weavon', 'weavon 0.3.1 (weavon mcp, GitHub release)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    ('genoffice-0.14.953', C, 'GenOffice', 'GenOffice 0.14.953 (macOS release, CLI)', 'genspark-ai/genoffice', 'electron', 'ts', False, 'own'),
    ('docxodus-17.1.0', C, 'docxodus', 'docxodus 17.1.0 (npm, .NET in WASM, Node)', 'JSv4/Docxodus', 'node', 'csharp', True, 'own'),
    ('docxodus-17.1.0-docxodus-style', C, 'docxodus', 'docxodus 17.1.0 (npm, docxodus style)', 'JSv4/Docxodus', 'node', 'csharp', True, 'own'),
    ('docxodus-viewer-0.8.0', C, 'react-docxodus-viewer', 'react-docxodus-viewer 0.8.0 (npm, browser)', 'JSv4/react-docxodus-viewer', 'browser', 'csharp', True, 'docxodus'),
    ('docxodus-viewer-0.8.0-default', C, 'react-docxodus-viewer', 'react-docxodus-viewer 0.8.0 (npm, browser, defaults)', 'JSv4/react-docxodus-viewer', 'browser', 'csharp', True, 'docxodus'),
    ('folio-react-0.42.8', C, 'folio', '@stll/folio-react 0.42.8 (npm, browser)', 'stella/folio', 'browser', 'ts', False, 'own'),
    ('superdoc-editor-2.37.0', C, 'SuperDoc', 'superdoc 2.37.0 (npm editor, browser)', 'superdoc/docx-editor', 'browser', 'ts', False, 'own'),
    ('superdoc-editor-2.37.0-default', C, 'SuperDoc', 'superdoc 2.37.0 (npm editor, browser, defaults)', 'superdoc/docx-editor', 'browser', 'ts', False, 'own'),
    ('docx-editor-2.42.1', C, 'EigenPal docx-editor', '@docx-editor.dev/docx-to-pdf 2.42.1 exportPdf (npm, Node; strict default)', 'eigenpal/docx-editor', 'node', 'ts', False, 'own'),
    ('docx-editor-2.42.1-best-effort', C, 'EigenPal docx-editor', '@docx-editor.dev/docx-to-pdf 2.42.1 exportPdf (npm, Node; fidelityPolicy best-effort)', 'eigenpal/docx-editor', 'node', 'ts', False, 'own'),
    ('docx-preview-0.4.1', C, 'docx-preview', 'docx-preview 0.4.1 (npm, browser)', 'VolodymyrBaydalka/docxjs', 'browser', 'ts', False, 'own'),
    ('ranuts-document-0.0.9', C, 'ranuts/document', 'ranuts/document 0.0.9 (browser, OnlyOffice x2t in WASM)', 'ranuts/document', 'browser', 'cpp', True, 'onlyoffice'),
    ('doc-ops-mcp-0.3.8', C, 'doc-ops-mcp', 'doc-ops-mcp 0.3.8 (npm MCP; HTML printed by Chromium)', 'Tele-AI/doc-ops-mcp', 'node', 'ts', False, 'own'),
    ('jubarte-0.21.0', C, 'jubarte', 'jubarte 0.21.0 (release CLI)', 'jandira-tech/jubarte', 'native', 'rust', False, 'own'),
    ('jubarte-0.21.0-python', C, 'jubarte', 'jubarte-docx 0.21.0 (PyPI)', 'jandira-tech/jubarte', 'python', 'rust', False, 'own'),
    ('jubarte-0.21.0-mcp-python', C, 'jubarte', 'jubarte-docx[mcp] 0.21.0', 'jandira-tech/jubarte', 'python', 'rust', False, 'own'),
    ('jubarte-0.21.0-mcp-rust', C, 'jubarte', 'jubarte 0.21.0 (jubarte mcp)', 'jandira-tech/jubarte', 'native', 'rust', False, 'own'),
    ('jubarte-0.21.0-wasm-node', C, 'jubarte', 'jubarte-wasm 0.21.0 (npm, Node)', 'jandira-tech/jubarte', 'node', 'rust', True, 'own'),
    ('jubarte-0.21.0-wasm-browser', C, 'jubarte', 'jubarte-wasm 0.21.0 (npm, browser)', 'jandira-tech/jubarte', 'browser', 'rust', True, 'own'),
    ('jubarte-js-0.2.0', C, 'jubarte-js', 'jubarte-js 0.2.0 (Node)', 'jandira-tech/jubarte', 'node', 'ts', False, 'own'),
    ('jubarte-js-0.2.0-browser', C, 'jubarte-js', 'jubarte-js 0.2.0 (browser)', 'jandira-tech/jubarte', 'browser', 'ts', False, 'own'),
    ('jubarte-js-0.2.0-mcp', C, 'jubarte-js', 'jubarte-js 0.2.0 (MCP)', 'jandira-tech/jubarte', 'node', 'ts', False, 'own'),
    # redline
    ('docxodus-17.1.0', RL, 'docxodus', 'docxodus 17.1.0 (npm, .NET in WASM, Node)', 'JSv4/Docxodus', 'node', 'csharp', True, 'own'),
    ('docxodus-17.1.0-browser', RL, 'docxodus', 'docxodus 17.1.0 (npm, .NET in WASM, browser)', 'JSv4/Docxodus', 'browser', 'csharp', True, 'own'),
    ('docxodus-csharp-17.1.0', RL, 'docxodus', 'Docxodus 17.1.0 (NuGet, .NET)', 'JSv4/Docxodus', 'dotnet', 'csharp', False, 'own'),
    ('docxodus-csharp-17.1.0-readme-api', RL, 'docxodus', 'Docxodus 17.1.0 (NuGet, README API)', 'JSv4/Docxodus', 'dotnet', 'csharp', False, 'own'),
    ('python-redlines-3.0.0-docxodus', RL, 'python-redlines', 'python-redlines 3.0.0 (PyPI, Docxodus 17.0.0)', 'JSv4/Python-Redlines', 'python', 'csharp', False, 'docxodus'),
    ('python-redlines-3.0.0-ooxmlpowertools', RL, 'python-redlines', 'python-redlines 3.0.0 (PyPI, Open-XML-PowerTools)', 'JSv4/Python-Redlines', 'python', 'csharp', False, 'ooxmlpowertools'),
    ('wordcraft-0.19.1', RL, 'wordcraft', 'wordcraft-cli 0.19.1 (GitHub release)', 'storytold/wordcraft', 'native', 'rust', False, 'own'),
    ('stemma-0.9.0', RL, 'stemma', 'stemma-cli 0.9.0 (crates.io)', 'stemma-sh/stemma', 'native', 'rust', False, 'own'),
    ('redlines-0.6.2', RL, 'redlines', 'redlines 0.6.2 (PyPI)', 'houfu/redlines', 'python', 'python', False, 'own'),
    ('adeu-4.2.1', RL, 'adeu', 'adeu 4.2.1 (PyPI)', 'dealfluence/adeu', 'python', 'python', False, 'own'),
    ('betteroffice-0.6.1', RL, 'BetterOffice', '@betteroffice/docx 0.6.1 (npm)', 'openooxml/betteroffice', 'node', 'rust', True, 'own'),
    ('paper-docx-0.2.1', RL, 'paper-docx', 'paper-docx 0.2.1 (PyPI)', 'paper-instruments/paper-docx', 'python', 'python', False, 'own'),
    ('weavon-0.2.0', RL, 'Weavon', 'weavon 0.2.0 (CLI `weavon diff`, GitHub release)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    # next edition (2027-01), not benched yet: ('weavon-0.3.0', RL, 'Weavon', 'weavon 0.3.0 (CLI `weavon diff`, GitHub release)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    ('unoserver-3.7', RL, 'unoserver', 'unoserver 3.7 (PyPI, LibreOffice 26.8.3)', 'unoconv/unoserver', 'python', 'cpp', False, 'libreoffice'),
    ('docx-redline-js-0.11.3', RL, 'docx-redline-js', '@ansonlai/docx-redline-js 0.11.3 (npm)', 'AnsonLai/docx-redline-js', 'node', 'ts', False, 'own'),
    ('folio-0.89.0', RL, 'folio', '@stll/folio-core 0.89.0 (npm, compareDocx strict)', 'stella/folio', 'node', 'ts', False, 'own'),
    ('folio-0.89.0-emit', RL, 'folio', '@stll/folio-core 0.89.0 (npm, compareDocx emit)', 'stella/folio', 'node', 'ts', False, 'own'),
    ('safe-docx-0.26.1', RL, 'safe-docx', '@usejunior/docx-compare 0.26.1 (npm)', 'UseJunior/safe-docx', 'node', 'ts', False, 'own'),
    ('safe-docx-0.26.1-mcp', RL, 'safe-docx', '@usejunior/safe-docx 0.26.1 (MCP)', 'UseJunior/safe-docx', 'node', 'ts', False, 'own'),
    ('superdoc-2.34.0', RL, 'SuperDoc', 'superdoc-sdk 2.34.0 (PyPI)', 'superdoc/docx-editor', 'python', 'ts', False, 'superdoc-runtime'),
    ('superdoc-node-2.34.0', RL, 'SuperDoc', '@superdoc/sdk 2.34.0 (npm, Node)', 'superdoc/docx-editor', 'node', 'ts', False, 'own'),
    ('superdoc-rust-2.34.0', RL, 'SuperDoc', 'superdoc-sdk 2.34.0 (crates.io)', 'superdoc/docx-editor', 'native', 'ts', False, 'superdoc-runtime'),
    ('docx-editor-2.42.1', RL, 'EigenPal docx-editor', '@docx-editor.dev/pro 2.42.1 compareDocuments', 'eigenpal/docx-editor', 'node', 'ts', False, 'own'),
    ('genoffice-0.14.96', RL, 'GenOffice', 'GenOffice 0.14.96 (macOS release, docs compare)', 'genspark-ai/genoffice', 'electron', 'ts', False, 'own'),
    # requested versions, added 2026-12-18 (docs/REQUESTS_20261216.md)
    ('weavon-0.3.1', RL, 'Weavon', 'weavon 0.3.1 (CLI `weavon diff`, GitHub release)', 'weavon/weavon', 'native', 'rust', False, 'own'),
    ('genoffice-0.14.953', RL, 'GenOffice', 'GenOffice 0.14.953 (macOS release, docs compare)', 'genspark-ai/genoffice', 'electron', 'ts', False, 'own'),
    ('rdocx-0.18.0', RL, 'rdocx', 'rdocx-cli 0.18.0 (crates.io, `rdocx compare`, strict custody)', 'tensorbee/rdocx', 'native', 'rust', False, 'own'),
    ('rdocx-0.18.0-best-effort', RL, 'rdocx', 'rdocx-cli 0.18.0 (crates.io, `rdocx compare`, best effort)', 'tensorbee/rdocx', 'native', 'rust', False, 'own'),
    ('jubarte-0.21.0-cli', RL, 'jubarte', 'jubarte 0.21.0 (release CLI)', 'jandira-tech/jubarte', 'native', 'rust', False, 'own'),
    ('jubarte-0.21.0-inproc', RL, 'jubarte', 'jubarte 0.21.0 (inproc)', 'jandira-tech/jubarte', 'native', 'rust', False, 'own'),
    ('jubarte-0.21.0-python', RL, 'jubarte', 'jubarte-docx 0.21.0 (PyPI)', 'jandira-tech/jubarte', 'python', 'rust', False, 'own'),
    ('jubarte-0.21.0-mcp-python', RL, 'jubarte', 'jubarte-docx[mcp] 0.21.0', 'jandira-tech/jubarte', 'python', 'rust', False, 'own'),
    ('jubarte-0.21.0-mcp-rust', RL, 'jubarte', 'jubarte 0.21.0 (jubarte mcp)', 'jandira-tech/jubarte', 'native', 'rust', False, 'own'),
    ('jubarte-0.21.0-wasm-node', RL, 'jubarte', 'jubarte-wasm 0.21.0 (npm, Node)', 'jandira-tech/jubarte', 'node', 'rust', True, 'own'),
    ('jubarte-0.21.0-wasm-browser', RL, 'jubarte', 'jubarte-wasm 0.21.0 (npm, browser)', 'jandira-tech/jubarte', 'browser', 'rust', True, 'own'),
    ('jubarte-js-0.2.0-lossless', RL, 'jubarte-js', 'jubarte-js 0.2.0 (Node, lossless)', 'jandira-tech/jubarte', 'node', 'ts', False, 'own'),
    ('jubarte-js-0.2.0-ast', RL, 'jubarte-js', 'jubarte-js 0.2.0 (Node, AST)', 'jandira-tech/jubarte', 'node', 'ts', False, 'own'),
    ('jubarte-js-0.2.0-lossless-browser', RL, 'jubarte-js', 'jubarte-js 0.2.0 (browser, lossless)', 'jandira-tech/jubarte', 'browser', 'ts', False, 'own'),
    ('jubarte-js-0.2.0-ast-browser', RL, 'jubarte-js', 'jubarte-js 0.2.0 (browser, AST)', 'jandira-tech/jubarte', 'browser', 'ts', False, 'own'),
    ('jubarte-js-0.2.0-mcp', RL, 'jubarte-js', 'jubarte-js 0.2.0 (MCP)', 'jandira-tech/jubarte', 'node', 'ts', False, 'own'),
    ('null-baseline', RL, 'null-baseline', 'calibration: the base document unchanged', None, 'native', None, False, 'own'),
    ('word-identity', RL, 'word-identity', 'calibration: Word compare itself', None, 'native', None, False, 'own'),
]
CAL = {'null-baseline', 'word-identity'}


def main() -> None:
    rows = []
    for lane, track, tool, pkg, repo, runtime, lang, wasm, engine in L:
        rows.append({'lane': lane, 'track': track, 'tool': tool, 'package': pkg, 'repo': repo,
                     'stars': REPO_STARS.get(repo) if repo else None, 'runtime': runtime, 'lang': lang,
                     'wasm': wasm, 'engine': engine, 'jubarte': tool in ('jubarte', 'jubarte-js'),
                     'calibration': lane in CAL})
    out = Path('results/edition_2612/lanes_meta.json')
    out.write_text(json.dumps(rows, indent=1) + '\n')
    print(f'{len(rows)} lanes -> {out}')


if __name__ == '__main__':
    main()
