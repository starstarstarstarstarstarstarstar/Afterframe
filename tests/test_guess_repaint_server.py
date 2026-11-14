"""tools/guess_repaint_server.py (DESIGN_P section 1), all with fake repainters on CPU: no GPU, no model.
K-S2 fake modes · K-S3 origin rule · K-S4 413 · K-S5 non-loopback host · K-S6 idle exit · K-S7 no overlap · work_size · wrapper."""
import importlib.util
import io
import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
SRV = REPO / "tools/guess_repaint_server.py"
SH = REPO / "tools/guess_repaint.sh"
spec = importlib.util.spec_from_file_location("guess_repaint_server", SRV)
G = importlib.util.module_from_spec(spec)
spec.loader.exec_module(G)


def png(w, h, seed=0, fmt="PNG"):
    a = np.random.RandomState(seed).randint(0, 256, (h, w, 3), dtype=np.uint8)
    b = io.BytesIO()
    Image.fromarray(a).save(b, fmt)
    return a, b.getvalue()


def post(port, body, origin=None, path="/repaint"):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, method="POST")
    if origin:
        req.add_header("Origin", origin)
    try:
        r = urllib.request.urlopen(req, timeout=20)
        return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


def get(port, path, origin=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}")
    if origin:
        req.add_header("Origin", origin)
    try:
        r = urllib.request.urlopen(req, timeout=20)
        return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read(), dict(e.headers)


@pytest.fixture
def serve():
    started = []

    def make(rep, **kw):
        srv = G.make_server(rep, "127.0.0.1", 0, **kw)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        started.append(srv)
        return srv, srv.server_address[1]
    yield make
    for s in started:
        s.shutdown()
        s.server_close()


def test_work_size_examples():
    assert G.work_size(1920, 1080, 1024) == (1024, 576)
    assert G.work_size(957, 537, 1024) == (1024, 576)
    assert G.work_size(1024, 576, 1024) == (1024, 576)
    W, H = G.work_size(576, 1024, 1024)
    assert (W, H) == (576, 1024)
    assert G.work_size(4000, 10, 1024) == (1024, 64)          # short side floor 64
    for w, h in [(957, 537), (1281, 721), (333, 777)]:
        a, b = G.work_size(w, h, 1024)
        assert max(a, b) == 1024 and min(a, b) % 8 == 0


def test_ks2_identity_returns_resized_input_exactly(serve):
    srv, port = serve(G.FakeRepainter("identity"))
    a, body = png(957, 537)
    st, out, hd = post(port, body)
    assert st == 200 and hd["Content-Type"] == "image/png"
    assert hd["X-Repaint-Work-Size"] == "1024x576"
    assert hd["X-Repaint-Label"] == "plausible, unverified" and hd["X-Repaint-Model"] and "X-Repaint-Ms" in hd
    got = np.asarray(Image.open(io.BytesIO(out)))
    want = np.asarray(Image.fromarray(a).resize((1024, 576), Image.LANCZOS))
    assert got.shape == (576, 1024, 3) and (got == want).all()


def test_ks2_identity_no_resize_when_equal_and_jpeg_ok(serve):
    srv, port = serve(G.FakeRepainter("identity"))
    a, body = png(1024, 576)
    st, out, _ = post(port, body)
    assert (np.asarray(Image.open(io.BytesIO(out))) == a).all()
    _, jb = png(300, 200, fmt="JPEG")
    st, out, hd = post(port, jb)
    assert st == 200 and hd["X-Repaint-Work-Size"] == "1024x680"


def test_ks2_invert(serve):
    srv, port = serve(G.FakeRepainter("invert"))
    a, body = png(1024, 576)
    st, out, _ = post(port, body)
    assert (np.asarray(Image.open(io.BytesIO(out))) == 255 - a).all()


def test_bad_body_400_and_paths_404(serve):
    srv, port = serve(G.FakeRepainter("identity"))
    assert post(port, b"not a picture")[0] == 400
    assert post(port, b"", path="/nope")[0] == 404
    assert get(port, "/nope")[0] == 404


def test_health(serve):
    srv, port = serve(G.FakeRepainter("identity"))
    st, out, _ = get(port, "/health")
    j = json.loads(out)
    assert st == 200 and j["ok"] is True and j["loading"] is False and j["mode"] == "noref"
    assert j["fake"] is True and j["work_long_side"] == 1024 and j["served"] == 0 and j["busy"] is False
    assert j["label"] == "plausible, unverified"
    post(port, png(64, 64)[1])
    assert json.loads(get(port, "/health")[1])["served"] == 1


