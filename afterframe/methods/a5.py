"""A5 adapter - surface-aligned splats (flat discs, `gsplat.rasterization_2dgs`) on A1's own cameras (Stage 2, garden only).

    build(input_dir, work_dir, *, steps, seed, cap=None, reuse_sfm=None, device="cuda") -> A5Model     # mirrors a1.build / a2.build
    load(run_dir, given_names, device="cuda") -> A5Model                                                # a finished A5 run
    python -m afterframe.methods.a5 score <run_scene arguments>        # = step 14's scoring command, only the model loader swapped
    python -m afterframe.methods.a5 known-answers --part 0|1|2          # the wiring checks B1-B6 (docs/A5.md); GPU queue job
    python -m afterframe.methods.a5 nudge                               # does a gradient reach the camera through the 2D rasteriser?

Cameras are A1's (same `run_sfm` defaults, same reuse rule); only the representation differs. A5 sees training photos only.

HOW THE SCORER LEARNS OF THE 2D RENDERER: `afterframe/eval` is not edited. `run_scene` loads the model with `A1.A1Model.load(...)` and
makes depth for the N1 nulls through `afterframe.recon.render_depth.render_depth`. `score` wraps those two calls: a run whose config.json
says renderer == "2dgs" is loaded as an `A5Model` (renders with `rasterization_2dgs`), and a depth request on A5 discs goes to the 2D
rasteriser. Everything else (the stock reference, the nulls) is untouched. Loading an A5 run with the PLAIN loader raises (the
checkpoint's `splats` is a `Splats2D`, see `afterframe.recon.train_a5`).

POSE NUDGE: `A5Model.differentiable` is read from `runs/a5/nudge.json` (written by `nudge`; a finite-difference comparison of the
gradient that reaches the view matrix). Missing file or a failed comparison -> False: A5 is scored un-nudged ("raw" / "colour" columns) and
must be compared with A1's UN-nudged score. No second nudge is built.
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch

from afterframe.methods import a1
from afterframe.methods.a1 import MIN_REGISTERED, check_input_dir, sfm_matches
from afterframe.methods.splat_model import SplatModel, _t
from afterframe.recon import train_a5 as T

REPO = Path(__file__).resolve().parents[2]
NUDGE_FILE = REPO / "runs/a5/nudge.json"
KNOWN = REPO / "runs/a5/known"


def nudge_reaches() -> bool:
    try:
        return bool(json.loads(NUDGE_FILE.read_text())["reaches"])
    except (OSError, ValueError, KeyError):
        return False


class Discs(dict):
    """Marker: a plain dict of 2DGS tensors (so `render_depth` knows which rasteriser to call)."""


class A5Model(a1.A1Model):
    """An A1Model whose splats are 2DGS discs. `.render` uses the 2D rasteriser."""
    renderer = "2dgs"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.splats = Discs(self.splats)

    @property
    def differentiable(self):          # shadows the class attribute of SplatModel
        return nudge_reaches()

    @classmethod
    def from_run(cls, run_dir, device="cuda"):
        raise RuntimeError("use afterframe.methods.a5.load(run_dir, given_names)")

    @classmethod
    def load(cls, run_dir, given_names, device="cuda") -> "A5Model":
        from afterframe.ingest.colmap_scene import load_colmap_scene
        run = Path(run_dir)
        cfgj = json.loads((run / "config.json").read_text())
        if cfgj.get("renderer") != T.RENDERER:
            raise ValueError(f"{run}: not a 2dgs run (config.json renderer = {cfgj.get('renderer')!r})")
        ck = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)
        if ck.get("renderer") != T.RENDERER:
            raise ValueError(f"{run}: ckpt.pt does not say renderer == '2dgs'")
        scene = load_colmap_scene(ck["config"]["scene"], ck["config"]["images"])
        names = cfgj["train_names"]
        idx = [scene.index(n) for n in names]
        m = cls(T.plain(ck["splats"]), ck["sh_degree"], names, np.linalg.inv(scene.w2c[idx]), device)
        m.train_K = scene.K[idx]
        m.given_names = list(given_names)
        m.failed_names = sorted(set(given_names) - set(m.train_names))
        stray = sorted(set(m.train_names) - set(given_names))
        if stray:
            raise ValueError(f"A5 model trained on photos outside the given list: {stray[:5]}")
        m.run_dir = str(run)
        return m

    def render(self, K, w2c, width, height):
        w, k = _t(w2c, self.device, (1, 4, 4)), _t(K, self.device, (1, 3, 3))
        rgb, alpha, _ = T.render2d(self.splats, w, k, int(width), int(height), self.sh_degree)
        return {"rgb": rgb[0], "alpha": alpha[0, ..., 0]}

    def depth(self, K, w2c, width, height):
        """Expected z-depth [H,W] and alpha [H,W] (method units)."""
        w, k = _t(w2c, self.device, (1, 4, 4)), _t(K, self.device, (1, 3, 3))
        _, alpha, ex = T.render2d(self.splats, w, k, int(width), int(height), self.sh_degree, "RGB+ED")
        return ex["depth"][0, ..., 0], alpha[0, ..., 0]


def load(run_dir, given_names, device="cuda") -> A5Model:
    return A5Model.load(run_dir, given_names, device)


def build(input_dir, work_dir, *, steps: int, seed: int, cap: int | None = None, reuse_sfm=None, device="cuda") -> A5Model:
    """input_dir (training photos only) -> cameras (A1's: run_sfm defaults, reused if `sfm_matches`) -> train_a5."""
    from afterframe.poses.sfm import run_sfm
    names = check_input_dir(input_dir)
    work = Path(work_dir)
    sfm = work / "sfm"
    if reuse_sfm is not None and sfm_matches(reuse_sfm, names, seed=seed):
        sfm = Path(reuse_sfm)
    else:
        run_sfm(Path(input_dir), names, sfm, seed=seed)
    rec = json.loads((sfm / "sfm.json").read_text())
    if rec["images_registered"] < MIN_REGISTERED:
        raise RuntimeError(f"A5 failed: {rec['images_registered']}/{len(names)} photos registered (< {MIN_REGISTERED})")
    from afterframe.ingest.colmap_scene import load_colmap_scene
    scene = load_colmap_scene(sfm, "images")
    lists = work / "lists"
    lists.mkdir(parents=True, exist_ok=True)
    (lists / "train.txt").write_text("\n".join(scene.names) + "\n")
    (lists / "none.txt").write_text("")
    out = work / "model"
    cmd = [sys.executable, "-m", "afterframe.recon.train_a5", "--scene", str(sfm), "--images", "images", "--steps", str(steps),
           "--seed", str(seed), "--out", str(out), "--train-list", str(lists / "train.txt"), "--test-list", str(lists / "none.txt")]
    if cap:
        cmd += ["--cap", str(int(cap))]
    subprocess.run(cmd, check=True)
    return load(out, names, device)


# ----------------------------------------------------------------------------------------------- scoring entry point
def _depth_dispatch(orig):
    def render_depth(splats, w2c, K, W, H, sh_degree=3):
        if isinstance(splats, Discs):
            _, alpha, ex = T.render2d(splats, w2c, K, int(W), int(H), sh_degree, "RGB+ED")
            return ex["depth"][0, ..., 0], alpha[0, ..., 0]
        return orig(splats, w2c, K, W, H, sh_degree)
    return render_depth


def score(argv):
    """run_scene, with 2dgs runs loaded through `A5Model.load` and their depth drawn by the 2D rasteriser."""
    from afterframe.eval import run_scene
    from afterframe.recon import render_depth as rd
    orig_load = a1.A1Model.load.__func__
    orig_depth = rd.render_depth

    def patched(cls, run_dir, given_names, device="cuda"):
        try:
            is2d = json.loads((Path(run_dir) / "config.json").read_text()).get("renderer") == T.RENDERER
        except (OSError, ValueError):
            is2d = False
        return A5Model.load(run_dir, given_names, device) if is2d else orig_load(cls, run_dir, given_names, device)
    a1.A1Model.load = classmethod(patched)
    rd.render_depth = _depth_dispatch(orig_depth)
    try:
        run_scene.main(argv)
    finally:
        a1.A1Model.load = classmethod(orig_load)
        rd.render_depth = orig_depth


# ----------------------------------------------------------------------------------------------- nudge: does a gradient reach the camera?
def made_up_discs(n=400, seed=0, device="cuda"):
    g = torch.Generator().manual_seed(seed)
    means = torch.randn(n, 3, generator=g) * 0.5 + torch.tensor([0.0, 0.0, 4.0])
    sc = torch.log(0.05 + 0.15 * torch.rand(n, 3, generator=g))
    sp = {"means": means, "scales": sc, "quats": torch.randn(n, 4, generator=g), "opacities": torch.logit(torch.full((n,), 0.6)),
          "sh0": torch.rand(n, 1, 3, generator=g) - 0.5, "shN": torch.zeros(n, 15, 3)}
    return {k: v.to(device) for k, v in sp.items()}


def nudge_check(device="cuda", write=True) -> dict:
    """Autograd gradient of an image loss with respect to the six camera-nudge numbers (the ones `align.refine_test_pose` moves),
    against a central finite difference, on ONE made-up scene. reaches = finite, non-zero, cosine >= 0.9, norm ratio in [0.5, 2]."""
    from afterframe.eval import align
    sp = made_up_discs(device=device)
    W = H = 64
    K = torch.tensor([[60.0, 0, 32], [0, 60.0, 32], [0, 0, 1]], device=device)[None]
    W0 = torch.eye(4, device=device)
    w = torch.rand(H, W, 3, generator=torch.Generator().manual_seed(1)).to(device)

    def f(p):
        rgb, _, _ = T.render2d(sp, (align.delta_pose(p, 1.0) @ W0)[None], K, W, H, 0)
        return (rgb[0] * w).sum()
    p = torch.zeros(6, device=device, requires_grad=True)
    f(p).backward()
    auto = p.grad.detach().clone() if p.grad is not None else torch.zeros(6, device=device)
    eps, fd = 0.01, []
    with torch.no_grad():
        for i in range(6):
            e = torch.zeros(6, device=device)
            e[i] = eps
            fd.append(float((f(e) - f(-e)) / (2 * eps)))
    fd = torch.tensor(fd, device=device)
    na, nf = float(auto.norm()), float(fd.norm())
    finite = bool(torch.isfinite(auto).all())
    cos = float((auto @ fd) / (na * nf + 1e-30))
    ratio = na / (nf + 1e-30)
    reaches = bool(finite and na > 0 and nf > 0 and cos >= 0.9 and 0.5 <= ratio <= 2.0)
    rec = {"reaches": reaches, "cosine": cos, "norm_ratio": ratio, "autograd": auto.tolist(), "finite_difference": fd.tolist(),
           "eps": eps, "rule": "finite, non-zero, cosine >= 0.9, norm ratio in [0.5, 2]", "scene": "made-up: 400 discs, 64x64, sh0 colours"}
    if write:
        NUDGE_FILE.parent.mkdir(parents=True, exist_ok=True)
        NUDGE_FILE.write_text(json.dumps(rec, indent=1))
    return rec


# ----------------------------------------------------------------------------------------------- known answers B1-B6
def model_psnr(model, scene, names, w2c_of=None) -> dict:
    """PSNR of `model` on photos `names`, at each photo's own camera (or at w2c_of(name))."""
    from afterframe.recon.train_gsplat import load_images
    from torchmetrics.image import PeakSignalNoiseRatio
    psnr = PeakSignalNoiseRatio(data_range=1.0).to(model.device)
    out = {}
    with torch.no_grad():
        for nm in names:
            i = scene.index(nm)
            w2c = scene.w2c[i] if w2c_of is None else w2c_of(nm)
            pred = model.render(scene.K[i], w2c, scene.width, scene.height)["rgb"]
            gt = load_images(scene, [nm], model.device).float()[0] / 255.0
            out[nm] = float(psnr(pred.permute(2, 0, 1)[None], gt.permute(2, 0, 1)[None]).item())
    return out


def depth_check(model, scene, names) -> dict:
    """B4. Rendered expected depth at the pixels where the scene's sparse points project, against those points' camera-space z.
    Control: the same pixels read from the depth map of the NEXT training camera (wrong camera). Median relative difference."""
    pts = torch.from_numpy(scene.points).float().to(model.device)
    allnames = list(model.train_names)
    right, ctrl = [], []
    with torch.no_grad():
        for nm in names:
            i = scene.index(nm)
            nxt = allnames[(allnames.index(nm) + 1) % len(allnames)]
            w, k = torch.from_numpy(scene.w2c[i]).float().to(model.device), torch.from_numpy(scene.K[i]).float().to(model.device)
            cam = (w[:3, :3] @ pts.T + w[:3, 3:]).T
            z = cam[:, 2]
            uv = (k @ cam.T).T
            u, v = (uv[:, 0] / z).round().long(), (uv[:, 1] / z).round().long()
            ok = (z > 0) & (u >= 0) & (u < scene.width) & (v >= 0) & (v < scene.height)
            for dst, who in ((right, nm), (ctrl, nxt)):
                d, a = model.depth(k, torch.from_numpy(scene.w2c[scene.index(who)]).float().to(model.device), scene.width, scene.height)
                dd, aa = d[v[ok], u[ok]], a[v[ok], u[ok]]
                good = (aa > 0.5) & torch.isfinite(dd)
                dst.append(((dd[good] - z[ok][good]).abs() / z[ok][good]).cpu())
    r, c = torch.cat(right), torch.cat(ctrl)
    mr, mc = float(r.median()), float(c.median())
    return {"median_rel_right": mr, "median_rel_control": mc, "ratio": mc / max(mr, 1e-12), "n_points_right": int(len(r)), "n_points_control": int(len(c))}


def _run(cmd):
    t = time.time()
    subprocess.run(["nice", "-n", "10", *cmd], check=True)
    return time.time() - t


GARDEN_ARGS = ["--scene", "runs/sfm/garden/sector", "--images", "images", "--steps", "2000", "--seed", "0",
               "--train-list", "runs/dev/garden/lists/sector_train.txt", "--test-list", "runs/dev/garden/lists/none.txt"]


def _with_steps(n):
    a = list(GARDEN_ARGS)
    a[a.index("--steps") + 1] = str(n)
    return a


def _scene_and_names():
    from afterframe.ingest.colmap_scene import load_colmap_scene, read_list
    scene = load_colmap_scene(REPO / "runs/sfm/garden/sector", "images")
    names = read_list(REPO / "runs/dev/garden/lists/sector_train.txt")
    return scene, names


def known_answers(part: int):
    import os
    os.chdir(REPO)
    KNOWN.mkdir(parents=True, exist_ok=True)
    lines = []

    def say(s):
        print(s, flush=True)
        lines.append(s)
    scene, names = _scene_and_names()
    chk = T.check_names(names)
    py = sys.executable
    if part == 0:      # wiring smoke: 650 steps with a cap barely above the start, regularisers on from step 0
        out = KNOWN / "smoke0"
        n0 = len(scene.points)
        _run([py, "-m", "afterframe.recon.train_a5", *[a for a in _with_steps(650)], "--out", str(out),
              "--cap", str(n0 + 2), "--normal-start", "0", "--dist-start", "0"])
        m = load(out, names)
        met = json.loads((out / "metrics.json").read_text())
        ok = met["max_count_after_step"] <= n0 + 2
        say(f"S0 smoke: 650 steps, cap {n0 + 2}, initial {n0}, max count after any step {met['max_count_after_step']}, "
            f"max before trim {met['max_count_before_trim']}, removed {met['removed_by_cap']}: {'PASS' if ok else 'FAIL'}")
        r = m.render(scene.K[0], scene.w2c[0], scene.width, scene.height)["rgb"]
        say(f"S0 wrapper render finite {bool(torch.isfinite(r).all())} shape {tuple(r.shape)}")
        try:
            a1.A1Model.load(out, names)
            say("S0 plain loader: DID NOT REFUSE (FAIL)")
        except RuntimeError as e:
            say(f"S0 plain loader refused: PASS ({str(e)[:60]}...)")
        d = depth_check(m, scene, chk[:2])
        say(f"S0 depth check runs: {d}")
        say("S0 nudge: " + json.dumps({k: v for k, v in nudge_check().items() if k in ("reaches", "cosine", "norm_ratio")}))
    elif part == 1:
        out = KNOWN / "a5_full"
        secs = _run([py, "-m", "afterframe.recon.train_a5", *GARDEN_ARGS, "--out", str(out)])
        met = json.loads((out / "metrics.json").read_text())
        m = load(out, names)
        mine = model_psnr(m, scene, chk)
        diff = max(abs(mine[n] - met["train_check_psnr"][n]) for n in chk)
        g = torch.Generator(device="cpu").manual_seed(0)
        shuf = A5Model.__new__(A5Model)
        shuf.__dict__.update(m.__dict__)
        shuf.splats = Discs({k: v.clone() for k, v in m.splats.items()})
        shuf.splats["opacities"] = shuf.splats["opacities"][torch.randperm(len(m.splats["opacities"]), generator=g).to(m.device)]
        bad = model_psnr(shuf, scene, chk)
        cdiff = max(abs(bad[n] - met["train_check_psnr"][n]) for n in chk)
        say(f"B1 round trip: max |PSNR trainer render - PSNR wrapper render| over {len(chk)} photos = {diff:.5f} dB (bar 0.01): "
            f"{'PASS' if diff <= 0.01 else 'FAIL'}; control (opacities shuffled) max diff {cdiff:.3f} dB: {'fires PASS' if cdiff > 0.01 else 'DID NOT FIRE FAIL'}")
        nxt = lambda nm: scene.w2c[scene.index(names[(names.index(nm) + 1) % len(names)])]
        wrong = model_psnr(m, scene, chk, nxt)
        gaps = [mine[n] - wrong[n] for n in chk]
        n5 = sum(g_ >= 5 for g_ in gaps)
        say(f"B2 right vs next camera: gaps dB {[round(x, 2) for x in gaps]}; photos with gap >= 5 dB: {n5} of {len(chk)} (bar 6): "
            f"{'PASS' if n5 >= 6 else 'FAIL'}")
        d = depth_check(m, scene, chk)
        say(f"B4 depth at sparse points: median rel. diff right {d['median_rel_right']:.4f}, control (next camera) {d['median_rel_control']:.4f}, "
            f"ratio {d['ratio']:.2f} (bar 3), points {d['n_points_right']}: {'PASS' if d['ratio'] >= 3 else 'FAIL'}")
        nz = nudge_check()
        say(f"NUDGE: gradient reaches the view matrix: {nz['reaches']} (cosine {nz['cosine']:.4f}, norm ratio {nz['norm_ratio']:.3f})")
        say(f"B6 (A5 part): {secs:.0f} s wall for the job, trainer {met['wall_seconds']:.1f} s / 2000 steps = {1000 * met['wall_seconds'] / 2000:.1f} ms/step, "
            f"peak {met['peak_vram_gib']:.2f} GiB, discs {met['num_gaussians']}")
        (KNOWN / "part1.json").write_text(json.dumps({"mine": mine, "count": met["num_gaussians"], "mean_psnr": float(np.mean(list(mine.values()))),
                                                      "wall_seconds": met["wall_seconds"], "peak_vram_gib": met["peak_vram_gib"], "depth": d}, indent=1))
    elif part == 2:
        p1 = json.loads((KNOWN / "part1.json").read_text())
        sdir = KNOWN / "stock"
        _run([py, "-m", "afterframe.recon.train_gsplat", *GARDEN_ARGS, "--out", str(sdir)])
        smet = json.loads((sdir / "metrics.json").read_text())
        from afterframe.recon.train_a2 import train_psnr
        sp, _ = train_psnr(sdir, 8)
        gap = p1["mean_psnr"] - sp
        say(f"B3 training-photo PSNR: A5 {p1['mean_psnr']:.3f} dB, stock {sp:.3f} dB, A5 - stock {gap:+.3f} dB (bar: within 3 dB): "
            f"{'PASS' if abs(gap) <= 3 else 'OUTSIDE 3 dB (loop wrong or representation far worse; not tuned)'}")
        cap = p1["count"] // 2
        cdir = KNOWN / "a5_capped"
        _run([py, "-m", "afterframe.recon.train_a5", *GARDEN_ARGS, "--out", str(cdir), "--cap", str(cap)])
        cmet = json.loads((cdir / "metrics.json").read_text())
        over = [c for c in cmet["count_log"] if c[1] > cap]
        ok = not over and cmet["max_count_after_step"] <= cap
        say(f"B5 cap {cap} (half of {p1['count']}): logged counts max {max(c[1] for c in cmet['count_log'])}, max after any step "
            f"{cmet['max_count_after_step']}, max before trim {cmet['max_count_before_trim']}, removed {cmet['removed_by_cap']}, final {cmet['num_gaussians']}: "
            f"{'PASS' if ok else 'FAIL'}")
        say(f"B6 time and memory, 2000 steps: stock {1000 * smet['wall_seconds'] / 2000:.1f} ms/step, {smet['peak_vram_gib']:.2f} GiB, {smet['num_gaussians']} splats; "
            f"A5 {1000 * p1['wall_seconds'] / 2000:.1f} ms/step, {p1['peak_vram_gib']:.2f} GiB, {p1['count']} discs; "
            f"A5 capped {1000 * cmet['wall_seconds'] / 2000:.1f} ms/step, {cmet['peak_vram_gib']:.2f} GiB")
    (KNOWN / f"result_part{part}.txt").write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "score":
        score(sys.argv[2:])
    elif len(sys.argv) >= 2 and sys.argv[1] == "nudge":
        print(json.dumps(nudge_check()))
    elif len(sys.argv) >= 4 and sys.argv[1] == "known-answers" and sys.argv[2] == "--part":
        known_answers(int(sys.argv[3]))
    else:
        raise SystemExit(__doc__)
