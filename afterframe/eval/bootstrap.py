"""Paired scene bootstrap, seed noise, and the pre-registered four-part verdict."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

# All thresholds frozen — docs/PREREG.md (values from docs/PLAN.md "The one number").
MIN_GAIN_DB = 0.5          # frozen — docs/PREREG.md
ONPATH_MAX_LOSS_DB = 0.5   # frozen — docs/PREREG.md
CI_LEVEL = 0.95            # frozen — docs/PREREG.md
MIN_SCENES = 8             # frozen — docs/PREREG.md
SEED_SIGMAS = 2.0          # frozen — docs/PREREG.md


@dataclass
class BootResult:
    mean_diff: float
    lo: float
    hi: float
    n_scenes: int
    underpowered: bool


def paired_bootstrap(cand, base, n: int = 10000, seed: int = 0) -> BootResult:
    """Resample scenes with replacement; mean of (cand - base); 95% percentile interval."""
    c = np.asarray(cand, float)
    b = np.asarray(base, float)
    if c.shape != b.shape or c.ndim != 1 or len(c) == 0:
        raise ValueError("cand and base must be equal-length 1-D, non-empty")
    if np.isnan(c).any() or np.isnan(b).any():
        raise ValueError("NaN scene scores: handle empty masks before bootstrapping")
    d = c - b
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(d), size=(n, len(d)))
    means = d[idx].mean(1)
    a = (1 - CI_LEVEL) / 2 * 100
    lo, hi = np.percentile(means, [a, 100 - a])
    return BootResult(float(d.mean()), float(lo), float(hi), len(d), len(d) < MIN_SCENES)


def seed_noise(values_by_seed) -> float:
    """Standard deviation (ddof=1) across seeds. A gap under 2 sigma is 'no difference'."""
    v = np.asarray(values_by_seed, float)
    if v.size < 2:
        raise ValueError("need >= 2 seeds")
    return float(v.std(ddof=1))


def verdict(primary: BootResult, onpath: BootResult, lpips_diff: float, noise_sigma: float | None = None) -> dict:
    """The plan's four-part rule.

    primary: bootstrap of (cand - base) masked PSNR, observed & novelty >= 15 deg (dB, higher better).
    onpath:  bootstrap of (cand - base) masked PSNR in the 0-5 deg band.
    lpips_diff: scene-mean masked LPIPS of cand minus base (lower is better; > 0 = points the other way).
    noise_sigma: optional seed-noise sigma; a |gain| < 2 sigma is 'no difference'.
    """
    gain = primary.mean_diff
    lower_ok = primary.lo > 0
    gain_ok = gain >= MIN_GAIN_DB
    onpath_ok = onpath.mean_diff >= -ONPATH_MAX_LOSS_DB
    lpips_ok = not (lpips_diff > 0)
    within_noise = noise_sigma is not None and abs(gain) < SEED_SIGMAS * noise_sigma
    psnr_better = lower_ok and gain_ok and onpath_ok and not within_noise
    if psnr_better and lpips_ok:
        v = "better"
    elif psnr_better and not lpips_ok:
        v = "mixed"
    elif primary.hi < 0 and not within_noise:
        v = "worse"
    else:
        v = "no difference"
    return {
        "verdict": v,
        "gain_db": gain,
        "interval": (primary.lo, primary.hi),
        "checks": {"lower_bound_gt_0": lower_ok, "gain_ge_0.5": gain_ok,
                   "onpath_not_worse_than_0.5": onpath_ok, "lpips_not_other_way": lpips_ok,
                   "outside_seed_noise": not within_noise},
        "underpowered": primary.underpowered,
    }
