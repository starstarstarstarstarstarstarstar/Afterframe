"""Measurements on screenshots of the synthetic clip, called by tools/shot_players.mjs (prints one JSON object).

  f       <png> [--hfov 69]   : correlation of the F plate with the expected F and with its mirror image
  counter <png> [--hfov 69]   : the burned-in frame counter
  lines   <png>               : yellow line columns near the left / right edges, as a fraction of the width
  disc    <png> red|blue|green|magenta : centroid of that disc as a fraction of the width / height (and its pixel mass)
  diff    <png> <png>         : mean absolute difference (0..255) between two pictures
"""
from __future__ import annotations

import argparse
import json

import numpy as np
from PIL import Image

from . import synth

COLORS = {"red": (230, 30, 30), "blue": (30, 60, 230), "green": (30, 200, 60), "magenta": (220, 40, 220)}


def load(p):
    return np.asarray(Image.open(p).convert("RGB"))


def _ncc(a, b):
    a = a - a.mean(); b = b - b.mean()
    d = np.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / d) if d else 0.0


def f_corr(rgb, hfov=synth.H_FOV_V):
    h, w = rgb.shape[:2]
    exp = synth.expected_f_view(hfov, w, h)
    m = ~np.isnan(exp)
    lum = rgb.astype(float).mean(-1)
    e = np.where(m, exp, 0)
    mirror = e[:, ::-1]
    mm = m & m[:, ::-1]
    return {"corr_F": _ncc(lum[m], e[m]), "corr_mirrored_F": _ncc(lum[mm], mirror[mm]), "plate_px": int(m.sum())}


def lines(rgb):
    h, w = rgb.shape[:2]
    r, g, b = (rgb[..., i].astype(int) for i in range(3))
    y = (r > 200) & (g > 170) & (b < 90)
    cols = y.sum(0).astype(float)
    out = {"yellow_px": int(y.sum())}
    for side, sl in (("left", slice(0, w // 4)), ("right", slice(3 * w // 4, w))):
        c = cols[sl]
        if c.sum() < 20:
            out[side + "_x_frac"] = None
            continue
        x = (np.arange(w)[sl] * c).sum() / c.sum()
        out[side + "_x_frac"] = float(x / w)
    lf, rf = out.get("left_x_frac"), out.get("right_x_frac")
    out["edge_error_frac"] = None if lf is None or rf is None else float(max(abs(lf - 0.0), abs(rf - 1.0)))
    return out


def disc(rgb, name):
    h, w = rgb.shape[:2]
    c = np.array(COLORS[name], int)
    m = (np.abs(rgb.astype(int) - c).max(-1) < 60)
    if m.sum() < 50:
        return {"mass_px": int(m.sum()), "cx_frac": None, "cy_frac": None}
    ys, xs = np.nonzero(m)
    return {"mass_px": int(m.sum()), "cx_frac": float(xs.mean() / w), "cy_frac": float(ys.mean() / h)}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["f", "counter", "lines", "disc", "diff"])
    ap.add_argument("png")
    ap.add_argument("arg", nargs="?")
    ap.add_argument("--hfov", type=float, default=synth.H_FOV_V)
    a = ap.parse_args(argv)
    img = load(a.png)
    if a.cmd == "f":
        r = f_corr(img, a.hfov)
    elif a.cmd == "counter":
        r = {"counter": synth.read_counter(img, a.hfov)}
    elif a.cmd == "lines":
        r = lines(img)
    elif a.cmd == "disc":
        r = disc(img, a.arg)
    else:
        o = load(a.arg)
        r = {"mean_abs_diff": float(np.abs(img.astype(float) - o.astype(float)).mean())}
    print(json.dumps(r))


if __name__ == "__main__":
    main()
