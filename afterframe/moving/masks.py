"""Which pixels count, which of them are moving, and the viewing-angle gap (PREREG section 21).

Counted = the copy's `covisible` mask of the fixed camera. Still background of a fixed camera = the per-pixel median
over all that camera's frames. A pixel at one instant is MOVING where its RGB colour (floats in [0,1]) is further than
T from that median, T = Euclidean distance in RGB. T is fixed ONCE on a made-up clip (`choose_T`, `python -m
afterframe.moving.masks --choose`) before any method is scored, then written here and never changed.
"""
from __future__ import annotations

import math

import numpy as np

# Fixed on the made-up clip (see docs/MOVING_DEV.md section 2), committed before any baseline or method was scored.
T_MOVING = 0.18
CLIP_SEED = 20261111


def still_background(images) -> np.ndarray:
    """Per-pixel median over an iterable of (H,W,3) float images -> (H,W,3) float32."""
    stack = np.stack([np.asarray(i, np.float32) for i in images])
    out = np.empty(stack.shape[1:], np.float32)
    for r in range(0, stack.shape[1], 40):  # row chunks keep the working set small
        out[r:r + 40] = np.median(stack[:, r:r + 40], axis=0)
    return out


def colour_distance(img: np.ndarray, background: np.ndarray) -> np.ndarray:
    return np.sqrt(((np.asarray(img, np.float32) - background) ** 2).sum(-1))


def moving_mask(img: np.ndarray, background: np.ndarray, T: float | None = None) -> np.ndarray:
    return colour_distance(img, background) > (T_MOVING if T is None else T)


def split_counted(counted: np.ndarray, moving: np.ndarray) -> dict:
    return {"all": counted, "still": counted & ~moving, "moving": counted & moving}


# ------------------------------------------------------------------------------------------------ pairing
def pair_time_ids(test_times, handheld_times) -> list[int]:
    """For each test time id, the handheld frame of the SAME time id (raises if one is missing)."""
    have = set(int(t) for t in handheld_times)
    out = []
    for t in test_times:
        if int(t) not in have:
            raise KeyError(f"no handheld frame at time id {t}")
        out.append(int(t))
    return out


def check_pairing(paired_ids, test_times) -> None:
    """The check that catches a shifted pairing: paired id must equal the test frame's own time id."""
    bad = [(p, t) for p, t in zip(paired_ids, test_times) if int(p) != int(t)]
    if bad:
        raise AssertionError(f"pairing is shifted for {len(bad)} frames, first (paired, test) = {bad[0]}")


# ------------------------------------------------------------------------------------------------ angle
def view_angle_deg(c2w_a: np.ndarray, c2w_b: np.ndarray) -> float:
    a, b = c2w_a[:3, 2], c2w_b[:3, 2]  # z = viewing direction (x right, y down, z forward)
    c = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


# ------------------------------------------------------------------------------------------------ made-up clip
def make_clip(n: int = 48, size: int = 96, square: int = 14, drift: float = 0.06, noise: float = 0.01,
              with_square: bool = True, seed: int = CLIP_SEED):
    """Made-up clip: still textured background + sensor-like noise + slow brightness drift (+ a bright square moving
    left to right when `with_square`). Returns (frames (n,H,W,3), truth (n,H,W) bool of the square)."""
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[0:size, 0:size] / size
    bg = np.stack([0.5 + 0.25 * np.sin(9 * xx + 3 * yy), 0.45 + 0.2 * np.cos(7 * yy - 2 * xx), 0.4 + 0.2 * np.sin(5 * (xx + yy))], -1)
    bg = np.clip(bg + 0.08 * rng.standard_normal((size, size, 1)), 0, 1).astype(np.float32)
    frames, truth = [], []
    for t in range(n):
        g = 1.0 + drift * math.sin(2 * math.pi * t / n)
        f = bg * g
        m = np.zeros((size, size), bool)
        if with_square:
            x0 = int((size - square) * t / (n - 1))
            y0 = size // 3
            f[y0:y0 + square, x0:x0 + square] = np.array([0.9, 0.2, 0.15], np.float32)
            m[y0:y0 + square, x0:x0 + square] = True
        f = f + noise * rng.standard_normal(f.shape).astype(np.float32)
        frames.append(np.clip(f, 0, 1).astype(np.float32))
        truth.append(m)
    return np.stack(frames), np.stack(truth)


def clip_scores(T: float, n: int = 48, seed: int = CLIP_SEED) -> dict:
    """Precision / recall of "moving" against the known square at threshold T, and the share of a pure-drift control
    clip (no square, same noise and drift) that lands in "moving"."""
    fr, tr = make_clip(n=n, seed=seed)
    bg = still_background(fr)
    mv = np.stack([moving_mask(f, bg, T) for f in fr])
    tp = float((mv & tr).sum())
    prec = tp / max(1.0, float(mv.sum()))
    rec = tp / max(1.0, float(tr.sum()))
    cf, _ = make_clip(n=n, with_square=False, seed=seed + 1)
    cbg = still_background(cf)
    cmv = np.stack([moving_mask(f, cbg, T) for f in cf])
    return {"T": T, "precision": prec, "recall": rec, "f1": 2 * prec * rec / max(1e-9, prec + rec),
            "drift_control_moving_share": float(cmv.mean())}


def choose_T(grid=None) -> tuple[float, list[dict]]:
    """Rule fixed before running it: the midpoint of the grid range whose F1 is within 0.001 of the best F1 (the middle of
    the flat top, not its edge), snapped to the grid."""
    grid = grid if grid is not None else [round(x, 3) for x in np.arange(0.02, 0.60, 0.01)]
    rows = [clip_scores(float(T)) for T in grid]
    top = max(r["f1"] for r in rows)
    ts = [r["T"] for r in rows if r["f1"] >= top - 1e-3]
    mid = (min(ts) + max(ts)) / 2
    return min((r["T"] for r in rows), key=lambda t: abs(t - mid)), rows


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--choose", action="store_true")
    a = ap.parse_args()
    if a.choose:
        T, rows = choose_T()
        for r in rows[::4]:
            print({k: round(v, 4) for k, v in r.items()})
        print("best", {k: round(v, 4) for k, v in clip_scores(T).items()})
        print("T_MOVING currently", T_MOVING, "| T chosen by the grid", T)


if __name__ == "__main__":
    main()
