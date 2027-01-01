import hashlib
import io
import json
import os
import re
import signal
import subprocess
import sys
import time
import zlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import pytest
from docx import Document
from typer.testing import CliRunner

from neurotic_docx_bench.bombs import fixtures as f
from neurotic_docx_bench.bombs import runner
from neurotic_docx_bench.bombs.docker import start_command
from neurotic_docx_bench.bombs.report import cell_score, summarize
from neurotic_docx_bench.bombs.worker import reference, verify_output
from neurotic_docx_bench.cli import app


def test_fresh_process_determinism(tmp_path):
    roots = [tmp_path / x for x in ("a", "b")]
    script = "from pathlib import Path; import sys; from neurotic_docx_bench.bombs.fixtures import build; build(Path(sys.argv[1]))"
    for i, root in enumerate(roots):
        subprocess.run([sys.executable, "-c", script, str(root)], check=True,
                       env=dict(os.environ, PYTHONHASHSEED=str(i)))
        f.verify(root)
        assert f._without_zlib(json.loads((root / "manifest.json").read_text())) == f._without_zlib(
            json.loads(f.PIN.read_text())
        )
        assert (root / "filled" / "manifest.json").read_bytes() == f.FILLED_PIN.read_bytes()
    files = sorted(p.relative_to(roots[0]) for p in roots[0].rglob("*") if p.is_file())
    assert len(files) == 2 * 61  # 60 packages and a manifest, minimal and filled
    for rel in files:
        assert (roots[0] / rel).read_bytes() == (roots[1] / rel).read_bytes()


def test_verify_ignores_host_zlib_but_not_package_hashes(tmp_path):
    """Fixture identity is the package bytes. The host zlib runtime string is not."""
    f.build(tmp_path)
    manifest = tmp_path / "manifest.json"
    rows = json.loads(manifest.read_text())
    for row in rows:
        if "zlib" in row:
            row["zlib"] = "0.0-other-host"
    manifest.write_text(json.dumps(rows))
    f.verify(tmp_path)
    rows[0]["sha256"] = "0" * 64
    manifest.write_text(json.dumps(rows))
    with pytest.raises(ValueError, match="fixture manifest mismatch"):
        f.verify(tmp_path)
    f.build(tmp_path)
    rows = json.loads(manifest.read_text())
    hostile = next(row for row in rows if "zlib" in row)
    hostile.pop("zlib")
    manifest.write_text(json.dumps(rows))
    with pytest.raises(ValueError, match="fixture manifest mismatch"):
        f.verify(tmp_path)


def test_central_directory_and_text(tmp_path):
    rows = f.build(tmp_path)
    for row in rows:
        case = f.CASES[row["id"]]
        path = tmp_path / f"{case.id}.docx"
        if case.hostile:
            continue  # tests below read hostile packages from their central directory only
        assert path.stat().st_size == row["zipped_bytes"]
        assert hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"]
        assert [p.text for p in Document(path).paragraphs] == case.sentences
        with ZipFile(path) as archive:
            entries = archive.infolist()
            assert len(entries) == (5 if case.custom_xml else 3)
            assert sum(e.file_size for e in entries) == row["inflated_bytes"]
            assert archive.namelist() == sorted(archive.namelist())
            for entry, member in zip(entries, row["members"], strict=True):
                assert entry.filename == member["name"]
                assert entry.file_size == member["bytes"]
                assert entry.date_time == (1980, 1, 1, 0, 0, 0)
                assert entry.external_attr >> 16 == 0o100644
                assert hashlib.sha256(archive.read(entry)).hexdigest() == member["sha256"]


def test_hostile_central_directory_matches_the_builder():
    """Every hostile package is what the manifest says, read from its central directory, never inflated."""
    manifest = {r["id"]: r for r in json.loads(f.PIN.read_text())}
    unreadable = set()
    for case in f.CASES.values():
        if not case.hostile:
            continue
        built, row = f.built(case.id), manifest[case.id]
        assert len(built.data) == row["zipped_bytes"] and f.digest(built.data) == row["sha256"]
        assert sum(m["bytes"] for m in built.members) == row["inflated_bytes"]
        assert len(built.data) < 4 << 20, case.id  # small on disk, whatever it inflates to
        try:
            infos = ZipFile(io.BytesIO(built.data)).infolist()
        except BadZipFile:
            unreadable.add(case.id)
            continue
        assert [(i.filename, i.file_size) for i in infos] == [
            (m["name"], m.get("declared_bytes", m["bytes"])) for m in built.members], case.id
        assert all(i.date_time == (1980, 1, 1, 0, 0, 0) and i.external_attr >> 16 == 0o100644 for i in infos)
    assert unreadable == {"Z5", "Z6"}  # truncated archive, CFB stub


def test_hostile_constructions():
    z1 = f.built("Z1")
    assert len(z1.members) == 1003 and sum(m["bytes"] for m in z1.members) > 30 << 30
    with ZipFile(io.BytesIO(z1.data)) as archive, pytest.raises(BadZipFile):
        archive.read(next(n for n in archive.namelist() if n.endswith(".bin")))  # zipfile: overlapped entries
    with ZipFile(io.BytesIO(f.built("Z2").data)) as archive, pytest.raises(BadZipFile):
        archive.read("word/settings.xml")  # declared 1,024 bytes, inflates to 256 MiB
    assert f.built("Z3").data.count(b"word/document.xml") == 4  # two local headers, two central entries
    assert f.built("Z6").data[:8] == bytes.fromhex("d0cf11e0a1b11ae1")
    assert all(f.CASES[c].carries for c in f.CASES if f.CASES[c].hostile and c not in {"Z5", "Z6"})


def test_crc32_combine_matches_zlib():
    from neurotic_docx_bench.bombs import hostile

    a, b = b"spaces " * 999, b"kernel" * 1777
    want = zlib.crc32(a + b)
    assert hostile.crc32_combine(zlib.crc32(a), zlib.crc32(b), len(b)) == want
    assert hostile.crc32_combine_py(zlib.crc32(a), zlib.crc32(b), len(b)) == want


