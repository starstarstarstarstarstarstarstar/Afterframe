"""The scene registry: every DEV / VAL scene, where it lives and how it was captured.

Copied from docs/DATA_SPLIT.md (tests/test_ingest_registry.py parses that file and compares). A name in the
sealed TEST pool is NOT in the table: `scene_dir()` raises for it by name.

    scene_dir(name) -> (Path, images_folder)      what `load_colmap_scene(path, images=folder)` reads
    scenes(set=None, dataset=None) -> [names]
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
INGEST = ROOT / "runs" / "ingest"

# name -> row. `src` = where the source files live (relative to data/). `folder` = images folder for Mip-NeRF 360
# (PREREG section 8); ingested scenes always use "images_r".
_T = {}


def _add(name, dataset, set_, kind, src, laser, folder=None, poses=True):
    if name in _T:
        raise ValueError(f"duplicate scene name {name}")
    _T[name] = dict(name=name, dataset=dataset, set=set_, kind=kind, src=src, has_laser=laser, folder=folder,
                    poses=poses, usable=poses is not None, usable_note="" if poses is not None else "no reference cameras yet")


for _n, _f in [("bicycle", "images_4"), ("garden", "images_4"), ("stump", "images_4"),
               ("bonsai", "images_2"), ("counter", "images_2"), ("kitchen", "images_2"), ("room", "images_2")]:
    _add(_n, "mipnerf360", "DEV", "one-pass", f"mipnerf360/{_n}", False, folder=_f)
_add("courtyard", "eth3d", "DEV", "one-pass", "eth3d/courtyard/courtyard", True)
_add("delivery_area", "eth3d", "VAL", "one-pass", "eth3d/delivery_area/delivery_area", True)
_add("electro", "eth3d", "VAL", "one-pass", "eth3d/electro/electro", True)
_add("aloe", "nerfbusters", "DEV", "two-pass", "nerfbusters/aloe", False)
_add("art", "nerfbusters", "DEV", "two-pass", "nerfbusters/art", False)
for _n in ("car", "century", "flowers"):
    _add(_n, "nerfbusters", "VAL", "two-pass", f"nerfbusters/{_n}", False)
# Verdicts of step 19 (rule: checks 1, 3, 5 and 2R pass; tests/test_ingest_checks.py pins them to runs/ingest/*/checks.json).
_T["electro"].update(usable=False, usable_note="check 2R FAIL on the ingest and on the source images with the dataset's own "
                     "cameras (the scene's reference cameras or texture, not the ingest); laser coverage also below the ingest bar")
# Tanks and Temples ships no cameras: Barn / Church get theirs from the evaluator's own registration (step 20,
# afterframe/poses/register_all.py). Their `usable` is computed in row() from the saved records, never typed.
_add("Barn", "tanksandtemples", "DEV", "one-pass", "tanksandtemples/Barn", True, poses="evaluator registration")
_add("Caterpillar", "tanksandtemples", "VAL", "one-pass", "tanksandtemples/Caterpillar", True, poses=None)
_add("Church", "tanksandtemples", "VAL", "one-pass", "tanksandtemples/Church", True, poses="evaluator registration")

# The sealed TEST pool: names only, (dataset, name). Never on this disk before the freeze.
POOL = frozenset(
    [("eth3d", n) for n in ("facade", "kicker", "meadow", "office", "pipes", "playground", "relief", "relief_2",
                            "terrace", "terrains")]
    + [("nerfbusters", n) for n in ("garbage", "picnic", "pikachu", "pipe", "plant", "roses", "table")]
    + [("tanksandtemples", n) for n in ("Courthouse", "Ignatius", "Meetingroom", "Truck")]
    + [("mipnerf360_extra", n) for n in ("flowers", "treehill")]
)


def _refuse_pool(name, dataset=None):
    hits = [d for d, n in POOL if n == name and (dataset is None or d == dataset)]
    if hits and (dataset is not None or name not in _T):
        raise ValueError(f"{name!r} is in the TEST pool ({hits[0]}): sealed until the freeze")


SFM_ALL = ROOT / "runs" / "sfm_all"


def registration_usable(name: str):
    """(usable, note) for a scene whose cameras come from the evaluator's registration: the 95% registration gate
    (runs/sfm_all/NAME/gate.json, field gate_95) AND the saved ingest checks (runs/ingest/NAME/checks.json, field
    usable). Only booleans are read, so a VAL scene leaks nothing."""
    import json
    g, c = bare_place(name, "sfm_all") / "gate.json", bare_place(name, "ingest") / "checks.json"
    if not g.exists():
        return False, "registration not run yet"
    if not json.loads(g.read_text()).get("gate_95", False):
        return False, "registration gate (95% of the images registered) FAIL"
    if not c.exists():
        return False, "ingest checks not run yet"
    ok = bool(json.loads(c.read_text()).get("usable", False))
    return ok, "" if ok else "an ingest check FAIL"


# ------------------------------------------------------------------------------------------ the sealed TEST door
# TEST rows exist in NO tracked file. The driver writes them at draw time into <run folder>/test_rows.json; this module
# reads them only for a qualified id 'dataset/scene' and only through afterframe.sealed.context (gates G1-G3 + this run's
# draw + pool). With no sealed run in the environment every path below is skipped and behaviour is as before.
_KIND = {"eth3d": ("one-pass", True), "nerfbusters": ("two-pass", False), "tanksandtemples": ("one-pass", True),
         "mipnerf360_extra": ("one-pass", False)}


def sealed_row_template(dataset: str, scene: str) -> dict:
    """The row the driver writes for a drawn scene. It is not evidence of anything: the door decides whether it is read."""
    kind, laser = _KIND[dataset]
    poses = "evaluator registration" if dataset == "tanksandtemples" else True
    return dict(name=scene, id=f"{dataset}/{scene}", dataset=dataset, set="TEST", kind=kind, src=f"{dataset}/{scene}",
                has_laser=laser, folder=None, poses=poses, usable=poses is not None, usable_note="")


def _ctx(name):
    from afterframe.sealed.context import SealedContext
    ctx = SealedContext.from_env()
    ctx.require(name)
    return ctx


def is_sealed_id(name) -> bool:
    from afterframe.sealed.context import active
    return active(name)


def folder_key(name: str) -> str:
    """Folder leaf of a scene: the name for DEV/VAL (unchanged), 'dataset__scene' for a TEST id."""
    if isinstance(name, str) and "/" in name:
        from afterframe.sealed.context import folder_key as fk
        return fk(name)
    return name


def sealed_subdir(name: str, kind: str) -> Path:
    """<run folder>/<kind>/<dataset>__<scene>, only through the door."""
    return _ctx(name).subdir(name, kind)


# ------------------------------------------------------------------------------------------------ the ONE folder rule
# "Where does kind K of scene X live" is answered here and nowhere else (step 52, rule R1). Kinds: every folder the DEV chain of
# the baseline reads or writes. A registered bare name (DEV / VAL) gets today's path; a qualified id 'dataset/scene' gets a folder
# inside the sealed run folder, and only after `row()` answered through the door.
KINDS = ("data", "ingest", "sfm_all", "dev", "refgeom", "sfm", "a1")
_BARE_ROOT = {"dev": "runs/dev", "refgeom": "runs/refgeom", "sfm": "runs/sfm", "a1": "runs/a1"}


def bare_place(name: str, kind: str, root=None) -> Path:
    """Today's folder of a DEV / VAL scene: nothing about the sealed run is consulted. `root` replaces the relative root
    (the `--root` options of the CLIs); the absolute kinds (data, ingest, sfm_all) take none."""
    if kind not in KINDS:
        raise ValueError(f"unknown folder kind {kind!r}; the kinds are {KINDS}")
    if kind == "data":
        return DATA / row(name)["src"]
    if kind == "ingest":
        return INGEST / name
    if kind == "sfm_all":
        return SFM_ALL / name
    return Path(root if root is not None else _BARE_ROOT[kind]) / name


def _where(name: str, kind: str, root=None) -> Path:
    """The path functions of the modules (own_dir, arm_dirs, source_dir, ...) end here. A qualified id passes `row()` (the door:
    with no sealed run in the environment that is today's refusal, before any file is opened) and lives in its run folder; a
    bare name is today's path, unchanged even while a sealed run is named (those pure path functions are pinned by the step 44
    tests; the entry points call `refuse_bare_in_sealed`)."""
    if kind not in KINDS:
        raise ValueError(f"unknown folder kind {kind!r}; the kinds are {KINDS}")
    if isinstance(name, str) and "/" in name:
        row(name)
        ctx = _ctx(name)
        if kind == "data":
            return ctx.data_dir(name)
        if kind == "ingest":
            return ctx.ingest_dir(name)
        return ctx.subdir(name, kind)
    return bare_place(name, kind, root)


def refuse_bare_in_sealed(name) -> None:
    """R3: while a sealed run is named in the environment a bare (DEV / VAL) name is refused: that run does not read them."""
    import os
    from afterframe.sealed.context import ENV, SealedRefusal
    if os.environ.get(ENV) and not (isinstance(name, str) and "/" in name):
        raise SealedRefusal("b", f"{name!r} is a DEV / VAL name and a sealed run does not read DEV or VAL folders")


def dev_only(name: str, tool: str) -> None:
    """A DEV-only tool calls this first, before any path is built or file opened (step 52d). A qualified id is a TEST id: refused
    with the exception type `row()` raises for one when no sealed run is named (KeyError), whether or not the door would open
    for it (an open door does not turn a DEV tool into a sealed one); then R3, so while a sealed run is named every name is refused."""
    if isinstance(name, str) and "/" in name:
        raise KeyError(f"{name!r} is a TEST id and {tool} is a DEV-only tool: a sealed run does not use it")
    refuse_bare_in_sealed(name)


def place(name: str, kind: str, root=None) -> Path:
    """THE rule: the folder of `kind` for scene `name` (a bare DEV / VAL name, or a qualified TEST id through the door)."""
    refuse_bare_in_sealed(name)
    return _where(name, kind, root)


def _sealed_row(name: str, dataset: str | None) -> dict:
    ctx = _ctx(name)
    r = ctx.overlay_row(name)
    if dataset is not None and r["dataset"] != dataset:
        raise KeyError(f"{name!r} is not a {dataset} scene")
    if r["dataset"] == "tanksandtemples":
        g = _where(name, "sfm_all") / "gate.json"
        import json
        ok = g.exists() and bool(json.loads(g.read_text()).get("gate_95", False))
        r["usable"], r["usable_note"] = ok, "" if ok else "registration gate not passed / not run"
    return r


def row(name: str, dataset: str | None = None) -> dict:
    """The registry row of a DEV/VAL scene. A pool name (or an unknown one) raises."""
    if is_sealed_id(name):
        return _sealed_row(name, dataset)
    _refuse_pool(name, dataset)
    if name not in _T:
        raise KeyError(f"{name!r} is not a registered DEV/VAL scene")
    r = _T[name]
    if dataset is not None and r["dataset"] != dataset:
        raise KeyError(f"{name!r} is not a {dataset} scene")
    r = dict(r)
    if r["dataset"] == "tanksandtemples" and r["poses"] == "evaluator registration":
        r["usable"], r["usable_note"] = registration_usable(name)
    return r


def scenes(set: str | None = None, dataset: str | None = None, usable_only: bool = False) -> list[str]:  # noqa: A002
    return [n for n, r in _T.items() if r["set"] != "TEST" and (set is None or r["set"] == set) and (dataset is None or r["dataset"] == dataset)
            and (not usable_only or row(n)["usable"])]


def source_dir(name: str) -> Path:
    """Where the downloaded source of a scene lives (data/...)."""
    return _where(name, "data")


def scene_dir(name: str, dataset: str | None = None) -> tuple[Path, str]:
    """(directory, images folder) for `load_colmap_scene`. Mip-NeRF 360: the dataset in place. ETH3D /
    Nerfbusters: `runs/ingest/NAME` (run `python -I -m afterframe.ingest.normalise --scene NAME` first).
    Tanks and Temples: cameras from the evaluator's registration (runs/sfm_all/NAME), then normalise."""
    r = row(name, dataset)
    if r["poses"] is None:
        raise ValueError(f"{name}: no reference cameras yet (a later step registers them)")
    if r["set"] == "TEST":                       # only reachable through the door (row() passed it)
        if r["dataset"] == "mipnerf360_extra":
            raise ValueError(f"{name}: the 360-extra layout was never read; wired in the sealed recipe (step 52)")
        d = _where(name, "ingest")
        if not (d / "sparse" / "0" / "images.bin").exists():
            raise FileNotFoundError(f"{name}: not normalised yet (run folder ingest {d})")
        return d, "images_r"
    if r["dataset"] == "mipnerf360":
        return _where(name, "data"), r["folder"]
    d = _where(name, "ingest")
    if not (d / "sparse" / "0" / "images.bin").exists():
        raise FileNotFoundError(f"{name}: not normalised yet; run python -I -m afterframe.ingest.normalise --scene {name}")
    return d, "images_r"


def capture_kind(name: str) -> str:
    return row(name)["kind"]
