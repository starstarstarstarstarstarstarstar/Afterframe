"""Scores the pictures of `tools/shot_door.mjs compare` and `look` (impossible-door sprint).

    python -I tools/door_compare.py --dir runs/door/check

1. Through the door: inside the opening the picture must be the destination drawn alone from the matching pose (ref_B_alone);
   outside it, this place drawn alone (ref_A_alone). PSNR per zone: interior (the opening shrunk by EDGE px), edge band (EDGE px
   either side of the opening's outline), outside. The edge band is where a per-splat rule and a per-pixel rule differ.
   Caveat of the reference: ref_B_alone also draws whatever the destination holds between the eye and the door plane; the door
   clips that. So a low interior score can be the reference's fault: LOOK at the sheet.
2. Across the threshold: PSNR between the picture 5 cm before the door plane and 5 cm after it, beside the same 10 cm step taken
   inside the destination (no door in between) as the control.
PSNR here is plain 8-bit RGB over the zone; it compares two renders of this page with each other, never a render with a photo.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

EDGE = 8


def psnr(a, b, m):
    if m.sum() == 0:
        return None
    d = (a[m].astype(np.float64) - b[m].astype(np.float64)) ** 2
    mse = d.mean()
    return None if mse == 0 else float(10 * np.log10(255 ** 2 / mse))


def load(p):
    return np.asarray(Image.open(p).convert("RGB"))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    a = ap.parse_args(argv)
    d = Path(a.dir)
    out = {"edge_px": EDGE, "through_door": {}, "threshold": {}}
    rects = json.loads((d / "compare_rects.json").read_text()) if (d / "compare_rects.json").exists() else {}
    tiles = []
    for pose, r in rects.items():
        refB, refA = load(d / f"cmp_{pose}_ref_B_alone.png"), load(d / f"cmp_{pose}_ref_A_alone.png")
        h, w = refA.shape[:2]
        poly = Image.new("L", (w, h), 0)
        ImageDraw.Draw(poly).polygon([tuple(p) for p in r["rect"]], fill=255)
        inner = np.asarray(poly.filter(ImageFilter.MinFilter(2 * EDGE + 1))) > 0
        outer = np.asarray(poly.filter(ImageFilter.MaxFilter(2 * EDGE + 1))) > 0
        band, outside = outer & ~inner, ~outer
        comp = np.where((np.asarray(poly) > 0)[..., None], refB, refA)
        row = {"opening_share_of_picture": float((np.asarray(poly) > 0).mean())}
        ys, xs = np.where(outer)
        box = (max(xs.min() - 20, 0), max(ys.min() - 20, 0), min(xs.max() + 20, w), min(ys.max() + 20, h))
        strip = [Image.fromarray(comp).crop(box)]
        for mode in ("spark", "centre"):
            f = d / f"cmp_{pose}_{mode}.png"
            if not f.exists():
                continue
            im = load(f)
            row[mode] = {"interior_db": psnr(im, refB, inner), "edge_band_db": psnr(im, comp, band), "outside_db": psnr(im, refA, outside)}
            strip.append(Image.fromarray(im).crop(box))
        out["through_door"][pose] = row
        hh = 360
        strip = [t.resize((max(1, int(t.size[0] * hh / t.size[1])), hh)) for t in strip]
        sh = Image.new("RGB", (sum(t.size[0] for t in strip) + 8 * len(strip), hh), (255, 255, 255))
        x = 0
        for t in strip:
            sh.paste(t, (x, 0)); x += t.size[0] + 8
        tiles.append(sh)
    if tiles:
        W = max(t.size[0] for t in tiles)
        sheet = Image.new("RGB", (W, sum(t.size[1] + 8 for t in tiles)), (255, 255, 255))
        y = 0
        for t in tiles:
            sheet.paste(t, (0, y)); y += t.size[1] + 8
        sheet.save(d / "compare_sheet.jpg", quality=88)
        out["sheet"] = "compare_sheet.jpg: per pose, left to right: reference (destination alone inside the opening, this place alone outside), spark, centre"
    for mode in ("spark", "centre", "cut"):
        fs = [d / f"look_{mode}_{n}.png" for n in ("A_before", "B_after", "B_after_plus10cm")]
        if all(f.exists() for f in fs):
            b, af, c = (load(f) for f in fs)
            full = np.ones(b.shape[:2], bool)
            out["threshold"][mode] = {"before_vs_after_db": psnr(b, af, full), "control_next_10cm_db": psnr(af, c, full)}
    (d / "compare.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