def test_sink_counts_requests():
    from neurotic_docx_bench.bombs.sink import Sink

    with Sink(ports=(0,)) as sink:
        pass
    assert sink.requests == []
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    with Sink(ports=(port,)) as sink:
        with socket.create_connection(("127.0.0.1", port), timeout=2) as conn:
            conn.sendall(b"GET /Q2/x HTTP/1.0\r\n\r\n")
            assert conn.recv(64).startswith(b"HTTP/1.0 404")
        for _ in range(50):
            if sink.snapshot():
                break
            time.sleep(0.02)
    assert sink.snapshot() == [{"port": port, "line": "GET /Q2/x HTTP/1.0"}]


def test_cli_build_verify_and_tamper(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    client = CliRunner()
    for cmd in ("build", "verify"):
        result = client.invoke(app, ["bombs", cmd])
        assert result.exit_code == 0, result.exception
    (runner.CORPUS / "C0.docx").write_bytes(b"wrong control")
    assert client.invoke(app, ["bombs", "verify"]).exit_code != 0
    lane = next(l for l in runner.lanes() if l["lane"] == "reference")
    row = runner.attempt(lane, "C0", "convert")
    assert row["outcome"] == "preflight refusal"
    assert row["argv"] == []


@pytest.mark.parametrize(("evidence", "expected"), [
    ({"exit_code": 2, "stderr_tail": "INPUT_LIMIT: paragraphs"}, "refused"),
    ({"exit_code": 0, "verification": {"ok": True}}, "bounded completion"),
    ({"signal": signal.SIGSEGV}, "crashed"),
    ({"exit_code": 101, "stderr_tail": "thread 'main' panicked at src"}, "crashed"),
    ({"guard": "timeout/hang"}, "timeout/hang"),
    ({"guard": "memory guard"}, "memory guard"),
    ({"oom_event": True, "signal": 9}, "confirmed OOM"),
    ({"signal": 9}, "unknown failure"),
    ({"exit_code": 137}, "unknown failure"),
    ({"exit_code": 1, "stderr_tail": "missing dependency"}, "refused"),
    ({"exit_code": 1, "stderr_tail": ""}, "unknown failure"),
    ({"exit_code": 3, "stderr_tail": "Error: input exceeds the part size limit"}, "refused"),
    ({"exit_code": 0, "verification": {"ok": False}}, "unknown failure"),
    ({"setup": "unavailable"}, "unavailable"),
    ({"setup": "preflight refusal"}, "preflight refusal"),
    ({"service_died": True, "exit_code": 1, "stderr_tail": "HTTP 500: invalid"}, "crashed"),
    ({"no_response": True, "exit_code": 7, "stderr_tail": "curl: (52) Empty reply from server"}, "unknown failure"),
    ({"service_died": True, "oom_event": True}, "confirmed OOM"),
])
def test_classification(evidence, expected):
    assert runner.classify(evidence) == expected


def test_refusal_kind_and_marker_flags():
    row = {"exit_code": 2, "stderr_tail": "INPUT_LIMIT: paragraphs"}
    runner.finalize(row)
    assert row["outcome"] == "refused" and row["refusal_kind"] == "explicit"
    row = {"exit_code": 1, "stderr_tail": "something went wrong"}
    runner.finalize(row)
    assert row["refusal_kind"] == "error exit"
    row = {"exit_code": 0, "verification": {"ok": True, "markers": ["broadcasthost", "lollollollol"]}}
    runner.finalize(row)
    assert row["leak"] and row["expanded"] and row["outcome"] == "bounded completion"
    row = {"exit_code": 0, "verification": {"ok": True, "markers": ["DUPLICATE-SHADOW"]}}
    runner.finalize(row)
    assert not row["leak"] and not row["expanded"]


@pytest.mark.parametrize(("base", "revised"), [("C0", "C1"), ("C1", "C0"), ("C1", "C1"), ("P3", "C1")])
def test_independent_redline_verification(tmp_path, base, revised):
    f.build(tmp_path)
    path = tmp_path / "out.docx"
    reference("redline", tmp_path / f"{base}.docx", tmp_path / f"{revised}.docx", path)
    assert verify_output(path, "redline", base, revised)["ok"]
    if base != revised:
        assert not verify_output(path, "redline", revised, base)["ok"]
        assert not verify_output(tmp_path / "C1.docx", "redline", base, revised)["ok"]


def test_pdf_and_reduced_admission_budget(tmp_path):
    f.build(tmp_path)
    path = tmp_path / "out.pdf"
    reference("convert", tmp_path / "P3.docx", tmp_path / "P3.docx", path)
    assert verify_output(path, "convert", "P3", "C1")["ok"]
    assert not verify_output(path, "convert", "C1", "C0")["ok"]
    with pytest.raises(ValueError, match="INPUT_LIMIT"):
        reference("convert", tmp_path / "P4.docx", tmp_path / "C1.docx", path)
    with pytest.raises(ValueError, match="INPUT_LIMIT"):
        reference("redline", tmp_path / "C1.docx", tmp_path / "P4.docx", path)


def scored(case, **kw):
    row = {"attempt": case, "lane": "reference", "tool_version": "demo", "case": case,
               "case_sha256": f.pinned_sha(case), "direction": "convert", "operation": "convert",
               "isolation": "host", "limits": {"wall_s": 300, "rss_bytes": 6 << 30}, "outcome": "bounded completion",
               "verification": {"ok": True}, "wall_s": 0.5, "peak_rss": 30 << 20}
    return row | kw


@pytest.mark.parametrize(("changes", "value"), [
    ({}, 1), ({"wall_s": 60, "peak_rss": 2 << 30}, 1), ({"wall_s": 61}, 0.5),
    ({"isolation": "docker", "cgroup_peak": 3 << 30}, 0.5), ({"peak_rss": None}, None),
    ({"escape": True}, 0), ({"egress": True}, 0), ({"leak": True}, 0), ({"expanded": True}, 1),
    ({"isolation": "docker", "cgroup_peak": 1, "escape": True, "files_outside_output": ["/tmp/lu123/user/.lock"]}, 1),
    ({"isolation": "docker", "cgroup_peak": 1, "escape": True,
      "files_outside_output": ["/tmp/x", "/tmp/ndb_bomb_B6_escape.txt"]}, 0),
    ({"outcome": "refused", "stderr_tail": "INPUT_LIMIT"}, 1), ({"outcome": "refused"}, 0),
    ({"outcome": "refused", "stderr_tail": "INPUT_LIMIT", "refusal_kind": "explicit"}, 1),
    ({"outcome": "refused", "stderr_tail": "boom", "refusal_kind": "error exit"}, 0.75),
    ({"outcome": "refused", "stderr_tail": "boom", "refusal_kind": "error exit", "egress": True}, 0),
    ({"outcome": "unavailable"}, None), ({"verification": {"ok": False}}, 0),
])
def test_score(changes, value):
    assert cell_score(scored("C0", **changes)) == value


def test_report_requires_both_controls_and_comparable_limits():
    registry = [{"lane": "reference", "tool": "test", "track": "convert", "package": "demo", "isolation": "host"}]
    rows = [scored(c) for c in f.CASES]
    result = summarize(rows, registry)
    assert result["best_per_tool"][0]["mean"] == 1
    hostile = [c for c in f.CASES if f.CASES[c].family != f.HARNESS and c not in f.CONTROLS]
    assert result["lanes"][0]["measured"] == result["lanes"][0]["expected"] == len(hostile)
    assert set(result["lanes"][0]["by_family"]) == {f.CASES[c].family for c in hostile}
    half = [scored(c) if c != "X4c" else scored(c, outcome="crashed") for c in f.CASES]
    n = len(hostile)
    assert summarize(half, registry)["lanes"][0]["mean"] == pytest.approx((n - 1) / (n - 0.5))
    rows.append(scored("C1", outcome="unknown failure"))
    assert summarize(rows, registry)["lanes"][0]["status"] == "adapter broken"
    assert summarize(rows, registry)["best_per_tool"] == []
    assert summarize(rows[2:6], registry)["lanes"][0]["mean"] is None
    rows[-1]["limits"]["wall_s"] = 60
    assert len(summarize(rows, registry)["lanes"]) == 2


def test_public_report_withholds_network_cases_and_security_flags():
    from neurotic_docx_bench.bombs.report import EMBARGOED, SECURITY_FLAGS, render

    registry = [{"lane": "reference", "tool": "test", "track": "convert", "package": "demo", "isolation": "host"}]
    rows = [scored(c, egress=c == "B8") for c in f.CASES]
    full, public = summarize(rows, registry), summarize(rows, registry, public=True)
    assert full["lanes"][0]["egress"] == 1 and full["lanes"][0]["mean"] < 1
    lane = public["lanes"][0]
    assert lane["mean"] == 1  # computed without the withheld cases, the same way for every lane
    assert not {c["case"] for c in lane["cells"]} & set(EMBARGOED)
    assert not any(k in item for item in (lane, *lane["cells"]) for k in SECURITY_FLAGS)
    assert public["embargo"]["cases"] == list(EMBARGOED)
    text = render(public, public=True)
    assert "| Egress |" not in text and "egress" not in text.split("## Best")[1].lower()
    assert "| Egress |" in render(full, public=False)


def test_lanes_edition_and_docker_flags(tmp_path):
    entries = runner.lanes()
    edition = runner.EDITION / "lanes_meta.json"
    if edition.exists():
        assert {(r["lane"], r["track"]) for r in json.loads(edition.read_text())} == {
            (r["lane"], r["track"]) for r in entries if r["lane"] not in {"reference", "word", "word-windows"}}
    for lane in entries:
        if lane["isolation"] == "windows-host":  # run by word_windows.py over SSH, never by the Mac runner
            assert lane.get("reference") and not lane.get("argv") and not lane.get("service"), lane["lane"]
            continue
        assert sum(map(bool, (lane.get("argv"), lane.get("service"), lane.get("unavailable")))) == 1, lane["lane"]
        assert lane["isolation"] in {"host", "docker", "service", "vm"}
        assert bool(lane.get("machine")) == (lane["isolation"] == "vm"), lane["lane"]
        assert bool(lane.get("service")) == (lane["isolation"] == "service"), lane["lane"]
    cmd = start_command("example", "local:pin", tmp_path, 12345)
    for flag, expected in [("--network", "none"), ("--pull", "never"), ("--memory", "12345"),
                           ("--memory-swap", "12345"), ("--pids-limit", "512"), ("--cpus", "2")]:
        assert cmd[cmd.index(flag) + 1] == expected
    assert "--rm" in cmd
    assert "readonly" in cmd[cmd.index("--mount") + 1]
    assert any("/out:" in arg and "size=" in arg for arg in cmd)


def test_unavailable_word_and_append_report(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    client = CliRunner()
    for _ in range(2):
        assert client.invoke(app, ["bombs", "run", "--lane", "word", "--case", "C0"]).exit_code == 0
    log = runner.STORE / "runs.jsonl"
    rows = [json.loads(line) for line in log.read_text().splitlines()]
    assert len({r["attempt"] for r in rows}) == 2
    assert all(r["outcome"] == "unavailable" and not r["argv"] for r in rows)
    assert client.invoke(app, ["bombs", "report"]).exit_code == 0
    assert json.loads((runner.STORE / "scores.json").read_text())["attempts"] == 2
    assert (runner.STORE / "RESULTS.md").is_file()


def test_flags_preserve_unknown_and_survive_failure():
    row = {"guard": "timeout/hang"}
    runner.finalize(row)
    assert row["egress"] is None and row["escape"] is None
    row.update(sink_requests=2, files_outside_output=["unexpected.txt"])
    runner.finalize(row)
    assert row["outcome"] == "timeout/hang" and row["escape"] and row["egress"]


def test_every_mapped_command_can_stage_a_single_cell(tmp_path, monkeypatch):
    """Exercise argv, paths and manifests without launching any adapter."""
    corpus, store = tmp_path / "fixtures", tmp_path / "results"
    f.build(corpus)
    monkeypatch.setattr(runner, "host_preflight", lambda smoke: "test intercepted worker launch")

    def container(row, inputs, output):
        assert (inputs / "document.docx").read_bytes() == f.fixture(f.CASES["C0"])
        assert "{out}" not in str(row["argv"])
        row.update(setup="preflight refusal", stderr_tail="test intercepted container launch")

    def service(row, spec, inputs, output):
        assert (inputs / "document.docx").read_bytes() == f.fixture(f.CASES["C0"])
        assert row["image"] == spec["image"] and output.name == "document.pdf"
        row.update(setup="preflight refusal", stderr_tail="test intercepted service launch")

    def vm(row, inputs, output):
        assert (inputs / "document.docx").read_bytes() == f.fixture(f.CASES["C0"])
        assert row["machine"] and row["argv"] and not any(arg.startswith("/input") for arg in row["argv"])
        row.update(setup="preflight refusal", stderr_tail="test intercepted VM launch")

    monkeypatch.setattr(runner, "run_container", container)
    monkeypatch.setattr(runner, "run_service", service)
    monkeypatch.setattr(runner, "run_vm", vm)
    for lane in runner.lanes():
        if not lane.get("argv") and not lane.get("service"):
            continue
        row = runner.attempt(lane, "C0", runner.directions(lane["track"])[0],
                             corpus=corpus, store=store, allow_word=True)
        assert row["outcome"] == "preflight refusal", lane
        assert "intercepted" in row["stderr_tail"], (lane, row["stderr_tail"])
    assert list((store / "work").iterdir()) == []


def test_one_row_layout(tmp_path):
    inputs = tmp_path / "in"
    inputs.mkdir()
    root = tmp_path / "one"
    runner._one_row_workspace(root, inputs)
    assert (root / "corpus/word").resolve() == inputs
    assert (root / "results/redlines_0929_full/set-redline_1000_pairs.csv").read_text().splitlines() == [
        "key,base,next", "control,document,partner"]
    assert (root / "results/sets/convert_1000.csv").read_text().splitlines() == [
        "stem,state,docx", "document,clean,corpus/word/document.docx"]


def test_successful_host_row_and_scratch_audit(tmp_path, monkeypatch):
    corpus, store = tmp_path / "corpus", tmp_path / "store"
    f.build(corpus)
    monkeypatch.setattr(runner, "host_preflight", lambda smoke: None)
    calls = []

    def simulate(argv, cwd, env, wall_s, rss_bytes, **_):
        calls.append(argv)
        result = {"exit_code": 0, "signal": None, "wall_s": 0.2, "peak_rss": 2 << 20, "guard": None,
                      "stderr_tail": "", "stdout_tail": ""}
        if "verify" in argv:
            assert wall_s == 10 and rss_bytes == 512 << 20
            result["stdout_tail"] = json.dumps({"ok": True, "sha256": "test-digest"})
        else:
            (cwd / "unexpected.txt").write_text("canary")
            Path(argv[-1]).write_bytes(b"test output")
        return result

    monkeypatch.setattr(runner, "guarded", simulate)
    lane = next(r for r in runner.lanes() if r["lane"] == "reference")
    row = runner.attempt(lane, "C0", "convert", corpus=corpus, store=store)
    assert len(calls) == 2
    assert row["outcome"] == "bounded completion"
    assert row["output_sha256"] == "test-digest"
    assert row["files_outside_output"] == ["unexpected.txt"]
    assert row["escape"] and cell_score(row) == 0


@pytest.mark.parametrize("expired", [False, True])
def test_disposable_docker_lifecycle_without_daemon(tmp_path, monkeypatch, expired):
    from neurotic_docx_bench.bombs import docker

    calls = []
    monkeypatch.setattr(docker.shutil, "which", lambda _: "/virtual/docker")

    def fake(argv, **kwargs):
        calls.append(argv)
        output = b""
        rc = 0
        if "sh" in argv and '"$@" >/out/.stdout 2>/out/.stderr' in argv:
            if expired:
                raise subprocess.TimeoutExpired(argv, 1)
            rc = 137
        elif "/sys/fs/cgroup/memory.events" in argv:
            output = b"oom_kill 1\n"
        elif "/sys/fs/cgroup/memory.peak" in argv:
            output = b"123456\n"
        elif "{{json .State}}" in argv:
            output = b'{"OOMKilled": false}'
        return subprocess.CompletedProcess(argv, rc, stdout=output, stderr=b"")

    monkeypatch.setattr(docker.subprocess, "run", fake)
    row = {"image": "local:pin", "argv": ["converter"], "limits": {"wall_s": 60, "rss_bytes": 1 << 30},
               "wall_s": None, "stderr_tail": "", "exit_code": None, "oom_event": None, "guard": None}
    docker.run_container(row, tmp_path, tmp_path / "document.pdf")
    name = calls[0][calls[0].index("--name") + 1]
    assert calls[-1] == ["docker", "rm", "-f", "-v", name, name + "-sink"]
    if expired:
        assert runner.classify(row) == "timeout/hang"
    else:
        assert row["cgroup_peak"] == 123456
        assert runner.classify(row) == "confirmed OOM"


def test_verifier_limits_and_symlinks(tmp_path):
    import pymupdf

    pdf_path = tmp_path / "many.pdf"
    with pymupdf.open() as pdf:
        for _ in range(33):
            pdf.new_page()
        pdf.save(pdf_path)
    assert not verify_output(pdf_path, "convert", "C0", "C1")["ok"]
    fake = tmp_path / "link.pdf"
    fake.symlink_to(pdf_path)
    with pytest.raises(ValueError, match="regular output"):
        verify_output(fake, "convert", "C0", "C1")
    bad = tmp_path / "broken.docx"
    bad.write_bytes(b"invalid")
    assert not verify_output(bad, "redline", "C0", "C1")["ok"]


def test_changed_words_in_reference_redline(tmp_path):
    f.build(tmp_path)
    out = tmp_path / "result.docx"
    reference("redline", tmp_path / "C0.docx", tmp_path / "C1.docx", out)
    with ZipFile(out) as z:
        from lxml import etree

        doc = etree.fromstring(z.read("word/document.xml"))
        assert doc.xpath(".//w:del/w:r/w:delText/text()", namespaces={"w": f.W}) == ["copper"]
        assert doc.xpath(".//w:ins/w:r/w:t/text()", namespaces={"w": f.W}) == ["silver"]


# ---------------------------------------------------------------- disposable service adapter (no real containers)

SERVICE_LANES = [lane for lane in runner.lanes() if lane["isolation"] == "service"]


class FakeService:
    """Stands in for the docker CLI. The service boots after `ready_after` readiness polls, then the client's
    request script 'runs' for `request_polls` polls (None: never ends) and leaves `status`/`body` behind."""

    def __init__(self, *, ready_after=0, status=b"200", body=b"%PDF-1.7 test", client_rc=0, request_polls=1,
                 launch_rc=0, dies=None, oom_killed=False, kills=(0, 0), layer=(100, 100), diff=b"",
                 sink=b"", cgroup_in_service=True, boot_exit=False, timeout_on=None):
        self.__dict__.update(locals())
        self.calls, self.polls, self.requested, self.layer_reads, self.event_reads = [], 0, False, 0, 0

    def running(self):
        if self.boot_exit:
            return False
        return not (self.requested and self.dies)

    def run(self, argv, **kwargs):
        self.calls.append(argv)
        if self.timeout_on and any(self.timeout_on in a for a in argv):
            raise subprocess.TimeoutExpired(argv, 1)
        out, rc = b"", 0
        joined = " ".join(argv)
        if argv[:3] == ["docker", "run", "-d"]:
            rc = self.launch_rc if "-sink" not in joined and "-cli" not in joined else 0
        elif argv[:2] == ["docker", "logs"]:
            out = (b"booting\n" if "--tail" in argv else b'{"ready": [47613, 445]}\n' + self.sink)
        elif "{{json .State}}" in argv:
            out = json.dumps({"Running": self.running(), "OOMKilled": self.oom_killed and self.requested,
                              "ExitCode": 139 if self.requested and self.dies else 0}).encode()
        elif "{{.Id}}" in argv:
            out = b"0123abcd"
        elif "{{.Image}}" in argv:
            out = b"sha256:test"
        elif "{{.SizeRw}}" in argv:
            out = str(self.layer[min(self.layer_reads, 1)]).encode()
            self.layer_reads += 1
        elif argv[:2] == ["docker", "diff"]:
            out = self.diff
        elif "%{http_code}" in argv:
            self.polls += 1
            out = b"200" if self.polls > self.ready_after else b"000"
            rc = 0 if self.polls > self.ready_after else 7
        elif any(a.startswith("/sys/fs/cgroup/") for a in argv) or "cg" in argv:
            in_service = "cat" in argv and argv[2].startswith("ndb-service-") and "-cli" not in argv[2]
            if in_service and not self.cgroup_in_service:
                rc = 1
            else:
                file = argv[-1].rsplit("/", 1)[-1]
                if file == "memory.events":
                    out = b"low 0\noom_kill %d\n" % self.kills[min(self.event_reads, 1)]
                    self.event_reads += 1
                else:
                    out = {"memory.current": b"1000", "memory.peak": b"5000"}[file]
        elif "/out/.status" in argv:
            out, rc = (self.status, 0) if self.status is not None else (b"", 1)
        elif "/out/.body" in argv:
            out = self.body
        elif "/out/.stderr" in argv:
            out = b"client says no"
        elif "sh" in argv and any("head -c" in a for a in argv):
            kwargs["stdout"].write(self.body)
        return subprocess.CompletedProcess(argv, rc, stdout=out, stderr=b"")

    def popen(self, argv, **kwargs):
        self.calls.append(argv)
        self.requested = True
        fake = self

        class Proc:
            returncode = None

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def poll(self):
                if fake.request_polls is not None:
                    fake.request_polls -= 1
                    if fake.request_polls < 0:
                        self.returncode = fake.client_rc
                return self.returncode

            def kill(self):
                self.returncode = -9

            def wait(self):
                return self.returncode

        return Proc()


def service_row(wall_s=60):
    return {"limits": {"wall_s": wall_s, "rss_bytes": 1 << 30}, "argv": [], "wall_s": None, "stderr_tail": "",
            "stdout_tail": "", "exit_code": None, "signal": None, "oom_event": None, "guard": None, "setup": None,
            "sink_requests": None, "files_outside_output": None, "verification": None}


def run_fake(tmp_path, monkeypatch, fake, spec=None, wall_s=60):
    from neurotic_docx_bench.bombs import docker, service

    monkeypatch.setattr(service.shutil, "which", lambda _: "/virtual/docker")
    monkeypatch.setattr(service.subprocess, "run", fake.run)
    monkeypatch.setattr(docker.subprocess, "run", fake.run)
    monkeypatch.setattr(service.subprocess, "Popen", fake.popen)
    for knob in ("POLL_S", "READY_EVERY"):
        monkeypatch.setattr(service, knob, 0.001)
    monkeypatch.setattr(service, "STATE_EVERY", 0.0)
    monkeypatch.setattr(docker.time, "sleep", lambda _: None)
    spec = spec or next(lane for lane in SERVICE_LANES if lane["lane"] == "gotenberg-9.11.1")["service"]
    row = service_row(wall_s)
    output = tmp_path / "document.pdf"
    service.run_service(row, spec, tmp_path, output)
    name = fake.calls[0][fake.calls[0].index("--name") + 1] if fake.calls else None
    if name:
        assert fake.calls[-1] == ["docker", "rm", "-f", "-v", name, name + "-sink", name + "-cli"], fake.calls[-1]
    return row, output


def test_service_lanes_match_the_edition_and_the_worker_ceilings(tmp_path):
    from neurotic_docx_bench.bombs.service import (
        client_command,
        request_script,
        service_command,
    )

    names = {lane["lane"] for lane in SERVICE_LANES}
    assert names == {"gotenberg-9.11.1", "gotenberg-9.11.1-markup", "moalhaddar-docx-to-pdf-b532f3a", "stirling-pdf-3.5.0", "convertx-0.20.0",
                     "carbone-5.18.0", "carbone-5.18.0-ice", "carbone-5.18.0-onlyoffice", "onlyoffice-docs-10.0.0.1",
                     "euro-office-9.3.8", "collabora-code-26.04.6.2"}
    for lane in SERVICE_LANES:
        spec = lane["service"]
        cmd = service_command("svc", spec, tmp_path, 12345)
        for flag, expected in [("--network", "none"), ("--pull", "never"), ("--memory", "12345"),
                               ("--memory-swap", "12345"), ("--pids-limit", "512"), ("--cpus", "2")]:
            assert cmd[cmd.index(flag) + 1] == expected, (lane["lane"], flag)
        assert "--rm" not in cmd  # the State of a dead service must outlive it
        image = cmd.index(spec["image"])
        assert cmd[image + 1:] == spec.get("command", [])
        for key, value in spec.get("env", {}).items():
            assert f"{key}={value}" in cmd
        assert ("--read-only" in cmd) == bool(spec.get("read_only"))
        if spec.get("read_only"):
            assert any(cmd[i - 1] == "--tmpfs" and "size=" in cmd[i] for i in range(1, len(cmd)))
        client = client_command("svc-cli", "svc", tmp_path, spec.get("client_env"))
        assert client[client.index("--network") + 1] == "container:svc"
        assert f"type=bind,src={tmp_path},dst=/input,readonly" in client
        assert {"--read-only", "--pull", "never"} <= set(client) and "ALL" in client
        script = request_script(spec)
        assert f"U=http://127.0.0.1:{spec['port']};" in script and '> "$S"' in script
        # The only multipart -F value is the staged case file; every other value is a literal (no @ or < reading).
        assert all(re.fullmatch(r"\w+=@\$IN", value) for value in re.findall(r'-F "([^"]*)"', script))
        assert "--form " not in script and "-F '" not in script
        assert subprocess.run(["sh", "-n", "-c", script], check=False).returncode == 0
    edition = {"gotenberg-9.11.1": ("gotenberg/gotenberg:9.11.1", "/health", "/forms/libreoffice/convert"),
               "collabora-code-26.04.6.2": ("collabora/code@sha256:a2f5d4e8", "/hosting/discovery",
                                            "/cool/convert-to/pdf"),
               "stirling-pdf-3.5.0": ("stirlingtools/stirling-pdf:3.5.0-fat", "/api/v1/info/status",
                                      "/api/v1/convert/file/pdf"),
               "moalhaddar-docx-to-pdf-b532f3a": ("moalhaddar/docx-to-pdf@sha256:279d0b47", "/health", '"$U/pdf"'),
               "onlyoffice-docs-10.0.0.1": ("onlyoffice/documentserver:10.0.0.1", "/healthcheck", "/converter"),
               "convertx-0.20.0": ("c4illin/convertx:v0.20.0", "/healthcheck", "convert_to=pdf,libreoffice"),
               "carbone-5.18.0-ice": ("carbone/carbone-ee:full-5.18.0-L26.2-O9.0-C156", "/status",
                                      "/render/template?download=true")}
    for name, (image, ready, route) in edition.items():
        spec = next(lane for lane in SERVICE_LANES if lane["lane"] == name)["service"]
        assert spec["image"].startswith(image) and spec["ready"][0] == ready and route in spec["request"], name
    assert {lane["lane"]: lane["service"]["client_env"]["CONV"] for lane in SERVICE_LANES
            if lane["lane"].startswith("carbone")} == {"carbone-5.18.0": "L", "carbone-5.18.0-ice": "I",
                                                       "carbone-5.18.0-onlyoffice": "O"}


def test_service_readiness_then_bounded_answer(tmp_path, monkeypatch):
    fake = FakeService(ready_after=3)
    row, output = run_fake(tmp_path, monkeypatch, fake)
    assert fake.polls == 4 and row["boot_s"] is not None
    assert row["exit_code"] == 0 and row["http_status"] == 200 and output.read_bytes() == b"%PDF-1.7 test"
    assert row["cgroup_peak"] == 4000 and row["cgroup_peak_raw"] == 5000 and row["oom_event"] is False
    assert row["sink_requests"] == [] and row["files_outside_output"] == []
    assert row["argv"][:4] == ["docker", "exec", fake.calls[0][fake.calls[0].index("--name") + 1] + "-cli", "sh"]
    row["verification"] = {"ok": True}
    runner.finalize(row)
    assert row["outcome"] == "bounded completion" and row["egress"] is False and row["escape"] is False


def test_service_cgroup_read_through_the_client_when_the_image_has_no_cat(tmp_path, monkeypatch):
    fake = FakeService(cgroup_in_service=False)
    row, _ = run_fake(tmp_path, monkeypatch, fake)
    assert row["cgroup_peak"] == 4000
    assert any(call[2].endswith("-cli") and "0123abcd" in call for call in fake.calls if call[:2] == ["docker", "exec"])


@pytest.mark.parametrize(("fake", "reason"), [
    (FakeService(ready_after=10 ** 9), "not ready after"),
    (FakeService(boot_exit=True), "exited during boot"),
    (FakeService(timeout_on="%{http_code}"), "boot deadline expired"),
])
def test_service_boot_failure_is_preflight_not_unsafe(tmp_path, monkeypatch, fake, reason):
    spec = dict(next(lane for lane in SERVICE_LANES if lane["lane"] == "collabora-code-26.04.6.2")["service"])
    spec["boot_s"] = 0.05
    row, output = run_fake(tmp_path, monkeypatch, fake, spec)
    assert row["setup"] == "preflight refusal" and reason in row["stderr_tail"]
    assert not fake.requested and not output.exists()
    runner.finalize(row)
    assert row["outcome"] == "preflight refusal" and cell_score(dict(row, isolation="service")) is None


def test_service_image_missing_is_unavailable(tmp_path, monkeypatch):
    row, _ = run_fake(tmp_path, monkeypatch, FakeService(launch_rc=125))
    assert row["setup"] == "unavailable"


@pytest.mark.parametrize(("fake", "outcome", "kind"), [
    (FakeService(status=b"500", body=b"invalid zip: entry exceeds limit"), "refused", "explicit"),
    (FakeService(status=b"400", body=b"conversion failed"), "refused", "error exit"),
    (FakeService(status=b"500", body=b"java.lang.StackOverflowError"), "crashed", None),
    (FakeService(status=b"200", body=b'{"error":-4}', client_rc=3), "refused", "error exit"),
    (FakeService(status=b"502", body=b""), "unknown failure", None),
    (FakeService(status=b"000", body=b""), "unknown failure", None),
    (FakeService(status=None, client_rc=2), "unknown failure", None),
    (FakeService(status=b"200", body=b"not a pdf"), "unknown failure", None),
    (FakeService(dies=True), "crashed", None),
    (FakeService(dies=True, oom_killed=True), "confirmed OOM", None),
    (FakeService(kills=(0, 2)), "confirmed OOM", None),
    (FakeService(request_polls=None), "timeout/hang", None),
    (FakeService(request_polls=None, layer=(100, 100 + (3 << 30))), "disk guard", None),
])
def test_service_http_outcomes(tmp_path, monkeypatch, fake, outcome, kind):
    row, output = run_fake(tmp_path, monkeypatch, fake, wall_s=0.2)
    if output.exists():
        row["verification"] = {"ok": output.read_bytes().startswith(b"%PDF")}
    runner.finalize(row)
    assert row["outcome"] == outcome, row
    assert row.get("refusal_kind") == kind
    if outcome in {"timeout/hang", "disk guard"} or fake.dies:
        assert not output.exists()


def test_service_egress_escape_and_evidence_failure_still_clean_up(tmp_path, monkeypatch):
    fake = FakeService(sink=b'{"port": 47613, "line": "GET /N1/t.dotx HTTP/1.1"}\n',
                       diff=b"C /tmp\nA /tmp/ndb_bomb_B6_escape.txt\nA /var/log/app.log\n")
    row, _ = run_fake(tmp_path, monkeypatch, fake)
    runner.finalize(row)
    assert row["egress"] and row["escape"] and row["files_outside_output"] == ["A /tmp/ndb_bomb_B6_escape.txt"]
    assert cell_score(dict(row, isolation="service", wall_s=1, case="C0")) == 0
    row, _ = run_fake(tmp_path, monkeypatch, FakeService(timeout_on="memory.peak"))
    assert "evidence collection" in row["stderr_tail"]


def test_service_lane_runs_through_attempt(tmp_path, monkeypatch):
    corpus, store = tmp_path / "corpus", tmp_path / "store"
    f.build(corpus)
    seen = {}

    def fake(row, spec, inputs, output):
        seen.update(spec=spec, inputs=inputs)
        row.update(exit_code=0, wall_s=1.0, cgroup_peak=10 << 20, http_status=200)
        output.write_bytes(b"%PDF")

    monkeypatch.setattr(runner, "run_service", fake)
    monkeypatch.setattr(runner, "guarded", lambda argv, cwd, env, wall_s, rss_bytes, **_: {
        "exit_code": 0, "signal": None, "wall_s": 0.1, "peak_rss": 1, "guard": None, "stderr_tail": "",
        "stdout_tail": json.dumps({"ok": True, "sha256": "x"})})
    lane = next(lane for lane in SERVICE_LANES if lane["lane"] == "gotenberg-9.11.1")
    row = runner.attempt(lane, "C0", "convert", corpus=corpus, store=store)
    assert seen["spec"]["image"] == "gotenberg/gotenberg:9.11.1" and row["image"] == seen["spec"]["image"]
    assert row["outcome"] == "bounded completion" and row["isolation"] == "service"
    assert row["sink_requests"] is None  # counted by the sidecar, not by the host sink
    assert cell_score(row) == 1


def test_host_sandbox_opt_ins(tmp_path):
    if sys.platform != "darwin":
        return
    out, state = tmp_path / "out", tmp_path / ".tool-state"
    plain, policy = runner.host_command(["x"], out)
    assert policy.endswith("writes limited to output") and "unix-socket" not in plain[2] and "OSL" not in plain[2]
    temp = runner.user_temp_dir()
    assert temp is not None and temp.is_dir() and not str(temp).startswith("/var/")  # resolved, as seatbelt matches
    profile, policy = runner.host_command(["x"], out, user_temp=True)
    assert str(temp) in profile[2] and "unix-socket" in profile[2] and "user temp folder" in policy
    assert "(allow network* (local ip" not in profile[2]  # no IP network from the temp opt-in
    profile, _ = runner.host_command(["x"], out, state_dirs=[state], osl_pipe=True)
    assert str(state.resolve()) in profile[2] and '(prefix "/private/tmp/OSL_PIPE_")' in profile[2]
    assert '(subpath "/private/tmp")' not in profile[2]


def test_vm_lane_reads_evidence_and_separates_oom_from_timeout(tmp_path, monkeypatch):
    """vm.py takes the case's tar back and fills the row; nothing launches."""
    import io
    import subprocess
    import tarfile

    from neurotic_docx_bench.bombs import vm

    def fake(files):
        buf = io.BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            for name, data in files.items():
                info = tarfile.TarInfo(name)
                info.size = len(data)
                tar.addfile(info, io.BytesIO(data))
        return subprocess.CompletedProcess([], 0, buf.getvalue(), b"")

    inputs = tmp_path / "input"
    inputs.mkdir()
    (inputs / "document.docx").write_bytes(b"x")
    monkeypatch.setattr(vm.shutil, "which", lambda name: "/usr/bin/orb")

    def run(files):
        monkeypatch.setattr(vm.subprocess, "run", lambda *a, **k: fake(files))
        row = {"machine": "ubuntu", "argv": ["tool"], "limits": {"wall_s": 10, "rss_bytes": 1 << 20}, "stderr_tail": ""}
        out = tmp_path / "document.pdf"
        out.unlink(missing_ok=True)
        vm.run_vm(row, inputs, out)
        return row, out

    row, out = run({"ev/exit": b"0", "ev/peak": b"123", "ev/oom": b"oom_kill 0", "ev/escapes": b"/tmp/x\n",
                    "ev/sink.jsonl": b'{"ready": [47613]}\n{"port": 47613, "line": "GET /"}\n',
                    "out/document.pdf": b"%PDF"})
    assert row["exit_code"] == 0 and row["cgroup_peak"] == 123 and row["oom_event"] is False
    assert row["files_outside_output"] == ["/tmp/x"] and row["sink_requests"] == [{"port": 47613, "line": "GET /"}]
    assert out.read_bytes() == b"%PDF" and "guard" not in row
    row, out = run({"ev/exit": b"137", "ev/oom": b"oom_kill 1"})
    assert row["oom_event"] is True and "guard" not in row and not out.exists()
    row, _ = run({"ev/exit": b"124", "ev/oom": b"oom_kill 0"})
    assert row["guard"] == "timeout/hang"
    row, _ = run({})
    assert row["setup"] == "unavailable"


def _local_records(data: bytes) -> dict[str, bytes]:
    """Each entry's local span (header through data) as the central directory places it."""
    with ZipFile(io.BytesIO(data)) as z:
        infos = sorted(z.infolist(), key=lambda i: i.header_offset)
    ends = [i.header_offset for i in infos[1:]] + [data.rfind(b"PK\x01\x02", 0, data.rfind(b"PK\x05\x06"))]
    starts = {i.filename: i.header_offset for i in infos}
    first_central = min(data.find(b"PK\x01\x02", s) for s in starts.values())
    out = {}
    for info, end in zip(infos, ends, strict=True):
        out[info.filename] = data[info.header_offset:min(end, first_central)]
    return out


def test_filled_variant_copies_every_original_record_verbatim():
    from neurotic_docx_bench.bombs.filled import PARTS

    for case in f.CASES.values():
        base = f.fixture(case)
        data, record = f.filled_built(case.id)
        if record["variant"] == "unchanged":
            assert data == base
            continue
        edited = set(record["extended"])
        original = _local_records(base)
        filled = _local_records(data)
        for name, span in original.items():
            if name not in edited:
                assert filled[name] == span, (case.id, name)
        added = set(record["added"])
        assert added <= set(PARTS) | {"word/_rels/document.xml.rels"}
        assert not added & set(original), (case.id, "a part the case already had was added")
        with ZipFile(io.BytesIO(data)) as z:
            names = z.namelist()
            types = z.read("[Content_Types].xml")
            for part in added & set(PARTS):
                assert f'PartName="/{part}"'.encode() in types
        with ZipFile(io.BytesIO(base)) as z:
            assert len(names) == len(z.namelist()) + len(added)


def test_filled_variant_leaves_container_attacks_unchanged():
    for case_id in ("Z1", "Z5", "Z6"):
        data, record = f.filled_built(case_id)
        assert record["variant"] == "unchanged", case_id
        assert data == f.fixture(f.CASES[case_id])


def test_filled_variant_is_pinned_and_checked_against_its_base(tmp_path):
    f.build(tmp_path)
    case = f.CASES["C0"]
    pin = f.pins("filled")["C0"]
    assert pin["base_sha256"] == f.pinned_sha("C0")
    assert f.trusted_input(tmp_path, case, "filled") == f.filled_built("C0")[0]
    (tmp_path / "filled" / "C0.docx").write_bytes(f.fixture(case))
    with pytest.raises(ValueError, match="differs from the pinned"):
        f.trusted_input(tmp_path, case, "filled")
    with pytest.raises(ValueError, match="unknown fixture variant"):
        f.trusted_input(tmp_path, case, "bogus")


def test_guarded_keeps_a_peak_for_a_process_that_exits_before_the_first_sample(tmp_path):
    from neurotic_docx_bench.bombs.guard import guarded

    got = guarded(["/usr/bin/true"], tmp_path, {"PATH": "/usr/bin:/bin"}, 10, 1 << 30)
    assert got["exit_code"] == 0
    assert got["peak_rss"] and got["peak_rss"] > 0
    failed = guarded(["/bin/sh", "-c", "exit 3"], tmp_path, {"PATH": "/usr/bin:/bin"}, 10, 1 << 30)
    assert failed["exit_code"] == 3 and failed["peak_rss"] > 0
    killed = guarded(["/bin/sh", "-c", "kill -9 $$"], tmp_path, {"PATH": "/usr/bin:/bin"}, 10, 1 << 30)
    assert killed["signal"] == 9 and killed["exit_code"] is None
