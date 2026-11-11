"""Reference geometry: which test pixels are "observed" by the training frames, and how novel the view is.

Pure geometry on tensors; takes depth maps as inputs and does not care where they came from (the depth SOURCE
must be named wherever a result is reported: "oracle" splat depth is the weakest rung of the ladder).

Conventions (match gsplat / OpenCV): w2c is 4x4 world-to-camera, camera looks along +z, K is 3x3 for the
resolution of that camera's depth map, depth is Z-DEPTH (camera-space z, not ray length), pixel (row i, col j)
has its centre at continuous coordinate (j+0.5, i+0.5). Depth lookup in training frames is NEAREST (floor of the
projected continuous coordinate), no bilinear blending, so no depth is invented across an occlusion edge.
Invalid depth = NaN, inf, or <= 0.

Definitions (frozen, docs/PREREG.md section 3):
- A training frame SEES a surface point X if X is in front of it, projects inside its image, and that frame's own
  depth at the pixel agrees with X's depth in that frame within `tol` (relative, |z - d| <= tol * d).
- OBSERVED = seen by >= min_views (2) training frames. UNOBSERVED = valid depth but fewer.
- UNKNOWN = the test pixel has no valid reference depth. It is in NO mask (neither observed nor unobserved).
- NOVELTY = smallest angle at X between the ray to the test camera centre and the ray to the centre of any
  training frame that sees X. Defined only where observed (NaN elsewhere).
"""
from __future__ import annotations

from typing import NamedTuple

import torch


class RefGeom(NamedTuple):
    observed: torch.Tensor     # (H,W) bool: valid depth and seen by >= min_views training frames
    n_views: torch.Tensor      # (H,W) int16: number of training frames that see X (0 where unknown)
    novelty_deg: torch.Tensor  # (H,W) float32: degrees, NaN where not observed
    unknown: torch.Tensor      # (H,W) bool: no valid reference depth (in no mask)


def _valid(d):
    return torch.isfinite(d) & (d > 0)


def observed_and_novelty(test_K, test_w2c, test_depth, train_Ks, train_w2cs, train_depths,
                         tol: float = 0.01, min_views: int = 2, chunk_pixels: int = 24_000_000,
                         device=None) -> RefGeom:
    """test_depth (H,W); train_depths: list of (h_i,w_i) tensors or one (N,h,w) tensor.

    Chunks over training frames so peak memory is about chunk_pixels * ~40 bytes regardless of N (default ~1 GB).
    """
    dev = torch.device(device) if device is not None else (test_depth.device if torch.is_tensor(test_depth) else "cpu")
    f64 = torch.float64
    td = torch.as_tensor(test_depth).to(dev, torch.float32)
    H, W = td.shape
    K = torch.as_tensor(test_K).to(dev, f64)
    w2c = torch.as_tensor(test_w2c).to(dev, f64)
    valid = _valid(td).reshape(-1)
    # surface points of the valid pixels (world frame)
    ii, jj = torch.meshgrid(torch.arange(H, device=dev), torch.arange(W, device=dev), indexing="ij")
    ii, jj = ii.reshape(-1)[valid], jj.reshape(-1)[valid]
    z = td.reshape(-1)[valid].to(f64)
    x = (jj.to(f64) + 0.5 - K[0, 2]) / K[0, 0] * z
    y = (ii.to(f64) + 0.5 - K[1, 2]) / K[1, 1] * z
    Xc = torch.stack([x, y, z], 1)
    R, t = w2c[:3, :3], w2c[:3, 3]
    Xw = (Xc - t) @ R                     # R^T (Xc - t)
    c_test = -(R.T @ t)
    P = Xw.shape[0]
    a = c_test[None] - Xw
    a_n = a.norm(dim=1)
    nviews = torch.zeros(P, dtype=torch.int16, device=dev)
    best = torch.full((P,), float("inf"), dtype=torch.float32, device=dev)

    N = len(train_w2cs)
    per = max(1, chunk_pixels // max(P, 1))
    for s in range(0, N, per):
        for n in range(s, min(N, s + per)):
            d = torch.as_tensor(train_depths[n]).to(dev, torch.float32)
            h, w = d.shape
            Kn = torch.as_tensor(train_Ks[n]).to(dev, f64)
            Tn = torch.as_tensor(train_w2cs[n]).to(dev, f64)
            Rn, tn = Tn[:3, :3], Tn[:3, 3]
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
            b = c_cam = -(Rn.T @ tn)
            bv = b[None] - Xw
            ang = torch.rad2deg(torch.atan2(torch.cross(a, bv, dim=1).norm(dim=1), (a * bv).sum(1)))
            ang = torch.where(sees, ang.to(torch.float32), torch.full_like(best, float("inf")))
            best = torch.minimum(best, ang)

    obs_p = nviews >= min_views
    n_views = torch.zeros(H * W, dtype=torch.int16, device=dev)
    n_views[valid.nonzero().squeeze(1)] = nviews
    observed = torch.zeros(H * W, dtype=torch.bool, device=dev)
    observed[valid.nonzero().squeeze(1)] = obs_p
    nov = torch.full((H * W,), float("nan"), dtype=torch.float32, device=dev)
    idx = valid.nonzero().squeeze(1)
    nov[idx[obs_p]] = best[obs_p]
    return RefGeom(observed.reshape(H, W), n_views.reshape(H, W), nov.reshape(H, W), (~valid).reshape(H, W))
