"""Known answers for afterframe.eval.geometry (step 54). Expected values were written in the brief before any run."""
import builtins

import numpy as np
import pytest

from afterframe.eval import geometry as G
from afterframe.eval.align import align_cameras

TAUS = (0.01, 0.02, 0.05)


def sheet(n=200, step=0.005, origin=(0.0, 0.0, 0.0)):
    """n x n grid on z = 0, points at cell centres ((i + 0.5) * step) so no point sits on a cell boundary."""
    g = (np.arange(n) + 0.5) * step
    X, Y = np.meshgrid(g, g, indexing="ij")
    return np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1) + np.asarray(origin)


def f_at(m, l, tau):
    return G.scores(m, l, (tau,))[f"{tau:g}"]


def test_K1_self():
    s = sheet(60)
    r = G.scores(s, s, TAUS)
    for t in TAUS:
        v = r[f"{t:g}"]
        assert v["accuracy"] == 1.0 and v["completeness"] == 1.0 and v["f"] == 1.0


def test_K2_sheet_moved():
    s = sheet()
    up = s + np.array([0, 0, 0.015])
    r = G.scores(up, s, TAUS)
    assert r["0.01"]["f"] == 0.0 and r["0.02"]["f"] == 1.0 and r["0.05"]["f"] == 1.0
    # in-plane 1.5 cm: a strip 3 cells wide hangs over each side; its outermost column (1.5 cm from the other sheet) is the
    # only part farther than 1 cm: 1 column of 200 in accuracy and 1 in completeness -> 0.995 at 1 cm, 1.000 at 2 and 5 cm.
    side = s + np.array([0.015, 0, 0])
    r = G.scores(side, s, TAUS)
    assert r["0.01"]["accuracy"] == pytest.approx(0.995, abs=1e-9)
    assert r["0.01"]["completeness"] == pytest.approx(0.995, abs=1e-9)
    assert r["0.01"]["f"] == pytest.approx(0.995, abs=1e-9)
    assert r["0.02"]["f"] == 1.0 and r["0.05"]["f"] == 1.0


def test_K3_half_sheet():
    s = sheet()
    half = s[s[:, 0] < 0.5]
    # completeness is "the share of laser points within tau of the method": the half sheet reaches tau past its edge, so
    # completeness = 0.5 + tau / 1 m (0.51, 0.52, 0.55 at 1, 2, 5 cm); it is 0.500 where tau is below one cell.
    r = f_at(half, s, 0.002)
    assert r["accuracy"] == 1.0 and r["completeness"] == pytest.approx(0.5, abs=1e-9)
    assert r["f"] == pytest.approx(2 / 3, abs=1e-6)
    for tau in TAUS:
        v = f_at(half, s, tau)
        assert v["accuracy"] == 1.0 and v["completeness"] == pytest.approx(0.5 + tau, abs=0.0051)


def test_K4_thinning_counts():
    s = sheet()
    left = s[s[:, 0] < 0.5]
    laser = np.concatenate([s] + [left] * 9)            # the left half is there 10 times
    plain = f_at(left, s, 0.01)["completeness"]
    thinned = f_at(left, laser, 0.01)["completeness"]
    raw = G.scores(left, laser, (0.01,), do_thin=False)["0.01"]["completeness"]
    assert thinned == pytest.approx(plain, abs=1e-9)
    assert abs(raw - plain) > 0.2                       # about 0.91 against 0.51: thinning does something


def test_thin_is_the_cell_mean_and_order_free():
    rng = np.random.default_rng(0)
    p = rng.uniform(-0.3, 0.3, (5000, 3))
    t1, t2 = G.thin(p), G.thin(p[::-1])
    key = lambda a: a[np.lexsort(a.T)]
    assert np.allclose(key(t1), key(t2), atol=1e-12)
    cell = np.floor(p / 0.005).astype(int)
    c0 = tuple(cell[0])
    sel = (cell == c0).all(1)
    mean = p[sel].mean(0)
    assert np.isclose(t1, mean, atol=1e-12).all(1).any()
    assert len(t1) == len({tuple(c) for c in cell})
    assert G.thin(np.zeros((0, 3))).shape == (0, 3)


