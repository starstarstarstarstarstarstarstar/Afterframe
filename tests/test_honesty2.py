"""Known answers for the step-56 signals on made-up scenes (CPU only). Expected values were fixed in the brief."""
import numpy as np
import pytest
import torch

from afterframe.eval import honesty2 as h2

W = H = 64
F = 500.0
KK = torch.tensor([[F, 0, W / 2], [0, F, H / 2], [0, 0, 1.0]])


def look_at(pos, target):
    pos, target = torch.tensor(pos, dtype=torch.float32), torch.tensor(target, dtype=torch.float32)
    z = target - pos
    z = z / z.norm()
    x = torch.linalg.cross(torch.tensor([0.0, 1.0, 0.0]), z)
    x = x / x.norm()
    y = torch.linalg.cross(z, x)
    R = torch.stack([x, y, z])
    w = torch.eye(4)
    w[:3, :3], w[:3, 3] = R, -R @ pos
    return w


def plane_depth(w2c, zplane=5.0, x_lo=-1e9, x_hi=1e9):
    """z-depth of the wall z_world = zplane seen from w2c; inf where the wall point is outside [x_lo, x_hi]."""
    xs, ys = h2.pixel_grid(H, W, "cpu")
    d_cam = torch.stack([(xs - KK[0, 2]) / F, (ys - KK[1, 2]) / F, torch.ones_like(xs)], -1)
    R, t = w2c[:3, :3], w2c[:3, 3]
    c = -(R.T @ t)
    dw = d_cam @ R
    s = (zplane - c[2]) / dw[..., 2]
    pt = c + s[..., None] * dw
    return torch.where((pt[..., 0] >= x_lo) & (pt[..., 0] <= x_hi), s, torch.full_like(s, float("inf")))


def wall_train():
    ws = [look_at([x, 0, 0], [x, 0, 5]) for x in (-0.05, 0.0, 0.05)]
    return h2.TrainCams(depth=[plane_depth(w) for w in ws], w2c=torch.stack(ws), K=KK[None].repeat(3, 1, 1),
                        photo=lambda c: torch.zeros(H, W, 3))


def test_v1_head_on_and_40_degrees():
    tc = wall_train()
    for deg, want in ((0, 0.0), (40, 40.0)):
        r = np.deg2rad(deg)
        w = look_at([5 * np.sin(r), 0, 5 - 5 * np.cos(r)], [0, 0, 5])
        ang, cnt, _ = h2.v1_v2(plane_depth(w), KK, w, tc)
        med = float(torch.nanmedian(ang))
        assert abs(med - want) <= (1.0 if deg == 0 else 2.0), (deg, med)
        assert int(cnt.min()) >= 2 or deg == 40


def test_v1_unseen_box_is_never_filmed():
    tc = wall_train()                                   # narrow cameras see x in about +-0.3
    w = look_at([3.5, 0, 0], [3.5, 0, 5])               # the "box": a face nobody filmed
    ang, cnt, v2 = h2.v1_v2(plane_depth(w), KK, w, tc)
    assert float(torch.isnan(ang).float().mean()) >= 0.95


def test_v3_zero_at_a_training_pose():
    tc = wall_train()
    rng = torch.Generator().manual_seed(0)
    img = torch.rand(H, W, 3, generator=rng)
    tc.photo = lambda c: img
    w = tc.w2c[1]
    g = h2.v3_block_map(img, tc.depth[1], KK, w, tc)
    assert float(torch.nan_to_num(g, nan=9).abs().max()) < 1e-4


def test_v3_no_valid_warp_is_no_answer():
    tc = wall_train()
    w = look_at([3.5, 0, 0], [3.5, 0, 5])
    g = h2.v3_block_map(torch.zeros(H, W, 3), plane_depth(w), KK, w, tc)
    assert bool(torch.isnan(g).all())


def test_v5_flat_surface_is_zero():
    m1 = torch.zeros(8, 8, dtype=torch.float64)
    m2 = torch.zeros(8, 8, dtype=torch.float64)
    out = h2.v5_from_moments(m1, m2, 5.0, torch.ones(8, 8, dtype=torch.float64))
    assert float(out.abs().max()) < 1e-3
    two = h2.v5_from_moments(torch.full((2, 2), 0.5), torch.full((2, 2), 0.25 + 1.0), 4.0, torch.ones(2, 2))
    assert float(two.min()) > 0.1                       # a real two-layer spread is not zero
    assert bool(torch.isnan(h2.v5_from_moments(m1, m2, 5.0, torch.zeros(8, 8, dtype=torch.float64))).all())


