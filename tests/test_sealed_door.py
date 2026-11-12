"""Step 44 / 44b: the TEST door. Everything here is made up under tmp_path: a made-up frozen repository (part 1's own builder),
a made-up pool, made-up ledger lines, a real `git clone --local` of the made-up origin as the code that asks. No pool data,
no network (a fetch is a stub that records its calls), no GPU, nothing of the real repository's ledger.

Each test of the 44b block (T1..T15) names the condition letter it asserts and is meant to fail when its check is removed."""
import importlib.util
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from afterframe.ingest import registry
from afterframe.sealed import context as C
from afterframe.sealed import draw as D
from afterframe.sealed import driver as DR
from afterframe.sealed import gates as G
from afterframe.sealed import identity as I

ROOT = Path(__file__).resolve().parents[1]
POOL = [("eth3d", "facade"), ("eth3d", "kicker"), ("mipnerf360_extra", "flowers"), ("nerfbusters", "garbage")]
SEED = 19                                                        # draw(19, POOL, 4, 2) == [facade, flowers]
DRAWN = D.draw(SEED, POOL, 4, 2)
assert DRAWN == [("eth3d", "facade"), ("mipnerf360_extra", "flowers")]
ORDER = D.order_of(SEED, POOL)
TRUE_REPL = D.next_after(ORDER, DRAWN[:1], [DRAWN[1]], 4)       # the true replacement of flowers: garbage
WRONG_REPL = ("eth3d", "kicker")
assert TRUE_REPL == ("nerfbusters", "garbage")
tid = lambda p: f"{p[0]}/{p[1]}"                                # noqa: E731


def L(origin, obj):
    G.ledger_append(origin, obj)


def l_start(origin, seed=SEED, rerun=0, folder=None, n=2, cap=4, rehearsal=True):
    L(origin, {"kind": "sealed_start", "seed": seed, "rerun": rerun, "folder": folder or G.run_name(seed, rerun),
               "rehearsal": rehearsal, "n": n, "cap": cap})


def l_draw(origin, run, scenes, seed=SEED):
    L(origin, {"kind": "sealed_draw", "run": run, "seed": seed, "scenes": [list(p) for p in scenes]})


def l_replace(origin, run, failed, repl):
    L(origin, {"kind": "sealed_replace", "run": run, "failed": list(failed), "reason": "r", "replacement": list(repl) if repl else None})


def make_clone(origin, run, tag="freeze-rehearsal"):
    """The driver's own kind of clone: `git clone --local` of the made-up origin at <run>/code, checked out at the tag."""
    run.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "--local", "--quiet", str(origin), str(run / "code")], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(run / "code"), "-c", "advice.detachedHead=false", "checkout", "--quiet", tag], check=True, capture_output=True)


def write_rows(run, pairs):
    """The overlay written DIRECTLY (a tampered ledger must still be able to have its rows tested)."""
    rows = {tid(p): registry.sealed_row_template(*p) for p in pairs}
    (run / C.OVERLAY).write_text(json.dumps(rows))


def start(origin, seed=SEED, rerun=0, drawn=DRAWN, replace=None, n=2, cap=4, rehearsal=True, clone=True):
    """Ledger lines + clone + overlay of one made-up run folder. `replace` = [(failed, replacement), ...]."""
    name = G.run_name(seed, rerun)
    d = origin / "runs" / "sealed" / name
    l_start(origin, seed, rerun, n=n, cap=cap, rehearsal=rehearsal)
    d.mkdir(parents=True, exist_ok=True)
    pairs = list(drawn or [])
    if drawn:
        l_draw(origin, name, drawn, seed)
    for f, r in replace or []:
        l_replace(origin, name, f, r)
        pairs.append(r)
    if clone:
        make_clone(origin, d)
    write_rows(d, pairs)
    return d


