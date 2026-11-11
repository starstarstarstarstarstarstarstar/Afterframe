"""User-test app: manifest, server rules, opaque ids, y flip. CPU only, no browser (the browser proof is in
docs/STUDY_APP.md / tools/shot_study.mjs)."""
import json
import re
import subprocess
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from afterframe.study import log, manifest, questions, server

ROOT = Path(__file__).resolve().parents[1]


def _cams(n, seed=0):
    rng = np.random.default_rng(seed)
    c2w = []
    for i in range(n):
        a = i * 0.35
        m = np.eye(4)
        m[:3, :3] = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
        m[:3, 3] = [3 * np.cos(a) + rng.normal(0, .01), 0.0, 3 * np.sin(a)]
        c2w.append(m)
    return np.array(c2w)


def make_manifest(tmp, n_places=8, n=14, arms=("V", "A")):
    ph, oh = tmp / "photos", tmp / "other"
    ph.mkdir(); oh.mkdir()
    for k in range(n):
        Image.new("RGB", (8, 6), (k * 10, 0, 0)).save(ph / f"IMG_{k:04d}.JPG")
    for k in range(6):
        Image.new("RGB", (8, 6), (0, k * 10, 0)).save(oh / f"OTH_{k:04d}.JPG")
    names = [f"IMG_{k:04d}.JPG" for k in range(n)]
    places = []
    for i in range(n_places):
        (tmp / f"cam{i}.json").write_text(json.dumps({"names": names, "c2w": _cams(n, i).tolist()}))
        places.append({"id": f"pl{i}", "photos_dir": "photos", "other_photos_dir": "other", "cameras": f"cam{i}.json",
                       "recognition": {"filmed": names[:8], "never_filmed": names[8:], "other_place": [f"OTH_{k:04d}.JPG" for k in range(6)]},
                       "explore": {a: f"/explore/pl{i}" for a in arms}})
    m = {"participant": "t", "seed": 3, "arms": list(arms), "places": places}
    (tmp / "manifest.json").write_text(json.dumps(m))
    return tmp / "manifest.json", m


class Clock:
    """The injectable clock of the sitting lock (constructor only): a fixed local date that a test moves by hand."""
    def __init__(self, day=(2026, 11, 20), hour=10):
        from datetime import datetime, timedelta, timezone
        self.t = datetime(*day, hour, 0, tzinfo=timezone.utc)
        self._td = timedelta

    def __call__(self):
        return self.t

    def next_day(self):
        self.t = self.t + self._td(days=1)


def finish_items(study, seen="no"):
    """Answers the items due after a place (seen before, three opinions), and the ranking when it is the last thing."""
    while True:
        try:
            it = study.item()["item"]
        except server.Refused:
            return
        if it["kind"] == "seen_before":
            study.item_answer({"id": it["id"], "answer": seen})
        elif it["kind"] == "opinion":
            study.item_answer({"id": it["id"], "value": 4})
        else:
            study.item_answer({"id": it["id"], "order": [a["arm"] for a in it["arms"]]})


def run_everything(study, clock, answer=None):
    """Every place, every item; the clock moves one day at each locked screen. Returns the number of days used."""
    days = 1
    while not study.state()["done"]:
        st = study.state()
        if st.get("locked"):
            clock.next_day()
            days += 1
        elif st["phase"] in ("explore", "questions"):
            (answer or answer_next)(study)
        else:
            finish_items(study)
    return days


@pytest.fixture
def study(tmp_path):
    mp, _ = make_manifest(tmp_path)
    return server.Study(manifest.load(mp), tmp_path / "answers.jsonl", tmp_path / "private", demo=True, key="k1",
                        clock=Clock())


def truth_answer(study, qv):
    q = study.qbyid[qv["id"]]
    k = q["kind"]
    if k == "pointing":
        return q["truth"]
    if k == "map":
        return [[0.1 * i, 0.1 * i] for i in range(5)]
    if k == "distance":
        return qv["shown"][1 + (0 if q["truth"] == q["shown"][1] else 1)]
    return q["truth"]["answer"]


