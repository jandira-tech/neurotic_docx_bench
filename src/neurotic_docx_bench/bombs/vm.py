"""Single-control adapter for an OrbStack Linux machine (a real VM, set up isolated, with no host mounts).

Each case goes in as a tar on stdin (the inputs and sink.py) and comes back as a tar on stdout (the output and the
evidence); vm_case.sh, passed as an argument, does the work inside, under the guards it lists. Nothing is mounted
and nothing of the harness stays in the machine between cases.
"""

import io
import json
import shutil
import subprocess
import tarfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUTPUT_LIMIT = 512 << 20


def _input_tar(inputs: Path) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tar:
        for path in sorted(inputs.iterdir()):
            tar.add(path, arcname=f"input/{path.name}", recursive=False)
        tar.add(HERE / "sink.py", arcname="sink.py")
    return buf.getvalue()


def _read(members: dict[str, bytes], name: str) -> str:
    return members.get(name, b"").decode(errors="replace").strip()


def run_vm(row: dict, inputs: Path, output: Path) -> None:
    if not shutil.which("orb"):
        row.update(setup="unavailable", stderr_tail="orb executable not found")
        return
    machine = row["machine"]
    out_rel = "out/" + output.name
    argv = ["orb", "-m", machine, "bash", "-c", (HERE / "vm_case.sh").read_text(), "vm_case",
            str(int(row["limits"]["wall_s"])), str(row["limits"]["rss_bytes"]), out_rel, *row["argv"]]
    start = time.monotonic()
    try:
        # The case's own `timeout` fires at wall_s; the margin covers the copy in and out and the escape scan.
        proc = subprocess.run(argv, input=_input_tar(inputs), capture_output=True, check=False,
                              timeout=row["limits"]["wall_s"] + 60)
    except subprocess.TimeoutExpired:
        row["wall_s"] = time.monotonic() - start
        row["guard"] = "timeout/hang"
        row["stderr_tail"] = "VM deadline expired during operation or evidence collection"
        return
    row["wall_s"] = time.monotonic() - start
    row["network_policy"] = "VM, own network namespace with loopback only"
    row["escape_scope"] = "files written under the VM user's home, /tmp, /var/tmp and /dev/shm outside the case folder"
    members: dict[str, bytes] = {}
    try:
        with tarfile.open(fileobj=io.BytesIO(proc.stdout), mode="r:") as tar:
            for member in tar:
                if member.isfile() and member.size <= OUTPUT_LIMIT:
                    members[member.name] = tar.extractfile(member).read()
    except tarfile.TarError as exc:
        row.update(setup="unavailable", stderr_tail=f"VM returned no evidence ({exc}): "
                   + proc.stderr[-4096:].decode(errors="replace"))
        return
    if "ev/exit" not in members:
        row.update(setup="unavailable", stderr_tail="the case did not start in the VM: "
                   + proc.stderr[-4096:].decode(errors="replace") + _read(members, "ev/stderr")[-4096:])
        return
    code = int(_read(members, "ev/exit") or -1)
    row["exit_code"] = code
    oom = _read(members, "ev/oom").split()
    if len(oom) == 2 and oom[1].isdigit():
        row["oom_event"] = int(oom[1]) > 0
    # timeout(1) exits 124 when the wall clock fires, 137 when its -k follow-up kill was needed; an OOM kill is 137 too.
    if code == 124 or (code == 137 and not row.get("oom_event")):
        row["guard"] = "timeout/hang"
    row["stderr_tail"] = _read(members, "ev/stderr")[-8192:]
    row["stdout_tail"] = _read(members, "ev/stdout")[-8192:]
    peak = _read(members, "ev/peak")
    if peak.isdigit():
        row["cgroup_peak"] = int(peak)
    row["files_outside_output"] = [line for line in _read(members, "ev/escapes").splitlines() if line]
    row["sink_requests"] = [r for line in _read(members, "ev/sink.jsonl").splitlines()
                            if line.startswith("{") and "port" in (r := json.loads(line))]
    if code == 0 and out_rel in members:
        output.write_bytes(members[out_rel])
