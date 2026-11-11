"""canonical_split / offpath_split: frozen rule, frame invariance, contiguity, matched counts, off-path ratio."""
import math
from pathlib import Path

import numpy as np
import pytest

from afterframe.eval import splits as S
from afterframe.eval.splits import _azimuth_coords, canonical_split, holdout_every, sector_start_deg


def _look_at(centre, target, up):
    """World-to-camera (OpenCV axes: x right, y down, z forward) for a camera at centre looking at target."""
    z = target - centre
    z = z / np.linalg.norm(z)
    x = np.cross(z, up)
    x = x / np.linalg.norm(x)
    y = np.cross(z, x)
    rot = np.stack([x, y, z])  # rows = camera axes in world
    m = np.eye(4)
    m[:3, :3] = rot
    m[:3, 3] = -rot @ centre
    return m


def _ring(n=40, radius=3.0, height=1.0, jitter=0.0, seed=0):
    rng = np.random.default_rng(seed)
    up = np.array([0.0, 0.0, 1.0])
    names, mats, az = [], [], []
    for i in range(n):
        a = 2 * math.pi * i / n
        c = np.array([radius * math.cos(a), radius * math.sin(a), height]) + jitter * rng.normal(size=3)
        names.append(f"img_{i:03d}.jpg")
        mats.append(_look_at(c, np.zeros(3), up))
        az.append(math.degrees(a))
    return names, np.stack(mats), az


def _walk(n=120, step=0.1, jitter=0.01, seed=0):
    """A hand-held walk down a corridor: cameras on a jittered line, all looking the way of travel."""
    rng = np.random.default_rng(seed)
    up = np.array([0.0, 0.0, 1.0])
    names, mats = [], []
    for i in range(n):
        c = np.array([i * step, 0.0, 1.5]) + jitter * rng.normal(size=3)
        names.append(f"f_{i:04d}.jpg")
        mats.append(_look_at(c, c + np.array([1.0, 0.0, 0.0]), up))
    return names, np.stack(mats)


def _runs(held, n, circular):
    """Number of separate runs of consecutive indices in `held` (wrapping at n if circular)."""
    have = set(held)
    return sum(1 for i in have if ((i - 1) % n if circular else i - 1) not in have)


def _random_similarity(seed):
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    if np.linalg.det(q) < 0:
        q[:, 0] *= -1
    return float(rng.uniform(0.2, 7.0)), q, rng.normal(size=3) * 5


def _apply_similarity(w2c, s, rot, shift):
    """Move the WORLD by x' = s*rot@x + shift; cameras keep looking at the same things."""
    out = []
    for m in w2c:
        r, t = m[:3, :3], m[:3, 3]
        centre = -r.T @ t
        r2 = r @ rot.T
        c2 = s * rot @ centre + shift
        n = np.eye(4)
        n[:3, :3] = r2
        n[:3, 3] = -r2 @ c2
        out.append(n)
    return np.stack(out)


def test_start_rule_is_pinned():
    # Known answers: if these change, every sector split in the project silently changes.
    pinned = {"garden": 55, "bicycle": 75, "bonsai": 175, "counter": 84, "kitchen": 289, "room": 190, "stump": 76}
    assert {n: sector_start_deg(n, 0) for n in pinned} == pinned
    assert len({sector_start_deg("garden", s) for s in range(20)}) > 10


def test_every8_matches_holdout_every():
    names, w2c, _ = _ring()
    assert canonical_split("every8", "x", names) == holdout_every(names, 8)


def test_sector_same_count_disjoint_covering():
    names, w2c, _ = _ring(n=41)
    tr, te = canonical_split("sector", "ring", names, w2c)
    assert len(te) == len(holdout_every(names, 8)[1])
    assert not set(tr) & set(te)
    assert sorted(tr + te) == sorted(names)


