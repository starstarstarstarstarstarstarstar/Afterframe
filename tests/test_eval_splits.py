import math
import random

import pytest

from afterframe.eval import splits as S


def names(n):
    return [f"IMG_{i:04d}.JPG" for i in range(n)]


def centres(ns):
    return {n: (math.cos(2 * math.pi * i / len(ns)) * 3, 0.0, math.sin(2 * math.pi * i / len(ns)) * 3)
            for i, n in enumerate(ns)}


def check(ns, tr, te):
    assert set(tr).isdisjoint(te) and set(tr) | set(te) == set(ns)
    assert tr == sorted(tr) and te == sorted(te) and tr and te


def test_every_known_answer():
    ns = names(185)
    tr, te = S.holdout_every(ns, 8)
    check(ns, tr, te)
    assert len(te) == 24 and te[0] == ns[0] and te[1] == ns[8]


def test_even_and_sector_same_count_property():
    rnd = random.Random(0)
    for _ in range(40):
        n = rnd.randint(20, 200)
        ns = names(n)
        rnd.shuffle(ns)
        k = rnd.randint(3, n // 3)
        c = centres(sorted(ns))
        a = S.holdout_even(ns, k)
        b = S.holdout_sector(ns, c, k, rnd.uniform(0, 360))
        check(ns, *a)
        check(ns, *b)
        assert len(a[1]) == len(b[1]) == k


def test_sector_is_contiguous_in_azimuth():
    ns = names(60)
    tr, te = S.holdout_sector(ns, centres(ns), 10, 0.0)
    idx = sorted(ns.index(t) for t in te)
    assert idx == list(range(idx[0], idx[0] + 10))  # contiguous on the ring starting at azimuth 0 -> idx 0..9
    assert idx[0] == 0


def test_even_is_spread():
    ns = names(100)
    _, te = S.holdout_even(ns, 10)
    ids = [ns.index(t) for t in te]
    gaps = {b - a for a, b in zip(ids, ids[1:])}
    assert gaps == {10}


def test_contiguous():
    ns = names(50)
    tr, te = S.holdout_contiguous(ns, 20, 5)
    check(ns, tr, te)
    assert tr == ns[5:25]


def test_two_pass_and_leak():
    a, b = names(10), [f"B_{i}" for i in range(5)]
    tr, te = S.two_pass(a, b)
    assert tr == sorted(a) and te == sorted(b)
    with pytest.raises(ValueError):
        S.two_pass(a, a[:2])


def test_deterministic_and_errors():
    ns = names(30)
    assert S.holdout_even(ns, 5) == S.holdout_even(list(reversed(ns)), 5)
    with pytest.raises(ValueError):
        S.holdout_even(ns, 0)
    with pytest.raises(ValueError):
        S.holdout_every(ns + [ns[0]], 8)
    with pytest.raises(ValueError):
        S.holdout_contiguous(ns, 30)
