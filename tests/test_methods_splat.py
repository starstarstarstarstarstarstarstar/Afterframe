"""GPU checks of the SplatModel adapter and the alignment/refinement instrument on the garden G0 model.

Skipped unless AFTERFRAME_GPU_TESTS=1 (run them through the queue:
  tools/gpuq.py submit --name a2-tests -- env AFTERFRAME_GPU_TESTS=1 .venv/bin/python -m pytest tests/test_methods_splat.py -s)
Tests run in file order and share state (the learning rate chosen in test d feeds the later ones).
Numbers are written to runs/align_check/results.json.
"""
import json
import os
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image
from scipy.spatial.transform import Rotation

pytestmark = pytest.mark.skipif(os.environ.get("AFTERFRAME_GPU_TESTS") != "1", reason="set AFTERFRAME_GPU_TESTS=1 (via gpuq)")
RUN = Path("runs/g0_garden")
OUT = Path("runs/align_check")
RES: dict = {}
LR_GRID = [0.0005, 0.001, 0.002, 0.005]  # first grid 0.005-0.04 recovered 70%/28%/12%/1%: monotone, so extended downward (test d only)


def dump():
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(RES, indent=1, default=float))


@pytest.fixture(scope="module")
def G():
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.methods.splat_model import SplatModel
    from afterframe.recon.train_gsplat import load_images
    if not (RUN / "ckpt.pt").exists():
        pytest.skip("no g0_garden checkpoint")
    model = SplatModel.from_run(RUN)
    cfg = json.loads((RUN / "config.json").read_text())
    scene = load_colmap_scene(cfg["scene"], cfg["images"])
    test = cfg["test_names"]
    photos = (load_images(scene, test, "cuda").float() / 255.0)
    idx = [scene.index(n) for n in test]
    return dict(model=model, scene=scene, test=test, photos=photos, w2c=scene.w2c[idx], K=scene.K[idx], cfg=cfg)


def psnr(a, b):
    from afterframe.eval.metrics import masked_psnr
    return masked_psnr(a, b, torch.ones(a.shape[:2], dtype=torch.bool, device=a.device))[0]


def mean_psnr(model, G, w2cs):
    H, W = G["scene"].height, G["scene"].width
    with torch.no_grad():
        return float(np.mean([psnr(model.render(G["K"][i], w2cs[i], W, H)["rgb"], G["photos"][i]) for i in range(len(w2cs))]))


def test_render_matches_saved_png(G):
    H, W = G["scene"].height, G["scene"].width
    vals = []
    for i, n in enumerate(G["test"]):
        r = G["model"].render(G["K"][i], G["w2c"][i], W, H)["rgb"].detach()
        png = torch.from_numpy(np.asarray(Image.open(RUN / "renders/test" / (Path(n).stem + ".png")).convert("RGB")).copy()).float().cuda() / 255
        vals.append(psnr(r, png))
    RES["render_vs_saved_png_psnr_min"] = float(min(vals))
    RES["render_vs_saved_png_psnr_mean"] = float(np.mean(vals))
    dump()
    assert min(vals) > 45, min(vals)


def test_gradients_reach_camera(G):
    from afterframe.eval.align import delta_pose
    m, i = G["model"], 0
    H, W = G["scene"].height, G["scene"].width
    K = torch.from_numpy(G["K"][i]).float().cuda()
    W0 = torch.from_numpy(G["w2c"][i]).float().cuda()
    ext = m.scene_extent()
    tgt = m.render(K, W0, W, H)["rgb"].detach() * 0.9

    def f(p):
        return (m.render(K, delta_pose(p, ext) @ W0, W, H)["rgb"] - tgt).abs().mean()
    out = {}
    for idx, name in [(0, "rot_x"), (4, "trans_y"), (5, "trans_z")]:
        p = torch.zeros(6, device="cuda")
        p[idx] = 0.003
        p.requires_grad_(True)
        f(p).backward()
        ag = p.grad[idx].item()
        h = 1e-4
        pp, pm = p.detach().clone(), p.detach().clone()
        pp[idx] += h
        pm[idx] -= h
        with torch.no_grad():
            fd = ((f(pp) - f(pm)) / (2 * h)).item()
        out[name] = {"autograd": ag, "finite_diff": fd}
        # measured ratio autograd/finite-diff 0.91-0.95 (gsplat's camera backward is approximate); Adam only needs direction
        assert 0.8 < ag / fd < 1.2, (name, ag, fd)
    RES["gradcheck"] = out
    dump()


