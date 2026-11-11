"""Known answers for afterframe/eval/dev_table.py (CPU only; made-up score files in a temporary folder, real schema)."""
import json
import math
import re
from pathlib import Path

import pytest

from afterframe.eval import bootstrap as B
from afterframe.eval import dev_table as D

BANDS = ("band0", "band1", "band2", "band3", "band4")


class FakeReg:
    def __init__(self, dev, val=("v_one", "v_two"), seed=None):
        self._dev, self._val = list(dev), list(val)
        self._seed = list(seed) if seed else list(dev)[:4]

    def dev(self): return list(self._dev)
    def val_names(self): return list(self._val)
    def kind(self, n): return "one-pass"
    def seed_scenes(self): return list(self._seed)


def _score(base, cand_delta=None, n_img=4, bands=BANDS, floor=10.0, a1_failed=False, nan_at=None, inf_at=None):
    """One scores.json in the own-camera schema. Every image counts in `bands` and in 'primary' when a band >= 2 is in
    `bands`. a1 = `base` dB everywhere; nulls = floor (10) except N1 = base - 3; optional 'cand' = base + cand_delta."""
    def ms(psnr):
        return {"psnr": psnr, "ssim": 0.5, "lpips": 0.3, "n_pixels": 1000}

    def meth(psnr, lp=0.3):
        d = {}
        for v in ("raw", "colour", "refined"):
            d[v] = {}
            for b in bands:
                d[v][b] = ms(psnr)
                d[v][b]["lpips"] = lp
            if any(b in bands for b in BANDS[2:]):
                d[v]["primary"] = ms(psnr)
                d[v]["primary"]["lpips"] = lp
        return d
    imgs = []
    for i in range(n_img):
        methods = {"floor": meth(floor), "N0": meth(floor), "N1": meth(base - 3), "N1x4": meth(base - 3), "a1": meth(base)}
        if cand_delta is not None:
            methods["cand"] = meth(base + cand_delta)
        r = {"image": f"img{i}.jpg", "counted": list(bands) + ["primary"], "frac": {}, "methods": methods, "unobserved": {}, "whole_psnr": {}, "pose_info": {}}
        imgs.append(r)
    if nan_at:
        imgs[nan_at]["methods"]["a1"]["refined"]["primary"]["psnr"] = float("nan")
    if inf_at is not None:
        for v in ("raw", "colour", "refined"):
            imgs[inf_at]["methods"]["a1"][v]["primary"]["psnr"] = float("inf")
    meta = {"scene": "x", "split": "off_path", "steps": 30000, "seed": 0, "registered": 40, "given": 40, "a1_failed": a1_failed,
            "depth_source_masks": "test source", "capture_kind": "one-pass", "split_info": {"rule": "sector", "ratio_sector": 1.7},
            "n_test": n_img, "git": "abc"}
    return {"meta": meta, "images": imgs}


def _world(tmp, scenes, make, seeds_for=(), extra=None):
    """Write scores + manifest for `scenes`; make(scene, arm, seed) -> scores dict or None (not finished)."""
    rows = []
    for s in scenes:
        for arm in D.ARMS:
            for seed in (0,) + (D.SEEDS[1:] if (arm == "off_path" and s in seeds_for) else ()):
                out = f"runs/a1/{s}/{arm}/seed{seed}"
                rows.append(f"{s}\t{arm}\t{seed}\t{out}\tJOB{s}{arm}{seed}\t0")
                d = make(s, arm, seed)
                if d is not None:
                    (tmp / out).mkdir(parents=True, exist_ok=True)
                    (tmp / out / "scores.json").write_text(json.dumps(d))
    (tmp / "m.tsv").write_text("\n".join(rows) + "\n" + (extra or ""))
    (tmp / "docs").mkdir(exist_ok=True)
    (tmp / "docs/PREREG.md").write_text("3. **refined** (the headline variant): at most 100 steps ...\n")
    return tmp / "m.tsv"


def build(tmp, reg, extra_files=True):
    return D.build("m.tsv", str(tmp), reg)


def _sc(i): return [f"s{i}" for i in range(9)]


