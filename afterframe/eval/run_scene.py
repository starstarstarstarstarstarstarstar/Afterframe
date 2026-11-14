"""One scene, one split: score stock-refposes, the nulls and the oracle at the test poses (docs/PREREG.md 3-9, 12).

  # GPU part (through the queue): render + refine + score; writes OUT/scores.json, OUT/strips/*.png, prints tables
  .venv/bin/python -m afterframe.eval.run_scene --scene garden --split every8|sector --steps 30000 --seed 0 \
      --stock-run runs/calib_garden_30k --oracle-run runs/oracle_garden --out runs/offpath/garden/every8/seed0
  # CPU: re-print the tables / checks from an existing scores.json (does not re-render; says so)
  .venv/bin/python -m afterframe.eval.run_scene --score-only --out runs/offpath/garden/every8/seed0
  # CPU: docs/RESULTS_DEV.md from the scores.json of both splits
  .venv/bin/python -m afterframe.eval.run_scene --report --scene garden --root runs/offpath/garden --seed 0

Nothing is trained here: the stock model ("stock-refposes" = the stock trainer on REFERENCE cameras, a diagnostic and
not the baseline) and the oracle come from existing runs. Masks are runs/refgeom/<scene>/<split>/<stem>.npz (oracle depth,
tolerance 1%). The stock model's depth feeds N1. Variants: raw = rendered at the aligned reference pose, as is;
colour = plus the 3x3+offset colour fit; refined = plus <=100 steps of camera-only refinement (differentiable models only;
nulls get the colour fit only) - the headline variant, with raw printed beside it.
"""
from __future__ import annotations

import argparse
import copy
import json
import subprocess
from pathlib import Path

import numpy as np
import torch

from afterframe.eval import align
from afterframe.eval import curves as C
from afterframe.eval import metrics as M
from afterframe.eval.nulls import FloorNull, NearestFrame, PhotoMethod, Reprojected, SplatDepth
from afterframe.eval.splits import offpath_split
from afterframe.ingest.colmap_scene import load_colmap_scene, read_list

NULLS = ("floor", "N0", "N1", "N1x4")
MODELS = ("stock", "oracle")
TABLE_METHODS = ("floor", "N0", "N1", "N1x4", "stock", "oracle")
VARIANTS = ("raw", "colour", "refined")
CHECK_METHODS = ("check_photo", "check_shift2")
DATA = Path("data/mipnerf360")


def _js(o):
    return o.item() if hasattr(o, "item") else str(o)


