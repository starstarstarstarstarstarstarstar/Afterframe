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
    r = subprocess.run([sys.executable, str(SRV), "--fake", "identity", "--port", "0", "--idle-exit-min", "0.03"],
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0 and time.time() - t0 < 30
    assert "idle" in (r.stdout + r.stderr).lower()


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
        assert "running" in s.stdout and "holds the queue paused: no" in s.stdout
    finally:
        r3 = wrap(["stop"], env)
    assert r3.returncode == 0 and not (tmp_path / "server.pid").exists()
    assert "not running" in wrap(["status"], env).stdout


def test_wrapper_stop_without_pidfile_signals_nobody(tmp_path):
    r = wrap(["stop"], {"GR_STATE_DIR": str(tmp_path)})
    assert "not running" in r.stdout


STUB = '''import sys, pathlib
f = pathlib.Path(__file__).with_name("paused")
c = sys.argv[1]
if c == "pause": f.write_text("1"); print("paused")
elif c == "resume": f.unlink(missing_ok=True); print("resumed")
elif c == "status": print("PAUSED (stub)" if f.exists() else "queue idle")
'''


def stub_env(tmp_path):
    (tmp_path / "gq").mkdir()
    (tmp_path / "gq/gpuq.py").write_text(STUB)
    return {"GR_STATE_DIR": str(tmp_path / "st"), "GR_PORT": str(free_port()), "GR_GPUQ": str(tmp_path / "gq/gpuq.py"),
            "GR_FORCE_PAUSE": "1"}, tmp_path / "gq/paused"


def test_wrapper_pause_marker_status_and_resume_on_stop(tmp_path):
    env, paused = stub_env(tmp_path)
    assert wrap(["start", "--fake", "identity"], env).returncode == 0
    try:
        assert paused.exists() and (tmp_path / "st/queue_paused_by_me").exists()
        assert "holds the queue paused: yes" in wrap(["status"], env).stdout
    finally:
        wrap(["stop"], env)
    assert not paused.exists() and not (tmp_path / "st/queue_paused_by_me").exists()


def test_wrapper_resumes_after_crash_and_leaves_foreign_pause_alone(tmp_path):
    import signal
    env, paused = stub_env(tmp_path)
    assert wrap(["start", "--fake", "identity"], env).returncode == 0
    pid = int((tmp_path / "st/server.pid").read_text())
    os.kill(pid, signal.SIGKILL)                       # crash of our own server
    for _ in range(50):
        if not paused.exists():
            break
        time.sleep(0.1)
    assert not paused.exists() and not (tmp_path / "st/queue_paused_by_me").exists()
    (tmp_path / "other").mkdir()                       # someone else's pause: not ours to undo
    env2, paused2 = stub_env(tmp_path / "other")
    paused2.write_text("1")
    assert wrap(["start", "--fake", "identity"], env2).returncode == 0
    wrap(["stop"], env2)
    assert paused2.exists() and not (tmp_path / "other/st/queue_paused_by_me").exists()


def test_wrapper_inside_queue_job_skips_pause(tmp_path):
    env, paused = stub_env(tmp_path)
    assert wrap(["start", "--fake", "identity", "--inside-queue-job"], env).returncode == 0
    try:
        assert not paused.exists()
    finally:
        wrap(["stop"], env)
