"""The sealed-run driver behind `tools/sealed_run.sh`.

    tools/sealed_run.sh SEED [--rerun "reason"] [--resume]
    tools/sealed_run.sh --rehearsal POOLFILE SEED [--n 6] [--cap 2]      (made-up data, DEV names, a temporary repository)

Order: gates G1..G6 (nothing created, nothing fetched) -> ledger `sealed_start` -> clean `git clone --local` of THIS repository
checked out at the frozen tag -> the draw (ledger `sealed_draw`) -> per scene: fetch, evaluator cameras + masks (a failure here
replaces the scene by the next in the order, ledger `sealed_replace`) -> each method's chain writes renders -> renders.sha256 and
its sha256 in the ledger -> only then scoring (`manifest.verify` before every scene) -> the finish (table.main, report.render,
tools/check_report.py; TEST_REPORT.md exists only for bytes the checker passed; a failed finish is exit 32) -> audit pack index. Every stage leaves a marker; a finished stage is not redone. Nothing a method scored can change which scenes run:
the draw functions take no result.

Seeds come from the recipe too ("seeds": {method: [ints]}); one chain stage per (scene, method, seed). Stage commands come from a recipe (a JSON file `sealed_recipe.json` in the frozen tree, else REAL_RECIPE below, which is NOT
WIRED yet: exit 97 aborts the whole run with exit 31 and burns no scene). See docs/SEALED_RUN.md.
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from afterframe.sealed import context as C
from afterframe.sealed import draw as D
from afterframe.sealed import gates as G
from afterframe.sealed import manifest as M
from afterframe.sealed import report as RP
from afterframe.sealed import table as TB

REPO = Path(__file__).resolve().parents[2]
EXIT_NOT_WIRED, EXIT_STAGE, EXIT_POOL, EXIT_USAGE, EXIT_FINISH = 31, 30, 20, 2, 32
EXIT_CAMERAS = 41                                   # a chain stage exits 41 = "the method's own camera estimation failed"
NOT_WIRED = ["bash", "-c", "echo 'sealed recipe: this stage is not wired yet (docs/SEALED_RUN.md part D)' >&2; exit 97"]
REAL_RECIPE = {"methods": ["A1"], "seeds": {"A1": [0, 1, 2]}, "fetch": NOT_WIRED, "cameras": NOT_WIRED, "chain": NOT_WIRED, "score": NOT_WIRED}

STAGES = ("fetch", "cameras", "chain", "score")
# The ONLY names a stage inherits from the launching shell (D2). Everything else is dropped; the DEV tools obey switches read from the
# environment (A1DEV_DRY, A1DEV_REPO, A1DEV_PY), so a leftover variable would silently change what the sealed run computes.
ENV_KEEP = ("PATH", "HOME", "USER", "LOGNAME", "LANG", "LC_ALL", "LC_CTYPE", "TZ", "TMPDIR", "CUDA_HOME",
            "CUDA_VISIBLE_DEVICES", "XDG_CACHE_HOME", "TORCH_HOME")


def stage_env(base: dict, code: Path, run: Path, rehearsal: bool) -> tuple[dict, list[str]]:
    """The environment of one stage: a short list from `base`, four names set by the driver, and (rehearsal only) the made-up
    stages' STUB_* fault switches. Returns (environment, sorted names that were dropped). Pure: no os.environ in here."""
    env = {k: base[k] for k in ENV_KEEP if k in base}
    setv = {"PYTHONPATH": str(code), "PYTHONDONTWRITEBYTECODE": "1", "SEALED_RUN": "1", "AFTERFRAME_SEALED_RUN": str(Path(run).resolve())}
    env.update(setv)
    if rehearsal:
        env.update({k: v for k, v in base.items() if k.startswith("STUB_")})
    dropped = sorted(k for k in base if k not in env)
    return env, dropped


def _bad_recipe(text: str):
    """P1: why this text is not a usable recipe, or None."""
    try:
        r = json.loads(text)
    except ValueError as e:
        return f"sealed_recipe.json is not JSON ({e})"
    if not isinstance(r, dict):
        return "sealed_recipe.json is not a JSON object"
    m = r.get("methods")
    if not isinstance(m, list) or not m or not all(isinstance(x, str) and x for x in m):
        return "recipe 'methods' is missing or is not a non-empty list of strings"
    for st in STAGES:
        v = r.get(st)
        if not isinstance(v, list) or not v or not all(isinstance(x, str) and x for x in v):
            return f"recipe stage '{st}' is missing or is not a non-empty list of strings"
    return None


_TOK = re.compile(r"\{([A-Za-z_]\w*)\}")
_BASE_TOKENS = {"py", "code", "origin", "run", "run_seed"}
_SCENE_TOKENS = {"set", "scene", "scene_dir", "data_dir"}
STAGE_TOKENS = {"fetch": _BASE_TOKENS | _SCENE_TOKENS, "cameras": _BASE_TOKENS | _SCENE_TOKENS,
                "chain": _BASE_TOKENS | _SCENE_TOKENS | {"method", "seed", "render_dir"},
                "score": _BASE_TOKENS | _SCENE_TOKENS | {"methods", "runs"}}


