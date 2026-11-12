"""Step 52d: no folder is built from a scene name outside the ONE rule (`registry.place` / `registry._where`).
K1 here observes, with the disk read stubbed, the string of every folder the SEALED PATH functions build for a registered DEV / VAL
name; tests/data/place_rest_snapshot.json was written from the code BEFORE any module of the step was edited. Everything else is
made up under tmp_path: no scene file, no network, no GPU."""
import json
import sys
import types
from pathlib import Path

import pytest

from afterframe.ingest import registry

ROOT = Path(__file__).resolve().parents[1]
SNAP_PATH = ROOT / "tests" / "data" / "place_rest_snapshot.json"
ARMS = ("on_path", "off_path")


class _Stop(Exception):
    pass


def _rel(p):
    return str(p).replace(str(registry.ROOT), "<ROOT>")


class _Spy:
    """Records every path asked about by Path.exists / Path.read_text and answers 'absent'; a write is refused (nothing is written)."""

    def __init__(self, mp):
        self.seen = []
        spy = self

        def exists(p, *a, **k):
            spy.seen.append(str(p))
            return False

        def read_text(p, *a, **k):
            spy.seen.append(str(p))
            raise FileNotFoundError(str(p))
        def write_text(p, *a, **k):
            spy.seen.append("WRITE " + str(p))
            raise FileNotFoundError(str(p))
        mp.setattr(Path, "write_text", write_text)
        mp.setattr(Path, "exists", exists)
        mp.setattr(Path, "read_text", read_text)

    def last(self, key):
        hits = [s for s in self.seen if key in s]
        assert hits, (key, self.seen)
        return hits[-1]


def _observe_geometry(mp, tmp, name, arm):
    from afterframe.eval import geometry as G
    got = {}

    class Sc:
        K = [None]
        w2c = [None]

        def index(self, n):
            return 0

    mp.setattr(G, "_load_context", lambda n, a: (Sc(), ["a.jpg"], None))
    mp.setattr(G, "_c2w", lambda w: None)
    mp.setattr(G.np, "stack", lambda xs: None)

    def laser(n, scene, train, rgs, cache):
        got["laser"] = str(cache)
        raise _Stop
    mp.setattr(G, "_laser_maps", laser)
    with pytest.raises(_Stop):
        G.score_scene(name, arm, tmp / "o")
    return _rel(got["laser"])


def _observe_floor(mp, name, arm):
    from afterframe.eval import floor_dev as F
    from afterframe.eval import run_dev as RD
    from afterframe.eval import refgeom_scene as RG
    out = {}
    spy = _Spy(mp)
    F.evidence_detail(name, arm, 0, (), "runs/sfm", ())
    out["sfm_json"] = _rel(spy.last("sfm.json"))
    mp.setattr(RD, "refuse_unless_dev", lambda n: {})
    mp.setattr(registry, "scene_dir", lambda n, d=None: (Path("d"), "f"))
    ctx_arms = {a: (["a"], ["b"]) for a in ARMS}
    with pytest.raises(FileNotFoundError):
        RD.load_arm(name, arm, "runs/refgeom", loader=lambda d, images=None: None, arms_fn=lambda n: ctx_arms)
    out["mask_dir"] = _rel(spy.last("train.txt"))
    out["arm_dirs"] = _rel(RG.arm_dirs(name, "runs/refgeom")[arm])
    return out


def _fake_pycolmap(mp, seen):
    m = types.ModuleType("pycolmap")

    def rec(path):
        seen.append(str(path))
        raise _Stop
    m.Reconstruction = rec
    mp.setitem(sys.modules, "pycolmap", m)


def _observe_tnt(mp, name):
    from afterframe.ingest import checks
    from afterframe.ingest import tnt_scene as T
    out = {}
    spy = _Spy(mp)
    with pytest.raises(FileNotFoundError):
        T.load_tnt(name, Path("src"))
    out["load_tnt"] = _rel(spy.last("images.bin"))
    seen = []
    _fake_pycolmap(mp, seen)
    with pytest.raises(_Stop):
        T.registration_observations(name, None)
    out["registration_observations"] = _rel(seen[-1])
    with pytest.raises(FileNotFoundError):
        T.write_gate(name)
    out["write_gate"] = _rel(spy.last("register.json"))
    with pytest.raises(FileNotFoundError):
        T.val_finish(name)
    out["val_finish"] = _rel(spy.last("register.json"))
    assert not [w for w in spy.seen if w.startswith("WRITE") and "gate.json" in w]
    mp.setattr(checks, "run_checks", lambda n, root=None: {"checks": {}})
    mp.setattr(registry, "registration_usable", lambda n: (False, ""))
    with pytest.raises(FileNotFoundError):
        T.run_checks_tnt(name)
    out["ingest"] = _rel(spy.last("scene_meta.json"))
    return out


def _preload():
    """Import everything the observed functions import lazily, BEFORE Path.exists is stubbed (torch probes the disk on import)."""
    import importlib
    for m in ("torch", "afterframe.eval.geometry", "afterframe.eval.floor_dev", "afterframe.eval.run_dev", "afterframe.eval.refgeom_scene",
              "afterframe.eval.failure_cause", "afterframe.methods.a1", "afterframe.poses.sfm_dev", "afterframe.ingest.checks",
              "afterframe.ingest.tnt_scene", "afterframe.ingest.colmap_scene", "afterframe.ingest.eth3d_scene"):
        importlib.import_module(m)


def observe(name):
    _preload()
    res = {}
    for arm in ARMS:
        with pytest.MonkeyPatch.context() as mp:
            import tempfile
            res[f"geometry/{arm}"] = _observe_geometry(mp, Path(tempfile.mkdtemp()), name, arm)
        with pytest.MonkeyPatch.context() as mp:
            res[f"floor/{arm}"] = _observe_floor(mp, name, arm)
    with pytest.MonkeyPatch.context() as mp:
        res["tnt"] = _observe_tnt(mp, name)
    return res


def _names():
    return sorted(set(registry.scenes()))


# ------------------------------------------------------------------------------------------------------------------ K1
def test_k1_registered_names_keep_every_sealed_path_folder_string():
    snap = json.loads(SNAP_PATH.read_text())
    assert sorted(snap) == _names() and len(snap) == 18
    for n in _names():
        assert observe(n) == snap[n], n
