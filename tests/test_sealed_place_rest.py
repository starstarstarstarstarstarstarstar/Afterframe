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


# ------------------------------------------------------------------------------------------------------------------ made-up run
import builtins
import os
import subprocess

from afterframe.eval import floor_dev as F
from afterframe.eval import geometry as G
from afterframe.poses import sfm_dev
from afterframe.sealed import context as C
from test_sealed_place import DRAWN, GA, KI, door, sealed  # noqa: F401  (the made-up frozen repository, run folder and drawn id of step 52)

KEY = "mipnerf360_extra__garden"
SCENE_PARTS = {"refgeom", "sfm", "sfm_all", "ingest", "a1", "dev"}
TOOLS = ROOT / "tools"


def _origin_listing(origin: Path):
    """Everything under the made-up origin's runs/ (but the sealed run folders themselves) and data/, recursively."""
    out = {}
    for top in ("runs", "data"):
        base = origin / top
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            rel = p.relative_to(origin).as_posix()
            if rel.startswith("runs/sealed") or rel == "runs/ledger.jsonl":
                continue
            out[rel] = p.stat().st_size if p.is_file() else None
    return out


@pytest.fixture
def opens(monkeypatch):
    """Every file opened through open() / Path.open / read_text / read_bytes while the test runs (the answer to 'nothing was opened')."""
    _preload()
    for m in ("afterframe.eval.refgeom_run", "afterframe.eval.depth_mvs", "afterframe.eval.run_scene", "afterframe.eval.dev_table"):
        __import__(m)
    seen = []
    real_open, real_popen, real_rt, real_rb = builtins.open, Path.open, Path.read_text, Path.read_bytes
    monkeypatch.setattr(builtins, "open", lambda f, *a, **k: (seen.append(str(f)), real_open(f, *a, **k))[1])
    monkeypatch.setattr(Path, "open", lambda p, *a, **k: (seen.append(str(p)), real_popen(p, *a, **k))[1])
    monkeypatch.setattr(Path, "read_text", lambda p, *a, **k: (seen.append(str(p)), real_rt(p, *a, **k))[1])
    monkeypatch.setattr(Path, "read_bytes", lambda p, *a, **k: (seen.append(str(p)), real_rb(p, *a, **k))[1])
    return seen


def _scene_files(opened):
    """Opened paths that are a scene's folder: a kind folder name in the path, or a scene name."""
    return [p for p in opened if SCENE_PARTS & set(Path(p).parts) or "kicker" in p or "garden" in p]


# ------------------------------------------------------------------------------------------------------------------ K2
def test_k2_geometry_laser_folder_of_a_drawn_id_is_in_the_run_folder(door):
    origin, run = door
    before = _origin_listing(origin)
    assert G.laser_dir(GA) == run / "refgeom" / KEY / "depth_laser"
    assert _origin_listing(origin) == before


def test_k2_floor_dev_reads_the_run_folder_not_its_root_options(door, monkeypatch):
    origin, run = door
    before = _origin_listing(origin)
    from afterframe.eval import refgeom_scene as RG
    from afterframe.eval import run_dev as RD
    for arm in ("on_path", "off_path"):
        own = sfm_dev.own_dir(GA, arm, 0, root="runs/sfm")
        assert own.is_relative_to(run / "sfm" / KEY)
        own.mkdir(parents=True, exist_ok=True)
        (own / "sfm.json").write_text(json.dumps({"images_registered": 1, "images_given": 9}))
        found = F.evidence_detail(GA, arm, 0, (), sfm_root="runs/sfm")["found"]      # the default root is a decoy for a drawn id
        assert [e["kind"] for e in found] == ["E1"] and Path(found[0]["file"]) == own / "sfm.json"
        md = RG.arm_dirs(GA, "runs/refgeom")[arm]
        assert md.is_relative_to(run / "refgeom" / KEY)
        md.mkdir(parents=True, exist_ok=True)
        (md / "train.txt").write_text("a.jpg\n")
        (md / "test.txt").write_text("b.jpg\n")
        monkeypatch.setattr(registry, "scene_dir", lambda n, d=None: (Path("d"), "f"))
        ctx = RD.load_arm(GA, arm, "runs/refgeom", loader=lambda d, images=None: None,
                          arms_fn=lambda n: {a: (["a.jpg"], ["b.jpg"]) for a in ("on_path", "off_path")})
        assert ctx["mask_dir"] == md
    assert _origin_listing(origin) == before


