"""The Word bombs lane on Windows (Contabo, Windows Server 2025, Word 16.0.17932 via COM).

Only this lane runs on Windows; every other lane runs on the Mac. Rows go to the same store with the same
schema as runner.attempt: the case bytes are pinned and sha-checked on both ends, the PDF comes back to the Mac
and is checked by the harness's own verifier, then finalize() classifies it.

Usage (from the bombs worktree): python -m neurotic_docx_bench.bombs.word_windows [--case Q4,X2] [--rss-mib 4096]
Needs CONTABO_WPS_LOGIN / CONTABO_WPS_IP in the environment; key-only SSH (BatchMode).
"""

import argparse
import json
import os
import shlex
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path

from .fixtures import HARNESS, trusted_input
from .guard import guarded
from .runner import CASES, CORPUS, STORE, append, finalize, host_command, pinned_sha

LANE = dict(lane="word-windows", track="convert", tool="Microsoft Word",
            package="Word 16.0.17932 (Office LTSC 2024 Pro Plus) on Windows Server 2025, COM SaveAs2 PDF",
            isolation="windows-host", reference=True)
REMOTE = r"C:\ndb-bombs"
LOCAL = Path(__file__).resolve().parent / "windows"
SSH = ["ssh", "-o", "BatchMode=yes", "-o", "PasswordAuthentication=no", "-o", "ConnectTimeout=15"]


def host() -> str:
    return f"{os.environ['CONTABO_WPS_LOGIN']}@{os.environ['CONTABO_WPS_IP']}"


def ps(command: str, timeout: float = 120) -> subprocess.CompletedProcess:
    return subprocess.run([*SSH, host(), command], capture_output=True, text=True, timeout=timeout)


def scp(*args: str, timeout: float = 600) -> None:
    subprocess.run(["scp", "-q", "-o", "BatchMode=yes", *args], check=True, timeout=timeout)


def interactive(remote: str, cmd: str, timeout: float) -> dict:
    """Run cmd as a one-off task in the logged-on Administrator's interactive session; return its JSON line.

    Word does not open documents from a non-interactive SSH logon, so the supervisor runs where the endpoint does.
    """
    task = "ndb-bombs-" + remote.rsplit("\\", 1)[-1]
    bat = f"{remote}\\run.cmd"
    script = (f"Set-Content -Encoding ascii {bat} -Value '@echo off','cd /d {REMOTE}',"
              f"'{cmd} 1> {remote}\\result.json 2> {remote}\\result.err'; "
              f"$a = New-ScheduledTaskAction -Execute cmd.exe -Argument '/c {bat}'; "
              "$p = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Highest; "
              f"Register-ScheduledTask -TaskName {task} -Action $a -Principal $p -Force | Out-Null; "
              f"Start-ScheduledTask -TaskName {task}")
    started = ps(script)
    if started.returncode:
        raise OSError(f"task start failed: {started.stderr[-2000:]}")
    deadline = time.monotonic() + timeout
    try:
        while time.monotonic() < deadline:
            time.sleep(2)
            # A task not yet started also reads Ready: done means not running AND the redirect file exists.
            state = ps(f"\"$((Get-ScheduledTask -TaskName {task}).State) $(Test-Path {remote}\\result.json)\"").stdout.strip()
            if state.endswith("True") and not state.startswith("Running"):
                break
        else:
            raise OSError("interactive task did not finish")
        res = ps(f"Get-Content -Raw {remote}\\result.json; '--ERR--'; Get-Content -Raw {remote}\\result.err")
        out, _, err = res.stdout.partition("--ERR--")
        lines = [ln for ln in out.strip().splitlines() if ln.startswith("{")]
        if not lines:
            raise OSError(f"no result (task state {state!r}): {err.strip()[-2000:]}")
        return json.loads(lines[-1])
    finally:
        ps(f"Stop-ScheduledTask -TaskName {task} -ErrorAction SilentlyContinue; "
           f"Unregister-ScheduledTask -TaskName {task} -Confirm:$false -ErrorAction SilentlyContinue")


def deploy() -> None:
    ps(f"New-Item -ItemType Directory -Force {REMOTE}, {REMOTE}\\work | Out-Null")
    scp(*(str(LOCAL / n) for n in ("word_one.py", "word_export.py", "sink.py")), f"{host()}:{REMOTE.replace(chr(92), '/')}/")


