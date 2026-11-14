"""Local repaint service: one picture in, the Difix no-reference repaint out. RESEARCH-ONLY, loopback only (DESIGN_P section 1).

    . runs/make/owner_tools/difix_env.sh
    nice -n 10 $DIFIX_PY -I tools/guess_repaint_server.py [--port 5392] [--fake identity|invert]      (normally via tools/guess_repaint.sh)

POST /repaint  body = PNG or JPEG  ->  image/png (RGB, work size) + X-Repaint-* headers.   GET /health -> JSON.
The model call is the batch tool's (runs/make/owner_tools/difix_run.py lines 193-206): input resized (LANCZOS) to the work size,
`pipe(PROMPT, image=img, num_inference_steps=1, timesteps=[199], guidance_scale=0.0, generator=cpu Generator seeded)`.
torch and the model are imported only when a RealRepainter is built; with --fake nothing heavy is imported (tests run on CPU).
Pictures are never written to disk; the log holds hashes, sizes and times only.
"""
import argparse
import hashlib
import io
import json
import os
import signal
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

os.environ["HF_HUB_OFFLINE"] = "1"          # no network, ever (same as the batch tool); RealRepainter.load asserts it again
os.environ["TRANSFORMERS_OFFLINE"] = "1"

from PIL import Image

MAX_PIXELS = 64_000_000                      # a small PNG can decode to far more; refuse above this
Image.MAX_IMAGE_PIXELS = MAX_PIXELS

P = "/home/star/Projects/Afterframe"
LABEL = "plausible, unverified"
MODEL_NAME = "nvidia/difix (noref)"
LOOPBACK_HOSTS = ("127.0.0.1", "localhost")      # ::1 refused: the socket is AF_INET only
ORIGIN_HOSTS = ("localhost", "127.0.0.1", "::1")


def work_size(w, h, long_side=1024):
    """Long side = long_side; the other side = max(64, 8 * round(long_side * short / long / 8))."""
    long_, short = max(w, h), min(w, h)
    other = max(64, 8 * round(long_side * short / long_ / 8))
    return (long_side, other) if w >= h else (other, long_side)


def origin_allowed(origin):
    if origin is None:
        return True
    try:
        u = urlparse(origin)
        return u.scheme in ("http", "https") and u.hostname in ORIGIN_HOSTS
    except ValueError:
        return False


def check_free_memory(free_gib, need_gib, keep_free_gib):
    """Refuse (exit 3, numbers printed) when the card cannot hold the model plus the margin. Touches no other process."""
    if free_gib - keep_free_gib < need_gib:
        print(f"refusing to load: {free_gib:.2f} GiB free on the card, need {need_gib:.2f} GiB for the model "
              f"plus a {keep_free_gib:.2f} GiB margin = {need_gib + keep_free_gib:.2f} GiB", file=sys.stderr)
        raise SystemExit(3)


class FakeRepainter:
    """No model. identity: the resized input unchanged. invert: 255 - x. Records calls and the highest concurrency seen."""
    fake = True

    def __init__(self, mode="identity", delay=0.0):
        assert mode in ("identity", "invert")
        self.mode, self.delay, self.ready = mode, delay, True
        self.calls = 0
        self.active = 0
        self.max_concurrent = 0
        self._m = threading.Lock()
        self.model_name = f"fake-{mode}"

    def repaint(self, img):
        with self._m:
            self.active += 1
            self.calls += 1
            self.max_concurrent = max(self.max_concurrent, self.active)
        try:
            if self.delay:
                time.sleep(self.delay)
            if self.mode == "invert":
                from PIL import ImageChops
                return ImageChops.invert(img)
            return img.copy()
        finally:
            with self._m:
                self.active -= 1


