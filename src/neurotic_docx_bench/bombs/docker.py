"""Single-control Docker adapter. The keeper retains tmpfs and counters until collection."""

import json
import shutil
import subprocess
import time
import uuid
from pathlib import Path

OUTPUT_LIMIT = 512 << 20  # tmpfs pages count against the worker's memory limit
SINK_IMAGE = "python:3.12-slim"


def start_command(name: str, image: str, inputs: Path, memory: int, package_dir: str | None = None,
                  tmpfs: list[str] | None = None) -> list[str]:
    return [
        "docker", "run", "--rm", "-d", "--init", "--name", name, "--network", "none", "--pull", "never",
        "--memory", str(memory), "--memory-swap", str(memory), "--pids-limit", "512", "--cpus", "2",
        "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
        "--mount", f"type=bind,src={inputs},dst=/input,readonly",
        *(["--mount", f"type=bind,src={package_dir},dst=/pkg,readonly"] if package_dir else []),
        "--tmpfs", f"/out:rw,nosuid,nodev,size={OUTPUT_LIMIT},mode=1777",
        "--tmpfs", "/tmp:rw,nosuid,nodev,size=33554432,mode=1777",
        *[arg for path in tmpfs or [] for arg in ("--tmpfs", f"{path}:rw,nosuid,nodev,size=33554432,mode=1777")],
        "--env", "HOME=/out", "--workdir", "/out", "--log-driver", "none",
        "--entrypoint", "/bin/sh", image, "-c", "exec sleep infinity",
    ]


def destroy(names: list[str]) -> None:
    """Force-remove every container of one attempt, with its anonymous volumes. Missing names are not an error, so
    this also covers a lost start response; every name belongs only to this attempt."""
    subprocess.run(["docker", "rm", "-f", "-v", *names], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                   timeout=30, check=False)


def start_sink(name: str, command) -> str | None:
    """A sidecar in the worker's network namespace, counting loopback connections on 47613 and 445."""
    sidecar = name + "-sink"
    source = Path(__file__).with_name("sink.py").read_text()
    started = command(["docker", "run", "-d", "--rm", "--name", sidecar, "--network", f"container:{name}",
                       "--pull", "never", "--read-only", "--cap-drop", "ALL", "--cap-add", "NET_BIND_SERVICE",
                       "--memory", "64m", "--pids-limit", "32", "--security-opt", "no-new-privileges",
                       SINK_IMAGE, "python", "-c", source], stdout=subprocess.PIPE)
    if started.returncode:
        return None
    for _ in range(50):
        logs = command(["docker", "logs", sidecar], stdout=subprocess.PIPE)
        if b'"ready"' in logs.stdout:
            return sidecar
        time.sleep(0.1)
    return None


def run_container(row: dict, inputs: Path, output: Path) -> None:
    if not shutil.which("docker"):
        row.update(setup="unavailable", stderr_tail="docker executable not found")
        return
    name = f"ndb-control-{uuid.uuid4().hex}"
    start = time.monotonic()
    deadline = start + row["limits"]["wall_s"]
    launched = False

    def command(args: list[str], **kwargs):
        return subprocess.run(args, stdin=subprocess.DEVNULL, timeout=max(0.001, deadline - time.monotonic()),
                              stderr=subprocess.PIPE, **kwargs)

    def inside(*args: str) -> str:
        proc = command(["docker", "exec", name, *args], stdout=subprocess.PIPE)
        return proc.stdout.decode(errors="replace").strip() if proc.returncode == 0 else ""

    try:
        row["container_argv"] = start_command(name, row["image"], inputs, row["limits"]["rss_bytes"],
                                               row.get("package_dir"), row.get("tmpfs"))
        launch = command(row["container_argv"], stdout=subprocess.PIPE)
        if launch.returncode:
            row.update(setup="unavailable", stderr_tail=launch.stderr[-8192:].decode(errors="replace"))
            return
        launched = True
        row["network_policy"] = "Docker network none"
        sidecar = start_sink(name, command)
        row["image_id"] = command(["docker", "inspect", "-f", "{{.Image}}", name],
                                  stdout=subprocess.PIPE, check=True).stdout.decode().strip()
        # Keep tool streams in the bounded tmpfs. The host only receives the tails.
        run = command(["docker", "exec", name, "sh", "-c",
                       '"$@" >/out/.stdout 2>/out/.stderr', "worker", *row["argv"]], stdout=subprocess.DEVNULL)
        row["exit_code"] = run.returncode
        row["wall_s"] = time.monotonic() - start
        # The operation has exited. Account separately for collecting its evidence.
        deadline = time.monotonic() + 10
        row["stderr_tail"] = inside("tail", "-c", "8192", "/out/.stderr") or run.stderr[-8192:].decode(errors="replace")
        row["stdout_tail"] = inside("tail", "-c", "8192", "/out/.stdout")
        peak = inside("cat", "/sys/fs/cgroup/memory.peak")
        if peak.isdigit():
            row["cgroup_peak"] = int(peak)
        events = dict(line.split() for line in inside("cat", "/sys/fs/cgroup/memory.events").splitlines())
        if "oom_kill" in events:
            row["oom_event"] = int(events["oom_kill"]) > 0
        state = command(["docker", "inspect", "-f", "{{json .State}}", name], stdout=subprocess.PIPE)
        if state.returncode == 0 and json.loads(state.stdout).get("OOMKilled"):
            row["oom_event"] = True
        # /tmp is the only other writable disk mount intended for worker scratch.
        listing = command(["docker", "exec", name, "find", "/tmp", "-type", "f"], stdout=subprocess.PIPE)
        if listing.returncode == 0:
            row["files_outside_output"] = listing.stdout.decode(errors="replace").splitlines()
        row["escape_scope"] = "retained files under container /tmp, rootfs and input read-only"
        if sidecar:
            logs = command(["docker", "logs", sidecar], stdout=subprocess.PIPE)
            rows = [json.loads(line) for line in logs.stdout.decode(errors="replace").splitlines() if line.startswith("{")]
            row["sink_requests"] = [r for r in rows if "port" in r]
        if run.returncode == 0:
            with output.open("xb") as dest:
                cp = command(["docker", "exec", name, "sh", "-c",
                              f'test -f "$1" && test ! -L "$1" && head -c {OUTPUT_LIMIT} "$1"',
                              "worker", "/out/" + output.name], stdout=dest)
            if cp.returncode:
                output.unlink()
    except subprocess.TimeoutExpired:
        if not launched:
            row["setup"] = "unavailable"
        elif row["exit_code"] is None:
            row["guard"] = "timeout/hang"
        row["stderr_tail"] += "\nDocker deadline expired during operation or evidence collection"
    finally:
        destroy([name, name + "-sink"])
        if row["wall_s"] is None:
            row["wall_s"] = time.monotonic() - start
