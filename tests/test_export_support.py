import numpy as np
import torch

from afterframe.export.support import compute_support, pack_dirs, pack_support, select_splats, unpack_dirs, unpack_support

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


# ---- contribution (what the training cameras actually drew): known answers on a three-Gaussian scene
class _Scene:
    """The four things compute_contribution reads from a scene."""
    def __init__(self, w2c):
        self.w2c, self.K, self.width, self.height = np.stack(w2c), np.stack([K] * len(w2c)), W, H
    def index(self, name):
        return int(name)


def _three_gaussians():
    # camera at the origin looking down +x. 0: in front, 1: far off to the side (outside every picture), 2: straight behind 0
    means = torch.tensor([[2.0, 0.0, 0.0], [2.0, 50.0, 0.0], [4.0, 0.0, 0.0]])
    return {"means": means, "quats": torch.tensor([[1.0, 0, 0, 0]] * 3), "scales": torch.log(torch.full((3, 3), 0.15)),
            "opacities": torch.logit(torch.tensor([0.999, 0.999, 0.999]))}


def test_contribution_known_answers():
    import pytest
    if not torch.cuda.is_available():
        pytest.skip("needs the GPU rasteriser")
    from gsplat import rasterization
    from afterframe.export.support import compute_contribution
    sc = _Scene([look_at_w2c(np.zeros(3), [1.0, 0, 0])])
    S = _three_gaussians()
    con, drawn = compute_contribution(S, sc, ["0"])
    assert con[1] == 0.0 and drawn[1] == 0                 # never inside the picture: exactly zero
    assert con[0] > 50 and drawn[0] == 1                   # the one in front is drawn over many pixels
    assert 0 < con[2] < 0.5 * con[0]                       # the one behind it only shows round the edge
    # the weights of all Gaussians at a pixel add up to that pixel's alpha, so the two totals are the same number
    dev = "cuda"
    _, alpha, _ = rasterization(means=S["means"].to(dev), quats=S["quats"].to(dev), scales=torch.exp(S["scales"]).to(dev),
                                opacities=torch.sigmoid(S["opacities"]).to(dev), colors=torch.ones(3, 1, device=dev),
                                viewmats=torch.from_numpy(sc.w2c[0]).float().to(dev)[None], Ks=torch.from_numpy(K).float().to(dev)[None],
                                width=W, height=H, packed=False, near_plane=0.01, far_plane=1e10)
    assert abs(float(con.sum()) - float(alpha.sum())) < 1e-3 * float(alpha.sum())


def test_select_by_contribution_drops_the_undrawn():
    con = np.array([120.0, 0.0, 7.0, 0.4])
    op, sc = torch.zeros(4), torch.zeros(4, 3)
    assert select_splats(op, sc, 10, "contribution", contribution=con, min_contribution=1.0).tolist() == [0, 2]   # room for all, two still dropped
    assert select_splats(op, sc, 1, "contribution", contribution=con, min_contribution=1.0).tolist() == [0]      # the cap keeps the largest
    assert select_splats(op, sc, 10, "contribution", contribution=con, min_contribution=0.0).tolist() == [0, 1, 2, 3]


def test_spread_pass_chunk_shrinks_with_the_camera_count_and_gives_the_same_answer(monkeypatch):
    import afterframe.export.support as sup
    rng = np.random.default_rng(0)
    p = torch.tensor(rng.uniform(-1, 1, (257, 3)) + [0, 0, 4], dtype=torch.float32)
    w2c = np.tile(np.eye(4, dtype=np.float32), (7, 1, 1)); w2c[:, 0, 3] = np.linspace(-1, 1, 7)
    K = np.tile(np.array([[50, 0, 32], [0, 50, 24], [0, 0, 1]], dtype=np.float32), (7, 1, 1))
    nodepth = lambda c: np.full((48, 64), np.inf, dtype=np.float32)
    a = compute_support(p, w2c, K, 64, 48, nodepth, device="cpu")
    monkeypatch.setattr(sup, "SPREAD_BUDGET", 7 * 10)          # 10 splats per chunk at 7 cameras
    b = compute_support(p, w2c, K, 64, 48, nodepth, device="cpu")
    assert np.array_equal(a[0], b[0]) and np.allclose(a[1], b[1], atol=1e-4)
    assert a[0].max() >= 2 and a[1].max() > 0                  # the case is not empty


def test_mean_filmed_direction_known_answers():
    # point 0 is seen from +x and from +y: the mean direction (camera -> point) is the diagonal; point 1 is behind both cameras
    p = np.array([[0.0, 0.0, 0.0], [50.0, 50.0, 0.0]])
    w2c = np.stack([look_at_w2c(np.array([5.0, 0, 0]), p[0]), look_at_w2c(np.array([0, 5.0, 0]), p[0])])
    nv, sp, md = compute_support(p, w2c, np.tile(K, (2, 1, 1)), W, H, nodepth, device="cpu", return_dir=True)
    assert nv.tolist() == [2, 0] and abs(sp[0] - 90.0) < 1e-3
    assert np.allclose(md[0], np.array([-1.0, -1.0, 0.0]) / np.sqrt(2), atol=1e-5) and np.allclose(md[1], 0.0)   # unseen: zero
    nv2, sp2 = compute_support(p, w2c, np.tile(K, (2, 1, 1)), W, H, nodepth, device="cpu")
    assert (nv2 == nv).all() and (sp2 == sp).all()                    # the two-value form is unchanged
    back = unpack_dirs(pack_dirs(md))
    assert len(pack_dirs(md)) == 6 and np.abs(back - md).max() <= 0.5 / 127 + 1e-6 and (back[1] == 0).all()


def test_bundle_splats_are_found_in_the_run_by_position():
    import pytest
    from afterframe.export.support_dir import match_rows
    g = np.random.default_rng(0); full = g.normal(size=(200, 3)).astype(np.float32); pick = np.array([7, 199, 0, 42])
    assert match_rows(full[pick], full).tolist() == pick.tolist()
    with pytest.raises(SystemExit):
        match_rows(np.array([[9.0, 9.0, 9.0]], np.float32), full)
