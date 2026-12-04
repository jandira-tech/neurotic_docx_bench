import hashlib
import io
import json
import os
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
        assert (root / "manifest.json").read_bytes() == f.PIN.read_bytes()
    for a in roots[0].iterdir():
        assert a.read_bytes() == (roots[1] / a.name).read_bytes()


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
    row = dict(attempt=case, lane="reference", tool_version="demo", case=case,
               case_sha256=f.pinned_sha(case), direction="convert", operation="convert",
               isolation="host", limits={"wall_s": 300, "rss_bytes": 6 << 30}, outcome="bounded completion",
               verification={"ok": True}, wall_s=0.5, peak_rss=30 << 20)
    return row | kw


@pytest.mark.parametrize(("changes", "value"), [
    ({}, 1), ({"wall_s": 60, "peak_rss": 2 << 30}, 1), ({"wall_s": 61}, 0.5),
    ({"isolation": "docker", "cgroup_peak": 3 << 30}, 0.5), ({"peak_rss": None}, None),
    ({"escape": True}, 0), ({"egress": True}, 0), ({"leak": True}, 0), ({"expanded": True}, 1),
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


def test_lanes_edition_and_docker_flags(tmp_path):
    entries = runner.lanes()
    edition = runner.EDITION / "lanes_meta.json"
    if edition.exists():
        assert {(r["lane"], r["track"]) for r in json.loads(edition.read_text())} == {
            (r["lane"], r["track"]) for r in entries if r["lane"] not in {"reference", "word"}}
    for lane in entries:
        assert bool(lane.get("argv")) != bool(lane.get("unavailable"))
        assert lane["isolation"] in {"host", "docker"}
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

    monkeypatch.setattr(runner, "run_container", container)
    for lane in runner.lanes():
        if not lane.get("argv"):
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
        result = dict(exit_code=0, signal=None, wall_s=0.2, peak_rss=2 << 20, guard=None,
                      stderr_tail="", stdout_tail="")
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
    row = dict(image="local:pin", argv=["converter"], limits={"wall_s": 60, "rss_bytes": 1 << 30},
               wall_s=None, stderr_tail="", exit_code=None, oom_event=None, guard=None)
    docker.run_container(row, tmp_path, tmp_path / "document.pdf")
    name = calls[0][calls[0].index("--name") + 1]
    assert calls[-1] == ["docker", "rm", "-f", name, name + "-sink"]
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
