"""A2 trainer, CPU checks: exposure identity + mean constraint, pruning rule, --mcmc without --cap, config keys, chain script exit 3."""
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pytest
import torch

from afterframe.recon import train_a2 as T

REPO = Path(__file__).resolve().parents[1]


def test_exposure_identity_at_start_and_mean_constraint_after_steps():
    torch.manual_seed(0)
    e = T.Exposure(6)
    M, b = e.matrices()
    assert torch.equal(M, torch.eye(3)[None].repeat(6, 1, 1)) and torch.equal(b, torch.zeros(6, 3))
    rgb = torch.rand(1, 4, 5, 3)
    assert torch.allclose(e(rgb, 2), rgb)
    opt = torch.optim.Adam(e.parameters(), lr=T.EXPOSURE_LR)
    targets = torch.rand(6, 1, 4, 5, 3)             # a different "photo colour" per photo, so the transforms must move
    for _ in range(50):
        loss = sum((e(rgb, j) - targets[j]).abs().mean() for j in range(6))
        loss.backward(); opt.step(); opt.zero_grad()
    M, b = e.matrices()
    eye = torch.eye(3)
    assert (M - eye).abs().max() > 1e-3             # moved off identity
    assert (M.mean(0) - eye).abs().max() < 1e-6 and b.mean(0).abs().max() < 1e-6   # the mean stayed at identity


def test_prune_keeps_exactly_the_supported_splats():
    nv = np.array([0, 1, 2, 3, 4, 3, 10, 2])
    keep = T.keep_mask(nv, 3)
    assert keep.tolist() == [False, False, False, True, True, True, True, False]
    assert keep.sum() == (nv >= 3).sum()


def test_mcmc_without_cap_is_refused():
    a = T.build_parser().parse_args(["--mcmc"])
    with pytest.raises(SystemExit):
        T.check_args(a)
    with pytest.raises(SystemExit):
        T.check_args(T.build_parser().parse_args(["--cap", "5"]))
    T.check_args(T.build_parser().parse_args(["--mcmc", "--cap", "5"]))


def test_strategy_schedule_scales_with_steps_like_the_library_example():
    a = T.build_parser().parse_args(["--mcmc", "--cap", "1000"])
    s = T.make_strategy(a, 30000)
    assert (s.refine_start_iter, s.refine_stop_iter, s.refine_every, s.cap_max) == (500, 25000, 100, 1000)
    s = T.make_strategy(a, 3000)
    assert (s.refine_start_iter, s.refine_stop_iter, s.refine_every) == (50, 2500, 10)


