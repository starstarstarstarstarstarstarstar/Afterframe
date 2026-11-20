"""tools/door_world.py: the door placement and the place -> door-world matrix, on planted answers (no bundle on disk is read)."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location("door_world", Path(__file__).resolve().parents[1] / "tools" / "door_world.py")
dw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dw)


def planted_room(open_end=True):
    """A 6 m x 3 m room on a 0.05 m map: walls all round, a pillar in the middle of the long axis at x = 3."""
    b = np.zeros((int(8 / dw.RES), int(5 / dw.RES)), bool)
    mn = np.array([-1.0, -1.0])
    ij = lambda x, y: (int((x - mn[0]) / dw.RES), int((y - mn[1]) / dw.RES))
    (x0, y0), (x1, y1) = ij(0, 0), ij(6, 3)
    b[x0:x1, y0:y0 + 2] = b[x0:x1, y1 - 2:y1] = True
    b[x0:x0 + 2, y0:y1] = b[x1 - 2:x1, y0:y1] = True
    (px0, py0), (px1, py1) = ij(2.8, 1.3), ij(3.2, 1.7)
    b[px0:px1, py0:py1] = True
    return b, mn


def test_corridor_is_clear_and_near_the_path():
    b, mn = planted_room()
    path = np.stack([np.linspace(0.6, 5.4, 60), np.full(60, 0.75)], 1)       # filmed along the lower aisle
    pd = dw.place_door(b, mn, path, np.array([3.0, 1.5]))
    start = pd["door_uv"] + dw.CORRIDOR_M * pd["n_uv"]
    assert pd["clearance_m"] >= dw.DOOR_W / 2
    dist = dw.distance_map(b)
    for t in np.linspace(0, dw.CORRIDOR_M, 50):                               # independent re-check of every point of the corridor
        k = np.floor((pd["door_uv"] + t * pd["n_uv"] - mn) / dw.RES).astype(int)
        assert not b[k[0], k[1]] and dist[k[0], k[1]] >= dw.DOOR_W / 2 - dw.RES
    for q in (pd["door_uv"], start):
        assert np.linalg.norm(path - q, axis=1).min() <= dw.NEAR_PATH_M + 1e-9
    assert abs(pd["n_uv"][1]) < 0.35                                          # the aisle runs along x: so does the corridor


def test_no_corridor_is_refused_not_invented():
    b, mn = planted_room()
    b[:] = True                                                                # nowhere to stand
    with pytest.raises(SystemExit):
        dw.place_door(b, mn, np.array([[1.0, 1.0], [2.0, 1.0]]), np.array([3.0, 1.5]))


def test_filmed_view_term_turns_the_corridor_to_where_the_cameras_looked():
    b, mn = planted_room()
    b[:] = False                                                               # open ground: only the view term can decide
    path = np.stack([np.linspace(0.6, 5.4, 60), np.full(60, 0.75)], 1)
    look = np.tile([1.0, 0.0], (60, 1))                                        # every camera looked along +x
    pd = dw.place_door(b, mn, path, path.mean(0), look)
    # the view from the start to the door is -n: it must be the filmed direction +x, so n = -x
    assert pd["n_uv"] @ np.array([-1.0, 0.0]) > 0.95
    assert pd["start_view_off_filmed_deg"] < 10


@pytest.mark.parametrize("entry", [True, False])
def test_world_matrix_puts_the_door_at_the_origin_upright(entry):
    rng = np.random.default_rng(0)
    up = rng.normal(size=3); up /= np.linalg.norm(up)
    n = np.cross(up, rng.normal(size=3)); n /= np.linalg.norm(n)
    c, s = rng.normal(size=3), 0.7
    M = dw.world_matrix(c, up, n, s, entry)
    ap = lambda p: (M @ np.append(p, 1.0))[:3]
    assert np.allclose(ap(c), 0, atol=1e-12)                                   # the door's floor point
    assert np.allclose(ap(c + up / s), [0, 1, 0], atol=1e-12)                  # one metre up
    assert np.allclose(ap(c + n * 2 / s), [0, 0, 2 if entry else -2], atol=1e-12)   # two metres into the place
    R = M[:3, :3] / s
    assert np.allclose(R @ R.T, np.eye(3), atol=1e-12) and np.linalg.det(R) == pytest.approx(1.0)   # a rotation: no mirror


def test_blocked_map_reads_only_the_walkers_column():
    n = np.array([0.0, 1.0, 0.0])
    floor = {"normal": n, "offset": 0.0}
    e1, e2 = dw.basis(n)
    eye, scale, cell = 1.6, 1.0, 0.1
    low = np.array([[1.0, 0.2, 1.0]])            # below the step height: stepped over
    mid = np.array([[2.0, 1.0, 1.0]])            # in the column: blocks
    high = np.array([[3.0, 2.5, 1.0]])           # above the head: does not block
    b, mn = dw.blocked_map(np.concatenate([low, mid, high]), cell, floor, eye, scale, e1, e2)
    at = lambda p: b[tuple(np.floor((np.array([p @ e1, p @ e2]) - mn) / dw.RES).astype(int))]
    assert at(mid[0]) and not at(low[0]) and not at(high[0])


def test_filmed_path_is_thinned_and_in_world_metres():
    M = dw.world_matrix(np.zeros(3), np.array([0.0, 1, 0]), np.array([0.0, 0, 1]), 0.5, True)
    cams = np.stack([np.linspace(0, 10, 1001), np.full(1001, 3.2), np.zeros(1001)], 1)   # 10 units = 5 m, 5 mm apart
    xz = np.array(dw.filmed_path_xz(M, cams))
    assert 30 <= len(xz) <= 35 and np.ptp(np.hypot(xz[:, 0], xz[:, 1])) == pytest.approx(5.0, abs=0.16)


def test_fit_floor_takes_the_lowest_substantial_plane_not_the_largest():
    """Planted: a floor, and a table layer above it holding MORE points. The rule must answer the floor.
    (On the real apartment bundle this rule still misses the floor by 0.4 units: AFTERFRAME_HANDOFF.md section 4. A planted
    pass is not a pass on real splats.)"""
    rng = np.random.default_rng(0)
    up = np.array([0.0, 1.0, 0.0])
    floor = np.stack([rng.uniform(-3, 3, 20000), rng.normal(0.0, 0.004, 20000), rng.uniform(-3, 3, 20000)], 1)
    table = np.stack([rng.uniform(-1, 1, 30000), rng.normal(0.8, 0.004, 30000), rng.uniform(-1, 1, 30000)], 1)
    junk = np.stack([rng.uniform(-3, 3, 2000), rng.uniform(-1.0, 1.4, 2000), rng.uniform(-3, 3, 2000)], 1)
    cams = np.stack([np.linspace(-2, 2, 50), np.full(50, 1.6), np.linspace(-1, 1, 50)], 1)
    r = dw.fit_floor(np.concatenate([floor, table, junk]), cams, up)
    assert abs(r["offset"]) < 0.02 and np.degrees(np.arccos(np.clip(r["normal"] @ up, -1, 1))) < 1.0
    # the do-nothing arm: with "substantial" set so that only the largest plane qualifies, the table layer wins
    r2 = dw.fit_floor(np.concatenate([floor, table, junk]), cams, up, substantial=0.99)
    assert abs(r2["offset"] - 0.8) < 0.02
