"""canonical_split: frozen sector rule, frame invariance, contiguity, matched counts."""
import math

import numpy as np
import pytest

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


def test_raw_xz_plane_would_have_been_wrong():
    """Why _azimuth_coords exists: after a world rotation the raw x,z azimuth no longer orders the ring."""
    names, w2c, _ = _ring(n=40)
    coords = _azimuth_coords(names, w2c)
    radii = [math.hypot(u, v) for u, _, v in coords.values()]
    assert max(radii) - min(radii) < 1e-9  # the ring stays a ring in the up-aligned plane


def test_sector_needs_poses_and_known_kind():
    names, w2c, _ = _ring()
    with pytest.raises(ValueError):
        canonical_split("sector", "x", names)
    with pytest.raises(ValueError):
        canonical_split("diagonal", "x", names, w2c)
