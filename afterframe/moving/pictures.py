"""Part C pictures: per scene, 3 instants x 2 fixed cameras: real photo | N-time | D0 | (N-still if rendered) | moving mask.
    .venv/bin/python -m afterframe.moving.pictures --scene block"""
from __future__ import annotations

import argparse

import numpy as np
from PIL import Image

from afterframe.moving import masks as MK
from afterframe.moving.d0 import d0
from afterframe.moving.nulls import n_time
from afterframe.moving.scenes import LABEL, ROOT, EvalReader, MethodReader

LANE = ROOT / "runs" / "moving" / "lane"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    a = ap.parse_args()
    ev, rd = EvalReader(a.scene), MethodReader(a.scene)
    mean = rd.train_mean_rgb()
    bgs = {c: np.load(LANE / a.scene / f"bg_cam{c}.npy", allow_pickle=False) for c in (1, 2)}
    rows = []
    for cam in (1, 2):
        fr = ev.frames(cam)
        for i in (len(fr) // 6, len(fr) // 2, 5 * len(fr) // 6):
            f = fr[i]
            gt = ev.image(f.name)
            cov = ev.covisible(f.name)
            mv = MK.moving_mask(gt, bgs[cam]) & cov
            tiles = [gt, n_time(rd, f.name)[0], d0(rd, f.name, mean)[0]]
            sp = LANE / a.scene / "still" / "render" / f"{f.name}.png"
            if sp.exists():
                tiles.append(np.asarray(Image.open(sp).convert("RGB"), np.float32) / 255.0)
            tiles.append(np.repeat(mv[..., None].astype(np.float32), 3, -1))
            rows.append(np.concatenate(tiles, 1))
    w = max(r.shape[1] for r in rows)
    rows = [np.pad(r, ((0, 0), (0, w - r.shape[1]), (0, 0))) for r in rows]
    img = (np.clip(np.concatenate(rows, 0), 0, 1) * 255 + 0.5).astype(np.uint8)
    out = LANE / a.scene / "compare.jpg"
    Image.fromarray(img).resize((img.shape[1] // 2, img.shape[0] // 2), Image.LANCZOS).save(out, quality=88)
    print(out, LABEL)


if __name__ == "__main__":
    main()
