"""AI repaint of the guess model as a scored FILE arm (run pq-20261114-guess, DESIGN_P section 3; package PE). Label: "plausible, unverified".

What the viewer's `&repaint=1` shows when the camera rests away from the filmed path is P = Difix(G's plain picture), no reference photo,
one step, seed 0, run at 1024 x 576. What is scored here matches the viewer in the model call only (same difix_run.py, no reference, one step,
seed 0, LANCZOS in to 1024 x 576). It differs in two places: the input G is the gsplat checkpoint render (as in J2), while the viewer draws G with the
browser renderer of the exported bundle; and the answer is resized back to 957 x 537 by LANCZOS here, while the viewer shows it as a bilinear-filtered
GPU texture. Their agreement is not measured. This tool turns that picture into files the frozen evaluator scores
(`holdout import` + `holdout score --files`, commit bb660df, never changed) and reports them beside the faithful model `cur@s0` and the
plain guess arm `guess` of the stored J2 root. Every repainted picture is AI-generated: the arm is a control (file arm, training
unknown) and never enters the faithful table, the primary verdict or the Reliable View Volume.

Subcommands (the jobs of .pq/pq-20261114-guess/bin/submit_repaint.sh):
  render      GPU  F and G at the fold's benchmark cameras (957 x 537), the evaluator's own loader / pose / render call, 8-bit PNG
                   (the rounding of tools/guess_share.py) + manifest.json (sha256 of every file)
  difix-list  CPU  the Difix job list: every G render + F at the sheet views; inputs checked against the manifest, never a photo
  check-difix CPU  the Difix log(s) against the list: seed 0, no reference, 1024 x 576, back to the render size, each job once
  resample    CPU  the resample null G1rs: G -> LANCZOS 1024 x 576 -> LANCZOS back (Difix's resizes without the model)
  compare     CPU  two picture folders (or two files): largest difference in 1/255 (flag (c): service against batch tool)
  share       CPU  the viewer's rule with P in place of G: shown = r F + (1 - r) P, marked where max RGB |shown - F| > 0.02
                   (and > 5/255, LOG_DRAFT G2); r from afterframe.guess.proxy, checked against J3 (tools/guess_share.py)
                   (the viewer's FIRST rule, today ?repaint=band. Since G2b, 2026-11-14, ?repaint=1 repaints only where r = 0:
                   for 0 < r < 1 this table says what the band mode shows, not the default)
  report      CPU  merge the new score call with J2 (nulls must be bit-identical), paired differences, known answers, the G2
                   flags (a)-(d), the G2 predictions, contact sheet photo | F | G | repaint of G | repaint of F | marked

Which pixels reach the repaint: only renders of the two models at test POSES (checkpoints + the fold scene's COLMAP cameras); every
Difix input is checked by sha256 against the render manifest and refused when it lies under a photo folder. Held-out photos are read
only by the evaluator when it scores and by the report's contact-sheet column.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guess_report as GR       # noqa: E402  (tools/: paired differences, the evaluator's summarize, coverage)
import guess_share as GS        # noqa: E402  (tools/: composite, marked share, tint, proxy checks)

LABEL = "plausible, unverified"
TAG = "one room, one seed, one fold: descriptive"
ARM, FILE, RESAMPLE, LIVE = "repaintG", "G1file", "G1rs", "G1rt"     # repaint of G; 8-bit file of G; resample null of G; G re-scored live
BASE, PLAIN = "cur@s0", "guess"
NULLS = ("floor", "N0")
TAKE = (BASE, PLAIN)                                       # the arms taken from the stored J2 root
DIFIX_SIZE = (1024, 576)                                   # (W, H) the model runs at
LPIPS_DROP = 0.015                                         # flag (a): LPIPS must be lower than cur@s0 by at least this
COLOUR_FLOOR = -0.5                                        # flag (a): colour-fitted more than 0.5 dB below plain G
NULL_TOL = 1e-9
MARK_5 = 5.0 / 255.0                                       # LOG_DRAFT G2's marking ("difference to F above 5/255")
HEAD_KEYS = ("set", "evaluator", "scene", "list_sha256", "reference_depth")
FILE_TOL = {"psnr_mean": 0.01, "psnr_max": 0.1, "lpips_mean": 0.002}
PREDICTION = {"lpips_off": (-0.06, -0.02), "colour_off": (0.2, 1.0), "raw_off": (-0.3, 0.6), "raw_on": (-4.5, -1.5),
              "share_off": (0.70, 0.95)}               # LOG_DRAFT G2, written 12:56 EST before any repaint of G existed
MAIN = Path(os.environ.get("AF_MAIN", "/home/star/Projects/Afterframe"))
REPO = Path(__file__).resolve().parents[1]
FENCES = ("runs/make", "data", "third_party")


class RepaintError(Exception):
    pass


def _sha(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _read_list(p):
    return [l.strip() for l in Path(p).read_text().splitlines() if l.strip()]


def _png(path):
    from PIL import Image
    with Image.open(path) as im:
        a = np.asarray(im)
    if a.dtype != np.uint8 or a.ndim != 3 or a.shape[2] != 3:
        raise RepaintError(f"{path}: need an 8-bit RGB picture, got {a.dtype} {a.shape}")
    return a


def _save(path, arr_u8):
    from PIL import Image
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.ascontiguousarray(arr_u8)).save(path)


# ------------------------------------------------------------------------------------------------ pixels
def to_u8(x) -> np.ndarray:
    """0..1 float -> uint8, the rounding of guess_share._save_png (round half to even)."""
    return (np.clip(np.asarray(x, float), 0, 1) * 255).round().astype(np.uint8)


def resample_null(a, size=DIFIX_SIZE) -> np.ndarray:
    """The resizes Difix's batch tool applies, without the model: LANCZOS to `size` (W, H) and LANCZOS back."""
    from PIL import Image
    a = np.asarray(a, np.uint8)
    h, w = a.shape[:2]
    return np.asarray(Image.fromarray(a).resize(tuple(size), Image.LANCZOS).resize((w, h), Image.LANCZOS))


def shown_share(F, P, r) -> dict:
    """The viewer's composite with the repaint P in place of G (DESIGN_P): d = max RGB |shown - F| = (1 - r) |P - F|."""
    _, d = GS.composite(F, P, r)
    _, ds = GS.composite(GS.area_small(F), GS.area_small(P), r)
    return {"share": GS.marked_share(d), "share_5_255": GS.marked_share(d, MARK_5), "share_64x36": GS.marked_share(ds),
            "mean_d": float(d.mean()) if d.size else 0.0}


# ------------------------------------------------------------------------------------------------ fences
def refuse_out(p) -> Path:
    """Resolved output path; refused under runs/make, data or third_party (of the main checkout or of this worktree)."""
    q = Path(p).resolve()
    for root in {MAIN.resolve(), REPO.resolve()}:
        for f in FENCES:
            fz = (root / f).resolve()
            if q == fz or fz in q.parents:
                raise RepaintError(f"this tool never writes under {fz}: {q}")
    return q


def _inside(p, root) -> bool:
    p, root = Path(p).resolve(), Path(root).resolve()
    return p == root or root in p.parents


# ------------------------------------------------------------------------------------------------ Difix job list and its log
def difix_lines(views, render_dir, difix_dir, sheet_views, manifest, photo_dirs=(), f_all=False, skip_g=False) -> list:
    """noref job lines IN<TAB>OUT: G at every view -> difix/repaintG/<stem>.png, then F at the sheet views -> difix/repaintF/.
    Every input must be a render of the manifest (same sha256), inside the render folder and outside every photo folder.
    X42: f_all = F at EVERY view (not only the sheet views), skip_g = leave the G lines out; both off = the list of package PE, unchanged."""
    render_dir, difix_dir = Path(render_dir).resolve(), Path(difix_dir).resolve()
    mv, files = list(manifest["views"]), dict(manifest["files"])
    stray = [v for v in views if v not in mv]
    if stray:
        raise RepaintError(f"view(s) {stray[:3]} not in the render manifest ({len(mv)} views)")
    bad = [] if f_all else [v for v in sheet_views if v not in views]
    if bad:
        raise RepaintError(f"sheet view(s) {bad[:3]} are not among the rendered views")
    photos = [Path(p).resolve() for p in photo_dirs]
    lines = []
    groups = ([] if skip_g else [("G", list(views), "repaintG")]) + [("F", list(views) if f_all else list(sheet_views), "repaintF")]
    for tag, vs, od in groups:
        for v in vs:
            st = Path(v).stem
            rel = f"{tag}/{st}.png"
            src = (render_dir / rel).resolve()
            for ph in photos:
                if _inside(src, ph):
                    raise RepaintError(f"input {src} lies under the photo folder {ph}: a photo never reaches the repaint")
            if render_dir not in src.parents:
                raise RepaintError(f"input {src} is not inside the render folder {render_dir}")
            if rel not in files:
                raise RepaintError(f"{rel} is not in the render manifest")
            if not src.is_file():
                raise RepaintError(f"missing render {src}")
            if _sha(src) != files[rel]:
                raise RepaintError(f"{src}: sha256 differs from the render manifest (changed after rendering)")
            lines.append(f"{src}\t{difix_dir / od / (st + '.png')}")
    return lines


