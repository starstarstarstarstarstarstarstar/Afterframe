"""Answer log: one JSON line per answer. The truth is never written here; `join_truth` attaches it afterwards."""
from __future__ import annotations

import json
import math
from pathlib import Path

ARMS = ("V", "P", "X", "A")
KINDS = ("pointing", "map", "distance", "recognition")
FIELDS = ("participant", "place", "arm", "sitting", "question_id", "kind", "answer", "confidence",
          "response_ms", "wall_time")


def validate(row: dict) -> dict:
    for f in FIELDS:
        if f not in row or row[f] is None:
            raise ValueError(f"missing field: {f}")
    if "truth" in row:
        raise ValueError("field truth: the truth is never written to the answer log")
    for f in ("participant", "place", "question_id"):
        if not isinstance(row[f], str) or not row[f]:
            raise ValueError(f"field {f}: needs a non-empty string")
    if row["arm"] not in ARMS:
        raise ValueError(f"field arm: {row['arm']!r} not in {ARMS}")
    if row["kind"] not in KINDS:
        raise ValueError(f"field kind: {row['kind']!r} not in {KINDS}")
    s = row["sitting"]
    if isinstance(s, bool) or not isinstance(s, int) or s < 1:
        raise ValueError("field sitting: needs an integer >= 1")
    c = row["confidence"]
    if isinstance(c, bool) or not isinstance(c, int) or not 1 <= c <= 5:
        raise ValueError("field confidence: needs an integer 1..5")
    r = row["response_ms"]
    if isinstance(r, bool) or not isinstance(r, (int, float)) or not math.isfinite(r) or r < 0:
        raise ValueError("field response_ms: needs a finite number >= 0")
    w = row["wall_time"]
    if isinstance(w, bool) or not (isinstance(w, str) and w or isinstance(w, (int, float)) and math.isfinite(w)):
        raise ValueError("field wall_time: needs an ISO string or epoch seconds")
    a = row["answer"]
    if row["kind"] == "recognition" and a not in ("yes", "no", "cannot tell"):
        raise ValueError("field answer: recognition needs yes / no / cannot tell")
    if row["kind"] == "pointing" and (isinstance(a, bool) or not isinstance(a, (int, float)) or not math.isfinite(a)):
        raise ValueError("field answer: pointing needs a finite angle in degrees")
    return row


def append(path, row: dict) -> None:
    validate(row)
    with open(path, "a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


def read(path) -> list[dict]:
    rows = []
    for line in Path(path).read_text().splitlines():
        if line.strip():
            rows.append(validate(json.loads(line)))
    return rows


def join_truth(log_rows, questions) -> list[dict]:
    """Copies of the rows with `truth` attached from the generator's questions (matched on question id)."""
    by_id = {q["id"]: q for q in questions}
    out = []
    for r in log_rows:
        q = by_id.get(r["question_id"])
        if q is None:
            raise ValueError(f"field question_id: {r['question_id']!r} is not a generated question")
        if q["kind"] != r["kind"]:
            raise ValueError(f"field kind: {r['kind']!r} differs from the question's {q['kind']!r}")
        out.append({**r, "truth": q["truth"]})
    return out


# ---- items beside the answers: seen-before, opinion, ranking, problem lines (step 46) --------------------------
# One file, `<log stem>.items.jsonl`, one JSON line each. The accuracy log above is never given a new kind.
ITEM_TYPES = ("seen_before", "opinion", "ranking", "problem")
OPINION_ITEMS = (1, 2, 3)
OPINION_MAX = 7


def _wall(row):
    w = row.get("wall_time")
    if isinstance(w, bool) or not (isinstance(w, str) and w or isinstance(w, (int, float)) and math.isfinite(w)):
        raise ValueError("field wall_time: needs an ISO string or epoch seconds")


def validate_item(row: dict) -> dict:
    t = row.get("type")
    if t not in ITEM_TYPES:
        raise ValueError(f"field type: {t!r} not in {ITEM_TYPES}")
    if "truth" in row:
        raise ValueError("field truth: the truth is never written to the items log")
    need = {"seen_before": ("participant", "place", "arm", "sitting", "answer", "wall_time"),
            "opinion": ("participant", "place", "arm", "sitting", "item", "value", "wall_time"),
            "ranking": ("participant", "order", "wall_time"),
            "problem": ("place", "arm", "sitting", "reason", "partly_seen", "wall_time")}[t]
    for f in need:
        if f not in row or row[f] is None:
            raise ValueError(f"missing field: {f}")
    extra = set(row) - set(need) - {"type"} - ({"seconds_explored"} if t == "problem" else set())
    if extra:
        raise ValueError(f"field {sorted(extra)[0]}: not allowed in a {t} line")
    _wall(row)
    if "arm" in row and row["arm"] not in ARMS:
        raise ValueError(f"field arm: {row['arm']!r} not in {ARMS}")
    if "sitting" in row and (isinstance(row["sitting"], bool) or not isinstance(row["sitting"], int) or row["sitting"] < 1):
        raise ValueError("field sitting: needs an integer >= 1")
    if t == "seen_before" and row["answer"] not in ("yes", "no"):
        raise ValueError("field answer: seen_before needs yes or no")
    if t == "opinion":
        if row["item"] not in OPINION_ITEMS or isinstance(row["item"], bool):
            raise ValueError(f"field item: needs one of {OPINION_ITEMS}")
        v = row["value"]
        if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= OPINION_MAX:
            raise ValueError(f"field value: needs an integer 1..{OPINION_MAX}")
    if t == "ranking":
        o = row["order"]
        if not (isinstance(o, list) and o and len(set(o)) == len(o) and all(a in ARMS for a in o)):
            raise ValueError("field order: needs a list of distinct arm names")
    if t == "problem" and (not isinstance(row["reason"], str) or not isinstance(row["partly_seen"], bool)):
        raise ValueError("field reason / partly_seen: needs a string and a boolean")
    if t == "problem" and "seconds_explored" in row:
        sx = row["seconds_explored"]
        if isinstance(sx, bool) or not isinstance(sx, (int, float)) or not 0 <= sx <= 100000:
            raise ValueError("field seconds_explored: needs a number of seconds, 0 or more")
    return row


def append_item(path, row: dict) -> None:
    validate_item(row)
    with open(path, "a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


def read_items(path) -> list[dict]:
    p = Path(path)
    if not p.exists():
        return []
    return [validate_item(json.loads(x)) for x in p.read_text().splitlines() if x.strip()]