def _git():
    try:
        return subprocess.check_output(["git", "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"


def _splits(scene, folder, split, refgeom_root):
    from afterframe.eval.splits import canonical_split
    train, test = canonical_split(split, folder, scene.names, scene.w2c)
    d = Path(refgeom_root) / folder / split
    assert train == read_list(d / "train.txt") and test == read_list(d / "test.txt"), \
        f"canonical_split({split}) differs from {d}/{{train,test}}.txt"
    info = offpath_split(folder, scene.names, scene.w2c)[2] if split == "sector" else {"rule": "every8"}
    return train, test, info


def _strip(photo, imgs, nov, obs, path):
    import cv2
    def u8(t):
        return (t.clamp(0, 1).cpu().numpy() * 255 + 0.5).astype(np.uint8)[..., ::-1]
    n = nov.cpu().numpy()
    nm = np.clip(np.nan_to_num(n, nan=0) / 90.0, 0, 1)
    col = cv2.applyColorMap((nm * 255).astype(np.uint8), cv2.COLORMAP_TURBO)
    col[~obs.cpu().numpy()] = (30, 30, 30)
    row = np.concatenate([u8(photo)] + [u8(i) for i in imgs] + [col], 1)
    s = 0.34
    row = cv2.resize(row, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(path), row)


def run(a):
    from afterframe.methods.splat_model import SplatModel
    dev = torch.device("cuda")
    out = Path(a.out)
    (out / "strips").mkdir(parents=True, exist_ok=True)
    folder = a.scene
    scene = load_colmap_scene(DATA / folder, a.images)
    train, test, info = _splits(scene, folder, a.split, a.refgeom_root)
    if a.only_first:
        test = test[:a.only_first]
    cfgs = {m: json.loads((Path(r) / "config.json").read_text()) for m, r in (("stock", a.stock_run), ("oracle", a.oracle_run))}
    assert cfgs["stock"]["steps"] == a.steps and cfgs["stock"]["seed"] == a.seed, "stock run config != --steps/--seed"
    assert cfgs["stock"]["train_names"] == train, "stock run was not trained on this split's training list"
    assert cfgs["oracle"]["steps"] == a.steps
    stock, oracle = SplatModel.from_run(a.stock_run, "cuda"), SplatModel.from_run(a.oracle_run, "cuda")
    ref_c2w = {m: np.linalg.inv(scene.w2c[[scene.index(n) for n in mod.train_names]]) for m, mod in (("stock", stock), ("oracle", oracle))}
    sim = {m: align.align_cameras(mod.train_c2w, ref_c2w[m]) for m, mod in (("stock", stock), ("oracle", oracle))}
    simr = {m: {"s": s.s, "rms_frac": s.rms_frac, "n_used": s.n_used} for m, s in sim.items()}
    print("alignment (reference -> method frame):", simr)
    images = lambda n: M.load_image(scene.image_dir / n)
    tr_imgs_mean = torch.stack([images(n).reshape(-1, 3).mean(0) for n in train]).mean(0)
    mean_rgb = tr_imgs_mean.tolist()
    tr_idx = [scene.index(n) for n in stock.train_names]
    tr_c2w, tr_K = stock.train_c2w, scene.K[tr_idx]
    depth = SplatDepth(stock)
    methods = {"floor": FloorNull(stock.train_names, tr_c2w, mean_rgb, "cuda"),
               "N0": NearestFrame(stock.train_names, tr_c2w, tr_K, images, stock.scene_extent(), "cuda"),
               "N1": Reprojected(stock.train_names, tr_c2w, tr_K, images, depth, mean_rgb, 1, extent=stock.scene_extent(), device="cuda"),
               "N1x4": Reprojected(stock.train_names, tr_c2w, tr_K, images, depth, mean_rgb, 4, extent=stock.scene_extent(), device="cuda"),
               "stock": stock, "oracle": oracle}
    # which two test images get a picture: the two with the most pixels in the primary mask
    geo = {n: np.load(Path(a.refgeom_root) / folder / a.split / f"{Path(n).stem}.npz") for n in test}
    prim_px = {n: int((M.band_index(torch.from_numpy(g["novelty_deg"])) >= C.FIRST_PRIMARY_BAND).sum()) for n, g in geo.items()}
    pick = sorted(test, key=lambda n: -prim_px[n])[:2]
    records = []
    for ti, name in enumerate(test):
        g = geo[name]
        i = scene.index(name)
        photo = images(name).to(dev)
        masks = {k: v.to(dev) for k, v in C.image_masks(g["observed"], g["novelty_deg"], g["unknown"]).items()}
        counted = C.counting_masks(masks)
        K = scene.K[i]
        rec = {"image": name, "counted": counted, "frac": {k: float(masks[k].float().mean()) for k in C.MASK_ORDER + ("unobserved", "unknown")},
               "methods": {}, "unobserved": {}, "whole_psnr": {}, "pose_info": {}}
        keep = {}
        for mname in TABLE_METHODS + CHECK_METHODS:
            if mname == "check_photo":
                m = PhotoMethod(photo)
            elif mname == "check_shift2":
                m = PhotoMethod(photo.clone(), 2)
            else:
                m = methods[mname]
            sm = "oracle" if mname == "oracle" else "stock"
            w2c = align.ref_pose_in_method_frame(sim[sm], scene.w2c[i])
            r0 = m.render(K, w2c, scene.width, scene.height)
            raw = r0["rgb"].detach().float().clamp(0, 1)
            claimed = r0.get("claimed", torch.ones(raw.shape[:2], dtype=torch.bool, device=dev))
            alpha = r0["alpha"].detach()
            imgs = {"raw": raw}
            if mname in CHECK_METHODS:
                variants = ("raw",)
            else:
                variants = VARIANTS
                Mx, bx = align.fit_colour(raw, photo)
                imgs["colour"] = align.apply_colour(raw, Mx, bx)
                if m.differentiable:
                    w2c_r, pinfo = align.refine_test_pose(m, K, w2c, photo, align.MAX_REFINE_STEPS, align.DEFAULT_LR)
                    pr = m.render(K, w2c_r, scene.width, scene.height)["rgb"].detach().float().clamp(0, 1)
                    M2, b2 = align.fit_colour(pr, photo)
                    imgs["refined"] = align.apply_colour(pr, M2, b2)
                    rec["pose_info"][mname] = {k: pinfo[k] for k in ("rot_deg", "trans_frac_extent", "loss_start", "loss_best")}
                else:
                    imgs["refined"] = imgs["colour"]
            rec["methods"][mname], rec["unobserved"][mname], rec["whole_psnr"][mname] = {}, {}, {}
            for v in variants:
                rec["methods"][mname][v] = {k: C.masked_scores(imgs[v], photo, masks[k], claimed, mean_rgb) for k in counted if k in C.MASK_ORDER}
                rec["unobserved"][mname][v] = C.unobserved_numbers(imgs[v], photo, masks["unobserved"], claimed, alpha)
                rec["whole_psnr"][mname][v] = M.masked_psnr(imgs[v], photo, torch.ones_like(masks["observed"]))[0]
            if name in pick and mname in ("stock", "N1", "oracle"):
                keep[mname] = imgs["raw"]
        if name in pick:
            _strip(photo, [keep["stock"], keep["N1"], keep["oracle"]], torch.from_numpy(g["novelty_deg"]), torch.from_numpy(g["observed"]),
                   out / "strips" / f"{Path(name).stem}_photo_stock_N1_oracle_novelty.png")
        records.append(rec)
        print(f"[{ti + 1}/{len(test)}] {name} counted={counted}", flush=True)
    meta = {"scene": folder, "split": a.split, "split_info": {k: (float(v) if isinstance(v, (np.floating,)) else v) for k, v in info.items()},
            "steps": a.steps, "seed": a.seed, "images": a.images, "stock_run": a.stock_run, "oracle_run": a.oracle_run,
            "stock_label": "stock-refposes (reference cameras; diagnostic, not the baseline)",
            "depth_source_masks": "oracle (all-image splat, weakest rung), tol 1%", "depth_source_N1": "stock-refposes model depth",
            "pose_nudge_lr": align.DEFAULT_LR, "pose_nudge_steps": align.MAX_REFINE_STEPS, "alignment": simr,
            "train_mean_rgb": mean_rgb, "n_train": len(train), "n_test": len(test), "pictures": pick, "git": _git(),
            "stock_step02_mean_psnr": (json.loads((Path(a.stock_run) / "metrics.json").read_text())["mean"].get("psnr")
                                        if (Path(a.stock_run) / "metrics.json").exists() else None)}
    (out / "scores.json").write_text(json.dumps({"meta": meta, "images": records}, indent=1, allow_nan=True, default=_js))
    return json.loads((out / "scores.json").read_text())


# ------------------------------------------------------------------ CPU: tables and checks
def all_values(data):
    recs = data["images"]
    return {m: {v: C.scene_values(recs, m, v) for v in VARIANTS} for m in TABLE_METHODS}


def checks(data):
    """The four checks of the brief. Reported as they come out; nothing is tuned to make one pass."""
    recs, meta = data["images"], data["meta"]
    vals = all_values(data)
    res = []
    for v in ("raw", "refined"):
        bad = []
        for mk in C.BAND_KEYS + (C.PRIMARY,):
            o, s = vals["oracle"][v][mk]["psnr"], vals["stock"][v][mk]["psnr"]
            if o is not None and s is not None and o < s:
                bad.append(f"{C.LABEL[mk]}: oracle {o:.2f} < stock {s:.2f}")
        res.append({"check": f"oracle >= stock in every band ({v})", "passed": not bad, "detail": "; ".join(bad) or "holds in every band with data"})
    for v in ("raw", "refined"):
        bad = []
        for mk in C.BAND_KEYS + (C.PRIMARY,):
            f = vals["floor"][v][mk]["psnr"]
            if f is None:
                continue
            for m in TABLE_METHODS:
                p = vals[m][v][mk]["psnr"]
                if m != "floor" and p is not None and p < f:
                    bad.append(f"{C.LABEL[mk]}: {m} {p:.2f} < floor {f:.2f}")
        res.append({"check": f"floor is the lowest PSNR in every band ({v})", "passed": not bad, "detail": "; ".join(bad) or "holds in every band with data"})
    s02 = meta.get("stock_step02_mean_psnr")
    mine = float(np.mean([r["whole_psnr"]["stock"]["raw"] for r in recs]))
    if meta["split"] == "every8" and s02 is not None:
        res.append({"check": "stock every8 whole-image mean PSNR within 0.1 dB of step 02", "passed": abs(mine - s02) <= 0.1,
                    "detail": f"this run {mine:.3f} dB (raw, unnudged, uncapped) vs step 02 {s02:.3f} dB, diff {mine - s02:+.3f}"})
    else:
        res.append({"check": "stock whole-image mean PSNR vs step 02", "passed": None,
                    "detail": f"not applicable on {meta['split']} (no step-02 number for this split); this run {mine:.3f} dB raw"})
    # instrument
    bad = []
    for mk in C.BAND_KEYS + (C.PRIMARY,):
        for rr in recs:
            if mk not in rr["methods"]["check_photo"]["raw"]:
                continue
            p, ps = rr["methods"]["check_photo"]["raw"][mk], rr["methods"]["check_shift2"]["raw"][mk]
            if not (p["psnr"] == float("inf") and p["lpips"] < 1e-6 and abs(p["ssim"] - 1) < 1e-4):
                bad.append(f"{rr['image']} {mk}: photo-as-method psnr {p['psnr']} lpips {p['lpips']}")
            if not (np.isfinite(ps["psnr"]) and ps["psnr"] < p["psnr"]):
                bad.append(f"{rr['image']} {mk}: shifted photo psnr {ps['psnr']}")
    res.append({"check": "instrument: photo as a method = inf PSNR / LPIPS 0; photo shifted 2 px = finite drop, every band, every counting image",
                "passed": not bad, "detail": "; ".join(bad[:5]) or "holds"})
    return res


def print_tables(data):
    meta, recs = data["meta"], data["images"]
    vals = all_values(data)
    cols = list(C.BAND_KEYS) + [C.PRIMARY]
    print(f"\n=== {meta['scene']} / {meta['split']} / seed {meta['seed']} / {meta['steps']} steps  |  split rule {meta['split_info'].get('rule')}"
          f" ratio {meta['split_info'].get('ratio_sector', '-')}  |  stock = {meta['stock_label']}  |  git {meta['git']}")
    print(f"masks: {meta['depth_source_masks']}; N1 depth: {meta['depth_source_N1']}; pose nudge lr {meta['pose_nudge_lr']} x {meta['pose_nudge_steps']} steps")
    for v in VARIANTS:
        print(f"\nPSNR dB, scene mean over counting images, variant={v}   (n = counting images; 'no data' = none)")
        print("  " + "method".ljust(8) + "".join(f"{C.LABEL[c]:>13}" for c in cols))
        for m in TABLE_METHODS:
            print("  " + m.ljust(8) + "".join(f"{C.fmt(vals[m][v][c]['psnr']):>9} n={vals[m][v][c]['n_images']:<2}" for c in cols))
    print("\nrefined LPIPS (VGG) / SSIM on the composite, primary mask and band 0-5:")
    for m in TABLE_METHODS:
        p, b = vals[m]["refined"][C.PRIMARY], vals[m]["refined"]["band0"]
        print(f"  {m:8} primary lpips {C.fmt(p['lpips'], 3)} ssim {C.fmt(p['ssim'], 3)} | 0-5 lpips {C.fmt(b['lpips'], 3)} ssim {C.fmt(b['ssim'], 3)}")
    er = C.explorable_range(vals, "stock", NULLS)
    print(f"\nexplorable range (stock, refined, vs best of {NULLS}) = {er['widest_band']}  [{er['label']}]")
    print("\nunobserved pixels (pooled, refined):")
    for m in TABLE_METHODS:
        u = C.pooled_unobserved(recs, m, "refined")
        print(f"  {m:8} abstain {C.fmt(u['abstain_rate'], 3)} false-claim {C.fmt(u['false_claim_rate'], 3)} invention PSNR {C.fmt(u['invention_psnr'])} dB")
    print("\nchecks:")
    for c in data.get("checks", checks(data)):
        print(f"  [{'PASS' if c['passed'] else ('n/a' if c['passed'] is None else 'FAIL')}] {c['check']}: {c['detail']}")


def write_results(scene, root, seed, out_path="docs/RESULTS_DEV.md", a1_root="runs/a1/garden"):
    """docs/RESULTS_DEV.md from the scores.json of both splits. Every number is read from those files (paths printed
    beside each table). Hand-written pictures/agreement notes live in <root>/notes.md and are appended verbatim."""
    from afterframe.ingest import registry
    registry.dev_only(scene, "afterframe.eval.run_scene.write_results")
    root = Path(root)
    P = {sp: root / sp / f"seed{seed}" / "scores.json" for sp in ("every8", "sector")}
    D = {sp: json.loads(p.read_text()) for sp, p in P.items()}
    V = {sp: all_values(D[sp]) for sp in D}
    cols = list(C.BAND_KEYS) + [C.PRIMARY]
    f = C.fmt
    L = []
    w = L.append
    m0 = D["sector"]["meta"]
    w(f"# {scene} - first off-path table (DEV, one scene, masks from oracle depth = weakest depth source, one seed)\n")
    w("Descriptive only: ONE scene, ONE seed, no verdict is printed or implied (bootstrap needs 8 scenes and a seed noise). "
      "`stock` here is **stock-refposes** (the stock trainer on the dataset's REFERENCE cameras, which were computed with the test "
      "images in the registration): a diagnostic, NOT the A1 baseline of PREREG section 6 (A1 on its own cameras is step 14).\n")
    w("Provenance (every number below is computed from these files by `python -m afterframe.eval.run_scene --report`):")
    for sp in D:
        mt = D[sp]["meta"]
        w(f"- `{P[sp]}` - split {sp}, {mt['n_train']} train / {mt['n_test']} test, rule {mt['split_info'].get('rule')}"
          f"{' ratio ' + format(mt['split_info']['ratio_sector'], '.2f') if 'ratio_sector' in mt['split_info'] else ''}, "
          f"{mt['steps']} steps, seed {mt['seed']}, git {mt['git']}, pose-nudge lr {mt['pose_nudge_lr']} x <= {mt['pose_nudge_steps']} steps")
    w(f"- masks: {m0['depth_source_masks']}; N1 depth: {m0['depth_source_N1']}; alignment (reference -> method frame, stock): {m0['alignment']['stock']}\n")
    w("Variants: **raw** = rendered at the aligned reference pose as is; **colour** = plus the 3x3+offset colour fit; **refined** = plus "
      "<=100 steps of camera-only refinement (stock and oracle only; nulls get the colour fit, so refined = colour for them). "
      "PSNR is capped at 60 dB per image before the scene mean; n = number of test images that count (>= 2% of all pixels in the mask). "
      "'no data' = no image counts, never 0 dB.\n")
    # headline
    w("## The two numbers PREREG section 5 asks for\n")
    w("| method | PRIMARY: sector test images, observed & novelty >= 15 deg: raw / colour / refined (n) | ON-PATH GUARD: every8 test images, observed & novelty 0-5 deg: raw / colour / refined (n) |")
    w("|---|---|---|")
    for m in TABLE_METHODS:
        a = V["sector"][m]
        b = V["every8"][m]
        # the guard is 'novelty < 5 deg' = band 0
        w(f"| {m} | " + " / ".join(f(a[v][C.PRIMARY]["psnr"]) for v in VARIANTS) + f" (n={a['refined'][C.PRIMARY]['n_images']}) | "
          + " / ".join(f(b[v]["band0"]["psnr"]) for v in VARIANTS) + f" (n={b['refined']['band0']['n_images']}) |")
    w("")
    s_, e_ = V["sector"]["stock"], V["every8"]["stock"]
    w(f"Stock pose-nudge gain (refined - colour) on the primary mask: {f(s_['refined'][C.PRIMARY]['psnr'] - s_['colour'][C.PRIMARY]['psnr'] if s_['refined'][C.PRIMARY]['psnr'] is not None else None)} dB; "
      f"on the on-path guard: {f(e_['refined']['band0']['psnr'] - e_['colour']['band0']['psnr'])} dB. "
      "The nudge is applied to every differentiable method alike; the un-nudged (raw, colour) numbers are the first two in every cell.\n")
    for sp in ("sector", "every8"):
        w(f"## {sp} test images - PSNR (dB) by novelty band\n")
        w(f"Source: `{P[sp]}`. Cells: raw / colour / refined.  n = counting images (same for every method).\n")
        w("| method | " + " | ".join(f"{C.LABEL[c]} deg" if c != C.PRIMARY else "PRIMARY >=15 deg" for c in cols) + " |")
        w("|---|" + "---|" * len(cols))
        for m in TABLE_METHODS:
            w(f"| {m} | " + " | ".join(" / ".join(f(V[sp][m][v][c]["psnr"]) for v in VARIANTS) for c in cols) + " |")
        w("| n images | " + " | ".join(str(V[sp]["stock"]["refined"][c]["n_images"]) for c in cols) + " |")
        w("")
        w("Refined masked LPIPS (VGG, composite) / SSIM: " + "; ".join(
            f"{m} " + " ".join(f"{f(V[sp][m]['refined'][c]['lpips'], 3)}/{f(V[sp][m]['refined'][c]['ssim'], 3)}" for c in (C.PRIMARY, "band0")) for m in TABLE_METHODS) + " (primary, 0-5)\n")
    w("## Stock: gap every8 - sector (same model class, different split; raw / refined)\n")
    w("| mask | every8 (n) | sector (n) | gap every8 - sector |")
    w("|---|---|---|---|")
    for c in cols:
        row = []
        for v in ("raw", "refined"):
            x, y = e_[v][c]["psnr"], s_[v][c]["psnr"]
            row.append((f(x), e_[v][c]["n_images"], f(y), s_[v][c]["n_images"], f(x - y) if x is not None and y is not None else "no data"))
        w(f"| {C.LABEL[c] if c != C.PRIMARY else 'PRIMARY >=15'} | " + " / ".join(r[0] for r in row) + f" ({row[0][1]}) | " + " / ".join(r[2] for r in row)
          + f" ({row[0][3]}) | " + " / ".join(r[4] for r in row) + " |")
    w("\nA band with n=0 on one split has no gap: the splits cover different novelty ranges, so a gap is only comparable in a band both have.\n")
    w("## Explorable range (DESCRIPTIVE, one scene - not a tested claim)\n")
    for sp in ("sector", "every8"):
        er = C.explorable_range(V[sp], "stock", NULLS)
        w(f"- {sp}: stock (refined) beats the best null (best of floor, N0, N1, N1x4) up to band **{er['widest_band']}**. Per band: " +
          "; ".join(f"{r['band']}: " + (f"{f(r['method_db'])} vs {f(r['best_null_db'])} ({r['best_null']}), n={r['n_images']}" if 'method_db' in r else f"no data (n={r['n_images']})") for r in er["rows"]))
    w("")
    w("## Unobserved pixels (never mixed into the numbers above; pooled over test images, refined)\n")
    w("| split | method | abstain rate | false-claim rate (claimed, alpha >= 0.5) | invention PSNR vs photo where content shown (dB) |")
    w("|---|---|---|---|---|")
    for sp in ("sector", "every8"):
        for m in TABLE_METHODS:
            u = C.pooled_unobserved(D[sp]["images"], m, "refined")
            w(f"| {sp} | {m} | {f(u['abstain_rate'], 3)} | {f(u['false_claim_rate'], 3)} | {f(u['invention_psnr'])} |")
    fr = {sp: np.mean([r["frac"]["unobserved"] for r in D[sp]["images"]]) for sp in D}
    un = {sp: np.mean([r["frac"]["unknown"] for r in D[sp]["images"]]) for sp in D}
    w(f"\nShare of all pixels (mean over test images): unobserved {fr['sector']:.3f} (sector) / {fr['every8']:.3f} (every8); unknown (no reference depth) {un['sector']:.3f} / {un['every8']:.3f}.\n")
    w("## Checks that must hold (reported as they came out; nothing tuned)\n")
    for sp in D:
        for c in D[sp]["checks"]:
            w(f"- [{sp}] **{'PASS' if c['passed'] else ('n/a' if c['passed'] is None else 'FAIL')}** {c['check']}: {c['detail']}")
    w("")
    notes = root / "notes.md"
    if notes.exists():
        w(notes.read_text())
    L += a1_section(a1_root, root, seed)      # step 14: appended AFTER everything step 09 writes; [] until the A1 scores exist
    Path(out_path).write_text("\n".join(L) + "\n")
    print(f"wrote {out_path}")


# ============================================================== step 14: --cameras own (A1 on its own cameras)
OWN_NULLS = ("floor", "N0", "N1", "N1x4")
OWN_TABLE = OWN_NULLS + ("a1",)
IDENTITY_TOL_DB = 0.01      # FROZEN by the brief: the identity null must reproduce step 09 to 0.01 dB
IDENTITY_MAP = {"a1": "stock", "floor": "floor", "N0": "N0", "N1": "N1", "N1x4": "N1x4"}
A1_VS_REF_MAX_ABOVE_DB = 0.3   # FROZEN by the brief: A1 refined may not exceed stock-refposes refined by more than this


def _nudged(m, K, w2c, photo, W, H):
    """The evaluator's own capped camera nudge (same cap for every method) -> (render at the nudged pose, clamped, pose_info subset)."""
    w2c_r, pinfo = align.refine_test_pose(m, K, w2c, photo, align.MAX_REFINE_STEPS, align.DEFAULT_LR)
    pr = m.render(K, w2c_r, W, H)["rgb"].detach().float().clamp(0, 1)
    return pr, {k: pinfo[k] for k in ("rot_deg", "trans_frac_extent", "loss_start", "loss_best")}


LEAN_FULL = ("observed", C.PRIMARY, "band0")     # lean mode: SSIM and LPIPS on these masks only (PSNR on every mask, as always)
# Masks a caller may name in view_masks. "unobserved" / "unknown" are NEVER-FILMED pixels: a score there compares a render with a
# photo pixel no training frame saw, so it measures invention, not fidelity. They stay for diagnostics with lean=False only;
# the lean path (the hold-out evaluator's) refuses them (FIDELITY_VIEW_MASKS).
FIDELITY_VIEW_MASKS = C.MASK_ORDER + ("observed",)
VIEW_MASKS = FIDELITY_VIEW_MASKS + ("unobserved", "unknown")


def score_own_core(test, K_of, w2c_of, load_photo, geo_of, methods, sim, mean_rgb, dev, size, pick, strip_cb=None, sink=None, files=None,
                   view_masks=(), lean=False):
    """Score `methods` (name -> Method, all in ONE frame, the method's own) at the REFERENCE test poses moved into that
    frame by `sim` (align.ref_pose_in_method_frame; models are never transformed). K is the reference camera's.
    Same variants (raw / colour / refined) and same masks machinery as the reference-camera path. -> records.
    step 52b: `sink` (render_files.RenderWriter) also writes every render of record as files; `files` (render_files.RenderReader)
    replaces the models: raw / refined / alpha / claimed come from the files, nothing is rendered or nudged, `methods`, `sim`,
    `K_of`, `w2c_of` are unused (None).
    Hold-out evaluator (eval/holdout.py): `view_masks` names masks of curves.image_masks (e.g. "observed") that are scored on ALL
    their pixels for every method and variant, whatever the 2 % counting rule says -> rec["view"][method][variant][mask]; () adds
    nothing. `lean=True`: SSIM and LPIPS only on the LEAN_FULL masks (NaN = not computed elsewhere; PSNR everywhere), and a method
    without camera steps gets its colour result COPIED as "refined" (the same picture) instead of scored twice. The defaults
    (view_masks=(), lean=False) give the records of before, key for key."""
    bad = [k for k in view_masks if k not in VIEW_MASKS]
    if bad:
        raise ValueError(f"score_own_core: unknown view mask(s) {bad}; known: {VIEW_MASKS}")
    unfilmed = [k for k in view_masks if k not in FIDELITY_VIEW_MASKS]
    if lean and unfilmed:
        raise ValueError(f"score_own_core: view mask(s) {unfilmed} are never-filmed pixels (a score there measures invention, not "
                         f"fidelity): not in the lean path; lean=False for a diagnostic")
    want_of = (lambda k: C.SCORE_NAMES if k in LEAN_FULL else ("psnr",)) if lean else (lambda k: C.SCORE_NAMES)
    parts = ("methods", "unobserved", "whole_psnr") + (("view",) if view_masks else ())
    H, W = size
    records = []
    names = tuple(files.methods) if files is not None else tuple(methods)
    for ti, name in enumerate(test):
        g = geo_of(name)
        photo = load_photo(name).to(dev)
        masks = {k: v.to(dev) for k, v in C.image_masks(g["observed"], g["novelty_deg"], g["unknown"]).items()}
        counted = C.counting_masks(masks)
        if files is None:
            K, w2c = K_of(name), align.ref_pose_in_method_frame(sim, w2c_of(name))
        rec = {"image": name, "counted": counted,
               "frac": {k: float(masks[k].float().mean()) for k in C.MASK_ORDER + ("unobserved", "unknown")},
               "methods": {}, "unobserved": {}, "whole_psnr": {}, "pose_info": {}}
        if view_masks:
            rec["view"] = {}
        keep = {}
        for mname in names + CHECK_METHODS:
            fr = None
            if files is not None and mname not in CHECK_METHODS:
                fr = files.load(mname, name, dev)
                raw, claimed, alpha = fr["raw"], fr["claimed"], fr["alpha"]
                diff = files.methods[mname].differentiable
            else:
                m = PhotoMethod(photo) if mname == "check_photo" else PhotoMethod(photo.clone(), 2) if mname == "check_shift2" else methods[mname]
                r0 = m.render(K, w2c, W, H) if files is None else m.render(None, None, W, H)
                raw = r0["rgb"].detach().float().clamp(0, 1)
                claimed = r0.get("claimed", torch.ones(raw.shape[:2], dtype=torch.bool, device=dev))
                alpha = r0["alpha"].detach()
                diff = m.differentiable
            imgs = {"raw": raw}
            if mname in CHECK_METHODS:
                variants = ("raw",)
            else:
                variants = VARIANTS
                Mx, bx = align.fit_colour(raw, photo)
                imgs["colour"] = align.apply_colour(raw, Mx, bx)
                pr = pinfo = None
                if diff:
                    pr, pinfo = (fr["refined"], fr["pose_info"]) if fr is not None else _nudged(m, K, w2c, photo, W, H)
                    M2, b2 = align.fit_colour(pr, photo)
                    imgs["refined"] = align.apply_colour(pr, M2, b2)
                    rec["pose_info"][mname] = {k: pinfo[k] for k in ("rot_deg", "trans_frac_extent", "loss_start", "loss_best")}
                else:
                    imgs["refined"] = imgs["colour"]
                if sink is not None:
                    sink.add(mname, name, raw, claimed, alpha, pr, pinfo, bool(diff))
            rec["methods"][mname], rec["unobserved"][mname], rec["whole_psnr"][mname] = {}, {}, {}
            if view_masks:
                rec["view"][mname] = {}
            for v in variants:
                if lean and v == "refined" and not diff:            # the colour picture again: copy its numbers, do not score twice
                    for part in parts:
                        rec[part][mname][v] = copy.deepcopy(rec[part][mname]["colour"])
                    continue
                rec["methods"][mname][v] = {k: C.masked_scores(imgs[v], photo, masks[k], claimed, mean_rgb, want=want_of(k))
                                            for k in counted if k in C.MASK_ORDER}
                rec["unobserved"][mname][v] = C.unobserved_numbers(imgs[v], photo, masks["unobserved"], claimed, alpha)
                rec["whole_psnr"][mname][v] = M.masked_psnr(imgs[v], photo, torch.ones_like(masks["observed"]))[0]
                if view_masks:
                    rec["view"][mname][v] = {k: C.masked_scores(imgs[v], photo, masks[k], claimed, mean_rgb, want=want_of(k)) for k in view_masks}
            if name in pick and mname in ("a1", "floor"):
                keep[mname] = imgs
        if name in pick and strip_cb is not None:
            strip_cb(name, photo, keep.get("a1", keep.get("floor")), g, K, w2c)
        records.append(rec)
        print(f"[{ti + 1}/{len(test)}] {name} counted={counted}", flush=True)
    return records


def render_own_core(test, K_of, w2c_of, load_photo, methods, sim, dev, size, sink):
    """Render stage (step 52b): write the renders of record of `methods` through `sink` and score NOTHING. A test photo is
    opened for one thing only: the capped camera nudge of align.refine_test_pose (the evaluator's own step, the same cap for
    every method). No masked score is computed; nothing printed is a number in dB or a loss (the losses go into meta.json)."""
    H, W = size
    for ti, name in enumerate(test):
        K, w2c = K_of(name), align.ref_pose_in_method_frame(sim, w2c_of(name))
        photo = None
        for mname, m in methods.items():
            r0 = m.render(K, w2c, W, H)
            raw = r0["rgb"].detach().float().clamp(0, 1)
            claimed = r0.get("claimed", torch.ones(raw.shape[:2], dtype=torch.bool, device=raw.device))
            pr = pinfo = None
            if m.differentiable:
                photo = load_photo(name).to(dev) if photo is None else photo
                pr, pinfo = _nudged(m, K, w2c, photo, W, H)
            sink.add(mname, name, raw, claimed, r0["alpha"].detach(), pr, pinfo, bool(m.differentiable))
        print(f"[{ti + 1}/{len(test)}] {name} rendered", flush=True)


def run_own(a):
    """GPU part of `--cameras own`. a.a1_run = a finished A1 run (trainer output on A1's own cameras); with
    --identity-null it is instead a REFERENCE-camera run, i.e. a fake method whose own cameras ARE the reference cameras."""
    from afterframe.methods import a1 as A1
    from afterframe.methods.splat_model import SplatModel
    dev = torch.device("cuda")
    out = Path(a.out)
    (out / "strips").mkdir(parents=True, exist_ok=True)
    folder = a.scene
    scene = load_colmap_scene(DATA / folder, a.images)
    train, test, info = _splits(scene, folder, a.split, a.refgeom_root)
    if a.only_first:
        test = test[:a.only_first]
    cfg = json.loads((Path(a.a1_run) / "config.json").read_text())
    assert cfg["steps"] == a.steps and cfg["seed"] == a.seed, "A1 run config != --steps/--seed"
    assert set(cfg["train_names"]) <= set(train), "A1 run trained on a photo outside this split's training list"
    images = lambda n: M.load_image(scene.image_dir / n)
    mean_rgb = torch.stack([images(n).reshape(-1, 3).mean(0) for n in train]).mean(0).tolist()
    a1m = A1.A1Model.load(a.a1_run, train, "cuda")
    ref_c2w = np.linalg.inv(scene.w2c[[scene.index(n) for n in a1m.train_names]])
    rep = A1.fit_report(a1m.train_c2w, ref_c2w)
    print("A1 fit (reference -> A1 frame):", A1.printable(rep))
    print(f"registered {len(a1m.train_names)} / given {len(train)}; failed to register: {a1m.failed_names[:10]}")
    print(f"pose nudge lr {align.DEFAULT_LR} x <= {align.MAX_REFINE_STEPS} steps; focal A1 {float(a1m.train_K[0][0, 0]):.2f} vs reference {float(scene.K[0][0, 0]):.2f} px (test cameras use the REFERENCE camera's K)")
    failed = rep["failed"]
    if failed:
        print("A1 FAILED for this scene -> scored as the floor:", rep["reason"])
        a1_c2w, sim = ref_c2w, align.Sim3(1.0, np.eye(3), np.zeros(3))
        methods = {"floor": FloorNull(list(train), np.linalg.inv(scene.w2c[[scene.index(n) for n in train]]), mean_rgb, "cuda")}
        methods["a1"] = methods["floor"]
    else:
        sim, tr_c2w, tr_K = rep["sim"], a1m.train_c2w, a1m.train_K
        depth = SplatDepth(a1m)       # A1's depth, in A1 units: N1 lives wholly in A1's frame, so no scale crosses over
        ext = a1m.scene_extent()
        methods = {"floor": FloorNull(a1m.train_names, tr_c2w, mean_rgb, "cuda"),
                   "N0": NearestFrame(a1m.train_names, tr_c2w, tr_K, images, ext, "cuda"),
                   "N1": Reprojected(a1m.train_names, tr_c2w, tr_K, images, depth, mean_rgb, 1, extent=ext, device="cuda"),
                   "N1x4": Reprojected(a1m.train_names, tr_c2w, tr_K, images, depth, mean_rgb, 4, extent=ext, device="cuda"),
                   "a1": a1m}
    geo = {n: np.load(Path(a.refgeom_root) / folder / a.split / f"{Path(n).stem}.npz") for n in test}
    prim_px = {n: int((M.band_index(torch.from_numpy(g["novelty_deg"])) >= C.FIRST_PRIMARY_BAND).sum()) for n, g in geo.items()}
    pick = sorted(test, key=lambda n: -prim_px[n])[:2]
    ref_model = a1m if a.identity_null else (SplatModel.from_run(a.stock_run, "cuda") if a.stock_run else None)
    ref_sim = None
    if ref_model is not None:
        assert ref_model.train_names == train or a.identity_null, "stock run was not trained on this split's training list"
        ref_sim = align.align_cameras(ref_model.train_c2w, np.linalg.inv(scene.w2c[[scene.index(n) for n in ref_model.train_names]]))

    def strip_cb(name, photo, imgs, g, K, w2c):
        panels = [imgs["raw"], imgs["refined"]]
        if ref_model is not None:
            w2c_ref = align.ref_pose_in_method_frame(ref_sim, scene.w2c[scene.index(name)])
            if ref_model is a1m and not failed:
                panels.append(imgs["refined"])
            else:
                w2c_r, _ = align.refine_test_pose(ref_model, K, w2c_ref, photo, align.MAX_REFINE_STEPS, align.DEFAULT_LR)
                pr = ref_model.render(K, w2c_r, scene.width, scene.height)["rgb"].detach().float().clamp(0, 1)
                Mx, bx = align.fit_colour(pr, photo)
                panels.append(align.apply_colour(pr, Mx, bx))
        _strip(photo, panels, torch.from_numpy(g["novelty_deg"]), torch.from_numpy(g["observed"]),
               out / "strips" / f"{Path(name).stem}_photo_A1raw_A1refined_stockrefposesrefined_novelty.png")

    records = score_own_core(test, lambda n: scene.K[scene.index(n)], lambda n: scene.w2c[scene.index(n)], images,
                             lambda n: geo[n], methods, sim, mean_rgb, dev, (scene.height, scene.width), pick, strip_cb)
    spacing = None if failed else A1.median_neighbour_spacing(a1m.train_c2w)
    meta = {"scene": folder, "split": a.split, "cameras": "own", "identity_null": bool(a.identity_null),
            "split_info": {k: (float(v) if isinstance(v, (np.floating,)) else v) for k, v in info.items()},
            "steps": a.steps, "seed": a.seed, "images": a.images, "a1_run": a.a1_run, "stock_run": a.stock_run,
            "a1_label": "A1: cameras estimated from the training photos alone, then the stock trainer",
            "depth_source_masks": "oracle (all-image splat, weakest rung), tol 1%", "depth_source_N1": "A1 model depth (A1 frame)",
            "pose_nudge_lr": align.DEFAULT_LR, "pose_nudge_steps": align.MAX_REFINE_STEPS,
            "registered": len(a1m.train_names), "given": len(train), "failed_names": a1m.failed_names,
            "fit": A1.printable(rep), "a1_failed": failed, "a1_extent": None if failed else a1m.scene_extent(),
            "a1_median_neighbour_spacing": spacing, "focal_a1": float(a1m.train_K[0][0, 0]), "focal_ref": float(scene.K[0][0, 0]),
            "train_mean_rgb": mean_rgb, "n_train": len(train), "n_test": len(test), "pictures": pick, "git": _git()}
    (out / "scores.json").write_text(json.dumps({"meta": meta, "images": records}, indent=1, allow_nan=True, default=_js))
    return json.loads((out / "scores.json").read_text())


def own_methods(data):
    return [m for m in OWN_TABLE if m in data["images"][0]["methods"]] if data["images"] else []


def own_values(data):
    return {m: {v: C.scene_values(data["images"], m, v) for v in VARIANTS} for m in own_methods(data)}


def _ref_values(ref_data):
    return {v: C.scene_values(ref_data["images"], "stock", v) for v in VARIANTS} | {
        "N1": {v: C.scene_values(ref_data["images"], "N1", v) for v in VARIANTS}}


def identity_compare(data, ref_data):
    """The identity null: per method, variant raw/refined, per mask band: |difference| of the scene mean (over the images
    this run scored) and of every per-image value, against step 09's scores.json. -> (passed, worst, lines)."""
    from afterframe.eval import metrics as M
    got = {r["image"]: r for r in data["images"]}
    ref = {r["image"]: r for r in ref_data["images"]}
    assert got and set(got) <= set(ref), "identity null scored an image step 09 did not"
    worst, lines = (0.0, "none"), []
    for om, rm in IDENTITY_MAP.items():
        for v in ("raw", "refined"):
            for mk in C.MASK_ORDER:
                a_, b_ = [], []
                for n, r in got.items():
                    if mk in r["methods"][om][v] or mk in ref[n]["methods"][rm][v]:
                        if (mk in r["methods"][om][v]) != (mk in ref[n]["methods"][rm][v]):
                            return False, (float("inf"), f"{om}:{v}:{mk}:counting-set-differs"), [f"{om} {v} {mk}: image {n} counts in one run only"]
                        a_.append(M.cap_psnr(r["methods"][om][v][mk]["psnr"]))
                        b_.append(M.cap_psnr(ref[n]["methods"][rm][v][mk]["psnr"]))
                if not a_:
                    continue
                dm = abs(float(np.mean(a_)) - float(np.mean(b_)))
                dmax = float(np.max(np.abs(np.array(a_) - np.array(b_))))
                lines.append(f"{om:5} {v:8} {C.LABEL[mk]:>7}: scene-mean diff {dm:.5f} dB, worst image diff {dmax:.5f} dB (n={len(a_)})")
                if dm > worst[0]:
                    worst = (dm, f"{om}:{v}:{mk}")
    return worst[0] <= IDENTITY_TOL_DB, worst, lines


def checks_own(data, ref_data):
    """Reported as they come out; nothing is tuned to make one pass. ref_data = step 09's scores.json for the same split."""
    meta, recs = data["meta"], data["images"]
    vals, rv = own_values(data), _ref_values(ref_data)
    res = []
    res.append({"check": "registered photos / given", "passed": None,
                "detail": f"{meta['registered']} / {meta['given']}; failed to register: {meta['failed_names'][:8] or 'none'}; "
                          f"A1 failed the scene: {meta['a1_failed']}"})
    if "a1" in vals and not meta["a1_failed"]:
        bad = []
        for mk in C.BAND_KEYS + (C.PRIMARY,):
            x, y = vals["a1"]["refined"][mk]["psnr"], rv["refined"][mk]["psnr"]
            if x is not None and y is not None and x - y > A1_VS_REF_MAX_ABOVE_DB:
                bad.append(f"{C.LABEL[mk]}: A1 {x:.2f} vs stock-refposes {y:.2f} (+{x - y:.2f})")
        res.append({"check": f"A1 refined is not more than {A1_VS_REF_MAX_ABOVE_DB} dB ABOVE stock-refposes refined (same band)",
                    "passed": not bad, "detail": "; ".join(bad) or "holds in every band with data (if it failed, the refinement - not the model - would be doing the work)"})
        gaps = []
        for mk in (C.PRIMARY, "band0"):
            ar, ae = vals["a1"]["raw"][mk]["psnr"], vals["a1"]["refined"][mk]["psnr"]
            sr, se = rv["raw"][mk]["psnr"], rv["refined"][mk]["psnr"]
            if None not in (ar, ae, sr, se):
                gaps.append(f"{C.LABEL[mk]}: A1 refined-raw {ae - ar:+.2f} dB vs stock-refposes {se - sr:+.2f} dB")
        sh = [r["pose_info"]["a1"]["trans_frac_extent"] * meta["a1_extent"] / meta["a1_median_neighbour_spacing"] for r in recs if "a1" in r["pose_info"]]
        rot = [r["pose_info"]["a1"]["rot_deg"] for r in recs if "a1" in r["pose_info"]]
        res.append({"check": "raw vs refined gap (do-nothing nudge gain on reference cameras: 0.131 dB, HANDOFF step 08)", "passed": None,
                    "detail": "; ".join(gaps) + (f"; median test-camera centre shift in refinement {np.median(sh):.4f} neighbouring-camera spacings "
                                                 f"(max {np.max(sh):.4f}), median rotation {np.median(rot):.3f} deg" if sh else "")})
    bad = []
    for mk in C.BAND_KEYS + (C.PRIMARY,):
        f = vals["floor"]["refined"][mk]["psnr"]
        for m in vals:
            p = vals[m]["refined"][mk]["psnr"]
            if f is not None and m != "floor" and p is not None and p < f:
                bad.append(f"{C.LABEL[mk]}: {m} {p:.2f} < floor {f:.2f}")
    res.append({"check": "floor is the lowest PSNR in every band (refined)", "passed": not bad, "detail": "; ".join(bad) or "holds in every band with data"})
    bad = []
    for mk in C.BAND_KEYS + (C.PRIMARY,):
        for rr in recs:
            if mk not in rr["methods"]["check_photo"]["raw"]:
                continue
            p, ps = rr["methods"]["check_photo"]["raw"][mk], rr["methods"]["check_shift2"]["raw"][mk]
            if not (p["psnr"] == float("inf") and p["lpips"] < 1e-6 and abs(p["ssim"] - 1) < 1e-4) or not (np.isfinite(ps["psnr"]) and ps["psnr"] < p["psnr"]):
                bad.append(f"{rr['image']} {mk}")
    res.append({"check": "instrument: photo as a method = inf PSNR / LPIPS 0; shifted 2 px = finite drop", "passed": not bad, "detail": "; ".join(bad[:5]) or "holds"})
    return res


def print_tables_own(data, ref_data=None):
    meta = data["meta"]
    vals = own_values(data)
    cols = list(C.BAND_KEYS) + [C.PRIMARY]
    print(f"\n=== {meta['scene']} / {meta['split']} / seed {meta['seed']} / {meta['steps']} steps | cameras: OWN (A1) | git {meta['git']}")
    print(f"fit: {meta['fit']}")
    print(f"registered {meta['registered']} / given {meta['given']}; pose nudge lr {meta['pose_nudge_lr']} x {meta['pose_nudge_steps']} steps")
    for v in VARIANTS:
        print(f"\nPSNR dB, scene mean over counting images, variant={v}")
        print("  " + "method".ljust(8) + "".join(f"{C.LABEL[c]:>13}" for c in cols))
        for m in vals:
            print("  " + m.ljust(8) + "".join(f"{C.fmt(vals[m][v][c]['psnr']):>9} n={vals[m][v][c]['n_images']:<2}" for c in cols))
        if ref_data is not None:
            rv = _ref_values(ref_data)
            print("  " + "stock-ref".ljust(8) + "".join(f"{C.fmt(rv[v][c]['psnr']):>9} n={rv[v][c]['n_images']:<2}" for c in cols) + "   (step 09, reference cameras)")
    if ref_data is not None:
        print("\nchecks:")
        for c in checks_own(data, ref_data):
            print(f"  [{'PASS' if c['passed'] else ('n/a' if c['passed'] is None else 'FAIL')}] {c['check']}: {c['detail']}")


def a1_section(a1_root, ref_root, seed, out_dir_null="runs/a1/garden/null_identity"):
    """Markdown lines for docs/RESULTS_DEV.md: A1 (own cameras) beside stock-refposes. [] when the A1 scores do not exist.
    Everything is read from the scores.json files named in the text."""
    f = C.fmt
    P = {sp: (Path(a1_root) / sp / f"seed{seed}" / "scores.json", Path(ref_root) / sp / f"seed{seed}" / "scores.json") for sp in ("every8", "sector")}
    if not all(p[0].exists() and p[1].exists() for p in P.values()):
        return []
    D = {sp: (json.loads(P[sp][0].read_text()), json.loads(P[sp][1].read_text())) for sp in P}
    L, w = [], None
    w = L.append
    cols = list(C.BAND_KEYS) + [C.PRIMARY]
    w("\n## garden - A1 (own cameras) beside stock-refposes (DEV, one scene, one seed, oracle-depth masks)\n")
    w("Descriptive only: ONE scene, ONE seed, no verdict. **A1** = cameras estimated from the training photos alone, then the stock trainer "
      "(PREREG section 6 baseline). **stock-refposes** = the same trainer on the dataset's reference cameras (diagnostic; step 09). "
      "Both are scored on the SAME masks and the same test photos, test cameras = the reference test pose moved into the model's frame. "
      "'what own cameras cost' = stock-refposes minus A1 (positive = A1 is worse).\n")
    for sp in ("sector", "every8"):
        w(f"Source ({sp}): A1 `{P[sp][0]}`, stock-refposes + step-09 nulls `{P[sp][1]}`.")
    w("")
    for sp in ("sector", "every8"):
        d, r = D[sp]
        m = d["meta"]
        w(f"### {sp}: A1 fit, registered counts\n")
        ft = m["fit"]
        w(f"- registered {m['registered']} / given {m['given']} (failed: {m['failed_names'][:8] or 'none'}); A1 failed the scene: {m['a1_failed']}")
        if "scale" in ft:
            w(f"- fit of reference -> A1 camera centres: photos used {ft['photos_used']}, centre residual median {ft['centre_resid_median_frac']:.5f} / max {ft['centre_resid_max_frac']:.5f} of the scene extent, "
              f"scale {ft['scale']:.5f}, determinant {ft['det']:.6f} (unforced {ft['det_unforced']:+.0f})")
        w(f"- focal A1 {m['focal_a1']:.2f} px vs reference {m['focal_ref']:.2f} px; pose nudge lr {m['pose_nudge_lr']} x <= {m['pose_nudge_steps']} steps; steps {m['steps']}, seed {m['seed']}, git {m['git']}\n")
        V, rv = own_values(d), _ref_values(r)
        w("PSNR (dB) by novelty band; cells raw / refined. n = counting images.\n")
        w("| row | " + " | ".join(f"{C.LABEL[c]} deg" if c != C.PRIMARY else "PRIMARY >=15 deg" for c in cols) + " |")
        w("|---|" + "---|" * len(cols))
        w("| stock-refposes | " + " | ".join(f"{f(rv['raw'][c]['psnr'])} / {f(rv['refined'][c]['psnr'])}" for c in cols) + " |")
        if "a1" in V:
            w("| A1 (own cameras) | " + " | ".join(f"{f(V['a1']['raw'][c]['psnr'])} / {f(V['a1']['refined'][c]['psnr'])}" for c in cols) + " |")
            def cost(c, v):
                x, y = rv[v][c]["psnr"], V["a1"][v][c]["psnr"]
                return f(x - y) if x is not None and y is not None else "no data"
            w("| what own cameras cost | " + " | ".join(f"{cost(c, 'raw')} / {cost(c, 'refined')}" for c in cols) + " |")
        w("| n images | " + " | ".join(str(rv["refined"][c]["n_images"]) for c in cols) + " |")
        w("")
        w("N1 (nearest frame re-projected through a depth source), refined=colour, raw / refined:\n")
        w("| row | " + " | ".join(f"{C.LABEL[c]} deg" if c != C.PRIMARY else "PRIMARY >=15 deg" for c in cols) + " |")
        w("|---|" + "---|" * len(cols))
        w("| N1 on reference-camera depth (step 09) | " + " | ".join(f"{f(rv['N1']['raw'][c]['psnr'])} / {f(rv['N1']['refined'][c]['psnr'])}" for c in cols) + " |")
        for nm in ("N1", "N1x4"):
            if nm in V:
                w(f"| {nm} on A1 depth and A1 cameras | " + " | ".join(f"{f(V[nm]['raw'][c]['psnr'])} / {f(V[nm]['refined'][c]['psnr'])}" for c in cols) + " |")
        w("")
        w("Checks (as they came out):")
        for c in checks_own(d, r):
            w(f"- **{'PASS' if c['passed'] else ('n/a' if c['passed'] is None else 'FAIL')}** {c['check']}: {c['detail']}")
        w(f"- pictures: `{Path(P[sp][0]).parent / 'strips'}` (photo | A1 raw | A1 refined | stock-refposes refined | novelty map); a reader must check that the A1 panels look like the photo where the table says the dB is high, and that the cost row's sign agrees with which panel is closer.\n")
    w("### Identity null (own-camera path fed the reference cameras; must reproduce step 09 to 0.01 dB)\n")
    for sp in ("every8", "sector"):
        rf = Path(out_dir_null) / sp / "result.txt"
        w(f"- {sp}: `{rf}`: " + (rf.read_text().strip().splitlines()[-1] if rf.exists() else "not run"))
    w("")
    return L


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="garden")
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--split", choices=["every8", "sector"])
    ap.add_argument("--steps", type=int, default=30000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--stock-run")
    ap.add_argument("--oracle-run")
    ap.add_argument("--out")
    ap.add_argument("--refgeom-root", default="runs/refgeom")
    ap.add_argument("--only-first", type=int, default=0, help="debug: first N test images")
    ap.add_argument("--score-only", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--root", default="runs/offpath/garden")
    ap.add_argument("--cameras", choices=["ref", "own"], default="ref", help="ref = step 09 (reference cameras); own = step 14 (A1)")
    ap.add_argument("--a1-run", help="--cameras own: the finished A1 run (trainer output)")
    ap.add_argument("--identity-null", action="store_true", help="--cameras own with a REFERENCE-camera --a1-run: must reproduce step 09 to 0.01 dB; writes OUT/result.txt")
    ap.add_argument("--ref-scores", help="step 09 scores.json of the same split (default runs/offpath/garden/<split>/seed<seed>/scores.json)")
    ap.add_argument("--a1-root", default="runs/a1/garden")
    a = ap.parse_args(argv)
    from afterframe.ingest import registry
    try:
        registry.dev_only(a.scene, "afterframe.eval.run_scene")
    except (KeyError, ValueError) as e:
        import sys
        print(f"REFUSED: {e.args[0] if e.args else e}", file=sys.stderr)
        raise SystemExit(2)
    if a.report:
        return write_results(a.scene, a.root, a.seed, a1_root=a.a1_root)
    if a.cameras == "own" or (a.score_only and json.loads((Path(a.out) / "scores.json").read_text())["meta"].get("cameras") == "own"):
        return main_own(a)
    if a.score_only:
        data = json.loads((Path(a.out) / "scores.json").read_text())
        print("(--score-only: tables re-computed from the saved per-image scores; nothing was re-rendered)")
    else:
        data = run(a)
    data["checks"] = checks(data)
    (Path(a.out) / "scores.json").write_text(json.dumps(data, indent=1, allow_nan=True, default=_js))
    print_tables(data)


def main_own(a):
    out = Path(a.out)
    if a.score_only:
        data = json.loads((out / "scores.json").read_text())
        print("(--score-only: tables re-computed from the saved per-image scores; nothing was re-rendered)")
    else:
        assert a.a1_run and a.split, "--cameras own needs --a1-run and --split"
        (out / "result.txt").unlink(missing_ok=True)     # a stale PASS from an earlier, smaller run must never survive
        data = run_own(a)
    ref_path = Path(a.ref_scores or f"runs/offpath/garden/{data['meta']['split']}/seed{data['meta']['seed']}/scores.json")
    ref_data = json.loads(ref_path.read_text())
    data["checks"] = checks_own(data, ref_data)
    (out / "scores.json").write_text(json.dumps(data, indent=1, allow_nan=True, default=_js))
    print_tables_own(data, ref_data)
    if data["meta"].get("identity_null"):
        ok, worst, lines = identity_compare(data, ref_data)
        text = "\n".join(lines) + "\n" + (f"IDENTITY NULL PASS (worst scene-mean diff {worst[0]:.5f} dB at {worst[1]}; tolerance {IDENTITY_TOL_DB}; {len(data['images'])} of the split's test images)"
                                         if ok else f"IDENTITY NULL FAIL {worst[1]} {worst[0]:.5f}") + "\n"
        (out / "result.txt").write_text(text)
        print(text)
        if not ok:
            raise SystemExit(1)


if __name__ == "__main__":
    main()
