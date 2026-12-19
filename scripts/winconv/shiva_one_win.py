r"""Windows copy of results/edition_2612/shiva_one.sh: shiva 1.4.9 (cli/ crate at 2ef25a52, built on the VM by
scripts/winconv/cargo_build.ps1) as the README's "Shiva CLI" runs it, `shiva <in> <out>`, no options. Its typst PDF
writer loads ./fonts from the working directory (and downloads them when the folder is missing), so it runs from the
install dir, whose fonts/ holds the 25 files of the pinned checkout's lib/fonts. Usage: shiva_one_win.py <in> <out>"""
import subprocess, sys
from pathlib import Path

D = Path(r"C:\ndbwin\tools\shiva-1.4.9")
src, out = (str(Path(a).resolve()) for a in sys.argv[1:3])
sys.exit(subprocess.run([str(D / "bin" / "shiva.exe"), src, out], cwd=D).returncode)
