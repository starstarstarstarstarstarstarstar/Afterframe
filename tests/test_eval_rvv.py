"""Known answers for afterframe/eval/rvv.py (RVV v1, docs/RVV_PREREG.md). CPU only, synthetic scenes, seconds."""
import json
import math

import numpy as np
import pytest
import torch

from afterframe.eval import rvv as R
from afterframe.eval.nulls import nearest_order
from afterframe.eval.refgeom import observed_and_novelty

H, W, F = 36, 60, 50.0
K = np.array([[F, 0, W / 2], [0, F, H / 2], [0, 0, 1.0]])
H1, W1 = 41, 61                                    # odd size: pixel (20, 30) lies exactly on the optical axis
K1 = np.array([[F, 0, W1 / 2], [0, F, H1 / 2], [0, 0, 1.0]])
Z = 5.0


def rot(rx, ry, rz):
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1.0]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))


def cam(x=0.0, y=0.0, z=0.0, Rm=None):
    T = np.eye(4)
    if Rm is not None:
        T[:3, :3] = Rm
    T[:3, 3] = -T[:3, :3] @ np.array([x, y, z], dtype=float)
    return T


def plane_depth(Kc, w2c, h, w, z0=Z):
    """z-depth of the world plane z = z0 at every pixel centre; NaN where the ray never reaches it."""
    jj, ii = np.meshgrid(np.arange(w) + 0.5, np.arange(h) + 0.5)
    d_cam = np.stack([(jj - Kc[0, 2]) / Kc[0, 0], (ii - Kc[1, 2]) / Kc[1, 1], np.ones_like(jj)], -1)
    Rm, t = np.asarray(w2c)[:3, :3], np.asarray(w2c)[:3, 3]
    c = -Rm.T @ t
    with np.errstate(divide="ignore", invalid="ignore"):
        s = (z0 - c[2]) / (d_cam @ Rm)[..., 2]
    return np.where(s > 0, s, np.nan).astype(np.float32)


