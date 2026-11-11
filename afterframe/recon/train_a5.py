"""A5 trainer: surface-aligned splats (flat discs) on gsplat 1.5.3's 2D rasteriser `rasterization_2dgs`.

    python -m afterframe.recon.train_a5 --scene S --images I --steps N --out DIR [--train-list f --test-list f] [--seed 0] [--cap N]

Same CLI and folder layout as the stock trainer (`ckpt.pt`, `config.json`, `metrics.json`). Settings are the library's own 2DGS
example (third_party/gsplat/examples/simple_trainer_2dgs.py; every value and its line is listed in docs/A5.md), fixed before any A5
number existed. Nothing is tuned. A5 sees TRAINING photos only.

The checkpoint is marked "2dgs" and its `splats` entry is a `Splats2D`: its `.items()` raises, so the plain loader
(`SplatModel.from_run` / `A1Model.load`) REFUSES the run instead of rendering discs with the 3D call. Use `afterframe.methods.a5.load`.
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

RENDERER = "2dgs"
NEAR, FAR = 0.01, 1e10          # the stock trainer's planes (the example's 0.2 / 200 belong to its normalised world space)
# example simple_trainer_2dgs.py (third_party/gsplat): defaults of `Config` (lines 109-194) and the DefaultStrategy call (lines 354-368).
# NOTE the example ships `normal_loss` (183) and `dist_loss` (190) as False and its benchmark script basic_2dgs.sh passes neither; A5 turns both ON
# with the example's own weights and start steps (the 2DGS method is those regularisers) - a choice fixed now, recorded in docs/A5.md.
EXAMPLE = {
    "prune_opa": 0.05,           # line 128
    "grow_grad2d": 0.0002,       # line 130
    "grow_scale3d": 0.01,        # line 132
    "prune_scale3d": 0.1,        # line 134
    "refine_start_iter": 500,    # line 137
    "refine_stop_iter": 15_000,  # line 139
    "reset_every": 3000,         # line 141
    "refine_every": 100,         # line 143
    "key_for_gradient": "gradient_2dgs",   # lines 348-351, passed at 367
    "normal_lambda": 0.05,       # line 185 (5e-2)
    "normal_start_iter": 7_000,  # line 187
    "dist_lambda": 0.01,         # line 192 (1e-2)
    "dist_start_iter": 3_000,    # line 194
    "ssim_lambda": 0.2,          # line 120, used at 638 (== the stock trainer's 0.8 L1 + 0.2 D-SSIM)
    "init_opa": 0.1, "init_scale": 1.0, "sh_degree": 3, "sh_degree_interval": 1000,
}


class Splats2D(dict):
    """The splat tensors of a 2DGS run. `.items()` raises so that code written for 3D Gaussians (`SplatModel.__init__`,
    `render_depth.main`) cannot silently render discs as blobs. `afterframe.methods.a5.load` reads it with `dict.items`."""

    def items(self):
        raise RuntimeError("this checkpoint holds 2DGS discs (renderer == '2dgs'); load it with afterframe.methods.a5.load, "
                           "never with SplatModel.from_run / A1Model.load (the 3D rasteriser would render garbage)")

    def __reduce__(self):                 # pickling must not call the overridden items()
        import importlib      # by canonical module name, so a run started with `python -m` still unpickles anywhere
        return (importlib.import_module("afterframe.recon.train_a5")._make_splats2d, (dict(dict.items(self)),))


def _make_splats2d(d):
    s = Splats2D()
    dict.update(s, d)
    return s


def plain(splats) -> dict:
    """Splats2D (or any dict) -> an ordinary dict of tensors."""
    return {k: v for k, v in dict.items(splats)}


def render2d(splats, w2c, K, W, H, sh_degree, mode="RGB", distloss=False):
    """-> (rgb clamped [1,H,W,3], alpha [1,H,W,1], extra dict). mode "RGB+D" adds accumulated depth, "RGB+ED" expected depth
    (extra['depth'] [1,H,W,1]); normals / normals_from_depth / distort / info always returned in `extra`."""
    from gsplat import rasterization_2dgs
    colors, alphas, normals, nfd, distort, median, info = rasterization_2dgs(
        means=splats["means"], quats=splats["quats"], scales=torch.exp(splats["scales"]),
        opacities=torch.sigmoid(splats["opacities"]), colors=torch.cat([splats["sh0"], splats["shN"]], 1),
        viewmats=w2c, Ks=K, width=W, height=H, sh_degree=sh_degree, packed=False,
        near_plane=NEAR, far_plane=FAR, render_mode=mode, distloss=distloss)
    extra = {"normals": normals, "normals_from_depth": nfd, "distort": distort, "median": median, "info": info}
    if colors.shape[-1] == 4:
        extra["depth"] = colors[..., 3:4]
    return colors[..., :3].clamp(0, 1), alphas, extra


def make_strategy(args):
    from gsplat import DefaultStrategy
    return DefaultStrategy(verbose=False, prune_opa=EXAMPLE["prune_opa"], grow_grad2d=EXAMPLE["grow_grad2d"],
                           grow_scale3d=EXAMPLE["grow_scale3d"], prune_scale3d=EXAMPLE["prune_scale3d"],
                           refine_start_iter=EXAMPLE["refine_start_iter"], refine_stop_iter=EXAMPLE["refine_stop_iter"],
                           reset_every=EXAMPLE["reset_every"], refine_every=EXAMPLE["refine_every"], absgrad=False,
                           revised_opacity=False, key_for_gradient=EXAMPLE["key_for_gradient"])


def enforce_cap(params, opts, state, cap: int) -> int:
    """Hard cap: if more than `cap` splats exist, remove the (n - cap) with the LOWEST opacity (ties: lowest index first),
    through gsplat's own `ops.remove` so the optimiser moments and the strategy's running state stay aligned.
    Called after every step's densification, so no step STARTS with more than `cap` splats. Returns how many were removed."""
    from gsplat.strategy import ops
    n = len(params["means"])
    if cap <= 0 or n <= cap:
        return 0
    op = torch.sigmoid(params["opacities"].detach())
    order = torch.sort(op, stable=True).indices
    mask = torch.zeros(n, dtype=torch.bool, device=op.device)
    mask[order[: n - cap]] = True
    ops.remove(params, opts, state, mask)
    return int(mask.sum())


