"""tools/guess_self_bundle.py: the scene.json of a self guess bundle (CPU, toy bundles)."""
import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("guess_self_bundle", Path(__file__).resolve().parent.parent / "tools/guess_self_bundle.py")
T = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(T)
NAMES = ["a.jpg", "b.jpg", "c.jpg"]


@pytest.fixture
def parent(tmp_path):
    d = tmp_path / "parent"
    d.mkdir()
    (d / "scene.json").write_text(json.dumps({"splats": 10, "cameras": [{"name": n} for n in NAMES]}))
    (d / "scene.ply").write_bytes(b"ply\n")
    return d


def _cd(tmp_path, names=NAMES, depth=(1.0, 2.0, 3.0), name="cd.json"):
    p = tmp_path / name
    p.write_text(json.dumps({"model": "m", "names": list(names), "depth": list(depth)}))
    return p


def test_writes_only_a_scene_json_with_the_contract(parent, tmp_path):
    out = tmp_path / "out"
    T.build(parent, "owner_x", _cd(tmp_path, names=["c.jpg", "a.jpg", "b.jpg"], depth=(3.0, 1.0, 2.0)), out)
    assert [p.name for p in out.iterdir()] == ["scene.json"]
    d = json.loads((out / "scene.json").read_text())
    assert d["kind"] == "guess" and d["self"] is True and d["label"] == "plausible, unverified" and d["splats"] == 10
    sha = T.names_sha256(NAMES)
    assert d["parent"] == {"bundle": "owner_x", "splats": 10, "camera_names_sha256": sha}
    assert d["cam_depth"]["names_sha256"] == sha and d["cam_depth"]["depth"] == [1.0, 2.0, 3.0]   # the parent's order, not the file's
    assert d["provenance"]["stores_splats"] is False and "nothing is generated" in d["provenance"]["generator"] and "research" in d["provenance"]["generator"]
    assert "file" not in d


def test_link_points_at_out_and_replaces_a_stale_link(parent, tmp_path):
    out, link = tmp_path / "out", tmp_path / "pub" / "name"
    link.parent.mkdir()
    link.symlink_to(parent)
    T.build(parent, "n", _cd(tmp_path), out, link)
    assert link.is_symlink() and link.resolve() == out.resolve()
    real = tmp_path / "pub" / "real"
    real.mkdir()
    with pytest.raises(SystemExit, match="not a symlink"):
        T.build(parent, "n", _cd(tmp_path), out, real)


@pytest.mark.parametrize("where", ["same", "inside"])
def test_refuses_out_inside_the_parent(parent, tmp_path, where):
    with pytest.raises(SystemExit, match="inside the parent"):
        T.build(parent, "n", _cd(tmp_path), parent if where == "same" else parent / "g")
    assert not (parent / "g").exists()


def test_refuses_out_under_runs_make(parent, tmp_path):
    with pytest.raises(SystemExit, match="runs/make"):
        T.build(parent, "n", _cd(tmp_path), T.ROOT / "runs/make/never_written_by_this_test")


def test_refuses_an_out_holding_a_faithful_bundle(parent, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "scene.json").write_text(json.dumps({"splats": 1, "cameras": []}))
    with pytest.raises(SystemExit, match="not a guess bundle"):
        T.build(parent, "n", _cd(tmp_path), out)


def test_a_rerun_over_a_guess_bundle_is_allowed(parent, tmp_path):
    out = tmp_path / "out"
    T.build(parent, "n", _cd(tmp_path), out)
    T.build(parent, "n", _cd(tmp_path, depth=(5.0, 5.0, 5.0), name="cd2.json"), out)
    assert json.loads((out / "scene.json").read_text())["cam_depth"]["depth"] == [5.0, 5.0, 5.0]


def test_refuses_a_guess_parent(parent, tmp_path):
    (parent / "scene.json").write_text(json.dumps({"kind": "guess", "splats": 1, "cameras": [{"name": n} for n in NAMES]}))
    with pytest.raises(SystemExit, match="itself a guess bundle"):
        T.build(parent, "n", _cd(tmp_path), tmp_path / "out")


def test_refuses_other_camera_names(parent, tmp_path):
    with pytest.raises(SystemExit, match="differ"):
        T.build(parent, "n", _cd(tmp_path, names=["a.jpg", "b.jpg", "z.jpg"]), tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_refuses_duplicate_names_and_wrong_length(parent, tmp_path):
    with pytest.raises(SystemExit, match="duplicates"):
        T.build(parent, "n", _cd(tmp_path, names=["a.jpg", "a.jpg", "b.jpg"]), tmp_path / "out")
    with pytest.raises(SystemExit, match="depth values"):
        T.build(parent, "n", _cd(tmp_path, depth=(1.0, 2.0)), tmp_path / "out")


@pytest.mark.parametrize("bad", [0.0, -1.0, float("nan"), float("inf"), None, True])
def test_refuses_a_depth_that_is_not_finite_and_positive(parent, tmp_path, bad):
    p = tmp_path / "cdbad.json"
    p.write_text(json.dumps({"names": NAMES, "depth": [1.0, bad, 3.0]}))
    with pytest.raises(SystemExit, match="not finite"):
        T.build(parent, "n", p, tmp_path / "out")
