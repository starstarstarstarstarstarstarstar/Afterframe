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
