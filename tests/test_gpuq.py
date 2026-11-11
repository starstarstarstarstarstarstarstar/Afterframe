import json
import os
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gpuq  # noqa: E402

PY = sys.executable


def ledger(q):
    return [json.loads(l) for l in q.ledger.read_text().splitlines()]


def mk(tmp_path, probe=lambda: []):
    return gpuq.Queue(root=tmp_path, probe=probe, sleep=lambda s: None, sample_s=0.1)


def test_oldest_first_and_serial(tmp_path):
    q = mk(tmp_path)
    ids = [q.submit(f"j{i}", [PY, "-c", f"print({i})"], needs_gpu=False, cwd=tmp_path) for i in range(3)]
    st = {}
    order = []
    while q.step(st):
        order.append([e for e in ledger(q) if e["event"] == "start"][-1]["id"])
    assert order == ids
    assert [e["event"] for e in ledger(q)].count("end") == 3
    assert len(q.list("done")) == 3
    assert "0" in (tmp_path / "queue/logs" / f"{ids[0]}.log").read_text()


def test_gate_blocks_once_then_runs(tmp_path):
    foreign = [(99999, 6400)]
    q = mk(tmp_path, probe=lambda: list(foreign))
    jid = q.submit("g", [PY, "-c", "pass"], needs_gpu=True, cwd=tmp_path)
    st = {}
    for _ in range(4):
        assert q.step(st) is False
    blocked = [e for e in ledger(q) if e["event"] == "BLOCKED"]
    assert len(blocked) == 1 and blocked[0]["pid"] == 99999 and blocked[0]["used_mib"] == 6400
    assert q.find(jid)[0] == "pending"
    foreign[:] = [(99999, 4096)]  # exactly the gate is allowed (> not >=)
    assert q.step(st) is True
    assert q.find(jid)[0] == "done"


def test_no_gpu_job_ignores_gate(tmp_path):
    q = mk(tmp_path, probe=lambda: [(1, 20000)])
    q.submit("n", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path)
    assert q.step({}) is True


def test_restart_recovery(tmp_path):
    q = mk(tmp_path)
    jid = q.submit("r", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path)
    job = q.find(jid)[1]
    job["pid"] = 2 ** 22 + 12345  # not alive
    q.move(job, "pending", "running")
    q.recover()
    s, j = q.find(jid)
    assert s == "failed" and j["reason"] == "daemon restarted"


def test_timeout_kills_only_own_child(tmp_path):
    bystander = subprocess.Popen([PY, "-c", "import time; time.sleep(60)"])
    try:
        q = mk(tmp_path)
        jid = q.submit("t", [PY, "-c", "import time; time.sleep(60)"], needs_gpu=False,
                       timeout_s=1, cwd=tmp_path)
        t0 = time.time()
        q.step({})
        assert time.time() - t0 < 15
        s, j = q.find(jid)
        assert s == "failed" and j["reason"] == "timeout"
        assert bystander.poll() is None  # untouched
        end = [e for e in ledger(q) if e["event"] == "end"][-1]
        assert end["reason"] == "timeout"
    finally:
        bystander.kill()
        bystander.wait()


def test_cancel_and_wait_exit_code(tmp_path):
    q = mk(tmp_path)
    a = q.submit("a", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path)
    assert q.cancel(a) and q.find(a)[0] == "failed"
    b = q.submit("b", [PY, "-c", "import sys; sys.exit(3)"], needs_gpu=False, cwd=tmp_path)
    q.step({})
    assert q.wait(b) == 3
    assert not q.cancel(b)


def test_peak_vram_sampled_from_child_tree(tmp_path):
    # probe reports the child's own pid with 1234 MiB; a foreign pid with 100 MiB must not count
    holder = {}

    def probe():
        pid = holder.get("pid")
        return [(pid, 1234), (1, 100)] if pid else []

    q = mk(tmp_path, probe=probe)
    orig = subprocess.Popen

    def spy(*a, **k):
        p = orig(*a, **k)
        holder["pid"] = p.pid
        return p

    subprocess.Popen = spy
    try:
        q.submit("p", [PY, "-c", "import time; time.sleep(0.8)"], needs_gpu=True, cwd=tmp_path)
        q.step({})
    finally:
        subprocess.Popen = orig
    end = [e for e in ledger(q) if e["event"] == "end"][-1]
    assert end["peak_vram_mib"] == 1234
