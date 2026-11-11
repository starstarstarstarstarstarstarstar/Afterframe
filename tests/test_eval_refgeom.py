import math

import torch

from afterframe.eval.refgeom import observed_and_novelty

H, W, F = 40, 60, 50.0
K = torch.tensor([[F, 0, W / 2], [0, F, H / 2], [0, 0, 1.0]])
Z = 5.0


def cam(x, y=0.0, z=0.0):
    T = torch.eye(4)
    T[:3, 3] = -torch.tensor([x, y, z])      # identity rotation, camera centre (x,y,z)
    return T


def plane(dz=1.0):
    return torch.full((H, W), Z * dz)


def run(test_x, train_xs, depths=None, tol=0.01):
    depths = depths or [plane() for _ in train_xs]
    return observed_and_novelty(K, cam(test_x), plane(), [K] * len(train_xs), [cam(x) for x in train_xs],
                                depths, tol=tol, device="cpu")


def centre(r):
    return r.novelty_deg[H // 2, W // 2].item()


def test_plane_novelty_analytic():
    r = run(0.0, [1.0, -2.0])
    j, i = W // 2, H // 2
    X = torch.tensor([(j + 0.5 - W / 2) / F * Z, (i + 0.5 - H / 2) / F * Z, Z])
    def ang(cx):
        u, v = -X, torch.tensor([cx, 0.0, 0.0]) - X
        return math.degrees(math.acos(float(u @ v / (u.norm() * v.norm()))))

    want = min(ang(1.0), ang(-2.0))
    assert abs(centre(r) - want) < 0.05
    assert abs(want - math.degrees(math.atan(1 / 5))) < 0.2   # ~11.3 deg sanity
    assert r.observed[H // 2, W // 2] and r.n_views[H // 2, W // 2] == 2


def test_occluder_then_third_camera():
    occ = plane()
    occ[10:30, 20:55] = 2.0                  # occluder in front of the plane for camera 2
    r = run(0.0, [1.0, -1.0], [plane(), occ])
    assert not r.observed[H // 2, W // 2] and r.n_views[H // 2, W // 2] == 1
    assert torch.isnan(r.novelty_deg[H // 2, W // 2])
    r3 = run(0.0, [1.0, -1.0, 0.5], [plane(), occ, plane()])
    assert r3.observed[H // 2, W // 2] and r3.n_views[H // 2, W // 2] == 2


def test_single_camera_is_unobserved():
    r = run(0.0, [1.0])
    assert not r.observed.any() and (r.n_views.max() == 1)
    assert not r.unknown.any()


def test_depth_tolerance():
    # camera 2's own depth disagrees with the plane
    bad = run(0.0, [1.0, -1.0], [plane(), plane(1.02)], tol=0.01)
    ok = run(0.0, [1.0, -1.0], [plane(), plane(1.005)], tol=0.01)
    assert not bad.observed[H // 2, W // 2] and ok.observed[H // 2, W // 2]
    assert run(0.0, [1.0, -1.0], [plane(), plane(1.02)], tol=0.05).observed[H // 2, W // 2]


def test_identical_camera_novelty_zero():
    r = run(0.0, [0.0, 3.0])
    assert abs(centre(r)) < 0.01
    assert r.observed[H // 2, W // 2]


def test_unknown_pixels_in_no_mask():
    d = plane()
    d[:5] = float("nan")
    d[5:10] = 0.0
    r = observed_and_novelty(K, cam(0.0), d, [K, K], [cam(1.0), cam(-1.0)], [plane(), plane()], device="cpu")
    assert r.unknown[:10].all() and not r.unknown[10:].any()
    assert not r.observed[:10].any() and r.n_views[:10].eq(0).all() and torch.isnan(r.novelty_deg[:10]).all()


def test_chunking_does_not_change_result():
    xs = [0.5, 1.0, -1.0, 2.0, -2.0]
    a = run(0.0, xs)
    b = observed_and_novelty(K, cam(0.0), plane(), [K] * 5, [cam(x) for x in xs], [plane()] * 5, chunk_pixels=1, device="cpu")
    assert torch.equal(a.n_views, b.n_views) and torch.allclose(a.novelty_deg, b.novelty_deg, equal_nan=True)