def check_difix_log(logs, lines, size) -> list:
    """Problems of difix_run.py log(s) against the job lines (empty = every line ran once, as the viewer's call does).
    `logs`: one log dict or a list (a resumed --skip-existing run writes a second log); size = (W, H) of the renders."""
    logs = [logs] if isinstance(logs, dict) else list(logs)
    W, H = int(size[0]), int(size[1])
    back = "none (same size)" if (W, H) == tuple(DIFIX_SIZE) else "LANCZOS"
    want = {}
    for l in lines:
        i, o = l.split("\t")
        want[(i, o)] = 0
    probs = []
    for k, lg in enumerate(logs):
        if lg.get("seed") != 0:
            probs.append(f"log {k}: seed {lg.get('seed')!r}, the viewer's call uses seed 0")
        if lg.get("size_arg") != f"{DIFIX_SIZE[0]}x{DIFIX_SIZE[1]}":
            probs.append(f"log {k}: size_arg {lg.get('size_arg')!r}, expected {DIFIX_SIZE[0]}x{DIFIX_SIZE[1]}")
        if "num_inference_steps=1" not in str(lg.get("call")) or "guidance_scale=0.0" not in str(lg.get("call")):
            probs.append(f"log {k}: call {lg.get('call')!r} is not the one-step call")
        for j in lg.get("jobs") or []:
            key = (str(j.get("input")), str(j.get("out")))
            if key not in want:
                probs.append(f"log {k}: job {key[1]} is not in the job list")
                continue
            want[key] += 1
            name = Path(key[1]).name
            if want[key] == 2:
                probs.append(f"{name}: logged twice")
            if j.get("ref") is not None:
                probs.append(f"{name}: a reference picture {j['ref']} was used (noref only)")
            if list(j.get("input_size") or []) != [W, H]:
                probs.append(f"{name}: input_size {j.get('input_size')}, the renders are {W}x{H}")
            if list(j.get("model_ran_at") or []) != list(DIFIX_SIZE):
                probs.append(f"{name}: model_ran_at {j.get('model_ran_at')}, expected {list(DIFIX_SIZE)}")
            if back == "LANCZOS" and f"LANCZOS to {DIFIX_SIZE[0]}x{DIFIX_SIZE[1]}" not in str(j.get("resize_in")):
                probs.append(f"{name}: resize_in {j.get('resize_in')!r}")
            if j.get("resize_back") != back:
                probs.append(f"{name}: resize_back {j.get('resize_back')!r}, expected {back} (back to {W}x{H})")
    missing = [o for (_i, o), n in want.items() if n == 0]
    if missing:
        probs.append(f"{len(missing)} job(s) with no log entry, e.g. {[Path(m).name for m in missing[:2]]}")
    return probs


# ------------------------------------------------------------------------------------------------ compare pictures
def _diff(a, b):
    if a.shape != b.shape:
        raise RepaintError(f"shapes differ: {a.shape} and {b.shape}")
    d = np.abs(a.astype(np.int16) - b.astype(np.int16))
    return int(d.max()) if d.size else 0, float(d.mean()) if d.size else 0.0, int((d.max(-1) > 0).sum())


def compare_dirs(a, b) -> dict:
    a, b = Path(a), Path(b)
    for p in (a, b):
        if not p.is_dir():
            raise RepaintError(f"folder {p} is missing")
    names = sorted(x.name for x in a.glob("*.png"))
    if not names:
        raise RepaintError(f"no PNG in {a}")
    lost = [n for n in names if not (b / n).is_file()]
    if lost:
        raise RepaintError(f"{len(lost)} picture(s) missing in {b}, e.g. {lost[:2]}")
    mx, means, px = 0, [], 0
    for n in names:
        m, mean, k = _diff(_png(a / n), _png(b / n))
        mx, px = max(mx, m), px + k
        means.append(mean)
    return {"a": str(a), "b": str(b), "n": len(names), "max_diff_255": mx, "mean_abs_255": float(np.mean(means)),
            "differing_pixels": px, "within_1_255": mx <= 1}


def compare_files(a, b) -> dict:
    for p in (a, b):
        if not Path(p).is_file():
            raise RepaintError(f"picture {p} is missing")
    m, mean, k = _diff(_png(a), _png(b))
    return {"a": str(a), "b": str(b), "n": 1, "max_diff_255": m, "mean_abs_255": mean, "differing_pixels": k, "within_1_255": m <= 1}


# ------------------------------------------------------------------------------------------------ merging two score calls
def _leaves(x, pre=()):
    if isinstance(x, dict):
        for k in sorted(x):
            yield from _leaves(x[k], pre + (str(k),))
    elif isinstance(x, (list, tuple)):
        for i, y in enumerate(x):
            yield from _leaves(y, pre + (str(i),))
    else:
        yield pre, x


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _maxdiff(a, b, what):
    """Largest |a - b| over the leaves of two nested values; a different structure or a different non-number raises."""
    la, lb = dict(_leaves(a)), dict(_leaves(b))
    if la.keys() != lb.keys():
        raise RepaintError(f"{what}: the two score calls hold different fields, e.g. {sorted(set(la) ^ set(lb))[:2]}")
    m = 0.0
    for k, x in la.items():
        y = lb[k]
        if x is None or y is None or not (_num(x) and _num(y)):
            if x != y:
                raise RepaintError(f"{what} {'/'.join(k)}: {x!r} and {y!r}")
            continue
        x, y = float(x), float(y)
        if math.isnan(x) and math.isnan(y):
            continue
        d = abs(x - y) if math.isfinite(x - y) else (0.0 if x == y else math.inf)
        m = max(m, d)
    return m


def _head(F):
    s = json.loads(Path(F["scores_path"]).read_text())
    return {k: s.get(k) for k in HEAD_KEYS}


def merge_folds(Fn, Fo, take=TAKE, heads=None):
    """One fold dict (holdout_verdict.load_fold's shape) from the new score call Fn and the stored call Fo: every label of Fn plus
    the labels `take` of Fo. Refused unless both calls are one protocol: same head fields, evaluator, views, view types, time
    blocks, counted masks and BIT-IDENTICAL nulls (floor, N0) -> (merged, identity record). The inputs are not changed."""
    hn, ho = heads if heads is not None else (_head(Fn), _head(Fo))
    for k in HEAD_KEYS:
        if hn.get(k) != ho.get(k):
            raise RepaintError(f"the two score calls differ in {k!r}: {hn.get(k)!r} / {ho.get(k)!r}")
    if Fn.get("evaluator") != Fo.get("evaluator") or Fn.get("nudge") != Fo.get("nudge"):
        raise RepaintError("the two score calls differ in evaluator or nudge")
    absent = [lb for lb in take if lb not in Fo["rows"]]
    if absent:
        raise RepaintError(f"label(s) {absent} are not in the stored call {Fo['views_path']}")
    clash = [lb for lb in take if lb in Fn["rows"] or any(lb in (r.get("methods") or {}) for r in Fn["recs"].values())]
    if clash:
        raise RepaintError(f"label(s) {clash} are in both score calls: the merge takes them from one only")
    if set(Fn["recs"]) != set(Fo["recs"]) or Fn["vtype"] != Fo["vtype"]:
        d = sorted(set(Fn["recs"]) ^ set(Fo["recs"])) or sorted(v for v in Fn["vtype"] if Fn["vtype"][v] != Fo["vtype"].get(v))
        raise RepaintError(f"the two score calls score other views or view types, e.g. {d[:3]}")
    if Fn["block"] != Fo["block"]:
        d = sorted(v for v in set(Fn["block"]) | set(Fo["block"]) if Fn["block"].get(v) != Fo["block"].get(v))
        raise RepaintError(f"time blocks differ between the two score calls, e.g. {d[:3]}")
    for v, rn in Fn["recs"].items():
        ro = Fo["recs"][v]
        if list(rn.get("counted") or []) != list(ro.get("counted") or []):
            raise RepaintError(f"view {v}: counted masks differ ({rn.get('counted')} / {ro.get('counted')}): other masks")
        if "frac" in rn and "frac" in ro and _maxdiff(rn["frac"], ro["frac"], f"view {v} mask fractions") > NULL_TOL:
            raise RepaintError(f"view {v}: mask fractions differ: other masks")
    nd = {}
    for lb in NULLS:
        for nm, F in (("new", Fn), ("stored", Fo)):
            if lb not in F["rows"]:
                raise RepaintError(f"null {lb} is absent from the {nm} score call")
        m = _maxdiff(Fn["rows"][lb], Fo["rows"][lb], f"null {lb} rows")
        for v in Fn["recs"]:
            for part in ("methods", "unobserved", "whole_psnr", "view"):
                a, b = (Fn["recs"][v].get(part) or {}).get(lb), (Fo["recs"][v].get(part) or {}).get(lb)
                m = max(m, _maxdiff(a, b, f"null {lb} {part} of {v}"))
        if m > NULL_TOL:
            raise RepaintError(f"null {lb} differs by {m:g} between the two score calls (needs <= {NULL_TOL:g}): not one protocol")
        nd[lb] = float(m)
    M = {k: copy.deepcopy(v) for k, v in Fn.items() if k not in ("rows", "recs", "labels", "seeds", "info")}
    M["rows"] = {lb: copy.deepcopy(r) for lb, r in Fn["rows"].items()}
    M["rows"].update({lb: copy.deepcopy(Fo["rows"][lb]) for lb in take})
    M["labels"] = {k: lb for k, lb in Fn["labels"].items() if lb in Fn["rows"]}
    for k, lb in Fo["labels"].items():
        if lb in take:
            if k in M["labels"] and M["labels"][k] != lb:
                raise RepaintError(f"arm {k[0]} seed {k[1]} is {M['labels'][k]!r} in the new call and {lb!r} in the stored one")
            M["labels"][k] = lb
    arms_o = {k[0] for k, lb in Fo["labels"].items() if lb in take}
    M["info"] = {a: copy.deepcopy(i) for a, i in Fn["info"].items() if a not in arms_o}
    M["info"].update({a: copy.deepcopy(Fo["info"][a]) for a in arms_o if a in Fo["info"]})
    seeds = {}
    for a, s in M["labels"]:
        seeds.setdefault(a, set()).add(s)
    M["seeds"] = {a: sorted(s) for a, s in seeds.items()}
    M["recs"] = {}
    for v, rn in Fn["recs"].items():
        rec = copy.deepcopy(rn)
        ro = Fo["recs"][v]
        for part in ("methods", "unobserved", "whole_psnr", "view", "pose_info"):
            if part in ro:
                rec.setdefault(part, {}).update({lb: copy.deepcopy(ro[part][lb]) for lb in take if lb in ro[part]})
        M["recs"][v] = rec
    M["merged_from"] = {"new": [str(Fn["scores_path"]), str(Fn["views_path"])], "stored": [str(Fo["scores_path"]), str(Fo["views_path"])],
                        "taken": list(take)}
    return M, {"pass": True, "nulls_max_abs_diff": nd, "tolerance": NULL_TOL, "head_keys": list(HEAD_KEYS)}


