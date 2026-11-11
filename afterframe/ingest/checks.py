"""Checks of the ingest, run by `python -I -m afterframe.ingest.normalise --check NAME`.

1 counts + finite poses + rotation determinants; 2 (old, no longer gating) epipolar agreement of SIFT matches under
the written poses with two controls; 2R image content against the written cameras (pairs chosen from poses only,
share of matches near the pose-built F divided by the share near an F fitted to the matches, two controls);
3 reload through load_colmap_scene; 4 (ETH3D only, no longer gating) laser depth in the camera frame;
5 reprojection of the source model's 2-D observations through the ingest's forward map (no image content).
USABLE = checks 1, 3, 5 and 2R pass.
VAL scenes (PREREG "Who may look at what": counts, sizes and PASS/FAIL only): the printed lines and the saved
runs/ingest/NAME/checks.json hold the check name + PASS/FAIL + image count + size, no statistic; no picture is written.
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


# ---------------------------------------------------------------------------------------------------- check 5

REPROJ_MEDIAN_PX, REPROJ_CONTROL_MIN_PX = 1.0, 20.0
FLIP4 = np.diag([1.0, -1.0, -1.0, 1.0])


def source_observations(name, raw):
    """Per image name: (uv_src, xyz) where uv_src are the source model's 2-D observations of 3-D points in the COLMAP
    pixel convention of the SOURCE image the ingest read, xyz the points in the frame of the WRITTEN cameras.
    Nerfbusters: `colmap/sparse/0`, brought in by the same similarity fit as the loader (camera centres).
    ETH3D: `dslr_calibration_undistorted` (already the cameras' frame)."""
    import pycolmap
    src = registry.source_dir(name)
    ds = registry.row(name)["dataset"]
    out = {}
    if ds == "nerfbusters":
        from afterframe.ingest.nerfstudio_scene import umeyama
        rec = pycolmap.Reconstruction(str(src / "colmap" / "sparse" / "0"))
        by = {Path(im.name).name: im for im in rec.images.values()}
        common = [n for n in raw.names if n in by]
        C = lambda M: np.linalg.inv(np.vstack([M, [0, 0, 0, 1]]))[:3, 3]
        ci = np.array([C(by[n].cam_from_world().matrix()) for n in common])
        cj = np.array([np.linalg.inv(raw.w2c[raw.names.index(n)])[:3, 3] for n in common])
        s, R, t = umeyama(ci, cj)
        for n in common:
            im = by[n]
            cam = rec.cameras[im.camera_id]
            c = raw.cameras[raw.cam_of[raw.names.index(n)]]
            sx, sy = c["width"] / cam.width, c["height"] / cam.height       # colmap may have run at another size
            uv, xyz = [], []
            for p in im.points2D:
                if p.has_point3D():
                    uv.append(np.asarray(p.xy) * np.array([sx, sy]))
                    xyz.append(s * R @ np.asarray(rec.points3D[p.point3D_id].xyz) + t)
            out[n] = (np.array(uv).reshape(-1, 2), np.array(xyz).reshape(-1, 3))
    elif ds == "eth3d":
        rec = pycolmap.Reconstruction(str(src / "dslr_calibration_undistorted"))
        for im in rec.images.values():
            uv, xyz = [], []
            for p in im.points2D:
                if p.has_point3D():
                    uv.append(np.asarray(p.xy))
                    xyz.append(rec.points3D[p.point3D_id].xyz)
            out[Path(im.name).name] = (np.array(uv).reshape(-1, 2), np.array(xyz).reshape(-1, 3))
    else:
        raise ValueError(f"{name}: no source model with 2-D observations")
    return out


def reproj_errors(uv_out, xyz, w2c, K):
    """Pixel distance (output pixels, COLMAP convention) between observed uv and the projection of xyz; inf if behind."""
    Q = xyz @ w2c[:3, :3].T + w2c[:3, 3]
    z = Q[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        pr = (Q @ K.T)[:, :2] / z[:, None]
    e = np.hypot(*(pr - uv_out).T)
    e[z <= 1e-9] = np.inf
    return e


def check5(name, meta, scene, n_img=20, min_obs=50):
    """Absolute test of the written cameras: the source model's own 2-D observations, mapped through the ingest's
    forward map, must land on the projection of their 3-D points under the written K and world-to-camera."""
    from afterframe.ingest.normalise import plan
    raw = load_raw(name)
    rects, _, _, _ = plan(raw)
    obs = source_observations(name, raw)
    cand = [n for n in raw.names if n in obs and len(obs[n][0]) >= min_obs]
    if len(cand) < 5:
        return False, f"only {len(cand)} images with >= {min_obs} observations", {}
    pick = [cand[int(round(q))] for q in np.linspace(0, len(cand) - 1, min(n_img, len(cand)))]
    N = len(raw.names)
    e_real, e_flip, e_swap = [], [], []
    for n in pick:
        i = raw.names.index(n)
        uv_src, xyz = obs[n]
        uv_out = rects[raw.cam_of[i]].forward_points(uv_src - 0.5) + 0.5
        K = scene.K[i]
        e_real.append(reproj_errors(uv_out, xyz, scene.w2c[i], K))
        e_flip.append(reproj_errors(uv_out, xyz, FLIP4 @ scene.w2c[i], K))
        e_swap.append(reproj_errors(uv_out, xyz, scene.w2c[(i + 10) % N], K))
    med = [float(np.median(np.concatenate(e))) for e in (e_real, e_flip, e_swap)]
    ok = med[0] < REPROJ_MEDIAN_PX and med[1] > REPROJ_CONTROL_MIN_PX and med[2] > REPROJ_CONTROL_MIN_PX
    n_obs = int(sum(len(e) for e in e_real))
    stats = dict(median_px=med[0], flip_control_median_px=med[1], pose_plus10_control_median_px=med[2], n_images=len(pick), n_obs=n_obs)
    return ok, (f"reprojection median {med[0]:.3f} px (< {REPROJ_MEDIAN_PX}) | y/z-flip control {med[1]:.1f} px (> {REPROJ_CONTROL_MIN_PX}) | "
                f"pose-of-image+10 control {med[2]:.1f} px (> {REPROJ_CONTROL_MIN_PX}) | {len(pick)} images, {n_obs} observations"), stats


# ---------------------------------------------------------------------------------------------------- check 2R

RATIO_MIN, RATIO_CONTROL_MAX = 0.9, 0.5
MIN_MATCHES, MIN_PAIRS, N_PAIRS = 100, 6, 10


def pick_pairs_2r(w2c, n=N_PAIRS, min_deg=5.0, max_spacings=10.0):
    """From poses only: n anchors spread evenly over the sorted names; partner = nearest in name order with a relative
    rotation >= min_deg and a centre within max_spacings median camera spacings. An anchor without such a partner is
    replaced by the next image along. Distinct anchors; may return fewer than n."""
    N = len(w2c)
    C = np.array([np.linalg.inv(m)[:3, 3] for m in w2c])
    nn = float(np.median(np.sort(np.linalg.norm(C[:, None] - C[None], axis=-1), 1)[:, 1]))
    R = w2c[:, :3, :3]

    def partner(i):
        for d in range(1, N):
            for j in (i - d, i + d):
                if 0 <= j < N:
                    ang = np.degrees(np.arccos(np.clip((np.trace(R[i] @ R[j].T) - 1) / 2, -1, 1)))
                    if ang >= min_deg and np.linalg.norm(C[j] - C[i]) <= max_spacings * nn:
                        return j
        return None

    pairs, used = [], set()
    for q in np.linspace(0, N - 1, n):
        i = int(round(q))
        while i < N and (i in used or partner(i) is None):
            i += 1
        if i >= N:
            continue
        used.add(i)
        pairs.append((i, partner(i)))
    return pairs


def share_ratio(x1, x2, F):
    """(share of matches within 2 px Sampson of F, share under an F fitted to the matches, ratio)."""
    cv2.setRNGSeed(0)
    sp = float((sampson(F, x1, x2) < SAMPSON_PX).mean())
    Fb, _ = cv2.findFundamentalMat(x1.astype(np.float64), x2.astype(np.float64), cv2.FM_RANSAC, SAMPSON_PX, 0.999, 2000)
    if Fb is None or Fb.shape != (3, 3):
        return sp, float("nan"), float("nan")
    sb = float((sampson(Fb[:3], x1, x2) < SAMPSON_PX).mean())
    return sp, sb, sp / sb if sb > 0 else float("nan")


def pair_ratios(x1, x2, w2c_i, w2c_j, K_i, K_j, ctl_i=None, ctl_j=None, Kc_i=None, Kc_j=None):
    """(ratio under the pair's cameras, ratio with the y/z flip left out, ratio under the control cameras ctl_*)."""
    r = share_ratio(x1, x2, fundamental(w2c_i, w2c_j, K_i, K_j))[2]
    f = share_ratio(x1, x2, fundamental(FLIP4 @ w2c_i, FLIP4 @ w2c_j, K_i, K_j))[2]
    s = share_ratio(x1, x2, fundamental(ctl_i, ctl_j, Kc_i, Kc_j))[2] if ctl_i is not None else float("nan")
    return r, f, s


def check2r(name, meta, scene, imgs_dir=None, names=None, w2c=None, K_of=None):
    """Image content against the written cameras. Returns (ok, message, stats)."""
    imgs_dir = imgs_dir or INGEST_DIR / name / IMAGES_R
    names = names or scene.names
    w2c = scene.w2c if w2c is None else w2c
    K_of = K_of or (lambda i: scene.K[i])
    N = len(names)
    pairs = pick_pairs_2r(w2c)
    rows, skipped = [], 0
    for i, j in pairs:
        a = cv2.imread(str(imgs_dir / names[i]), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        b = cv2.imread(str(imgs_dir / names[j]), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        x1, x2 = sift_matches(a, b)
        if len(x1) < MIN_MATCHES:
            skipped += 1
            continue
        i2, j2 = (i + 5) % N, (j + 5) % N
        rows.append(pair_ratios(x1, x2, w2c[i], w2c[j], K_of(i), K_of(j), w2c[i2], w2c[j2], K_of(i2), K_of(j2)))
    if len(pairs) < MIN_PAIRS or len(rows) < MIN_PAIRS:
        return False, "not enough pairs", dict(n_pairs=len(pairs), n_used=len(rows), n_skipped=skipped)
    A = np.array(rows)
    med = [float(np.nanmedian(A[:, k])) for k in range(3)]
    ok = med[0] >= RATIO_MIN and med[1] <= RATIO_CONTROL_MAX and med[2] <= RATIO_CONTROL_MAX
    stats = dict(ratio=med[0], flip_control_ratio=med[1], swapped_control_ratio=med[2], n_pairs=len(rows), n_skipped=skipped)
    return ok, (f"median ratio {med[0]:.3f} (>= {RATIO_MIN}) | y/z-flip control {med[1]:.3f} (<= {RATIO_CONTROL_MAX}) | "
                f"pairs+5 control {med[2]:.3f} (<= {RATIO_CONTROL_MAX}) | pairs used {len(rows)}, skipped (<{MIN_MATCHES} matches) {skipped}"), stats


# ---------------------------------------------------------------------------------------------------- run

class Record(dict):
    """The saved/returned result of run_checks; truthy when the scene is USABLE (checks 1, 3, 5, 2R pass)."""
    def __bool__(self):
        return bool(self.get("usable"))


def _w3(f):
    """Adapt a (ok, msg) check to the (ok, msg, stats) form."""
    return lambda n, m, s: (lambda r: (r[0], r[1], {}))(f(n, m, s))


def run_checks(name: str, root: Path | None = None) -> Record:
    """Run every check for a registered scene. VAL: only PASS/FAIL + image count + size leave this function (printed,
    returned, saved to runs/ingest/NAME/checks.json); an exception is reduced to its type name."""
    from afterframe.ingest.colmap_scene import load_colmap_scene
    root = root or INGEST_DIR
    r = registry.row(name)
    val = r["set"] == "VAL"
    meta = json.loads((root / name / "scene_meta.json").read_text())
    scene = load_colmap_scene(root / name, images=IMAGES_R)
    n_img = len(scene.names)
    fns = [("1 counts/poses", _w3(check1), True), ("2 epipolar old (not gating)", _w3(check2), False),
           ("2R epipolar ratio", check2r, True), ("3 reload", _w3(check3), True)]
    if r["dataset"] == "eth3d":
        fns.append(("4 laser in camera frame (not gating)", _w3(lambda n, m, s: check4(n, m, s, val=val)), False))
    if r["dataset"] in ("eth3d", "nerfbusters"):
        fns.append(("5 reprojection", check5, True))
    rec = Record(scene=name, set=r["set"], n_images=n_img, output_size=list(meta["output_size"]), checks={})
    gate = True
    for label, fn, gating in fns:
        try:
            ok, msg, stats = fn(name, meta, scene)
            ok = bool(ok)
        except Exception as e:           # a VAL message may carry numbers: only the exception type is kept there
            ok, msg, stats = False, (f"error {type(e).__name__}" if val else f"error {type(e).__name__}: {e}"), {}
        gate &= ok or not gating
        entry = dict(result="PASS" if ok else "FAIL", gating=gating)
        line = f"[{entry['result']}] check {label}"
        if val:
            if label.startswith(("1", "3")):
                line += f": {n_img} images, {meta['output_size'][0]}x{meta['output_size'][1]}"
        else:
            entry["detail"], entry["stats"] = msg, stats
            line += f": {msg}"
        rec["checks"][label.split()[0]] = entry
        print(line)
    rec["usable"] = bool(gate)
    print(f"{name} ({r['set']}): {'USABLE' if gate else 'NOT USABLE'}")
    (root / name / "checks.json").write_text(json.dumps(dict(rec), indent=1))
    return rec


def check2r_source(name: str):
    """2R on the SOURCE images with the dataset's own cameras, no ingest involved (ETH3D: sources are undistorted
    pinhole). Returns (ok, message, stats); callers print only PASS/FAIL for a VAL scene."""
    raw = load_raw(name)
    if registry.row(name)["dataset"] != "eth3d":
        raise NotImplementedError("source 2R is written for pinhole sources (ETH3D)")
    cams = raw.cameras
    K_of = lambda i: np.array([[cams[raw.cam_of[i]]["fx"], 0, cams[raw.cam_of[i]]["cx"]],
                               [0, cams[raw.cam_of[i]]["fy"], cams[raw.cam_of[i]]["cy"]], [0, 0, 1.0]])
    return check2r(name, None, None, imgs_dir=raw.paths[0].parent, names=raw.names, w2c=raw.w2c, K_of=K_of)
