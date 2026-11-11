"""A2 trainer, CPU checks: exposure identity + mean constraint, pruning rule, --mcmc without --cap, config keys, chain script exit 3."""
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pytest
import torch

from afterframe.recon import train_a2 as T

REPO = Path(__file__).resolve().parents[1]


def test_exposure_identity_at_start_and_mean_constraint_after_steps():
    torch.manual_seed(0)
    e = T.Exposure(6)
    M, b = e.matrices()
    assert torch.equal(M, torch.eye(3)[None].repeat(6, 1, 1)) and torch.equal(b, torch.zeros(6, 3))
    rgb = torch.rand(1, 4, 5, 3)
    assert torch.allclose(e(rgb, 2), rgb)
    opt = torch.optim.Adam(e.parameters(), lr=T.EXPOSURE_LR)
    targets = torch.rand(6, 1, 4, 5, 3)             # a different "photo colour" per photo, so the transforms must move
    for _ in range(50):
        loss = sum((e(rgb, j) - targets[j]).abs().mean() for j in range(6))
        loss.backward(); opt.step(); opt.zero_grad()
    M, b = e.matrices()
    eye = torch.eye(3)
    assert (M - eye).abs().max() > 1e-3             # moved off identity
    assert (M.mean(0) - eye).abs().max() < 1e-6 and b.mean(0).abs().max() < 1e-6   # the mean stayed at identity


def test_prune_keeps_exactly_the_supported_splats():
    nv = np.array([0, 1, 2, 3, 4, 3, 10, 2])
    keep = T.keep_mask(nv, 3)
    assert keep.tolist() == [False, False, False, True, True, True, True, False]
    assert keep.sum() == (nv >= 3).sum()


def test_mcmc_without_cap_is_refused():
    a = T.build_parser().parse_args(["--mcmc"])
    with pytest.raises(SystemExit):
        T.check_args(a)
    with pytest.raises(SystemExit):
        T.check_args(T.build_parser().parse_args(["--cap", "5"]))
    T.check_args(T.build_parser().parse_args(["--mcmc", "--cap", "5"]))


def test_strategy_schedule_scales_with_steps_like_the_library_example():
    a = T.build_parser().parse_args(["--mcmc", "--cap", "1000"])
    s = T.make_strategy(a, 30000)
    assert (s.refine_start_iter, s.refine_stop_iter, s.refine_every, s.cap_max) == (500, 25000, 100, 1000)
    s = T.make_strategy(a, 3000)
    assert (s.refine_start_iter, s.refine_stop_iter, s.refine_every) == (50, 2500, 10)


def test_chain_script_exits_3_without_a1_run(tmp_path):
    env = os.environ | {"A2_A1_ROOT": str(tmp_path / "nope"), "A2_ROOT": str(tmp_path / "a2"), "A2_DRY": "1"}
    for variant in ("mcmc", "full"):
        r = subprocess.run(["bash", "tools/a2_chain.sh", variant, "sector"], cwd=REPO, env=env, capture_output=True, text=True)
        assert r.returncode == 3, r.stderr
    r = subprocess.run(["bash", "tools/a2_chain.sh", "aa", "sector"], cwd=REPO, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip().endswith("A2 DONE aa sector")
    r = subprocess.run(["bash", "tools/a2_chain.sh", "full_prune3", "sector"], cwd=REPO, env=env, capture_output=True, text=True)
    assert r.returncode == 4


def test_chain_script_uses_cap_from_a1_metrics(tmp_path):
    m = tmp_path / "a1/sector/seed0/model"; m.mkdir(parents=True)
    (m / "metrics.json").write_text(json.dumps({"num_gaussians": 12345}))
    env = os.environ | {"A2_A1_ROOT": str(tmp_path / "a1"), "A2_ROOT": str(tmp_path / "a2"), "A2_DRY": "1"}
    r = subprocess.run(["bash", "tools/a2_chain.sh", "full", "sector"], cwd=REPO, env=env, capture_output=True, text=True)
    assert r.returncode == 0 and "--mcmc --cap 12345 --aa --exposure" in r.stdout and "a2 score" in r.stdout.replace("methods.a2 score", "a2 score")