@pytest.fixture
def at(monkeypatch):
    """at(run) -> a context whose code is the run's own clone (CODE_REPO is what a clone's import would give)."""
    def f(run):
        monkeypatch.setattr(C, "CODE_REPO", Path(run) / "code")
        return C.SealedContext(Path(run))
    return f


@pytest.fixture
def world(tmp_path, monkeypatch):
    origin = DR.make_made_up_repo(tmp_path / "origin", POOL)
    run = start(origin)
    monkeypatch.setattr(C, "CODE_REPO", run / "code")        # the code that asks is the run's own clone
    monkeypatch.setenv(C.ENV, str(run))
    return origin, run


def ctx(run, origin=None):
    return C.SealedContext(run)


def edit_ledger(origin, fn):
    p = origin / "runs" / "ledger.jsonl"
    rows = [json.loads(x) for x in p.read_text().splitlines()]
    rows = fn(rows)
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))



def refused(fn, cond):
    with pytest.raises(C.SealedRefusal) as e:
        fn()
    assert f"({cond})" in str(e.value) and "\n" not in str(e.value)
    return str(e.value)


FA, FL, KI, GA = "eth3d/facade", "mipnerf360_extra/flowers", "eth3d/kicker", "nerfbusters/garbage"


def test_k3_door_opens_for_drawn_and_stays_shut_for_undrawn(world):
    origin, run = world
    c = ctx(run, origin)
    assert c.require(FA) == ("eth3d", "facade")
    assert c.require(FL) == ("mipnerf360_extra", "flowers")
    refused(lambda: c.require(KI), "b")                        # in the pool, not drawn in this run
    refused(lambda: c.require(GA), "b")
    refused(lambda: c.require("eth3d/nothere"), "b")
    refused(lambda: c.require("facade"), "c")                  # not qualified


def test_c_pool_membership(world):
    origin, run = world
    refused(lambda: ctx(run, origin).check_c("eth3d", "garden"), "c")   # not a pool scene of the frozen DATA_SPLIT
    refused(lambda: ctx(run, origin).require("eth3d/a/b"), "c")


def test_replacement_opens_too(world, at):
    origin, run = world
    r2 = start(origin, rerun=1, replace=[(DRAWN[1], TRUE_REPL)])
    c = at(r2)
    assert c.require(GA) == ("nerfbusters", "garbage")
    assert c.require(FA)


def test_k4_other_run_no_ledger_no_draw(world, at, tmp_path):
    origin, run = world
    third = D.draw(SEED, POOL, 4, 3)[2]
    y = start(origin, rerun=1, drawn=D.draw(SEED, POOL, 4, 3), n=3)
    refused(lambda: ctx(run, origin).require(tid(third)), "b")          # drawn only in run Y
    assert at(y).require(tid(third))
    nolog = origin / "runs" / "sealed" / "empty"
    nolog.mkdir()
    make_clone(origin, nolog)
    refused(lambda: at(nolog).require(FA), "b")                          # a folder with no sealed_start
    l_start(origin, 3)                                                   # a start but no draw
    nodraw = origin / "runs" / "sealed" / "seed3"
    nodraw.mkdir()
    make_clone(origin, nodraw)
    refused(lambda: at(nodraw).require(FA), "b")
    refused(lambda: C.SealedContext(tmp_path / "elsewhere").require(FA), "b")   # not under runs/sealed


def test_env_unset_refuses_naming_b(monkeypatch):
    monkeypatch.delenv(C.ENV, raising=False)
    refused(C.SealedContext.from_env, "b")


def test_k5_one_byte_of_prereg_and_dirty_tree(world):
    origin, run = world
    c = ctx(run, origin)
    assert c.require(FA)
    p = run / "code" / "docs" / "PREREG.md"
    p.write_bytes(p.read_bytes() + b" ")
    refused(lambda: c.require(FA), "a")
    p.write_bytes(p.read_bytes()[:-1])
    assert c.require(FA)                                   # re-read from files at every call: the door follows the files
    (run / "code" / "VERSION.txt").write_text("dirty\n")
    refused(lambda: c.require(FA), "a")


