"""Step 52: ONE folder rule. `registry.place(name, kind)` answers where kind K of scene X lives: a registered bare name gets
today's path (tests/data/place_snapshot.json was written from the code at 4a14fff, before any edit), a drawn TEST id gets a folder
inside its sealed run folder, an undrawn id or a bare name inside a sealed run is refused. Everything is made up under tmp_path;
no scene file, no network, no GPU. Known answers K1..K8 are named in the tests; mutations M1..M7 are in the step report."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from afterframe.ingest import registry
from afterframe.poses import sfm_dev
from afterframe.sealed import context as C
from afterframe.sealed import draw as D
from afterframe.sealed import driver as DR

ROOT = Path(__file__).resolve().parents[1]
SNAP = json.loads((ROOT / "tests" / "data" / "place_snapshot.json").read_text())
POOL2 = [("mipnerf360_extra", "garden"), ("eth3d", "kicker"), ("nerfbusters", "garbage"), ("eth3d", "facade")]
KINDS = registry.KINDS
UNDRAWN_TEXT = "REFUSED TEST door (b)"


def _seed():
    for s in range(1, 400):
        d = D.draw(s, POOL2, 4, 2)
        if ("mipnerf360_extra", "garden") in d and ("eth3d", "kicker") not in d:
            return s, d
    raise AssertionError("no seed draws garden without kicker")


SEED, DRAWN = _seed()
GA, KI = "mipnerf360_extra/garden", "eth3d/kicker"
OTHER = "/".join(next(p for p in DRAWN if "/".join(p) != GA))


def _copy_code(dst: Path):
    shutil.copytree(ROOT / "afterframe", dst / "afterframe", ignore=shutil.ignore_patterns("__pycache__"))
    (dst / "tools").mkdir(exist_ok=True)
    for f in ("a1_dev_chain.sh", "refgeom_scene_chain.sh"):
        shutil.copy(ROOT / "tools" / f, dst / "tools" / f)


def _tree(root: Path, skip=()):
    out = {}
    for p in sorted(root.rglob("*")):
        rel = p.relative_to(root).as_posix()
        if "__pycache__" in rel or any(rel == s or rel.startswith(s + "/") for s in skip):
            continue
        out[rel] = (p.stat().st_size if p.is_file() else None)
    return out


@pytest.fixture(scope="module")
def sealed(tmp_path_factory):
    """A made-up frozen origin that carries this code, one driver run stopped after its manifest (door still open)."""
    origin = tmp_path_factory.mktemp("w") / "origin"
    origin.mkdir()
    _copy_code(origin)
    DR.make_made_up_repo(origin, POOL2)
    r = DR.sub(origin, SEED, ["--n", "2", "--cap", "4"], {"SEALED_STOP_AFTER": "manifest"})
    assert r.returncode == 0, r.stderr
    run = origin / "runs" / "sealed" / f"seed{SEED}"
    return origin, run


@pytest.fixture
def door(sealed, monkeypatch):
    origin, run = sealed
    monkeypatch.setattr(C, "CODE_REPO", run / "code")
    monkeypatch.setenv(C.ENV, str(run))
    return origin, run


def _cli_env(run):
    return {"PATH": "/usr/bin:/bin", "PYTHONPATH": str(run / "code"), "PYTHONDONTWRITEBYTECODE": "1", "AFTERFRAME_SEALED_RUN": str(run),
            "A1DEV_PY": sys.executable, "REFGEOM_PY": sys.executable}


# ------------------------------------------------------------------------------------------------------------------ K1
def _abs(p):
    return str(p).replace("<ROOT>", str(registry.ROOT))


def test_k1_identity_for_every_registered_name_and_kind(monkeypatch):
    monkeypatch.delenv(C.ENV, raising=False)
    s = lambda p: str(p).replace(str(registry.ROOT), "<ROOT>")           # noqa: E731
    for n, e in SNAP.items():
        for kind in KINDS:
            assert s(registry.place(n, kind)) == e[kind], (n, kind)
        assert s(registry.place(n, "refgeom", "x")) == f"x/{n}"            # a relative root still replaces the default
        for arm in sfm_dev.ARMS:
            L = e["leaves"][arm]
            assert s(sfm_dev.own_dir(n, arm)) == L["own"] and s(sfm_dev.a1_dir(n, arm)) == L["a1"]
            assert s(sfm_dev.a1_model_dir(n, arm)) == L["model"]
            from afterframe.eval import refgeom_scene
            assert s(refgeom_scene.arm_dirs(n)[arm]) == L["refgeom"]
        assert s(registry.source_dir(n)) == e["data"]
        assert s(registry.scene_dir(n)[0] if registry.row(n)["dataset"] == "mipnerf360" else registry.place(n, "ingest")) == e["scene_dir"]


def test_k1_a1_dry_line_is_byte_identical(tmp_path):
    t = tmp_path / "repo"
    for f in ("afterframe/eval/run_dev.py", "runs/sfm/garden/sector/sfm.json", "runs/refgeom/garden/sector/test.txt",
              "runs/dev/garden/ref_oracle_s0/ckpt.pt"):
        (t / f).parent.mkdir(parents=True, exist_ok=True)
        (t / f).write_text("")
    (t / "runs/dev/garden/lists").mkdir(parents=True)
    (t / "runs/dev/garden/lists/sector_train.txt").write_text("a.JPG\n")
    site = tmp_path / "site"
    site.mkdir()
    (site / "sitecustomize.py").write_text(
        "import afterframe.eval.scene_splits as S\n"
        "S.arms = lambda name, seed=0: {'on_path': (['a.JPG'], ['b.JPG']), 'off_path': (['a.JPG'], ['b.JPG']), 'info': {}}\n")
    env = dict(os.environ, A1DEV_REPO=str(t), A1DEV_PY=sys.executable, A1DEV_PYPATH=f"{ROOT}:{site}", A1DEV_DRY="1")
    env.pop(C.ENV, None)
    r = subprocess.run(["bash", str(ROOT / "tools/a1_dev_chain.sh"), "garden", "off_path", "0"], capture_output=True, text=True, env=env)
    assert r.returncode == 0 and r.stdout == (
        "DRY garden off_path 0 own=runs/sfm/garden/sector list=runs/dev/garden/lists/sector_train.txt masks=runs/refgeom/garden/sector "
        "out=runs/a1/garden/sector/seed0 model=runs/a1/garden/sector/seed0/model\n"), (r.stdout, r.stderr)


# ------------------------------------------------------------------------------------------------------------------ K2
NOCTX = [GA, KI, "nosuch/thing"]


def test_k2_no_context_refuses_every_entry_point_and_writes_nothing(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv(C.ENV, raising=False)
    monkeypatch.chdir(tmp_path)
    from afterframe.eval import refgeom_scene, run_dev, scene_splits
    from afterframe.ingest import normalise
    before = _tree(tmp_path)
    for i in NOCTX:
        for kind in KINDS:
            with pytest.raises((KeyError, ValueError)):
                registry.place(i, kind)
        with pytest.raises((KeyError, ValueError)):
            registry.row(i)
        with pytest.raises((KeyError, ValueError)):
            scene_splits.arms(i)
        for flag in ("--print-dir", "--print-a1-dir", "--print-model-dir", "--print-mask-dir", "--print-dev-dir", "--print-refgeom-dir"):
            assert sfm_dev.main(["--name", i, "--arm", "on_path", flag]) == 2
        assert "REFUSED" in capsys.readouterr().out
        with pytest.raises(SystemExit) as e:
            run_dev.main(["--name", i, "--out", str(tmp_path / "out")])
        assert e.value.code == 2
        with pytest.raises((KeyError, ValueError)):
            refgeom_scene.main(["--name", i])
        with pytest.raises((KeyError, ValueError)):
            normalise.main(["--scene", i])
    assert _tree(tmp_path) == before


def test_k2_chain_scripts_refuse_in_a_made_up_copy(tmp_path):
    code = tmp_path / "code"
    code.mkdir()
    _copy_code(code)
    env = {"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1", "A1DEV_PY": sys.executable, "REFGEOM_PY": sys.executable}
    before = _tree(tmp_path)
    for i in NOCTX:
        for cmd in (["a1_dev_chain.sh", i, "on_path", "0"], ["refgeom_scene_chain.sh", i]):
            r = subprocess.run(["bash", str(code / "tools" / cmd[0]), *cmd[1:]], capture_output=True, text=True, env=env, cwd=tmp_path)
            assert r.returncode == 3 and r.stdout.startswith("REFUSED"), (cmd, r.stdout, r.stderr[-300:])
    assert _tree(tmp_path) == before


# ------------------------------------------------------------------------------------------------------------------ K3
def _all_places(i):
    return {k: registry.place(i, k) for k in KINDS}


def test_k3_drawn_id_every_kind_inside_the_run_and_apart(door):
    origin, run = door
    runr = run.resolve()
    a, b = _all_places(GA), _all_places(OTHER)
    allp = list(a.values()) + list(b.values())
    assert len({str(p) for p in allp}) == len(allp)                       # no two kinds, no two scenes share a folder
    for p in allp:
        assert p.resolve().is_relative_to(runr), p
    assert a["data"] == run / "data" / "mipnerf360_extra" / "garden" and a["ingest"] == run / "ingest" / "mipnerf360_extra" / "garden"
    assert a["sfm"] == run / "sfm" / "mipnerf360_extra__garden" and a["dev"] == run / "dev" / "mipnerf360_extra__garden"
    snap = [Path(_abs(v)) if _abs(v).startswith("/") else ROOT / _abs(v) for e in SNAP.values() for k, v in e.items() if k in KINDS]
    for p in allp:
        for q in snap:
            assert p != q and not p.is_relative_to(q), (p, q)
    # the module path functions end in the same rule
    assert sfm_dev.own_dir(GA, "on_path") == a["sfm"] / "every8"
    assert sfm_dev.a1_model_dir(GA, "off_path") == a["a1"] / "sector" / "seed0" / "model"
    from afterframe.eval import refgeom_scene
    assert refgeom_scene.arm_dirs(GA)["off_path"] == a["refgeom"] / "sector"
    assert registry.source_dir(GA) == a["data"]


def test_k3_the_cli_prints_the_run_folder_for_a_drawn_id(door, capsys):
    _, run = door
    for flag, kind in (("--print-dev-dir", "dev"), ("--print-refgeom-dir", "refgeom")):
        assert sfm_dev.main(["--name", GA, "--arm", "on_path", flag]) == 0
        assert capsys.readouterr().out.strip() == str(registry.place(GA, kind))


# ------------------------------------------------------------------------------------------------------------------ K4
def test_k4_undrawn_id_refused_by_every_entry_point_with_the_doors_message(door, capsys, tmp_path, monkeypatch):
    origin, run = door
    from afterframe.eval import refgeom_scene, run_dev, scene_splits
    from afterframe.ingest import normalise
    before = _tree(run.parent.parent.parent)
    for kind in KINDS:
        with pytest.raises(C.SealedRefusal, match=r"\(b\)"):
            registry.place(KI, kind)
    for fn in (lambda: registry.row(KI), lambda: scene_splits.arms(KI), lambda: sfm_dev.own_dir(KI, "on_path"),
               lambda: refgeom_scene.main(["--name", KI]), lambda: registry.source_dir(KI)):
        with pytest.raises(C.SealedRefusal, match=r"\(b\)"):
            fn()
    for flag in ("--print-dir", "--print-a1-dir", "--print-model-dir", "--print-mask-dir", "--print-dev-dir", "--print-refgeom-dir"):
        assert sfm_dev.main(["--name", KI, "--arm", "on_path", flag]) == 2
        assert UNDRAWN_TEXT in capsys.readouterr().out
    with pytest.raises(run_dev.DevRefusal) as e:
        run_dev.main(["--name", KI, "--out", str(tmp_path / "o")])
    assert UNDRAWN_TEXT in e.value.msg
    assert normalise.main(["--scene", KI]) == 2 and UNDRAWN_TEXT in capsys.readouterr().out
    assert _tree(run.parent.parent.parent) == before and not (tmp_path / "o").exists()


def test_k4_k5_chain_scripts_in_the_runs_own_clone(sealed):
    origin, run = sealed
    clone = run / "code"
    before = _tree(origin, skip=("runs/ledger.jsonl",))
    cases = [(KI, UNDRAWN_TEXT), ("garden", "does not read DEV or VAL folders")]
    for i, text in cases:
        for cmd in (["a1_dev_chain.sh", i, "on_path", "0"], ["refgeom_scene_chain.sh", i]):
            r = subprocess.run(["bash", str(clone / "tools" / cmd[0]), *cmd[1:]], capture_output=True, text=True, env=_cli_env(run), cwd=clone)
            assert r.returncode == 3 and text in r.stdout, (cmd, r.stdout, r.stderr[-300:])
    # a drawn id passes the rule and goes on to the next refusal: the cameras are not there, in the RUN folder
    r = subprocess.run(["bash", str(clone / "tools/a1_dev_chain.sh"), GA, "on_path", "0"], capture_output=True, text=True, env=_cli_env(run), cwd=clone)
    assert r.returncode == 3 and f"own cameras absent: {run}/sfm/mipnerf360_extra__garden/every8/sfm.json" in r.stdout, r.stdout
    assert _tree(origin, skip=("runs/ledger.jsonl",)) == before


# ------------------------------------------------------------------------------------------------------------------ K5
def test_k5_bare_name_refused_by_the_rule_and_each_cli(door, capsys, tmp_path):
    from afterframe.eval import refgeom_scene, run_dev
    from afterframe.ingest import normalise
    for kind in KINDS:
        with pytest.raises(C.SealedRefusal, match="does not read DEV or VAL folders"):
            registry.place("garden", kind)
    for flag in ("--print-dir", "--print-a1-dir", "--print-model-dir", "--print-mask-dir", "--print-dev-dir", "--print-refgeom-dir"):
        assert sfm_dev.main(["--name", "garden", "--arm", "on_path", flag]) == 2
        assert "does not read DEV or VAL folders" in capsys.readouterr().out
    with pytest.raises(run_dev.DevRefusal) as e:
        run_dev.main(["--name", "garden", "--out", str(tmp_path / "o")])
    assert "does not read DEV or VAL folders" in e.value.msg
    with pytest.raises(C.SealedRefusal):
        refgeom_scene.main(["--name", "garden"])
    assert normalise.main(["--scene", "garden"]) == 2 and "does not read" in capsys.readouterr().out
    assert not (tmp_path / "o").exists()


# ------------------------------------------------------------------------------------------------------------------ K6
def test_k6_a_whole_stub_run_writes_only_the_ledger_and_the_run_folder(tmp_path):
    origin = tmp_path / "origin"
    origin.mkdir()
    _copy_code(origin)
    DR.make_made_up_repo(origin, POOL2)
    before = _tree(origin, skip=("runs/ledger.jsonl", "runs/sealed"))
    r = DR.sub(origin, SEED, ["--n", "2", "--cap", "4"])
    assert r.returncode == 0, r.stderr
    run = origin / "runs" / "sealed" / f"seed{SEED}"
    assert _tree(origin, skip=("runs/ledger.jsonl", "runs/sealed")) == before
    assert (run / "data" / "mipnerf360_extra" / "garden" / "stub.txt").exists()
    assert not (origin / "data").exists()


# ------------------------------------------------------------------------------------------------------------------ K7
def test_k7_a_test_row_is_in_no_listing(door, monkeypatch):
    from afterframe.eval import dev_table  # noqa: F401  (imported: the table builder reads the same registry)
    assert registry.row(GA)["set"] == "TEST"                              # the overlay holds the drawn rows
    listed = [registry.scenes(), registry.scenes("DEV"), registry.scenes("VAL"), registry.scenes("TEST"), registry.scenes(None, "eth3d"),
              registry.scenes(usable_only=True), sfm_dev.seed_scenes()]
    for lst in listed:
        assert all("/" not in n for n in lst) and not (set(lst) & {GA, OTHER, "garbage", "facade"} - set(registry.scenes("DEV") + registry.scenes("VAL")))
    assert registry.scenes("TEST") == []
    # a TEST row that does sit in the table is still filtered
    monkeypatch.setitem(registry._T, "tt", dict(registry._T["garden"], name="tt", set="TEST"))
    assert "tt" not in registry.scenes() and "tt" not in registry.scenes("TEST") and "tt" not in registry.scenes(usable_only=True)
    from afterframe.eval import run_dev
    assert "tt" not in run_dev.readiness.__code__.co_consts       # readiness lists through registry.scenes(set="DEV")


# ------------------------------------------------------------------------------------------------------------------ K8
def test_k8_scripts_take_the_repository_from_their_own_location(tmp_path):
    for f in ("a1_dev_chain.sh", "refgeom_scene_chain.sh"):
        assert "/home/star/Projects/Afterframe" not in (ROOT / "tools" / f).read_text()
    code = tmp_path / "clone"
    code.mkdir()
    _copy_code(code)
    spy = tmp_path / "spy.sh"
    spy.write_text('#!/bin/bash\necho "$PWD|$PYTHONPATH" >> "$SPY_LOG"\nexit 1\n')
    spy.chmod(0o755)
    log = tmp_path / "spy.log"
    env = {"PATH": "/usr/bin:/bin", "A1DEV_PY": str(spy), "REFGEOM_PY": str(spy), "SPY_LOG": str(log)}
    for cmd in (["a1_dev_chain.sh", "garden", "on_path", "0"], ["refgeom_scene_chain.sh", "garden"]):
        subprocess.run(["bash", str(code / "tools" / cmd[0]), *cmd[1:]], capture_output=True, text=True, env=env, cwd="/")
    lines = log.read_text().splitlines()
    assert len(lines) >= 2 and all(l == f"{code}|{code}" for l in lines), lines
