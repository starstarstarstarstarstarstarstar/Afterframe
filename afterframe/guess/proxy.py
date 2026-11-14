"""The viewer's reliability proxy (DESIGN.md section 1). viewer/src/guess.ts implements the same thing; both test the same
known answers.

kappa(eye) = min over filmed cameras i of |eye - c_i| / D_i, D_i = median rendered expected depth of camera i over pixels with
alpha >= 0.5 (256x144). Position only: a stand-in for the evaluator's per-ray kappa (afterframe/eval/rvv.py), not the same number.
r(kappa) = 1 - smoothstep(K0, K1, kappa); r = 1 exactly when kappa <= K0.
"""
import numpy as np

K0 = 0.025  # the measured frontier kappa* (stock 0.0226, cur 0.0275 colour-fitted)
K1 = 3 * K0  # r reaches 0 here
ALPHA_MIN = 0.5


def smoothstep(e0, e1, x):
    t = min(max((float(x) - e0) / (e1 - e0), 0.0), 1.0)
    return t * t * (3.0 - 2.0 * t)


def camera_depth(depth, alpha):
    """D_i: median of the expected depth over pixels with alpha >= 0.5; NaN when no pixel qualifies."""
    depth = np.asarray(depth, float)
    sel = np.asarray(alpha, float) >= ALPHA_MIN
    return float(np.median(depth[sel])) if sel.any() else float("nan")


def kappa(eye, centres, depths):
    """Smallest offset-over-depth from any filmed camera. Cameras with a non-finite or non-positive depth are ignored."""
    eye = np.asarray(eye, float).reshape(3)
    centres = np.asarray(centres, float).reshape(-1, 3)
    depths = np.asarray(depths, float).reshape(-1)
    if len(centres) != len(depths):
        raise ValueError(f"{len(centres)} centres but {len(depths)} depths")
    ok = np.isfinite(depths) & (depths > 0)
    if not ok.any():
        raise ValueError("no camera with a usable depth")
    return float(np.min(np.linalg.norm(centres[ok] - eye, axis=1) / depths[ok]))


def reliability(k):
    return float(1.0 - smoothstep(K0, K1, k))
