"""Reliable View Volume, RVV v1 (docs/RVV_PREREG.md; the approved definition is PLAN.md "RVV v1").

One tracked number for "how far from the filmed path does the reconstruction stay true":

1. Every held-out view gets a pose-and-geometry descriptor, kappa = median over its OBSERVED rays of
   (distance from the view's camera to the nearest training camera that SEES the ray's surface point) / (ray length).
   Visibility is exactly `refgeom.observed_and_novelty` (1 %, >= 2 frames); rays are every 6th pixel against full-size
   training depth. The same function describes real held-out views and virtual views.
2. A view passes tier D (0 / 3 / 6 dB) when its masked PSNR >= Q10 - D and its masked LPIPS <= L90 * 10^(D/10), with
   Q10 / L90 taken once from the STOCK arm's on-path views (limits.json, frozen). It counts only with observed_share >= 0.5.
3. Pass rates per kappa bin (edges 0.0125 * 2^k), the walk ends at the first bin without data (>= 20 views from >= 3
   time blocks), isotonic non-increasing fit, frontier kappa* = where the fit crosses p (log-linear between bin medians,
   0 if the first bin is below p, never beyond the last tested median).
4. Volume: positions in shells of distance to the nearest training camera (union-of-balls Monte-Carlo), each with 12
   headings from the capture's own rotations; a position-heading counts when the position is free space, the virtual
   view's observed share is >= 0.5 and its kappa <= kappa*. RVV = mean over folds of V(kappa*).

Monotone by construction: a pass can only raise a bin's rate, isotonic regression is order preserving, the frontier is
non-decreasing in every fitted value and V is non-decreasing in kappa. Inventing, blanking or refusing pixels can only
lower masked scores, so it can never raise RVV.

All numbers here describe ONE room (the owner's): they are descriptive, never a general claim.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import warnings
from pathlib import Path
from typing import NamedTuple

import numpy as np
import torch
from scipy.optimize import isotonic_regression
from scipy.spatial import cKDTree

from afterframe.eval.nulls import nearest_order

VERSION = "rvv-v1.0"

# ---- constants (PLAN.md "RVV v1"; test_constants_equal_the_approved_plan pins them) ----
KAPPA_EDGES = (0.0125, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8)   # bin k = [edge k-1, edge k); bin 0 = [0, 0.0125); >= 0.8 = overflow
MIN_BIN_VIEWS = 20
MIN_BIN_BLOCKS = 3
COVERAGE_MIN = 0.5            # a view (real or virtual) counts only with observed share >= 0.5; unknown pixels count against
TOL = 0.01                    # refgeom visibility tolerance
MIN_VIEWS = 2                 # refgeom: observed = seen by >= 2 training frames
RAY_STEP = 6                  # every 6th pixel (offset 3) of the view, against full-size training depth
TIERS_DB = (0.0, 3.0, 6.0)
HEADLINE_TIER_DB = 3.0
P_LEVELS = (0.5, 0.8, 0.9)
HEADLINE_P = 0.8
ANCHOR_Q = 0.10               # Q10 PSNR / L90 LPIPS of the baseline's on-path views
FREE_MIN_FRAMES = 2
FREE_MARGIN = 0.01
N_HEADINGS = 12
SHELL_RATIO = 1.5
SHELL_POSITIONS = 100
SAMPLER_SEEDS = (0, 1)
SHELL_RMAX_DEPTH_Q = 0.95     # outermost shell edge: first radius >= the 95th percentile of training depth (truncation, see PREREG)
N_PROPOSALS = 200_000         # Monte-Carlo proposals per shell for the union-of-balls volume
BLOCK_S = 3.0
BLOCK_SENS_S = (2.0, 4.0)
N_BOOT = 2000
BOOT_SEED = 0
CI_LEVEL = 0.95
VAL_PRECISION_MIN = 0.7
VAL_STRATUM_MIN = 0.5
VAL_STRATUM_N = 20
LARGER_SEED_SIGMAS = 2.0
LARGER_ONPATH_DROP = 0.05
BASELINE_ARM = "stock"
HEADLINE_VARIANT = "colour"
VARIANTS = ("colour", "raw")
MOTIONS = ("forward", "side", "back")
MOTION_COS = 0.5              # |cos| of the step to the nearest-order frame against the view axis: >= 0.5 forward/back, else side
LABEL = "one room: descriptive"
GENERATED_LABEL = "plausible, unverified"   # an arm whose score rows carry generated=True; never the faithful figure

f64 = torch.float64


def _valid(d):
    return torch.isfinite(d) & (d > 0)


def _t(x, dev, dtype):
    return (x if torch.is_tensor(x) else torch.as_tensor(np.asarray(x))).to(dev, dtype)


def _np(x):
    return x.detach().cpu().numpy() if torch.is_tensor(x) else np.asarray(x)


# =============================================================== descriptor ===============================================
class ViewGeom(NamedTuple):
    observed: torch.Tensor      # (h,w) bool, identical to refgeom.observed_and_novelty on the same rays
    n_views: torch.Tensor       # (h,w) int16
    novelty_deg: torch.Tensor   # (h,w) float32, NaN where not observed
    unknown: torch.Tensor       # (h,w) bool: no valid view depth
    d_near: torch.Tensor        # (h,w) float64: distance view camera -> nearest SEEING training camera; NaN where not observed
    ray_len: torch.Tensor       # (h,w) float64: distance view camera -> surface point; NaN where unknown


def subgrid(depth, K, step):
    """Every `step`-th pixel from offset step//2, and the intrinsics whose pixel centres are exactly those rays."""
    off = step // 2
    d = depth[off::step, off::step]
    Ks = np.array(K, dtype=np.float64, copy=True)
    Ks[0, 0], Ks[1, 1] = Ks[0, 0] / step, Ks[1, 1] / step
    Ks[0, 2] = (Ks[0, 2] - off - 0.5) / step + 0.5
    Ks[1, 2] = (Ks[1, 2] - off - 0.5) / step + 0.5
    return d, Ks


def _prep_frames(train_Ks, train_w2cs, train_depths, dev):
    out = []
    for n in range(len(train_w2cs)):
        d = _t(train_depths[n], dev, torch.float32)
        Kn = _t(train_Ks[n], dev, f64)
        Tn = _t(train_w2cs[n], dev, f64)
        Rn, tn = Tn[:3, :3], Tn[:3, 3]
        out.append((d, d.shape[0], d.shape[1], Kn, Rn, tn, -(Rn.T @ tn)))
    return out


def _rays(K, w2c, depth, step, dev):
    """World points of the valid rays of a view (every step-th pixel, full-image pixel coordinates, refgeom arithmetic)."""
    td = _t(depth, dev, torch.float32)
    off = step // 2
    td = td[off::step, off::step]
    hs, ws = td.shape
    Kt, T = _t(K, dev, f64), _t(w2c, dev, f64)
    valid = _valid(td).reshape(-1)
    ii, jj = torch.meshgrid(torch.arange(hs, device=dev), torch.arange(ws, device=dev), indexing="ij")
    ii, jj = ii.reshape(-1)[valid], jj.reshape(-1)[valid]
    if step != 1:
        ii, jj = off + step * ii, off + step * jj
    z = td.reshape(-1)[valid].to(f64)
    x = (jj.to(f64) + 0.5 - Kt[0, 2]) / Kt[0, 0] * z
    y = (ii.to(f64) + 0.5 - Kt[1, 2]) / Kt[1, 1] * z
    Xc = torch.stack([x, y, z], 1)
    R, t = T[:3, :3], T[:3, 3]
    Xw = (Xc - t) @ R
    c = -(R.T @ t)
    return Xw, c, valid, (hs, ws)


