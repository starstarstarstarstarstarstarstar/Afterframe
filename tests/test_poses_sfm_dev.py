import pytest

from afterframe.poses import sfm_dev
from afterframe.poses.sfm_dev import own_dir


EXISTING = [("bicycle", "every8"), ("bicycle", "sector"), ("counter", "every8"), ("counter", "sector"),
            ("garden", "every8"), ("garden", "sector"), ("kitchen", "every8"), ("kitchen", "sector"),
            ("stump", "every8"), ("stump", "sector"), ("bonsai", "every8")]
ARM = {"every8": "on_path", "sector": "off_path"}


@pytest.mark.parametrize("name,leaf", EXISTING)
def test_own_dir_keeps_existing_layout(name, leaf):
    assert str(own_dir(name, ARM[leaf], 0)) == f"runs/sfm/{name}/{leaf}"


def test_own_dir_two_pass_one_folder_and_seed_suffix():
    assert own_dir("aloe", "on_path", 0) == own_dir("aloe", "off_path", 0)
    assert str(own_dir("aloe", "off_path", 0)) == "runs/sfm/aloe/pass_a"
    assert str(own_dir("garden", "off_path", 2)) == "runs/sfm/garden/sector_s2"
    assert str(own_dir("art", "on_path", 1)) == "runs/sfm/art/pass_a_s1"


def test_own_dir_bad_arm():
    with pytest.raises(ValueError):
        own_dir("garden", "both", 0)


def test_val_name_refused_before_loader(monkeypatch, capsys):
    def boom(*a, **k):
        raise AssertionError("loader reached")
    monkeypatch.setattr("afterframe.ingest.colmap_scene.load_colmap_scene", boom)
    monkeypatch.setattr("afterframe.eval.scene_splits.arms", boom)
    for n in ("car", "delivery_area", "Church", "facade"):
        assert sfm_dev.main(["--name", n, "--arm", "on_path"]) == 2
    assert "REFUSED" in capsys.readouterr().out
    with pytest.raises(ValueError):
        sfm_dev.refuse_unless_dev("car")


def test_garden_lists_equal_sfm_main():
    from afterframe.eval.splits import canonical_split
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    d = root / "data/mipnerf360/garden"
    if not d.exists():
        pytest.skip("no garden data")
    sc = load_colmap_scene(d, "images_4")
    for arm, kind in (("on_path", "every8"), ("off_path", "sector")):
        want = sorted(canonical_split(kind, "garden", sc.names, sc.w2c, seed=0)[0])
        assert sfm_dev.train_list("garden", arm) == want


def test_seed_scenes():
    assert sfm_dev.seed_scenes() == ["courtyard", "bicycle", "bonsai", "counter"]
