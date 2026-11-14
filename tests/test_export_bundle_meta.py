import json

import pytest

from afterframe.export.bundle import honest_block, read_range


def test_range_default_null_and_copy(tmp_path):
    assert read_range(None) is None
    f = tmp_path / "r.json"
    f.write_text(json.dumps({"band_deg": 12.5, "source": "unit test", "note": "n", "extra": 1}))
    assert read_range(str(f)) == {"band_deg": 12.5, "source": "unit test", "note": "n"}
    f.write_text(json.dumps({"band_deg": 1}))
    with pytest.raises(ValueError):
        read_range(str(f))


def test_honest_thresholds_defaults_stay_3_and_5():
    assert honest_block() == {"min_views": 3, "min_spread_deg": 5.0}
    assert honest_block(4, 7) == {"min_views": 4, "min_spread_deg": 7.0}


def test_raster_mode_follows_the_training_switch():
    from afterframe.export.bundle import raster_mode
    assert raster_mode({}) == "classic"                        # the stock trainer writes no such key
    assert raster_mode({"aa": False}) == "classic" and raster_mode({"aa": True}) == "antialiased"
    assert raster_mode({"rasterize_mode": "antialiased"}) == "antialiased"   # the trainer's own record wins
