import numpy as np
import pytest

from afterframe.poses import sfm


def _w2c(R, c):
    m = np.eye(4); m[:3, :3] = R; m[:3, 3] = -R @ c
    return m


def _rotz(deg):
    a = np.radians(deg); c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def _cams(seed=0, n=20):
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        c = rng.normal(size=3)
        q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
        if np.linalg.det(q) < 0: q[:, 0] *= -1
        out.append(_w2c(q, c))
    return np.stack(out)


def _apply_sim(w2c, s, R, t):
    """Express cameras in a world X' = s R X + t."""
    out = []
    for w in w2c:
        c = -w[:3, :3].T @ w[:3, 3]
        Rc2w = w[:3, :3].T
        out.append(_w2c((R @ Rc2w).T, s * R @ c + t))
    return np.stack(out)


def test_similarity_recovered():
    ref = _cams()
    R = _rotz(37.0); t = np.array([1, -2, 3.0])
    est = _apply_sim(ref, 0.3, R, t)   # est lives in a scaled/moved/rotated world
    r = sfm.compare_cameras(est, ref)
    assert r["center_err_max_frac_extent"] < 1e-9 and r["rot_err_max_deg"] < 1e-5
    assert abs(r["scale"] - 1 / 0.3) < 1e-9 and abs(r["det_R"] - 1) < 1e-9


def test_pure_1deg_rotation():
    ref = _cams()
    est = []
    for w in ref:
        c = -w[:3, :3].T @ w[:3, 3]
        est.append(_w2c(w[:3, :3] @ _rotz(1.0).T, c))  # same centre, c2w rotated by 1 deg
    r = sfm.compare_cameras(np.stack(est), ref)
    assert r["center_err_max_frac_extent"] < 1e-9
    assert abs(r["rot_err_median_deg"] - 1.0) < 1e-6


def test_guard(tmp_path):
    d = tmp_path / "images"; d.mkdir()
    for n in "ab":
        (d / f"{n}.jpg").write_bytes(b"x")
    sfm._guard_images(d, ["a.jpg", "b.jpg"])
    (d / "stray.jpg").write_bytes(b"x")
    with pytest.raises(ValueError, match="stray"):
        sfm._guard_images(d, ["a.jpg", "b.jpg"])
    (d / "stray.jpg").unlink()
    with pytest.raises(ValueError, match="missing"):
        sfm._guard_images(d, ["a.jpg", "b.jpg", "c.jpg"])
    with pytest.raises(ValueError, match="400"):
        sfm._guard_images(d, [f"{i}.jpg" for i in range(401)])
    with pytest.raises(ValueError, match="400"):
        sfm.run_sfm(tmp_path, [f"{i}.jpg" for i in range(401)], tmp_path / "w")
