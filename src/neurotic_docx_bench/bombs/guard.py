"""Supervise one new process group. Bound both diagnostic streams in memory."""

import math
import os
import selectors
import signal
import subprocess
import sys
import time
from contextlib import suppress
from pathlib import Path

import psutil


def limits_ok(wall_s: float, rss_bytes: int) -> None:
    if wall_s <= 0 or not math.isfinite(wall_s) or rss_bytes <= 0:
        raise ValueError("limits must be finite and positive")


def tree_rss(pid: int) -> int:
    root = psutil.Process(pid)
    total = 0
    for process in [root, *root.children(recursive=True)]:
        with suppress(psutil.NoSuchProcess):
            total += process.memory_info().rss
    return total


DISK_BYTES = 2 << 30
DISK_EVERY = 1.0


def tree_bytes(root: Path, cap: int) -> int:
    """Bytes under root, stopping early once past cap. Symlinks are not followed."""
    total, stack = 0, [root]
    while stack and total <= cap:
        with suppress(OSError), os.scandir(stack.pop()) as entries:
            for entry in entries:
                with suppress(OSError):
                    if entry.is_dir(follow_symlinks=False):
                        stack.append(entry.path)
                    elif entry.is_file(follow_symlinks=False):
                        total += entry.stat(follow_symlinks=False).st_blocks * 512
    return total


def guarded(argv: list[str], cwd: Path, env: dict[str, str], wall_s: float, rss_bytes: int,
            disk_root: Path | None = None, disk_bytes: int = DISK_BYTES) -> dict:
    """Run argv in a new session; kill the group past the wall deadline, the tree RSS cap, or (when disk_root is
    given) disk_bytes allocated under disk_root, the workspace that HOME and TMPDIR point into."""
    limits_ok(wall_s, rss_bytes)
    start = time.monotonic()
    disk_tick, disk_peak = start, 0
    event = None
    error = None
    peak = 0
    child_peak = 0
    tails = {"stdout": bytearray(), "stderr": bytearray()}
    with subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, start_new_session=True) as proc, selectors.DefaultSelector() as sel:
        for name in tails:
            stream = getattr(proc, name)
            os.set_blocking(stream.fileno(), False)
            sel.register(stream, selectors.EVENT_READ, name)
        tick = start
        try:
            while True:
                now = time.monotonic()
                # Reap with wait4, not poll, to keep the kernel's own peak for the direct child: a process that
                # exits before the first 0.1 s sample would otherwise have no peak at all.
                pid, status, usage = os.wait4(proc.pid, os.WNOHANG)
                if pid:
                    proc.returncode = os.waitstatus_to_exitcode(status)
                    child_peak = usage.ru_maxrss * (1 if sys.platform == "darwin" else 1024)
                    break
                if now >= start + wall_s:
                    event = "timeout/hang"
                    break
                if now >= tick:
                    try:
                        rss = tree_rss(proc.pid)
                        peak = max(peak, rss)
                        if rss > rss_bytes:
                            event = "memory guard"
                            break
                    except psutil.NoSuchProcess:
                        pass
                    except (psutil.AccessDenied, PermissionError) as exc:
                        event = "preflight refusal"
                        error = f"RSS sampling denied: {exc}"
                        break
                    tick = now + 0.1
                if disk_root is not None and now >= disk_tick:
                    used = tree_bytes(disk_root, disk_bytes)
                    disk_peak = max(disk_peak, used)
                    if used > disk_bytes:
                        event = "disk guard"
                        break
                    disk_tick = time.monotonic() + DISK_EVERY
                delay = max(0, min(tick, start + wall_s) - time.monotonic())
                for key, _ in sel.select(delay):
                    chunk = os.read(key.fd, 65536)
                    if chunk:
                        tails[key.data].extend(chunk)
                        del tails[key.data][:-8192]
                    else:
                        sel.unregister(key.fd)
        finally:
            # A wrapper may exit before its helpers. Only signal this new session.
            with suppress(ProcessLookupError):
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
            for key in list(sel.get_map().values()):
                # After the group exits, drain bytes already buffered, without waiting for EOF.
                with suppress(BlockingIOError):
                    for _ in range(16):
                        chunk = os.read(key.fd, 65536)
                        if not chunk:
                            break
                        tails[key.data].extend(chunk)
                        del tails[key.data][:-8192]
    # The tree samples are the measure; the direct child's own peak stands in only when no sample was taken.
    result = {"wall_s": time.monotonic() - start, "peak_rss": peak or child_peak or None, "guard": event,
                  "exit_code": proc.returncode if proc.returncode >= 0 else None,
                  "signal": -proc.returncode if proc.returncode < 0 else None,
                  "stdout_tail": tails["stdout"].decode(errors="replace"),
                  "stderr_tail": error or tails["stderr"].decode(errors="replace")}
    if disk_root is not None:
        result["disk_peak"] = max(disk_peak, tree_bytes(disk_root, disk_bytes))
    return result
