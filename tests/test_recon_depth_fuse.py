"""afterframe.recon.depth_fuse: one cloud from many photos' depth maps (CPU, known answers on a synthetic flat wall)."""
import numpy as np
import torch

from afterframe.recon import depth_fuse as D

H, W, F_PX = 48, 64, 60.0
K = np.array([[F_PX, 0, W / 2], [0, F_PX, H / 2], [0, 0, 1]], float)


def look(cx, cy, tx=0.0, ty=0.0, cz=-3.0):
    """World-to-camera of a camera at (cx, cy, cz) aimed at the spot (tx, ty) of the wall z = 0 (x right, y down, z forward)."""
    c = np.array([cx, cy, cz], float); z = np.array([tx, ty, 0.0]) - c; z /= np.linalg.norm(z)
    x = np.cross([0.0, 1.0, 0.0], z); x /= np.linalg.norm(x); y = np.cross(z, x)
    m = np.eye(4); m[:3, :3] = np.stack([x, y, z]); m[:3, 3] = -m[:3, :3] @ c
    return m


def colour(x, y):
    return np.stack([0.5 + 0.08 * x, 0.5 + 0.08 * y, np.full_like(x, 0.3)], -1)


def wall_maps(w2c, patch=None):
    """Exact inverse-depth map and picture of the wall z = 0 for every camera. patch = (photos, z, half_size): those photos also
    see a small square at height z in front of the wall (centred on the origin's line), the others do not."""
    v, u = np.meshgrid(np.arange(H) + 0.5, np.arange(W) + 0.5, indexing="ij")
    ray_c = np.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], np.ones_like(u)], -1)
    inv, rgb = np.zeros((len(w2c), H, W)), np.zeros((len(w2c), H, W, 3), np.uint8)
    for k, m in enumerate(w2c):
        R, c = m[:3, :3], -m[:3, :3].T @ m[:3, 3]
        ray = ray_c @ R                                 # world direction of each pixel's line of sight (camera-z = 1 per unit)
        t = -c[2] / ray[..., 2]                         # camera-z depth of the wall
        hit = c + ray * t[..., None]; col = colour(hit[..., 0], hit[..., 1])
        if patch is not None and k in patch[0]:
            tp = (patch[1] - c[2]) / ray[..., 2]; hp = c + ray * tp[..., None]
            on = (np.abs(hp[..., 0]) < patch[2]) & (np.abs(hp[..., 1]) < patch[2])
            t = np.where(on, tp, t); col = np.where(on[..., None], np.array([1.0, 0.0, 1.0]), col)
        inv[k] = 1.0 / t; rgb[k] = np.clip(np.round(col * 255), 0, 255)
    return inv, rgb


CAMS = np.array([look(-1.2, 0.1, -0.2, 0.0), look(-0.7, -0.3, -0.1, 0.1), look(-0.25, 0.2, 0.0, -0.1), look(0.25, -0.2, 0.1, 0.0),
                 look(0.7, 0.3, 0.1, -0.1), look(1.2, -0.1, 0.2, 0.1), look(0.0, 0.8, 0.0, 0.1), look(0.0, -0.8, -0.1, -0.1)])   # all aimed near the middle


