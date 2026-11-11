"""Step 46: seen-before, partly seen / problem lines, opinion items, ranking, sitting lock, pre-check, analysis variants.
CPU only; no browser. Each test tries the WRONG thing and expects a refusal."""
import hashlib
import json
import re
from pathlib import Path

import numpy as np
import pytest

from afterframe.study import analysis, log, manifest, precheck, server
from tests.test_study_server import Clock, answer_next, finish_items, make_manifest, run_everything

ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "runs" / "study" / "demo"


def mk(tmp_path, clock=None, sittings=None, mutate=None, **kw):
    mp, m = make_manifest(tmp_path)
    if sittings is not None:
        m["sittings"] = sittings
    if mutate:
        mutate(m)
    mp.write_text(json.dumps(m))
    clock = clock or Clock()
    st = server.Study(manifest.load(mp), tmp_path / "answers.jsonl", tmp_path / "private", demo=True, key="k1", clock=clock, **kw)
    return st, clock, mp


def reopen(tmp_path, mp, clock):
    return server.Study(manifest.load(mp), tmp_path / "answers.jsonl", tmp_path / "private", demo=True, key="k1", clock=clock)


def answer_place(st):
    while st.state().get("phase") in ("explore", "questions"):
        answer_next(st)


def item_rows(st):
    return log.read_items(st.items_path)


def refused(fn, *a, code=None):
    with pytest.raises(server.Refused) as e:
        fn(*a)
    if code:
        assert e.value.status == code, (e.value.status, e.value.msg if hasattr(e.value, "msg") else e.value)
    return e.value


# ---- A: seen before ------------------------------------------------------------------------------------------
def test_seen_before_only_after_last_question_once_and_reload(tmp_path):
    st, clock, mp = mk(tmp_path)
    first = st.state()["place"]
    refused(st.item, code=404)                                         # no item while questions are due
    bogus = st.photo_id("i", first, "seen")
    refused(st.item_answer, {"id": bogus, "answer": "no"}, code=400)  # K3: before the last question
    qs = st.state()["question_total"]
    for _ in range(qs - 1):
        answer_next(st)
    refused(st.item_answer, {"id": bogus, "answer": "no"}, code=400)  # still one question left
    answer_next(st)
    it = st.item()["item"]
    assert it["kind"] == "seen_before" and it["choices"] == ["yes", "no"]
    refused(st.item_answer, {"id": it["id"], "answer": "maybe"}, code=400)
    refused(st.question, code=400)                                     # next place is not served before the item
    st2 = reopen(tmp_path, mp, clock)                                  # reload: the same item again, nothing stored
    assert st2.item()["item"]["id"] == it["id"] and not item_rows(st2)
    st2.item_answer({"id": it["id"], "answer": "yes"})
    refused(st2.item_answer, {"id": it["id"], "answer": "no"}, code=409)
    assert [(i["type"], i["answer"]) for i in item_rows(st2)] == [("seen_before", "yes")]


def test_opinions_follow_seen_before_then_next_place(tmp_path):
    st, clock, mp = mk(tmp_path)
    p1 = st.state()["place"]
    answer_place(st)
    it = st.item()["item"]
    st.item_answer({"id": it["id"], "answer": "no"})
    for n in (1, 2, 3):
        it = st.item()["item"]
        assert it["kind"] == "opinion" and it["index"] == n and it["prompt"] == server.OPINION_STATEMENTS[n - 1]
        refused(st.question, code=400)
        refused(st.item_answer, {"id": it["id"], "value": 8}, code=400)
        refused(st.item_answer, {"id": it["id"], "value": True}, code=400)
        st.item_answer({"id": it["id"], "value": n + 3})
        refused(st.item_answer, {"id": it["id"], "value": 1}, code=409)
    assert st.state()["place"] != p1 and st.state()["phase"] == "explore"
    assert [i["value"] for i in item_rows(st) if i["type"] == "opinion"] == [4, 5, 6]


def test_wording_is_one_constant():
    assert server.OPINION_STATEMENTS == (
        "It felt like being in the place, not like looking at pictures of it.",
        "I knew where things were around me.",
        "I felt I could have gone somewhere the footage itself did not go.")
    src = (ROOT / "study/web/app.js").read_text()
    assert "felt like being in the place" not in src            # the page carries no wording of its own


