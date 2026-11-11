"""A5 adapter: plain loader refuses a 2dgs run, wrapper config rule, chain exit 3 without A1's run, input guard."""
import json
import os
import subprocess
from pathlib import Path

import pytest
import torch

from afterframe.methods import a1, a5
from afterframe.recon import train_a5 as T

REPO = Path(__file__).resolve().parents[1]


def _fake_run(tmp_path, renderer="2dgs"):
    names = [l for l in (REPO / "runs/dev/garden/lists/sector_train.txt").read_text().split() if l][:3]
    n = 5
    sp = {"means": torch.randn(n, 3), "scales": torch.zeros(n, 3), "quats": torch.randn(n, 4), "opacities": torch.zeros(n),
          "sh0": torch.zeros(n, 1, 3), "shN": torch.zeros(n, 15, 3)}
    cfg = {"scene": str(REPO / "runs/sfm/garden/sector"), "images": "images", "steps": 1, "seed": 0, "train_names": names,
           "renderer": renderer, "2dgs": renderer == "2dgs"}
    (tmp_path / "config.json").write_text(json.dumps(cfg))
    torch.save({"splats": T._make_splats2d(sp), "sh_degree": 3, "renderer": renderer, "config": cfg}, tmp_path / "ckpt.pt")
    return names


@pytest.mark.skipif(not (REPO / "runs/sfm/garden/sector").exists(), reason="garden cameras not on disk")
def test_plain_loader_refuses_a_2dgs_run_and_wrapper_loads_it(tmp_path):
    names = _fake_run(tmp_path)
    with pytest.raises(RuntimeError, match="2DGS"):
        a1.A1Model.load(tmp_path, names, "cpu")
    m = a5.A5Model.load(tmp_path, names, "cpu")
    assert m.renderer == "2dgs" and len(m.splats["means"]) == 5 and isinstance(m.splats, a5.Discs)


@pytest.mark.skipif(not (REPO / "runs/sfm/garden/sector").exists(), reason="garden cameras not on disk")
def test_wrapper_refuses_a_run_that_is_not_2dgs(tmp_path):
    names = _fake_run(tmp_path, renderer="3dgs")
    with pytest.raises(ValueError, match="not a 2dgs run"):
        a5.A5Model.load(tmp_path, names, "cpu")


def test_nudge_flag_defaults_false_without_the_file(monkeypatch, tmp_path):
    monkeypatch.setattr(a5, "NUDGE_FILE", tmp_path / "none.json")
    assert a5.nudge_reaches() is False
    (tmp_path / "n.json").write_text(json.dumps({"reaches": True}))
    monkeypatch.setattr(a5, "NUDGE_FILE", tmp_path / "n.json")
    assert a5.nudge_reaches() is True


def test_input_guard_is_a1s(tmp_path):
    (tmp_path / "notes.txt").write_text("x")
    with pytest.raises(ValueError, match="training photos only"):
        a5.build(tmp_path, tmp_path / "w", steps=1, seed=0)


def _chain(tmp_path, *args):
    env = dict(os.environ, A5_A1_ROOT=str(tmp_path / "no_a1"), A5_ROOT=str(tmp_path / "out"), A5_DRY="1")
    return subprocess.run(["bash", str(REPO / "tools/a5_chain.sh"), *args], env=env, capture_output=True, text=True)


def test_chain_capped_exits_3_without_a1_run(tmp_path):
    r = _chain(tmp_path, "a5_capped", "sector")
    assert r.returncode == 3 and "A1's run" in r.stderr


def test_chain_uncapped_dry_run_ends_with_done_line_and_bad_args_exit_2(tmp_path):
    r = _chain(tmp_path, "a5", "sector")
    assert r.returncode == 0 and r.stdout.strip().splitlines()[-1] == "A5 DONE a5 sector"
    assert "--cap" not in r.stdout
    assert _chain(tmp_path, "nope", "sector").returncode == 2 and _chain(tmp_path, "a5", "nope").returncode == 2


def test_capped_chain_passes_a1_count_as_cap(tmp_path):
    d = tmp_path / "no_a1/sector/seed0/model"
    d.mkdir(parents=True)
    (d / "metrics.json").write_text(json.dumps({"num_gaussians": 1234}))
    r = _chain(tmp_path, "a5_capped", "sector")
    assert r.returncode == 0 and "--cap 1234" in r.stdout
