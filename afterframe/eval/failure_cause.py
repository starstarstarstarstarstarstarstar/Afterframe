"""What did a failed job's log say went wrong? (step 47; PREREG section 4 "Produces no model" and "Out of memory beside
company is the machine's failure".)

    python -m afterframe.eval.failure_cause LOG [LOG ...]      one line per log: kind, others_mib, line

`classify(log_text, reason=None) -> {kind, others_mib, holders, line}` with kind one of
  oom_environment  torch.OutOfMemoryError whose own message lists OTHER processes holding MORE than 3,072 MiB together
  oom_method       the same error with the others at 3,072 MiB or less, or with no holder list at all (counts against the method)
  training_failed  the chain's `FAILED N ARM S: training` line (or a traceback out of afterframe.recon.train_*), no OOM text
  cameras_failed   `FAILED ...: only N photos registered` / `cannot read own cameras` / `RuntimeError: no reconstruction`
  scorer_failed    `FAILED ...: scoring`, or a traceback out of the evaluator (run_dev / run_scene / eval) - OURS, never the method's
  timeout          the queue's ledger reason `timeout` (passed as `reason=`) or a log line saying the job timed out
  unknown          none of the above
How the failing process is told from the others: the message of torch.OutOfMemoryError lists every process on the card as
"Process <pid> has <size> memory in use." and the failing one apart, as "Including non-PyTorch memory, this process has
<size> memory in use." (lower-case "this process", no pid). Only the capitalised "Process <pid> has" entries are the others.
Reading no file but the ones named; nothing is written.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

SMALL_LIMIT_MIB = 3072          # == tools/gpuq.py SMALL_LIMIT_MIB (tests/test_failure_cause.py asserts the two are equal)
COUNTED = ("oom_method", "training_failed")        # the kinds that count toward PREREG section 4 (c)
_HOLDER = re.compile(r"\bProcess (\d+) has ([\d.]+) (MiB|GiB) memory in use")
_UNIT = {"MiB": 1.0, "GiB": 1024.0}


def holders_in(message: str) -> list[tuple[int, float]]:
    """[(pid, MiB)] of the OTHER processes in a torch OOM message (the failing process is not listed with a pid)."""
    seen: dict[int, float] = {}
    for pid, size, unit in _HOLDER.findall(message):
        seen[int(pid)] = float(size) * _UNIT[unit]
    return sorted(seen.items())


def _line(text: str, pat: str, last=True) -> str | None:
    hit = None
    for ln in text.splitlines():
        if re.search(pat, ln):
            hit = ln.strip()
            if not last:
                break
    return hit


def classify(log_text: str, reason: str | None = None) -> dict:
    out = {"kind": "unknown", "others_mib": None, "holders": [], "line": None}
    i = log_text.rfind("OutOfMemoryError")
    if i < 0 and "CUDA out of memory" in log_text:
        i = log_text.rfind("CUDA out of memory")
    if i >= 0:
        msg = log_text[i:]
        hs = holders_in(msg)
        total = round(sum(m for _, m in hs), 2)
        out.update(kind="oom_environment" if total > SMALL_LIMIT_MIB else "oom_method", others_mib=total,
                   holders=hs, line=msg.splitlines()[0].strip()[:300])
        return out
    if reason == "timeout" or _line(log_text, r"(?i)\b(timed out|timeout expired|job timeout)\b"):
        out.update(kind="timeout", line=_line(log_text, r"(?i)timed out|timeout") or "reason: timeout")
        return out
    ln = _line(log_text, r"^FAILED \S+ \S+ \d+: training\s*$")
    if ln:
        out.update(kind="training_failed", line=ln)
        return out
    ln = _line(log_text, r"^FAILED \S+ \S+ \d+: (only \d+ photos registered|cannot read own cameras)") \
        or _line(log_text, r"RuntimeError: no reconstruction")
    if ln:
        out.update(kind="cameras_failed", line=ln)
        return out
    ln = _line(log_text, r"^FAILED \S+ \S+ \d+: scoring")
    if ln:
        out.update(kind="scorer_failed", line=ln)
        return out
    if "Traceback (most recent call last)" in log_text:
        tail = log_text[log_text.rfind("Traceback (most recent call last)"):]
        last = [x for x in tail.splitlines() if x.strip()][-1].strip()
        if re.search(r"afterframe[/.](recon|methods)[/.]train|train_gsplat|train_a\d", tail):
            out.update(kind="training_failed", line=last[:300])
        elif re.search(r"afterframe[/.](eval|moving)|run_dev|run_scene|floor_dev|dev_table", tail):
            out.update(kind="scorer_failed", line=last[:300])
        else:
            out["line"] = last[:300]
    return out


def classify_file(path, reason=None) -> dict:
    return classify(Path(path).read_text(errors="replace"), reason) | {"file": str(path)}


def describe(c: dict) -> str:
    if c["kind"] in ("oom_environment", "oom_method"):
        hs = ", ".join(f"{p}:{m:.1f}" for p, m in c["holders"]) or "none listed"
        return f"{c['kind']} others {c['others_mib']:.2f} MiB (limit {SMALL_LIMIT_MIB}; holders pid:MiB {hs})"
    return f"{c['kind']}: {c['line']}"


# ------------------------------------------------------------------------------------------------ step 58: reference state
NOT_SCOREABLE = "not scoreable: no reference geometry"
CHECK_FILE = "runs/capped_check/garden/result.txt"


def reference_state(scene: str, root=".") -> dict:
    """PREREG section 3 (draft 18:21): is this scene "not scoreable: no reference geometry"? From files only.
    Reads `<root>/runs/dev/manifest.tsv` (rows `scene arm out job when`, arm `oracle` = the all-images model; the LAST row of a scene
    is its latest attempt), that row's queue log `<root>/runs/queue/logs/<job>.log`, and `<root>/runs/capped_check/garden/result.txt`.
    Returns {state, evidence}; state is one of
      ok                      the scene's all-images model exists (ckpt.pt), or no failure is recorded: untouched
      environment_failure     the last attempt ran out of memory with MORE than 3,072 MiB beside it: re-run, not the word
      incomplete              out of memory but the message lists no other process (company unknown): nothing is inferred
      pending                 evidence (1) holds (out of memory by its own size) but the garden check file is missing or has no verdict yet
      capped_trusted          (1) holds and the check file ends `CAPPED REF CHECK PASS`: not the word
      not_scoreable           (1) holds AND the check file ends `CAPPED REF CHECK FAIL ...`
    """
    root = Path(root)
    man = root / "runs/dev/manifest.tsv"
    rows = []
    if man.is_file():
        for ln in man.read_text(errors="replace").splitlines():
            f = ln.split("\t")
            if len(f) >= 4 and f[0] == scene and f[1] == "oracle":
                rows.append(f)
    if not rows:
        return {"state": "ok", "evidence": ["no all-images training recorded"]}
    out_dir, job = rows[-1][2], rows[-1][3]
    if (root / out_dir / "ckpt.pt").is_file():
        return {"state": "ok", "evidence": [f"{out_dir}/ckpt.pt exists"]}
    log = root / "runs/queue/logs" / f"{job}.log"
    if not log.is_file():
        return {"state": "ok", "evidence": [f"no log {log.name}"]}
    c = classify_file(log)
    ev = [f"{rows[-1][2]} job {job}: {describe(c)}"]
    if c["kind"] == "oom_environment":
        return {"state": "environment_failure", "evidence": ev}
    if c["kind"] != "oom_method":
        return {"state": "ok", "evidence": ev}
    if not c["holders"]:
        return {"state": "incomplete", "evidence": ev + ["company beside the training not recorded in the log"]}
    chk = root / CHECK_FILE
    last = ""
    if chk.is_file():
        lines = [x for x in chk.read_text(errors="replace").splitlines() if x.strip()]
        last = lines[-1].strip() if lines else ""
    ev.append(f"{CHECK_FILE}: {last or 'missing'}")
    if last.startswith("CAPPED REF CHECK FAIL"):
        return {"state": "not_scoreable", "evidence": ev}
    if last.startswith("CAPPED REF CHECK PASS"):
        return {"state": "capped_trusted", "evidence": ev}
    return {"state": "pending", "evidence": ev}


def main(argv=None) -> int:
    paths = (argv if argv is not None else sys.argv[1:])
    if not paths:
        print("usage: python -m afterframe.eval.failure_cause LOG [LOG ...]")
        return 2
    for p in paths:
        if not Path(p).is_file():
            print(f"{p}: not a file")
            return 3
        print(f"{p}: {describe(classify_file(p))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
