import numpy as np

from afterframe.export import collision as C


def room(rng, n_wall=20000):
    """Box room 10x10x4 (z up), dense splats on 4 walls + floor, one lone blob of weak splats in the middle."""
    pts = []
    for _ in range(n_wall):
        a = rng.uniform(0, 10, 2); z = rng.uniform(0, 4)
        side = rng.integers(0, 5)
        if side == 0: pts.append([0.0, a[0], z])
        elif side == 1: pts.append([10.0, a[0], z])
        elif side == 2: pts.append([a[0], 0.0, z])
        elif side == 3: pts.append([a[0], 10.0, z])
        else: pts.append([a[0], a[1], 0.0])
    walls = np.array(pts)
    blob = rng.normal([5, 5, 1.5], 0.05, size=(400, 3))
    means = np.vstack([walls, blob])
    nv = np.concatenate([np.full(len(walls), 9), np.full(len(blob), 1)])  # blob seen by 1 camera only
    return means, np.full(len(means), 0.9), nv


def test_walls_solid_inside_empty_blob_not_solid():
    m, o, nv = room(np.random.default_rng(0))
    occ = C.build_occupancy(m, o, nv, bounds=([-0.5, -0.5, -0.5], [10.5, 10.5, 4.5]), cell_size=0.5, min_weight=3.0)
    g, org, cell = occ["grid"], occ["origin"], occ["cell"]
    assert C.is_solid(g, org, cell, [0.1, 5, 2]) and C.is_solid(g, org, cell, [5, 10.1, 2]) and C.is_solid(g, org, cell, [5, 5, 0.1])
    assert not C.is_solid(g, org, cell, [2, 2, 2]) and not C.is_solid(g, org, cell, [8, 3, 1])
    assert not C.is_solid(g, org, cell, [5, 5, 1.5])  # lone low-support blob


def test_blob_would_be_solid_if_support_were_high():  # control: the support filter is what removes it
    m, o, nv = room(np.random.default_rng(0))
    occ = C.build_occupancy(m, o, np.full(len(nv), 9), bounds=([-0.5, -0.5, -0.5], [10.5, 10.5, 4.5]), cell_size=0.5, min_weight=3.0)
    assert C.is_solid(occ["grid"], occ["origin"], occ["cell"], [5, 5, 1.5])


def test_pack_roundtrip_and_ground():
    rng = np.random.default_rng(1)
    g = rng.random((7, 5, 9)) > 0.7
    assert np.array_equal(C.unpack_grid(C.pack_grid(g), g.shape), g)
    m, o, nv = room(np.random.default_rng(0))
    occ = C.build_occupancy(m, o, nv, bounds=([-0.5, -0.5, -0.5], [10.5, 10.5, 4.5]), cell_size=0.5)
    cams = np.array([[3, 3, 1.6], [4, 4, 1.6], [5, 3, 1.6]])
    gh, n = C.estimate_ground(occ["grid"], occ["origin"], occ["cell"], [0, 0, 1], cams, spacing=1.0, radius_spacings=3)
    assert n > 0 and abs(gh - 0.0) < 0.5
