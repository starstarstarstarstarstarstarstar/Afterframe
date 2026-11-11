#!/usr/bin/env python3
"""Serial GPU job queue for Afterframe (standard library only).

Layout:  runs/queue/{pending,running,done,failed}/<id>.json , runs/queue/logs/<id>.log
Ledger:  runs/ledger.jsonl  (submit / start / end / BLOCKED lines)

    gpuq.py submit --name X [--no-gpu] [--timeout S] [--cwd D] [--priority high|normal|low] [--small] -- cmd ...
    gpuq.py status | wait <id> | cancel <id> | serve | pause | resume

`serve` runs one big job at a time, in order (priority, submitted, id): every normal job before any low
(and every `high` job before those: `high` is for jobs of a few minutes that unblock work; its timeout is capped at 900 s)
job, nothing pre-empted. `--small` declares < 3 GB VRAM and < 15 min: one small job may run beside the big
one (hard timeout 900 s) once the card has >= 4096 MiB free. Both declarations are enforced on the small job
itself: sampled every second, it is stopped (state failed, reason "small lane limit") above 3072 MiB. If <queue dir>/PAUSE exists nothing new starts
in either lane (running jobs finish). Before a big needs_gpu job it refuses to start while any
process that is not the queue's own child holds more than 4096 MiB of VRAM (ledger BLOCKED, once per
episode, recheck every 30 s). It never kills, signals or renices anything it did not start.
"""
import argparse
import json
import os
import signal
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GATE_MIB = 4096
SMALL_FREE_MIB = 4096
SMALL_TIMEOUT_S = 900
SMALL_LIMIT_MIB = 3072     # what `--small` declares; a small job holding more is stopped (it is our own child)
SMALL_SAMPLE_S = 1.0
PRIORITIES = ("high", "normal", "low")
HIGH_TIMEOUT_S = 900       # "high" jumps the line, so it is for short jobs only: its timeout is capped
STATES = ("pending", "running", "done", "failed")


def real_probe():
    """[(pid, MiB)] of compute processes, via nvidia-smi. [] if unavailable."""
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-compute-apps=pid,used_memory", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return []
    rows = []
    for line in out.splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 2 and parts[0].isdigit():
            try:
                rows.append((int(parts[0]), int(float(parts[1]))))
            except ValueError:
                pass
    return rows


def real_mem_probe():
    """(total_MiB, used_MiB) of GPU 0 via nvidia-smi, or None if unavailable."""
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.total,memory.used", "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=20).stdout.splitlines()[0]
        t, u = [int(float(x.strip())) for x in out.split(",")[:2]]
        return t, u
    except Exception:
        return None


def prio_rank(job):
    return {"high": 0, "normal": 1, "low": 2}.get(job.get("priority", "normal"), 1)


def descendants(pid):
    """pid plus all descendant pids, from /proc (best effort)."""
    kids = {}
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                with open(f"/proc/{d}/stat") as f:
                    s = f.read()
                ppid = int(s[s.rindex(")") + 2:].split()[1])
                kids.setdefault(ppid, []).append(int(d))
            except Exception:
                pass
    out, stack = {pid}, [pid]
    while stack:
        for c in kids.get(stack.pop(), []):
            if c not in out:
                out.add(c)
                stack.append(c)
    return out


def pid_alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