# ---- E: ranking -----------------------------------------------------------------------------------------------
def test_ranking_refused_before_last_place_stored_once_after(tmp_path):
    st, clock, mp = mk(tmp_path)
    ids = [st.photo_id("i", "-", "ranking")]
    refused(st.item_answer, {"id": ids[0], "order": ["A", "V"]}, code=400)      # K7: before the last place
    run_everything_but_ranking(st, clock)
    it = st.item()["item"]
    assert it["kind"] == "ranking" and sorted(a["arm"] for a in it["arms"]) == ["A", "V"]
    refused(st.item_answer, {"id": it["id"], "order": ["A"]}, code=400)
    refused(st.item_answer, {"id": it["id"], "order": ["A", "A"]}, code=400)
    st.item_answer({"id": it["id"], "order": ["V", "A"]})
    refused(st.item_answer, {"id": it["id"], "order": ["A", "V"]}, code=409)
    assert [i["order"] for i in item_rows(st) if i["type"] == "ranking"] == [["V", "A"]]
    assert st.state()["done"]


def run_everything_but_ranking(st, clock):
    while True:
        s = st.state()
        if s["done"] or s.get("phase") == "ranking":
            return
        if s.get("locked"):
            clock.next_day()
        elif s["phase"] in ("explore", "questions"):
            answer_next(st)
        else:
            it = st.item()["item"]
            st.item_answer({"id": it["id"], "answer": "no"} if it["kind"] == "seen_before" else {"id": it["id"], "value": 4})


# ---- D: the lock -----------------------------------------------------------------------------------------------
def test_lock_same_date_refused_next_date_served_resume_served(tmp_path):
    st, clock, mp = mk(tmp_path, sittings=4)               # 8 places, 2 sittings of 4
    seen_places = []
    for _ in range(4):
        seen_places.append(st.state()["place"])
        answer_place(st)
        finish_items(st)
    s = st.state()
    assert s["locked"] and s["phase"] == "locked"
    print("OWNER SEES:", s["message"])
    assert "later day" in s["message"] and "place" not in {k for k in s if k == "place"}
    refused(st.question, code=403)
    clock.t = clock.t.replace(hour=23, minute=59)            # still the same date
    assert st.state()["locked"]
    st1 = reopen(tmp_path, mp, clock)                        # restart on the same date: still locked
    assert st1.state()["locked"]
    clock.next_day()
    s = st.state()
    assert not s.get("locked") and s["sitting"] == 2 and s["phase"] == "explore"
    # a resumed sitting 1 on its own date: reset to a fresh run, stop half way through sitting 1, reopen the same day
    t2 = tmp_path / "second"
    t2.mkdir()
    st_b, clock_b, mp_b = mk(t2, sittings=4)
    answer_place(st_b)
    again = reopen(t2, mp_b, clock_b)
    assert again.state()["phase"] == "seen" and not again.state().get("locked")


def test_no_override_and_clock_only_in_constructor(tmp_path):
    import inspect
    sig = inspect.signature(server.Study.__init__)
    assert "clock" in sig.parameters
    src = Path(server.__file__).read_text() + Path(manifest.__file__).read_text()
    assert not re.search(r"override|skip_lock|no_lock|--now|--clock", src, re.I)
    st, clock, mp = mk(tmp_path, sittings=4)
    for _ in range(4):
        answer_place(st)
        finish_items(st)
    assert st.state()["locked"]
    # nothing a request can carry moves the clock or the lock
    refused(st.item_answer, {"id": "x", "now": "2030-01-01", "clock": 1}, code=400)
    assert st.state(fast=True)["locked"]
    ev = {"event": "ready", "place": "pl0", "now": "2030-01-01"}
    st.explore_event(ev)
    assert st.state()["locked"]
    h = server.make_handler(st)
    assert "clock" not in inspect.getsource(h) and "now" not in re.findall(r'"/api/[a-z_]+"', inspect.getsource(h))