def test_a_not_frozen_and_no_record(tmp_path, at):
    o = DR.make_made_up_repo(tmp_path / "o", POOL, frozen=False)
    run = start(o)
    refused(lambda: at(run).require(FA), "a")
    o2 = DR.make_made_up_repo(tmp_path / "o2", POOL)
    run2 = start(o2)
    lines = [l for l in (o2 / "runs" / "ledger.jsonl").read_text().splitlines() if '"freeze"' not in l]
    (o2 / "runs" / "ledger.jsonl").write_text("\n".join(lines) + "\n")
    refused(lambda: at(run2).require(FA), "a")


def test_real_repo_is_not_frozen_so_default_context_refuses(tmp_path, monkeypatch):
    run = tmp_path / "runs" / "sealed" / "seed1"
    run.mkdir(parents=True)
    monkeypatch.setenv(C.ENV, str(run))
    refused(lambda: C.SealedContext.from_env().require(FA), "a")      # this code is not any run's clone


def test_k6_collision_and_listings(world, monkeypatch):
    origin, run = world
    dev0, val0 = registry.scenes("DEV"), registry.scenes("VAL")
    t = registry.row(FL)
    v = registry.row("flowers")
    assert t["set"] == "TEST" and v["set"] == "VAL" and t["dataset"] == "mipnerf360_extra" and v["dataset"] == "nerfbusters"
    assert registry.source_dir(FL) != registry.source_dir("flowers")
    assert registry.source_dir(FL) == run / "data" / "mipnerf360_extra" / "flowers"
    assert registry.source_dir("flowers") == registry.DATA / "nerfbusters" / "flowers"
    assert registry.folder_key(FL) == "mipnerf360_extra__flowers" and registry.folder_key("flowers") == "flowers"
    assert registry.scenes("DEV") == dev0 and registry.scenes("VAL") == val0
    assert all("/" not in n for n in registry.scenes())
    # plain names behave as before even with the door open
    with pytest.raises(ValueError, match="sealed until the freeze"):
        registry.row("facade")
    # an undrawn qualified id is refused through the registry too
    refused(lambda: registry.row(KI), "b")
    with pytest.raises(C.SealedRefusal):
        registry.scene_dir(KI)


def test_no_context_messages_are_unchanged(monkeypatch):
    monkeypatch.delenv(C.ENV, raising=False)
    with pytest.raises(KeyError) as e:
        registry.row(FL)
    assert str(e.value) == "\"'mipnerf360_extra/flowers' is not a registered DEV/VAL scene\""
    with pytest.raises(ValueError) as e:
        registry.row("facade")
    assert str(e.value) == "'facade' is in the TEST pool (eth3d): sealed until the freeze"
    assert registry.row("flowers")["set"] == "VAL"


def test_run_dev_door(world, monkeypatch, capsys):
    from afterframe.eval import run_dev
    r = run_dev.refuse_unless_dev(FA)
    assert r["set"] == "TEST"
    with pytest.raises(run_dev.DevRefusal):
        run_dev.refuse_unless_dev(KI)
    with pytest.raises(run_dev.DevRefusal) as e:
        run_dev.refuse_unless_dev("flowers")                  # VAL still refused
    assert e.value.code == 2 and "VAL set" in e.value.msg
    monkeypatch.delenv(C.ENV)
    with pytest.raises(run_dev.DevRefusal) as e:
        run_dev.refuse_unless_dev(FA)
    assert e.value.code == 2 and "not a registered DEV/VAL scene" in e.value.msg