def test_sector_is_one_contiguous_arc():
    names, w2c, az = _ring(n=48, jitter=0.02)
    _, te = canonical_split("sector", "ring", names, w2c)
    held = sorted(names.index(n) for n in te)
    # on a ring ordered by angle, a contiguous sector is a run of consecutive indices (mod n)
    n = len(names)
    gaps = [(held[(i + 1) % len(held)] - held[i]) % n for i in range(len(held))]
    assert sorted(gaps)[:-1] == [1] * (len(held) - 1), gaps


def test_sector_starts_where_the_rule_says():
    names, w2c, az = _ring(n=360)  # one camera per degree, first camera at azimuth 0
    start = sector_start_deg("ring", 0)
    _, te = canonical_split("sector", "ring", names, w2c)
    held = sorted(names.index(n) for n in te)
    assert held[0] == start or (start + len(held) > 360 and (start in held))
    assert all(((i - start) % 360) < len(held) for i in held)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_sector_does_not_depend_on_the_world_frame(seed):
    names, w2c, _ = _ring(n=57, jitter=0.05, seed=seed)
    s, rot, shift = _random_similarity(seed)
    moved = _apply_similarity(w2c, s, rot, shift)
    assert canonical_split("sector", "ring", names, w2c) == canonical_split("sector", "ring", names, moved)


@pytest.mark.parametrize("seed", [0, 1, 2, 3])
def test_raw_xz_plane_would_have_been_wrong(seed):
    """Why _azimuth_coords exists: this ring lies in the world x,y plane, so the raw x,z "azimuth" is
    noise and its "sector" is several scattered pieces; in the up-aligned plane it is one arc."""
    names, w2c, _ = _ring(n=40, jitter=0.02, seed=seed)
    centres, _rot = S._centres(names, w2c)
    raw = {n: tuple(c) for n, c in zip(names, centres)}
    start = float(sector_start_deg("ring", 0))
    raw_test = S.holdout_sector(names, raw, 5, start)[1]
    good_test = S.holdout_sector(names, _azimuth_coords(names, w2c), 5, start)[1]
    assert _runs([names.index(t) for t in raw_test], 40, True) > 1
    assert _runs([names.index(t) for t in good_test], 40, True) == 1


# --- the off-path rule: sector when it is off the path, else one clump of cameras ------------------

def test_ring_uses_the_sector_and_equals_the_legacy_lists():
    names, w2c, _ = _ring(n=48, jitter=0.02)
    train, test, info = S.offpath_split("ring", names, w2c)
    legacy = S.holdout_sector(names, _azimuth_coords(names, w2c), 6, float(sector_start_deg("ring", 0)))
    assert info["rule"] == "sector" and info["offpath"] is True and info["n_test"] == 6
    assert (train, test) == legacy == canonical_split("sector", "ring", names, w2c)
    assert canonical_split("offpath", "ring", names, w2c) == legacy
    assert info["ratio_sector"] >= S.OFFPATH_MIN_RATIO == info["min_ratio"] == 1.5
    assert info["start_deg"] == float(sector_start_deg("ring", 0))


@pytest.mark.parametrize("scene,seed", [("walk", 0), ("hall", 1), ("street", 2), ("walk", 3)])
def test_straight_walk_falls_back_to_one_stretch_of_the_path(scene, seed):
    """On a walk the "arc" is frames scattered along the path (an interpolation split in disguise)."""
    names, w2c = _walk(seed=seed)
    train, test, info = S.offpath_split(scene, names, w2c)
    assert info["rule"] == "ball" and info["offpath"] is True
    assert info["ratio_sector"] < S.OFFPATH_MIN_RATIO <= info["ratio_ball"]
    assert len(test) == len(holdout_every(names, 8)[1]) == 15 and info["n_test"] == 15
    assert not set(train) & set(test) and sorted(train + test) == sorted(names)
    assert info["anchor"] in test and info["anchor"] == S.ball_anchor(scene, names, 0)
    assert _runs([names.index(t) for t in test], len(names), False) == 1          # one stretch of the walk
    sector = S.holdout_sector(names, _azimuth_coords(names, w2c), 15, info["start_deg"])[1]
    assert _runs([names.index(t) for t in sector], len(names), False) > 3         # what was refused
    assert (train, test) == canonical_split("sector", scene, names, w2c)


