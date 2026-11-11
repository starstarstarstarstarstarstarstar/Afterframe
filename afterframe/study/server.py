"""Local web app for the one-person user test. Standard library only; binds 127.0.0.1.

python -m afterframe.study.server --manifest runs/study/demo/manifest.json --port 5392 [--demo]

The truth (design.json, questions.json) is written to the private folder and is read only by this process
and by the analysis; nothing the browser can fetch carries it. The arm of a place comes from the design."""
from __future__ import annotations

import argparse
import hashlib
import hmac
import json
import math
import mimetypes
import os
import re
import threading
import zlib
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

import numpy as np

from . import design, log, manifest, questions

ROOT = Path(__file__).resolve().parents[2]
WEB = ROOT / "study" / "web"
PLAYERS = Path(__file__).resolve().parent / "players"          # arms V / P / X, static files, same origin
X_PUBLIC = PLAYERS / "x" / "node_modules" / "@playcanvas" / "supersplat-viewer" / "public"   # arm X as shipped (npm)
PLAYER_TYPES = {".html", ".js", ".css", ".wasm", ".json", ".txt"}
CLIP_TYPES = {".webm": "video/webm", ".mp4": "video/mp4", ".ply": "application/octet-stream", ".spz": "application/octet-stream",
              ".json": "application/json", ".avi": "video/x-msvideo"}
EXPLORE_EVENTS = ("ready", "problem")
PREFLIGHT_FIELDS = ("browser", "dropped", "total", "dropped_pct", "f_right_way", "red_on_right", "pointer_lock", "codec_vp9",
                    "codec_av1", "codec_h264", "viewport")
STATIC = {"/preflight": "preflight.html", "/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/style.css": "style.css",
          "/convert.js": "convert.js"}
MAX_BODY = 200_000


BLIND_FIELDS = ("participant", "trial_id", "choice", "response_ms", "wall_time")


def validate_blind(row: dict) -> dict:
    """Its own validator: the method-blind block has its own file and never loosens `log.validate`."""
    for f in BLIND_FIELDS:
        if f not in row or row[f] is None:
            raise ValueError(f"missing field: {f}")
    extra = set(row) - set(BLIND_FIELDS)
    if extra:
        raise ValueError(f"field {sorted(extra)[0]}: not allowed (the method behind a render is never written here)")
    if not isinstance(row["trial_id"], str) or not row["trial_id"]:
        raise ValueError("field trial_id: needs a non-empty string")
    if row["choice"] not in ("left", "right"):
        raise ValueError("field choice: needs left or right")
    r = row["response_ms"]
    if isinstance(r, bool) or not isinstance(r, (int, float)) or not math.isfinite(r) or r < 0:
        raise ValueError("field response_ms: needs a finite number >= 0")
    return row


class Refused(Exception):
    def __init__(self, status, msg):
        super().__init__(msg)
        self.status, self.msg = status, msg


def _jdump(o):
    return json.dumps(o, sort_keys=True)


