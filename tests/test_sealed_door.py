"""Step 44: the TEST door. Everything here is made up under tmp_path: a made-up frozen repository (part 1's own builder), a
made-up pool, made-up ledger lines. No pool data, no network, no GPU, nothing of the real repository's ledger."""
import importlib.util
import subprocess
from pathlib import Path

import pytest

from afterframe.ingest import registry
from afterframe.sealed import context as C
from afterframe.sealed import driver as DR
from afterframe.sealed import gates as G

ROOT = Path(__file__).resolve().parents[1]
POOL = [("eth3d", "facade"), ("eth3d", "kicker"), ("mipnerf360_extra", "flowers"), ("nerfbusters", "garbage")]
DRAWN = [("eth3d", "facade"), ("mipnerf360_extra", "flowers")]


def start(origin, run, drawn, replace=None):
    """Ledger lines + overlay of one made-up run folder."""
    G.ledger_append(origin, {"kind": "sealed_start", "seed": 1, "rerun": 0, "folder": run, "rehearsal": True})
    d = origin / "runs" / "sealed" / run
    d.mkdir(parents=True, exist_ok=True)
    if drawn:
        G.ledger_append(origin, {"kind": "sealed_draw", "run": run, "seed": 1, "scenes": [list(p) for p in drawn]})
        DR.write_test_rows(d, drawn)
    if replace:
        G.ledger_append(origin, {"kind": "sealed_replace", "run": run, "failed": ["x", "y"], "reason": "r", "replacement": list(replace)})
        DR.write_test_rows(d, [replace])
    return d


@pytest.fixture
def world(tmp_path, monkeypatch):
    origin = DR.make_made_up_repo(tmp_path / "origin", POOL)
    run = start(origin, "seed1", DRAWN)
    monkeypatch.setattr(C, "CODE_REPO", origin)          # the gates look at the made-up repository
    monkeypatch.setenv(C.ENV, str(run))
    return origin, run


def ctx(run, origin):
    return C.SealedContext(run, code_repo=origin)


def refused(fn, cond):
    with pytest.raises(C.SealedRefusal) as e:
        fn()
    assert f"({cond})" in str(e.value) and "\n" not in str(e.value)
    return str(e.value)


def test_k3_door_opens_for_drawn_and_stays_shut_for_undrawn(world):
    origin, run = world
    c = ctx(run, origin)
    assert c.require("eth3d/facade") == ("eth3d", "facade")
    assert c.require("mipnerf360_extra/flowers") == ("mipnerf360_extra", "flowers")
    refused(lambda: c.require("eth3d/kicker"), "b")            # in the pool, not drawn in this run
    refused(lambda: c.require("nerfbusters/garbage"), "b")
    refused(lambda: c.require("eth3d/nothere"), "b")
    refused(lambda: c.require("facade"), "c")                  # not qualified


def test_c_pool_membership(world):
    origin, run = world
    G.ledger_append(origin, {"kind": "sealed_draw", "run": "seed1", "seed": 1, "scenes": [["eth3d", "garden"]]})
    refused(lambda: ctx(run, origin).require("eth3d/garden"), "c")     # drawn, but not a pool scene


def test_replacement_opens_too(world):
    origin, run = world
    start(origin, "seed2", [("eth3d", "facade")], replace=("nerfbusters", "garbage"))
    c = ctx(origin / "runs" / "sealed" / "seed2", origin)
    assert c.require("nerfbusters/garbage") == ("nerfbusters", "garbage")


def test_k4_other_run_no_ledger_no_draw(world, tmp_path):
    origin, run = world
    y = start(origin, "seed9", [("eth3d", "kicker")])
    refused(lambda: ctx(run, origin).require("eth3d/kicker"), "b")      # drawn only in run Y
    assert ctx(y, origin).require("eth3d/kicker")
    refused(lambda: ctx(y, origin).require("eth3d/facade"), "b")
    nolog = origin / "runs" / "sealed" / "empty"
    nolog.mkdir()
    refused(lambda: ctx(nolog, origin).require("eth3d/facade"), "b")     # a folder with no sealed_start
    nodraw = start(origin, "nodraw", [])
    refused(lambda: ctx(nodraw, origin).require("eth3d/facade"), "b")    # a start but no draw
    refused(lambda: ctx(tmp_path / "elsewhere", origin).require("eth3d/facade"), "b")   # not under runs/sealed


