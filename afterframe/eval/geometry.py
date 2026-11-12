"""Geometry measured against a laser scan (PREREG section 15, additions of 2026-11-11 19:20 and 19:41). Descriptive only.

  .venv/bin/python -m afterframe.eval.geometry --scene courtyard --method-run RUN --out DIR [--arm off_path] [--render-only]
  .venv/bin/python -m afterframe.eval.geometry --scene courtyard --laser-as-method --out DIR

Units are metres of the REFERENCE frame. Nothing here trains, fits geometry to the scan, or writes a section 10 label.

  thin(points)                one point per occupied 5 mm cell = the MEAN of the points in it; cells are the axis-aligned grid
                              of the frame the points are in, index = floor(coordinate / 0.005); order-free.
  accuracy / completeness / fscore at tau = 1, 2, 5 cm, both clouds thinned first.
  path_residual(method_c2w, ref_c2w)   RMS / largest centre distance in cm after `align_cameras`, path length, median rotation.
  method_cloud(...)           the method's own depth render, back-projected with the method's own cameras, moved by the
                              section 7 Sim3 and nothing else (no ICP, no scale fit, no per-camera shift).
  laser_seen_by_two(...)      scan points seen by >= 2 training cameras under the section 3 rule (depth agreement 1 %).
"""
from __future__ import annotations

import argparse
import json
import resource
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CELL = 0.005
TAUS = (0.01, 0.02, 0.05)
OPACITY_MIN = 0.5
SEEN_TOL = 0.01          # section 3: a training frame sees a point if its own depth agrees within 1 %
MIN_VIEWS = 2
LASER_SETTING = "stride 1, no dilation, see-through rule ON (section 3: always on, every laser scene alike)"


# ------------------------------------------------------------------------------------------------ Part A: measures