def test_sittings_manifest_validation(tmp_path):
    for bad in ([["pl0"]], 3, 0, [[f"pl{i}" for i in range(7)]], [["pl0", "pl0"], [f"pl{i}" for i in range(1, 8)]], "x"):
        d = tmp_path / f"b{abs(hash(str(bad)))}"
        d.mkdir()
        mp, m = make_manifest(d)
        m["sittings"] = bad
        mp.write_text(json.dumps(m))
        with pytest.raises(ValueError, match="sittings"):
            manifest.load(mp)
    d = tmp_path / "ok"
    d.mkdir()
    mp, m = make_manifest(d)
    m["sittings"] = [[f"pl{i}" for i in range(4)], [f"pl{i}" for i in range(4, 8)]]
    mp.write_text(json.dumps(m))
    assert manifest.load(mp)["sittings"] == m["sittings"]


# ---- B: problem lines, partly seen, arm --------------------------------------------------------------------------
def test_problem_before_and_after_ready(tmp_path):
    st, clock, mp = mk(tmp_path)
    p = st.state()["place"]
    arm = st.state()["_arm"] if "_arm" in st.state() else next(d["arm"] for d in st.design if d["place"] == p)
    st.explore_info(p)
    st.explore_event({"event": "problem", "place": p, "arm": "V" if arm == "A" else "A", "reason": "no ready within 30 s"})
    st.explore_event({"event": "problem", "place": p, "reason": "again"})          # same attempt: no second line
    lines = [i for i in item_rows(st) if i["type"] == "problem"]
    assert len(lines) == 1 and lines[0]["arm"] == arm and lines[0]["partly_seen"] is False
    assert st.state()["phase"] == "explore" and st.state()["place"] == p            # still due, no answer recorded
    assert not log.read(st.log_path)
    st.explore_info(p)                                                              # re-offer: same arm
    st.explore_event({"event": "ready", "place": p})
    st.explore_event({"event": "problem", "place": p, "reason": "cannot play"})
    lines = [i for i in item_rows(st) if i["type"] == "problem"]
    assert len(lines) == 2 and lines[1]["partly_seen"] is True and lines[1]["arm"] == arm
    assert st.explore_info(p)["player"] == st.places[p]["explore"][arm]
    refused(st.explore_event, {"event": "problem", "place": "pl999"}, code=400)
    other = next(d["place"] for d in st.design if d["place"] != p)
    st.explore_event({"event": "problem", "place": other, "reason": "x"})         # not the due place: no problem line
    assert len([i for i in item_rows(st) if i["type"] == "problem"]) == 2


def test_nothing_to_show_stays_in_test(tmp_path):
    def mut(m):
        for p in m["places"]:
            p["nothing_to_show"] = ["A"]
            p["explore"].pop("A")
    st, clock, mp = mk(tmp_path, mutate=mut)
    a_place = next(d["place"] for d in st.design if d["arm"] == "A")
    while st.state()["place"] != a_place:
        answer_place(st)
        finish_items(st)
    s = st.state()
    assert s["phase"] == "questions" and s["nothing_to_show"]
    refused(st.explore_info, a_place, code=400)
    answer_place(st)
    assert log.read(st.log_path)[-1]["place"] == a_place


# ---- K4: leaks --------------------------------------------------------------------------------------------------
def test_item_and_lock_responses_carry_no_truth_no_place_name(tmp_path):
    st, clock, mp = mk(tmp_path, sittings=4)
    names = set(st.places) | {n for p in st.places.values() for n in []}
    seen = []
    for _ in range(4):
        answer_place(st)
        for _ in range(8):
            try:
                s = st.state()
                if s["phase"] not in ("seen", "opinion"):
                    break
                seen += [json.dumps(s), json.dumps(st.item())]
                finish_items(st)
            except server.Refused:
                break
    seen.append(json.dumps(st.state()))                                  # locked screen
    blob = "\n".join(seen).lower()
    assert "truth" not in blob and not re.search(r"\bpl\d\b", blob) and "img_" not in blob and "oth_" not in blob
    assert not re.search(r"never|filmed|other_place", blob.replace("never filmed", ""))
    assert not re.search(r"-?\d+\.\d{2,}", blob)                         # no pointing value


# ---- C: pre-check (browser replaced by a fake runner; the real browser run is in the report) ----------------
def _sha(tmp):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(tmp.glob("answers*"))}