def check_args(args):
    if args.cap < 0:
        raise SystemExit("--cap must be >= 0 (0 = no cap)")
    if args.steps < 1:
        raise SystemExit("--steps must be >= 1")


def regulariser_terms(step, args, alphas, extra):
    """The 2DGS example's normal-consistency (lines 659-672) and distortion (674-678) terms; 0 before their start steps."""
    loss = 0.0
    if step > args.normal_start:
        normals = extra["normals"].squeeze(0).permute(2, 0, 1)
        nfd = (extra["normals_from_depth"] * alphas.squeeze(0).detach()).permute(2, 0, 1) \
            if extra["normals_from_depth"].dim() == 3 else \
            (extra["normals_from_depth"].squeeze(0) * alphas.squeeze(0).detach()).permute(2, 0, 1)
        loss = loss + args.normal_lambda * (1 - (normals * nfd).sum(0))[None].mean()
    if step > args.dist_start:
        loss = loss + args.dist_lambda * extra["distort"].mean()
    return loss


def train(args, scene: ColmapScene, train_names, out: Path, device):
    from torchmetrics.functional.image import structural_similarity_index_measure as tm_ssim
    check_args(args)
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    t0 = time.time()
    torch.cuda.reset_peak_memory_stats()
    tr_idx = [scene.index(n) for n in train_names]
    imgs = stock.load_images(scene, train_names, device)         # training photos only
    w2c = torch.from_numpy(scene.w2c[tr_idx]).float().to(device)
    Ks = torch.from_numpy(scene.K[tr_idx]).float().to(device)
    cam_pos = np.linalg.inv(scene.w2c[tr_idx])[:, :3, 3]
    scene_scale = float(np.linalg.norm(cam_pos - cam_pos.mean(0), axis=1).max()) * 1.1

    lrs = dict(means=1.6e-4, scales=5e-3, quats=1e-3, opacities=5e-2, sh0=2.5e-3)     # = example lines 248-261 = stock
    splats, opts = stock.init_splats(scene.points, scene.points_rgb, scene_scale, EXAMPLE["sh_degree"], EXAMPLE["init_opa"], device, lrs)
    if args.cap and len(splats["means"]) > args.cap:
        raise SystemExit(f"--cap {args.cap} is below the {len(splats['means'])} initial splats")
    strategy = make_strategy(args)
    strategy.check_sanity(splats, opts)
    state = strategy.initialize_state(scene_scale=scene_scale)
    sched = torch.optim.lr_scheduler.ExponentialLR(opts["means"], gamma=0.01 ** (1.0 / args.steps))
    print(f"renderer=2dgs scene_scale={scene_scale:.3f} train={len(train_names)} init_discs={len(splats['means'])} cap={args.cap or None}", flush=True)

    counts, max_after, removed_total, max_before_trim = [], len(splats["means"]), 0, len(splats["means"])
    perm = []
    for step in range(args.steps):
        if not perm:
            perm = torch.randperm(len(tr_idx)).tolist()
        j = perm.pop()
        sh_deg = min(step // EXAMPLE["sh_degree_interval"], EXAMPLE["sh_degree"])
        pred, alphas, extra = render2d(splats, w2c[j:j + 1], Ks[j:j + 1], scene.width, scene.height, sh_deg, "RGB+D",
                                       distloss=step > args.dist_start)
        gt = imgs[j:j + 1].float() / 255.0
        strategy.step_pre_backward(splats, opts, state, step, extra["info"])
        l1 = (pred - gt).abs().mean()
        ssl = 1.0 - tm_ssim(pred.permute(0, 3, 1, 2), gt.permute(0, 3, 1, 2), data_range=1.0)
        loss = (1 - EXAMPLE["ssim_lambda"]) * l1 + EXAMPLE["ssim_lambda"] * ssl + regulariser_terms(step, args, alphas, extra)
        loss.backward()
        for o in opts.values():
            o.step()
            o.zero_grad(set_to_none=True)
        sched.step()
        strategy.step_post_backward(splats, opts, state, step, extra["info"], packed=False)
        max_before_trim = max(max_before_trim, len(splats["means"]))
        if args.cap:
            removed_total += enforce_cap(splats, opts, state, args.cap)
        n = len(splats["means"])
        max_after = max(max_after, n)
        if step % 100 == 0 or step == args.steps - 1:
            counts.append([step, n])
        if step % 500 == 0 or step == args.steps - 1:
            print(f"step {step} loss {loss.item():.4f} l1 {l1.item():.4f} n={n} t={time.time() - t0:.0f}s", flush=True)
    secs = time.time() - t0
    peak = torch.cuda.max_memory_allocated() / 2 ** 30
    return splats, {"wall_seconds": secs, "peak_vram_gib": peak, "scene_scale": scene_scale, "count_log": counts,
                    "max_count_after_step": int(max_after), "max_count_before_trim": int(max_before_trim),
                    "removed_by_cap": int(removed_total)}


def psnr_on(splats, scene, names, sh_degree, device) -> dict:
    """PSNR of the (in-memory) discs on the given photos; the trainer's own render function."""
    from torchmetrics.image import PeakSignalNoiseRatio
    psnr = PeakSignalNoiseRatio(data_range=1.0).to(device)
    out = {}
    with torch.no_grad():
        for nm in names:
            i = scene.index(nm)
            pred, _, _ = render2d(splats, torch.from_numpy(scene.w2c[i]).float().to(device)[None],
                                  torch.from_numpy(scene.K[i]).float().to(device)[None], scene.width, scene.height, sh_degree)
            gt = stock.load_images(scene, [nm], device).float() / 255.0
            out[nm] = float(psnr(pred.permute(0, 3, 1, 2), gt.permute(0, 3, 1, 2)).item())
    return out


def check_names(train_names, n=8):
    """The wiring-check photos: every 20th TRAINING photo (same rule as step 27)."""
    return list(train_names)[:20 * n:20]


def build_parser():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene")
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--steps", type=int, default=30000)
    ap.add_argument("--out")
    ap.add_argument("--holdout", default="every8", choices=["every8"])
    ap.add_argument("--train-list")
    ap.add_argument("--test-list")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--cap", type=int, default=0, help="never hold more than N discs (0 = no cap)")
    ap.add_argument("--normal-lambda", type=float, default=EXAMPLE["normal_lambda"])
    ap.add_argument("--normal-start", type=int, default=EXAMPLE["normal_start_iter"])
    ap.add_argument("--dist-lambda", type=float, default=EXAMPLE["dist_lambda"])
    ap.add_argument("--dist-start", type=int, default=EXAMPLE["dist_start_iter"])
    return ap


def main(argv=None):
    args = build_parser().parse_args(argv)
    check_args(args)
    if not args.out or not args.scene:
        raise SystemExit("--scene and --out are required")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda")
    scene = load_colmap_scene(args.scene, args.images)
    if args.train_list or args.test_list:
        assert args.train_list and args.test_list, "need both lists"
        train_names, test_names = read_list(args.train_list), read_list(args.test_list)
        assert not set(train_names) & set(test_names), "train/test overlap"
    else:
        train_names, test_names = split_every8(scene.names)
    cfgd = vars(args) | {"train_names": train_names, "test_names": test_names, "git_commit": stock._git_commit(),
                         "renderer": RENDERER, "2dgs": True, "a5_settings": EXAMPLE | {"near": NEAR, "far": FAR}}
    (out / "config.json").write_text(json.dumps(cfgd, indent=1))
    splats, info = train(args, scene, train_names, out, device)
    sd = {k: v.detach().cpu() for k, v in splats.items()}
    names = check_names(train_names)
    chk = psnr_on(splats, scene, names, EXAMPLE["sh_degree"], device)
    torch.save({"splats": _make_splats2d(sd), "sh_degree": EXAMPLE["sh_degree"], "renderer": RENDERER,
                "config": vars(args) | {"scene_scale": info["scene_scale"], "renderer": RENDERER}}, out / "ckpt.pt")
    metrics = {"num_gaussians": int(len(sd["means"])), "renderer": RENDERER, "steps": args.steps, "seed": args.seed,
               "git_commit": stock._git_commit(), "n_train": len(train_names), "n_test": len(test_names), "cap": args.cap or None,
               "train_check_psnr": chk, "train_check_psnr_mean": float(np.mean(list(chk.values()))), **info}
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1))
    print(json.dumps({k: v for k, v in metrics.items() if k not in ("count_log", "train_check_psnr")}, indent=1))


if __name__ == "__main__":
    main()
