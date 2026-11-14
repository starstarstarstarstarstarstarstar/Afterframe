"""Virtual off-path cameras for one guess round (DESIGN.md section 2, "Anchors" and "Placement"; layout section 5).

Conventions (as the trainer): w2c / c2w 4x4, OpenCV camera axes (x right, y down, z forward); `up` = the parent's up
(-mean camera y axis, afterframe/export/support.py). Pure numpy: the parent model's depth render is injected as
depth_fn(K[3,3], w2c[4,4], W, H) -> (depth[H,W], alpha[H,W]).
"""
import math

import numpy as np

from afterframe.guess.proxy import ALPHA_MIN, kappa

N_DIRS = 12  # offset directions, 30 deg apart
ANCHOR_STEP = 4  # every 4th training camera, starting at index k-1
DEPTH_W, DEPTH_H = 256, 144
KAPPA_LO, KAPPA_HI = 0.75, 1.5  # accepted window, times the target
MIN_OPAQUE = 0.60  # share of pixels with alpha >= 0.5
P5_MIN = 0.3  # 5th-percentile depth, times D_a
MEDIAN_MIN = 0.5  # median depth, times D_a
SEP_MIN = 0.25  # distance to every view accepted this round, times target * D_a


def look_at_w2c(pos, target, up):
    """w2c of a camera at `pos` looking at `target`, no roll (x = z cross up, y = z cross x; runs/make/owner_tools/couch_compare.py)."""
    pos = np.asarray(pos, float)
    z = np.asarray(target, float) - pos
    z /= np.linalg.norm(z)
    x = np.cross(z, np.asarray(up, float))
    nx = np.linalg.norm(x)
    if nx < 1e-9:
        raise ValueError("view direction parallel to up")
    x /= nx
    y = np.cross(z, x)
    c2w = np.eye(4)
    c2w[:3, 0], c2w[:3, 1], c2w[:3, 2], c2w[:3, 3] = x, y, z, pos
    w2c = np.eye(4)
    w2c[:3, :3] = c2w[:3, :3].T
    w2c[:3, 3] = -c2w[:3, :3].T @ pos
    return w2c


def scale_K(K, sx, sy):
    K = np.array(K, float, copy=True)
    K[0, :] *= sx
    K[1, :] *= sy
    return K


def kappa_ok(k, target):
    eps = 1e-9 * target  # both ends inclusive despite float rounding (0.75 * 0.1 = 0.07500000000000001)
    return KAPPA_LO * target - eps <= k <= KAPPA_HI * target + eps


def free_space_ok(depth, alpha, d_anchor):
    """(2): alpha >= 0.5 on >= 60 % of pixels; over those pixels 5th-percentile depth >= 0.3 D_a and median >= 0.5 D_a."""
    depth = np.asarray(depth, float)
    sel = np.asarray(alpha, float) >= ALPHA_MIN
    if sel.mean() < MIN_OPAQUE:
        return False
    d = depth[sel]
    if not np.isfinite(d).all():
        return False
    return bool(np.percentile(d, 5) >= P5_MIN * d_anchor and np.median(d) >= MEDIAN_MIN * d_anchor)


def place_round(k, target, names, c2w, K, depths, up, depth_fn, W=1024, H=576, *, K_size=None, parent_model=None,
                max_views=None):
    """The cams.json document of round k (section 5 layout).

    names / c2w / K / depths: the parent's TRAINING cameras in train_names order (depths = cam_depth.json D_i).
    K is given at K_size = (w, h) (default (W, H)) and is scaled per axis to W x H for the view and to 256 x 144 for the
    free-space check. max_views (smoke target only) stops after that many accepted views. Beyond the section 5 keys the
    document carries `rejects` = {kappa, near, depth}: candidate directions refused by each check (first failing check,
    tested in the order kappa, near, depth so the depth render runs only for candidates that can still pass).
    """
    k = int(k)
    if k < 1:
        raise ValueError("round k starts at 1")
    target = float(target)
    if not (target > 0 and math.isfinite(target)):
        raise ValueError("kappa target must be a positive number")
    names = list(names)
    c2w = np.asarray(c2w, float)
    K = np.asarray(K, float)
    depths = np.asarray(depths, float).reshape(-1)
    n = len(names)
    if c2w.shape != (n, 4, 4) or K.shape != (n, 3, 3) or depths.shape != (n,):
        raise ValueError(f"names {n}, c2w {c2w.shape}, K {K.shape}, depths {depths.shape} disagree")
    if len(set(names)) != n:
        raise ValueError("duplicate camera names")
    up = np.asarray(up, float).reshape(3)
    up = up / np.linalg.norm(up)
    kw, kh = (W, H) if K_size is None else K_size
    centres = c2w[:, :3, 3]

    views, accepted_pos = [], []
    tried = skipped = 0
    rejects = {"kappa": 0, "near": 0, "depth": 0}
    for a in range(k - 1, n, ANCHOR_STEP):
        if max_views is not None and len(views) >= max_views:
            break
        tried += 1
        d_a = float(depths[a])
        if not (math.isfinite(d_a) and d_a > 0):
            skipped += 1
            continue
        c_a = centres[a]
        right, down, fwd = c2w[a, :3, 0], c2w[a, :3, 1], c2w[a, :3, 2]
        p = c_a + d_a * fwd
        start = float(np.random.default_rng(1000 * k + a).uniform(0.0, 2.0 * math.pi))
        K_view = scale_K(K[a], W / kw, H / kh)
        K_depth = scale_K(K[a], DEPTH_W / kw, DEPTH_H / kh)
        hit = None
        for j in range(N_DIRS):
            ang = start + j * (2.0 * math.pi / N_DIRS)
            u = math.cos(ang) * right + math.sin(ang) * down
            pos = c_a + target * d_a * u
            kp = kappa(pos, centres, depths)
            if not kappa_ok(kp, target):
                rejects["kappa"] += 1
                continue
            if any(np.linalg.norm(pos - q) < SEP_MIN * target * d_a for q in accepted_pos):
                rejects["near"] += 1
                continue
            w2c = look_at_w2c(pos, p, up)
            depth, alpha = depth_fn(K_depth, w2c, DEPTH_W, DEPTH_H)
            if not free_space_ok(depth, alpha, d_a):
                rejects["depth"] += 1
                continue
            hit = (pos, w2c, kp, math.degrees(ang) % 360.0)
            break
        if hit is None:
            skipped += 1
            continue
        pos, w2c, kp, deg = hit
        view_name = f"r{k}_{len(views):05d}"
        views.append({"name": view_name, "anchor": names[a], "w2c": w2c.tolist(), "K": K_view.tolist(), "kappa_proxy": kp,
                      "dir_deg": deg, "file": f"render/{view_name}.png"})
        accepted_pos.append(pos)
    return {"version": 1, "round": k, "kappa_target": target, "W": int(W), "H": int(H), "parent_model": parent_model,
            "anchors_tried": tried, "anchors_skipped": skipped, "rejects": rejects, "views": views}
