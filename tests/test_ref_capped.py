"""K1 (growth gate on a made-up state), K2 (the check on made-up masks), K4/K5 (chain refusals). CPU only."""
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image

from afterframe.eval import capped_ref_check as K
from afterframe.recon import train_ref_capped as T

ROOT = Path(__file__).resolve().parents[1]


# ---------------------------------------------------------------- K1
class _Parent:
    """Stands in for gsplat's DefaultStrategy: counts calls, 'grows' by doubling, prunes nothing."""
    refine_start_iter = 500
    refine_every = 100
    reset_every = 3000
    pause_refine_after_reset = 0
    refine_stop_iter = 15000
    refine_scale2d_stop_iter = 0
    calls = {"grow": 0, "prune": 0, "update": 0}

    def step_post_backward(self, params, optimizers, state, step, info, packed=False):
        # the same order as the stock one: update state, grow, prune
        self.calls["update"] += 1
        self._grow_gs(params, optimizers, state, step)
        self.calls["prune"] += 1

    def _grow_gs(self, params, optimizers, state, step):
        self.calls["grow"] += 1
        params["means"] = torch.cat([params["means"], params["means"]])
        return 1, 1


def _fresh():
    _Parent.calls = {"grow": 0, "prune": 0, "update": 0}
    cls, log = T.make_capped_strategy(1000, base=_Parent)
    return cls(), log


def test_gate_function():
    assert T.gate_open(999, 1000) and not T.gate_open(1000, 1000) and not T.gate_open(1001, 1000)
    with pytest.raises(ValueError):
        T.make_capped_strategy(0, base=_Parent)


def test_k1_at_or_above_cap_growth_not_called_count_unchanged_pruning_still_runs():
    s, log = _fresh()
    for n in (1000, 1500):
        p = {"means": torch.zeros(n, 3)}
        s.step_post_backward(p, {}, {}, 600, {})
        assert len(p["means"]) == n
    assert _Parent.calls["grow"] == 0 and _Parent.calls["prune"] == 2
    assert log["blocked_calls"] == 2 and log["first_step_at_cap"] == 600 and log["peak_splats"] == 1500


def test_k1_below_cap_growth_is_called():
    s, log = _fresh()
    p = {"means": torch.zeros(999, 3)}
    s.step_post_backward(p, {}, {}, 600, {})
    assert _Parent.calls["grow"] == 1 and len(p["means"]) == 1998
    assert log["first_step_at_cap"] is None and log["peak_splats"] == 1998 and log["growth_calls"] == 1


def test_k1_real_gsplat_strategy_subclass_builds_and_gates():
    from gsplat import DefaultStrategy
    cls, log = T.make_capped_strategy(10)
    s = cls(verbose=False)
    assert isinstance(s, DefaultStrategy)
    p = torch.nn.ParameterDict({"means": torch.nn.Parameter(torch.zeros(10, 3))})
    assert s._grow_gs(p, {}, {}, 600) == (0, 0) and log["blocked_calls"] == 1 and len(p["means"]) == 10


# ---------------------------------------------------------------- K2
H, W = 40, 60


def _npz(path, nov, obs, unk=None):
    unk = np.zeros((H, W), bool) if unk is None else unk
    nov = np.where(obs, nov, np.nan).astype(np.float32)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, observed=obs, n_views=np.zeros((H, W), np.int16), novelty_deg=nov, unknown=unk)


