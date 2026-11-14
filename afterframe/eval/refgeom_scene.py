"""Observed / novelty masks for any registered scene (PREREG section 3), one driver.

  .venv/bin/python -m afterframe.eval.refgeom_scene --name aloe [--depth laser|oracle] [--root runs/refgeom] [--only-first N]

Directory contract (root = runs/refgeom unless told otherwise):
  one-pass scenes : <root>/<name>/every8/  and  <root>/<name>/sector/
  two-pass scenes : <root>/<name>/on_path/ and  <root>/<name>/off_path/
  depth maps      : <root>/<name>/depth_oracle/<stem>.npy   (render_depth; NaN = no depth)
                    <root>/<name>/depth_laser/<stem>.npy    (this module; float32 z-depth, NaN = no laser point)
Each arm directory holds <stem>.npz (observed, n_views, novelty_deg, unknown; tolerance 1 %), train.txt, test.txt,
summary.json (with depth_source). The lists come from `scene_splits.arms` only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
TOL_SAVED = 0.01
TOL_PRINTED = (0.005, 0.02, 0.05)
LASER_SEE_THROUGH_FACTOR = 1.05          # a pixel > 5 % farther than its neighbourhood median is "see-through"
LASER_WINDOW = 9
ARM_LISTS = ("on_path_train", "on_path_test", "off_path_train", "off_path_test")


def arm_dirs(name: str, root="runs/refgeom") -> dict:
    """Names the two arm directories of a scene (creates nothing)."""
    from afterframe.ingest import registry
    base = registry._where(name, "refgeom", root)
    if registry.capture_kind(name) == "two-pass":
        return {"on_path": base / "on_path", "off_path": base / "off_path"}
    return {"on_path": base / "every8", "off_path": base / "sector"}


def _all_names(name):
    from afterframe.ingest import registry
    from afterframe.ingest.colmap_scene import load_colmap_scene
    d, folder = registry.scene_dir(name)
    return list(load_colmap_scene(d, images=folder).names)


def write_lists(name: str, out_root="runs/dev", arms_dict=None, all_names=None) -> dict:
    """runs/dev/<name>/lists/{all,none,on_path_train,on_path_test,off_path_train,off_path_test}.txt + arms_info.json."""
    a = arms_dict if arms_dict is not None else __import__("afterframe.eval.scene_splits", fromlist=["arms"]).arms(name)
    names = list(all_names) if all_names is not None else _all_names(name)
    allset = set(names)
    lists = {"all": names, "none": [],
             "on_path_train": list(a["on_path"][0]), "on_path_test": list(a["on_path"][1]),
             "off_path_train": list(a["off_path"][0]), "off_path_test": list(a["off_path"][1])}
    for arm in ("on_path", "off_path"):
        tr, te = lists[arm + "_train"], lists[arm + "_test"]
        assert not (set(tr) & set(te)), f"{name}/{arm}: train and test overlap"
    for k, v in lists.items():
        assert set(v) <= allset, f"{name}/{k}: names not in the scene"
    from afterframe.ingest import registry
    d = registry._where(name, "dev", out_root) / "lists"
    d.mkdir(parents=True, exist_ok=True)
    for k, v in lists.items():
        (d / f"{k}.txt").write_text("".join(n + "\n" for n in v))
    (d.parent / "arms_info.json").write_text(json.dumps(a["info"], indent=1, default=str))
    return a["info"]


# ---------------------------------------------------------------- laser depth

def inf_to_nan(D):
    """laser_depth_maps uses inf for 'no laser point'; the file convention is NaN."""
    D = np.asarray(D, np.float32).copy()
    D[~np.isfinite(D)] = np.nan
    return D


def see_through_mask(D, window=LASER_WINDOW, factor=LASER_SEE_THROUGH_FACTOR):
    """(H,W) bool: finite pixels more than (factor-1) farther than the median of the FINITE depths in their
    window x window neighbourhood (a far point showing through a gap between near points)."""
    import cv2
    D = np.asarray(D, np.float32)
    H, W = D.shape
    fin = np.isfinite(D)
    r = window // 2
    pad = np.pad(np.where(fin, D, np.nan), r, constant_values=np.nan)
    stack = np.stack([pad[dy:dy + H, dx:dx + W] for dy in range(window) for dx in range(window)])
    import warnings
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(stack, axis=0)
    return fin & (D > factor * med)


def see_through_share(D, **kw):
    fin = np.isfinite(D)
    return float(see_through_mask(D, **kw).sum() / max(fin.sum(), 1))


def laser_depth(name, scene, idx, stride=1, dilate=0, drop_see_through=False):
    """float32 z-depth maps, NaN = no laser point (check-4 setting by default: stride 1, no dilation)."""
    from afterframe.ingest.checks import laser_depth_maps
    out = []
    for D in laser_depth_maps(name, scene, idx, stride=stride, dilate=dilate):
        D = inf_to_nan(D)
        if drop_see_through:
            D[see_through_mask(D)] = np.nan
        out.append(D)
    return out


# ---------------------------------------------------------------- driver

def default_depth(name: str) -> str:
    from afterframe.ingest import registry
    return "laser" if registry.row(name)["has_laser"] else "oracle"


def _stem(n):
    return Path(n).stem


def ensure_laser_depth(name, scene, names, out_dir, stride=1, dilate=0, drop_see_through=False):
    """Write depth_laser/<stem>.npy for every name not already there."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    todo = [n for n in names if not (out_dir / f"{_stem(n)}.npy").exists()]
    for s in range(0, len(todo), 8):
        chunk = todo[s:s + 8]
        maps = laser_depth(name, scene, [scene.index(n) for n in chunk], stride, dilate, drop_see_through)
        for n, D in zip(chunk, maps):
            np.save(out_dir / f"{_stem(n)}.npy", D)
    return todo


