"""Scripted pre-check before the first sitting (PREREG section 16): every place is loaded with its assigned arm three
times in a headless browser; "ready within 30 s" each time is a pass.

python -m afterframe.study.precheck --manifest runs/study/<name>/manifest.json [--clips DIR ...] [--port 5395]

It runs on a SCRATCH copy of the study (own temp answer log, session log and private folder, deleted at the end), so a
sitting can see no trace of it: no place marked seen or started, no problem line, no screenshot. The real log files are
hashed before and after; a change exits 3. Exit 0 only if every try passed. Prints place id, arm, try and times only.
A place with nothing to show for its arm is "nothing to show (stays in the test)", not a failure."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from datetime import datetime, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path

from . import manifest, server

class _Quiet(ThreadingHTTPServer):
    def handle_error(self, request, client_address):        # a browser closing a socket must not print anything
        pass


ROOT = Path(__file__).resolve().parents[2]
TRIES = 3
READY_S = 30
NOTHING = "nothing to show (stays in the test)"


def _sha(paths):
    return {str(p): (hashlib.sha256(Path(p).read_bytes()).hexdigest() if Path(p).exists() else None) for p in paths}


def real_files(log_path) -> list[Path]:
    lp = Path(log_path)
    return [lp, lp.with_name(lp.stem + ".session.jsonl"), lp.with_name(lp.stem + ".items.jsonl"), lp.with_name(lp.stem + ".blind.jsonl")]


def run(man_path, out_path, clips=(), log_path=None, port=0, tries=TRIES, runner=None) -> int:
    """Returns the exit code. `runner(base, places, tries)` -> list of {id, arm, try, ms, state} (tests may pass a fake)."""
    mp = Path(man_path)
    man = manifest.load(mp)
    log_path = Path(log_path) if log_path else mp.parent / "answers.jsonl"
    before = _sha(real_files(log_path))
    scratch = Path(tempfile.mkdtemp(prefix="afterframe_precheck_"))
    srv = None
    try:
        study = server.Study(man, scratch / "answers.jsonl", scratch / "private", demo=True, key="precheck", clip_dirs=clips,
                             preflight_path=scratch / "preflight.jsonl")
        arm_of = {d["place"]: d["arm"] for d in study.design}
        todo, results = [], []
        for p in man["places"]:
            arm = arm_of[p["id"]]
            if arm in p["nothing_to_show"]:
                results.append({"id": p["id"], "arm": arm, "try": 0, "ready_ms": None, "result": NOTHING})
            else:
                todo.append({"id": p["id"], "arm": arm})
        srv = _Quiet(("127.0.0.1", port), server.make_handler(study))
        srv.daemon_threads = True
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{srv.server_address[1]}"
        got = (runner or _node_runner)(base, todo, tries)
        for g in got:
            ok = g["state"] == "running" and g["ms"] <= READY_S * 1000
            reason = None
            if not ok:
                reason = _reason(study, g)
            results.append({"id": g["id"], "arm": g["arm"], "try": g["try"], "ready_ms": g["ms"] if ok else None,
                            "result": "pass" if ok else "fail", **({"reason": reason} if reason else {})})
    finally:
        if srv:
            srv.shutdown()
            srv.server_close()
        shutil.rmtree(scratch, ignore_errors=True)
    outp = Path(out_path)
    outp.parent.mkdir(parents=True, exist_ok=True)
    with open(outp, "w") as f:
        for r in results:
            f.write(json.dumps({**r, "wall_time": datetime.now(timezone.utc).isoformat()}, sort_keys=True) + "\n")
    for r in results:
        print(f"{r['id']} {r['arm']} " + (r["result"] if r["result"] == NOTHING else f"try {r['try']} " + (
            f"ready {r['ready_ms']} ms" if r["result"] == "pass" else "FAILED")))
    if _sha(real_files(log_path)) != before:
        print("REAL LOG CHANGED")
        return 3
    return 0 if all(r["result"] in ("pass", NOTHING) for r in results) else 1


def _reason(study, g):
    ev = [x for x in study._session_events() if x.get("place") == g["id"] and x.get("event") == "explore_problem"]
    return ev[-1]["reason"] if ev else ("no ready within 30 s" if g["state"] == "timeout" else "not ready in time")


def _node_runner(base, places, tries):
    cmd = ["taskset", "-c", "0-3", "nice", "-n", "10", "node", str(ROOT / "tools" / "study_precheck.mjs"), "--base", base,
           "--tries", str(tries), "--places", json.dumps(places)]
    p = subprocess.run(cmd, capture_output=True, text=True, cwd=ROOT, env={**os.environ})
    if p.returncode == 2 or "BROWSER_START_FAILED" in p.stderr:
        sys.stderr.write(p.stderr)
        raise SystemExit(2)
    return [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--out", default=str(ROOT / "runs" / "study" / "precheck.jsonl"))
    ap.add_argument("--clips", action="append", default=[])
    ap.add_argument("--log", help="the real answer log whose files must stay byte-identical (default beside the manifest)")
    ap.add_argument("--port", type=int, default=0, help="scratch server port on 127.0.0.1 (0 = any free port)")
    a = ap.parse_args(argv)
    sys.exit(run(a.manifest, a.out, a.clips, a.log, a.port))


if __name__ == "__main__":
    main()