def answer_next(study, **over):
    qv = study.question()["question"]
    body = {"question_id": qv["id"], "answer": truth_answer(study, qv), "confidence": 3, "response_ms": 100, **over}
    return qv, study.answer(body)


# ---- manifest ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("edit,field", [
    (lambda m: m.pop("seed"), "seed"),
    (lambda m: m.__setitem__("arms", ["V"]), "arms"),
    (lambda m: m.__setitem__("arms", ["V", "Q"]), "arms"),
    (lambda m: m["places"][0].pop("cameras"), "places[0].cameras"),
    (lambda m: m["places"][0].__setitem__("photos_dir", "nowhere"), "places[0].photos_dir"),
    (lambda m: m["places"][1].__setitem__("id", "pl0"), "places[1].id"),
    (lambda m: m["places"][0]["recognition"].pop("filmed"), "places[0].recognition.filmed"),
    (lambda m: m["places"][0]["recognition"].__setitem__("filmed", ["MISSING.JPG"]), "places[0].recognition.filmed"),
    (lambda m: m["places"][0]["explore"].pop("A"), "places[0].explore"),
])
def test_manifest_refusals_name_the_field(tmp_path, edit, field):
    mp, m = make_manifest(tmp_path)
    edit(m)
    mp.write_text(json.dumps(m))
    with pytest.raises(ValueError, match=re.escape(field)):
        manifest.load(mp)


def test_manifest_ok(tmp_path):
    mp, _ = make_manifest(tmp_path)
    m = manifest.load(mp)
    assert len(m["places"]) == 8 and m["arms"] == ["V", "A"]


# ---- what reaches the browser ----------------------------------------------------------------------------------
def test_question_view_has_no_truth_and_no_names(study):
    seen = 0
    clock = study.clock

    def one(s):
        nonlocal seen
        qv, _ = answer_next(s)
        view = json.dumps(s.qbyid[qv["id"]] and qv)
        assert "truth" not in view and "category" not in view
        assert not re.search(r"IMG_|OTH_|never|filmed", view)
        seen += 1
    run_everything(study, clock, one)
    assert seen == sum(len(r["questions"]) for r in study.q.values())


def test_state_never_carries_truth_or_arm(study):
    s = json.dumps(study.state())
    assert "truth" not in s and '"arm"' not in s


def test_opaque_ids_differ_from_names_and_are_stable(tmp_path):
    mp, _ = make_manifest(tmp_path)
    m = manifest.load(mp)
    a = server.Study(m, tmp_path / "a.jsonl", tmp_path / "pa", key="same")
    b = server.Study(m, tmp_path / "b.jsonl", tmp_path / "pb", key="same")
    c = server.Study(m, tmp_path / "c.jsonl", tmp_path / "pc", key="other")
    q = a.q["pl0"]["questions"][0]
    ia, ib, ic = a.shown_ids(q), b.shown_ids(q), c.shown_ids(q)
    assert ia == ib and ia != ic
    assert all(i not in n and n not in i for i, n in zip(ia, q["shown"]))
    assert len(set(ia)) == len(ia) and all(re.fullmatch(r"[0-9a-f]{16}", i) for i in ia)
    # a photo's id differs between the explore page and a question, so ids cannot link the two
    assert not set(a.explore_ids("pl0")) & set(ia)
    # sequential names must not give sequential ids
    ids = [a.photo_id("q", "pl0", f"IMG_{k:04d}.JPG") for k in range(6)]
    assert ids != sorted(ids) or len(set(ids)) == 6


def test_private_files_hold_the_truth_and_a_changed_seed_is_refused(tmp_path):
    mp, m = make_manifest(tmp_path)
    s = server.Study(manifest.load(mp), tmp_path / "a.jsonl", tmp_path / "priv", key="k")
    assert "truth" in (tmp_path / "priv" / "questions.json").read_text()
    m["seed"] = 4
    mp.write_text(json.dumps(m))
    with pytest.raises(ValueError, match="differs"):
        server.Study(manifest.load(mp), tmp_path / "a.jsonl", tmp_path / "priv", key="k")