def _see(Xw, cv, frames, tol, want_angle):
    """Per point: number of training frames that SEE it (refgeom rule), smallest novelty angle, nearest seeing camera."""
    dev, P = Xw.device, Xw.shape[0]
    nviews = torch.zeros(P, dtype=torch.int16, device=dev)
    best = torch.full((P,), float("inf"), dtype=torch.float32, device=dev)
    dnear = torch.full((P,), float("inf"), dtype=f64, device=dev)
    a = cv - Xw
    for d, h, w, Kn, Rn, tn, b in frames:
        pc = Xw @ Rn.T + tn
        zc = pc[:, 2]
        front = zc > 1e-9
        zs = torch.where(front, zc, torch.ones_like(zc))
        u = Kn[0, 0] * pc[:, 0] / zs + Kn[0, 2]
        v = Kn[1, 1] * pc[:, 1] / zs + Kn[1, 2]
        inside = front & (u >= 0) & (u < w) & (v >= 0) & (v < h)
        ui = u.floor().clamp(0, w - 1).long()
        vi = v.floor().clamp(0, h - 1).long()
        dv = d[vi, ui].to(f64)
        sees = inside & _valid(dv) & ((zc - dv).abs() <= tol * dv)
        if not sees.any():
            continue
        nviews += sees.to(torch.int16)
        if want_angle:
            bv = b[None] - Xw
            ang = torch.rad2deg(torch.atan2(torch.cross(a, bv, dim=1).norm(dim=1), (a * bv).sum(1)))
            best = torch.minimum(best, torch.where(sees, ang.to(torch.float32), torch.full_like(best, float("inf"))))
        dist = (b[None] - cv).norm(dim=1)
        dnear = torch.where(sees, torch.minimum(dnear, dist), dnear)
    return nviews, best, dnear


def view_geometry(test_K, test_w2c, test_depth, train_Ks, train_w2cs, train_depths, tol: float = TOL,
                  min_views: int = MIN_VIEWS, step: int = 1, device=None) -> ViewGeom:
    """refgeom's observed mask / view count / novelty on every step-th pixel, plus the nearest SEEING camera per ray."""
    dev = torch.device(device) if device is not None else torch.device("cpu")
    Xw, c, valid, (hs, ws) = _rays(test_K, test_w2c, test_depth, step, dev)
    frames = _prep_frames(train_Ks, train_w2cs, train_depths, dev)
    cv = c[None].expand(Xw.shape[0], 3)
    nv, best, dn = _see(Xw, cv, frames, tol, True)
    obs_p = nv >= min_views
    idx = valid.nonzero().squeeze(1)
    n = hs * ws
    n_views = torch.zeros(n, dtype=torch.int16, device=dev)
    n_views[idx] = nv
    observed = torch.zeros(n, dtype=torch.bool, device=dev)
    observed[idx] = obs_p
    nov = torch.full((n,), float("nan"), dtype=torch.float32, device=dev)
    nov[idx[obs_p]] = best[obs_p]
    d_near = torch.full((n,), float("nan"), dtype=f64, device=dev)
    d_near[idx[obs_p]] = dn[obs_p]
    ray = torch.full((n,), float("nan"), dtype=f64, device=dev)
    ray[idx] = (c[None] - Xw).norm(dim=1)
    sh = (hs, ws)
    return ViewGeom(observed.reshape(sh), n_views.reshape(sh), nov.reshape(sh), (~valid).reshape(sh), d_near.reshape(sh),
                    ray.reshape(sh))


def scene_extent(c2w) -> float:
    c = np.asarray(c2w, dtype=np.float64)[:, :3, 3]
    return float(np.linalg.norm(c - c.mean(0), axis=1).max())


def motion_classes(tests_w2c, c2w, ext):
    """(distance to the nearest training centre, class 0 forward / 1 side / 2 back, nearest-order frame j).
    The class is the step from the view to frame j (nulls.nearest_order, k=1) in the view's camera frame: frame j ahead of
    the view (the view stepped back) = back, behind it = forward, else side."""
    tests = np.asarray(tests_w2c, dtype=np.float64).reshape(-1, 4, 4)
    c2w = np.asarray(c2w, dtype=np.float64)
    cs = c2w[:, :3, 3]
    d_nn, cls, js = np.zeros(len(tests)), np.zeros(len(tests), int), np.zeros(len(tests), int)
    for b, T in enumerate(tests):
        j = int(nearest_order(c2w, T, ext, k=1)[0][0])
        cv = -(T[:3, :3].T @ T[:3, 3])
        d_nn[b] = np.linalg.norm(cs - cv, axis=1).min()
        disp = T[:3, :3] @ (cs[j] - cv)
        nd = np.linalg.norm(disp)
        cz = disp[2] / nd if nd > 0 else 0.0
        cls[b] = 2 if cz >= MOTION_COS else (0 if cz <= -MOTION_COS else 1)
        js[b] = j
    return d_nn, cls, js


def view_descriptor(vg: ViewGeom, test_w2c, train_c2w, extent=None) -> dict:
    obs = _np(vg.observed).astype(bool)
    kap = (_np(vg.d_near) / _np(vg.ray_len))[obs]
    nov = _np(vg.novelty_deg).astype(np.float64)[obs]
    ext = float(extent) if extent is not None else scene_extent(train_c2w)
    d_nn, cls, j = motion_classes(np.asarray(test_w2c)[None], train_c2w, ext)
    return {"kappa": float(np.median(kap)) if kap.size else None,
            "theta_deg": float(np.median(nov)) if nov.size else None,
            "cover": float(obs.mean()), "unknown_share": float(_np(vg.unknown).mean()),
            "d_nn": float(d_nn[0]), "motion": MOTIONS[int(cls[0])], "nearest_frame": int(j[0]),
            "ray_med": float(np.median(_np(vg.ray_len)[obs])) if obs.any() else None, "n_rays": int(obs.sum())}


# =============================================================== free space and paths =====================================
def free_count(points, Ks, w2cs, depths, margin: float = FREE_MARGIN):
    """Number of frames that have each point in view, strictly in front of the camera and in front of their depth
    (z <= d * (1 - margin), the edge counts); unknown depth never counts."""
    P = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    cnt = np.zeros(len(P), dtype=np.int64)
    for Kn, Tn, d in zip(Ks, w2cs, depths):
        Kn, Tn, d = np.asarray(Kn, np.float64), np.asarray(Tn, np.float64), _np(d).astype(np.float64)
        h, w = d.shape
        pc = P @ Tn[:3, :3].T + Tn[:3, 3]
        z = pc[:, 2]
        front = z > 1e-9
        zs = np.where(front, z, 1.0)
        u = Kn[0, 0] * pc[:, 0] / zs + Kn[0, 2]
        v = Kn[1, 1] * pc[:, 1] / zs + Kn[1, 2]
        inside = front & (u >= 0) & (u < w) & (v >= 0) & (v < h)
        ui = np.clip(np.floor(np.where(inside, u, 0)), 0, w - 1).astype(int)
        vi = np.clip(np.floor(np.where(inside, v, 0)), 0, h - 1).astype(int)
        dv = d[vi, ui]
        with np.errstate(invalid="ignore"):
            ok = inside & np.isfinite(dv) & (dv > 0) & (z <= dv * (1 - margin))
        cnt += ok
    return cnt


def path_stats(centres, clip=None) -> dict:
    """Filmed path length (sum of steps between consecutive frames of the same clip) and the median such step."""
    c = np.asarray(centres, dtype=np.float64)
    cl = np.zeros(len(c), int) if clip is None else np.asarray(clip)
    if len(c) < 2:
        return {"length": 0.0, "frame_step": 0.0}
    steps = np.linalg.norm(np.diff(c, axis=0), axis=1)
    same = cl[1:] == cl[:-1]
    return {"length": float(steps[same].sum()), "frame_step": float(np.median(steps[same])) if same.any() else 0.0}


def near_polyline(points, centres, clip, radius, chunk: int = 4096):
    """True where a point lies within `radius` of the filmed polyline (segments inside one clip only; jumps excluded)."""
    P = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    c = np.asarray(centres, dtype=np.float64)
    cl = np.zeros(len(c), int) if clip is None else np.asarray(clip)
    same = np.flatnonzero(cl[1:] == cl[:-1])
    A, B = c[same], c[same + 1]
    lone = [i for i in range(len(c)) if (i == 0 or cl[i - 1] != cl[i]) and (i == len(c) - 1 or cl[i + 1] != cl[i])]
    A, B = np.concatenate([A, c[lone]]), np.concatenate([B, c[lone]])
    AB = B - A
    L2 = np.maximum((AB ** 2).sum(1), 1e-300)
    out = np.zeros(len(P), bool)
    for s in range(0, len(P), chunk):
        p = P[s:s + chunk]
        t = np.clip(((p[:, None] - A[None]) * AB[None]).sum(2) / L2[None], 0, 1)
        d = np.linalg.norm(p[:, None] - (A[None] + t[..., None] * AB[None]), axis=2)
        out[s:s + chunk] = d.min(1) <= radius
    return out