def _bad_seeds_and_tokens(r: dict):
    """P1 (step 52f): the seeds are part of the frozen recipe, and a command may use only the tokens its stage fills."""
    seeds, methods = r.get("seeds"), r["methods"]
    if not isinstance(seeds, dict):
        return "recipe 'seeds' is missing or is not an object {method: [seeds]}"
    for m in methods:
        if m not in seeds:
            return f"recipe 'seeds' has no entry for method {m}"
    for m in seeds:
        if m not in methods:
            return f"recipe 'seeds' has an entry for {m}, which is not in 'methods'"
    for m in methods:
        v = seeds[m]
        if not isinstance(v, list) or not all(type(x) is int for x in v):
            return f"recipe seeds for {m} are not a list of integers"
        if m == "A1" and v != [0, 1, 2]:
            return f"recipe seeds for A1 are {v}; they must be exactly [0, 1, 2]"
        if m != "A1" and v not in ([0], [0, 1, 2]):
            return f"recipe seeds for {m} are {v}; they must be exactly [0] or [0, 1, 2]"
    if not any("{seed}" in t for t in r["chain"]):
        return "chain: no {seed} token in the chain command"
    for st in STAGES:
        for t in r[st]:
            for name in _TOK.findall(t):
                if name not in STAGE_TOKENS[st]:
                    return f"recipe stage '{st}' uses the token {{{name}}}, which that stage does not fill"
    return None


def preflight(origin, info: dict, rehearsal: bool) -> dict:
    """D1: read the recipe from the FREEZE COMMIT of the origin (never the working tree) and refuse, before anything is drawn or
    written, a recipe the run could never finish. `rehearsal` changes nothing here: the same checks hold for the made-up repository."""
    sha = info["freeze"]["commit"]

    def refuse(what):
        raise SystemExit_(EXIT_NOT_WIRED, f"REFUSED: preflight: {what}; nothing was drawn, nothing was written")
    rc, _ = G.git(origin, "cat-file", "-e", f"{sha}:sealed_recipe.json")
    if rc != 0:
        recipe = REAL_RECIPE
    else:
        rc, text = G.git(origin, "show", f"{sha}:sealed_recipe.json")
        if rc != 0:
            refuse("sealed_recipe.json at the freeze commit could not be read")
        bad = _bad_recipe(text)
        if bad:
            refuse(bad)
        recipe = json.loads(text)
    for st in STAGES:
        if recipe[st] == NOT_WIRED:
            refuse(f"recipe stage '{st}' is not wired (docs/SEALED_RUN.md part D)")
    for st in STAGES:
        for tok in recipe[st]:
            if tok.startswith("{code}/"):
                path = tok[len("{code}/"):]
                rc, _ = G.git(origin, "cat-file", "-e", f"{sha}:{path}")
                if rc != 0:
                    refuse(f"recipe stage '{st}' names {path}, which does not exist at the freeze commit {sha[:12]}")
    bad = _bad_seeds_and_tokens(recipe)
    if bad:
        refuse(bad)
    return recipe


STUB = r'''# REHEARSAL stub stage commands: made-up data only. Run from the clean clone, so VERSION.txt is the frozen one.
import hashlib, os, sys
from pathlib import Path
cmd, args = sys.argv[1], sys.argv[2:]
ver = Path("VERSION.txt").read_text().strip()
def w(p, text, pre="REHEARSAL made-up file, not a result\n"):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True); p.write_text(pre + text)
if cmd == "fetch":                                    # fetch SET SCENE DATA_DIR (inside the run folder)
    s, sc, data_dir = args
    if f"{s}/{sc}" in os.environ.get("STUB_FAIL_FETCH", "").split(","):
        print(f"stub fetch: {s}/{sc}: simulated download failure"); sys.exit(3)
    w(Path(data_dir) / "stub.txt", "fetched\n")
elif cmd == "cameras":                                # cameras SCENE_DIR SCENE
    d, sc = Path(args[0]), args[1]
    w(d / "cameras.txt", f"cameras of {sc}\n")
    for k in range(2):
        w(d / "masks" / f"{k}.txt", f"mask {sc} {k}\n"); w(d / "novelty" / f"{k}.txt", f"novelty {sc} {k}\n")
elif cmd == "chain":                                  # chain SCENE_DIR SCENE METHOD SEED RENDER_DIR
    d, sc, m, sd, rd = Path(args[0]), args[1], args[2], args[3], Path(args[4])
    tag = f"{d.name.replace('__', '/', 1)}:{m}:{sd}"
    if os.environ.get("STUB_CAM_FAIL") == tag:        # the method's own camera estimation failed (exit 41)
        print(f"stub chain: {tag}: simulated camera estimation failure"); sys.exit(41)
    if os.environ.get("STUB_CHAIN_FAIL") == tag:      # any other failure: no renders
        print(f"stub chain: {tag}: simulated failure"); sys.exit(1)
    for k in range(3):
        w(rd / f"{k:03d}.render", f"render {sc} {m} s{sd} {k} code={ver}\n")
elif cmd == "score":                                  # score SCENE_DIR RUNS  (RUNS = A1:0,A1:1,A2:0; the NEW score.json schema, made-up numbers < 60)
    import json
    d = Path(args[0]); out = {}
    key = d.name.replace("__", "/", 1)
    def hx(b): return hashlib.sha256(b).hexdigest()
    def block(base, lp):
        off = {f"band{k}": {"psnr": base - 0.5 * k, "lpips": lp, "n_images": 3} for k in range(5)}
        off["primary"] = {"psnr": base, "lpips": lp, "n_images": 3}
        return {"off_path": off, "on_path": {"band0": {"psnr": base + 3, "lpips": lp, "n_images": 3}}}
    hs = hx(key.encode())
    for i, nm in enumerate(("floor", "N0", "N1", "N1x4")):
        out[nm] = block(10 + 2 * i + int(hs[:3], 16) / 997, 0.6 - 0.02 * i)
    for pair in (args[1].split(",") if len(args) > 1 and args[1] else []):
        m, _, sd = pair.partition(":"); sd = int(sd)
        rdir = d / "renders" / m / f"s{sd}"
        if rdir.exists():
            h = hx(b"".join(p.read_bytes() for p in sorted(rdir.glob("*"))))
            out.setdefault(m, {"seeds": {}})["seeds"][str(sd)] = block(25 + sd + int(h[:3], 16) / 397, 0.2 + int(h[3:6], 16) / 19997)
    if os.environ.get("STUB_BAD_SCORE") == key:
        del out["floor"]
    w(d / "score.json", json.dumps(out) + "\n", "# REHEARSAL made-up file, not a result\n")
'''
STUB_RECIPE = {"methods": ["A1", "A2"], "seeds": {"A1": [0, 1, 2], "A2": [0]},
               "fetch": ["{py}", "stub.py", "fetch", "{set}", "{scene}", "{data_dir}"],
               "cameras": ["{py}", "stub.py", "cameras", "{scene_dir}", "{scene}"],
               "chain": ["{py}", "stub.py", "chain", "{scene_dir}", "{scene}", "{method}", "{seed}", "{render_dir}"],
               "score": ["{py}", "stub.py", "score", "{scene_dir}", "{runs}"]}


