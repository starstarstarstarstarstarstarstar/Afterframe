"""A2 adapter: CPU checks (switch list, mcmc/cap refusal, config.json keys the SplatModel loader reads). GPU part behind AFTERFRAME_GPU_TESTS=1."""
import json
import os
from pathlib import Path

import pytest

from afterframe.methods import a2

NEEDED = {"scene", "images", "train_names", "steps", "seed"}   # what SplatModel.from_run / A1Model.load / run_scene read


def test_switch_list_is_fixed_and_mcmc_needs_cap(tmp_path):
    assert a2.SWITCHES == ("mcmc", "aa", "exposure", "prune_support")
    (tmp_path / "x.JPG").write_bytes(b"x")
    with pytest.raises(ValueError, match="cap"):
        a2.build(tmp_path, tmp_path / "w", steps=1, seed=0, switches={"mcmc": True})
    with pytest.raises(ValueError, match="unknown switches"):
        a2.build(tmp_path, tmp_path / "w", steps=1, seed=0, switches={"depth_prior": True})


def test_input_guard_is_a1s(tmp_path):
    (tmp_path / "notes.txt").write_text("x")
    with pytest.raises(ValueError, match="training photos only"):
        a2.build(tmp_path, tmp_path / "w", steps=1, seed=0, switches={})


@pytest.mark.skipif(os.environ.get("AFTERFRAME_GPU_TESTS") != "1", reason="GPU smoke (queue job)")
def test_smoke_run_config_has_loader_keys():
    cfg = json.loads(Path("runs/a2/smoke/r6_full/config.json").read_text())
    assert NEEDED <= set(cfg) and cfg["rasterize_mode"] == "antialiased"
    stock = json.loads(Path("runs/a2/smoke/r1_stock/config.json").read_text())
    assert set(stock) <= set(cfg)
