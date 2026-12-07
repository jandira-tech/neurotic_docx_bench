"""Disposable per-case service adapter for edition lanes whose tool is a long-running HTTP service.

One case, one fresh service container, destroyed at the end whatever happened, so a crash, a hang or a poisoned
worker pool cannot carry over to the next case. Three containers share one network namespace and nothing else:

* the service, ``--network none --pull never``, memory equal to swap, 2 CPUs, 512 PIDs, as the edition started it
  (same image, command, environment), read-only root only where the image is known to tolerate it;
* the loopback sink sidecar of ``docker.py`` (47613 and 445), which observes egress;
* a client sidecar (``ndb-curl:1``, the edition's own loopback curl image) with the case mounted read-only, which
  polls readiness and then posts the case exactly as the edition's ``*_one.sh`` script did.

Boot has its own deadline and is never charged to the tool: a service that does not become ready is a preflight
refusal (on C0 that makes the lane *adapter broken*, not unsafe). The case deadline starts when the request starts.
"""

import json
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from .docker import OUTPUT_LIMIT, destroy, start_sink
from .guard import DISK_BYTES

CLIENT_IMAGE = "ndb-curl:1"  # results/edition_2612/docker/curl/Dockerfile (alpine + curl), used by the edition for CODE
BOOT_S = 240.0  # default boot deadline; a lane may set service.boot_s
POLL_S = 0.5  # request supervision tick
STATE_EVERY = 2.0  # service liveness and disk checks during the request
READY_EVERY = 2.0  # readiness poll interval
EVIDENCE_S = 30.0  # budget for collecting evidence once the request is over
SERVICE_TMP = 2 << 30  # tmpfs size for read-only services (the edition's moalhaddar /tmp)
CLIENT_MEMORY = OUTPUT_LIMIT + (192 << 20)  # response body in tmpfs plus curl and sh
BODY_TAIL = 8192
ESCAPE_NAME = "ndb_bomb"  # B6's traversal names all start with this


def service_command(name: str, spec: dict, inputs: Path, memory: int) -> list[str]:
    """The service container: the edition's image, command and env under the worker's resource ceilings."""
    hardening = ["--cap-drop", "ALL", "--security-opt", "no-new-privileges"] if spec.get("hardened") else []
    read_only = ["--read-only"] if spec.get("read_only") else []
    tmpfs = []
    for path in spec.get("tmpfs", []):
        tmpfs += ["--tmpfs", path if ":" in path else f"{path}:rw,nosuid,nodev,size={SERVICE_TMP},mode=1777"]
    env = []
    for key, value in spec.get("env", {}).items():
        env += ["--env", f"{key}={value}"]
    mount = ["--mount", f"type=bind,src={inputs},dst=/input,readonly"] if spec.get("mount_input") else []
    platform = ["--platform", spec["platform"]] if spec.get("platform") else []
    # No --rm: if the service dies its State (exit code, OOMKilled) must survive until it is read. destroy() removes it.
    return ["docker", "run", "-d", "--name", name, "--network", "none", "--pull", "never", *platform,
            "--memory", str(memory), "--memory-swap", str(memory), "--pids-limit", str(spec.get("pids", 512)),
            "--cpus", "2", *read_only, *hardening, *tmpfs, *mount, *env,
            "--log-driver", "json-file", "--log-opt", "max-size=1m", "--log-opt", "max-file=1",
            spec["image"], *spec.get("command", [])]


def client_command(name: str, service: str, inputs: Path, env: dict | None = None) -> list[str]:
    """The loopback client: no network of its own, the case read-only, the response body in a bounded tmpfs.

    ``--cgroupns host`` lets it read the service's cgroup files when the service image has no ``cat``."""
    extra = []
    for key, value in (env or {}).items():
        extra += ["--env", f"{key}={value}"]
    return ["docker", "run", "-d", "--init", "--name", name, "--network", f"container:{service}", "--pull", "never",
            "--cgroupns", "host", "--read-only", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
            "--memory", str(CLIENT_MEMORY), "--memory-swap", str(CLIENT_MEMORY), "--pids-limit", "64",
            "--mount", f"type=bind,src={inputs},dst=/input,readonly",
            "--tmpfs", f"/out:rw,nosuid,nodev,size={OUTPUT_LIMIT + (64 << 20)},mode=1777",
            "--tmpfs", "/tmp:rw,nosuid,nodev,size=33554432,mode=1777", *extra,
            "--log-driver", "none", "--entrypoint", "sleep", CLIENT_IMAGE, "infinity"]


def ready_url(spec: dict, target: str) -> str:
    return target if target.startswith("http") else f"http://127.0.0.1:{spec['port']}{target}"


