"""Paired scene bootstrap, seed noise, and the pre-registered verdict table (docs/PREREG.md section 10)."""
from __future__ import annotations

import math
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
    if not (np.isfinite(c).all() and np.isfinite(b).all()):
        raise ValueError("non-finite scene scores (NaN or inf): cap PSNR per image with metrics.cap_psnr "
                         "and handle empty masks before bootstrapping")
    if n < 1:
        raise ValueError("need at least one resample")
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
    if v.ndim != 1 or v.size < 2:
        raise ValueError("need >= 2 seeds (a flat list of values)")
    if not np.isfinite(v).all():
        raise ValueError("non-finite value among the seeds")
    return float(v.std(ddof=1))


def _finite(value, name: str) -> float:
    if value is None or isinstance(value, bool) or not math.isfinite(float(value)):
        raise ValueError(f"{name} must be a finite number, got {value!r}")
    return float(value)


def verdict(primary: BootResult, onpath: BootResult, lpips_diff: float, noise_sigma: float) -> dict:
    """The verdict table of docs/PREREG.md section 10. The label is the FIRST row that applies.

    primary: bootstrap of (cand - base) masked PSNR, observed & novelty >= 15 deg, OFF-PATH test images.
    onpath:  bootstrap of (cand - base) masked PSNR, observed & novelty < 5 deg, ON-PATH test images.
    lpips_diff: scene-mean masked LPIPS on the primary mask, cand minus base (> 0 = worse than the baseline).
    noise_sigma: seed noise in dB (PREREG section 11). REQUIRED: without it no label can be given.

    Rows: 1 |gain| <= 2 sigma -> "no difference" · 2 lower bound > 0, gain >= 0.5 dB, both guards hold ->
    "better" · 3 the same but a guard fails -> "mixed (<which guard>)" · 4 upper bound < 0 -> "worse" ·
    5 anything else -> "no difference". With fewer than MIN_SCENES scenes behind the primary number or the
    guard, every label is prefixed "underpowered: " and row 2 reads "underpowered: candidate ahead" —
    "better" is never returned.
    Any NaN / infinite / missing input raises: a verdict is never computed around a hole.
    """
    gain = _finite(primary.mean_diff, "primary.mean_diff")
    lo = _finite(primary.lo, "primary.lo")
    hi = _finite(primary.hi, "primary.hi")
    on = _finite(onpath.mean_diff, "onpath.mean_diff")
    ld = _finite(lpips_diff, "lpips_diff")
    sigma = _finite(noise_sigma, "noise_sigma")
    if sigma < 0:
        raise ValueError(f"noise_sigma must be >= 0, got {sigma}")
    if primary.n_scenes < 1 or onpath.n_scenes < 1:
        raise ValueError("a verdict needs at least one scene behind each number")

    lower_ok = lo > 0
    gain_ok = gain >= MIN_GAIN_DB
    onpath_ok = on >= -ONPATH_MAX_LOSS_DB
    lpips_ok = ld <= 0
    within_noise = abs(gain) <= SEED_SIGMAS * sigma
    failed = [name for name, ok in (("on-path guard", onpath_ok), ("LPIPS guard", lpips_ok)) if not ok]
    if within_noise:
        row, label = 1, "no difference"
    elif lower_ok and gain_ok and not failed:
        row, label = 2, "better"
    elif lower_ok and gain_ok:
        row, label = 3, f"mixed ({', '.join(failed)})"
    elif hi < 0:
        row, label = 4, "worse"
    else:
        row, label = 5, "no difference"
    under = bool(primary.underpowered or onpath.underpowered
                 or primary.n_scenes < MIN_SCENES or onpath.n_scenes < MIN_SCENES)
    if under:
        label = "underpowered: " + ("candidate ahead" if row == 2 else label)
    return {
        "verdict": label,
        "row": row,
        "failed_guards": failed,
        "gain_db": gain,
        "interval": (lo, hi),
        "checks": {"lower_bound_gt_0": lower_ok, "gain_ge_0.5": gain_ok,
                   "onpath_not_worse_than_0.5": onpath_ok, "lpips_not_other_way": lpips_ok,
                   "outside_seed_noise": not within_noise},
        "underpowered": under,
        "n_scenes": {"primary": primary.n_scenes, "onpath": onpath.n_scenes},
    }
