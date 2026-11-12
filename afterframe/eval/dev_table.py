"""The DEV table builder (step 31): finished baseline (A1) runs of every usable DEV scene -> three tables, the
verdict-code rehearsals, picture names by rule, and proposed text for PREREG slots S1-S5 and S7.

    .venv/bin/python -m afterframe.eval.dev_table --manifest runs/a1/manifest.tsv --out runs/dev_table [--check]

Written BEFORE any A1 score existed, so every choice below (which images count, which variant is the headline,
which standard deviation, how a failed scene shows) was made without seeing the answer. Nothing here recomputes a
mask or a score: it reads the scores.json files of `afterframe.eval.run_dev` / `run_scene --cameras own` through
`run_scene.own_values`-style aggregation (`curves.scene_values`) and feeds `bootstrap` unchanged.
Rules it enforces: DEV only (a manifest row of another set is refused before any file of that row is opened; VAL
appears only as scene NAMES in slot S5) · every per-image PSNR passes `metrics.cap_psnr` · a NaN stops the run naming
the image · seed noise only when all twelve seed runs exist (no partial number anywhere).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

from afterframe.eval import bootstrap as B
from afterframe.eval import curves as C
from afterframe.eval import failure_cause as FC
from afterframe.eval import metrics as M

NULLS = ("floor", "N0", "N1", "N1x4")
HEADLINE = "refined"
VARIANTS = ("refined", "colour", "raw")
ARMS = ("on_path", "off_path")
SEEDS = (0, 1, 2)
GUARD = "band0"           # novelty < 5 degrees, on-path arm
PRIMARY = C.PRIMARY       # observed, novelty >= 15 degrees, off-path arm
MIN_SCENES_BAND = 3       # PREREG section 19, S7
PERCENTILES = (25, 50, 75)  # PREREG section 17
LOG_DIR = "runs/queue/logs"
STOCK_KEYS = ("stock_refposes", "stock")


# docs/REPORT_FORMAT.md section 9: units for tools/check_report.py (a leaf name -> unit); every score in this file is a PSNR in dB
UNITS = {k: "dB" for k in ("psnr", "refined", "colour", "raw", "oracle", "stock_ref", "sigma", "per_scene_sd", "a1_mean", "null_mean",
                           "mean", "lo", "hi", "gain_db", "guard_diff_db")}


class DevTableError(Exception):
    pass


class DevTableRefusal(DevTableError):
    pass


# ------------------------------------------------------------------------------------------------ file access
_READ_LOG: dict = {}      # path -> sha256 (first 12) of every file the builder read


def _exists(p) -> bool:
    return Path(p).exists()


def _read(p) -> str:
    t = Path(p).read_text()
    _READ_LOG[str(p)] = hashlib.sha256(t.encode()).hexdigest()[:12]
    return t


# ------------------------------------------------------------------------------------------------ registry view
class Registry:
    """The registry facts the builder needs; tests pass a fake. The real one imports `afterframe.ingest.registry`."""

    def __init__(self):
        from afterframe.ingest import registry
        from afterframe.poses import sfm_dev
        self._r, self._s = registry, sfm_dev

    def dev(self):
        return list(self._r.scenes(set="DEV", usable_only=True))

    def val_names(self):
        return list(self._r.scenes(set="VAL", usable_only=True))

    def kind(self, name):
        return self._r.row(name)["kind"]

    def seed_scenes(self):
        return list(self._s.seed_scenes())


# ------------------------------------------------------------------------------------------------ manifest
def read_manifest(path, root=".") -> list[dict]:
    rows = []
    for ln in _read(path).splitlines():
        if not ln.strip():
            continue
        p = ln.split("\t")
        if len(p) != 6:
            raise DevTableError(f"manifest line has {len(p)} columns, expected 6: {ln!r}")
        rows.append({"name": p[0], "arm": p[1], "seed": int(p[2]), "out": p[3], "job": p[4], "submitted": p[5]})
    return rows


def refuse_non_dev(rows, reg):
    """Before any file of any row is opened: a row whose scene is not a usable DEV scene aborts the build."""
    from afterframe.ingest import registry
    for r in rows:                                          # FIRST, for every row: reg.dev() below reads state files of DEV scenes
        try:
            registry.dev_only(r["name"], "dev_table")       # a TEST id never reaches this table; the sealed table is afterframe/sealed/table.py
        except (KeyError, ValueError) as e:
            raise DevTableRefusal(f"manifest row {r['name']}/{r['arm']}/seed{r['seed']}: {e.args[0] if e.args else e}")
    dev = set(reg.dev())
    for r in rows:
        if r["name"] not in dev:
            raise DevTableRefusal(f"manifest row {r['name']}/{r['arm']}/seed{r['seed']}: not a usable DEV scene - refused, "
                                  f"nothing of this row was opened")
        if r["arm"] not in ARMS:
            raise DevTableRefusal(f"manifest row {r['name']}: arm {r['arm']!r} is not one of {ARMS}")


# ------------------------------------------------------------------------------------------------ one scores.json
def _scan_nan(data, label):
    for rec in data["images"]:
        for m, byv in rec["methods"].items():
            for v, byk in byv.items():
                for k, s in byk.items():
                    for key in ("psnr", "ssim", "lpips"):
                        x = s[key]
                        if x is None or (isinstance(x, float) and math.isnan(x)):
                            raise DevTableError(f"{label}: image {rec['image']} method {m} variant {v} mask {k}: {key} is "
                                                f"{x!r} - no number is computed around a hole")


def summarise_arm(data, label="") -> dict:
    """Everything the tables need from one scores.json (own-camera schema)."""
    if not data.get("images"):
        raise DevTableError(f"{label}: scores.json holds no test images")
    _scan_nan(data, label)
    meta = data["meta"]
    recs = data["images"]
    present = [m for m in recs[0]["methods"] if not m.startswith("check_")]
    vals = {m: {v: C.scene_values(recs, m, v) for v in VARIANTS} for m in present}
    a1 = [(r["image"], M.cap_psnr(r["methods"]["a1"][HEADLINE][PRIMARY]["psnr"])) for r in recs
          if PRIMARY in r["methods"]["a1"][HEADLINE]]
    fc = None
    try:
        fc = C.pooled_unobserved(recs, "a1", HEADLINE)["false_claim_rate"]
    except (KeyError, TypeError):
        pass
    si = meta.get("split_info", {})
    return {"methods": present, "vals": vals, "a1_per_image_primary": a1, "false_claim": fc,
            "a1_failed": bool(meta.get("a1_failed")), "registered": meta.get("registered"), "given": meta.get("given"),
            "depth_source_masks": meta.get("depth_source_masks"), "capture_kind": meta.get("capture_kind"),
            "rule": si.get("rule"), "ratios": {k: v for k, v in si.items() if k.startswith("ratio")},
            "n_test": meta.get("n_test"), "git": meta.get("git"), "pictures": meta.get("pictures", []),
            "floor_evidence": meta.get("floor_evidence"), "mask_dir": meta.get("mask_dir")}


# ------------------------------------------------------------------------------------------------ collecting arms
def classify_missing(row, root) -> dict:
    """No scores.json. Reads the job's queue log and says WHICH kind of "no score" this is (PREREG section 4):
      a1_failed_floor_unscored  the chain's exit-4 line `FAILED <name> <arm> <seed>: only N photos registered` (the floor is due)
      environment_failure       an out-of-memory error with the OTHER processes on the card above 3,072 MiB: re-run, never counted
      scorer_failed             ours: `FAILED ...: scoring`, an evaluator traceback, or `FAILED ...: cannot read own cameras`
      job_failed                another FAILED / REFUSED line, cause unknown
      pending                   nothing wrong yet; a training that failed ONCE (out of memory beside <= 3,072 MiB, or the training line)
                                is still pending: the floor needs two (floor_dev decides), the note says so
    Only DEV rows reach here."""
    log = Path(root) / LOG_DIR / f"{row['job']}.log"
    if _exists(log):
        text = _read(log)
        for ln in text.splitlines():
            if ln.startswith(f"FAILED {row['name']} {row['arm']} {row['seed']}: only"):
                return {"status": "a1_failed_floor_unscored", "note": ln.strip()}
        c = FC.classify(text)
        if c["kind"] == "oom_environment":
            return {"status": "environment_failure", "note": FC.describe(c)}
        if c["kind"] == "scorer_failed" or (c["kind"] == "cameras_failed" and "cannot read own cameras" in (c["line"] or "")):
            return {"status": "scorer_failed", "note": c["line"]}
        if c["kind"] in FC.COUNTED:
            return {"status": "pending", "note": f"job {row['job']}; failed once ({FC.describe(c)}): a second failure is needed for a floor"}
        for ln in text.splitlines():
            if ln.startswith(("FAILED ", "REFUSED ")):
                return {"status": "job_failed", "note": ln.strip()}
    return {"status": "pending", "note": f"job {row['job']}"}


def _capped(row, root, summary) -> bool:
    """The arm's mask folder holds `capped_reference.json` (a reference from a capped model: PREREG section 3)."""
    try:
        md = summary.get("mask_dir")
        if md:
            d = Path(md) if Path(md).is_absolute() else Path(root) / md
        else:
            from afterframe.eval import refgeom_scene
            d = Path(root) / refgeom_scene.arm_dirs(row["name"], "runs/refgeom")[row["arm"]]
        return (d / "capped_reference.json").exists()
    except Exception:
        return False