def run_arm(scene, depth_dir, train, test, tols, device, label, out_dir=None, shift=0, scale=1.0):
    """-> {tol: [RefGeom]}. shift > 0: control, training frame i is given the depth map of frame (i+shift) % N.
    scale != 1: control, every TRAINING depth map is multiplied by `scale` (the test view's own map is left as it is): a 1 %
    agreement rule must then find almost nothing observed. On dense video the shift control is NOT valid (frame i+N sees nearly
    the same surface at nearly the same depth); the scale control is."""
    import torch
    from afterframe.eval.refgeom import observed_and_novelty
    ld = lambda n: torch.from_numpy(np.load(Path(depth_dir) / f"{_stem(n)}.npy")).to(device)
    tr_d = [ld(n) for n in train]
    if shift:
        tr_d = [tr_d[(i + shift) % len(tr_d)] for i in range(len(tr_d))]
    if float(scale) != 1.0:
        tr_d = [d * float(scale) for d in tr_d]
    tr_K = [torch.from_numpy(scene.K[scene.index(n)]) for n in train]
    tr_T = [torch.from_numpy(scene.w2c[scene.index(n)]) for n in train]
    out = {}
    for tol in tols:
        res = []
        for n in test:
            i = scene.index(n)
            r = observed_and_novelty(torch.from_numpy(scene.K[i]), torch.from_numpy(scene.w2c[i]), ld(n),
                                     tr_K, tr_T, tr_d, tol=tol, device=device)
            res.append(r)
            if out_dir is not None and tol == TOL_SAVED:
                np.savez_compressed(Path(out_dir) / f"{_stem(n)}.npz", observed=r.observed.cpu().numpy(),
                                    n_views=r.n_views.cpu().numpy(), novelty_deg=r.novelty_deg.cpu().numpy(),
                                    unknown=r.unknown.cpu().numpy())
        out[tol] = res
    return out