# =============================================================== shells and volume ========================================
def shell_radii(r0, r_max):
    out = [0.0, float(r0)]
    while out[-1] < r_max:
        out.append(out[-1] * SHELL_RATIO)
    return np.array(out)


def _ball_proposals(centres, r, n, rng):
    src = rng.integers(0, len(centres), n)
    d = rng.standard_normal((n, 3))
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    return centres[src] + d * (r * rng.random(n) ** (1 / 3))[:, None]


def shell_samples(centres, radii, n_per_shell, rng, n_proposals: int = N_PROPOSALS):
    """Volumes of the shells {x : radii[s] <= dist(x, nearest centre) < radii[s+1]} and n_per_shell positions uniform in each.
    Union-of-balls Monte-Carlo: x uniform in a random centre's ball of radius b, weight 1/m(x) (m = balls holding x), so
    Vol = N * vball(b) * E[1{dn >= a} / m]; positions are proposals accepted with probability 1/m inside the shell."""
    c = np.asarray(centres, dtype=np.float64).reshape(-1, 3)
    tree = cKDTree(c)
    vols, pos, sid = [], [], []
    for s in range(len(radii) - 1):
        a, b = float(radii[s]), float(radii[s + 1])
        vball = 4.0 / 3.0 * math.pi * b ** 3
        x = _ball_proposals(c, b, n_proposals, rng)
        dn, _ = tree.query(x)
        m = np.maximum(tree.query_ball_point(x, b, return_length=True), 1)
        vols.append(len(c) * vball * float(np.mean((dn >= a) / m)))
        got, n_got = [], 0
        while True:
            keep = (dn >= a) & (dn <= b) & (rng.random(len(x)) < 1.0 / m)
            got.append(x[keep])
            n_got += int(keep.sum())
            if n_got >= n_per_shell:
                break
            x = _ball_proposals(c, b, n_proposals, rng)
            dn, _ = tree.query(x)
            m = np.maximum(tree.query_ball_point(x, b, return_length=True), 1)
        pos.append(np.concatenate(got)[:n_per_shell])
        sid.append(np.full(n_per_shell, s))
    return np.array(vols), np.concatenate(pos), np.concatenate(sid)


def heading_indices(n, k: int = N_HEADINGS):
    return np.floor((np.arange(k) + 0.5) * n / k).astype(int)


def geometry_pass(train_Ks, train_w2cs, train_depths, view_size, depth_fn, radii=None, n_per_shell: int = SHELL_POSITIONS,
                  headings=None, view_K=None, free_fn=None, seed: int = 0, n_proposals: int = N_PROPOSALS, clip=None,
                  step: int = RAY_STEP, tol: float = TOL, min_views: int = MIN_VIEWS, device=None,
                  chunk_rays: int = 2_000_000, extent=None, train_names=None) -> dict:
    """Method-independent volume geometry of one fold: shell volumes, positions, free space, and per position-heading the
    virtual view's observed share, kappa and motion class. depth_fn(K, w2c, W, H) -> (H, W) z-depth of the reference
    geometry (NaN / <= 0 = unknown); view_size = (W, H)."""
    dev = torch.device(device) if device is not None else torch.device("cpu")
    w2cs = np.asarray(train_w2cs, dtype=np.float64)
    c2w = np.linalg.inv(w2cs)
    centres = c2w[:, :3, 3]
    cl = np.zeros(len(w2cs), int) if clip is None else np.asarray(clip)
    st = path_stats(centres, cl)
    vals = np.concatenate([x[np.isfinite(x) & (x > 0)] for x in (_np(d).astype(np.float64).ravel() for d in train_depths)])
    depth_med = float(np.median(vals))
    if radii is None:
        radii = shell_radii(st["frame_step"], float(np.quantile(vals, SHELL_RMAX_DEPTH_Q)))
    rng = np.random.default_rng(seed)
    vol, pos, sid = shell_samples(centres, radii, n_per_shell, rng, n_proposals)
    if free_fn is not None:
        free = np.asarray(free_fn(pos), bool)
    else:
        free = (free_count(pos, train_Ks, w2cs, train_depths) >= FREE_MIN_FRAMES) | near_polyline(pos, centres, cl, st["frame_step"])
    Hd = np.asarray(headings if headings is not None else w2cs[heading_indices(len(w2cs)), :3, :3], dtype=np.float64)
    W, Hh = int(view_size[0]), int(view_size[1])
    Kv = np.asarray(view_K if view_K is not None else train_Ks[0], dtype=np.float64)
    ext = float(extent) if extent is not None else scene_extent(c2w)
    P, nh = len(pos), len(Hd)
    vw2c = np.zeros((P, nh, 4, 4))
    vw2c[..., :3, :3] = Hd[None]
    vw2c[..., :3, 3] = -np.einsum("hij,pj->phi", Hd, pos)
    vw2c[..., 3, 3] = 1.0
    _, cls, _ = motion_classes(vw2c.reshape(-1, 4, 4), c2w, ext)
    share = np.zeros((P, nh))
    kap = np.full((P, nh), np.nan)
    frames = _prep_frames(train_Ks, w2cs, train_depths, dev)
    batch, n_rays = [], 0

    def flush():
        if not batch:
            return
        Xw = torch.cat([b[2] for b in batch])
        cv = torch.cat([b[3][None].expand(len(b[2]), 3) for b in batch])
        nv, _, dn = _see(Xw, cv, frames, tol, False)
        rl = (cv - Xw).norm(dim=1)
        ratio, ok = _np(dn / rl), _np(nv >= min_views)
        s = 0
        for i, h, X, _, n_all in batch:
            o = ok[s:s + len(X)]
            share[i, h] = o.sum() / n_all
            if o.any():
                kap[i, h] = float(np.median(ratio[s:s + len(X)][o]))
            s += len(X)
        batch.clear()

    for i in np.flatnonzero(free):
        for h in range(nh):
            dep = depth_fn(Kv, vw2c[i, h], W, Hh)
            Xw, c, valid, (hs, ws) = _rays(Kv, vw2c[i, h], dep, step, dev)
            batch.append((i, h, Xw, c, hs * ws))
            n_rays += len(Xw)
            if n_rays >= chunk_rays:
                flush()
                n_rays = 0
    flush()
    good = free[:, None] & (share >= COVERAGE_MIN)
    out = {"shell_vol": vol, "radii": np.asarray(radii, dtype=np.float64), "pos": pos, "pos_shell": sid, "pos_free": free,
           "ph_share": share, "ph_kappa": kap, "ph_motion": cls.reshape(P, nh),
           "coverage": float(good.sum() / max(int(free.sum()) * nh, 1)), "path_len": st["length"], "depth_med": depth_med,
           "frame_step": st["frame_step"], "seed": int(seed), "view_size": np.array([W, Hh]), "step": int(step)}
    if train_names is not None:
        out["train_names"] = np.array([str(x) for x in train_names])
    return out


def _counted(geom, kappa):
    pk = np.asarray(geom["ph_kappa"], dtype=np.float64)
    if isinstance(kappa, dict):
        kt = np.array([float(kappa.get(m, 0.0) or 0.0) for m in MOTIONS])[np.asarray(geom["ph_motion"], int)]
    else:
        kt = np.full(pk.shape, float(kappa))
    with np.errstate(invalid="ignore"):
        return (np.asarray(geom["pos_free"], bool)[:, None] & (np.asarray(geom["ph_share"]) >= COVERAGE_MIN)
                & (kt > 0) & (pk <= kt))


def _shell_sum(geom, ok):
    sid = np.asarray(geom["pos_shell"], int)
    v = 0.0
    for s, vol in enumerate(np.asarray(geom["shell_vol"], dtype=np.float64)):
        sel = sid == s
        if sel.any():
            v += float(vol) * float(ok[sel].mean())
    return float(v)


def volume_at(geom, kappa) -> float:
    """V(kappa): sum over shells of shell volume x share of (position, heading) pairs in that shell that are free, have an
    observed share >= 0.5 and kappa <= the frontier (a float, or a dict motion class -> frontier). A list = sampler seeds,
    averaged."""
    if isinstance(geom, (list, tuple)):
        return float(np.mean([volume_at(g, kappa) for g in geom]))
    return _shell_sum(geom, _counted(geom, kappa))