def test_b1_difference_and_verdict(tmp_path):
    scenes = _sc(0)
    mk = lambda s, arm, seed: _score(25.0, cand_delta=1.0)
    _world(tmp_path, scenes, mk)
    t = D.build("m.tsv", str(tmp_path), FakeReg(scenes))
    a = D.collect(D.read_manifest(tmp_path / "m.tsv"), FakeReg(scenes), str(tmp_path))
    r = D.compare(D.series(a, "cand"), D.series(a, "a1"), 0.1)
    assert r["gain_db"] == pytest.approx(1.00, abs=1e-9) and r["guard_diff_db"] == pytest.approx(1.00, abs=1e-9)
    assert r["verdict"]["verdict"] == "better" and r["n_primary"] == 9
    scenes7 = scenes[:7]
    _world(tmp_path, scenes7, mk)
    a7 = D.collect(D.read_manifest(tmp_path / "m.tsv"), FakeReg(scenes7), str(tmp_path))
    r7 = D.compare(D.series(a7, "cand"), D.series(a7, "a1"), 0.1)
    assert r7["verdict"]["verdict"] == "underpowered: candidate ahead"
    assert t["n_arms_scored"] == 18


def test_b2_sigma(tmp_path):
    scenes = ["c", "b", "d", "e"]
    vals = {0: 20.0, 1: 20.3, 2: 19.7}
    mk = lambda s, arm, seed: _score(vals[seed]) if arm == "off_path" else _score(25.0)
    _world(tmp_path, scenes, mk, seeds_for=scenes)
    reg = FakeReg(scenes)
    t = D.build("m.tsv", str(tmp_path), reg)
    assert t["seeds"]["sigma"] == pytest.approx(B.seed_noise([20.0, 20.3, 19.7]), abs=1e-12)
    page = D.render_page(t)
    assert "sample standard deviation (n-1)" in page and f"{B.seed_noise([20.0, 20.3, 19.7]):.4f}" in page
    # eleven of twelve: remove one seed file
    sd = tmp_path / "runs/a1/e/off_path/seed2/scores.json"
    sd.unlink()
    t = D.build("m.tsv", str(tmp_path), reg)
    page = D.render_page(t) + D.render_slots(t)
    assert t["seeds"]["sigma"] is None and "open: 11 of 12" in page
    assert not re.search(r"sigma\D*\d+\.\d", page, re.I) and not re.search(r"σ\D*\d+\.\d", page)
    assert t["seeds"]["per_scene_sd"] is None
    assert any("needs S4" in str(r.get("note")) for r in t["rehearsals"][1:])


def test_b3_failed_inf_nan(tmp_path):
    scenes = ["a", "b"]
    mk = lambda s, arm, seed: _score(20.0, a1_failed=True, floor=11.0) if s == "a" else _score(22.0, inf_at=1)
    _world(tmp_path, scenes, mk)
    t = D.build("m.tsv", str(tmp_path), FakeReg(scenes))
    page = D.render_page(t)
    assert "A1 failed -> floor" in page
    rows = {r["scene"]: r for r in t["table1"]["rows"]}
    assert rows["a"]["a1_failed"] and rows["a"]["a1"]["refined"] == pytest.approx(20.0)  # the value the scorer wrote, not recomputed
    # inf image is capped: scene mean = (3*22 + 60)/4
    assert rows["b"]["a1"]["refined"] == pytest.approx((3 * 22 + 60) / 4) and math.isfinite(rows["b"]["a1"]["refined"])
    mk2 = lambda s, arm, seed: _score(22.0, nan_at=2)
    _world(tmp_path, ["a"], mk2)
    with pytest.raises(D.DevTableError, match="img2.jpg"):
        D.build("m.tsv", str(tmp_path), FakeReg(["a"]))


def test_b3_chain_failure_marker(tmp_path):
    scenes = ["a", "b"]
    mk = lambda s, arm, seed: None if s == "a" else _score(22.0)
    _world(tmp_path, scenes, mk)
    logs = tmp_path / "runs/queue/logs"
    logs.mkdir(parents=True)
    (logs / "JOBaoff_path0.log").write_text("x\nFAILED a off_path 0: only 2 photos registered (< 3): A1 fails this scene\n")
    t = D.build("m.tsv", str(tmp_path), FakeReg(scenes))
    assert t["arms"]["a/off_path/seed0"]["status"] == "a1_failed_floor_unscored"
    assert t["arms"]["a/on_path/seed0"]["status"] == "pending"
    ms = D.missing(t)
    assert ms[0].startswith("a/off_path/seed0: a1 failed floor unscored")
    assert "A1 failed - floor not scored yet" in D.render_page(t)


