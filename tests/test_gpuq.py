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


# ---------------------------------------------------------------- priority / small lane / pause
def starts(q):
    return [e["id"] for e in ledger(q) if e["event"] == "start"]


def ev(q, kind, jid):
    return [e for e in ledger(q) if e["event"] == kind and e["id"] == jid][0]


def mkm(tmp_path, probe=lambda: [], mem=lambda: (24000, 1000)):
    return gpuq.Queue(root=tmp_path, probe=probe, mem_probe=mem, sleep=lambda s: None, sample_s=0.1)


def test_priority_order_normal_before_low(tmp_path):
    q = mk(tmp_path)
    l1 = q.submit("l1", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path, priority="low")
    n1 = q.submit("n1", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path)
    l2 = q.submit("l2", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path, priority="low")
    n2 = q.submit("n2", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path)
    st = {}
    while q.step(st):
        pass
    assert starts(q) == [n1, n2, l1, l2]
    assert [e["priority"] for e in ledger(q) if e["event"] == "start"] == ["normal", "normal", "low", "low"]


def test_high_runs_before_normal_and_its_timeout_is_capped(tmp_path):
    q = mkm(tmp_path)
    n = q.submit("n", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path)
    lo = q.submit("lo", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path, priority="low")
    h = q.submit("h", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path, priority="high", timeout_s=86400)
    assert q.find(h)[1]["timeout_s"] == gpuq.HIGH_TIMEOUT_S
    assert q.find(n)[1]["timeout_s"] == 86400          # control: a normal job keeps its own timeout
    st = {}
    while q.step(st):
        pass
    assert starts(q) == [h, n, lo]


def test_job_json_without_priority_is_normal(tmp_path):
    q = mk(tmp_path)
    low = q.submit("low", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path, priority="low")
    old = q.submit("old", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path)
    job = json.loads(q.path("pending", old).read_text())
    del job["priority"], job["small"]  # what a job written by the previous version looks like
    q.path("pending", old).write_text(json.dumps(job))
    q.step({})
    assert starts(q) == [old]
    assert q.find(low)[0] == "pending"


def test_small_runs_beside_big_second_small_waits(tmp_path):
    q = mkm(tmp_path)
    big = q.submit("big", [PY, "-c", "import time; time.sleep(3)"], needs_gpu=False, cwd=tmp_path)
    s1 = q.submit("s1", [PY, "-c", "import time; time.sleep(1)"], needs_gpu=False, cwd=tmp_path, small=True)
    s2 = q.submit("s2", [PY, "-c", "import time; time.sleep(0.3)"], needs_gpu=False, cwd=tmp_path, small=True)
    seen = []
    orig = q._small_tick

    def spy():
        seen.append((len(q.list("running")), [j["id"] for j in q.list("running")]))
        orig()

    q._small_tick = spy
    assert q.step({}) is True          # runs the big job synchronously
    q.join_small()
    q.step({}); q.join_small()
    assert any(big in ids and s1 in ids for _, ids in seen)    # both running at once
    assert not any(s1 in ids and s2 in ids for _, ids in seen)  # never two small at a time
    assert ev(q, "start", s1)["ts"] < ev(q, "end", big)["ts"]
    assert ev(q, "start", s2)["ts"] >= ev(q, "end", s1)["ts"]
    assert all(q.find(x)[0] == "done" for x in (big, s1, s2))
    assert ev(q, "start", s1)["lane"] == "small" and ev(q, "start", big)["lane"] == "big"


def test_small_waits_for_free_memory(tmp_path):
    free = {"mib": 4095}
    q = mkm(tmp_path, mem=lambda: (24000, 24000 - free["mib"]))
    s = q.submit("s", [PY, "-c", "pass"], needs_gpu=True, cwd=tmp_path, small=True)
    for _ in range(3):
        q.step({})
        q.join_small()
    assert q.find(s)[0] == "pending"
    assert not [e for e in ledger(q) if e["event"] in ("BLOCKED", "end")]
    free["mib"] = 4096
    q.step({})
    q.join_small()
    assert q.find(s)[0] == "done"


def test_foreign_blocks_big_once_own_small_does_not(tmp_path, monkeypatch):
    # This test is about the foreign-process gate only. The small-lane memory limit (tested further down)
    # would stop a small job holding 5000 MiB, so it is lifted here to keep the gate case reachable.
    monkeypatch.setattr(gpuq, "SMALL_LIMIT_MIB", 6000)
    q = None
    foreign = []

    def probe():  # the queue's own small job holds 5000 MiB; plus any foreign rows
        return [(p, 5000) for p in q.own_pids()] + list(foreign)

    q = mkm(tmp_path, probe=probe)
    s = q.submit("s", [PY, "-c", "import time; time.sleep(1.5)"], needs_gpu=True, cwd=tmp_path, small=True)
    b = q.submit("b", [PY, "-c", "pass"], needs_gpu=True, cwd=tmp_path)
    st = {}
    q._small_tick()
    time.sleep(0.5)                    # small job is running and "holds" 5000 MiB
    assert q.find(s)[0] == "running"
    assert q.step(st) is True          # own small job does not trip the gate
    assert not [e for e in ledger(q) if e["event"] == "BLOCKED"]
    q.join_small()
    b2 = q.submit("b2", [PY, "-c", "pass"], needs_gpu=True, cwd=tmp_path)
    foreign.append((99999, 6400))
    for _ in range(4):
        assert q.step(st) is False
    blocked = [e for e in ledger(q) if e["event"] == "BLOCKED"]
    assert len(blocked) == 1 and blocked[0]["pid"] == 99999 and blocked[0]["id"] == b2