# ------------------------------------------------------------------------------------------------ known answers, flags, predictions
def file_vs_arm(F, a, b, tol=FILE_TOL) -> dict:
    """Known answer: arm `a` (8-bit files of a model's renders) against `b` (the same model scored live), per view, every key."""
    out = {"a": a, "b": b, "tolerance": dict(tol)}
    ok = True
    for key in GR.KEYS:
        d = []
        for v, r in F["rows"].get(a, {}).items():
            q = F["rows"].get(b, {}).get(v)
            if q is None or r.get(key) is None or q.get(key) is None:
                continue
            x = float(r[key]) - float(q[key])
            if math.isfinite(x):
                d.append(abs(x))
        s = {"n": len(d), "max_abs": float(max(d)) if d else None, "mean_abs": float(np.mean(d)) if d else None}
        if not d:
            ok = False
        elif key.startswith("psnr"):
            ok = ok and s["mean_abs"] < tol["psnr_mean"] and s["max_abs"] < tol["psnr_max"]
        else:
            ok = ok and s["mean_abs"] < tol["lpips_mean"]
        out[key] = s
    out["n_views_a"] = len(F["rows"].get(a, {}))
    out["pass"] = bool(ok)
    return out


def g2_readings(*, off_lpips_vs_base, off_colour_vs_plain, on_marked, on_n, service=None) -> list:
    """LOG_DRAFT G2 flags, fixed 12:56 EST before data. Never "better" or "truer"."""
    lp, col = off_lpips_vs_base, off_colour_vs_plain
    out = []
    holds = lp is None or col is None or not (lp <= -LPIPS_DROP) or col < COLOUR_FLOOR
    if holds:
        out.append({"code": "a", "status": "holds", "blocks_merge": False,
                    "text": f"does not help: off-path LPIPS against {BASE} {GR._f(lp, '{:+.4f}')} (needs to be lower by at least "
                            f"{LPIPS_DROP}), colour-fitted PSNR against plain G {GR._f(col)} dB (floor {COLOUR_FLOOR}); "
                            "the &repaint=1 switch stays an experiment"})
    else:
        out.append({"code": "a", "status": "not triggered", "blocks_merge": False,
                    "text": f"not triggered: off-path LPIPS against {BASE} {lp:+.4f} (lower by at least {LPIPS_DROP}), colour-fitted "
                            f"PSNR against plain G {col:+.3f} dB (not below {COLOUR_FLOOR}); looks closer by these numbers, not "
                            f"verified ({LABEL}; one seed, one fold)"})
    if on_marked:
        out.append({"code": "b", "status": "failed", "blocks_merge": True,
                    "text": f"{on_marked} of {on_n} on-path test views have r < 1: the viewer would repaint the filmed path; "
                            "a bug, nothing merges until it is fixed"})
    else:
        out.append({"code": "b", "status": "passed", "blocks_merge": False,
                    "text": f"nothing is repainted on the filmed path: 0 of {on_n} on-path test views have r < 1 (viewer proxy)"})
    if service is None:
        out.append({"code": "c", "status": "not_checked", "blocks_merge": True,
                    "text": "NOT CHECKED: no comparison of the service's output with the batch tool's; nothing merges until it is"})
    elif service.get("within_1_255"):
        out.append({"code": "c", "status": "passed", "blocks_merge": False,
                    "text": f"the service's output equals the batch tool's within 1/255 (largest difference {service['max_diff_255']}/255 "
                            f"over {service['n']} picture(s), {service.get('path')}); scope: {service.get('scope', 'as compared')}"})
    else:
        out.append({"code": "c", "status": "failed", "blocks_merge": True,
                    "text": f"the service's output differs from the batch tool's by {service.get('max_diff_255')}/255 "
                            f"({service.get('path')}): the scored arm is not what the viewer shows"})
    out.append({"code": "d", "status": "not_checked", "blocks_merge": True,
                "text": "NOT CHECKED here: with the switch off the viewer makes no request and draws today's picture; this "
                        "package scores files and opens no viewer (the viewer package's check decides; the switch does not merge "
                        "until it is checked)"})
    for x in out:
        x["line"] = f"({x['code']}) {x['status']}: {x['text']}"
    return out


def prediction_check(values) -> list:
    out = []
    for item, (lo, hi) in PREDICTION.items():
        v = values.get(item)
        out.append({"item": item, "value": v, "range": [lo, hi], "inside": v is not None and lo <= v <= hi})
    return out


# ------------------------------------------------------------------------------------------------ the GPU part: renders
def cmd_render(a) -> int:
    import torch
    from afterframe.eval import align
    from afterframe.eval import holdout as H
    from afterframe.methods import a2
    out = refuse_out(a.out)
    if out.exists():
        raise RepaintError(f"{out} exists (a rerun gets a new folder)")
    es, lists = H.load_eval_scene(a.scene, a.images), H.read_fold_lists(a.scene)
    test = H.test_views(lists)
    views = _read_list(a.views)
    if sorted(views) != sorted(test) or len(set(views)) != len(views):
        raise RepaintError(f"{a.views} ({len(views)}) is not the fold's test list ({len(test)})")
    sheet = list(json.loads(Path(a.sheet_from).read_text())["sheet_views"]) if a.sheet_from else []
    if a.first:
        views = views[:a.first] + [v for v in sheet if v not in views[:a.first]]
    runs, cfgs = {"F": Path(a.f_run), "G": Path(a.g_run)}, {}
    for tag, run in runs.items():
        cfg = json.loads((run / "config.json").read_text())
        leak = sorted(set(cfg["train_names"]) & set(test))
        if leak:
            raise RepaintError(f"{tag} ({run}) trained on test view(s) {leak[:3]}")
        cfgs[tag] = cfg
    if set(cfgs["G"]["train_names"]) != set(cfgs["F"]["train_names"]):
        raise RepaintError("G's train names differ from F's: not this F's guess model")
    if Path(cfgs["G"]["scene"]).resolve() != Path(cfgs["F"]["scene"]).resolve() or Path(cfgs["F"]["scene"]).resolve() != Path(a.scene).resolve():
        raise RepaintError(f"scenes differ: F {cfgs['F']['scene']}, G {cfgs['G']['scene']}, scored {a.scene}")
    dev = torch.device(a.device)
    W, Hh = es.width, es.height
    ident = align.Sim3(1.0, np.eye(3), np.zeros(3))
    t0 = time.time()
    files, info = {}, {}
    out.mkdir(parents=True)
    for tag, run in runs.items():
        m = a2.load(run, list(cfgs[tag]["train_names"]), dev)        # the evaluator's loader (holdout.load_splat_arm)
        info[tag] = {"run": str(run.resolve()), "ckpt_sha256": _sha(run / "ckpt.pt"), "train_n": len(cfgs[tag]["train_names"]),
                     "splats": int(len(m.splats["means"])), "rasterize_mode": cfgs[tag].get("rasterize_mode", "classic"),
                     "camera_frame_max_abs_diff": H.same_frame(m, es)}
        (out / tag).mkdir()
        with torch.no_grad():
            for v in views:
                i = es.index(v)
                w2c = align.ref_pose_in_method_frame(ident, es.w2c[i])           # run_scene.score_own_core's pose
                rgb = m.render(es.K[i], w2c, W, Hh)["rgb"].detach().float().clamp(0, 1).cpu().numpy()
                p = out / tag / f"{Path(v).stem}.png"
                _save(p, to_u8(rgb))
                files[f"{tag}/{p.name}"] = _sha(p)
        del m
        torch.cuda.empty_cache() if dev.type == "cuda" else None
    peak = round(torch.cuda.max_memory_reserved() / 2**30, 2) if dev.type == "cuda" else 0.0
    doc = {"version": 1, "tool": "tools/guess_repaint_eval.py render", "label": LABEL, "scene": str(Path(a.scene).resolve()),
           "size": [W, Hh], "views": views, "sheet_views": sheet, "runs": info, "files": files,
           "renderer": "methods.a2.load + render(K, align.ref_pose_in_method_frame(identity, w2c), W, H)['rgb'].clamp(0, 1) "
                       "(run_scene.score_own_core), 8-bit by round()",
           "reads": "checkpoints, config.json, the fold scene's COLMAP cameras and lists; no photo",
           "seconds": round(time.time() - t0, 1), "peak_reserved_gib": peak}
    (out / "manifest.json").write_text(json.dumps(doc, indent=1))
    print(f"render: {len(views)} views x F, G at {W}x{Hh} in {doc['seconds']} s, peak {peak} GiB -> {out}")
    return 0