@pytest.mark.parametrize("seed", [1, 2, 3])
def test_ball_does_not_depend_on_the_world_frame(seed):
    names, w2c = _walk(seed=seed)
    scale, rot, shift = _random_similarity(seed)
    moved = _apply_similarity(w2c, scale, rot, shift)
    a, b = S.offpath_split("walk", names, w2c), S.offpath_split("walk", names, moved)
    assert a[:2] == b[:2] and a[2]["rule"] == b[2]["rule"] == "ball"
    assert abs(a[2]["ratio_ball"] - b[2]["ratio_ball"]) < 1e-6
    assert abs(a[2]["ratio_sector"] - b[2]["ratio_sector"]) < 1e-6


def test_scene_with_no_offpath_arm_says_so():
    names, w2c, _ = _ring(n=16, jitter=0.01)          # 2 test images: nothing can be far from the path
    train, test, info = S.offpath_split("tiny", names, w2c)
    assert info["offpath"] is False and len(test) == 2
    best = max(info["ratio_sector"], info["ratio_ball"])
    assert best < S.OFFPATH_MIN_RATIO
    assert info["ratio_" + info["rule"]] == best


def test_ball_anchor_is_pinned_and_seeded():
    names = [f"f_{i:04d}.jpg" for i in range(120)]
    assert S.ball_anchor("walk", names, 0) == "f_0047.jpg"      # known answer: a change moves every ball split
    assert S.ball_anchor("walk", list(reversed(names)), 0) == "f_0047.jpg"
    assert len({S.ball_anchor("walk", names, s) for s in range(20)}) > 10


def test_offpath_ratio_known_answers():
    names = [f"l_{i:02d}" for i in range(12)]          # cameras 1 unit apart on a line
    up = np.array([0.0, 1.0, 0.0])
    w2c = np.stack([_look_at(np.array([float(i), 0, 0]), np.array([float(i), 0, 1.0]), up) for i in range(12)])
    assert S.offpath_ratio(names, w2c, {names[5]}) == 1.0                 # between two neighbours
    assert S.offpath_ratio(names, w2c, set(names[3:8])) == 2.0            # distances 1,2,3,2,1 -> median 2
    assert S.offpath_ratio(names, w2c, holdout_every(names, 8)[1]) == 1.0
    scale, rot, shift = _random_similarity(5)
    moved = _apply_similarity(w2c, scale, rot, shift)
    assert abs(S.offpath_ratio(names, moved, set(names[3:8])) - 2.0) < 1e-9
    for bad in (set(), set(names), {"not_an_image"}):
        with pytest.raises(ValueError):
            S.offpath_ratio(names, w2c, bad)
    dup = w2c.copy()
    dup[:] = w2c[0]                                                    # every camera in one spot
    with pytest.raises(ValueError):
        S.offpath_ratio(names, dup, {names[5]})


def test_holdout_ball():
    names = [f"l_{i:02d}" for i in range(12)]
    centres = np.array([[float(i), 0.0, 0.0] for i in range(12)])
    train, test = S.holdout_ball(names, centres, 3, "l_05")
    assert test == ["l_04", "l_05", "l_06"] and len(train) == 9
    assert S.holdout_ball(names, centres, 2, "l_05")[1] == ["l_04", "l_05"]      # tie at distance 1 -> by name
    assert S.holdout_ball(names, centres, 3, "l_00")[1] == ["l_00", "l_01", "l_02"]
    for kwargs in ({"n_test": 0}, {"n_test": 12}, {"anchor": "nope"}):
        args = {"n_test": 3, "anchor": "l_05", **kwargs}
        with pytest.raises(ValueError):
            S.holdout_ball(names, centres, args["n_test"], args["anchor"])
    with pytest.raises(ValueError):
        S.holdout_ball(names, centres[:, :2], 3, "l_05")


