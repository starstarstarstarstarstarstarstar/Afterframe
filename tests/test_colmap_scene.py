from pathlib import Path

import pytest

from afterframe.ingest.colmap_scene import load_colmap_scene, split_every8

GARDEN = Path(__file__).resolve().parents[1] / "data/mipnerf360/garden"
pytestmark = pytest.mark.skipif(not (GARDEN / "sparse/0").exists(), reason="data/ absent")


def test_garden_loads_and_splits():
    sc = load_colmap_scene(GARDEN, "images_4")
    assert len(sc) == 185
    assert sc.names == sorted(sc.names)
    train, test = split_every8(sc.names)
    assert (len(train), len(test)) == (161, 24)
    assert not set(train) & set(test)
    assert abs(sc.K[0, 0, 2] - sc.width / 2) < 2
    assert abs(sc.K[0, 1, 2] - sc.height / 2) < 2
    assert sc.width < 2000  # really the downscaled folder
    assert len(sc.points) == 138766
    assert sc.points_rgb.shape == (138766, 3)
