"""Minimal Gaussian-splat trainer on the gsplat 1.5.3 library API (recipe after gsplat examples/simple_trainer.py).

    python -m afterframe.recon.train_gsplat --scene data/mipnerf360/garden --images images_4 \
        --steps 7000 --out runs/g0_garden [--holdout every8 | --train-list f --test-list f] [--seed 0]
    python -m afterframe.recon.train_gsplat --render-only --out runs/g0_garden

Methods never see test images: only train images are decoded during training; test images are read in eval.
Run with CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH.
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from afterframe.ingest.colmap_scene import ColmapScene, load_colmap_scene, read_list, split_every8

C0 = 0.28209479177387814


def rgb_to_sh(rgb):
    return (rgb - 0.5) / C0


def _git_commit() -> str:
    try:
        return subprocess.check_output(["git", "-C", str(Path(__file__).resolve().parents[2]), "rev-parse", "--short", "HEAD"],
                                       text=True).strip()
    except Exception:
        return "unknown"


def load_images(scene: ColmapScene, names: list[str], device) -> torch.Tensor:
    """uint8 [N,H,W,3] on device."""
    out = []
    for n in names:
        with Image.open(scene.image_dir / n) as f:
            a = np.asarray(f.convert("RGB"))
        if a.shape[:2] != (scene.height, scene.width):
            raise ValueError(f"{n}: {a.shape} != {(scene.height, scene.width)}")
        out.append(torch.from_numpy(a.copy()))
    return torch.stack(out).to(device)


def init_splats(points, rgb, scene_scale, sh_degree, init_opacity, device, lrs):
    from scipy.spatial import cKDTree
    pts = np.asarray(points, dtype=np.float32)
    d, _ = cKDTree(pts).query(pts, k=4)
    dist_avg = np.sqrt((d[:, 1:] ** 2).mean(-1)).clip(1e-7).astype(np.float32)
    N = len(pts)
    colors = torch.zeros((N, (sh_degree + 1) ** 2, 3))
    colors[:, 0] = rgb_to_sh(torch.from_numpy(rgb.astype(np.float32) / 255.0))
    P = torch.nn.ParameterDict({
        "means": torch.nn.Parameter(torch.from_numpy(pts)),
        "scales": torch.nn.Parameter(torch.log(torch.from_numpy(dist_avg)).unsqueeze(-1).repeat(1, 3)),
        "quats": torch.nn.Parameter(torch.rand(N, 4)),
        "opacities": torch.nn.Parameter(torch.logit(torch.full((N,), init_opacity))),
        "sh0": torch.nn.Parameter(colors[:, :1]),
        "shN": torch.nn.Parameter(colors[:, 1:]),
    }).to(device)
    lr = {"means": lrs["means"] * scene_scale, "scales": lrs["scales"], "quats": lrs["quats"],
          "opacities": lrs["opacities"], "sh0": lrs["sh0"], "shN": lrs["sh0"] / 20}
    opts = {k: torch.optim.Adam([{"params": P[k], "lr": lr[k], "name": k}], eps=1e-15, fused=True) for k in P}
    return P, opts


def render(splats, w2c, K, W, H, sh_degree):
    from gsplat import rasterization
    colors, alphas, info = rasterization(
        means=splats["means"], quats=splats["quats"], scales=torch.exp(splats["scales"]),
        opacities=torch.sigmoid(splats["opacities"]),
        colors=torch.cat([splats["sh0"], splats["shN"]], 1),
        viewmats=w2c, Ks=K, width=W, height=H, sh_degree=sh_degree, packed=False,
        near_plane=0.01, far_plane=1e10)
    return colors.clamp(0, 1), alphas, info


def evaluate(splats, scene: ColmapScene, test_names, sh_degree, out: Path, device, save=True):
    from torchmetrics.image import PeakSignalNoiseRatio, StructuralSimilarityIndexMeasure
    from torchmetrics.image.lpip import LearnedPerceptualImagePatchSimilarity as LP
    psnr = PeakSignalNoiseRatio(data_range=1.0).to(device)
    ssim = StructuralSimilarityIndexMeasure(data_range=1.0).to(device)
    lp_a = LP(net_type="alex", normalize=True).to(device)
    lp_v = LP(net_type="vgg", normalize=True).to(device)
    rdir = out / "renders" / "test"
    rdir.mkdir(parents=True, exist_ok=True)
    per = {}
    with torch.no_grad():
        for n in test_names:
            i = scene.index(n)
            w2c = torch.from_numpy(scene.w2c[i]).float().to(device)[None]
            K = torch.from_numpy(scene.K[i]).float().to(device)[None]
            pred, _, _ = render(splats, w2c, K, scene.width, scene.height, sh_degree)
            gt = load_images(scene, [n], device).float() / 255.0
            p, g = pred.permute(0, 3, 1, 2), gt.permute(0, 3, 1, 2)
            per[n] = {"psnr": psnr(p, g).item(), "ssim": ssim(p, g).item(),
                      "lpips_alex": lp_a(p, g).item(), "lpips_vgg": lp_v(p, g).item()}
            if save:
                Image.fromarray((pred[0].cpu().numpy() * 255 + 0.5).astype(np.uint8)).save(rdir / (Path(n).stem + ".png"))
    mean = {k: float(np.mean([v[k] for v in per.values()])) for k in ["psnr", "ssim", "lpips_alex", "lpips_vgg"]}
    return per, mean


def train(args, scene: ColmapScene, train_names, test_names, out: Path, device):
    from gsplat import DefaultStrategy
    from torchmetrics.functional.image import structural_similarity_index_measure as tm_ssim
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    t0 = time.time()
    torch.cuda.reset_peak_memory_stats()

    tr_idx = [scene.index(n) for n in train_names]
    imgs = load_images(scene, train_names, device)  # train images only
    w2c = torch.from_numpy(scene.w2c[tr_idx]).float().to(device)
    Ks = torch.from_numpy(scene.K[tr_idx]).float().to(device)
    cam_pos = np.linalg.inv(scene.w2c[tr_idx])[:, :3, 3]
    scene_scale = float(np.linalg.norm(cam_pos - cam_pos.mean(0), axis=1).max()) * 1.1

    lrs = dict(means=1.6e-4, scales=5e-3, quats=1e-3, opacities=5e-2, sh0=2.5e-3)
    splats, opts = init_splats(scene.points, scene.points_rgb, scene_scale, 3, 0.1, device, lrs)
    strategy = DefaultStrategy(verbose=False)
    strategy.check_sanity(splats, opts)
    state = strategy.initialize_state(scene_scale=scene_scale)
    sched = torch.optim.lr_scheduler.ExponentialLR(opts["means"], gamma=0.01 ** (1.0 / args.steps))
    print(f"scene_scale={scene_scale:.3f} train={len(train_names)} test={len(test_names)} init_gaussians={len(splats['means'])}")

    perm = []
    for step in range(args.steps):
        if not perm:
            perm = torch.randperm(len(tr_idx)).tolist()
        j = perm.pop()
        sh_deg = min(step // 1000, 3)
        pred, _, info = render(splats, w2c[j:j + 1], Ks[j:j + 1], scene.width, scene.height, sh_deg)
        gt = imgs[j:j + 1].float() / 255.0
        strategy.step_pre_backward(splats, opts, state, step, info)
        l1 = (pred - gt).abs().mean()
        ssl = 1.0 - tm_ssim(pred.permute(0, 3, 1, 2), gt.permute(0, 3, 1, 2), data_range=1.0)
        loss = 0.8 * l1 + 0.2 * ssl
        loss.backward()
        for o in opts.values():
            o.step()
            o.zero_grad(set_to_none=True)
        sched.step()
        strategy.step_post_backward(splats, opts, state, step, info, packed=False)
        if step % 500 == 0 or step == args.steps - 1:
            print(f"step {step} loss {loss.item():.4f} l1 {l1.item():.4f} n={len(splats['means'])} t={time.time() - t0:.0f}s", flush=True)
    secs = time.time() - t0
    peak = torch.cuda.max_memory_allocated() / 2**30
    torch.save({"splats": {k: v.detach().cpu() for k, v in splats.items()}, "sh_degree": 3,
                "config": vars(args) | {"scene_scale": scene_scale}}, out / "ckpt.pt")
    return splats, secs, peak


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene")
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--steps", type=int, default=7000)
    ap.add_argument("--out", required=True)
    ap.add_argument("--holdout", default="every8", choices=["every8"])
    ap.add_argument("--train-list")
    ap.add_argument("--test-list")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--render-only", action="store_true")
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda")

    if args.render_only:
        ck = torch.load(out / "ckpt.pt", map_location="cpu", weights_only=False)
        cfg = ck["config"]
        args.scene, args.images = cfg["scene"], cfg["images"]
        splats = {k: v.to(device) for k, v in ck["splats"].items()}
        scene = load_colmap_scene(args.scene, args.images)
        test_names = json.loads((out / "config.json").read_text())["test_names"]
        per, mean = evaluate(splats, scene, test_names, ck["sh_degree"], out, device)
        m = json.loads((out / "metrics.json").read_text()) if (out / "metrics.json").exists() else {}
        m.update({"per_image": per, "mean": mean, "rerendered": True})
        (out / "metrics.json").write_text(json.dumps(m, indent=1))
        print("render-only mean", mean)
        return

    scene = load_colmap_scene(args.scene, args.images)
    if args.train_list or args.test_list:
        assert args.train_list and args.test_list, "need both lists"
        train_names, test_names = read_list(args.train_list), read_list(args.test_list)
        assert not set(train_names) & set(test_names), "train/test overlap"
    else:
        train_names, test_names = split_every8(scene.names)
    cfgd = vars(args) | {"train_names": train_names, "test_names": test_names, "git_commit": _git_commit()}
    (out / "config.json").write_text(json.dumps(cfgd, indent=1))
    splats, secs, peak = train(args, scene, train_names, test_names, out, device)
    per, mean = evaluate(splats, scene, test_names, 3, out, device)
    metrics = {"mean": mean, "per_image": per, "num_gaussians": int(len(splats["means"])), "wall_seconds": secs,
               "peak_vram_gib": peak, "steps": args.steps, "seed": args.seed, "git_commit": _git_commit(),
               "n_train": len(train_names), "n_test": len(test_names)}
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1))
    print(json.dumps({k: v for k, v in metrics.items() if k != "per_image"}, indent=1))


if __name__ == "__main__":
    main()
