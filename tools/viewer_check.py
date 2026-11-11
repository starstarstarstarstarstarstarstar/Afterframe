"""Part B (step 25): snap-alignment PSNR table + shift sweep, from the PNGs written by `tools/shot_viewer.mjs snap`.
Matching: canvas render vs the photo drawn on the same rectangle (canvas 1297 x 840 = the scene photo size, one photo pixel per canvas pixel).
Control 1: the photo of the frame 10 further along. Control 2: the same photo shifted 8 px (both crops trimmed by 8 px, no wrapped pixels;
the unshifted baseline uses the same crop). Bar, unchanged: BOTH margins >= 2 dB at all 6 frames.
Usage: python tools/viewer_check.py snap DIR      (Part B)
       python tools/viewer_check.py honest DIR    (Part C, from `shot_viewer.mjs honest`)"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

CMD = sys.argv[1]
D = Path(sys.argv[2])
idx = [0, 30, 60, 90, 120, 150]
SWEEP_FRAMES = [0, 60, 120]
S = 8


def load(n):
    return np.asarray(Image.open(D / n).convert("RGB"), np.float64) / 255.0


def psnr(a, b):
    return 10 * np.log10(1.0 / ((a - b) ** 2).mean())


def shifted(r, p, s):
    """render vs photo moved by s px horizontally, both trimmed by S so every s in -S..S uses the same window."""
    w = r.shape[1]
    return psnr(r[:, S:w - S], p[:, S - s:w - S - s])


def part_b():
    print("canvas", load(f"render_{idx[0]}.png").shape[1::-1], "photo png", load(f"photo_{idx[0]}.png").shape[1::-1])
    print(f"{'frame':>5} {'match':>7} {'+10':>7} {'shift8':>7} {'match-ctl+10':>13} {'match-shift8':>13}")
    worst = 1e9
    for i in idx:
        r, p, p10 = load(f"render_{i}.png"), load(f"photo_{i}.png"), load(f"photo_{i}_plus10.png")
        m = psnr(r, p)
        c10 = psnr(r, p10)
        csh = shifted(r, p, S)
        csh_ref = shifted(r, p, 0)
        worst = min(worst, m - c10, csh_ref - csh)
        print(f"{i:>5} {m:7.2f} {c10:7.2f} {csh:7.2f} {m - c10:13.2f} {csh_ref - csh:13.2f}")
    print("worst margin over controls (dB):", round(worst, 2), "PASS" if worst >= 2 else "FAIL")
    print("\nshift sweep (PSNR dB, render vs photo shifted by s px; same window):")
    print("  s   " + " ".join(f"{s:6d}" for s in range(-S, S + 1)))
    for i in SWEEP_FRAMES:
        r, p = load(f"render_{i}.png"), load(f"photo_{i}.png")
        v = [shifted(r, p, s) for s in range(-S, S + 1)]
        print(f"{i:>4}  " + " ".join(f"{x:6.2f}" for x in v), " peak at s =", range(-S, S + 1)[int(np.argmax(v))])


def part_c():
    """Per pose: noise floor = mean |raw - raw2| (0-255). weak/strong pixels from the classify PNG (R = weak weight, B = strong weight, black background):
    covered = (R+B) >= 127.5; weak = covered and R >= half; strong = covered and R <= 5%. Bars (3 high-share poses): mean |honest - raw| >= 30 inside weak,
    <= 3 x noise floor inside strong. Control (rule off): mean |ctl_off - raw| <= noise floor over the whole image."""
    import json
    def img(n):
        return np.asarray(Image.open(D / n).convert("RGB"), np.float64)
    def mad(a, b, m=None):
        d = np.abs(a - b).mean(axis=2)
        return float(d[m].mean()) if m is not None and m.any() else (float(d.mean()) if m is None else float("nan"))
    print(f"{'pose':>5} {'floor':>6} {'weak%':>6} {'strong%':>7} {'weak diff':>10} {'strong diff':>11} {'whole diff':>10} {'ctl whole':>9}  verdict")
    res = []
    for nm in ["hi0", "hi1", "hi2", "on0", "on1", "on2"]:
        raw, raw2, hon, cl = img(f"{nm}_raw.png"), img(f"{nm}_raw2.png"), img(f"{nm}_honest.png"), img(f"{nm}_class.png")
        r, b = cl[..., 0], cl[..., 2]
        t = r + b
        cov = t >= 127.5
        weak = cov & (r >= 0.5 * t)
        strong = cov & (r <= 0.05 * t)
        floor = mad(raw, raw2)
        wd, sd, whole = mad(hon, raw, weak), mad(hon, raw, strong), mad(hon, raw)
        ctl = mad(img(f"{nm}_ctl_off.png"), raw) if (D / f"{nm}_ctl_off.png").exists() else float("nan")
        if nm.startswith("hi"):
            ok = (wd >= 30) and (sd <= 3 * floor) and (ctl <= floor)
            v = f"weak>=30 {'ok' if wd >= 30 else 'FAIL'}, strong<=3x floor {'ok' if sd <= 3 * floor else 'FAIL'}, control<=floor {'ok' if ctl <= floor else 'FAIL'} -> {'PASS' if ok else 'FAIL'}"
        else:
            v = "on-path: whole-image difference stated only"
        print(f"{nm:>5} {floor:6.3f} {100 * weak.mean():6.2f} {100 * strong.mean():7.2f} {wd:10.2f} {sd:11.3f} {whole:10.3f} {ctl:9.3f}  {v}")
        res.append(dict(pose=nm, floor=floor, weak_pct=100 * weak.mean(), strong_pct=100 * strong.mean(), weak_diff=wd, strong_diff=sd, whole_diff=whole, ctl=ctl))
    (D / "part_c.json").write_text(json.dumps(res, indent=1))


if CMD == "snap":
    part_b()
else:
    part_c()