def _evidence_words(ev) -> str:
    out = []
    for e in ev or []:
        if e.get("kind") == "E1":
            out.append(f"only {e['value']} photos registered")
        elif e.get("kind") == "E2":
            out.append("training failed in two queue jobs")
        elif e.get("kind") == "E3":
            out.append("no reconstruction in two camera runs")
    return "; ".join(out) or "evidence not recorded"


def collect(rows, reg, root=".") -> dict:
    """arms[(scene, arm, seed)] = {status, state, ...}. Expected keys: every usable DEV scene x both arms at seed 0, plus seeds
    1 and 2 of the off-path arm for the seed scenes. `state` is the word the table prints (STATE_WORDS / state_word)."""
    refuse_non_dev(rows, reg)
    by_key = {(r["name"], r["arm"], r["seed"]): r for r in rows}
    want = [(n, a, 0) for n in reg.dev() for a in ARMS] + [(n, "off_path", s) for n in reg.seed_scenes() for s in (1, 2)]
    arms = {}
    refstate = {n: FC.reference_state(n, root) for n in reg.dev()}
    for key in want:
        row = by_key.get(key)
        rs = refstate.get(key[0])
        if rs and rs["state"] == "not_scoreable":      # step 58: PREREG section 3, from recorded evidence; no number, out of every mean
            arms[key] = {"status": "not_scoreable", "note": "; ".join(rs["evidence"])}
        elif row is None:
            arms[key] = {"status": "not_submitted"}
        else:
            sp = Path(root) / row["out"] / "scores.json"
            if _exists(sp):
                s = summarise_arm(json.loads(_read(sp)), f"{key[0]}/{key[1]}/seed{key[2]}")
                arms[key] = {"status": "scored", "job": row["job"], "out": row["out"], "summary": s,
                             "capped_reference": _capped(row, root, s)}
            else:
                arms[key] = {**classify_missing(row, root), "job": row["job"], "out": row["out"]}
        arms[key]["state"] = state_word(arms[key])
    return arms


