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
  --needle W  (added 2026-11-12, NOT preregistered; never part of the A2 entrant) adds W * the shape limit of
              afterframe/recon/shape.py from the first step on: no long needles, no oversized splats.
  --thin W    (added 2026-11-12, NOT one of the four preregistered switches; never part of the A2 entrant) adds
              W * thickness_loss from step THIN_START on: the mean over the picture of var(z) / mean(z)^2 along each ray,
              taken with the blending weights, saturating at THIN_SATURATE per ray. One thin surface gives 0; matter spread over
              a fifth of the distance 0.04 before saturation (0.029 after).
              Costs a second render per step.
  --depth-inv ALIGNED.npz [--depth-inv-weight 1.0 --depth-inv-final 0.01]  (added 2026-11-12, NOT preregistered) adds the
      reference code's depth term: L1 between rendered and map INVERSE depth, maps from afterframe.recon.depth_align.
  --sh-max N  (added 2026-11-12, NOT preregistered) caps the degree of view-dependent colour (default 3 = stock).
  --init-points FUSED.npz [--init-max N]  (added 2026-11-12, NOT preregistered) starts from the fused depth cloud of
      afterframe/recon/depth_fuse.py: its points (all, or a seeded random sample of N) are ADDED to the camera solve's points,
      one start splat per point, sized by the stock rule (distance to its 3 nearest neighbours). The solve's points stay
      because the cloud has holes (owner clip: 23 % of the solve's points lie more than one camera spacing from any cloud point).
      Refused when the cloud was made with a photo that is not a training photo. Nothing else in the loop changes.
  --depth-prior FILE.npz [--depth-weight 0.2]  (added 2026-11-12, NOT preregistered either) adds
              W * (1 - Pearson correlation) between the rendered depth and a depth map of the same training photo from a
              feed-forward multi-view model (the file afterframe/poses/ff_mapanything.py or ff_da3.py writes: names, depth, conf),
              each pixel weighted by 1 - 1/conf and by the rendered coverage. The correlation ignores the map's scale and offset,
              so the two need not share units. The file must have been made from the TRAINING photos only. Shares the second
              render with --thin.
  --init-ckpt RUN [--pseudo-cams FILE.json --pseudo-weight W --pseudo-every N]  (added 2026-11-14 for the labelled GUESS layer,
      run pq-20261114-guess; never part of a faithful build) fine-tunes a finished run: its splats are the start (fresh Adam, the
      stock learning rates except means 1.6e-5 -> 1.6e-6 x the PARENT's scene_scale, SH degree 3 from step 0, fresh densify state).
      With pseudo views, every N-th step (step % N == N - 1) is one generated view (w2c, K, repaired PNG) with the stock photo loss
      times W instead of a real photo; nothing else is added on those steps. config.json keeps train_names = the REAL photos only and
      records everything under `guess`. Refused with --from-run / --mcmc / --init-points, on another scene or image folder, or when a
      training photo here is not one of RUN's. With none of these flags set, config.json, ckpt.pt and the loop are exactly the old ones
      (tests/test_recon_guess_flags.py runs both trainers side by side).
Needs CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import torch

from afterframe.ingest.colmap_scene import ColmapScene, load_colmap_scene, read_list, split_every8
from afterframe.recon import train_gsplat as stock
from afterframe.recon.shape import needle_loss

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


THIN_START = 3000        # steps before the thickness loss starts (the library's 2DGS example starts its distortion loss there)
THIN_SATURATE = 0.1      # a ray's penalty is r / (1 + r / 0.1): about r for a foggy wall (r = 0.05 at a spread of 22 % of the distance),
                         # never above 0.1, and its pull fades as 1 / (1 + r / 0.1)^2. Added 2026-11-12 after the first run without it
                         # (runs/make/owner_land1_thin): an almost opaque clump 1-2 % of the scene depth in front of a camera has r
                         # near 19, and the cheapest way down was to make it fully opaque: 13 of 392 training cameras ended blocked.


def depth_moments(splats, w2c, K, W, H):
    """One extra render: coverage [H,W], and the blending-weighted mean of z and of z^2 along each ray [H,W]."""
    from gsplat import rasterization
    z = (splats["means"] @ w2c[0, :3, :3].T + w2c[0, :3, 3])[:, 2:3]
    out, alpha, _ = rasterization(means=splats["means"], quats=splats["quats"], scales=torch.exp(splats["scales"]),
                                  opacities=torch.sigmoid(splats["opacities"]), colors=torch.cat([z, z * z], 1), viewmats=w2c, Ks=K,
                                  width=W, height=H, packed=False, near_plane=0.01, far_plane=1e10)
    a = alpha[0, ..., 0]
    return a, out[0, ..., 0] / a.clamp(min=1e-6), out[0, ..., 1] / a.clamp(min=1e-6)


def thickness_from_moments(a, ez, ez2):
    rel = (ez2 - ez * ez).clamp(min=0) / ez.clamp(min=1e-6) ** 2
    rel = rel / (1.0 + rel / THIN_SATURATE)
    return (rel * a.detach()).mean()


def thickness_loss(splats, w2c, K, W, H):
    """Mean over the picture of the squared RELATIVE spread of depth along a ray: var_w(z) / E_w(z)^2, with w the blending
    weights the rasteriser gives each Gaussian at that pixel (weighted by the pixel's coverage, so empty pixels count 0).
    Exactly 0 when every ray stops on one Gaussian; it grows with how far apart the things a ray blends are, and saturates at
    THIN_SATURATE per ray so that it can never out-vote the photos (see the constant)."""
    return thickness_from_moments(*depth_moments(splats, w2c, K, W, H))


def weighted_pearson(x, y, w):
    """Pearson correlation of x and y with non-negative weights w (same shape). 1 for y = a x + b with a > 0, -1 for a < 0."""
    w = w / w.sum().clamp(min=1e-12)
    dx, dy = x - (w * x).sum(), y - (w * y).sum()
    return (w * dx * dy).sum() / ((w * dx * dx).sum() * (w * dy * dy).sum()).clamp(min=1e-20).sqrt()


def depth_prior_loss(ez, alpha, prior, weight):
    """1 - correlation between the rendered depth `ez` and the prior depth map, over the pixels the prior trusts (`weight`,
    0..1) and the scene covers (`alpha`, taken without gradient). 0 = the same shape up to scale and offset, 1 = unrelated,
    2 = reversed. A picture with no trusted, covered pixel adds 0."""
    w = (weight * alpha.detach()).clamp(min=0)
    if float(w.sum()) <= 1e-6:
        return ez.sum() * 0.0
    return 1.0 - weighted_pearson(ez, prior, w)


class DepthPrior:
    """Depth and confidence maps per training photo from a feed-forward model's .npz (names [N], depth [N,h,w], conf [N,h,w],
    conf >= 1 with 1 = least sure), resized to the training picture. The maps must come from the same pictures (any size: the
    adapters resize each axis on its own without cropping, so a plain resize back is exact). A photo the file lacks gets None."""

    def __init__(self, path, names, width: int, height: int):
        d = np.load(path)
        idx = {str(n): i for i, n in enumerate(d["names"])}
        self.rows = [idx.get(str(n), -1) for n in names]
        self.depth, self.conf = d["depth"], d["conf"]
        h, w = self.depth.shape[1:]
        if abs((w / h) / (width / height) - 1.0) > 0.02:
            raise SystemExit(f"--depth-prior: maps are {w} x {h}, training pictures {width} x {height}: not made from these pictures")
        self.size = (int(height), int(width))
        self.n_found = sum(r >= 0 for r in self.rows)

    def get(self, j: int, device):
        """(depth [H,W], weight [H,W] in 0..1) for training photo j, or None."""
        r = self.rows[j]
        if r < 0:
            return None
        both = torch.from_numpy(np.stack([self.depth[r], self.conf[r]])).float().to(device)[None]
        both = torch.nn.functional.interpolate(both, size=self.size, mode="bilinear", align_corners=False)[0]
        return both[0], 1.0 - 1.0 / both[1].clamp(min=1.0)


def inverse_depth_render(splats, w2c, K, W, H):
    """Blended INVERSE depth [H,W]: the sum over the Gaussians on a ray of blending weight / z. Not divided by the coverage, so
    an empty pixel reads 0 (infinitely far), as the reference Gaussian splatting code renders it for its depth term."""
    from gsplat import rasterization
    z = (splats["means"] @ w2c[0, :3, :3].T + w2c[0, :3, 3])[:, 2:3]
    out, _, _ = rasterization(means=splats["means"], quats=splats["quats"], scales=torch.exp(splats["scales"]),
                              opacities=torch.sigmoid(splats["opacities"]), colors=1.0 / z.clamp(min=0.01), viewmats=w2c, Ks=K,
                              width=W, height=H, packed=False, near_plane=0.01, far_plane=1e10)
    return out[0, ..., 0]


def depth_inv_weight(step: int, steps: int, init: float = 1.0, final: float = 0.01) -> float:
    """Weight of the aligned-depth term at a step: `init` at the start, `final` at the end, along a geometric curve in between
    (the reference code's schedule, 1.0 -> 0.01). The maps shape the scene early and let the photos decide late."""
    t = min(max(step / max(steps, 1), 0.0), 1.0)
    if init <= 0 or final <= 0:
        return float(init * (1.0 - t) + final * t)
    return float(init * (final / init) ** t)


def depth_inv_loss(inv_render, inv_prior):
    """Mean over the WHOLE picture of |rendered inverse depth - map inverse depth| on the pixels where the map has a value
    (> 0). 0 when they agree there; pixels without a map value add nothing."""
    return ((inv_render - inv_prior).abs() * (inv_prior > 0).float()).mean()


class DepthInv:
    """Aligned inverse-depth maps per training photo, from afterframe/recon/depth_align.py (names [N], inv [N,h,w] in the camera
    solve's units with 0 = no value, reliable [N]). A photo the file lacks, or marks not reliable, gets None."""

    def __init__(self, path, names, width: int, height: int):
        d = np.load(path)
        idx = {str(n): i for i, n in enumerate(d["names"])}
        ok = d["reliable"]
        self.rows = [idx[str(n)] if str(n) in idx and bool(ok[idx[str(n)]]) else -1 for n in names]
        self.inv = d["inv"]
        h, w = self.inv.shape[1:]
        if abs((w / h) / (width / height) - 1.0) > 0.02:
            raise SystemExit(f"--depth-inv: maps are {w} x {h}, training pictures {width} x {height}: not made from these pictures")
        self.size = (int(height), int(width))
        self.n_found = sum(r >= 0 for r in self.rows)

    def get(self, j: int, device):
        """Inverse depth [H,W] of training photo j (nearest-neighbour resize, so 'no value' pixels stay exactly 0), or None."""
        r = self.rows[j]
        if r < 0:
            return None
        m = torch.from_numpy(self.inv[r].astype(np.float32)).to(device)[None, None]
        return torch.nn.functional.interpolate(m, size=self.size, mode="nearest")[0, 0]


def sh_degree_at(step: int, sh_max: int = 3) -> int:
    """View-dependent colour terms in use at a training step: one more degree every 1,000 steps (the library example's
    schedule), never above sh_max. sh_max 3 is the stock behaviour; a lower cap (--sh-max, added 2026-11-12, NOT a
    preregistered switch) leaves the higher terms at their zero start, so the saved model draws the same at any degree."""
    return min(step // 1000, 3, max(0, int(sh_max)))


def load_init_points(path, sparse_xyz, sparse_rgb, max_points: int = 0, seed: int = 0, train_names=None):
    """Start points for --init-points: the fused cloud's points FOLLOWED BY the camera solve's own points (so the only change
    against a normal run is points added: where the cloud has a hole, the solve's points still seed the scene).
    path: afterframe/recon/depth_fuse.py's file (points [M,3], colors [M,3] uint8, meta_json with the photos that made it).
    max_points > 0: a seeded random sample of that many CLOUD points (the solve's points are never dropped).
    train_names: the cloud must not have been made with a photo outside this list (a test frame): refused if it was.
    Returns (points [P,3] float64, colours [P,3] uint8, info dict)."""
    d = np.load(path)
    if "points" not in d.files or "colors" not in d.files:
        raise SystemExit(f"--init-points: {path} has no points / colors (expected afterframe.recon.depth_fuse's file)")
    p, c = np.asarray(d["points"], np.float64).reshape(-1, 3), np.asarray(d["colors"])
    if len(c) != len(p) or c.dtype != np.uint8:
        raise SystemExit(f"--init-points: {path} has {len(p)} points and {len(c)} colours of type {c.dtype} (expected one uint8 colour per point)")
    ok = np.isfinite(p).all(1)
    p, c = p[ok], c[ok]
    if len(p) == 0:
        raise SystemExit(f"--init-points: {path} holds no usable point")
    photos = json.loads(str(d["meta_json"])).get("photos") if "meta_json" in d.files else None
    if photos is not None and train_names is not None:
        extra = sorted(set(photos) - set(train_names))
        if extra:
            raise SystemExit(f"--init-points: {len(extra)} of the {len(photos)} photos that made {path} are not training photos "
                             f"(first: {extra[0]}): build the cloud with depth_fuse --list TRAIN.txt")
    n_cloud = len(p)
    if max_points and n_cloud > max_points:
        keep = np.sort(np.random.default_rng(seed).choice(n_cloud, int(max_points), replace=False))
        p, c = p[keep], c[keep]
    info = {"cloud_points": int(n_cloud), "cloud_points_used": int(len(p)), "sparse_points": int(len(sparse_xyz)),
            "cloud_photos": len(photos) if photos is not None else None, "cloud_photos_checked": photos is not None and train_names is not None}
    return (np.concatenate([p, np.asarray(sparse_xyz, np.float64).reshape(-1, 3)]),
            np.concatenate([c, np.asarray(sparse_rgb, np.uint8).reshape(-1, 3)]), info)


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
    check_guess_args(args)


# ---- guess-layer fine-tune (run pq-20261114-guess, docs in the module docstring); every default = off = the old trainer
GUESS_DEFAULTS = {"init_ckpt": None, "pseudo_cams": None, "pseudo_weight": 0.0, "pseudo_every": 3}
GUESS_KEYS = tuple(GUESS_DEFAULTS)
GUESS_MEANS_LR = (1.6e-5, 1.6e-6)     # x scene_scale, first and last step: where a 30k-step stock run ends (1.6e-4 x 0.01)
GUESS_LRS = dict(means=GUESS_MEANS_LR[0], scales=5e-3, quats=1e-3, opacities=5e-2, sh0=2.5e-3)   # the rest = the stock rates
SPLAT_KEYS = ("means", "scales", "quats", "opacities", "sh0", "shN")


def guess_on(args) -> bool:
    """True when any of the four guess flags differs from its default."""
    return any(getattr(args, k, d) != d for k, d in GUESS_DEFAULTS.items())


def config_args(args) -> dict:
    """vars(args) without the guess flags: what config.json and ckpt['config'] held before them (same keys, same order). The
    guess settings are recorded under the separate key `guess`, only when one is set."""
    return {k: v for k, v in vars(args).items() if k not in GUESS_KEYS}


def check_guess_args(args):
    if not guess_on(args):
        return
    if not args.init_ckpt:
        raise SystemExit("--pseudo-cams / --pseudo-weight / --pseudo-every are for a fine-tune: they need --init-ckpt RUN")
    for flag, on in (("--from-run", args.from_run), ("--mcmc", args.mcmc), ("--init-points", args.init_points)):
        if on:
            raise SystemExit(f"--init-ckpt cannot be combined with {flag}")
    if args.pseudo_weight < 0:
        raise SystemExit(f"--pseudo-weight {args.pseudo_weight}: must be >= 0")
    if args.pseudo_cams and args.pseudo_weight <= 0:
        raise SystemExit("--pseudo-cams needs --pseudo-weight W > 0 (0 = off)")
    if args.pseudo_weight > 0 and not args.pseudo_cams:
        raise SystemExit("--pseudo-weight needs --pseudo-cams FILE.json")
    if args.pseudo_every != GUESS_DEFAULTS["pseudo_every"] and not args.pseudo_cams:
        raise SystemExit("--pseudo-every needs --pseudo-cams FILE.json")
    if args.pseudo_every < 2:
        raise SystemExit(f"--pseudo-every {args.pseudo_every}: must be >= 2 (real photos keep the other steps)")


def is_pseudo_step(step: int, every: int) -> bool:
    """Every `every`-th step is a pseudo-view step: step % every == every - 1 (every 3: steps 2, 5, 8, ...)."""
    return step % every == every - 1


def guess_means_gamma(steps: int) -> float:
    return (GUESS_MEANS_LR[1] / GUESS_MEANS_LR[0]) ** (1.0 / steps)


def _sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def load_init_ckpt(run, scene, images, train_names):
    """The parent run for --init-ckpt, checked: same scene folder (resolved) and image folder, every training photo of this run is
    one of the parent's, splats and scene_scale present. Returns (ckpt dict, info {init_ckpt, init_ckpt_sha256, scene_scale})."""
    run = Path(run)
    if not (run / "ckpt.pt").is_file() or not (run / "config.json").is_file():
        raise SystemExit(f"--init-ckpt {run}: needs ckpt.pt and config.json there")
    cfg = json.loads((run / "config.json").read_text())
    if not cfg.get("scene") or Path(cfg["scene"]).resolve() != Path(scene).resolve():
        raise SystemExit(f"--init-ckpt {run}: trained on scene {cfg.get('scene')}, this run is on scene {scene}")
    if str(cfg.get("images")) != str(images):
        raise SystemExit(f"--init-ckpt {run}: trained on images {cfg.get('images')!r}, this run on images {images!r}")
    extra = sorted(set(train_names) - set(cfg.get("train_names") or []))
    if extra:
        raise SystemExit(f"--init-ckpt {run}: {len(extra)} of this run's {len(train_names)} photos are not training photos of the "
                         f"parent (first: {extra[0]})")
    ck = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)
    missing = [k for k in SPLAT_KEYS if k not in (ck.get("splats") or {})]
    if missing:
        raise SystemExit(f"--init-ckpt {run}: ckpt.pt lacks splat parameter(s) {missing}")
    ss = (ck.get("config") or {}).get("scene_scale")
    if ss is None or not np.isfinite(float(ss)) or float(ss) <= 0:
        raise SystemExit(f"--init-ckpt {run}: ckpt.pt config has no usable scene_scale ({ss})")
    return ck, {"init_ckpt": str(run.resolve()), "init_ckpt_sha256": _sha256_file(run / "ckpt.pt"), "scene_scale": float(ss)}


def splats_from_ckpt(sd: dict, scene_scale: float, device, lrs=None):
    """Trainable copies of a checkpoint's splats + one fresh Adam per parameter, built as stock.init_splats builds them."""
    lrs = GUESS_LRS if lrs is None else lrs
    P = torch.nn.ParameterDict({k: torch.nn.Parameter(sd[k].detach().float().clone()) for k in SPLAT_KEYS}).to(device)
    lr = {"means": lrs["means"] * scene_scale, "scales": lrs["scales"], "quats": lrs["quats"],
          "opacities": lrs["opacities"], "sh0": lrs["sh0"], "shN": lrs["sh0"] / 20}
    opts = {k: torch.optim.Adam([{"params": P[k], "lr": lr[k], "name": k}], eps=1e-15, fused=True) for k in P}
    return P, opts


def load_pseudo_cams(path, train_names=None):
    """Validate a pseudo-view file: {"views": [...]} (other top-level keys allowed, optional W / H) or a bare list of views; each
    view {name, w2c 4x4 world-to-camera, K 3x3 pinhole for ITS picture, file = absolute path of an existing picture, optional
    W / H}. Refused: no view, a name twice or equal to a training photo, a non-rigid or mirrored pose, bad intrinsics, a missing or
    relative file, a stated size that is not the picture's. Returns (views [{name, w2c, K, file, size (W, H)}], sha256 of the file)."""
    from PIL import Image
    p = Path(path)
    if not p.is_file():
        raise SystemExit(f"--pseudo-cams {p}: missing")
    raw = p.read_bytes()
    try:
        doc = json.loads(raw)
    except ValueError as e:
        raise SystemExit(f"--pseudo-cams {p}: not JSON ({e})")
    views = doc if isinstance(doc, list) else (doc.get("views") if isinstance(doc, dict) else None)
    if not isinstance(views, list) or not views:
        raise SystemExit(f"--pseudo-cams {p}: holds no view")
    top = doc if isinstance(doc, dict) else {}
    train, seen, out = set(train_names or ()), set(), []
    for i, v in enumerate(views):
        tag = f"--pseudo-cams {p}: view {i}"
        if not isinstance(v, dict):
            raise SystemExit(f"{tag} is not an object")
        name = v.get("name")
        if not isinstance(name, str) or not name:
            raise SystemExit(f"{tag} has no name")
        if name in seen:
            raise SystemExit(f"{tag}: name {name} appears twice")
        if name in train:
            raise SystemExit(f"{tag}: name {name} is the name of a training photo")
        seen.add(name)
        try:
            w2c, K = np.asarray(v["w2c"], np.float64), np.asarray(v["K"], np.float64)
        except (KeyError, ValueError, TypeError):
            raise SystemExit(f"{tag} ({name}) needs w2c 4x4 and K 3x3 as number arrays")
        if w2c.shape != (4, 4):
            raise SystemExit(f"{tag} ({name}): w2c is {w2c.shape}, not 4x4")
        if K.shape != (3, 3):
            raise SystemExit(f"{tag} ({name}): K is {K.shape}, not 3x3")
        if not (np.isfinite(w2c).all() and np.isfinite(K).all()):
            raise SystemExit(f"{tag} ({name}): w2c or K not finite")
        R = w2c[:3, :3]
        if not (np.allclose(w2c[3], [0, 0, 0, 1], atol=1e-6) and np.allclose(R @ R.T, np.eye(3), atol=1e-4) and np.linalg.det(R) > 0):
            raise SystemExit(f"{tag} ({name}): w2c is not a rigid camera pose (rotation + translation, no mirror)")
        f = v.get("file")
        if not isinstance(f, str) or not f:
            raise SystemExit(f"{tag} ({name}) has no file")
        fp = Path(f)
        if not fp.is_absolute():
            raise SystemExit(f"{tag} ({name}): file {f} is not an absolute path")
        if not fp.is_file():
            raise SystemExit(f"{tag} ({name}): file {f} is missing")
        with Image.open(fp) as im:
            size = (int(im.size[0]), int(im.size[1]))
        for key, k in (("W", 0), ("H", 1)):
            stated = v.get(key, top.get(key))
            if stated is not None and int(stated) != size[k]:
                raise SystemExit(f"{tag} ({name}): stated size {key} = {stated}, the picture is {size[0]} x {size[1]}")
        fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]
        if not (fx > 0 and fy > 0 and K[0, 1] == 0 and K[1, 0] == 0 and np.array_equal(K[2], [0, 0, 1])
                and 0 < cx < size[0] and 0 < cy < size[1]):
            raise SystemExit(f"{tag} ({name}): K is not pinhole intrinsics for a {size[0]} x {size[1]} picture")
        out.append({"name": name, "w2c": w2c, "K": K, "file": str(fp), "size": size})
    return out, hashlib.sha256(raw).hexdigest()


class PseudoViews:
    """The validated pseudo views, their pictures decoded once and kept on the CPU as uint8; one copied to the device per step."""

    def __init__(self, path, train_names=None):
        from PIL import Image
        self.path = Path(path)
        self.views, self.sha256 = load_pseudo_cams(path, train_names)
        self.imgs = []
        for v in self.views:
            with Image.open(v["file"]) as im:
                self.imgs.append(torch.from_numpy(np.asarray(im.convert("RGB")).copy()))
        self.n = len(self.views)

    def get(self, i: int, device):
        """(w2c [1,4,4], K [1,3,3], W, H, picture [1,H,W,3] in 0..1) of view i."""
        v = self.views[i]
        return (torch.from_numpy(v["w2c"]).float().to(device)[None], torch.from_numpy(v["K"]).float().to(device)[None],
                v["size"][0], v["size"][1], self.imgs[i].to(device)[None].float() / 255.0)


def train(args, scene: ColmapScene, train_names, out: Path, device, init=None, init_ckpt=None, pseudo=None):
    """init: (points [P,3], colours [P,3] uint8) to start from instead of the camera solve's points (see load_init_points).
    init_ckpt: a parent checkpoint dict (load_init_ckpt) to fine-tune; pseudo: PseudoViews (only with init_ckpt)."""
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

    if init_ckpt is None:
        lrs = dict(means=1.6e-4, scales=5e-3, quats=1e-3, opacities=5e-2, sh0=2.5e-3)
        init_opa = MCMC_INIT_OPACITY if args.mcmc else 0.1
        pts0, rgb0 = (scene.points, scene.points_rgb) if init is None else init
        splats, opts = stock.init_splats(pts0, rgb0, scene_scale, 3, init_opa, device, lrs)
        sh_fixed = None
    else:   # guess fine-tune: the parent's splats and scene_scale (densify thresholds as the parent had them), SH 3 from step 0
        scene_scale = float(init_ckpt["config"]["scene_scale"])
        splats, opts = splats_from_ckpt(init_ckpt["splats"], scene_scale, device)
        sh_fixed = min(int(init_ckpt.get("sh_degree", 3)), int(getattr(args, "sh_max", 3)))
    if args.mcmc:
        if len(splats["means"]) > args.cap:
            raise SystemExit(f"--cap {args.cap} is below the {len(splats['means'])} initial splats")
        with torch.no_grad():
            splats["scales"].add_(float(np.log(MCMC_INIT_SCALE)))
    strategy = make_strategy(args, args.steps)
    strategy.check_sanity(splats, opts)
    state = strategy.initialize_state(scene_scale=scene_scale) if not args.mcmc else strategy.initialize_state()
    sched = torch.optim.lr_scheduler.ExponentialLR(opts["means"], gamma=0.01 ** (1.0 / args.steps) if init_ckpt is None
                                                   else guess_means_gamma(args.steps))
    expo = Exposure(len(train_names), device) if args.exposure else None
    expo_opt = torch.optim.Adam(expo.parameters(), lr=EXPOSURE_LR) if expo is not None else None
    print(f"scene_scale={scene_scale:.3f} train={len(train_names)} init_gaussians={len(splats['means'])} mode={mode} "
          f"mcmc={args.mcmc} cap={args.cap} exposure={args.exposure}")
    if init_ckpt is not None:
        print(f"guess fine-tune: parent splats {len(splats['means'])}, scene_scale {scene_scale:.3f} (parent), SH {sh_fixed} from step 0, "
              f"means lr {GUESS_MEANS_LR[0]} -> {GUESS_MEANS_LR[1]} x scene_scale; pseudo views "
              f"{pseudo.n if pseudo is not None else 0}, weight {args.pseudo_weight}, every {args.pseudo_every}", flush=True)

    prior = DepthPrior(args.depth_prior, train_names, scene.width, scene.height) if getattr(args, "depth_prior", None) else None
    if prior is not None:
        print(f"depth prior: {prior.n_found} of {len(train_names)} training photos have a map, weight {args.depth_weight}")
        if prior.n_found == 0:
            raise SystemExit("--depth-prior: the file holds none of the training photos")
    dinv = DepthInv(args.depth_inv, train_names, scene.width, scene.height) if getattr(args, "depth_inv", None) else None
    if dinv is not None:
        print(f"aligned depth maps: {dinv.n_found} of {len(train_names)} training photos have a reliable map, "
              f"weight {args.depth_inv_weight} -> {args.depth_inv_final}")
        if dinv.n_found == 0:
            raise SystemExit("--depth-inv: the file holds no reliable map of a training photo")
    perm = []
    pperm, pgen = [], (torch.Generator().manual_seed(int(args.seed) + 1) if pseudo is not None else None)
    for step in range(args.steps):
        if pseudo is not None and is_pseudo_step(step, args.pseudo_every):     # a generated view: photo loss x weight, nothing else
            if not pperm:
                pperm = torch.randperm(pseudo.n, generator=pgen).tolist()
            pw2c, pK, pW, pH, pgt = pseudo.get(pperm.pop(), device)
            pred, _, info = render_mode(splats, pw2c, pK, pW, pH, sh_fixed, mode)
            if not args.mcmc:
                strategy.step_pre_backward(splats, opts, state, step, info)
            l1 = (pred - pgt).abs().mean()
            ssl = 1.0 - tm_ssim(pred.permute(0, 3, 1, 2), pgt.permute(0, 3, 1, 2), data_range=1.0)
            loss = args.pseudo_weight * (0.8 * l1 + 0.2 * ssl)
        else:
            if not perm:
                perm = torch.randperm(len(tr_idx)).tolist()
            j = perm.pop()
            sh_deg = sh_degree_at(step, getattr(args, "sh_max", 3)) if sh_fixed is None else sh_fixed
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
            thin_on = args.thin > 0 and step >= THIN_START
            pri = prior.get(j, device) if prior is not None else None
            if thin_on or pri is not None:
                a_z, ez, ez2 = depth_moments(splats, w2c[j:j + 1], Ks[j:j + 1], scene.width, scene.height)
                if thin_on:
                    loss = loss + args.thin * thickness_from_moments(a_z, ez, ez2)
                if pri is not None:
                    loss = loss + args.depth_weight * depth_prior_loss(ez, a_z, pri[0], pri[1])
            dmap = dinv.get(j, device) if dinv is not None else None
            if dmap is not None:
                loss = loss + depth_inv_weight(step, args.steps, args.depth_inv_weight, args.depth_inv_final) * depth_inv_loss(
                    inverse_depth_render(splats, w2c[j:j + 1], Ks[j:j + 1], scene.width, scene.height), dmap)
            if args.needle > 0:
                loss = loss + args.needle * needle_loss(splats["scales"], scene_scale)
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
    ap.add_argument("--thin", type=float, default=0.0, help="weight of the thickness loss (0 = off, the default; not a preregistered switch)")
    ap.add_argument("--needle", type=float, default=0.0,
                    help="weight of the shape limit (afterframe/recon/shape.py: no long needles, no oversized splats; 0 = off, "
                         "the default; not a preregistered switch)")
    ap.add_argument("--depth-inv", help="ALIGNED.npz from afterframe.recon.depth_align: depth maps on the camera solve's scale (not a preregistered switch)")
    ap.add_argument("--depth-inv-weight", type=float, default=1.0, help="weight of the aligned-depth term at the first step (default 1.0)")
    ap.add_argument("--depth-inv-final", type=float, default=0.01, help="... and at the last step (default 0.01)")
    ap.add_argument("--sh-max", type=int, default=3, choices=[0, 1, 2, 3],
                    help="highest degree of view-dependent colour trained (default 3 = stock; not a preregistered switch)")
    ap.add_argument("--init-points", help="fused.npz from afterframe.recon.depth_fuse: its points are added to the camera solve's as the start (not a preregistered switch)")
    ap.add_argument("--init-max", type=int, default=0, help="use at most this many of the cloud's points, a seeded random sample (0 = all, the default)")
    ap.add_argument("--depth-prior", help="FILE.npz of depth + confidence maps of the training photos (not a preregistered switch)")
    ap.add_argument("--depth-weight", type=float, default=0.2, help="weight of the depth-prior loss (default 0.2)")
    ap.add_argument("--from-run")
    ap.add_argument("--train-psnr")
    ap.add_argument("--n", type=int, default=8)
    # guess layer (run pq-20261114-guess): all off by default; added last so config_args keeps the old key order
    ap.add_argument("--init-ckpt", default=None, help="fine-tune from RUN's ckpt.pt (guess layer only; refused with --from-run / --mcmc / --init-points)")
    ap.add_argument("--pseudo-cams", default=None, help="pseudo_all.json: generated views {name, w2c, K, file} (needs --init-ckpt)")
    ap.add_argument("--pseudo-weight", type=float, default=0.0, help="loss weight of a pseudo-view step (0 = off, the default)")
    ap.add_argument("--pseudo-every", type=int, default=3, help="every N-th step is a pseudo-view step (default 3)")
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
    switches = {"mcmc": args.mcmc, "cap": args.cap or None, "aa": args.aa, "exposure": args.exposure, "prune_support": args.prune_support} | ({"thin": args.thin} if args.thin > 0 else {}) \
        | ({"needle": args.needle} if args.needle > 0 else {}) \
        | ({"depth_prior": args.depth_prior, "depth_weight": args.depth_weight} if args.depth_prior else {}) \
        | ({"sh_max": args.sh_max} if args.sh_max < 3 else {}) \
        | ({"depth_inv": args.depth_inv, "depth_inv_weight": args.depth_inv_weight, "depth_inv_final": args.depth_inv_final} if args.depth_inv else {})
    init = None
    if args.init_points:
        p0, c0, init_info = load_init_points(args.init_points, scene.points, scene.points_rgb, args.init_max, args.seed, train_names)
        init = (p0, c0)
        switches = switches | {"init_points": args.init_points, "init_max": args.init_max or None} | init_info
        print(f"start points: {init_info['cloud_points_used']} of the cloud's {init_info['cloud_points']} + the camera solve's "
              f"{init_info['sparse_points']} = {len(p0)}; cloud made from {init_info['cloud_photos']} photos, all training photos: "
              f"{'yes' if init_info['cloud_photos_checked'] else 'NOT CHECKED (the file names none)'}", flush=True)
    init_ck, pseudo, guess = None, None, None
    if guess_on(args):      # check_args made sure --init-ckpt is set
        init_ck, ck_info = load_init_ckpt(args.init_ckpt, args.scene, args.images, train_names)
        pseudo = PseudoViews(args.pseudo_cams, train_names) if args.pseudo_cams else None
        guess = {"init_ckpt": ck_info["init_ckpt"], "init_ckpt_sha256": ck_info["init_ckpt_sha256"],
                 "pseudo_cams": str(Path(args.pseudo_cams).resolve()) if pseudo is not None else None,
                 "pseudo_cams_sha256": pseudo.sha256 if pseudo is not None else None, "pseudo_n": pseudo.n if pseudo is not None else 0,
                 "pseudo_weight": float(args.pseudo_weight), "pseudo_every": int(args.pseudo_every), "means_lr": list(GUESS_MEANS_LR)}
    gkey = {"guess": guess} if guess is not None else {}
    cfgd = config_args(args) | {"train_names": train_names, "test_names": test_names, "git_commit": stock._git_commit(),
                                "rasterize_mode": "antialiased" if args.aa else "classic", "a2_switches": switches} | gkey
    (out / "config.json").write_text(json.dumps(cfgd, indent=1))
    splats, secs, peak, scene_scale, expo_stats = train(args, scene, train_names, out, device, init=init, init_ckpt=init_ck, pseudo=pseudo)
    n_trained = int(len(splats["means"]))
    sd = {k: v.detach().cpu() for k, v in splats.items()}
    if args.prune_support:
        sd, keep, _ = prune_by_support(sd, scene, train_names, args.prune_support, device)
        cfgd["support_pruned"] = {"min_views": args.prune_support, "before": n_trained, "after": int(keep.sum())}
    cfgd["exposure_stats"] = expo_stats
    (out / "config.json").write_text(json.dumps(cfgd, indent=1))
    torch.save({"splats": sd, "sh_degree": 3, "config": config_args(args) | {"scene_scale": scene_scale} | gkey}, out / "ckpt.pt")
    metrics = {"num_gaussians": int(len(sd["means"])), "num_gaussians_trained": n_trained, "wall_seconds": secs, "peak_vram_gib": peak,
               "steps": args.steps, "seed": args.seed, "git_commit": stock._git_commit(), "n_train": len(train_names),
               "n_test": len(test_names), "a2_switches": switches, "exposure_stats": expo_stats} | gkey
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