class RealRepainter:
    """The batch tool's single-picture call. Built in a background thread; `ready` flips when the weights are on the card."""
    fake = False
    model_name = MODEL_NAME

    def __init__(self, difix_run, seed=0, keep_free_gib=2.5, need_gib=4.0):
        self.difix_run, self.seed, self.keep_free_gib, self.need_gib = difix_run, seed, keep_free_gib, need_gib
        self.ready = False
        self.error = None

    def load(self):
        try:
            import importlib.util
            assert os.environ.get("HF_HUB_OFFLINE") == "1" and os.environ.get("TRANSFORMERS_OFFLINE") == "1", "offline env not set"
            import torch
            free, total = torch.cuda.mem_get_info()
            check_free_memory(free / 2**30, self.need_gib, self.keep_free_gib)
            torch.cuda.set_per_process_memory_fraction(max(0.0, (free - self.keep_free_gib * 2**30) / total))
            spec = importlib.util.spec_from_file_location("difix_run", self.difix_run)   # needs HF_HOME set (difix_env.sh)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            self._mod, self._torch = mod, torch
            self.pipe, self.info = mod.build_pipe("noref")
            self.pipe.to("cuda")
            torch.cuda.synchronize()
            self.ready = True
        except SystemExit as e:
            self.error = f"exit {e.code}"
            os.kill(os.getpid(), signal.SIGTERM)
        except Exception as e:  # noqa: BLE001
            self.error = repr(e)
            print("model load failed:", self.error, file=sys.stderr, flush=True)
            os.kill(os.getpid(), signal.SIGTERM)

    def repaint(self, img):
        torch = self._torch
        run_w, run_h = img.width - img.width % 8, img.height - img.height % 8
        gen = torch.Generator("cpu").manual_seed(self.seed)
        with torch.no_grad():
            res = self.pipe(self._mod.PROMPT, image=img, num_inference_steps=1, timesteps=[199], guidance_scale=0.0,
                            generator=gen).images[0]
        torch.cuda.synchronize()
        assert res.size == (run_w, run_h), (res.size, run_w, run_h)
        if res.size != img.size:
            res = res.resize(img.size, Image.LANCZOS)
        return res


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, addr, handler, rep, long_side, max_body_bytes, log_path):
        super().__init__(addr, handler)
        self.rep, self.long_side, self.max_body, self.log_path = rep, long_side, max_body_bytes, log_path
        self.lock = threading.Lock()
        self.served = 0
        self.busy = False
        self.last_activity = time.time()
        self.log_lock = threading.Lock()

    def log_row(self, row):
        if not self.log_path:
            return
        with self.log_lock, open(self.log_path, "a") as f:
            f.write(json.dumps(row) + "\n")


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"

    def log_message(self, *a):
        pass

    def _host_ok(self):
        h = self.headers.get("Host")
        if h is None:
            return True
        name, _, port = h.rpartition(":") if not h.endswith("]") and ":" in h else (h, "", "")
        port_ok = (port == "" or port == str(self.server.server_address[1]))
        if name not in ("localhost", "127.0.0.1", "[::1]") or not port_ok:
            self._send(403, b'{"error":"host not allowed"}', "application/json", cors=False)
            return False
        return True

    def _origin_ok(self):
        if not self._host_ok():
            return False
        o = self.headers.get("Origin")
        if o is not None and not origin_allowed(o):
            self._send(403, b'{"error":"origin not allowed"}', "application/json", cors=False)
            return False
        return True

    def _send(self, code, body, ctype, extra=None, cors=True):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        o = self.headers.get("Origin")
        if cors and o is not None:
            self.send_header("Access-Control-Allow-Origin", o)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Expose-Headers", "X-Repaint-Ms, X-Repaint-Work-Size, X-Repaint-Model, X-Repaint-Label")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj).encode(), "application/json")

    def do_OPTIONS(self):
        if self.path not in ("/repaint", "/health"):
            return self._json(404, {"error": "not found"})
        if not self._origin_ok():
            return
        self._send(204, b"", "text/plain", {"Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                                            "Access-Control-Allow-Headers": "Content-Type", "Access-Control-Max-Age": "600"})

    def do_GET(self):
        if self.path != "/health":
            return self._json(404, {"error": "not found"})
        if not self._origin_ok():
            return
        s = self.server
        self._json(200, {"ok": True, "loading": not s.rep.ready, "mode": "noref", "model": s.rep.model_name,
                         "work_long_side": s.long_side, "fake": bool(s.rep.fake), "served": s.served, "busy": s.busy,
                         "label": LABEL})

    def do_POST(self):
        s = self.server
        if self.path != "/repaint":
            return self._json(404, {"error": "not found"})
        if not self._origin_ok():
            return
        try:
            n = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self._json(400, {"error": "Content-Length required"})
        if n < 0 or n > s.max_body:
            return self._json(413, {"error": f"body over {s.max_body} bytes"})
        body = self.rfile.read(n)
        if not s.rep.ready:
            return self._json(503, {"error": "model still loading"})
        try:
            img0 = Image.open(io.BytesIO(body))
            if img0.width * img0.height > MAX_PIXELS:
                return self._json(413, {"error": f"picture over {MAX_PIXELS} pixels"})
            img0.load()
            img0 = img0.convert("RGB")
        except Exception:  # noqa: BLE001
            return self._json(400, {"error": "not a picture"})
        W, H = work_size(img0.width, img0.height, s.long_side)
        img = img0 if img0.size == (W, H) else img0.resize((W, H), Image.LANCZOS)
        with s.lock:                                  # one repaint at a time; later requests wait here
            s.busy = True
            t = time.time()
            try:
                out = s.rep.repaint(img)
            except Exception as e:  # noqa: BLE001
                s.busy = False
                ms = int(round((time.time() - t) * 1000))
                s.log_row({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "sha256": hashlib.sha256(body).hexdigest(),
                           "in_size": [img0.width, img0.height], "work_size": [W, H], "ms": ms, "error": type(e).__name__})
                print("repaint failed:", repr(e), file=sys.stderr, flush=True)
                return self._json(500, {"error": "repaint failed", "kind": type(e).__name__})
            finally:
                s.busy = False
            ms = int(round((time.time() - t) * 1000))
            s.served += 1
            s.last_activity = time.time()
        buf = io.BytesIO()
        out.convert("RGB").save(buf, "PNG")
        s.log_row({"time": time.strftime("%Y-%m-%dT%H:%M:%S"), "sha256": hashlib.sha256(body).hexdigest(),
                   "in_size": [img0.width, img0.height], "work_size": [W, H], "ms": ms})
        self._send(200, buf.getvalue(), "image/png", {"X-Repaint-Ms": str(ms), "X-Repaint-Work-Size": f"{W}x{H}",
                                                      "X-Repaint-Model": s.rep.model_name, "X-Repaint-Label": LABEL})


def make_server(rep, host="127.0.0.1", port=5392, long_side=1024, max_body_bytes=16 * 2**20, log_path=None):
    if host not in LOOPBACK_HOSTS:
        raise ValueError(f"non-loopback host refused: {host}")
    return Server((host, port), Handler, rep, long_side, max_body_bytes, log_path)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=5392)
    ap.add_argument("--long-side", type=int, default=1024)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--idle-exit-min", type=float, default=30.0)
    ap.add_argument("--keep-free-gib", type=float, default=2.5)
    ap.add_argument("--max-body-mib", type=float, default=16.0)
    ap.add_argument("--log", default=None)
    ap.add_argument("--fake", choices=["identity", "invert"], default=None)
    ap.add_argument("--difix-run", default=f"{P}/runs/make/owner_tools/difix_run.py")
    a = ap.parse_args(argv)
    if a.host not in LOOPBACK_HOSTS:
        print(f"refused: --host {a.host} is not loopback (127.0.0.1, localhost)", file=sys.stderr)
        return 2
    try:
        os.nice(10)
    except OSError:
        pass
    rep = FakeRepainter(a.fake) if a.fake else RealRepainter(a.difix_run, a.seed, a.keep_free_gib)
    srv = make_server(rep, a.host, a.port, a.long_side, int(a.max_body_mib * 2**20), a.log)
    stop = threading.Event()
    reason = ["signal"]
    signal.signal(signal.SIGTERM, lambda *_: stop.set())
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    print(f"listening 127.0.0.1:{srv.server_address[1]} fake={a.fake} pid={os.getpid()}", flush=True)
    if not a.fake:
        threading.Thread(target=rep.load, daemon=True).start()
    limit = a.idle_exit_min * 60
    srv.last_activity = time.time()
    while not stop.wait(0.2):
        if rep.ready and time.time() - srv.last_activity > limit:
            reason[0] = "idle"
            print(f"idle exit after {a.idle_exit_min} min without a repaint", flush=True)
            break
        if not rep.ready:
            srv.last_activity = time.time()          # idle clock starts when loading is done
    srv.shutdown()
    srv.server_close()
    print(f"exit ({reason[0]})", flush=True)
    return 0 if getattr(rep, "error", None) is None else 3


if __name__ == "__main__":
    sys.exit(main())
