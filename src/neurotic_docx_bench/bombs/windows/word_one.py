"""Windows side of the Word bombs lane: supervise one word_export.py run, print one JSON result.

Usage: python word_one.py <case.docx> <expected-sha256> <outdir> <wall_s> <rss_bytes>

Same contract as guard.guarded on the Mac: kill past the wall deadline or the RSS cap, keep 8 KiB stdout and
stderr tails. RSS is the sum of the exporter's process tree plus the one WINWORD.EXE the exporter reports (by its
uniquely captioned window); the endpoint's own Word processes are never touched. Run it in the interactive session
(a scheduled task, LogonType Interactive): Word will not open documents from a non-interactive SSH logon. The loopback
sink (sink.py, unchanged from the harness) counts fetches of the case URLs on 127.0.0.1:47613. Port 445 is the
machine's own SMB server and cannot be sunk here.
"""

import hashlib
import json
import re
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

import psutil

HERE = Path(__file__).resolve().parent
WORDPID = re.compile(rb"WORDPID (\d+)")
sys.path.insert(0, str(HERE))  # run with python -I: import only our own sink.py from here
from sink import Sink  # noqa: E402


def tree(pid: int) -> list[psutil.Process]:
    with suppress(psutil.NoSuchProcess):
        root = psutil.Process(pid)
        return [root, *root.children(recursive=True)]
    return []


def rss(procs) -> int:
    total = 0
    for p in procs:
        with suppress(psutil.NoSuchProcess, psutil.AccessDenied):
            total += p.memory_info().rss
    return total


def main() -> int:
    src, sha, outdir, wall_s, rss_cap = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
    if hashlib.sha256(src.read_bytes()).hexdigest() != sha:
        print(json.dumps({"setup": "preflight refusal", "stderr_tail": "case sha256 mismatch on Windows"}))
        return 0
    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / "document_byword.pdf"
    ours: dict[int, psutil.Process] = {}
    argv = [sys.executable, "-I", str(HERE / "word_export.py"), str(src), str(out)]
    event, peak = None, 0
    so, se = outdir / ".stdout", outdir / ".stderr"
    with Sink() as sink, so.open("wb") as fo, se.open("wb") as fe:
        start = time.monotonic()
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=fo, stderr=fe,
                                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        try:
            while proc.poll() is None:
                if time.monotonic() >= start + wall_s:
                    event = "timeout/hang"
                    break
                if not ours and (m := WORDPID.search(so.read_bytes()[:4096])):
                    with suppress(psutil.NoSuchProcess):
                        ours[int(m.group(1))] = psutil.Process(int(m.group(1)))
                used = rss(tree(proc.pid)) + rss(ours.values())
                peak = max(peak, used)
                if used > rss_cap:
                    event = "memory guard"
                    break
                time.sleep(0.1)
        finally:
            for p in [*tree(proc.pid), *ours.values()]:
                with suppress(psutil.NoSuchProcess):
                    p.kill()
            proc.wait()
            if not ours and (m := WORDPID.search(so.read_bytes()[:4096])):
                with suppress(psutil.NoSuchProcess):
                    psutil.Process(int(m.group(1))).kill()  # a Word that outlived a fast exporter
        wall = time.monotonic() - start
        requests = list(sink.requests)
        sink_error = sink.error
    tail = lambda p: p.read_bytes()[-8192:].decode("utf-8", "replace")
    left = sorted(str(p.relative_to(src.parent)) for p in src.parent.rglob("*") if p != src)
    result = dict(wall_s=wall, peak_rss=peak or None, guard=event,
                  exit_code=proc.returncode if event is None else None, signal=None,
                  stdout_tail=tail(so), stderr_tail=tail(se), sink_requests=requests,
                  files_beside_input=left, output=out.is_file(), word_pids=sorted(ours))
    if sink_error:
        result["sink_error"] = sink_error
    for p in (so, se):  # best effort: a handle may linger; the orchestrator removes the workspace anyway
        with suppress(OSError):
            p.unlink()
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