# ------------------------------------------------------------------------------------------------ series and verdicts
def _best_null(summary, mask):
    """(name, value) of the best null on `mask` by the headline variant; None if no null has data."""
    cand = [(summary["vals"][n][HEADLINE][mask]["psnr"], n) for n in NULLS
            if n in summary["vals"] and summary["vals"][n][HEADLINE][mask]["psnr"] is not None]
    if not cand:
        return None
    v, n = max(cand)
    return n, v


def _pick(summary, method, mask, key="psnr", null_by=None):
    if method == "best_null":
        n = null_by if null_by is not None else (_best_null(summary, PRIMARY) or (None,))[0]
        if n is None:
            return None
        return summary["vals"][n][HEADLINE][mask][key]
    if method not in summary["vals"]:
        return None
    return summary["vals"][method][HEADLINE][mask][key]


def series(arms, method) -> dict:
    """scene -> {'primary', 'guard', 'lpips'} for `method` ('best_null' = per scene the best null on the primary mask,
    its guard and LPIPS taken from that same null). Missing = None."""
    out = {}
    scenes = sorted({k[0] for k in arms})
    for s in scenes:
        off, on = arms.get((s, "off_path", 0), {}), arms.get((s, "on_path", 0), {})
        so = off["summary"] if off.get("status") == "scored" else None
        sn = on["summary"] if on.get("status") == "scored" else None
        null_by = None
        if method == "best_null" and so is not None:
            bn = _best_null(so, PRIMARY)
            null_by = bn[0] if bn else None
        prim = lp = None
        if so is not None:
            prim, lp = _pick(so, method, PRIMARY, "psnr", null_by), _pick(so, method, PRIMARY, "lpips", null_by)
        guard = _pick(sn, method, GUARD, "psnr", null_by) if sn is not None else None
        out[s] = {"primary": prim, "guard": guard, "lpips": lp}
    return out


def compare(cand: dict, base: dict, sigma) -> dict:
    """Feed `bootstrap.verdict` the columns PREREG section 10 names: primary = off-path observed >= 15 deg, guard = on-path
    observed < 5 deg, LPIPS on the primary mask (cand - base). Scenes enter a number only if BOTH series have it."""
    sc = sorted(s for s in cand if s in base)
    p = [s for s in sc if cand[s]["primary"] is not None and base[s]["primary"] is not None]
    g = [s for s in sc if cand[s]["guard"] is not None and base[s]["guard"] is not None]
    lp = [s for s in p if cand[s]["lpips"] is not None and base[s]["lpips"] is not None]
    if not p or not g:
        return {"status": "no scenes with both arms", "n_primary": len(p), "n_guard": len(g)}
    bp = B.paired_bootstrap([cand[s]["primary"] for s in p], [base[s]["primary"] for s in p])
    bg = B.paired_bootstrap([cand[s]["guard"] for s in g], [base[s]["guard"] for s in g])
    ld = float(np.mean([cand[s]["lpips"] - base[s]["lpips"] for s in lp]))
    out = {"gain_db": bp.mean_diff, "interval": (bp.lo, bp.hi), "n_primary": len(p), "guard_diff_db": bg.mean_diff,
           "n_guard": len(g), "lpips_diff": ld, "sigma": sigma}
    if sigma is None:
        out["verdict"] = None
        out["note"] = "needs S4"
    else:
        out["verdict"] = B.verdict(bp, bg, ld, sigma)
    return out


# ------------------------------------------------------------------------------------------------ percentile pictures
def nearest_rank(items, pct) -> tuple:
    """items = [(name, value)]; ascending by (value, name); rank = ceil(pct/100 * n), 1-based; ties -> first in name order."""
    if not items:
        raise DevTableError("no images to rank")
    srt = sorted(items, key=lambda t: (t[1], t[0]))
    k = max(1, math.ceil(pct / 100.0 * len(srt)))
    return srt[k - 1]


# ------------------------------------------------------------------------------------------------ seeds
def seed_block(arms, reg) -> dict:
    ss = reg.seed_scenes()
    rows, present = {}, 0
    for s in ss:
        vals = []
        for sd in SEEDS:
            a = arms.get((s, "off_path", sd), {})
            v = None
            if a.get("status") == "scored":
                v = a["summary"]["vals"]["a1"][HEADLINE][PRIMARY]["psnr"]
                if v is not None:
                    present += 1
            vals.append(v)
        rows[s] = vals
    total = len(ss) * len(SEEDS)
    out = {"scenes": ss, "values": rows, "present": present, "total": total, "sigma": None, "per_scene_sd": None}
    if present == total:
        sds = {s: B.seed_noise(rows[s]) for s in ss}
        out["per_scene_sd"] = sds
        out["sigma"] = float(np.mean(list(sds.values())))
    return out