def _build(tmp, flip_far_frac=0.0, drop_photos=0):
    """Two mask sets 'u' and 'c' over 6 sector photos and 3 every8 photos, plus renders and photos."""
    rng = np.random.default_rng(0)
    sec = [f"S{i}.JPG" for i in range(6)]
    ev = [f"E{i}.JPG" for i in range(3)]
    (tmp / "photos").mkdir()
    for n in sec + ev:
        Image.fromarray(rng.integers(0, 255, (H, W, 3), dtype=np.uint8)).save(tmp / "photos" / n)
    for run in ("rs", "re"):
        (tmp / run / "renders" / "test").mkdir(parents=True)
        for n in (sec if run == "rs" else ev):
            ph = np.asarray(Image.open(tmp / "photos" / n)).copy()
            ph[:, : W // 2] = 255 - ph[:, : W // 2]        # render is wrong in the far (left) half, right (near) half is exact
            ph[:, W // 2:] = np.clip(ph[:, W // 2:].astype(int) + rng.integers(-3, 4, ph[:, W // 2:].shape), 0, 255)
            Image.fromarray(ph.astype(np.uint8)).save(tmp / run / "renders" / "test" / (Path(n).stem + ".png"))
    for k in ("u", "c"):
        for split, names in (("sector", sec), ("every8", ev)):
            d = tmp / k / split
            d.mkdir(parents=True)
            (d / "test.txt").write_text("".join(n + "\n" for n in names))
            (d / "train.txt").write_text("T.JPG\n")
    for si, n in enumerate(sec):
        obs = np.ones((H, W), bool)
        nov = np.full((H, W), 20.0, np.float32)        # all pixels in the 15-30 band
        nov[:, : W // 2] = 70.0                        # left half: 60+ ("far band")
        _npz(tmp / "u" / "sector" / (Path(n).stem + ".npz"), nov, obs)
        obs_c, nov_c = obs.copy(), nov.copy()
        if flip_far_frac:
            far = np.argwhere(nov >= 60)
            take = far[rng.choice(len(far), int(flip_far_frac * obs.sum()), replace=False)]
            obs_c[take[:, 0], take[:, 1]] = False
        if si < drop_photos:                            # this photo stops counting in the >= 15 mask
            nov_c[:] = 2.0
        _npz(tmp / "c" / "sector" / (Path(n).stem + ".npz"), nov_c, obs_c)
    for n in ev:
        obs = np.ones((H, W), bool)
        nov = np.full((H, W), 2.0, np.float32)
        _npz(tmp / "u" / "every8" / (Path(n).stem + ".npz"), nov, obs)
        _npz(tmp / "c" / "every8" / (Path(n).stem + ".npz"), nov, obs)
    from afterframe.eval import metrics as M
    load = lambda n: M.load_image(tmp / "photos" / n)
    return sec, ev, load


def _run(tmp, **kw):
    sec, ev, load = _build(tmp, **kw)
    return K.run_check(tmp / "u", tmp / "c", load, load, tmp / "rs", tmp / "re", sec, ev)


def test_k2_same_set_twice_passes_with_zero_diffs(tmp_path):
    sec, ev, load = _build(tmp_path)
    res = K.run_check(tmp_path / "u", tmp_path / "u", load, load, tmp_path / "rs", tmp_path / "re", sec, ev)
    assert res["primary"]["diff"] == 0.0 and res["guard"]["diff"] == 0.0 and res["photo_count_ge15"]["diff"] == 0
    assert res["same_class_share"]["sector"] == 1.0 and res["passed"] and K.format_result(res).endswith("CAPPED REF CHECK PASS")


def test_k2_ten_percent_of_observed_pixels_flipped_in_far_band_fails_naming_the_line(tmp_path):
    res = _run(tmp_path, flip_far_frac=0.10)
    assert not res["passed"]
    assert any(t.startswith("primary") for t in res["tripped"]) and res["photo_count_ge15"]["diff"] == 0
    assert K.format_result(res).splitlines()[-1].startswith("CAPPED REF CHECK FAIL primary")
    assert abs(res["same_class_share"]["sector"] - 0.9) < 1e-6


def test_k2_photo_count_line_alone_trips(tmp_path):
    res = _run(tmp_path, drop_photos=3)
    assert res["photo_count_ge15"]["diff"] == -3 and res["tripped"][-1].startswith("photo-count")
    assert not any(t.startswith("guard") for t in res["tripped"])
    assert "photo-count" in K.format_result(res).splitlines()[-1]


def test_k2_two_photos_less_is_still_inside_the_line():
    assert K.verdict(0.0, 0.0, -2) == (True, []) and K.verdict(0.1, 0.1, 2)[0] and not K.verdict(0.1001, 0, 0)[0]
    assert not K.verdict(None, 0.0, 0)[0]


def test_lines_are_the_prereg_constants():
    assert (K.PRIMARY_MAX_DB, K.GUARD_MAX_DB, K.PHOTO_COUNT_MAX) == (0.10, 0.10, 2)


# ---------------------------------------------------------------- K4 / K5
def _chain(*args, env=None):
    e = dict(os.environ, CUDA_VISIBLE_DEVICES="", **(env or {}))
    return subprocess.run(["bash", str(ROOT / "tools/ref_capped_chain.sh"), *args], capture_output=True, text=True, cwd=ROOT, env=e)


def test_k4_val_scene_refused_exit_2_before_anything_else():
    r = _chain("scene", "car")
    assert r.returncode == 2 and "REFUSED" in r.stderr and "VAL" in r.stderr and "DRYRUN" not in r.stdout


def test_k5_aloe_without_a_pass_trains_then_refuses_masks(tmp_path):
    chk = ROOT / "runs/capped_check/garden/result.txt"
    if chk.exists() and chk.read_text().strip().splitlines()[-1].startswith("CAPPED REF CHECK PASS"):
        pytest.skip("a PASS exists already: the refusal cannot be shown")
    r = _chain("scene", "aloe", env={"REFCAP_DRYRUN": "1"})
    assert r.returncode == 3, (r.stdout, r.stderr)
    assert "DRYRUN would run" in r.stdout and "--max-splats 6000000" in r.stdout
    assert r.stdout.strip().splitlines()[-1] == "REFUSED: capped reference not trusted"
    assert not (ROOT / "runs/refgeom_capped/aloe").exists()
