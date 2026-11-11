"""Do-nothing baselines (docs/PREREG.md section 9): floor, N0, N1, N1x4. All implement the Method interface with
`differentiable = False`. None of them ever touches a test photo: they get training photos and poses only.

All poses (train_c2w, the w2c passed to render) are in ONE frame - the frame of the model whose depth N1 uses.
`depth_source` is a parameter (PREREG's N1 uses the BASELINE's depth; today that is stock-refposes, step 14 swaps it).
"""
from __future__ import annotations

import numpy as np
import torch

from afterframe.methods.base import Method

AXIS_DEG_PLUS = 60.0   # FROZEN: score = axis angle (deg) + 60 * (centre distance / scene extent)
DEPTH_TOL = 0.05       # FROZEN: N1 pixel valid if the depth at the source frame agrees within 5%


def _tt(x, device, dtype=torch.float32):
    return torch.as_tensor(np.asarray(x) if not isinstance(x, torch.Tensor) else x).to(device=device, dtype=dtype)


class SplatDepth:
    """Depth source: expected z-depth of a SplatModel (method units), NaN where accumulated alpha < alpha_min."""

    def __init__(self, model, alpha_min: float = 0.5):
        self.model, self.alpha_min = model, alpha_min

    @torch.no_grad()
    def depth(self, K, w2c, W, H):
        from afterframe.recon.render_depth import render_depth
        dev = self.model.device
        d, al = render_depth(self.model.splats, _tt(w2c, dev)[None], _tt(K, dev)[None], int(W), int(H), self.model.sh_degree)
        return torch.where(al >= self.alpha_min, d, torch.full_like(d, float("nan")))


class FloorNull(Method):
    """A flat image of the training images' mean colour."""
    differentiable = False

    def __init__(self, train_names, train_c2w, train_mean_rgb, device="cpu"):
        self.train_names, self.train_c2w = list(train_names), np.asarray(train_c2w)
        self.mean = torch.as_tensor(train_mean_rgb, dtype=torch.float32).reshape(3).to(device)
        self.device = device

    def render(self, K, w2c, width, height):
        rgb = self.mean[None, None].expand(int(height), int(width), 3).contiguous()
        one = torch.ones(int(height), int(width), device=self.device)
        return {"rgb": rgb, "alpha": one, "claimed": one.bool()}


def nearest_order(train_c2w, w2c, extent, k=None):
    """Training frames sorted by (axis angle in degrees) + 60 * (centre distance / extent). Poses only."""
    c2w = np.asarray(train_c2w, dtype=np.float64)
    q = np.linalg.inv(np.asarray(w2c, dtype=np.float64))
    cos = np.clip(c2w[:, :3, 2] @ q[:3, 2], -1, 1)
    score = np.degrees(np.arccos(cos)) + AXIS_DEG_PLUS * np.linalg.norm(c2w[:, :3, 3] - q[:3, 3], axis=1) / extent
    order = np.argsort(score, kind="stable")
    return (order if k is None else order[:k]), score


class _FrameNull(Method):
    differentiable = False

    def __init__(self, train_names, train_c2w, train_K, images, extent=None, device="cpu"):
        """images: callable name -> (H,W,3) float tensor of the TRAINING photo (never a test photo)."""
        self.train_names, self.train_c2w = list(train_names), np.asarray(train_c2w)
        self.train_K = np.asarray(train_K)
        self.images, self.device = images, device
        self._extent = float(extent) if extent is not None else self.scene_extent()
        self._cache = {}

    def photo(self, i):
        if i not in self._cache:
            if len(self._cache) > 40:
                self._cache.pop(next(iter(self._cache)))
            self._cache[i] = self.images(self.train_names[i]).to(self.device).float()
        return self._cache[i]


class NearestFrame(_FrameNull):
    """N0: the nearest training frame, shown as it is ("just watch the video")."""

    def render(self, K, w2c, width, height):
        i = int(nearest_order(self.train_c2w, w2c, self._extent, 1)[0][0])
        rgb = self.photo(i)
        if tuple(rgb.shape[:2]) != (int(height), int(width)):
            raise ValueError("N0 shows a frame as is: render size must equal the training photo size")
        one = torch.ones(int(height), int(width), device=self.device)
        return {"rgb": rgb, "alpha": one, "claimed": one.bool(), "source_index": i}