def test_sfm_dev_door_and_folders(world, monkeypatch):
    from afterframe.poses import sfm_dev
    assert sfm_dev.refuse_unless_dev(FA)["set"] == "TEST"
    run = world[1]
    assert sfm_dev.own_dir(FA, "off_path", 1) == run / "sfm" / "eth3d__facade" / "sector_s1"
    assert sfm_dev.a1_dir(FA, "on_path", 0) == run / "a1" / "eth3d__facade" / "every8" / "seed0"
    assert sfm_dev.own_dir("garden", "on_path") == Path("runs/sfm/garden/every8")          # DEV unchanged
    with pytest.raises(C.SealedRefusal):
        sfm_dev.own_dir(KI, "on_path")
    with pytest.raises(ValueError, match="registry set is VAL"):
        sfm_dev.refuse_unless_dev("flowers")
    monkeypatch.delenv(C.ENV)
    with pytest.raises(KeyError):
        sfm_dev.refuse_unless_dev(FA)


def test_refgeom_and_scene_dir_folders(world):
    from afterframe.eval import refgeom_scene
    run = world[1]
    d = refgeom_scene.arm_dirs(FA, "ignored")
    assert d["off_path"] == run / "refgeom" / "eth3d__facade" / "sector"
    assert refgeom_scene.arm_dirs("garden", "x")["on_path"] == Path("x/garden/every8")
    with pytest.raises(FileNotFoundError, match="not normalised"):
        registry.scene_dir(FA)
    with pytest.raises(ValueError, match="360-extra layout"):
        registry.scene_dir(FL)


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
    monkeypatch.setattr(fd, "read_roles", lambda: roles)
    assert fd.data_root("eth3d", ["facade"]) == world[1] / "data" / "eth3d"
    with pytest.raises(SystemExit) as e:
        fd.data_root("eth3d", ["facade", "kicker"])              # a TEST scene that fails the door never falls to <repo>/data
    assert e.value.code == 2
    monkeypatch.delenv(C.ENV)
    with pytest.raises(SystemExit) as e:
        fd.check_allowed("eth3d", "facade", roles)
    assert str(e.value) == "REFUSED eth3d/facade: role is 'TEST pool' (never downloaded in a builder step)"


def test_overlay_is_in_the_run_folder_only_and_driver_writes_it(world):
    origin, run = world
    rows = json.loads((run / C.OVERLAY).read_text())
    assert set(rows) == {FA, FL} and rows[FA]["set"] == "TEST"
    tracked = subprocess.run(["git", "-C", str(origin), "ls-files"], capture_output=True, text=True).stdout
    assert "test_rows" not in tracked
    assert not any(r["set"] == "TEST" for r in registry._T.values())


# =============================================================================================== step 44b: T1 .. T15
def test_T1_code_outside_the_run_folder_is_refused_a(world, monkeypatch):
    origin, run = world
    for elsewhere in (origin, ROOT):
        monkeypatch.setattr(C, "CODE_REPO", elsewhere)
        refused(lambda: C.SealedContext(run).require(FA), "a")
    assert "code_repo" not in C.SealedContext.__init__.__code__.co_varnames       # nobody chooses who vouches


def test_T2_context_of_run2_from_code_in_run1_is_refused_a(world, at, monkeypatch):
    origin, run = world
    r2 = start(origin, rerun=1)
    assert at(run).require(FA)
    monkeypatch.setattr(C, "CODE_REPO", run / "code")                  # code sits in R1/code
    refused(lambda: C.SealedContext(r2).require(FA), "a")              # ... asked about R2


