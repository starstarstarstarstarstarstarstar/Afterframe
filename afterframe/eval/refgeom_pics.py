"""PNG per test photo: photo | novelty map (fixed 0-60 deg scale, unobserved = magenta, unknown = black) | depth."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
from PIL import Image


def ramp(t):
    t = np.clip(t, 0, 1)[..., None]
    c0, c1, c2 = np.array([0.0, 0.9, 0.2]), np.array([1.0, 0.9, 0.0]), np.array([0.9, 0.1, 0.0])  # green->yellow->red
    return np.where(t < .5, c0 + (c1 - c0) * (t * 2), c1 + (c2 - c1) * (t * 2 - 1))


def make(scene_dir, root, split, names, out):
    for n in names:
        s = Path(n).stem
        z = np.load(Path(root) / split / f"{s}.npz")
        nov, unk = z["novelty_deg"], z["unknown"]
        d = np.load(Path(root) / "depth_oracle" / f"{s}.npy")
        photo = np.asarray(Image.open(Path(scene_dir) / "images_4" / n).convert("RGB")) / 255.0
        m = ramp(np.nan_to_num(nov) / 60.0)
        m[~z["observed"]] = [1.0, 0.0, 1.0]
        m[unk] = 0.0
        dv = np.where(np.isfinite(d), d, np.nan)
        lo, hi = np.nanpercentile(dv, 2), np.nanpercentile(dv, 98)
        g = np.nan_to_num((dv - lo) / (hi - lo), nan=0.0)
        dimg = np.stack([g] * 3, -1)
        dimg[~np.isfinite(d)] = [0, 0, 0.3]
        row = np.concatenate([photo, m, dimg], 1)
        Image.fromarray((row * 255 + .5).astype(np.uint8)).save(Path(out) / f"{split}_{s}.png")


if __name__ == "__main__":
    scene_dir, root, split, out, *names = sys.argv[1:]
    Path(out).mkdir(parents=True, exist_ok=True)
    make(scene_dir, root, split, names, out)