def near_station_share(geom, kappa, stations, radius=None):
    """Share of V(kappa) whose positions lie within `radius` (default: the fold's median frame step) of a tested passing
    station (the camera centre of a real held-out view that passed). None when V(kappa) = 0."""
    gs = geom if isinstance(geom, (list, tuple)) else [geom]
    st = np.asarray(stations, dtype=np.float64).reshape(-1, 3)
    v, vn = [], []
    for g in gs:
        ok = _counted(g, kappa)
        r = float(g["frame_step"]) if radius is None else float(radius)
        near = (cKDTree(st).query(np.asarray(g["pos"], dtype=np.float64))[0] <= r) if len(st) else np.zeros(len(ok), bool)
        v.append(_shell_sum(g, ok))
        vn.append(_shell_sum(g, ok & near[:, None]))
    return float(np.mean(vn) / np.mean(v)) if np.mean(v) > 0 else None


def save_geometry(path, geom):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, **{k: np.asarray(v) for k, v in geom.items()})


def load_geometry(path) -> dict:
    with np.load(path, allow_pickle=False) as z:
        return {k: (z[k].item() if z[k].ndim == 0 else z[k]) for k in z.files}


# =============================================================== limits and pass ==========================================
def tier_limits(anch, tier):
    return (anch["q10_psnr"] - tier, anch["l90_lpips"] * 10 ** (tier / 10))


def passes(psnr, lpips, anch, tier):
    lo, hi = tier_limits(anch, tier)
    p, q = np.asarray(psnr, dtype=np.float64), np.asarray(lpips, dtype=np.float64)
    if np.isnan(p).any() or np.isnan(q).any():
        raise ValueError("a counted view has a NaN score: it can neither pass nor be dropped silently")
    ok = (p >= lo) & (q <= hi)
    return bool(ok) if ok.ndim == 0 else ok


def limits_from_baseline(rows, arm: str = BASELINE_ARM, q: float = ANCHOR_Q) -> dict:
    """Q10 PSNR / L90 LPIPS of the baseline arm's on-path views (observed share >= 0.5, seed 0), pooled over folds."""
    sel = [r for r in rows if r["arm"] == arm and r["view_type"] == "on" and r["observed_share"] >= COVERAGE_MIN
           and int(r.get("seed", 0)) == 0]
    if len(sel) < MIN_BIN_VIEWS:
        raise ValueError(f"only {len(sel)} counted on-path views of arm {arm!r}: need >= {MIN_BIN_VIEWS}")
    out = {"arm": arm, "n_views": len(sel), "q": q, "folds": sorted({str(r["fold"]) for r in sel}), "version": VERSION}
    for var in VARIANTS:
        ps = np.array([r[f"psnr_{var}"] for r in sel], dtype=np.float64)
        ls = np.array([r[f"lpips_{var}"] for r in sel], dtype=np.float64)
        if np.isnan(ps).any() or np.isnan(ls).any():
            raise ValueError(f"NaN {var} score among the baseline's on-path views")
        out[var] = {"q10_psnr": float(np.percentile(ps, 100 * q)), "l90_lpips": float(np.percentile(ls, 100 * (1 - q)))}
    return out


# =============================================================== curve and frontier =======================================
def _bin_index(kappa, edges=KAPPA_EDGES):
    k = np.asarray(kappa, dtype=np.float64).reshape(-1)
    out = np.full(len(k), -1, int)
    fin = np.isfinite(k)
    out[fin] = np.searchsorted(np.asarray(edges, dtype=np.float64), k[fin], side="right")
    out[out >= len(edges)] = -2                                   # overflow: listed by census, never in the curve
    return out


def _rows_from_counts(N, NP, B, med, edges=KAPPA_EDGES):
    rows, walk = [], True
    lo = (0.0,) + tuple(edges[:-1])
    for b in range(len(edges)):
        n = float(N[b])
        data = bool(n >= MIN_BIN_VIEWS and float(B[b]) >= MIN_BIN_BLOCKS and med[b] is not None)
        walk = walk and data
        rows.append({"bin": b, "lo": lo[b], "hi": edges[b], "n": int(round(n)), "n_pass": int(round(float(NP[b]))),
                     "pass": float(NP[b]) / n if n > 0 else None, "blocks": int(round(float(B[b]))), "data": data,
                     "tested": walk, "kappa_med": med[b]})
    return rows


def _medians(k, binx, nb):
    return [float(np.median(k[binx == b])) if (binx == b).any() else None for b in range(nb)]


def reliability_table(kappa, passed, blocks, edges=KAPPA_EDGES):
    k = np.asarray(kappa, dtype=np.float64).reshape(-1)
    ps = np.asarray(passed, bool).reshape(-1)
    bl = np.asarray(blocks).reshape(-1)
    binx = _bin_index(k, edges)
    nb = len(edges)
    N = [int((binx == b).sum()) for b in range(nb)]
    NP = [int(ps[binx == b].sum()) for b in range(nb)]
    B = [len(np.unique(bl[binx == b])) for b in range(nb)]
    return _rows_from_counts(N, NP, B, _medians(k, binx, nb), edges)


def monotone(rows):
    out = [dict(r, iso=None) for r in rows]
    idx = [i for i, r in enumerate(out) if r.get("tested")]
    if idx:
        y = np.array([out[i]["pass"] for i in idx], dtype=np.float64)
        w = np.array([out[i]["n"] for i in idx], dtype=np.float64)
        fit = isotonic_regression(y, weights=w, increasing=False).x
        for i, v in zip(idx, fit):
            out[i]["iso"] = float(v)
    return out


def frontier(rows, p) -> float:
    t = [r for r in rows if r.get("tested") and r.get("iso") is not None]
    if not t or t[0]["iso"] < p:
        return 0.0
    last = max(i for i, r in enumerate(t) if r["iso"] >= p)
    if last == len(t) - 1:
        return float(t[last]["kappa_med"])
    a, b = t[last], t[last + 1]
    f = (a["iso"] - p) / (a["iso"] - b["iso"])
    if f == 0:
        return float(a["kappa_med"])
    la, lb = math.log(a["kappa_med"]), math.log(b["kappa_med"])
    return float(math.exp(la + f * (lb - la)))


def _geo_meta(g):
    g = g[0] if isinstance(g, (list, tuple)) else g
    return float(g["path_len"]), float(g["depth_med"]), float(g["frame_step"])


def _mean_volume(geoms, k):
    return float(np.mean([volume_at(geoms[f], k) for f in sorted(geoms)]))


def _rvv_out(ks, k_last, geoms):
    if geoms is None:
        return {"kappa_star": ks, "kappa_last": k_last, "rvv_units3": None, "ceiling_units3": None, "share_of_ceiling": None,
                "per_fold": None}
    folds = sorted(geoms)
    v = {f: volume_at(geoms[f], ks) for f in folds}
    c = {f: volume_at(geoms[f], k_last) for f in folds}
    rv, ce = _mean_volume(geoms, ks), _mean_volume(geoms, k_last)
    per = {}
    for f in folds:
        L, D, S = _geo_meta(geoms[f])
        r_eq = math.sqrt(v[f] / (math.pi * L)) if L > 0 else 0.0
        per[f] = {"v_units3": v[f], "ceiling_units3": c[f], "r_eq": r_eq, "r_eq_over_depth": r_eq / D if D > 0 else 0.0,
                  "r_eq_spacings": r_eq / S if S > 0 else 0.0}
    return {"kappa_star": ks, "kappa_last": k_last, "rvv_units3": rv, "ceiling_units3": ce,
            "share_of_ceiling": rv / ce if ce > 0 else 0.0, "per_fold": per}


def rvv(rows, geoms, p) -> dict:
    """kappa* at p, RVV = mean over folds of V(kappa*), the ceiling V(last tested median) and the reach forms per fold."""
    t = [r for r in rows if r.get("tested")]
    return _rvv_out(frontier(rows, p), float(t[-1]["kappa_med"]) if t else 0.0, geoms)