# ---------------------------------------------------------------- a made-up scene: a sheet seen by 12 cameras
W_, H_, F_ = 320, 240, 300.0
EXT = 1.0


def _rot(rx, ry):
    cx, sx, cy, sy = np.cos(rx), np.sin(rx), np.cos(ry), np.sin(ry)
    Rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    return Ry @ Rx


def make_scene(n=12, seed=3):
    rng = np.random.default_rng(seed)
    down = np.array([[1, 0, 0], [0, -1, 0], [0, 0, -1.0]])
    c2w = []
    for i in range(n):
        T = np.eye(4)
        T[:3, :3] = _rot(rng.uniform(-.08, .08), rng.uniform(-.08, .08)) @ down
        T[:3, 3] = [rng.uniform(-.5, .5), rng.uniform(-.5, .5), rng.uniform(1.4, 1.6)]
        c2w.append(T)
    K = np.array([[F_, 0, W_ / 2], [0, F_, H_ / 2], [0, 0, 1.0]])
    return np.stack(c2w), K


def plane_depth(c2w, K):
    """z-depth of the plane z = 0 inside [-EXT, EXT]^2, NaN elsewhere."""
    jj, ii = np.meshgrid(np.arange(W_), np.arange(H_))
    d = np.stack([(jj + 0.5 - K[0, 2]) / K[0, 0], (ii + 0.5 - K[1, 2]) / K[1, 1], np.ones_like(jj, float)], -1) @ c2w[:3, :3].T
    t = -c2w[2, 3] / d[..., 2]
    hit = c2w[:3, 3] + d * t[..., None]
    ok = (t > 0) & (np.abs(hit[..., 0]) <= EXT) & (np.abs(hit[..., 1]) <= EXT)
    return np.where(ok, t, np.nan).astype(np.float32)


def similarity(s=1.7, ang=0.6):
    R = np.array([[np.cos(ang), -np.sin(ang), 0], [np.sin(ang), np.cos(ang), 0], [0, 0, 1.0]]) @ _rot(0.2, -0.3)
    return s, R, np.array([3.0, -2.0, 0.7])


def test_K5_alignment_wiring():
    ref_c2w, K = make_scene()
    s, R, t = similarity()
    m_c2w = np.stack([np.block([[R @ T[:3, :3], (s * R @ T[:3, 3] + t)[:, None]], [np.zeros((1, 3)), np.ones((1, 1))]]) for T in ref_c2w])
    laser = [plane_depth(T, K) for T in ref_c2w]
    mdepth = [d * s for d in laser]                       # the method's frame is scaled by s: its depths are s times longer
    alpha = [np.ones_like(d) for d in laser]
    sim = align_cameras(m_c2w, ref_c2w)
    assert abs(sim.s - s) < 1e-6
    w2cs = [np.linalg.inv(T) for T in ref_c2w]
    Ks = [K] * len(ref_c2w)
    scan = sheet(400, origin=(-EXT, -EXT, 0))
    seen, c = G.laser_seen_by_two(scan, Ks, w2cs, laser)
    assert 0.5 * len(scan) < len(seen) < len(scan)
    pts, cnt = G.method_cloud(mdepth, alpha, laser, Ks, m_c2w, sim)
    assert cnt["opaque"] > 0 and cnt["with_laser"] > 0 and cnt["median_pixel_footprint_mm"] < 6
    r = G.scores(pts, seen, TAUS, laser_for_accuracy=scan)
    assert r["0.01"]["accuracy"] > 0.999 and r["0.01"]["completeness"] > 0.999 and r["0.01"]["f"] > 0.999
    # now the geometry moves 2 cm (reference units) along the sheet's normal, relative to its OWN cameras
    shift = s * R @ np.array([0, 0, 0.02])
    pts2, _ = G.method_cloud(mdepth, alpha, laser, Ks, m_c2w, sim, geometry_shift=shift)
    r2 = G.scores(pts2, seen, TAUS, laser_for_accuracy=scan)
    assert r2["0.01"]["f"] == 0.0
    assert r2["0.05"]["f"] > 0.99                         # still inside 5 cm: only the 1 cm line moved


