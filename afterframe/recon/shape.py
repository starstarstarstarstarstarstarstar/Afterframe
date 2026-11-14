"""Shape limit for splats: no long needles, no oversized splats (added 2026-11-12, "fix the walls"; NOT a preregistered switch).

Why. A splat seen end-on from every camera that filmed it can grow along the viewing direction for free: the photos only pin
down its footprint. From a new spot it shows as a spike pointing back at the filmed path, or as a large blob. Measured on the
owner's sideways clip (runs/make/owner_land1_thin2, 30,000 steps): 814 splats longer than a tenth of the scene scale, the
longest 78 scene units in a room about 10 across, all fully opaque; the library prunes such splats only while it is still
adding splats (the first half of the run).

The limit. A splat's longest axis may be at most
    max(NEEDLE_RATIO x its middle axis,  SHORT_SHARE x scene scale),
and no axis at all may be more than BIG_SHARE x scene scale.
So a flat patch (two long axes) is untouched, a short stroke may be as thin as it likes, and only a splat that is both long and
thin, or simply huge, is over the limit. scene_scale is the trainer's (1.1 x the largest camera distance from the path's centre).

Two uses of the same limit:
  needle_loss  : training penalty, the mean over splats of how far (in log units) the longest axis is over the limit;
  trim         : shorten the longest axis to the limit in a trained model (pack-time; changes nothing the limit allows)."""
from __future__ import annotations

import math

import torch

NEEDLE_RATIO = 10.0   # longest / middle axis above which a LONG splat counts as a needle
SHORT_SHARE = 0.01    # splats shorter than this share of the scene scale are never needles (about one camera spacing on the owner clip)
BIG_SHARE = 0.05      # longest axis above this share of the scene scale is oversized whatever its shape


def _axes(log_scales: torch.Tensor):
    """Shortest, middle and longest log axis of each splat, without a sort (this runs every training step)."""
    hi, lo = log_scales.amax(dim=1), log_scales.amin(dim=1)
    return lo, log_scales.sum(dim=1) - hi - lo, hi


def allowed_longest(log_scales: torch.Tensor, scene_scale: float) -> torch.Tensor:
    """[N] log of the longest axis each splat is allowed, from its own middle axis and the scene scale. log_scales: [N, 3]."""
    mid = _axes(log_scales)[1]
    return (mid + math.log(NEEDLE_RATIO)).clamp(min=math.log(SHORT_SHARE * scene_scale), max=math.log(BIG_SHARE * scene_scale))


def over_limit(log_scales: torch.Tensor, scene_scale: float) -> torch.Tensor:
    """[N] how far each splat is over the limit, in log units (0 = within it): the longest axis over its allowed length, plus
    any other axis over the size cap."""
    lo, mid, hi = _axes(log_scales)
    big = math.log(BIG_SHARE * scene_scale)
    lim = (mid + math.log(NEEDLE_RATIO)).clamp(min=math.log(SHORT_SHARE * scene_scale), max=big)
    return torch.relu(hi - lim) + torch.relu(mid - big) + torch.relu(lo - big)


def needle_loss(log_scales: torch.Tensor, scene_scale: float) -> torch.Tensor:
    """Mean over ALL splats of the excess; exactly 0 when every splat is within the limit. The gradient shortens the offending
    axes (and lets a needle's middle axis grow to meet the ratio); a splat within the limit gets no gradient."""
    return over_limit(log_scales, scene_scale).mean()


def trim(log_scales: torch.Tensor, scene_scale: float) -> tuple[torch.Tensor, int]:
    """Copy of log_scales brought within the limit (size cap on every axis, then the longest axis shortened to its allowed
    length); also how many splats were changed. Splats within the limit come back bit-identical."""
    changed = over_limit(log_scales, scene_scale) > 0
    out = log_scales.clamp(max=math.log(BIG_SHARE * scene_scale))
    lim = allowed_longest(out, scene_scale)
    top = out.max(dim=1)
    idx = torch.nonzero(top.values > lim)[:, 0]
    out[idx, top.indices[idx]] = lim[idx]
    out = torch.where(changed[:, None], out, log_scales)
    return out, int(changed.sum())
