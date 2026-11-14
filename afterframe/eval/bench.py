"""RVV bench: a stored summary of a scored root, a regression check of a new root against it, the report tables.

  python -m afterframe.eval.bench summarize --root R --out B.json        (the stored baseline `compare` reads)
  python -m afterframe.eval.bench compare --root R --baseline B.json     (exit 1 on a regression, 2 = refused)
  python -m afterframe.eval.bench report --root R [--out FILE.md]        (markdown tables; on stdout without --out)

A root is what tools/rvv_baseline.sh writes (that script runs the chain; this module only reads): R/<fold>/score/views.json
(`holdout score`), R/geometry/<fold>/ (census.json, descriptors.json, geometry_s*.npz), R/limits.json and R/rvv.json (`rvv limits`
/ `rvv table`). Only score files are required: without rvv.json the score files are R/*/score/views.json and there is no RVV
grid; a fold without descriptors has no geometric counted set, its bands then count rvv's own rule without descriptors (score
row observed share >= rvv.COVERAGE_MIN, as rvv.limits_from_baseline), recorded as counted_by "rows"; without limits.json no
pass rate and no grid noise.

`summarize`: per (fold, arm, seed, view type) band the view count, observed share and, over the COUNTED views (the
descriptors' counted set, `rvv.view_table` of that fold), mean observed-pixel PSNR raw / colour-fitted, mean LPIPS and the pass
rate per variant and tier (`rvv.passes`, frozen limits; quantity pass_<variant>_d<tier>); the RVV grid of every arm (from
rvv.json); the measured seed noise of each quantity; provenance: sha256 of every score file, the evaluator commit(s) that wrote
them, and per fold the sha256 of the scored view list, of the fold lists, of the counted set and of the masks (reference-depth
source + every view's observed-pixel count). A mean or pass rate is over ALL n_counted views or it is None: a counted view
whose score is missing, null or not finite is never dropped; the band's `not_a_number` names each quantity it touches with the
number of such views. A stored baseline is never rewritten (a different summary over an existing --out is refused).

`compare --root R --baseline B.json`: B is a stored summary (or a root's rvv.json, summarised in place).
REFUSED (exit 2, nothing compared) when the two were scored on different view lists (the scored views, the fold lists or the
counted set of a fold, or another set of folds), different masks (reference-depth source or an observed-pixel count) or
different evaluator commits, or when a compared quantity of B has a counted view with a missing / not-a-number score.
Then one line per quantity, REGRESSION or NO REGRESSION. A REGRESSION is a band mean (PSNR down / LPIPS up), a band pass rate
(down) or an RVV grid cell (down) worse by more than rvv.LARGER_SEED_SIGMAS x the seed noise MEASURED IN THE BASELINE: fold
rvv.SEED_NOISE_FOLD, seeds rvv.SEED_NOISE_SEEDS, sample SD (bootstrap.seed_noise) of the same quantity, the largest over B's
faithful non-null arms with every seed (the section-6 rule of docs/RVV_PREREG.md, applied per quantity). R's own seed noise
never sets the floor (a worse AND unstable build would raise its own floor); it is printed beside a worse quantity as
information. No noise measured in B -> any worsening beyond SAME_TOL counts. A quantity of R with a counted view whose score is
missing / not a number is a REGRESSION ("score missing or not a number: N views").
Also a regression: a band / arm / cell of B (or B's whole RVV grid) missing in R, a faithful arm of B that is a control in R, a changed view count, the
census gate going from OK to failed, a validation status getting weaker. The grid is compared only where the census gate holds
in both (a failed gate reports no volume). A control arm (rvv.control_reason: declared oracle / leaky, trained on test views or
outside its train list) never enters the comparison and never the noise floor. Last line REGRESSION or NO REGRESSION; exit 1
on a regression, else 0.

`report`: markdown tables from the JSON only (rvv.json, limits.json, the score files, census.json, metrics.json of each arm's
run): bands, the RVV part as `rvv._markdown` prints it (census gate, "RVV (not validated)", "no claim", controls: the PREREG
section-9 rules), capture effort, training minutes and VRAM, stage timing. No metric maths here: scores are holdout's rows,
pass / RVV / seed noise come from rvv's and bootstrap's functions.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

from afterframe.eval import bootstrap as BS
from afterframe.eval import holdout as H
from afterframe.eval import rvv as R

ROOT = Path(__file__).resolve().parents[2]
EXIT_REGRESSION, EXIT_REFUSED = 1, 2
SAME_TOL = 1e-6
NOISE_SIGMAS = R.LARGER_SEED_SIGMAS
SUMMARY_KIND = "afterframe-rvv-bench-summary"
SUMMARY_VERSION = 2                    # 2: strict means + not_a_number, pass-rate noise (a v1 summary may hold a NaN-dropped mean)
BAND_METRICS = ("psnr_colour", "psnr_raw", "lpips_colour", "lpips_raw")      # PSNR: higher is better; LPIPS: lower is better
PASS_KEYS = tuple(f"pass_{v}_d{t:g}" for v in R.VARIANTS for t in R.TIERS_DB)  # pass rates: higher is better
STATUS_RANK = {"validated": 2, "not validated": 1, "no claim": 0}


class Refused(Exception):
    pass


# =============================================================== reading a root ==========================================
def _resolve(p) -> Path:
    p = Path(p)
    return p if p.is_absolute() or p.exists() else ROOT / p


def _sha_text(lines) -> str:
    return hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest()


def _js(x) -> str:
    return json.dumps(x, sort_keys=True)


def load_root(root) -> dict:
    """Score rows (rvv.load_rows), arm info, score files and their documents, descriptors, geometry, limits, rvv.json."""
    root = Path(root)
    if not root.is_dir():
        raise Refused(f"{root} is not a folder")
    rep = json.loads((root / "rvv.json").read_text()) if (root / "rvv.json").is_file() else None
    if rep is not None:
        paths = []
        for f in rep["views_files"]:
            p = _resolve(f["path"])
            if H.sha256_file(p) != f["sha256"]:
                raise ValueError(f"{p} changed after `rvv table` wrote {root / 'rvv.json'}: rerun the table")
            paths.append(p)
    else:
        paths = sorted(root.glob("*/score/views.json"))
    if not paths:
        raise Refused(f"no score files under {root} (<fold>/score/views.json) and no rvv.json naming them")
    rows, info, files = R.load_rows([str(p) for p in paths])
    R.check_sources(root, files)                       # masks and descriptors from one reference depth
    docs = [json.loads(Path(p).read_text()) for p in paths]
    lim = json.loads((root / "limits.json").read_text()) if (root / "limits.json").is_file() else None
    geo = root / "geometry"
    desc = R.load_descriptors(root) if geo.is_dir() else {}
    geoms = R.load_geoms(root) if geo.is_dir() else {}
    return {"root": root, "rep": rep, "lim": lim, "rows": rows, "info": info, "files": files, "docs": docs, "desc": desc,
            "geoms": geoms}


def _kind(arm, info) -> str:
    if arm in R.NULL_ARMS:
        return "null"
    return "control" if R.control_reason(info.get(arm)) else "faithful"


def _strict_mean(x) -> tuple:
    """(mean over ALL values, number of missing / null / non-finite values). Any such value -> (None, n): never dropped."""
    x = np.asarray([np.nan if v is None else v for v in x], dtype=np.float64).reshape(-1)
    n_bad = int(np.count_nonzero(~np.isfinite(x)))
    if n_bad or not x.size:
        return None, n_bad
    return float(x.mean()), 0


def _bad(x) -> bool:
    """A value present but not a finite number (NaN / inf). None is 'n/a', handled by the caller."""
    return x is not None and not (isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x))


def band_values(b) -> dict:
    """{quantity: value} of a band: the BAND_METRICS means and, with limits, the pass rate per variant and tier (PASS_KEYS;
    None where it was not computed)."""
    out = {k: b.get(k) for k in BAND_METRICS if k in b}
    if "pass" in b:
        for v in R.VARIANTS:
            p = b["pass"].get(v) or {}
            for t in R.TIERS_DB:
                out[f"pass_{v}_d{t:g}"] = p.get(f"d{t:g}")
    return out


def _higher_better(k) -> bool:
    return k.startswith(("psnr", "pass"))


def _pass_rates(psnr, lpips, lim) -> dict:
    out = {}
    for var in R.VARIANTS:
        try:
            out[var] = {f"d{t:g}": (float(np.mean(R.passes(psnr[var], lpips[var], lim[var], t))) if len(psnr[var]) else None)
                        for t in R.TIERS_DB}
        except ValueError as e:
            out[var] = {"not_computed": str(e)}
    return out


def band_table(rows, desc, lim, info) -> dict:
    """{"fold|arm|sK|view_type": band}: n score rows and their mean observed share; over the counted views the mean of each
    BAND_METRICS column and, with limits, the pass rate per variant and tier (rvv.passes). Counted views: the descriptors' set of
    that fold (rvv.view_table, folds=(fold,)); a fold without descriptors: score rows with observed share >= rvv.COVERAGE_MIN.
    Every mean and pass rate is over all n_counted views or None; `not_a_number` = {quantity: number of counted views whose
    score is missing / null / not finite} for each quantity such a view touches (a pass rate needs that variant's PSNR and
    LPIPS), {} when every counted score is a number."""
    out = {}
    dfolds = {k[0] for k in desc}
    for arm, seed in sorted({(r["arm"], int(r["seed"])) for r in rows}):
        rs = [r for r in rows if r["arm"] == arm and int(r["seed"]) == seed]
        kind = _kind(arm, info)
        for fold in sorted({str(r["fold"]) for r in rs}):
            rf = [r for r in rs if str(r["fold"]) == fold]
            vt, err = None, None
            if fold in dfolds:
                try:
                    vt = R.view_table(rows, desc, arm, seed=seed, folds=(fold,))
                except (ValueError, KeyError) as e:
                    err = str(e)
            for vtype in sorted({str(r["view_type"]) for r in rf}):
                g = [r for r in rf if str(r["view_type"]) == vtype]
                b = {"fold": fold, "arm": arm, "seed": seed, "view_type": vtype, "kind": kind, "n": len(g),
                     "observed_share": _strict_mean([r["observed_share"] for r in g])[0],
                     "counted_by": "descriptors" if fold in dfolds else "rows"}
                if fold in dfolds and vt is None:
                    b["not_counted"] = err
                    out[f"{fold}|{arm}|s{seed}|{vtype}"] = b
                    continue
                if vt is not None:
                    m = vt["counted"] & (vt["view_type"] == vtype)
                    cols = {k: vt[k][m] for k in BAND_METRICS}
                else:
                    c = [r for r in g if r["observed_share"] >= R.COVERAGE_MIN]
                    cols = {k: np.array([np.nan if r.get(k) is None else r[k] for r in c], dtype=np.float64) for k in BAND_METRICS}
                b["n_counted"] = int(len(cols[BAND_METRICS[0]]))
                bad = {}
                for k in BAND_METRICS:
                    b[k], nb = _strict_mean(cols[k])
                    if nb:
                        bad[k] = nb
                if lim is not None:
                    b["pass"] = _pass_rates({v: cols[f"psnr_{v}"] for v in R.VARIANTS}, {v: cols[f"lpips_{v}"] for v in R.VARIANTS},
                                            lim)
                    for v in R.VARIANTS:
                        nb = int(np.count_nonzero(~(np.isfinite(cols[f"psnr_{v}"]) & np.isfinite(cols[f"lpips_{v}"]))))
                        if nb:                                     # rvv.passes refuses NaN; an inf would pass: never counted
                            b["pass"][v] = {"not_computed": f"score missing or not a number: {nb} views"}
                            bad.update({f"pass_{v}_d{t:g}": nb for t in R.TIERS_DB})
                b["not_a_number"] = bad
                out[f"{fold}|{arm}|s{seed}|{vtype}"] = b
    return out


def band_noise(bands, noise_arms) -> dict:
    """{view_type: {quantity: {"value", "by_arm"}}}: per arm in `noise_arms` with a band on SEED_NOISE_FOLD for every seed in
    SEED_NOISE_SEEDS, bootstrap.seed_noise (sample SD, ddof 1) of the band quantity (each BAND_METRICS mean, each pass rate of
    PASS_KEYS when the bands hold them) over those seeds; the largest over the arms (rvv.seed_noise's rule, per quantity).
    value None = not measured."""
    f = R.SEED_NOISE_FOLD
    out = {}
    keys = [k for k in BAND_METRICS + PASS_KEYS if any(k in band_values(b) for b in bands.values())]
    for vtype in sorted({b["view_type"] for b in bands.values()}):
        out[vtype] = {}
        for k in keys:
            sds = {}
            for arm in noise_arms:
                vals = [band_values(bands.get(f"{f}|{arm}|s{s}|{vtype}") or {}).get(k) for s in R.SEED_NOISE_SEEDS]
                if all(v is not None for v in vals):
                    sds[arm] = BS.seed_noise(vals)
            out[vtype][k] = {"value": max(sds.values()) if sds else None, "by_arm": sds}
    return out


def grid_noise(rows, desc, geoms, lim, noise_arms) -> dict:
    """{"variant|p<P>_d<T>": {"value", "by_arm"}}: rvv.seed_noise's rule for every grid cell and variant: the one-fold RVV on
    SEED_NOISE_FOLD per training seed, bootstrap.seed_noise, the largest over the arms with every seed. The headline cell is
    rvv.seed_noise's own figure."""
    f = R.SEED_NOISE_FOLD
    have = sorted(a for a in noise_arms
                  if set(R.SEED_NOISE_SEEDS) <= {int(r["seed"]) for r in rows if r["arm"] == a and str(r["fold"]) == f})
    if have and f not in geoms:
        raise ValueError(f"no geometry for fold {f}: the grid seed noise cannot be measured")
    tabs = {(a, s): R.view_table(rows, desc, a, seed=s, folds=(f,)) for a in have for s in R.SEED_NOISE_SEEDS}
    out = {}
    for var in R.VARIANTS:
        for p in R.P_LEVELS:
            for t in R.TIERS_DB:
                sds = {}
                for a in have:
                    vals = []
                    for s in R.SEED_NOISE_SEEDS:
                        vt = tabs[(a, s)]
                        c = vt["counted"]
                        ok = R.passes(vt[f"psnr_{var}"][c], vt[f"lpips_{var}"][c], lim[var], t)
                        vals.append(R.rvv(R.monotone(R.reliability_table(vt["kappa"][c], ok, vt["block"][c])), {f: geoms[f]},
                                          p)["rvv_units3"])
                    try:
                        sds[a] = BS.seed_noise(vals)
                    except ValueError:                     # a seed without a finite RVV: this arm measures nothing here
                        pass
                out[f"{var}|p{p:g}_d{t:g}"] = {"value": max(sds.values()) if sds else None, "by_arm": sds}
    return out


def _evaluator(doc) -> dict:
    e = doc.get("evaluator") if isinstance(doc, dict) else None
    if isinstance(e, dict):
        return {"commit": str(e.get("commit")), "dirty": e.get("dirty")}
    return {"commit": "unknown" if e is None else str(e), "dirty": None}


def provenance(L) -> dict:
    """What decides whether two roots can be compared at all (compare refuses when any of it differs), plus the score files."""
    rows, desc = L["rows"], L["desc"]
    folds = {}
    for fold in sorted({str(r["fold"]) for r in rows}):
        rf = [r for r in rows if str(r["fold"]) == fold]
        docs = [d for d, fi in zip(L["docs"], L["files"]) if fold in fi["folds"]]
        dk = sorted(k for k in desc if k[0] == fold)
        counted = [f"{k[1]}" for k in dk if desc[k].get("kappa") is not None and np.isfinite(float(desc[k]["kappa"]))
                   and float(desc[k].get("cover", -1.0)) >= R.COVERAGE_MIN]
        folds[fold] = {
            "n_views": len({str(r["view"]) for r in rf}),
            "views_sha256": _sha_text(sorted({str(r["view"]) for r in rf})),
            "lists_sha256": sorted({_js((d.get("list_sha256") if isinstance(d, dict) else None)) for d in docs}),
            "counted_by": "descriptors" if dk else "rows",
            "counted_sha256": _sha_text(counted) if dk else None,
            "masks": {"reference_depth": sorted({_js((d.get("reference_depth") if isinstance(d, dict) else None)) for d in docs}),
                      "observed_sha256": _sha_text(sorted({f"{r['view']}\t{r['n_pixels']}\t{r['n_observed']}" for r in rf}))}}
    ev = [_evaluator(d) for d in L["docs"]]
    return {"folds": folds, "evaluator_commits": sorted({e["commit"] for e in ev}),
            "evaluator_dirty": any(bool(e["dirty"]) for e in ev),
            "score_files": [{"path": f["path"], "sha256": f["sha256"], "folds": f["folds"]} for f in L["files"]]}


def summarize_loaded(L) -> dict:
    rep, lim, rows, info, desc, geoms = L["rep"], L["lim"], L["rows"], L["info"], L["desc"], L["geoms"]
    faithful, excluded, controls = R.sort_arms(rows, desc, info)
    noise_arms = [a for a in faithful if a not in R.NULL_ARMS]
    bands = band_table(rows, desc, lim, info)
    grid = None
    if rep is not None:
        grid = {}
        for group, arms in (("arm", rep.get("arms") or {}), ("control", rep.get("controls") or {})):
            for arm, d in arms.items():
                for var in R.VARIANTS:
                    if var not in d:
                        continue
                    for cell, x in d[var]["grid"].items():
                        grid[f"{arm}|{var}|{cell}"] = {"group": group, "rvv_units3": x["rvv_units3"], "kappa_star": x["kappa_star"]}
                    grid[f"{arm}|{var}|status"] = {"group": group, "status": d[var]["validation"]["status"]}
    if lim is None or not desc:
        gn = {"not_computed": "no limits.json or no descriptors under this root"}
    else:
        try:
            gn = grid_noise(rows, desc, geoms, lim, noise_arms)
        except (ValueError, KeyError) as e:
            gn = {"not_computed": str(e)}
    return {"kind": SUMMARY_KIND, "version": SUMMARY_VERSION, "root": str(L["root"]),
            "rvv_version": None if rep is None else rep["version"],
            "prereg_sha256": None if rep is None else rep["prereg_sha256"], "limits": lim,
            "census_gate_ok": None if rep is None else bool(rep["census"]["gate_ok"]),
            "n_boot": None if rep is None else rep["n_boot"], "boot_seed": None if rep is None else rep["seed"],
            "faithful": faithful, "controls": controls, "excluded": excluded, "bands": bands,
            "band_noise": band_noise(bands, noise_arms), "grid": grid, "grid_noise": gn,
            "seed_noise": None if rep is None else rep.get("seed_noise"), "noise_sigmas": NOISE_SIGMAS, "same_tol": SAME_TOL,
            "provenance": provenance(L)}


def summarize(root) -> dict:
    return summarize_loaded(load_root(root))


# =============================================================== compare =================================================
def load_baseline(path) -> dict:
    p = Path(path)
    d = json.loads(p.read_text())
    if isinstance(d, dict) and d.get("kind") == SUMMARY_KIND:
        if d.get("version") != SUMMARY_VERSION:
            raise Refused(f"{p}: bench summary version {d.get('version')}, this code reads {SUMMARY_VERSION}")
        return d
    if isinstance(d, dict) and "arms" in d and "census" in d:
        return summarize(p.parent)
    raise Refused(f"{p} is neither a bench summary nor an rvv.json")


def refusals(cur, base) -> list:
    """Why the two cannot be compared: other view lists, other masks, other evaluator commits (empty = comparable)."""
    why = []
    pc, pb = cur["provenance"], base["provenance"]
    fc, fb = pc["folds"], pb["folds"]
    if sorted(fc) != sorted(fb):
        why.append(f"view lists: folds {sorted(fb)} in the baseline, {sorted(fc)} now")
    for fold in sorted(set(fc) & set(fb)):
        c, b = fc[fold], fb[fold]
        if c["views_sha256"] != b["views_sha256"]:
            why.append(f"view lists: fold {fold} scored {b['n_views']} views in the baseline, {c['n_views']} now (sha256 "
                       f"{b['views_sha256'][:12]} -> {c['views_sha256'][:12]})")
        if c["lists_sha256"] != b["lists_sha256"]:
            why.append(f"view lists: fold {fold} has other fold lists (list_sha256 of the score files)")
        if (c["counted_by"], c["counted_sha256"]) != (b["counted_by"], b["counted_sha256"]):
            why.append(f"view lists: fold {fold} counts another view set ({b['counted_by']} -> {c['counted_by']}; descriptors)")
        if c["masks"]["reference_depth"] != b["masks"]["reference_depth"]:
            why.append(f"masks: fold {fold} masks come from another reference depth")
        if c["masks"]["observed_sha256"] != b["masks"]["observed_sha256"]:
            why.append(f"masks: fold {fold} has other observed-pixel counts (another mask)")
    if pc["evaluator_commits"] != pb["evaluator_commits"]:
        why.append(f"evaluator commits: {pb['evaluator_commits']} in the baseline, {pc['evaluator_commits']} now")
    return why


def _fmt(x):
    return "n/a" if x is None else f"{x:.4g}"


def _baseline_not_a_number(base, ctrl) -> list:
    """Compared quantities of the baseline with a counted view whose score is missing / not a number (a refusal: the baseline
    cannot say what the new root has to beat). Control arms never enter the comparison, so they never refuse."""
    out = []
    for key, b in sorted(base["bands"].items()):
        if b["arm"] in ctrl:
            continue
        for k, n in sorted((b.get("not_a_number") or {}).items()):
            out.append(f"band {key} {k}: score missing or not a number: {n} views")
    return out


def compare(cur, base) -> tuple:
    """(regression lines, no-regression lines, notes). Refused (raised) when `refusals` names anything or a compared quantity of
    the baseline has a missing / not-a-number score. The floor of every quantity is the BASELINE's measured seed noise only;
    the new root's own noise is printed beside a worse quantity, never used. Rules: module docstring."""
    why = refusals(cur, base)
    if why:
        raise Refused("not comparable, scored on different inputs: " + "; ".join(why))
    reg, ok, notes = [], [], []
    for k in ("rvv_version", "prereg_sha256", "limits", "n_boot", "boot_seed"):
        if _js(cur.get(k)) != _js(base.get(k)):
            notes.append(f"NOTE {k} differs between the baseline and now")
    if [f["sha256"] for f in cur["provenance"]["score_files"]] != [f["sha256"] for f in base["provenance"]["score_files"]]:
        notes.append("NOTE score files differ (sha256): other arms or other scores on the same views, masks and evaluator")
    if cur["provenance"]["evaluator_dirty"] or base["provenance"]["evaluator_dirty"]:
        notes.append("NOTE an evaluator ran with uncommitted changes (dirty): the same commit does not prove the same code")
    ctrl = set(cur["controls"]) | set(base["controls"])
    for arm in sorted(ctrl):
        if arm in base["controls"] and arm in cur["controls"]:
            notes.append(f"NOT COMPARED arm {arm}: a control ({cur['controls'][arm]})")
        elif arm in cur["controls"] and arm in (base["faithful"] + list(base["excluded"])):
            reg.append(f"REGRESSION    arm {arm}: faithful in the baseline, a control now ({cur['controls'][arm]}): its figures are gone")
        else:
            notes.append(f"NOT COMPARED arm {arm}: a control in {'the baseline' if arm in base['controls'] else 'this root'}")
    nan_base = _baseline_not_a_number(base, ctrl)
    if nan_base:
        raise Refused(f"the baseline has {len(nan_base)} compared quantit{'y' if len(nan_base) == 1 else 'ies'} with a counted view "
                      "whose score is missing or not a number (nothing is dropped silently): " + "; ".join(nan_base[:6])
                      + ("; ..." if len(nan_base) > 6 else ""))

    def judge(name, b, c, noise, higher_better, own=None):
        """noise = the baseline's measured seed noise (the floor); own = this root's, printed as information only."""
        if _bad(b) or _bad(noise):
            raise Refused(f"the baseline's {name} is not a number ({b!r}, seed noise {noise!r})")
        if b is None and c is None:
            return
        if b is None:
            notes.append(f"NOTE {name}: n/a in the baseline, {_fmt(c)} now")
            return
        if _bad(c):
            reg.append(f"REGRESSION    {name}: {_fmt(b)} -> {c!r} (score missing or not a number)")
            return
        if c is None:
            reg.append(f"REGRESSION    {name}: {_fmt(b)} -> n/a")
            return
        d = (b - c) if higher_better else (c - b)                        # > 0 = worse
        info = "" if own is None else f"; this root's own seed noise {_fmt(own)}, not used"
        if abs(c - b) <= SAME_TOL:
            ok.append(f"NO REGRESSION {name}: {_fmt(b)} -> {_fmt(c)} (same)")
        elif d < 0:
            ok.append(f"NO REGRESSION {name}: {_fmt(b)} -> {_fmt(c)} (better by {_fmt(-d)})")
        elif noise is None:
            reg.append(f"REGRESSION    {name}: {_fmt(b)} -> {_fmt(c)} (worse by {_fmt(d)}; seed noise not measured in the baseline, "
                       f"any worsening beyond {SAME_TOL:g} counts{info})")
        elif d > NOISE_SIGMAS * noise:
            reg.append(f"REGRESSION    {name}: {_fmt(b)} -> {_fmt(c)} (worse by {_fmt(d)} > {NOISE_SIGMAS:g} x seed noise {_fmt(noise)} "
                       f"of the baseline{info})")
        else:
            ok.append(f"NO REGRESSION {name}: {_fmt(b)} -> {_fmt(c)} (worse by {_fmt(d)}, within {NOISE_SIGMAS:g} x seed noise "
                      f"{_fmt(noise)} of the baseline{info})")

    def bnoise(s, vtype, k):
        return (((s.get("band_noise") or {}).get(vtype) or {}).get(k) or {}).get("value")

    for key in sorted(set(base["bands"]) | set(cur["bands"])):
        b, c = base["bands"].get(key), cur["bands"].get(key)
        if (b or c)["arm"] in ctrl:
            continue
        if c is None:
            reg.append(f"REGRESSION    band {key}: in the baseline, missing now")
            continue
        if b is None:
            nan_c = c.get("not_a_number") or {}
            notes.append(f"NOTE new band {key}" + (f" (score missing or not a number: {max(nan_c.values())} views)" if nan_c else ""))
            continue
        if b.get("n_counted") != c.get("n_counted") or b["n"] != c["n"]:
            reg.append(f"REGRESSION    band {key}: view count changed (n {b['n']} -> {c['n']}, counted {b.get('n_counted')} -> "
                       f"{c.get('n_counted')}): not the same views")
            continue
        bv, cv, nan_c = band_values(b), band_values(c), c.get("not_a_number") or {}
        for k in [k for k in BAND_METRICS + PASS_KEYS if k in bv or k in cv]:
            if nan_c.get(k):
                reg.append(f"REGRESSION    band {key} {k}: {_fmt(bv.get(k))} -> n/a (score missing or not a number: {nan_c[k]} views "
                           f"of {c.get('n_counted')} counted)")
                continue
            judge(f"band {key} {k}", bv.get(k), cv.get(k), bnoise(base, c["view_type"], k), _higher_better(k),
                  own=bnoise(cur, c["view_type"], k))
    if base["grid"] is not None and cur["grid"] is None:
        reg.append("REGRESSION    RVV grid: in the baseline, no rvv.json under this root (run `rvv limits` and `rvv table`)")
    elif base["grid"] is None:
        notes.append("NOTE RVV grid not compared: the baseline has no rvv.json")
    elif not (base["census_gate_ok"] and cur["census_gate_ok"]):
        if base["census_gate_ok"]:
            reg.append("REGRESSION    census gate: OK in the baseline, FAILED now")
        notes.append("NOTE RVV grid not compared: the census gate fails in the baseline or now (a failed gate reports no volume)")
    else:
        def gnoise(s, cell):
            g = s.get("grid_noise") or {}
            return (g.get(cell) or {}).get("value") if "not_computed" not in g else None
        for key in sorted(set(base["grid"]) | set(cur["grid"])):
            b, c = base["grid"].get(key), cur["grid"].get(key)
            arm, var, cell = key.split("|")
            if arm in ctrl or (b or c)["group"] == "control":
                continue
            if c is None:
                reg.append(f"REGRESSION    RVV {key}: in the baseline, missing now")
                continue
            if b is None:
                notes.append(f"NOTE new RVV {key}")
                continue
            if cell == "status":
                if STATUS_RANK.get(c["status"], -1) < STATUS_RANK.get(b["status"], -1):
                    reg.append(f"REGRESSION    RVV {key}: {b['status']} -> {c['status']}")
                else:
                    ok.append(f"NO REGRESSION RVV {key}: {b['status']} -> {c['status']}")
                continue
            judge(f"RVV {key} units3", b["rvv_units3"], c["rvv_units3"], gnoise(base, f"{var}|{cell}"), True,
                  own=gnoise(cur, f"{var}|{cell}"))
    return reg, ok, notes


# =============================================================== report ==================================================
def _f(x, fmt="{:.3f}"):
    return "n/a" if x is None else fmt.format(x)


def _training_rows(files) -> list:
    out = []
    for fi in files:
        d = json.loads(_resolve(fi["path"]).read_text())
        meta = (d.get("meta") or {}) if isinstance(d, dict) else {}
        for label, a in sorted((meta.get("arms") or {}).items()):
            run = a.get("run")
            m = {}
            if run and (_resolve(run) / "metrics.json").is_file():
                m = json.loads((_resolve(run) / "metrics.json").read_text())
            ws = m.get("wall_seconds")
            out.append({"fold": meta.get("fold"), "arm": label, "seed": a.get("seed"), "run": run,
                        "minutes": None if ws is None else ws / 60.0, "peak_vram_gib": m.get("peak_vram_gib"),
                        "splats": m.get("num_gaussians"), "steps": m.get("steps", a.get("steps")),
                        "metrics": "metrics.json" if m else "no metrics.json"})
    return out


def _arm_status(rep, arm) -> str | None:
    d = (rep.get("arms") or {}).get(arm)
    return None if d is None else d[R.HEADLINE_VARIANT]["validation"]["status"]


def report(root) -> str:
    L = load_root(root)
    root, rep, lim, files = L["root"], L["rep"], L["lim"], L["files"]
    s = summarize_loaded(L)
    gate = bool(rep["census"]["gate_ok"]) if rep is not None else False
    lim_s = f"limits from arm `{lim['arm']}` ({lim['n_views']} on-path views)" if lim else "no limits.json"
    head = f"rvv {rep['version']} · prereg sha256 `{rep['prereg_sha256'][:16]}…` · " if rep else "no rvv.json · "
    L_ = [f"# RVV bench report — {root}", "", f"{R.LABEL}. Generated by `python -m afterframe.eval.bench report` from the JSON under "
          "this root (rvv.json, limits.json, the score files, census.json, each arm's metrics.json); no number is computed from "
          "images here.", "",
          f"{head}{lim_s} · score files: {len(files)} · evaluator commit(s): "
          f"{', '.join(c[:12] for c in s['provenance']['evaluator_commits'])}"
          f"{' (dirty)' if s['provenance']['evaluator_dirty'] else ''}", ""]
    L_ += ["## Census (geometry only)", "", "| fold | views | gate | highest populated bin | first bin without data | bins: views / blocks |",
           "|---|---|---|---|---|---|"]
    for p in sorted((root / "geometry").glob("*/census.json")):
        c = json.loads(p.read_text())
        bins = " · ".join(f"{b.get('n')}/{b.get('blocks')}" for b in c.get("bins", []))
        L_.append(f"| {p.parent.name} | {c.get('n_views')} | {'OK' if c.get('gate_ok') else 'FAILED'}"
                  f"{' (subset)' if c.get('views_subset') else ''} | {c.get('highest_populated')} | {c.get('first_bin_without_data')} "
                  f"| {bins} |")
    L_ += ["", "## Bands (fold x arm x view type)", "",
           "n = score rows; counted = views in the RVV denominator (descriptor kappa finite, observed share >= "
           f"{R.COVERAGE_MIN:g}); observed share = mean over the n rows; PSNR (observed pixels, raw / colour-fitted), LPIPS and pass "
           f"rates over the counted views. Pass at tier d = PSNR >= Q10 - d and LPIPS <= L90 x 10^(d/10) (frozen limits). "
           "A control arm is never a faithful figure.", "",
           "| fold | arm | seed | kind | view | n | counted | obs. share | PSNR raw | PSNR colour | LPIPS raw | LPIPS colour | "
           "pass colour d0 / d3 / d6 | pass raw d0 / d3 / d6 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    order = {"on": 0, "gap": 1, "off": 2}
    for b in sorted(s["bands"].values(), key=lambda b: (b["fold"], b["kind"] != "faithful", b["arm"], b["seed"],
                                                        order.get(b["view_type"], 9))):
        def pr(var):
            p = (b.get("pass") or {}).get(var)
            if p is None:
                return "n/a"
            return "not computed" if "not_computed" in p else " / ".join(_f(p.get(f"d{t:g}")) for t in R.TIERS_DB)
        cnt = b.get("n_counted", "n/a") if "not_counted" not in b else "not counted"
        L_.append(f"| {b['fold']} | {b['arm']} | {b['seed']} | {b['kind']} | {b['view_type']} | {b['n']} | {cnt} | "
                  f"{_f(b['observed_share'])} | {_f(b.get('psnr_raw'), '{:.2f}')} | {_f(b.get('psnr_colour'), '{:.2f}')} | "
                  f"{_f(b.get('lpips_raw'))} | {_f(b.get('lpips_colour'))} | {pr('colour')} | {pr('raw')} |")
    nb = s["band_noise"]
    L_ += ["", f"Band seed noise (fold {R.SEED_NOISE_FOLD}, seeds {list(R.SEED_NOISE_SEEDS)}, sample SD of the band mean, largest over "
           "the faithful arms with every seed; n/a = not measured): " + "; ".join(
               f"{vt}: " + ", ".join(f"{k} {_f(x['value'], '{:.3g}')}" for k, x in d.items()) for vt, d in nb.items()), ""]
    if rep is None:
        L_ += ["## RVV", "", "No rvv.json under this root: no RVV grid (run `rvv limits` and `rvv table` first).", ""]
    else:
        body, skip, fences = [], False, 0
        for ln in R._markdown(rep).splitlines():           # rvv's capture-effort JSON is printed below as a table (same rule)
            if ln.startswith("## Capture effort"):
                skip, fences = True, 0
                continue
            if skip:
                fences += ln.startswith("```")
                skip = fences < 2
                continue
            if not ln.startswith("# RVV v1"):
                body.append(("#" + ln) if ln.startswith("#") else ln)
        L_ += ["## RVV (rvv table, as frozen in docs/RVV_PREREG.md section 9)", ""] + body
        ce = rep.get("capture_effort") or {}
        if ce:
            L_ += ["", "## Capture effort", "", "| fold | arm | clips | seconds | photos | path length | path / median depth | "
                   "RVV per minute | RVV per 100 photos |", "|---|---|---|---|---|---|---|---|---|"]
            for f, by in sorted(ce.items()):
                for arm, c in sorted(by.items()):
                    st = _arm_status(rep, arm)
                    why = "not reported (census gate failed)" if not gate else ("no claim" if st == "no claim" else None)
                    tag = " (not validated)" if st == "not validated" else ""
                    rpm = why or (_f(c.get("rvv_per_minute"), "{:.4g}") + tag)
                    rph = why or (_f(c.get("rvv_per_100_photos"), "{:.4g}") + tag)
                    L_.append(f"| {f} | {arm} | {c['clips']} | {_f(c['seconds'], '{:.1f}')} | {c['photos']} | "
                              f"{_f(c['path_len'], '{:.3g}')} | {_f(c.get('path_len_depths'), '{:.3g}')} | {rpm} | {rph} |")
    tr = _training_rows(files)
    if tr:
        L_ += ["", "## Training cost (metrics.json of each arm's run)", "", "| fold | arm | seed | minutes | peak VRAM GiB | splats | steps "
               "| run |", "|---|---|---|---|---|---|---|---|"]
        for t in tr:
            L_.append(f"| {t['fold']} | {t['arm']} | {t['seed']} | {_f(t['minutes'], '{:.1f}')} | {_f(t['peak_vram_gib'], '{:.2f}')} | "
                      f"{t['splats'] if t['splats'] is not None else 'n/a'} | {t['steps'] if t['steps'] is not None else 'n/a'} | "
                      f"`{t['run']}`{'' if t['metrics'] == 'metrics.json' else ' (no metrics.json)'} |")
    tim = sorted(root.glob("*/timing.tsv")) + ([root / "timing.tsv"] if (root / "timing.tsv").exists() else [])
    if tim:
        L_ += ["", "## Stage timing (last successful run of each stage)", "", "| where | stage | seconds | finished |", "|---|---|---|---|"]
        for p in tim:
            last = {}
            for ln in p.read_text().splitlines():
                x = ln.split("\t")
                if len(x) >= 4 and x[2] == "ok":
                    last[x[0]] = x
            for st_name, x in last.items():
                L_.append(f"| {p.parent.name if p.parent != root else '(table)'} | {st_name} | {x[1]} | {x[3]} |")
    L_ += ["", f"Every figure above describes ONE room: {R.LABEL}."]
    return "\n".join(L_) + "\n"


# =============================================================== command line ============================================
def _write_summary(s, out) -> str:
    out = H.refuse_out(out)
    text = json.dumps(s, indent=1, sort_keys=True)
    if out.exists():
        if json.loads(out.read_text()) == json.loads(text):
            return f"unchanged {out}"
        raise Refused(f"{out} holds another summary: a stored baseline is never rewritten; use another --out")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    return f"wrote {out}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m afterframe.eval.bench", description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("summarize", aliases=["summary"])
    s.add_argument("--root", required=True)
    s.add_argument("--out", required=True)
    c = sp.add_parser("compare")
    c.add_argument("--root", required=True)
    c.add_argument("--baseline", required=True)
    p = sp.add_parser("report")
    p.add_argument("--root", required=True)
    p.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    try:
        if a.cmd in ("summarize", "summary"):
            print(_write_summary(summarize(a.root), a.out))
            return 0
        if a.cmd == "compare":
            base = load_baseline(a.baseline)
            reg, ok, notes = compare(summarize(a.root), base)
            for ln in notes + ok + reg:
                print(ln)
            n_same = sum(ln.endswith("(same)") for ln in ok)
            print(f"compared {len(reg) + len(ok)} quantities: {len(reg)} REGRESSION, {len(ok)} NO REGRESSION ({n_same} the same "
                  f"within {SAME_TOL:g})")
            print("REGRESSION" if reg else "NO REGRESSION")
            return EXIT_REGRESSION if reg else 0
        md = report(a.root)
        if a.out is None:
            sys.stdout.write(md)
        else:
            out = H.refuse_out(a.out)
            out.write_text(md)
            print(f"wrote {out}")
        return 0
    except (Refused, ValueError, KeyError, FileNotFoundError) as e:
        print(f"bench: REFUSED: {e}", file=sys.stderr)
        return EXIT_REFUSED


if __name__ == "__main__":
    sys.exit(main())
