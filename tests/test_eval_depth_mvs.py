import numpy as np
import pytest

from afterframe.eval.depth_mvs import convert, read_colmap_array, to_reference_depth, write_colmap_array


def test_roundtrip_and_layout(tmp_path):
    a = np.arange(12, dtype=np.float32).reshape(3, 4) + 1  # H=3, W=4
    p = tmp_path / "x.bin"
    write_colmap_array(p, a)
    assert p.read_bytes().startswith(b"4&3&1&")  # width&height&channels&
    np.testing.assert_array_equal(read_colmap_array(p), a)


def test_row_major_pixel(tmp_path):
    a = np.zeros((2, 5), np.float32)
    a[1, 3] = 7.0  # row 1, col 3
    write_colmap_array(tmp_path / "y.bin", a)
    # hand-built bytes in the documented layout: 10 floats row-major after the header
    raw = (tmp_path / "y.bin").read_bytes()
    floats = np.frombuffer(raw[len(b"5&2&1&"):], "<f4")
    assert floats[1 * 5 + 3] == 7.0
    assert read_colmap_array(tmp_path / "y.bin")[1, 3] == 7.0


def test_three_channels(tmp_path):
    n = np.random.default_rng(0).normal(size=(2, 3, 3)).astype(np.float32)
    write_colmap_array(tmp_path / "n.bin", n)
    np.testing.assert_array_equal(read_colmap_array(tmp_path / "n.bin"), n)


def test_truncated_file_rejected(tmp_path):
    p = tmp_path / "t.bin"
    p.write_bytes(b"4&3&1&" + np.zeros(5, "<f4").tobytes())
    with pytest.raises(ValueError):
        read_colmap_array(p)


def test_invalid_becomes_nan():
    d = to_reference_depth(np.array([[0.0, 2.0], [-1.0, np.inf]], np.float32))
    assert np.isnan(d[0, 0]) and np.isnan(d[1, 0]) and np.isnan(d[1, 1]) and d[0, 1] == 2.0 and d.dtype == np.float32


def test_convert(tmp_path):
    dm = tmp_path / "dense" / "stereo" / "depth_maps"
    dm.mkdir(parents=True)
    a = np.array([[0, 1.5, 2.5], [3, 0, 4]], np.float32)
    write_colmap_array(dm / "IMG_1.JPG.geometric.bin", a)
    write_colmap_array(dm / "IMG_1.JPG.photometric.bin", a * 2)
    s = convert(tmp_path / "dense", tmp_path / "out", "geometric", expect_size=(2, 3))
    d = np.load(tmp_path / "out" / "IMG_1.npy")
    assert d.shape == (2, 3) and np.isnan(d[0, 0]) and d[0, 1] == 1.5
    assert s["n_images"] == 1 and abs(s["coverage_median"] - 4 / 6) < 1e-6
    with pytest.raises(ValueError):
        convert(tmp_path / "dense", tmp_path / "out2", "geometric", expect_size=(3, 3))
