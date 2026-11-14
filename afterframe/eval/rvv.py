"""Reliable View Volume, RVV v1 (docs/RVV_PREREG.md; the approved definition is PLAN.md "RVV v1").

One tracked number for "how far from the filmed path does the reconstruction stay true":

1. Every held-out view gets a pose-and-geometry descriptor, kappa = median over its OBSERVED rays of
   (distance from the view's camera to the nearest training camera that SEES the ray's surface point) / (ray length).
   Visibility is exactly `refgeom.observed_and_novelty` (1 %, >= 2 frames); rays are every 6th pixel against full-size
   training depth. The same function describes real held-out views and virtual views.
2. A view passes tier D (0 / 3 / 6 dB) when its masked PSNR >= Q10 - D and its masked LPIPS <= L90 * 10^(D/10), with
   Q10 / L90 taken once from the STOCK arm's on-path views (limits.json, frozen). It counts only when its DESCRIPTOR has a
   kappa and an observed share >= 0.5: the counted set is the same for every arm, and a counted view without a score row is
   refused (a method cannot leave the denominator by omitting or under-reporting a view).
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
# ---- choices of this step (PREREG section 12; pinned by the same test) ----
SEED_NOISE_FOLD = "leave4"    # plan job A3: the noise floor is measured on L4
SEED_NOISE_SEEDS = (0, 1, 2)  # training seeds of one arm; floor = sample SD (ddof 1) of that fold's headline RVV over them
SHARE_TOL = 0.02              # |score row observed_share - descriptor observed share| above this refuses (subgrid vs full grid)
COVERAGE_NOTE = ("intervals are conditional on these held-out paths; nominal 95 %, simulated coverage of this block bootstrap "
                 "about 0.74-0.82 (scores correlated out to about 40 list frames: about 5-6 independent samples per fold); "
                 "training-seed variance is not inside them (it is the seed-noise floor of the \"RVV larger\" rule)")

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


def limits_from_baseline(rows, arm: str = BASELINE_ARM, q: float = ANCHOR_Q, desc=None) -> dict:
    """Q10 PSNR / L90 LPIPS of the baseline arm's on-path views (counted, seed 0), pooled over folds. With `desc` (the command
    line always passes it) the counted set is the descriptors' (`view_table`); without, the rows' own observed share."""
    if desc is None:
        sel = [r for r in rows if r["arm"] == arm and r["view_type"] == "on" and r["observed_share"] >= COVERAGE_MIN
               and int(r.get("seed", 0)) == 0]
        cols = {k: np.array([r[k] for r in sel], dtype=np.float64) for v in VARIANTS for k in (f"psnr_{v}", f"lpips_{v}")}
        folds = sorted({str(r["fold"]) for r in sel})
    else:
        vt = view_table(rows, desc, arm, seed=0)
        m = vt["counted"] & (vt["view_type"] == "on")
        sel = list(np.flatnonzero(m))
        cols = {k: vt[k][m] for v in VARIANTS for k in (f"psnr_{v}", f"lpips_{v}")}
        folds = sorted(set(vt["fold"][m]))
    if len(sel) < MIN_BIN_VIEWS:
        raise ValueError(f"only {len(sel)} counted on-path views of arm {arm!r}: need >= {MIN_BIN_VIEWS}")
    out = {"arm": arm, "n_views": len(sel), "q": q, "folds": [str(f) for f in folds], "version": VERSION}
    for var in VARIANTS:
        ps, ls = cols[f"psnr_{var}"], cols[f"lpips_{var}"]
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


def draw_keys(t, clip, view_type, block_s: float = BLOCK_S):
    """Bootstrap draw units shared across folds: time blocks cut by the same rule as `block_ids` but over all folds' views of
    one clip and view type together, so the same filmed moment held out in two folds is redrawn as ONE unit.
    Returns (draw id, draw stratum id)."""
    n = len(np.asarray(t).reshape(-1))
    return block_ids(t, clip, ["*"] * n, view_type, block_s)


def block_bootstrap(kappa, passed, block, stratum, geoms, p, n: int = N_BOOT, seed: int = BOOT_SEED, paired_with=None,
                    resample=None, edges=KAPPA_EDGES, draw=None, draw_stratum=None) -> dict:
    """Stratified block bootstrap. Draw units (`draw`, default: the units themselves) are redrawn with replacement within their
    draw stratum (`draw_stratum`, default: `stratum`); a view's weight in a replicate is the multiplicity of its draw unit.
    Units (time blocks, or the ids in `resample`) are what a bin's block count counts: in a replicate, the number of DISTINCT
    units with a drawn view in the bin (a block drawn three times is one block). Bin medians (the curve's knots) stay those of
    the full data. Paired mode redraws both arms with the same draws; diff = this arm - paired_with."""
    k = np.asarray(kappa, dtype=np.float64).reshape(-1)
    ps = np.asarray(passed, bool).reshape(-1)
    units = np.asarray(block if resample is None else resample).reshape(-1)
    binx = _bin_index(k, edges)
    inb = binx >= 0
    nb = len(edges)
    uid, uinv = np.unique(units, return_inverse=True)
    nu = len(uid)
    dl = units if draw is None else np.asarray(draw).reshape(-1)
    dsl = stratum if (draw is None or draw_stratum is None) else draw_stratum
    did, dinv = np.unique(dl, return_inverse=True)
    dinv = dinv.reshape(-1)
    nd = len(did)
    _, sinv = np.unique(np.asarray(dsl).reshape(-1), return_inverse=True)
    sinv = sinv.reshape(-1)
    dst = np.zeros(nd, int)
    dst[dinv] = sinv
    if len(k) and not (dst[dinv] == sinv).all():
        raise ValueError("a draw unit spans two draw strata")
    arms = [ps] + ([np.asarray(paired_with, bool).reshape(-1)] if paired_with is not None else [])
    # cells = (unit, draw unit, bin) of the in-bin views: every view of a cell has the same weight in every replicate
    vi = np.flatnonzero(inb)
    if len(vi):
        cu, cinv = np.unique(np.stack([uinv.reshape(-1)[vi], dinv[vi], binx[vi]], 1), axis=0, return_inverse=True)
        cinv = cinv.reshape(-1)
    else:
        cu, cinv = np.zeros((0, 3), int), np.zeros(0, int)
    nc = len(cu)
    Oc = np.zeros((nc, nb))
    Oc[np.arange(nc), cu[:, 2]] = 1.0
    cnt = np.bincount(cinv, minlength=nc).astype(float)
    pcnt = [np.bincount(cinv, weights=a[vi].astype(float), minlength=nc) for a in arms]
    if nc:
        pu, pinv = np.unique(cu[:, [0, 2]], axis=0, return_inverse=True)
        pinv = pinv.reshape(-1)
    else:
        pu, pinv = np.zeros((0, 2), int), np.zeros(0, int)
    P = np.zeros((nc, len(pu)))
    P[np.arange(nc), pinv] = 1.0
    Ob = np.zeros((len(pu), nb))
    Ob[np.arange(len(pu)), pu[:, 1]] = 1.0
    med = _medians(k, binx, nb)
    rng = np.random.default_rng(seed)
    Wd = np.zeros((n, nd))
    rr = np.arange(n)
    for s in range(int(dst.max()) + 1 if nd else 0):
        us = np.flatnonzero(dst == s)
        if len(us):
            dr = rng.integers(0, len(us), size=(n, len(us)))
            np.add.at(Wd, (np.repeat(rr, len(us)), us[dr].ravel()), 1.0)
    Wc = Wd[:, cu[:, 1]]
    N = Wc @ (Oc * cnt[:, None])
    B = (((Wc > 0).astype(float) @ P) > 0).astype(float) @ Ob
    full = [rvv(monotone(reliability_table(k, a, block, edges)), geoms, p) for a in arms]
    ks_r = np.zeros((len(arms), n))
    rv_r = np.zeros((len(arms), n))
    PM = [Oc * pc[:, None] for pc in pcnt]
    for a in range(len(arms)):
        NP = Wc @ PM[a]
        for r in range(n):
            ks = frontier(monotone(_rows_from_counts(N[r], NP[r], B[r], med, edges)), p)
            ks_r[a, r] = ks
            if geoms is not None:
                rv_r[a, r] = _mean_volume(geoms, ks)
    tot = N.sum(1)
    pr = (Wc @ PM[0]).sum(1) / np.where(tot > 0, tot, 1.0)
    n_in = int(inb.sum())
    out = {"kappa_star": full[0]["kappa_star"], "rvv": full[0]["rvv_units3"],
           "pass_rate": float(ps[inb].sum() / n_in) if n_in else None, "pass_rate_ci": _ci(pr),
           "kappa_star_ci": _ci(ks_r[0]), "rvv_ci": _ci(rv_r[0]) if geoms is not None else None,
           "n_boot": int(n), "seed": int(seed), "n_units": int(nu), "n_draws": int(nd),
           "units": "block" if resample is None else "given", "draws": "units" if draw is None else "given"}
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
    # only the off-path views were left out of their own fold's fit: on-path and gap precision is in-sample
    oos = prec(vt == "off")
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
            "by_view_type": groups["view_type"], "by_motion": groups["motion"], "out_of_sample": oos,
            "in_fit": sorted(x for x in set(vt) if x != "off")}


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
def larger_rule(diff, ci, seed_noise, tier_diffs, onpath_cand, onpath_base, primary_verdict, sheet_agrees,
                generated=False) -> dict:
    """PLAN.md "RVV larger": every condition must hold; a missing input fails its condition. An arm with generated content
    (either side) is "plausible, unverified" and can never make a faithful "RVV LARGER"."""
    checks = [
        ("no_generated_content", generated is False),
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
    if generated is not False:
        printed += f" [{GENERATED_LABEL}]"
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


NULL_ARMS = ("floor", "N0", "N1", "N1x4")    # holdout's built-in nulls: identical in every score file of a fold
CONTROL_LABEL = "control (trained on test views, or declared oracle / leaky): never a faithful figure"
_ROW_SAME_TOL = 1e-6


def _same_row(a, b) -> bool:
    for k in set(a) | set(b):
        x, y = a.get(k), b.get(k)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool):
            if not (x == y or abs(float(x) - float(y)) <= _ROW_SAME_TOL):
                return False
        elif x != y:
            return False
    return True


def load_rows(paths):
    """Score rows of one or more views files (comma-separated in one string, or a list), each read by `holdout.read_views`
    ({"rows": [...]} with provenance and meta beside, as holdout writes it, or a bare list).

    Every row gets `seed`: the row's own, else the label suffix "NAME@sK" (the arm is then NAME), else the training seed holdout
    records in meta.arms[label]["seed"] (the run's config), else 0; a suffix that disagrees with a recorded seed is refused.
    A second row for the same (arm, seed, fold, view) is refused unless both are identical (the nulls every holdout score call
    writes again). Returns (rows, arm_info, files): arm_info[arm] carries what decides whether the arm can ever be a faithful
    figure (`control_reason`): the declared flags and holdout's tripwire counts from meta.arms, the number of rows marked
    trained_on_view True, and of rows whose trained_on_view is present but None (a file arm: training unknown)."""
    from afterframe.eval.holdout import read_views
    if isinstance(paths, (str, Path)):
        paths = [p for p in str(paths).split(",") if p]
    rows, info, files, seen = [], {}, [], {}
    for p in paths:
        rs = read_views(p)                      # refuses scores.json (NaN / Infinity literals) and a dict without "rows"
        d = json.loads(Path(p).read_text())
        meta = (d.get("meta") or {}) if isinstance(d, dict) else {}
        am = meta.get("arms") or {}
        files.append({"path": str(p), "sha256": _sha(p), "shape": "dict" if isinstance(d, dict) else "list",
                      "fold": meta.get("fold"), "folds": sorted({str(r["fold"]) for r in rs}),
                      "reference_depth": d.get("reference_depth") if isinstance(d, dict) else None, "n_rows": len(rs)})
        dup = 0
        for r0 in rs:
            r = dict(r0)
            label = str(r["arm"])
            name, suffix = label, None
            if "@s" in label:
                name, s = label.rsplit("@s", 1)
                if not s.isdigit():
                    raise ValueError(f"{p}: arm label {label!r}: the seed suffix is '@s<integer>'")
                suffix = int(s)
            mi = am.get(label) or {}
            rec = mi.get("seed")
            if suffix is not None and rec is not None and int(rec) != suffix:
                raise ValueError(f"{p}: arm label {label!r} says seed {suffix}, its run's config says seed {rec}")
            if "seed" in r:
                seed = int(r["seed"])
                if suffix is not None and seed != suffix:
                    raise ValueError(f"{p}: arm label {label!r} says seed {suffix}, the row says seed {seed}")
            else:
                seed = suffix if suffix is not None else (int(rec) if rec is not None else 0)
            r["arm"], r["seed"] = name, seed
            a = info.setdefault(name, {"declared": set(), "trained_on_test_views": 0, "trained_outside_train_list": 0,
                                       "trained_rows": 0, "unknown_rows": 0, "rows": 0, "files": set(), "seeds": set()})
            for flag in ("oracle", "leaky"):
                if mi.get(flag):
                    a["declared"].add(flag)
            for k in ("trained_on_test_views", "trained_outside_train_list"):
                a[k] = max(a[k], int(mi.get(k) or 0))
            if "trained_on_view" in r:
                if r["trained_on_view"] is None:
                    a["unknown_rows"] += 1
                elif bool(r["trained_on_view"]):
                    a["trained_rows"] += 1
            a["rows"] += 1
            a["files"].add(str(p))
            a["seeds"].add(seed)
            key = (name, seed, str(r["fold"]), str(r["view"]))
            if key in seen:
                if not _same_row(seen[key], r):
                    raise ValueError(f"two different score rows for (arm, seed, fold, view) {key} (second in {p})")
                dup += 1
                a["rows"] -= 1
                continue
            seen[key] = r
            rows.append(r)
        files[-1]["identical_duplicates"] = dup
    for a in info.values():
        a["declared"], a["files"], a["seeds"] = sorted(a["declared"]), sorted(a["files"]), sorted(a["seeds"])
    return rows, info, files


def control_reason(info) -> str | None:
    """Why an arm can never be a faithful figure (None = it can): declared oracle / leaky, holdout's tripwire counts (trained on
    test views of the fold, or on photos outside its train list), a row trained on its own view, or a row whose training is
    unknown (trained_on_view None: a file arm). Such an arm is a control: never in the faithful table, never the limits arm,
    never a candidate or base of `compare`, never in the seed-noise floor."""
    if not info:
        return None
    why = []
    if info.get("declared"):
        why.append("declared " + " / ".join(info["declared"]))
    if info.get("trained_on_test_views"):
        why.append(f"trained on {info['trained_on_test_views']} test view(s) of the fold")
    if info.get("trained_outside_train_list"):
        why.append(f"trained on {info['trained_outside_train_list']} photo(s) outside the fold's train list")
    if info.get("trained_rows"):
        why.append(f"{info['trained_rows']} score row(s) of views it trained on (trained_on_view)")
    if info.get("unknown_rows"):
        why.append(f"{info['unknown_rows']} score row(s) with unknown training (trained_on_view None)")
    return "; ".join(why) or None


def check_sources(root, files) -> dict:
    """The masks behind the score rows and the descriptors must come from ONE reference depth: for every fold with a census
    record of its depth source, a views file that names its own source (holdout writes it beside the rows) must name the same
    one. A bare-list file names none and is not checked (recorded). Returns {fold: census source}; a mismatch raises."""
    src = {}
    for p in sorted((Path(root) / "geometry").glob("*/census.json")):
        c = json.loads(p.read_text())
        if c.get("reference_depth") is not None:
            src[p.parent.name] = c["reference_depth"]
    for f in files:
        rd = f.get("reference_depth")
        if rd is None:
            continue
        for fold in f["folds"]:
            if fold in src and json.loads(json.dumps(src[fold])) != json.loads(json.dumps(rd)):
                raise ValueError(f"{f['path']}: its masks come from reference depth {rd}, the descriptors of fold {fold} from "
                                 f"{src[fold]}: one reference geometry decides masks and descriptor")
    return src


def view_table(rows, desc, arm, seed: int = 0, folds=None) -> dict:
    """One arm (one training seed, default 0) on the DESCRIPTOR view list of the folds (all folds, or `folds`).

    The view list and the counted set (descriptor kappa finite and descriptor observed share >= COVERAGE_MIN) come from geometry
    alone, so they are the same for every arm. Refused: a score row without a descriptor (KeyError); two rows for one view; a
    counted view without a row (a method cannot leave the denominator by omitting a view); a row whose view type differs from
    its descriptor's; a row whose observed share differs from its descriptor's by more than SHARE_TOL (ValueError)."""
    fs = None if folds is None else {str(f) for f in folds}
    keys = sorted(k for k in desc if fs is None or k[0] in fs)
    by = {}
    for r in rows:
        if r["arm"] != arm or int(r.get("seed", 0)) != int(seed):
            continue
        key = (str(r["fold"]), str(r["view"]))
        if fs is not None and key[0] not in fs:
            continue
        if key not in desc:
            raise KeyError(f"score row {key} of arm {arm!r} has no descriptor: a scored view without geometry")
        if key in by:
            raise ValueError(f"two score rows for view {key}, arm {arm!r}, seed {seed}")
        by[key] = r
    ds = [desc[k] for k in keys]
    if any("cover" not in d for d in ds):
        raise ValueError("a descriptor without its observed share ('cover'): rerun `rvv census`")
    kap = np.array([np.nan if d.get("kappa") is None else float(d["kappa"]) for d in ds], dtype=np.float64)
    cover = np.array([float(d["cover"]) for d in ds], dtype=np.float64)
    counted = np.isfinite(kap) & (cover >= COVERAGE_MIN)
    missing = [k for k, c in zip(keys, counted) if c and k not in by]
    if missing:
        raise ValueError(f"arm {arm!r} seed {seed}: no score row for {len(missing)} counted view(s), first {missing[0]}: "
                         "a counted view never leaves the denominator")
    for k, d in zip(keys, ds):
        r = by.get(k)
        if r is None:
            continue
        if str(r["view_type"]) != str(d["view_type"]):
            raise ValueError(f"view {k}: score row says view type {r['view_type']!r}, descriptor {d['view_type']!r}")
        if not abs(float(r["observed_share"]) - float(d["cover"])) <= SHARE_TOL:
            raise ValueError(f"view {k}, arm {arm!r}: observed share {r['observed_share']} in the score row, {d['cover']} in the "
                             f"descriptor (tolerance {SHARE_TOL}): masks and descriptor disagree")
    sel = [by.get(k) for k in keys]

    def col(name, default=np.nan):
        return np.array([np.nan if r is None else r.get(name, default) for r in sel], dtype=np.float64)
    vt = {"key": keys, "kappa": kap, "cover": cover, "counted": counted, "seed": int(seed),
          "fold": np.array([k[0] for k in keys]), "view_type": np.array([str(d["view_type"]) for d in ds]),
          "motion": np.array([str(d["motion"]) for d in ds]), "clip": np.array([str(d["clip"]) for d in ds]),
          "t": np.array([float(d["t"]) for d in ds], dtype=np.float64),
          "centre": np.array([d.get("centre", [np.nan] * 3) for d in ds], dtype=np.float64).reshape(-1, 3),
          "false_claim": col("false_claim_share"),
          "generated": bool(any(r.get("generated", False) for r in sel if r is not None))}
    for var in VARIANTS:
        vt[f"psnr_{var}"] = col(f"psnr_{var}")
        vt[f"lpips_{var}"] = col(f"lpips_{var}")
    vt["block"], vt["stratum"] = block_ids(vt["t"], vt["clip"], vt["fold"], vt["view_type"], BLOCK_S)
    vt["draw"], vt["draw_stratum"] = draw_keys(vt["t"], vt["clip"], vt["view_type"], BLOCK_S)
    vt["block_s"] = BLOCK_S                       # rvv cuts its own blocks from the descriptors; the rows' "block" column is never read
    return vt


def seed_noise(rows, desc, geoms, anchors, arms, variant: str = HEADLINE_VARIANT) -> dict:
    """Seed-noise floor of the "RVV larger" rule, measured, never typed: for every arm in `arms` with score rows of each seed in
    SEED_NOISE_SEEDS on SEED_NOISE_FOLD, the sample SD (ddof 1) over those seeds of the headline RVV (p 0.8, tier 3 dB) of that
    fold alone (its counted views, its geometry, the frozen limits). The floor is the LARGEST such SD (conservative); None when
    no arm has every seed (the rule's condition then fails)."""
    f = SEED_NOISE_FOLD
    by = {}
    for arm in dict.fromkeys(arms):
        have = {int(r.get("seed", 0)) for r in rows if r["arm"] == arm and str(r["fold"]) == f}
        if not set(SEED_NOISE_SEEDS) <= have:
            by[arm] = None
            continue
        if geoms is None or f not in geoms:
            raise ValueError(f"no geometry for fold {f}: the seed-noise floor cannot be measured")
        vals = []
        for s in SEED_NOISE_SEEDS:
            vt = view_table(rows, desc, arm, seed=s, folds=(f,))
            c = vt["counted"]
            ok = passes(vt[f"psnr_{variant}"][c], vt[f"lpips_{variant}"][c], anchors, HEADLINE_TIER_DB)
            vals.append(rvv(monotone(reliability_table(vt["kappa"][c], ok, vt["block"][c])), {f: geoms[f]}, HEADLINE_P)["rvv_units3"])
        by[arm] = {"sd": float(np.std(vals, ddof=1)), "rvv_by_seed": [float(x) for x in vals]}
    sds = [x["sd"] for x in by.values() if x is not None]
    return {"value": max(sds) if sds else None, "by_arm": by, "fold": f, "seeds": list(SEED_NOISE_SEEDS), "variant": variant,
            "p": HEADLINE_P, "tier_db": HEADLINE_TIER_DB}


def _sub(vt, m):
    return {k: ([x for x, keep in zip(v, m) if keep] if isinstance(v, list) else (v if isinstance(v, (bool, int, float, str)) else v[m]))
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
            bs = block_bootstrap(v["kappa"], tiers[t], v["block"], v["stratum"], geoms, p, n=n_boot, seed=seed,
                                 draw=v["draw"], draw_stratum=v["draw_stratum"])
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
        d2, ds2 = draw_keys(v["t"], v["clip"], v["view_type"], bs_s)
        o = block_bootstrap(v["kappa"], hp, b2, s2, geoms, HEADLINE_P, n=n_boot, seed=seed, draw=d2, draw_stratum=ds2)
        sens[f"{bs_s:g}s"] = {"ci": o["rvv_ci"], "kappa_star_ci": o["kappa_star_ci"]}
    off = v["view_type"] == "off"                                         # how many independent pieces the off-path evidence has
    indep = {"off_path_blocks": {f"{f}|clip {c}": int(len(np.unique(v["block"][off & (v["fold"] == f) & (v["clip"] == c)])))
                                 for f, c in sorted(set(zip(v["fold"][off], v["clip"][off])))},
             "draw_units": int(len(np.unique(v["draw"]))), "note": COVERAGE_NOTE}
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
            "independence": indep,
            "per_fold_kappa_star": per_fold_ks, "near_station_share": near, "validation": val,
            "false_claim_share": float(fc.mean()) if fc.size else None,
            "guards": {"onpath_pass": float(hp[on].mean()) if on.any() else None, "n_onpath": int(on.sum())}}


# =============================================================== command line =============================================
def _sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _fmt(x, f="{:.4g}"):
    return "n/a" if x is None else f.format(x)


def _arm_markdown(arm, d, gate_ok) -> list:
    """One arm. The RVV number is printed only when the census gate holds and validation made a claim; "not validated" prints
    it unbolded under "RVV (not validated)" AFTER the pass table and the fallback; generated content is labelled as such."""
    h = d[HEADLINE_VARIANT]
    g = h["grid"][h["headline"]]
    v = h["validation"]
    st = v["status"]
    gen = h["label"] == GENERATED_LABEL
    cell = f"p {HEADLINE_P:g}, tier {HEADLINE_TIER_DB:g} dB, {HEADLINE_VARIANT}"
    L = [f"## Arm `{arm}`" + (f" — {GENERATED_LABEL}" if gen else ""), ""]
    curve = ["| bin | kappa range | views | blocks | pass | isotonic | data | tested |", "|---|---|---|---|---|---|---|---|"]
    for r in h["curve"]:
        curve.append(f"| {r['bin']} | [{r['lo']:g}, {r['hi']:g}) | {r['n']} | {r['blocks']} | {_fmt(r['pass'], '{:.3f}')} | "
                     f"{_fmt(r['iso'], '{:.3f}')} | {r['data']} | {r['tested']} |")
    curve.append("")
    oos = v.get("out_of_sample") or {}
    valt = [f"Validation (leave-one-fold-out, p {HEADLINE_P:g}): {v['status']}; tp {v['table']['tp']} fp {v['table']['fp']} "
            f"fn {v['table']['fn']} tn {v['table']['tn']}; pooled precision {_fmt(v['precision'], '{:.3f}')} over {v['n_pred']} "
            f"predicted reliable. The out-of-sample part is the off-path views only (each fitted without its fold's off-path "
            f"views): {oos.get('n_pred')} predicted reliable, precision {_fmt(oos.get('precision'), '{:.3f}')}. "
            f"View types {v.get('in_fit')} are in the fit (in-sample).", "",
            "| stratum | views | predicted reliable | precision | sample |", "|---|---|---|---|---|"]
    for gname in ("by_fold", "by_view_type", "by_motion"):
        for key, r in v[gname].items():
            smp = ("in fit" if key in (v.get("in_fit") or []) else "out-of-sample") if gname == "by_view_type" else "pooled"
            valt.append(f"| {gname[3:]}:{key} | {r['n']} | {r['n_pred']} | {_fmt(r['precision'], '{:.3f}')} | {smp} |")
    valt.append("")
    if not gate_ok:
        return L + [f"Headline RVV ({cell}): not reported (census gate failed) — {LABEL}. Pass table only:", ""] + curve + valt
    if st == "no claim":
        return L + [f"Headline RVV ({cell}): no claim (validation predicted no view reliable) — {LABEL}.", ""] + curve + valt
    ci = g["ci"] or [None, None]
    num = (f"{_fmt(g['rvv_units3'])} units³ [{_fmt(ci[0])}, {_fmt(ci[1])}], kappa* {_fmt(g['kappa_star'])}, "
           f"share of ceiling {_fmt(g['share_of_ceiling'])}")
    grid = ["| RVV grid | p | tier dB | kappa* | RVV units³ | 95 % interval | share of ceiling |", "|---|---|---|---|---|---|---|"]
    for key, x in h["grid"].items():
        c = x["ci"] or [None, None]
        grid.append(f"| {key} | {x['p']:g} | {x['tier_db']:g} | {_fmt(x['kappa_star'])} | {_fmt(x['rvv_units3'])} | "
                    f"[{_fmt(c[0])}, {_fmt(c[1])}] | {_fmt(x['share_of_ceiling'])} |")
    grid.append("")
    note = [f"Intervals: {COVERAGE_NOTE}. Off-path time blocks per fold and clip: {h.get('independence', {}).get('off_path_blocks')}.", ""]
    if st == "not validated":
        fb = [f"Fallback (one kappa* per motion class, each fitted on its own views): {v['fallback']}", ""]
        L += [f"RVV (not validated) ({cell}): {num}; failing {v['failing']} — {LABEL}.", ""] + curve + fb + grid + note + valt
    else:
        title = f"Headline RVV ({GENERATED_LABEL})" if gen else "Headline RVV"
        L += [f"{title} ({cell}): **{num}** — validation: **{st}** — {LABEL}.", ""] + grid + note + curve + valt
    raw = d["raw"]
    L += [f"Arm label: **{h['label']}**. Per-fold kappa* (each fold alone): {h['per_fold_kappa_star']}. "
          f"Share of the headline volume within one camera spacing of a tested passing station: {h['near_station_share']} "
          "(the rest is extrapolation along kappa). False-claim share on never-filmed pixels: "
          f"{_fmt(h['false_claim_share'], '{:.3f}') if h['false_claim_share'] is not None else 'not in the score rows'}.",
          "", f"On-path pass rate at the headline tier: {_fmt(h['guards']['onpath_pass'], '{:.3f}')}. "
          f"Block-length sensitivity: {h['block_sensitivity']}. Raw-variant headline RVV: "
          f"{_fmt(raw['grid'][raw['headline']]['rvv_units3'])} units³ (raw validation: {raw['validation']['status']}).", ""]
    return L


def _capture_markdown(rep, gate_ok) -> list:
    """Capture effort beside every RVV. Its RVV ratios are volumes too, so they follow section 9: withheld when the census gate
    failed ("not reported (census gate failed)") or the arm's validation made no claim ("no claim"); clips, seconds, photos and
    path length stay (they are not RVV numbers)."""
    ce = rep.get("capture_effort")
    if not ce:
        return []

    def why(arm):
        if not gate_ok:
            return "not reported (census gate failed)"
        st = (((rep.get("arms") or {}).get(arm) or {}).get(HEADLINE_VARIANT) or {}).get("validation", {}).get("status")
        return "no claim" if st == "no claim" else None
    shown = {f: {arm: (c if why(arm) is None else dict({k: v for k, v in c.items() if not k.startswith("rvv_")}, rvv_ratios=why(arm)))
                 for arm, c in by_arm.items()} for f, by_arm in ce.items()}
    return ["## Capture effort (beside every RVV)", "", "```", json.dumps(shown, indent=1), "```", ""]


def _markdown(rep) -> str:
    L = [f"# RVV v1 — set {rep['set']} ({LABEL})", "",
         f"version {rep['version']} · prereg sha256 `{rep['prereg_sha256'][:16]}…` · limits from arm `{rep['limits']['arm']}` "
         f"({rep['limits']['n_views']} on-path views) · bootstrap {rep['n_boot']} × seed {rep['seed']}", "",
         f"Census gate: **{'OK' if rep['census']['gate_ok'] else 'FAILED'}** (highest populated bin "
         f"{rep['census']['highest_populated']}, first bin without data {rep['census']['first_bin_without_data']}, "
         f"overflow {rep['census']['overflow']}). An RVV with a failed census gate is not reported as a result.", ""]
    if rep.get("views_subset_folds"):
        L += [f"Descriptors cover a SUBSET of the test views on fold(s) {rep['views_subset_folds']} (a smoke): not the run's "
              "census gate, not a result.", ""]
    gate_ok = bool(rep["census"]["gate_ok"])
    for arm, d in rep["arms"].items():
        L += _arm_markdown(arm, d, gate_ok)
    for arm, c in (rep.get("controls") or {}).items():               # same rule, unbolded, never a faithful figure
        L += [f"## Control `{arm}` — {CONTROL_LABEL}", "", f"Why a control: {c['reason']}.", ""]
        L += [f"Not computed: {c['not_computed']}", ""] if "not_computed" in c else \
            [s.replace("**", "") for s in _arm_markdown(arm, c, gate_ok)[2:]]
    if rep.get("excluded"):
        L += ["## Excluded arms (no figure)", ""] + [f"- `{arm}`: {why}" for arm, why in rep["excluded"].items()] + [""]
    sn = rep.get("seed_noise")
    if gate_ok and sn is not None:
        L += [f"Seed-noise floor (fold {sn['fold']}, seeds {sn['seeds']}, headline cell, largest SD over arms with every seed): "
              f"{_fmt(sn['value'])} units³; by arm {sn['by_arm']}.", ""]
    L += _capture_markdown(rep, gate_ok)
    L += [f"Every RVV above describes ONE room: {LABEL}. Claims about methods still need the four-part primary-metric test."]
    return "\n".join(L) + "\n"


def _cmd_limits(a) -> int:
    desc = load_descriptors(a.root)
    if not desc:
        print(f"REFUSED: no descriptors under {Path(a.root) / 'geometry'}: the counted set comes from geometry; run `census` "
              "first", file=sys.stderr)
        return 2
    rows, info, files = load_rows(a.views)
    check_sources(a.root, files)
    why = control_reason(info.get(a.arm))
    if why:
        raise ValueError(f"the limits arm {a.arm!r} is a control ({why}): limits come from a faithful stock arm only")
    lim = limits_from_baseline(rows, arm=a.arm, desc=desc)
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
    rows, info, files = load_rows(a.views)
    src = check_sources(a.root, files)
    return json.loads(lim_p.read_text()), rows, load_descriptors(a.root), load_geoms(a.root), info, files, src


def sort_arms(rows, desc, info) -> tuple:
    """(faithful arms, excluded {arm: reason}, controls {arm: reason}) of a table over the descriptor folds. A control
    (`control_reason`) never enters the faithful table; an arm without seed-0 rows on every descriptor fold is excluded with
    its reason instead of refusing the whole table (its RVV would be a mean over fewer folds)."""
    folds = sorted({k[0] for k in desc})
    faithful, excluded, controls = [], {}, {}
    for arm in sorted({r["arm"] for r in rows}):
        why = control_reason(info.get(arm))
        if why:
            controls[arm] = why
            continue
        have = {str(r["fold"]) for r in rows if r["arm"] == arm and int(r.get("seed", 0)) == 0}
        miss = [f for f in folds if f not in have]
        if miss:
            excluded[arm] = f"no seed-0 score rows on fold(s) {miss}: the RVV is a mean over every fold with descriptors"
            continue
        faithful.append(arm)
    return faithful, excluded, controls


def _cmd_table(a) -> int:
    lim, rows, desc, geoms, info, files, src = _load_common(a)
    dv = list(desc.values())
    blk, _ = block_ids([d["t"] for d in dv], [d["clip"] for d in dv], [d["fold"] for d in dv], [d["view_type"] for d in dv], BLOCK_S)
    cen = census([np.nan if d.get("kappa") is None else d["kappa"] for d in dv], blk)
    faithful, excluded, controls = sort_arms(rows, desc, info)
    rep = {"set": a.set, "version": VERSION, "prereg_sha256": _sha(a.prereg), "prereg": str(a.prereg), "views": str(a.views),
           "views_sha256": files[0]["sha256"] if len(files) == 1 else [f["sha256"] for f in files], "views_files": files,
           "reference_depth": src, "limits": lim, "census": cen, "n_boot": a.n_boot, "seed": a.seed, "block_s": BLOCK_S,
           "block_sensitivity_s": list(BLOCK_SENS_S), "arms": {},
           "excluded": excluded, "controls": {},
           "views_subset_folds": [q.parent.name for q in sorted((Path(a.root) / "geometry").glob("*/census.json"))
                                  if json.loads(q.read_text()).get("views_subset")]}
    for arm in faithful:
        vt = view_table(rows, desc, arm)
        rep["arms"][arm] = {var: arm_report(vt, lim[var], geoms, var, n_boot=a.n_boot, seed=a.seed) for var in VARIANTS}
    for arm, why in controls.items():                                  # live controls: the same rule, never a faithful figure
        c = {"reason": why, "label": CONTROL_LABEL}
        try:
            vt = view_table(rows, desc, arm)
            c.update({var: arm_report(vt, lim[var], geoms, var, n_boot=a.n_boot, seed=a.seed) for var in VARIANTS})
        except (ValueError, KeyError) as e:
            c["not_computed"] = str(e)
        rep["controls"][arm] = c
    try:
        rep["seed_noise"] = seed_noise(rows, desc, geoms, lim[HEADLINE_VARIANT], faithful)
    except ValueError:
        rep["seed_noise"] = None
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
    lim, rows, desc, geoms, info, files, src = _load_common(a)
    var = a.variant
    for role, arm in [("candidate", a.cand), ("base", a.base)] + [("noise arm", x) for x in a.noise_arm]:
        why = control_reason(info.get(arm))
        if why:
            raise ValueError(f"the {role} {arm!r} is a control ({why}): it never enters a comparison")
    vc, vb = view_table(rows, desc, a.cand), view_table(rows, desc, a.base)
    if list(vc["key"]) != list(vb["key"]) or not np.array_equal(vc["counted"], vb["counted"]):
        raise ValueError("candidate and baseline differ in their view list: both come from the same descriptors")
    jb = np.flatnonzero(vb["counted"])                                  # the same counted set for both arms, by construction
    ic = jb
    pairs = list(jb)
    k, blk, st = vb["kappa"][jb], vb["block"][jb], vb["stratum"][jb]
    pc = {t: passes(vc[f"psnr_{var}"][ic], vc[f"lpips_{var}"][ic], lim[var], t) for t in TIERS_DB}
    pb = {t: passes(vb[f"psnr_{var}"][jb], vb[f"lpips_{var}"][jb], lim[var], t) for t in TIERS_DB}
    p, ht = HEADLINE_P, HEADLINE_TIER_DB
    bs = block_bootstrap(k, pc[ht], blk, st, geoms, p, n=a.n_boot, seed=a.seed, paired_with=pb[ht],
                         draw=vb["draw"][jb], draw_stratum=vb["draw_stratum"][jb])
    tier_diffs = {f"d{t:g}": rvv(monotone(reliability_table(k, pc[t], blk)), geoms, p)["rvv_units3"]
                  - rvv(monotone(reliability_table(k, pb[t], blk)), geoms, p)["rvv_units3"] for t in TIERS_DB}
    on = vb["view_type"][jb] == "on"
    onc = float(pc[ht][on].mean()) if on.any() else None
    onb = float(pb[ht][on].mean()) if on.any() else None
    sheet = None if a.sheet_agrees is None else (a.sheet_agrees == "yes")
    sn = seed_noise(rows, desc, geoms, lim[var], [a.cand, a.base] + list(a.noise_arm), variant=var)
    gen = bool(vc["generated"] or vb["generated"])
    lr = larger_rule(bs["diff_rvv"], bs["diff_rvv_ci"], sn["value"], tier_diffs, onc, onb, a.primary_verdict, sheet,
                     generated=gen)
    print(lr["printed"])
    print(json.dumps({"label": lr["label"], "failed": lr["failed"], "diff": bs["diff_rvv"], "ci": bs["diff_rvv_ci"],
                      "diff_kappa_star": bs["diff_kappa_star"], "diff_kappa_star_ci": bs["diff_kappa_star_ci"],
                      "tier_diffs": tier_diffs, "onpath_cand": onc, "onpath_base": onb, "n_pairs": len(pairs),
                      "seed_noise": sn["value"], "seed_noise_by_arm": sn["by_arm"], "generated": gen,
                      "cand": a.cand, "base": a.base, "variant": var, "note": LABEL}))
    return 0


def _fold_inputs(a):
    """Cameras of a fold scene, its lists, reference depth per frame (<depth>/<stem>.npy, K scaled to the map) and clips."""
    from afterframe.ingest.colmap_scene import load_colmap_scene, read_list
    scene_dir = Path(a.scene)
    if Path(a.out).name != str(a.fold):
        raise SystemExit(f"REFUSED: --out {a.out} must end in the fold name {a.fold!r}: `table` keys geometry by that folder "
                         "and descriptors by --fold, and the two must agree")
    sc = load_colmap_scene(scene_dir, images=a.images)
    lists = {vt: sorted(read_list(scene_dir / "lists" / f"{vt}.txt")) for vt in ("train", "on", "gap", "off")}
    sub = getattr(a, "views", None)
    if sub:
        want = list(dict.fromkeys(n for p in str(sub).split(",") if p for n in read_list(p)))
        known = {n for vt in ("on", "gap", "off") for n in lists[vt]}
        stray = [n for n in want if n not in known]
        if stray:
            raise SystemExit(f"REFUSED: --views names {len(stray)} view(s) outside the fold's test lists, e.g. {stray[:3]}")
        ws = set(want)
        for vt in ("on", "gap", "off"):
            lists[vt] = [n for n in lists[vt] if n in ws]
    need = [n for vt in ("train", "on", "gap", "off") for n in lists[vt]]
    gone = [n for n in need if not (Path(a.depth) / f"{Path(n).stem}.npy").exists()]
    if gone:
        raise SystemExit(f"REFUSED: {len(gone)} of {len(need)} reference depth map(s) missing under {a.depth} (train AND test views "
                         f"are needed), e.g. {gone[:3]}: run `holdout refdepth` over both lists first")
    fr = json.loads(Path(a.frames).read_text())
    by_file = {Path(f["file"]).name: f for f in fr["frames"]}
    nofr = [n for n in need if Path(n).name not in by_file]
    if nofr:
        raise SystemExit(f"REFUSED: {len(nofr)} view(s) not in {a.frames}, e.g. {nofr[:3]}")

    def cam(fname):
        i = sc.index(fname)
        d = np.load(Path(a.depth) / f"{Path(fname).stem}.npy").astype(np.float32)
        Kd = np.array(sc.K[i], dtype=np.float64)
        Kd[0] *= d.shape[1] / sc.width
        Kd[1] *= d.shape[0] / sc.height
        return Kd, np.asarray(sc.w2c[i], dtype=np.float64), d
    return sc, lists, by_file, cam


def depth_source(depth_dir) -> dict:
    """The reference-depth source a folder of maps names (holdout `refdepth` meta.json), the way holdout's masks record it."""
    mp = Path(depth_dir) / "meta.json"
    return json.loads(mp.read_text()).get("reference_depth") if mp.exists() else {"kind": "unknown", "folder": str(depth_dir)}


def _census_inputs(a, lists) -> dict:
    from afterframe.eval.holdout import sha256_lines
    views = [n for vt in ("on", "gap", "off") for n in lists[vt]]
    return {"fold": str(a.fold), "reference_depth": depth_source(a.depth), "depth": str(Path(a.depth).resolve()),
            "scene": str(Path(a.scene).resolve()), "views_subset": bool(getattr(a, "views", None)), "n_views": len(views),
            "list_sha256": {"train": sha256_lines(lists["train"]), "views": sha256_lines(views)}}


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
    blk, _ = block_ids([d["t"] for d in out], [d["clip"] for d in out], [d["fold"] for d in out], [d["view_type"] for d in out], BLOCK_S)
    cen = census([np.nan if d["kappa"] is None else d["kappa"] for d in out], blk)
    cen.update(_census_inputs(a, lists))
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
    from afterframe.eval.holdout import sha256_file
    ck = sha256_file(Path(a.ckpt) / "ckpt.pt")
    src = depth_source(a.depth)
    if src.get("kind") == "splat" and src.get("ckpt_sha256") not in (None, ck):
        raise SystemExit(f"REFUSED: the reference depth under {a.depth} comes from another splat ({src.get('run')}) than --ckpt "
                         f"{a.ckpt}: virtual views, masks and free space use ONE reference geometry (PREREG section 7)")
    sd = SplatDepth(SplatModel.from_run(a.ckpt, device=a.device))
    g = geometry_pass(tK, tW, tD, (w, h), lambda K, T, W, H: sd.depth(K, T, W, H), view_K=Kv, seed=a.seed, clip=clip,
                      device=a.device, train_names=lists["train"])
    out = Path(a.out) / f"geometry_s{a.seed}.npz"
    save_geometry(out, g)
    (Path(a.out) / f"geometry_s{a.seed}.json").write_text(json.dumps(dict(_census_inputs(a, lists), ckpt=str(Path(a.ckpt).resolve()),
                                                                          ckpt_sha256=ck, seed=int(a.seed)), indent=1))
    print(json.dumps({"fold": a.fold, "out": str(out), "shells": len(g["shell_vol"]), "positions": int(len(g["pos"])),
                      "free": int(np.asarray(g["pos_free"]).sum()), "coverage": g["coverage"]}))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m afterframe.eval.rvv", description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    for nm in ("limits", "table", "compare"):
        s = sp.add_parser(nm)
        s.add_argument("--root", required=True)
        s.add_argument("--views", required=True, help="views.json of `holdout score` (or a bare row list); several: comma-separated")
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
            s.add_argument("--noise-arm", action="append", default=[],
                           help="another arm whose leave4 seeds 0/1/2 enter the measured seed-noise floor (repeatable)")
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
        if nm == "census":
            s.add_argument("--views", default=None, help="comma-separated list file(s): describe only these test views (a smoke "
                                                        "subset; census.json then says views_subset)")
        if nm == "geometry":
            s.add_argument("--ckpt", required=True, help="run folder of the reference splat (SplatModel.from_run)")
            s.add_argument("--seed", type=int, default=SAMPLER_SEEDS[0])
    a = ap.parse_args(argv)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        fn = {"limits": _cmd_limits, "table": _cmd_table, "compare": _cmd_compare, "census": _cmd_census,
              "geometry": _cmd_geometry}[a.cmd]
        if a.cmd not in ("limits", "table", "compare"):
            return fn(a)
        try:
            return fn(a)
        except (ValueError, KeyError) as e:                               # refused input: never a partial result
            print(f"REFUSED: {e}", file=sys.stderr)
            return 2


if __name__ == "__main__":
    sys.exit(main())
