"""DyCheck reader (step 33): the convention change on a made-up camera, archive-member refusal, split refusal."""
import json

import numpy as np
import pytest

from afterframe.ingest import dycheck_scene as d


def _cam(orientation, position):
    return d.orientation_position_to_c2w(orientation, position)


def test_point_ahead_right_above_project_correctly():
    K = np.array([[100.0, 0, 50.0], [0, 100.0, 40.0], [0, 0, 1.0]])
    # camera at world (0,0,0) looking along world +x; world y is up, world z is to the camera's LEFT (right-handed)
    # file orientation = world-to-camera rotation whose rows are the camera x(right), y(down), z(forward) in world
    right, down, fwd = np.array([0, 0, -1.0]), np.array([0, -1.0, 0]), np.array([1.0, 0, 0])
    orientation = np.stack([right, down, fwd])
    c2w = _cam(orientation, [0, 0, 0])
    pts = np.array([[5.0, 0, 0], [5.0, 0, -1.0], [5.0, 1.0, 0]])  # ahead, to the right, above
    uv, z = d.project(K, c2w, pts)
    assert np.allclose(uv[0], [50, 40]) and z[0] == pytest.approx(5)
    assert uv[1][0] > 50 and uv[1][1] == pytest.approx(40)
    assert uv[2][1] < 40 and uv[2][0] == pytest.approx(50)
    # reading the same orientation WITHOUT the change is a different (wrong) camera
    wrong = d.orientation_position_to_c2w(orientation, [0, 0, 0], convert=False)
    assert not np.allclose(wrong, c2w)
    uvw, zw = d.project(K, wrong, pts)
    assert zw[0] < 0 or not np.allclose(uvw[0], [50, 40])  # the point ahead ends up BEHIND the wrongly read camera


def test_intrinsics_halved_for_2x():
    K = d.intrinsics({"focal_length": 720.0, "principal_point": [360.0, 480.0], "pixel_aspect_ratio": 1.0})
    assert K[0, 0] == 360.0 and K[0, 2] == 180.0 and K[1, 2] == 240.0


def test_member_check_refuses_escape():
    for bad in ("../x", "/x", "a/../../x"):
        with pytest.raises(ValueError):
            d.check_member_name(bad)
    assert d.check_member_name("rgb/2x/0_00000.png")


def test_loader_refuses_missing_split(tmp_path):
    (tmp_path / "camera").mkdir()
    (tmp_path / "splits").mkdir()
    (tmp_path / "splits" / "train.json").write_text(json.dumps({"frame_names": [], "camera_ids": [], "time_ids": []}))
    with pytest.raises(FileNotFoundError, match="val.json"):
        d.load(tmp_path)


def test_loader_reads_a_made_up_scene(tmp_path):
    (tmp_path / "camera").mkdir()
    (tmp_path / "splits").mkdir()
    cj = {"focal_length": 100.0, "principal_point": [50.0, 40.0], "image_size": [100, 80], "pixel_aspect_ratio": 1.0,
          "orientation": np.eye(3).tolist(), "position": [1.0, 2.0, 3.0]}
    for n in ("0_00000", "1_00000"):
        (tmp_path / "camera" / f"{n}.json").write_text(json.dumps(cj))
    (tmp_path / "splits" / "train.json").write_text(json.dumps({"frame_names": ["0_00000"], "camera_ids": [0], "time_ids": [0]}))
    (tmp_path / "splits" / "val.json").write_text(json.dumps({"frame_names": ["1_00000"], "camera_ids": [1], "time_ids": [0]}))
    s = d.load(tmp_path)
    assert s.train == ["0_00000"] and s.test == ["1_00000"]
    f = s.frames["1_00000"]
    assert f.size == (50, 40) and np.allclose(f.c2w[:3, 3], [1, 2, 3]) and f.K[0, 0] == 50.0
