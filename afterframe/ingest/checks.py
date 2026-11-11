"""Checks 1-4 of step 16, run by `python -I -m afterframe.ingest.normalise --check NAME`.

1 counts + finite poses + rotation determinants; 2 epipolar agreement of SIFT matches under the written poses, with
two control arms; 3 reload through load_colmap_scene; 4 (ETH3D only) laser depth in the camera frame.
VAL scenes print numbers and PASS/FAIL only: no picture is written, no camera statistic is printed.
"""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

from afterframe.ingest import registry
from afterframe.ingest.normalise import IMAGES_R, INGEST_DIR, load_raw

SAMPSON_PX = 2.0
REAL_MIN, CONTROL_MAX = 0.7, 0.2


def _skew(t):
    return np.array([[0, -t[2], t[1]], [t[2], 0, -t[0]], [-t[1], t[0], 0]])


def fundamental(w2c1, w2c2, K1, K2):
    """F with x2^T F x1 = 0 for pixel x1 in image 1, x2 in image 2 (world-to-camera poses, pinhole K)."""
    P = w2c2 @ np.linalg.inv(w2c1)
    E = _skew(P[:3, 3]) @ P[:3, :3]
    return np.linalg.inv(K2).T @ E @ np.linalg.inv(K1)


def sampson(F, x1, x2):
    """Sampson distance (px) per correspondence, x1/x2 (N,2)."""
    h1 = np.c_[x1, np.ones(len(x1))]
    h2 = np.c_[x2, np.ones(len(x2))]
    Fx1, Ftx2 = h1 @ F.T, h2 @ F
    num = np.einsum("ij,ij->i", h2, Fx1) ** 2
    den = Fx1[:, 0] ** 2 + Fx1[:, 1] ** 2 + Ftx2[:, 0] ** 2 + Ftx2[:, 1] ** 2
    return np.sqrt(num / np.maximum(den, 1e-30))


def sift_matches(img1, img2, ratio=0.75, max_feat=4000):
    sift = cv2.SIFT_create(nfeatures=max_feat)
    g1, g2 = (cv2.cvtColor(i, cv2.COLOR_BGR2GRAY) for i in (img1, img2))
    k1, d1 = sift.detectAndCompute(g1, None)
    k2, d2 = sift.detectAndCompute(g2, None)
    if d1 is None or d2 is None or len(k1) < 8 or len(k2) < 8:
        return np.zeros((0, 2)), np.zeros((0, 2))
    bf = cv2.BFMatcher()
    m = bf.knnMatch(d1, d2, k=2)
    back = {x[0].queryIdx: x[0].trainIdx for x in bf.knnMatch(d2, d1, k=1)}       # mutual nearest neighbour
    good = [a for a, b in (x for x in m if len(x) == 2) if a.distance < ratio * b.distance and back.get(a.trainIdx) == a.queryIdx]
    p1 = np.array([k1[a.queryIdx].pt for a in good]).reshape(-1, 2) + 0.5     # cv2 centre-at-0 -> COLMAP convention
    p2 = np.array([k2[a.trainIdx].pt for a in good]).reshape(-1, 2) + 0.5
    return p1, p2


def pick_pairs(w2c, names, n=3, max_deg=35.0, windows=((4.0, 15.0), (1.0, 60.0))):
    """n pairs (i, j) from poses alone (no image is consulted): anchors at 25/50/75 % of the sorted list; partner =
    a camera within max_deg of the anchor's viewing direction and a baseline of 4-15 median camera spacings (widened
    to 1-60 if none), the one whose baseline has the largest share outside the camera's x axis. A sideways baseline
    is unchanged by a y/z flip and a tiny baseline gives every pose the same epipolar lines, so a control on such a
    pair could not tell a wrong conversion from a right one."""
    C = np.array([np.linalg.inv(m)[:3, 3] for m in w2c])
    Z = np.array([np.linalg.inv(m)[:3, 2] for m in w2c])
    nn = float(np.median(np.sort(np.linalg.norm(C[:, None] - C[None], axis=-1), 1)[:, 1]))
    pairs = []
    for q in np.linspace(0.25, 0.75, n):
        i = int(q * (len(names) - 1))
        best = None
        for lo, hi in windows:
            score = -1.0
            for j in range(len(names)):
                if j == i:
                    continue
                b = np.linalg.norm(C[j] - C[i]) / nn
                if not lo <= b <= hi or np.degrees(np.arccos(np.clip(Z[i] @ Z[j], -1, 1))) > max_deg:
                    continue
                t = w2c[i][:3, :3] @ (C[j] - C[i])
                t = t / np.linalg.norm(t)
                sc = float(np.hypot(t[1], t[2]))
                if sc > score:
                    best, score = j, sc
            if best is not None:
                break
        if best is None:
            d = np.linalg.norm(C - C[i], axis=1)
            d[i] = np.inf
            best = int(np.argmin(d))
        pairs.append((i, int(best)))
    return pairs