# ------------------------------------------------------------------------------------------------ tables
def table1(arms, reg) -> dict:
    rows, a1p, nbp, diffs = [], [], [], []
    for s in reg.dev():
        off, on = arms[(s, "off_path", 0)], arms[(s, "on_path", 0)]
        r = {"scene": s, "capture_kind": reg.kind(s), "off_status": off["status"], "on_status": on["status"]}
        if off["status"] == "scored":
            so = off["summary"]
            v = so["vals"]
            bn = _best_null(so, PRIMARY)
            lp_null = v[bn[0]][HEADLINE][PRIMARY]["lpips"] if bn else None
            r |= {"depth_source": so["depth_source_masks"], "rule": so["rule"], "ratios": so["ratios"],
                  "n_primary": v["a1"][HEADLINE][PRIMARY]["n_images"],
                  "a1": {k: v["a1"][k][PRIMARY]["psnr"] for k in VARIANTS},
                  "best_null": {"name": bn[0], "psnr": bn[1]} if bn else None,
                  "oracle": v["oracle"][HEADLINE][PRIMARY]["psnr"] if "oracle" in v else None,
                  "stock_ref": next((v[k][HEADLINE][PRIMARY]["psnr"] for k in STOCK_KEYS if k in v), None),
                  "lpips_a1": v["a1"][HEADLINE][PRIMARY]["lpips"], "lpips_null": lp_null,
                  "registered": so["registered"], "given": so["given"], "false_claim": so["false_claim"],
                  "a1_failed": so["a1_failed"]}
            if v["a1"][HEADLINE][PRIMARY]["psnr"] is not None and bn:
                a1p.append(v["a1"][HEADLINE][PRIMARY]["psnr"])
                nbp.append(bn[1])
        if on["status"] == "scored":
            g = on["summary"]["vals"]["a1"][HEADLINE][GUARD]
            r["guard"] = {"psnr": g["psnr"], "n": g["n_images"], "a1_failed": on["summary"]["a1_failed"]}
        rows.append(r)
    mean = None
    if a1p:
        mean = {"n_scenes": len(a1p), "a1": _mean_ci(a1p), "best_null": _mean_ci(nbp),
                "diff": _boot(a1p, nbp)}
    return {"rows": rows, "mean": mean}


def _boot(c, b):
    r = B.paired_bootstrap(c, b)
    return {"mean": r.mean_diff, "lo": r.lo, "hi": r.hi, "n": r.n_scenes}


def _mean_ci(x):
    return _boot(x, [0.0] * len(x))


def table2(arms, reg) -> dict:
    scored = [s for s in reg.dev() if arms[(s, "off_path", 0)]["status"] == "scored"]
    bands = []
    for k, bk in enumerate(C.BAND_KEYS):
        a, n, used = [], [], []
        for s in scored:
            v = arms[(s, "off_path", 0)]["summary"]["vals"]
            x = v["a1"][HEADLINE][bk]
            nb = _best_null(arms[(s, "off_path", 0)]["summary"], bk)
            if x["n_images"] >= 1 and x["psnr"] is not None and nb is not None:
                a.append(x["psnr"])
                n.append(nb[1])
                used.append(s)
        row = {"band": M.BAND_NAMES[k], "mask": bk, "n_scenes": len(used), "too_few": len(used) < MIN_SCENES_BAND,
               "scenes": used}
        if used:
            row |= {"a1_mean": float(np.mean(a)), "null_mean": float(np.mean(n)), "diff": _boot(a, n)}
        bands.append(row)
    return {"bands": bands, "n_scored_scenes": len(scored), "range": explorable_range(bands, len(scored))}


def explorable_range(bands, n_scored) -> dict:
    """PREREG section 12. One scored scene: a description (A1 above the best null in every band so far), labelled so.
    Several: the interval lower bound above 0 in every band so far; a band behind fewer than 3 scenes, or with no data,
    is not counted as won and ends the walk (decided before any number existed)."""
    if n_scored == 0:
        return {"sentence": "no scored scene yet: no explorable range.", "widest": None, "tested": False}
    reached, stop = None, None
    for b in bands:
        if b["n_scenes"] == 0:
            stop = f"band {b['band']}: no counting image"
            break
        if n_scored >= 2 and b["too_few"]:
            stop = f"band {b['band']}: too few scenes ({b['n_scenes']})"
            break
        ok = (b["diff"]["lo"] > 0) if n_scored >= 2 else (b["diff"]["mean"] > 0)
        if not ok:
            stop = f"band {b['band']}: A1 not above the best null" + ("" if n_scored < 2 else " (lower bound not above 0)")
            break
        reached = b["band"]
    tested = n_scored >= 2
    lab = "tested over scenes (bootstrap lower bound)" if tested else "description of ONE scene - not a tested claim"
    where = f"up to the {reached} band" if reached else "in no band"
    sent = f"A1 beats the best do-nothing baseline {where} ({lab})" + (f"; walk stopped: {stop}" if stop else "") + "."
    return {"sentence": sent, "widest": reached, "tested": tested, "stopped": stop}


def rehearsals(arms, sigma) -> list[dict]:
    a1 = series(arms, "a1")
    out = []
    # A1 against itself: the gain is exactly 0, so row 1 holds for any sigma; sigma 0 is used only when S4 is not yet known.
    r = compare(a1, a1, 0.0 if sigma is None else sigma)
    r["name"] = "A1 against itself (a zero noise allowance stands in: a gain of exactly 0 is inside the noise whatever S4 turns out to be)" if sigma is None \
        else "A1 against itself"
    out.append(r)
    for name, cand in (("oracle against A1", series(arms, "oracle")), ("best null against A1", series(arms, "best_null"))):
        r = compare(cand, a1, sigma)
        r["name"] = name
        out.append(r)
    return out


def pictures(arms, reg, root=".") -> dict:
    out = {}
    for s in reg.dev():
        a = arms[(s, "off_path", 0)]
        if a["status"] != "scored":
            continue
        items = a["summary"]["a1_per_image_primary"]
        if not items:
            out[s] = {"note": "no image counts in the primary mask"}
            continue
        picks = {}
        for p in PERCENTILES:
            n, v = nearest_rank(items, p)
            strips = sorted(str(x) for x in (Path(root) / a["out"] / "strips").glob(f"{Path(n).stem}_*.png")) \
                if _exists(Path(root) / a["out"] / "strips") else []
            picks[f"p{p}"] = {"image": n, "psnr": v, "picture": strips[0] if strips else None}
        out[s] = picks
    return out


# ------------------------------------------------------------------------------------------------ slots
def _find_line(path, pattern) -> int | None:
    for i, ln in enumerate(_read(path).splitlines(), 1):
        if re.search(pattern, ln):
            return i
    return None