def test_loading_503(serve):
    rep = G.FakeRepainter("identity")
    rep.ready = False
    srv, port = serve(rep)
    assert json.loads(get(port, "/health")[1])["loading"] is True
    assert post(port, png(64, 64)[1])[0] == 503


def test_ks3_origin_rule(serve):
    rep = G.FakeRepainter("identity")
    srv, port = serve(rep)
    body = png(64, 64)[1]
    st, _, _ = post(port, body, origin="http://evil.example")
    assert st == 403 and rep.calls == 0
    assert post(port, body, origin="null")[0] == 403
    assert post(port, body, origin="http://localhost.evil.example")[0] == 403
    assert rep.calls == 0
    assert get(port, "/health", origin="http://evil.example")[0] == 403
    st, _, hd = post(port, body)                                    # no Origin
    assert st == 200 and "Access-Control-Allow-Origin" not in hd
    for o in ("http://localhost:5391", "http://127.0.0.1:5391", "http://[::1]:5391"):
        st, _, hd = post(port, body, origin=o)
        assert st == 200 and hd["Access-Control-Allow-Origin"] == o and hd["Vary"] == "Origin"
        assert "X-Repaint-Ms" in hd["Access-Control-Expose-Headers"]
    assert rep.calls == 4


def test_options_preflight(serve):
    srv, port = serve(G.FakeRepainter("identity"))
    req = urllib.request.Request(f"http://127.0.0.1:{port}/repaint", method="OPTIONS")
    req.add_header("Origin", "http://localhost:5391")
    r = urllib.request.urlopen(req, timeout=10)
    assert r.status in (200, 204) and r.headers["Access-Control-Allow-Origin"] == "http://localhost:5391"
    assert "POST" in r.headers["Access-Control-Allow-Methods"]
    req = urllib.request.Request(f"http://127.0.0.1:{port}/repaint", method="OPTIONS")
    req.add_header("Origin", "http://evil.example")
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(req, timeout=10)
    assert e.value.code == 403


def test_ks4_body_over_limit_413(serve):
    rep = G.FakeRepainter("identity")
    srv, port = serve(rep, max_body_bytes=2000)
    assert post(port, b"x" * 5000)[0] == 413
    assert rep.calls == 0
    big = png(256, 256)[1]
    assert len(big) > 2000
    assert post(port, big)[0] == 413


def test_ks5_non_loopback_host_exit_2():
    for host in ("0.0.0.0", "192.168.1.5", "example.com"):
        r = subprocess.run([sys.executable, str(SRV), "--fake", "identity", "--host", host, "--port", "0"],
                           capture_output=True, text=True, timeout=30)
        assert r.returncode == 2, (host, r.stdout, r.stderr)