# ------------------------------------------------------------------------------------------------ CPU subcommands
def cmd_difix_list(a) -> int:
    man = json.loads((Path(a.render) / "manifest.json").read_text())
    refuse_out(a.difix_out)
    lines = difix_lines(man["views"], a.render, a.difix_out, man["sheet_views"], man, a.photo_dir, f_all=a.f_all, skip_g=a.skip_g)
    lp = refuse_out(a.list_out)
    lp.parent.mkdir(parents=True, exist_ok=True)
    lp.write_text("\n".join(lines) + "\n")
    ng = 0 if a.skip_g else len(man["views"])
    nf = len(man["views"]) if a.f_all else len(man["sheet_views"])
    print(f"difix-list: {len(lines)} jobs ({ng} G + {nf} F), no reference -> {lp}")
    return 0


def cmd_check_difix(a) -> int:
    man = json.loads((Path(a.render) / "manifest.json").read_text())
    lines = _read_list(a.list)
    logs = [json.loads(Path(p).read_text()) for p in a.log]
    probs = check_difix_log(logs, lines, man["size"])
    outs = {}
    for l in lines:
        o = Path(l.split("\t")[1])
        if not o.is_file():
            probs.append(f"missing output {o}")
            continue
        arr = _png(o)
        if [arr.shape[1], arr.shape[0]] != list(man["size"]):
            probs.append(f"{o.name}: {arr.shape[1]}x{arr.shape[0]}, the renders are {man['size'][0]}x{man['size'][1]}")
        outs[f"{o.parent.name}/{o.name}"] = _sha(o)
    doc = {"label": LABEL, "pass": not probs, "problems": probs, "n_jobs": len(lines), "logs": [str(p) for p in a.log],
           "outputs": outs}
    op = refuse_out(a.out)
    op.write_text(json.dumps(doc, indent=1))
    print(f"check-difix: {len(lines)} jobs, {len(probs)} problem(s){': ' + probs[0] if probs else ''} -> {op}")
    return 0 if not probs else 2


def cmd_resample(a) -> int:
    w, h = (int(x) for x in a.size.lower().split("x"))
    out = refuse_out(a.out)
    if out.exists():
        raise RepaintError(f"{out} exists")
    views = _read_list(a.views)
    for v in views:
        p = Path(a.src) / f"{Path(v).stem}.png"
        _save(out / p.name, resample_null(_png(p), (w, h)))
    print(f"resample: {len(views)} pictures, LANCZOS to {w}x{h} and back -> {out}")
    return 0


def cmd_compare(a) -> int:
    r = compare_dirs(a.a, a.b) if Path(a.a).is_dir() else compare_files(a.a, a.b)
    r["path"] = str(a.out)
    if a.scope:
        r["scope"] = a.scope
    op = refuse_out(a.out)
    op.parent.mkdir(parents=True, exist_ok=True)
    op.write_text(json.dumps(r, indent=1))
    print(f"compare: {r['n']} picture(s), largest difference {r['max_diff_255']}/255, within 1/255: {r['within_1_255']} -> {op}")
    return 0


def cmd_share(a) -> int:
    from afterframe.guess.proxy import kappa as kappa_fn, reliability as rel_fn
    from afterframe.ingest.colmap_scene import load_colmap_scene
    GS.check_proxy(kappa_fn, rel_fn)
    out = refuse_out(a.out)
    if out.exists():
        raise RepaintError(f"{out} exists (a rerun gets a new folder)")
    render, difix = Path(a.render), Path(a.difix)
    man = json.loads((render / "manifest.json").read_text())
    fcfg = json.loads((Path(a.f_run) / "config.json").read_text())
    scene = a.scene or fcfg["scene"]
    lists = Path(scene) / "lists"
    test = _read_list(lists / "test.txt")
    kind = {v: k for k in GS.KINDS for v in _read_list(lists / f"{k}.txt")}
    if set(kind) != set(test) or set(man["views"]) != set(test):
        raise RepaintError("the render manifest's views are not the fold's test views (off / gap / on)")
    sc = load_colmap_scene(scene, a.images or fcfg["images"])
    try:
        centres, depths = GS.train_centres(json.loads(Path(a.cam_depth).read_text()), sc.names, sc.w2c, list(fcfg["train_names"]), test)
    except GS.ShareError as e:
        raise RepaintError(str(e)) from None
    j3 = json.loads(Path(a.j3).read_text())
    j3v = {x["name"]: x for x in j3["views"]}
    j3dir = Path(a.j3).parent / "sheet"
    sheet = list(man["sheet_views"])
    views, dr, shown = [], 0.0, {}
    for v in test:
        k, r = GS.view_reliability(sc.w2c[sc.index(v)], centres, depths, kappa_fn, rel_fn)
        st = Path(v).stem
        F = _png(render / "F" / f"{st}.png") / 255.0
        P = _png(difix / ARM / f"{st}.png") / 255.0
        s = shown_share(F, P, r)
        dr = max(dr, abs(r - float(j3v[v]["r"])) if v in j3v else math.inf)
        views.append(dict(name=v, kind=kind[v], kappa=k, r=r, g1_share=(j3v.get(v) or {}).get("share"), **s))
        if v in sheet:
            shown[v] = GS.composite(F, P, r)
    rd = {"max_abs_diff": dr, "n": len(test), "pass": dr <= 1e-9, "against": str(a.j3)}
    rv = {"pass": True, "n": 0, "max_diff_255": 0}
    for v in sheet:
        st = Path(v).stem
        for tag in ("F", "G"):
            m, _mean, _k = _diff(_png(render / tag / f"{st}.png"), _png(j3dir / f"{st}_{tag}.png"))
            rv["max_diff_255"], rv["n"] = max(rv["max_diff_255"], m), rv["n"] + 1
    rv["pass"] = rv["n"] == 2 * len(sheet) and rv["max_diff_255"] <= 1
    rv["against"] = str(j3dir)
    known = {"r_vs_j3": rd, "renders_vs_j3_sheet": rv}
    if not (rd["pass"] and rv["pass"]):
        raise RepaintError(f"known answer failed: {json.dumps(known)}")
    (out / "sheet").mkdir(parents=True)
    for v, (sh, d) in shown.items():
        st = Path(v).stem
        _save(out / "sheet" / f"{st}_shown.png", to_u8(sh))
        _save(out / "sheet" / f"{st}_marked.png", to_u8(GS.tint(sh, d)))
    doc = {"version": 1, "tool": "tools/guess_repaint_eval.py share", "label": LABEL, "arm": ARM,
           "rule": "shown = r F + (1 - r) P; d = max RGB |shown - F|; share = d > 0.02, share_5_255 = d > 5/255; P = repaint of G",
           "render": str(render.resolve()), "difix": str(difix.resolve()), "f_run": str(a.f_run), "cam_depth": str(a.cam_depth),
           "scene": str(scene), "size": man["size"], "sheet_views": sheet, "known": known, "views": views}
    (out / "share_repaint.json").write_text(json.dumps(doc, indent=1))
    off = [x for x in views if x["kind"] == "off"]
    print(f"share ({LABEL}): {len(views)} views; off-path marked share mean {np.mean([x['share'] for x in off]):.3f} "
          f"(> 5/255: {np.mean([x['share_5_255'] for x in off]):.3f}; G1 {np.mean([x['g1_share'] or 0 for x in off]):.3f}); "
          f"on-path r < 1: {sum(1 for x in views if x['kind'] == 'on' and x['r'] < 1)}; known answers pass -> {out}")
    return 0


# ------------------------------------------------------------------------------------------------ report
COMPARISONS = ((ARM, BASE, True), (ARM, PLAIN, True), (ARM, FILE, False), (RESAMPLE, FILE, False), (FILE, PLAIN, False),
               (LIVE, PLAIN, False))
SHEET_COLS = ("photo (held out)", "F faithful", "G guess", "repaint of G (AI)", "repaint of F (AI)", "marked: AI-generated")


