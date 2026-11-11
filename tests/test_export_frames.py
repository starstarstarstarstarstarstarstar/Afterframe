import cv2
import numpy as np
import pytest

from afterframe.export.frames import export_frames


def test_refuses_test_image_and_resizes(tmp_path):
    for n in ("a.JPG", "b.JPG", "test.JPG"):
        cv2.imwrite(str(tmp_path / n), (np.random.default_rng(0).random((400, 1200, 3)) * 255).astype(np.uint8))
    with pytest.raises(ValueError):
        export_frames(tmp_path, ["a.JPG", "test.JPG"], ["a.JPG", "b.JPG"], tmp_path / "o")
    assert not (tmp_path / "o" / "0000.jpg").exists()  # refused before writing anything
    n, total = export_frames(tmp_path, ["a.JPG", "b.JPG"], ["a.JPG", "b.JPG"], tmp_path / "o")
    im = cv2.imread(str(tmp_path / "o" / "0001.jpg"))
    assert n == 2 and im.shape[:2] == (320, 960) and total > 0


def test_frame_max_side_option(tmp_path):
    cv2.imwrite(str(tmp_path / "a.JPG"), (np.random.default_rng(0).random((840, 1297, 3)) * 255).astype(np.uint8))
    export_frames(tmp_path, ["a.JPG"], ["a.JPG"], tmp_path / "o", max_side=1297)
    assert cv2.imread(str(tmp_path / "o" / "0000.jpg")).shape[:2] == (840, 1297)  # not resampled
    export_frames(tmp_path, ["a.JPG"], ["a.JPG"], tmp_path / "p")  # default unchanged
    assert max(cv2.imread(str(tmp_path / "p" / "0000.jpg")).shape[:2]) == 960
