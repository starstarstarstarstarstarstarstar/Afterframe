"""tools/guess_fixtures_self.py: the review fixtures of the viewer's guess layer (CPU, toy bundles)."""
import importlib.util
import json
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location("guess_fixtures_self", Path(__file__).resolve().parent.parent / "tools/guess_fixtures_self.py")
T = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(T)


def _bundle(d: Path, splats: int, ply: bool = True) -> None:
    d.mkdir(parents=True)
    (d / "scene.json").write_text(json.dumps({"splats": splats, "cameras": [{"name": "a.jpg"}, {"name": "b.jpg"}]}))
    (d / "scene.spz").write_bytes(b"spz")
    if ply:
        (d / "scene.ply").write_bytes(b"ply\n")


@pytest.fixture
def public(tmp_path):
    pub = tmp_path / "public"
    _bundle(pub / "owner_room4_all3", 10)
    _bundle(pub / "owner_room4_couch", 4)
    _bundle(pub / "owner_land1_thin4", 7, ply=False)
    return pub


def test_writes_every_fixture_and_links_the_bundles(public, tmp_path):
    out = tmp_path / "out"
    names = T.build(public, out)
    assert names == sorted(["owner_room4_all3", "owner_room4_couch", "owner_land1_thin4", "guess_fixture_couch", "g_self", "g_self_spz",
                            "g_nospz", "g_wrongbundle", "g_land_self", "g_selfmode"])
    for n in T.BUNDLES:
        assert (out / n).is_symlink() and (out / n).resolve() == (public / n).resolve()


def test_self_fixture_names_no_file_and_holds_both_files(public, tmp_path):
    out = tmp_path / "out"
    T.build(public, out)
    doc = json.loads((out / "g_self/scene.json").read_text())
    assert "file" not in doc and doc["kind"] == "guess" and doc["splats"] == 10
    assert doc["parent"] == {"bundle": "owner_room4_all3", "splats": 10, "camera_names_sha256": T.names_sha256(["a.jpg", "b.jpg"])}
    assert doc["cam_depth"]["names_sha256"] == doc["parent"]["camera_names_sha256"] and len(doc["cam_depth"]["depth"]) == 2
    for f in ("scene.ply", "scene.spz"):
        assert (out / "g_self" / f).resolve() == (public / "owner_room4_all3" / f).resolve()
    assert "TEST FIXTURE" in doc["label"]


def test_named_spz_fixture_holds_only_the_spz(public, tmp_path):
    out = tmp_path / "out"
    T.build(public, out)
    doc = json.loads((out / "g_self_spz/scene.json").read_text())
    assert doc["file"] == "scene.spz"
    assert (out / "g_self_spz/scene.spz").exists() and not (out / "g_self_spz/scene.ply").exists()


def test_a_parent_without_a_ply_gets_no_ply_link(public, tmp_path):
    out = tmp_path / "out"
    T.build(public, out)
    assert (out / "g_land_self/scene.spz").exists() and not (out / "g_land_self/scene.ply").exists()
    assert "file" not in json.loads((out / "g_land_self/scene.json").read_text())


def test_broken_and_wrong_bundle_fixtures(public, tmp_path):
    out = tmp_path / "out"
    T.build(public, out)
    broken = json.loads((out / "g_nospz/scene.json").read_text())
    assert broken["file"] == "missing.spz" and not (out / "g_nospz/missing.spz").exists()
    wrong = json.loads((out / "g_wrongbundle/scene.json").read_text())
    assert wrong["parent"]["bundle"] == "some_other_bundle" and wrong["splats"] == 4
    couch = json.loads((out / "guess_fixture_couch/scene.json").read_text())
    assert couch["parent"]["bundle"] == "owner_room4_all3" and couch["splats"] == 4 and "file" not in couch


def test_a_rerun_drops_a_stale_ply_link(public, tmp_path):
    out = tmp_path / "out"
    T.build(public, out)
    (public / "owner_room4_all3/scene.ply").unlink()
    T.build(public, out)
    assert not (out / "g_self/scene.ply").is_symlink() and (out / "g_self/scene.spz").exists()


@pytest.mark.parametrize("where", ["same", "inside"])
def test_refuses_the_public_folder_as_out(public, where):
    with pytest.raises(SystemExit, match="refused"):
        T.build(public, public if where == "same" else public / "fixtures")


def test_refuses_out_under_runs_make(public):
    with pytest.raises(SystemExit, match="runs/make"):
        T.build(public, T.ROOT / "runs/make/never_written_by_this_test")


def test_refuses_a_public_folder_without_the_bundles(tmp_path):
    with pytest.raises(SystemExit, match="has no"):
        T.build(tmp_path / "empty", tmp_path / "out")


def test_selfmode_fixture_is_a_self_bundle_without_splat_files(public, tmp_path):
    out = tmp_path / "out"
    T.build(public, out)
    d = out / "g_selfmode"
    doc = json.loads((d / "scene.json").read_text())
    assert doc["self"] is True and doc["kind"] == "guess" and "file" not in doc and doc["splats"] == 10
    assert doc["parent"]["bundle"] == "owner_room4_all3" and doc["cam_depth"]["names_sha256"] == doc["parent"]["camera_names_sha256"]
    assert doc["cam_depth"]["depth"] == [0.5, 0.5] and "TEST FIXTURE" in doc["label"]
    assert [p.name for p in d.iterdir()] == ["scene.json"]
    assert "self" not in json.loads((out / "g_self/scene.json").read_text())
