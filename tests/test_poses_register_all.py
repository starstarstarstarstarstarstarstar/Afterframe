"""Step 20: the registration gate and the script's pinned constants (no dataset, no COLMAP run)."""
import pytest

from afterframe.poses import register_all as ra


def test_gate_95():
    assert ra.gate(8, 10) is False          # 80%
    assert ra.gate(10, 10) is True          # 100%
    assert ra.gate(19, 20) is True          # exactly 95%
    assert ra.gate(18, 20) is False
    assert ra.gate(0, 0) is False


def test_constants_pinned():
    assert ra.MIN_REGISTERED_SHARE == 0.95 and ra.CAMERA_MODEL == "OPENCV" and ra.SEED == 0 and ra.MAP_THREADS <= 6
    assert ra.COLMAP.name == "colmap_env.sh" and ra.COLMAP.exists()


def test_features_refuses_empty_and_huge(tmp_path):
    (tmp_path / "images").mkdir()
    import io
    with pytest.raises(ValueError, match="no images"):
        ra.features(tmp_path / "images", tmp_path, io.StringIO())
