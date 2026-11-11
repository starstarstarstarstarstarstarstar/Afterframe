"""Train/test splits — pure functions over image names and camera centres.

Every function returns (train_names, test_names): disjoint, covering, sorted.
"""
from __future__ import annotations

import math


def _finish(names, test):
    names = list(names)
    if len(set(names)) != len(names):
        raise ValueError("duplicate image names")
    test = set(test)
    return sorted(n for n in names if n not in test), sorted(test)


def holdout_every(names, k: int = 8):
    """Interpolation split: every k-th image (sorted order, indices 0,k,2k..) is test."""
    if k < 2:
        raise ValueError("k must be >= 2")
    s = sorted(names)
    return _finish(s, s[::k])


def holdout_even(names, n_test: int):
    """n_test images spread evenly over the sorted sequence."""
    s = sorted(names)
    if not 0 < n_test < len(s):
        raise ValueError("n_test must be in 1..len-1")
    idx = {int((i + 0.5) * len(s) / n_test) for i in range(n_test)}
    if len(idx) != n_test:
        raise ValueError("could not place n_test distinct images")
    return _finish(s, [s[i] for i in idx])


def holdout_sector(names, centres, n_test: int, start_deg: float):
    """Same NUMBER of test images as holdout_even, but one contiguous azimuth sector.

    Azimuth (x,z plane after taking centre = mean of camera centres) is measured from start_deg;
    the n_test images with the smallest ccw offset from start_deg form the sector.
    Ties broken by name. centres: dict name -> (x,y,z) or sequence aligned with names.
    """
    names = list(names)
    if not isinstance(centres, dict):
        centres = dict(zip(names, centres))
    if not 0 < n_test < len(names):
        raise ValueError("n_test must be in 1..len-1")
    cx = sum(centres[n][0] for n in names) / len(names)
    cz = sum(centres[n][2] for n in names) / len(names)

    def off(n):
        a = math.degrees(math.atan2(centres[n][2] - cz, centres[n][0] - cx))
        return ((a - start_deg) % 360.0, n)

    ranked = sorted(names, key=off)
    return _finish(names, ranked[:n_test])


def holdout_contiguous(names, n_train: int, start: int = 0):
    """Video-style: one contiguous run of n_train frames (sorted order) is 'the footage'."""
    s = sorted(names)
    if not 0 < n_train < len(s) or not 0 <= start <= len(s) - n_train:
        raise ValueError("bad n_train/start")
    train = s[start:start + n_train]
    return _finish(s, set(s) - set(train))


def two_pass(names_a, names_b):
    """Pass A trains, pass B tests. Overlap is an error (a leak)."""
    a, b = set(names_a), set(names_b)
    if a & b:
        raise ValueError(f"passes overlap: {sorted(a & b)[:3]}")
    if not a or not b:
        raise ValueError("both passes must be non-empty")
    return sorted(a), sorted(b)


# --- the one place every step gets its lists from -------------------------------------------------

def sector_start_deg(scene: str, seed: int = 0) -> int:
    """FROZEN rule for where the held-out sector starts: a hash of the scene name and the split seed.

    Nobody picks the sector by looking at the scene. Whole degrees, 0..359.
    """
    import hashlib

    return int(hashlib.sha256(f"{scene}:{seed}".encode()).hexdigest()[:8], 16) % 360


class SectorUndefined(ValueError):
    """The cameras have no usable azimuth (no common up direction, or the reference camera sits on the axis)."""


OFFPATH_MIN_RATIO = 1.5   # frozen — docs/PREREG.md section 2


def _centres(names, w2c):
    """(centres (N,3), rotations (N,3,3)) from world-to-camera matrices. Refuses mirrored pose sets.

    A rotation with determinant -1 (an OpenGL/OpenCV axis mix-up, a mirrored world) would turn
    "counter-clockwise" into clockwise and move the held-out arc without any error, so it raises here.
    """
    import numpy as np

    w2c = np.asarray(w2c, dtype=np.float64)
    names = list(names)
    if w2c.shape != (len(names), 4, 4):
        raise ValueError("w2c must be (len(names), 4, 4)")
    if not np.isfinite(w2c).all():
        raise ValueError("w2c has NaN or infinite entries")
    rot, t = w2c[:, :3, :3], w2c[:, :3, 3]
    det = np.linalg.det(rot)
    if not np.allclose(det, 1.0, atol=1e-3):
        raise ValueError(f"w2c rotations must have determinant +1 (got {det.min():.4f}..{det.max():.4f}): "
                         "mirrored or scaled poses")
    return -np.einsum("nji,nj->ni", rot, t), rot