# =============================================================== uncertainty ==============================================
def block_ids(t, clip, fold, view_type, block_s: float = BLOCK_S):
    """Time blocks: within each stratum (fold x clip x view type), views sorted by timestamp, a new block starts when a view
    is >= block_s seconds after the current block's first view. Returns (block id, stratum id), both 0..n-1 contiguous."""
    tt = np.asarray(t, dtype=np.float64).reshape(-1)
    keys = [f"{f}|{c}|{v}" for f, c, v in zip(fold, clip, view_type)]
    _, sinv = np.unique(np.array(keys), return_inverse=True)
    block = np.zeros(len(tt), int)
    nxt = -1
    for s in range(int(sinv.max()) + 1 if len(tt) else 0):
        ii = np.flatnonzero(sinv == s)
        ii = ii[np.argsort(tt[ii], kind="stable")]
        start = None
        for i in ii:
            if start is None or tt[i] - start >= block_s - 1e-9:
                start, nxt = tt[i], nxt + 1
            block[i] = nxt
    return block, sinv


def _ci(x):
    lo, hi = np.percentile(np.asarray(x, dtype=np.float64), [50 * (1 - CI_LEVEL), 50 * (1 + CI_LEVEL)])
    return [float(lo), float(hi)]


def block_bootstrap(kappa, passed, block, stratum, geoms, p, n: int = N_BOOT, seed: int = BOOT_SEED, paired_with=None,
                    resample=None, edges=KAPPA_EDGES) -> dict:
    """Stratified block bootstrap: units (time blocks, or the ids in `resample`) are redrawn with replacement within each
    stratum; bin medians (the curve's knots) stay those of the full data; a bin's block count in a replicate is the number of
    drawn units with a view in it. Paired mode redraws both arms with the same units; diff = this arm - paired_with."""
    k = np.asarray(kappa, dtype=np.float64).reshape(-1)
    ps = np.asarray(passed, bool).reshape(-1)
    units = np.asarray(block if resample is None else resample).reshape(-1)
    binx = _bin_index(k, edges)
    inb = binx >= 0
    nb = len(edges)
    uid, uinv = np.unique(units, return_inverse=True)
    nu = len(uid)
    _, sinv = np.unique(np.asarray(stratum).reshape(-1), return_inverse=True)
    ust = np.zeros(nu, int)
    ust[uinv] = sinv
    C = np.zeros((nu, nb))
    np.add.at(C, (uinv[inb], binx[inb]), 1.0)

    def pm(x):
        M = np.zeros((nu, nb))
        np.add.at(M, (uinv[inb], binx[inb]), np.asarray(x, bool).reshape(-1)[inb].astype(float))
        return M
    arms = [ps] + ([np.asarray(paired_with, bool).reshape(-1)] if paired_with is not None else [])
    PM = [pm(a) for a in arms]
    Bm = (C > 0).astype(float)
    med = _medians(k, binx, nb)
    rng = np.random.default_rng(seed)
    Wt = np.zeros((n, nu))
    rr = np.arange(n)
    for s in range(int(ust.max()) + 1 if nu else 0):
        us = np.flatnonzero(ust == s)
        if len(us):
            draw = rng.integers(0, len(us), size=(n, len(us)))
            np.add.at(Wt, (np.repeat(rr, len(us)), us[draw].ravel()), 1.0)
    N, B = Wt @ C, Wt @ Bm
    full = [rvv(monotone(reliability_table(k, a, block, edges)), geoms, p) for a in arms]
    ks_r = np.zeros((len(arms), n))
    rv_r = np.zeros((len(arms), n))
    for a in range(len(arms)):
        NP = Wt @ PM[a]
        for r in range(n):
            ks = frontier(monotone(_rows_from_counts(N[r], NP[r], B[r], med, edges)), p)
            ks_r[a, r] = ks
            if geoms is not None:
                rv_r[a, r] = _mean_volume(geoms, ks)
    tot = N.sum(1)
    pr = (Wt @ PM[0]).sum(1) / np.where(tot > 0, tot, 1.0)
    n_in = int(inb.sum())
    out = {"kappa_star": full[0]["kappa_star"], "rvv": full[0]["rvv_units3"],
           "pass_rate": float(ps[inb].sum() / n_in) if n_in else None, "pass_rate_ci": _ci(pr),
           "kappa_star_ci": _ci(ks_r[0]), "rvv_ci": _ci(rv_r[0]) if geoms is not None else None,
           "n_boot": int(n), "seed": int(seed), "n_units": int(nu), "units": "block" if resample is None else "given"}
    if paired_with is not None:
        out["diff_kappa_star"] = full[0]["kappa_star"] - full[1]["kappa_star"]
        out["diff_kappa_star_ci"] = _ci(ks_r[0] - ks_r[1])
        if geoms is not None:
            out["diff_rvv"] = full[0]["rvv_units3"] - full[1]["rvv_units3"]
            out["diff_rvv_ci"] = _ci(rv_r[0] - rv_r[1])
        else:
            out["diff_rvv"], out["diff_rvv_ci"] = None, None
    return out


# =============================================================== validation and census ====================================
def _fit_kappa_star(kappa, passed, block, p):
    return frontier(monotone(reliability_table(kappa, passed, block)), p)


def validation_table(kappa, passed, block, fold, view_type, motion, p) -> dict:
    """Leave-one-fold-out: each fold's views are predicted reliable (kappa <= kappa*) from a curve fitted WITHOUT that fold's
    off-path views; precision of the prediction, pooled and per stratum (fold / view type / motion class)."""
    k = np.asarray(kappa, dtype=np.float64).reshape(-1)
    ps = np.asarray(passed, bool).reshape(-1)
    bl = np.asarray(block).reshape(-1)
    fo, vt, mo = (np.asarray([str(x) for x in a]) for a in (fold, view_type, motion))
    pred = np.zeros(len(k), bool)
    fold_ks = {}
    for f in sorted(set(fo)):
        fit = ~((fo == f) & (vt == "off"))
        ks = _fit_kappa_star(k[fit], ps[fit], bl[fit], p)
        fold_ks[f] = ks
        sel = fo == f
        with np.errstate(invalid="ignore"):
            pred[sel] = (ks > 0) & (k[sel] <= ks)

    def prec(m):
        npred = int((pred & m).sum())
        return {"n": int(m.sum()), "n_pred": npred, "n_pred_pass": int((pred & m & ps).sum()),
                "precision": float((pred & m & ps).sum() / npred) if npred else None}
    table = {"tp": int((pred & ps).sum()), "fp": int((pred & ~ps).sum()), "fn": int((~pred & ps).sum()),
             "tn": int((~pred & ~ps).sum())}
    pooled = prec(np.ones(len(k), bool))
    groups = {"fold": {f: prec(fo == f) for f in sorted(set(fo))},
              "view_type": {v: prec(vt == v) for v in sorted(set(vt))},
              "motion": {m: prec(mo == m) for m in MOTIONS if (mo == m).any()}}
    failing = []
    if pooled["n_pred"] == 0:
        status = "no claim"
    else:
        if pooled["precision"] < VAL_PRECISION_MIN:
            failing.append("pooled")
        for g, d in groups.items():
            for key, r in d.items():
                if r["n_pred"] >= VAL_STRATUM_N and r["precision"] < VAL_STRATUM_MIN:
                    failing.append(f"{g}:{key}")
        status = "validated" if not failing else "not validated"
    fallback = None
    if status == "not validated":
        fallback = {"kappa_star": {m: (_fit_kappa_star(k[mo == m], ps[mo == m], bl[mo == m], p) if (mo == m).any() else 0.0)
                                   for m in MOTIONS}}
    return {"p": p, "precision": pooled["precision"], "n_pred": pooled["n_pred"], "status": status, "failing": failing,
            "fallback": fallback, "table": table, "fold_kappa_star": fold_ks, "by_fold": groups["fold"],
            "by_view_type": groups["view_type"], "by_motion": groups["motion"]}