def one(cid: str, wall_s: float, rss_bytes: int) -> dict:
    base = cid
    row = dict(attempt=str(uuid.uuid4()), timestamp=datetime.now(UTC).isoformat(), case=cid,
               case_sha256=pinned_sha(cid), lane=LANE["lane"], tool=LANE["tool"], tool_version=LANE["package"],
               operation="convert", direction="convert", base=base, revised=None,
               limits={"wall_s": wall_s, "rss_bytes": rss_bytes}, isolation=LANE["isolation"], argv=[],
               network_policy="not launched", wall_s=None, peak_rss=None, cgroup_peak=None, exit_code=None,
               signal=None, oom_event=None, stderr_tail="", stdout_tail="", sink_requests=None, egress=None,
               files_outside_output=None, escape=None, escape_scope=None, output_sha256=None, verification=None,
               setup=None, guard=None)
    remote = f"{REMOTE}\\work\\{row['attempt']}"
    try:
        with tempfile.TemporaryDirectory(dir=(STORE / "work").resolve()) as d:
            work = Path(d)
            outdir = work / "out"
            outdir.mkdir()
            src = work / "document.docx"
            src.write_bytes(trusted_input(CORPUS, CASES[cid]))
            ps(f"New-Item -ItemType Directory -Force {remote}\\input, {remote}\\out | Out-Null")
            scp(str(src), f"{host()}:{remote.replace(chr(92), '/')}/input/document.docx")
            py = (r"C:\Users\Administrator\.local\bin\uv.exe run --no-project --quiet --python 3.14 "
                  "--with psutil==7.1.3 --with pywin32==311 python -I")
            cmd = (f"{py} {REMOTE}\\word_one.py {remote}\\input\\document.docx "
                   f"{row['case_sha256']} {remote}\\out {wall_s} {rss_bytes}")
            row["argv"] = ["ssh", "<contabo>", "interactive task:", cmd]
            got = interactive(remote, cmd, wall_s + 240)
            if got.get("setup"):
                row.update(setup=got["setup"], stderr_tail=got.get("stderr_tail", ""))
            else:
                row.update({k: got[k] for k in ("wall_s", "peak_rss", "guard", "exit_code", "signal",
                                                "stdout_tail", "stderr_tail", "sink_requests")})
                if got.get("sink_error"):
                    row["sink_error"] = got["sink_error"]
                row["network_policy"] = "Windows host network unenforced; loopback sink on 47613 (445 is the host's SMB)"
                row["files_outside_output"] = got["files_beside_input"]
                row["escape_scope"] = "files beside the input in the disposable Windows workspace"
                output = outdir / "document_byword.pdf"
                if got["output"]:
                    scp(f"{host()}:{remote.replace(chr(92), '/')}/out/document_byword.pdf", str(output))
                if output.is_file() or row["exit_code"] == 0:
                    command, _ = host_command([sys.executable, "-m", "neurotic_docx_bench.bombs.worker", "verify",
                                               "convert", str(output), base, "C1"], outdir)
                    heavy = CASES[base].hostile
                    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(Path(__file__).resolve().parents[2]))
                    check = guarded(command, work, env, 120 if heavy else 10, 4 << 30 if heavy else 512 << 20)
                    try:
                        if check["exit_code"] != 0 or check["guard"]:
                            raise ValueError(check["guard"] or check["stderr_tail"] or "verifier failed")
                        row["verification"] = json.loads(check["stdout_tail"])
                    except ValueError as exc:
                        row["verification"] = {"ok": False, "error": str(exc)[:1024]}
                    row["output_sha256"] = row["verification"].get("sha256")
                    row["verification"]["wall_s"] = check["wall_s"]
                    row["verification"]["peak_rss"] = check["peak_rss"]
    except (ValueError, OSError, subprocess.SubprocessError, KeyError, IndexError) as exc:
        row.update(setup="preflight refusal", stderr_tail=f"{type(exc).__name__}: {exc}"[-8192:])
    finally:
        try:
            ps(f"Remove-Item -Recurse -Force {remote} -ErrorAction SilentlyContinue")
        except subprocess.SubprocessError:
            pass
    finalize(row)
    append(STORE, row)
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--case")
    ap.add_argument("--wall-s", type=float, default=300)
    ap.add_argument("--rss-mib", type=int, default=4096)
    a = ap.parse_args()
    chosen = a.case.split(",") if a.case else [c for c in CASES if CASES[c].family != HARNESS]
    deploy()
    for cid in chosen:
        row = one(cid, a.wall_s, a.rss_mib << 20)
        flags = [f for f in ("egress", "escape", "leak", "expanded") if row.get(f)]
        print(f"{LANE['lane']} {cid} convert  {row['outcome']}" + (f"  FLAGS {flags}" if flags else ""), flush=True)


if __name__ == "__main__":
    main()
