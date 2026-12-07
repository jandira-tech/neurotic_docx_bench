"""Put the edition's scored redline lanes into the bench's pages.

    uv run python results/edition_2612/publish.py [--report]

Adds a ``results/redlines_0929_full/versions.json`` label for every edition lane that has its
``scores_<lane>_set-redline_1000.json`` (``to_scores_jsonl.py`` reads one scores file per label, so a
lane is labelled only once it is scored), then runs ``to_scores_jsonl.py`` (redline, accept_all and
reject_all lines) and, with ``--report``, ``bench report`` and the edition's own REPORT.md.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

R = Path('results/redlines_0929_full')
LABELS = {
    'jubarte-0.21.0-cli': 'jubarte 0.21.0 (release CLI; set redline_1000)',
    'jubarte-0.21.0-inproc': 'jubarte 0.21.0 (inproc worker; set redline_1000)',
    'jubarte-0.21.0-wasm-node': 'jubarte-wasm 0.21.0 (npm, Node; set redline_1000)',
    'jubarte-0.21.0-wasm-browser': 'jubarte-wasm 0.21.0 (npm, Chromium; set redline_1000)',
    'jubarte-0.21.0-python': 'jubarte-docx 0.21.0 (PyPI; set redline_1000)',
    'jubarte-0.21.0-mcp-python': 'jubarte-docx[mcp] 0.21.0 (MCP; set redline_1000)',
    'jubarte-0.21.0-mcp-rust': 'jubarte 0.21.0 (jubarte mcp; set redline_1000)',
    'jubarte-js-0.2.0-lossless': 'jubarte-js 0.2.0 @1b3a4614 (Node, lossless; set redline_1000)',
    'jubarte-js-0.2.0-ast': 'jubarte-js 0.2.0 @1b3a4614 (Node, AST; set redline_1000)',
    'jubarte-js-0.2.0-lossless-browser': 'jubarte-js 0.2.0 @1b3a4614 (Chromium, lossless; set redline_1000)',
    'jubarte-js-0.2.0-ast-browser': 'jubarte-js 0.2.0 @1b3a4614 (Chromium, AST; set redline_1000)',
    'jubarte-js-0.2.0-mcp': 'jubarte-js 0.2.0 @1b3a4614 (MCP; set redline_1000)',
    'docxodus-17.1.0': 'docxodus 17.1.0 (npm/WASM, Node; set redline_1000)',
    'docxodus-17.1.0-browser': 'docxodus 17.1.0 (npm/WASM, Chromium; set redline_1000)',
    'docxodus-csharp-17.1.0': 'Docxodus 17.1.0 (NuGet, C#; set redline_1000)',
    'python-redlines-3.0.0-docxodus': 'python-redlines 3.0.0 (Docxodus 17.0.0; set redline_1000)',
    'python-redlines-3.0.0-ooxmlpowertools': 'python-redlines 3.0.0 (Open-XML-PowerTools; set redline_1000)',
    'folio-0.89.0': 'folio-core 0.89.0 (strict; set redline_1000)',
    'folio-0.89.0-emit': 'folio-core 0.89.0 (onUnverified emit; set redline_1000)',
    'superdoc-2.34.0': 'superdoc-sdk 2.34.0 (PyPI; set redline_1000)',
    'superdoc-rust-2.34.0': 'superdoc-sdk 2.34.0 (crates.io, Rust; set redline_1000)',
    'superdoc-node-2.34.0': '@superdoc/sdk 2.34.0 (npm; set redline_1000)',
    'docx-editor-2.42.1': '@docx-editor.dev/pro 2.42.1 compareDocuments (set redline_1000)',
    'stemma-0.9.0': 'stemma 0.9.0 (set redline_1000)',
    'safe-docx-0.26.1': 'safe-docx 0.26.1 (npm @usejunior/docx-compare; set redline_1000)',
    'safe-docx-0.26.1-mcp': 'safe-docx 0.26.1 (MCP; set redline_1000)',
    'wordcraft-0.19.1': 'wordcraft-cli 0.19.1 (set redline_1000)',
    'redlines-0.6.2': 'redlines 0.6.2 + nupunkt 0.8.0 (set redline_1000)',
    'docx-redline-js-0.11.3': 'docx-redline-js 0.11.3 (text reconciliation; set redline_1000)',
    'apryse-12.3.0': 'apryse-sdk 12.3.0 (set redline_1000)',
    'null-baseline': "base document unchanged (calibration; set redline_1000)",
    'word-identity': "Word's own compare re-exported (calibration; set redline_1000)",
}


def main() -> None:
    versions = json.loads((R / 'versions.json').read_text())
    added = []
    for lane, label in LABELS.items():
        if (R / f'scores_{lane}_set-redline_1000.json').is_file() and versions.get(lane) != label:
            versions[lane] = label
            added.append(lane)
    (R / 'versions.json').write_text(json.dumps(versions, indent=1) + '\n')
    print(f'labelled {len(added)}: {", ".join(added) or "none"}')
    subprocess.run(['uv', 'run', 'python', str(R / 'to_scores_jsonl.py')], check=True)
    if '--report' in sys.argv:
        subprocess.run(['uv', 'run', 'bench', 'report'], check=True)
        subprocess.run(['uv', 'run', 'python', 'results/edition_2612/report.py'], check=True)


if __name__ == '__main__':
    main()