def write_test_rows(run_dir, pairs):
    """The overlay of TEST rows (registry.sealed_row_template) inside the run folder; read only through the door."""
    from afterframe.ingest import registry
    C.write_overlay(run_dir, [tuple(p) for p in pairs if p[0] in registry._KIND], registry.sealed_row_template)


def say(msg):
    print(msg, flush=True)


def keyof(pair) -> str:
    return f"{pair[0]}__{pair[1]}"


def read_json(p):
    return json.loads("\n".join(l for l in Path(p).read_text().splitlines() if not l.startswith("#")))


def write_atomic(p, text):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp"); tmp.write_text(text); os.replace(tmp, p)


class Run:
    def __init__(self, origin, folder: Path, seed: int, rehearsal: bool, n: int, cap: int, pool, info: dict):
        self.origin, self.run, self.seed, self.rehearsal, self.n, self.cap = Path(origin), Path(folder), seed, rehearsal, n, cap
        self.pool, self.info = pool, info
        self.code = self.run / "code"
        self.hdr = "# REHEARSAL: made-up data, not a result" if rehearsal else f"# SEALED RUN seed {seed}"
        self.statep = self.run / "state.txt"
        self.camfp = self.run / "camera_failures.json"

    # ------------------------------------------------------------------------------------------------ state
    def load_state(self):
        if self.statep.exists():
            return read_json(self.statep)
        return None

    def save_state(self, st):
        write_atomic(self.statep, self.hdr + "\n" + json.dumps(st, indent=1) + "\n")

    def camera_failure(self, entry, drop=None):
        """The one-entry-per-failed-camera-run list (atomic). A (scene, method, seed) is never listed twice; `drop` removes one."""
        cur = json.loads(self.camfp.read_text()) if self.camfp.exists() else []
        ident = lambda e: (e["scene"], e["method"], e["seed"])
        if drop:
            cur = [e for e in cur if ident(e) != tuple(drop)]
        if entry:
            cur = [e for e in cur if ident(e) != ident(entry)] + [entry]
        write_atomic(self.camfp, json.dumps(cur, indent=1) + "\n")

    def marker(self, key, stage):
        return self.run / "markers" / key / f"{stage}.txt"

    def done(self, key, stage):
        p = self.marker(key, stage)
        return read_json(p) if p.exists() else None

    def mark(self, key, stage, status, reason=""):
        write_atomic(self.marker(key, stage), self.hdr + "\n" + json.dumps({"status": status, "reason": reason}) + "\n")

    # ------------------------------------------------------------------------------------------------ commands
    def fill(self, tmpl, pair=None, method=None, methods=None, seed=None, runs=None):
        """{seed} is the METHOD's seed (chain only); the run's own draw seed is {run_seed}. {runs} = surviving `method:seed` pairs."""
        v = dict(py=sys.executable, code=str(self.code), origin=str(self.origin), run=str(self.run), run_seed=str(self.seed))
        if pair:
            v.update({"set": pair[0], "scene": pair[1], "scene_dir": str(self.run / "scenes" / keyof(pair)),
                      "data_dir": str(C.SealedContext(self.run.resolve()).data_dir(f"{pair[0]}/{pair[1]}"))})
        if method:
            v["method"] = method
        if seed is not None:
            v["seed"] = str(seed)
            if pair and method:
                v["render_dir"] = str(self.run / "scenes" / keyof(pair) / "renders" / method / f"s{seed}")
        out = []
        for t in tmpl:
            if t == "{methods}":
                out += list(methods or [])
            elif t == "{runs}":
                if runs:
                    out.append(",".join(f"{m}:{s}" for m, s in runs))
            else:
                out.append(t.format_map(v))
        return out

    def exec(self, key, stage, tmpl, pair=None, method=None, methods=None, clean=None, seed=None, runs=None) -> tuple[int, str]:
        """Run one stage command in the clean clone. Returns (exit code, last line of output)."""
        if clean and Path(clean).exists():
            shutil.rmtree(clean)                      # a stage that was interrupted is redone from nothing
        log = self.run / "logs" / f"{key}__{stage}.log"
        log.parent.mkdir(parents=True, exist_ok=True)
        env, _ = stage_env(dict(os.environ), self.code, self.run, self.rehearsal)
        cmd = self.fill(tmpl, pair, method, methods, seed, runs)
        r = subprocess.run(cmd, cwd=self.code, env=env, capture_output=True, text=True)
        log.write_text(self.hdr + "\n$ " + " ".join(cmd) + f"\n{r.stdout}{r.stderr}[exit {r.returncode}]\n")
        last = (r.stdout + r.stderr).strip().splitlines()[-1:] or [""]
        return r.returncode, last[0]

    def hook_die(self, pair, stage):
        """Rehearsal-only test hook: die after the stage command finished and before its marker is written."""
        if self.rehearsal and os.environ.get("SEALED_DIE_MID") == f"{pair[0]}/{pair[1]}:{stage}":
            say(f"REHEARSAL hook: process killed in stage {stage} of {pair[0]}/{pair[1]} (exit 137, no marker)")
            os._exit(137)

    # ------------------------------------------------------------------------------------------------ stages
    def start(self, resume: bool):
        if not resume:
            self.run.mkdir(parents=True, exist_ok=False)
            G.ledger_append(self.origin, {"kind": "sealed_start", "seed": self.seed, "rerun": self.info["rerun"],
                                          "reason": self.info.get("reason"), "folder": self.run.name,
                                          "freeze_sha256": self.info["freeze"]["sha256"], "commit": self.info["freeze"]["commit"],
                                          "rehearsal": self.rehearsal, "n": self.n, "cap": self.cap})
            r = subprocess.run(["git", "clone", "--local", "--quiet", str(self.origin), str(self.code)], capture_output=True, text=True)
            if r.returncode:
                raise SystemExit(f"git clone --local failed: {r.stderr.strip()}")
            G.git(self.code, "-c", "advice.detachedHead=false", "checkout", "--quiet", self.info["freeze"]["tag"])
            if self.rehearsal and os.environ.get("SEALED_TOUCH_AFTER_CLONE"):     # a working-tree edit after the tag
                f, _, text = os.environ["SEALED_TOUCH_AFTER_CLONE"].partition("=")
                (self.origin / f).write_text(text + "\n")
                say(f"REHEARSAL hook: {f} in the working tree changed to {text!r} after the clone")
        rc, head = G.git(self.code, "rev-parse", "HEAD")
        if head != self.info["freeze"]["commit"]:
            raise SystemExit(f"the clone's HEAD {head[:12]} is not the frozen commit")
        say(f"clone at the frozen commit {head[:12]} ({self.info['freeze']['tag']}) in {self.code}")
        if not resume:                                  # what the stages inherit: names and values kept, names only of what was dropped
            env, dropped = stage_env(dict(os.environ), self.code, self.run, self.rehearsal)
            setn = ("PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "SEALED_RUN", "AFTERFRAME_SEALED_RUN")
            write_atomic(self.run / "env.json", json.dumps({"kept": {k: v for k, v in env.items() if k not in setn},
                                                            "set": {k: env[k] for k in setn}, "dropped": dropped}, indent=1) + "\n")

    def load_recipe(self):
        p = self.code / "sealed_recipe.json"
        r = json.loads(p.read_text()) if p.exists() else REAL_RECIPE
        return r

    def prepare(self, pair, recipe, st) -> tuple[bool, str]:
        key = keyof(pair)
        for stage in ("fetch", "cameras"):
            m = self.done(key, stage)
            if m and m["status"] == "done":
                continue
            rc, last = self.exec(key, stage, recipe[stage], pair)
            if rc == 97:
                raise SystemExit_(EXIT_NOT_WIRED, f"REFUSED: recipe stage '{stage}' is not wired (see docs/SEALED_RUN.md part D); no scene was replaced")
            if rc != 0:
                self.mark(key, stage, "failed", last)
                return False, f"{stage} failed: {last}"
            self.hook_die(pair, stage)
            self.mark(key, stage, "done")
        return True, ""

    def run_stages(self, resume: bool) -> int:
        recipe = self.load_recipe()
        st = self.load_state()
        if st is not None:                               # D3: an older run's seedless marker cannot be read as a per-seed one
            bad = [k for k in st.get("method_failed", {}) if not (len(k.split(":")) == 3 and k.split(":")[2].isdigit())]
            if bad:
                raise SystemExit_(EXIT_STAGE, f"REFUSED: resume: state holds a seedless failure marker ({bad[0]}); this driver writes "
                                              f"<set>/<scene>:<method>:<seed> only; nothing was rewritten")
        order = D.order_of(self.seed, self.pool)
        if st is None:
            first = D.draw(self.seed, self.pool, self.cap, self.n)
            st = {"seed": self.seed, "rehearsal": self.rehearsal, "initial": first, "active": [list(p) for p in first],
                  "failed": {}, "replacements": [], "method_failed": {}}
            self.save_state(st)
            G.ledger_append(self.origin, {"kind": "sealed_draw", "run": self.run.name, "seed": self.seed, "scenes": first})
            write_test_rows(self.run, first)             # the rows are written only for scenes the ledger now names
            say(f"draw seed {self.seed}: " + ", ".join(f"{a}/{b}" for a, b in first))
        else:
            say("resuming: state read from " + str(self.statep))
            write_test_rows(self.run, st["active"])      # idempotent: a crash between the ledger line and the rows is repaired
        # 1. fetch + cameras, with replacement
        while True:
            pending = [tuple(p) for p in st["active"] if not ((self.done(keyof(p), "cameras") or {}).get("status") == "done")]
            if not pending:
                break
            pair = pending[0]
            ok, why = self.prepare(pair, recipe, st)
            if ok:
                say(f"prepared {pair[0]}/{pair[1]}")
                continue
            st["active"] = [p for p in st["active"] if tuple(p) != pair]
            st["failed"][f"{pair[0]}/{pair[1]}"] = why
            failed = [tuple(x.split("/", 1)) for x in st["failed"]]
            repl = D.next_after(order, [tuple(p) for p in st["active"]], failed, self.cap)
            st["replacements"].append({"failed": list(pair), "reason": why, "replacement": list(repl) if repl else None})
            if repl:
                st["active"].append(list(repl))
            self.save_state(st)
            G.ledger_append(self.origin, {"kind": "sealed_replace", "run": self.run.name, "failed": list(pair), "reason": why,
                                          "replacement": list(repl) if repl else None})
            if repl:
                write_test_rows(self.run, [repl])
            say(f"REPLACED {pair[0]}/{pair[1]} ({why}) by " + (f"{repl[0]}/{repl[1]}" if repl else "nothing (order used up)"))
        # 2. chains: one stage per (scene, method, seed), recipe order, seeds in list order
        if not self.camfp.exists():
            write_atomic(self.camfp, "[]\n")
        for p in st["active"]:
            pair = tuple(p); key = keyof(pair); sid = f"{pair[0]}/{pair[1]}"
            for m in recipe["methods"]:
                for sd_ in recipe["seeds"][m]:
                    stage = f"chain:{m}:s{sd_}"
                    if self.done(key, stage):
                        continue
                    sd = self.run / "scenes" / key
                    rdir = sd / "renders" / m / f"s{sd_}"
                    rc, last = self.exec(key, stage, recipe["chain"], pair, m, clean=rdir, seed=sd_)
                    if rc == 97:
                        raise SystemExit_(EXIT_NOT_WIRED, "REFUSED: recipe stage 'chain' is not wired (docs/SEALED_RUN.md part D)")
                    made = list(rdir.glob("**/*")) if rdir.exists() else []
                    mk = f"{sid}:{m}:{sd_}"
                    if rc != 0 or not any(f.is_file() for f in made):
                        reason = ("cameras: " if rc == EXIT_CAMERAS else "chain: ") + (last or "no renders")
                        if rc == EXIT_CAMERAS:
                            self.camera_failure({"scene": sid, "method": m, "seed": sd_, "reason": reason,
                                                 "log": (Path("logs") / f"{key}__{stage}.log").as_posix()})
                        st["method_failed"][mk] = reason
                        self.save_state(st)
                        self.hook_die(pair, stage)
                        self.mark(key, stage, "failed", reason)
                        say(f"method {m} seed {sd_} failed on {sid} (scored as the floor by part 2): {reason}")
                        continue
                    if mk in st["method_failed"]:        # an earlier attempt failed, this one made files: the old failure is void
                        del st["method_failed"][mk]
                        self.save_state(st)
                        self.camera_failure(None, drop=(sid, m, sd_))
                    self.hook_die(pair, stage)
                    self.mark(key, stage, "done")
            say(f"chains done {pair[0]}/{pair[1]}")
        # 3. hash before score
        if not (self.run / M.NAME).exists():
            sha = M.write(self.run, self.origin, self.hdr)
            say(f"renders.sha256 written, sha256 {sha} appended to the ledger")
        if self.rehearsal and os.environ.get("SEALED_STOP_AFTER") == "manifest":
            say("REHEARSAL hook: stopping after the manifest (exit 0)")
            return 0
        # 4. score
        scores = {}
        for p in st["active"]:
            pair = tuple(p); key = keyof(pair)
            try:
                M.verify(self.run, self.origin)
            except M.ManifestRefusal as e:
                G.ledger_append(self.origin, {"kind": "sealed_refused", "run": self.run.name, "code": e.code, "line": e.line})
                raise SystemExit_(e.code, e.line)
            sd = self.run / "scenes" / key
            if not self.done(key, "score"):
                runs = [(m, x) for m in recipe["methods"] for x in recipe["seeds"][m] if f"{pair[0]}/{pair[1]}:{m}:{x}" not in st["method_failed"]]
                ms = [m for m in recipe["methods"] if any(r[0] == m for r in runs)]
                rc, last = self.exec(key, "score", recipe["score"], pair, methods=ms, runs=runs)
                if rc == 97:
                    raise SystemExit_(EXIT_NOT_WIRED, "REFUSED: recipe stage 'score' is not wired (docs/SEALED_RUN.md part D)")
                if rc != 0:
                    self.mark(key, "score", "failed", last)
                    say(f"scoring failed on {pair[0]}/{pair[1]}: {last}")
                    continue
                self.mark(key, "score", "done")
            scores[f"{pair[0]}/{pair[1]}"] = read_json(sd / "score.json")
            say(f"scored {pair[0]}/{pair[1]}")
        sha = M.verify(self.run, self.origin)
        self.finish(st, recipe, scores, sha)
        G.ledger_append(self.origin, {"kind": "sealed_done", "run": self.run.name, "folder": self.run.name, "seed": self.seed,
                                      "scored": len(scores)})
        return 0

    def fail_finish(self, code, line):
        """A failed finish: one ledger line `sealed_finish_failed` (no sealed_done), exit EXIT_FINISH. Resumable: every stage is marked done."""
        G.ledger_append(self.origin, {"kind": "sealed_finish_failed", "run": self.run.name, "code": code, "line": line})
        shown = line[len("REFUSED: "):] if line.startswith("REFUSED: ") else line
        raise SystemExit_(EXIT_FINISH, f"REFUSED: finish: {shown}")

    def finish(self, st, recipe, scores, sha):
        """a. table.main -> RUN/table; b. report.render -> docs/TEST_REPORT.md.pending; c. tools/check_report.py on it (output ->
        docs/check_report.txt); d. only if c passed, the pending file takes the name TEST_REPORT.md; e. RUN_RECORD.md. The code that runs
        here is the launching checkout's (docs/SEALED_SCORE.md, D8)."""
        idx = []
        for p in st["active"]:
            sd = Path("scenes") / keyof(p)
            for sub_ in ("renders", "masks", "novelty"):
                idx += sorted(q.relative_to(self.run).as_posix() for q in (self.run / sd / sub_).glob("**/*") if q.is_file())
        write_atomic(self.run / "audit" / "index.txt", self.hdr + "\n" + "\n".join(idx) + "\n")
        tdir, docs = self.run / "table", self.run / "docs"
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            rc = TB.main(["--run", str(self.run), "--out", str(tdir)])
        if rc != 0:
            self.fail_finish(rc, (err.getvalue().strip().splitlines() or [f"table exit {rc}"])[-1])
        try:
            text = RP.render(TB.build(self.run))
        except (TB.Refusal, ValueError) as e:
            self.fail_finish(TB.EXIT_REFUSED, getattr(e, "line", f"REFUSED: {e}"))
        pending = docs / "TEST_REPORT.md.pending"
        write_atomic(pending, text)
        chk = subprocess.run([sys.executable, str(REPO / "tools" / "check_report.py"), str(pending), "--table", f"test={tdir / 'test_table.json'}",
                              "--sealed-manifest", str(self.run / M.NAME), "--prereg", str(self.code / "docs" / "PREREG.md")],
                             capture_output=True, text=True, cwd=REPO)
        write_atomic(docs / "check_report.txt", chk.stdout + chk.stderr)
        last = (chk.stdout + chk.stderr).strip().splitlines()[-1:] or [""]
        if chk.returncode != 0:
            self.fail_finish(chk.returncode, f"check_report exit {chk.returncode}: {last[0]} (docs/check_report.txt)")
        os.replace(pending, docs / "TEST_REPORT.md")
        n = len(scores)
        f = self.info["freeze"]
        rec = [self.hdr, "", "# Run record (what the report does not say)", "",
               f"- seed: {self.seed}", f"- freeze: PREREG sha256 {f['sha256']}, commit {f['commit']}, tag {f['tag']}",
               f"- rerun number: {self.info['rerun']}" + (f" (reason: {self.info.get('reason')})" if self.info["rerun"] else ""),
               f"- renders.sha256: {sha}", f"- scored scenes: {n}" + ("  UNDERPOWERED (fewer than 8): no 'better' verdict" if n < 8 else ""), "",
               "## Drawn list", ""]
        rec += [f"- {a}/{b}" for a, b in st["initial"]]
        rec += ["", "## Replacements (only for a failed download or failed reference cameras)", ""]
        rec += [f"- {r['failed'][0]}/{r['failed'][1]} -> " + (f"{r['replacement'][0]}/{r['replacement'][1]}" if r["replacement"] else "none") + f": {r['reason']}"
                for r in st["replacements"]] or ["- none"]
        rec += ["", "## Methods that failed a scene (one line per scene, method, seed)", ""] + ([f"- {k}: {v}" for k, v in st["method_failed"].items()] or ["- none"])
        cams = json.loads(self.camfp.read_text()) if self.camfp.exists() else []
        rec += ["", f"camera runs that failed: {len(cams)}"] + [f"- {c['scene']}:{c['method']}:{c['seed']}: {c['reason']} (log: {c['log']})" for c in cams]
        rec += ["", f"Audit pack index: audit/index.txt ({len(idx)} paths)", f"Checker (docs/check_report.txt), last line: {last[0]}", ""]
        write_atomic(docs / "RUN_RECORD.md", "\n".join(rec))
        say(f"report: {docs / 'TEST_REPORT.md'} (checker: {last[0]})")


class SystemExit_(Exception):
    def __init__(self, code, line):
        self.code, self.line = code, line


def run_sealed(origin, seed_text, *, rerun=None, resume=False, rehearsal=False, pool=None, n=D.N, cap=D.CAP) -> int:
    """The whole command. Gates first: on any refusal nothing is created and nothing is fetched."""
    origin = Path(origin)
    pool = pool if pool is not None else D.read_pool(origin / "docs" / "DATA_SPLIT.md")
    try:
        info = G.check_all(origin, seed_text, pool, rerun, resume)
        if not rehearsal:
            from afterframe.ingest import registry
            if {tuple(p) for p in pool} != set(registry.POOL):
                raise SystemExit_(EXIT_POOL, f"REFUSED: docs/DATA_SPLIT.md pool ({len(pool)}) differs from registry.POOL ({len(registry.POOL)})")
    except G.Refusal as e:
        print(e.line, file=sys.stderr)
        return e.code
    except SystemExit_ as e:
        print(e.line, file=sys.stderr)
        return e.code
    seed = int(seed_text)
    info["reason"] = rerun
    if not (resume and not rerun):                       # a fresh launch: the recipe is judged before any folder, clone or ledger line
        try:
            preflight(origin, info, rehearsal)
        except SystemExit_ as e:
            print(e.line, file=sys.stderr)
            return e.code
    if resume and not rerun:
        folder = origin / "runs" / "sealed" / G.unfinished(origin, seed)["folder"]
    else:
        folder = origin / "runs" / "sealed" / G.run_name(seed, info["rerun"])
        if folder.exists():
            print(f"REFUSED G6: {folder} exists; a sealed run's folder is never overwritten", file=sys.stderr)
            return G.CODES["G6"]
    r = Run(origin, folder, seed, rehearsal, n, cap, pool, info)
    try:
        if info["rerun"]:
            say(f"rerun number {info['rerun']}: {rerun}")
            if not resume:
                G.ledger_append(origin, {"kind": "sealed_rerun", "seed": seed, "rerun": info["rerun"], "reason": rerun})
        r.start(resume and not rerun)
        return r.run_stages(resume and not rerun)
    except SystemExit_ as e:
        print(e.line, file=sys.stderr)
        return e.code
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:      # a broken stage: stop, the run is resumable
        print(f"STAGE ERROR: {type(e).__name__}: {e}; fix the cause and run again with --resume", file=sys.stderr)
        return EXIT_STAGE


# ------------------------------------------------------------------------------------------------- rehearsal
def read_pool_file(path) -> list[tuple[str, str]]:
    out = []
    for ln in Path(path).read_text().splitlines():
        ln = ln.strip()
        if ln and not ln.startswith("#"):
            s, _, sc = ln.partition("/")
            out.append((s, sc))
    return out


def check_rehearsal_pool(pool) -> None:
    """Refuses (exit 2) any name that is not a usable DEV registry name: a rehearsal can never touch a pool or VAL scene."""
    from afterframe.ingest import registry
    for s, sc in pool:
        try:
            r = registry.row(sc, s)
        except (ValueError, KeyError) as e:
            raise SystemExit_(EXIT_USAGE, f"REFUSED: rehearsal pool entry {s}/{sc}: {e}")
        if r["set"] != "DEV" or not r["usable"]:
            raise SystemExit_(EXIT_USAGE, f"REFUSED: rehearsal pool entry {s}/{sc} is not a usable DEV scene")


def git_ok(repo, *a):
    r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"git {' '.join(a)} failed: {r.stderr.strip()}")
    return r.stdout.strip()


