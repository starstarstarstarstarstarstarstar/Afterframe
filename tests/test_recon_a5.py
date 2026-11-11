"""A5 trainer: CPU checks (cap rule on a made-up scene, plain loader refuses discs, config keys). GPU part behind AFTERFRAME_GPU_TESTS=1."""
import json
import os
import pickle
from pathlib import Path

import pytest
import torch

from afterframe.recon import train_a5 as T

NEEDED = {"scene", "images", "train_names", "steps", "seed", "renderer", "2dgs"}


def _made_up(n):
    g = torch.Generator().manual_seed(0)
    p = torch.nn.ParameterDict({"means": torch.nn.Parameter(torch.randn(n, 3, generator=g)),
                                "opacities": torch.nn.Parameter(torch.logit(torch.rand(n, generator=g) * 0.9 + 0.05))})
    opts = {k: torch.optim.Adam([v], lr=1e-3) for k, v in p.items()}
    for k, v in p.items():       # give Adam some moments so a misaligned remove would show
        v.grad = torch.ones_like(v)
        opts[k].step()
    return p, opts


def test_cap_removes_the_lowest_opacity_and_keeps_the_rest():
    n, cap = 50, 30
    p, opts = _made_up(n)
    before = torch.sigmoid(p["opacities"].detach()).clone()
    removed = T.enforce_cap(p, opts, {}, cap)
    assert removed == n - cap and len(p["means"]) == cap
    kept_min = torch.sigmoid(p["opacities"].detach()).min()
    assert kept_min >= torch.sort(before).values[n - cap] - 1e-7        # everything below the cut is gone
    assert opts["means"].state[p["means"]]["exp_avg"].shape[0] == cap    # optimiser moments shrank with the parameters


def test_cap_is_a_no_op_under_the_limit():
    p, opts = _made_up(10)
    assert T.enforce_cap(p, opts, {}, 10) == 0 and T.enforce_cap(p, opts, {}, 0) == 0 and len(p["means"]) == 10


def test_splats2d_refuses_items_and_survives_pickle():
    s = T._make_splats2d({"means": torch.zeros(2, 3)})
    with pytest.raises(RuntimeError, match="afterframe.methods.a5.load"):
        list(s.items())
    s2 = pickle.loads(pickle.dumps(s))
    assert isinstance(s2, T.Splats2D) and set(T.plain(s2)) == {"means"}


def test_check_names_are_every_20th_of_8():
    names = [f"{i:03d}" for i in range(200)]
    assert T.check_names(names) == names[:160:20] and len(T.check_names(names)) == 8


def test_cli_has_stock_flags_and_cap():
    a = T.build_parser().parse_args(["--cap", "5", "--steps", "10"])
    assert a.cap == 5 and a.steps == 10


@pytest.mark.skipif(os.environ.get("AFTERFRAME_GPU_TESTS") != "1", reason="GPU smoke (queue job)")
def test_known_run_config_has_loader_keys():
    cfg = json.loads(Path("runs/a5/known/a5_full/config.json").read_text())
    assert NEEDED <= set(cfg) and cfg["renderer"] == "2dgs"
