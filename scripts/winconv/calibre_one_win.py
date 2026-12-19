r"""results/edition_2612/calibre_one.py on Windows: the same page-setup arguments, built by that file's own main(),
with the Windows calibre 9.19.0 ebook-convert and a child process (os.execve does not replace a process on
Windows: the caller would see the wrapper exit before ebook-convert finished).
    python calibre_one_win.py <in.docx> <out.pdf>"""
import os, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import calibre_one  # noqa: E402  (copied beside this file by setup_root.py)

calibre_one.EBOOK_CONVERT = Path(r"C:\ndbwin\tools\calibre\PFiles64\Calibre2\ebook-convert.exe")
calibre_one.APP = Path(r"C:\ndbwin\tools\calibre_cfg_app")  # CALIBRE_CONFIG_DIRECTORY = APP/config


def _run(path, args, env):
    sys.exit(subprocess.run(args, env=env).returncode)


calibre_one.os.execve = _run
calibre_one.main()
