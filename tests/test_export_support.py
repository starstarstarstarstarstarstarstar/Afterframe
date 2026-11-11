import numpy as np
import torch

from afterframe.export.support import compute_support, pack_support, select_splats, unpack_support

W, H = 64, 48
K = np.array([[50.0, 0, 32], [0, 50.0, 24], [0, 0, 1]])


def look_at_w2c(center, target):
    """COLMAP convention camera at center looking at target, y roughly down (world up = +z)."""
    f = np.asarray(target, float) - center
    f /= np.linalg.norm(f)
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    d = np.cross(f, r)  # down
    R = np.stack([r, d, f])
    m = np.eye(4)
    m[:3, :3] = R
    m[:3, 3] = -R @ center
    return m


def nodepth(c):
    return torch.full((H, W), float("inf"))


def test_point_seen_by_3_of_5():
    p = np.array([[0.0, 0.0, 0.0]])
    # 3 cameras look at the point, 2 look away (point behind them)
    seeing = [look_at_w2c(np.array(c, float), p[0]) for c in ([5, 0, 0], [0, 5, 0], [-5, -1, 1])]
    away = [look_at_w2c(np.array(c, float), np.array(c, float) * 2) for c in ([5, 0, 0], [0, 5, 0])]
    w2c = np.stack(seeing + away)
    nv, sp = compute_support(p, w2c, np.tile(K, (5, 1, 1)), W, H, nodepth, device="cpu")
    assert nv[0] == 3 and sp[0] > 60


def test_point_outside_image_not_counted():
    p = np.array([[100.0, 0, 0]])
    w2c = look_at_w2c(np.array([0, -5.0, 0]), [0, 0, 0])[None]
    nv, _ = compute_support(p, w2c, K[None], W, H, nodepth, device="cpu")
    assert nv[0] == 0


def test_point_behind_wall_hidden():
    pts = np.array([[0.0, 3.0, 0.0], [0.0, -1.0, 0.0]])  # camera at y=-5 looks +y; wall at depth 4 (y=-1)
    w2c = look_at_w2c(np.array([0, -5.0, 0]), [0, 0, 0])[None]
    wall = lambda c: torch.full((H, W), 4.0)
    nv, _ = compute_support(pts, w2c, K[None], W, H, wall, device="cpu")
    assert nv.tolist() == [0, 1]  # behind the wall hidden, on the wall (depth 4 <= 4.2) seen


def test_two_cameras_30_degrees():
    p = np.array([[0.0, 0.0, 0.0]])
    a = np.deg2rad(30)
    cams = [np.array([5 * np.sin(t), -5 * np.cos(t), 0]) for t in (0.0, a)]
    w2c = np.stack([look_at_w2c(c, p[0]) for c in cams])
    nv, sp = compute_support(p, w2c, np.tile(K, (2, 1, 1)), W, H, nodepth, device="cpu")
    assert nv[0] == 2 and abs(sp[0] - 30.0) < 0.5


def test_single_view_zero_spread_and_pack():
    p = np.array([[0.0, 0.0, 0.0]])
    w2c = look_at_w2c(np.array([0, -5.0, 0]), p[0])[None]
    nv, sp = compute_support(p, w2c, K[None], W, H, nodepth, device="cpu")
    assert nv[0] == 1 and sp[0] == 0
    a, b = unpack_support(pack_support(np.array([1, 300, 7]), np.array([0.0, 200.0, 29.6])))
    assert a.tolist() == [1, 255, 7] and b.tolist() == [0, 180, 30]


def test_select_keeps_important():
    idx = select_splats(np.array([5.0, -5.0, 5.0]), np.array([[-5.0] * 3, [0.0] * 3, [0.0] * 3]), 1)
    assert idx.tolist() == [2]
