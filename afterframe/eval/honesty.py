"""Is the viewer's "not filmed" signal telling the truth?  (docs/PREREG.md section 14; step 26)

For every OFF-PATH test image of a scene we render the method's picture AND, with the same rasteriser, the
alpha-weighted mean of each per-splat support signal (the splat value is the "colour", the sum is divided by the
accumulated alpha).  Per 16 x 16 block we then compare the block's mean absolute error against the real photo
with the block's mean signal (Spearman) and ask whether the signal separates blocks the evaluator calls observed
from blocks it calls unobserved (AUC).  The viewer's own rule is applied pixel by pixel to count how often
never-filmed content is still presented as filmed (false-claim rate, counted as afterframe/eval/curves.py counts
it) and what hiding costs on content that WAS filmed.

Signals (fixed before any number was seen; nothing is added or dropped afterwards):
  S1 mean n_views   S2 mean spread_deg   S3 share of what the pixel shows that is NOT weak by the viewer's rule
  S4 alpha alone    S5 = S3 x alpha ("presented as filmed")
The viewer's thresholds are read from viewer/src/main.ts (via runs/honesty/constants.json) or a bundle's
scene.json; never typed here.  Support is computed from TRAINING cameras only (asserted).
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import time
from pathlib import Path

import numpy as np

SIGNALS = ("S1", "S2", "S3", "S4", "S5")
SIGNAL_TEXT = {"S1": "mean n_views", "S2": "mean spread_deg", "S3": "share not weak (viewer rule)",
               "S4": "alpha alone", "S5": "S3 x alpha (presented as filmed)"}
BLOCK = 16
LABEL_SHARE = 0.9          # a block is observed / unobserved at >= 90% of its pixels
PRESENT_THRESHOLD = 0.5    # S5 >= 0.5 -> pixel presented as filmed
LAB_OBS, LAB_UNOBS, LAB_MIXED = 1, 0, -1
DEFAULT_CONSTANTS = "runs/honesty/constants.json"
REPRO_STOCK_FALSE_CLAIM = 0.976   # step 09 value is read from scores.json; this is only the display figure
REPRO_TOL = 0.002


# ------------------------------------------------------------------ the viewer's constants
def parse_main_ts(text: str) -> dict:
    """MIN_VIEWS and MIN_SPREAD_DEG out of viewer/src/main.ts text. Raises if either is missing."""
    out = {}
    for key, name in (("min_views", "MIN_VIEWS"), ("min_spread_deg", "MIN_SPREAD_DEG")):
        m = re.search(r"\bconst\s+" + name + r"\s*=\s*([0-9]+(?:\.[0-9]+)?)", text)
        if not m:
            raise ValueError(f"constant {name} not found in main.ts")
        out[key] = float(m.group(1))
    return out


def read_constants(constants: str | None = None, bundle: str | None = None) -> dict:
    """-> {"min_views","min_spread_deg","source"}. --bundle (scene.json['honest']) wins when given; else the constants
    file. Fails loudly if neither source has both values."""
    if bundle:
        p = Path(bundle) / "scene.json"
        h = json.loads(p.read_text()).get("honest") or {}
        if "min_views" not in h or "min_spread_deg" not in h:
            raise ValueError(f"{p} has no honest.min_views / honest.min_spread_deg")
        return {"min_views": float(h["min_views"]), "min_spread_deg": float(h["min_spread_deg"]), "source": str(p)}
    p = Path(constants or DEFAULT_CONSTANTS)
    if not p.exists():
        raise ValueError(f"constants file {p} does not exist (and no --bundle given)")
    d = json.loads(p.read_text())
    if "min_views" not in d or "min_spread_deg" not in d:
        raise ValueError(f"{p} lacks min_views / min_spread_deg")
    return {"min_views": float(d["min_views"]), "min_spread_deg": float(d["min_spread_deg"]),
            "source": f"{p} (from {d.get('source')} @ {str(d.get('git_head'))[:8]})"}


# ------------------------------------------------------------------ statistics (numpy only)
def spearman(x, y) -> float:
    """Rank correlation; NaN when either side is constant or fewer than 3 values."""
    from scipy.stats import spearmanr
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) < 3 or np.ptp(x) == 0 or np.ptp(y) == 0:
        return float("nan")
    return float(spearmanr(x, y).statistic)


def auc(signal, is_observed) -> float:
    """P(signal of a random observed block > signal of a random unobserved block), ties count half.
    NaN if either class is empty."""
    from scipy.stats import rankdata
    s, o = np.asarray(signal, float), np.asarray(is_observed, bool)
    n1, n0 = int(o.sum()), int((~o).sum())
    if n1 == 0 or n0 == 0:
        return float("nan")
    r = rankdata(s)
    return float((r[o].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


# ------------------------------------------------------------------ blocks
def block_stats(err_map, sig_maps: dict, observed, unobserved, unknown, n_views_eval=None, block=BLOCK):
    """Per full 16 x 16 block (partial edge blocks dropped). Inputs are numpy (H,W) maps (err_map = per-pixel mean
    absolute error over channels). Blocks containing ANY unknown pixel are left out (counted).
    -> dict of arrays over kept blocks: err, S1..S5, obs_frac, unobs_frac, label (1 observed, 0 unobserved,
    -1 mixed), nviews_eval, by, bx; plus n_unknown_blocks, n_blocks_total."""
    H, W = err_map.shape
    nh, nw = H // block, W // block

    def agg(a):
        a = np.asarray(a, float)[:nh * block, :nw * block]
        return a.reshape(nh, block, nw, block).mean(axis=(1, 3))

    unk = agg(unknown) > 0
    keep = ~unk
    obs_f, unobs_f = agg(observed), agg(unobserved)
    label = np.full(obs_f.shape, LAB_MIXED, int)
    label[obs_f >= LABEL_SHARE] = LAB_OBS
    label[unobs_f >= LABEL_SHARE] = LAB_UNOBS
    by, bx = np.nonzero(keep)
    out = {"err": agg(err_map)[keep], "obs_frac": obs_f[keep], "unobs_frac": unobs_f[keep], "label": label[keep],
           "by": by, "bx": bx, "n_unknown_blocks": int(unk.sum()), "n_blocks_total": int(nh * nw)}
    for k in SIGNALS:
        out[k] = agg(sig_maps[k])[keep]
    out["nviews_eval"] = (agg(n_views_eval)[keep] if n_views_eval is not None else np.full(int(keep.sum()), np.nan))
    return out


def concat_blocks(per_image: list) -> dict:
    keys = ("err", "obs_frac", "unobs_frac", "label", "by", "bx", "nviews_eval") + SIGNALS
    out = {k: np.concatenate([b[k] for b in per_image]) for k in keys}
    out["image_idx"] = np.concatenate([np.full(len(b["err"]), i) for i, b in enumerate(per_image)])
    out["n_unknown_blocks"] = int(sum(b["n_unknown_blocks"] for b in per_image))
    out["n_blocks_total"] = int(sum(b["n_blocks_total"] for b in per_image))
    return out


def separation_table(b: dict) -> dict:
    """Per signal: Spearman against error over ALL kept blocks (mixed included); AUC over observed vs unobserved
    blocks (mixed left out); counts."""
    lab = b["label"]
    sel = lab != LAB_MIXED
    t = {"n_blocks": int(len(lab)), "n_observed": int((lab == LAB_OBS).sum()), "n_unobserved": int((lab == LAB_UNOBS).sum()),
         "n_mixed": int((lab == LAB_MIXED).sum()), "signals": {}}
    for k in SIGNALS:
        t["signals"][k] = {"spearman": spearman(b[k], b["err"]), "auc": auc(b[k][sel], lab[sel] == LAB_OBS)}
    return t


def controls(b: dict, seed: int = 0) -> dict:
    """The four control arms (PART B). Each returns Spearman / AUC on the SAME blocks.
    shuffled: every signal permuted over blocks; sign: signal = minus the error; ceiling: signal = the evaluator's
    observed share; evaluator_count: block mean of the evaluator's own n_views (uses evaluator knowledge: a ceiling
    for reading the others, never a method)."""
    lab = b["label"]
    sel = lab != LAB_MIXED
    rng = np.random.default_rng(seed)
    sh = {}
    for k in SIGNALS:
        p = rng.permutation(len(b[k]))
        sh[k] = {"spearman": spearman(b[k][p], b["err"]), "auc": auc(b[k][p][sel], lab[sel] == LAB_OBS)}
    out = {"shuffled": sh,
           "sign_minus_error": {"spearman": spearman(-b["err"], b["err"]), "auc": auc((-b["err"])[sel], lab[sel] == LAB_OBS)},
           "separation_ceiling_observed_share": {"spearman": spearman(b["obs_frac"], b["err"]),
                                                 "auc": auc(b["obs_frac"][sel], lab[sel] == LAB_OBS)}}
    nv = b["nviews_eval"]
    out["evaluator_count_n_views"] = ({"spearman": spearman(nv, b["err"]), "auc": auc(nv[sel], lab[sel] == LAB_OBS)}
                                      if np.isfinite(nv).all() else {"spearman": float("nan"), "auc": float("nan")})
    return out


def control_verdicts(c: dict) -> dict:
    """Expected values from the brief. -> {name: bool}."""
    ok = {}
    for k, v in c["shuffled"].items():
        ok[f"shuffled_{k}"] = bool(abs(v["spearman"]) < 0.05 and 0.45 <= v["auc"] <= 0.55)
    ok["sign"] = bool(abs(c["sign_minus_error"]["spearman"] + 1.0) < 5e-4)
    ok["ceiling"] = bool(abs(c["separation_ceiling_observed_share"]["auc"] - 1.0) < 5e-4)
    return ok


# ------------------------------------------------------------------ pixel rule and its price
def false_claim_counts(unobserved, present_ok, alpha_ok=None) -> dict:
    """curves.unobserved_numbers' own count: n_false_claim = claimed AND alpha >= 0.5 over the unobserved pixels."""
    import torch
    from afterframe.eval.curves import unobserved_numbers
    un = torch.as_tensor(unobserved).bool()
    z = torch.zeros(un.shape + (3,))
    return unobserved_numbers(z, z, un, torch.as_tensor(present_ok).bool(),
                              torch.as_tensor(alpha_ok if alpha_ok is not None else np.ones(un.shape, np.float32)))