def random_scene(seed, n_train=7):
    g = np.random.default_rng(seed)
    Ks, cams, depths = [], [], []
    for n in range(n_train):
        T = cam(*g.uniform(-1.5, 1.5, 2), g.uniform(-0.5, 0.5), rot(*g.uniform(-0.15, 0.15, 3)))
        Kn, h, w = (K, H, W) if n else (np.diag([0.5, 0.5, 1.0]) @ K, H // 2, W // 2)      # frame 0: a half-size map
        d = plane_depth(Kn, T, h, w)
        if n and g.random() < 0.6:                                                           # an occluder in front of the plane
            i0, j0 = g.integers(0, H - 8), g.integers(0, W - 12)
            d[i0:i0 + g.integers(4, 16), j0:j0 + g.integers(6, 30)] *= g.uniform(0.3, 0.7)
        if n and g.random() < 0.4:
            d[g.integers(0, H - 4):, :g.integers(1, 10)] = np.nan
        Ks.append(Kn), cams.append(T), depths.append(d)
    t = cam(*g.uniform(-1, 1, 2), g.uniform(-0.5, 0.5), rot(*g.uniform(-0.1, 0.1, 3)))
    td = plane_depth(K, t, H, W)
    td[:3, :5] = 0.0
    td[-2:, -7:] = np.nan
    td[20:27, 30:42] *= 0.5                                                                  # a surface in front of the plane
    return t, td, Ks, cams, depths


# ---------------- descriptor ----------------
@pytest.mark.parametrize("seed", range(6))
def test_view_geometry_equals_the_frozen_mask_function(seed):
    t, td, Ks, cams, depths = random_scene(seed)
    tt = torch.from_numpy
    ref = observed_and_novelty(tt(K), tt(t), tt(td), [tt(k) for k in Ks], [tt(c) for c in cams], [tt(d) for d in depths], device="cpu")
    vg = R.view_geometry(K, t, td, Ks, cams, depths, step=1)
    assert torch.equal(vg.observed, ref.observed) and torch.equal(vg.n_views, ref.n_views) and torch.equal(vg.unknown, ref.unknown)
    assert torch.allclose(vg.novelty_deg, ref.novelty_deg, equal_nan=True, atol=1e-4)
    assert ref.observed.any() and (~ref.observed).any() and ref.unknown.any()
    sub = R.view_geometry(K, t, td, Ks, cams, depths, step=6)                               # every 6th pixel, same rays
    assert torch.equal(sub.observed, ref.observed[3::6, 3::6]) and torch.equal(sub.n_views, ref.n_views[3::6, 3::6])
    ds, Ksub = R.subgrid(td, K, 6)
    alt = R.view_geometry(Ksub, t, ds, Ks, cams, depths, step=1)
    assert torch.equal(alt.observed, sub.observed) and torch.allclose(alt.d_near, sub.d_near, equal_nan=True)


def test_subgrid_rays_equal_full_image_rays():
    ds, Ks = R.subgrid(np.arange(H * W, dtype=np.float32).reshape(H, W), K, 6)
    assert ds.shape == (6, 10) and ds[1, 2] == 9 * W + 15
    for (i, j) in [(0, 0), (1, 2), (5, 9)]:
        fi, fj = 3 + 6 * i, 3 + 6 * j
        assert ds[i, j] == fi * W + fj
        assert abs((j + 0.5 - Ks[0, 2]) / Ks[0, 0] - (fj + 0.5 - K[0, 2]) / K[0, 0]) < 1e-12
        assert abs((i + 0.5 - Ks[1, 2]) / Ks[1, 1] - (fi + 0.5 - K[1, 2]) / K[1, 1]) < 1e-12


def flat(z=Z):
    return np.full((H1, W1), z, np.float32)


def kappa_at_centre(vg):
    return float(vg.d_near[20, 30] / vg.ray_len[20, 30])


def test_kappa_lateral_pair_is_a_over_z():
    vg = R.view_geometry(K1, cam(0), flat(), [K1, K1], [cam(0.4), cam(-1.0)], [flat(), flat()])
    assert vg.observed[20, 30] and abs(kappa_at_centre(vg) - 0.4 / Z) < 1e-12
    d = R.view_descriptor(vg, cam(0), np.linalg.inv(np.stack([cam(0.4), cam(-1.0)])))
    # both cameras see columns 4..50 (cam(0.4) cuts j < 4, cam(-1) cuts j > 50); nearest seeing camera is always cam(0.4)
    ii, jj = np.meshgrid(np.arange(H1), np.arange(4, 51), indexing="ij")
    want = np.median(0.4 / np.sqrt(Z ** 2 + ((jj - 30) / 10) ** 2 + ((ii - 20) / 10) ** 2))
    assert abs(d["kappa"] - want) < 1e-12 and abs(d["cover"] - 47 / 61) < 1e-12
    assert d["motion"] == "side" and abs(d["d_nn"] - 0.4) < 1e-12
    assert abs(d["kappa"] - 2 * math.sin(math.radians(d["theta_deg"]) / 2)) < 0.004        # sideways: kappa = 2 sin(theta / 2)


def test_kappa_camera_straight_behind_and_ahead():
    train = [cam(0), cam(2.0)]
    back = R.view_geometry(K1, cam(0, 0, -1.0), flat(Z + 1), [K1, K1], train, [flat(), flat()])
    assert abs(float(back.novelty_deg[20, 30])) < 1e-4 and abs(kappa_at_centre(back) - 1.0 / (Z + 1)) < 1e-12   # angle 0, kappa = d / Z
    c2w = np.linalg.inv(np.stack(train))
    assert R.view_descriptor(back, cam(0, 0, -1.0), c2w)["motion"] == "back"
    ahead = R.view_geometry(K1, cam(0, 0, 1.0), flat(Z - 1), [K1, K1], train, [flat(), flat()])
    assert abs(kappa_at_centre(ahead) - 1.0 / (Z - 1)) < 1e-12                                # approach: magnification - 1
    assert R.view_descriptor(ahead, cam(0, 0, 1.0), c2w)["motion"] == "forward"


def test_kappa_occluded_nearest_camera_falls_to_the_next():
    occ = flat()
    occ[15:26, 20:33] = 2.0                                  # the nearest camera's own view of the centre point is blocked
    vg = R.view_geometry(K1, cam(0), flat(), [K1] * 3, [cam(0.4), cam(-1.0), cam(1.5)], [occ, flat(), flat()])
    assert vg.observed[20, 30] and int(vg.n_views[20, 30]) == 2 and abs(float(vg.d_near[20, 30]) - 1.0) < 1e-12


def test_world_scaling_changes_nothing():
    t, td, Ks, cams, depths = random_scene(3)
    a = R.view_geometry(K, t, td, Ks, cams, depths, step=1)

    def scaled(T):
        T = T.copy()
        T[:3, 3] *= 4.0
        return T
    b = R.view_geometry(K, scaled(t), td * 4, Ks, [scaled(c) for c in cams], [d * 4 for d in depths], step=1)
    assert torch.equal(a.observed, b.observed)
    da = R.view_descriptor(a, t, np.linalg.inv(np.stack(cams)))
    db = R.view_descriptor(b, scaled(t), np.linalg.inv(np.stack([scaled(c) for c in cams])))
    assert abs(da["kappa"] - db["kappa"]) < 1e-9 and abs(da["theta_deg"] - db["theta_deg"]) < 1e-4 and da["motion"] == db["motion"]


def test_motion_class_uses_the_nearest_order_frame():
    g = np.random.default_rng(5)
    train = np.stack([cam(*g.uniform(-2, 2, 3), rot(*g.uniform(-0.4, 0.4, 3))) for _ in range(30)])
    c2w = np.linalg.inv(train)
    tests = np.stack([cam(*g.uniform(-2, 2, 3), rot(*g.uniform(-0.4, 0.4, 3))) for _ in range(40)])
    ext = R.scene_extent(c2w)
    d_nn, cls, j = R.motion_classes(tests, c2w, ext)
    for b in range(40):
        assert j[b] == nearest_order(c2w, tests[b], ext, k=1)[0][0]
        assert abs(d_nn[b] - np.linalg.norm(c2w[:, :3, 3] - np.linalg.inv(tests[b])[:3, 3], axis=1).min()) < 1e-9
    assert set(cls) <= {0, 1, 2} and len(set(cls)) == 3


# ---------------- free space ----------------
def test_free_count_rules():
    d = np.full((H1, W1), 4.0, np.float32)
    d[:, :10] = np.nan                                       # unknown depth on the left
    pts = np.array([[0, 0, 2.0], [0, 0, 4.5], [0, 0, -1.0], [100, 0, 2.0], [-0.9, 0, 2.0], [0, 0, 3.95], [0, 0, 3.97]])
    n = R.free_count(pts, [K1], [cam(0)], [d])
    assert list(n) == [1, 0, 0, 0, 0, 1, 0]                  # in front; behind surface; behind camera; outside; unknown; 1 % margin in / out
    edge = R.free_count(np.array([[0, 0, 3.0], [0, 0, 3.0001]]), [K1], [cam(0)], [d], margin=0.25)
    assert list(edge) == [1, 0]                              # the margin edge itself counts
    assert list(R.free_count(pts[:2], [K1, K1], [cam(0), cam(0.3)], [d, np.full((H1, W1), 4.0, np.float32)])) == [2, 0]


def test_polyline_tube_and_path_stats():
    c = np.array([[0, 0, 0], [1, 0, 0], [2, 0, 0], [10, 0, 0], [10, 1, 0]], float)
    st = R.path_stats(c, [0, 0, 0, 1, 1])
    assert st["length"] == 3.0 and st["frame_step"] == 1.0   # the jump between clips is not filmed path
    near = R.near_polyline(np.array([[0.5, 0.05, 0], [0.5, 0.2, 0], [6, 0, 0], [10, 0.5, 0.09]]), c, [0, 0, 0, 1, 1], 0.1)
    assert list(near) == [True, False, False, True]


# ---------------- shell volumes ----------------
def ball(r):
    return 4 / 3 * math.pi * r ** 3


def test_shell_volume_single_camera():
    vol, pos, sid = R.shell_samples(np.zeros((1, 3)), [0.5, 1.25], 300, np.random.default_rng(0))
    assert abs(vol[0] / (ball(1.25) - ball(0.5)) - 1) < 0.03
    r = np.linalg.norm(pos, axis=1)
    assert len(pos) == 300 and (sid == 0).all() and ((r >= 0.5) & (r <= 1.25)).all()
    assert abs((r > ((1.25 ** 3 + 0.5 ** 3) / 2) ** (1 / 3)).mean() - 0.5) < 0.1          # uniform in the shell


def test_shell_volume_two_spheres_and_capsule():
    d, r = 1.2, 1.0
    vol, _, _ = R.shell_samples(np.array([[0, 0, 0], [d, 0, 0.0]]), [0.0, r], 50, np.random.default_rng(0))
    lens = math.pi * (4 * r + d) * (2 * r - d) ** 2 / 12
    assert abs(vol[0] / (2 * ball(r) - lens) - 1) < 0.03
    L, rr = 2.0, 0.3
    line = np.stack([np.arange(0, L + 1e-9, 0.01), np.zeros(201), np.zeros(201)], 1)
    vol, _, _ = R.shell_samples(line, [0.0, rr], 50, np.random.default_rng(0))
    assert abs(vol[0] / (math.pi * rr ** 2 * L + ball(rr)) - 1) < 0.03


def test_shell_volumes_agree_with_voxel_counting():
    g = np.random.default_rng(2)
    c = g.uniform(-1, 1, (6, 3))
    radii = [0.0, 0.4, 0.6, 0.9]
    vol, pos, sid = R.shell_samples(c, radii, 100, np.random.default_rng(1))
    ax = np.linspace(-2, 2, 120)
    grid = np.stack(np.meshgrid(ax, ax, ax, indexing="ij"), -1).reshape(-1, 3)
    dn = np.min(np.linalg.norm(grid[:, None] - c[None], axis=2), axis=1)
    cell = (ax[1] - ax[0]) ** 3
    for s in range(3):
        want = ((dn >= radii[s]) & (dn < radii[s + 1])).sum() * cell
        assert abs(vol[s] / want - 1) < 0.03
        ds = np.min(np.linalg.norm(pos[sid == s][:, None] - c[None], axis=2), axis=1)
        assert ((ds >= radii[s]) & (ds <= radii[s + 1])).all() and (sid == s).sum() == 100
    assert list(R.shell_radii(0.1, 0.3)) == pytest.approx([0.0, 0.1, 0.15, 0.225, 0.3375])


# ---------------- volume: plane + dense camera line ----------------
LINE_L, LINE_S = 10.0, 0.05
K_WIDE = np.array([[2.0, 0, 4.0], [0, 2.0, 4.0], [0, 0, 1.0]])      # 8 x 8 map, half-angle 63 degrees
K_NARROW = np.array([[600.0, 0, 3.5], [0, 600.0, 3.5], [0, 0, 1.0]])  # 6 x 6 map: the one sampled ray is the optical axis


def line_pass(n_per_shell, headings, n_proposals, seed=0):
    xs = np.arange(0, LINE_L + 1e-9, LINE_S)
    cams = [cam(x) for x in xs]
    radii = [0.0] + [0.03 * 1.5 ** i for i in range(11)]
    return R.geometry_pass([K_WIDE] * len(xs), cams, np.full((len(xs), 8, 8), Z, np.float32), (6, 6),
                           lambda Kv, w2c, w, h: plane_depth(np.asarray(Kv), np.asarray(w2c), h, w),
                           radii=radii, n_per_shell=n_per_shell, headings=headings, view_K=K_NARROW,
                           free_fn=lambda p: (p[:, 0] >= 0) & (p[:, 0] <= LINE_L), seed=seed, n_proposals=n_proposals)


def test_volume_plane_and_dense_camera_line():
    g = line_pass(1000, np.eye(3)[None], 100_000)
    for k in (0.05, 0.1, 0.2):
        want = LINE_L * math.pi * k ** 2 * Z ** 2 / (1 - k ** 2) ** 1.5
        assert abs(R.volume_at(g, k) / want - 1) < 0.03, (k, R.volume_at(g, k), want)
    assert R.volume_at(g, 0.0) == 0.0 and R.volume_at(g, 0.1) < R.volume_at(g, 0.2)
    assert abs(g["path_len"] - LINE_L) < 1e-9 and abs(g["frame_step"] - LINE_S) < 1e-9 and abs(g["depth_med"] - Z) < 1e-6


def test_second_heading_that_sees_nothing_halves_the_volume(tmp_path):
    one = line_pass(100, np.eye(3)[None], 30_000)
    two = line_pass(100, np.stack([np.eye(3), np.diag([-1.0, 1.0, -1.0])]), 30_000)
    for k in (0.05, 0.1, 0.2):
        assert R.volume_at(one, k) > 0 and R.volume_at(two, k) == pytest.approx(R.volume_at(one, k) / 2, rel=1e-9)
    assert R.volume_at([one, two], 0.1) == pytest.approx(0.75 * R.volume_at(one, 0.1))      # sampler seeds are averaged
    R.save_geometry(tmp_path / "g.npz", one)
    back = R.load_geometry(tmp_path / "g.npz")
    assert R.volume_at(back, 0.1) == R.volume_at(one, 0.1)


def test_default_headings_come_from_the_capture():
    idx = R.heading_indices(344)
    assert len(idx) == 12 and idx[0] == 14 and idx[-1] == 329 and (np.diff(idx) > 0).all()


# ---------------- limits and pass ----------------
ANCH = {"q10_psnr": 30.0, "l90_lpips": 0.2}


def test_passes_edge_cases():
    for tier in R.TIERS_DB:
        lo, hi = R.tier_limits(ANCH, tier)
        assert R.passes(lo, hi, ANCH, tier) is True                       # exactly at the limit passes
        assert R.passes(lo - 1e-6, hi, ANCH, tier) is False
        assert R.passes(lo + 5, hi * 1.001, ANCH, tier) is False          # LPIPS failing alone fails
    assert R.tier_limits(ANCH, 3.0) == (27.0, 0.2 * 10 ** 0.3)
    assert list(R.passes([31, 29, 27.5], [0.1, 0.1, 0.39], ANCH, 3.0)) == [True, True, True]
    assert list(R.passes([31, 29, 27.5], [0.1, 0.1, 0.39], ANCH, 0.0)) == [True, False, False]
    with pytest.raises(ValueError):
        R.passes(float("nan"), 0.1, ANCH, 0.0)
    with pytest.raises(ValueError):
        R.passes([30.0, 31.0], [0.1, float("nan")], ANCH, 0.0)


def score_row(arm, fold, view, vt, psnr, lpips, share=0.9, **kw):
    return {"arm": arm, "fold": fold, "view": view, "view_type": vt, "n_pixels": 1000, "n_observed": int(round(1000 * share)),
            "observed_share": share, "unknown_share": 0.02, "psnr_raw": psnr - 1.0, "psnr_colour": psnr,
            "lpips_raw": lpips + 0.01, "lpips_colour": lpips, **kw}


def test_limits_from_baseline_quantiles():
    rows = [score_row("stock", "leave4", f"v{i}", "on", 20.0 + i, 0.1 + 0.001 * i) for i in range(101)]
    rows += [score_row("stock", "leave4", f"o{i}", "off", 5.0, 0.9) for i in range(50)]             # not on-path
    rows += [score_row("other", "leave4", f"v{i}", "on", 50.0, 0.01) for i in range(50)]            # not the baseline
    rows += [score_row("stock", "leave4", f"t{i}", "on", 1.0, 0.99, share=0.3) for i in range(9)]   # does not count
    lim = R.limits_from_baseline(rows)
    assert lim["colour"]["q10_psnr"] == pytest.approx(30.0) and lim["colour"]["l90_lpips"] == pytest.approx(0.19)
    assert lim["raw"]["q10_psnr"] == pytest.approx(29.0) and lim["raw"]["l90_lpips"] == pytest.approx(0.20)
    assert lim["n_views"] == 101 and lim["arm"] == "stock"
    ok = R.passes([r["psnr_colour"] for r in rows[:101]], [r["lpips_colour"] for r in rows[:101]], lim["colour"], 0.0)
    assert ok.mean() >= 0.8                                                # the baseline passes its own on-path views at tier 0
    with pytest.raises(ValueError):
        R.limits_from_baseline(rows[:10])
    with pytest.raises(ValueError):
        R.limits_from_baseline(rows[:100] + [score_row("stock", "leave4", "x", "on", float("nan"), 0.1)])


# ---------------- synthetic held-out views ----------------
BIN_LO = (0.002,) + R.KAPPA_EDGES[:-1]


def synth(per_bin=60, n_bins=6, folds=("leave2", "leave3", "leave4"), seed=0, dt=0.2):
    """per_bin views per kappa bin and fold, 0.2 s apart in time: 12 s = 4 time blocks per bin and fold."""
    g = np.random.default_rng(seed)
    out = {k: [] for k in ("kappa", "fold", "view_type", "motion", "clip", "t", "bin")}
    for fi, f in enumerate(folds):
        for b in range(n_bins):
            lo, hi = BIN_LO[b], R.KAPPA_EDGES[b]
            out["kappa"] += list(np.exp(g.uniform(math.log(lo), math.log(hi * 0.999), per_bin)))
            out["fold"] += [f] * per_bin
            out["view_type"] += ["on" if b == 0 else ("gap" if b < 3 else "off")] * per_bin
            out["motion"] += [R.MOTIONS[(i // 5 + fi) % 3] for i in range(per_bin)]
            out["clip"] += [fi + (10 if b >= 3 else 0)] * per_bin
            out["t"] += list(b * 100.0 + dt * np.arange(per_bin))
            out["bin"] += [b] * per_bin
    v = {k: np.array(x) for k, x in out.items()}
    v["block"], v["stratum"] = R.block_ids(v["t"], v["clip"], v["fold"], v["view_type"])
    return v


def fake_geom(n=4000, vol=10.0, seed=0):
    """One shell of volume `vol` whose position-headings have kappa spread evenly over (0, 0.8]: V(k) = vol * k / 0.8."""
    g = np.random.default_rng(seed)
    return {"shell_vol": np.array([vol]), "pos_shell": np.zeros(n, int), "pos_free": np.ones(n, bool), "pos": g.uniform(-1, 1, (n, 3)),
            "ph_share": np.ones((n, 1)), "ph_kappa": (np.arange(1, n + 1) / n * 0.8)[:, None], "ph_motion": (np.arange(n) % 3)[:, None],
            "coverage": 0.5, "path_len": 20.0, "depth_med": 3.0, "frame_step": 0.02, "seed": seed}


GEOMS = {"leave2": fake_geom(), "leave3": fake_geom(vol=20.0), "leave4": [fake_geom(vol=30.0), fake_geom(vol=30.0, seed=1)]}


def curve(v, passed):
    return R.monotone(R.reliability_table(v["kappa"], passed, v["block"]))


def med(rows, b):
    return rows[b]["kappa_med"]


def test_isotonic_known_answer():
    rows = [{"tested": True, "pass": y, "n": w, "kappa_med": 0.01 * (i + 1)} for i, (y, w) in
            enumerate(zip([1, .9, .78, .95, .3], [50, 40, 40, 60, 30]))]
    assert [r["iso"] for r in R.monotone(rows)] == pytest.approx([1, .9, .882, .882, .3], abs=1e-12)
    assert R.frontier(R.monotone(rows), 0.9) == pytest.approx(0.02)
    assert 0.04 < R.frontier(R.monotone(rows), 0.8) < 0.05


def test_perfect_garbage_and_threshold_methods():
    v = synth()
    rows = curve(v, np.ones(len(v["kappa"]), bool))
    assert [r["n"] for r in rows] == [180] * 6 + [0] and [r["blocks"] for r in rows][:6] == [12] * 6
    assert [r["tested"] for r in rows] == [True] * 6 + [False]
    for p in R.P_LEVELS:
        out = R.rvv(rows, GEOMS, p)
        assert out["kappa_star"] == med(rows, 5) and out["share_of_ceiling"] == 1.0          # perfect: the last tested median, the ceiling
        assert out["rvv_units3"] == pytest.approx(20.0 * med(rows, 5) / 0.8, rel=2e-3)        # mean over folds of V(kappa*)
        assert out["rvv_units3"] == out["ceiling_units3"]
        r_eq = math.sqrt(out["per_fold"]["leave2"]["v_units3"] / (math.pi * 20.0))
        assert out["per_fold"]["leave2"]["r_eq"] == pytest.approx(r_eq)
        assert out["per_fold"]["leave2"]["r_eq_over_depth"] == pytest.approx(r_eq / 3.0)
        assert out["per_fold"]["leave2"]["r_eq_spacings"] == pytest.approx(r_eq / 0.02)
    bad = R.rvv(curve(v, np.zeros(len(v["kappa"]), bool)), GEOMS, 0.5)
    assert bad["kappa_star"] == 0.0 and bad["rvv_units3"] == 0.0 and bad["share_of_ceiling"] == 0.0
    rows = curve(v, v["kappa"] <= 0.07)                                                       # passes iff kappa <= kappa0
    for p in R.P_LEVELS:
        assert med(rows, 2) < R.frontier(rows, p) < med(rows, 3)
    assert R.frontier(rows, 0.5) < R.frontier(curve(v, v["kappa"] <= 0.09), 0.5)
    assert R.frontier(rows, 0.9) < R.frontier(rows, 0.8) < R.frontier(rows, 0.5)


def test_bin_without_data_ends_the_walk():
    v = synth()
    keep = v["bin"] != 3
    k, blk = v["kappa"][keep], v["block"][keep]
    rows = R.monotone(R.reliability_table(k, np.ones(keep.sum(), bool), blk))
    assert [r["tested"] for r in rows] == [True, True, True, False, False, False, False] and rows[4]["data"]
    assert R.frontier(rows, 0.8) == med(rows, 2)                         # 100 % beyond the hole earns nothing
    thin = (v["bin"] != 3) | (np.cumsum(v["bin"] == 3) <= 19)            # 19 views: one short of data
    rows = R.monotone(R.reliability_table(v["kappa"][thin], np.ones(thin.sum(), bool), v["block"][thin]))
    assert rows[3]["n"] == 19 and not rows[3]["data"] and R.frontier(rows, 0.8) == med(rows, 2)
    two = v["block"].copy()
    b3 = np.flatnonzero(v["bin"] == 3)
    two[b3] = two[b3[0]] + (np.arange(len(b3)) % 2) * 10_000             # plenty of views, only two time blocks
    rows = R.monotone(R.reliability_table(v["kappa"], np.ones(len(two), bool), two))
    assert rows[3]["n"] == 180 and rows[3]["blocks"] == 2 and not rows[3]["data"] and R.frontier(rows, 0.8) == med(rows, 2)
    with_far = np.append(v["kappa"], [0.9, 1.5])                         # beyond the last edge: listed, never in the curve
    rows = R.reliability_table(with_far, np.ones(len(with_far), bool), np.append(v["block"], [1, 2]))
    assert len(rows) == 7 and sum(r["n"] for r in rows) == len(v["kappa"])


def test_monotone_in_pass_indicators():
    v = synth(per_bin=24, seed=4)
    g = np.random.default_rng(0)
    n = len(v["kappa"])
    for trial in range(150):
        passed = g.random(n) < np.clip(1.15 - 6 * v["kappa"] ** 0.7 + 0.2 * g.standard_normal(), 0, 1)
        flip = passed.copy()
        fails = np.flatnonzero(~passed)
        if len(fails) == 0:
            continue
        flip[g.choice(fails, size=g.integers(1, 4))] = True
        for p in R.P_LEVELS:
            a, b = R.rvv(curve(v, passed), GEOMS, p), R.rvv(curve(v, flip), GEOMS, p)
            assert b["kappa_star"] >= a["kappa_star"] - 1e-12 and b["rvv_units3"] >= a["rvv_units3"] - 1e-12


def scores_for(v, kappa0, seed=0):
    """A method that is 6 dB above the anchor up to kappa0 and 12 dB below it beyond."""
    good = v["kappa"] <= kappa0
    return np.where(good, 36.0, 18.0), np.where(good, 0.1, 0.6)


def test_refusal_and_hallucination_cannot_raise_rvv():
    v = synth()
    psnr, lpips = scores_for(v, 0.07)
    base = R.rvv(curve(v, R.passes(psnr, lpips, ANCH, 3.0)), GEOMS, 0.8)
    assert base["rvv_units3"] > 0
    # refusal: the floor sits 20 dB under the anchor; a view that refuses a share f of its observed pixels and is PERFECT elsewhere
    mse_floor = 10 ** (-(ANCH["q10_psnr"] - 20.0) / 10)
    for f in (0.05, 0.2, 1.0):
        refused = -10 * math.log10(f * mse_floor)
        assert not any(R.passes(refused, 0.0, ANCH, t) for t in R.TIERS_DB)        # fails every tier
    floor_psnr, floor_lpips = np.full_like(psnr, ANCH["q10_psnr"] - 20.0), np.full_like(lpips, 0.9)
    floor = R.rvv(curve(v, R.passes(floor_psnr, floor_lpips, ANCH, 6.0)), GEOMS, 0.5)
    assert floor["rvv_units3"] == 0.0                                               # claiming nothing = the floor = no volume
    g = np.random.default_rng(1)
    for trial in range(40):
        hit = g.random(len(psnr)) < 0.3
        worse_p = np.where(hit, psnr - g.uniform(0, 25, len(psnr)), psnr)           # texture painted on observed pixels: PSNR drops,
        worse_l = np.where(hit, lpips + g.uniform(0, 0.5, len(psnr)), lpips)        # LPIPS may move either way but is capped by its limit
        out = R.rvv(curve(v, R.passes(worse_p, worse_l, ANCH, 3.0)), GEOMS, 0.8)
        assert out["rvv_units3"] <= base["rvv_units3"] + 1e-12 and out["kappa_star"] <= base["kappa_star"] + 1e-12
    # painting UNOBSERVED pixels changes no masked score, so nothing changes
    same = R.rvv(curve(v, R.passes(psnr.copy(), lpips.copy(), ANCH, 3.0)), GEOMS, 0.8)
    assert same == base


# ---------------- uncertainty ----------------
def test_block_bootstrap_properties():
    v = synth(per_bin=60)
    g = np.random.default_rng(3)
    n = len(v["kappa"])
    run_pass = {}
    passed = np.zeros(n, bool)
    for i in range(n):                                     # whole time blocks pass or fail together: strongly correlated views
        key = int(v["block"][i])
        if key not in run_pass:
            run_pass[key] = g.random() < {0: 1.0, 1: 1.0, 2: 0.85, 3: 0.6, 4: 0.3, 5: 0.0}[int(v["bin"][i])]
        passed[i] = run_pass[key]
    blk = R.block_bootstrap(v["kappa"], passed, v["block"], v["stratum"], GEOMS, 0.8, n=400, seed=0)
    per = R.block_bootstrap(v["kappa"], passed, v["block"], v["stratum"], GEOMS, 0.8, n=400, seed=0, resample=np.arange(n))
    width = lambda o, key: o[key][1] - o[key][0]
    assert blk["kappa_star"] == per["kappa_star"] == R.frontier(curve(v, passed), 0.8) and blk["rvv"] == per["rvv"]
    assert width(blk, "pass_rate_ci") > 1.5 * width(per, "pass_rate_ci")          # block interval wider than a per-view one
    assert width(blk, "rvv_ci") > width(per, "rvv_ci") and width(blk, "kappa_star_ci") > width(per, "kappa_star_ci")
    assert blk["rvv_ci"][0] <= blk["rvv"] <= blk["rvv_ci"][1]
    again = R.block_bootstrap(v["kappa"], passed, v["block"], v["stratum"], GEOMS, 0.8, n=400, seed=0)
    assert again == blk                                                             # same seed, same result
    other = R.block_bootstrap(v["kappa"], passed, v["block"], v["stratum"], GEOMS, 0.8, n=400, seed=1)
    assert other["rvv_ci"] != blk["rvv_ci"] and other["rvv"] == blk["rvv"]
    const = R.block_bootstrap(v["kappa"], np.ones(n, bool), v["block"], v["stratum"], GEOMS, 0.8, n=200)
    assert width(const, "rvv_ci") == 0.0 and width(const, "kappa_star_ci") == 0.0 and const["rvv_ci"][0] == const["rvv"]
    self_pair = R.block_bootstrap(v["kappa"], passed, v["block"], v["stratum"], GEOMS, 0.8, n=200, paired_with=passed)
    assert self_pair["diff_rvv"] == 0.0 and self_pair["diff_rvv_ci"] == [0.0, 0.0] and self_pair["diff_kappa_star_ci"] == [0.0, 0.0]
    better = passed | (v["bin"] <= 3)
    pair = R.block_bootstrap(v["kappa"], better, v["block"], v["stratum"], GEOMS, 0.8, n=400, paired_with=passed)
    assert pair["diff_rvv"] > 0 and pair["diff_rvv_ci"][0] > 0
    swapped = R.block_bootstrap(v["kappa"], passed, v["block"], v["stratum"], GEOMS, 0.8, n=400, paired_with=better)
    assert swapped["diff_rvv"] == -pair["diff_rvv"] and swapped["diff_rvv_ci"][1] < 0   # swapped arms flip the sign


def test_bootstrap_block_count_is_distinct_drawn_blocks():
    # one stratum, three blocks; block 0 holds 20 bin-0 views and 25 bin-1 views, blocks 1 and 2 hold 20 bin-0 views each
    k = np.array([0.005] * 20 + [0.02] * 25 + [0.006] * 20 + [0.007] * 20)
    blk = np.array([0] * 45 + [1] * 20 + [2] * 20)
    t = np.array(list(np.arange(45) * 0.05) + list(3.0 + np.arange(20) * 0.1) + list(6.0 + np.arange(20) * 0.1))
    assert (R.block_ids(t, [3] * 85, ["leave4"] * 85, ["off"] * 85)[0] == blk).all()
    full = R.monotone(R.reliability_table(k, np.ones(85, bool), blk))
    assert full[1]["blocks"] == 1 and not full[1]["data"] and R.frontier(full, 0.8) == full[0]["kappa_med"]
    bs = R.block_bootstrap(k, np.ones(85, bool), blk, np.zeros(85, int), None, 0.8, n=2000, seed=0)
    # block 0 drawn three times is still ONE block: bin 1 never has data, kappa* never moves to its median (counted as three
    # blocks it would, in 1 of 27 replicates: above the 2.5 % tail). Two distinct blocks drawn: bin 0 has no data either, kappa* 0.
    assert bs["kappa_star_ci"] == [0.0, full[0]["kappa_med"]]


def test_bootstrap_draws_one_filmed_moment_once_across_folds():
    v = synth(per_bin=60, folds=("leave4",))
    g = np.random.default_rng(5)
    rate = {0: 1.0, 1: 1.0, 2: 0.85, 3: 0.6, 4: 0.3, 5: 0.0}
    bp = {int(b): g.random() < rate[int(v["bin"][np.flatnonzero(v["block"] == b)[0]])] for b in np.unique(v["block"])}
    passed = np.array([bp[int(b)] for b in v["block"]])
    d1, s1 = R.draw_keys(v["t"], v["clip"], v["view_type"])
    one = R.block_bootstrap(v["kappa"], passed, v["block"], v["stratum"], None, 0.8, n=400, seed=0, draw=d1, draw_stratum=s1)
    two = {key: np.concatenate([v[key], v[key]]) for key in ("kappa", "clip", "t", "view_type")}
    fold = np.array(["leave4"] * len(passed) + ["leave2"] * len(passed))      # the same frames held out in a second fold
    b2, st2 = R.block_ids(two["t"], two["clip"], fold, two["view_type"])
    d2, s2 = R.draw_keys(two["t"], two["clip"], two["view_type"])
    p2 = np.concatenate([passed, passed])
    shared = R.block_bootstrap(two["kappa"], p2, b2, st2, None, 0.8, n=400, seed=0, draw=d2, draw_stratum=s2)
    assert shared["pass_rate_ci"] == one["pass_rate_ci"]                      # a duplicated moment adds no evidence
    indep = R.block_bootstrap(two["kappa"], p2, b2, st2, None, 0.8, n=400, seed=0)
    w = lambda o: o["pass_rate_ci"][1] - o["pass_rate_ci"][0]
    assert w(indep) < 0.85 * w(one)                                           # drawn independently it would look ~sqrt(2) surer


def test_block_ids_cut_by_timestamp_not_by_frame_count():
    t15, t30 = np.arange(90) / 15.0, np.arange(180) / 30.0             # 6 s of each clip
    b, s = R.block_ids(np.concatenate([t15, t30]), [2] * 90 + [4] * 180, ["leave4"] * 270, ["off"] * 270)
    assert len(set(s)) == 2 and len(set(b[:90])) == 2 and len(set(b[90:])) == 2 and not set(b[:90]) & set(b[90:])
    assert np.bincount(b).tolist() == [45, 45, 90, 90] or sorted(np.bincount(b).tolist()) == [45, 45, 90, 90]
    b2, _ = R.block_ids(t15, [2] * 90, ["leave4"] * 90, ["off"] * 45 + ["gap"] * 45)
    assert len(set(b2)) == 2 and len(set(b2[:45])) == 1 and not set(b2[:45]) & set(b2[45:])   # off 0-2.93 s, gap 3.0-5.93 s
    b3, s3 = R.block_ids(t15, [2] * 90, ["leave4"] * 90, ["off", "gap"] * 45)
    assert len(set(s3)) == 2 and len(set(b3)) == 4                     # a view type is its own stratum: 2 blocks each


# ---------------- validation ----------------
def test_validation_same_rule_everywhere_is_validated():
    v = synth()
    passed = v["kappa"] <= 0.1
    val = R.validation_table(v["kappa"], passed, v["block"], v["fold"], v["view_type"], v["motion"], 0.8)
    assert val["precision"] == 1.0 and val["status"] == "validated" and val["failing"] == [] and val["fallback"] is None
    oos = val["out_of_sample"]                                          # only the off-path views were left out of their fold's fit
    assert oos["n"] == int((v["view_type"] == "off").sum()) and oos["precision"] == 1.0 and val["in_fit"] == ["gap", "on"]
    assert val["table"]["fp"] == 0 and val["table"]["tp"] > 300 and set(val["by_fold"]) == {"leave2", "leave3", "leave4"}
    assert set(val["by_view_type"]) == {"on", "gap", "off"} and set(val["by_motion"]) == set(R.MOTIONS)
    none = R.validation_table(v["kappa"], np.zeros(len(passed), bool), v["block"], v["fold"], v["view_type"], v["motion"], 0.8)
    assert none["status"] == "no claim" and none["precision"] is None


def test_validation_flags_a_motion_class_failing_at_half_the_kappa():
    v = synth(per_bin=90)
    back = v["motion"] == "back"
    passed = np.where(back, v["kappa"] <= 0.0125, v["kappa"] <= 0.1)   # stepping back breaks much earlier
    val = R.validation_table(v["kappa"], passed, v["block"], v["fold"], v["view_type"], v["motion"], 0.5)
    assert val["status"] == "not validated" and "motion:back" in val["failing"]
    assert val["by_motion"]["back"]["precision"] < 0.5 <= val["by_motion"]["side"]["precision"]
    fb = val["fallback"]["kappa_star"]                                  # pre-declared fallback: one frontier per motion class
    assert fb["back"] < fb["side"] and fb["back"] < fb["forward"]
    assert R.volume_at(GEOMS["leave2"], fb) < R.volume_at(GEOMS["leave2"], max(fb.values()))


# ---------------- census, larger rule, effort ----------------
def test_census_gate():
    v = synth()
    ok = R.census(v["kappa"], v["block"])
    assert ok["gate_ok"] and ok["highest_populated"] == 5 and ok["first_bin_without_data"] is None and ok["overflow"] == 0
    hole = v["bin"] != 2
    bad = R.census(v["kappa"][hole], v["block"][hole])
    assert not bad["gate_ok"] and bad["first_bin_without_data"] == 2 and bad["holes_below_data"] == [2]
    tail = (v["bin"] < 5) | (np.cumsum(v["bin"] == 5) <= 5)            # five stray views in the last populated bin
    thin = R.census(v["kappa"][tail], v["block"][tail])
    assert not thin["gate_ok"] and thin["holes_below_data"] == [] and thin["thin_tail"] == [5]


def test_larger_rule_needs_every_condition():
    good = dict(diff=1.0, ci=[0.2, 1.8], seed_noise=0.3, tier_diffs={"d0": 0.4, "d3": 1.0, "d6": 0.7}, onpath_cand=0.85,
                onpath_base=0.90, primary_verdict="NO DIFFERENCE", sheet_agrees=True)
    out = R.larger_rule(**good)
    assert out["label"] == "RVV LARGER" and out["failed"] == [] and "one room: descriptive" in out["printed"]
    for change in (dict(ci=[-0.1, 1.8]), dict(ci=None), dict(seed_noise=0.5), dict(seed_noise=None),
                   dict(tier_diffs={"d0": 0.0, "d3": 1.0, "d6": 0.7}), dict(tier_diffs={"d0": 0.4, "d3": 1.0, "d6": -0.1}),
                   dict(onpath_cand=0.84), dict(primary_verdict="WORSE"), dict(primary_verdict=None),
                   dict(sheet_agrees=False), dict(sheet_agrees=None), dict(generated=True)):
        out = R.larger_rule(**{**good, **change})
        assert out["label"] == "RVV NOT LARGER" and len(out["failed"]) == 1, change
    gen = R.larger_rule(**good, generated=True)                       # generated content never enters the faithful figure
    assert gen["failed"] == ["no_generated_content"] and R.GENERATED_LABEL in gen["printed"]


def test_capture_effort():
    frames = {"sources": [{"index": 0, "duration_s": 30.0}, {"index": 1, "duration_s": 24.0}, {"index": 2, "duration_s": 36.0}],
              "frames": [{"file": f"frame_{i:05d}.jpg", "source": i // 100, "timestamp_s": (i % 100) / 15.0} for i in range(300)]}
    e = R.capture_effort(frames, [f"frame_{i:05d}.jpg" for i in range(100, 300, 2)], path_len=12.0, depth_med=3.0, rvv_units3=2.0)
    assert e["clips"] == [1, 2] and e["seconds"] == 60.0 and e["photos"] == 100 and e["path_len_depths"] == 4.0
    assert e["rvv_per_minute"] == 2.0 and e["rvv_per_100_photos"] == 2.0


def test_constants_equal_the_approved_plan():
    assert R.KAPPA_EDGES == (0.0125, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8)
    assert (R.MIN_BIN_VIEWS, R.MIN_BIN_BLOCKS, R.COVERAGE_MIN, R.TOL, R.MIN_VIEWS, R.RAY_STEP) == (20, 3, 0.5, 0.01, 2, 6)
    assert (R.TIERS_DB, R.HEADLINE_TIER_DB, R.P_LEVELS, R.HEADLINE_P, R.ANCHOR_Q) == ((0.0, 3.0, 6.0), 3.0, (0.5, 0.8, 0.9), 0.8, 0.10)
    assert (R.FREE_MIN_FRAMES, R.FREE_MARGIN, R.N_HEADINGS, R.SHELL_RATIO, R.SHELL_POSITIONS, R.SAMPLER_SEEDS) == (2, 0.01, 12, 1.5, 100, (0, 1))
    assert (R.BLOCK_S, R.BLOCK_SENS_S, R.N_BOOT, R.BOOT_SEED, R.CI_LEVEL) == (3.0, (2.0, 4.0), 2000, 0, 0.95)
    assert (R.VAL_PRECISION_MIN, R.VAL_STRATUM_MIN, R.VAL_STRATUM_N, R.LARGER_SEED_SIGMAS, R.LARGER_ONPATH_DROP) == (0.7, 0.5, 20, 2.0, 0.05)
    assert R.BASELINE_ARM == "stock" and R.HEADLINE_VARIANT == "colour"
    # choices of this step (PREREG section 12), pinned too: seed-noise fold and seeds (plan job A3), the row / descriptor share check
    assert (R.SEED_NOISE_FOLD, R.SEED_NOISE_SEEDS, R.SHARE_TOL) == ("leave4", (0, 1, 2), 0.02)


# ---------------- command line, end to end on a synthetic root ----------------
DROP = {0: 0.04, 1: 0.044, 2: 0.048}              # the stock recipe's three training seeds break at slightly different kappa


def write_root(root, cand_kappa0=0.15, noise_seeds=(1, 2)):
    v = synth(folds=("leave2", "leave4"))
    rows, desc = [], {"leave2": [], "leave4": []}
    g = np.random.default_rng(0)
    for i in range(len(v["kappa"])):
        f, view, vt = str(v["fold"][i]), f"frame_{i:05d}.jpg", str(v["view_type"][i])
        desc[f].append({"fold": f, "view": view, "view_type": vt, "kappa": float(v["kappa"][i]), "cover": 0.9,
                        "motion": str(v["motion"][i]), "clip": int(v["clip"][i]), "t": float(v["t"][i]), "free": True,
                        "centre": [float(x) for x in g.uniform(-1, 1, 3)]})
        k = v["kappa"][i]
        noise = g.normal(0, 0.5)
        rows.append(score_row("stock", f, view, vt, 33.0 + noise - (14.0 if k > DROP[0] else 0.0), 0.15))
        rows.append(score_row("cand", f, view, vt, 33.5 + noise - (14.0 if k > cand_kappa0 else 0.0), 0.15))
        if f == R.SEED_NOISE_FOLD:
            for s in noise_seeds:
                rows.append(score_row("stock", f, view, vt, 33.0 + noise - (14.0 if k > DROP[s] else 0.0), 0.15, seed=s))
    for f in desc:
        (root / "geometry" / f).mkdir(parents=True)
        (root / "geometry" / f / "descriptors.json").write_text(json.dumps(desc[f]))
        for s in (0, 1):
            R.save_geometry(root / "geometry" / f / f"geometry_s{s}.npz", fake_geom(seed=s))
    (root / "views.json").write_text(json.dumps(rows))
    return rows


def test_cli_limits_table_compare(tmp_path, capsys):
    root = tmp_path / "room"
    root.mkdir()
    rows = write_root(root)
    prereg = tmp_path / "PREREG.md"
    prereg.write_text("frozen text")
    base = ["--root", str(root), "--views", str(root / "views.json")]
    assert R.main(["limits"] + base) == 0
    lim = json.loads((root / "limits.json").read_text())
    assert lim["arm"] == "stock" and 30 < lim["colour"]["q10_psnr"] < 33.5 and lim["n_views"] == 120
    assert R.main(["limits"] + base) == 0                                    # same data: same file, no complaint
    (root / "views2.json").write_text(json.dumps([dict(r, psnr_colour=r["psnr_colour"] + 1) for r in rows]))
    assert R.main(["limits", "--root", str(root), "--views", str(root / "views2.json")]) == 2     # frozen: never rewritten
    assert json.loads((root / "limits.json").read_text()) == lim
    assert R.main(["table"] + base + ["--n-boot", "100", "--prereg", str(prereg)]) == 0
    rep = json.loads((root / "rvv.json").read_text())
    assert rep["set"] == "DEV" and rep["version"] == R.VERSION and len(rep["prereg_sha256"]) == 64 and set(rep["arms"]) == {"stock", "cand"}
    head = rep["arms"]["cand"]["colour"]["grid"]["p0.8_d3"]
    assert set(rep["arms"]["cand"]["colour"]["grid"]) == {f"p{p:g}_d{d:g}" for p in R.P_LEVELS for d in R.TIERS_DB}
    assert head["rvv_units3"] > rep["arms"]["stock"]["colour"]["grid"]["p0.8_d3"]["rvv_units3"] > 0
    assert head["ci"][0] <= head["rvv_units3"] <= head["ci"][1] and 0 < head["share_of_ceiling"] < 1
    assert rep["arms"]["stock"]["colour"]["validation"]["status"] == "validated"
    assert rep["arms"]["stock"]["colour"]["guards"]["onpath_pass"] >= 0.8 and "raw" in rep["arms"]["stock"]
    assert rep["census"]["gate_ok"] and (root / "rvv.md").read_text().count("RVV") > 3
    assert "one room: descriptive" in (root / "rvv.md").read_text()
    md = (root / "rvv.md").read_text()
    assert "conditional on these held-out paths" in md and "simulated coverage" in md     # the interval's limit, printed beside it
    assert rep["seed_noise"]["value"] > 0 and rep["seed_noise"]["by_arm"]["cand"] is None
    args = base + ["--cand", "cand", "--base", "stock", "--n-boot", "100", "--primary-verdict", "BETTER"]
    assert R.main(["compare"] + args + ["--sheet-agrees", "yes"]) == 0
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["label"] == "RVV LARGER" and out["diff"] > 0 and out["ci"][0] > 0
    assert out["seed_noise"] == pytest.approx(rep["seed_noise"]["value"]) and out["diff"] > 2 * out["seed_noise"]
    assert R.main(["compare"] + args) == 0                                   # nobody looked at the sheet: no claim
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["label"] == "RVV NOT LARGER" and out["failed"] == ["frontier_sheet_agrees"]
    swapped = base + ["--cand", "stock", "--base", "cand", "--n-boot", "100", "--primary-verdict", "BETTER", "--sheet-agrees", "yes"]
    assert R.main(["compare"] + swapped) == 0
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["label"] == "RVV NOT LARGER" and out["diff"] < 0
    same = base + ["--cand", "stock", "--base", "stock", "--n-boot", "100", "--primary-verdict", "BETTER", "--sheet-agrees", "yes"]
    assert R.main(["compare"] + same) == 0                                   # A / A: no difference
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["label"] == "RVV NOT LARGER" and out["diff"] == 0.0 and out["ci"] == [0.0, 0.0]


def test_seed_noise_is_measured_never_typed(tmp_path, capsys):
    root = tmp_path / "room"
    root.mkdir()
    rows = write_root(root)
    base = ["--root", str(root), "--views", str(root / "views.json")]
    assert R.main(["limits"] + base) == 0
    lim = json.loads((root / "limits.json").read_text())
    desc, geoms = R.load_descriptors(root), R.load_geoms(root)
    vals = []
    for s in R.SEED_NOISE_SEEDS:                                             # by hand: the headline RVV of leave4 alone, per seed
        vt = R.view_table(rows, desc, "stock", seed=s, folds=[R.SEED_NOISE_FOLD])
        c = vt["counted"]
        ok = R.passes(vt["psnr_colour"][c], vt["lpips_colour"][c], lim["colour"], R.HEADLINE_TIER_DB)
        rows_c = R.monotone(R.reliability_table(vt["kappa"][c], ok, vt["block"][c]))
        vals.append(R.rvv(rows_c, {R.SEED_NOISE_FOLD: geoms[R.SEED_NOISE_FOLD]}, R.HEADLINE_P)["rvv_units3"])
    assert len(set(vals)) == 3
    sn = R.seed_noise(rows, desc, geoms, lim["colour"], ["cand", "stock"])
    assert sn["value"] == pytest.approx(float(np.std(vals, ddof=1))) and sn["by_arm"]["cand"] is None
    args = base + ["--cand", "cand", "--base", "stock", "--n-boot", "50", "--primary-verdict", "BETTER", "--sheet-agrees", "yes"]
    with pytest.raises(SystemExit):
        R.main(["compare"] + args + ["--seed-noise", "0.0"])                  # no typed floor: the option is gone
    capsys.readouterr()
    (root / "views.json").write_text(json.dumps([r for r in rows if r.get("seed", 0) != 2]))
    assert R.main(["compare"] + args) == 0                                   # a seed missing: the floor is not measured, the rule fails
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["label"] == "RVV NOT LARGER" and out["failed"] == ["gain_over_2x_seed_noise"] and out["seed_noise"] is None


def test_view_table_counts_from_the_descriptors_not_the_rows(tmp_path):
    root = tmp_path / "room"
    root.mkdir()
    rows = write_root(root)
    desc = R.load_descriptors(root)
    vt = R.view_table(rows, desc, "stock")
    assert vt["counted"].all() and len(vt["kappa"]) == 720                    # seed 0 only: seed 1 / 2 rows are not more views
    assert len(R.view_table(rows, desc, "stock", seed=1, folds=["leave4"])["kappa"]) == 360
    s0 = lambda r: r["arm"] == "stock" and int(r.get("seed", 0)) == 0
    fk = {(r["fold"], r["view"]) for r in rows if s0(r) and r["psnr_colour"] < 25}   # the views a refusing method would drop
    keep = [r for r in rows if not (s0(r) and (r["fold"], r["view"]) in fk)]
    with pytest.raises(ValueError):
        R.view_table(keep, desc, "stock")                                     # refuser: a missing row never leaves the denominator
    shy = [dict(r, n_observed=400, observed_share=0.4) if s0(r) and (r["fold"], r["view"]) in fk else r for r in rows]
    with pytest.raises(ValueError):
        R.view_table(shy, desc, "stock")                                      # under-reporting observed pixels does not uncount a view
    low = set(sorted(desc)[:20])                                              # the DESCRIPTOR says under half observed: not counted
    desc_low = {k: (dict(d, cover=0.4) if k in low else d) for k, d in desc.items()}
    rows_low = [dict(r, n_observed=400, observed_share=0.4) if (r["fold"], r["view"]) in low else r for r in rows]
    a, b = R.view_table(rows_low, desc_low, "stock"), R.view_table(rows_low, desc_low, "cand")
    assert int(a["counted"].sum()) == 700 and (a["counted"] == b["counted"]).all()          # the same views count for every arm
    gone = [r for r in rows_low if (r["fold"], r["view"]) not in low]
    assert int(R.view_table(gone, desc_low, "stock")["counted"].sum()) == 700               # uncounted views need no row
    st = [r for r in rows if s0(r)]
    with pytest.raises(ValueError):
        R.view_table(rows + [st[0]], desc, "stock")                           # two rows for one view
    with pytest.raises(ValueError):
        R.view_table([dict(r, view_type="off") if r is st[0] else r for r in rows], desc, "stock")
    bad = [dict(r, psnr_colour=float("nan")) if r is st[0] else r for r in rows]
    with pytest.raises(ValueError):
        R.arm_report(R.view_table(bad, desc, "stock"), {"q10_psnr": 30.0, "l90_lpips": 0.2}, None, n_boot=10)
    with pytest.raises(KeyError):
        R.view_table(rows + [score_row("stock", "leave4", "nowhere.jpg", "on", 30.0, 0.1)], desc, "stock")
    prereg = tmp_path / "PREREG.md"
    prereg.write_text("frozen text")
    base = ["--root", str(root), "--views", str(root / "views.json")]
    assert R.main(["limits"] + base) == 0
    (root / "views.json").write_text(json.dumps(keep))
    assert R.main(["table"] + base + ["--n-boot", "20", "--prereg", str(prereg)]) == 2      # refused, never a higher RVV


def test_markdown_withholds_the_number_unless_gate_and_validation_hold(tmp_path):
    import copy
    root = tmp_path / "room"
    root.mkdir()
    write_root(root)
    prereg = tmp_path / "PREREG.md"
    prereg.write_text("frozen text")
    base = ["--root", str(root), "--views", str(root / "views.json")]
    assert R.main(["limits"] + base) == 0 and R.main(["table"] + base + ["--n-boot", "50", "--prereg", str(prereg)]) == 0
    rep = json.loads((root / "rvv.json").read_text())
    sec = lambda md, arm, nxt: md[md.index(f"## Arm `{arm}`"):(md.index(f"## Arm `{nxt}`") if nxt else None)]
    gate = copy.deepcopy(rep)
    gate["census"]["gate_ok"] = False
    md = R._markdown(gate)
    assert md.count("not reported (census gate failed)") == 2 and "units³" not in md and "| RVV grid |" not in md
    assert "| bin |" in md                                                     # the pass table is still shown
    nv = copy.deepcopy(rep)
    nv["arms"]["stock"]["colour"]["validation"].update(status="not validated", failing=["motion:back"],
                                                       fallback={"kappa_star": {"forward": 0.05, "side": 0.05, "back": 0.01}})
    nv["arms"]["cand"]["colour"]["validation"].update(status="no claim", precision=None, n_pred=0)
    md = R._markdown(nv)
    s = sec(md, "stock", None)
    assert "RVV (not validated)" in s and "**" not in s.split("\n")[2]
    assert s.index("| bin |") < s.index("Fallback") < s.index("| RVV grid |")  # the pass table leads, then the fallback
    c = sec(md, "cand", "stock")
    assert "no claim" in c and "units³" not in c and "| RVV grid |" not in c
    gen = copy.deepcopy(rep)
    gen["arms"]["cand"]["colour"]["label"] = R.GENERATED_LABEL
    md = R._markdown(gen)
    assert f"Headline RVV ({R.GENERATED_LABEL})" in sec(md, "cand", "stock") and R.GENERATED_LABEL not in sec(md, "stock", None)
    val = rep["arms"]["stock"]["colour"]["validation"]
    assert "out-of-sample" in R._markdown(rep) and val["out_of_sample"]["n"] == 360


def test_prereg_discloses_the_coverage_limit_and_what_was_seen():
    from pathlib import Path
    txt = (Path(__file__).resolve().parents[1] / "docs" / "RVV_PREREG.md").read_text()
    assert "**Status: FROZEN at commit <filled by the orchestrator>" in txt and "--seed-noise" not in txt
    for s in ("40 list frames", "0.74", "27.0 / 21.4 / 19.6 / 16.5", "20.45", "0.012", "out-of-sample", "SHARE_TOL"):
        assert s in txt, s


def test_near_station_share_counts_only_volume_near_passing_stations():
    g = fake_geom()
    assert R.near_station_share(g, 0.4, g["pos"]) == 1.0 and R.near_station_share(g, 0.4, np.zeros((0, 3))) == 0.0
    assert R.near_station_share(g, 0.0, g["pos"]) is None                                   # nothing counted: no share
    counted = g["ph_kappa"][:, 0] <= 0.4
    want = float((np.linalg.norm(g["pos"][counted], axis=1) <= 0.5).mean())
    assert abs(R.near_station_share(g, 0.4, [[0.0, 0.0, 0.0]], radius=0.5) - want) < 1e-12
    two = [fake_geom(), fake_geom(seed=1)]
    assert R.near_station_share(two, 0.4, np.concatenate([two[0]["pos"], two[1]["pos"]])) == 1.0


# ---------------- the interface to holdout: its views.json, as `holdout score` writes it ----------------
DEPTH_SRC = {"kind": "splat", "label": "oracle-style splat depth (nulls.SplatDepth)", "run": "all3", "ckpt_sha256": "ab" * 32,
             "alpha_min": 0.5}


def holdout_file(path, fold, rows, arms_meta, depth=DEPTH_SRC):
    """A views file in holdout's shape: provenance + meta (arms = load_splat_arm's info) + row_keys + rows."""
    from afterframe.eval import holdout as Hd
    out = []
    for r in rows:
        r = {k: v for k, v in r.items() if k != "seed"}                       # holdout rows carry no seed
        r.setdefault("ssim_raw", 0.8)
        r.setdefault("whole_psnr_raw", r["psnr_raw"] - 2.0)
        r.setdefault("colour_gain_db", r["psnr_colour"] - r["psnr_raw"])
        r.setdefault("trained_on_view", False)
        r.setdefault("block", "s0_b000")                                       # holdout's own block id: rvv recomputes its own
        assert set(Hd.ROW_KEYS) <= set(r)
        out.append(r)
    doc = {"set": "DEV", "evaluator": "test", "scene": "/x", "list_sha256": {}, "reference_depth": depth,
           "meta": {"fold": fold, "lean": True, "nudge": False, "nudge_every": 0, "n_views": len(out), "n_views_fold": len(out),
                    "methods": sorted({r["arm"] for r in out}), "arms": arms_meta, "psnr_cap_db": 60.0, "image_size": [537, 957]},
           "row_keys": list(Hd.ROW_KEYS), "row_doc": {}, "rows": out}
    path.write_text(json.dumps(doc))
    return path


def arm_info(seed, **kw):
    return dict({"seed": seed, "oracle": False, "leaky": False, "trained_on_test_views": 0, "trained_outside_train_list": 0,
                 "run": "x", "ckpt_sha256": "0" * 64}, **kw)


def test_holdout_views_go_through_limits_and_table(tmp_path, capsys):
    root = tmp_path / "room"
    root.mkdir()
    rows = write_root(root)                                                    # bare list (E2's format) = the reference answer
    prereg = tmp_path / "PREREG.md"
    prereg.write_text("frozen text")
    bare = ["--root", str(root), "--views", str(root / "views.json")]
    assert R.main(["limits"] + bare) == 0 and R.main(["table"] + bare + ["--n-boot", "60", "--prereg", str(prereg)]) == 0
    ref = json.loads((root / "rvv.json").read_text())
    (root / "limits.json").unlink()
    for f in ("leave2", "leave4"):                                             # census record of the depth source, as `census` writes
        (root / "geometry" / f / "census.json").write_text(json.dumps({"reference_depth": DEPTH_SRC, "fold": f}))
    s0 = [r for r in rows if int(r.get("seed", 0)) == 0]
    floor = [dict(r, arm="floor", psnr_colour=10.0, psnr_raw=9.0, lpips_colour=0.7, lpips_raw=0.71) for r in s0 if r["arm"] == "stock"]
    oracle = [dict(r, arm="oracle", psnr_colour=40.0, trained_on_view=True) for r in s0 if r["arm"] == "stock"]
    files = []
    for f in ("leave2", "leave4"):
        fr = [r for r in s0 + floor + oracle if r["fold"] == f]
        files.append(holdout_file(root / f"views_{f}.json", f, fr, {"stock": arm_info(0), "cand": arm_info(0),
                                                                      "oracle": arm_info(0, oracle=True, trained_on_test_views=398)}))
    seeds = [dict(r, arm="stock" if r["seed"] == 1 else "stock@s2") for r in rows if int(r.get("seed", 0)) > 0]
    seeds += [r for r in floor if r["fold"] == "leave4"]                       # the nulls again: identical rows collapse
    files.append(holdout_file(root / "views_leave4_seeds.json", "leave4", seeds, {"stock": arm_info(1), "stock@s2": arm_info(2)}))
    views = ",".join(str(p) for p in files)
    hv = ["--root", str(root), "--views", views]
    loaded, info, fl = R.load_rows(views)
    assert len(loaded) == len(rows) + 2 * len(floor) and fl[-1]["identical_duplicates"] == len(floor) // 2
    assert {r["seed"] for r in loaded if r["arm"] == "stock"} == {0, 1, 2} and all("@" not in r["arm"] for r in loaded)
    assert R.control_reason(info["stock"]) is None and "declared oracle" in R.control_reason(info["oracle"])
    assert R.main(["limits"] + hv + ["--arm", "oracle"]) == 2                  # a control never sets the limits
    assert not (root / "limits.json").exists()
    assert R.main(["limits"] + hv) == 0
    assert json.loads((root / "limits.json").read_text()) == ref["limits"]    # same rows, same frozen limits
    assert R.main(["table"] + hv + ["--n-boot", "60", "--prereg", str(prereg)]) == 0
    rep = json.loads((root / "rvv.json").read_text())
    assert set(rep["arms"]) == {"stock", "cand", "floor"} and set(rep["controls"]) == {"oracle"} and rep["excluded"] == {}
    for arm in ("stock", "cand"):                                              # holdout's shape changes no number
        assert rep["arms"][arm]["colour"]["grid"] == ref["arms"][arm]["colour"]["grid"]
    assert rep["seed_noise"]["value"] == pytest.approx(ref["seed_noise"]["value"]) and "oracle" not in rep["seed_noise"]["by_arm"]
    assert "trained_on_view" in rep["controls"]["oracle"]["reason"] and "colour" in rep["controls"]["oracle"]
    assert rep["reference_depth"] == {"leave2": DEPTH_SRC, "leave4": DEPTH_SRC}
    md = (root / "rvv.md").read_text()
    sec = md[md.index("## Control `oracle`"):]
    assert R.CONTROL_LABEL in sec and "**" not in sec.split("## Excluded")[0].split("Every RVV above")[0]
    args = ["--n-boot", "40", "--primary-verdict", "BETTER", "--sheet-agrees", "yes"]
    assert R.main(["compare"] + hv + ["--cand", "oracle", "--base", "stock"] + args) == 2       # a control is never compared
    assert R.main(["compare"] + hv + ["--cand", "cand", "--base", "stock"] + args) == 0
    capsys.readouterr()
    # a model that trained on one of its views, undeclared, is a control too; so is a file arm of unknown training
    sneaky = [dict(r, arm="sneaky", trained_on_view=(i == 0)) for i, r in enumerate(r for r in s0 if r["arm"] == "cand")]
    unknown = [dict(r, arm="difix", trained_on_view=None) for r in s0 if r["arm"] == "cand"]
    half = [dict(r, arm="half") for r in s0 if r["arm"] == "cand" and r["fold"] == "leave4"]
    extra = [holdout_file(root / f"x_{f}.json", f, [r for r in sneaky + unknown + half if r["fold"] == f],
                          {"sneaky": arm_info(0), "half": arm_info(0)}) for f in ("leave2", "leave4")]
    hv2 = ["--root", str(root), "--views", ",".join(str(p) for p in files + extra)]
    assert R.main(["table"] + hv2 + ["--n-boot", "40", "--prereg", str(prereg)]) == 0
    rep = json.loads((root / "rvv.json").read_text())
    assert set(rep["controls"]) == {"oracle", "sneaky", "difix"} and "unknown" in rep["controls"]["difix"]["reason"]
    assert set(rep["excluded"]) == {"half"} and "leave2" in rep["excluded"]["half"]   # one fold missing: excluded, not a refusal
    assert R.main(["compare"] + hv2 + ["--cand", "sneaky", "--base", "stock"] + args) == 2
    # refusals: a duplicate that differs, a seed suffix against the run's seed, masks from another depth than the descriptors
    bad = holdout_file(root / "bad.json", "leave4", [dict(s0[-1], psnr_colour=s0[-1]["psnr_colour"] + 1)], {})
    assert R.main(["table"] + ["--root", str(root), "--views", f"{views},{bad}", "--n-boot", "20", "--prereg", str(prereg)]) == 2
    with pytest.raises(ValueError):
        R.load_rows([holdout_file(root / "sfx.json", "leave4", [dict(s0[-1], arm="stock@s1")], {"stock@s1": arm_info(2)})])
    other = dict(DEPTH_SRC, ckpt_sha256="cd" * 32)
    odd = [holdout_file(root / f"o_{f}.json", f, [r for r in s0 if r["fold"] == f], {}, depth=other) for f in ("leave2", "leave4")]
    assert R.main(["table"] + ["--root", str(root), "--views", ",".join(map(str, odd)), "--n-boot", "20", "--prereg", str(prereg)]) == 2
    assert "one reference geometry" in capsys.readouterr().err


def test_census_out_folder_must_be_the_fold(tmp_path):
    with pytest.raises(SystemExit, match="fold name"):                        # refused before any scene is opened
        R.main(["census", "--scene", str(tmp_path), "--depth", str(tmp_path), "--frames", str(tmp_path / "f.json"),
                "--fold", "leave4", "--out", str(tmp_path / "geometry" / "leave2")])
    assert R.depth_source(tmp_path) == {"kind": "unknown", "folder": str(tmp_path)}
    (tmp_path / "meta.json").write_text(json.dumps({"reference_depth": DEPTH_SRC}))
    assert R.depth_source(tmp_path) == DEPTH_SRC


def test_capture_effort_ratios_follow_the_census_gate_and_validation(tmp_path):
    import copy
    root = tmp_path / "room"
    root.mkdir()
    write_root(root)
    prereg = tmp_path / "PREREG.md"
    prereg.write_text("frozen text")
    base = ["--root", str(root), "--views", str(root / "views.json")]
    assert R.main(["limits"] + base) == 0 and R.main(["table"] + base + ["--n-boot", "50", "--prereg", str(prereg)]) == 0
    rep = json.loads((root / "rvv.json").read_text())
    assert rep["block_s"] == R.BLOCK_S and rep["block_sensitivity_s"] == list(R.BLOCK_SENS_S)
    ce = {"clips": [1, 2, 3], "seconds": 60.0, "photos": 300, "path_len": 10.0, "path_len_depths": 3.0,
          "rvv_per_minute": 1.25, "rvv_per_100_photos": 0.4}
    rep["capture_effort"] = {"leaveX": {"stock": dict(ce), "cand": dict(ce)}}
    gate = copy.deepcopy(rep)
    gate["census"]["gate_ok"] = False
    md = R._markdown(gate)
    cap = md[md.index("## Capture effort"):]
    assert "rvv_per_minute" not in md and "rvv_per_100_photos" not in md and "not reported (census gate failed)" in cap
    assert '"photos": 300' in cap                                              # what is not an RVV number stays
    nc = copy.deepcopy(rep)
    nc["arms"]["stock"][R.HEADLINE_VARIANT]["validation"]["status"] = "validated"
    nc["arms"]["cand"][R.HEADLINE_VARIANT]["validation"].update(status="no claim", precision=None, n_pred=0)
    shown = json.loads(R._capture_markdown(nc, True)[3])
    assert shown["leaveX"]["stock"]["rvv_per_minute"] == 1.25 and shown["leaveX"]["cand"]["rvv_ratios"] == "no claim"
    assert "rvv_per_minute" not in shown["leaveX"]["cand"]
