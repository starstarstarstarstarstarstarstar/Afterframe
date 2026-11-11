from itertools import combinations
from math import comb

import numpy as np
import pytest

from afterframe.study import analysis as A
from afterframe.study import log as L
from afterframe.study.design import assign, min_two_sided_p


def test_angle_error_wraps():
    assert A.angle_error(170, -170) == pytest.approx(20)
    assert A.angle_error(0, 180) == pytest.approx(180)
    assert A.angle_error(-90, 90) == pytest.approx(180)
    assert A.angle_error(10, 10) == 0
    rows = [{"answer": 10, "truth": 0}, {"answer": 175, "truth": -175}]
    assert A.place_score(rows) == pytest.approx(10)


UP = np.array([0, 0.0, 1.0])


def test_map_error_known_answers():
    rng = np.random.default_rng(0)
    t = np.c_[rng.uniform(-5, 5, (7, 2)), rng.uniform(0, 1, 7)]  # z is up
    from afterframe.study.questions import ground_basis
    e1, e2 = ground_basis(UP)
    t2 = np.c_[t @ e1, t @ e2]
    th = 1.1
    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
    assert A.map_error(2.5 * t2 @ R.T + [3, -4], t, UP) < 1e-9
    mir = t2 * [1, -1]
    assert A.map_error(mir, t, UP) > 0.2                       # control: a mirror is a wrong map
    errs = []
    for s in range(30):
        big = rng.uniform(-5, 5, (40, 3)) * [1, 1, 0]
        b2 = np.c_[big @ e1, big @ e2]
        errs.append(A.map_error(b2[rng.permutation(40)], big, UP))
    assert 0.85 < np.mean(errs) < 1.05                          # random order: near 1


def enum_p(a, b):  # independent enumeration over all relabelings
    pool = np.r_[a, b]
    n = len(a)
    obs = abs(np.mean(a) - np.mean(b))
    hit = tot = 0
    for idx in combinations(range(len(pool)), n):
        m = np.zeros(len(pool), bool)
        m[list(idx)] = True
        d = abs(pool[m].mean() - pool[~m].mean())
        hit += d >= obs - 1e-12
        tot += 1
    return hit / tot


def test_randomisation_test_known_and_enumeration():
    assert A.randomisation_test([1, 2, 3, 4], [5, 6, 7, 8])["p"] == pytest.approx(2 / 70, abs=1e-12)
    assert A.randomisation_test([1, 2, 3, 4], [1, 2, 3, 4])["p"] == pytest.approx(1.0, abs=1e-12)
    rng = np.random.default_rng(1)
    for _ in range(20):
        a, b = rng.normal(size=int(rng.integers(3, 6))), rng.normal(size=int(rng.integers(3, 6)))
        assert A.randomisation_test(a, b)["p"] == pytest.approx(enum_p(a, b), abs=1e-12)
    with pytest.raises(ValueError, match="relabelings"):
        A.randomisation_test(np.arange(20.0), np.arange(20.0) + 1)


def test_blind_block_and_interval():
    with pytest.raises(ValueError, match="60"):
        A.blind_block(40, 59)
    assert A.blind_block(30, 60)["p"] == pytest.approx(1.0)
    assert A.blind_block(45, 60)["p"] < 0.01
    eff, lo, hi = A.effect_interval([1, 2, 3, 4], [11, 12, 13, 14], seed=0)
    assert eff == -10 and lo < eff < hi and hi < 0


def test_recognition_scores():
    def r(cat, ans, conf):
        return {"truth": {"category": cat, "answer": "x"}, "answer": ans, "confidence": conf}
    s = A.recognition_scores([r("filmed", "yes", 5), r("filmed", "cannot tell", 1),
                              r("never_filmed", "no", 5), r("never_filmed", "no", 2), r("never_filmed", "yes", 5),
                              r("other", "yes", 4), r("other", "no", 5)])
    assert s["filmed"]["accuracy"] == 0.5 and s["filmed"]["cannot_tell"] == 0.5
    assert s["never_filmed"]["confident_wrong"] == pytest.approx(1 / 3)
    assert s["other"]["confident_wrong"] == 0.5


