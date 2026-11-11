"""Analysis of the user test. The place is the unit. Pure functions; known-answer tests in tests/."""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations, islice
from math import comb

import numpy as np
from scipy import stats  # binomtest

from .design import MIN_PER_ARM, min_two_sided_p
from .questions import ground_basis

MAX_RELABELINGS = 1_000_000
BLIND_MIN_TRIALS = 60
CONFIDENT = 4


def angle_error(answer_deg, truth_deg):
    """Absolute angle between two directions in degrees, 0..180, with wrap-around (170 vs -170 -> 20)."""
    d = np.abs((np.asarray(answer_deg, float) - np.asarray(truth_deg, float) + 180.0) % 360.0 - 180.0)
    return float(d) if d.ndim == 0 else d


def place_score(pointing_rows) -> float:
    """Mean pointing error over one place's pointing rows (each has answer and truth)."""
    errs = [angle_error(r["answer"], r["truth"]) for r in pointing_rows]
    if not errs:
        raise ValueError("no pointing answers for this place")
    return float(np.mean(errs))


def map_error(placed_xy, true_xyz, up) -> float:
    """Best-fit rotation + uniform scale + shift (NO mirror) of the placed points onto the true points
    in the ground plane; residual RMS divided by the RMS spread of the true points about their centre."""
    p = np.asarray(placed_xy, float)
    t3 = np.asarray(true_xyz, float)
    up = np.asarray(up, float) / np.linalg.norm(up)
    e1, e2 = ground_basis(up)
    t = np.stack([t3 @ e1, t3 @ e2], 1)
    if p.shape != t.shape or len(p) < 3:
        raise ValueError("need the same number (>= 3) of placed and true points")
    pc, tc = p - p.mean(0), t - t.mean(0)
    spread = np.sqrt((tc ** 2).sum(1).mean())
    if spread == 0 or (pc ** 2).sum() == 0:
        raise ValueError("degenerate points")
    u, s, vt = np.linalg.svd(pc.T @ tc)
    d = np.sign(np.linalg.det(u @ vt)) or 1.0
    r = u @ np.diag([1.0, d]) @ vt          # proper rotation only
    scale = (s * np.array([1.0, d])).sum() / (pc ** 2).sum()
    resid = tc - scale * pc @ r
    return float(np.sqrt((resid ** 2).sum(1).mean()) / spread)


def randomisation_test(a, b) -> dict:
    """Exact two-sided test on the difference of means over ALL relabelings of the pooled places."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 1 or len(b) < 1 or not np.isfinite(np.r_[a, b]).all():
        raise ValueError("need finite values in both groups")
    n_rel = comb(len(a) + len(b), len(a))
    if n_rel > MAX_RELABELINGS:
        raise ValueError(f"{n_rel} relabelings is above {MAX_RELABELINGS}")
    # Own enumeration, not scipy.permutation_test: scipy's two-sided p is 2*min(one-sided), which differs from
    # "share of relabelings with |difference| >= observed" when the groups have unequal sizes.
    pool = np.r_[a, b]
    n, tot = len(pool), len(a)
    obs = abs(a.mean() - b.mean())
    hit = 0
    it = combinations(range(n), tot)
    while True:
        chunk = np.array(list(islice(it, 100_000)), dtype=np.intp)
        if chunk.size == 0:
            break
        sa = pool[chunk].sum(1)
        diff = np.abs(sa / tot - (pool.sum() - sa) / (n - tot))
        hit += int((diff >= obs - 1e-12).sum())
    p = hit / n_rel
    return {"p": p, "diff": float(a.mean() - b.mean()), "n_relabelings": n_rel}


def effect_interval(a, b, seed, n=10000, level=0.95):
    """mean(a) - mean(b) with a percentile bootstrap over places inside each arm. With 4 places per arm
    this interval is crude (4 values resampled with replacement): read it as a rough width, not a bound."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    rng = np.random.default_rng(seed)
    ia = rng.integers(0, len(a), (n, len(a)))
    ib = rng.integers(0, len(b), (n, len(b)))
    d = a[ia].mean(1) - b[ib].mean(1)
    lo, hi = np.percentile(d, [(1 - level) / 2 * 100, (1 + level) / 2 * 100])
    return float(a.mean() - b.mean()), float(lo), float(hi)