def _sheet_tiles(names, scene, images, render, difix, share_dir):
    rows = []
    for v in names:
        st = Path(v).stem
        rows.append([Path(scene) / images / v, Path(render) / "F" / f"{st}.png", Path(render) / "G" / f"{st}.png",
                     Path(difix) / ARM / f"{st}.png", Path(difix) / "repaintF" / f"{st}.png",
                     Path(share_dir) / "sheet" / f"{st}_marked.png"])
    lost = [str(t) for r in rows for t in r if not t.is_file()]
    if lost:
        raise RepaintError(f"contact sheet: missing {lost[:2]}")
    return rows


def contact_sheet(names, rows, out_path, width=320):
    from PIL import Image, ImageDraw
    ims = []
    for r in rows:
        line = []
        for t in r:
            with Image.open(t) as im:
                im = im.convert("RGB")
                line.append(im.resize((width, round(im.height * width / im.width)), Image.BOX))
        ims.append(line)
    h, head = ims[0][0].height, 18
    sheet = Image.new("RGB", (len(SHEET_COLS) * width, head + len(ims) * (h + head)), (24, 24, 24))
    dr = ImageDraw.Draw(sheet)
    for j, t in enumerate(SHEET_COLS):
        dr.text((j * width + 4, 3), t, fill=(255, 120, 220) if "AI" in t else (240, 240, 240))
    for i, (v, line) in enumerate(zip(names, ims)):
        y = head + i * (h + head)
        dr.text((4, y + 2), f"{v}   (columns 4-6 AI-generated: {LABEL})", fill=(255, 120, 220))
        for j, im in enumerate(line):
            sheet.paste(im, (j * width, y + head))
    sheet.save(out_path, quality=92)
    return out_path


def _share_summary(views):
    out = {}
    for k in GS.KINDS + ("all",):
        vs = [x for x in views if k == "all" or x["kind"] == k]
        def mean(key):
            xs = [float(x[key]) for x in vs if x.get(key) is not None]
            return float(np.mean(xs)) if xs else None
        out[k] = {"n": len(vs), "n_r_lt1": sum(1 for x in vs if x["r"] < 1.0), "share": mean("share"),
                  "share_5_255": mean("share_5_255"), "share_64x36": mean("share_64x36"), "g1_share": mean("g1_share")}
    return out


def _md(doc) -> str:
    f, iv = GR._f, GR._iv
    L = [f"# AI repaint of the guess model (`{ARM}`), fold {doc['fold']}: {LABEL}", "",
         f"Every picture of `{ARM}` is AI-generated: Difix (no reference photo, one step, seed 0) of G's plain render, run at "
         f"{DIFIX_SIZE[0]} x {DIFIX_SIZE[1]} and resized back. A file arm and a control: never in the faithful table, the primary "
         f"verdict or the RVV. {TAG}.", "",
         f"Scores: frozen evaluator {doc['evaluator']} (new call `{doc['new_root']}` merged with the stored call `{doc['old_root']}`; "
         f"nulls identical: {doc['merge']['nulls_max_abs_diff']}).", "",
         "## Known answers", "", "| check | result | detail |", "|---|---|---|"]
    for k, v in doc["known_answers"].items():
        det = ", ".join(f"{kk} {vv['max_abs']:.4g} max / {vv['mean_abs']:.4g} mean (n {vv['n']})" for kk, vv in v.items()
                        if isinstance(vv, dict) and vv.get("max_abs") is not None) or json.dumps({kk: vv for kk, vv in v.items() if kk != "pass"})[:200]
        L.append(f"| {k} | {'PASS' if v.get('pass') else 'absent' if v.get('absent') else 'FAIL'} | {det} |")
    L += ["", "## Observed pixels (views.json), paired difference cand - base, 95 % block interval", "",
          "| cand - base | views | n | PSNR raw: cand / base | raw diff | colour diff | LPIPS colour diff |", "|---|---|---|---|---|---|---|"]
    for name, c in doc["comparisons"].items():
        for k in GR.KINDS:
            o = c["observed"][k]
            r, cl, lp = o["psnr_raw"], o["psnr_colour"], o["lpips_colour"]
            L.append(f"| {name} | {k} | {cl['n_views']} | {f(r['cand_mean'], '{:.2f}')} / {f(r['base_mean'], '{:.2f}')} | {iv(r)} | "
                     f"{iv(cl)} | {f(lp['gain'], '{:+.4f}')} |")
    main = doc["comparisons"].get(f"{ARM} - {BASE}", {}).get("official")
    if main:
        L += ["", f"## The evaluator's own quantities, `{ARM}` - `{BASE}` (holdout_verdict.summarize; descriptive, no label)", "",
              "| quantity | refined | raw | colour |", "|---|---|---|---|"]
        for name, title in (("off", "off-path primary PSNR"), ("on", "on-path band0 PSNR"), ("gap", "gap primary PSNR"),
                            ("lpips", "off-path primary LPIPS")):
            L.append(f"| {title} | " + " | ".join(iv(main[name][v]) for v in ("refined", "raw", "colour")) + " |")
    s = doc["viewer_share"]
    L += ["", "## Share of the SHOWN picture marked as AI-generated (viewer rule, P in place of G)", "",
          "| views | n | r < 1 | marked (d > 0.02) | d > 5/255 | at 64 x 36 | G1's marked share |", "|---|---|---|---|---|---|---|"]
    for k in GS.KINDS + ("all",):
        x = s[k]
        L.append(f"| {k} | {x['n']} | {x['n_r_lt1']} | {f(x['share'], '{:.3f}')} | {f(x['share_5_255'], '{:.3f}')} | "
                 f"{f(x['share_64x36'], '{:.3f}')} | {f(x['g1_share'], '{:.3f}')} |")
    L += ["", "## G2 predictions (LOG_DRAFT, written before data)", "", "| item | predicted | measured | inside |", "|---|---|---|---|"]
    for p in doc["predictions"]:
        L.append(f"| {p['item']} | [{p['range'][0]}, {p['range'][1]}] | {f(p['value'], '{:+.4f}')} | {'yes' if p['inside'] else 'no'} |")
    L += ["", "## G2 flags (fixed before data)", "", f"Views used: {GR._used(doc['views_used'])}.", ""]
    if doc["readings"] is None:
        L.append(f"NO READING: {doc['no_reading']}.")
    else:
        L += [f"- {x['line']}" for x in doc["readings"]]
    if doc.get("sheet"):
        L += ["", f"Contact sheet: `{doc['sheet']}` (rows: {', '.join(doc['sheet_views'])}; columns {' | '.join(SHEET_COLS)}). "
              "Columns 4 to 6 are AI-generated. Look at it before any sentence about the picture; clean is not the same as correct."]
    L += ["", f"Label: {LABEL}. Never \"better\" or \"truer\".", ""]
    return "\n".join(L)


def check_render_matches_scores(render, Fo, Fn) -> None:
    """B1: the rendered F and G must be the checkpoints (sha256 and run path) the stored J2 scores were made from (arms cur@s0, guess);
    the new root's G1rt arm, when scored, must name G's too. Anything else would subtract scores of one model from pictures of another."""
    mp = Path(render) / "manifest.json"
    if not mp.is_file():
        raise RepaintError(f"no render manifest at {mp}: cannot tie the renders to the stored scores")
    runs = json.loads(mp.read_text()).get("runs") or {}

    def arms(F):
        return (json.loads(Path(F["scores_path"]).read_text()).get("meta") or {}).get("arms") or {}
    ao, an = arms(Fo), arms(Fn)
    pairs = [("F", "cur@s0", ao), ("G", "guess", ao)] + ([("G", "G1rt", an)] if "G1rt" in an else [])
    for tag, arm, src in pairs:
        have, want = runs.get(tag) or {}, src.get(arm) or {}
        for key in ("ckpt_sha256", "run"):
            if not want.get(key) or have.get(key) != want.get(key):
                raise RepaintError(f"render manifest {tag}.{key} = {have.get(key)} but the stored scores' arm {arm} has {want.get(key)}: "
                                   "the renders are not of the scored model")


