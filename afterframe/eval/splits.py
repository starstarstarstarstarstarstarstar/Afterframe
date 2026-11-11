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


def _azimuth_coords(names, w2c):
    """Camera centres in a frame that does not depend on the world axes.

    The dataset's world frame is arbitrary (COLMAP does not know which way is up), so azimuth is NOT
    taken in the raw x,z plane. Up = mean of the cameras' own up directions (OpenCV axes: camera y
    points down, so up = -row 1 of the world-to-camera rotation). Zero azimuth = the direction from
    the centroid of all cameras to the first camera in sorted-name order; positive = counter-clockwise
    seen from above. Returns dict name -> (u, 0.0, v), ready for holdout_sector.
    """
    import numpy as np

    w2c = np.asarray(w2c, dtype=np.float64)
    names = list(names)
    if w2c.shape != (len(names), 4, 4):
        raise ValueError("w2c must be (len(names), 4, 4)")
    rot, t = w2c[:, :3, :3], w2c[:, :3, 3]
    centres = -np.einsum("nji,nj->ni", rot, t)
    up = -rot[:, 1, :].mean(axis=0)
    if np.linalg.norm(up) < 0.2:
        raise ValueError("cameras have no common up direction; a sector split is undefined")
    up /= np.linalg.norm(up)
    rel = centres - centres.mean(axis=0)
    rel -= np.outer(rel @ up, up)
    first = sorted(range(len(names)), key=lambda i: names[i])[0]
    e1 = rel[first]
    if np.linalg.norm(e1) < 1e-9 * (np.abs(rel).max() + 1e-30):
        raise ValueError("first camera sits on the up axis through the centroid")
    e1 = e1 / np.linalg.norm(e1)
    e2 = np.cross(up, e1)
    return {n: (float(rel[i] @ e1), 0.0, float(rel[i] @ e2)) for i, n in enumerate(names)}


def canonical_split(kind: str, scene: str, names, w2c=None, seed: int = 0, k: int = 8):
    """(train, test) for a scene. Every step calls this; nothing else builds a benchmark split.

    kind "every8": every k-th image in sorted order (interpolation).
    kind "sector": the SAME number of test images, but one contiguous azimuth sector around the mean
                   camera up axis, starting at sector_start_deg(scene, seed). Needs w2c (N,4,4, world
                   to camera, OpenCV axes, aligned with names). The result does not change if the
                   world frame is rotated, scaled or shifted.
    """
    if kind == "every8":
        return holdout_every(names, k)
    if kind == "sector":
        if w2c is None:
            raise ValueError("the sector split needs camera poses")
        n_test = len(holdout_every(names, k)[1])
        coords = _azimuth_coords(names, w2c)
        return holdout_sector(list(names), coords, n_test, float(sector_start_deg(scene, seed)))
    raise ValueError(f"unknown split kind {kind!r}")