def _azimuth_coords(names, w2c):
    """Camera centres in a frame that does not depend on the world axes.

    The dataset's world frame is arbitrary (COLMAP does not know which way is up), so azimuth is NOT
    taken in the raw x,z plane. Up = mean of the cameras' own up directions (OpenCV axes: camera y
    points down, so up = -row 1 of the world-to-camera rotation). Zero azimuth = the direction from
    the centroid of all cameras to the first camera in sorted-name order; positive = counter-clockwise
    seen from above. Returns dict name -> (u, 0.0, v), ready for holdout_sector.
    Azimuth is the angle of camera POSITIONS around the centroid, not of viewing directions.
    """
    import numpy as np

    names = list(names)
    centres, rot = _centres(names, w2c)
    up = -rot[:, 1, :].mean(axis=0)
    if np.linalg.norm(up) < 0.2:
        raise SectorUndefined("cameras have no common up direction; a sector split is undefined")
    up /= np.linalg.norm(up)
    rel = centres - centres.mean(axis=0)
    rel -= np.outer(rel @ up, up)
    first = sorted(range(len(names)), key=lambda i: names[i])[0]
    e1 = rel[first]
    if np.linalg.norm(e1) < 1e-9 * (np.abs(rel).max() + 1e-30):
        raise SectorUndefined("first camera sits on the up axis through the centroid")
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(up, e1)
    return {n: (float(rel[i] @ e1), 0.0, float(rel[i] @ e2)) for i, n in enumerate(names)}


def _spacing(centres):
    """Median distance from a camera to its nearest other camera."""
    import numpy as np

    d = np.linalg.norm(centres[:, None] - centres[None], axis=-1)
    np.fill_diagonal(d, np.inf)
    return float(np.median(d.min(axis=1)))


def offpath_ratio(names, w2c, test) -> float:
    """How far off the training path a test list is, in units of the capture's own camera spacing.

    = median over test cameras of the distance to the nearest TRAINING camera
      / median over all cameras of the distance to the nearest other camera.
    About 1 for an every-8th split (a test camera sits between its neighbours); it grows as the test
    cameras move away from every training camera. Unchanged by rotating, shifting or scaling the world.
    """
    import numpy as np

    names = list(names)
    test = set(test)
    if not test or not test < set(names):
        raise ValueError("test must be a non-empty proper subset of names")
    centres, _ = _centres(names, w2c)
    spacing = _spacing(centres)
    if not spacing > 0:
        raise ValueError("camera spacing is zero (duplicate camera positions): off-path ratio undefined")
    is_test = np.array([n in test for n in names])
    d = np.linalg.norm(centres[is_test][:, None] - centres[~is_test][None], axis=-1).min(axis=1)
    return float(np.median(d) / spacing)


def ball_anchor(scene: str, names, seed: int = 0) -> str:
    """FROZEN rule for the centre of the fallback hold-out: a hash of the scene name and seed picks one
    image out of the sorted names. Nobody picks it by looking at the scene."""
    import hashlib

    s = sorted(names)
    return s[int(hashlib.sha256(f"{scene}:{seed}:ball".encode()).hexdigest()[:8], 16) % len(s)]