def present_mask(s5, thr=PRESENT_THRESHOLD):
    return np.asarray(s5) >= thr


def smoke_support_blocks(rng, h=64, w=256, flip=False):
    """Synthetic image: error is high exactly where support is low (flip = reversed). Left half supported."""
    sup = np.tile(np.linspace(1.0, 0.0, w), (h, 1)) + rng.normal(0, 0.02, (h, w))   # support falls left to right
    err = (1 - sup) * 0.5 + rng.normal(0, 0.005, (h, w)) if not flip else sup * 0.5 + rng.normal(0, 0.005, (h, w))
    unobs = np.zeros((h, w)); unobs[:, w // 2:] = 1.0
    obs = 1 - unobs
    maps = {k: sup.copy() for k in SIGNALS}
    return block_stats(np.abs(err), maps, obs, unobs, np.zeros((h, w)), obs * 3)


# ------------------------------------------------------------------ the GPU part
def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def _js(o):
    if isinstance(o, dict):
        return {str(k): _js(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_js(v) for v in o]
    if isinstance(o, (np.floating, float)):
        f = float(o)
        return f if np.isfinite(f) else None
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def _render_signals(model_splats, signal_vals, w2c, K, W, H, device):
    """Alpha-weighted mean of three per-splat values (n_views, spread, not_weak) over each pixel, with the same
    rasteriser settings as the trainer's render. -> (alpha (H,W), sig (H,W,3)); 0 where alpha < 1e-6."""
    import torch
    from gsplat import rasterization
    s = model_splats
    with torch.no_grad():
        col, alpha, _ = rasterization(
            means=s["means"], quats=s["quats"], scales=torch.exp(s["scales"]), opacities=torch.sigmoid(s["opacities"]),
            colors=signal_vals, viewmats=w2c, Ks=K, width=W, height=H, packed=False, near_plane=0.01, far_plane=1e10)
    a = alpha[0, ..., 0]
    mean = col[0] / a.clamp(min=1e-6)[..., None]
    mean = torch.where(a[..., None] < 1e-6, torch.zeros_like(mean), mean)
    return a, mean


def _subset(splats, idx):
    return {k: v[idx] for k, v in splats.items()}


def run(a):
    import torch
    from afterframe.eval import curves as C, metrics as M
    from afterframe.eval.refgeom_scene import arm_dirs
    from afterframe.export.support import (compute_support, depth_fn_from_splats, pack_support, select_splats,
                                           unpack_support)
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.methods.splat_model import SplatModel

    t0 = time.time()
    dev = "cuda"
    const = read_constants(a.constants, a.bundle)
    out = Path(a.out)
    (out / "check").mkdir(parents=True, exist_ok=True)
    cfg = json.loads((Path(a.run) / "config.json").read_text())
    scene = load_colmap_scene(cfg["scene"], a.images)
    mdir = arm_dirs(a.name)["off_path"]
    train = [l.strip() for l in (mdir / "train.txt").read_text().split() if l.strip()]
    test = [l.strip() for l in (mdir / "test.txt").read_text().split() if l.strip()]
    assert train == cfg["train_names"], "the run was not trained on the mask directory's training list"
    assert not set(train) & set(test), "a test photo is in the training list"
    if a.only_first:
        test = test[: a.only_first]
    model = SplatModel.from_run(a.run, dev)
    assert model.train_names == train
    S = model.splats
    N = len(S["means"])

    # ---- 1. support from TRAINING cameras only
    sup_file = out / "support.npz"
    tr_idx = [scene.index(n) for n in train]
    te_idx = {scene.index(n) for n in test}
    assert not (set(tr_idx) & te_idx), "a test camera index is among the support cameras"
    if sup_file.exists() and not a.recompute_support:
        z = np.load(sup_file)
        assert list(z["train_names"]) == train and int(z["N"]) == N
        nv, sp = z["n_views"], z["spread_deg"]
        print("support loaded from", sup_file)
    else:
        fn = depth_fn_from_splats(S, scene, train, sh_degree=model.sh_degree, device=dev)
        ts = time.time()
        nv, sp = compute_support(S["means"].cpu().numpy(), scene.w2c[tr_idx], scene.K[tr_idx], scene.width, scene.height,
                                 fn, device=dev)
        print(f"support computed for {N} splats from {len(tr_idx)} training cameras in {time.time() - ts:.0f} s")
        np.savez(sup_file, n_views=nv, spread_deg=sp, train_names=np.array(train), N=N)
    if a.support_only:
        print("support only: done")
        return
    # what the viewer reads: uint8 n_views, uint8 spread degrees
    nvq, spq = unpack_support(pack_support(nv, sp))
    nvq, spq = nvq.astype(np.float32), spq.astype(np.float32)
    notweak = ((nvq >= const["min_views"]) & (spq >= const["min_spread_deg"])).astype(np.float32)

    keep = select_splats(S["opacities"].cpu(), S["scales"].cpu(), a.k)
    keep_t = torch.from_numpy(keep).to(dev)
    arms = {"full": (S, np.arange(N)), "topk": (_subset(S, keep_t), keep)}
    sigvals = {nm: torch.from_numpy(np.stack([nvq[idx], spq[idx], notweak[idx]], 1)).to(dev) for nm, (_, idx) in arms.items()}

    images = lambda n: M.load_image(scene.image_dir / n)
    mean_rgb = torch.stack([images(n).reshape(-1, 3).mean(0) for n in train]).mean(0).to(dev)

    geo = {n: np.load(mdir / f"{Path(n).stem}.npz") for n in test}
    masks = {n: C.image_masks(g["observed"], g["novelty_deg"], g["unknown"]) for n, g in geo.items()}
    n_unobs_blocks = {}
    for n in test:
        g = geo[n]
        bs = block_stats(np.zeros(g["observed"].shape), {k: np.zeros(g["observed"].shape) for k in SIGNALS},
                         g["observed"], ~g["observed"] & ~g["unknown"], g["unknown"])
        n_unobs_blocks[n] = int((bs["label"] == LAB_UNOBS).sum())
    picks = sorted(test, key=lambda n: -n_unobs_blocks[n])[:2]

    # ---- 2.-4. renders, signals, blocks, pixel counts
    per = {nm: [] for nm in arms}
    pix = {nm: {"unobserved": 0, "layer_false": 0, "stock_false": 0, "observed": 0, "hidden_observed": 0} for nm in arms}
    prim = {nm: {"plain": [], "layer": []} for nm in arms}
    for ti, name in enumerate(test):
        i = scene.index(name)
        photo = images(name).to(dev)
        K = torch.from_numpy(scene.K[i]).float().to(dev)[None]
        w2c = torch.from_numpy(scene.w2c[i]).float().to(dev)[None]
        m = {k: v.to(dev) for k, v in masks[name].items()}
        counted = C.counting_masks(m)
        for nm, (spl, idx) in arms.items():
            sub = SplatModel.__new__(SplatModel)
            sub.device, sub.splats, sub.sh_degree = model.device, spl, model.sh_degree
            r = SplatModel.render(sub, scene.K[i], scene.w2c[i], scene.width, scene.height)
            rgb, alpha = r["rgb"].detach().float().clamp(0, 1), r["alpha"].detach()
            sa, sg = _render_signals(spl, sigvals[nm], w2c, K, scene.width, scene.height, dev)
            assert torch.allclose(sa, alpha, atol=1e-4), "signal render and picture render disagree on alpha"
            s_maps = {"S1": sg[..., 0], "S2": sg[..., 1], "S3": sg[..., 2], "S4": alpha, "S5": sg[..., 2] * alpha}
            err = (rgb - photo).abs().mean(-1)
            claimed = s_maps["S5"] >= PRESENT_THRESHOLD
            # false-claim counts as curves.py counts them
            lay = C.unobserved_numbers(rgb, photo, m["unobserved"], claimed, alpha)
            stk = C.unobserved_numbers(rgb, photo, m["unobserved"], torch.ones_like(claimed), alpha)
            p = pix[nm]
            p["unobserved"] += lay["n_unobserved"]; p["layer_false"] += lay["n_false_claim"]; p["stock_false"] += stk["n_false_claim"]
            p["observed"] += int(m["observed"].sum()); p["hidden_observed"] += int((m["observed"] & ~claimed).sum())
            if "primary" in counted:
                pm = m["primary"]
                v0, _ = M.masked_psnr(rgb, photo, pm)
                v1, _ = M.masked_psnr(M.apply_refusal(rgb, pm & ~claimed, mean_rgb), photo, pm)
                prim[nm]["plain"].append(M.cap_psnr(v0)); prim[nm]["layer"].append(M.cap_psnr(v1))
            np_ = lambda t: t.detach().float().cpu().numpy()
            bs = block_stats(np_(err), {k: np_(v) for k, v in s_maps.items()}, np_(m["observed"]), np_(m["unobserved"]),
                             np_(m["unknown"]), geo[name]["n_views"].astype(np.float32))
            per[nm].append(bs)
            if nm == "full" and name in picks:
                _picture(out / "check" / f"{Path(name).stem}.png", photo, rgb, err, s_maps, claimed, m["observed"], m["unknown"])
        print(f"[{ti + 1}/{len(test)}] {name} done ({time.time() - t0:.0f} s)", flush=True)

    # ---- 5. numbers
    res = {"meta": {"run": a.run, "name": a.name, "images": a.images, "k": a.k, "n_splats": N, "n_topk": int(len(keep)),
                    "n_train_cameras": len(train), "n_test_images": len(test), "only_first": a.only_first,
                    "masks_dir": str(mdir), "depth_source": "oracle (all-image splat; weakest rung), tol 1%",
                    "constants": const, "block": BLOCK, "label_share": LABEL_SHARE, "present_threshold": PRESENT_THRESHOLD,
                    "signals": SIGNAL_TEXT, "git": _git(), "wall_s": None,
                    "support_note": "n_views uint8-capped, spread rounded to whole degrees, exactly as support.bin stores them",
                    "alignment": "identity (reference cameras of the test photos; step 09 alignment s=1.0, rms 3e-16)",
                    "empty_pixel_note": "pixels with alpha < 1e-6 get signals 0 (S5 = 0, never presented as filmed)"},
           "arms": {}}
    npz = {}
    sc = json.loads(Path("runs/offpath/garden/sector/seed0/scores.json").read_text()) if a.name == "garden" else None
    ref_prim = None
    for nm in arms:
        b = concat_blocks(per[nm])
        tab = separation_table(b)
        ctl = controls(b, seed=0)
        pooled_img = []
        for j, bs in enumerate(per[nm]):
            t = separation_table(bs)
            pooled_img.append({"image": test[j], "n_blocks": t["n_blocks"], "n_observed": t["n_observed"],
                               "n_unobserved": t["n_unobserved"], "signals": t["signals"]})
        p = pix[nm]
        res["arms"][nm] = {
            "n_blocks": {"kept": tab["n_blocks"], "observed": tab["n_observed"], "unobserved": tab["n_unobserved"],
                         "mixed": tab["n_mixed"], "left_out_unknown": b["n_unknown_blocks"], "total_full_blocks": b["n_blocks_total"]},
            "signals": tab["signals"], "controls": ctl, "control_ok": control_verdicts(ctl),
            "false_claim": {"n_unobserved_pixels": p["unobserved"],
                            "stock_alpha_ge_0.5": p["stock_false"] / p["unobserved"] if p["unobserved"] else None,
                            "layer_S5_ge_0.5": p["layer_false"] / p["unobserved"] if p["unobserved"] else None},
            "price": {"observed_pixels": p["observed"], "share_observed_hidden": p["hidden_observed"] / p["observed"],
                      "primary_psnr_plain": float(np.mean(prim[nm]["plain"])) if prim[nm]["plain"] else None,
                      "primary_psnr_with_rule_fill": float(np.mean(prim[nm]["layer"])) if prim[nm]["layer"] else None,
                      "primary_n_images": len(prim[nm]["plain"])},
            "per_image": pooled_img}
        for k in ("err", "obs_frac", "unobs_frac", "label", "by", "bx", "nviews_eval", "image_idx") + SIGNALS:
            npz[f"{nm}_{k}"] = b[k]
    # reproduction of step 09
    if sc is not None and not a.only_first:
        un = sum(r["unobserved"]["stock"]["raw"]["n_false_claim"] for r in sc["images"]) / sum(r["unobserved"]["stock"]["raw"]["n_unobserved"] for r in sc["images"])
        got = res["arms"]["full"]["false_claim"]["stock_alpha_ge_0.5"]
        res["repro_step09"] = {"step09_scores_json": un, "this_run_full_model": got, "abs_diff": abs(got - un), "tol": REPRO_TOL,
                               "ok": bool(abs(got - un) <= REPRO_TOL)}
        pr = [r["methods"]["stock"]["raw"]["primary"]["psnr"] for r in sc["images"] if "primary" in r["methods"]["stock"]["raw"]]
        res["repro_step09"]["primary_psnr_raw_step09"] = float(np.mean([M.cap_psnr(x) for x in pr]))
    res["meta"]["wall_s"] = time.time() - t0
    (out / "honesty.json").write_text(json.dumps(_js(res), indent=1))
    np.savez(out / "blocks.npz", **npz)
    print(json.dumps(_js({k: v for k, v in res.items() if k != "arms"}), indent=1)[:2500])
    for nm in arms:
        print(nm, json.dumps(_js({k: res["arms"][nm][k] for k in ("n_blocks", "signals", "false_claim", "price", "control_ok")}), indent=1))
    if "repro_step09" in res and not res["repro_step09"]["ok"]:
        raise SystemExit(f"STOP: stock false-claim rate {res['repro_step09']['this_run_full_model']:.4f} differs from step 09 "
                         f"{res['repro_step09']['step09_scores_json']:.4f} by more than {REPRO_TOL}")
    bad = [k for nm in arms for k, v in res["arms"][nm]["control_ok"].items() if not v]
    if bad:
        raise SystemExit(f"STOP: controls did not print their expected values: {bad}")


def _picture(path, photo, rgb, err, s_maps, claimed, observed, unknown):
    """photo | render | abs error (x4, clipped) | S3 | S5 >= 0.5 | evaluator's observed mask (green) / unobserved (red)."""
    import cv2
    t = lambda x: x.detach().float().cpu().numpy()
    h, w = err.shape
    gray = lambda m: np.repeat(np.clip(m, 0, 1)[..., None], 3, 2)
    ob = t(observed) > 0.5
    unk = t(unknown) > 0.5
    emask = np.zeros((h, w, 3), np.float32)
    emask[ob] = (0.2, 0.8, 0.2); emask[~ob & ~unk] = (0.85, 0.15, 0.15); emask[unk] = (0.3, 0.3, 0.3)
    panels = [t(photo), t(rgb), gray(t(err) * 4), gray(t(s_maps["S3"])), gray(t(claimed).astype(np.float32)), emask]
    names = ["photo", "render", "abs error x4", "S3 share not weak", "S5>=0.5 shown as filmed", "evaluator: green obs, red unobs"]
    outp = []
    for p, n in zip(panels, names):
        im = (np.clip(p, 0, 1) * 255).astype(np.uint8)[..., ::-1].copy()
        cv2.putText(im, n, (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        outp.append(im)
    rows = [np.concatenate(outp[:3], 1), np.concatenate(outp[3:], 1)]
    cv2.imwrite(str(path), np.concatenate(rows, 0))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--name", default="garden")
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--k", type=int, default=1_500_000)
    ap.add_argument("--out", required=True)
    ap.add_argument("--constants", default=None, help=f"JSON with min_views/min_spread_deg (default {DEFAULT_CONSTANTS})")
    ap.add_argument("--bundle", default=None, help="read the constants from BUNDLE/scene.json['honest'] instead")
    ap.add_argument("--only-first", type=int, default=0)
    ap.add_argument("--support-only", action="store_true")
    ap.add_argument("--recompute-support", action="store_true")
    run(ap.parse_args(argv))


if __name__ == "__main__":
    main()