class Study:
    def __init__(self, man: dict, log_path, private_dir, demo=False, key: str | None = None, clip_dirs=(),
                 preflight_path=None):
        self.m = man
        self.clip_dirs = [Path(c) for c in clip_dirs]
        self.preflight_path = Path(preflight_path) if preflight_path else ROOT / "runs" / "study" / "preflight.jsonl"
        self.log_path = Path(log_path)
        self.private = Path(private_dir)
        self.demo = demo
        self.lock = threading.Lock()
        self.places = {p["id"]: p for p in man["places"]}
        self.private.mkdir(parents=True, exist_ok=True)
        kf = self.private / "photo_key"
        if key is None:
            if not kf.exists():
                kf.write_text(os.urandom(16).hex())
            key = kf.read_text().strip()
        self.key = key.encode()
        self.design = design.assign([p["id"] for p in man["places"]], tuple(man["arms"]), man["seed"])
        self.q = {}
        for p in man["places"]:
            c2w = np.asarray(p["c2w"], float)
            r = questions.generate(p["id"], p["names"], c2w, man["seed"], **p["recognition"])
            self.q[p["id"]] = r
        self.blind = self._build_blind()
        self._write_private()
        self.blind_path = self.log_path.with_name(self.log_path.stem + ".blind.jsonl")
        self.blind_path.touch()
        self.qbyid = {q["id"]: q for r in self.q.values() for q in r["questions"]}
        self.reg = {}          # opaque id -> path
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log_path.touch()
        self._event({"event": "start", "demo": demo, "participant": man["participant"], "seed": man["seed"]})
        log.read(self.log_path)          # refuses a damaged log at start, naming the field

    # ---- method-blind block: (real photo, render 1, render 2), left/right drawn by the seed ----------------------
    def _build_blind(self):
        out = []
        for t in self.m.get("blind", []):
            rng = np.random.default_rng([int(self.m["seed"]), zlib.crc32(t["id"].encode()), 7])
            order = ["base", "cand"] if rng.random() < 0.5 else ["cand", "base"]
            out.append({**t, "left": order[0], "right": order[1]})
        return out

    def blind_ids(self, t):
        for role, path in (("real", t["real"]), ("left", t[t["left"]]), ("right", t[t["right"]])):
            self.reg[self.photo_id("b", t["id"], role)] = path
        return [self.photo_id("b", t["id"], r) for r in ("real", "left", "right")]

    def _blind_rows(self):
        return [validate_blind(json.loads(x)) for x in self.blind_path.read_text().splitlines() if x.strip()]

    def blind_state(self):
        done = {r["trial_id"] for r in self._blind_rows()}
        left = [t for t in self.blind if t["id"] not in done]
        return {"done": not left, "index": len(done) + 1, "total": len(self.blind), "trial": left[0] if left else None}

    def blind_question(self):
        st = self.blind_state()
        if st["done"]:
            raise Refused(404, "no more trials")
        t = st["trial"]
        return {"trial_id": t["id"], "shown": self.blind_ids(t), "index": st["index"], "total": st["total"],
                "prompt": "Which picture is closer to the real photo?"}

    def blind_answer(self, body):
        with self.lock:
            st = self.blind_state()
            tid = body.get("trial_id") if isinstance(body, dict) else None
            if tid not in {t["id"] for t in self.blind}:
                raise Refused(400, "unknown trial id")
            if any(r["trial_id"] == tid for r in self._blind_rows()):
                raise Refused(409, "this trial already has an answer; the file is unchanged")
            if st["done"] or st["trial"]["id"] != tid:
                raise Refused(400, "this is not the trial now due")
            row = {"participant": self.m["participant"], "trial_id": tid, "choice": body.get("choice"),
                   "response_ms": body.get("response_ms"), "wall_time": datetime.now(timezone.utc).isoformat()}
            try:
                validate_blind(row)
            except ValueError as e:
                raise Refused(400, str(e)) from None
            with open(self.blind_path, "a") as f:
                f.write(_jdump(row) + "\n")
            return {"ok": True}

    def blind_result(self):
        """Joins the private left/right map; the block refuses a p-value under analysis.BLIND_MIN_TRIALS trials."""
        from . import analysis
        by = {t["id"]: t for t in self.blind}
        rows = self._blind_rows()
        k = sum(by[r["trial_id"]][r["choice"]] == "cand" for r in rows)
        try:
            return {"k_cand": k, "n": len(rows), **analysis.blind_block(k, len(rows))}
        except ValueError as e:
            return {"k_cand": k, "n": len(rows), "refused": str(e)}

    # ---- private truth ------------------------------------------------------------------------------------
    def _write_private(self):
        for name, obj in (("design.json", self.design), ("questions.json", self.q),
                          ("blind.json", {t["id"]: {"left": t["left"], "right": t["right"]} for t in self.blind})):
            f = self.private / name
            new = json.dumps(obj, indent=1, sort_keys=True)
            if f.exists() and f.read_text() != new:
                raise ValueError(f"{f} differs from what this manifest and seed generate; refusing to change the "
                                 "design of a sitting series that may already have answers (use a fresh folder)")
            f.write_text(new)

    def _event(self, d):
        d = {**d, "wall_time": datetime.now(timezone.utc).isoformat()}
        with open(self.log_path.with_name(self.log_path.stem + ".session.jsonl"), "a") as f:
            f.write(_jdump(d) + "\n")

    # ---- opaque photo ids ---------------------------------------------------------------------------------
    def photo_id(self, tag: str, place: str, name: str) -> str:
        return hmac.new(self.key, f"{tag}|{place}|{name}".encode(), hashlib.sha256).hexdigest()[:16]

    def _register(self, tag, place, name, folder: Path):
        pid = self.photo_id(tag, place, name)
        self.reg[pid] = folder / name
        return pid

    def shown_ids(self, q: dict) -> list[str]:
        p = self.places[q["place"]]
        if q["kind"] == "recognition" and q["truth"]["category"] == "other":
            return [self._register("o", p["id"], n, p["other_photos_dir"]) for n in q["shown"]]
        return [self._register("q", p["id"], n, p["photos_dir"]) for n in q["shown"]]

    def explore_ids(self, place: str) -> list[str]:
        p = self.places[place]
        return [self._register("x", place, n, p["photos_dir"]) for n in p["explore_photos"]]

    # ---- the explore page: which player, and what happened to it ------------------------------------------------------
    def explore_info(self, place: str) -> dict:
        """Only the place now due is answered, and the arm comes from the design (never from the browser)."""
        if place not in self.places:
            raise Refused(404, "no such place")
        if self.demo:                          # a demo server answers for any place, so one picture per arm can be taken
            return {"player": self.places[place]["explore"][next(d["arm"] for d in self.design if d["place"] == place)]}
        st = self.state()
        if st["done"] or st["place"] != place or st["phase"] != "explore":
            raise Refused(400, "this is not the place now due for exploring")
        return {"player": st["explore_url"]}

    def explore_event(self, body) -> dict:
        """One line in the session log per event: (place, arm, reason). A problem never marks the place seen: the
        phase is derived from answers, and there are none."""
        if not isinstance(body, dict) or body.get("event") not in EXPLORE_EVENTS:
            raise Refused(400, f"event needs one of {EXPLORE_EVENTS}")
        place = body.get("place")
        if place not in self.places:
            raise Refused(400, "unknown place")
        arm = next(d["arm"] for d in self.design if d["place"] == place)
        reason = str(body.get("reason", ""))[:200]
        self._event({"event": "explore_" + body["event"], "place": place, "arm": arm, "reason": reason})
        return {"ok": True}

    def preflight_write(self, body) -> dict:
        if not isinstance(body, dict) or not body:
            raise Refused(400, "body needs an object")
        extra = set(body) - set(PREFLIGHT_FIELDS)
        if extra:
            raise Refused(400, f"field {sorted(extra)[0]}: not allowed")
        self.preflight_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.preflight_path, "a") as f:
            f.write(_jdump({**body, "wall_time": datetime.now(timezone.utc).isoformat()}) + "\n")
        return {"ok": True}

    def clip_path(self, name: str):
        if not name or "/" in name or "\\" in name or name.startswith("."):
            return None
        for d in self.clip_dirs:
            f = d / name
            if f.is_file() and f.suffix.lower() in CLIP_TYPES:
                return f
        return None

    # ---- progress, always from the log ----------------------------------------------------------------------
    def _rows(self):
        return log.read(self.log_path)

    def state(self, fast=False) -> dict:
        rows = self._rows()
        answered = {r["question_id"] for r in rows}
        arm_of = {d["place"]: d for d in self.design}
        total = len(self.design)
        sit_total = max(d["sitting"] for d in self.design)
        for i, d in enumerate(self.design):
            qs = [q["id"] for q in self.q[d["place"]]["questions"]]
            left = [q for q in qs if q not in answered]
            if not left:
                continue
            p = self.places[d["place"]]
            n_done = len(qs) - len(left)
            st = {"done": False, "participant": self.m["participant"], "place": d["place"], "place_index": i + 1,
                  "place_total": total, "sitting": d["sitting"], "sitting_total": sit_total,
                  "phase": "explore" if n_done == 0 else "questions", "question_index": n_done + 1,
                  "question_total": len(qs), "next_question_id": left[0]}
            if rows and max(r["sitting"] for r in rows) < d["sitting"]:
                st["sitting_break"] = True
            if st["phase"] == "explore":
                st["explore_url"] = p["explore"][d["arm"]]
                if fast:
                    if not self.demo:
                        raise Refused(400, "the fast switch is refused outside a demo server")
                    st["explore_seconds"] = 3
                    self._event({"event": "explore_fast", "place": d["place"], "seconds": 3})
                else:
                    st["explore_seconds"] = manifest.EXPLORE_SECONDS
            return st
        return {"done": True, "participant": self.m["participant"], "place_total": total, "answers": len(rows)}

    def question(self) -> dict:
        st = self.state()
        if st["done"]:
            raise Refused(404, "no more questions")
        q = self.qbyid[st["next_question_id"]]
        v = questions.public_view(q)
        v["shown"] = self.shown_ids(q)
        return {"question": v, "index": st["question_index"], "total": st["question_total"]}

    def answer(self, body: dict) -> dict:
        with self.lock:
            if not isinstance(body, dict):
                raise Refused(400, "body needs an object")
            qid = body.get("question_id")
            q = self.qbyid.get(qid)
            if q is None:
                raise Refused(400, "unknown question id")
            rows = self._rows()
            if any(r["question_id"] == qid for r in rows):
                raise Refused(409, "this question already has an answer; the log is unchanged")
            st = self.state()
            if st["done"] or st["next_question_id"] != qid:
                raise Refused(400, "this is not the question now due")
            d = next(x for x in self.design if x["place"] == q["place"])
            ans = self._clean_answer(q, body.get("answer"))
            row = {"participant": self.m["participant"], "place": q["place"], "arm": d["arm"],
                   "sitting": d["sitting"], "question_id": qid, "kind": q["kind"], "answer": ans,
                   "confidence": body.get("confidence"), "response_ms": body.get("response_ms"),
                   "wall_time": datetime.now(timezone.utc).isoformat()}
            try:
                log.append(self.log_path, row)
            except ValueError as e:
                raise Refused(400, str(e)) from None
            return {"ok": True}

    def _clean_answer(self, q, a):
        k = q["kind"]
        if k == "pointing":
            if isinstance(a, bool) or not isinstance(a, (int, float)) or not -180 < a <= 180:
                raise Refused(400, "pointing needs degrees in (-180, 180]")
            return float(a)
        if k == "map":
            ok = (isinstance(a, list) and len(a) == len(q["shown"]) and all(
                isinstance(p, list) and len(p) == 2 and all(
                    isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in p) for p in a))
            if not ok:
                raise Refused(400, f"map needs {len(q['shown'])} [x, y] pairs, in the shown order")
            return [[float(x), float(y)] for x, y in a]
        if k == "distance":
            ids = self.shown_ids(q)
            if a not in ids[1:]:
                raise Refused(400, "distance needs one of the two photos offered")
            return q["shown"][ids.index(a)]          # the log holds the photo name, as the analysis expects
        if a not in ("yes", "no", "cannot tell"):
            raise Refused(400, "recognition needs yes / no / cannot tell")
        return a


