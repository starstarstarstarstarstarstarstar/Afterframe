"""PSNR table for the snap-alignment check (step 17). Reads the PNGs written by tools/shot_viewer.mjs snap.
Matching: canvas render vs the photo drawn on the same rectangle. Controls: photo of the frame 10 further along;
the same photo shifted 8 px (np.roll-free: both crops are trimmed by 8 px so no wrapped pixels are compared)."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

D = Path(sys.argv[1] if len(sys.argv) > 1 else "runs/bundle_garden/shots17")
idx = [0, 30, 60, 90, 120, 150]


def load(n):
    return np.asarray(Image.open(D / n).convert("RGB"), np.float64) / 255.0


def psnr(a, b):
    m = ((a - b) ** 2).mean()
    return 10 * np.log10(1.0 / m)


print(f"{'frame':>5} {'match':>7} {'+10':>7} {'shift8':>7} {'match-ctl+10':>13} {'match-shift8':>13}")
worst = 1e9
for i in idx:
    r, p, p10 = load(f"render_{i}.png"), load(f"photo_{i}.png"), load(f"photo_{i}_plus10.png")
    m = psnr(r, p)
    c10 = psnr(r, p10)
    s = 8
    csh = psnr(r[:, s:], p[:, :-s])  # photo shifted 8 px against the render
    csh_ref = psnr(r[:, s:], p[:, s:])  # same crop, unshifted, so the comparison is like-for-like
    worst = min(worst, m - c10, csh_ref - csh)
    print(f"{i:>5} {m:7.2f} {c10:7.2f} {csh:7.2f} {m - c10:13.2f} {csh_ref - csh:13.2f}")
print("worst margin over controls (dB):", round(worst, 2), "PASS" if worst >= 2 else "FAIL")