def _find_lines(path, pattern) -> list[int]:
    return [i for i, ln in enumerate(_read(path).splitlines(), 1) if re.search(pattern, ln)]


def slot_s1(root=".") -> str:
    cal = Path(root) / "docs/CALIBRATION.md"
    if not _exists(cal):
        return "open: docs/CALIBRATION.md not found"
    t = _read(cal)
    url = re.search(r"URL: (\S+)", t)
    fetched = re.search(r"fetched (\d{4}-\d{2}-\d{2})", t)
    pub = {n: re.search(rf"\| {n} \| ([\d.]+) \|", t) for n in ("Garden", "Bonsai")}
    runs = {}
    for n, d in (("garden", "calib_garden_30k"), ("bonsai", "calib_bonsai_30k")):
        p = Path(root) / "runs" / d / "metrics.json"
        if not _exists(p):
            return f"open: {p} not found"
        m = json.loads(_read(p))
        runs[n] = (m["steps"], m["mean"]["psnr"], d)
    lines = [f"The stock trainer is run for {runs['garden'][0]} steps (library defaults, seed 0). Calibration against the published gsplat "
             f"score on Mip-NeRF 360: garden {runs['garden'][1]:.3f} dB ours vs {pub['Garden'].group(1) if pub['Garden'] else '?'} published; "
             f"bonsai {runs['bonsai'][1]:.3f} dB vs {pub['Bonsai'].group(1) if pub['Bonsai'] else '?'}. Published numbers read from "
             f"{url.group(1) if url else '?'} (fetched {fetched.group(1) if fetched else '?'} via WebFetch, which summarises the page: "
             f"the page's own numbers were not read raw). One seed per scene."]
    return "\n".join(lines) + "\nFiles: docs/CALIBRATION.md, runs/calib_garden_30k/metrics.json, runs/calib_bonsai_30k/metrics.json"


def slot_s2(root=".") -> str:
    p = Path(root) / "runs/align_check/results.json"
    if not _exists(p):
        return f"open: {p} not found"
    d = json.loads(_read(p))
    cf = d["c_final_lr"]
    lr = d["chosen_lr"]
    r05 = d["d"]["0.5deg_0.5pct"]["by_lr"][str(lr)]["recovered_frac"]
    r2 = d["d"]["2.0deg_2pct"]["by_lr"][str(lr)]["recovered_frac"]

    def L(path, pat):
        n = _find_line(Path(root) / path, pat)
        return f"{path}:{n}" if n else f"{path}:?"
    nul, base_ = "afterframe/eval/nulls.py", "afterframe/methods/splat_model.py"
    paragraph = (
        "What the scorer does today (a description, not a proposal). Every method and null is scored in the three variants raw / colour / refined by "
        f"`score_own_core` ({L('afterframe/eval/run_scene.py', r'if m.differentiable:')}): the camera nudge "
        f"(`align.refine_test_pose`, which itself refuses a model that is not differentiable, {L('afterframe/eval/align.py', r'if not getattr.model, .differentiable.')}) is applied only to a method whose "
        "`differentiable` attribute is true, and then a colour map is fitted. A1, A2 (a subclass of A1), the oracle and stock-refposes are splat models "
        f"(`differentiable = True`, {L(base_, r'differentiable = True')}) and receive the nudge. floor ({L(nul, r'class FloorNull')}), N0, N1 and N1x4 "
        f"(`_FrameNull`, `differentiable = False`, {nul}:{'/'.join(map(str, _find_lines(Path(root) / nul, r'^    differentiable = False')[:2]))} for floor / frame nulls; their pictures are copied photos or re-projections that cannot be differentiated with respect to the camera) "
        f"receive NO nudge: for them the scorer sets the refined picture equal to the colour-fitted picture ({L('afterframe/eval/run_scene.py', r'imgs..refined.. = imgs..colour..')}), "
        "so their refined score is their colour-fit score and the colour map is the only help they get.")
    return (f"Nudge learning rate {lr} (100 steps, camera only; chosen on garden only, by the known-error test). On reference cameras, where there is "
            f"nothing to recover, the nudge adds {cf['gain_pose']:.3f} dB (pose only: raw {cf['raw']:.3f} -> {cf['pose']:.3f}) and "
            f"{cf['pose_colour'] - cf['colour']:.3f} dB on top of the colour fit ({cf['colour']:.3f} -> {cf['pose_colour']:.3f}). "
            f"Known-error test: it recovers {100 * r05:.1f}% of a 0.5 degree / 0.5% camera error and {100 * r2:.1f}% of a 2 degree / 2% one.\n\n{paragraph}\n"
            "Files: runs/align_check/results.json, afterframe/eval/run_scene.py, afterframe/eval/align.py, afterframe/eval/nulls.py, afterframe/methods/splat_model.py")


def s3_files(reg, root=".") -> list[str]:
    out = []
    for s in reg.dev():
        d = Path(root) / "runs/refgeom" / s / "mvs_compare"
        if _exists(d):
            out += sorted(str(p) for p in d.glob("*.json"))
    return out


def slot_s3(reg, root=".") -> tuple[str, bool]:
    files = s3_files(reg, root)
    if not files:
        return "open: comparison not run", False
    lines = []
    for f in files:
        d = json.loads(_read(f))
        keep = {k: v for k, v in d.items() if isinstance(v, (int, float, str, bool)) or v is None}
        lines.append(f"{f}: " + json.dumps(keep, sort_keys=True))
    return ("Second-depth-source comparison outputs (raw keys of each file; the trusted / not trusted outcome is the orchestrator's to state):\n"
            + "\n".join(lines)), True