def thin(points, cell: float = CELL):
    """One point per occupied cell = the mean position of the points in that cell. Cell index = floor(coord / cell) on the
    axis-aligned grid of the frame the points are given in. Order-free (the mean does not depend on order)."""
    p = np.asarray(points)
    if p.size == 0:
        return np.zeros((0, 3), np.float64)
    p = p.reshape(-1, 3)
    idx = np.floor(p.astype(np.float64) / cell).astype(np.int64)
    idx -= idx.min(0)
    dims = idx.max(0) + 1
    if float(dims[0]) * float(dims[1]) * float(dims[2]) < 2.0 ** 62:
        key = (idx[:, 0] * dims[1] + idx[:, 1]) * dims[2] + idx[:, 2]
        _, inv = np.unique(key, return_inverse=True)
    else:                                              # absurdly wide cloud: fall back to row-unique
        _, inv = np.unique(idx, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    n = inv.max() + 1
    cnt = np.bincount(inv, minlength=n).astype(np.float64)
    out = np.empty((n, 3), np.float64)
    for k in range(3):
        out[:, k] = np.bincount(inv, weights=p[:, k].astype(np.float64), minlength=n) / cnt
    return out


def _tree(pts, workers=8):
    from scipy.spatial import cKDTree
    return cKDTree(np.asarray(pts, np.float64))


def share_within(a, b, tau, workers=8):
    """Share of the points of `a` whose nearest point in `b` is within tau (<=). a, b already thinned. KD-tree on b."""
    if len(a) == 0 or len(b) == 0:
        return float("nan") if len(a) == 0 else 0.0
    d, _ = _tree(b).query(np.asarray(a, np.float64), k=1, distance_upper_bound=tau * (1 + 1e-9), workers=workers)
    return float(np.isfinite(d).mean())


def accuracy(method, laser, tau, do_thin=True):
    """Share of the method's points whose nearest laser point is within tau. None = the method has no points ("no points")."""
    m = thin(method) if do_thin else np.asarray(method)
    l = thin(laser) if do_thin else np.asarray(laser)
    if len(m) == 0:
        return None
    return share_within(m, l, tau)


def completeness(method, laser, tau, do_thin=True):
    """Share of the laser points whose nearest method point is within tau. An empty method cloud completes nothing: 0."""
    m = thin(method) if do_thin else np.asarray(method)
    l = thin(laser) if do_thin else np.asarray(laser)
    if len(l) == 0:
        return float("nan")
    if len(m) == 0:
        return 0.0
    return share_within(l, m, tau)


def fscore(acc, comp):
    """Harmonic mean; 0 if either is 0 or the method has no points (acc None)."""
    if acc is None or comp is None or not np.isfinite(acc) or not np.isfinite(comp) or acc + comp == 0:
        return 0.0
    return float(2 * acc * comp / (acc + comp))


def scores(method, laser, taus=TAUS, laser_for_accuracy=None, do_thin=True):
    """{tau: {accuracy, completeness, f}} plus counts. `laser` = the cloud completeness is judged on (seen by >= 2 cameras);
    `laser_for_accuracy` = the whole scan, the cloud "the nearest laser point" is taken in (default: same as `laser`)."""
    m = thin(method) if do_thin else np.asarray(method, np.float64)
    l = thin(laser) if do_thin else np.asarray(laser, np.float64)
    la = l if laser_for_accuracy is None else (thin(laser_for_accuracy) if do_thin else np.asarray(laser_for_accuracy))
    out = {"counts": {"method_thinned": int(len(m)), "laser_completeness_thinned": int(len(l)), "laser_accuracy_thinned": int(len(la))}}
    tm = _tree(m) if len(m) else None
    tl = _tree(l) if len(l) else None
    tla = tl if la is l else (_tree(la) if len(la) else None)
    for tau in taus:
        up = tau * (1 + 1e-9)
        if len(m) == 0:
            acc, comp, note = None, 0.0, "no points"
        else:
            da, _ = tla.query(m, k=1, distance_upper_bound=up, workers=8) if tla is not None else (np.full(len(m), np.inf), 0)
            acc = float(np.isfinite(da).mean())
            dc, _ = tm.query(l, k=1, distance_upper_bound=up, workers=8) if tl is not None else (np.zeros(0), 0)
            comp = float(np.isfinite(dc).mean()) if len(l) else float("nan")
            note = ""
        out[f"{tau:g}"] = {"tau_m": tau, "accuracy": acc, "completeness": comp, "f": fscore(acc, comp), "note": note}
    return out


def _angle_deg(Ra, Rb):
    c = (np.trace(Ra.T @ Rb) - 1.0) / 2.0
    return float(np.degrees(np.arccos(np.clip(c, -1.0, 1.0))))


def path_residual(method_c2w, ref_c2w):
    """Camera-path RESIDUAL after the section 7 alignment (fitted on these same cameras, so never an error).
    RMS / largest centre distance over ALL given cameras, in cm of the reference frame; path length in m (reference
    centres in the order given = capture order); median rotation difference in degrees."""
    from afterframe.eval.align import align_cameras
    m = np.asarray(method_c2w, np.float64)
    r = np.asarray(ref_c2w, np.float64)
    sim = align_cameras(m, r)
    d = np.linalg.norm(sim.apply(r[:, :3, 3]) - m[:, :3, 3], axis=1) / sim.s
    rot = [_angle_deg(sim.R @ r[i, :3, :3], m[i, :3, :3]) for i in range(len(r))]
    steps = np.linalg.norm(np.diff(r[:, :3, 3], axis=0), axis=1)
    return {"n_cameras": int(len(r)), "rms_cm": float(np.sqrt((d ** 2).mean()) * 100), "largest_cm": float(d.max() * 100),
            "path_length_m": float(steps.sum()), "median_rotation_deg": float(np.median(rot)),
            "fit_scale": float(sim.s), "fit_kept": int(sim.n_used), "fit_rms_kept_cm": float(sim.rms_ref * 100),
            "note": "residual: the alignment is fitted on these same cameras"}


# ------------------------------------------------------------------------------------------------ Part B: which points

def sim3_inverse_apply(sim, pts):
    """Method frame -> reference frame (Sim3 maps reference -> method: x_m = s R x_ref + t)."""
    return (np.asarray(pts, np.float64) - sim.t) @ sim.R / sim.s


def backproject(depth, valid, K, c2w):
    """Z-depth pixels (row i, col j centre at j+0.5, i+0.5) -> world points of that camera's own frame. valid (H,W) bool."""
    ii, jj = np.nonzero(valid)
    z = np.asarray(depth, np.float64)[ii, jj]
    x = (jj + 0.5 - K[0, 2]) / K[0, 0] * z
    y = (ii + 0.5 - K[1, 2]) / K[1, 1] * z
    Xc = np.stack([x, y, z], 1)
    c2w = np.asarray(c2w, np.float64)
    return Xc @ c2w[:3, :3].T + c2w[:3, 3]


def opaque_mask(depth, alpha, opacity_min=OPACITY_MIN):
    """A pixel counts if accumulated opacity >= 0.5 (exactly 0.5 counts) and its depth is a finite positive number."""
    d = np.asarray(depth, np.float32)
    return (np.asarray(alpha, np.float32) >= opacity_min) & np.isfinite(d) & (d > 0)


def method_cloud(depths, alphas, laser_depths, Ks, method_c2ws, sim3=None, opacity_min=OPACITY_MIN, geometry_shift=None):
    """The method's points in the REFERENCE frame, unthinned, plus the counts of every stage.
    sim3 None = the method already lives in the reference frame (laser-as-method). `geometry_shift` is a test hook: a vector
    added to every point in the METHOD frame before the move (proves geometry is never fitted to the scan)."""
    chunks = []
    cnt = {"cameras": len(depths), "pixels_rendered": 0, "opaque": 0, "with_laser": 0}
    foot = []
    for D, A, L, K, c2w in zip(depths, alphas, laser_depths, Ks, method_c2ws):
        op = opaque_mask(D, A, opacity_min)
        ok = op & np.isfinite(np.asarray(L, np.float32)) & (np.asarray(L) > 0)
        cnt["pixels_rendered"] += int(op.size)
        cnt["opaque"] += int(op.sum())
        cnt["with_laser"] += int(ok.sum())
        if not ok.any():
            continue
        P = backproject(D, ok, K, c2w)
        if geometry_shift is not None:
            P = P + np.asarray(geometry_shift, np.float64)
        if sim3 is not None:
            P = sim3_inverse_apply(sim3, P)
        chunks.append(P.astype(np.float32))
        sc = 1.0 / sim3.s if sim3 is not None else 1.0       # footprint of one pixel on a fronto-parallel surface, reference units
        foot.append(np.asarray(D, np.float64)[ok][::50] / K[0, 0] * sc)
    pts = np.concatenate(chunks) if chunks else np.zeros((0, 3), np.float32)
    cnt["median_pixel_footprint_mm"] = float(np.median(np.concatenate(foot)) * 1000) if foot else float("nan")
    return pts, cnt


def seen_count(points, Ks, w2cs, depths, tol=SEEN_TOL, chunk=2_000_000):
    """Number of cameras (of those given) that see each point: in front, inside the image, own depth agrees within tol (relative)."""
    pts = np.asarray(points)
    n = np.zeros(len(pts), np.int16)
    for s in range(0, len(pts), chunk):
        P = pts[s:s + chunk].astype(np.float64)
        c = np.zeros(len(P), np.int16)
        for K, T, D in zip(Ks, w2cs, depths):
            H, W = D.shape
            Q = P @ T[:3, :3].T + T[:3, 3]
            z = Q[:, 2]
            front = z > 1e-9
            zs = np.where(front, z, 1.0)
            u = np.floor(K[0, 0] * Q[:, 0] / zs + K[0, 2]).astype(np.int64)
            v = np.floor(K[1, 1] * Q[:, 1] / zs + K[1, 2]).astype(np.int64)
            ins = front & (u >= 0) & (u < W) & (v >= 0) & (v < H)
            d = np.full(len(P), np.nan)
            d[ins] = D[v[ins], u[ins]]
            with np.errstate(invalid="ignore"):
                c += (ins & np.isfinite(d) & (d > 0) & (np.abs(z - d) <= tol * d)).astype(np.int16)
        n[s:s + chunk] = c
    return n


def laser_seen_by_two(scan, Ks, w2cs, laser_depths, tol=SEEN_TOL, min_views=MIN_VIEWS):
    """Scan points seen by >= 2 training cameras (the section 3 rule) -> (points, counts)."""
    n = seen_count(scan, Ks, w2cs, laser_depths, tol)
    keep = n >= min_views
    return np.asarray(scan)[keep], {"scan_points": int(len(scan)), "seen_by_2": int(keep.sum())}


# ------------------------------------------------------------------------------------------------ refusals / state

def laser_available(name):
    """True only if the scan files for `name` are on this disk (ETH3D layout)."""
    from afterframe.ingest import registry
    r = registry.row(name)
    if not r["has_laser"] or r["dataset"] != "eth3d":
        return False
    return (registry.source_dir(name) / "dslr_scan_eval" / "scan_alignment.mlp").exists()


def gate_name(name):
    """Exit code 2 (message from run_dev's refusal) unless a usable DEV scene; opens no scene file. -> 'ok' | 'no laser'."""
    from afterframe.eval.run_dev import refuse_unless_dev
    refuse_unless_dev(name)
    return "ok" if laser_available(name) else "no laser"


# ------------------------------------------------------------------------------------------------ the real scene

def _git_commit():
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except Exception:
        return None


def _rss_mib():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


LASER_ROOT = ROOT / "runs" / "refgeom"


def laser_dir(name):
    """The cache folder of the laser depth maps: the ONE folder rule (kind refgeom), `depth_laser` inside it."""
    from afterframe.ingest import registry
    return registry._where(name, "refgeom", LASER_ROOT) / "depth_laser"


def _load_context(name, arm):
    from afterframe.eval import refgeom_scene, scene_splits
    from afterframe.ingest import registry
    from afterframe.ingest.colmap_scene import load_colmap_scene
    d, folder = registry.scene_dir(name)
    scene = load_colmap_scene(d, images=folder)
    train = list(scene_splits.arms(name)[arm][0])
    return scene, train, refgeom_scene


def _laser_maps(name, scene, train, refgeom_scene, cache):
    """Evaluator's laser depth maps (see-through rule ON) of the training cameras; cached .npy per camera."""
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    refgeom_scene.ensure_laser_depth(name, scene, train, cache, stride=1, dilate=0, drop_see_through=True)
    return [np.load(cache / f"{Path(n).stem}.npy") for n in train]


def render_job(run, scene_name, arm, out):
    """GPU part (through the queue): the method's expected depth + opacity at every training camera, at the scoring size."""
    import torch
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.recon.render_depth import render_depth
    scene, train, _ = _load_context(scene_name, arm)
    run = Path(run)
    ck = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)
    cfg = ck["config"]
    mscene = load_colmap_scene(cfg["scene"], cfg["images"])
    assert (mscene.width, mscene.height) == (scene.width, scene.height), "method scene size differs from the scoring size"
    dev = torch.device("cuda")
    splats = {k: v.to(dev) for k, v in ck["splats"].items()}
    out = Path(out) / "depth"
    out.mkdir(parents=True, exist_ok=True)
    with torch.no_grad():
        for n in train:
            i = mscene.index(n)
            w2c = torch.from_numpy(mscene.w2c[i]).float().to(dev)[None]
            K = torch.from_numpy(mscene.K[i]).float().to(dev)[None]
            d, al = render_depth(splats, w2c, K, mscene.width, mscene.height, ck["sh_degree"])
            np.savez_compressed(out / f"{Path(n).stem}.npz", depth=d.cpu().numpy().astype(np.float32),
                                alpha=al.cpu().numpy().astype(np.float32))
    (out / "meta.json").write_text(json.dumps({"run": str(run), "n": len(train), "arm": arm, "scene": scene_name,
                                              "size": [mscene.width, mscene.height], "steps": cfg.get("steps")}, indent=1))
    print("GEOM RENDER DONE", scene_name, len(train), "cameras")


