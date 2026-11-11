"""Render per-image reference depth from a trained splat checkpoint (gsplat "ED" = expected z-depth).

SOURCE = "oracle" when the checkpoint was trained on ALL images of the scene (train + test): the weakest rung of
the reference-geometry ladder. Outputs per image under --out: <stem>.npy float32 (H,W) z-depth with NaN where the
accumulated alpha < --alpha-min (0.5), and <stem>.alpha.npy float16. Run through the GPU queue:
  .venv/bin/python -m afterframe.recon.render_depth --run runs/oracle_garden --out runs/refgeom/garden/depth_oracle
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from afterframe.ingest.colmap_scene import load_colmap_scene


def render_depth(splats, w2c, K, W, H, sh_degree=3):
    """-> depth (H,W) expected z-depth, alpha (H,W). Not masked; caller thresholds alpha."""
    from gsplat import rasterization
    out, alphas, _ = rasterization(
        means=splats["means"], quats=splats["quats"], scales=torch.exp(splats["scales"]),
        opacities=torch.sigmoid(splats["opacities"]),
        colors=torch.cat([splats["sh0"], splats["shN"]], 1),
        viewmats=w2c, Ks=K, width=W, height=H, sh_degree=sh_degree, packed=False,
        near_plane=0.01, far_plane=1e10, render_mode="ED")
    return out[0, ..., 0], alphas[0, ..., 0]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--alpha-min", type=float, default=0.5)
    ap.add_argument("--names", help="optional list file; default all images of the scene")
    a = ap.parse_args(argv)
    run, out = Path(a.run), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    dev = torch.device("cuda")
    ck = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)
    cfg = ck["config"]
    splats = {k: v.to(dev) for k, v in ck["splats"].items()}
    scene = load_colmap_scene(cfg["scene"], cfg["images"])
    names = [l.strip() for l in Path(a.names).read_text().splitlines() if l.strip()] if a.names else scene.names
    frac = {}
    with torch.no_grad():
        for n in names:
            i = scene.index(n)
            w2c = torch.from_numpy(scene.w2c[i]).float().to(dev)[None]
            K = torch.from_numpy(scene.K[i]).float().to(dev)[None]
            d, al = render_depth(splats, w2c, K, scene.width, scene.height, ck["sh_degree"])
            d = torch.where(al >= a.alpha_min, d, torch.full_like(d, float("nan")))
            stem = Path(n).stem
            np.save(out / f"{stem}.npy", d.cpu().numpy().astype(np.float32))
            np.save(out / f"{stem}.alpha.npy", al.cpu().numpy().astype(np.float16))
            frac[n] = float(torch.isfinite(d).float().mean())
    (out / "meta.json").write_text(json.dumps({
        "source": "oracle", "run": str(run), "steps": cfg.get("steps"), "alpha_min": a.alpha_min,
        "render_mode": "ED", "dtype": "float32 z-depth, NaN = alpha<alpha_min", "n_images": len(names),
        "scene": cfg["scene"], "images": cfg["images"], "valid_fraction_mean": float(np.mean(list(frac.values())))}, indent=1))
    print("rendered", len(names), "valid fraction mean", np.mean(list(frac.values())))


if __name__ == "__main__":
    main()
