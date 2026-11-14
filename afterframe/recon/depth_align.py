"""Depth maps of the training photos, brought onto the camera solve's own scale (added 2026-11-12; NOT a preregistered switch).

Why. Off the filmed path the picture smears where the depth of a surface was never pinned down by the photos. A depth model
gives a plausible shape for every pixel of a photo, but in its own units. Here each photo's map is fitted to the sparse points
the camera solve (COLMAP) triangulated in that photo, so that the trainer can compare it with what it renders.

The form follows the reference 3D Gaussian splatting code (its `utils/make_depth_scale.py`, 2024): one scale and one offset per
photo, in INVERSE depth, fitted to the sparse points visible in the photo:   aligned_inverse = scale * map_inverse + offset.
The FIT is ours: robust least squares instead of the reference's matching of medians and mean absolute deviations. Measured on
the owner's sideways clip (392 photos, MapAnything maps, fitted on every second point and checked on the others, 2026-11-12):
depth error on the held-back points 3.71 % (median over photos; worst tenth 6.50 %, no photo over 10 %) against 4.97 %
(worst tenth 11.13 %, 49 photos over 10 %) for the reference's rule, which a handful of wrong points can skew.
A photo is marked NOT reliable (the trainer skips it) when it has 10 or fewer usable points, when the points span almost no
inverse-depth range, or when its scale is under 0.2x or over 5x the median scale of the clip (the reference code's rules), and,
our own addition, when a fit on every second point misses the other points' depth by more than 10 % (median).

    python -m afterframe.recon.depth_align --scene SFM_DIR --images images --maps FF.npz --out ALIGNED.npz [--list NAMES.txt]

FF.npz: names [N], depth [N,h,w] (camera-z, any one scale per photo), as afterframe/poses/ff_mapanything.py writes it.
ALIGNED.npz: names, inv [N,h,w] float16 (inverse depth in the camera solve's units; 0 = no value), reliable [N] bool, scale,
offset, n_points, and check_json = how well the fit predicts points it was NOT fitted to (every second point held back)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

MIN_POINTS = 10        # a photo needs MORE than this many usable sparse points
MIN_RANGE = 1e-3       # ... spanning more than this in inverse depth (camera-solve units)
SCALE_BAND = (0.2, 5.0)  # ... and a scale within this band of the clip's median scale
MAX_HELD_ERR = 0.10    # OUR extra rule (set before any score, 2026-11-12): fitted on every second point, the map must predict the
                       # other points' depth within 10 % (median); a photo with too few points for that check is not used either


LOCAL_GRID = (8, 5)      # --local: control values across x down the picture
LOCAL_SMOOTH = 0.3       # weight of "neighbouring control values are equal"
LOCAL_RIDGE = 0.1        # weight of "no correction"
LOCAL_CLIP = (0.8, 1.25)  # the correction may change an inverse depth by at most this factor
# all four set on 2026-11-13 before any number (the measure that judges them: the held-back points, below)


def _grid_weights(u, v, w: int, h: int, gw: int, gh: int):
    """Bilinear weights of map positions (u across, v down, in map pixels) on a gw x gh grid of control values that sit at the
    centres of gw x gh equal cells of the w x h map: (index [n,4], weight [n,4])."""
    gx = np.clip(np.asarray(u, float) / w * gw - 0.5, 0, gw - 1); gy = np.clip(np.asarray(v, float) / h * gh - 0.5, 0, gh - 1)
    x0, y0 = np.floor(gx).astype(int), np.floor(gy).astype(int)
    x1, y1 = np.minimum(x0 + 1, gw - 1), np.minimum(y0 + 1, gh - 1); fx, fy = gx - x0, gy - y0
    return (np.stack([y0 * gw + x0, y0 * gw + x1, y1 * gw + x0, y1 * gw + x1], 1),
            np.stack([(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy], 1))


def fit_local(u, v, ratio, w: int, h: int, grid=LOCAL_GRID, smooth: float = LOCAL_SMOOTH, ridge: float = LOCAL_RIDGE, rounds: int = 8) -> np.ndarray:
    """A smooth correction field g [gh, gw] with ratio_i ~ g(u_i, v_i), where ratio = a known point's inverse depth / the
    globally fitted map's there (added 2026-11-13: one scale and one offset per photo leave a depth error that drifts across
    the picture). Least squares on the control values with two pulls, towards 1 (ridge) and towards the neighbours (smooth), so
    a part of the picture with no known points follows the parts around it; re-weighted like fit_inverse against wild points."""
    gw, gh = grid; m = gw * gh; y = np.asarray(ratio, float) - 1.0; n = len(y)
    if n == 0:
        return np.ones((gh, gw))
    idx, wt = _grid_weights(u, v, w, h, gw, gh)
    B = np.zeros((n, m)); np.add.at(B, (np.arange(n)[:, None], idx), wt)
    pairs = [(r * gw + c, r * gw + c + 1) for r in range(gh) for c in range(gw - 1)] + [(r * gw + c, (r + 1) * gw + c) for r in range(gh - 1) for c in range(gw)]
    D = np.zeros((len(pairs), m))
    for k, (i, j) in enumerate(pairs):
        D[k, i], D[k, j] = 1.0, -1.0
    R = ridge / m * np.eye(m) + smooth / max(1, len(pairs)) * D.T @ D
    wgt, d = np.ones(n), np.zeros(m)
    for _ in range(max(1, rounds)):
        Bw = B * wgt[:, None]
        d = np.linalg.solve(B.T @ Bw / n + R, Bw.T @ y / n)
        r = np.abs(B @ d - y); c = 1.345 * np.median(r) / 0.6745 + 1e-12
        wgt = np.where(r <= c, 1.0, c / np.maximum(r, 1e-300))
    return np.clip(1.0 + d, *LOCAL_CLIP).reshape(gh, gw)


def read_field(g: np.ndarray, u, v, w: int, h: int) -> np.ndarray:
    """The correction field at map positions (u, v)."""
    idx, wt = _grid_weights(u, v, w, h, g.shape[1], g.shape[0])
    return (g.ravel()[idx] * wt).sum(1)


def local_field(g: np.ndarray, w: int, h: int) -> np.ndarray:
    """The correction field at every pixel centre of a w x h map."""
    vv, uu = np.meshgrid(np.arange(h) + 0.5, np.arange(w) + 0.5, indexing="ij")
    return read_field(g, uu.ravel(), vv.ravel(), w, h).reshape(h, w)


def fit_inverse(map_inv: np.ndarray, sfm_inv: np.ndarray, rounds: int = 8):
    """(scale, offset, ok) with sfm_inv ~ scale * map_inv + offset: least squares, re-weighted `rounds` times so that points far
    off the line count less (Huber weights at 1.345 robust standard deviations). ok is False for too few points, a flat scene
    or a flat map; then scale = offset = 0."""
    x, y = np.asarray(map_inv, float), np.asarray(sfm_inv, float)
    if len(x) <= MIN_POINTS or (y.max() - y.min()) <= MIN_RANGE or (x.max() - x.min()) <= 1e-12:
        return 0.0, 0.0, False
    A = np.stack([x, np.ones_like(x)], 1); wgt = np.ones(len(x)); sol = np.zeros(2)
    for _ in range(max(1, rounds)):
        sol = np.linalg.lstsq(A * wgt[:, None], y * wgt, rcond=None)[0]
        r = np.abs(A @ sol - y); c = 1.345 * np.median(r) / 0.6745 + 1e-12
        wgt = np.sqrt(np.where(r <= c, 1.0, c / np.maximum(r, 1e-300)))
    if not np.all(np.isfinite(sol)) or sol[0] <= 0:
        return 0.0, 0.0, False
    return float(sol[0]), float(sol[1]), True


def reliable_scales(scales: np.ndarray, ok: np.ndarray) -> np.ndarray:
    """ok AND the scale inside SCALE_BAND x the median of the positive scales."""
    scales, ok = np.asarray(scales, float), np.asarray(ok, bool)
    pos = scales[ok & (scales > 0)]
    if len(pos) == 0:
        return np.zeros(len(scales), bool)
    med = float(np.median(pos))
    return ok & (scales >= SCALE_BAND[0] * med) & (scales <= SCALE_BAND[1] * med)


def sample(m: np.ndarray, u: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Bilinear read of map m [h,w] at continuous pixel positions (u across, v down; pixel centres at +0.5)."""
    h, w = m.shape
    x, y = np.clip(u - 0.5, 0, w - 1), np.clip(v - 0.5, 0, h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    x1, y1 = np.minimum(x0 + 1, w - 1), np.minimum(y0 + 1, h - 1)
    fx, fy = x - x0, y - y0
    return (m[y0, x0] * (1 - fx) + m[y0, x1] * fx) * (1 - fy) + (m[y1, x0] * (1 - fx) + m[y1, x1] * fx) * fy


def tracks_of(scene_dir, rec):
    """The camera solve that says WHICH points each photo saw. Normally the scene itself; a scene written without those records
    (the make command's several-source scene: afterframe.ingest.sources writes cameras and points only) has them in its own
    `sfm/sparse/0`, the solve it was made from (same photo names, same poses, same point positions). Returns (reconstruction, note)."""
    import pycolmap
    if any(p.has_point3D() for im in list(rec.images.values())[:20] for p in im.points2D):
        return rec, "the scene's own records"
    alt = Path(scene_dir) / "sfm/sparse/0"
    if alt.exists():
        return pycolmap.Reconstruction(str(alt)), f"{alt} (the scene itself records no photo-to-point matches)"
    return rec, "the scene's own records (none found)"


def visible_points(rec, im, W: int, H: int, with_ids: bool = False, seen=None):
    """(u, v, z) of the sparse points the camera solve matched in photo `im`, in pixels of a W x H picture and camera-z units;
    only points in front of the camera and inside the picture. with_ids: also each point's id in the camera solve.
    seen = (ids, xyz) from another record of the same solve (tracks_of) instead of the photo's own list."""
    cam = rec.cameras[im.camera_id]
    if seen is not None:
        ids, xyz_seen = list(seen[0]), np.asarray(seen[1], float).reshape(-1, 3)
    else:
        ids, xyz_seen = [p.point3D_id for p in im.points2D if p.has_point3D()], None
    if not ids:
        return (np.zeros(0), np.zeros(0), np.zeros(0)) + ((np.zeros(0, np.int64),) if with_ids else ())
    xyz = xyz_seen if xyz_seen is not None else np.array([rec.points3D[i].xyz for i in ids])
    m = im.cam_from_world().matrix()
    pc = xyz @ m[:, :3].T + m[:, 3]
    fx, fy, cx, cy = cam.params
    z = pc[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        u = (fx * pc[:, 0] / z + cx) * W / cam.width
        v = (fy * pc[:, 1] / z + cy) * H / cam.height
    keep = (z > 1e-6) & (u >= 0) & (u < W) & (v >= 0) & (v < H)
    return (u[keep], v[keep], z[keep]) + ((np.array(ids, np.int64)[keep],) if with_ids else ())


def main(argv=None):
    import pycolmap
    from PIL import Image
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True); ap.add_argument("--images", default="images")
    ap.add_argument("--maps", required=True); ap.add_argument("--out", required=True); ap.add_argument("--list")
    ap.add_argument("--local", action="store_true", help="after the scale + offset, a smooth correction across each picture (fit_local)")
    ap.add_argument("--fit-points", default="all", choices=["all", "even", "odd"],
                    help="fit only on the camera solve's points with an even / odd id, so the others stay an untouched known answer (depth_fuse --check-points)")
    a = ap.parse_args(argv)
    rec = pycolmap.Reconstruction(str(Path(a.scene) / "sparse/0"))
    by_name = {im.name: im for im in rec.images.values()}
    rec_t, tracks_note = tracks_of(a.scene, rec)
    by_name_t = {Path(im.name).name: im for im in rec_t.images.values()}

    def seen_in(n):
        if rec_t is rec:
            return None
        im = by_name_t.get(n)
        ids = [p.point3D_id for p in im.points2D if p.has_point3D()] if im is not None else []
        return ids, np.array([rec_t.points3D[i].xyz for i in ids], float).reshape(-1, 3)
    d = np.load(a.maps)
    names = [str(n) for n in d["names"]]
    if a.list:
        want = set(Path(a.list).read_text().split()); names = [n for n in names if n in want]
    row = {str(n): i for i, n in enumerate(d["names"])}
    with Image.open(Path(a.scene) / a.images / names[0]) as f:
        W, H = f.size
    h, w = d["depth"].shape[1:]
    inv = np.zeros((len(names), h, w), np.float16)
    scale, offset, ok, npts = np.zeros(len(names)), np.zeros(len(names)), np.zeros(len(names), bool), np.zeros(len(names), int)
    held = []                                   # per photo: relative depth error on the points held back from the fit
    held_err = np.full(len(names), np.nan)
    held_local = []                             # --local: the same points predicted with the scale + offset alone, and with the field
    fields = np.ones((len(names), LOCAL_GRID[1], LOCAL_GRID[0]), np.float32)
    for k, n in enumerate(names):
        dm = d["depth"][row[n]].astype(np.float64)
        mi = np.where(np.isfinite(dm) & (dm > 1e-6), 1.0 / np.maximum(dm, 1e-6), 0.0)
        if n not in by_name:
            continue
        u, v, z, ids = visible_points(rec, by_name[n], W, H, with_ids=True, seen=seen_in(n))
        um, vm = u * w / W, v * h / H
        s = sample(mi, um, vm); good = s > 0
        if a.fit_points != "all":
            good &= (ids % 2 == 0) == (a.fit_points == "even")
        s, z, um, vm = s[good], z[good], um[good], vm[good]; npts[k] = len(s)
        scale[k], offset[k], ok[k] = fit_inverse(s, 1.0 / z)
        if ok[k]:
            full = scale[k] * mi + offset[k]
            if a.local and len(s) > 4 * MIN_POINTS:
                base = scale[k] * s + offset[k]; pos = base > 1e-9
                fields[k] = fit_local(um[pos], vm[pos], (1.0 / z[pos]) / base[pos], w, h)
                full = full * local_field(fields[k], w, h)
            inv[k] = np.where(mi > 0, np.clip(full, 0, None), 0).astype(np.float16)
            if len(s) > 4 * MIN_POINTS:         # the check: fit on every second point, measure on the others
                sc, of, o2 = fit_inverse(s[0::2], 1.0 / z[0::2])
                if o2 and a.local:
                    b0 = sc * s[0::2] + of; pos = b0 > 1e-9
                    gl = fit_local(um[0::2][pos], vm[0::2][pos], (1.0 / z[0::2][pos]) / b0[pos], w, h)
                    pl = (sc * s[1::2] + of) * read_field(gl, um[1::2], vm[1::2], w, h)
                    with np.errstate(divide="ignore", invalid="ignore"):
                        rg = np.abs(1.0 / np.maximum(sc * s[1::2] + of, 1e-9) - z[1::2]) / z[1::2]
                        rl = np.abs(1.0 / np.maximum(pl, 1e-9) - z[1::2]) / z[1::2]
                    held_local.append((float(np.median(rg)), float(np.median(rl)), float(np.percentile(rg, 90)), float(np.percentile(rl, 90))))
                if o2:
                    pred = sc * s[1::2] + of
                    with np.errstate(divide="ignore", invalid="ignore"):
                        rel = np.abs(1.0 / np.maximum(pred, 1e-9) - z[1::2]) / z[1::2]
                    held.append((float(np.median(rel)), float(np.mean(rel > 0.10)), float(np.corrcoef(pred, 1.0 / z[1::2])[0, 1])))
                    held_err[k] = float(np.median(rel))
    in_band = reliable_scales(scale, ok)
    rel_ok = in_band & (np.nan_to_num(held_err, nan=np.inf) <= MAX_HELD_ERR)
    inv[~rel_ok] = 0
    hm = np.array(held) if held else np.zeros((0, 3))
    check = {"photos": len(names), "reliable": int(rel_ok.sum()), "too_few_points_or_flat": int((~ok).sum()), "scale_out_of_band": int((ok & ~in_band).sum()), "held_back_error_over_limit": int((in_band & ~rel_ok).sum()), "limit": MAX_HELD_ERR,
             "points_per_photo_median": float(np.median(npts)), "scale_median": float(np.median(scale[ok])) if ok.any() else None,
             "scale_p05_p95": [float(np.percentile(scale[ok], 5)), float(np.percentile(scale[ok], 95))] if ok.any() else None,
             "held_back_points": {"photos": len(hm), "median_relative_depth_error_median": float(np.median(hm[:, 0])) if len(hm) else None,
                                  "median_relative_depth_error_p90": float(np.percentile(hm[:, 0], 90)) if len(hm) else None,
                                  "share_over_10pct_median": float(np.median(hm[:, 1])) if len(hm) else None,
                                  "correlation_median": float(np.median(hm[:, 2])) if len(hm) else None, "correlation_worst": float(hm[:, 2].min()) if len(hm) else None}}
    check["fit_points"] = a.fit_points; check["photo_to_point_records"] = tracks_note
    if a.local:
        hl = np.array(held_local) if held_local else np.zeros((0, 4))
        check["local"] = {"grid": list(LOCAL_GRID), "smooth": LOCAL_SMOOTH, "ridge": LOCAL_RIDGE, "clip": list(LOCAL_CLIP), "photos": len(hl),
                          "held_back_median_error_scale_offset_only": float(np.median(hl[:, 0])) if len(hl) else None,
                          "held_back_median_error_with_field": float(np.median(hl[:, 1])) if len(hl) else None,
                          "held_back_p90_error_scale_offset_only": float(np.median(hl[:, 2])) if len(hl) else None,
                          "held_back_p90_error_with_field": float(np.median(hl[:, 3])) if len(hl) else None,
                          "photos_better_with_field": int((hl[:, 1] < hl[:, 0]).sum()) if len(hl) else 0,
                          "field_min_max": [float(fields.min()), float(fields.max())]}
    np.savez_compressed(a.out, names=np.array(names), inv=inv, reliable=rel_ok, scale=scale, offset=offset, n_points=npts, held_err=held_err,
                        check_json=json.dumps(check), **({"local": fields} if a.local else {}))
    print(json.dumps(check, indent=1))


if __name__ == "__main__":
    main()