def test_chain_script_exits_3_without_a1_run(tmp_path):
    env = os.environ | {"A2_A1_ROOT": str(tmp_path / "nope"), "A2_ROOT": str(tmp_path / "a2"), "A2_DRY": "1"}
    for variant in ("mcmc", "full"):
        r = subprocess.run(["bash", "tools/a2_chain.sh", variant, "sector"], cwd=REPO, env=env, capture_output=True, text=True)
        assert r.returncode == 3, r.stderr
    r = subprocess.run(["bash", "tools/a2_chain.sh", "aa", "sector"], cwd=REPO, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip().endswith("A2 DONE aa sector")
    r = subprocess.run(["bash", "tools/a2_chain.sh", "full_prune3", "sector"], cwd=REPO, env=env, capture_output=True, text=True)
    assert r.returncode == 4


def test_chain_script_uses_cap_from_a1_metrics(tmp_path):
    m = tmp_path / "a1/sector/seed0/model"; m.mkdir(parents=True)
    (m / "metrics.json").write_text(json.dumps({"num_gaussians": 12345}))
    env = os.environ | {"A2_A1_ROOT": str(tmp_path / "a1"), "A2_ROOT": str(tmp_path / "a2"), "A2_DRY": "1"}
    r = subprocess.run(["bash", "tools/a2_chain.sh", "full", "sector"], cwd=REPO, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "--mcmc --cap 12345 --aa --exposure" in r.stdout and "a2 score" in r.stdout.replace("methods.a2 score", "a2 score")


# ---- thickness loss (added 2026-11-12, outside the four preregistered switches): known answers on rays through 1 or 2 Gaussians
def _thin_scene(depths, opacity):
    n = len(depths)
    return {"means": torch.tensor([[0.0, 0.0, float(d)] for d in depths]), "quats": torch.tensor([[1.0, 0, 0, 0]] * n),
            "scales": torch.log(torch.full((n, 3), 0.3)), "opacities": torch.logit(torch.full((n,), opacity))}


def test_thickness_loss_known_answers():
    import pytest
    if not torch.cuda.is_available():
        pytest.skip("needs the GPU rasteriser")
    from afterframe.recon.train_a2 import thickness_loss
    dev = "cuda"
    w2c = torch.eye(4, device=dev)[None]                       # camera at the origin looking down +z
    K = torch.tensor([[60.0, 0, 32], [0, 60.0, 24], [0, 0, 1]], device=dev)[None]
    def L(depths, opacity=0.6):
        return float(thickness_loss({k: v.to(dev) for k, v in _thin_scene(depths, opacity).items()}, w2c, K, 64, 48))
    one, near, far = L([2.0]), L([2.0, 2.2]), L([2.0, 4.0])
    assert one < 1e-6                                          # a ray that meets one Gaussian has no spread
    assert one < near < far                                    # two layers: the further apart, the larger
    assert far > 8 * near                                      # 11.9 measured; it was over 20 before the penalty saturated
    # the gradient pulls the two layers together: one step on the far layer's depth lowers the loss
    S = {k: v.to(dev) for k, v in _thin_scene([2.0, 4.0], 0.6).items()}
    S["means"].requires_grad_(True)
    thickness_loss(S, w2c, K, 64, 48).backward()
    assert S["means"].grad[1, 2] > 0 and S["means"].grad[0, 2] < 0   # far one is pushed nearer, near one further
    # saturation (2026-11-12): a clump right in front of the lens with a far wall behind it would score about 5 unsaturated;
    # the penalty stays under THIN_SATURATE and its pull on the clump's opacity is small (it must not out-vote the photos)
    from afterframe.recon.train_a2 import THIN_SATURATE
    S = {k: v.to(dev) for k, v in _thin_scene([0.2, 6.0], 0.9).items()}
    S["opacities"].requires_grad_(True)
    trap = thickness_loss(S, w2c, K, 64, 48)
    trap.backward()
    assert far < float(trap) < THIN_SATURATE                  # the mean runs over the whole picture; the pair covers a part of it
    print("trap loss", float(trap), "opacity grads", S["opacities"].grad.tolist())
    assert float(S["opacities"].grad.abs().max()) < 0.001              # 0.0003 measured


def test_depth_prior_loss_known_answers():
    from afterframe.recon.train_a2 import depth_prior_loss, weighted_pearson
    g = torch.Generator().manual_seed(0)
    prior = 1.0 + 4.0 * torch.rand(12, 20, generator=g)
    one = torch.ones(12, 20)
    assert abs(float(depth_prior_loss(prior.clone(), one, prior, one))) < 1e-5              # the same map
    assert abs(float(depth_prior_loss(3.7 * prior + 2.0, one, prior, one))) < 1e-5          # another scale and offset: still 0
    assert abs(float(depth_prior_loss(-prior, one, prior, one)) - 2.0) < 1e-5               # reversed
    noise = torch.rand(12, 20, generator=g)
    assert 0.7 < float(depth_prior_loss(noise, one, prior, one)) < 1.3                      # unrelated: about 1
    # pixels the prior does not trust, or the scene does not cover, do not count
    bad = prior.clone(); bad[:, :5] = 100.0
    w = one.clone(); w[:, :5] = 0.0
    assert abs(float(depth_prior_loss(bad, one, prior, w))) < 1e-5 and abs(float(depth_prior_loss(bad, w, prior, one))) < 1e-5
    assert float(depth_prior_loss(bad, one, prior, one)) > 0.5
    assert float(depth_prior_loss(prior, one * 0, prior, one)) == 0.0                       # nothing covered: adds nothing
    # the gradient pulls a dent back: one step on the rendered depth lowers the loss
    ez = prior.clone(); ez[4:8, 6:12] += 2.0; ez.requires_grad_(True)
    l0 = depth_prior_loss(ez, one, prior, one); l0.backward()
    l1 = depth_prior_loss((ez - 50.0 * ez.grad).detach(), one, prior, one)
    assert float(l0) > 0.02 and float(l1) < float(l0)
    assert abs(float(weighted_pearson(prior, 2 * prior, one)) - 1.0) < 1e-5


def test_depth_prior_file(tmp_path):
    import pytest
    from afterframe.recon.train_a2 import DepthPrior
    depth = np.stack([np.full((6, 10), 2.0, np.float32), np.arange(60, dtype=np.float32).reshape(6, 10)])
    conf = np.stack([np.ones((6, 10), np.float32), np.full((6, 10), 4.0, np.float32)])
    np.savez(tmp_path / "ff.npz", names=np.array(["b.jpg", "a.jpg"]), depth=depth, conf=conf)
    P = DepthPrior(tmp_path / "ff.npz", ["a.jpg", "zz.jpg", "b.jpg"], 20, 12)
    assert P.n_found == 2 and P.get(1, "cpu") is None                                        # a photo the file lacks
    d, w = P.get(0, "cpu")                                                                   # a.jpg = row 1 of the file
    assert d.shape == (12, 20) and w.shape == (12, 20)
    assert abs(float(w.mean()) - 0.75) < 1e-6 and float(d.min()) >= 0.0 and float(d.max()) <= 59.0   # 1 - 1/4; a resize stays in range
    d, w = P.get(2, "cpu")
    assert float(w.abs().max()) == 0.0 and abs(float(d.mean()) - 2.0) < 1e-6                 # confidence 1 = weight 0
    with pytest.raises(SystemExit):
        DepthPrior(tmp_path / "ff.npz", ["a.jpg"], 12, 20)                                   # upright pictures, sideways maps


def test_sh_degree_schedule_and_cap():
    # stock: one more degree every 1,000 steps up to 3
    assert [T.sh_degree_at(s) for s in (0, 999, 1000, 2999, 3000, 29999)] == [0, 0, 1, 2, 3, 3]
    # capped: same ramp, stops at the cap; a cap of 3 is the stock schedule
    assert [T.sh_degree_at(s, 1) for s in (0, 999, 1000, 5000, 29999)] == [0, 0, 1, 1, 1]
    assert [T.sh_degree_at(s, 0) for s in (0, 5000)] == [0, 0]
    assert all(T.sh_degree_at(s, 3) == T.sh_degree_at(s) for s in range(0, 6000, 500))


def test_depth_inv_weight_schedule():
    W = T.depth_inv_weight
    assert W(0, 30000) == 1.0 and abs(W(30000, 30000) - 0.01) < 1e-12 and abs(W(15000, 30000) - 0.1) < 1e-9   # geometric: the middle is 0.1
    assert abs(W(15000, 30000, 0.5, 0.5) - 0.5) < 1e-12                                                       # init = final: constant
    assert W(40000, 30000) == W(30000, 30000) and W(-5, 30000) == 1.0                                         # never outside the two ends
    assert abs(W(15000, 30000, 1.0, 0.0) - 0.5) < 1e-12                                                       # a zero end: straight line


def test_depth_inv_loss_known_answers():
    L = T.depth_inv_loss
    prior = torch.full((6, 10), 0.5)
    assert float(L(prior.clone(), prior)) == 0.0
    assert abs(float(L(prior + 0.2, prior)) - 0.2) < 1e-6                     # the mean absolute difference
    hole = prior.clone(); hole[:, :5] = 0.0                                   # half the picture has no map value
    assert abs(float(L(prior + 0.2, hole)) - 0.1) < 1e-6                      # ... and adds nothing (mean over the whole picture)
    assert float(L(prior, torch.zeros(6, 10))) == 0.0
    r = (prior + 0.2).requires_grad_(True); L(r, hole).backward()
    assert float(r.grad[:, :5].abs().max()) == 0.0 and float(r.grad[:, 5:].min()) > 0   # pulled down only where the map has a value


def test_depth_inv_file(tmp_path):
    import pytest
    inv = np.stack([np.full((6, 10), 0.5, np.float16), np.full((6, 10), 0.25, np.float16), np.full((6, 10), 0.1, np.float16)])
    inv[0, :, :2] = 0
    np.savez(tmp_path / "al.npz", names=np.array(["b.jpg", "a.jpg", "c.jpg"]), inv=inv, reliable=np.array([True, True, False]))
    P = T.DepthInv(tmp_path / "al.npz", ["a.jpg", "zz.jpg", "b.jpg", "c.jpg"], 20, 12)
    assert P.n_found == 2 and P.get(1, "cpu") is None and P.get(3, "cpu") is None          # a missing photo; a photo marked not reliable
    m = P.get(0, "cpu"); assert m.shape == (12, 20) and abs(float(m.mean()) - 0.25) < 1e-6
    m = P.get(2, "cpu"); assert float(m[:, :4].abs().max()) == 0.0 and abs(float(m[:, 4:].mean()) - 0.5) < 1e-6   # "no value" stays exactly 0
    with pytest.raises(SystemExit):
        T.DepthInv(tmp_path / "al.npz", ["a.jpg"], 12, 20)


def test_inverse_depth_render_known_answer():
    import pytest
    if not torch.cuda.is_available():
        pytest.skip("needs the GPU rasteriser")
    dev = "cuda"
    w2c = torch.eye(4, device=dev)[None]
    K = torch.tensor([[60.0, 0, 32], [0, 60.0, 24], [0, 0, 1]], device=dev)[None]
    S = {k: v.to(dev) for k, v in _thin_scene([2.0], 0.6).items()}
    a, ez, _ = T.depth_moments(S, w2c, K, 64, 48)
    inv = T.inverse_depth_render(S, w2c, K, 64, 48)
    c = (a > 0.05)
    assert bool(c.any()) and float((inv[c] - a[c] / 2.0).abs().max()) < 1e-3        # one layer at z = 2: coverage / 2
    assert float(inv[a < 1e-6].abs().max()) == 0.0                                  # an empty pixel reads 0
    S2 = {k: v.to(dev) for k, v in _thin_scene([4.0], 0.6).items()}
    assert float(T.inverse_depth_render(S2, w2c, K, 64, 48).max()) < float(inv.max())   # further away: smaller
    # the gradient moves the layer toward the map: map says nearer (larger inverse depth) -> z goes down
    S["means"].requires_grad_(True)
    T.depth_inv_loss(T.inverse_depth_render(S, w2c, K, 64, 48), torch.full((48, 64), 1.0, device=dev)).backward()
    assert float(S["means"].grad[0, 2]) > 0                                         # a step against the gradient lowers z


def _cloud_file(path, n=50, photos=("a.jpg", "b.jpg"), with_meta=True):
    pts = np.stack([np.arange(n), np.zeros(n), np.ones(n)], 1).astype(np.float32)          # point k sits at x = k
    col = np.stack([np.arange(n) % 256, np.full(n, 7), np.full(n, 9)], 1).astype(np.uint8)
    extra = {"meta_json": json.dumps({"photos": list(photos)})} if with_meta else {}
    np.savez(path, points=pts, colors=col, **extra)
    return pts, col


def test_init_points_file(tmp_path):
    """--init-points: the fused cloud's points are ADDED to the camera solve's (cloud first), colours kept, a cap takes a
    seeded sample of the cloud only, and a cloud built with a photo outside the training list is refused."""
    pts, col = _cloud_file(tmp_path / "f.npz")
    sx = np.array([[100.0, 0, 1], [101.0, 0, 1], [102.0, 0, 1]]); sc = np.array([[1, 2, 3]] * 3, np.uint8)
    p, c, info = T.load_init_points(tmp_path / "f.npz", sx, sc, train_names=["a.jpg", "b.jpg", "c.jpg"])
    assert p.shape == (53, 3) and c.shape == (53, 3) and c.dtype == np.uint8
    assert np.allclose(p[:50], pts) and np.array_equal(c[:50], col) and np.allclose(p[50:], sx) and np.array_equal(c[50:], sc)
    assert info == {"cloud_points": 50, "cloud_points_used": 50, "sparse_points": 3, "cloud_photos": 2, "cloud_photos_checked": True}
    # a cap: exactly that many cloud points, every sparse point still there, each used point is a real cloud point with ITS colour
    p2, c2, info2 = T.load_init_points(tmp_path / "f.npz", sx, sc, max_points=20, seed=0, train_names=["a.jpg", "b.jpg"])
    assert len(p2) == 23 and info2["cloud_points_used"] == 20 and info2["cloud_points"] == 50 and np.allclose(p2[20:], sx)
    k = p2[:20, 0].astype(int)
    assert len(set(k.tolist())) == 20 and np.array_equal(c2[:20], col[k]) and np.allclose(p2[:20], pts[k])
    p3, _, _ = T.load_init_points(tmp_path / "f.npz", sx, sc, max_points=20, seed=0, train_names=["a.jpg", "b.jpg"])
    p4, _, _ = T.load_init_points(tmp_path / "f.npz", sx, sc, max_points=20, seed=1, train_names=["a.jpg", "b.jpg"])
    assert np.array_equal(p2, p3) and not np.array_equal(p2, p4)                      # same seed, same sample; another seed, another
    assert len(T.load_init_points(tmp_path / "f.npz", sx, sc, max_points=50, train_names=["a.jpg", "b.jpg"])[0]) == 53   # cap not below the cloud: all
    # the leak guard: photo b.jpg fed the cloud but is not a training photo (it is a test frame) -> refused
    with pytest.raises(SystemExit, match="1 of the 2 photos"):
        T.load_init_points(tmp_path / "f.npz", sx, sc, train_names=["a.jpg", "c.jpg"])
    # a cloud that does not say which photos made it: used, and recorded as not checked
    _cloud_file(tmp_path / "g.npz", with_meta=False)
    assert T.load_init_points(tmp_path / "g.npz", sx, sc, train_names=["a.jpg"])[2]["cloud_photos_checked"] is False
    # points that are not numbers are dropped; an empty or malformed file is refused
    bad = pts.copy(); bad[3, 1] = np.nan; bad[7, 0] = np.inf
    np.savez(tmp_path / "h.npz", points=bad, colors=col)
    assert T.load_init_points(tmp_path / "h.npz", sx, sc, train_names=[])[2]["cloud_points"] == 48
    np.savez(tmp_path / "e.npz", points=np.zeros((0, 3), np.float32), colors=np.zeros((0, 3), np.uint8))
    np.savez(tmp_path / "m.npz", points=pts)
    np.savez(tmp_path / "s.npz", points=pts, colors=col[:10])
    for f in ("e.npz", "m.npz", "s.npz"):
        with pytest.raises(SystemExit):
            T.load_init_points(tmp_path / f, sx, sc, train_names=[])


def test_init_points_become_the_start_splats(tmp_path):
    """The stock initialiser takes the combined points as they are: one splat per point, at the point, in its colour."""
    from afterframe.recon import train_gsplat as stock
    pts, col = _cloud_file(tmp_path / "f.npz", n=40)
    sx = np.array([[0.5, 3.0, 1], [1.5, 3.0, 1], [2.5, 3.0, 1], [3.5, 3.0, 1]]); sc = np.full((4, 3), 200, np.uint8)
    p, c, _ = T.load_init_points(tmp_path / "f.npz", sx, sc, train_names=["a.jpg", "b.jpg"])
    lrs = dict(means=1.6e-4, scales=5e-3, quats=1e-3, opacities=5e-2, sh0=2.5e-3)
    S, _ = stock.init_splats(p, c, 1.0, 3, 0.1, "cpu", lrs)
    assert len(S["means"]) == 44 and torch.allclose(S["means"].detach(), torch.from_numpy(p).float())
    assert torch.allclose(S["sh0"][:, 0].detach(), stock.rgb_to_sh(torch.from_numpy(c.astype(np.float32) / 255.0)), atol=1e-6)
    assert abs(float(torch.exp(S["scales"].detach()[20, 0])) - 1.0) < 0.5        # cloud points 1 apart: a start size of about that spacing


def test_init_points_flags_default_off():
    a = T.build_parser().parse_args([])
    assert a.init_points is None and a.init_max == 0
    b = T.build_parser().parse_args(["--init-points", "f.npz", "--init-max", "1000"])
    assert b.init_points == "f.npz" and b.init_max == 1000