def make_handler(study: Study):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _send(self, status, body: bytes, ctype="application/json", cache="no-store"):
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status, obj):
            self._send(status, _jdump(obj).encode())

        def _file(self, f: Path, ctype: str):
            """Whole file or one byte range (a browser cannot seek a video without ranges)."""
            size = f.stat().st_size
            a, b, status = 0, size - 1, 200
            rng = self.headers.get("Range")
            if rng:
                m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
                if not m or (not m.group(1) and not m.group(2)):
                    return self._send(416, b"", ctype)
                if m.group(1):
                    a = int(m.group(1))
                    b = int(m.group(2)) if m.group(2) else size - 1
                else:
                    a = max(0, size - int(m.group(2)))
                b = min(b, size - 1)
                if a > b:
                    self.send_response(416)
                    self.send_header("Content-Range", f"bytes */{size}")
                    self.send_header("Content-Length", "0")
                    return self.end_headers()
                status = 206
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(b - a + 1))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            if status == 206:
                self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
            self.end_headers()
            try:
                with open(f, "rb") as fh:
                    fh.seek(a)
                    left = b - a + 1
                    while left > 0:
                        chunk = fh.read(min(1 << 20, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_GET(self):
            u = urlparse(self.path)
            try:
                if u.path in STATIC:
                    f = WEB / STATIC[u.path]
                    return self._send(200, f.read_bytes(), mimetypes.guess_type(f.name)[0] or "text/plain")
                if u.path.startswith("/explore/"):
                    return self._send(200, (WEB / "explore.html").read_bytes(), "text/html")
                if u.path.startswith("/api/explore_info/"):
                    return self._json(200, study.explore_info(unquote(u.path.split("/", 3)[3])))
                if u.path.startswith("/players/"):
                    rel = unquote(u.path[len("/players/"):])
                    root, rel = (X_PUBLIC, rel[len("x/app/"):]) if rel.startswith("x/app/") else (PLAYERS, rel)
                    f = (root / rel).resolve()
                    if (root.resolve() not in f.parents or not f.is_file() or f.suffix not in PLAYER_TYPES
                            or "node_modules" in f.relative_to(root.resolve()).parts):
                        raise Refused(404, "not found")
                    return self._file(f, mimetypes.guess_type(f.name)[0] or "application/octet-stream")
                if u.path.startswith("/clips/"):
                    f = study.clip_path(unquote(u.path[len("/clips/"):]))
                    if f is None:
                        raise Refused(404, "no such clip")
                    return self._file(f, CLIP_TYPES[f.suffix.lower()])
                if u.path.startswith("/explore_list/"):
                    place = u.path.split("/")[2]
                    if place not in study.places:
                        raise Refused(404, "no such place")
                    return self._json(200, {"photos": study.explore_ids(place)})
                if u.path == "/api/state":
                    fast = parse_qs(u.query).get("fast", ["0"])[0] == "1"
                    return self._json(200, study.state(fast))
                if u.path == "/api/blind/state":
                    st = study.blind_state()
                    return self._json(200, {"done": st["done"], "index": st["index"], "total": st["total"]})
                if u.path == "/api/blind/question":
                    return self._json(200, study.blind_question())
                if u.path == "/api/question":
                    return self._json(200, study.question())
                if u.path.startswith("/photo/"):
                    pid = u.path.split("/", 2)[2]
                    path = study.reg.get(pid)
                    if path is None:
                        raise Refused(404, "no such photo")
                    return self._send(200, path.read_bytes(), mimetypes.guess_type(path.name)[0] or "image/jpeg",
                                      cache="private, max-age=3600")
                raise Refused(404, "not found")
            except Refused as e:
                self._json(e.status, {"error": e.msg})

        def do_POST(self):
            try:
                path = urlparse(self.path).path
                if path not in ("/api/answer", "/api/blind/answer", "/api/explore_event", "/api/preflight"):
                    raise Refused(404, "not found")
                n = int(self.headers.get("Content-Length", 0))
                if n > MAX_BODY:
                    raise Refused(400, "body too large")
                try:
                    body = json.loads(self.rfile.read(n))
                except json.JSONDecodeError:
                    raise Refused(400, "body is not JSON") from None
                fn = {"/api/blind/answer": study.blind_answer, "/api/explore_event": study.explore_event,
                      "/api/preflight": study.preflight_write}.get(path, study.answer)
                self._json(200, fn(body))
            except Refused as e:
                self._json(e.status, {"error": e.msg})

    return H


def serve(study: Study, port: int, pidfile=None):
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(study))
    srv.daemon_threads = True
    if pidfile:
        Path(pidfile).write_text(str(os.getpid()))
    print(f"study server on http://127.0.0.1:{port}/  participant {study.m['participant']}  log {study.log_path}", flush=True)
    try:
        srv.serve_forever()
    finally:
        srv.server_close()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--port", type=int, default=5392)
    ap.add_argument("--log", help="answer log (default: answers.jsonl beside the manifest)")
    ap.add_argument("--private", help="folder for the truth (default: private/ beside the manifest)")
    ap.add_argument("--pidfile")
    ap.add_argument("--clips", action="append", default=[], help="folder served at /clips/ (repeatable)")
    ap.add_argument("--preflight-log", help="default runs/study/preflight.jsonl")
    ap.add_argument("--demo", action="store_true", help="allow ?fast=1 (3 s explore phase)")
    a = ap.parse_args(argv)
    mp = Path(a.manifest)
    man = manifest.load(mp)
    study = Study(man, a.log or mp.parent / "answers.jsonl", a.private or mp.parent / "private", demo=a.demo,
                  clip_dirs=a.clips, preflight_path=a.preflight_log)
    serve(study, a.port, a.pidfile)


if __name__ == "__main__":
    main()