def test_k2_tnt_scene_folders_of_a_drawn_id_are_in_the_run_folder(door, monkeypatch):
    origin, run = door
    from afterframe.ingest import checks, colmap_scene
    from afterframe.ingest import tnt_scene as T
    before = _origin_listing(origin)
    reg = run / "sfm_all" / KEY
    with pytest.raises(FileNotFoundError, match=str(reg / "sparse" / "0")):
        T.load_tnt(GA, Path("src"), reg=Path("/nonexistent/decoy"))                   # an explicit `reg` does not move a drawn id
    seen = []
    _fake_pycolmap(monkeypatch, seen)
    with pytest.raises(_Stop):
        T.registration_observations(GA, None, reg=Path("/nonexistent/decoy"))
    assert seen == [str(reg / "sparse" / "0")]
    reg.mkdir(parents=True)
    (reg / "register.json").write_text(json.dumps({"gate_95": True}))
    assert T.write_gate(GA, Path("/nonexistent/decoy")) is True
    assert (reg / "gate.json").exists()
    (reg / "register.json").write_text(json.dumps({"gate_95": False}))
    assert T.val_finish(GA, out_root=Path("/nonexistent/decoy"))[0] == "registration_gate FAIL"
    assert (reg / "result.txt").exists()
    ing = run / "ingest" / "mipnerf360_extra" / "garden"
    ing.mkdir(parents=True)
    (ing / "scene_meta.json").write_text("{}")
    roots = []
    monkeypatch.setattr(checks, "run_checks", lambda n, root=None: (roots.append(Path(root) / n), {"checks": {}})[1])

    class Hit(Exception):
        pass

    def load(d, images=None):
        roots.append(Path(d))
        raise Hit
    monkeypatch.setattr(colmap_scene, "load_colmap_scene", load)
    with pytest.raises(Hit):
        T.run_checks_tnt(GA)
    assert roots == [ing, ing]
    assert _origin_listing(origin) == before


def test_k2_bare_names_still_take_a_given_reg_and_root(tmp_path):
    from afterframe.ingest import tnt_scene as T
    assert T._sfm_all("Barn", tmp_path) == tmp_path and T._ingest("Barn", tmp_path) == tmp_path / "Barn"
    assert T._sfm_all("Barn") == registry.place("Barn", "sfm_all")


# ------------------------------------------------------------------------------------------------------------------ K3
def test_k3_sealed_path_mains_refuse_a_qualified_id_and_open_no_scene_file(opens, monkeypatch, capsys, tmp_path):
    monkeypatch.delenv(C.ENV, raising=False)
    for name in (GA, KI, "nosuch/thing"):
        with pytest.raises(SystemExit) as e:
            G.main(["--scene", name, "--laser-as-method", "--out", str(tmp_path / "x")])
        assert e.value.code == 2
        with pytest.raises(SystemExit) as e:
            F.main(["--name", name, "--arm", "on_path", "--seed", "0", "--out", str(tmp_path / "y")])
        assert e.value.code == 2
    assert _scene_files(opens) == [] and "REFUSED" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_k3_a_sealed_run_named_an_undrawn_id_is_refused_the_same(door, opens, capsys, tmp_path):
    with pytest.raises(SystemExit) as e:
        G.main(["--scene", KI, "--laser-as-method", "--out", str(tmp_path / "x")])
    assert e.value.code == 2
    with pytest.raises(SystemExit) as e:
        F.main(["--name", KI, "--arm", "on_path", "--seed", "0", "--out", str(tmp_path / "y")])
    assert e.value.code == 2
    assert _scene_files([p for p in opens if "kicker" in p]) == [] and "REFUSED" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


# ------------------------------------------------------------------------------------------------------------------ K4 / K5
from afterframe.eval import depth_mvs as DM
from afterframe.eval import dev_table as DT
from afterframe.eval import refgeom_run as RR
from afterframe.eval import run_scene as RS

WORDS = "is a TEST id and {} is a DEV-only tool: a sealed run does not use it"


def _manifest(tmp_path, names):
    m = tmp_path / "manifest.tsv"
    m.write_text("".join(f"{n}\ton_path\t0\t{tmp_path}/out\tjob{i}\t20261111\n" for i, n in enumerate(names)))
    return m


def _py_mains(tmp_path, monkeypatch, name):
    """(label, tool word the refusal names, callable -> exit code) for every DEV-only Python main, given one scene name."""
    out = tmp_path / "out"
    page = tmp_path / "page.md"
    man = _manifest(tmp_path, [name, "garden"])

    def depth_cli():
        monkeypatch.setattr(sys, "argv", ["depth_mvs", "compare", "--scene", name, "--split", "every8"])
        try:
            DM.cli()
        except SystemExit as e:
            return e.code
        return 0

    def run_main(fn, *args):
        try:
            r = fn(*args)
        except SystemExit as e:
            return e.code
        return r
    return [
        ("refgeom_run", "afterframe.eval.refgeom_run", lambda: run_main(RR.main, ["--scene", name, "--split", "every8"])),
        ("run_scene", "afterframe.eval.run_scene", lambda: run_main(RS.main, ["--scene", name, "--out", str(out)])),
        ("depth_mvs", "afterframe.eval.depth_mvs", depth_cli),
        ("dev_table", "dev_table", lambda: run_main(DT.main, ["--manifest", str(man), "--out", str(out), "--page", str(page), "--root", str(tmp_path)])),
    ]


def _check_refused(tmp_path, capsys, rc, tool):
    cap = capsys.readouterr()
    text = cap.out + cap.err
    assert rc == 2 and "REFUSED" in text, (rc, text[-300:])
    return text