def test_K6_path_residual():
    ref_c2w, _ = make_scene(12, seed=5)
    r0 = G.path_residual(ref_c2w, ref_c2w)
    assert r0["rms_cm"] < 1e-6 and r0["largest_cm"] < 1e-6 and r0["median_rotation_deg"] < 1e-6
    steps = np.linalg.norm(np.diff(ref_c2w[:, :3, 3], axis=0), axis=1).sum()
    assert r0["path_length_m"] == pytest.approx(steps)
    bad = ref_c2w.copy()
    bad[4, :3, 3] += np.array([0.10, 0, 0])
    r = G.path_residual(bad, ref_c2w)
    # the fit drops its worst 10 % and refits, so the moved camera keeps all of its 10 cm: largest 10.00 cm, RMS = 10 / sqrt(12) = 2.89 cm
    assert r["largest_cm"] == pytest.approx(10.0, abs=0.05)
    assert r["rms_cm"] == pytest.approx(10 / np.sqrt(12), abs=0.05)
    assert r["median_rotation_deg"] < 0.01


def test_K7_opacity_rule():
    d = np.full((1, 3), 2.0, np.float32)
    a = np.array([[0.49, 0.50, 0.51]], np.float32)
    assert G.opaque_mask(d, a).tolist() == [[False, True, True]]
    L = np.full((1, 3), 2.0, np.float32)
    K = np.array([[10.0, 0, 1.5], [0, 10.0, 0.5], [0, 0, 1]])
    pts, cnt = G.method_cloud([d], [a], [L], [K], [np.eye(4)], None)
    assert cnt["opaque"] == 2 and cnt["with_laser"] == 2 and len(pts) == 2
    L2 = L.copy()
    L2[0, 1] = np.nan                                     # a pixel the laser has no answer for is not scored
    pts, cnt = G.method_cloud([d], [a], [L2], [K], [np.eye(4)], None)
    assert cnt["with_laser"] == 1 and len(pts) == 1


def test_empty_method_says_no_points():
    r = G.scores(np.zeros((0, 3)), sheet(20), TAUS)
    assert r["0.01"]["accuracy"] is None and r["0.01"]["f"] == 0.0 and r["0.01"]["note"] == "no points"


def test_K8_refusals(monkeypatch, capsys):
    from afterframe.ingest import registry
    pool_name = sorted(n for _, n in registry.POOL)[0]
    opened = []
    real_open = builtins.open
    monkeypatch.setattr(builtins, "open", lambda *a, **k: (opened.append(a[:1]), real_open(*a, **k))[1])
    for name in ("delivery_area", pool_name):
        with pytest.raises(SystemExit) as e:
            G.main(["--scene", name, "--laser-as-method", "--out", "/nonexistent/x"])
        assert e.value.code == 2
    assert opened == []                                   # no file was opened before the refusal
    err = capsys.readouterr().err
    assert "REFUSED" in err
    # Barn's "usable" is read from runs/sfm_all/Barn/gate.json on the live disk. A checkout without runs/ (a worktree,
    # a sealed run's clean clone) has none, so both answers are pinned here and neither depends on the disk.
    monkeypatch.setattr(registry, "registration_usable", lambda name: (False, "registration not run yet"))
    with pytest.raises(SystemExit) as e:
        G.main(["--scene", "Barn", "--laser-as-method", "--out", "/nonexistent/x"])
    assert e.value.code == 2
    assert "'Barn' is not usable" in capsys.readouterr().err
    monkeypatch.setattr(registry, "registration_usable", lambda name: (True, ""))
    rc = G.main(["--scene", "Barn", "--laser-as-method", "--out", "/nonexistent/x"])
    assert rc == 0
    assert "geometry: no laser on this disk" in capsys.readouterr().out
