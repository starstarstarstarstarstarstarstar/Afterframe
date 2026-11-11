"""N-still: the stock trainer (afterframe.recon.train_gsplat.train) on ALL handheld training frames with the copy's cameras, as if
nothing moved. Initial points: the handheld depth lifted at every 10th training frame on a stride-6 pixel grid (valid depth only),
at most 250,000 points chosen at random (seed 0), colours from the same pixels. The fixed cameras are only DRAWN into here (their
geometry); no fixed-camera frame is ever opened by this module.

    CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH .venv/bin/python -m afterframe.moving.train_still --scene S --steps 30000 [--score]
    ... --check      # 1,000 steps: a held-in handheld frame must render > 5 dB above its wrong-camera control
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from afterframe.ingest import dycheck_scene as D
from afterframe.ingest.colmap_scene import ColmapScene
from afterframe.moving.scenes import LABEL, ROOT, MethodReader, folder

LANE = ROOT / "runs" / "moving" / "lane"


def build_scene(rd: MethodReader, every: int = 10, stride: int = 6, max_pts: int = 250_000, seed: int = 0) -> tuple[ColmapScene, list[str], dict]:
    names = rd.train_names
    frames = [rd.frame(n) for n in names]
    W, H = frames[0].size
    w2c = np.stack([np.linalg.inv(f.c2w) for f in frames])
    K = np.stack([f.K for f in frames])
    pts, cols = [], []
    for n, f in list(zip(names, frames))[::every]:
        d = rd.depth(n)
        img = (rd.image(n) * 255 + 0.5).astype(np.uint8)
        pw, ok = D.lift(f.K, f.c2w, d)
        sel = np.zeros(d.shape, bool)
        sel[::stride, ::stride] = True
        sel = sel.reshape(-1) & ok
        pts.append(pw[sel])
        cols.append(img.reshape(-1, 3)[sel])
    pts, cols = np.concatenate(pts).astype(np.float32), np.concatenate(cols)
    n_all = len(pts)
    if n_all > max_pts:
        idx = np.random.default_rng(seed).choice(n_all, max_pts, replace=False)
        pts, cols = pts[idx], cols[idx]
    sc = ColmapScene(root=rd._s.root, image_dir=rd._s.root / "rgb" / "2x", names=[f"{n}.png" for n in names], w2c=w2c, K=K,
                     width=W, height=H, points=pts, points_rgb=cols)
    return sc, [f"{n}.png" for n in names], {"n_points_candidates": n_all, "n_points_used": int(len(pts)), "frames_used_for_points": len(names[::every]),
                                            "pixel_stride": stride}


def render_cam(splats, w2c, K, W, H):
    from afterframe.recon.train_gsplat import render
    with torch.no_grad():
        img, _, _ = render(splats, torch.from_numpy(w2c).float().cuda()[None], torch.from_numpy(K).float().cuda()[None], W, H, 3)
    return img[0].cpu().numpy()


def psnr(a, b):
    return float(-10 * np.log10(np.mean((a - b) ** 2) + 1e-12))


def _cap_threads():
    torch.set_num_threads(8)


def main(argv=None):
    _cap_threads()
    from afterframe.recon.train_gsplat import train

    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--steps", type=int, default=30000)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--score", action="store_true")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    rd = MethodReader(a.scene)
    sc, train_files, info = build_scene(rd)
    assert all(n[:-4] in set(rd.train_names) for n in train_files), "a non-training frame leaked into the still reconstruction"
    out = LANE / a.scene / ("still_check" if a.check else "still")
    out.mkdir(parents=True, exist_ok=True)
    args = argparse.Namespace(steps=a.steps, seed=a.seed, scene=str(folder(a.scene)), images="rgb/2x")
    t0 = time.time()
    splats, secs, peak = train(args, sc, train_files, [], out, torch.device("cuda"))
    meta = {"label": LABEL, "steps": a.steps, "seconds": secs, "peak_vram_gib": peak, "n_train": len(train_files), "n_splats": int(len(splats["means"])), **info}
    if a.check:
        j = len(train_files) // 2
        far = (j + 60) % len(train_files)
        gt = np.asarray(Image.open(sc.image_dir / train_files[j]).convert("RGB"), np.float32) / 255.0
        right = psnr(render_cam(splats, sc.w2c[j], sc.K[j], sc.width, sc.height), gt)
        wrong = psnr(render_cam(splats, sc.w2c[far], sc.K[far], sc.width, sc.height), gt)
        meta.update({"held_in_frame": train_files[j], "right_camera_db": right, "wrong_camera_db": wrong, "gap_db": right - wrong, "bar_db": 5.0, "pass": right - wrong >= 5.0})
        print(f"[camera check, {a.scene}, {a.steps} steps] right {right:.2f} dB, wrong-camera control {wrong:.2f} dB, gap {right - wrong:.2f} (bar 5): {'PASS' if meta['pass'] else 'FAIL'}")
    else:
        rdir = out / "render"
        rdir.mkdir(exist_ok=True)
        for n in rd._s.test:
            c = rd.test_camera(n)  # geometry only
            img = render_cam(splats, np.linalg.inv(c["c2w"]), c["K"], *c["size"])
            Image.fromarray((np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)).save(rdir / f"{n}.png")
        print("rendered", len(rd._s.test), "fixed-camera views")
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    print(json.dumps(meta))
    if a.score and not a.check:
        from afterframe.moving.score import LANE as L2, run
        res = run(a.scene, ["still"])
        part = {k: v for k, v in res.items() if k != "methods"} | {"methods": {"still": res["methods"]["still"]}}
        (L2 / a.scene / "scores_still.json").write_text(json.dumps(part))
        print("wrote scores_still.json")


if __name__ == "__main__":
    main()