# ---- simulated participant: the instrument must be able to say no ----
PLACES = [f"p{i:02d}" for i in range(16)]


def sim_rows(design, means, seed, place_sd=8.0):
    rng = np.random.default_rng(seed)
    rows = []
    for d in design:
        base = means[d["arm"]] + rng.normal(0, place_sd if place_sd else 0)
        for k in range(4):
            err = max(0.0, rng.normal(base, 5))
            truth = float(rng.uniform(-180, 180))
            ans = truth + rng.choice([-1, 1]) * err
            rows.append({"participant": "s", "place": d["place"], "arm": d["arm"], "kind": "pointing",
                         "answer": ans, "truth": truth, "confidence": 3})
    return rows


def share_sig(means, shuffle=False, place_sd=8.0, n=300):
    hits, exact = 0, 0
    for s in range(n):
        design = assign(PLACES, seed=s)
        rows = sim_rows(design, means, s, place_sd)
        if shuffle:
            arms = [d["arm"] for d in design]
            np.random.default_rng(10_000 + s).shuffle(arms)
            design = [dict(d, arm=a) for d, a in zip(design, arms)]
        p = A.analyse(rows, design)["primary"]["p"]
        hits += p <= 0.05
        exact += abs(p - 2 / 70) < 1e-12
    return hits / n, exact / n


def test_control_no_arm_effect_stays_quiet():
    share, _ = share_sig({"V": 35, "P": 35, "X": 35, "A": 35})
    assert share <= 0.07, share


def test_large_effect_is_found():
    share, exact = share_sig({"V": 45, "P": 30, "X": 40, "A": 20}, place_sd=0)
    assert exact >= 0.95, exact


def test_control_shuffled_labels_lose_the_effect():
    share, _ = share_sig({"V": 45, "P": 30, "X": 40, "A": 20}, shuffle=True, place_sd=0)
    assert share <= 0.07, share


def test_analyse_not_testable_and_sentence():
    des = assign(PLACES, seed=0)
    rows = sim_rows(des, {"V": 45, "P": 30, "X": 40, "A": 20}, 0, 0)
    out = A.analyse(rows, des)
    assert out["primary"]["status"] == "ok" and out["sentence"].startswith(
        "for this person, on these places, pointing error changed by ")
    assert all(v["label"] == "secondary, not corrected" for v in out["secondary"].values())
    few = [r for r in rows if r["place"] not in {d["place"] for d in des if d["arm"] == "A"}][:]
    few += [r for r in rows if r["place"] in [d["place"] for d in des if d["arm"] == "A"][:3]]
    out2 = A.analyse(few, des)
    assert out2["primary"]["status"] == "not testable" and "p" not in out2["primary"] and out2["sentence"] is None


# ---- log ----
def good():
    return {"participant": "s1", "place": "p", "arm": "A", "sitting": 1, "question_id": "p:pointing:0",
            "kind": "pointing", "answer": 12.5, "confidence": 3, "response_ms": 4000, "wall_time": "2026-11-12T10:00:00"}


def test_log_validate_and_join(tmp_path):
    L.validate(good())
    for f in L.FIELDS:
        r = good()
        del r[f]
        with pytest.raises(ValueError, match=f):
            L.validate(r)
    for f, v in [("confidence", 6), ("confidence", 0), ("arm", "Z"), ("response_ms", -1), ("sitting", 0)]:
        with pytest.raises(ValueError, match=f):
            L.validate({**good(), f: v})
    with pytest.raises(ValueError, match="truth"):
        L.validate({**good(), "truth": 1})
    path = tmp_path / "a.jsonl"
    L.append(path, good())
    rows = L.read(path)
    assert "truth" not in path.read_text()
    j = L.join_truth(rows, [{"id": "p:pointing:0", "kind": "pointing", "truth": 7.0}])
    assert j[0]["truth"] == 7.0 and "truth" not in rows[0]
    with pytest.raises(ValueError, match="question_id"):
        L.join_truth(rows, [])