def test_precheck_leaves_no_trace_and_fails_on_broken_place(tmp_path, capsys):
    st, clock, mp = mk(tmp_path)
    answer_next(st)                                                      # some real state to protect
    st.explore_event({"event": "ready", "place": st.state()["place"]})
    before = _sha(tmp_path)
    out = tmp_path / "pre.jsonl"
    ok = lambda base, places, tries: [{"id": p["id"], "arm": p["arm"], "try": t, "ms": 120, "state": "running"}
                                      for p in places for t in range(1, tries + 1)]
    assert precheck.run(mp, out, log_path=tmp_path / "answers.jsonl", runner=ok) == 0
    rows = [json.loads(x) for x in out.read_text().splitlines()]
    assert len(rows) == 8 * 3 and all(r["result"] == "pass" and r["ready_ms"] == 120 for r in rows)
    bad = lambda base, places, tries: [{"id": p["id"], "arm": p["arm"], "try": t, "ms": 35000 if p["id"] == "pl2" else 120, "state": "timeout" if p["id"] == "pl2" else "running"}
                                       for p in places for t in range(1, tries + 1)]
    assert precheck.run(mp, out, log_path=tmp_path / "answers.jsonl", runner=bad) == 1
    rows = [json.loads(x) for x in out.read_text().splitlines()]
    assert [r["id"] for r in rows if r["result"] == "fail"] == ["pl2"] * 3
    assert _sha(tmp_path) == before
    text = capsys.readouterr().out
    assert "truth" not in text and "/" not in text.replace("30 s", "")
    assert reopen(tmp_path, mp, clock).state()["place"] == st.state()["place"]


def test_precheck_reports_nothing_to_show(tmp_path, capsys):
    def mut(m):
        m["places"][0]["nothing_to_show"] = ["V", "A"]
        m["places"][0]["explore"] = {}
    st, clock, mp = mk(tmp_path, mutate=mut)
    ok = lambda base, places, tries: [{"id": p["id"], "arm": p["arm"], "try": t, "ms": 5, "state": "running"}
                                      for p in places for t in range(1, tries + 1)]
    assert precheck.run(mp, tmp_path / "pre.jsonl", log_path=tmp_path / "answers.jsonl", runner=ok) == 0
    assert "nothing to show (stays in the test)" in capsys.readouterr().out


# ---- F: analysis, twice --------------------------------------------------------------------------------------------
def effect_log(des, rows_truth):
    rng = np.random.default_rng(11)
    arm = {d["place"]: d["arm"] for d in des}
    out = []
    for r in rows_truth:
        r = dict(r)
        if r["kind"] == "pointing":
            mag = rng.uniform(15, 25) if arm[r["place"]] == "A" else rng.uniform(40, 50)
            a = r["truth"] + mag * rng.choice([-1, 1])
            a = (a + 180) % 360 - 180
            r["answer"] = 180.0 if a == -180 else a
        out.append(r)
    return out


def synthetic(n_per_arm=4):
    des = [{"place": f"p{i}", "arm": "A" if i < n_per_arm else "V", "sitting": 1} for i in range(2 * n_per_arm)]
    rows = []
    for d in des:
        for k in range(3):
            err = 10 + (0 if d["arm"] == "A" else 20) + k
            rows.append({"participant": "t", "place": d["place"], "kind": "pointing", "answer": err, "truth": 0.0,
                         "question_id": f"{d['place']}_{k}", "arm": d["arm"]})
    return des, rows


def test_variants_flag_removes_places_and_untestable_arm():
    des, rows = synthetic()
    it = lambda p, a: {"type": "seen_before", "place": p, "arm": "A", "answer": a, "participant": "t", "sitting": 1, "wall_time": "x"}
    res = analysis.analyse(rows, des, [it("p0", "no")])
    assert res["variants"]["all places"]["primary"]["status"] == "ok"
    res = analysis.analyse(rows, des, [it("p0", "yes")])
    assert res["variants"]["all places"]["primary"] == res["primary"]
    w = res["variants"]["without flagged places"]["primary"]
    assert w["status"] == "not testable" and "p" not in w and w["n_A"] == 3
    res = analysis.analyse(rows, des, [{"type": "problem", "place": "p5", "arm": "V", "sitting": 1, "reason": "x", "partly_seen": True, "wall_time": "x"}])
    assert res["flagged_places"]["partly_seen"] == ["p5"] and res["problem_lines_by_arm"] == {"A": 0, "V": 1}
    assert res["variants"]["without flagged places"]["primary"]["status"] == "not testable"


