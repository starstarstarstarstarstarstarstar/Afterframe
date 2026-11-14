"""Primary verdict on hold-out folds: the driver of .pq/pq-20261113-rvv/steps/VERDICT_RULE.md (addendum 1 to JUDGE_BRIEF.md).

Reads ROOT/<fold>/score/scores.json + views.json as `holdout score` writes them, recomputes no mask and no score, and calls
`bootstrap.verdict` unchanged. The rule, in short (numbers = the rule file's "Definitions"):
 1 variant `refined` decides (raw and colour printed beside) · 2 primary = PSNR on mask `primary` of OFF-PATH views that count in
 it; guard = PSNR on `band0` of ON-PATH views that count in it; LPIPS on `primary` of the off-path views; gap views enter no label
 · 3 seed mean per view (primary fold: equal seed sets; confirmation folds: seed 0) · 4 d = cand - base on identical view sets
 (else refused) · 5 gain = mean d; moving-block bootstrap over the views' time blocks (`block` of views.json): draw as many blocks
 as there are, with replacement, statistic = mean of d over every view of the drawn blocks, 10,000 draws, seed 0, 95 % percentile
 · 6 BootResult(n_scenes = n blocks) · 7 guard bootstrap per fold, the LOWEST mean goes to the verdict · 8 LPIPS diff on the
 primary fold · 9 sigma = sqrt(mean of the seed variances of every arm with seeds 0, 1, 2) · 10 label = bootstrap.verdict, then
 the fold-sign step · 12 BETTER / SAME / WORSE for `rvv compare --primary-verdict`.

Arm and seed of a label come from `rvv.load_rows` (NAME@sK, else the run's recorded seed, else 0); controls from
`rvv.control_reason`. Exit 0 for every label (also "no verdict (...)"); exit 2 with a first line "REFUSED: ..." and nothing
written for a control arm, differing view sets, or inputs that disagree with each other."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from afterframe.eval import bootstrap as B
from afterframe.eval.curves import PRIMARY

GUARD = "band0"                       # observed, novelty < 5 deg (curves.BAND_KEYS[0])
HEADLINE = "refined"                  # docs/PREREG.md: the headline variant
VARIANTS = (HEADLINE, "raw", "colour")
NOISE_SEEDS = (0, 1, 2)
CONFIRM_SEED = 0
TAG = "one room: descriptive"


class Refused(Exception):
    """Exit 2, nothing written."""


class NoVerdict(Exception):
    """The label becomes "no verdict (<reason>)", exit 0."""


def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------------------------------------ pure statistics
def block_bootstrap(diff, blocks, n: int = 10000, seed: int = 0) -> B.BootResult:
    """Rule 5: paired moving-block bootstrap. Draw as many blocks as there are (with replacement); statistic = mean of d over
    every view of the drawn blocks; 95 % percentile interval (bootstrap.CI_LEVEL). n_scenes = number of distinct blocks."""
    d = np.asarray(diff, float)
    b = [str(x) for x in blocks]
    if d.ndim != 1 or len(d) == 0 or len(b) != len(d):
        raise ValueError("diff and blocks must be equal-length, 1-D, non-empty")
    if not np.isfinite(d).all():
        raise ValueError("non-finite difference")
    if n < 1:
        raise ValueError("need at least one resample")
    ids = sorted(set(b))
    pos = {k: i for i, k in enumerate(ids)}
    k = np.array([pos[x] for x in b])
    sums = np.bincount(k, weights=d, minlength=len(ids))
    cnt = np.bincount(k, minlength=len(ids)).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ids), size=(n, len(ids)))
    stats = sums[idx].sum(1) / cnt[idx].sum(1)
    a = (1 - B.CI_LEVEL) / 2 * 100
    lo, hi = np.percentile(stats, [a, 100 - a])
    return B.BootResult(float(d.mean()), float(lo), float(hi), len(ids), len(ids) < B.MIN_SCENES)


def seed_sigma(per_arm: dict):
    """Rule 9: per_arm = {arm: [scene value of seed 0, 1, 2] or None}. -> (sigma or None, {arm: sd}). An arm without three
    values contributes nothing; sigma = sqrt(mean of the contributing arms' sd^2) (= sqrt((sd_c^2 + sd_b^2) / 2) for two)."""
    sds = {a: B.seed_noise(v) for a, v in per_arm.items() if v is not None and len(v) == len(NOISE_SEEDS)}
    if not sds:
        return None, {}
    return float(math.sqrt(sum(s * s for s in sds.values()) / len(sds))), sds


def label_step(l0: dict, fold_gains: dict) -> str:
    """Rule 10: L0 = bootstrap.verdict(...). If L0 is row 2 and a confirmation fold's seed-0 gain is not > 0 (None = cannot be
    computed), the label is "mixed (fold sign: <folds>)", keeping the "underpowered: " prefix. Otherwise L0's label."""
    if l0["row"] != 2:
        return l0["verdict"]
    bad = [f for f, g in fold_gains.items() if g is None or not (g > 0)]
    if not bad:
        return l0["verdict"]
    lab = f"mixed (fold sign: {', '.join(bad)})"
    return ("underpowered: " + lab) if l0["underpowered"] else lab


def rvv_primary(label: str) -> str:
    """Rule 12: the value for `rvv compare --primary-verdict`."""
    if label in ("better", "underpowered: candidate ahead"):
        return "BETTER"
    if label in ("worse", "underpowered: worse"):
        return "WORSE"
    return "SAME"


# ------------------------------------------------------------------------------------------------ inputs
def parse_spec(spec: str):
    """'NAME' -> (NAME, None) = every seed; 'NAME@sK' -> (NAME, K)."""
    spec = str(spec).strip()
    if not spec:
        raise Refused("an empty arm name")
    if "@s" in spec:
        arm, s = spec.rsplit("@s", 1)
        if not s.isdigit() or not arm:
            raise Refused(f"arm {spec!r}: the seed suffix is '@s<integer>'")
        return arm, int(s)
    return spec, None


def split_label(label: str, meta_arms: dict, row=None):
    """(arm, seed) of a label exactly as rvv.load_rows reads it (cross-checked against load_rows in load_fold)."""
    arm, suffix = label, None
    if "@s" in label:
        arm, s = label.rsplit("@s", 1)
        if not s.isdigit():
            raise Refused(f"arm label {label!r}: the seed suffix is '@s<integer>'")
        suffix = int(s)
    if row is not None and "seed" in row:
        return arm, int(row["seed"])
    rec = (meta_arms.get(label) or {}).get("seed")
    return arm, suffix if suffix is not None else (int(rec) if rec is not None else 0)


def load_fold(root, fold):
    """One fold's two files, or None when either is absent."""
    from afterframe.eval import rvv
    from afterframe.eval.holdout import read_views
    sp = Path(root) / fold / "score" / "scores.json"
    vp = Path(root) / fold / "score" / "views.json"
    if not (sp.is_file() and vp.is_file()):
        return None
    scores, vdoc = json.loads(sp.read_text()), json.loads(vp.read_text())
    try:
        rows, info, _ = rvv.load_rows([str(vp)])
        raw = read_views(vp)
    except ValueError as e:
        raise Refused(f"{vp}: {e}") from None
    if not isinstance(vdoc, dict) or not isinstance(scores, dict) or "images" not in scores:
        raise Refused(f"fold {fold}: scores.json / views.json are not the files `holdout score` writes")
    for k in ("set", "evaluator", "scene", "list_sha256", "reference_depth"):
        if scores.get(k) != vdoc.get(k):
            raise Refused(f"fold {fold}: scores.json and views.json disagree on {k!r} (not one score call)")
    for which, m in (("scores.json", scores.get("meta") or {}), ("views.json", vdoc.get("meta") or {})):
        if m.get("fold") not in (None, fold):
            raise Refused(f"{which} in folder {fold} says fold {m.get('fold')!r}")
    meta_arms = (vdoc.get("meta") or {}).get("arms") or {}
    labels, by_label, vtype, blk, mine = {}, {}, {}, {}, set()
    for r in raw:
        if str(r.get("fold")) != fold:
            raise Refused(f"views.json of fold {fold} holds a row of fold {r.get('fold')!r}")
        label, v = str(r["arm"]), str(r["view"])
        key = split_label(label, meta_arms, r)
        if labels.setdefault(key, label) != label:
            raise Refused(f"fold {fold}: two labels for arm {key[0]} seed {key[1]}: {labels[key]!r} and {label!r}")
        by_label.setdefault(label, {}).setdefault(v, r)
        mine.add((key[0], key[1], v))
        vtype.setdefault(v, set()).add(r.get("view_type"))
        blk.setdefault(v, set()).add(r.get("block"))
    if mine != {(r["arm"], r["seed"], str(r["view"])) for r in rows}:
        raise Refused(f"fold {fold}: arm / seed of the labels disagree with rvv.load_rows")
    for what, dd in (("view_type", vtype), ("block", blk)):
        odd = sorted(v for v, s in dd.items() if len(s) > 1)
        if odd:
            raise Refused(f"fold {fold}: view {odd[0]} has more than one {what} in views.json ({sorted(map(str, dd[odd[0]]))})")
    recs = {}
    for rec in scores["images"]:
        im = str(rec["image"])
        if im in recs:
            raise Refused(f"fold {fold}: scores.json holds view {im} twice")
        recs[im] = rec
    seeds = {}
    for a, s in labels:
        seeds.setdefault(a, set()).add(s)
    score_meta_arms = (scores.get("meta") or {}).get("arms") or {}
    score_labels = {str(lb) for rec in recs.values() for lb in (rec.get("methods") or {})}
    return {"fold": fold, "scores_path": sp, "views_path": vp, "evaluator": scores.get("evaluator"),
            "nudge": (scores.get("meta") or {}).get("nudge"), "info": info, "labels": labels,
            "seeds": {a: sorted(s) for a, s in seeds.items()}, "rows": by_label,
            "vtype": {v: next(iter(s)) for v, s in vtype.items()}, "block": {v: next(iter(s)) for v, s in blk.items()},
            "recs": recs, "orphans": {lb: split_label(lb, score_meta_arms)[0] for lb in score_labels if lb not in by_label}}


def refuse_controls(F, arm, role):
    from afterframe.eval.rvv import control_reason
    if arm in F["info"]:
        why = control_reason(F["info"][arm])
        if why:
            raise Refused(f"arm {arm} ({role}) is a control on fold {F['fold']} ({why}): never a candidate, base or noise arm")
    orphan = sorted(lb for lb, a in F["orphans"].items() if a == arm)
    if orphan:
        raise Refused(f"arm {arm} ({role}): label {orphan[0]} on fold {F['fold']} has scores but no views.json rows "
                      "(training unknown): a control, never a candidate, base or noise arm")


def check_view_sets(F, labels):
    """Rule 4: every label used on a fold scores the same views, in scores.json and in views.json."""
    ref, ref_label = None, None
    for lb in sorted(set(labels)):
        sv = {im for im, rec in F["recs"].items() if lb in (rec.get("methods") or {})}
        vv = set(F["rows"].get(lb, {}))
        if sv != vv:
            raise Refused(f"fold {F['fold']}: label {lb}: view set of scores.json ({len(sv)}) differs from views.json "
                          f"({len(vv)}), e.g. {sorted(sv ^ vv)[:3]}")
        if ref is None:
            ref, ref_label = sv, lb
        elif sv != ref:
            raise Refused(f"fold {F['fold']}: view sets differ between {ref_label} ({len(ref)}) and {lb} ({len(sv)}), "
                          f"e.g. {sorted(sv ^ ref)[:3]}")


# ------------------------------------------------------------------------------------------------ quantities
def per_view(F, labels, kind, mask, metric, variant) -> dict:
    """{view: mean over `labels`} for the fold's views of type `kind` whose record counts in `mask` (may be non-finite)."""
    out = {}
    for v in sorted(F["recs"]):
        rec = F["recs"][v]
        if F["vtype"].get(v) != kind or mask not in (rec.get("counted") or ()):
            continue
        vals = []
        for lb in labels:
            try:
                x = rec["methods"][lb][variant][mask][metric]
            except (KeyError, TypeError):
                raise NoVerdict(f"missing score: {lb} {variant} {mask} {metric} of view {v} on fold {F['fold']}") from None
            vals.append(math.nan if x is None else float(x))
        out[v] = float(np.mean(vals))
    return out


def summarize(F, cl, bl, kind, mask, metric, variant, *, n, seed, decides):
    """Paired difference on one quantity; block bootstrap when every view has a block. `decides`: a hole raises NoVerdict."""
    try:
        c, b = per_view(F, cl, kind, mask, metric, variant), per_view(F, bl, kind, mask, metric, variant)
    except NoVerdict:
        if decides:
            raise
        c, b = {}, {}                                      # rule 1: a variant beside the label never decides it
    views = sorted(c)
    d = np.array([c[v] - b[v] for v in views], float)
    s = {"n_views": len(views), "n_blocks": None, "gain": None, "lo": None, "hi": None, "underpowered": None,
         "cand_mean": None, "base_mean": None}
    if not views:
        return s, None
    what = f"{kind} {mask} {metric} {variant} on fold {F['fold']}"
    if not np.isfinite(d).all():
        if decides:
            raise NoVerdict(f"non-finite value: {what}")
        return s, None
    s.update(gain=float(d.mean()), cand_mean=float(np.mean([c[v] for v in views])),
             base_mean=float(np.mean([b[v] for v in views])))
    blocks = [F["block"].get(v) for v in views]
    if any(x is None for x in blocks):
        if decides:
            raise NoVerdict(f"missing block: views.json rows carry no time block for {what}")
        return s, None
    if metric == "lpips":
        s["n_blocks"] = len(set(blocks))
        return s, None
    br = block_bootstrap(d, blocks, n=n, seed=seed)
    s.update(n_blocks=br.n_scenes, lo=br.lo, hi=br.hi, underpowered=br.underpowered)
    return s, br


def supplementary(F, cl, bl, n, seed) -> dict:
    """Rule 11 (never a label): the same paired block bootstrap on the OBSERVED mask, views.json psnr_colour (+ raw, LPIPS)."""
    out = {}
    for kind in ("off", "gap", "on"):
        d, dr, dl, blocks = [], [], [], []
        for v in sorted(x for x, t in F["vtype"].items() if t == kind):
            rc = [F["rows"].get(lb, {}).get(v) for lb in cl]
            rb = [F["rows"].get(lb, {}).get(v) for lb in bl]
            if any(r is None for r in rc + rb):
                continue

            def m(rs, k):
                xs = [r.get(k) for r in rs]
                return None if any(x is None for x in xs) else float(np.mean(xs))
            c, b = m(rc, "psnr_colour"), m(rb, "psnr_colour")
            if c is None or b is None or not math.isfinite(c - b):
                continue
            d.append(c - b)
            cr, br_ = m(rc, "psnr_raw"), m(rb, "psnr_raw")
            dr.append(math.nan if cr is None or br_ is None else cr - br_)
            cl_, bl_ = m(rc, "lpips_colour"), m(rb, "lpips_colour")
            dl.append(math.nan if cl_ is None or bl_ is None else cl_ - bl_)
            blocks.append(F["block"].get(v))
        s = {"n_views": len(d), "gain_colour": float(np.mean(d)) if d else None,
             "gain_raw": float(np.nanmean(dr)) if d and np.isfinite(dr).any() else None,
             "lpips_colour_diff": float(np.nanmean(dl)) if d and np.isfinite(dl).any() else None,
             "n_blocks": None, "lo": None, "hi": None}
        if d and all(x is not None for x in blocks):
            r = block_bootstrap(d, blocks, n=n, seed=seed)
            s.update(n_blocks=r.n_scenes, lo=r.lo, hi=r.hi)
        out[kind] = s
    return out


# ------------------------------------------------------------------------------------------------ the driver
def evaluate(root, cand, base, *, primary_fold="leave4", confirm_folds=("leave2", "leave3"), noise_arms=(), n_boot=10000,
             seed=0, rule=None) -> dict:
    """-> the result dict (label, rvv_primary_verdict, every number printed). Raises Refused."""
    cname, cseed = parse_spec(cand)
    bname, bseed = parse_spec(base)
    noise = []
    for a in noise_arms:
        nm, s = parse_spec(a)
        if s is not None:
            raise Refused(f"--noise-arm {a!r}: a noise arm is an arm NAME (its seeds 0, 1, 2 are read), not a label")
        noise.append(nm)
    confirm = [f for f in confirm_folds if f]
    folds = [primary_fold] + confirm
    if len(set(folds)) != len(folds):
        raise Refused(f"a fold named twice among primary + confirmation folds: {folds}")
    rule_info = None
    if rule is not None:
        if not Path(rule).is_file():
            raise Refused(f"--rule {rule}: no such file")
        rule_info = {"path": str(rule), "sha256": sha256_file(rule)}
    involved = list(dict.fromkeys([cname, bname] + noise))
    res = {"tool": "afterframe.eval.holdout_verdict", "cand": cand, "base": base, "primary_fold": primary_fold,
           "confirm_folds": confirm, "noise_arms": noise, "variant": HEADLINE, "n_boot": int(n_boot), "boot_seed": int(seed),
           "tag": TAG, "rule": rule_info, "inputs": [], "evaluator": {}, "nudge": {}, "seeds_used": {}, "folds": {},
           "primary": None, "onpath_guard": None, "lpips_diff": None, "seed_values": {}, "seed_sd": {}, "sigma": None,
           "two_sigma": None, "l0": None, "fold_sign": None, "supplementary": {}, "label": None, "rvv_primary_verdict": None}

    Fs = {}
    for f in folds:
        F = load_fold(root, f)
        if F is None:
            continue
        Fs[f] = F
        res["inputs"] += [{"path": str(F["scores_path"]), "sha256": sha256_file(F["scores_path"])},
                          {"path": str(F["views_path"]), "sha256": sha256_file(F["views_path"])}]
        res["evaluator"][f] = F["evaluator"]
        res["nudge"][f] = F["nudge"]
    for F in Fs.values():                                   # refusals first, on every fold that is there
        for a, role in [(cname, "candidate"), (bname, "base")] + [(a, "noise arm") for a in noise]:
            refuse_controls(F, a, role)

    reasons, used = [], {}
    for f in folds:
        if f not in Fs:
            reasons.append(f"missing fold: {f}")
            continue
        F, primary = Fs[f], f == primary_fold
        got = {}
        for role, a, s in (("cand", cname, cseed), ("base", bname, bseed)):
            have = F["seeds"].get(a)
            if not have:
                reasons.append(f"missing arm: {a} on fold {f}")
                continue
            want = ([s] if s is not None else list(have)) if primary else [CONFIRM_SEED]
            miss = [x for x in want if x not in have]
            if miss:
                reasons.append(f"missing seed: {a} seed {miss[0]} on fold {f} (has {have})")
                continue
            got[role] = (want, [F["labels"][(a, x)] for x in want])
        if primary and len(got) == 2 and (cseed is None or bseed is None) and sorted(got["cand"][0]) != sorted(got["base"][0]):
            reasons.append(f"missing seed: seed sets differ on fold {f} (candidate {got['cand'][0]}, base {got['base'][0]})")
        check = [lb for _, lbs in got.values() for lb in lbs]
        if primary:
            for a in noise:
                if not F["seeds"].get(a):
                    reasons.append(f"missing arm: noise arm {a} on fold {f}")
            check += [F["labels"][(a, x)] for a in involved for x in F["seeds"].get(a, [])]
        check_view_sets(F, check)                           # rule 4: refused, whatever else is missing
        if len(got) == 2:
            used[f] = got
            res["seeds_used"][f] = {"cand": got["cand"][0], "base": got["base"][0]}
    try:
        if reasons:
            raise NoVerdict(reasons[0])
        _compute(res, Fs, used, folds, primary_fold, confirm, involved, n_boot, seed)
    except NoVerdict as e:
        res["label"] = f"no verdict ({e})"
    res["rvv_primary_verdict"] = rvv_primary(res["label"])
    return res


def _compute(res, Fs, used, folds, primary_fold, confirm, involved, n_boot, seed):
    kw = dict(n=n_boot, seed=seed)
    brs = {}
    for f in folds:
        F, (cl, bl) = Fs[f], (used[f]["cand"][1], used[f]["base"][1])
        primary = f == primary_fold
        row = res["folds"][f] = {"role": "primary" if primary else "confirmation", "off": {}, "on": {}, "gap": {}, "lpips": {}}
        for var in VARIANTS:
            dec = var == HEADLINE
            row["off"][var], br = summarize(F, cl, bl, "off", PRIMARY, "psnr", var, decides=dec, **kw)
            if dec:
                if primary and not row["off"][var]["n_views"]:
                    raise NoVerdict(f"no counted primary view on fold {f}")
                brs[(f, "off")] = br
            row["on"][var], br = summarize(F, cl, bl, "on", GUARD, "psnr", var, decides=dec, **kw)
            if dec:
                if not row["on"][var]["n_views"]:
                    raise NoVerdict(f"no counted on-path view (mask {GUARD}) on fold {f}")
                brs[(f, "on")] = br
            row["gap"][var], _ = summarize(F, cl, bl, "gap", PRIMARY, "psnr", var, decides=False, **kw)
            row["lpips"][var], _ = summarize(F, cl, bl, "off", PRIMARY, "lpips", var, decides=dec and primary, **kw)
        res["supplementary"][f] = supplementary(F, cl, bl, **kw)
    res["primary"] = res["folds"][primary_fold]["off"]
    res["lpips_diff"] = {var: res["folds"][primary_fold]["lpips"][var]["gain"] for var in VARIANTS}
    worst = min(folds, key=lambda f: brs[(f, "on")].mean_diff)          # first fold on a tie (primary, then confirm order)
    g = brs[(worst, "on")]
    res["onpath_guard"] = {"worst_fold": worst, "mean_diff": g.mean_diff, "lo": g.lo, "hi": g.hi, "n_blocks": g.n_scenes,
                           "per_fold": {f: brs[(f, "on")].mean_diff for f in folds}}
    gains = {f: res["folds"][f]["off"][HEADLINE]["gain"] for f in confirm}
    res["fold_sign"] = {"checked": bool(confirm), "gains": gains, "seed": CONFIRM_SEED,
                        "note": None if confirm else "no confirmation fold: the fold-sign step has nothing to check"}
    F0 = Fs[primary_fold]
    per_arm = {}
    for a in involved:
        have = F0["seeds"].get(a, [])
        if not all(s in have for s in NOISE_SEEDS):
            per_arm[a] = None
            continue
        vals = []
        for s in NOISE_SEEDS:
            pv = per_view(F0, [F0["labels"][(a, s)]], "off", PRIMARY, "psnr", HEADLINE)
            x = float(np.mean(list(pv.values())))
            if not math.isfinite(x):
                raise NoVerdict(f"non-finite value: seed-noise scene value of {a} seed {s} on fold {primary_fold}")
            vals.append(x)
        per_arm[a] = vals
    res["seed_values"] = per_arm
    sigma, sds = seed_sigma(per_arm)
    res["seed_sd"] = sds
    if sigma is None:
        raise NoVerdict("no seed noise")
    res["sigma"], res["two_sigma"] = sigma, B.SEED_SIGMAS * sigma
    ld = res["lpips_diff"][HEADLINE]
    l0 = B.verdict(brs[(primary_fold, "off")], g, ld, sigma)
    res["l0"] = dict(l0, interval=list(l0["interval"]))
    res["label"] = label_step(l0, gains)
    res["fold_sign"]["failed"] = [f for f, x in gains.items() if x is None or not (x > 0)]
    res["fold_sign"]["applied"] = l0["row"] == 2 and bool(res["fold_sign"]["failed"])


# ------------------------------------------------------------------------------------------------ printing
def _f(x, fmt="{:+.3f}"):
    return "n/a" if x is None or (isinstance(x, float) and not math.isfinite(x)) else fmt.format(x)


def report(res) -> list:
    L = [f"holdout_verdict: candidate {res['cand']} vs base {res['base']} | primary fold {res['primary_fold']} | confirmation "
         f"{', '.join(res['confirm_folds']) or '(none)'} (seed {CONFIRM_SEED}) | variant {HEADLINE} decides, raw and colour "
         f"beside | {TAG}"]
    if res["seeds_used"]:
        L.append("seeds used: " + "; ".join(f"{f} cand {s['cand']} base {s['base']}" for f, s in res["seeds_used"].items()))
    if res["folds"]:
        L.append(f"{'fold':8}{'role':14}{'quantity':26}{'views':>6}{'blocks':>7}  {'refined [95% block interval]':32}"
                 f"{'raw':>8}{'colour':>8}")
        names = {"off": f"off-path {PRIMARY} PSNR dB", "on": f"on-path {GUARD} PSNR dB", "gap": f"gap {PRIMARY} PSNR (apart)",
                 "lpips": f"off-path {PRIMARY} LPIPS"}
        for f, row in res["folds"].items():
            for q in ("off", "on", "gap", "lpips"):
                if q not in row or HEADLINE not in row[q]:
                    continue
                h = row[q][HEADLINE]
                iv = f" [{_f(h['lo'])}, {_f(h['hi'])}]" if h.get("lo") is not None else ""
                L.append(f"{f:8}{row['role']:14}{names[q]:26}{h['n_views']:>6}{_f(h['n_blocks'], '{:d}'):>7}  "
                         f"{(_f(h['gain'], '{:+.4f}') + iv):32}{_f(row[q].get('raw', {}).get('gain')):>8}"
                         f"{_f(row[q].get('colour', {}).get('gain')):>8}")
    if res["lpips_diff"] is not None:
        L.append(f"LPIPS diff (cand - base, {PRIMARY} mask, fold {res['primary_fold']}; > 0 = worse): "
                 + ", ".join(f"{v} {_f(res['lpips_diff'][v], '{:+.4f}')}" for v in VARIANTS))
    if res["onpath_guard"] is not None:
        g = res["onpath_guard"]
        L.append(f"on-path guard handed to bootstrap.verdict: fold {g['worst_fold']} (lowest mean) {_f(g['mean_diff'])} dB "
                 f"[{_f(g['lo'])}, {_f(g['hi'])}], {g['n_blocks']} blocks; per fold "
                 + ", ".join(f"{f} {_f(x)}" for f, x in g["per_fold"].items()))
    if res["seed_values"]:
        sd = ", ".join(f"{a} sd {_f(res['seed_sd'][a], '{:.4f}')}" if a in res["seed_sd"] else f"{a} sd n/a (not seeds 0, 1, 2)"
                       for a in res["seed_values"])
        L.append(f"seed noise (fold {res['primary_fold']}, seeds 0 1 2, refined primary scene means): sigma "
                 f"{_f(res['sigma'], '{:.4f}')} dB, 2 sigma {_f(res['two_sigma'], '{:.4f}')}; {sd}")
    if res["l0"] is not None:
        L.append(f"L0 = bootstrap.verdict: row {res['l0']['row']} \"{res['l0']['verdict']}\"; checks {res['l0']['checks']}")
    fs = res["fold_sign"]
    if fs is not None:
        if not fs["checked"]:
            L.append("fold-sign step: nothing to check (no confirmation fold)")
        else:
            L.append("fold-sign step (seed-0 gain > 0 on every confirmation fold, applies to row 2 only): "
                     + ", ".join(f"{f} {_f(x)}" for f, x in fs["gains"].items())
                     + ("" if "failed" not in fs else f"; not > 0: {fs['failed'] or 'none'}; applied: {fs['applied']}"))
    for f, sup in res["supplementary"].items():
        L.append(f"supplementary, never a label ({f}, observed mask, views.json colour): "
                 + "; ".join(f"{k} {_f(s['gain_colour'])} [{_f(s['lo'])}, {_f(s['hi'])}] n {s['n_views']} b {s['n_blocks']}"
                             f" raw {_f(s['gain_raw'])} lpips {_f(s['lpips_colour_diff'], '{:+.4f}')}" for k, s in sup.items()))
    L.append(f"rule 12: \"{res['label']}\" -> rvv compare --primary-verdict {res['rvv_primary_verdict']}")
    return L


def _clean(x):
    if isinstance(x, dict):
        return {str(k): _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, (bool, np.bool_)):
        return bool(x)
    if isinstance(x, (int, np.integer)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return float(x) if math.isfinite(float(x)) else None
    return x


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m afterframe.eval.holdout_verdict", description=__doc__.split("\n")[0])
    ap.add_argument("--root", required=True)
    ap.add_argument("--cand", required=True, help="NAME (every seed) or NAME@sK (one seed)")
    ap.add_argument("--base", required=True, help="NAME (every seed) or NAME@sK (one seed)")
    ap.add_argument("--primary-fold", default="leave4")
    ap.add_argument("--confirm-folds", default="leave2,leave3", help='comma-separated; "" = none')
    ap.add_argument("--noise-arm", action="append", default=[], help="another faithful arm whose seeds 0, 1, 2 enter sigma")
    ap.add_argument("--n-boot", type=int, default=10000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--rule", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    try:
        if a.out is not None and Path(a.out).exists():
            raise Refused(f"--out {a.out} exists: never overwritten")
        res = evaluate(a.root, a.cand, a.base, primary_fold=a.primary_fold,
                       confirm_folds=[f.strip() for f in a.confirm_folds.split(",") if f.strip()],
                       noise_arms=a.noise_arm, n_boot=a.n_boot, seed=a.seed, rule=a.rule)
    except Refused as e:
        msg = str(e)
        print(msg if msg.startswith("REFUSED:") else f"REFUSED: {msg}")
        return 2
    lines = report(res)
    vline = f"VERDICT: {res['label']} ({TAG})"
    res["printed"] = lines
    res["verdict_line"] = vline
    js = json.dumps(_clean(res), allow_nan=False, separators=(",", ":"))
    for ln in lines:
        print(ln)
    print(vline)
    print(js)
    if a.out is not None:
        with open(a.out, "x") as fh:
            fh.write(js + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
