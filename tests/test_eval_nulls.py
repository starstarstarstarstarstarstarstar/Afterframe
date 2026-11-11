"""Nulls on a synthetic textured plane (CPU): N1 at a shifted pose reproduces the plane where valid; N0 does not."""
import numpy as np
import torch

from afterframe.eval import metrics as M
from afterframe.eval.nulls import FloorNull, NearestFrame, Reprojected, nearest_order

W, H, PLANE_Z = 128, 96, 5.0
K = np.array([[100.0, 0, W / 2], [0, 100.0, H / 2], [0, 0, 1]])


def w2c_at(x, ang=0.0):
    c2w = np.eye(4)
    c2w[:3, 3] = [x, 0, 0]
    ca, sa = np.cos(ang), np.sin(ang)
    c2w[:3, :3] = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]])
    return np.linalg.inv(c2w)


def tex(x, y):
    return 0.5 + 0.25 * torch.sin(0.9 * x + 0.5 * y) + 0.2 * torch.cos(0.5 * x - 0.8 * y)


def _rays(w2c):
    v, u = torch.meshgrid(torch.arange(H) + 0.5, torch.arange(W) + 0.5, indexing="ij")
    d = torch.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], torch.ones_like(u)], -1).double()
    c2w = torch.from_numpy(np.linalg.inv(w2c))
    dw = d @ c2w[:3, :3].T
    o = c2w[:3, 3]
    t = (PLANE_Z - o[2]) / dw[..., 2]
    return o + t[..., None] * dw, t


def photo(w2c):
    p, _ = _rays(w2c)
    g = tex(p[..., 0], p[..., 1]).float()
    return torch.stack([g, g * 0.8, 1 - g], -1)


class PlaneDepth:
    def depth(self, K_, w2c, W_, H_):
        _, t = _rays(np.asarray(w2c, dtype=np.float64))
        return t.float()          # direction has unit z in camera frame, so t = z-depth


TRAIN_X = [-0.6, 0.0, 0.6, 1.2]


def make(null_cls, **kw):
    c2w = np.stack([np.linalg.inv(w2c_at(x)) for x in TRAIN_X])
    names = [f"f{i}" for i in range(len(TRAIN_X))]
    ph = {n: photo(w2c_at(x)) for n, x in zip(names, TRAIN_X)}
    return null_cls(names, c2w, np.stack([K] * len(names)), lambda n: ph[n], **kw), ph


def test_n1_reproduces_plane_where_valid_and_n0_does_not():
    test_w2c = w2c_at(0.2)
    gt = photo(test_w2c)
    n1, _ = make(Reprojected, depth_source=PlaneDepth(), train_mean_rgb=[0.5, 0.5, 0.5], n_frames=1, extent=1.0)
    out = n1.render(K, test_w2c, W, H)
    v = out["claimed"]
    assert v.float().mean() > 0.6, "most pixels should re-project into the neighbouring frame"
    psnr, n = M.masked_psnr(out["rgb"], gt, v)
    assert psnr > 35, psnr
    n0, _ = make(NearestFrame, extent=1.0)
    o0 = n0.render(K, test_w2c, W, H)
    p0 = M.masked_psnr(o0["rgb"], gt, v)[0]
    assert p0 < 33 and psnr > p0 + 8, (p0, psnr)   # same pixels: N0 is a shifted picture, N1 a re-projection


def test_n1_rejects_wrong_depth_and_x4_covers_more():
    test_w2c = w2c_at(0.2)

    n1, _ = make(Reprojected, depth_source=PlaneDepth(), train_mean_rgb=[0.5] * 3, n_frames=1, extent=1.0)
    n4, _ = make(Reprojected, depth_source=PlaneDepth(), train_mean_rgb=[0.5] * 3, n_frames=4, extent=1.0)
    a, b = n1.render(K, test_w2c, W, H)["claimed"], n4.render(K, test_w2c, W, H)["claimed"]
    assert (a & ~b).sum() == 0 and b.sum() > a.sum()

    class Off(PlaneDepth):          # test-pose depth 10% too far: the source frame's depth disagrees -> nothing valid
        def depth(self, K_, w2c, W_, H_):
            d = super().depth(K_, w2c, W_, H_)
            return d * 1.10 if abs(np.linalg.inv(w2c)[0, 3] - 0.2) < 1e-9 else d

    n1o, _ = make(Reprojected, depth_source=Off(), train_mean_rgb=[0.5] * 3, n_frames=1, extent=1.0)
    assert n1o.render(K, test_w2c, W, H)["claimed"].float().mean() < 0.02


def test_nearest_formula_and_floor():
    c2w = np.stack([np.linalg.inv(w2c_at(x)) for x in TRAIN_X])
    order, score = nearest_order(c2w, w2c_at(0.5), extent=1.0)
    assert order[0] in (1, 2) and abs(score[1] - 60 * 0.5) < 1e-6
    # same distance but turned 30 deg: the axis angle adds 30
    _, s2 = nearest_order(c2w, w2c_at(0.0, np.radians(30)), extent=1.0)
    assert abs(s2[1] - 30.0) < 1e-6
    fl = FloorNull(["a"], c2w[:1], [0.2, 0.4, 0.6]).render(K, w2c_at(0), W, H)
    assert torch.allclose(fl["rgb"][3, 5], torch.tensor([0.2, 0.4, 0.6]))