def rand_delta(rng, deg, frac, extent):
    from afterframe.eval.align import delta_pose
    ax = rng.normal(size=3)
    ax /= np.linalg.norm(ax)
    d = rng.normal(size=3)
    d /= np.linalg.norm(d)
    p = torch.tensor(np.concatenate([ax * np.radians(deg), d * frac]), dtype=torch.float32)
    return delta_pose(p, extent).double().numpy()


def refine_all(G, w2cs, lr):
    from afterframe.eval.align import refine_test_pose
    H, W = G["scene"].height, G["scene"].width
    out, infos = [], []
    for i in range(len(w2cs)):
        w, info = refine_test_pose(G["model"], G["K"][i], w2cs[i], G["photos"][i], steps=100, lr=lr)
        out.append(w)
        infos.append(info)
    return out, infos


def test_c_do_nothing_arm(G):
    """Run FIRST (before any lr choice): refine the correct held-out poses at the provisional default lr."""
    from afterframe.eval.align import DEFAULT_LR, score_variants
    H, W = G["scene"].height, G["scene"].width
    rows = [score_variants(G["model"], G["K"][i], G["w2c"][i], G["photos"][i], lr=DEFAULT_LR) for i in range(len(G["test"]))]
    mean = {k: float(np.mean([r[k] for r in rows])) for k in ["raw", "colour", "pose", "pose_colour"]}
    mean["lr"] = DEFAULT_LR
    mean["gain_pose"] = mean["pose"] - mean["raw"]
    mean["gain_pose_colour"] = mean["pose_colour"] - mean["raw"]
    mean["mean_rot_deg"] = float(np.mean([r["pose_info"]["rot_deg"] for r in rows]))
    mean["mean_trans_frac"] = float(np.mean([r["pose_info"]["trans_frac_extent"] for r in rows]))
    RES["c_provisional_lr"] = mean
    dump()
    print("C (provisional lr)", mean)


def test_d_recovery_and_lr_choice(G):
    m, ext = G["model"], G["model"].scene_extent()
    n = len(G["test"])
    unp = mean_psnr(m, G, G["w2c"])
    out = {"extent": ext, "unperturbed": unp}
    for deg, frac in [(0.5, 0.005), (2.0, 0.02)]:
        rng = np.random.default_rng(1234)
        pert = [rand_delta(rng, deg, frac, ext) @ G["w2c"][i] for i in range(n)]
        pp = mean_psnr(m, G, pert)
        key = f"{deg}deg_{frac*100:g}pct"
        out[key] = {"perturbed": pp, "by_lr": {}}
        for lr in (LR_GRID if deg == 0.5 else [RES["chosen_lr"]]):
            ref, infos = refine_all(G, pert, lr)
            pr = mean_psnr(m, G, ref)
            out[key]["by_lr"][str(lr)] = {"refined": pr, "recovered_frac": (pr - pp) / (unp - pp)}
            print(key, lr, out[key]["by_lr"][str(lr)], flush=True)
        if deg == 0.5:
            best = max(out[key]["by_lr"], key=lambda k: out[key]["by_lr"][k]["recovered_frac"])
            RES["chosen_lr"] = float(best)
            out[key]["chosen_lr"] = float(best)
        RES["d"] = out
        dump()
    r = out["0.5deg_0.5pct"]["by_lr"][str(RES["chosen_lr"])]["recovered_frac"]
    assert r >= 0.8, r


def test_c_final_lr(G):
    from afterframe.eval.align import score_variants
    lr = RES["chosen_lr"]
    rows = [score_variants(G["model"], G["K"][i], G["w2c"][i], G["photos"][i], lr=lr) for i in range(len(G["test"]))]
    mean = {k: float(np.mean([r[k] for r in rows])) for k in ["raw", "colour", "pose", "pose_colour"]}
    mean["lr"] = lr
    mean["gain_pose"] = mean["pose"] - mean["raw"]
    mean["gain_pose_colour"] = mean["pose_colour"] - mean["raw"]
    mean["mean_rot_deg"] = float(np.mean([r["pose_info"]["rot_deg"] for r in rows]))
    mean["mean_trans_frac"] = float(np.mean([r["pose_info"]["trans_frac_extent"] for r in rows]))
    RES["c_final_lr"] = mean
    dump()
    print("C (final lr)", mean)