def _c2w(w2c):
    return np.linalg.inv(np.asarray(w2c, np.float64))


def score_scene(name, arm, out, method_run=None, laser_as_method=False, depth_dir=None):
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.ingest.eth3d_scene import load_laser
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    scene, train, rgs = _load_context(name, arm)
    idx = [scene.index(n) for n in train]
    Ks = [scene.K[i] for i in idx]
    w2cs = [scene.w2c[i] for i in idx]
    ref_c2w = np.stack([_c2w(w) for w in w2cs])
    laser = _laser_maps(name, scene, train, rgs, laser_dir(name))
    res = {"scene": name, "arm": arm, "n_training_cameras": len(train), "laser_setting": LASER_SETTING,
           "descriptive_only": True, "git_commit": _git_commit(), "units": "metres of the reference frame",
           "opacity_min": OPACITY_MIN, "tau_m": list(TAUS), "cell_m": CELL}
    sim = None
    if laser_as_method:
        res["mode"] = "laser as its own method (instrument floor)"
        depths = laser
        alphas = [np.ones_like(L, np.float32) for L in laser]
        mc2w = ref_c2w
        mKs = Ks
    else:
        res["mode"] = "method"
        dd = Path(depth_dir) if depth_dir else out / "depth"
        files = [dd / f"{Path(n).stem}.npz" for n in train]
        if not all(f.exists() for f in files):
            res["state"] = "geometry: no depth render"
            (out / "geometry.json").write_text(json.dumps(res, indent=1))
            print(res["state"])
            return res
        run = json.loads((dd / "meta.json").read_text())["run"] if (dd / "meta.json").exists() else str(method_run)
        import torch  # only for the ckpt config; CPU
        cfg = torch.load(Path(run) / "ckpt.pt", map_location="cpu", weights_only=False)["config"]
        ms = load_colmap_scene(cfg["scene"], cfg["images"])
        midx = [ms.index(n) for n in train]
        mKs = [ms.K[i] for i in midx]
        mc2w = np.stack([_c2w(ms.w2c[i]) for i in midx])
        z = [np.load(f) for f in files]
        depths = [x["depth"] for x in z]
        alphas = [x["alpha"] for x in z]
        sim = __import__("afterframe.eval.align", fromlist=["align_cameras"]).align_cameras(mc2w, ref_c2w)
        res["method_run"] = str(run)
        res["alignment"] = {"scale": sim.s, "rms_ref_m": sim.rms_ref, "kept": sim.n_used}
        res["path_residual"] = path_residual(mc2w, ref_c2w)
    pts, cnt = method_cloud(depths, alphas, laser, mKs, mc2w, sim)
    print("method pixels rendered / opaque / with laser:", cnt["pixels_rendered"], cnt["opaque"], cnt["with_laser"], flush=True)
    th_m = thin(pts)
    cnt["method_points_before_thin"] = int(len(pts))
    cnt["method_points_thinned"] = int(len(th_m))
    print("method points", len(pts), "-> thinned", len(th_m), "| peak RSS MiB", round(_rss_mib()), flush=True)
    del pts
    scan = load_laser(name, stride=1)
    th_scan = thin(scan)
    seen, lc = laser_seen_by_two(scan, Ks, w2cs, laser)
    th_seen = thin(seen)
    lc["seen_by_2_thinned"] = int(len(th_seen))
    lc["scan_thinned"] = int(len(th_scan))
    print("scan points", lc["scan_points"], "| seen by >= 2:", lc["seen_by_2"], "| thinned all:", len(th_scan),
          "seen thinned:", len(th_seen), "| peak RSS MiB", round(_rss_mib()), flush=True)
    del scan, seen
    sc = scores(th_m, th_seen, TAUS, laser_for_accuracy=th_scan, do_thin=False)
    res["method_counts"] = cnt
    res["laser_counts"] = lc
    res["scores"] = {k: v for k, v in sc.items() if k != "counts"}
    res["peak_rss_mib"] = round(_rss_mib())
    for k, v in res["scores"].items():
        print(f"tau {float(v['tau_m']) * 100:g} cm: accuracy {v['accuracy']} completeness {v['completeness']} F {v['f']}")
    (out / "geometry.json").write_text(json.dumps(res, indent=1, default=float))
    try:
        _picture(out / "geometry_view.png", scene, train, laser, depths, alphas, mKs, mc2w, sim, th_scan, Ks, w2cs)
    except Exception as e:                                     # a picture failure is reported, never hidden
        print("PICTURE FAILED:", repr(e))
        res["picture_error"] = repr(e)
        (out / "geometry.json").write_text(json.dumps(res, indent=1, default=float))
    return res