def _rel(w2c, i, j):
    P = w2c[j] @ np.linalg.inv(w2c[i])
    t = P[:3, 3] / max(np.linalg.norm(P[:3, 3]), 1e-12)
    return P[:3, :3], t


def most_different_pair(w2c, pair, pool):
    """The other pair of `pool` whose relative pose (rotation angle + baseline direction) differs most from `pair`."""
    R0, t0 = _rel(w2c, *pair)
    best, score = None, -1.0
    for q in pool:
        if q == pair or q[0] == q[1]:
            continue
        R, t = _rel(w2c, *q)
        ang = np.degrees(np.arccos(np.clip((np.trace(R0.T @ R) - 1) / 2, -1, 1)))
        s = ang + np.degrees(np.arccos(np.clip(t0 @ t, -1, 1)))
        if s > score:
            best, score = q, s
    return best


def epipolar_arms(imgs_dir: Path, names, w2c, K_of, pairs):
    """Shares of matches under 2 px: real poses, y/z-flip control, swapped-pose control. Pooled over the pairs."""
    flip = np.diag([1.0, -1.0, -1.0, 1.0])
    pool = pick_pairs(w2c, names, n=9)
    data = []
    for i, j in pairs:
        a = cv2.imread(str(imgs_dir / names[i]), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        b = cv2.imread(str(imgs_dir / names[j]), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        data.append(sift_matches(a, b))
    real, ctl_flip, ctl_swap, counts = [], [], [], []
    for p, ((i, j), (x1, x2)) in enumerate(zip(pairs, data)):
        K1, K2 = K_of(i), K_of(j)
        real.append(sampson(fundamental(w2c[i], w2c[j], K1, K2), x1, x2))
        ctl_flip.append(sampson(fundamental(flip @ w2c[i], flip @ w2c[j], K1, K2), x1, x2))
        qi, qj = most_different_pair(w2c, pairs[p], pool)           # another pair's relative pose on this pair's matches
        P = w2c[qj] @ np.linalg.inv(w2c[qi])
        ctl_swap.append(sampson(fundamental(w2c[i], P @ w2c[i], K1, K2), x1, x2))
        counts.append(len(x1))
    share = lambda L: float(np.concatenate(L).__lt__(SAMPSON_PX).mean()) if sum(map(len, L)) else float("nan")
    return share(real), share(ctl_flip), share(ctl_swap), counts


def check1(name, meta, scene, raw=None):
    n_disk = len(list((INGEST_DIR / name / IMAGES_R).iterdir()))
    n_pose = len(scene.names)
    fin = bool(np.isfinite(scene.w2c).all())
    R = scene.w2c[:, :3, :3]
    det = np.linalg.det(R)
    orth = np.abs(R @ R.transpose(0, 2, 1) - np.eye(3)).max()
    ok = n_disk == n_pose == meta["n_images"] and fin and bool(np.abs(det - 1).max() < 1e-6) and orth < 1e-6
    return ok, f"images on disk {n_disk} / poses {n_pose} / written {meta['n_images']}; finite {fin}; det+1 {np.abs(det - 1).max() < 1e-6}; orthonormal {orth < 1e-6}"


def check2(name, meta, scene):
    d = INGEST_DIR / name / IMAGES_R
    pairs = pick_pairs(scene.w2c, scene.names)
    real, flip, swap, counts = epipolar_arms(d, scene.names, scene.w2c, lambda i: scene.K[i], pairs)
    ok = real >= REAL_MIN and flip <= CONTROL_MAX and swap <= CONTROL_MAX
    return ok, f"share<2px real {real:.3f} (>= {REAL_MIN}) | y/z-flip control {flip:.3f} (<= {CONTROL_MAX}) | swapped-pose control {swap:.3f} (<= {CONTROL_MAX}) | matches/pair {counts}"


def check3(name, meta, scene):
    from afterframe.ingest.colmap_scene import load_colmap_scene
    raw = load_raw(name)
    sc = load_colmap_scene(INGEST_DIR / name, images=IMAGES_R)
    same_names = sc.names == raw.names
    dpose = float(np.abs(sc.w2c - raw.w2c).max()) if same_names else float("inf")
    exp_K = np.array([_K(meta["intrinsics_colmap_convention"][str(meta["camera_of_image"][n])]) for n in raw.names])
    dK = float(np.abs(sc.K - exp_K).max()) if same_names else float("inf")
    size_ok = (sc.width, sc.height) == tuple(meta["output_size"])
    ok = same_names and dpose < 1e-6 and dK < 1e-6 and size_ok
    return ok, f"names equal {same_names}; size {sc.width}x{sc.height} == meta {size_ok}; max |dpose| {dpose:.2e}; max |dK| {dK:.2e} (tol 1e-6)"


def _K(v):
    return np.array([[v[0], 0, v[2]], [0, v[1], v[3]], [0, 0, 1.0]])


def laser_depth_maps(name, scene, idx, stride=1, dilate=0):
    """z-buffer of laser depth at the written image size for images `idx`. Returns list of (H,W) float32 (inf = none)."""
    from afterframe.ingest.eth3d_scene import load_laser
    P = load_laser(name, stride=stride)
    W, H = scene.width, scene.height
    out = []
    for i in idx:
        K, T = scene.K[i], scene.w2c[i]
        depth = np.full(W * H, np.inf, np.float32)
        for s in range(0, len(P), 4_000_000):
            Q = P[s:s + 4_000_000].astype(np.float64) @ T[:3, :3].T + T[:3, 3]
            z = Q[:, 2]
            m = z > 1e-3
            Q, z = Q[m], z[m]
            u = np.floor(K[0, 0] * Q[:, 0] / z + K[0, 2]).astype(int)
            v = np.floor(K[1, 1] * Q[:, 1] / z + K[1, 2]).astype(int)
            m = (u >= 0) & (u < W) & (v >= 0) & (v < H)
            np.minimum.at(depth, v[m] * W + u[m], z[m].astype(np.float32))
        out.append(depth.reshape(H, W))
    return out


def check4(name, meta, scene, val=False, stride=1):
    """Laser coverage of sampled pixels and agreement with the dataset's own sparse points."""
    import pycolmap
    idx = [len(scene.names) // 3, (2 * len(scene.names)) // 3]
    maps = laser_depth_maps(name, scene, idx, stride=stride)
    raw = load_raw(name)
    rec = pycolmap.Reconstruction(str(registry.source_dir(name) / "dslr_calibration_undistorted"))
    by = {Path(im.name).name: im for im in rec.images.values()}
    rng = np.random.default_rng(0)
    cover, rel, n_rel = [], [], 0
    for i, D in zip(idx, maps):
        H, W = D.shape
        us, vs = rng.integers(0, W, 20000), rng.integers(0, H, 20000)
        cover.append(float(np.isfinite(D[vs, us]).mean()))
        im = by[scene.names[i]]
        xyz = np.array([rec.points3D[p.point3D_id].xyz for p in im.points2D if p.has_point3D()]).reshape(-1, 3)
        Q = xyz @ scene.w2c[i][:3, :3].T + scene.w2c[i][:3, 3]
        K = scene.K[i]
        z = Q[:, 2]
        u = np.floor(K[0, 0] * Q[:, 0] / z + K[0, 2]).astype(int)
        v = np.floor(K[1, 1] * Q[:, 1] / z + K[1, 2]).astype(int)
        m = (z > 0) & (u >= 0) & (u < W) & (v >= 0) & (v < H)
        zl = D[v[m], u[m]]
        k = np.isfinite(zl)
        rel.append(np.abs(zl[k] - z[m][k]) / z[m][k])
        n_rel += int(k.sum())
    rel = np.concatenate(rel)
    med = float(np.median(rel)) if len(rel) else float("nan")
    cov = float(np.mean(cover))
    ok = cov >= 0.60 and med < 0.02
    if not val:
        _overlay(name, scene, idx[0], maps[0])
    return ok, f"laser coverage of sampled pixels {cov:.3f} per image {[round(c, 3) for c in cover]} (>= 0.60) | median relative depth difference vs sparse points {med:.4f} over {n_rel} points (< 0.02)"


def _overlay(name, scene, i, D):
    """Depth-coloured laser dots (radius 2 px) on the dimmed image; 12000 dots drawn at random."""
    img = (cv2.imread(str(INGEST_DIR / name / IMAGES_R / scene.names[i])) * 0.55).astype(np.uint8)
    ys, xs = np.where(np.isfinite(D))
    sel = np.random.default_rng(1).choice(len(ys), min(12000, len(ys)), replace=False)
    ys, xs = ys[sel], xs[sel]
    z = D[ys, xs]
    lo, hi = np.percentile(z, [2, 98])
    col = cv2.applyColorMap(np.clip((z - lo) / (hi - lo + 1e-9) * 255, 0, 255).astype(np.uint8).reshape(-1, 1), cv2.COLORMAP_TURBO).reshape(-1, 3)
    for x, y, c in zip(xs, ys, col):
        cv2.circle(img, (int(x), int(y)), 2, tuple(int(v) for v in c), -1)
    cv2.imwrite(str(INGEST_DIR / name / "laser_overlay.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])


def run_checks(name: str) -> bool:
    from afterframe.ingest.colmap_scene import load_colmap_scene
    r = registry.row(name)
    val = r["set"] == "VAL"
    meta = json.loads((INGEST_DIR / name / "scene_meta.json").read_text())
    scene = load_colmap_scene(INGEST_DIR / name, images=IMAGES_R)
    all_ok = True
    fns = [("1 counts/poses", check1), ("2 epipolar + controls", check2), ("3 reload", check3)]
    if r["dataset"] == "eth3d":
        fns.append(("4 laser in camera frame", lambda n, m, s: check4(n, m, s, val=val)))
    for label, fn in fns:
        ok, msg = fn(name, meta, scene)
        all_ok &= bool(ok)
        print(f"[{'PASS' if ok else 'FAIL'}] check {label}: {msg}")
    print(f"{name} ({r['set']}): {'ALL PASS' if all_ok else 'FAILED'}")
    return all_ok