def test_T3_a_plain_folder_inside_a_frozen_repository_is_refused_a(tmp_path, at):
    origin = DR.make_made_up_repo(tmp_path / "origin", POOL)
    run = start(origin, clone=False)
    code = run / "code"
    shutil.copytree(origin / "docs", code / "docs")                      # no .git of its own: git answers with the origin's
    assert subprocess.run(["git", "-C", str(code), "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() == str(origin)
    refused(lambda: at(run).require(FA), "a")


def test_T4_untracked_file_and_modified_file_in_the_clone_refused_a(world):
    origin, run = world
    c = ctx(run)
    assert c.require(FA)
    (run / "code" / "evil.py").write_text("print('nobody froze me')\n")
    refused(lambda: c.require(FA), "a")
    (run / "code" / "evil.py").unlink()
    assert c.require(FA)
    (run / "code" / "VERSION.txt").write_text("edited\n")
    refused(lambda: c.require(FA), "a")


def test_T5_prereg_sha_not_frozen_no_record_refused_a(tmp_path, at):
    # the record's sha256 differs from the clone's PREREG (tag, commit and tree all agree: only the sha compare can catch it)
    o = DR.make_made_up_repo(tmp_path / "o", POOL)
    run = start(o)
    assert at(run).require(FA)
    def bad_sha(rows):
        for r in rows:
            if r.get("kind") == "freeze":
                r["sha256"] = "0" * 64
        return rows
    edit_ledger(o, bad_sha)
    refused(lambda: at(run).require(FA), "a")
    # the clone's PREREG is a DRAFT although a record, tag and sha256 exist for it (only G1 can catch it)
    o2 = DR.make_made_up_repo(tmp_path / "o2", POOL, frozen=False)
    G.ledger_append(o2, {"kind": "freeze", "sha256": G.sha256_file(G.prereg(o2)), "commit": G.git(o2, "rev-parse", "HEAD")[1], "tag": "freeze-rehearsal"})
    run2 = start(o2)
    refused(lambda: at(run2).require(FA), "a")
    # no record at all
    o3 = DR.make_made_up_repo(tmp_path / "o3", POOL)
    run3 = start(o3)
    edit_ledger(o3, lambda rows: [r for r in rows if r.get("kind") != "freeze"])
    refused(lambda: at(run3).require(FA), "a")


def test_T6_sealed_start_conditions_refused_b(world, at, tmp_path):
    origin, run = world
    name = run.name
    ledger = origin / "runs" / "ledger.jsonl"
    keep = ledger.read_text()
    # no sealed_start
    edit_ledger(origin, lambda rows: [r for r in rows if r.get("kind") != "sealed_start"])
    refused(lambda: at(run).require(FA), "b")
    # two sealed_start
    ledger.write_text(keep)
    l_start(origin)
    refused(lambda: at(run).require(FA), "b")
    # sealed_start BEFORE the freeze line
    ledger.write_text(keep)
    def freeze_last(rows):
        f = [r for r in rows if r.get("kind") == "freeze"]
        return [r for r in rows if r.get("kind") != "freeze"] + f
    edit_ledger(origin, freeze_last)
    refused(lambda: at(run).require(FA), "b")
    # a folder name that does not match the seed (folder == run name, but seed 19 would derive seed19)
    ledger.write_text(keep)
    odd = origin / "runs" / "sealed" / "odd"
    l_start(origin, folder="odd")
    l_draw(origin, "odd", DRAWN)
    make_clone(origin, odd)
    edit_ledger(origin, lambda rows: [r for r in rows if not (r.get("kind") == "sealed_start" and r.get("folder") == name)])
    refused(lambda: at(odd).require(FA), "b")
    ledger.write_text(keep)
    assert at(run).require(FA)


def test_T7_a_hand_typed_draw_is_refused_b(world, at, tmp_path):
    origin, run = world
    ledger = origin / "runs" / "ledger.jsonl"
    keep = ledger.read_text()
    # names a pool scene the seed does not draw
    edit_ledger(origin, lambda rows: [dict(r, scenes=[list(DRAWN[0]), list(WRONG_REPL)]) if r.get("kind") == "sealed_draw" else r for r in rows])
    refused(lambda: at(run).require(KI), "b")
    refused(lambda: at(run).require(FA), "b")
    # the right scenes in another order
    ledger.write_text(keep)
    edit_ledger(origin, lambda rows: [dict(r, scenes=[list(p) for p in reversed(DRAWN)]) if r.get("kind") == "sealed_draw" else r for r in rows])
    refused(lambda: at(run).require(FA), "b")
    # two draw lines
    ledger.write_text(keep)
    l_draw(origin, run.name, DRAWN)
    refused(lambda: at(run).require(FA), "b")


def test_T8_replacements_in_ledger_order(world, at):
    origin, run = world
    ok = start(origin, rerun=1, replace=[(DRAWN[1], TRUE_REPL)])
    c = at(ok)
    assert c.require(GA) and c.require(FA)
    refused(lambda: c.require(FL), "b")                                    # the failed scene is no longer admitted
    refused(lambda: c.require(KI), "b")
    wrong = start(origin, rerun=2, replace=[(DRAWN[1], WRONG_REPL)])       # not next_after's answer
    refused(lambda: at(wrong).require(KI), "b")
    refused(lambda: at(wrong).require(FA), "b")
    ghost = start(origin, rerun=3, replace=[(WRONG_REPL, TRUE_REPL)])      # "failed" was never admitted
    refused(lambda: at(ghost).require(GA), "b")


def test_T9_a_closed_run_is_shut_b(world, at):
    origin, run = world
    c = ctx(run)
    assert c.require(FA)                                                   # opened one line earlier
    L(origin, {"kind": "sealed_done", "run": run.name, "folder": run.name, "seed": SEED, "scored": 2})
    refused(lambda: c.require(FA), "b")
    refused(lambda: c.require(FL), "b")
    r2 = start(origin, rerun=1)
    assert at(r2).require(FA)
    L(origin, {"kind": "sealed_refused", "run": r2.name, "code": 23, "line": "x"})
    refused(lambda: at(r2).require(FA), "b")


def _as_real(monkeypatch, origin):
    root = subprocess.run(["git", "-C", str(origin), "rev-list", "--max-parents=0", "HEAD"], capture_output=True, text=True).stdout.split()
    assert len(root) == 1
    monkeypatch.setattr(I, "REAL_ROOT", root[0])


def test_T10_real_world_conditions(tmp_path, at, monkeypatch):
    origin = DR.make_made_up_repo(tmp_path / "origin", POOL)
    _as_real(monkeypatch, origin)
    assert I.world_kind(origin) == "real"
    ok = start(origin, n=D.N, cap=D.CAP, rehearsal=False, drawn=D.draw(SEED, POOL, D.CAP, D.N))
    c = at(ok)
    assert c.require(FA) and c.network_allowed is True
    reh = start(origin, rerun=1, n=D.N, cap=D.CAP, rehearsal=True, drawn=D.draw(SEED, POOL, D.CAP, D.N))
    refused(lambda: at(reh).require(FA), "b")                              # a rehearsal run in the real world
    small = start(origin, rerun=2, n=2, cap=D.CAP, rehearsal=False)
    refused(lambda: at(small).require(FA), "b")                            # n is not draw.N
    tight = start(origin, rerun=3, n=D.N, cap=2, rehearsal=False, drawn=D.draw(SEED, POOL, 2, D.N))
    refused(lambda: at(tight).require(FA), "b")                            # cap is not draw.CAP


def test_T11_identity():
    roots = subprocess.run(["git", "-C", str(ROOT), "rev-list", "--max-parents=0", "HEAD"], capture_output=True, text=True).stdout.split()
    assert roots == [I.REAL_ROOT]
    assert I.world_kind(ROOT) == "real"


def test_T11b_made_up_repository_is_a_rehearsal_world(tmp_path):
    o = DR.make_made_up_repo(tmp_path / "o", POOL)
    assert I.world_kind(o) == "rehearsal" and I.world_kind(tmp_path) == "rehearsal"


ROLES = {**{(d, s): ("TEST pool", "name only") for d, s in POOL}, ("eth3d", "courtyard"): ("DEV", "fetch")}


class Net:
    """A fetch that RECORDS calls and never opens a connection."""
    def __init__(self, fd, monkeypatch, root):
        self.calls = []
        monkeypatch.setattr(fd, "ROOT", root)
        monkeypatch.setattr(fd, "read_roles", lambda *a, **k: ROLES)
        monkeypatch.setattr(fd, "download", lambda *a, **k: self.calls.append(("download", a)) or (1, "md5"))
        monkeypatch.setattr(fd, "unpack_7z", lambda *a, **k: self.calls.append(("unpack", a)) or 1)
        monkeypatch.setattr(fd, "unpack_zip", lambda *a, **k: self.calls.append(("unpack", a)) or 1)
        monkeypatch.setattr(fd, "fetch_nerfbusters", lambda *a, **k: self.calls.append(("nerfbusters", a, k)) or {})
        def no_net(*a, **k):
            self.calls.append(("urlopen", a))
            raise AssertionError("a connection was opened")
        monkeypatch.setattr(fd.urllib.request, "urlopen", no_net)

    @staticmethod
    def tree(*roots):
        return sorted(str(p) for r in roots for p in Path(r).rglob("*"))


def run_fetch(fd, monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["fetch_data.py", *argv])
    try:
        fd.main()
    except SystemExit as e:
        return e.code
    return 0


def test_T12_mixed_test_and_dev_fetch_exits_2_before_anything(world, monkeypatch, tmp_path):
    origin, run = world
    fd = _fetch_data()
    fake = tmp_path / "fakeroot"
    fake.mkdir()
    net = Net(fd, monkeypatch, fake)
    before = net.tree(tmp_path)
    assert run_fetch(fd, monkeypatch, "eth3d", "facade", "courtyard") == 2
    assert net.calls == [] and net.tree(tmp_path) == before and not (fake / "data").exists()
    # the same call without any sealed run in the environment: still not a path to <repo>/data
    monkeypatch.delenv(C.ENV)
    before = net.tree(tmp_path)
    assert run_fetch(fd, monkeypatch, "eth3d", "facade", "courtyard") not in (0, None)
    assert net.calls == [] and net.tree(tmp_path) == before and not (fake / "data").exists()


def test_T13_test_only_fetch_rehearsal_refused_real_goes_into_the_run_folder(tmp_path, at, monkeypatch):
    origin = DR.make_made_up_repo(tmp_path / "origin", POOL)
    run = start(origin, n=D.N, cap=D.CAP, rehearsal=False, drawn=D.draw(SEED, POOL, D.CAP, D.N))
    at(run)
    monkeypatch.setenv(C.ENV, str(run))
    fd = _fetch_data()
    fake = tmp_path / "fakeroot"
    fake.mkdir()
    net = Net(fd, monkeypatch, fake)
    before = net.tree(tmp_path)
    # made-up repository = rehearsal world: refused before any connection, nothing created
    assert run_fetch(fd, monkeypatch, "nerfbusters", "garbage") == 2
    assert net.calls == [] and net.tree(tmp_path) == before
    # the same repository declared real: the stub is called once, with the output AND the sparse cache inside the run folder
    _as_real(monkeypatch, origin)
    code = run_fetch(fd, monkeypatch, "nerfbusters", "garbage")
    assert code in (0, None)
    assert len(net.calls) == 1 and net.calls[0][0] == "nerfbusters"
    k = net.calls[0][2]
    assert Path(k["out"]).resolve().is_relative_to(run.resolve()) and Path(k["sparse"]).resolve().is_relative_to(run.resolve())
    assert not (fake / "data").exists() and not (fake / "runs").exists()


def test_T14_overlay_validation(world, at, tmp_path, monkeypatch):
    origin, run = world
    rows = json.loads((run / C.OVERLAY).read_text())
    # a row for an undrawn scene hiding in the overlay file is a refusal, not a silent skip
    rows[KI] = registry.sealed_row_template("eth3d", "kicker")
    (run / C.OVERLAY).write_text(json.dumps(rows))
    refused(lambda: registry.row(FA), "b")
    refused(lambda: ctx(run).overlay_row(FA), "b")
    # a bare-name row is refused too, and a bare name never resolves to a TEST row
    del rows[KI]
    rows["facade"] = registry.sealed_row_template("eth3d", "facade")
    (run / C.OVERLAY).write_text(json.dumps(rows))
    refused(lambda: registry.row(FA), "b")
    with pytest.raises(ValueError, match="sealed until the freeze"):
        registry.row("facade")
    # writing a row for an undrawn scene is refused
    del rows["facade"]
    (run / C.OVERLAY).write_text(json.dumps(rows))
    with pytest.raises(C.SealedRefusal):
        C.write_overlay(run, [("eth3d", "kicker")], registry.sealed_row_template)
    assert "eth3d/kicker" not in json.loads((run / C.OVERLAY).read_text())
    # a row that does not describe its own id
    rows[FA]["id"] = KI
    (run / C.OVERLAY).write_text(json.dumps(rows))
    refused(lambda: registry.row(FA), "b")
    # a relative environment value
    monkeypatch.setenv(C.ENV, "runs/sealed/seed19")
    refused(C.SealedContext.from_env, "b")


def test_T15_end_to_end_no_monkeypatch(tmp_path):
    """The driver's own clone, then a subprocess that is that clone's code: drawn -> exit 0, undrawn -> the refusal line."""
    origin = tmp_path / "origin"
    for f in [ROOT / "afterframe" / "__init__.py", *(ROOT / "afterframe" / "sealed").glob("*.py")]:
        dst = origin / f.relative_to(ROOT)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(f, dst)
    DR.make_made_up_repo(origin, POOL)
    r = DR.sub(origin, SEED, ["--n", "2", "--cap", "4"], {"SEALED_STOP_AFTER": "manifest"})
    assert r.returncode == 0, r.stderr
    run = origin / "runs" / "sealed" / f"seed{SEED}"
    clone = run / "code"
    assert (clone / "afterframe" / "sealed" / "context.py").exists()
    env = {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(clone), "AFTERFRAME_SEALED_RUN": str(run), "PYTHONDONTWRITEBYTECODE": "1"}
    code = "from afterframe.sealed import context as C; import sys; print(C.__file__); C.SealedContext.from_env().require(sys.argv[1])"
    ok = subprocess.run([sys.executable, "-c", code, FA], cwd=clone, env=env, capture_output=True, text=True)
    no = subprocess.run([sys.executable, "-c", code, KI], cwd=clone, env=env, capture_output=True, text=True)
    print("T15 drawn  :", ok.returncode, ok.stdout.strip().splitlines()[-1:], ok.stderr.strip()[-200:])
    print("T15 undrawn:", no.returncode, no.stderr.strip().splitlines()[-1:])
    assert ok.returncode == 0 and str(clone) in ok.stdout
    assert no.returncode != 0 and "REFUSED TEST door (b)" in no.stderr


def test_T12b_mixed_call_in_the_real_world_exits_2_before_anything(tmp_path, at, monkeypatch):
    """The rehearsal-world refusal would also stop this call; here the world is real, so only the mixed-call rule can."""
    origin = DR.make_made_up_repo(tmp_path / "origin", POOL)
    run = start(origin, n=D.N, cap=D.CAP, rehearsal=False, drawn=D.draw(SEED, POOL, D.CAP, D.N))
    at(run)
    monkeypatch.setenv(C.ENV, str(run))
    _as_real(monkeypatch, origin)
    fd = _fetch_data()
    fake = tmp_path / "fakeroot"
    fake.mkdir()
    net = Net(fd, monkeypatch, fake)
    before = net.tree(tmp_path)
    assert run_fetch(fd, monkeypatch, "eth3d", "facade", "courtyard") == 2
    assert net.calls == [] and net.tree(tmp_path) == before and not (fake / "data").exists()