def test_b4_band_counting(tmp_path):
    scenes = ["a", "b", "c"]
    mk = lambda s, arm, seed: _score(20.0, bands=("band0", "band3"))
    _world(tmp_path, scenes, mk)
    t = D.build("m.tsv", str(tmp_path), FakeReg(scenes))
    n = {b["mask"]: b["n_scenes"] for b in t["table2"]["bands"]}
    assert n == {"band0": 3, "band1": 0, "band2": 0, "band3": 3, "band4": 0}
    s7 = t["slots"]["S7"]
    assert "0-5: 3" in s7 and "30-60: 3" in s7 and "5-15: 0 (too few scenes)" in s7


def test_b4_band_too_few(tmp_path):
    scenes = ["a", "b"]
    _world(tmp_path, scenes, lambda s, arm, seed: _score(20.0))
    t = D.build("m.tsv", str(tmp_path), FakeReg(scenes))
    assert all(b["too_few"] for b in t["table2"]["bands"]) and "too few scenes" in t["slots"]["S7"]


def test_b5_val_refused_before_open(tmp_path, monkeypatch):
    scenes = ["a"]
    _world(tmp_path, scenes, lambda s, arm, seed: _score(20.0), extra="v_one\toff_path\t0\truns/a1/v_one/sector/seed0\tJ\t0\n")
    touched = []
    real_exists, real_read = D._exists, D._read

    def guard(real):
        def f(p):
            if "v_one" in str(p):
                touched.append(str(p))
                raise AssertionError(f"opened {p}")
            return real(p)
        return f
    monkeypatch.setattr(D, "_exists", guard(real_exists))
    monkeypatch.setattr(D, "_read", guard(real_read))
    with pytest.raises(D.DevTableRefusal, match="v_one"):
        D.build("m.tsv", str(tmp_path), FakeReg(scenes))
    assert touched == []
    assert D.main(["--manifest", "m.tsv", "--root", str(tmp_path), "--out", "o"], FakeReg(scenes)) == 2


def test_b6_percentile_picker():
    # expected written by hand first: values ascending 10..19 -> n=10; 25th -> rank 3, 50th -> rank 5, 75th -> rank 8
    items = [(f"i{k}", 19.0 - k) for k in range(10)]          # shuffled order: i0 = 19 ... i9 = 10
    assert D.nearest_rank(items, 25)[0] == "i7"   # 3rd smallest = 12 -> i7
    assert D.nearest_rank(items, 50)[0] == "i5"   # 5th smallest = 14 -> i5
    assert D.nearest_rank(items, 75)[0] == "i2"   # 8th smallest = 17 -> i2
    assert D.nearest_rank([("b", 1.0), ("a", 1.0), ("c", 1.0)], 50)[0] == "b"   # ties -> name order: a, b, c; rank 2


def test_self_rehearsal_no_difference(tmp_path):
    scenes = _sc(0)[:3]
    _world(tmp_path, scenes, lambda s, arm, seed: _score(25.0))
    t = D.build("m.tsv", str(tmp_path), FakeReg(scenes))
    r = t["rehearsals"][0]
    assert r["verdict"]["verdict"].endswith("no difference")
    assert t["rehearsals"][2]["verdict"] is None and t["rehearsals"][2]["note"] == "needs S4"


def test_check_mode(tmp_path):
    scenes = ["a"]
    _world(tmp_path, scenes, lambda s, arm, seed: _score(20.0))
    assert D.main(["--manifest", "m.tsv", "--root", str(tmp_path), "--out", "o", "--page", "p.md", "--check"], FakeReg(scenes)) == 4
    assert (tmp_path / "p.md").exists() and (tmp_path / "o/table.json").exists()