def test_env_unset_refuses_naming_b(monkeypatch):
    monkeypatch.delenv(C.ENV, raising=False)
    refused(C.SealedContext.from_env, "b")


def test_k5_one_byte_of_prereg_and_dirty_tree(world):
    origin, run = world
    c = ctx(run, origin)
    assert c.require("eth3d/facade")
    p = origin / "docs" / "PREREG.md"
    p.write_bytes(p.read_bytes() + b" ")
    refused(lambda: c.require("eth3d/facade"), "a")
    p.write_bytes(p.read_bytes()[:-1])
    assert c.require("eth3d/facade")                       # re-read from files at every call: the door follows the files
    (origin / "VERSION.txt").write_text("dirty\n")
    refused(lambda: c.require("eth3d/facade"), "a")


def test_a_not_frozen_and_no_record(tmp_path):
    o = DR.make_made_up_repo(tmp_path / "o", POOL, frozen=False)
    run = start(o, "seed1", DRAWN)
    refused(lambda: ctx(run, o).require("eth3d/facade"), "a")
    o2 = DR.make_made_up_repo(tmp_path / "o2", POOL)
    run2 = start(o2, "seed1", DRAWN)
    lines = [l for l in (o2 / "runs" / "ledger.jsonl").read_text().splitlines() if '"freeze"' not in l]
    (o2 / "runs" / "ledger.jsonl").write_text("\n".join(lines) + "\n")
    refused(lambda: ctx(run2, o2).require("eth3d/facade"), "a")


def test_real_repo_is_not_frozen_so_default_context_refuses(tmp_path, monkeypatch):
    run = tmp_path / "runs" / "sealed" / "seed1"
    run.mkdir(parents=True)
    monkeypatch.setenv(C.ENV, str(run))
    refused(lambda: C.SealedContext.from_env().require("eth3d/facade"), "a")


def test_k6_collision_and_listings(world, monkeypatch):
    origin, run = world
    dev0, val0 = registry.scenes("DEV"), registry.scenes("VAL")
    t = registry.row("mipnerf360_extra/flowers")
    v = registry.row("flowers")
    assert t["set"] == "TEST" and v["set"] == "VAL" and t["dataset"] == "mipnerf360_extra" and v["dataset"] == "nerfbusters"
    assert registry.source_dir("mipnerf360_extra/flowers") != registry.source_dir("flowers")
    assert registry.source_dir("mipnerf360_extra/flowers") == run / "data" / "mipnerf360_extra" / "flowers"
    assert registry.source_dir("flowers") == registry.DATA / "nerfbusters" / "flowers"
    assert registry.folder_key("mipnerf360_extra/flowers") == "mipnerf360_extra__flowers" and registry.folder_key("flowers") == "flowers"
    assert registry.scenes("DEV") == dev0 and registry.scenes("VAL") == val0
    assert all("/" not in n for n in registry.scenes())
    # plain names behave as before even with the door open
    with pytest.raises(ValueError, match="sealed until the freeze"):
        registry.row("facade")
    # an undrawn qualified id is refused through the registry too
    refused(lambda: registry.row("eth3d/kicker"), "b")
    with pytest.raises(C.SealedRefusal):
        registry.scene_dir("eth3d/kicker")


def test_no_context_messages_are_unchanged(monkeypatch):
    monkeypatch.delenv(C.ENV, raising=False)
    with pytest.raises(KeyError) as e:
        registry.row("mipnerf360_extra/flowers")
    assert str(e.value) == "\"'mipnerf360_extra/flowers' is not a registered DEV/VAL scene\""
    with pytest.raises(ValueError) as e:
        registry.row("facade")
    assert str(e.value) == "'facade' is in the TEST pool (eth3d): sealed until the freeze"
    assert registry.row("flowers")["set"] == "VAL"


