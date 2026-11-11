"""Which place goes to which arm, and when. Fixed by a seed before anything is reconstructed."""
from __future__ import annotations

import random
from math import comb

ARMS_FULL = ("V", "P", "X", "A")
MIN_PER_ARM = 4


def min_two_sided_p(n_a: int, n_b: int) -> float:
    """Smallest two-sided p an exact randomisation test can reach: 2 / C(n_a + n_b, n_a)."""
    return min(1.0, 2.0 / comb(n_a + n_b, n_a))


def assign(places, arms=ARMS_FULL, seed: int = 0, sittings: int = 3) -> list[dict]:
    """Rows {place, arm, block, position, sitting}, ordered by block then position.

    Places are shuffled by `seed` and cut into blocks of len(arms). Each block holds every arm once; the
    arms follow cyclic shifts of one seeded base order (a Latin square), the shift order reshuffled every
    len(arms) blocks, so with a multiple of len(arms) blocks every arm takes every within-block position
    equally often (otherwise the counts differ by at most one). Sittings are consecutive blocks, sizes as
    even as possible (earlier sittings take the extra block), a block is never split.
    """
    places = list(places)
    m = len(arms)
    if len(set(places)) != len(places):
        raise ValueError("duplicate place names")
    if m < 2 or len(set(arms)) != m:
        raise ValueError("arms must be at least two distinct names")
    n = len(places)
    if n % m:
        raise ValueError(f"{n} places is not a multiple of {m} arms")
    if n // m < MIN_PER_ARM:
        raise ValueError(f"{n} places over {m} arms is {n // m} per arm; at least {MIN_PER_ARM} are needed")
    n_blocks = n // m
    if not 1 <= sittings <= n_blocks:
        raise ValueError(f"{sittings} sittings for {n_blocks} blocks")
    rng = random.Random(seed)
    order = places[:]
    rng.shuffle(order)
    base = list(arms)
    rng.shuffle(base)
    shifts: list[int] = []
    while len(shifts) < n_blocks:
        cyc = list(range(m))
        rng.shuffle(cyc)
        shifts += cyc
    per, extra = divmod(n_blocks, sittings)
    sitting_of = []
    for s in range(sittings):
        sitting_of += [s + 1] * (per + (1 if s < extra else 0))
    rows = []
    for b in range(n_blocks):
        blk = order[b * m:(b + 1) * m]
        for k, place in enumerate(blk):
            rows.append({"place": place, "arm": base[(k + shifts[b]) % m], "block": b,
                         "position": k, "sitting": sitting_of[b]})
    return rows
