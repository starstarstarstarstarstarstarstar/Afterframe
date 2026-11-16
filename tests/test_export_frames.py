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


def test_frame_quality_option(tmp_path):
    """a smooth picture written at quality 92 is nearer the source than at the default 85, and the default is unchanged (X23 record 2)"""
    y, x = np.mgrid[0:240, 0:320]
    src = np.stack([(x * 0.7 + y * 0.2) % 256, (x * 0.3 + 40 * np.sin(y / 9.0) + 100) % 256, (y * 0.9 + 20 * np.cos(x / 7.0) + 60) % 256], -1).astype(np.uint8)
    cv2.imwrite(str(tmp_path / "a.png"), src)
    export_frames(tmp_path, ["a.png"], ["a.png"], tmp_path / "d")
    export_frames(tmp_path, ["a.png"], ["a.png"], tmp_path / "q85", quality=85)
    export_frames(tmp_path, ["a.png"], ["a.png"], tmp_path / "q92", quality=92)
    assert (tmp_path / "d" / "0000.jpg").read_bytes() == (tmp_path / "q85" / "0000.jpg").read_bytes()  # default = 85
    err = lambda d: float(((cv2.imread(str(tmp_path / d / "0000.jpg")).astype(np.float64) - src) ** 2).mean())
    assert err("q92") < err("q85")
    assert (tmp_path / "q92" / "0000.jpg").stat().st_size > (tmp_path / "q85" / "0000.jpg").stat().st_size