def blind_block(k: int, n: int) -> dict:
    if n < BLIND_MIN_TRIALS:
        raise ValueError(f"{n} trials; the method-blind block needs at least {BLIND_MIN_TRIALS}")
    return {"k": k, "n": n, "p": float(stats.binomtest(k, n, 0.5).pvalue)}


def recognition_scores(rows) -> dict:
    """rows: recognition answers with truth {"answer","category"}. Per category: n, cannot_tell share,
    and filmed -> accuracy; never_filmed -> confident_wrong (answered no, confidence >= 4);
    other -> confident_wrong (answered yes, confidence >= 4)."""
    by = defaultdict(list)
    for r in rows:
        by[r["truth"]["category"]].append(r)
    out = {}
    for cat, rs in by.items():
        n = len(rs)
        o = {"n": n, "cannot_tell": sum(r["answer"] == "cannot tell" for r in rs) / n}
        if cat == "filmed":
            o["accuracy"] = sum(r["answer"] == "yes" for r in rs) / n
        else:
            wrong = "no" if cat == "never_filmed" else "yes"
            o["confident_wrong"] = sum(r["answer"] == wrong and r["confidence"] >= CONFIDENT for r in rs) / n
        out[cat] = o
    return out


def _by_place(rows, kind):
    d = defaultdict(list)
    for r in rows:
        if r["kind"] == kind:
            d[r["place"]].append(r)
    return d


def analyse(log_rows, design) -> dict:
    """log_rows: answers with `truth` joined in (log.join_truth). design: rows of design.assign (the arm of a
    place comes from here, not from the log). One participant per call."""
    rows = list(log_rows)
    parts = {r["participant"] for r in rows}
    if len(parts) > 1:
        raise ValueError(f"analyse one participant at a time; found {sorted(parts)}")
    arm_of = {d["place"]: d["arm"] for d in design}
    arms = sorted(set(arm_of.values()))
    pts = _by_place(rows, "pointing")
    score = {p: place_score(rs) for p, rs in pts.items() if p in arm_of}
    per_arm = {a: [score[p] for p in sorted(score) if arm_of[p] == a] for a in arms}

    def compare(x, y, seed):
        a, b = per_arm.get(x, []), per_arm.get(y, [])
        o = {"arms": f"{x} against {y}", "n_" + x: len(a), "n_" + y: len(b)}
        if min(len(a), len(b)) < MIN_PER_ARM:
            return {**o, "status": "not testable", "reason": f"fewer than {MIN_PER_ARM} places in an arm"}
        t = randomisation_test(a, b)
        eff, lo, hi = effect_interval(a, b, seed)
        return {**o, "status": "ok", "p": t["p"], "min_possible_p": min_two_sided_p(len(a), len(b)),
                "effect_deg": eff, "interval95_deg": [lo, hi], "n_relabelings": t["n_relabelings"],
                "note": "interval is crude with this few places"}

    primary = compare("A", "V", 0)
    sec = {}
    for i, x in enumerate(arms):
        for y in arms[i + 1:]:
            if {x, y} != {"A", "V"}:
                sec[f"{x} against {y}"] = {**compare(x, y, 1), "label": "secondary, not corrected"}
    out = {"primary": primary, "secondary": sec, "pointing_by_arm": per_arm}
    out["sentence"] = (f"for this person, on these places, pointing error changed by {primary['effect_deg']:.1f} degrees"
                       if primary["status"] == "ok" else None)
    mp = _by_place(rows, "map")
    mapres = defaultdict(list)
    for p, rs in mp.items():
        if p in arm_of:
            mapres[arm_of[p]] += [map_error(r["answer"], r["truth"]["xyz"], r["truth"]["up"]) for r in rs]
    out["map_error_by_arm"] = {a: float(np.mean(v)) for a, v in mapres.items()}
    dist = defaultdict(list)
    for p, rs in _by_place(rows, "distance").items():
        if p in arm_of:
            dist[arm_of[p]] += [r["answer"] == r["truth"] for r in rs]
    out["distance_accuracy_by_arm"] = {a: float(np.mean(v)) for a, v in dist.items()}
    rec = [r for r in rows if r["kind"] == "recognition"]
    out["recognition"] = recognition_scores(rec) if rec else {}
    return out