def confirmable(w2c, min_parallax_deg=D.MIN_PARALLAX_DEG, min_agree=D.MIN_AGREE, stride=2):
    """The known answer, worked out without the module: per photo, which of its strided pixels of the wall lie inside the picture of
    `min_agree` or more OTHER photos (half a pixel in from the border, which reading between pixels needs) whose line of sight meets
    this photo's at `min_parallax_deg` or more. With exact maps those pixels, and no others, must be kept."""
    v, u = np.meshgrid(np.arange(H) + 0.5, np.arange(W) + 0.5, indexing="ij")
    ray_c = np.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], np.ones_like(u)], -1)
    cen = [-m[:3, :3].T @ m[:3, 3] for m in w2c]; out = []
    for i, m in enumerate(w2c):
        ray = ray_c @ m[:3, :3]
        X = (cen[i] + ray * (-cen[i][2] / ray[..., 2])[..., None])[stride // 2::stride, stride // 2::stride].reshape(-1, 3)
        n = np.zeros(len(X), int)
        for j, mj in enumerate(w2c):
            if j == i:
                continue
            pc = X @ mj[:3, :3].T + mj[:3, 3]
            uj, vj = K[0, 0] * pc[:, 0] / pc[:, 2] + K[0, 2], K[1, 1] * pc[:, 1] / pc[:, 2] + K[1, 2]
            a, b = cen[i] - X, cen[j] - X
            cos = (a * b).sum(1) / np.linalg.norm(a, axis=1) / np.linalg.norm(b, axis=1)
            n += (pc[:, 2] > 0) & (uj >= 0.5) & (uj <= W - 0.5) & (vj >= 0.5) & (vj <= H - 0.5) & ((cos <= np.cos(np.radians(min_parallax_deg))) | (min_parallax_deg <= 0))
        out.append(int((n >= min_agree).sum()))
    return out


def test_pixel_points_put_a_flat_wall_on_its_plane_with_its_normal():
    inv, _ = wall_maps(CAMS[:1])
    world, nrm, valid = D.pixel_points(torch.from_numpy(inv[0]).float(), torch.from_numpy(K).float(), torch.from_numpy(CAMS[0]).float())
    assert bool(valid.all()) and float(world[..., 2].abs().max()) < 1e-4            # every pixel lands on z = 0
    assert float((nrm @ torch.tensor([0.0, 0.0, -1.0])).min()) > 0.999              # unit normal, facing the camera (it stands at z = -3)
    inv[0, 10, 20] = 0                                                              # a pixel without a value: no point, and no normal next to it
    _, nrm2, valid2 = D.pixel_points(torch.from_numpy(inv[0]).float(), torch.from_numpy(K).float(), torch.from_numpy(CAMS[0]).float())
    assert not bool(valid2[10, 20]) and float(nrm2[10, 21].norm()) == 0 and float(nrm2[11, 20].norm()) == 0 and float(nrm2[12, 22].norm()) > 0.99


def test_fuse_rebuilds_the_wall_where_photos_overlap():
    inv, rgb = wall_maps(CAMS)
    out = D.fuse(inv, K, CAMS, rgb, cell=0.05, stride=2)
    p, st = out["points"], out["stats"]
    want = sum(confirmable(CAMS))
    assert st["pixels"] == len(CAMS) * (H // 2) * (W // 2) and want > 0.9 * st["pixels"]
    assert st["kept"] == want and st["seen_past"] == 0                              # exact maps: every pixel two other places can see, no other
    assert np.abs(p[:, 2]).max() < 2e-3                                             # the cloud is the plane z = 0 (the wall is 3 units away)
    assert np.abs(out["colors"] / 255.0 - colour(p[:, 0], p[:, 1])).max() < 0.03    # and carries the wall's own colour at each spot
    assert (out["normals"] @ np.array([0.0, 0.0, -1.0])).min() > 0.999
    assert out["counts"].min() >= D.MIN_AGREE and out["counts"].max() <= len(CAMS) - 1
    cells = np.unique(np.floor(p.astype(np.float64) / 0.05).astype(int), axis=0)       # float64, as the module divides
    assert len(cells) == len(p) and int(out["pixels"].sum()) == st["kept"]          # one point per grid cell; every kept pixel is in one


def test_a_photo_with_a_wrong_depth_scale_contributes_nothing_and_harms_nothing():
    inv, rgb = wall_maps(CAMS)
    good = D.fuse(inv, K, CAMS, rgb, cell=0.05)
    inv[3] /= 1.08                                                                  # photo 3 thinks everything is 8 % deeper
    out = D.fuse(inv, K, CAMS, rgb, cell=0.05)
    assert np.abs(out["points"][:, 2]).max() < 2e-3                                 # nothing of its 0.24-unit-deep copy of the wall survives
    without = sum(confirmable(np.delete(CAMS, 3, 0)))                               # the known answer: as if photo 3 had not been taken
    assert out["stats"]["kept"] == without and 0.5 * good["stats"]["kept"] < without < good["stats"]["kept"]


def test_photos_from_one_spot_cannot_confirm_each_other():
    cams = np.array([look(0, 0, a, 0.1 * a) for a in (-0.4, -0.2, 0.0, 0.2, 0.4)])   # the camera only turns
    inv, rgb = wall_maps(cams)
    out = D.fuse(inv, K, cams, rgb, cell=0.05)
    assert out["stats"]["kept"] == 0 and len(out["points"]) == 0 and out["stats"]["too_few_agree"] == out["stats"]["pixels"]
    off = D.fuse(inv, K, cams, rgb, cell=0.05, min_parallax_deg=0.0)                # with the rule off they would
    assert off["stats"]["kept"] == sum(confirmable(cams, min_parallax_deg=0.0)) > 0.8 * off["stats"]["pixels"]


def test_a_blob_three_photos_repeat_is_removed_because_the_others_see_past_it():
    patch = ((2, 3, 6), -1.0, 0.25)                                                 # a square 1 unit in front of the wall, in 3 of 8 maps
    inv, rgb = wall_maps(CAMS, patch)
    off = D.fuse(inv, K, CAMS, rgb, cell=0.05, free=0.0)                            # agreement alone keeps it: each of the 3 has 2 backers
    assert (off["points"][:, 2] < -0.5).sum() > 20
    on = D.fuse(inv, K, CAMS, rgb, cell=0.05)                                       # five photos look through that spot at the wall
    assert (on["points"][:, 2] < -0.5).sum() == 0 and on["stats"]["seen_past"] > 20
    # beside the blob's outline a reading between pixels mixes blob and wall; an "agreeing" photo may be up to TOL off, never more
    assert np.abs(on["points"][:, 2]).max() < D.TOL * 3.6 and np.mean(np.abs(on["points"][:, 2]) < 2e-3) > 0.99


def test_control_arm_keeps_every_pixel_unmoved():
    inv, rgb = wall_maps(CAMS, ((2, 3, 6), -1.0, 0.25))
    out = D.fuse(inv, K, CAMS, rgb, cell=0.05, control=True)
    c = out["control"]
    assert int(c["pixels"].sum()) == out["stats"]["pixels"] and (c["points"][:, 2] < -0.5).sum() > 20 and c["counts"].max() == 0


def test_use_mask_leaves_photos_out_entirely():
    inv, rgb = wall_maps(CAMS)
    use = np.ones(len(CAMS), bool); use[[0, 5]] = False
    out = D.fuse(inv, K, CAMS, rgb, cell=0.05, use=use)
    assert out["stats"]["photos"] == 6 and out["stats"]["pixels"] == 6 * (H // 2) * (W // 2) and out["counts"].max() <= 5
    assert out["stats"]["kept"] == sum(confirmable(np.delete(CAMS, [0, 5], 0)))


def test_merge_grid_known_answer():
    pts = np.array([[0.01, 0.01, 0.01], [0.03, 0.01, 0.01], [0.21, 0.0, 0.0], [-0.01, 0.0, 0.0]])
    col = np.array([[1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0], [1.0, 1.0, 1.0]])
    nrm = np.array([[0, 0, 1.0], [0, 0, 1.0], [1.0, 0, 0], [0, 0, 0]])
    out = D.merge_grid(pts, col, nrm, np.array([2, 5, 3, 2]), 0.1)
    assert len(out["points"]) == 3                                                  # the first two share a cube; -0.01 is in the next one down
    k = int(np.argmin(np.abs(out["points"][:, 0] - (0.01 * 3 + 0.03 * 6) / 9)))     # weights 1 + count = 3 and 6
    assert np.allclose(out["points"][k], [(0.01 * 3 + 0.03 * 6) / 9, 0.01, 0.01], atol=1e-6)
    assert out["colors"][k].tolist() == [85, 0, 170] and out["counts"][k] == 5 and out["pixels"][k] == 2
    assert np.allclose(out["normals"][k], [0, 0, 1])
    lone = int(np.argmin(out["points"][:, 0]))
    assert np.allclose(out["normals"][lone], 0) and out["pixels"][lone] == 1        # no normal in -> none out
    assert len(D.merge_grid(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)), np.zeros(0), 0.1)["points"]) == 0


def test_merge_grid_survives_points_absurdly_far_apart():
    pts = np.array([[0.0, 0, 0], [1e9, 1e9, 1e9], [0.001, 0, 0], [-1e9, -1e9, -1e9]])
    out = D.merge_grid(pts, np.zeros((4, 3)), np.zeros((4, 3)), np.zeros(4), 1e-3 * 0.9)
    assert len(out["points"]) == 4
    out = D.merge_grid(pts, np.zeros((4, 3)), np.zeros((4, 3)), np.zeros(4), 0.01)
    assert len(out["points"]) == 3


def test_cloud_check_measures_a_known_offset():
    g = np.random.default_rng(0)
    xy = g.uniform(-1, 1, (4000, 2)); cloud = np.concatenate([xy, np.zeros((4000, 1))], 1).astype(np.float32)
    nrm = np.tile(np.array([0.0, 0.0, -1.0], np.float32), (4000, 1))
    ref = np.concatenate([g.uniform(-0.8, 0.8, (300, 2)), np.full((300, 1), -0.05)], 1)   # known points 0.05 off the surface
    c = D.cloud_check(cloud, nrm, ref, np.full(300, 2.0), spacing=0.1)
    assert abs(c["along_normal_median"] - 0.05) < 1e-6 and abs(c["along_normal_median_share_of_depth"] - 0.025) < 1e-6
    assert 0.05 <= c["distance_median"] < 0.07 and c["share_within_1_spacing"] > 0.99 and c["known_points"] == 300


def test_map_K_rescales_each_axis_on_its_own():
    k = D.map_K(800.0, 820.0, 480.0, 270.0, 960, 540, 480, 180)
    assert np.allclose(k, [[400, 0, 240], [0, 820 / 3, 90], [0, 0, 1]])


def test_merge_grid_best_colour_is_one_members_colour_not_a_mean():
    from afterframe.recon.depth_fuse import merge_grid
    p = np.array([[0.1, 0.1, 0.1], [0.2, 0.2, 0.2], [0.3, 0.1, 0.2], [1.5, 0.1, 0.1]])      # three points in one cube, one in another
    c = np.array([[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0], [0.5, 0.5, 0.5]])
    n = np.tile([0, 0, 1.0], (4, 1)); k = np.array([3, 3, 3, 3])
    mean = merge_grid(p, c, n, k, 1.0)
    best = merge_grid(p, c, n, k, 1.0, quality=np.array([0.2, 0.9, 0.5, 0.1]))
    assert len(best["points"]) == 2 and np.allclose(best["points"], mean["points"])           # positions are the same means
    i = int(np.argmin(best["points"][:, 0]))
    assert best["colors"][i].tolist() == [0, 255, 0] and mean["colors"][i].tolist() == [85, 85, 85]   # the best member's colour, exactly
    assert best["colors"][1 - i].tolist() == [128, 128, 128] and np.allclose(best["quality"][[i, 1 - i]], [0.9, 0.1])
    assert "quality" not in mean


def test_fuse_best_keeps_positions_and_takes_sharp_colours():
    """Same synthetic scene, both colour forms: the points are the same; with "best" every colour is a photo's own pixel."""
    import pytest
    from afterframe.recon.depth_fuse import fuse
    h, w = 24, 32; K = np.array([[30.0, 0, 16], [0, 30.0, 12], [0, 0, 1]])
    cams = [np.eye(4) for _ in range(4)]
    for j, c in enumerate(cams): c[0, 3] = -0.4 * j                                           # four cameras side by side, wall at z = 2
    inv = np.full((4, h, w), 0.5, np.float32)
    rng = np.random.default_rng(0); rgb = rng.integers(0, 2, (4, h, w, 3)).astype(np.uint8) * 255   # each photo: pure black / white speckle
    a = fuse(inv, K, np.stack(cams), rgb, cell=0.05, stride=1, min_parallax_deg=1.0, color="mean")
    b = fuse(inv, K, np.stack(cams), rgb, cell=0.05, stride=1, min_parallax_deg=1.0, color="best")
    assert len(a["points"]) == len(b["points"]) > 100 and np.allclose(a["points"], b["points"], atol=1e-5) and a["stats"] == b["stats"]
    assert "quality" in b and "quality" not in a and float(b["quality"].min()) > 0
    assert set(np.unique(b["colors"]).tolist()) <= {0, 255}                                   # one photo's pixel: still pure black or white
    assert len(set(np.unique(a["colors"]).tolist()) - {0, 255}) > 0                           # the mean form mixes them to greys
    with pytest.raises(ValueError):
        fuse(inv, K, np.stack(cams), rgb, cell=0.05, color="sharpest")


def test_colour_by_region_gives_neighbouring_dots_one_photo():
    """Four photos side by side, each painted ONE flat colour of its own. The best look per cube changes photo from cube to cube
    inside a region (the grain); by region, every dot its region's first photo sees has that one photo's colour."""
    h, w = 24, 32; Kq = np.array([[30.0, 0, 16], [0, 30.0, 12], [0, 0, 1]])
    cams = [np.eye(4) for _ in range(4)]
    for j, c in enumerate(cams): c[0, 3] = -0.4 * j                                           # four cameras side by side, wall at z = 2
    inv = np.full((4, h, w), 0.5, np.float32)
    paint = np.array([[255, 0, 0], [0, 255, 0], [0, 0, 255], [255, 255, 0]], np.uint8)
    rgb = np.broadcast_to(paint[:, None, None], (4, h, w, 3)).copy()
    b = D.fuse(inv, Kq, np.stack(cams), rgb, cell=0.05, stride=1, min_parallax_deg=1.0, color="best")
    r = D.color_by_region(b["points"], b["normals"], b["colors"], inv, Kq, np.stack(cams), rgb, cell=0.05, region_cells=8, top=2, share=0.5,
                          quality=b["quality"])
    region = np.unique(np.floor(b["points"].astype(np.float64) / (8 * 0.05)).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
    mixed_before = sum(len(np.unique(b["colors"][region == g], axis=0)) > 1 for g in np.unique(region))
    assert mixed_before > 0                                                                   # control: per cube, regions hold several photos
    first = r["rank"] == 0
    assert first.mean() > 0.6 and r["stats"]["regions"] == len(np.unique(region))
    for g in np.unique(region):
        m = (region == g) & first
        if m.any():
            assert len(np.unique(r["photo"][m])) == 1
            assert (r["colors"][m] == paint[r["photo"][m][0]]).all()                          # that photo's own flat colour, unmixed
    seen = r["rank"] < 2
    assert (r["colors"][seen] == paint[r["photo"][seen]]).all() and (r["photo"][~seen] == -1).all()
    assert (r["colors"][~seen] == b["colors"][~seen]).all()                                   # no chosen photo sees it: the old colour stays
    assert np.all(r["quality"][first] >= 2.0) and np.all(r["quality"][~seen] < 1.0)           # thinning prefers the region's photo


def test_colour_by_region_skips_a_photo_that_cannot_see_the_dot_and_uses_each_photos_own_lens():
    """One near photo (the region's best) has a square held in front of part of the wall, and a different lens. Dots behind the
    square, as seen from it, must take the next photo; every dot's colour must be the wall's own colour at that dot."""
    global K
    cams = np.stack([look(0.0, 0.0, cz=-1.5)] + list(CAMS[1:4]))
    K_far, K_near = K.copy(), K.copy(); K_near[0, 0] = K_near[1, 1] = 45.0
    inv, rgb = wall_maps(cams)
    try:
        K = K_near; inv0, rgb0 = wall_maps(cams, patch=([0], -1.0, 0.1))
    finally:
        K = K_far
    inv[0], rgb[0] = inv0[0], rgb0[0]
    Ks = np.stack([K_near, K_far, K_far, K_far])
    gx, gy = np.meshgrid(np.arange(-0.7, 0.7001, 0.05), np.arange(-0.5, 0.5001, 0.05))
    P = np.stack([gx.ravel(), gy.ravel(), np.zeros(gx.size)], 1); n = np.tile([0.0, 0.0, -1.0], (len(P), 1))
    run = lambda lens: D.color_by_region(P, n, np.zeros((len(P), 3), np.uint8), inv.astype(np.float32), lens, cams, rgb, cell=0.05,
                                         region_cells=1000, top=2, share=0.0)
    r = run(Ks)
    assert r["stats"]["regions"] == 4                                                         # the four quadrants about the origin; the near photo leads each
    c0 = np.array([0.0, 0.0, -1.5]); hit = c0 + (P - c0) / 3.0                                # where the line from the near camera crosses z = -1
    behind = (np.abs(hit[:, 0]) < 0.07) & (np.abs(hit[:, 1]) < 0.07); clear = (np.abs(hit[:, 0]) > 0.13) | (np.abs(hit[:, 1]) > 0.13)
    assert behind.sum() > 20 and clear.sum() > 100
    assert (r["photo"][clear] == 0).all() and (r["rank"][clear] == 0).all()                   # the near photo is the region's first
    assert (r["photo"][behind] > 0).all() and (r["rank"][behind] == 1).all()                  # hidden from it: the next photo
    want = np.clip(np.round(colour(P[:, 0], P[:, 1]) * 255), 0, 255)
    err = np.abs(r["colors"].astype(float) - want).max(1)
    assert err[r["rank"] < 2].max() <= 2.0                                                    # the wall's own colour, never the square's
    wrong = run(K_far)                                                                        # control: the near photo read with the wrong lens
    assert (np.abs(wrong["colors"].astype(float) - want).max(1)[wrong["rank"] < 2].max() > 2.0) or (wrong["photo"][clear] != 0).any()


def test_fuse_takes_one_lens_per_photo():
    h, w = 24, 32; Kq = np.array([[30.0, 0, 16], [0, 30.0, 12], [0, 0, 1]])
    cams = [np.eye(4) for _ in range(4)]
    for j, c in enumerate(cams): c[0, 3] = -0.4 * j
    inv = np.full((4, h, w), 0.5, np.float32); rgb = np.random.default_rng(1).integers(0, 255, (4, h, w, 3)).astype(np.uint8)
    a = D.fuse(inv, Kq, np.stack(cams), rgb, cell=0.05, stride=1, min_parallax_deg=1.0)
    b = D.fuse(inv, np.tile(Kq, (4, 1, 1)), np.stack(cams), rgb, cell=0.05, stride=1, min_parallax_deg=1.0)
    assert a["stats"] == b["stats"] and np.array_equal(a["points"], b["points"]) and np.array_equal(a["colors"], b["colors"])