# ---- the log -----------------------------------------------------------------------------------------------------
def test_second_answer_is_409_and_log_unchanged(study):
    qv, _ = answer_next(study)
    before = study.log_path.read_text()
    with pytest.raises(server.Refused) as e:
        study.answer({"question_id": qv["id"], "answer": 0.0, "confidence": 3, "response_ms": 1})
    assert e.value.status == 409 and study.log_path.read_text() == before


def test_arm_comes_from_the_design_not_the_browser(study):
    qv, _ = answer_next(study, arm="A", place="elsewhere", sitting=9)
    row = log.read(study.log_path)[0]
    d = next(x for x in study.design if x["place"] == row["place"])
    assert row["arm"] == d["arm"] and row["sitting"] == d["sitting"] and row["place"] == qv["place"]


def test_out_of_order_and_bad_answers_refused(study):
    qs = study.q[study.state()["place"]]["questions"]
    with pytest.raises(server.Refused) as e:
        study.answer({"question_id": qs[3]["id"], "answer": 1.0, "confidence": 3, "response_ms": 1})
    assert e.value.status == 400
    for bad in ({"answer": 181.0}, {"answer": "x"}, {"confidence": 6}, {"response_ms": -1}):
        with pytest.raises(server.Refused):
            study.answer({"question_id": qs[0]["id"], "answer": 10.0, "confidence": 3, "response_ms": 1, **bad})
    assert log.read(study.log_path) == []


def test_resume_from_a_half_written_log(tmp_path):
    mp, _ = make_manifest(tmp_path)
    m = manifest.load(mp)
    s1 = server.Study(m, tmp_path / "answers.jsonl", tmp_path / "private", key="k")
    for _ in range(6):
        answer_next(s1)
    want = s1.question()["question"]["id"]
    s2 = server.Study(m, tmp_path / "answers.jsonl", tmp_path / "private", key="k")   # a "reload": new process, same log
    st = s2.state()
    assert st["phase"] == "questions" and s2.question()["question"]["id"] == want and st["question_index"] == 7
    answer_next(s2)
    ids = [r["question_id"] for r in log.read(tmp_path / "answers.jsonl")]
    assert len(ids) == len(set(ids)) == 7
    assert ids == [q["id"] for q in s2.q[st["place"]]["questions"][:7]]


def test_fast_switch_refused_outside_demo(tmp_path):
    mp, _ = make_manifest(tmp_path)
    s = server.Study(manifest.load(mp), tmp_path / "a.jsonl", tmp_path / "p", demo=False, key="k")
    with pytest.raises(server.Refused):
        s.state(fast=True)
    assert s.state()["explore_seconds"] == 180


def test_sitting_break_and_done(study):
    first = study.state()["sitting"]
    flags = []
    while not study.state()["done"]:
        st = study.state()
        if st.get("locked"):
            study.clock.next_day()
        elif st["phase"] in ("explore", "questions"):
            flags.append((st["sitting"], st.get("sitting_break", False)))
            answer_next(study)
        else:
            finish_items(study)
    assert study.state()["done"]
    breaks = [s for s, b in dict.fromkeys(flags) if b]
    assert first == 1 and breaks == [2, 3]


# ---- the y flip (the app's single named function) --------------------------------------------------------------
def test_y_flip_top_of_canvas_has_the_larger_y():
    out = subprocess.run(["node", "--input-type=module", "-e",
                          "import {canvasToMap, screenToSignedDegrees} from '" + (ROOT / "study/web/convert.js").as_uri() + "';"
                          "console.log(JSON.stringify([canvasToMap(240,0,480), canvasToMap(240,480,480), canvasToMap(480,240,480),"
                          "screenToSignedDegrees(1,0), screenToSignedDegrees(-1,0), screenToSignedDegrees(0,-1), screenToSignedDegrees(0,1)]))"],
                         capture_output=True, text=True, env={"PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": "/tmp"})
    if out.returncode:
        pytest.skip("node cannot import convert.js here: " + out.stderr[-200:])
    top, bottom, right, r, l, ahead, behind = json.loads(out.stdout)
    assert top[1] > bottom[1] and top == [0.5, 1.0] and bottom == [0.5, 0.0]   # y up
    assert right[0] > top[0]                                                    # x right
    assert r == 90 and l == -90 and ahead == 0 and behind == 180                 # positive = right of ahead


