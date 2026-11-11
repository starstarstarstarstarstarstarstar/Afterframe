"""The TEST door: the one way a drawn TEST scene is let into the evaluator's tools.

    SealedContext.from_env()          reads ONE environment variable, AFTERFRAME_SEALED_RUN = a sealed run folder
                                      (<origin>/runs/sealed/<run>), and nothing else
    ctx.require("dataset/scene")      passes only if ALL of these hold, each re-read from files at call time:
        (a) gates G1-G3 pass for the repository this code runs from: the PREREG status line says FROZEN, its sha256
            equals the freeze record, HEAD is the frozen tag's commit, no tracked file has an uncommitted change
        (b) the run folder's ledger holds a `sealed_start` of this run and a `sealed_draw` / `sealed_replace` of THIS
            run (same run name) that names the scene
        (c) the id is qualified (`dataset/scene`) and the pair is in the pool list (docs/DATA_SPLIT.md of the frozen code)
    otherwise it raises SealedRefusal with ONE line naming which of (a) / (b) / (c) failed.

There is no flag, no "force", no rehearsal switch in here. The rehearsal of part 1 builds a made-up frozen repository, and
that is how the tests open the door. Nothing is cached between calls or processes: every `require` reads the files again.

Where the freeze record lives: in the ledger of the ORIGIN repository (<origin>/runs/ledger.jsonl, the one the driver
appends to), which is the run folder's grandparent. The code may run from a clean clone of that origin at the frozen tag
(the driver's stage commands do), so the gates look at the clone's files and the origin's ledger.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from afterframe.sealed import draw as D
from afterframe.sealed import gates as G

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
    def __init__(self, run_dir, code_repo=None):
        # `code_repo` exists so a test can point the gates at a made-up repository; from_env() never passes it.
        self.run_dir = Path(run_dir)
        self.code_repo = Path(code_repo) if code_repo is not None else CODE_REPO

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

    def data_dir(self, scene_id: str) -> Path:
        d, s = qualified(scene_id)
        return self.run_dir / "data" / d / s

    def ingest_dir(self, scene_id: str) -> Path:
        d, s = qualified(scene_id)
        return self.run_dir / "ingest" / d / s

    def subdir(self, scene_id: str, kind: str) -> Path:
        """A work folder (sfm, a1, refgeom, ...) keyed by dataset AND scene, inside the run folder."""
        return self.run_dir / kind / folder_key(scene_id)

    # ----------------------------------------------------------------------------------------- the three conditions
    def check_a(self) -> dict:
        repo = self.code_repo
        try:
            G.g1(repo)
            rec = G.freeze_record(self.origin)
            if rec is None:
                raise G.Refusal("G2", "the origin's runs/ledger.jsonl has no freeze record")
            got = G.sha256_file(G.prereg(repo))
            if got != rec.get("sha256"):
                raise G.Refusal("G2", f"docs/PREREG.md sha256 {got[:16]}... differs from the freeze record {str(rec.get('sha256'))[:16]}...")
            G.g3(repo, rec)
        except G.Refusal as e:
            raise SealedRefusal("a", e.line) from None
        return rec

    def check_b(self, d: str, s: str) -> None:
        origin = self.origin
        led = G.read_ledger(origin)
        name = self.run_dir.resolve().name
        if not any(r.get("kind") == "sealed_start" and r.get("folder") == name for r in led):
            raise SealedRefusal("b", f"the ledger holds no sealed_start of run {name!r}")
        drawn = set()
        for r in led:
            if r.get("run") != name:
                continue
            if r.get("kind") == "sealed_draw":
                drawn |= {tuple(x) for x in r.get("scenes", [])}
            elif r.get("kind") == "sealed_replace" and r.get("replacement"):
                drawn.add(tuple(r["replacement"]))
        if not drawn:
            raise SealedRefusal("b", f"the ledger holds no sealed_draw of run {name!r}")
        if (d, s) not in drawn:
            raise SealedRefusal("b", f"{d}/{s} was not drawn in run {name!r}")

    def check_c(self, d: str, s: str) -> None:
        pool = D.read_pool(self.code_repo / "docs" / "DATA_SPLIT.md")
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
        """The TEST row the driver wrote at draw time; only after `require` passes."""
        self.require(scene_id)
        p = self.run_dir / OVERLAY
        rows = json.loads(p.read_text()) if p.exists() else {}
        if scene_id not in rows:
            raise SealedRefusal("b", f"{scene_id} has no row in the run folder's {OVERLAY} (the driver writes it at draw time)")
        return dict(rows[scene_id])


def write_overlay(run_dir, scene_ids, template) -> None:
    """Driver side: add the rows of newly drawn / replacing scenes to <run>/test_rows.json. `template(dataset, scene)` -> row."""
    run_dir = Path(run_dir)
    p = run_dir / OVERLAY
    rows = json.loads(p.read_text()) if p.exists() else {}
    for sid in scene_ids:
        d, s = (sid if isinstance(sid, (tuple, list)) else qualified(sid))
        rows[f"{d}/{s}"] = template(d, s)
    run_dir.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(rows, indent=1, sort_keys=True) + "\n")
    os.replace(tmp, p)


def active(scene_id) -> bool:
    """True if `scene_id` is a qualified id AND a sealed run is named in the environment: the registry then asks the door."""
    return isinstance(scene_id, str) and "/" in scene_id and bool(os.environ.get(ENV))