def cmd_report(a) -> int:
    HV = GR._hv()
    out = refuse_out(a.out)
    for root in (a.old_root, a.new_root):
        if _inside(out, root):
            raise RepaintError(f"this tool never writes into a scored root: {out} is inside {root}")
    if out.exists():
        raise RepaintError(f"{out} exists (a rerun gets a new folder)")
    try:
        Fn, Fo = HV.load_fold(a.new_root, a.fold), HV.load_fold(a.old_root, a.fold)
    except HV.Refused as e:
        raise RepaintError(str(e)) from None
    for nm, F in (("new", Fn), ("stored", Fo)):
        if F is None:
            raise RepaintError(f"no scores.json + views.json in the {nm} root")
    check_render_matches_scores(a.render, Fo, Fn)
    M, ident = merge_folds(Fn, Fo, tuple(a.take.split(",")))
    if ARM not in M["rows"]:
        raise RepaintError(f"label {ARM} has no rows in {Fn['views_path']}")
    labels = [lb for lb in (ARM, FILE, RESAMPLE, LIVE, BASE, PLAIN) + NULLS if lb in M["rows"]]
    try:
        HV.check_view_sets(M, labels)
    except HV.Refused as e:
        raise RepaintError(str(e)) from None
    sh = json.loads(Path(a.share_repaint).read_text())
    names = {x["name"] for x in sh["views"]}
    if names != set(M["vtype"]):
        raise RepaintError(f"share json views ({len(names)}) are not the fold's test views ({len(M['vtype'])})")
    for x in sh["views"]:
        if x["kind"] != M["vtype"][x["name"]]:
            raise RepaintError(f"share json kind of {x['name']} is {x['kind']}, views.json says {M['vtype'][x['name']]}")
    sv = list(sh.get("sheet_views") or [])
    rows = None if a.no_sheet or not sv else _sheet_tiles(sv, a.scene, a.images, a.render, a.difix, Path(a.share_repaint).parent)
    comps = {}
    for c, b, full in COMPARISONS:
        if c in M["rows"] and b in M["rows"]:
            comps[f"{c} - {b}"] = {"cand": c, "base": b, "observed": GR.observed(M, [c], [b])}
            if full:
                comps[f"{c} - {b}"]["official"] = GR.official(M, [c], [b])
    known = {"nulls": ident}
    for arm in (FILE, LIVE):
        known[arm] = file_vs_arm(M, arm, PLAIN) if arm in M["rows"] else {"pass": False, "absent": True}
    for k, v in (sh.get("known") or {}).items():
        known[f"share: {k}"] = v
    if a.difix_check:
        dc = json.loads(Path(a.difix_check).read_text())
        known["difix_log"] = {"pass": bool(dc.get("pass")), "n_jobs": dc.get("n_jobs"), "problems": dc.get("problems")}
    service = json.loads(Path(a.service_check).read_text()) if a.service_check else None
    failed = [k for k, v in known.items() if not v.get("pass") and not v.get("absent")]
    main = comps[f"{ARM} - {BASE}"]["observed"]
    plain = comps.get(f"{ARM} - {PLAIN}", {}).get("observed")
    cov = GR.coverage(main)
    miss = GR.missing_views(cov)
    share = _share_summary(sh["views"])
    on_marked = share["on"]["n_r_lt1"]
    off = [x for x in sh["views"] if x["kind"] == "off"]
    skey = "share_5_255" if off and all("share_5_255" in x for x in off) else "share"
    pred = prediction_check({"lpips_off": main["off"]["lpips_colour"]["gain"], "colour_off": main["off"]["psnr_colour"]["gain"],
                             "raw_off": main["off"]["psnr_raw"]["gain"], "raw_on": main["on"]["psnr_raw"]["gain"],
                             "share_off": float(np.mean([x[skey] for x in off])) if off else None})
    rd, no_reading = None, None
    if miss:
        no_reading = f"views missing ({'; '.join(miss)}); a reading needs every test view"
    elif failed:
        no_reading = f"known answer(s) failed: {', '.join(failed)}"
    else:
        rd = g2_readings(off_lpips_vs_base=main["off"]["lpips_colour"]["gain"],
                         off_colour_vs_plain=plain["off"]["psnr_colour"]["gain"] if plain else None,
                         on_marked=on_marked, on_n=share["on"]["n"], service=service)
    out.mkdir(parents=True)
    sheet = str(contact_sheet(sv, rows, out / "sheet.jpg")) if rows else None
    inputs = [Fn["scores_path"], Fn["views_path"], Fo["scores_path"], Fo["views_path"], a.share_repaint] + \
             [p for p in (a.service_check, a.difix_check) if p]
    doc = {"version": 1, "tool": "tools/guess_repaint_eval.py report", "label": LABEL, "tag": TAG, "fold": a.fold, "arm": ARM,
           "new_root": str(a.new_root), "old_root": str(a.old_root), "evaluator": M["evaluator"],
           "inputs": [{"path": str(p), "sha256": _sha(p)} for p in inputs], "merge": ident, "comparisons": comps,
           "known_answers": known, "viewer_share": share, "share_key_for_prediction": skey, "predictions": pred,
           "views_used": cov, "readings": rd, "no_reading": no_reading, "service_check": service,
           "sheet": sheet, "sheet_views": sv,
           "never": "the faithful table, the primary verdict, the seed-noise floor, the RVV (a file arm with unknown training)"}
    (out / "report.json").write_text(json.dumps(doc, indent=1, default=str))
    (out / "readings.json").write_text(json.dumps({k: doc[k] for k in ("label", "tag", "arm", "fold", "views_used", "readings",
                                                                       "no_reading", "predictions", "known_answers")}, indent=1, default=str))
    (out / "report.md").write_text(_md(doc))
    if rd is None:
        print(f"NO READING ({LABEL}): {no_reading} -> {out}")
        return 3 if miss else 4
    oc = main["off"]
    print(f"repaint report ({LABEL}): {ARM} - {BASE} off colour {GR._iv(oc['psnr_colour'])} raw {GR._iv(oc['psnr_raw'])} "
          f"LPIPS {GR._f(oc['lpips_colour']['gain'], '{:+.4f}')}; flags {','.join(x['code'] + ':' + x['status'] for x in rd)} -> {out}")
    return 0


# ------------------------------------------------------------------------------------------------ X42: the repaint of F (repaintF)
ARM_F, FILE_F, RS_F, ARM_G = "repaintF", "F1file", "F1rs", "repaintG"
BAND_EDGES = (24.0, 27.0, 29.0, 31.0)                      # section 4b: the plain model's PSNR at the view
BAND_NAMES = ("under 24", "24 to 27", "27 to 29", "29 to 31", "over 31")
F_COMPARISONS = ((ARM_F, BASE), (ARM_F, ARM_G), (RS_F, BASE), (ARM_G, BASE))
F_RULING_COMPARISONS = ((ARM_F, FILE_F), (FILE_F, BASE))      # lead ruling: file against file, and the route's own shift
ARMS_TSV = (BASE, PLAIN, ARM_F, ARM_G, RS_F, FILE_F)


def band_of(x):
    """Band name of a PSNR (dB): under 24 is x < 24, '24 to 27' is 24 <= x < 27, ..., over 31 is x >= 31. None for a non-finite value."""
    if x is None or not math.isfinite(float(x)):
        return None
    return BAND_NAMES[sum(float(x) >= e for e in BAND_EDGES)]


def pixel_changes(views, render, difix_f, difix_g) -> dict:
    """{view: {dF, dG}}: mean |P_F - F| and mean |P_G - G| of 255 at the render size (the change the repaint makes to ITS input)."""
    render, difix_f, difix_g = Path(render), Path(difix_f), Path(difix_g)
    out = {}
    for v in views:
        st = Path(v).stem
        d = {}
        for key, a, b in (("dF", render / "F" / f"{st}.png", difix_f / f"{st}.png"), ("dG", render / "G" / f"{st}.png", difix_g / f"{st}.png")):
            x, y = _png(a).astype(np.float64), _png(b).astype(np.float64)
            if x.shape != y.shape:
                raise RepaintError(f"{st}: {a.parent.name} {x.shape} and the repaint {y.shape} differ in size")
            d[key] = float(np.abs(x - y).mean())
        out[v] = d
    return out


def _sub(M, views):
    """A shallow copy of a fold whose views in `views` are of kind 'sel' (for GR.paired over a subset), all others 'other'."""
    S = dict(M)
    S["vtype"] = {v: ("sel" if v in views else "other") for v in M["vtype"]}
    return S


def _obs_sel(S, cand, base, n):
    return {key: GR.paired(S, [cand], [base], "sel", key, n) for key in GR.KEYS}


def _bands_of(M) -> dict:
    return {v: {"raw": band_of(M["rows"][BASE][v].get("psnr_raw")), "colour": band_of(M["rows"][BASE][v].get("psnr_colour"))}
            for v in M["rows"][BASE]}