def census(kappa, block, edges=KAPPA_EDGES) -> dict:
    """Geometry-only: how many held-out views (and time blocks) each kappa bin holds. Gate: every bin up to the highest
    populated one has data."""
    k = np.asarray(kappa, dtype=np.float64).reshape(-1)
    rows = reliability_table(k, np.zeros(len(k), bool), block, edges)
    pops = [r["bin"] for r in rows if r["n"] > 0]
    hp = max(pops) if pops else None
    datas = [r["bin"] for r in rows if r["data"]]
    hd = max(datas) if datas else None
    no_data = [b for b in range(hp + 1) if not rows[b]["data"]] if hp is not None else []
    return {"gate_ok": bool(hp is not None and not no_data), "highest_populated": hp, "highest_with_data": hd,
            "first_bin_without_data": no_data[0] if no_data else None,
            "holes_below_data": [b for b in no_data if hd is not None and b < hd],
            "thin_tail": [b for b in no_data if hd is None or b > hd],
            "overflow": int((np.isfinite(k) & (k >= edges[-1])).sum()), "no_kappa": int((~np.isfinite(k)).sum()),
            "bins": [{x: r[x] for x in ("bin", "lo", "hi", "n", "blocks", "data", "kappa_med")} for r in rows]}


# =============================================================== the "RVV larger" rule and capture effort =================
def larger_rule(diff, ci, seed_noise, tier_diffs, onpath_cand, onpath_base, primary_verdict, sheet_agrees) -> dict:
    """PLAN.md "RVV larger": every condition must hold; a missing input fails its condition."""
    checks = [
        ("paired_ci_excludes_0", ci is not None and ci[0] > 0),
        ("gain_over_2x_seed_noise", diff is not None and seed_noise is not None and diff > LARGER_SEED_SIGMAS * seed_noise),
        ("same_sign_all_tiers", tier_diffs is not None and len(tier_diffs) == len(TIERS_DB)
         and all(x is not None and x > 0 for x in tier_diffs.values())),
        ("onpath_drop_le_0.05", onpath_cand is not None and onpath_base is not None
         and onpath_base - onpath_cand <= LARGER_ONPATH_DROP + 1e-9),
        ("primary_not_worse", primary_verdict is not None and str(primary_verdict).strip().upper() != "WORSE"),
        ("frontier_sheet_agrees", sheet_agrees is True),
    ]
    failed = [c for c, ok in checks if not ok]
    label = "RVV LARGER" if not failed else "RVV NOT LARGER"
    d = "n/a" if diff is None else f"{diff:+.4g}"
    c = "n/a" if ci is None else f"[{ci[0]:+.4g}, {ci[1]:+.4g}]"
    printed = f"{label}: paired difference {d} units^3, 95 % interval {c} ({LABEL})"
    if failed:
        printed += "; failed: " + ", ".join(failed)
    return {"label": label, "failed": failed, "printed": printed}


def capture_effort(frames, train_names, path_len, depth_med, rvv_units3) -> dict:
    by_file = {Path(f["file"]).name: f for f in frames["frames"]}
    src = sorted({int(by_file[Path(n).name]["source"]) for n in train_names})
    dur = {int(s["index"]): float(s["duration_s"]) for s in frames["sources"]}
    seconds = float(sum(dur[s] for s in src))
    photos = len(train_names)
    ok = rvv_units3 is not None
    return {"clips": src, "seconds": seconds, "photos": photos, "path_len": path_len,
            "path_len_depths": path_len / depth_med if depth_med else None,
            "rvv_per_minute": rvv_units3 / (seconds / 60) if ok and seconds > 0 else None,
            "rvv_per_100_photos": rvv_units3 / (photos / 100) if ok and photos > 0 else None}


# =============================================================== tables from score files ==================================
def load_descriptors(root) -> dict:
    out = {}
    for p in sorted((Path(root) / "geometry").glob("*/descriptors.json")):
        for d in json.loads(p.read_text()):
            out[(str(d.get("fold", p.parent.name)), str(d["view"]))] = d
    return out


def load_geoms(root) -> dict:
    out = {}
    for fdir in sorted((Path(root) / "geometry").iterdir()):
        files = sorted(fdir.glob("geometry_s*.npz"))
        if files:
            out[fdir.name] = [load_geometry(x) for x in files]
    return out


def view_table(rows, desc, arm) -> dict:
    sel = [r for r in rows if r["arm"] == arm]
    ds = [desc[(str(r["fold"]), str(r["view"]))] for r in sel]          # KeyError: a scored view without geometry
    kap = np.array([np.nan if d.get("kappa") is None else float(d["kappa"]) for d in ds], dtype=np.float64)
    vt = {"key": [(str(r["fold"]), str(r["view"])) for r in sel], "kappa": kap,
          "counted": np.array([r["observed_share"] >= COVERAGE_MIN for r in sel], bool) & np.isfinite(kap),
          "fold": np.array([str(r["fold"]) for r in sel]), "view_type": np.array([str(r["view_type"]) for r in sel]),
          "motion": np.array([str(d["motion"]) for d in ds]), "clip": np.array([str(d["clip"]) for d in ds]),
          "t": np.array([float(d["t"]) for d in ds], dtype=np.float64),
          "centre": np.array([d.get("centre", [np.nan] * 3) for d in ds], dtype=np.float64).reshape(-1, 3),
          "false_claim": np.array([r.get("false_claim_share", np.nan) for r in sel], dtype=np.float64),
          "generated": bool(any(r.get("generated", False) for r in sel))}
    for var in VARIANTS:
        vt[f"psnr_{var}"] = np.array([r[f"psnr_{var}"] for r in sel], dtype=np.float64)
        vt[f"lpips_{var}"] = np.array([r[f"lpips_{var}"] for r in sel], dtype=np.float64)
    vt["block"], vt["stratum"] = block_ids(vt["t"], vt["clip"], vt["fold"], vt["view_type"])
    return vt


def _sub(vt, m):
    return {k: ([x for x, keep in zip(v, m) if keep] if isinstance(v, list) else (v if isinstance(v, bool) else v[m]))
            for k, v in vt.items()}


def arm_report(vt, anchors, geoms, variant: str = HEADLINE_VARIANT, n_boot: int = N_BOOT, seed: int = BOOT_SEED) -> dict:
    c = vt["counted"]
    psnr, lp = vt[f"psnr_{variant}"][c], vt[f"lpips_{variant}"][c]
    tiers = {t: passes(psnr, lp, anchors, t) for t in TIERS_DB}             # ValueError on a NaN score, before anything else
    v = _sub(vt, c)
    grid, head_rows = {}, None
    for p in P_LEVELS:
        for t in TIERS_DB:
            rows = monotone(reliability_table(v["kappa"], tiers[t], v["block"]))
            r = rvv(rows, geoms, p)
            bs = block_bootstrap(v["kappa"], tiers[t], v["block"], v["stratum"], geoms, p, n=n_boot, seed=seed)
            grid[f"p{p:g}_d{t:g}"] = {"p": p, "tier_db": t, "kappa_star": r["kappa_star"], "kappa_star_ci": bs["kappa_star_ci"],
                                      "rvv_units3": r["rvv_units3"], "ci": bs["rvv_ci"], "ceiling_units3": r["ceiling_units3"],
                                      "share_of_ceiling": r["share_of_ceiling"], "per_fold": r["per_fold"],
                                      "pass_rate": bs["pass_rate"], "pass_rate_ci": bs["pass_rate_ci"]}
            if p == HEADLINE_P and t == HEADLINE_TIER_DB:
                head_rows = rows
    hp = tiers[HEADLINE_TIER_DB]
    sens = {}
    for bs_s in BLOCK_SENS_S:
        b2, s2 = block_ids(v["t"], v["clip"], v["fold"], v["view_type"], bs_s)
        o = block_bootstrap(v["kappa"], hp, b2, s2, geoms, HEADLINE_P, n=n_boot, seed=seed)
        sens[f"{bs_s:g}s"] = {"ci": o["rvv_ci"], "kappa_star_ci": o["kappa_star_ci"]}
    val = validation_table(v["kappa"], hp, v["block"], v["fold"], v["view_type"], v["motion"], HEADLINE_P)
    if val["fallback"] is not None and geoms is not None:
        val["fallback"]["rvv_units3"] = _mean_volume(geoms, val["fallback"]["kappa_star"])
    on = v["view_type"] == "on"
    ks_head = grid[f"p{HEADLINE_P:g}_d{HEADLINE_TIER_DB:g}"]["kappa_star"]
    per_fold_ks = {f: _fit_kappa_star(v["kappa"][v["fold"] == f], hp[v["fold"] == f], v["block"][v["fold"] == f], HEADLINE_P)
                   for f in sorted(set(v["fold"]))}
    near = None
    if geoms is not None:
        near = {}
        for f in sorted(geoms):
            st = v["centre"][(v["fold"] == f) & hp]
            st = st[np.isfinite(st).all(1)]
            near[f] = near_station_share(geoms[f], ks_head, st)
    fc = vt["false_claim"][np.isfinite(vt["false_claim"])]
    return {"variant": variant, "label": GENERATED_LABEL if vt["generated"] else "faithful", "note": LABEL,
            "anchors": dict(anchors), "n_views": int(len(c)), "n_counted": int(c.sum()),
            "grid": grid, "headline": f"p{HEADLINE_P:g}_d{HEADLINE_TIER_DB:g}", "curve": head_rows, "block_sensitivity": sens,
            "per_fold_kappa_star": per_fold_ks, "near_station_share": near, "validation": val,
            "false_claim_share": float(fc.mean()) if fc.size else None,
            "guards": {"onpath_pass": float(hp[on].mean()) if on.any() else None, "n_onpath": int(on.sum())}}