def _picture(path, scene, train, laser, depths, alphas, mKs, mc2w, sim, th_scan, Ks, w2cs, k=None):
    """Scoring-size view of one training camera: method points coloured by distance to the scan (0 to 5 cm); grey = no laser."""
    import cv2
    k = len(train) // 2 if k is None else k
    H, W = laser[k].shape
    op = opaque_mask(depths[k], alphas[k])
    L = np.isfinite(laser[k]) & (laser[k] > 0)
    ok = op & L
    P = backproject(depths[k], ok, mKs[k], mc2w[k])
    if sim is not None:
        P = sim3_inverse_apply(sim, P)
    d, _ = _tree(th_scan).query(P, k=1, workers=8)
    img = np.full((H, W, 3), 90, np.uint8)
    img[L & ~op] = (60, 60, 160)           # laser has a point, method has none (BGR: dark red)
    ii, jj = np.nonzero(ok)
    t = np.clip(d / 0.05, 0, 1)
    col = cv2.applyColorMap((t * 255).astype(np.uint8).reshape(-1, 1), cv2.COLORMAP_TURBO).reshape(-1, 3)
    img[ii, jj] = col
    img[~L & ~ok] = 90
    cv2.putText(img, f"{train[k]}  method points coloured by distance to scan (blue 0 cm .. red 5 cm); grey = no laser; dark red = laser, no method point",
                (12, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    s = 1000.0 / max(H, W)
    cv2.imwrite(str(path), cv2.resize(img, (int(W * s), int(H * s)), interpolation=cv2.INTER_NEAREST) if s < 1 else img)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--arm", default="off_path", choices=["on_path", "off_path"])
    ap.add_argument("--method-run", default=None)
    ap.add_argument("--laser-as-method", action="store_true")
    ap.add_argument("--render-only", action="store_true", help="GPU part: write depth + opacity of the training cameras (queue only)")
    ap.add_argument("--depth-dir", default=None)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    from afterframe.ingest import registry
    try:
        registry.refuse_bare_in_sealed(a.scene)         # R3: a sealed run does not read DEV / VAL scenes
    except ValueError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        raise SystemExit(2)
    state = gate_name(a.scene)                      # exit 2 for VAL / TEST-pool / unknown, before any file is opened
    if state == "no laser":
        print("geometry: no laser on this disk")
        return 0
    if a.render_only:
        if not a.method_run:
            raise SystemExit("--render-only needs --method-run")
        render_job(a.method_run, a.scene, a.arm, a.out)
        return 0
    if not a.laser_as_method and not a.method_run and not a.depth_dir:
        raise SystemExit("give --method-run RUN or --laser-as-method")
    score_scene(a.scene, a.arm, a.out, a.method_run, a.laser_as_method, a.depth_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
