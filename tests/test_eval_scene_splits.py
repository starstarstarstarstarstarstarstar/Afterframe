"""Step 16: both arms of one-pass and two-pass scenes."""
import math

import numpy as np
import pytest

from afterframe.eval import scene_splits as S


def _ring(n):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    w2c = []
    for t in a:
        c2w = np.eye(4)
        c2w[:3, 3] = [4 * np.cos(t), 4 * np.sin(t), 0.0]
        w2c.append(np.linalg.inv(c2w))
    return np.array(w2c)


def test_two_pass_shared_train_and_arms():
    A = [f"frame_{i:05d}.png" for i in range(1, 41)]
    B = [f"frame_1_{i:05d}.png" for i in range(1, 31)]
    r = S.arms_two_pass("fake", A, B)
    tr_on, te_on = r["on_path"]
    tr_off, te_off = r["off_path"]
    assert tr_on == tr_off and r["info"]["shared_train"] is True
    assert te_on == sorted(A)[::8] and set(tr_on) == set(A) - set(te_on)
    assert te_off == sorted(B) and not set(te_off) & set(tr_on)


def test_two_pass_thinning_at_201_and_200():
    A = [f"frame_{i:05d}.png" for i in range(1, 41)]
    for n, k in ((200, 1), (201, 2), (400, 2), (401, 3)):
        B = [f"frame_1_{i:05d}.png" for i in range(1, n + 1)]
        r = S.arms_two_pass("fake", A, B)
        assert r["info"]["offpath_thinning_k"] == k == (1 if n <= 200 else math.ceil(n / 200))
        assert r["off_path"][1] == sorted(B)[::k]
        assert len(r["off_path"][1]) == math.ceil(n / k)


def test_two_pass_overlap_raises_and_null_passes_raise():
    A = [f"x_{i}.png" for i in range(20)]
    with pytest.raises(ValueError, match="overlap"):
        S.arms_two_pass("fake", A, A[:5] + ["y.png"])
    with pytest.raises(ValueError, match="null"):
        S.arms_two_pass("fake", None, ["a"])


def test_one_pass_arms_use_canonical_functions():
    from afterframe.eval import splits
    w2c = _ring(48)
    names = [f"DSC{i:04d}.JPG" for i in range(48)]
    r = S.arms_one_pass("fake_ring", names, w2c)
    assert r["on_path"] == splits.canonical_split("every8", "fake_ring", names, w2c)
    tr, te, info = splits.offpath_split("fake_ring", names, w2c)
    assert r["off_path"] == (tr, te) and r["info"]["rule"] == info["rule"] and r["info"]["shared_train"] is False
    assert len(r["on_path"][1]) == len(te)