def slot_s4(sb) -> str:
    if sb["sigma"] is None:
        return f"open: {sb['present']} of {sb['total']} runs"
    return (f"sigma = {sb['sigma']:.4f} dB: the standard deviation (n-1) over seeds 0, 1, 2 of A1's primary metric (refined), averaged over the "
            f"four seed scenes {', '.join(sb['scenes'])}. Files: the twelve scores.json named in the manifest.")


def slot_s5(reg) -> str:
    dev, val = reg.dev(), reg.val_names()
    return (f"DEV ({len(dev)} usable): {', '.join(dev)}. VAL ({len(val)} usable): {', '.join(val)} (names only as listed by the registry; "
            f"no VAL file was opened). Files: afterframe/ingest/registry.py")


def slot_s7(t2) -> str:
    parts = []
    for b in t2["bands"]:
        parts.append(f"{b['band']}: {b['n_scenes']}" + (" (too few scenes)" if b["too_few"] else ""))
    head = "" if t2["n_scored_scenes"] else "open: no scored scene yet. "
    return (head + "Scenes with at least one counting image per band (off-path arm, A1 and at least one null with data): " + "; ".join(parts)
            + f". Scored scenes: {t2['n_scored_scenes']}. Files: the off-path scores.json of each scored scene.")


# ------------------------------------------------------------------------------------------------ build / check / pages
def build(manifest, root=".", reg=None) -> dict:
    reg = reg or Registry()
    _READ_LOG.clear()
    mp = Path(manifest)
    rows = read_manifest(mp if mp.is_absolute() else Path(root) / mp)
    arms = collect(rows, reg, root)
    sb = seed_block(arms, reg)
    sigma = sb["sigma"]
    t1, t2 = table1(arms, reg), table2(arms, reg)
    s3, s3_ok = slot_s3(reg, root)
    n_main = sum(1 for k, a in arms.items() if k[2] == 0 and a["status"] == "scored")
    n_extra = sum(1 for k, a in arms.items() if k[2] > 0 and a["status"] == "scored")
    prereg = Path(root) / "docs/PREREG.md"
    sentence = None
    if _exists(prereg):
        buf = None
        for ln in _read(prereg).splitlines():
            if buf is None and "(the headline variant)" in ln:
                buf = [ln.strip()]
            elif buf is not None:
                if re.match(r"\s*\d+\. ", ln) or not ln.strip():
                    break
                buf.append(ln.strip())
        sentence = " ".join(buf) if buf else None
    if sentence is None or "refined" not in sentence:
        raise DevTableError("docs/PREREG.md section 7 no longer names 'refined' as the headline variant: the builder's HEADLINE is stale")
    reh = rehearsals(arms, sigma)
    slots = {"S1": slot_s1(root), "S2": slot_s2(root), "S3": s3, "S4": slot_s4(sb), "S5": slot_s5(reg), "S7": slot_s7(t2)}
    return {"set": "DEV", "units": UNITS, "n_arms_expected": sum(1 for k in arms if k[2] == 0), "n_arms_scored": n_main,
            "n_extra_expected": sum(1 for k in arms if k[2] > 0), "n_extra_scored": n_extra,
            "dev_scenes": reg.dev(), "seed_scenes": reg.seed_scenes(), "val_names": reg.val_names(),
            "arms": {f"{k[0]}/{k[1]}/seed{k[2]}": {kk: vv for kk, vv in a.items() if kk != "summary"} | (
                {"summary": a["summary"]} if a["status"] == "scored" else {}) for k, a in arms.items()},
            "table1": t1, "table2": t2, "seeds": sb, "rehearsals": reh, "pictures": pictures(arms, reg, root),
            "slots": slots, "s3_present": s3_ok, "headline_sentence": sentence, "files_read": dict(_READ_LOG)}


def missing(table) -> list[str]:
    out = []
    order = sorted(table["arms"].items(), key=lambda kv: (0 if kv[1]["status"] == "a1_failed_floor_unscored" else 1, kv[0]))
    for k, a in order:
        if a["status"] != "scored":
            out.append(f"{k}: {a['status'].replace('_', ' ')}" + (f" ({a.get('note')})" if a.get("note") else ""))
    if table["seeds"]["sigma"] is None:
        out.append(f"S4 seed noise: open: {table['seeds']['present']} of {table['seeds']['total']} runs")
    if not table["s3_present"]:
        out.append("S3 second-depth-source comparison: not run")
    return out


def f2(v, nd=2):
    return "-" if v is None else f"{v:.{nd}f}"


STATE_WORDS = ("scored", "floor (failed: <evidence>)", "environment failure \u2014 re-run needed", "scorer failed (ours)",
               "pending (<job id>)", "not submitted")
STATUS_TEXT = {"pending": "pending", "not_submitted": "not submitted", "job_failed": "job failed",
               "a1_failed_floor_unscored": "A1 failed - floor not scored yet",
               "environment_failure": "environment failure \u2014 re-run needed", "scorer_failed": "scorer failed (ours)",
               "not_scoreable": FC.NOT_SCOREABLE}


def state_word(a) -> str:
    """The one phrase a table cell and table.json carry for an arm (PREREG section 4: a failure is recorded as one)."""
    if a["status"] == "scored":
        sm = a["summary"]
        w = f"floor (failed: {_evidence_words(sm.get('floor_evidence'))})" if sm.get("a1_failed") else "scored"
        return w + (" - capped reference" if a.get("capped_reference") else "")
    if a["status"] == "pending":
        return f"pending ({a['job']})"
    return STATUS_TEXT.get(a["status"], a["status"])


def _cell(a):
    return a.get("state") or state_word(a)