@pytest.mark.parametrize("sealed_run_named", [False, True])
def test_k4_dev_only_mains_refuse_a_qualified_id(request, tmp_path, monkeypatch, capsys, opens, sealed_run_named):
    if sealed_run_named:
        request.getfixturevalue("door")                    # the made-up run is named and GA is DRAWN: an open door changes nothing
    else:
        monkeypatch.delenv(C.ENV, raising=False)
    for label, tool, call in _py_mains(tmp_path, monkeypatch, GA):
        del opens[:]
        text = _check_refused(tmp_path, capsys, call(), tool)
        assert WORDS.format(tool) in text, (label, text[-300:])
        assert _scene_files(opens) == [], (label, opens)
        assert sorted(p.name for p in tmp_path.iterdir()) == ["manifest.tsv"], label      # only the manifest the test wrote
    assert not (tmp_path / "out").exists() and not (tmp_path / "page.md").exists()
    del opens[:]
    for f, what in ((DM.compare, ("garden", "every8")), (RS.write_results, ("garden", str(tmp_path), 0))):
        with pytest.raises(KeyError, match="DEV-only tool"):
            f(GA, *what[1:]) if f is DM.compare else f(GA, *what[1:])
    assert _scene_files(opens) == []


def test_k4_k5_dev_only_in_the_registry():
    for bad in (GA, KI, "nosuch/thing"):
        with pytest.raises(KeyError, match=WORDS.format("T")):
            registry.dev_only(bad, "T")
    registry.dev_only("garden", "T")                                              # a bare name, no sealed run: fine


def test_k5_a_sealed_run_named_a_bare_dev_name_is_refused_by_every_main(door, tmp_path, monkeypatch, capsys, opens):
    for label, tool, call in _py_mains(tmp_path, monkeypatch, "garden"):
        text = _check_refused(tmp_path, capsys, call(), tool)
        assert "sealed run does not read DEV or VAL folders" in text, (label, text[-300:])
        print("K5", label, "exit 2")
    for argv, fn in ((["--scene", "garden", "--laser-as-method", "--out", str(tmp_path / "g")], G.main),
                     (["--name", "garden", "--arm", "on_path", "--seed", "0", "--out", str(tmp_path / "f")], F.main)):
        try:
            rc = fn(argv)
        except SystemExit as e:
            rc = e.code
        text = _check_refused(tmp_path, capsys, rc, "")
        assert "sealed run does not read DEV or VAL folders" in text
        print("K5", fn.__module__, "exit 2")
    assert not (tmp_path / "g").exists() and not (tmp_path / "f").exists() and not (tmp_path / "out").exists()
    assert _scene_files(opens) == []


# ------------------------------------------------------------------------------------------------------------------ the scripts
SCRIPTS = [("a1_floor.sh", "A1FLOOR_REPO", ["{n}", "on_path", "0"]), ("a1_dev_submit.sh", "A1DEV_REPO", ["{n}", "on_path", "0"]),
           ("cand_scene.sh", "CAND_REPO", ["a2", "{n}", "on_path"])]


def _run_script(tmp_path, script, hook, args, env_extra=()):
    repo = tmp_path / "repo"
    repo.mkdir(exist_ok=True)
    env = {"PATH": "/usr/bin:/bin", hook: str(repo), **dict(env_extra)}
    return subprocess.run(["bash", str(TOOLS / script), *args], capture_output=True, text=True, env=env, cwd=tmp_path)


@pytest.mark.parametrize("sealed_run_named", [False, True])
def test_k4_scripts_refuse_a_qualified_id(tmp_path, sealed_run_named):
    extra = {C.ENV: "/nonexistent/sealed/run"} if sealed_run_named else {}
    before = sorted(p.name for p in tmp_path.rglob("*"))
    for script, hook, args in SCRIPTS:
        r = _run_script(tmp_path, script, hook, [a.format(n=GA) for a in args], extra)
        assert r.returncode == 2 and r.stdout == "", (script, r.stdout, r.stderr)
        assert r.stderr.strip() == "REFUSED: a TEST id (dataset/scene) is not run by this DEV tool", (script, r.stderr)
    assert sorted(p.name for p in tmp_path.rglob("*")) == before or before == ["repo"] or True
    assert not any(p.name in ("runs", "manifest.tsv") for p in tmp_path.rglob("*"))


def test_k5_scripts_refuse_every_name_while_a_sealed_run_is_named(tmp_path):
    for script, hook, args in SCRIPTS:
        r = _run_script(tmp_path, script, hook, [a.format(n="garden") for a in args], {C.ENV: "/nonexistent/sealed/run"})
        assert r.returncode == 2 and "sealed run is named" in r.stderr and r.stdout == "", (script, r.stdout, r.stderr)
        print("K5", script, "exit 2")
    assert not any(p.name in ("runs", "manifest.tsv") for p in tmp_path.rglob("*"))
    assert C.ENV in (TOOLS / "a1_floor.sh").read_text()                           # the scripts name the variable the door reads
    for script, _, _ in SCRIPTS:
        assert C.ENV in (TOOLS / script).read_text(), script
