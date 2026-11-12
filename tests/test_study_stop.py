"""Step 57 (PREREG section 16): a place that stops AFTER exploring has started. CPU only. The page tests drive the real explore
page and app in a scripted browser (agent screen) against an in-process made-up demo server whose players are players/fake.html;
they are skipped where no browser or no DISPLAY exists. K1..K6 of the brief; K7 is test_study_items.test_k1_k2_demo_effect_participant."""
import json
import os
import shutil
import subprocess
import threading
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote

import pytest

from afterframe.study import analysis, log, manifest, server
from tests.test_study_server import Clock, answer_next, finish_items, make_manifest, run_everything

ROOT = Path(__file__).resolve().parents[1]
CHROME = Path.home() / ".cache/ms-playwright/chromium-1243/chrome-linux64/chrome"
NODE = shutil.which("node")
needs_browser = pytest.mark.skipif(not (CHROME.exists() and NODE and os.environ.get("DISPLAY")), reason="no scripted browser / agent screen")


def fake(mode, **q):
    return "/players/fake.html?" + "&".join(f"{k}={quote(str(v), safe='')}" for k, v in {"mode": mode, **q}.items())


def build(tmp_path, player, clock=None, sittings=None):
    mp, m = make_manifest(tmp_path)
    for p in m["places"]:
        p["explore"] = {a: player for a in m["arms"]}
    if sittings:
        m["sittings"] = sittings
    mp.write_text(json.dumps(m))
    return server.Study(manifest.load(mp), tmp_path / "answers.jsonl", tmp_path / "private", demo=True, key="k1", clock=clock or Clock())


@pytest.fixture
def serve():
    started = []

    def go(st, port=0):
        srv = ThreadingHTTPServer(("127.0.0.1", port), server.make_handler(st))
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        started.append(srv)
        return f"http://127.0.0.1:{srv.server_address[1]}"
    yield go
    for s in started:
        s.shutdown(); s.server_close()


def drive(base, scenario, place="pl0", shots=None, extra=()):
    cmd = ["taskset", "-c", "0-3", "nice", "-n", "10", NODE, str(ROOT / "tools/shot_stop.mjs"), "--base", base, "--scenario", scenario, "--place", place, *extra]
    if shots:
        cmd += ["--shots", str(shots)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-800:]
    out = json.loads(r.stdout.strip().splitlines()[-1])
    assert "error" not in out and not out["errors"], out
    return out


def problems(st):
    return [i for i in log.read_items(st.items_path) if i["type"] == "problem"]


def session(st):
    return st._session_events()


def arm_of(st, place):
    return next(d["arm"] for d in st.design if d["place"] == place)


def same_place_same_arm(st, place, arm):
    s = st.state()
    assert s["phase"] == "explore" and s["place"] == place and st._cur()["_arm"] == arm
    assert log.read(st.log_path) == []                 # no answer line for the place


# ---- server level: the log line itself ------------------------------------------------------------------------------------
def test_line_after_ready_has_seconds_and_before_ready_has_none(tmp_path):
    st = build(tmp_path, "/explore/pl0")
    p = st.state()["place"]; arm = arm_of(st, p)
    st.explore_info(p)                                          # every attempt begins with one offer
    st.explore_event({"event": "problem", "place": p, "reason": "no ready within 30 s"})                 # K4: before ready
    st.explore_info(p)
    st.explore_event({"event": "ready", "place": p})
    st.explore_event({"event": "problem", "place": p, "reason": "reported by the participant", "seconds": 2.04})
    a, b = problems(st)
    assert a["partly_seen"] is False and "seconds_explored" not in a and a["arm"] == arm
    assert b["partly_seen"] is True and b["seconds_explored"] == 2.0 and b["reason"] == "reported by the participant"
    assert {"place", "arm", "sitting", "reason", "partly_seen", "wall_time"} <= set(b)
    same_place_same_arm(st, p, arm)
    for bad in (-1, 1e9, "2", True):                          # a nonsense number is dropped, never stored
        st.explore_info(p)
        st.explore_event({"event": "ready", "place": p})
        st.explore_event({"event": "problem", "place": p, "reason": "x", "seconds": bad})
    assert all("seconds_explored" not in x for x in problems(st)[2:])
    with pytest.raises(ValueError):
        log.validate_item({**b, "seconds_explored": "2"})


def test_k5_two_stops_then_clean_run_result_with_and_without(tmp_path):
    st = build(tmp_path, "/explore/pl0")
    clock = st.clock
    p = st.state()["place"]; arm = arm_of(st, p)
    for k in range(2):                                         # two stops of the same place
        st.explore_info(p)
        st.explore_event({"event": "ready", "place": p})
        st.explore_event({"event": "problem", "place": p, "reason": "fake died after ready", "seconds": 1.5 + k})
        same_place_same_arm(st, p, arm)
    lines = problems(st)
    assert len(lines) == 2 and [x["arm"] for x in lines] == [arm, arm] and all(x["partly_seen"] for x in lines)
    st.explore_info(p)
    st.explore_event({"event": "ready", "place": p})            # the clean run: the place is seen and its questions are asked
    run_everything(st, clock)
    assert len(problems(st)) == 2
    des = st.design
    rows = log.join_truth(log.read(st.log_path), [q for qs in st.q.values() for q in qs["questions"]])
    assert {r["place"] for r in rows} >= {p} and {r["arm"] for r in rows if r["place"] == p} == {arm}
    res = analysis.analyse(rows, des, log.read_items(st.items_path))
    assert res["flagged_places"]["partly_seen"] == [p]
    allv, wo = res["variants"]["all places"], res["variants"]["without flagged places"]
    assert allv["primary"] == res["primary"]
    n = lambda v, a: v["primary"].get(f"n_{a}")
    assert n(allv, arm) is not None and n(wo, arm) == n(allv, arm) - 1
    assert res["problem_lines_by_arm"][arm] == 2


