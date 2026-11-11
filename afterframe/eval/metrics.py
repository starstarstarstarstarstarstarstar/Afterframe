"""Masked image metrics. Maths comes from torchmetrics / lpips; custom code is only masks.

Images: float32 torch tensors in [0,1], shape (H,W,3). Masks: bool tensors (H,W).
"""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
import torch
from torchmetrics.functional.image import (
    peak_signal_noise_ratio,
    structural_similarity_index_measure,
)

# Band edges in degrees — frozen — docs/PREREG.md (docs/PLAN.md "The one number").
BAND_EDGES = (0.0, 5.0, 15.0, 30.0, 60.0, float("inf"))
BAND_NAMES = ("0-5", "5-15", "15-30", "30-60", "60+")
MIN_BAND_FRAC = 0.02  # frozen — docs/PREREG.md


def check_image(x: torch.Tensor, name: str = "image") -> None:
    if not isinstance(x, torch.Tensor) or x.ndim != 3 or x.shape[-1] != 3:
        raise ValueError(f"{name}: need a (H,W,3) tensor, got {getattr(x, 'shape', type(x))}")
    if not x.dtype.is_floating_point:
        raise ValueError(f"{name}: need a float tensor in [0,1], got dtype {x.dtype}")
    if x.numel() and (float(x.min()) < 0.0 or float(x.max()) > 1.0):
        raise ValueError(f"{name}: values outside [0,1] (min {float(x.min()):.3f}, max {float(x.max()):.3f})")


def check_same_size(a: torch.Tensor, b: torch.Tensor) -> None:
    """Raise on any size mismatch. Never resize or crop silently."""
    if tuple(a.shape) != tuple(b.shape):
        raise ValueError(f"size mismatch: {tuple(a.shape)} vs {tuple(b.shape)}")


def _check_mask(mask: torch.Tensor, img: torch.Tensor) -> None:
    if mask.dtype != torch.bool or tuple(mask.shape) != tuple(img.shape[:2]):
        raise ValueError(f"mask must be bool (H,W)={tuple(img.shape[:2])}, got {mask.dtype} {tuple(mask.shape)}")


def load_image(path, background=None) -> torch.Tensor:
    """Load an image as float32 (H,W,3) in [0,1]. Refuses ambiguity.

    RGBA files need an explicit `background` (r,g,b in [0,1]) — raises otherwise.
    16-bit PNGs are scaled by 65535, 8-bit by 255; anything else raises.
    """
    import cv2

    arr = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if arr is None:
        raise ValueError(f"cannot read image {path}")
    if arr.dtype == np.uint8:
        x = arr.astype(np.float32) / 255.0
    elif arr.dtype == np.uint16:
        x = arr.astype(np.float32) / 65535.0
    else:
        raise ValueError(f"{path}: unsupported dtype {arr.dtype}")
    if x.ndim == 2:
        x = np.stack([x] * 3, -1)
    elif x.shape[2] == 4:
        if background is None:
            raise ValueError(f"{path}: RGBA image needs an explicit background colour")
        bg = np.asarray(background, dtype=np.float32).reshape(3)
        if bg.min() < 0 or bg.max() > 1:
            raise ValueError("background must be in [0,1]")
        a = x[..., 3:4]
        rgb = x[..., 2::-1]  # BGR -> RGB (drop alpha)
        x = rgb * a + bg[None, None, :] * (1 - a)
    elif x.shape[2] == 3:
        x = x[..., ::-1]
    else:
        raise ValueError(f"{path}: unsupported channel count {x.shape[2]}")
    t = torch.from_numpy(np.ascontiguousarray(x)).float()
    check_image(t, str(path))
    return t


def _prep(pred, gt, mask):
    check_image(pred, "pred")
    check_image(gt, "gt")
    check_same_size(pred, gt)
    _check_mask(mask, pred)