def test_mirrored_or_broken_poses_raise():
    """A determinant -1 rotation turns counter-clockwise into clockwise and would move the arc silently."""
    names, w2c, _ = _ring()
    mirrored = w2c.copy()
    mirrored[:, 0, :] *= -1                                              # flip the camera x axis
    scaled = w2c.copy()
    scaled[:, :3, :3] *= 1.1
    holes = w2c.copy()
    holes[3, 0, 3] = np.nan
    for bad in (mirrored, scaled, holes, w2c[:-1], w2c[:, :3, :]):
        with pytest.raises(ValueError):
            canonical_split("sector", "ring", names, bad)
        with pytest.raises(ValueError):
            S.offpath_ratio(names, bad, {names[0]})
    one = w2c.copy()
    one[7, 0, :] *= -1                                                   # a single mirrored camera is enough
    with pytest.raises(ValueError):
        S.offpath_split("ring", names, one)


def test_no_common_up_is_sector_undefined_and_falls_back():
    """Half the cameras held upside down: there is no shared "up", so the sector does not exist; the ball does."""
    names, mats = [], []
    for i in range(64):
        centre = np.array([i * 0.1, 0.0, 1.5])
        up = np.array([0.0, 0.0, 1.0 if i % 2 == 0 else -1.0])
        names.append(f"r_{i:03d}.jpg")
        mats.append(_look_at(centre, centre + np.array([1.0, 0.0, 0.0]), up))
    w2c = np.stack(mats)
    with pytest.raises(S.SectorUndefined):
        _azimuth_coords(names, w2c)
    assert issubclass(S.SectorUndefined, ValueError)
    train, test, info = S.offpath_split("tumble", names, w2c)
    assert info["rule"] == "ball" and info["ratio_sector"] is None and info["offpath"] is True
    assert len(test) == 8 and _runs([names.index(t) for t in test], len(names), False) == 1


GARDEN = Path(__file__).resolve().parents[1] / "data/mipnerf360/garden"


@pytest.mark.skipif(not (GARDEN / "sparse/0").exists(), reason="Mip-NeRF 360 garden not on disk")
def test_garden_lists_are_pinned():
    """The real scene every step has used so far: the rewrite must not have moved a single image."""
    import pycolmap

    rec = pycolmap.Reconstruction(str(GARDEN / "sparse/0"))
    names, mats = [], []
    for im in rec.images.values():
        m = np.eye(4)
        cfw = im.cam_from_world() if callable(im.cam_from_world) else im.cam_from_world
        m[:3, :4] = cfw.matrix()
        names.append(im.name.split("/")[-1])
        mats.append(m)
    order = np.argsort(names)
    names, w2c = [names[i] for i in order], np.stack(mats)[order]
    train, test, info = S.offpath_split("garden", names, w2c)
    assert (len(train), len(test)) == (161, 24)
    assert (test[0], test[-1]) == ("DSC07979.JPG", "DSC08135.JPG")
    assert info["rule"] == "sector" and info["offpath"] is True and info["start_deg"] == 55.0
    assert abs(info["ratio_sector"] - 1.68) < 0.01 and abs(info["ratio_ball"] - 1.67) < 0.01
    legacy = S.holdout_sector(names, _azimuth_coords(names, w2c), 24, 55.0)
    assert (train, test) == legacy == canonical_split("sector", "garden", names, w2c)
    assert abs(S.offpath_ratio(names, w2c, holdout_every(names, 8)[1]) - 1.03) < 0.01


def test_sector_needs_poses_and_known_kind():
    names, w2c, _ = _ring()
    with pytest.raises(ValueError):
        canonical_split("sector", "x", names)
    with pytest.raises(ValueError):
        canonical_split("diagonal", "x", names, w2c)
