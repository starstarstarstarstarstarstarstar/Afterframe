"""Evaluator-side preparation (no method): still backgrounds, counted shares, moving shares, viewing-angle gaps, mask pictures.

    nice -n 10 taskset -c 0-7 .venv/bin/python -m afterframe.moving.analyse --scene paper-windmill
Writes runs/moving/lane/<scene>/{bg_cam1.npy,bg_cam2.npy,prep.json,mask_<cam>_<t>.jpg}.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image

from afterframe.moving import masks as M
from afterframe.moving.scenes import LABEL, ROOT, EvalReader

LANE = ROOT / "runs" / "moving" / "lane"


def backgrounds(r: EvalReader) -> dict:
    out = {}
    for cam in (1, 2):
        p = LANE / r.name / f"bg_cam{cam}.npy"
        if p.exists():
            out[cam] = np.load(p, allow_pickle=False)
        else:
            out[cam] = M.still_background(r.image(f.name) for f in r.frames(cam))
            p.parent.mkdir(parents=True, exist_ok=True)
            np.save(p, out[cam])
    return out


def overlay(photo, counted, moving):
    """photo with: counted=False darkened + blue tint; moving (within counted) red tint."""
    o = photo.copy()
    o[~counted] = o[~counted] * 0.35 + np.array([0, 0, 0.35], np.float32)
    mv = counted & moving
    o[mv] = o[mv] * 0.45 + np.array([0.55, 0, 0], np.float32)
    return np.clip(o, 0, 1)


def to_u8(x):
    return (np.clip(x, 0, 1) * 255 + 0.5).astype(np.uint8)


def prepare(name: str, pictures: bool = True) -> dict:
    r = EvalReader(name)
    bg = backgrounds(r)
    res = {"scene": name, "label": LABEL, "T": M.T_MOVING, "cams": {}}
    for cam in (1, 2):
        fr = r.frames(cam)
        shares, mshare, gaps = [], [], []
        for f in fr:
            cov = r.covisible(f.name)
            mv = M.moving_mask(r.image(f.name), bg[cam])
            shares.append(float(cov.mean()))
            mshare.append(float((cov & mv).sum() / max(1, cov.sum())))
            gaps.append(M.view_angle_deg(f.c2w, r.pair(f).c2w))
        res["cams"][cam] = {"n_frames": len(fr), "counted_share_mean": float(np.mean(shares)), "counted_share_min": float(np.min(shares)),
                            "counted_share_max": float(np.max(shares)), "moving_share_of_counted_mean": float(np.mean(mshare)),
                            "gap_deg_median": float(np.median(gaps)), "gap_deg_min": float(np.min(gaps)), "gap_deg_max": float(np.max(gaps)),
                            "gaps": {f.name: g for f, g in zip(fr, gaps)}}
        if pictures:
            idx = [len(fr) // 6, len(fr) // 2, 5 * len(fr) // 6]
            tiles = []
            for i in idx:
                f = fr[i]
                photo = r.image(f.name)
                cov = r.covisible(f.name)
                mv = M.moving_mask(photo, bg[cam])
                tiles.append(np.concatenate([photo, overlay(photo, cov, mv), np.repeat(to_u8(mv)[..., None] / 255.0, 3, -1), bg[cam]], 1))
            Image.fromarray(to_u8(np.concatenate(tiles, 0))).resize((4 * 360 // 2 * 1, 3 * 480 // 2)).save(LANE / name / f"mask_cam{cam}.jpg", quality=90)
    (LANE / name / "prep.json").write_text(json.dumps(res, indent=1))
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--no-pictures", action="store_true")
    a = ap.parse_args()
    (LANE / a.scene).mkdir(parents=True, exist_ok=True)
    res = prepare(a.scene, not a.no_pictures)
    print(f"[{LABEL}] {a.scene}  T={res['T']}")
    for cam, c in res["cams"].items():
        print(f" cam {cam}: frames {c['n_frames']}  counted share mean {c['counted_share_mean']:.3f} (min {c['counted_share_min']:.3f} max {c['counted_share_max']:.3f})"
              f"  moving share of counted {c['moving_share_of_counted_mean']:.3f}  gap deg median {c['gap_deg_median']:.1f} (min {c['gap_deg_min']:.1f} max {c['gap_deg_max']:.1f})")


if __name__ == "__main__":
    main()