class Reprojected(_FrameNull):
    """N1 (n_frames=1) / N1x4 (n_frames=4): nearest frame(s) re-projected through `depth_source`'s depth at the test
    pose. A pixel is valid when it lands inside the frame and the depth source's depth AT THAT FRAME agrees within 5%.
    First valid wins, nearest first. Invalid pixels: claimed False, rgb = fallback colour (training mean)."""

    def __init__(self, train_names, train_c2w, train_K, images, depth_source, train_mean_rgb, n_frames=1,
                 tol=DEPTH_TOL, extent=None, device="cpu"):
        super().__init__(train_names, train_c2w, train_K, images, extent, device)
        self.depth_source, self.n_frames, self.tol = depth_source, n_frames, tol
        self.mean = torch.as_tensor(train_mean_rgb, dtype=torch.float32).reshape(3).to(device)
        self._dcache = {}

    def _train_depth(self, i, W, H):
        if i not in self._dcache:
            if len(self._dcache) > 40:
                self._dcache.pop(next(iter(self._dcache)))
            self._dcache[i] = self.depth_source.depth(self.train_K[i], np.linalg.inv(self.train_c2w[i]), W, H)
        return self._dcache[i]

    def render(self, K, w2c, width, height):
        W, H, dev = int(width), int(height), self.device
        Kt, Tt = _tt(K, dev), _tt(w2c, dev)
        D = self.depth_source.depth(K, w2c, W, H).to(dev)
        ok_d = torch.isfinite(D)
        v, u = torch.meshgrid(torch.arange(H, device=dev) + 0.5, torch.arange(W, device=dev) + 0.5, indexing="ij")
        z = torch.nan_to_num(D, nan=1.0)
        cam = torch.stack([(u - Kt[0, 2]) / Kt[0, 0] * z, (v - Kt[1, 2]) / Kt[1, 1] * z, z, torch.ones_like(z)], -1)
        world = cam @ torch.linalg.inv(Tt).T                              # (H,W,4)
        rgb = self.mean[None, None].expand(H, W, 3).clone()
        valid_all = torch.zeros(H, W, dtype=torch.bool, device=dev)
        src = []
        for i in nearest_order(self.train_c2w, w2c, self._extent, self.n_frames)[0]:
            i = int(i)
            Ks, Ts = _tt(self.train_K[i], dev), _tt(np.linalg.inv(self.train_c2w[i]), dev)
            pc = world @ Ts.T
            zs = pc[..., 2]
            us = Ks[0, 0] * pc[..., 0] / zs.clamp(min=1e-9) + Ks[0, 2]
            vs = Ks[1, 1] * pc[..., 1] / zs.clamp(min=1e-9) + Ks[1, 2]
            inside = ok_d & (zs > 1e-6) & (us >= 0) & (us < W) & (vs >= 0) & (vs < H)
            D0 = self._train_depth(i, W, H)
            D0f = torch.nan_to_num(D0, nan=0.0)[None, None]
            grid = torch.stack([us / W * 2 - 1, vs / H * 2 - 1], -1)[None]
            d_at = torch.nn.functional.grid_sample(D0f, grid, mode="nearest", padding_mode="border", align_corners=False)[0, 0]
            have = torch.nn.functional.grid_sample(torch.isfinite(D0).float()[None, None], grid, mode="nearest",
                                                   padding_mode="border", align_corners=False)[0, 0] > 0.5
            agree = have & (d_at > 0) & ((zs - d_at).abs() / d_at.clamp(min=1e-9) <= self.tol)
            valid = inside & agree & ~valid_all
            photo = self.photo(i)
            if tuple(photo.shape[:2]) != (H, W):
                raise ValueError("training photo size differs from the render size")
            samp = torch.nn.functional.grid_sample(photo.permute(2, 0, 1)[None], grid, mode="bilinear",
                                                   padding_mode="border", align_corners=False)[0].permute(1, 2, 0)
            rgb = torch.where(valid[..., None], samp, rgb)
            valid_all = valid_all | valid
            src.append(i)
        return {"rgb": rgb, "alpha": valid_all.float(), "claimed": valid_all, "source_indices": src}


class PhotoMethod(Method):
    """Instrument check only: returns a given photo (optionally shifted) as if it were a method's render."""
    differentiable = False

    def __init__(self, photo, shift_px=0):
        self.photo, self.shift = photo, int(shift_px)
        self.train_names, self.train_c2w = [], np.zeros((0, 4, 4))

    def render(self, K, w2c, width, height):
        p = self.photo
        if self.shift:
            p = torch.roll(p, shifts=(0, self.shift), dims=(0, 1))
            p[:, : self.shift] = p[:, self.shift: self.shift + 1]     # replicate the edge instead of wrapping
        one = torch.ones(p.shape[:2], device=p.device)
        return {"rgb": p, "alpha": one, "claimed": one.bool()}
