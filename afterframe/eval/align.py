"""Frame alignment, capped test-camera refinement and colour fit — the same machinery for every method.

Frozen naming (docs/PLAN.md Evidence rules 3): "refined" = pose + colour is the headline variant; "raw" is
always reported beside it. The refinement moves test CAMERAS only (six numbers, <= 100 steps); the model is frozen.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import torch

MAX_REFINE_STEPS = 100
DEFAULT_LR = 0.001  # rad (rotation) / fraction of scene extent (translation). Chosen by the recovery test on garden (tests/test_methods_splat.py test d): 0.0005-0.002 recover >100% of a 0.5deg/0.5% knock, 0.005 only 68%.
DSSIM_WEIGHT = 0.2


# ---------------------------------------------------------------- similarity fit
def umeyama_sim3(src, dst):
    """Closed-form least squares dst ~= s * R @ src + t. src,dst (N,3). R is always a proper rotation."""
    src = np.asarray(src, dtype=np.float64)
    dst = np.asarray(dst, dtype=np.float64)
    if src.shape != dst.shape or src.ndim != 2 or src.shape[1] != 3 or len(src) < 3:
        raise ValueError(f"need two (N>=3,3) arrays, got {src.shape} {dst.shape}")
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    var_s = (xs ** 2).sum() / len(src)
    cov = xd.T @ xs / len(src)
    U, D, Vt = np.linalg.svd(cov)
    S = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        S[2, 2] = -1.0  # reflection -> nearest proper rotation
    R = U @ S @ Vt
    s = float((D * np.diag(S)).sum() / var_s)
    t = mu_d - s * R @ mu_s
    return s, R, t


@dataclass
class Sim3:
    """x_method = s * R @ x_ref + t  (maps REFERENCE-frame points into the method's frame)."""
    s: float
    R: np.ndarray
    t: np.ndarray
    rms_ref: float = float("nan")    # residual RMS of camera centres, in reference units
    rms_frac: float = float("nan")   # ... as a fraction of the reference scene extent
    n_used: int = 0

    def apply(self, pts):
        return self.s * np.asarray(pts) @ self.R.T + self.t


def _centres(c2w):
    return np.asarray(c2w, dtype=np.float64)[:, :3, 3]


def align_cameras(method_c2w, ref_c2w) -> Sim3:
    """Fit the reference->method similarity from TRAINING camera centres only (same cameras, same order).

    One robust pass: fit, drop the worst 10% residuals, refit on the rest. The reported residual is over the kept set.
    """
    m, r = _centres(method_c2w), _centres(ref_c2w)
    if m.shape != r.shape:
        raise ValueError(f"camera count mismatch {m.shape} vs {r.shape}")
    s, R, t = umeyama_sim3(r, m)
    res = np.linalg.norm(s * r @ R.T + t - m, axis=1)
    keep = res <= np.quantile(res, 0.9)
    if keep.sum() < 3:
        keep[:] = True
    s, R, t = umeyama_sim3(r[keep], m[keep])
    res = np.linalg.norm(s * r[keep] @ R.T + t - m[keep], axis=1) / s  # reference units
    rms = float(np.sqrt((res ** 2).mean()))
    extent = float(np.linalg.norm(r - r.mean(0), axis=1).max())
    return Sim3(s, R, t, rms, rms / extent, int(keep.sum()))


def ref_pose_in_method_frame(sim3: Sim3, ref_w2c) -> np.ndarray:
    """Reference world-to-camera (4,4) -> world-to-camera in the method frame, usable directly in `render`.

    Rotation is R @ R_ref, centre is s R c + t. The camera frame itself is unscaled, so intrinsics are unchanged.
    Depth values: the method's depth is in method units = s * reference units, so divide a method depth by
    sim3.s before comparing it with a reference depth.
    """
    c2w = np.linalg.inv(np.asarray(ref_w2c, dtype=np.float64))
    out = np.eye(4)
    out[:3, :3] = sim3.R @ c2w[:3, :3]
    out[:3, 3] = sim3.s * sim3.R @ c2w[:3, 3] + sim3.t
    return np.linalg.inv(out)


# ---------------------------------------------------------------- camera refinement
def _rodrigues(rv: torch.Tensor) -> torch.Tensor:
    th2 = (rv ** 2).sum() + 1e-12
    th = th2.sqrt()
    z = torch.zeros((), dtype=rv.dtype, device=rv.device)
    Kx = torch.stack([z, -rv[2], rv[1], rv[2], z, -rv[0], -rv[1], rv[0], z]).reshape(3, 3)
    I = torch.eye(3, dtype=rv.dtype, device=rv.device)
    return I + torch.sin(th) / th * Kx + (1 - torch.cos(th)) / th2 * (Kx @ Kx)


def delta_pose(params: torch.Tensor, extent: float) -> torch.Tensor:
    """(6,) [rotation vector (rad), translation / extent] -> 4x4 applied in front of w2c (camera-frame move)."""
    D = torch.eye(4, dtype=params.dtype, device=params.device)
    D = D.clone()
    D[:3, :3] = _rodrigues(params[:3])
    D[:3, 3] = params[3:] * extent
    return D


def _pose_change(w2c_a: np.ndarray, w2c_b: np.ndarray, extent: float) -> tuple[float, float]:
    a, b = np.linalg.inv(w2c_a), np.linalg.inv(w2c_b)
    Rrel = a[:3, :3].T @ b[:3, :3]
    ang = float(np.degrees(np.arccos(np.clip((np.trace(Rrel) - 1) / 2, -1, 1))))
    return ang, float(np.linalg.norm(a[:3, 3] - b[:3, 3]) / extent)


def _checksum(model) -> dict:
    out = {}
    for k, v in model.tensors().items():
        a = v.detach().contiguous().view(torch.int32) if v.element_size() == 4 else v.detach().contiguous().view(torch.uint8)
        out[k] = (tuple(v.shape), int(a.to(torch.int64).sum()), int((a.to(torch.int64).flatten()[::7] * 31).sum()))
    return out


def _loss(rgb, photo):
    from torchmetrics.functional.image import structural_similarity_index_measure as tm_ssim
    l1 = (rgb - photo).abs().mean()
    ds = (1.0 - tm_ssim(rgb.permute(2, 0, 1)[None], photo.permute(2, 0, 1)[None], data_range=1.0)) / 2.0
    return l1 + DSSIM_WEIGHT * ds


def refine_test_pose(model, K, w2c_init, photo, steps=MAX_REFINE_STEPS, lr=DEFAULT_LR):
    """Camera-only refinement. Six numbers on top of w2c_init, Adam, loss = L1 + 0.2 * D-SSIM (D-SSIM=(1-SSIM)/2)
    on the whole image against the photo. Frozen model (asserted). Returns (best-loss w2c, info); never worse
    than the start. steps > 100 raises. Needs model.differentiable."""
    if steps > MAX_REFINE_STEPS:
        raise ValueError(f"steps={steps} exceeds the cap of {MAX_REFINE_STEPS}")
    if not getattr(model, "differentiable", False):
        raise RuntimeError("refine_test_pose needs a differentiable method (model.differentiable is False); "
                           "score_variants reports pose_refinement: 'not available' for such methods")
    for k, v in model.tensors().items():
        if v.requires_grad:
            raise RuntimeError(f"model tensor {k!r} requires grad; the model must be frozen")
    before = _checksum(model)
    extent = model.scene_extent()
    w2c0 = np.asarray(w2c_init, dtype=np.float64)
    dev = photo.device
    W0 = torch.from_numpy(w2c0).float().to(dev)
    H, Wd = photo.shape[:2]
    params = torch.zeros(6, device=dev, requires_grad=True)
    opt = torch.optim.Adam([params], lr=lr)
    hist, best_loss, best_params = [], float("inf"), torch.zeros(6, device=dev)
    for _ in range(steps):
        out = model.render(K, delta_pose(params, extent) @ W0, Wd, H)
        loss = _loss(out["rgb"], photo)
        hist.append(float(loss.detach()))
        if hist[-1] < best_loss:
            best_loss, best_params = hist[-1], params.detach().clone()
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
    with torch.no_grad():
        final = float(_loss(model.render(K, delta_pose(params, extent) @ W0, Wd, H)["rgb"], photo))
    hist.append(final)
    if final < best_loss:
        best_loss, best_params = final, params.detach().clone()
    assert _checksum(model) == before, "model tensors changed during refinement"
    with torch.no_grad():
        w2c_best = (delta_pose(best_params, extent).double() @ torch.from_numpy(w2c0).to(dev)).cpu().numpy()
    deg, frac = _pose_change(w2c0, w2c_best, extent)
    info = {"rot_deg": deg, "trans_frac_extent": frac, "loss_start": hist[0], "loss_best": best_loss,
            "loss_history": hist, "lr": lr, "steps": steps}
    return w2c_best, info


# ---------------------------------------------------------------- colour
def fit_colour(render, photo, mask=None):
    """Least-squares affine colour map photo ~= render @ M.T + b over all pixels (or mask). Returns (M 3x3, b 3)."""
    r = render.reshape(-1, 3).double()
    p = photo.reshape(-1, 3).double()
    if mask is not None:
        m = mask.reshape(-1)
        r, p = r[m], p[m]
    if len(r) < 4:
        return torch.eye(3, dtype=torch.float64), torch.zeros(3, dtype=torch.float64)
    X = torch.cat([r, torch.ones(len(r), 1, dtype=r.dtype, device=r.device)], 1)
    sol = torch.linalg.lstsq(X.cpu(), p.cpu()).solution  # (4,3)
    return sol[:3].T.contiguous(), sol[3].contiguous()


def apply_colour(render, M, b):
    M, b = M.to(render.device).to(render.dtype), b.to(render.device).to(render.dtype)
    return (render @ M.T + b).clamp(0, 1)


# ---------------------------------------------------------------- the four variants
def score_variants(model, K, w2c_init, photo, mask=None, steps=MAX_REFINE_STEPS, lr=DEFAULT_LR, return_images=False):
    """PSNR (masked if mask given; colour fit uses the same mask) of raw / colour / pose / pose_colour.

    "refined" (= pose_colour) is the headline, "raw" is always reported beside it. A non-differentiable
    method gets pose := raw, pose_colour := colour and pose_refinement: "not available".
    """
    from afterframe.eval.metrics import masked_psnr
    Hh, Ww = photo.shape[:2]
    full = torch.ones(Hh, Ww, dtype=torch.bool, device=photo.device) if mask is None else mask
    raw = model.render(K, w2c_init, Ww, Hh)["rgb"].detach()
    M, b = fit_colour(raw, photo, mask)
    col = apply_colour(raw, M, b)
    res = {"raw": masked_psnr(raw, photo, full)[0], "colour": masked_psnr(col, photo, full)[0]}
    imgs = {"raw": raw, "colour": col}
    if getattr(model, "differentiable", False):
        w2c_ref, info = refine_test_pose(model, K, w2c_init, photo, steps, lr)
        pose = model.render(K, w2c_ref, Ww, Hh)["rgb"].detach()
        M2, b2 = fit_colour(pose, photo, mask)
        pc = apply_colour(pose, M2, b2)
        res |= {"pose": masked_psnr(pose, photo, full)[0], "pose_colour": masked_psnr(pc, photo, full)[0],
                "pose_refinement": "ok", "pose_info": info}
        res["refined"] = res["pose_colour"]
        imgs |= {"pose": pose, "pose_colour": pc}
    else:
        res |= {"pose": res["raw"], "pose_colour": res["colour"], "pose_refinement": "not available"}
        res["refined"] = res["pose_colour"]
        imgs |= {"pose": raw, "pose_colour": col}
    return (res, imgs) if return_images else res
