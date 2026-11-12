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
from collections import defaultdict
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
A_APP = ROOT / "viewer" / "dist-study"                 # arm A: the project's own viewer, built by `npm --prefix viewer run build:study`
BUNDLE_TYPES = {".json", ".bin", ".spz", ".ply", ".jpg", ".jpeg", ".png"}    # what a bundle folder holds (viewer/src/main.ts reads these)
PLAYER_TYPES = {".html", ".js", ".css", ".wasm", ".json", ".txt"}
CLIP_TYPES = {".webm": "video/webm", ".mp4": "video/mp4", ".ply": "application/octet-stream", ".spz": "application/octet-stream",
              ".json": "application/json", ".avi": "video/x-msvideo"}
EXPLORE_EVENTS = ("ready", "problem")
PREFLIGHT_FIELDS = ("browser", "dropped", "total", "dropped_pct", "f_right_way", "red_on_right", "pointer_lock", "codec_vp9",
                    "codec_av1", "codec_h264", "viewport")
STATIC = {"/preflight": "preflight.html", "/": "index.html", "/index.html": "index.html", "/app.js": "app.js", "/style.css": "style.css",
          "/convert.js": "convert.js"}
MAX_BODY = 200_000

# ---- the items of step 46: ONE place for every word the person reads in them ---------------------------------------
SEEN_PROMPT = "Had you seen this place before today?"
OPINION_STATEMENTS = (
    "It felt like being in the place, not like looking at pictures of it.",
    "I knew where things were around me.",
    "I felt I could have gone somewhere the footage itself did not go.",
)
OPINION_ANCHORS = ("1 = strongly disagree", "7 = strongly agree")
RANKING_PROMPT = "Which would you use to go back to a place you care about? Put the best first."
ARM_LABELS = {"V": "Ordinary video", "P": "360 video", "X": "Splat viewer (stock)", "A": "Afterframe viewer"}
ITEMS_SUFFIX = ".items.jsonl"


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
                 preflight_path=None, clock=None):
        """`clock` is for tests only: a function returning the current datetime. No request, no command-line option
        and no manifest field reaches it; the sitting lock reads the local date from it and from nothing else."""
        self.clock = clock or (lambda: datetime.now().astimezone())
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
        self.design = self._sittings(design.assign([p["id"] for p in man["places"]], tuple(man["arms"]), man["seed"]))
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
        self.items_path = self.log_path.with_name(self.log_path.stem + ITEMS_SUFFIX)
        self.items_path.touch()
        self.item_ids = {}
        for p in man["places"]:
            self.item_ids[self.photo_id("i", p["id"], "seen")] = ("seen_before", p["id"], 0)
            for n in log.OPINION_ITEMS:
                self.item_ids[self.photo_id("i", p["id"], f"op{n}")] = ("opinion", p["id"], n)
        self.item_ids[self.photo_id("i", "-", "ranking")] = ("ranking", None, 0)
        self._event({"event": "start", "demo": demo, "participant": man["participant"], "seed": man["seed"]})
        log.read(self.log_path)          # refuses a damaged log at start, naming the field
        log.read_items(self.items_path)

    def _sittings(self, rows):
        """The manifest's own `sittings` (a size or lists of place ids) replaces the design's sitting numbers; the
        order of serving stays the design's, stably sorted by sitting."""
        sit = self.m.get("sittings")
        if sit is None:
            return rows
        rows = [dict(r) for r in rows]
        if isinstance(sit, int):
            for i, r in enumerate(rows):
                r["sitting"] = i // sit + 1
        else:
            of = {pid: k + 1 for k, g in enumerate(sit) for pid in g}
            for r in rows:
                r["sitting"] = of[r["place"]]
            rows.sort(key=lambda r: r["sitting"])
        return rows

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
                   "response_ms": body.get("response_ms"), "wall_time": self.clock().isoformat()}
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
        d = {**d, "wall_time": self.clock().isoformat()}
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
        arm = next(d["arm"] for d in self.design if d["place"] == place)
        if arm in self.places[place]["nothing_to_show"]:
            raise Refused(400, "nothing to show for this place")
        if self.demo:                          # a demo server answers for any place, so one picture per arm can be taken
            self._event({"event": "offer", "place": place, "arm": arm})
            return {"player": self.places[place]["explore"][arm]}
        with self.lock:
            cur = self._cur()
            if cur is None or cur.get("_place") != place or cur["phase"] != "explore":
                raise Refused(400, "this is not the place now due for exploring")
            self._event({"event": "offer", "place": place, "arm": arm})      # one attempt starts here
            return {"player": cur["explore_url"]}

    def _attempt_events(self, place):
        """Session-log events of this place since its last `offer` (the current attempt), oldest first."""
        out = []
        for x in reversed(self._session_events()):
            if x.get("place") != place:
                continue
            if x.get("event") == "offer":
                break
            out.append(x)
        return out[::-1]

    def _session_events(self):
        f = self.log_path.with_name(self.log_path.stem + ".session.jsonl")
        return [json.loads(x) for x in f.read_text().splitlines() if x.strip()]

    def explore_event(self, body) -> dict:
        """One line in the session log per event: (place, arm, reason). A problem never marks the place seen: the
        phase is derived from answers, and there are none. A problem on the place now due also writes ONE problem line
        per attempt to the items file, flagged `partly_seen` when this attempt's clock had already started."""
        if not isinstance(body, dict) or body.get("event") not in EXPLORE_EVENTS:
            raise Refused(400, f"event needs one of {EXPLORE_EVENTS}")
        place = body.get("place")
        if place not in self.places:
            raise Refused(400, "unknown place")
        arm = next(d["arm"] for d in self.design if d["place"] == place)       # the assigned arm; the request has no say
        reason = str(body.get("reason", ""))[:200]
        sx = body.get("seconds")
        sx = round(float(sx), 1) if isinstance(sx, (int, float)) and not isinstance(sx, bool) and 0 <= sx <= 100000 else None
        with self.lock:
            line = None
            if body["event"] == "problem":
                cur = self._cur()
                att = self._attempt_events(place)
                if (cur is not None and cur.get("_place") == place and cur["phase"] == "explore"
                        and not any(x["event"] == "explore_problem" for x in att)):
                    line = {"type": "problem", "place": place, "arm": arm, "sitting": cur["sitting"], "reason": reason,
                            "partly_seen": any(x["event"] == "explore_ready" for x in att),
                            "wall_time": self.clock().isoformat()}
                    if line["partly_seen"] and sx is not None:
                        line["seconds_explored"] = sx          # measured by the page from its own "ready"; a number, no verdict
            self._event({"event": "explore_" + body["event"], "place": place, "arm": arm, "reason": reason,
                         **({"seconds": sx} if sx is not None else {})})
            if line:
                log.append_item(self.items_path, line)
        return {"ok": True}

    def preflight_write(self, body) -> dict:
        if not isinstance(body, dict) or not body:
            raise Refused(400, "body needs an object")
        extra = set(body) - set(PREFLIGHT_FIELDS)
        if extra:
            raise Refused(400, f"field {sorted(extra)[0]}: not allowed")
        self.preflight_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.preflight_path, "a") as f:
            f.write(_jdump({**body, "wall_time": self.clock().isoformat()}) + "\n")
        return {"ok": True}

    def bundle_file(self, rel: str):
        """/bundles/<place id>/<path>: a file inside the bundle folder THE MANIFEST names for that place (never a folder built from
        the id), or None. A path that leaves the folder, a folder, an unknown id and a file type outside BUNDLE_TYPES are all None."""
        pid, _, sub = rel.partition("/")
        root = (self.places.get(pid) or {}).get("a_bundle")
        if root is None or not sub:
            return None
        root = Path(root).resolve()
        f = (root / sub).resolve()
        if root not in f.parents or not f.is_file() or f.suffix.lower() not in BUNDLE_TYPES:
            return None
        return f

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

    def _local_date(self, w, ref):
        """Calendar date of a stored wall time in the clock's own zone (a naive clock = naive times)."""
        if isinstance(w, (int, float)):
            w = datetime.fromtimestamp(w, ref.tzinfo)
        else:
            w = datetime.fromisoformat(w)
        if w.tzinfo is not None and ref.tzinfo is not None:
            w = w.astimezone(ref.tzinfo)
        return w.date()

    def _lock_message(self, sitting, rows, items):
        """None, or the words shown while sitting k+1 may not start: it opens only on a calendar date later than the
        date of the last answer of sitting k. Nothing but the clock object enters here."""
        if sitting <= 1:
            return None
        now = self.clock()
        prev = [r["wall_time"] for r in rows if r["sitting"] == sitting - 1]
        prev += [i["wall_time"] for i in items if i["type"] in ("seen_before", "opinion") and i["sitting"] == sitting - 1]
        if not prev:
            return None
        last = max(self._local_date(w, now) for w in prev)
        if now.date() > last:
            return None
        return (f"Sitting {sitting} is for a later day. Sitting {sitting - 1} was last answered on {last.isoformat()}; "
                f"come back on any later date. Nothing more can be done today.")

    def _cur(self, fast=False):
        """The one thing due now, with private keys (_place, _arm, _d). None when everything is done."""
        rows, items = self._rows(), log.read_items(self.items_path)
        answered = {r["question_id"] for r in rows}
        seen = {i["place"] for i in items if i["type"] == "seen_before"}
        ops = defaultdict(set)
        for i in items:
            if i["type"] == "opinion":
                ops[i["place"]].add(i["item"])
        total = len(self.design)
        sit_total = max(d["sitting"] for d in self.design)
        for i, d in enumerate(self.design):
            pid = d["place"]
            qs = [q["id"] for q in self.q[pid]["questions"]]
            left = [q for q in qs if q not in answered]
            if not left and pid in seen and len(ops[pid]) == len(log.OPINION_ITEMS):
                continue
            p = self.places[pid]
            base = {"done": False, "participant": self.m["participant"], "place_index": i + 1, "place_total": total,
                    "sitting": d["sitting"], "sitting_total": sit_total, "_place": pid, "_arm": d["arm"]}
            msg = self._lock_message(d["sitting"], rows, items)
            if msg:
                return {**base, "locked": True, "message": msg, "phase": "locked"}
            n_done = len(qs) - len(left)
            if rows and max(r["sitting"] for r in rows) < d["sitting"]:
                base["sitting_break"] = True
            if left:
                nts = d["arm"] in p["nothing_to_show"]          # nothing to explore: the questions are asked, the answers count
                st = {**base, "phase": "explore" if n_done == 0 and not nts else "questions", "question_index": n_done + 1,
                      "question_total": len(qs), "next_question_id": left[0]}
                if nts:
                    st["nothing_to_show"] = True
                if st["phase"] == "explore":
                    st["explore_url"] = p["explore"][d["arm"]]
                    if fast:
                        if not self.demo:
                            raise Refused(400, "the fast switch is refused outside a demo server")
                        st["explore_seconds"] = 3
                        self._event({"event": "explore_fast", "place": pid, "seconds": 3})
                    else:
                        st["explore_seconds"] = manifest.EXPLORE_SECONDS
                return st
            if pid not in seen:
                return {**base, "phase": "seen"}
            nxt = next(n for n in log.OPINION_ITEMS if n not in ops[pid])
            return {**base, "phase": "opinion", "opinion_item": nxt, "opinion_total": len(log.OPINION_ITEMS)}
        shown = [a for a in self.m["arms"] if any(d["arm"] == a and a not in self.places[d["place"]]["nothing_to_show"]
                                                  for d in self.design)]
        if len(shown) >= 2 and not any(i["type"] == "ranking" for i in items):
            return {"done": False, "participant": self.m["participant"], "place_total": total, "sitting": sit_total,
                    "sitting_total": sit_total, "phase": "ranking", "_shown": shown}
        return None

    def state(self, fast=False) -> dict:
        cur = self._cur(fast)
        if cur is None:
            return {"done": True, "participant": self.m["participant"], "place_total": len(self.design),
                    "answers": len(self._rows())}
        st = {k: v for k, v in cur.items() if not k.startswith("_")}
        if cur["phase"] in ("explore", "questions"):
            st["place"] = cur["_place"]
        return st                 # item and lock screens carry no place name

    def question(self) -> dict:
        st = self._cur()
        if st is None:
            raise Refused(404, "no more questions")
        if st["phase"] == "locked":
            raise Refused(403, st["message"])
        if st["phase"] not in ("explore", "questions"):
            raise Refused(400, "no question is due now: an item comes first")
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
            st = self._cur()
            if st is None or st.get("next_question_id") != qid:
                raise Refused(400, "this is not the question now due")
            d = next(x for x in self.design if x["place"] == q["place"])
            ans = self._clean_answer(q, body.get("answer"))
            row = {"participant": self.m["participant"], "place": q["place"], "arm": d["arm"],
                   "sitting": d["sitting"], "question_id": qid, "kind": q["kind"], "answer": ans,
                   "confidence": body.get("confidence"), "response_ms": body.get("response_ms"),
                   "wall_time": self.clock().isoformat()}
            try:
                log.append(self.log_path, row)
            except ValueError as e:
                raise Refused(400, str(e)) from None
            return {"ok": True}

    # ---- items: seen before, opinion, ranking ---------------------------------------------------------------------
    def item(self) -> dict:
        """The item now due. Its id is opaque and says nothing about the place; the page carries no place name, no truth
        value and no picture. A reload gets the same item again; it is stored once."""
        cur = self._cur()
        if cur is None or cur["phase"] not in ("seen", "opinion", "ranking"):
            raise Refused(404, "no item is due")
        ph = cur["phase"]
        if ph == "seen":
            return {"item": {"id": self.photo_id("i", cur["_place"], "seen"), "kind": "seen_before", "prompt": SEEN_PROMPT,
                             "choices": ["yes", "no"]}}
        if ph == "opinion":
            n = cur["opinion_item"]
            return {"item": {"id": self.photo_id("i", cur["_place"], f"op{n}"), "kind": "opinion",
                             "prompt": OPINION_STATEMENTS[n - 1], "scale": [1, log.OPINION_MAX], "anchors": list(OPINION_ANCHORS),
                             "index": n, "total": len(log.OPINION_ITEMS)}}
        return {"item": {"id": self.photo_id("i", "-", "ranking"), "kind": "ranking", "prompt": RANKING_PROMPT,
                         "arms": [{"arm": a, "label": ARM_LABELS[a]} for a in cur["_shown"]]}}

    def item_answer(self, body) -> dict:
        with self.lock:
            if not isinstance(body, dict):
                raise Refused(400, "body needs an object")
            ref = self.item_ids.get(body.get("id"))
            if ref is None:
                raise Refused(400, "unknown item id")
            kind, pid, n = ref
            items = log.read_items(self.items_path)
            if any(i["type"] == kind and i.get("place") == pid and i.get("item", 0) == n for i in items):
                raise Refused(409, "this item already has an answer; the file is unchanged")
            cur = self._cur()
            due = None
            if cur is not None and cur["phase"] in ("seen", "opinion", "ranking"):
                due = {"seen": ("seen_before", cur.get("_place"), 0), "ranking": ("ranking", None, 0),
                       "opinion": ("opinion", cur.get("_place"), cur.get("opinion_item"))}[cur["phase"]]
            if due != ref:
                raise Refused(400, "this item is not due now")
            now = self.clock().isoformat()
            if kind == "ranking":
                o = body.get("order")
                if not (isinstance(o, list) and sorted(o, key=str) == sorted(cur["_shown"])):
                    raise Refused(400, "ranking needs every arm that was shown, once each, best first")
                row = {"type": "ranking", "participant": self.m["participant"], "order": o, "wall_time": now}
            else:
                d = next(x for x in self.design if x["place"] == pid)
                base = {"participant": self.m["participant"], "place": pid, "arm": d["arm"], "sitting": d["sitting"],
                        "wall_time": now}
                if kind == "seen_before":
                    if body.get("answer") not in ("yes", "no"):
                        raise Refused(400, "seen before needs yes or no")
                    row = {"type": kind, **base, "answer": body["answer"]}
                else:
                    v = body.get("value")
                    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= log.OPINION_MAX:
                        raise Refused(400, f"opinion needs a whole number 1 to {log.OPINION_MAX}")
                    row = {"type": kind, **base, "item": n, "value": v}
            try:
                log.append_item(self.items_path, row)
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
                    if rel.startswith("x/app/"):
                        root, rel = X_PUBLIC, rel[len("x/app/"):]
                    elif rel.startswith("a/app/"):
                        root, rel = A_APP, rel[len("a/app/"):]
                    else:
                        root = PLAYERS
                    f = (root / rel).resolve()
                    if (root.resolve() not in f.parents or not f.is_file() or f.suffix not in PLAYER_TYPES
                            or "node_modules" in f.relative_to(root.resolve()).parts):
                        raise Refused(404, "not found")
                    return self._file(f, mimetypes.guess_type(f.name)[0] or "application/octet-stream")
                if u.path.startswith("/bundles/"):
                    f = study.bundle_file(unquote(u.path[len("/bundles/"):]))
                    if f is None:
                        raise Refused(404, "no such bundle file")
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
                if u.path == "/api/item":
                    return self._json(200, study.item())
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
                if path not in ("/api/answer", "/api/blind/answer", "/api/explore_event", "/api/preflight", "/api/item"):
                    raise Refused(404, "not found")
                n = int(self.headers.get("Content-Length", 0))
                if n > MAX_BODY:
                    raise Refused(400, "body too large")
                try:
                    body = json.loads(self.rfile.read(n))
                except json.JSONDecodeError:
                    raise Refused(400, "body is not JSON") from None
                fn = {"/api/blind/answer": study.blind_answer, "/api/explore_event": study.explore_event,
                      "/api/preflight": study.preflight_write, "/api/item": study.item_answer}.get(path, study.answer)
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