def readings_f(Fn, Fo, Fr, pix, *, heads=None, expected=None, n_boot=None, ruling=None) -> dict:
    """Known answers first (each able to fail), then R1 to R4 of LOG.md "X42" with the tool's paired bootstrap (guess_report).
    Fn: new call (repaintF, F1file, F1rs, floor, N0); Fo: stored J2 (cur@s0, guess, floor, N0); Fr: stored repaint root (repaintG, floor, N0).
    A failed known answer is a failure in the document and withholds every reading (readings None); nothing is changed in the inputs.
    ruling = {"path", "sha256"} of a lead ruling file: honoured ONLY when the failed set is exactly {F1file} and both PSNR lines of that check
    hold (its LPIPS line alone missed); the tables are then computed and headed DESCRIPTIVE, no_reading and the failed gate are kept."""
    n = n_boot or GR.N_BOOT
    expected = dict(expected or GR.EXPECTED_VIEWS)
    hn, ho, hr = heads if heads is not None else (_head(Fn), _head(Fo), _head(Fr))
    known, doc = {}, {"label": LABEL, "tag": TAG, "arm": ARM_F, "pix_n": len(pix)}
    try:
        M1, id1 = merge_folds(Fn, Fo, TAKE, heads=(hn, ho))
        M, id2 = merge_folds(M1, Fr, (ARM_G,), heads=(hn, hr))
        known["nulls"] = {"pass": True, "new_vs_J2": id1, "new_vs_repaintG_root": id2}
    except RepaintError as e:
        known["nulls"] = {"pass": False, "problem": str(e)}
        doc.update(known_answers=known, failed=["nulls"], readings=None, no_reading=f"known answer(s) failed: nulls ({e})")
        if ruling:
            doc["lead_ruling"] = {"file": ruling["path"], "sha256": ruling["sha256"], "honoured": False,
                                  "reason": "the failed known answers are not exactly {F1file}: nulls"}
        return doc
    known[FILE_F] = file_vs_arm(M, FILE_F, BASE) if FILE_F in M["rows"] else {"pass": False, "absent": True, "problem": f"{FILE_F} has no rows"}
    labels = [lb for lb in (ARM_F, FILE_F, RS_F, ARM_G, BASE, PLAIN) + NULLS if lb in M["rows"]]
    HV = GR._hv()
    try:
        HV.check_view_sets(M, labels)
        known["view_sets"] = {"pass": True}
    except HV.Refused as e:
        known["view_sets"] = {"pass": False, "problem": str(e)}
    need = [ARM_F, ARM_G, RS_F, BASE]
    pairs = F_COMPARISONS + (F_RULING_COMPARISONS if ruling else ())
    comps = {f"{c} - {b}": GR.observed(M, [c], [b], n) for c, b in pairs if c in M["rows"] and b in M["rows"]} if known["view_sets"]["pass"] else {}
    cov = {}
    for name, o in comps.items():
        for k, e in expected.items():
            cov[f"{name} {k}"] = {"used": min(o[k][key]["n_views"] for key in GR.KEYS), "of": e}
    miss = [f"{k}: {c['used']} of {c['of']}" for k, c in cov.items() if c["used"] != c["of"]]
    known["coverage"] = {"pass": not miss and bool(comps) and all(c in M["rows"] for c in need), "problems": miss}
    failed = [k for k, v in known.items() if not v.get("pass")]
    doc.update(known_answers=known, failed=failed)
    honoured = False
    if failed and ruling:
        ff = known.get(FILE_F, {})
        psnr_ok = all(ff.get(k, {}).get("n") and ff[k]["mean_abs"] < FILE_TOL["psnr_mean"] and ff[k]["max_abs"] < FILE_TOL["psnr_max"]
                      for k in ("psnr_raw", "psnr_colour")) if "psnr_raw" in ff else False
        if failed == [FILE_F] and psnr_ok:
            honoured = True
            doc["lead_ruling"] = {"file": ruling["path"], "sha256": ruling["sha256"], "honoured": True}
            doc["descriptive"] = (f"DESCRIPTIVE (NO READING by the tool's rule: F1file missed its LPIPS line; lead ruling {ruling['path']})")
        else:
            why = ("the failed known answers are not exactly {F1file}: " + ", ".join(failed)) if failed != [FILE_F] \
                else "a PSNR line of the F1file check is missed (the ruling covers its LPIPS line only)"
            doc["lead_ruling"] = {"file": ruling["path"], "sha256": ruling["sha256"], "honoured": False, "reason": why}
    if failed:
        doc["no_reading"] = f"known answer(s) failed: {', '.join(failed)}"
        if not honoured:
            doc["readings"] = None
            return doc
    rd = {"R1": comps[f"{ARM_F} - {BASE}"]["off"], "R2": comps[f"{ARM_F} - {ARM_G}"]["off"], "R3": comps[f"{ARM_F} - {BASE}"]["gap"]}
    bo = _bands_of(M)
    bands = {"definition": "raw: the band is set by cur@s0's own observed-mask RAW PSNR at the view (GUESS_LAYER section 4b); "
                           "colour: by its colour-fitted PSNR (the brief's wording); edges 24, 27, 29, 31 dB, lower edge included",
             "raw": {}, "colour": {}}
    for which in ("raw", "colour"):
        for kind in ("off", "gap"):
            lst = []
            for nm in BAND_NAMES:
                vs = {v for v, t in M["vtype"].items() if t == kind and bo.get(v, {}).get(which) == nm}
                S = _sub(M, vs)
                e = {"name": nm, "n": len(vs), f"{ARM_F} - {BASE}": _obs_sel(S, ARM_F, BASE, n), f"{RS_F} - {BASE}": _obs_sel(S, RS_F, BASE, n)}
                if ruling:
                    e[f"{ARM_F} - {FILE_F}"] = _obs_sel(S, ARM_F, FILE_F, n)
                lst.append(e)
            bands[which][kind] = lst
    doc.update(readings=rd, no_reading=doc.get("no_reading"), comparisons=comps, coverage=cov, bands=bands, _M=M, _bands_of=bo, label_note=LABEL)
    return doc


def per_view_tsv(M, pix, bo) -> str:
    cols = ["view", "kind", "block", "band_raw", "r", "band_colour"]
    for arm in ARMS_TSV:
        cols += [f"{arm}_{k}" for k in GR.KEYS]
    cols += ["dF_255", "dG_255"]
    L = ["\t".join(cols)]
    for v in sorted(M["vtype"]):
        p = pix.get(v) or {}
        r = p.get("r")
        row = [v, M["vtype"][v], str(M["block"].get(v)), str((bo.get(v) or {}).get("raw")), "" if r is None else repr(float(r)),
               str((bo.get(v) or {}).get("colour"))]
        for arm in ARMS_TSV:
            q = M["rows"].get(arm, {}).get(v) or {}
            row += ["" if q.get(k) is None else repr(float(q[k])) for k in GR.KEYS]
        row += [repr(p["dF"]) if "dF" in p else "", repr(p["dG"]) if "dG" in p else ""]
        L.append("\t".join(row))
    return "\n".join(L) + "\n"


def _md_f(doc) -> str:
    f, iv = GR._f, GR._iv
    L = [f"# X42: the AI repaint of the FAITHFUL picture (`{ARM_F}`), fold {doc['fold']}: {LABEL}", "",
         f"Every picture of `{ARM_F}` is AI-generated: Difix (no reference photo, one step, seed 0, 1024 x 576) of the faithful model's own plain render F "
         f"(`cur@s0`), resized back. A file arm and a control: never in the faithful table, the primary verdict or the RVV. {TAG}. "
         "Readings R1 to R4 as fixed in `docs/research/LOG.md` section X42; the tool states them and does not judge them.", "",
         f"Scores: frozen evaluator {doc.get('evaluator')}; new call `{doc['new_root']}`, J2 `{doc['old_root']}`, repaintG root `{doc['repaintg_root']}`.", "",
         "## Known answers", "", "| check | result | detail |", "|---|---|---|"]
    for k, v in doc["known_answers"].items():
        det = ", ".join(f"{kk} {vv['max_abs']:.4g} max / {vv['mean_abs']:.4g} mean (n {vv['n']})" for kk, vv in v.items()
                        if isinstance(vv, dict) and vv.get("max_abs") is not None) or json.dumps({kk: vv for kk, vv in v.items() if kk != "pass"}, default=str)[:300]
        L.append(f"| {k} | {'PASS' if v.get('pass') else 'FAIL'} | {det} |")
    if doc.get("lead_ruling"):
        lr = doc["lead_ruling"]
        L += ["", f"Lead ruling `{lr['file']}` (sha256 `{lr['sha256']}`): " + ("HONOURED" if lr["honoured"] else f"REFUSED, {lr['reason']}") + "."]
    if doc["readings"] is None:
        return "\n".join(L + ["", f"NO READING: {doc['no_reading']}.", ""])
    DS = [f"**{doc['descriptive']}**", ""] if doc.get("descriptive") else []
    if DS:
        L += ["", f"**{doc['no_reading']}: the tool's own rule gives NO READING; every table below is descriptive.**"]
    c = doc["comparisons"]
    L += ["", "## R1 to R3: paired difference cand - base, 95 % block interval", ""] + DS + [
          "| reading | cand - base | views | n | PSNR raw: cand / base | raw diff | colour diff | LPIPS raw diff | LPIPS colour diff |", "|---|---|---|---|---|---|---|---|---|"]
    for rid, (nm, kind) in {"R1": (f"{ARM_F} - {BASE}", "off"), "R2": (f"{ARM_F} - {ARM_G}", "off"), "R3": (f"{ARM_F} - {BASE}", "gap")}.items():
        o = c[nm][kind]
        L.append(f"| {rid} | {nm} | {kind} | {o['psnr_raw']['n_views']} | {f(o['psnr_raw']['cand_mean'], '{:.2f}')} / {f(o['psnr_raw']['base_mean'], '{:.2f}')} | "
                 f"{iv(o['psnr_raw'])} | {iv(o['psnr_colour'])} | {f(o['lpips_raw']['gain'], '{:+.4f}')} | {f(o['lpips_colour']['gain'], '{:+.4f}')} |")
    L += ["", "Beside them, every pair on every view kind (the resize-only null `F1rs`, the earlier repaint of G, and under a ruling the file-against-file form and the route's shift `F1file - cur@s0`):", ""] + DS + [
          "| cand - base | views | n | raw diff | colour diff | LPIPS colour diff |", "|---|---|---|---|---|---|"]
    for nm, o in c.items():
        for k in GR.KINDS:
            L.append(f"| {nm} | {k} | {o[k]['psnr_raw']['n_views']} | {iv(o[k]['psnr_raw'])} | {iv(o[k]['psnr_colour'])} | {f(o[k]['lpips_colour']['gain'], '{:+.4f}')} |")
    if DS:
        L += ["", "## Shift of the 8-bit file route: F1file - cur@s0 (signed mean, same views)", ""] + DS + ["| views | n | PSNR raw | PSNR colour | LPIPS raw | LPIPS colour |", "|---|---|---|---|---|---|"]
        for k in ("off", "gap"):
            o = c[f"{FILE_F} - {BASE}"][k]
            L.append(f"| {k} | {o['psnr_raw']['n_views']} | " + " | ".join(f(o[key]["gain"], "{:+.4f}") for key in GR.KEYS) + " |")
    L += ["", "## R4: repaintF - cur@s0 by cur@s0's own quality", ""] + DS + [doc["bands"]["definition"], ""]
    for which in ("raw", "colour"):
        for kind in ("off", "gap"):
            L += [f"### bands by {which} PSNR of cur@s0, {kind}-path views", ""] + DS + [
                  "| band (dB) | n | repaintF - cur@s0: raw | colour | LPIPS colour | F1rs - cur@s0 (resize only): raw | colour | LPIPS colour |"
                  + (" repaintF - F1file (file against file): raw | colour | LPIPS colour |" if DS else ""),
                  "|---|---|---|---|---|---|---|---|" + ("---|---|---|" if DS else "")]
            for b in doc["bands"][which][kind]:
                x, y = b[f"{ARM_F} - {BASE}"], b[f"{RS_F} - {BASE}"]
                row = (f"| {b['name']} | {b['n']} | {iv(x['psnr_raw'])} | {iv(x['psnr_colour'])} | {f(x['lpips_colour']['gain'], '{:+.4f}')} | "
                       f"{iv(y['psnr_raw'])} | {iv(y['psnr_colour'])} | {f(y['lpips_colour']['gain'], '{:+.4f}')} |")
                if DS:
                    z = b[f"{ARM_F} - {FILE_F}"]
                    row += f" {iv(z['psnr_raw'])} | {iv(z['psnr_colour'])} | {f(z['lpips_colour']['gain'], '{:+.4f}')} |"
                L.append(row)
            L.append("")
    L += [f"Per-view table: `per_view.tsv`. Label: {LABEL}. Never \"better\" or \"truer\".", ""]
    return "\n".join(L)