def masked_psnr(pred, gt, mask) -> tuple[float, int]:
    """torchmetrics PSNR (data_range 1.0) over masked pixels only. Returns (psnr_db, n_pixels).

    Empty mask -> (nan, 0). Identical pixels -> inf (torchmetrics behaviour); callers cap if needed.
    """
    _prep(pred, gt, mask)
    n = int(mask.sum())
    if n == 0:
        return float("nan"), 0
    p = pred[mask].reshape(-1)
    g = gt[mask].reshape(-1)
    v = peak_signal_noise_ratio(p, g, data_range=1.0)
    return float(v), n


def masked_ssim(pred, gt, mask) -> tuple[float, int]:
    """torchmetrics SSIM map (return_full_image) averaged over the mask. Empty -> (nan, 0)."""
    _prep(pred, gt, mask)
    n = int(mask.sum())
    if n == 0:
        return float("nan"), 0
    p = pred.permute(2, 0, 1)[None].float()
    g = gt.permute(2, 0, 1)[None].float()
    _, full = structural_similarity_index_measure(p, g, data_range=1.0, return_full_image=True)
    m = mask[None, None].to(full.device)
    return float(full.mean(1, keepdim=True)[m].mean()), n


@lru_cache(maxsize=4)
def _lpips_model(net: str, device: str):
    import lpips

    m = lpips.LPIPS(net=net, spatial=True, verbose=False).to(device).eval()
    for q in m.parameters():
        q.requires_grad_(False)
    return m


def lpips_map(pred, gt, net: str = "vgg", device: str | None = None) -> torch.Tensor:
    """Per-pixel LPIPS map (H,W) on CPU."""
    check_image(pred, "pred")
    check_image(gt, "gt")
    check_same_size(pred, gt)
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    m = _lpips_model(net, device)
    p = (pred.permute(2, 0, 1)[None].float() * 2 - 1).to(device)
    g = (gt.permute(2, 0, 1)[None].float() * 2 - 1).to(device)
    with torch.no_grad():
        d = m(p, g)
    return d[0, 0].cpu()


def masked_lpips(pred, gt, mask, net: str = "vgg", device: str | None = None) -> tuple[float, int]:
    """lpips.LPIPS(net, spatial=True) per-pixel map averaged over the mask. Empty -> (nan, 0)."""
    _prep(pred, gt, mask)
    n = int(mask.sum())
    if n == 0:
        return float("nan"), 0
    d = lpips_map(pred, gt, net, device)
    return float(d[mask.cpu()].mean()), n


def apply_refusal(pred, refuse_mask, train_mean_rgb) -> torch.Tensor:
    """Refused pixels become the training images' mean colour (refusing cannot gain score)."""
    check_image(pred, "pred")
    _check_mask(refuse_mask, pred)
    c = torch.as_tensor(train_mean_rgb, dtype=pred.dtype).reshape(3)
    if float(c.min()) < 0 or float(c.max()) > 1:
        raise ValueError("train_mean_rgb must be in [0,1]")
    out = pred.clone()
    out[refuse_mask] = c.to(out.device)
    return out


def band_of(novelty_deg: float) -> int:
    """Band index 0..4 for edges 0-5, 5-15, 15-30, 30-60, >=60 (lower edge inclusive)."""
    if novelty_deg is None or (isinstance(novelty_deg, float) and math.isnan(novelty_deg)) or novelty_deg < 0:
        raise ValueError(f"bad novelty angle {novelty_deg}")
    for i in range(len(BAND_NAMES)):
        if BAND_EDGES[i] <= novelty_deg < BAND_EDGES[i + 1]:
            return i
    raise ValueError(f"bad novelty angle {novelty_deg}")


def image_counts_in_band(mask_band, min_frac: float = MIN_BAND_FRAC) -> bool:
    """A photo counts in a band only if >= min_frac of ALL its pixels are in the band mask."""
    mb = torch.as_tensor(mask_band)
    if mb.dtype != torch.bool or mb.numel() == 0:
        raise ValueError("mask_band must be a non-empty bool tensor")
    return bool(mb.float().mean() >= min_frac)
