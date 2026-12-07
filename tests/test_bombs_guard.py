import os
import sys

import psutil
import pytest

from neurotic_docx_bench.bombs import guard


def test_wall_clock_kills_own_sleeping_process(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "tree_rss", lambda _: 1)
    result = guard.guarded([sys.executable, "-c", "import time; time.sleep(5)"],
                           tmp_path, dict(os.environ), 0.3, 256 << 20)
    assert result["guard"] == "timeout/hang"
    assert result["signal"] == 9
    assert result["wall_s"] < 3


@pytest.mark.parametrize("descendant", [False, True])
def test_psutil_guard_measures_real_allocation(tmp_path, descendant):
    try:
        guard.tree_rss(os.getpid())
    except (psutil.AccessDenied, PermissionError) as exc:
        pytest.skip(f"process-tree RSS inaccessible on this host: {exc}")
    child = "import time; x=bytearray(48<<20); time.sleep(5)"
    code = (f"import subprocess,sys; subprocess.run([sys.executable, '-c', {child!r}])" if descendant else child)
    result = guard.guarded([sys.executable, "-c", code], tmp_path, dict(os.environ), 4, 40 << 20)
    assert result["guard"] == "memory guard", result
    assert result["signal"] == 9
    assert result["peak_rss"] > 40 << 20


@pytest.mark.parametrize(("measurement", "expected"), [(50, "memory guard"), (None, "preflight refusal")])
def test_guard_evidence(tmp_path, monkeypatch, measurement, expected):
    def sample(pid):
        if measurement is None:
            raise psutil.AccessDenied(pid)
        return measurement

    monkeypatch.setattr(guard, "tree_rss", sample)
    result = guard.guarded([sys.executable, "-c", "import time; time.sleep(5)"],
                           tmp_path, dict(os.environ), 2, 40)
    assert result["guard"] == expected
    assert result["signal"] == 9


def test_diagnostic_tail(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "tree_rss", lambda _: 1)
    result = guard.guarded([sys.executable, "-c", "import sys; sys.stderr.write('x'*90000+'end')"],
                           tmp_path, dict(os.environ), 5, 256 << 20)
    assert result["exit_code"] == 0
    assert result["stderr_tail"] == "x" * 8189 + "end"


def test_disk_guard_kills_a_writer_that_fills_the_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(guard, "tree_rss", lambda _: 1)
    monkeypatch.setattr(guard, "DISK_EVERY", 0.05)
    work = tmp_path / "work"
    work.mkdir()
    writer = ("import time\n"
              "with open('spill.bin', 'wb') as f:\n"
              "    for _ in range(200):\n"
              "        f.write(b'x' * (1 << 20)); f.flush(); time.sleep(0.01)\n"
              "time.sleep(5)")
    result = guard.guarded([sys.executable, "-c", writer], work, dict(os.environ), 20, 1 << 30,
                           disk_root=work, disk_bytes=16 << 20)
    assert result["guard"] == "disk guard", result
    assert result["signal"] == 9
    assert result["disk_peak"] > 16 << 20


def test_tree_bytes_stops_past_cap_and_skips_symlinks(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a" / "f").write_bytes(b"x" * 100_000)
    (tmp_path / "link").symlink_to(tmp_path / "a")
    assert 100_000 <= guard.tree_bytes(tmp_path, 1 << 30) < 200_000