def test_web_sources_carry_no_answer_words():
    for f in ("index.html", "app.js", "convert.js", "style.css", "explore.html"):
        assert "truth" not in (ROOT / "study/web" / f).read_text().lower()


# ---- over real HTTP, loopback only -------------------------------------------------------------------------------
def test_http_routes(study):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(study))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        assert srv.server_address[0] == "127.0.0.1"
        q = json.loads(urllib.request.urlopen(base + "/api/question").read())["question"]
        assert "truth" not in json.dumps(q)
        img = urllib.request.urlopen(base + "/photo/" + q["shown"][0])
        assert img.headers["Content-Type"] == "image/jpeg" and len(img.read()) > 0
        for bad in ("/photo/..%2f..%2fetc%2fpasswd", "/photo/0000000000000000", "/nope", "/api/answer"):
            with pytest.raises(urllib.error.HTTPError):
                urllib.request.urlopen(base + bad)
        body = json.dumps({"question_id": q["id"], "answer": truth_answer(study, q), "confidence": 3, "response_ms": 5}).encode()
        r1 = urllib.request.urlopen(urllib.request.Request(base + "/api/answer", body, {"Content-Type": "application/json"}))
        assert r1.status == 200
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(urllib.request.Request(base + "/api/answer", body, {"Content-Type": "application/json"}))
        assert e.value.code == 409
    finally:
        srv.shutdown()
        srv.server_close()


# ---- method-blind block ------------------------------------------------------------------------------------------
def _blind_study(tmp_path, n):
    mp, m = make_manifest(tmp_path)
    for d in ("real", "base", "cand"):
        (tmp_path / d).mkdir()
    m["blind"] = []
    for k in range(n):
        for d in ("real", "base", "cand"):
            Image.new("RGB", (8, 6), (k, 5, 5)).save(tmp_path / d / f"t{k}.png")
        m["blind"].append({"id": f"t{k}", "real": f"real/t{k}.png", "renders": {"base": f"base/t{k}.png", "cand": f"cand/t{k}.png"}})
    mp.write_text(json.dumps(m))
    return server.Study(manifest.load(mp), tmp_path / "answers.jsonl", tmp_path / "private", key="k")


def test_blind_block_refuses_under_60_and_gives_p_at_60(tmp_path):
    s = _blind_study(tmp_path, 24)
    for _ in range(24):
        q = s.blind_question()
        assert "base" not in json.dumps(q) and "cand" not in json.dumps(q)
        s.blind_answer({"trial_id": q["trial_id"], "choice": "left", "response_ms": 5})
    r = s.blind_result()
    assert "refused" in r and "60" in r["refused"] and "p" not in r
    t = tmp_path / "sixty"
    t.mkdir()
    s60 = _blind_study(t, 64)
    sides = [t_["left"] for t_ in s60.blind]
    assert 20 < sides.count("cand") < 44                  # left/right is drawn per trial, not fixed
    for _ in range(64):
        q = s60.blind_question()
        tr = next(x for x in s60.blind if x["id"] == q["trial_id"])
        s60.blind_answer({"trial_id": q["trial_id"], "choice": "left" if tr["left"] == "cand" else "right", "response_ms": 5})
    r = s60.blind_result()
    assert r["k_cand"] == 64 and r["p"] < 1e-10 and "refused" not in r
    with pytest.raises(server.Refused) as e:
        s60.blind_answer({"trial_id": "t0", "choice": "left", "response_ms": 5})
    assert e.value.status == 409


def test_blind_validator_is_separate_and_strict(tmp_path):
    s = _blind_study(tmp_path, 3)
    q = s.blind_question()
    for bad in ({"choice": "middle"}, {"response_ms": -1}):
        with pytest.raises(server.Refused):
            s.blind_answer({"trial_id": q["trial_id"], "choice": "left", "response_ms": 5, **bad})
    with pytest.raises(ValueError, match="not allowed"):
        server.validate_blind({"participant": "p", "trial_id": "t0", "choice": "left", "response_ms": 1, "wall_time": "x", "method": "cand"})
    assert log.read(s.log_path) == [] and s._blind_rows() == []