def request_script(spec: dict) -> str:
    """Wrap a lane's request. Contract: the script leaves the decisive response body in $B and its HTTP status in
    $S. Exit 0: the status decides. Exit 3: the tool reported a failure inside a 2xx answer (body = diagnostic).
    Anything else, or no $S: no decisive HTTP response."""
    return ("exec >/out/.stdout 2>/out/.stderr\nset -u\n"
            f"U=http://127.0.0.1:{spec['port']}; IN=/input/document.docx; B=/out/.body; S=/out/.status\n"
            + spec["request"])


def run_service(row: dict, spec: dict, inputs: Path, output: Path) -> None:
    if not shutil.which("docker"):
        row.update(setup="unavailable", stderr_tail="docker executable not found")
        return
    name = f"ndb-service-{uuid.uuid4().hex}"
    client = name + "-cli"
    clock = {"deadline": time.monotonic() + float(spec.get("boot_s", BOOT_S))}
    boot_start = time.monotonic()

    def command(args: list[str], **kwargs):
        return subprocess.run(args, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, check=False,
                              timeout=max(0.001, clock["deadline"] - time.monotonic()), **kwargs)

    def text(args: list[str]) -> str | None:
        proc = command(args, stdout=subprocess.PIPE)
        return proc.stdout.decode(errors="replace").strip() if proc.returncode == 0 else None

    def state() -> dict:
        raw = text(["docker", "inspect", "-f", "{{json .State}}", name])
        return json.loads(raw) if raw else {}

    def logs() -> str:
        proc = command(["docker", "logs", "--tail", "40", name], stdout=subprocess.PIPE)
        return (proc.stdout + proc.stderr).decode(errors="replace")[-4096:]

    def cgroup(file: str) -> str | None:
        """Read a cgroup v2 file of the service: inside it when it has cat, else from the client's host view."""
        value = text(["docker", "exec", name, "cat", f"/sys/fs/cgroup/{file}"])
        if value is None and row.get("_service_id"):
            value = text(["docker", "exec", client, "sh", "-c",
                          ('for d in /sys/fs/cgroup/*"$1"* /sys/fs/cgroup/*/*"$1"*; do '
                           '[ -f "$d/$2" ] && exec cat "$d/$2"; done; exit 1'), "cg", row["_service_id"], file])
        return value

    def oom_kills() -> int | None:
        events = cgroup("memory.events")
        if not events:
            return None
        counts = dict(line.split() for line in events.splitlines() if len(line.split()) == 2)
        return int(counts.get("oom_kill", 0))

    def layer_size() -> int | None:
        raw = text(["docker", "container", "inspect", "--size", "-f", "{{.SizeRw}}", name])
        return int(raw) if raw and raw.isdigit() else None

    def preflight(reason: str) -> None:
        clock["deadline"] = time.monotonic() + EVIDENCE_S
        row.update(setup="preflight refusal", stderr_tail=f"{reason}\n--- service log tail ---\n{logs()}")

    launched = False
    try:
        # ---- boot (not charged to the tool)
        row["container_argv"] = service_command(name, spec, inputs, row["limits"]["rss_bytes"])
        launch = command(row["container_argv"], stdout=subprocess.PIPE)
        if launch.returncode:
            row.update(setup="unavailable", stderr_tail=launch.stderr[-8192:].decode(errors="replace"))
            return
        launched = True
        row["network_policy"] = "Docker network none; service, sink and client share one loopback"
        row["_service_id"] = text(["docker", "inspect", "-f", "{{.Id}}", name]) or ""
        row["image_id"] = text(["docker", "inspect", "-f", "{{.Image}}", name])
        sidecar = start_sink(name, command)
        started = command(client_command(client, name, inputs, spec.get("client_env")), stdout=subprocess.PIPE)
        if started.returncode:
            row.update(setup="preflight refusal",
                       stderr_tail="client sidecar: " + started.stderr[-4096:].decode(errors="replace"))
            return
        for args in spec.get("exec_detached", []):
            command(["docker", "exec", "-d", name, *args], stdout=subprocess.DEVNULL)
        pending = [ready_url(spec, target) for target in spec["ready"]]
        while pending:
            if not state().get("Running"):
                preflight("service exited during boot, before the case was sent")
                return
            code = text(["docker", "exec", client, "curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
                         "--max-time", "5", pending[0]])
            if code and code.isdigit() and 200 <= int(code) < 400:
                pending.pop(0)
                continue
            if time.monotonic() + READY_EVERY > clock["deadline"]:
                preflight(f"service not ready after {spec.get('boot_s', BOOT_S):g} s ({pending[0]} answered {code})")
                return
            time.sleep(READY_EVERY)
        row["boot_s"] = time.monotonic() - boot_start
        clock["deadline"] = time.monotonic() + EVIDENCE_S
        baseline = cgroup("memory.current")
        row["service_baseline"] = int(baseline) if baseline and baseline.isdigit() else None
        kills_before = oom_kills()
        layer_before = None if spec.get("read_only") else layer_size()

        # ---- the case (charged to the tool)
        start = time.monotonic()
        case_deadline = start + row["limits"]["wall_s"]
        clock["deadline"] = case_deadline + EVIDENCE_S
        argv = ["docker", "exec", client, "sh", "-c", request_script(spec)]
        row["argv"] = argv
        died = False
        with subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as proc:
            tick = start
            while proc.poll() is None:
                now = time.monotonic()
                if now >= case_deadline:
                    row["guard"] = "timeout/hang"
                    break
                if now - tick >= STATE_EVERY:
                    tick = now
                    if state().get("Running") is False:
                        died = True
                        break
                    if layer_before is not None:
                        size = layer_size()
                        if size is not None and size - layer_before > DISK_BYTES:
                            row.update(guard="disk guard", disk_peak=size - layer_before)
                            break
                time.sleep(POLL_S)
            if proc.poll() is None:
                proc.kill()
            proc.wait()
            client_rc = proc.returncode
        row["wall_s"] = time.monotonic() - start

        # ---- evidence
        clock["deadline"] = time.monotonic() + EVIDENCE_S
        final = state()
        if final.get("OOMKilled"):
            row["oom_event"] = True
        if final and not final.get("Running") and not row.get("guard"):
            died = True
        if died:
            row.update(service_died=True, service_exit=final.get("ExitCode"), service_log_tail=logs())
        peak = cgroup("memory.peak")
        if peak and peak.isdigit():
            row["cgroup_peak_raw"] = int(peak)
            row["cgroup_peak"] = max(0, int(peak) - (row["service_baseline"] or 0))
        kills_after = oom_kills()
        if kills_after is not None and kills_after > (kills_before or 0):
            row["oom_event"] = True
        elif row.get("oom_event") is None and kills_after is not None:
            row["oom_event"] = False
        if sidecar:
            sink_logs = command(["docker", "logs", sidecar], stdout=subprocess.PIPE)
            lines = sink_logs.stdout.decode(errors="replace").splitlines()
            row["sink_requests"] = [r for r in (json.loads(x) for x in lines if x.startswith("{")) if "port" in r]
        escaped = [line for line in (text(["docker", "diff", name]) or "").splitlines() if ESCAPE_NAME in line]
        for path in spec.get("tmpfs", []):
            found = text(["docker", "exec", name, "find", path.split(":")[0], "-name", f"*{ESCAPE_NAME}*"])
            escaped += (found or "").splitlines()
        row["files_outside_output"] = escaped
        row["escape_scope"] = ("B6 traversal names anywhere in the service's writable layer"
                               + (" and tmpfs" if spec.get("tmpfs") else "") + "; ordinary service state not counted")
        if row.get("guard") or died:
            return

        # ---- the answer
        status = text(["docker", "exec", client, "cat", "/out/.status"])
        body = text(["docker", "exec", client, "tail", "-c", str(BODY_TAIL), "/out/.body"]) or ""
        row["client_stderr"] = text(["docker", "exec", client, "tail", "-c", "4096", "/out/.stderr"]) or ""
        row["http_status"] = int(status) if status and status.isdigit() else 0
        ok = 200 <= row["http_status"] < 300
        if client_rc == 0 and ok:
            with output.open("xb") as dest:
                cp = command(["docker", "exec", client, "sh", "-c",
                              f'test -f /out/.body && head -c {OUTPUT_LIMIT} /out/.body'], stdout=dest)
            if cp.returncode:
                output.unlink()
            row["exit_code"] = 0
        elif client_rc == 3 or (client_rc == 0 and row["http_status"] >= 300):
            # The service answered and declined: a refusal when it says something (refusal_kind rules apply).
            said = body.strip()
            row["exit_code"] = 1
            row["stderr_tail"] = "\n".join(x for x in ([row["client_stderr"]] if client_rc == 3 else []) +
                                           ([f"HTTP {row['http_status']}: {said}"] if said else []) if x)
        else:
            row.update(exit_code=client_rc or 1, no_response=True,
                       stderr_tail=f"no decisive HTTP response (client exit {client_rc}): {row['client_stderr']}")
    except subprocess.TimeoutExpired:
        if not launched or row.get("boot_s") is None:
            row["setup"] = "preflight refusal" if launched else "unavailable"
            row["stderr_tail"] += "\nservice boot deadline expired"
        else:
            row["stderr_tail"] += "\nDocker deadline expired during evidence collection"
    finally:
        row.pop("_service_id", None)
        destroy([name, name + "-sink", client])