# ---- the page: K1 .. K6 -------------------------------------------------------------------------------------------------
def check_stopped(st, place, arm, reason, partly=True):
    lines = problems(st)
    assert len(lines) == 1, lines
    x = lines[0]
    assert x["place"] == place and x["arm"] == arm and x["reason"] == reason and x["partly_seen"] is partly
    if partly:
        assert 1 <= x["seconds_explored"] <= 4, x
    same_place_same_arm(st, place, arm)
    assert [e["event"] for e in session(st)].count("explore_problem") == 1
    return x


@needs_browser
def test_k1_error_two_seconds_after_ready(tmp_path, serve):
    st = build(tmp_path, fake("ready_error", ms=300, err=2000)); base = serve(st)
    p = st.state()["place"]
    o = drive(base, "error_after_ready", p)
    assert o["screen"] == "explore-problem" and o["state_at_1s"] == "running"
    check_stopped(st, p, arm_of(st, p), "fake died after ready")


@needs_browser
@pytest.mark.parametrize("where", ["key_in_player", "key_in_parent", "key_in_explore_page"])
def test_k2_the_key_two_seconds_after_ready(tmp_path, serve, where):
    st = build(tmp_path, fake("ready", ms=300)); base = serve(st)
    p = st.state()["place"]
    drive(base, where, p)
    check_stopped(st, p, arm_of(st, p), "reported by the participant")


@needs_browser
def test_k3_the_key_during_loading_and_after_done_does_nothing(tmp_path, serve):
    st = build(tmp_path, fake("ready", ms=1500)); base = serve(st)
    p = st.state()["place"]
    o = drive(base, "key_loading_then_done", p)
    assert o["state_after_key_loading"] == "loading" and o["state_after_key_done"] == "done"
    assert problems(st) == [] and not any(e["event"] == "explore_problem" for e in session(st))
    same_place_same_arm(st, p, arm_of(st, p))


@needs_browser
def test_k4_error_before_ready_is_not_partly_seen(tmp_path, serve):
    st = build(tmp_path, fake("error", ms=300)); base = serve(st)
    p = st.state()["place"]
    o = drive(base, "error_before_ready", p)
    assert o["screen"] == "explore-problem"
    x = check_stopped(st, p, arm_of(st, p), "fake decode failure", partly=False)
    assert "seconds_explored" not in x


@needs_browser
def test_k5_page_two_stops_then_clean_same_arm(tmp_path, serve):
    st = build(tmp_path, fake("seq", plan="ready_error|ready_error|ready", ms=300, err=1500)); base = serve(st)
    p = st.state()["place"]; arm = arm_of(st, p)
    o = drive(base, "stops_then_clean", p)
    assert o["runs"] == ["explore-problem", "explore-problem", "explore-end"]
    lines = problems(st)
    assert len(lines) == 2 and [x["arm"] for x in lines] == [arm, arm] and all(x["place"] == p and x["partly_seen"] for x in lines)
    s = st.state()
    assert s["place"] == p and st._cur()["_arm"] == arm            # the phase turns to "questions" with the first answer
    assert [e["event"] for e in session(st)].count("explore_ready") == 3 and [e["event"] for e in session(st)].count("offer") == 3


@needs_browser
def test_k6_messages_from_another_origin_or_window_are_ignored(tmp_path, serve):
    st = build(tmp_path, fake("ready", ms=300)); base = serve(st)
    p = st.state()["place"]
    o = drive(base, "foreign_messages", p)
    assert o["state_main"] == "running" and o["state_popup"] == "running"
    assert problems(st) == [] and not any(e["event"] == "explore_problem" for e in session(st))


@needs_browser
def test_standalone_stop_screens_and_lock_screen(tmp_path, serve):
    shots = ROOT / "runs/study/stop_demo/shots"
    st = build(tmp_path / "e", fake("ready_error", ms=300, err=2000)) if (tmp_path / "e").mkdir() is None else None
    base = serve(st); p = st.state()["place"]
    o = drive(base, "standalone_error", p, shots=shots)
    assert o["state"] == "problem" and not o["has_player"] and o["problem_visible"] == "flex" and o["count_visible"] == "none"
    st = build(tmp_path / "k", fake("ready", ms=300)) if (tmp_path / "k").mkdir() is None else None
    base = serve(st); p = st.state()["place"]
    o = drive(base, "standalone_key", p, shots=shots)
    assert o["state"] == "problem" and not o["has_player"]
    assert problems(st)[0]["reason"] == "reported by the participant"
    clock = Clock()
    (tmp_path / "l").mkdir()
    st = build(tmp_path / "l", "/explore/pl0", clock=clock, sittings=4)
    while st.state().get("sitting") == 1 and not st.state().get("locked"):
        s = st.state()
        answer_next(st) if s["phase"] in ("explore", "questions") else finish_items(st)
    assert st.state().get("locked")
    o = drive(serve(st), "lock", shots=shots)
    low = o["text"].lower()
    assert "later day" in low
    for word in ("pl0", "pl1", "places left", "place 1", "place 5", " v ", " arm"):
        assert word not in low