def make_made_up_repo(root, pool, frozen=True, tag="freeze-rehearsal") -> Path:
    """A made-up git repository (never this one): FROZEN status line, a pool table of the given names, a stub, a recipe, a tag
    and the freeze record in its own runs/ledger.jsonl."""
    root = Path(root); root.mkdir(parents=True, exist_ok=True)
    (root / "docs").mkdir(exist_ok=True)
    status = "**Status: FROZEN 2026-01-01.** REHEARSAL made-up file." if frozen else "**Status: DRAFT: not frozen.** REHEARSAL made-up file."
    sec10 = ""
    real = REPO / "docs" / "PREREG.md"          # the verdict table the checker reads is copied, so a rehearsal report can be checked
    if real.exists():
        m = re.search(r"^## 10\. .*?(?=^## 11\. )", real.read_text(), re.M | re.S)
        sec10 = ("\n" + m.group(0)) if m else ""
    (root / "docs" / "PREREG.md").write_text(f"# PREREG (REHEARSAL, made up)\n\n{status}\n{sec10}")
    rows = ["# DATA_SPLIT (REHEARSAL, made up)", "", "| set | scene | role | status |", "|---|---|---|---|"]
    rows += [f"| {s} | {sc} | TEST pool | name only |" for s, sc in pool]
    (root / "docs" / "DATA_SPLIT.md").write_text("\n".join(rows) + "\n")
    (root / "VERSION.txt").write_text("v1\n")
    (root / "stub.py").write_text(STUB)
    (root / "sealed_recipe.json").write_text(json.dumps(STUB_RECIPE, indent=1) + "\n")
    (root / ".gitignore").write_text("data/\nruns/\n__pycache__/\n")
    git_ok(root, "init", "-q", "-b", "main")
    git_ok(root, "config", "user.email", "rehearsal@example.invalid")
    git_ok(root, "config", "user.name", "rehearsal")
    git_ok(root, "add", "-A")
    git_ok(root, "commit", "-q", "-m", "REHEARSAL made-up frozen repository")
    git_ok(root, "tag", tag)
    G.ledger_append(root, {"kind": "rehearsal_note", "note": "REHEARSAL: made-up repository, not the project's ledger"})
    if frozen:
        G.write_freeze_record(root, tag)
    return root