def test_small_timeout_kills_group_and_fails(tmp_path):
    bystander = subprocess.Popen([PY, "-c", "import time; time.sleep(60)"])
    try:
        q = mkm(tmp_path)
        s = q.submit("s", [PY, "-c", "import time; time.sleep(60)"], needs_gpu=False, cwd=tmp_path,
                     small=True, timeout_s=1)
        assert q.find(s)[1]["timeout_s"] == 1
        d = q.submit("d", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path, small=True)
        assert q.find(d)[1]["timeout_s"] == gpuq.SMALL_TIMEOUT_S   # default capped to 900
        t0 = time.time()
        q.step({})
        q.join_small()
        assert time.time() - t0 < 15
        st, j = q.find(s)
        assert st == "failed" and j["reason"] == "timeout"
        assert ev(q, "end", s)["reason"] == "timeout"
        assert bystander.poll() is None
    finally:
        bystander.kill()
        bystander.wait()


def _small_job_holding(tmp_path, mib, secs):
    """One small GPU job whose own pid is reported by the probe as holding `mib` MiB."""
    holder = {}

    def probe():
        pid = holder.get("pid")
        return [(pid, mib), (1, 9000)] if pid else []   # pid 1 is foreign: it must never count as the job's

    q = mkm(tmp_path, probe=probe)
    orig = subprocess.Popen

    def spy(*a, **k):
        p = orig(*a, **k)
        holder["pid"] = p.pid
        return p

    subprocess.Popen = spy
    try:
        s = q.submit("s", [PY, "-c", f"import time; time.sleep({secs})"], needs_gpu=True, cwd=tmp_path, small=True)
        t0 = time.time()
        q.step({})
        q.join_small()
    finally:
        subprocess.Popen = orig
    return q, s, time.time() - t0


def test_small_job_over_its_declared_memory_is_stopped(tmp_path):
    bystander = subprocess.Popen([PY, "-c", "import time; time.sleep(60)"])
    try:
        q, s, took = _small_job_holding(tmp_path, gpuq.SMALL_LIMIT_MIB + 1, 60)
        st, j = q.find(s)
        assert st == "failed" and j["reason"].startswith("small lane limit"), (st, j)
        assert ev(q, "end", s)["reason"].startswith("small lane limit")
        assert took < 15
        assert bystander.poll() is None          # only the queue's own child was stopped
        assert b"resubmit without --small" in (q.q / "logs" / f"{s}.log").read_bytes()
    finally:
        bystander.kill()
        bystander.wait()


def test_small_job_at_its_declared_memory_runs_to_the_end(tmp_path):
    # control for the test above: exactly at the limit is allowed, and the foreign 9000 MiB is not counted
    q, s, _ = _small_job_holding(tmp_path, gpuq.SMALL_LIMIT_MIB, 0.6)
    st, j = q.find(s)
    assert st == "done" and "reason" not in j, (st, j)
    assert ev(q, "end", s)["peak_vram_mib"] == gpuq.SMALL_LIMIT_MIB


def test_big_job_is_not_subject_to_the_small_limit(tmp_path):
    holder = {}

    def probe():
        pid = holder.get("pid")
        return [(pid, 20000)] if pid else []

    q = mkm(tmp_path, probe=probe)
    orig = subprocess.Popen

    def spy(*a, **k):
        p = orig(*a, **k)
        holder["pid"] = p.pid
        return p

    subprocess.Popen = spy
    try:
        b = q.submit("b", [PY, "-c", "import time; time.sleep(0.6)"], needs_gpu=True, cwd=tmp_path)
        q.step({})
    finally:
        subprocess.Popen = orig
    assert q.find(b)[0] == "done"


def test_pause_blocks_both_lanes_until_resume(tmp_path):
    q = mkm(tmp_path)
    b = q.submit("b", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path)
    s = q.submit("s", [PY, "-c", "pass"], needs_gpu=False, cwd=tmp_path, small=True)
    q.pause_file.write_text("x")
    assert q.paused()
    for _ in range(3):
        assert q.step({}) is False
        q.join_small()
    assert q.find(b)[0] == "pending" and q.find(s)[0] == "pending"
    q.pause_file.unlink()
    assert q.step({}) is True
    q.join_small()
    assert q.find(b)[0] == "done" and q.find(s)[0] == "done"


def test_cli_pause_resume_status(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(gpuq, "REPO", tmp_path)
    assert gpuq.main(["pause"]) == 0
    assert (tmp_path / "runs/queue/PAUSE").exists()
    capsys.readouterr()
    gpuq.main(["status"])
    assert capsys.readouterr().out.splitlines()[0].startswith("PAUSED")
    assert gpuq.main(["resume"]) == 0
    assert not (tmp_path / "runs/queue/PAUSE").exists()
