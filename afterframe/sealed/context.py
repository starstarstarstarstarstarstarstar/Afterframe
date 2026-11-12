"""The TEST door: the one way a drawn TEST scene is let into the evaluator's tools.

    SealedContext.from_env()          reads ONE environment variable, AFTERFRAME_SEALED_RUN = the ABSOLUTE path of a sealed run
                                      folder (<origin>/runs/sealed/<run>), and nothing else
    ctx.require("dataset/scene")      passes only if ALL of these hold, each re-read from files at call time:
        (a) the freeze happened and the code asking is the frozen code:
            a1 the code runs from this run's own clean clone, CODE_REPO == <run folder>/code (code imported from anywhere else,
               the main tree included, never opens the door)
            a2 CODE_REPO and the origin are each the top level of their own git repository (not a folder inside another one)
            a3 the origin's ledger has a freeze record, the origin's tag points at its commit, the clone's HEAD is that commit,
               the clone has no modified AND no untracked non-ignored file, its docs/PREREG.md says FROZEN and has the recorded sha256
            a4 the repository's root commit says which world this is (identity.world_kind); in the "real" world the run's
               sealed_start must not say rehearsal, and its n and cap are the draw's N and CAP
        (b) this scene was drawn in this run, by recomputation:
            b1 exactly one sealed_start with folder == the name derived from its seed/rerun == this run folder, AFTER the freeze line
            b2 the one sealed_draw line equals draw(seed, pool, cap, n) exactly (pool = the clone's docs/DATA_SPLIT.md)
            b3 each sealed_replace names an admitted scene and the replacement draw.next_after gives; the failed scene is out
            b4 after a sealed_done or sealed_refused line of this run the door is shut for every scene
        (c) the id is qualified (`dataset/scene`) and the pair is in the pool list of the frozen code
    otherwise it raises SealedRefusal with ONE line naming which of (a) / (b) / (c) failed.

There is no flag, no "force", no rehearsal switch in here, and no constructor argument that chooses who vouches. In a
"rehearsal" world (a made-up repository) `network_allowed` is False and tools/fetch_data.py refuses. Nothing is cached between
calls or processes: every `require` reads the files again.

What this does NOT stop: a process with the owner's file permissions that forges a whole frozen repository, ledger and clone
(docs/PLAN.md "Known risks"). The door makes an opening by accident impossible and an opening without a trace very hard.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from afterframe.sealed import draw as D
from afterframe.sealed import gates as G
from afterframe.sealed import identity as I

ENV = "AFTERFRAME_SEALED_RUN"
OVERLAY = "test_rows.json"
CODE_REPO = Path(__file__).resolve().parents[2]


class SealedRefusal(ValueError):
    """One line, naming the failed condition: 'REFUSED TEST door (a|b|c): ...'."""

    def __init__(self, cond: str, line: str):
        self.cond = cond
        super().__init__(f"REFUSED TEST door ({cond}): {line}")


def qualified(scene_id) -> tuple[str, str]:
    """('dataset', 'scene') from 'dataset/scene'; anything else is refused naming (c)."""
    if not isinstance(scene_id, str) or scene_id.count("/") != 1 or not all(scene_id.split("/")):
        raise SealedRefusal("c", f"{scene_id!r} is not a qualified 'dataset/scene' id")
    d, s = scene_id.split("/")
    return d, s


def folder_key(scene_id: str) -> str:
    d, s = qualified(scene_id)
    return f"{d}__{s}"


class SealedContext:
    def __init__(self, run_dir):
        if not os.path.isabs(str(run_dir)):
            raise SealedRefusal("b", f"{run_dir} is not an absolute path: the sealed run folder must be named in full")
        self.run_dir = Path(run_dir)

    @classmethod
    def from_env(cls) -> "SealedContext":
        v = os.environ.get(ENV)
        if not v:
            raise SealedRefusal("b", f"{ENV} is not set: no sealed run folder is named")
        return cls(v)

    # ----------------------------------------------------------------------------------------- where things are
    @property
    def origin(self) -> Path:
        r = self.run_dir.resolve()
        if r.parent.name != "sealed" or r.parent.parent.name != "runs":
            raise SealedRefusal("b", f"{self.run_dir} is not a sealed run folder (<origin>/runs/sealed/<run>)")
        return r.parents[2]

    @property
    def clone(self) -> Path:
        """The run's own clean clone: the only place the frozen code may be."""
        return self.run_dir.resolve() / "code"

    @property
    def code_repo(self) -> Path:
        return CODE_REPO.resolve()

    @property
    def network_allowed(self) -> bool:
        """True only in the real world (identity.world_kind). A rehearsal world never downloads anything."""
        return I.world_kind(self.clone) == "real"

    def data_dir(self, scene_id: str) -> Path:
        d, s = qualified(scene_id)
        return self.run_dir / "data" / d / s

    def ingest_dir(self, scene_id: str) -> Path:
        d, s = qualified(scene_id)
        return self.run_dir / "ingest" / d / s

    def subdir(self, scene_id: str, kind: str) -> Path:
        """A work folder (sfm, a1, refgeom, ...) keyed by dataset AND scene, inside the run folder."""
        return self.run_dir / kind / folder_key(scene_id)

    # ----------------------------------------------------------------------------------------- (a) who asks, which freeze
    def check_a(self) -> dict:
        origin = self.origin
        if self.code_repo != self.clone:                                                       # a1
            raise SealedRefusal("a", f"the code asking runs from {self.code_repo}, not from this run's own clone {self.clone}")
        try:
            G.own_toplevel(self.clone)                                                         # a2
            G.own_toplevel(origin)
            G.g1(self.clone)                                                                   # a3
            rec = G.freeze_record(origin)
            if rec is None:
                raise G.Refusal("G2", "the origin's runs/ledger.jsonl has no freeze record")
            got = G.sha256_file(G.prereg(self.clone))
            if got != rec.get("sha256"):
                raise G.Refusal("G2", f"docs/PREREG.md sha256 {got[:16]}... differs from the freeze record {str(rec.get('sha256'))[:16]}...")
            G.g3(self.clone, rec, tag_repo=origin, strict=True)
        except G.Refusal as e:
            raise SealedRefusal("a", e.line) from None
        if I.world_kind(self.clone) != I.world_kind(origin):                                   # a4
            raise SealedRefusal("a", "the clone and the origin do not share one history (different world kinds)")
        return rec

    # ----------------------------------------------------------------------------------------- (b) drawn in THIS run
    def admitted(self) -> list[tuple[str, str]]:
        """The scenes this run may open, recomputed from the ledger and the seed (b1-b4). Raises SealedRefusal (b)."""
        led = G.read_ledger(self.origin)
        name = self.run_dir.resolve().name
        fidx = max((i for i, r in enumerate(led) if r.get("kind") == "freeze"), default=None)
        mine = [(i, r) for i, r in enumerate(led) if r.get("run") == name or (r.get("kind") == "sealed_start" and r.get("folder") == name)]
        starts = [(i, r) for i, r in mine if r.get("kind") == "sealed_start"]
        if len(starts) != 1:                                                                   # b1
            raise SealedRefusal("b", f"the ledger holds {len(starts)} sealed_start lines of run {name!r}, not exactly one")
        si, st = starts[0]
        if fidx is None or si < fidx:
            raise SealedRefusal("b", f"the sealed_start of run {name!r} does not stand after the freeze record in the ledger")
        try:
            seed, rerun = int(st["seed"]), int(st.get("rerun", 0))
            n, cap = int(st.get("n", D.N)), int(st.get("cap", D.CAP))
        except (KeyError, TypeError, ValueError):
            raise SealedRefusal("b", f"the sealed_start of run {name!r} has no usable seed / rerun / n / cap") from None
        if st.get("folder") != name or G.run_name(seed, rerun) != name:
            raise SealedRefusal("b", f"run folder {name!r} is not the name derived from seed {seed} rerun {rerun}")
        if I.world_kind(self.clone) == "real":                                                 # a4, real world
            if st.get("rehearsal") is True:
                raise SealedRefusal("b", f"the sealed_start of run {name!r} is marked rehearsal, and this is the real repository")
            if (n, cap) != (D.N, D.CAP):
                raise SealedRefusal("b", f"the sealed_start of run {name!r} has n={n} cap={cap}, the real draw is n={D.N} cap={D.CAP}")
        if any(r.get("kind") in ("sealed_done", "sealed_refused") for _, r in mine):          # b4
            raise SealedRefusal("b", f"run {name!r} is closed (sealed_done or sealed_refused in the ledger)")
        draws = [r for _, r in mine if r.get("kind") == "sealed_draw"]
        if len(draws) != 1:                                                                    # b2
            raise SealedRefusal("b", f"the ledger holds {len(draws)} sealed_draw lines of run {name!r}, not exactly one")
        pool = D.read_pool(self.clone / "docs" / "DATA_SPLIT.md")
        expected = D.draw(seed, pool, cap, n)
        got = [tuple(x) for x in draws[0].get("scenes", [])]
        if got != expected:
            raise SealedRefusal("b", f"the sealed_draw of run {name!r} is not what seed {seed} draws from the pool")
        order = D.order_of(seed, pool)
        live, failed, seen_draw = list(expected), [], False
        for _, r in mine:                                                                      # b3, in ledger order
            if r.get("kind") == "sealed_draw":
                seen_draw = True
            elif r.get("kind") == "sealed_replace":
                if not seen_draw:
                    raise SealedRefusal("b", f"a sealed_replace of run {name!r} stands before its sealed_draw")
                f = tuple(r.get("failed") or ())
                if f not in live:
                    raise SealedRefusal("b", f"sealed_replace names {'/'.join(f)} as failed, which is not an admitted scene of run {name!r}")
                live.remove(f)
                failed.append(f)
                want = D.next_after(order, live, failed, cap)
                have = tuple(r["replacement"]) if r.get("replacement") else None
                if have != want:
                    raise SealedRefusal("b", f"the replacement of {'/'.join(f)} in run {name!r} is not the next scene of the order")
                if have:
                    live.append(have)
        return live

    def check_b(self, d: str, s: str) -> None:
        if (d, s) not in self.admitted():
            raise SealedRefusal("b", f"{d}/{s} is not an admitted scene of run {self.run_dir.resolve().name!r}")

    def check_c(self, d: str, s: str) -> None:
        pool = D.read_pool(self.clone / "docs" / "DATA_SPLIT.md")
        if (d, s) not in {tuple(p) for p in pool}:
            raise SealedRefusal("c", f"{d}/{s} is not in the pool list")

    def require(self, scene_id) -> tuple[str, str]:
        """Passes (returns (dataset, scene)) or raises SealedRefusal. Order: (c) the shape of the id, (a), (b), pool (c)."""
        d, s = qualified(scene_id)
        self.check_a()
        self.check_b(d, s)
        self.check_c(d, s)
        return d, s

    # ----------------------------------------------------------------------------------------- the overlay
    def overlay_row(self, scene_id: str) -> dict:
        """The TEST row the driver wrote at draw time; only after `require` passes. A row in the file for a scene that is not
        admitted (or a bare name, or a row that does not describe its own key) is a refusal, never a silent skip."""
        self.require(scene_id)
        p = self.run_dir / OVERLAY
        rows = json.loads(p.read_text()) if p.exists() else {}
        admitted = {f"{a}/{b}" for a, b in self.admitted()}
        for k, row in rows.items():
            if k not in admitted:
                raise SealedRefusal("b", f"{OVERLAY} holds a row for {k!r}, which is not an admitted scene of this run")
            if not isinstance(row, dict) or row.get("id") != k or row.get("set") != "TEST":
                raise SealedRefusal("b", f"{OVERLAY} row {k!r} does not describe itself as a TEST row of that id")
        if scene_id not in rows:
            raise SealedRefusal("b", f"{scene_id} has no row in the run folder's {OVERLAY} (the driver writes it at draw time)")
        return dict(rows[scene_id])


def write_overlay(run_dir, scene_ids, template) -> None:
    """Driver side: add the rows of newly drawn / replacing scenes to <run>/test_rows.json. `template(dataset, scene)` -> row.
    A NEW row is written only for a scene the run's ledger admits (conditions b and c; the driver runs from the main tree, so
    (a) is the reader's job). A row that is already in the file is left alone."""
    run_dir = Path(run_dir)
    p = run_dir / OVERLAY
    rows = json.loads(p.read_text()) if p.exists() else {}
    ctx = SealedContext(run_dir.resolve())
    for sid in scene_ids:
        d, s = (sid if isinstance(sid, (tuple, list)) else qualified(sid))
        if f"{d}/{s}" in rows:
            continue
        ctx.check_b(d, s)
        ctx.check_c(d, s)
        rows[f"{d}/{s}"] = template(d, s)
    run_dir.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, p)


def active(scene_id) -> bool:
    """True if `scene_id` is a qualified id AND a sealed run is named in the environment: the registry then asks the door."""
    return isinstance(scene_id, str) and "/" in scene_id and bool(os.environ.get(ENV))