def sub(origin, seed, extra=(), env=None, rehearsal_n=None) -> subprocess.CompletedProcess:
    cmd = [sys.executable, "-m", "afterframe.sealed.driver", "--rehearsal-run", "--origin", str(origin), *extra, str(seed)]
    e = dict(os.environ, PYTHONPATH=str(REPO), PYTHONDONTWRITEBYTECODE="1")
    for k in ("SEALED_DIE_MID", "SEALED_STOP_AFTER", "SEALED_TOUCH_AFTER_CLONE", "STUB_FAIL_FETCH", "STUB_BAD_SCORE", "STUB_CAM_FAIL", "STUB_CHAIN_FAIL"):
        e.pop(k, None)
    e.update(env or {})
    r = subprocess.run(cmd, capture_output=True, text=True, env=e, cwd=REPO)
    for ln in (r.stdout + r.stderr).splitlines():
        say("    | " + ln)
    say(f"  exit code {r.returncode}")
    return r


def rehearse(pool_file, seed_text, root=None, n=6, cap=2) -> int:
    pool = read_pool_file(pool_file)
    try:
        check_rehearsal_pool(pool)
    except SystemExit_ as e:
        print(e.line, file=sys.stderr)
        return e.code
    seed = D.parse_seed(seed_text)
    root = Path(root) if root else REPO / "runs" / "sealed_rehearsal" / f"r{seed}-{int(time.time())}"
    origin = make_made_up_repo(root / "origin", pool)
    say(f"REHEARSAL in {root}: made-up repository, DEV names only, nothing fetched, the real ledger untouched")
    order = D.order_of(seed, pool)
    drawn = D.draw(seed, pool, cap, n)
    victim, die = f"{drawn[1][0]}/{drawn[1][1]}", drawn[2]
    nxt = D.next_after(order, drawn[:1] + drawn[2:], [drawn[1]], cap)
    say(f"drawn: {drawn}; the 2nd ({victim}) will fail its fetch and should be replaced by {nxt}; the process dies in a chain of {die}")
    extra = ["--n", str(n), "--cap", str(cap)]
    say("== 1. run, with a failed fetch, a working-tree edit after the clone, and a kill in a chain stage")
    r = sub(origin, seed_text, extra, {"STUB_FAIL_FETCH": victim, "SEALED_TOUCH_AFTER_CLONE": "VERSION.txt=v2-after-tag",
                                       "SEALED_DIE_MID": f"{die[0]}/{die[1]}:chain:A2:s0"})
    assert r.returncode == 137, r.returncode
    assert (origin / "VERSION.txt").read_text().strip() == "v2-after-tag"
    git_ok(origin, "checkout", "--", "VERSION.txt")
    say("== 2. the same seed again without a flag: G6")
    assert sub(origin, seed_text, extra).returncode == G.CODES["G6"]
    say("== 3. --resume, stopping after the manifest")
    r = sub(origin, seed_text, extra + ["--resume"], {"SEALED_STOP_AFTER": "manifest"})
    assert r.returncode == 0
    run = origin / "runs" / "sealed" / f"seed{seed}"
    f = sorted((run / "scenes").glob("*/renders/A1/s0/000.render"))[0]
    good = f.read_bytes()
    say(f"== 4. one byte of {f.relative_to(run)} changed after the manifest, then --resume")
    f.write_bytes(good[:-2] + b"X\n")
    r = sub(origin, seed_text, extra + ["--resume"])
    assert r.returncode == M.CODES["mismatch"]
    f.write_bytes(good)
    say("== 5. byte restored, --resume completes")
    assert sub(origin, seed_text, extra + ["--resume"]).returncode == 0
    versions = {l.rsplit("code=", 1)[1] for p in run.glob("scenes/*/renders/*/*/*.render") for l in p.read_text().splitlines() if "code=" in l}
    say(f"code= values written into every render of run 1: {sorted(versions)} (the working tree held v2-after-tag while it ran)")
    assert versions == {"v1"}
    say("== 6. --rerun")
    assert sub(origin, seed_text, extra + ["--rerun", "REHEARSAL: second run to show the record"]).returncode == 0
    say("== ledger of the made-up repository, in order")
    for ln in G.read_ledger(origin):
        keep = {k: v for k, v in ln.items() if k not in ("ts", "time", "commit", "freeze_sha256") and k != "scenes"}
        if "sha256" in keep:
            keep["sha256"] = keep["sha256"][:16] + "..."
        say("  " + json.dumps(keep))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="sealed_run.sh")
    ap.add_argument("seed")
    ap.add_argument("--rerun")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--rehearsal", metavar="POOLFILE")
    ap.add_argument("--rehearsal-run", action="store_true", help=argparse.SUPPRESS)
    ap.add_argument("--origin", help=argparse.SUPPRESS)
    ap.add_argument("--n", type=int, default=D.N)
    ap.add_argument("--cap", type=int, default=D.CAP)
    ap.add_argument("--root")
    a = ap.parse_args(argv)
    if a.rehearsal:
        return rehearse(a.rehearsal, a.seed, a.root, a.n if a.n != D.N else 6, a.cap if a.cap != D.CAP else 2)
    if a.rehearsal_run:
        return run_sealed(a.origin, a.seed, rerun=a.rerun, resume=a.resume, rehearsal=True, n=a.n, cap=a.cap)
    if a.origin or a.n != D.N or a.cap != D.CAP or a.root:
        print("REFUSED: --n/--cap/--origin/--root exist only for a rehearsal", file=sys.stderr)
        return EXIT_USAGE
    return run_sealed(REPO, a.seed, rerun=a.rerun, resume=a.resume)


if __name__ == "__main__":
    sys.exit(main())