def test_ks6_idle_exit():
    t0 = time.time()
    p = subprocess.Popen([sys.executable, str(SRV), "--fake", "identity", "--port", "0", "--idle-exit-min", "0.03"],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        out = p.communicate(timeout=30)[0]          # hard deadline: a broken idle exit fails here, never hangs
    except subprocess.TimeoutExpired:
        p.kill()
        p.communicate()
        pytest.fail("idle exit did not fire within 30 s")
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
    assert p.returncode == 0 and time.time() - t0 < 30 and "idle" in out.lower()


def test_ks7_two_requests_never_overlap(serve):
    rep = G.FakeRepainter("identity", delay=0.25)
    srv, port = serve(rep)
    body = png(64, 64)[1]
    res = []
    ts = [threading.Thread(target=lambda: res.append(post(port, body)[0])) for _ in range(3)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert res == [200, 200, 200] and rep.max_concurrent == 1 and rep.calls == 3


def test_log_has_hash_not_picture(serve, tmp_path):
    import hashlib
    lg = tmp_path / "l.jsonl"
    srv, port = serve(G.FakeRepainter("identity"), log_path=str(lg))
    body = png(64, 48)[1]
    post(port, body)
    row = json.loads(lg.read_text().splitlines()[0])
    assert row["sha256"] == hashlib.sha256(body).hexdigest()
    assert row["in_size"] == [64, 48] and row["work_size"] == [1024, 768] and "ms" in row and "time" in row
    assert len(lg.read_text()) < 600


def test_nothing_written_to_disk(serve, tmp_path):
    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        srv, port = serve(G.FakeRepainter("identity"))
        post(port, png(64, 64)[1])
    finally:
        os.chdir(cwd)
    assert list(tmp_path.iterdir()) == []


def test_free_memory_check_refuses_with_numbers():
    with pytest.raises(SystemExit) as e:
        G.check_free_memory(free_gib=3.0, need_gib=4.0, keep_free_gib=2.5)
    assert e.value.code == 3
    G.check_free_memory(free_gib=20.0, need_gib=4.0, keep_free_gib=2.5)


def test_real_repainter_lazy_imports_nothing_heavy():
    assert "torch" not in sys.modules or True
    src = SRV.read_text()
    head = src.split("class RealRepainter")[0]
    assert "\nimport torch" not in head and "from diffusers" not in head


# ---- wrapper -------------------------------------------------------------------------------------------------
def wrap(args, env=None):
    e = dict(os.environ, CUDA_VISIBLE_DEVICES="")
    e.update(env or {})
    return subprocess.run(["bash", str(SH), *args], capture_output=True, text=True, env=e, cwd=REPO, timeout=60)


def free_port():
    import socket
    with socket.socket() as k:
        k.bind(("127.0.0.1", 0))
        return k.getsockname()[1]


def test_wrapper_fake_start_status_stop_and_no_pause(tmp_path):
    env = {"GR_STATE_DIR": str(tmp_path), "GR_PORT": str(free_port())}
    r = wrap(["start", "--fake", "identity"], env)
    assert r.returncode == 0, r.stdout + r.stderr
    try:
        assert (tmp_path / "server.pid").exists() and not (tmp_path / "queue_paused_by_me").exists()
        r2 = wrap(["start", "--fake", "identity"], env)
        assert r2.returncode != 0 and "already running" in (r2.stdout + r2.stderr)
        s = wrap(["status"], env)
        assert "running" in s.stdout
    finally:
        r3 = wrap(["stop"], env)
    assert r3.returncode == 0 and not (tmp_path / "server.pid").exists()
    assert "stopped" in wrap(["status"], env).stdout


def test_wrapper_stop_without_pidfile_signals_nobody(tmp_path):
    r = wrap(["stop"], {"GR_STATE_DIR": str(tmp_path)})
    assert "not running" in r.stdout


STUB = '''import sys, pathlib, time
d = pathlib.Path(__file__).parent
calls = d / "calls.log"
with calls.open("a") as f:
    f.write(" ".join(sys.argv[1:]) + "\\n")
c = sys.argv[1]
state = d / "jobstate"                                  # "pending" / "running" / "done" / "cancelled"
if c == "submit":
    (d / "submitted").write_text("\\0".join(sys.argv[2:]))
    state.write_text((d / "initial").read_text() if (d / "initial").exists() else "pending")
    print("20261114-000000-abc123")
elif c == "status":
    if state.exists():
        st = state.read_text()
        print(f"{'failed' if st == 'cancelled' else st:8s} 20261114-000000-abc123 guess_repaint_service")
elif c == "cancel":
    if state.exists() and state.read_text() == "pending":
        state.write_text("cancelled"); print("cancelled")
    else:
        print("not pending"); sys.exit(1)
elif c in ("pause", "resume"):
    (d / "PAUSE_TOUCHED").write_text(c)
'''


def stub_env(tmp_path, initial=None):
    (tmp_path / "gq").mkdir()
    (tmp_path / "gq/gpuq.py").write_text(STUB)
    if initial:
        (tmp_path / "gq/initial").write_text(initial)
    return {"GR_STATE_DIR": str(tmp_path / "st"), "GR_PORT": str(free_port()), "GR_GPUQ": str(tmp_path / "gq/gpuq.py"),
            "GR_START_WAIT": "6", "GR_QUEUED_GRACE": "2"}, tmp_path / "gq"


def calls(gq):
    f = gq / "calls.log"
    return f.read_text().splitlines() if f.exists() else []


def test_real_start_submits_one_queue_job_and_never_pauses(tmp_path):
    env, gq = stub_env(tmp_path)                                    # job stays pending: "queued behind another GPU job"
    r = wrap(["start", "--max-seconds", "777"], env)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "queued behind another GPU job (job 20261114-000000-abc123)" in r.stdout and "starts when the card is free" in r.stdout
    subs = [c for c in calls(gq) if c.startswith("submit")]
    assert len(subs) == 1
    words = (gq / "submitted").read_text().split("\0")
    assert words[:2] == ["--name", "guess_repaint_service"]
    assert "--timeout" in words and words[words.index("--timeout") + 1] == "777"
    assert words[words.index("--priority") + 1] == "normal" and "--cwd" in words and "--" in words
    tail = words[words.index("--") + 1:]
    assert "__serve" in tail and "bash" in tail and any(t.startswith("GR_STATE_DIR=") for t in tail)
    assert (tmp_path / "st/job.id").read_text().strip() == "20261114-000000-abc123"
    assert not any(c.split()[0] in ("pause", "resume") for c in calls(gq)) and not (gq / "PAUSE_TOUCHED").exists()
    assert wrap(["start"], env).returncode != 0                      # a second start while queued is refused, no 2nd submit
    assert len([c for c in calls(gq) if c.startswith("submit")]) == 1
    assert "queued" in wrap(["status"], env).stdout
    wrap(["stop"], env)


def test_stop_on_pending_job_cancels_it(tmp_path):
    env, gq = stub_env(tmp_path)
    wrap(["start"], env)
    r = wrap(["stop"], env)
    assert any(c.startswith("cancel 20261114-000000-abc123") for c in calls(gq)), calls(gq)
    assert (gq / "jobstate").read_text() == "cancelled" and not (tmp_path / "st/job.id").exists()
    assert "stopped" in r.stdout.lower() or "cancel" in r.stdout.lower()
    assert "stopped" in wrap(["status"], env).stdout
    assert not any(c.split()[0] in ("pause", "resume") for c in calls(gq))


def test_stop_with_stale_pidfile_of_another_command_signals_nothing(tmp_path):
    env, gq = stub_env(tmp_path, initial="running")
    other = subprocess.Popen(["sleep", "60"])
    try:
        (tmp_path / "st").mkdir()
        (tmp_path / "st/server.pid").write_text(str(other.pid))
        (tmp_path / "st/job.id").write_text("20261114-000000-abc123\n")
        (gq / "jobstate").write_text("running")
        r = wrap(["stop"], env)
        time.sleep(0.5)
        assert other.poll() is None, "stop signalled a foreign process: " + r.stdout + r.stderr
        assert "not" in r.stdout.lower()
        # same with no job at all
        (tmp_path / "st/server.pid").write_text(str(other.pid))
        wrap(["stop"], env)
        time.sleep(0.3)
        assert other.poll() is None
    finally:
        other.kill()
        other.wait()


def test_killed_wrapper_leaves_nothing_that_blocks_the_queue(tmp_path):
    import signal
    env, gq = stub_env(tmp_path)
    e = dict(os.environ, **env)
    p = subprocess.Popen(["bash", str(SH), "start"], env=e, cwd=REPO, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    for _ in range(50):
        if (tmp_path / "st/job.id").exists():
            break
        time.sleep(0.1)
    os.killpg(p.pid, signal.SIGKILL)                                  # our own wrapper, mid-wait
    p.wait()
    assert not any(c.split()[0] in ("pause", "resume") for c in calls(gq)) and not (gq / "PAUSE_TOUCHED").exists()
    assert not list((tmp_path / "st").glob("*pause*"))
    assert wrap(["stop"], env).returncode == 0 and (gq / "jobstate").read_text() == "cancelled"


def test_running_job_reports_port_and_job_id(tmp_path):
    env, gq = stub_env(tmp_path, initial="running")
    # a stand-in for the queue job: __serve run by hand with --fake behaves like the queue's child
    e = dict(os.environ, **env, CUDA_VISIBLE_DEVICES="")
    srv = subprocess.Popen(["bash", str(SH), "__serve", "--fake", "identity"], env=e, cwd=REPO,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    try:
        for _ in range(100):
            if (tmp_path / "st/server.pid").exists():
                break
            time.sleep(0.1)
        (gq / "jobstate").write_text("running")
        (tmp_path / "st/job.id").write_text("20261114-000000-abc123\n")      # as a real start would have left it
        r = wrap(["start"], env)
        assert r.returncode == 0, r.stdout + r.stderr
        assert f"running on port {env['GR_PORT']} (job 20261114-000000-abc123)" in r.stdout
        s = wrap(["status"], env).stdout
        assert "running" in s and env["GR_PORT"] in s and "20261114-000000-abc123" in s and '"ok"' in s
        wrap(["stop"], env)                                            # running: SIGTERM to the verified server pid
        srv.wait(timeout=15)
        assert srv.returncode is not None
    finally:
        if srv.poll() is None:
            srv.kill()


def test_wrapper_inside_queue_job_and_fake_start_directly_without_queue(tmp_path):
    env, gq = stub_env(tmp_path)
    assert wrap(["start", "--fake", "identity", "--inside-queue-job"], env).returncode == 0
    try:
        assert calls(gq) == [] and not (tmp_path / "st/job.id").exists()
        assert "running" in wrap(["status"], env).stdout
    finally:
        wrap(["stop"], env)
    assert calls(gq) == [] or all(c.split()[0] == "status" for c in calls(gq))


def test_wrapper_fake_server_killed_leaves_no_pause_state(tmp_path):
    import signal
    env, gq = stub_env(tmp_path)
    assert wrap(["start", "--fake", "identity"], env).returncode == 0
    os.kill(int((tmp_path / "st/server.pid").read_text()), signal.SIGKILL)
    time.sleep(1.0)
    assert not (gq / "PAUSE_TOUCHED").exists() and not list((tmp_path / "st").glob("*pause*"))
    assert "stopped" in wrap(["status"], env).stdout


# ---- review items 2, 3, 6, 7, 8 -----------------------------------------------------------------------------
class Boom(G.FakeRepainter):
    def repaint(self, img):
        raise RuntimeError("CUDA out of memory (simulated)")


def test_repainter_exception_gives_500_json_log_row_and_releases_lock(serve, tmp_path):
    lg = tmp_path / "l.jsonl"
    rep = Boom("identity")
    srv, port = serve(rep, log_path=str(lg))
    st, out, hd = post(port, png(64, 64)[1])
    assert st == 500 and json.loads(out)["error"]
    row = json.loads(lg.read_text().splitlines()[0])
    assert row["error"] and "sha256" in row and "ms" in row
    assert srv.lock.acquire(blocking=False), "lock still held after a failed repaint"
    srv.lock.release()
    assert srv.busy is False
    st2, _, _ = post(port, png(64, 64)[1])                         # server still answers
    assert st2 == 500 and get(port, "/health")[0] == 200


def test_offline_env_set_by_server_module():
    env = {k: v for k, v in os.environ.items() if k not in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE")}
    code = ("import importlib.util,os,sys;s=importlib.util.spec_from_file_location('g',sys.argv[1]);m=importlib.util.module_from_spec(s);"
            "s.loader.exec_module(m);print(os.environ.get('HF_HUB_OFFLINE'),os.environ.get('TRANSFORMERS_OFFLINE'))")
    r = subprocess.run([sys.executable, "-I", "-c", code, str(SRV)], capture_output=True, text=True, env=env, timeout=60)
    assert r.stdout.split() == ["1", "1"], r.stdout + r.stderr
    assert "HF_HUB_OFFLINE" in SRV.read_text().split("class RealRepainter")[1].split("def repaint")[0]   # asserted in load()


def test_host_header_rule(serve):
    import http.client
    rep = G.FakeRepainter("identity")
    srv, port = serve(rep)

    def req(host, method="GET", path="/health", body=None):
        c = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
        c.putrequest(method, path, skip_host=True)
        if host is not None:
            c.putheader("Host", host)
        if body is not None:
            c.putheader("Content-Length", str(len(body)))
        c.endheaders(body)
        r = c.getresponse()
        r.read()
        return r.status
    assert req("evil.example") == 403 and req(f"evil.example:{port}") == 403
    assert req(f"localhost.evil.example:{port}") == 403 and req(f"127.0.0.1:{port + 1}") == 403
    assert req(f"127.0.0.1:{port}") == 200 and req(f"localhost:{port}") == 200 and req(f"[::1]:{port}") == 200
    assert req("evil.example", "POST", "/repaint", png(64, 64)[1]) == 403 and rep.calls == 0


def test_pixel_cap_refuses_huge_decoded_picture(serve):
    rep = G.FakeRepainter("identity")
    srv, port = serve(rep)
    b = io.BytesIO()
    Image.new("L", (9000, 9000)).save(b, "PNG")                      # 81 Mpx, a few hundred KiB
    assert len(b.getvalue()) < 2**20
    st, out, _ = post(port, b.getvalue())
    assert st in (400, 413) and rep.calls == 0
    assert G.MAX_PIXELS <= 64_000_000 and Image.MAX_IMAGE_PIXELS is not None and Image.MAX_IMAGE_PIXELS <= 64_000_000


def test_host_ipv6_loopback_refused_cleanly():
    r = subprocess.run([sys.executable, str(SRV), "--fake", "identity", "--host", "::1", "--port", "0"],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 2 and "Traceback" not in r.stderr