# =============================================================== command line =============================================
def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _fmt(x, f="{:.4g}"):
    return "n/a" if x is None else f.format(x)


def _markdown(rep) -> str:
    L = [f"# RVV v1 — set {rep['set']} ({LABEL})", "",
         f"version {rep['version']} · prereg sha256 `{rep['prereg_sha256'][:16]}…` · limits from arm `{rep['limits']['arm']}` "
         f"({rep['limits']['n_views']} on-path views) · bootstrap {rep['n_boot']} × seed {rep['seed']}", "",
         f"Census gate: **{'OK' if rep['census']['gate_ok'] else 'FAILED'}** (highest populated bin "
         f"{rep['census']['highest_populated']}, first bin without data {rep['census']['first_bin_without_data']}, "
         f"overflow {rep['census']['overflow']}). An RVV with a failed census gate is not reported as a result.", ""]
    for arm, d in rep["arms"].items():
        h = d[HEADLINE_VARIANT]
        g = h["grid"][h["headline"]]
        L += [f"## Arm `{arm}`", "",
              f"Headline RVV (p {HEADLINE_P:g}, tier {HEADLINE_TIER_DB:g} dB, {HEADLINE_VARIANT}): **{_fmt(g['rvv_units3'])} units³** "
              f"[{_fmt((g['ci'] or [None])[0])}, {_fmt((g['ci'] or [None, None])[1])}], kappa* {_fmt(g['kappa_star'])}, "
              f"share of ceiling {_fmt(g['share_of_ceiling'])} — validation: **{h['validation']['status']}** "
              f"(precision {_fmt(h['validation']['precision'])}; failing {h['validation']['failing']}) — {LABEL}.", "",
              "| RVV grid | p | tier dB | kappa* | RVV units³ | 95 % interval | share of ceiling |", "|---|---|---|---|---|---|---|"]
        for key, x in h["grid"].items():
            ci = x["ci"] or [None, None]
            L.append(f"| {key} | {x['p']:g} | {x['tier_db']:g} | {_fmt(x['kappa_star'])} | {_fmt(x['rvv_units3'])} | "
                     f"[{_fmt(ci[0])}, {_fmt(ci[1])}] | {_fmt(x['share_of_ceiling'])} |")
        L += ["", "| bin | kappa range | views | blocks | pass | isotonic | data | tested |", "|---|---|---|---|---|---|---|---|"]
        for r in h["curve"]:
            L.append(f"| {r['bin']} | [{r['lo']:g}, {r['hi']:g}) | {r['n']} | {r['blocks']} | {_fmt(r['pass'], '{:.3f}')} | "
                     f"{_fmt(r['iso'], '{:.3f}')} | {r['data']} | {r['tested']} |")
        v = h["validation"]
        L += ["", f"Validation (leave-one-fold-out, p {HEADLINE_P:g}): {v['status']}; tp {v['table']['tp']} fp {v['table']['fp']} "
              f"fn {v['table']['fn']} tn {v['table']['tn']}.", "", "| stratum | views | predicted reliable | precision |",
              "|---|---|---|---|"]
        for gname in ("by_fold", "by_view_type", "by_motion"):
            for key, r in v[gname].items():
                L.append(f"| {gname[3:]}:{key} | {r['n']} | {r['n_pred']} | {_fmt(r['precision'], '{:.3f}')} |")
        if v["fallback"] is not None:
            L += ["", f"Fallback (one kappa* per motion class): {v['fallback']}"]
        L += ["", f"Arm label: **{h['label']}**. Per-fold kappa* (each fold alone): {h['per_fold_kappa_star']}. "
              f"Share of the headline volume within one camera spacing of a tested passing station: {h['near_station_share']} "
              "(the rest is extrapolation along kappa). False-claim share on never-filmed pixels: "
              f"{_fmt(h['false_claim_share'], '{:.3f}') if h['false_claim_share'] is not None else 'not in the score rows'}.",
              "", f"On-path pass rate at the headline tier: {_fmt(h['guards']['onpath_pass'], '{:.3f}')}. "
              f"Block-length sensitivity: {h['block_sensitivity']}. Raw-variant headline RVV: "
              f"{_fmt(d['raw']['grid'][d['raw']['headline']]['rvv_units3'])} units³.", ""]
    if rep.get("capture_effort"):
        L += ["## Capture effort (beside every RVV)", "", "```", json.dumps(rep["capture_effort"], indent=1), "```", ""]
    L += [f"Every RVV above describes ONE room: {LABEL}. Claims about methods still need the four-part primary-metric test."]
    return "\n".join(L) + "\n"


def _cmd_limits(a) -> int:
    lim = limits_from_baseline(json.loads(Path(a.views).read_text()), arm=a.arm)
    out = Path(a.root) / "limits.json"
    if out.exists():
        old = json.loads(out.read_text())
        if old == json.loads(json.dumps(lim)):
            print(f"limits.json unchanged: {out}")
            return 0
        print(f"REFUSED: {out} is frozen and differs from what these scores give; it is never rewritten", file=sys.stderr)
        return 2
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(lim, indent=1, sort_keys=True))
    print(f"wrote {out}")
    return 0


def _load_common(a):
    lim_p = Path(a.root) / "limits.json"
    if not lim_p.exists():
        raise SystemExit(f"{lim_p} missing: run `limits` first")
    return (json.loads(lim_p.read_text()), json.loads(Path(a.views).read_text()), load_descriptors(a.root), load_geoms(a.root))


def _cmd_table(a) -> int:
    lim, rows, desc, geoms = _load_common(a)
    dv = list(desc.values())
    blk, _ = block_ids([d["t"] for d in dv], [d["clip"] for d in dv], [d["fold"] for d in dv], [d["view_type"] for d in dv])
    cen = census([np.nan if d.get("kappa") is None else d["kappa"] for d in dv], blk)
    rep = {"set": a.set, "version": VERSION, "prereg_sha256": _sha(a.prereg), "prereg": str(a.prereg), "views": str(a.views),
           "views_sha256": _sha(a.views), "limits": lim, "census": cen, "n_boot": a.n_boot, "seed": a.seed, "arms": {}}
    for arm in sorted({r["arm"] for r in rows}):
        vt = view_table(rows, desc, arm)
        rep["arms"][arm] = {var: arm_report(vt, lim[var], geoms, var, n_boot=a.n_boot, seed=a.seed) for var in VARIANTS}
    if a.frames:
        fr = json.loads(Path(a.frames).read_text())
        rep["capture_effort"] = {}
        for f, g in geoms.items():
            g0 = g[0]
            if "train_names" in g0:
                head = {arm: d[HEADLINE_VARIANT]["grid"][d[HEADLINE_VARIANT]["headline"]]["per_fold"][f]["v_units3"]
                        for arm, d in rep["arms"].items()}
                rep["capture_effort"][f] = {arm: capture_effort(fr, list(g0["train_names"]), g0["path_len"], g0["depth_med"], v)
                                            for arm, v in head.items()}
    root = Path(a.root)
    (root / "rvv.json").write_text(json.dumps(rep, indent=1))
    (root / "rvv.md").write_text(_markdown(rep))
    print(f"wrote {root / 'rvv.json'} and {root / 'rvv.md'}")
    return 0


