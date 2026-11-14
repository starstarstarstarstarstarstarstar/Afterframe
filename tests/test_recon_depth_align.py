"""afterframe.recon.depth_align: fitting a depth map to the camera solve's sparse points (CPU, known answers)."""
import numpy as np

from afterframe.recon import depth_align as D


def test_fit_recovers_a_known_scale_and_offset():
    g = np.random.default_rng(0)
    m = g.uniform(0.1, 1.0, 400)                       # the map's inverse depth at the sparse points
    s, o, ok = D.fit_inverse(m, 0.3 * m + 0.05)
    assert ok and abs(s - 0.3) < 1e-9 and abs(o - 0.05) < 1e-9
    # a few wildly wrong points do not move it (re-weighted least squares); plain matching of spreads gave 0.73 here
    y = 0.3 * m + 0.05; y[:8] += 5.0
    s2, o2, ok2 = D.fit_inverse(m, y)
    assert ok2 and abs(s2 - 0.3) < 0.01 and abs(o2 - 0.05) < 0.01
    assert D.fit_inverse(m, -0.3 * m + 1.0)[2] is False                     # a map that runs the wrong way is refused


def test_fit_refuses_too_few_points_and_flat_scenes():
    m = np.linspace(0.1, 1.0, D.MIN_POINTS)
    assert D.fit_inverse(m, 2 * m) == (0.0, 0.0, False)                      # exactly MIN_POINTS is not enough
    m = np.linspace(0.1, 1.0, 50)
    assert D.fit_inverse(m, np.full(50, 0.4))[2] is False                    # the sparse points span no depth range
    assert D.fit_inverse(np.full(50, 0.4), m)[2] is False                    # the map is flat


def test_scale_band_marks_outliers():
    scales = np.array([1.0, 1.1, 0.9, 0.1, 6.0, 1.0]); ok = np.array([True, True, True, True, True, False])
    assert D.reliable_scales(scales, ok).tolist() == [True, True, True, False, False, False]   # median 1.0: 0.1 and 6.0 are out, row 5 was not ok
    assert not D.reliable_scales(np.zeros(3), np.zeros(3, bool)).any()


def test_sample_reads_a_ramp_exactly():
    m = np.tile(np.arange(8, dtype=float), (5, 1))     # value = column index; pixel centres at +0.5
    u = np.array([0.5, 3.5, 4.0, 7.5, 100.0]); v = np.full(5, 2.5)
    assert np.allclose(D.sample(m, u, v), [0.0, 3.0, 3.5, 7.0, 7.0])


def test_fit_local_recovers_a_drift_across_the_picture_and_the_flat_arm_does_not():
    """Known answer: the true ratio tilts by 5 % across and 3 % down the picture. The field must follow it at points it never saw."""
    from afterframe.recon.depth_align import fit_local, read_field, local_field
    rng = np.random.default_rng(0); w, h = 518, 294
    true = lambda u, v: 1.0 + 0.05 * (u / w - 0.5) + 0.03 * (v / h - 0.5)
    u, v = rng.uniform(0, w, 1200), rng.uniform(0, h, 1200)
    g = fit_local(u, v, true(u, v) + rng.normal(0, 0.003, 1200), w, h)
    ut, vt = rng.uniform(20, w - 20, 500), rng.uniform(20, h - 20, 500)
    err = np.abs(read_field(g, ut, vt, w, h) - true(ut, vt))
    assert err.max() < 0.008 and np.median(err) < 0.003
    assert np.abs(1.0 - true(ut, vt)).max() > 0.025                                # control: no field leaves the drift in
    F = local_field(g, w, h)
    assert F.shape == (h, w) and np.allclose(F[100, 200], read_field(g, np.array([200.5]), np.array([100.5]), w, h)[0])


def test_fit_local_ignores_wild_points_and_does_not_invent_a_correction_where_it_has_no_points():
    from afterframe.recon.depth_align import fit_local, read_field
    rng = np.random.default_rng(1); w, h = 518, 294
    u, v = rng.uniform(0, w / 2, 800), rng.uniform(0, h, 800)                      # known points only in the left half, all 4 % off
    r = np.full(800, 1.04); r[:80] = 2.0                                           # a tenth of them wildly wrong
    g = fit_local(u, v, r, w, h)
    left = read_field(g, np.array([60.0, 120.0, 200.0]), np.array([50.0, 150.0, 250.0]), w, h)
    assert np.abs(left - 1.04).max() < 0.01
    right = read_field(g, np.array([480.0, 500.0]), np.array([60.0, 240.0]), w, h)
    assert np.all(right > 0.999) and np.all(right < 1.0401)                        # between "no correction" and its neighbours, never beyond
    assert np.array_equal(fit_local(np.zeros(0), np.zeros(0), np.zeros(0), w, h), np.ones((5, 8)))
