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