class Queue:
    def __init__(self, root=None, probe=real_probe, sleep=time.sleep, poll_s=30, sample_s=5,
                 mem_probe=real_mem_probe):
        self.root = Path(root) if root else REPO / "runs"
        self.q = self.root / "queue"
        self.ledger = self.root / "ledger.jsonl"
        self.probe, self.sleep, self.poll_s, self.sample_s = probe, sleep, poll_s, sample_s
        self.mem_probe = mem_probe
        self._children = {}      # job id -> Popen of the jobs this queue started
        self._small_thread = None
        for s in STATES + ("logs",):
            (self.q / s).mkdir(parents=True, exist_ok=True)

    # ---- helpers
    def log(self, **kw):
        kw = {"ts": round(time.time(), 3), **kw}
        with open(self.ledger, "a") as f:
            f.write(json.dumps(kw) + "\n")

    def path(self, state, jid):
        return self.q / state / f"{jid}.json"

    def find(self, jid):
        for s in STATES:
            try:
                return s, json.loads(self.path(s, jid).read_text())
            except (FileNotFoundError, json.JSONDecodeError):
                continue
        return None, None

    def list(self, state):
        jobs = []
        for p in (self.q / state).glob("*.json"):
            try:                      # the small-lane thread moves files while we list
                jobs.append(json.loads(p.read_text()))
            except (FileNotFoundError, json.JSONDecodeError):
                pass
        return sorted(jobs, key=lambda j: (prio_rank(j), j["submitted"], j["id"]))

    @property
    def pause_file(self):
        return self.q / "PAUSE"

    def paused(self):
        return self.pause_file.exists()

    def own_pids(self):
        """pids of every process tree this queue started and that is still running."""
        out = set()
        for proc in list(self._children.values()):
            if proc.poll() is None:
                out |= descendants(proc.pid)
        return out

    def move(self, job, src, dst):
        tmp = self.q / dst / f"{job['id']}.tmp"          # atomic: readers never see half a file
        tmp.write_text(json.dumps(job, indent=1))
        os.replace(tmp, self.path(dst, job["id"]))
        self.path(src, job["id"]).unlink(missing_ok=True)

    # ---- client side
    def submit(self, name, cmd, needs_gpu=True, timeout_s=86400, cwd=None, env=None,
               priority="normal", small=False):
        if priority not in PRIORITIES:
            raise ValueError(f"priority must be one of {PRIORITIES}")
        if priority == "high":
            timeout_s = min(int(timeout_s), HIGH_TIMEOUT_S)
        if small:
            timeout_s = min(int(timeout_s), SMALL_TIMEOUT_S)
        ts = time.time()
        jid = time.strftime("%Y%m%d-%H%M%S", time.gmtime(ts)) + "-" + uuid.uuid4().hex[:6]
        job = {"id": jid, "name": name, "cmd": list(cmd), "cwd": str(cwd or os.getcwd()),
               "env": env or {}, "needs_gpu": bool(needs_gpu), "timeout_s": int(timeout_s),
               "submitted": ts, "priority": priority, "small": bool(small)}
        self.path("pending", jid).write_text(json.dumps(job, indent=1))
        self.log(event="submit", id=jid, name=name, cmd=job["cmd"], needs_gpu=job["needs_gpu"],
                 lane=self.lane(job), priority=priority)
        return jid

    def cancel(self, jid):
        s, job = self.find(jid)
        if s != "pending":
            return False
        self.path("pending", jid).unlink(missing_ok=True)
        job["reason"] = "cancelled"
        self.path("failed", jid).write_text(json.dumps(job, indent=1))
        self.log(event="cancel", id=jid)
        return True

    def wait(self, jid, poll=1.0):
        while True:
            s, job = self.find(jid)
            if s is None:
                return 2
            if s == "done":
                return job.get("exit_code", 0)
            if s == "failed":
                ec = job.get("exit_code")
                return ec if isinstance(ec, int) and ec != 0 else 1
            time.sleep(poll)

    # ---- daemon side
    def recover(self):
        for job in self.list("running"):
            if job.get("pid") and pid_alive(job["pid"]):
                continue
            job["reason"] = "daemon restarted"
            self.move(job, "running", "failed")
            self.log(event="end", id=job["id"], exit_code=None, reason="daemon restarted")

    @staticmethod
    def lane(job):
        return "small" if job.get("small") else "big"

    def blocker(self, own_pids=()):
        for pid, mib in self.probe():
            if pid not in own_pids and mib > GATE_MIB:
                return pid, mib
        return None

    def run_one(self, job):
        """Run job to completion (gate already passed). Returns exit code."""
        lane = self.lane(job)
        if lane == "small":
            job["timeout_s"] = min(job["timeout_s"], SMALL_TIMEOUT_S)
        self.move(job, "pending", "running")
        logf = open(self.q / "logs" / f"{job['id']}.log", "ab")
        env = {**os.environ, **job.get("env", {})}
        env["CUDA_HOME"] = "/usr/local/cuda"
        env["PATH"] = "/usr/local/cuda/bin:" + env.get("PATH", "")
        t0 = time.time()
        try:
            proc = subprocess.Popen(["nice", "-n", "10"] + job["cmd"], cwd=job["cwd"], env=env,
                                    stdout=logf, stderr=subprocess.STDOUT, start_new_session=True)
        except Exception as e:
            logf.write(f"spawn failed: {e}\n".encode())
            job.update(exit_code=127, reason=f"spawn failed: {e}")
            self.move(job, "running", "failed")
            self.log(event="end", id=job["id"], exit_code=127, wall_s=0, peak_vram_mib=0, lane=lane,
                     priority=job.get("priority", "normal"))
            return 127
        job["pid"] = proc.pid
        self._children[job["id"]] = proc
        self.path("running", job["id"]).write_text(json.dumps(job, indent=1))
        self.log(event="start", id=job["id"], name=job["name"], pid=proc.pid, lane=lane,
                 priority=job.get("priority", "normal"))
        peak, timed_out, over, next_sample = 0, False, None, 0.0
        sample_s = min(self.sample_s, SMALL_SAMPLE_S) if lane == "small" else self.sample_s
        while proc.poll() is None:
            now = time.time()
            if now - t0 > job["timeout_s"]:
                timed_out = True
                self._kill_own(proc)
                break
            if (job["needs_gpu"] or lane == "small") and now >= next_sample:
                own = descendants(proc.pid)
                mine = sum(m for p, m in self.probe() if p in own)
                peak = max(peak, mine)
                next_sample = now + sample_s
                if lane == "small" and mine > SMALL_LIMIT_MIB:
                    # 2026-11-11: a job declared small took 7.3 GB beside a training, and the training ran
                    # out of memory. The declaration is now enforced on the small job itself.
                    over = f"small lane limit: held {mine} MiB, --small declares under {SMALL_LIMIT_MIB}"
                    logf.write((over + " - stopped by the queue; resubmit without --small\n").encode())
                    self._kill_own(proc)
                    break
            if lane == "big":
                self._small_tick()   # the small lane keeps being served while a big job runs
            time.sleep(0.2)
        rc = proc.wait()
        self._children.pop(job["id"], None)
        logf.close()
        wall = round(time.time() - t0, 2)
        job.update(exit_code=rc, wall_s=wall, peak_vram_mib=peak)
        reason = "timeout" if timed_out else over
        if reason:
            job["reason"] = reason
        self.move(job, "running", "done" if rc == 0 and not reason else "failed")
        self.log(event="end", id=job["id"], exit_code=rc, wall_s=wall, peak_vram_mib=peak,
                 lane=lane, priority=job.get("priority", "normal"),
                 **({"reason": reason} if reason else {}))
        return rc

    @staticmethod
    def _kill_own(proc):
        """Terminate ONLY the child we started (its own session/process group)."""
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        for _ in range(50):
            if proc.poll() is not None:
                return
            time.sleep(0.1)
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass

    def _small_tick(self):
        """Start the next small job if the lane is free, not paused, and >= 4096 MiB are free."""
        if self.paused() or (self._small_thread and self._small_thread.is_alive()):
            return
        small = [j for j in self.list("pending") if j.get("small")]
        if not small:
            return
        job = small[0]
        if job["needs_gpu"]:
            mem = self.mem_probe()
            if mem is None or mem[0] - mem[1] < SMALL_FREE_MIB:
                return   # waits; never fails for lack of memory
        self._small_thread = threading.Thread(target=self.run_one, args=(job,), daemon=True)
        self._small_thread.start()

    def join_small(self, timeout=None):
        t = self._small_thread
        if t:
            t.join(timeout)

    def step(self, state):
        """One scheduling decision. state is a dict carrying 'blocked_on'. Returns True if a big job ran."""
        if self.paused():
            return False
        self._small_tick()
        pending = [j for j in self.list("pending") if not j.get("small")]
        if not pending:
            state["blocked_on"] = None
            return False
        job = pending[0]
        if job["needs_gpu"]:
            b = self.blocker(self.own_pids())
            if b:
                if state.get("blocked_on") != (job["id"], b[0]):
                    state["blocked_on"] = (job["id"], b[0])
                    self.log(event="BLOCKED", id=job["id"], pid=b[0], used_mib=b[1], gate_mib=GATE_MIB,
                             lane="big", priority=job.get("priority", "normal"))
                return False
        state["blocked_on"] = None
        self.run_one(job)
        return True

    def serve(self, once=False):
        self.recover()
        state = {}
        while True:
            ran = self.step(state)
            if once:
                return
            if not ran:
                self.sleep(self.poll_s if state.get("blocked_on") else 2)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="gpuq")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("submit")
    s.add_argument("--name", required=True)
    s.add_argument("--no-gpu", action="store_true")
    s.add_argument("--timeout", type=int, default=86400)
    s.add_argument("--cwd", default=None)
    s.add_argument("--priority", choices=PRIORITIES, default="normal")
    s.add_argument("--small", action="store_true",
                   help="declares < 3 GB VRAM and < 15 min; runs beside a big job (timeout capped at 900 s)")
    s.add_argument("job_cmd", nargs=argparse.REMAINDER)
    sub.add_parser("status")
    sub.add_parser("serve")
    sub.add_parser("pause")
    sub.add_parser("resume")
    w = sub.add_parser("wait")
    w.add_argument("id")
    c = sub.add_parser("cancel")
    c.add_argument("id")
    a = ap.parse_args(argv)
    q = Queue()
    if a.cmd == "submit":
        cmd = a.job_cmd[1:] if a.job_cmd[:1] == ["--"] else a.job_cmd
        if not cmd:
            ap.error("no command given after --")
        print(q.submit(a.name, cmd, needs_gpu=not a.no_gpu, timeout_s=a.timeout, cwd=a.cwd,
                       priority=a.priority, small=a.small))
    elif a.cmd == "status":
        if q.paused():
            print("PAUSED (no new job starts; resume with `gpuq.py resume`)")
        for st in STATES:
            for j in q.list(st):
                extra = ""
                if st == "pending":
                    extra += f" [{j.get('priority', 'normal')}]"
                if j.get("small"):
                    extra += " [small]"
                extra += f" exit={j['exit_code']}" if "exit_code" in j else ""
                extra += f" ({j['reason']})" if "reason" in j else ""
                print(f"{st:8s} {j['id']} {j['name']}{extra}")
    elif a.cmd == "wait":
        return q.wait(a.id)
    elif a.cmd == "cancel":
        ok = q.cancel(a.id)
        print("cancelled" if ok else "not pending")
        return 0 if ok else 1
    elif a.cmd == "pause":
        q.pause_file.write_text(str(time.time()))
        print("paused")
    elif a.cmd == "resume":
        q.pause_file.unlink(missing_ok=True)
        print("resumed")
    elif a.cmd == "serve":
        q.serve()
    return 0


if __name__ == "__main__":
    sys.exit(main())