# ---------------------------------------------------------------------------------------------------- step 47: states in words
def _oom(others):
    h = " ".join(f"Process {i} has {x} MiB memory in use." for i, x in enumerate(others))
    return ("Traceback (most recent call last):\ntorch.OutOfMemoryError: CUDA out of memory. Tried to allocate 1.2 GiB. "
            f"{h} Including non-PyTorch memory, this process has 14.45 GiB memory in use. Of the allocated memory 9 GiB\n")


def _states_world(tmp_path):
    def mk(s, arm, seed):
        d = _score(20.0, a1_failed=(arm == "off_path"))
        if arm == "off_path":
            d["meta"]["floor_evidence"] = [{"kind": "E1", "value": 2}]
        else:
            d["meta"]["mask_dir"] = "runs/refgeom/a/masks_on"
        return d
    _world(tmp_path, ["a"], mk)
    (tmp_path / "runs/refgeom/a/masks_on").mkdir(parents=True)
    (tmp_path / "runs/refgeom/a/masks_on/capped_reference.json").write_text("{}")
    rows = ["a\ton_path\t0\truns/a1/a/on_path/seed0\tJA\t0", "a\toff_path\t0\truns/a1/a/off_path/seed0\tJB\t0",
            "b\ton_path\t0\truns/a1/b/on_path/seed0\tJENV\t0", "b\toff_path\t0\truns/a1/b/off_path/seed0\tJSCORE\t0",
            "c\ton_path\t0\truns/a1/c/on_path/seed0\tJPEND\t0"]          # c off_path: not in the manifest
    (tmp_path / "m.tsv").write_text("\n".join(rows) + "\n")
    logs = tmp_path / "runs/queue/logs"
    logs.mkdir(parents=True)
    (logs / "JENV.log").write_text(_oom([2000.0, 1500.0]) + "FAILED b on_path 0: training\n")
    (logs / "JSCORE.log").write_text("x\nFAILED b off_path 0: scoring\n")
    return FakeReg(["a", "b", "c"], seed=["a"])


def test_k4_every_state_is_a_word_once(tmp_path):
    reg = _states_world(tmp_path)
    t = D.build("m.tsv", str(tmp_path), reg)
    st = {k: v["state"] for k, v in t["arms"].items()}
    assert st["a/on_path/seed0"] == "scored - capped reference"
    assert st["a/off_path/seed0"] == "floor (failed: only 2 photos registered)"
    assert st["b/on_path/seed0"] == "environment failure — re-run needed"
    assert st["b/off_path/seed0"] == "scorer failed (ours)"
    assert st["c/on_path/seed0"] == "pending (JPEND)"
    assert st["c/off_path/seed0"] == "not submitted"
    assert t["set"] == "DEV" and t["units"]["psnr"] == "dB"
    page = D.render_page(t)
    assert "What a cell without a score says" in page
    page = page.split("Usable DEV scenes")[1]            # past the legend, which names every state once
    for w in ("environment failure — re-run needed", "scorer failed (ours)", "pending (JPEND)"):
        assert page.count(w) == 1, w
    assert "not submitted" in page          # also printed for the seed-1/2 runs of scene a that no row covers
    assert "(capped reference)" in page and "A1 failed -> floor (failed: only 2 photos registered): " in page
    ms = D.missing(t)
    assert any("environment failure" in m for m in ms)


def test_a_training_that_failed_once_is_pending_and_says_so(tmp_path):
    _world(tmp_path, ["a"], lambda s, arm, seed: None)
    logs = tmp_path / "runs/queue/logs"
    logs.mkdir(parents=True)
    (logs / "JOBaon_path0.log").write_text(_oom([100.0]) + "FAILED a on_path 0: training\n")
    t = D.build("m.tsv", str(tmp_path), FakeReg(["a"]))
    a = t["arms"]["a/on_path/seed0"]
    assert a["status"] == "pending" and "failed once" in a["note"] and "oom_method" in a["note"]


def test_a_scored_number_is_untouched_by_the_states(tmp_path):
    reg = _states_world(tmp_path)
    t = D.build("m.tsv", str(tmp_path), reg)
    assert t["table1"]["rows"][0]["guard"]["psnr"] == pytest.approx(20.0)
