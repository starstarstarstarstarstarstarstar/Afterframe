"""The TEST draw, exactly PREREG section 1.

`draw`, `order_of` and `next_after` take a seed and a list of (set, scene) NAMES and nothing else: no score, no method
name, no result path. There is no argument through which a result could reach the draw, so a scene can never be
swapped because a method did badly on it (tests/test_sealed_draw.py asserts the signatures).

Replacement rule (a decision of this step, PREREG section 1 says only "replaced by the next in the order"): the walk
that produced the list simply continues. `next_after` starts after the furthest position in the order that was ever
taken or failed, and returns the first scene whose dataset holds fewer than the cap among the LIVE (not failed) scenes.
A scene skipped earlier because its dataset was full is not revisited.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

CAP = 4
N = 10
SPLIT_DOC = Path(__file__).resolve().parents[2] / "docs" / "DATA_SPLIT.md"


def _key(seed: int, pair) -> str:
    return hashlib.sha256(f"{seed}:{pair[0]}/{pair[1]}".encode()).hexdigest()


def order_of(seed: int, pool) -> list[tuple[str, str]]:
    """The whole pool sorted by sha256(f"{seed}:{set}/{scene}") hex ascending."""
    return sorted((tuple(p) for p in pool), key=lambda p: (_key(seed, p), p))


def draw(seed: int, pool, per_dataset_cap: int = CAP, n: int = N) -> list[tuple[str, str]]:
    """Walk the order; take a scene unless `per_dataset_cap` of its dataset are already taken; stop at `n`."""
    taken: list[tuple[str, str]] = []
    count: dict[str, int] = {}
    for p in order_of(seed, pool):
        if len(taken) >= n:
            break
        if count.get(p[0], 0) >= per_dataset_cap:
            continue
        taken.append(p)
        count[p[0]] = count.get(p[0], 0) + 1
    return taken


def next_after(order, taken, failed, per_dataset_cap: int = CAP):
    """The replacement for a failed scene (download or reference cameras failed), or None when the order is used up.
    `taken` = the live scenes now (failed ones removed), `failed` = every scene that failed so far."""
    taken, failed = [tuple(t) for t in taken], {tuple(f) for f in failed}
    pos = {tuple(p): i for i, p in enumerate(order)}
    start = max([pos[t] for t in taken if t in pos] + [pos[f] for f in failed if f in pos] + [-1]) + 1
    count: dict[str, int] = {}
    for t in taken:
        count[t[0]] = count.get(t[0], 0) + 1
    for p in order[start:]:
        p = tuple(p)
        if p in failed or p in taken or count.get(p[0], 0) >= per_dataset_cap:
            continue
        return p
    return None


def read_pool(doc: Path = SPLIT_DOC) -> list[tuple[str, str]]:
    """(set, scene) of every table row of docs/DATA_SPLIT.md whose role is `TEST pool`. Reads the document only."""
    rows = []
    for line in Path(doc).read_text().splitlines():
        if not line.startswith("|"):
            continue
        c = [x.strip().strip("`") for x in line.strip().strip("|").split("|")]
        if len(c) >= 4 and c[2] == "TEST pool":
            rows.append((c[0], c[1]))
    return sorted(rows)


def parse_seed(text: str) -> int:
    """A plain integer: digits, no sign, no leading zero (so the text typed and the number hashed are the same)."""
    if not isinstance(text, str) or not re.fullmatch(r"0|[1-9][0-9]*", text):
        raise ValueError(f"seed {text!r} is not a plain integer")
    return int(text)