def _cmd_compare(a) -> int:
    lim, rows, desc, geoms = _load_common(a)
    var = a.variant
    vc, vb = view_table(rows, desc, a.cand), view_table(rows, desc, a.base)
    ib = {key: i for i, key in enumerate(vb["key"])}
    pairs = [(i, ib[key]) for i, key in enumerate(vc["key"]) if key in ib and vc["counted"][i] and vb["counted"][ib[key]]]
    ic, jb = np.array([x[0] for x in pairs], int), np.array([x[1] for x in pairs], int)
    k, blk, st = vb["kappa"][jb], vb["block"][jb], vb["stratum"][jb]
    pc = {t: passes(vc[f"psnr_{var}"][ic], vc[f"lpips_{var}"][ic], lim[var], t) for t in TIERS_DB}
    pb = {t: passes(vb[f"psnr_{var}"][jb], vb[f"lpips_{var}"][jb], lim[var], t) for t in TIERS_DB}
    p, ht = HEADLINE_P, HEADLINE_TIER_DB
    bs = block_bootstrap(k, pc[ht], blk, st, geoms, p, n=a.n_boot, seed=a.seed, paired_with=pb[ht])
    tier_diffs = {f"d{t:g}": rvv(monotone(reliability_table(k, pc[t], blk)), geoms, p)["rvv_units3"]
                  - rvv(monotone(reliability_table(k, pb[t], blk)), geoms, p)["rvv_units3"] for t in TIERS_DB}
    on = vb["view_type"][jb] == "on"
    onc = float(pc[ht][on].mean()) if on.any() else None
    onb = float(pb[ht][on].mean()) if on.any() else None
    sheet = None if a.sheet_agrees is None else (a.sheet_agrees == "yes")
    lr = larger_rule(bs["diff_rvv"], bs["diff_rvv_ci"], a.seed_noise, tier_diffs, onc, onb, a.primary_verdict, sheet)
    print(lr["printed"])
    print(json.dumps({"label": lr["label"], "failed": lr["failed"], "diff": bs["diff_rvv"], "ci": bs["diff_rvv_ci"],
                      "diff_kappa_star": bs["diff_kappa_star"], "diff_kappa_star_ci": bs["diff_kappa_star_ci"],
                      "tier_diffs": tier_diffs, "onpath_cand": onc, "onpath_base": onb, "n_pairs": len(pairs),
                      "cand": a.cand, "base": a.base, "variant": var, "note": LABEL}))
    return 0


def _fold_inputs(a):
    """Cameras of a fold scene, its lists, reference depth per frame (<depth>/<stem>.npy, K scaled to the map) and clips."""
    from afterframe.ingest.colmap_scene import load_colmap_scene, read_list
    scene_dir = Path(a.scene)
    sc = load_colmap_scene(scene_dir, images=a.images)
    lists = {vt: sorted(read_list(scene_dir / "lists" / f"{vt}.txt")) for vt in ("train", "on", "gap", "off")}
    fr = json.loads(Path(a.frames).read_text())
    by_file = {Path(f["file"]).name: f for f in fr["frames"]}

    def cam(fname):
        i = sc.index(fname)
        d = np.load(Path(a.depth) / f"{Path(fname).stem}.npy").astype(np.float32)
        Kd = np.array(sc.K[i], dtype=np.float64)
        Kd[0] *= d.shape[1] / sc.width
        Kd[1] *= d.shape[0] / sc.height
        return Kd, np.asarray(sc.w2c[i], dtype=np.float64), d
    return sc, lists, by_file, cam


def _cmd_census(a) -> int:
    sc, lists, by_file, cam = _fold_inputs(a)
    tr = [cam(f) for f in lists["train"]]
    tK, tW, tD = [x[0] for x in tr], [x[1] for x in tr], [x[2] for x in tr]
    c2w = np.linalg.inv(np.stack(tW))
    ext = scene_extent(c2w)
    clip = [int(by_file[Path(f).name]["source"]) for f in lists["train"]]
    fstep = path_stats(c2w[:, :3, 3], clip)["frame_step"]
    out = []
    for vt in ("on", "gap", "off"):
        for fname in lists[vt]:
            Kd, T, d = cam(fname)
            vg = view_geometry(Kd, T, d, tK, tW, tD, step=RAY_STEP, device=a.device)
            dsc = view_descriptor(vg, T, c2w, ext)
            ctr = np.linalg.inv(T)[:3, 3]
            fr = by_file[Path(fname).name]
            free = bool(free_count(ctr[None], tK, tW, tD)[0] >= FREE_MIN_FRAMES
                        or near_polyline(ctr[None], c2w[:, :3, 3], clip, fstep)[0])
            out.append({"fold": a.fold, "view": fname, "view_type": vt, "clip": int(fr["source"]), "t": float(fr["timestamp_s"]),
                        "centre": [float(x) for x in ctr], "free": free, **dsc})
    od = Path(a.out)
    od.mkdir(parents=True, exist_ok=True)
    (od / "descriptors.json").write_text(json.dumps(out, indent=1))
    blk, _ = block_ids([d["t"] for d in out], [d["clip"] for d in out], [d["fold"] for d in out], [d["view_type"] for d in out])
    cen = census([np.nan if d["kappa"] is None else d["kappa"] for d in out], blk)
    (od / "census.json").write_text(json.dumps(cen, indent=1))
    print(json.dumps({"fold": a.fold, "views": len(out), "gate_ok": cen["gate_ok"], "bins": [b["n"] for b in cen["bins"]]}))
    return 0


def _cmd_geometry(a) -> int:
    from afterframe.eval.nulls import SplatDepth
    from afterframe.methods.splat_model import SplatModel
    sc, lists, by_file, cam = _fold_inputs(a)
    tr = [cam(f) for f in lists["train"]]
    tK, tW, tD = [x[0] for x in tr], [x[1] for x in tr], [x[2] for x in tr]
    clip = [int(by_file[Path(f).name]["source"]) for f in lists["train"]]
    probe = cam((lists["off"] or lists["on"])[0])
    Kv, (h, w) = probe[0], probe[2].shape
    sd = SplatDepth(SplatModel.from_run(a.ckpt, device=a.device))
    g = geometry_pass(tK, tW, tD, (w, h), lambda K, T, W, H: sd.depth(K, T, W, H), view_K=Kv, seed=a.seed, clip=clip,
                      device=a.device, train_names=lists["train"])
    out = Path(a.out) / f"geometry_s{a.seed}.npz"
    save_geometry(out, g)
    print(json.dumps({"fold": a.fold, "out": str(out), "shells": len(g["shell_vol"]), "positions": int(len(g["pos"])),
                      "free": int(np.asarray(g["pos_free"]).sum()), "coverage": g["coverage"]}))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m afterframe.eval.rvv", description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    for nm in ("limits", "table", "compare"):
        s = sp.add_parser(nm)
        s.add_argument("--root", required=True)
        s.add_argument("--views", required=True)
        if nm == "limits":
            s.add_argument("--arm", default=BASELINE_ARM)
        else:
            s.add_argument("--n-boot", type=int, default=N_BOOT)
            s.add_argument("--seed", type=int, default=BOOT_SEED)
        if nm == "table":
            s.add_argument("--prereg", required=True)
            s.add_argument("--set", default="DEV")
            s.add_argument("--frames", default=None)
        if nm == "compare":
            s.add_argument("--cand", required=True)
            s.add_argument("--base", required=True)
            s.add_argument("--seed-noise", type=float, default=None)
            s.add_argument("--primary-verdict", default=None)
            s.add_argument("--sheet-agrees", choices=("yes", "no"), default=None)
            s.add_argument("--variant", default=HEADLINE_VARIANT, choices=VARIANTS)
    for nm in ("census", "geometry"):
        s = sp.add_parser(nm)
        s.add_argument("--scene", required=True)
        s.add_argument("--depth", required=True, help="folder of <stem>.npy reference z-depth (0 / NaN = unknown)")
        s.add_argument("--frames", required=True)
        s.add_argument("--fold", required=True)
        s.add_argument("--out", required=True)
        s.add_argument("--images", default="images")
        s.add_argument("--device", default="cpu")
        if nm == "geometry":
            s.add_argument("--ckpt", required=True, help="run folder of the reference splat (SplatModel.from_run)")
            s.add_argument("--seed", type=int, default=SAMPLER_SEEDS[0])
    a = ap.parse_args(argv)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        return {"limits": _cmd_limits, "table": _cmd_table, "compare": _cmd_compare, "census": _cmd_census,
                "geometry": _cmd_geometry}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
