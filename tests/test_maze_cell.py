"""Planted answers for tools/maze_cell.py (the block an endless room is made of)."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import maze_cell as mc  # noqa: E402


def room(n0=80, n1=60, wall=3):
    """A lit floor 8 x 6 m with walls round it (blocked) and one table in the middle."""
    floor = np.zeros((n0 + 20, n1 + 20), bool); blocked = np.zeros_like(floor)
    floor[10:10 + n0, 10:10 + n1] = True
    blocked[10:10 + n0, 10:10 + wall] = blocked[10:10 + n0, 10 + n1 - wall:10 + n1] = True
    blocked[10:10 + wall, 10:10 + n1] = blocked[10 + n0 - wall:10 + n0, 10:10 + n1] = True
    blocked[40:55, 32:42] = True
    return floor & ~blocked, blocked, np.ones_like(floor)


def test_block_is_the_room_inside_its_walls():
    floor, blocked, near = room()
    b = mc.best_block(floor, blocked, near)
    assert b is not None
    (i0, i1), (j0, j1) = b["i"], b["j"]
    assert 12 <= i0 <= 14 and 86 <= i1 <= 88 and 12 <= j0 <= 14 and 66 <= j1 <= 68     # just inside the 3-cell walls (search step 2)
    assert not blocked[i0, j0:j1].any() and not blocked[i1 - 1, j0:j1].any()             # no edge runs along a wall
    assert b["region"][0].any() and b["region"][-1].any() and b["region"][:, 0].any() and b["region"][:, -1].any()


def test_no_way_through_is_refused_and_a_gap_restores_it():
    blocked = np.zeros((40, 40), bool); blocked[:, 18:22] = True                         # a wall from edge to edge
    assert mc.through_region(blocked) is None
    blocked[10:20, 18:22] = False                                                        # a 1 m opening
    reg = mc.through_region(blocked)
    assert reg is not None and reg[:, 0].any() and reg[:, -1].any()
    blocked[10:20, 18:22] = True; blocked[10:13, 18:22] = False                          # a 0.3 m slit: narrower than the body (0.4 m)
    assert mc.through_region(blocked) is None