def test_picture_2deg(G):
    from afterframe.eval.align import apply_colour, fit_colour, refine_test_pose
    m, ext = G["model"], G["model"].scene_extent()
    i = 3  # fixed index, not chosen by outcome
    H, W = G["scene"].height, G["scene"].width
    rng = np.random.default_rng(99)
    pert = rand_delta(rng, 2.0, 0.02, ext) @ G["w2c"][i]
    ref, info = refine_test_pose(m, G["K"][i], pert, G["photos"][i], lr=RES["chosen_lr"])
    with torch.no_grad():
        a, b = (m.render(G["K"][i], w, W, H)["rgb"] for w in (pert, ref))
    photo = G["photos"][i]
    dpa, dpb = psnr(a, photo), psnr(b, photo)
    d1 = ((a - photo).abs() * 4).clamp(0, 1)
    d2 = ((b - photo).abs() * 4).clamp(0, 1)
    row = torch.cat([photo, a, b, d1, d2], 1)
    Image.fromarray((row.cpu().numpy() * 255 + .5).astype(np.uint8)).save(OUT / "picture_2deg.png")
    RES["picture"] = {"view": G["test"][i], "psnr_perturbed": dpa, "psnr_refined": dpb, "pose_info": {k: v for k, v in info.items() if k != "loss_history"}}
    dump()


# ---------------------------------------------------------------- frame change costs nothing (test b)
def transform_splats(sp, s, R, t, constant_colour_only):
    q0 = Rotation.from_matrix(R)
    q = sp["quats"].cpu().numpy()
    qw = Rotation.from_quat(np.concatenate([q[:, 1:], q[:, :1]], 1))
    qn = (q0 * qw).as_quat()  # xyzw
    out = dict(sp)
    out["means"] = torch.from_numpy((s * sp["means"].cpu().double().numpy() @ R.T + t)).float().cuda()
    out["scales"] = sp["scales"] + float(np.log(s))
    out["quats"] = torch.from_numpy(np.concatenate([qn[:, 3:], qn[:, :3]], 1)).float().cuda()
    if constant_colour_only:
        out["shN"] = torch.zeros_like(sp["shN"])
    return out


@pytest.mark.parametrize("part", ["i_scale_shift", "ii_scale_rot_shift_const_colour"])
def test_b_frame_change(G, part):
    from afterframe.eval.align import align_cameras, ref_pose_in_method_frame
    from afterframe.methods.splat_model import SplatModel
    base = G["model"]
    s, t = 3.7, np.array([2.0, -1.0, 4.0])
    if part.startswith("i_"):
        R, const = np.eye(3), False
    else:
        axis = np.array([1.0, 2.0, 0.5])
        R, const = Rotation.from_rotvec(np.radians(40) * axis / np.linalg.norm(axis)).as_matrix(), True
    sp0 = dict(base.splats)
    if const:
        sp0["shN"] = torch.zeros_like(sp0["shN"])
    arm0 = SplatModel(sp0, base.sh_degree, base.train_names, base.train_c2w)
    sp1 = transform_splats(base.splats, s, R, t, const)
    tc = base.train_c2w.copy()
    tc[:, :3, :3] = R @ base.train_c2w[:, :3, :3]
    tc[:, :3, 3] = s * base.train_c2w[:, :3, 3] @ R.T + t
    arm1 = SplatModel(sp1, base.sh_degree, base.train_names, tc)
    sim = align_cameras(tc, base.train_c2w)  # TRAINING cameras only
    mapped = [ref_pose_in_method_frame(sim, G["w2c"][i]) for i in range(len(G["test"]))]
    p0 = mean_psnr(arm0, G, G["w2c"])
    p1 = mean_psnr(arm1, G, mapped)
    RES.setdefault("b", {})[part] = {"untransformed": p0, "transformed": p1, "diff_db": p1 - p0, "align_rms_frac": sim.rms_frac,
                                     "s_est": sim.s}
    dump()
    print("B", part, RES["b"][part])
    assert abs(p1 - p0) < 0.05