def cmd_report_f(a) -> int:
    HV = GR._hv()
    out = refuse_out(a.out)
    for root in (a.old_root, a.new_root, a.repaintg_root):
        if _inside(out, root):
            raise RepaintError(f"this tool never writes into a scored root: {out} is inside {root}")
    if out.exists():
        raise RepaintError(f"{out} exists (a rerun gets a new folder)")
    try:
        Fn, Fo, Fr = (HV.load_fold(r, a.fold) for r in (a.new_root, a.old_root, a.repaintg_root))
    except HV.Refused as e:
        raise RepaintError(str(e)) from None
    for nm, F in (("new", Fn), ("stored J2", Fo), ("stored repaintG", Fr)):
        if F is None:
            raise RepaintError(f"no scores.json + views.json in the {nm} root")
    check_render_matches_scores(a.render, Fo, Fn)
    views = sorted(Fn["vtype"])
    pix = pixel_changes(views, a.render, Path(a.difix_f) / ARM_F, Path(a.difix_g) / ARM_G)
    if a.share_json:
        for x in json.loads(Path(a.share_json).read_text())["views"]:
            if x["name"] in pix:
                pix[x["name"]]["r"] = x["r"]
    ruling = None
    if a.lead_ruling:
        rp = Path(a.lead_ruling)
        if not rp.is_file():
            raise RepaintError(f"lead ruling file {rp} not found")
        ruling = {"path": str(rp), "sha256": _sha(rp)}
    doc = readings_f(Fn, Fo, Fr, pix, n_boot=a.n_boot, ruling=ruling)
    doc.update(fold=a.fold, evaluator=Fn["evaluator"], new_root=str(a.new_root), old_root=str(a.old_root), repaintg_root=str(a.repaintg_root),
               tool="tools/guess_repaint_eval.py report-f",
               inputs=[{"path": str(p), "sha256": _sha(p)} for p in (Fn["scores_path"], Fn["views_path"], Fo["scores_path"], Fo["views_path"],
                                                                    Fr["scores_path"], Fr["views_path"])])
    out.mkdir(parents=True)
    if doc["readings"] is not None:
        (out / "per_view.tsv").write_text(per_view_tsv(doc["_M"], pix, doc["_bands_of"]))
    (out / "readings_f.json").write_text(json.dumps({k: v for k, v in doc.items() if not k.startswith("_")}, indent=1, default=str))
    (out / "RESULT.md").write_text(_md_f(doc))
    if doc["readings"] is None:
        print(f"NO READING ({LABEL}): {doc['no_reading']} -> {out}")
        return 4
    if doc.get("descriptive"):
        print(f"NO READING by the tool's rule ({doc['no_reading']}); {doc['descriptive']}; tables written -> {out}")
        return 0
    print(f"report-f ({LABEL}): known answers pass; R1 to R4 written -> {out}")
    return 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("render")
    p.add_argument("--scene", required=True); p.add_argument("--images", default="images")
    p.add_argument("--f-run", required=True); p.add_argument("--g-run", required=True)
    p.add_argument("--views", required=True, help="the scoring root's views.txt (the fold's 398 test views)")
    p.add_argument("--sheet-from", default=None, help="J3 share.json: its sheet_views")
    p.add_argument("--first", type=int, default=0, help="smoke: only the first N views (+ the sheet views)")
    p.add_argument("--device", default="cuda"); p.add_argument("--out", required=True)
    p = sp.add_parser("difix-list")
    p.add_argument("--render", required=True); p.add_argument("--difix-out", required=True); p.add_argument("--list-out", required=True)
    p.add_argument("--photo-dir", action="append", default=[], help="photo folders no input may lie under (repeatable)")
    p.add_argument("--f-all", action="store_true", help="X42: F at every view of the manifest (difix/repaintF/), not only the sheet views")
    p.add_argument("--skip-g", action="store_true", help="X42: leave the G lines out")
    p = sp.add_parser("check-difix")
    p.add_argument("--render", required=True); p.add_argument("--list", required=True)
    p.add_argument("--log", action="append", required=True); p.add_argument("--out", required=True)
    p = sp.add_parser("resample")
    p.add_argument("--src", required=True); p.add_argument("--views", required=True)
    p.add_argument("--size", default=f"{DIFIX_SIZE[0]}x{DIFIX_SIZE[1]}"); p.add_argument("--out", required=True)
    p = sp.add_parser("compare")
    p.add_argument("--a", required=True); p.add_argument("--b", required=True); p.add_argument("--out", required=True)
    p.add_argument("--scope", default=None)
    p = sp.add_parser("share")
    p.add_argument("--render", required=True); p.add_argument("--difix", required=True); p.add_argument("--f-run", required=True)
    p.add_argument("--cam-depth", required=True); p.add_argument("--j3", required=True, help="J3 share.json (tools/guess_share.py)")
    p.add_argument("--scene", default=None); p.add_argument("--images", default=None); p.add_argument("--out", required=True)
    p = sp.add_parser("report")
    p.add_argument("--new-root", required=True); p.add_argument("--old-root", required=True); p.add_argument("--fold", default="leave4")
    p.add_argument("--take", default=",".join(TAKE)); p.add_argument("--share-repaint", required=True)
    p.add_argument("--render", required=True); p.add_argument("--difix", required=True)
    p.add_argument("--service-check", default=None, help="compare json of the service's output against the batch tool's (flag c)")
    p.add_argument("--difix-check", default=None, help="check-difix json")
    p.add_argument("--scene", default=str(REPO / "runs/rvv/owner_room4/scenes/leave4")); p.add_argument("--images", default="images")
    p.add_argument("--no-sheet", action="store_true"); p.add_argument("--out", required=True)
    p = sp.add_parser("report-f")
    p.add_argument("--new-root", required=True, help="score root of repaintF, F1file, F1rs (+ nulls floor, N0)")
    p.add_argument("--old-root", required=True, help="the stored J2 root (cur@s0, guess)")
    p.add_argument("--repaintg-root", required=True, help="the stored repaint score root (repaintG)")
    p.add_argument("--fold", default="leave4"); p.add_argument("--render", required=True)
    p.add_argument("--difix-f", required=True, help="the difix folder holding repaintF/<stem>.png"); p.add_argument("--difix-g", required=True, help="the difix folder holding repaintG/<stem>.png")
    p.add_argument("--share-json", default=None, help="share_repaint.json: r per view (optional)")
    p.add_argument("--n-boot", type=int, default=None); p.add_argument("--out", required=True)
    p.add_argument("--lead-ruling", default=None, help="lead ruling file; honoured only if exactly F1file failed and only its LPIPS line missed")
    a = ap.parse_args(argv)
    fn = {"render": cmd_render, "difix-list": cmd_difix_list, "check-difix": cmd_check_difix, "resample": cmd_resample,
          "compare": cmd_compare, "share": cmd_share, "report": cmd_report, "report-f": cmd_report_f}[a.cmd]
    try:
        return fn(a)
    except RepaintError as e:
        print(f"REFUSED: {e}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