def test_opinion_block_is_separate_and_testless():
    des, rows = synthetic()
    its = [{"type": "opinion", "place": "p0", "arm": "A", "sitting": 1, "item": 1, "value": 6, "participant": "t", "wall_time": "x"},
           {"type": "ranking", "participant": "t", "order": ["A", "V"], "wall_time": "x"}]
    res = analysis.analyse(rows, des, its)
    o = res["opinion"]
    assert o["heading"] == "Opinion — not accuracy" and o["ranking_best_first"] == ["A", "V"]
    assert not any(k in json.dumps(res["variants"]) for k in ("opinion", "ranking", "presence"))
    assert "p-value" not in json.dumps(o) and '"p"' not in json.dumps(o)
    txt = analysis.report_text(res)
    assert txt.index("Opinion — not accuracy") > txt.index("== Accuracy, without flagged places ==")


@pytest.mark.skipif(not (DEMO / "manifest.json").exists(), reason="step 24 demo data absent")
def test_k1_k2_demo_effect_participant(tmp_path):
    """K1: the step-24 'effect' participant, no flags: p = 2/70, effect -24.89 in both variants. K2: one A place flagged."""
    mp = DEMO / "manifest.json"
    clock = Clock()
    st = server.Study(manifest.load(mp), tmp_path / "a.jsonl", tmp_path / "priv", demo=True, key="k", clock=clock)
    T = {q["id"]: q for qs in st.q.values() for q in qs["questions"]}
    rng = np.random.default_rng(11)
    arm = {d["place"]: d["arm"] for d in st.design}
    layout = _layout()
    while True:
        s = st.state()
        if s["done"]:
            break
        if s.get("locked"):
            clock.next_day(); continue
        if s["phase"] in ("explore", "questions"):
            qq = st.question()["question"]
            q = T[qq["id"]]
            k = q["kind"]
            if k == "pointing":
                a = q["truth"]
                mag = rng.uniform(15, 25) if arm[q["place"]] == "A" else rng.uniform(40, 50)
                a = a + mag * rng.choice([-1, 1])
                a = (a + 180) % 360 - 180
                a = 180.0 if a == -180 else a
            elif k == "map":
                a = layout(q)
            elif k == "distance":
                a = qq["shown"][1 + (0 if q["truth"] == q["shown"][1] else 1)]
            else:
                a = q["truth"]["answer"]
            st.answer({"question_id": qq["id"], "answer": a, "confidence": 4, "response_ms": 1000})
        else:
            finish_items(st, seen="no")
    rows = log.join_truth(log.read(st.log_path), [q for qs in st.q.values() for q in qs["questions"]])
    res = analysis.analyse(rows, st.design, log.read_items(st.items_path))
    for v in ("all places", "without flagged places"):
        p = res["variants"][v]["primary"]
        assert p["status"] == "ok" and abs(p["p"] - 2 / 70) < 1e-9 and round(p["effect_deg"], 2) == -24.89, (v, p)
    a_place = next(d["place"] for d in st.design if d["arm"] == "A")
    its = log.read_items(st.items_path)
    for i in its:
        if i["type"] == "seen_before" and i["place"] == a_place:
            i["answer"] = "yes"
    res2 = analysis.analyse(rows, st.design, its)
    assert res2["variants"]["all places"]["primary"] == res["variants"]["all places"]["primary"]
    w = res2["variants"]["without flagged places"]["primary"]
    assert w["status"] == "not testable" and w["n_A"] == 3 and "p" not in w


def _layout():
    from afterframe.study import questions

    def layout(q, rot_deg=-20.0):
        t = q["truth"]
        e1, e2 = questions.ground_basis(np.array(t["up"]))
        xyz = np.array(t["xyz"])
        g = np.stack([xyz @ e1, xyz @ e2], 1)
        g = g - g.mean(0)
        g = g / np.abs(g).max() * 0.35
        a = np.radians(rot_deg)
        r = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        return (g @ r.T + 0.5).tolist()
    return layout
