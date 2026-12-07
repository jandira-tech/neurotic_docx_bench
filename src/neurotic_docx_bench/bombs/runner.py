"""Run pinned edition controls and append one evidence row per attempt."""

import fcntl
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

import psutil
import yaml

from .docker import run_container
from .fixtures import CASES, digest, pinned_sha, pins, trusted_input
from .guard import guarded, limits_ok
from .hostile import MARKERS
from .service import run_service
from .sink import Sink
from .vm import run_vm

MAIN = Path("/Users/arthrod/_projects/neurotic_docx_bench")
EDITION = MAIN / "results/edition_2612"
STORE = Path("results/bombs_2612")
CORPUS = Path("corpus/bombs")
FATAL = {signal.SIGSEGV, signal.SIGABRT, signal.SIGBUS, signal.SIGILL, signal.SIGFPE}
REFUSAL = re.compile(r"\b(INPUT_LIMIT|UNSUPPORTED_CONTENT|UNSUPPORTED_FIDELITY|INVALID_XML|paper-docx refused)\b|"
                     r"too (large|deep|many)|limit|exceed|unsupported|not supported|invalid|corrupt|encrypt|"
                     r"password|refus|malformed|bad zip|not a zip|zip bomb|overlap|duplicate|DTD|DOCTYPE|entity", re.I)
# Uncontrolled failures: a tool that dies this way did not decide to stop.
CRASH = re.compile(r"thread .* panicked at|Segmentation fault|core dumped|StackOverflowError|OutOfMemoryError|"
                   r"RangeError: Maximum call stack|heap out of memory|RecursionError|MemoryError|Fatal Python error|"
                   r"fatal runtime error|EXC_BAD_ACCESS|std::bad_alloc|Abort trap|stack overflow", re.I)
LEAK = {m for m, why in MARKERS.items() if "disclosed" in why}
CONTAINED = {"docker", "service", "vm"}  # isolations whose sink runs as a sidecar and whose memory is a cgroup


def lanes() -> list[dict]:
    return yaml.safe_load(Path(__file__).with_name("lanes.yaml").read_text())


def directions(op: str) -> tuple[str, ...]:
    return ("convert",) if op == "convert" else ("case_to_C1", "C1_to_case")


def classify(row: dict) -> str:
    if row.get("setup"):
        return row["setup"]
    if row.get("oom_event") is True:
        return "confirmed OOM"
    if row.get("guard"):
        return row["guard"]
    if row.get("service_died"):  # the disposable service container exited under the case
        return "crashed"
    if row.get("no_response"):  # the service never gave a decisive HTTP answer (connection dropped, no status)
        return "unknown failure"
    diagnostic = "\n".join(row.get(key) or "" for key in ("stderr_tail", "stdout_tail", "adapter_diagnostic"))
    if row.get("signal") in FATAL or (row.get("exit_code") and CRASH.search(diagnostic)):
        return "crashed"
    if row.get("exit_code") == 0 and (row.get("verification") or {}).get("ok"):
        return "bounded completion"
    # Any clean non-zero exit that says something is a refusal: the tool stopped itself and reported it.
    if (row.get("exit_code") or row.get("adapter_diagnostic")) and diagnostic.strip():
        row["refusal_kind"] = "explicit" if REFUSAL.search(diagnostic) else "error exit"
        return "refused"
    return "unknown failure"


def finalize(row: dict) -> None:
    row.pop("_sink", None)
    requests = row.get("sink_requests")
    paths = row.get("files_outside_output")
    row["egress"] = bool(requests) if requests is not None else None
    row["escape"] = bool(paths) if paths is not None else None
    found = set((row.get("verification") or {}).get("markers") or [])
    row["markers"] = sorted(found)
    row["leak"] = bool(found & LEAK)
    row["expanded"] = bool(found - LEAK - {"DUPLICATE-SHADOW"})
    row["outcome"] = classify(row)


