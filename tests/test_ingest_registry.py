"""Step 16: the registry equals docs/DATA_SPLIT.md; pool names are sealed."""
import re
from pathlib import Path

import pytest

from afterframe.ingest import registry

DOC = Path(__file__).resolve().parents[1] / "docs" / "DATA_SPLIT.md"


def _doc_rows():
    rows = []
    for ln in DOC.read_text().splitlines():
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if ln.startswith("| ") and len(c) >= 9 and c[2] in ("DEV", "VAL", "TEST pool"):
            if c[0] != "dycheck_iphone":          # needs the owner; not in the registry by design
                rows.append(dict(dataset=c[0], scene=c[1], role=c[2], laser=c[7], second=c[8]))
    return rows


def test_registry_matches_docs():
    rows = _doc_rows()
    assert len(rows) >= 40
    dv = {r["scene"]: r for r in rows if r["role"] in ("DEV", "VAL")}
    assert sorted(dv) == sorted(registry._T), "registry and DATA_SPLIT.md list different DEV/VAL scenes"
    for n, r in dv.items():
        t = registry._T[n]
        assert (t["dataset"], t["set"]) == (r["dataset"], r["role"]), n
        assert t["has_laser"] == r["laser"].startswith("yes"), n
        assert (t["kind"] == "two-pass") == r["second"].startswith("yes"), n


def test_pool_matches_docs_and_is_sealed():
    pool = {(r["dataset"], r["scene"]) for r in _doc_rows() if r["role"] == "TEST pool"}
    assert pool == set(registry.POOL) and len(pool) == 23
    for d, n in pool:
        with pytest.raises(ValueError, match="sealed until the freeze"):
            registry.scene_dir(n, dataset=d)
    for n in ("facade", "garbage", "Truck", "treehill", "pikachu"):
        with pytest.raises(ValueError, match=n):
            registry.scene_dir(n)


def test_name_shared_between_pool_and_dev_val():
    assert registry.row("flowers")["dataset"] == "nerfbusters"            # the VAL scene
    with pytest.raises(ValueError, match="sealed"):
        registry.row("flowers", "mipnerf360_extra")                         # the pool scene of the same name


def test_mipnerf_folders_and_queries():
    assert registry.scene_dir("garden")[1] == "images_4" and registry.scene_dir("bonsai")[1] == "images_2"
    for n in ("bicycle", "garden", "stump"):
        assert registry.scene_dir(n)[1] == "images_4"
    for n in ("bonsai", "counter", "kitchen", "room"):
        assert registry.scene_dir(n)[1] == "images_2"
    assert registry.scenes(set="DEV", dataset="mipnerf360") and len(registry.scenes(set="DEV")) == 7 + 1 + 2 + 1
    assert registry.scenes(set="VAL", dataset="eth3d") == ["delivery_area", "electro"]
    assert registry.capture_kind("aloe") == "two-pass" and registry.capture_kind("courtyard") == "one-pass"


def test_tanks_and_temples_cameras_come_from_the_registration():
    for n in ("Barn", "Church"):
        assert registry.row(n)["poses"] == "evaluator registration"
    assert registry.row("Caterpillar")["poses"] is None
    with pytest.raises(ValueError, match="no reference cameras yet"):
        registry.scene_dir("Caterpillar")
    from afterframe.ingest.normalise import load_raw
    with pytest.raises(ValueError, match="no reference cameras yet"):
        load_raw("Caterpillar")


def test_unknown_name_raises_keyerror():
    with pytest.raises(KeyError):
        registry.row("nonexistent_scene")