def main(argv=None):
    import torch
    from afterframe.eval import scene_splits
    from afterframe.eval.refgeom_run import table
    from afterframe.ingest import registry
    from afterframe.ingest.colmap_scene import load_colmap_scene
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--depth", choices=["laser", "oracle"], default=None)
    ap.add_argument("--root", default="runs/refgeom")
    ap.add_argument("--only-first", type=int, default=0)
    ap.add_argument("--device", default=None, help="default: cuda for oracle depth, cpu for laser (GPU only via the queue)")
    # PREREG section 3: the see-through rule is ON for every laser scene. The off switch exists only to
    # print the unfiltered diagnostic; masks made with it must never go under runs/refgeom/.
    ap.add_argument("--laser-drop-see-through", action=argparse.BooleanOptionalAction, default=True)
    ap.add_argument("--shift-control", type=int, default=0, help="also run the control with depth maps shifted by N frames")
    a = ap.parse_args(argv)
    registry.refuse_bare_in_sealed(a.name)
    torch.set_num_threads(8)
    name = a.name
    depth = a.depth or default_depth(name)
    if depth == "laser" and not registry.row(name)["has_laser"]:
        raise SystemExit(f"{name}: no laser scan in the registry")
    dev = torch.device(a.device or ("cuda" if depth == "oracle" else "cpu"))
    d, folder = registry.scene_dir(name)
    scene = load_colmap_scene(d, images=folder)
    arms = scene_splits.arms(name)
    dirs = arm_dirs(name, a.root)
    base = registry._where(name, "refgeom", a.root)
    ddir = base / f"depth_{depth}"
    names = sorted({n for arm in ("on_path", "off_path") for part in arms[arm] for n in part})
    if depth == "laser":
        ensure_laser_depth(name, scene, names, ddir, drop_see_through=a.laser_drop_see_through)
    summaries = {}
    for arm in ("on_path", "off_path"):
        train, test = arms[arm]
        if a.only_first:
            test = test[:a.only_first]
        out_dir = dirs[arm]
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "train.txt").write_text("".join(n + "\n" for n in train))
        (out_dir / "test.txt").write_text("".join(n + "\n" for n in test))
        res = run_arm(scene, ddir, train, test, (TOL_SAVED,) + TOL_PRINTED, dev, name, out_dir)
        tabs = [table(res[t], f"{name}/{out_dir.name} tol={t:g} depth={depth}") for t in res]
        (out_dir / "summary.json").write_text(json.dumps(
            {"depth_source": depth, "arm": arm, "rule": arms["info"].get("rule"),
             "laser_see_through_rule": bool(a.laser_drop_see_through) if depth == "laser" else None,
             "tables": tabs}, indent=1))
        summaries[arm] = tabs[0]
        if a.shift_control:
            c = run_arm(scene, ddir, train, test, (TOL_SAVED,), dev, name, None, shift=a.shift_control)
            table(c[TOL_SAVED], f"{name}/{out_dir.name} CONTROL depth shifted by {a.shift_control} frames")
    return summaries


if __name__ == "__main__":
    main()


def check_picture(name, root="runs/refgeom", arm="off_path", pick=None):
    """photo | observed mask (green observed, red unobserved, black unknown) | novelty coloured by band -> <root>/<name>/check/."""
    import cv2
    from afterframe.eval import metrics as M
    from afterframe.ingest import registry
    d = arm_dirs(name, root)[arm]
    test = [l.strip() for l in (d / "test.txt").read_text().splitlines() if l.strip()]
    stem = _stem(pick or test[len(test) // 2])
    z = np.load(d / f"{stem}.npz")
    nm = next(n for n in test if _stem(n) == stem)
    img = cv2.imread(str(registry._where(name, "ingest") / "images_r" / nm)) if registry.row(name)["dataset"] != "mipnerf360" else None
    obs, unk, nov = z["observed"], z["unknown"], z["novelty_deg"]
    m = np.zeros(obs.shape + (3,), np.uint8)
    m[:] = (0, 0, 200)
    m[obs] = (0, 200, 0)
    m[unk] = (0, 0, 0)
    cols = np.array([(200, 200, 200), (255, 200, 0), (0, 200, 255), (0, 120, 255), (0, 0, 255)], np.uint8)   # BGR per band
    b = np.where(np.isfinite(nov), np.searchsorted(np.array(M.BAND_EDGES[1:-1]), np.nan_to_num(nov), side="right"), -1)
    n_img = np.zeros_like(m)
    n_img[b >= 0] = cols[b[b >= 0]]
    if img is None or img.shape[:2] != obs.shape:
        img = cv2.resize(img, obs.shape[::-1]) if img is not None else np.zeros_like(m)
    for k, (c, lab) in enumerate(zip(cols, M.BAND_NAMES)):
        cv2.rectangle(n_img, (10 + k * 120, 10), (26 + k * 120, 26), tuple(int(x) for x in c), -1)
        cv2.putText(n_img, lab, (30 + k * 120, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
    row = np.hstack([img, m, n_img])
    row = cv2.resize(row, None, fx=1200 / row.shape[1], fy=1200 / row.shape[1])
    out = registry._where(name, "refgeom", root) / "check"
    out.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out / f"{arm}_{stem}.png"), row)
    return out / f"{arm}_{stem}.png"