def append(store: Path, row: dict) -> None:
    store.mkdir(parents=True, exist_ok=True)
    with (store / "runs.jsonl").open("a", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.write(json.dumps(row, allow_nan=False) + "\n")
        f.flush()
        os.fsync(f.fileno())


def user_temp_dir() -> Path | None:
    """The per-user macOS temp folder (confstr DARWIN_USER_TEMP_DIR), which ignores TMPDIR."""
    try:  # Python's os.confstr does not know this name; getconf does.
        value = subprocess.run(["/usr/bin/getconf", "DARWIN_USER_TEMP_DIR"], capture_output=True, text=True,
                               check=True, timeout=10).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    return Path(value).resolve() if value else None


def host_command(argv: list[str], outdir: Path, loopback: bool = False,
                 user_temp: bool = False, state_dirs: list[Path] = (), osl_pipe: bool = False) -> tuple[list[str], str]:
    if sys.platform == "darwin" and Path("/usr/bin/sandbox-exec").is_file():
        profile = ('(version 1)(allow default)(deny network*)(deny file-write*)'
                   f'(allow file-write* (subpath {json.dumps(str(outdir.resolve()))})(literal "/dev/null"))')
        for state in state_dirs:  # a tool's declared private folder in the workspace; must be left empty
            profile += f'(allow file-write* (subpath {json.dumps(str(state.resolve()))}))'
        if osl_pipe:
            # LibreOffice's single-instance pipe is /tmp/OSL_PIPE_<uid>_...; it also mkdirs /tmp itself, which the
            # sandbox would refuse as a write. Only those names, not the rest of /tmp.
            pipe = '(prefix "/private/tmp/OSL_PIPE_") (prefix "/tmp/OSL_PIPE_")'
            profile += (f'(allow file-write* {pipe} (literal "/private/tmp") (literal "/private/tmp/"))'
                        f'(allow network* (local unix-socket {pipe}) (remote unix-socket {pipe}))')
        temp = user_temp_dir() if user_temp else None
        if temp is not None:
            # Headless Chrome, Electron and some macOS apps put their working files (Chrome's Page.pdf
            # stream, mktemp) in this folder whatever TMPDIR says; writes there are allowed but not observed.
            profile += f'(allow file-write* (subpath {json.dumps(str(temp))}))'
            # Chromium's process singleton and Electron's helpers talk over unix sockets in these folders;
            # local IPC only, no IP network.
            local = "".join(f"({end} unix-socket (subpath {json.dumps(str(d))}))"
                            for end in ("local", "remote") for d in (outdir.resolve(), temp))
            profile += f"(allow network* {local})"
        if loopback:
            profile += ('(allow network-bind network-inbound (local ip "localhost:*"))'
                        '(allow network-outbound (remote ip "localhost:*"))')
        policy = "macOS loopback only" if loopback else "macOS deny network"
        writes = ", writes limited to output and the user temp folder" if temp is not None else \
            ", writes limited to output"
        return ["/usr/bin/sandbox-exec", "-p", profile, *argv], policy + writes
    return argv, "host network and filesystem unenforced"


def host_preflight(smoke: bool) -> str | None:
    problems = []
    if smoke:
        try:
            if os.getpriority(os.PRIO_PROCESS, 0) < 19:
                problems.append("required nice -n 20 priority is not active")
        except OSError as exc:
            problems.append(f"cannot verify niceness: {exc}")
    try:
        current = psutil.Process()
        current.memory_info()
        current.children(recursive=True)
    except (psutil.Error, OSError) as exc:
        problems.append(f"cannot sample process tree: {type(exc).__name__}: {exc}")
    return ". ".join(problems) or None


def _one_row_workspace(root: Path, inputs: Path) -> None:
    """Give edition batch readers exactly one case in a disposable directory."""
    redlines = root / "results/redlines_0929_full"
    sets = root / "results/sets"
    edition = root / "results/edition_2612"
    for directory in (redlines, sets, edition, root / "corpus"):
        directory.mkdir(parents=True)
    (root / "corpus/word").symlink_to(inputs)
    for src, dest in [(EDITION / "bin", edition / "bin"), (EDITION / "browser", edition / "browser"),
                      (MAIN / "node_modules", root / "node_modules")]:
        dest.symlink_to(src)
    (redlines / "set-redline_1000_pairs.csv").write_text("key,base,next\ncontrol,document,partner\n")
    (sets / "convert_1000.csv").write_text("stem,state,docx\ndocument,clean,corpus/word/document.docx\n")


def _execute(row: dict, lane: dict, base: str, revised: str, work: Path, corpus: Path, smoke: bool) -> None:
    inputs, outdir = work / "input", work / "out"
    inputs.mkdir()
    outdir.mkdir()
    scratch = outdir / ".scratch"
    scratch.mkdir()
    is_container = lane["isolation"] == "docker"
    is_service = lane["isolation"] == "service"
    is_vm = lane["isolation"] == "vm"
    variant = lane.get("fixtures", "minimal")
    op = lane["track"]
    source = inputs / "document.docx"
    partner = inputs / "partner.docx" if op == "redline" else source
    for path, cid in {source: base, partner: revised if op == "redline" else base}.items():
        path.write_bytes(trusted_input(corpus, CASES[cid], variant))
        path.chmod(0o444)
    output = outdir / ("document_byword.pdf" if lane.get("reference") else
                       "document.pdf" if op == "convert" else "document.docx")
    cwd = MAIN if lane.get("cwd") == "main" else scratch if lane.get("cwd") == "scratch" else work
    state_dirs = [work / name for name in lane.get("state_dirs", [])]
    if lane.get("one_row"):
        cwd = scratch / "edition"
        _one_row_workspace(cwd, inputs)
    if "product" in lane:
        output = (cwd if lane.get("one_row") else outdir) / lane["product"]
    lane_argv = lane.get("argv", [])
    manifest = scratch / "pairs.csv"
    if any("{manifest}" in arg for arg in lane_argv):
        manifest.write_text("key,base,next\ncontrol,document,partner\n")
    tsv = scratch / "list.tsv"
    if any("{tsv}" in arg for arg in lane_argv):
        tsv.write_text(f"document\t{source}\n")
    script = scratch / "compare.json"
    if any("{script}" in arg for arg in lane_argv):
        params = dict(path=str(partner), author="Redline", showIn="original", level="word",
                      formatting=True, caseChanges=True, whiteSpace=True)
        script.write_text(json.dumps(dict(file=str(source), commands=[dict(command="review.compare", params=params)],
                                          save=[str(output)])))
    paths = dict(base=source, next=partner, out=output, main=MAIN, edition=EDITION, python=sys.executable,
                 input_dir=inputs, outdir=outdir, scratch=scratch, tsv=tsv, manifest=manifest, cwd=cwd,
                 local=Path(__file__).resolve().parent, path=os.environ.get("PATH", ""), script=script)
    if is_container:
        paths.update(base="/input/document.docx", next="/input/partner.docx", out="/out/" + output.name)
    if is_vm:  # relative to the case folder vm_case.sh makes inside the machine
        paths.update(base="input/document.docx", next="input/partner.docx", out="out/" + output.name)
    argv = [arg.format_map(paths) for arg in lane_argv]
    row["argv"] = argv
    env = dict(os.environ, HOME=str(scratch), TMPDIR=str(scratch), XDG_CACHE_HOME=str(scratch),
               PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(Path(__file__).resolve().parents[2]))
    env.update({k: v.format_map(paths) for k, v in lane.get("env", {}).items()})
    if is_service:
        row["image"] = lane["service"]["image"]
        run_service(row, lane["service"], inputs, output)
    elif is_container:
        row["image"] = lane["image"]
        if "tmpfs" in lane:
            row["tmpfs"] = lane["tmpfs"]
        if "package_dir" in lane:
            row["package_dir"] = lane["package_dir"].format_map(paths)
        run_container(row, inputs, output)
    elif is_vm:
        row["machine"] = lane["machine"]
        row["vm_package"] = lane.get("vm_package")
        run_vm(row, inputs, output)
    else:
        command, policy = host_command(argv, outdir, lane.get("loopback", False) or row.pop("_sink", False),
                                       lane.get("user_temp", False), state_dirs, lane.get("osl_pipe", False))
        row["host_argv"] = command
        if reason := host_preflight(smoke):
            row.update(setup="preflight refusal", stderr_tail=reason)
            return
        if not shutil.which(argv[0]):
            row.update(setup="unavailable", stderr_tail=f"missing executable: {argv[0]}")
            return
        row.update(guarded(command, cwd, env,
                           row["limits"]["wall_s"], row["limits"]["rss_bytes"], disk_root=work))
        if "sandbox_apply:" in row["stderr_tail"] or "sandbox-exec:" in row["stderr_tail"]:
            row.update(setup="preflight refusal")
        else:
            row["network_policy"] = policy
        expected = {source: base, partner: revised} if op == "redline" else {source: base}
        escaped = []
        state = [d for d in state_dirs if d.is_dir() and not d.is_symlink()]
        if state_dirs:  # the tool's declared private folder: not an escape, but listed with the row
            row["state_dir_files"] = sorted(str(p.relative_to(work)) for d in state for p in d.rglob("*"))
        for path in work.rglob("*"):
            if path == outdir or path.is_relative_to(outdir) or path == inputs:
                continue
            if any(path == d or path.is_relative_to(d) for d in state):
                continue
            if path not in expected or path.is_symlink() or not path.is_file():
                escaped.append(str(path.relative_to(work)))
        for p, cid in expected.items():
            size = pins(variant)[cid]["zipped_bytes"]
            if (p.is_symlink() or not p.is_file() or p.stat().st_size != size
                    or digest(p.read_bytes()) != pinned_sha(cid, variant)):
                escaped.append(str(p.relative_to(work)))
        row["files_outside_output"] = sorted(set(escaped))
        row["escape_scope"] = "retained changes in disposable workspace"
        if not output.exists():
            # Some edition drivers return zero and put the per-document error in a sibling ledger.
            for folder in (output.parent.parent, outdir, scratch):
                log = folder / "generate_failures.json"
                if not log.resolve().is_relative_to(outdir) or not log.is_file() or log.stat().st_size > 65536:
                    continue
                try:
                    failures = json.loads(log.read_bytes())
                except ValueError:
                    continue
                if isinstance(failures, list) and len(failures) == 1 and isinstance(failures[0], dict):
                    row["adapter_diagnostic"] = str(failures[0].get("error", ""))[-8192:]
                    break
    if output.is_symlink() or not output.resolve().is_relative_to(outdir.resolve()):
        row["files_outside_output"] = (row["files_outside_output"] or []) + ["redirected output"]
        row["verification"] = {"ok": False, "error": "output path redirected"}
        return
    if not row["setup"] and (output.is_file() or row["exit_code"] == 0):
        command, _ = host_command([sys.executable, "-m", "neurotic_docx_bench.bombs.worker", "verify",
                                    op, str(output), base, revised], outdir)
        heavy = CASES[base].hostile or CASES[revised].hostile
        check = guarded(command, work, env, 120 if heavy else min(10, row["limits"]["wall_s"]),
                        4 << 30 if heavy else min(512 << 20, row["limits"]["rss_bytes"]))
        try:
            if check["exit_code"] != 0 or check["guard"]:
                raise ValueError(check["guard"] or check["stderr_tail"] or "verifier failed")
            row["verification"] = json.loads(check["stdout_tail"])
        except ValueError as exc:
            row["verification"] = {"ok": False, "error": str(exc)[:1024]}
        row["output_sha256"] = row["verification"].get("sha256")
        row["verification"]["wall_s"] = check["wall_s"]
        row["verification"]["peak_rss"] = check["peak_rss"]


def attempt(lane: dict, case: str, direction: str, *, wall_s: float = 300, rss_bytes: int = 6 << 30,
            store: Path = STORE, corpus: Path = CORPUS, allow_word: bool = False, smoke: bool = False) -> dict:
    limits_ok(wall_s, rss_bytes)
    op = lane["track"]
    if case not in CASES or direction not in directions(op):
        raise ValueError("unknown control or direction")
    base, revised = ("C1", case) if direction == "C1_to_case" else (case, "C1")
    row = dict(attempt=str(uuid.uuid4()), timestamp=datetime.now(UTC).isoformat(), case=case,
               case_sha256=pinned_sha(case), lane=lane["lane"], tool=lane["tool"],
               fixture_variant=lane.get("fixtures", "minimal"),
               input_sha256=pinned_sha(case, lane.get("fixtures", "minimal")),
               tool_version=lane["package"], operation=op, direction=direction,
               base=base, revised=revised if op == "redline" else None,
               limits={"wall_s": wall_s, "rss_bytes": rss_bytes}, isolation=lane["isolation"], argv=[],
               network_policy="not launched", wall_s=None, peak_rss=None, cgroup_peak=None,
               exit_code=None, signal=None, oom_event=None, stderr_tail="", stdout_tail="", sink_requests=None,
               egress=None, files_outside_output=None, escape=None, escape_scope=None, output_sha256=None,
               verification=None, setup=None, guard=None)
    why = lane.get("unavailable")
    if lane.get("reference") and not allow_word:
        why = "Word requires --allow-word on a dedicated macOS instance"
    if why:
        row.update(setup="unavailable", stderr_tail=why)
    else:
        workroot = (store / "work").resolve()
        workroot.mkdir(parents=True, exist_ok=True)
        try:
            with tempfile.TemporaryDirectory(dir=workroot) as d, Sink() as sink:
                # Host lanes may reach loopback only, so a fetch of a case URL lands here and is counted.
                # Docker lanes count in a sidecar instead (docker.py).
                if lane["isolation"] not in CONTAINED and not sink.error:
                    row["_sink"] = True
                _execute(row, lane, base, revised, Path(d), corpus, smoke)
                row.pop("_sink", None)
                if lane["isolation"] not in CONTAINED:
                    row["sink_requests"] = sink.snapshot()
                    if sink.error:
                        row["sink_error"] = sink.error
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            row.update(setup="preflight refusal", stderr_tail=str(exc))
    finalize(row)
    append(store, row)
    return row
