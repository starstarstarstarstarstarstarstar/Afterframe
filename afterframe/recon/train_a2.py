"""A2 trainer: the stock trainer (`train_gsplat`) plus four cheap, separately switchable fixes. Every switch off = the stock loop.

    python -m afterframe.recon.train_a2 --scene S --images I --steps N --out DIR [--train-list f --test-list f] [--seed 0]
        [--mcmc --cap N] [--aa] [--exposure] [--prune-support N]
    python -m afterframe.recon.train_a2 --from-run RUN --prune-support N --out DIR       # prune a finished run, no training
    python -m afterframe.recon.train_a2 --train-psnr RUN [--n 8]                          # wiring check (training photos only)

Output layout = the stock trainer's (`ckpt.pt`, `config.json`, `metrics.json`), so `SplatModel.from_run` / `A1Model.load` read it.
Fixed settings (docs/A2.md), chosen before any A2 number existed; nothing is tuned afterwards:
  --mcmc      gsplat.MCMCStrategy; opacity_reg = scale_reg = 0.01, init opacity 0.5, init scale x0.1
              (third_party/gsplat/examples/simple_trainer.py lines 1593-1601, the library's own "mcmc" preset); refine schedule
              scaled by steps/30000 exactly as that file does (lines 270-283); cap_max = --cap (required).
  --aa        rasterize_mode="antialiased" in training; recorded in config.json as `rasterize_mode`.
  --exposure  per-training-photo 3x3 matrix + offset on the rendered colour, learning rate 1e-3 (our choice, fixed), identity at
              start, deviations re-centred each step so the MEAN transform over the training photos is exactly identity;
              thrown away after training.
  --prune-support N  after training: drop splats whose n_views (afterframe.export.support.compute_support) < N.
Needs CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch

from afterframe.ingest.colmap_scene import ColmapScene, load_colmap_scene, read_list, split_every8
from afterframe.recon import train_gsplat as stock

# ---- fixed settings (see module docstring for the source of each)
MCMC_OPACITY_REG = 0.01
MCMC_SCALE_REG = 0.01
MCMC_INIT_OPACITY = 0.5
MCMC_INIT_SCALE = 0.1
STOCK_STEPS = 30000      # the schedule the strategy defaults were written for
EXPOSURE_LR = 1e-3


def render_mode(splats, w2c, K, W, H, sh_degree, mode="classic"):
    """The stock `render`, with the rasterize mode selectable. classic = the stock function itself."""
    if mode == "classic":
        return stock.render(splats, w2c, K, W, H, sh_degree)
    from gsplat import rasterization
    colors, alphas, info = rasterization(
        means=splats["means"], quats=splats["quats"], scales=torch.exp(splats["scales"]),
        opacities=torch.sigmoid(splats["opacities"]), colors=torch.cat([splats["sh0"], splats["shN"]], 1),
        viewmats=w2c, Ks=K, width=W, height=H, sh_degree=sh_degree, packed=False, near_plane=0.01, far_plane=1e10,
        rasterize_mode=mode)
    return colors.clamp(0, 1), alphas, info


class Exposure(torch.nn.Module):
    """Per-photo colour transform c' = M_i c + b_i. Parameters are zero-initialised deviations; the transform actually used is
    M_i = I + (D_i - mean_j D_j), b_i = c_i - mean_j c_j, so the mean transform is the identity at every step by construction
    (the scene's overall colour cannot drift into the transforms) and identity at start."""

    def __init__(self, n: int, device="cpu"):
        super().__init__()
        self.D = torch.nn.Parameter(torch.zeros(n, 3, 3, device=device))
        self.c = torch.nn.Parameter(torch.zeros(n, 3, device=device))

    def matrices(self):
        M = torch.eye(3, device=self.D.device)[None] + (self.D - self.D.mean(0, keepdim=True))
        b = self.c - self.c.mean(0, keepdim=True)
        return M, b

    def forward(self, rgb, j):
        """rgb [1,H,W,3] for training photo j."""
        M, b = self.matrices()
        return (rgb @ M[j].T + b[j]).clamp(0, 1)


def opacity_reg_loss(opacity_logits):   # gsplat/losses.py:675 (a newer gsplat than 1.5.3): mean of sigmoid
    return torch.sigmoid(opacity_logits).mean()


def scale_reg_loss(log_scales):         # gsplat/losses.py:689: mean of exp(log scale)
    return torch.exp(log_scales).mean()


def make_strategy(args, steps: int):
    from gsplat import DefaultStrategy, MCMCStrategy
    if not args.mcmc:
        return DefaultStrategy(verbose=False)
    f = steps / STOCK_STEPS
    return MCMCStrategy(cap_max=int(args.cap), refine_start_iter=int(500 * f), refine_stop_iter=int(25000 * f),
                        refine_every=max(1, int(100 * f)), verbose=False)


def check_args(args):
    if args.mcmc and not args.cap:
        raise SystemExit("--mcmc needs --cap N (the splat count A1 ended with on this scene and arm): a gain must not be 'more splats'")
    if args.cap and not args.mcmc:
        raise SystemExit("--cap is only meaningful with --mcmc")


def train(args, scene: ColmapScene, train_names, out: Path, device):
    from torchmetrics.functional.image import structural_similarity_index_measure as tm_ssim
    check_args(args)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    t0 = time.time()
    torch.cuda.reset_peak_memory_stats()
    mode = "antialiased" if args.aa else "classic"

    tr_idx = [scene.index(n) for n in train_names]
    imgs = stock.load_images(scene, train_names, device)  # training photos only
    w2c = torch.from_numpy(scene.w2c[tr_idx]).float().to(device)
    Ks = torch.from_numpy(scene.K[tr_idx]).float().to(device)
    cam_pos = np.linalg.inv(scene.w2c[tr_idx])[:, :3, 3]
    scene_scale = float(np.linalg.norm(cam_pos - cam_pos.mean(0), axis=1).max()) * 1.1

    lrs = dict(means=1.6e-4, scales=5e-3, quats=1e-3, opacities=5e-2, sh0=2.5e-3)
    init_opa = MCMC_INIT_OPACITY if args.mcmc else 0.1
    splats, opts = stock.init_splats(scene.points, scene.points_rgb, scene_scale, 3, init_opa, device, lrs)
    if args.mcmc:
        if len(splats["means"]) > args.cap:
            raise SystemExit(f"--cap {args.cap} is below the {len(splats['means'])} initial splats")
        with torch.no_grad():
            splats["scales"].add_(float(np.log(MCMC_INIT_SCALE)))
    strategy = make_strategy(args, args.steps)
    strategy.check_sanity(splats, opts)
    state = strategy.initialize_state(scene_scale=scene_scale) if not args.mcmc else strategy.initialize_state()
    sched = torch.optim.lr_scheduler.ExponentialLR(opts["means"], gamma=0.01 ** (1.0 / args.steps))
    expo = Exposure(len(train_names), device) if args.exposure else None
    expo_opt = torch.optim.Adam(expo.parameters(), lr=EXPOSURE_LR) if expo is not None else None
    print(f"scene_scale={scene_scale:.3f} train={len(train_names)} init_gaussians={len(splats['means'])} mode={mode} "
          f"mcmc={args.mcmc} cap={args.cap} exposure={args.exposure}")

    perm = []
    for step in range(args.steps):
        if not perm:
            perm = torch.randperm(len(tr_idx)).tolist()
        j = perm.pop()
        sh_deg = min(step // 1000, 3)
        pred, _, info = render_mode(splats, w2c[j:j + 1], Ks[j:j + 1], scene.width, scene.height, sh_deg, mode)
        gt = imgs[j:j + 1].float() / 255.0
        if not args.mcmc:
            strategy.step_pre_backward(splats, opts, state, step, info)
        if expo is not None:
            pred = expo(pred, j)
        l1 = (pred - gt).abs().mean()
        ssl = 1.0 - tm_ssim(pred.permute(0, 3, 1, 2), gt.permute(0, 3, 1, 2), data_range=1.0)
        loss = 0.8 * l1 + 0.2 * ssl
        if args.mcmc:
            loss = loss + MCMC_OPACITY_REG * opacity_reg_loss(splats["opacities"]) + MCMC_SCALE_REG * scale_reg_loss(splats["scales"])
        loss.backward()
        for o in opts.values():
            o.step()
            o.zero_grad(set_to_none=True)
        if expo_opt is not None:
            expo_opt.step()
            expo_opt.zero_grad(set_to_none=True)
        sched.step()
        if args.mcmc:
            strategy.step_post_backward(splats, opts, state, step, info, lr=sched.get_last_lr()[0])
        else:
            strategy.step_post_backward(splats, opts, state, step, info, packed=False)
        if step % 500 == 0 or step == args.steps - 1:
            print(f"step {step} loss {loss.item():.4f} l1 {l1.item():.4f} n={len(splats['means'])} t={time.time() - t0:.0f}s", flush=True)
    secs = time.time() - t0
    peak = torch.cuda.max_memory_allocated() / 2**30
    expo_stats = None
    if expo is not None:
        with torch.no_grad():
            M, b = expo.matrices()
            eye = torch.eye(3, device=M.device)
            expo_stats = {"max_abs_matrix_dev": float((M - eye).abs().max()), "max_abs_offset": float(b.abs().max()),
                          "mean_transform_dev": float(max((M.mean(0) - eye).abs().max(), b.mean(0).abs().max())), "n_photos": len(M)}
    return splats, secs, peak, scene_scale, expo_stats


def prune_by_support(splats: dict, scene: ColmapScene, train_names, n_min: int, device):
    """Drop splats seen by fewer than n_min training cameras. Returns (pruned dict, kept mask, n_views)."""
    from afterframe.export.support import compute_support, depth_fn_from_splats
    idx = [scene.index(n) for n in train_names]
    sg = {k: v.to(device) for k, v in splats.items()}
    fn = depth_fn_from_splats(sg, scene, train_names, device=device)
    nv, _ = compute_support(splats["means"].cpu().numpy(), scene.w2c[idx], scene.K[idx], scene.width, scene.height, fn, device=device)
    keep = keep_mask(nv, n_min)
    kt = torch.from_numpy(keep)
    return {k: v.cpu()[kt] for k, v in splats.items()}, keep, nv


def keep_mask(n_views, n_min: int) -> np.ndarray:
    """Exactly the splats with n_views >= n_min."""
    return np.asarray(n_views) >= int(n_min)


def train_psnr(run: Path, n: int = 8, device="cuda"):
    """Wiring check: PSNR of the model on `n` of ITS OWN training photos (every 20th), in the mode recorded in config.json."""
    from torchmetrics.image import PeakSignalNoiseRatio
    cfg = json.loads((Path(run) / "config.json").read_text())
    ck = torch.load(Path(run) / "ckpt.pt", map_location="cpu", weights_only=False)
    scene = load_colmap_scene(cfg["scene"], cfg["images"])
    splats = {k: v.to(device) for k, v in ck["splats"].items()}
    names = cfg["train_names"][:20 * n:20]
    psnr = PeakSignalNoiseRatio(data_range=1.0).to(device)
    vals = []
    with torch.no_grad():
        for nm in names:
            i = scene.index(nm)
            pred, _, _ = render_mode(splats, torch.from_numpy(scene.w2c[i]).float().to(device)[None],
                                     torch.from_numpy(scene.K[i]).float().to(device)[None], scene.width, scene.height,
                                     ck["sh_degree"], cfg.get("rasterize_mode", "classic"))
            gt = stock.load_images(scene, [nm], device).float() / 255.0
            vals.append(psnr(pred.permute(0, 3, 1, 2), gt.permute(0, 3, 1, 2)).item())
    return float(np.mean(vals)), names


def render_diff(run: Path, mode_b: str, device="cuda") -> float:
    """Mean abs pixel difference between rendering the run's splats in its own mode and in `mode_b` (one training photo)."""
    cfg = json.loads((Path(run) / "config.json").read_text())
    ck = torch.load(Path(run) / "ckpt.pt", map_location="cpu", weights_only=False)
    scene = load_colmap_scene(cfg["scene"], cfg["images"])
    sp = {k: v.to(device) for k, v in ck["splats"].items()}
    i = scene.index(cfg["train_names"][0])
    a = torch.from_numpy(scene.w2c[i]).float().to(device)[None]
    k = torch.from_numpy(scene.K[i]).float().to(device)[None]
    with torch.no_grad():
        x, _, _ = render_mode(sp, a, k, scene.width, scene.height, ck["sh_degree"], cfg.get("rasterize_mode", "classic"))
        y, _, _ = render_mode(sp, a, k, scene.width, scene.height, ck["sh_degree"], mode_b)
    return float((x - y).abs().mean())


def build_parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene")
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--steps", type=int, default=7000)
    ap.add_argument("--out")
    ap.add_argument("--holdout", default="every8", choices=["every8"])
    ap.add_argument("--train-list")
    ap.add_argument("--test-list")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--render-only", action="store_true")
    ap.add_argument("--mcmc", action="store_true")
    ap.add_argument("--cap", type=int, default=0)
    ap.add_argument("--aa", action="store_true")
    ap.add_argument("--exposure", action="store_true")
    ap.add_argument("--prune-support", type=int, default=0)
    ap.add_argument("--from-run")
    ap.add_argument("--train-psnr")
    ap.add_argument("--n", type=int, default=8)
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.train_psnr:
        v, names = train_psnr(Path(args.train_psnr), args.n)
        print(f"TRAIN_PSNR {v:.4f} over {len(names)} training photos")
        return
    check_args(args)
    if not args.out:
        raise SystemExit("--out is required")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda")

    if args.from_run:     # prune a finished run, no training
        if not args.prune_support:
            raise SystemExit("--from-run is for --prune-support N")
        run = Path(args.from_run)
        cfg = json.loads((run / "config.json").read_text())
        ck = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)
        scene = load_colmap_scene(cfg["scene"], cfg["images"])
        before = len(ck["splats"]["means"])
        pruned, keep, _ = prune_by_support(ck["splats"], scene, cfg["train_names"], args.prune_support, device)
        rec = {"min_views": args.prune_support, "before": before, "after": int(keep.sum()), "from_run": str(run)}
        cfg2 = cfg | {"support_pruned": rec, "out": str(out)}
        ck["splats"] = pruned
        ck["config"] = ck["config"] | {"support_pruned": rec}
        torch.save(ck, out / "ckpt.pt")
        (out / "config.json").write_text(json.dumps(cfg2, indent=1))
        (out / "metrics.json").write_text(json.dumps({"num_gaussians": rec["after"], "support_pruned": rec, "steps": cfg["steps"],
                                                      "seed": cfg["seed"], "n_train": len(cfg["train_names"]), "n_test": 0}, indent=1))
        print(json.dumps(rec))
        return

    scene = load_colmap_scene(args.scene, args.images)
    if args.train_list or args.test_list:
        assert args.train_list and args.test_list, "need both lists"
        train_names, test_names = read_list(args.train_list), read_list(args.test_list)
        assert not set(train_names) & set(test_names), "train/test overlap"
    else:
        train_names, test_names = split_every8(scene.names)
    switches = {"mcmc": args.mcmc, "cap": args.cap or None, "aa": args.aa, "exposure": args.exposure, "prune_support": args.prune_support}
    cfgd = vars(args) | {"train_names": train_names, "test_names": test_names, "git_commit": stock._git_commit(),
                         "rasterize_mode": "antialiased" if args.aa else "classic", "a2_switches": switches}
    (out / "config.json").write_text(json.dumps(cfgd, indent=1))
    splats, secs, peak, scene_scale, expo_stats = train(args, scene, train_names, out, device)
    n_trained = int(len(splats["means"]))
    sd = {k: v.detach().cpu() for k, v in splats.items()}
    if args.prune_support:
        sd, keep, _ = prune_by_support(sd, scene, train_names, args.prune_support, device)
        cfgd["support_pruned"] = {"min_views": args.prune_support, "before": n_trained, "after": int(keep.sum())}
    cfgd["exposure_stats"] = expo_stats
    (out / "config.json").write_text(json.dumps(cfgd, indent=1))
    torch.save({"splats": sd, "sh_degree": 3, "config": vars(args) | {"scene_scale": scene_scale}}, out / "ckpt.pt")
    metrics = {"num_gaussians": int(len(sd["means"])), "num_gaussians_trained": n_trained, "wall_seconds": secs, "peak_vram_gib": peak,
               "steps": args.steps, "seed": args.seed, "git_commit": stock._git_commit(), "n_train": len(train_names),
               "n_test": len(test_names), "a2_switches": switches, "exposure_stats": expo_stats}
    if test_names:
        ev = {k: v.to(device) for k, v in sd.items()}
        from torchmetrics.image import PeakSignalNoiseRatio
        psnr = PeakSignalNoiseRatio(data_range=1.0).to(device)
        per = {}
        with torch.no_grad():
            for nm in test_names:
                i = scene.index(nm)
                pred, _, _ = render_mode(ev, torch.from_numpy(scene.w2c[i]).float().to(device)[None],
                                         torch.from_numpy(scene.K[i]).float().to(device)[None], scene.width, scene.height, 3,
                                         cfgd["rasterize_mode"])
                gt = stock.load_images(scene, [nm], device).float() / 255.0
                per[nm] = psnr(pred.permute(0, 3, 1, 2), gt.permute(0, 3, 1, 2)).item()
        metrics["test_psnr_mean"] = float(np.mean(list(per.values())))
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1))
    print(json.dumps(metrics, indent=1))


if __name__ == "__main__":
    main()