def holdout_ball(names, centres, n_test: int, anchor: str):
    """The n_test cameras nearest (in 3-D position) to the anchor camera, the anchor included.

    One compact clump of camera positions is held out: on a walk it is one stretch of the path, on a
    grid one patch. Ties broken by name. centres: (N,3) array aligned with names.
    """
    import numpy as np

    names = list(names)
    centres = np.asarray(centres, dtype=np.float64)
    if centres.shape != (len(names), 3):
        raise ValueError("centres must be (len(names), 3)")
    if not 0 < n_test < len(names):
        raise ValueError("n_test must be in 1..len-1")
    if anchor not in names:
        raise ValueError(f"anchor {anchor!r} is not one of the images")
    spacing = _spacing(centres)
    if not spacing > 0:
        raise ValueError("camera spacing is zero (duplicate camera positions)")
    d = np.linalg.norm(centres - centres[names.index(anchor)], axis=1) / spacing
    ranked = sorted(range(len(names)), key=lambda i: (round(float(d[i]), 6), names[i]))
    return _finish(names, [names[i] for i in ranked[:n_test]])


def offpath_split(scene: str, names, w2c, seed: int = 0, k: int = 8):
    """(train, test, info) — the OFF-PATH arm of a one-pass capture. FROZEN rule, docs/PREREG.md section 2.

    Same number of test images as the every-k split. Two candidate hold-outs, both fixed by a hash of the
    scene name:
      "sector": one contiguous arc of camera positions around the mean camera up axis;
      "ball":   the test-count cameras nearest to one hashed anchor camera.
    The sector is used when it exists and its off-path ratio (see offpath_ratio) is >= OFFPATH_MIN_RATIO.
    On a straight walk or a forward-facing grid the "arc" is a scatter of frames along the path (ratio
    about 1, an interpolation split in disguise); then the ball is used if ITS ratio is >= the threshold.
    If neither reaches it, the larger ratio wins (sector on a tie) and info["offpath"] is False: the
    scene has no off-path arm worth the name and every table says so.
    info = {"rule", "ratio_sector" (None if undefined), "ratio_ball", "start_deg", "anchor", "offpath",
            "n_test", "min_ratio"}.
    """
    names = list(names)
    n_test = len(holdout_every(names, k)[1])
    centres, _ = _centres(names, w2c)
    start = float(sector_start_deg(scene, seed))
    try:
        sector = holdout_sector(names, _azimuth_coords(names, w2c), n_test, start)
        r_sector = offpath_ratio(names, w2c, sector[1])
    except SectorUndefined:
        sector, r_sector = None, None
    anchor = ball_anchor(scene, names, seed)
    ball = holdout_ball(names, centres, n_test, anchor)
    r_ball = offpath_ratio(names, w2c, ball[1])
    if sector is not None and r_sector >= OFFPATH_MIN_RATIO:
        rule = "sector"
    elif r_ball >= OFFPATH_MIN_RATIO:
        rule = "ball"
    else:
        rule = "sector" if sector is not None and r_sector >= r_ball else "ball"
    train, test = sector if rule == "sector" else ball
    ratio = r_sector if rule == "sector" else r_ball
    info = {"rule": rule, "ratio_sector": r_sector, "ratio_ball": r_ball, "start_deg": start,
            "anchor": anchor, "offpath": bool(ratio >= OFFPATH_MIN_RATIO), "n_test": n_test,
            "min_ratio": OFFPATH_MIN_RATIO}
    return train, test, info


def canonical_split(kind: str, scene: str, names, w2c=None, seed: int = 0, k: int = 8):
    """(train, test) for a scene. Every step calls this; nothing else builds a benchmark split.

    kind "every8": every k-th image in sorted order (interpolation, the ON-PATH arm).
    kind "sector" (same thing: "offpath"): the OFF-PATH arm — offpath_split(...)[:2]. The SAME number of
                   test images; one contiguous arc of camera positions around the mean camera up axis,
                   starting at sector_start_deg(scene, seed); on a capture where that arc is not off the
                   path, the fallback described in offpath_split. Needs w2c (N,4,4, world to camera,
                   OpenCV axes, aligned with names). The result does not change if the world frame is
                   rotated, scaled or shifted. Call offpath_split to also get which rule was used and
                   the off-path ratio — every results table prints both.
    """
    if kind == "every8":
        return holdout_every(names, k)
    if kind in ("sector", "offpath"):
        if w2c is None:
            raise ValueError("the off-path split needs camera poses")
        return offpath_split(scene, names, w2c, seed, k)[:2]
    raise ValueError(f"unknown split kind {kind!r}")
