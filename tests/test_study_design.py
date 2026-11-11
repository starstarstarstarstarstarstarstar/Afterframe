from collections import Counter
from itertools import combinations
from math import comb

import pytest

from afterframe.study.design import assign, min_two_sided_p

PL = [f"p{i:02d}" for i in range(16)]


def test_plan_numbers():
    assert round(min_two_sided_p(2, 2), 3) == 0.333
    assert round(min_two_sided_p(4, 4), 4) == 0.0286
    assert min_two_sided_p(4, 4) == 2 / comb(8, 4)


@pytest.mark.parametrize("seed", range(5))
def test_latin_square_properties(seed):
    t = assign(PL, seed=seed)
    assert len(t) == 16 and {r["place"] for r in t} == set(PL)
    assert Counter(r["arm"] for r in t) == {a: 4 for a in "VPXA"}
    for b in range(4):  # every block holds every arm once
        assert sorted(r["arm"] for r in t if r["block"] == b) == sorted("VPXA")
    pos = Counter((r["arm"], r["position"]) for r in t)  # every arm takes every position equally often
    assert all(pos[(a, k)] == 1 for a in "VPXA" for k in range(4))
    # sittings: consecutive blocks, even as possible, no split block
    assert Counter(r["sitting"] for r in t) == {1: 8, 2: 4, 3: 4}
    for b in range(4):
        assert len({r["sitting"] for r in t if r["block"] == b}) == 1


def test_same_seed_same_table_other_seed_other_table():  # control: proves the seed is used
    assert assign(PL, seed=3) == assign(PL, seed=3)
    assert assign(PL, seed=3) != assign(PL, seed=4)


def test_fallback_three_arms():
    t = assign([f"q{i}" for i in range(12)], arms=("V", "X", "A"), seed=1)
    assert Counter(r["arm"] for r in t) == {"V": 4, "X": 4, "A": 4}
    for b in range(4):
        assert sorted(r["arm"] for r in t if r["block"] == b) == ["A", "V", "X"]


def test_refusals():
    with pytest.raises(ValueError, match="15"):
        assign(PL[:15], seed=0)
    with pytest.raises(ValueError, match="12"):
        assign(PL[:12], seed=0)          # 3 per arm over four arms
    with pytest.raises(ValueError, match="6 places"):
        assign(PL[:6], arms=("V", "A", "X"), seed=0)