def test_run_dev_door(world, monkeypatch, capsys):
    from afterframe.eval import run_dev
    r = run_dev.refuse_unless_dev("eth3d/facade")
    assert r["set"] == "TEST"
    with pytest.raises(run_dev.DevRefusal):
        run_dev.refuse_unless_dev("eth3d/kicker")
    with pytest.raises(run_dev.DevRefusal) as e:
        run_dev.refuse_unless_dev("flowers")                  # VAL still refused
    assert e.value.code == 2 and "VAL set" in e.value.msg
    monkeypatch.delenv(C.ENV)
    with pytest.raises(run_dev.DevRefusal) as e:
        run_dev.refuse_unless_dev("eth3d/facade")
    assert e.value.code == 2 and "not a registered DEV/VAL scene" in e.value.msg


def test_sfm_dev_door_and_folders(world, monkeypatch):
    from afterframe.poses import sfm_dev
    assert sfm_dev.refuse_unless_dev("eth3d/facade")["set"] == "TEST"
    run = world[1]
    assert sfm_dev.own_dir("eth3d/facade", "off_path", 1) == run / "sfm" / "eth3d__facade" / "sector_s1"
    assert sfm_dev.a1_dir("eth3d/facade", "on_path", 0) == run / "a1" / "eth3d__facade" / "every8" / "seed0"
    assert sfm_dev.own_dir("garden", "on_path") == Path("runs/sfm/garden/every8")          # DEV unchanged
    with pytest.raises(C.SealedRefusal):
        sfm_dev.own_dir("eth3d/kicker", "on_path")
    with pytest.raises(ValueError, match="registry set is VAL"):
        sfm_dev.refuse_unless_dev("flowers")
    monkeypatch.delenv(C.ENV)
    with pytest.raises(KeyError):
        sfm_dev.refuse_unless_dev("eth3d/facade")


def test_refgeom_and_scene_dir_folders(world):
    from afterframe.eval import refgeom_scene
    run = world[1]
    d = refgeom_scene.arm_dirs("eth3d/facade", "ignored")
    assert d["off_path"] == run / "refgeom" / "eth3d__facade" / "sector"
    assert refgeom_scene.arm_dirs("garden", "x")["on_path"] == Path("x/garden/every8")
    with pytest.raises(FileNotFoundError, match="not normalised"):
        registry.scene_dir("eth3d/facade")
    with pytest.raises(ValueError, match="360-extra layout"):
        registry.scene_dir("mipnerf360_extra/flowers")


def _fetch_data():
    spec = importlib.util.spec_from_file_location("fetch_data_t", ROOT / "tools" / "fetch_data.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_fetch_door(world, monkeypatch):
    fd = _fetch_data()
    roles = {(d, s): ("TEST pool", "name only") for d, s in POOL}
    fd.check_allowed("eth3d", "facade", roles)                    # drawn: passes
    with pytest.raises(SystemExit) as e:
        fd.check_allowed("eth3d", "kicker", roles)                # not drawn
    assert str(e.value) == "REFUSED eth3d/kicker: role is 'TEST pool' (never downloaded in a builder step)"
    assert fd.data_root("eth3d", ["facade"]) == world[1] / "data" / "eth3d"
    assert fd.data_root("eth3d", ["facade", "kicker"]) == fd.ROOT / "data" / "eth3d"
    monkeypatch.delenv(C.ENV)
    with pytest.raises(SystemExit) as e:
        fd.check_allowed("eth3d", "facade", roles)
    assert str(e.value) == "REFUSED eth3d/facade: role is 'TEST pool' (never downloaded in a builder step)"


def test_overlay_is_in_the_run_folder_only_and_driver_writes_it(world):
    origin, run = world
    import json
    rows = json.loads((run / C.OVERLAY).read_text())
    assert set(rows) == {"eth3d/facade", "mipnerf360_extra/flowers"} and rows["eth3d/facade"]["set"] == "TEST"
    tracked = subprocess.run(["git", "-C", str(origin), "ls-files"], capture_output=True, text=True).stdout
    assert "test_rows" not in tracked
    assert not any(r["set"] == "TEST" for r in registry._T.values())
