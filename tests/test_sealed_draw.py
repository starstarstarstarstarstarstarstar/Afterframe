"""Part A of step 29: the TEST draw (PREREG section 1)."""
import hashlib
import importlib.util
import inspect
from pathlib import Path

import pytest

from afterframe.ingest import registry
from afterframe.sealed import draw as D

ROOT = Path(__file__).resolve().parents[1]
POOL = sorted(registry.POOL)


def independent(seed, pool, cap=4, n=10):
    """The rule of PREREG section 1, written again from the text in ten lines."""
    walk = sorted(pool, key=lambda p: hashlib.sha256(f"{seed}:{p[0]}/{p[1]}".encode()).hexdigest())
    got, per = [], {}
    for p in walk:
        if len(got) < n and per.get(p[0], 0) < cap:
            got.append(p)
            per[p[0]] = per.get(p[0], 0) + 1
    return got


def test_known_answer_1_agrees_with_independent_rule_for_200_seeds():
    for seed in range(200):
        got = D.draw(seed, POOL)
        assert got == independent(seed, POOL)
        assert len(got) == 10 and len(set(got)) == 10
        assert all(p in registry.POOL for p in got)
        per = {}
        for s, _ in got:
            per[s] = per.get(s, 0) + 1
        assert max(per.values()) <= 4


def test_known_answer_2_different_seeds_differ():
    assert D.draw(1, POOL) != D.draw(2, POOL)
    assert len({tuple(D.draw(s, POOL)) for s in range(20)}) > 15


# Known answer 3, worked by hand. Pool a/x1 a/x2 a/x3 b/y1 b/y2 c/z1, seed 3, cap 2. sha256("3:<set>/<scene>") begins
#   b/y2 0623972b . c/z1 755898e7 . a/x1 816ea492 . a/x2 983cc214 . a/x3 a5dd3f1e . b/y1 e7913e2c
# so the order is b/y2, c/z1, a/x1, a/x2, a/x3, b/y1. With n = 5 the walk takes b/y2, c/z1, a/x1, a/x2, SKIPS a/x3 (two a's
# are in), takes b/y1.  With n = 4 it stops after a/x2.
HAND = [("a", "x1"), ("a", "x2"), ("a", "x3"), ("b", "y1"), ("b", "y2"), ("c", "z1")]


def test_known_answer_3_hand_worked_pool_with_cap():
    assert [f"{d}/{s}" for d, s in D.order_of(3, HAND)] == ["b/y2", "c/z1", "a/x1", "a/x2", "a/x3", "b/y1"]
    assert [f"{d}/{s}" for d, s in D.draw(3, HAND, per_dataset_cap=2, n=5)] == ["b/y2", "c/z1", "a/x1", "a/x2", "b/y1"]
    assert [f"{d}/{s}" for d, s in D.draw(3, HAND, per_dataset_cap=2, n=4)] == ["b/y2", "c/z1", "a/x1", "a/x2"]


def test_known_answer_4_replacement_is_next_in_order_and_cap_holds():
    order = D.order_of(3, HAND)
    taken = D.draw(3, HAND, 2, 4)
    # a/x1 fails: the walk continues after a/x2 (position 3): a/x3 is next and `a` holds only a/x2 now
    assert D.next_after(order, [t for t in taken if t != ("a", "x1")], [("a", "x1")], 2) == ("a", "x3")
    # c/z1 fails: a/x3 would be a THIRD `a` (cap 2) so it is passed over; b/y1 is next
    live = [t for t in taken if t != ("c", "z1")]
    assert D.next_after(order, live, [("c", "z1")], 2) == ("b", "y1")
    # a second failure continues further; the order can run out
    assert D.next_after(order, [("c", "z1")], [("b", "y2"), ("a", "x1"), ("a", "x2"), ("a", "x3"), ("b", "y1")], 2) is None
    # real pool, 200 seeds: replacing any one scene keeps the cap and never repeats a scene
    for seed in range(200):
        o, t = D.order_of(seed, POOL), D.draw(seed, POOL)
        for victim in t[:3]:
            live = [x for x in t if x != victim]
            r = D.next_after(o, live, [victim])
            assert r not in t and r in registry.POOL
            assert sum(1 for x in live + [r] if x[0] == r[0]) <= 4


def test_known_answer_5_pool_in_the_document_equals_the_registry():
    rows = D.read_pool(ROOT / "docs" / "DATA_SPLIT.md")
    assert len(rows) == 23
    assert set(rows) == set(registry.POOL), (sorted(rows), sorted(registry.POOL))
    spec = importlib.util.spec_from_file_location("fetch_data", ROOT / "tools" / "fetch_data.py")
    fd = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fd)
    assert {k for k, v in fd.read_roles().items() if v[0] == "TEST pool"} == set(rows)


def test_no_argument_through_which_a_result_could_reach_the_draw():
    allowed = {"seed", "pool", "per_dataset_cap", "n", "order", "taken", "failed"}
    for fn in (D.draw, D.order_of, D.next_after):
        names = set(inspect.signature(fn).parameters)
        assert names <= allowed, names
        assert not any(w in " ".join(names) for w in ("score", "result", "method", "path", "metric"))
    assert "no score, no method name, no result path" in " ".join(D.__doc__.split())


def test_seed_text_must_be_a_plain_integer():
    assert D.parse_seed("0") == 0 and D.parse_seed("20261111") == 20261111
    for bad in ("", "-3", "007", "1.5", "1e3", "abc", " 5", "5 ", "+5"):
        with pytest.raises(ValueError):
            D.parse_seed(bad)