def render_page(t, manifest_arg="runs/a1/manifest.tsv", out_arg="runs/dev_table") -> str:
    L = []
    L.append("# DEV table\n")
    L.append(f"Status: **{t['n_arms_scored']} of {t['n_arms_expected']} arms scored, {t['n_extra_scored']} of {t['n_extra_expected']} extra seed runs.** "
             "This is DEV only, one seed per scene except table 3, and the table decides nothing by itself: nothing here is a "
             "verdict, a freeze or a VAL/TEST number. Generated by `afterframe/eval/dev_table.py`; every cell comes from a file listed at the end.\n")
    L.append("What a cell without a score says (PREREG section 4; `table.json` carries the same words as `state`): **scored** a score file exists "
             "(\"capped reference\" added when the arm's mask folder holds `capped_reference.json`) · **floor (failed: evidence)** A1 produced no model "
             "(only N photos registered / no reconstruction in two camera runs / training failed in two queue jobs) and the scene is scored as the mean-colour floor · "
             "**environment failure \u2014 re-run needed** an out-of-memory error while OTHER programs held more than 3,072 MiB of the card: not the method's failure, never counted, run again · "
             "**scorer failed (ours)** the evaluator or its file reading broke after a model existed: our bug, not the method's · "
             "**pending (job id)** waiting, running, or failed once (a second counted failure is needed) · **not submitted** no row in the manifest.\n")
    L.append(f"Usable DEV scenes from the registry ({len(t['dev_scenes'])}): {', '.join(t['dev_scenes'])}.  "
             f"Seed scenes (computed by `sfm_dev.seed_scenes`): {', '.join(t['seed_scenes'])}.\n")
    L.append(f"Headline variant (PREREG section 7, quoted): \"{t['headline_sentence']}\" Scores are in dB and every per-image PSNR was capped at 60 dB before any mean. "
             "`refined` = camera nudge + colour map, `colour` = colour map only, `raw` = neither.\n")
    L.append("## Table 1 - one line per scene (headline = refined; off-path arm unless stated)\n")
    L.append("Columns: **kind** one-pass / two-pass capture; **masks depth** what depth source decided which pixels are 'observed'; **rule / ratio** how the off-path arm "
             "was cut and how far the held-out arc sits from the training cameras; **n** images counting in the primary mask (observed, novelty >= 15 degrees); "
             "**A1** the baseline on its own cameras: refined / colour / raw; **best null** the best do-nothing baseline (floor, N0, N1, N1x4) and its name; **oracle** model trained on all photos, "
             "a ceiling; **stock-ref** stock on reference cameras, a diagnostic and not the baseline; **guard** on-path arm, observed, novelty < 5 degrees; **LPIPS** masked LPIPS on the primary mask "
             "(A1 | best null, lower is better); **placed** share of training photos A1's cameras registered; **false claim** share of never-filmed pixels A1 shows as if filmed.\n")
    L.append("| scene | kind | masks depth | rule / ratio | n | A1 refined / colour / raw | best null | oracle | stock-ref (diagnostic) | guard | LPIPS A1 / null | placed | false claim |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in t["table1"]["rows"]:
        off = t["arms"][f"{r['scene']}/off_path/seed0"]
        on = t["arms"][f"{r['scene']}/on_path/seed0"]
        if off["status"] == "scored":
            ratio = ", ".join(f"{k.replace('ratio_', '')} {v:.2f}" for k, v in r["ratios"].items()) or "-"
            a1 = f"A1 failed -> {off['state'].split(' - capped')[0]}: " if r["a1_failed"] else ""
            a1 += " / ".join(f2(r["a1"][k]) for k in VARIANTS)
            bn = f"{f2(r['best_null']['psnr'])} ({r['best_null']['name']})" if r["best_null"] else "-"
            placed = f"{r['registered']} / {r['given']}" if r["registered"] is not None else "-"
            fc = f2(r["false_claim"], 3)
            cells = [r["scene"] + (" (capped reference)" if off.get("capped_reference") else ""), r["capture_kind"], str(r["depth_source"]), f"{r['rule']} {ratio}", str(r["n_primary"]), a1, bn,
                     f2(r["oracle"]), f2(r["stock_ref"]), "", f"{f2(r['lpips_a1'], 3)} / {f2(r['lpips_null'], 3)}", placed, fc]
        else:
            cells = [r["scene"], r["capture_kind"], "-", "-", "-", f"off-path: {_cell(off)}", "-", "-", "-", "", "-", "-", "-"]
        if on["status"] == "scored":
            g = r["guard"]
            cells[9] = (f"A1 failed -> {on['state'].split(' - capped')[0]}: " if g["a1_failed"] else "") + f"{f2(g['psnr'])} (n={g['n']})" + \
                (" (capped reference)" if on.get("capped_reference") else "")
        else:
            cells[9] = f"on-path: {_cell(on)}"
        L.append("| " + " | ".join(cells) + " |")
    m = t["table1"]["mean"]
    ns = sorted({k.split("/")[0] for k, a in t["arms"].items() if a["status"] == "not_scoreable"})
    if ns:    # step 58: left out of every mean, and the count is said
        L.append(f"\nNot scoreable (no reference geometry, PREREG section 3), left out of every mean: {', '.join(ns)} "
                 f"({len(t['table1']['rows']) - len(ns)} of {len(t['table1']['rows'])} usable DEV scenes can be scored).")
    if m:
        L.append(f"\nMean over the {m['n_scenes']} scene(s) with a scored off-path arm, with 95% bootstrap interval over scenes "
                 f"(10,000 resamples, seed 0; with one scene the interval is that scene's own value): A1 {f2(m['a1']['mean'])} [{f2(m['a1']['lo'])}, {f2(m['a1']['hi'])}] · "
                 f"best null {f2(m['best_null']['mean'])} [{f2(m['best_null']['lo'])}, {f2(m['best_null']['hi'])}] · "
                 f"A1 minus best null {f2(m['diff']['mean'])} [{f2(m['diff']['lo'])}, {f2(m['diff']['hi'])}].\n")
    else:
        L.append("\nMean: open - no scored scene yet.\n")
    L.append("## Table 2 - per novelty band (off-path arm)\n")
    L.append("Columns: **scenes** with at least one counting image in the band (slot S7; fewer than 3 = too few scenes); **A1**, **best null** = mean over those scenes "
             "(the best null is chosen per scene and band); **difference** A1 minus best null with its 95% interval over scenes.\n")
    L.append("| band (degrees) | scenes | A1 | best null | difference [interval] |")
    L.append("|---|---|---|---|---|")
    for b in t["table2"]["bands"]:
        if b["n_scenes"]:
            d = b["diff"]
            L.append(f"| {b['band']} | {b['n_scenes']}{' (too few scenes)' if b['too_few'] else ''} | {f2(b['a1_mean'])} | {f2(b['null_mean'])} | {f2(d['mean'])} [{f2(d['lo'])}, {f2(d['hi'])}] |")
        else:
            L.append(f"| {b['band']} | 0 (too few scenes) | - | - | - |")
    L.append(f"\nExplorable range (PREREG section 12): {t['table2']['range']['sentence']}\n")
    L.append("## Table 3 - seeds (A1, off-path, primary, refined)\n")
    sb = t["seeds"]
    L.append("| scene | seed 0 | seed 1 | seed 2 | standard deviation |")
    L.append("|---|---|---|---|---|")
    for s in sb["scenes"]:
        v = sb["values"][s]
        sd = f2(sb["per_scene_sd"][s], 3) if sb["per_scene_sd"] else "open"
        L.append(f"| {s} | " + " | ".join(f2(x) if x is not None else "pending" for x in v) + f" | {sd} |")
    if sb["sigma"] is None:
        L.append(f"\nSeed noise (slot S4): open: {sb['present']} of {sb['total']} runs. No partial figure is printed.")
    else:
        L.append(f"\nSeed noise (slot S4) = {sb['sigma']:.4f} dB. Formula: `bootstrap.seed_noise` = sample standard deviation (n-1) over the three seeds per scene, "
                 "then the plain mean over the four seed scenes.")
    L.append("")
    L.append("## Instrument rehearsals - checks of the verdict code on DEV, NOT results\n")
    for r in t["rehearsals"]:
        if r.get("verdict") is None:
            L.append(f"- {r['name']}: skipped ({r.get('note') or r.get('status')})")
        else:
            v = r["verdict"]
            L.append(f"- {r['name']}: label `{v['verdict']}` (gain {f2(v['gain_db'])} dB, interval [{f2(v['interval'][0])}, {f2(v['interval'][1])}], "
                     f"guard {f2(r['guard_diff_db'])} dB, LPIPS diff {f2(r['lpips_diff'], 3)}, scenes {r['n_primary']} / {r['n_guard']})")
    L.append("\n## Pictures by rule (PREREG section 17: the images at the 25th, 50th, 75th percentile of A1's per-image primary metric, nearest rank, ties to name order)\n")
    if not t["pictures"]:
        L.append("No scored scene yet.")
    for s, p in t["pictures"].items():
        if "note" in p:
            L.append(f"- {s}: {p['note']}")
            continue
        L.append(f"- {s}: " + "; ".join(f"{k} = {v['image']} ({f2(v['psnr'])} dB, " + (f"picture {v['picture']}" if v['picture'] else "no saved picture") + ")" for k, v in p.items()))
    L.append("\nThe scorer saves strips only for the two images with the most primary-mask pixels, so a percentile image usually has no picture yet (a gap, see the report).\n")
    L.append("## Still missing\n")
    ms = missing(t)
    L += [f"- {x}" for x in ms] if ms else ["- nothing: the table is complete."]
    L.append("\n## Refresh\n")
    L.append(f"`taskset -c 0-3 nice -n 10 .venv/bin/python -m afterframe.eval.dev_table --manifest {manifest_arg} --out {out_arg}`  "
             "(add `--check` for the freeze gate: exit 0 only when all 22 + 8 runs, sigma and S3 are present, else exit 4 and one line per missing thing).\n")
    L.append("## Files read (sha256, first 12 characters)\n")
    L += [f"- `{p}` {h}" for p, h in sorted(t["files_read"].items())]
    return "\n".join(L) + "\n"


def render_slots(t) -> str:
    out = ["# Proposed PREREG slot text (a proposal: only the orchestrator edits PREREG)\n"]
    for k in ("S1", "S2", "S3", "S4", "S5", "S7"):
        out.append(f"## {k}\n{t['slots'][k]}\n")
    return "\n".join(out)


def _js(o):
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, tuple):
        return list(o)
    raise TypeError(type(o))


def main(argv=None, reg=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default="runs/a1/manifest.tsv")
    ap.add_argument("--out", default="runs/dev_table")
    ap.add_argument("--page", default="docs/DEV_TABLE.md")
    ap.add_argument("--root", default=".")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        t = build(a.manifest, a.root, reg)
    except DevTableRefusal as e:
        print(f"REFUSED: {e}")
        return 2
    except DevTableError as e:
        print(f"STOP: {e}")
        return 3
    root = Path(a.root)
    out = root / a.out
    out.mkdir(parents=True, exist_ok=True)
    (out / "table.json").write_text(json.dumps(t, indent=1, default=_js, allow_nan=False))
    (out / "prereg_slots.md").write_text(render_slots(t))
    page = root / a.page
    page.parent.mkdir(parents=True, exist_ok=True)
    page.write_text(render_page(t, a.manifest, a.out))
    print(f"{t['n_arms_scored']} of {t['n_arms_expected']} arms scored, {t['n_extra_scored']} of {t['n_extra_expected']} extra seed runs")
    if a.check:
        ms = missing(t)
        for x in ms:
            print(f"MISSING {x}")
        return 4 if ms else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