def _fake_render(Wm):
    def fn(c, i):
        return (Wm @ c).reshape(4, 4, 2)
    return fn


def test_v4_zero_training_error_is_zero_and_matches_formula():
    torch.manual_seed(0)
    Wm = torch.rand(16, 5)
    Wm[:, 4] = 0                                        # splat 4 touches no pixel
    res, den = h2.residual_per_splat(_fake_render(Wm), [torch.zeros(4, 4)] * 2, 5, "cpu")
    assert float(torch.nan_to_num(res, nan=0).abs().max()) == 0.0 and bool(torch.isnan(res[4]))
    e = torch.rand(4, 4)
    res, den = h2.residual_per_splat(_fake_render(Wm), [e], 5, "cpu")
    want = (Wm * e.reshape(-1, 1)).sum(0) / Wm.sum(0).clamp(min=1e-6)
    assert torch.allclose(res[:4], want[:4], atol=1e-6)


def test_controls_and_partial():
    rng = np.random.default_rng(1)
    err = rng.random(20000)
    assert h2.H1.spearman(-err, err) == pytest.approx(-1.0, abs=1e-9)
    assert abs(h2.H1.spearman(rng.permutation(err), err)) < 0.02
    tex = rng.random(20000)
    e2 = tex + 0.01 * rng.random(20000)
    sig = -tex + 0.0 * rng.random(20000)                 # a "signal" that is only texture
    assert h2.H1.spearman(sig, e2) < -0.9
    assert abs(h2.partial_spearman(sig, e2, -tex)) < 0.05 or np.isnan(h2.partial_spearman(sig, e2, -tex))
    real = -err + 0.3 * rng.random(20000)                # genuine signal, independent of texture
    assert h2.partial_spearman(real, err, rng.random(20000)) < -0.8


def test_claim_threshold_hides_at_most_five_percent():
    s = np.random.default_rng(2).random(1000)
    t = h2.claim_threshold(s)
    assert (s < t).mean() <= 0.05 + 1e-9
    assert h2.claim_threshold(np.ones(100)) == 1.0 and (np.ones(100) < 1.0).mean() == 0


def test_leak_compare_flags_a_difference_and_passes_equal():
    a = {"x": np.array([1.0, np.nan]), "y": np.zeros(3)}
    assert h2.leak_compare(a, {k: v.copy() for k, v in a.items()})["max_abs_diff"] == 0.0
    b = {"x": np.array([1.0, np.nan]), "y": np.array([0, 0, 1e-3])}
    assert h2.leak_compare(a, b)["max_abs_diff"] == pytest.approx(1e-3)


def test_signal_depends_on_no_test_photo():
    """C3 on the made-up scene: V3 reads only tc.photo; a counter proves it is never asked for any other image."""
    tc = wall_train()
    asked = []
    tc.photo = lambda c: (asked.append(c), torch.zeros(H, W, 3))[1]
    w = look_at([0.02, 0, 0], [0.02, 0, 5])
    h2.v3_block_map(torch.zeros(H, W, 3), plane_depth(w), KK, w, tc)
    assert set(asked) <= {0, 1, 2}


def test_non_dev_name_is_refused_with_exit_2():
    with pytest.raises(SystemExit) as e:
        h2.main(["--run", "x", "--name", "Church", "--masks", "y", "--out", "z"])
    assert e.value.code == 2


def test_fill_signal_and_expand():
    m = np.array([[10.0, np.nan]])
    assert list(h2.fill_signal("V1", m)[0]) == [-10.0, -180.0]
    assert list(h2.fill_signal("V3", np.array([[0.25, np.nan]]))[0]) == [-0.25, -1.0]
    g = np.arange(6, dtype=np.float32).reshape(2, 3)
    e = h2.expand_grid(g, 35, 50)
    assert e.shape == (35, 50) and e[0, 0] == 0 and e[34, 49] == 5
