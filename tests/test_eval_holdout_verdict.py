"""holdout_verdict: the primary verdict on hold-out folds (.pq/pq-20261113-rvv/steps/VERDICT_RULE.md).

Synthetic score files are written into tmp_path in the layout `holdout score` writes (scores.json records with
methods[label][variant][mask] = {psnr, ssim, lpips, n_pixels} for the masks an image counts for; views.json rows with
view_type and block). Covers every control of the rule file's "Controls" section, the block bootstrap, the label step,
the rule-12 mapping, the refusals and the "no verdict" cases."""
import json
import math

import numpy as np
import pytest

from afterframe.eval import bootstrap as B
from afterframe.eval import holdout_verdict as HV

PROV = {"set": "DEV", "evaluator": {"commit": "f00dfeedcafe", "dirty": False}, "scene": "/synthetic",
        "list_sha256": {"train": "t" * 64}, "reference_depth": {"kind": "synthetic"}}
SEED_OFF = {0: 0.10, 1: 0.0, 2: -0.05}          # per-seed scene offset: sd = 0.0764 dB, 2 sigma = 0.153 dB


def lab(arm, s):
    return arm if s == 0 else f"{arm}@s{s}"


def write_fold(root, fold, arms, *, n_blocks=8, per_block=4, on_blocks=8, on_per_block=4, gap=2, primary_counts=True,
               drop=(), drop_views_only=(), meta_over=None, nan_at=None, no_block=False):
    """arms: label -> dict(off, on, lp, noise, rs, tov). off: dB added on off-path / gap views; on: dB added on on-path
    views; lp: LPIPS added; noise: sd of a per-view jitter (generator rs); tov: trained_on_view of its rows (default False).
    drop: (label, view) pairs absent from both files; drop_views_only: absent from views.json only;
    nan_at: (label, view) whose refined primary PSNR is NaN."""
    views = [(f"off_{b:02d}_{j}.jpg", "off", f"s4_b{b:03d}") for b in range(n_blocks) for j in range(per_block)]
    views += [(f"on_{b:02d}_{j}.jpg", "on", f"s1_b{b:03d}") for b in range(on_blocks) for j in range(on_per_block)]
    views += [(f"gap_{j}.jpg", "gap", "s2_b000") for j in range(gap)]
    rng = np.random.default_rng(sum(map(ord, fold)))
    base = {v: 20.0 + 2.0 * rng.standard_normal() for v, _, _ in views}
    jit = {label: dict(zip([v for v, _, _ in views],
                           a.get("noise", 0.0) * np.random.default_rng(a.get("rs", 0)).standard_normal(len(views))))
           for label, a in arms.items()}
    all_arms = {"floor": dict(off=-10.0, on=-10.0), **arms}
    images, rows = [], []
    for v, t, blk in views:
        if t == "on":
            counted = ["band0"]
        else:
            counted = ["band2", "primary"] if primary_counts else ["band2"]
        rec = {"image": v, "counted": counted, "frac": {k: 0.3 for k in counted}, "methods": {}, "unobserved": {},
               "whole_psnr": {}, "pose_info": {}, "view": {}}
        for label, a in all_arms.items():
            if (label, v) in drop:
                continue
            p = base[v] + jit.get(label, {}).get(v, 0.0) + (a.get("on", 0.0) if t == "on" else a.get("off", 0.0))
            lp = 0.4 + a.get("lp", 0.0)
            m = {}
            for var, dv in (("raw", -1.0), ("colour", 0.0), ("refined", 0.0)):
                m[var] = {k: {"psnr": p + dv, "ssim": 0.5, "lpips": lp, "n_pixels": 1000} for k in counted}
            if nan_at == (label, v):
                m["refined"]["primary"]["psnr"] = float("nan")
            rec["methods"][label] = m
            rec["view"][label] = {var: {"observed": {"psnr": p + dv, "ssim": 0.5, "lpips": lp, "n_pixels": 5000}}
                                  for var, dv in (("raw", -1.0), ("colour", 0.0), ("refined", 0.0))}
            rec["whole_psnr"][label] = {"raw": p - 2}
            if (label, v) in drop_views_only:
                continue
            row = {"arm": label, "fold": fold, "view": v, "view_type": t, "n_pixels": 10000, "n_observed": 5000,
                   "observed_share": 0.5, "unknown_share": 0.0, "psnr_raw": p - 1.0, "psnr_colour": p, "lpips_raw": lp,
                   "lpips_colour": lp, "ssim_raw": 0.5, "whole_psnr_raw": p - 2, "colour_gain_db": 1.0,
                   "trained_on_view": a.get("tov", False)}
            if not no_block:
                row["block"] = blk
            rows.append(row)
        images.append(rec)
    meta_arms = {}
    for label in all_arms:
        s = int(label.rsplit("@s", 1)[1]) if "@s" in label else 0
        meta_arms[label] = {"oracle": False, "leaky": False, "trained_on_test_views": 0, "trained_outside_train_list": 0,
                            "seed": s}
        meta_arms[label].update((meta_over or {}).get(label, {}))
    meta = {"fold": fold, "lean": True, "nudge": False, "nudge_every": 0, "n_views": len(views), "methods": list(all_arms),
            "arms": meta_arms, "block_s": 2.5, "psnr_cap_db": 60.0}
    d = root / fold / "score"
    d.mkdir(parents=True, exist_ok=True)
    (d / "scores.json").write_text(json.dumps(dict(PROV, meta=meta, images=images, checks={}), allow_nan=True))
    (d / "views.json").write_text(json.dumps(dict(PROV, meta=meta, row_keys=[], row_doc="", rows=rows), allow_nan=True))
    return [v for v, _, _ in views]


def pair(cand="cand", base="stock", off=1.0, on=0.0, lp=0.0, seeds=(0, 1, 2), base_seeds=None, noise=0.0, extra=None):
    out = {}
    for s in seeds:
        out[lab(cand, s)] = dict(off=off + SEED_OFF[s], on=on + SEED_OFF[s], lp=lp, noise=noise, rs=100 + s)
    for s in (seeds if base_seeds is None else base_seeds):
        out[lab(base, s)] = dict(off=SEED_OFF[s], on=SEED_OFF[s], noise=noise, rs=200 + s)
    out.update(extra or {})
    return out


def three_folds(root, *, primary=None, leave2=None, leave3=None, n_blocks=8, **kw):
    write_fold(root, "leave4", primary or pair(), n_blocks=n_blocks, **kw)
    write_fold(root, "leave2", leave2 or pair())
    write_fold(root, "leave3", leave3 or pair())


def run(capsys, *argv):
    code = HV.main([str(a) for a in argv])
    out = capsys.readouterr().out.strip().splitlines()
    return code, out


def label_of(out):
    assert out[-2].startswith("VERDICT: ") and out[-2].endswith(" (one room: descriptive)"), out[-2:]
    return out[-2][len("VERDICT: "):-len(" (one room: descriptive)")]


def verdict_run(capsys, root, *extra, cand="cand", base="stock"):
    code, out = run(capsys, "--root", root, "--cand", cand, "--base", base, "--n-boot", 2000, *extra)
    assert code == 0, out
    js = json.loads(out[-1])
    assert js["label"] == label_of(out)
    return label_of(out), js, out


# ------------------------------------------------------------------ pure statistics
def test_blocks_of_size_one_agree_with_paired_bootstrap():
    rng = np.random.default_rng(7)
    d = rng.normal(0.3, 1.0, 200)
    ref = B.paired_bootstrap(d, np.zeros(200), n=10000, seed=0)
    for ids in ([f"b{i:03d}" for i in range(200)], [f"x{(i * 37) % 200:03d}" for i in range(200)]):
        r = HV.block_bootstrap(d, ids, n=10000, seed=0)
        assert r.n_scenes == 200 and not r.underpowered
        assert r.mean_diff == pytest.approx(ref.mean_diff, abs=1e-12)
        assert abs(r.lo - ref.lo) < 0.03 and abs(r.hi - ref.hi) < 0.03


def test_block_constant_differences_give_a_wider_interval_than_the_iid_bootstrap():
    rng = np.random.default_rng(3)
    per_block = rng.normal(0.0, 1.0, 10)
    d = np.repeat(per_block, 20)
    ids = np.repeat([f"s4_b{k:03d}" for k in range(10)], 20)
    iid = B.paired_bootstrap(d, np.zeros_like(d), n=10000, seed=0)
    blk = HV.block_bootstrap(d, ids, n=10000, seed=0)
    assert blk.n_scenes == 10
    assert (blk.hi - blk.lo) > 2.0 * (iid.hi - iid.lo)


def test_block_bootstrap_swap_flips_gain_and_both_ends():
    rng = np.random.default_rng(11)
    d = rng.normal(0.2, 0.7, 60)
    ids = [f"b{k // 7:02d}" for k in range(60)]
    a, b = HV.block_bootstrap(d, ids), HV.block_bootstrap(-d, ids)
    assert b.mean_diff == pytest.approx(-a.mean_diff, abs=1e-12)
    assert b.lo == pytest.approx(-a.hi, abs=1e-9) and b.hi == pytest.approx(-a.lo, abs=1e-9)


def test_block_bootstrap_refuses_holes():
    with pytest.raises(ValueError):
        HV.block_bootstrap([1.0, float("nan")], ["a", "b"])
    with pytest.raises(ValueError):
        HV.block_bootstrap([], [])
    with pytest.raises(ValueError):
        HV.block_bootstrap([1.0, 2.0], ["a"])


def test_underpowered_below_eight_blocks():
    r = HV.block_bootstrap(np.ones(35), [f"b{k // 5}" for k in range(35)])
    assert r.n_scenes == 7 and r.underpowered


def _l0(row, under, verdict):
    return {"row": row, "underpowered": under, "verdict": verdict}


def test_label_step_fold_sign():
    assert HV.label_step(_l0(2, False, "better"), {"leave2": 0.3, "leave3": 0.1}) == "better"
    assert HV.label_step(_l0(2, False, "better"), {"leave2": 0.3, "leave3": None}) == "mixed (fold sign: leave3)"
    assert HV.label_step(_l0(2, False, "better"), {"leave2": 0.0, "leave3": -1.0}) == "mixed (fold sign: leave2, leave3)"
    assert HV.label_step(_l0(2, True, "underpowered: candidate ahead"), {"leave2": -0.1}) == \
        "underpowered: mixed (fold sign: leave2)"
    assert HV.label_step(_l0(2, True, "underpowered: candidate ahead"), {}) == "underpowered: candidate ahead"
    assert HV.label_step(_l0(3, False, "mixed (LPIPS guard)"), {"leave2": -1.0}) == "mixed (LPIPS guard)"
    assert HV.label_step(_l0(1, True, "underpowered: no difference"), {"leave2": -1.0}) == "underpowered: no difference"


@pytest.mark.parametrize("label,expect", [
    ("better", "BETTER"), ("underpowered: candidate ahead", "BETTER"),
    ("worse", "WORSE"), ("underpowered: worse", "WORSE"),
    ("no difference", "SAME"), ("underpowered: no difference", "SAME"),
    ("mixed (on-path guard)", "SAME"), ("mixed (LPIPS guard)", "SAME"), ("mixed (on-path guard, LPIPS guard)", "SAME"),
    ("underpowered: mixed (LPIPS guard)", "SAME"), ("mixed (fold sign: leave2)", "SAME"),
    ("underpowered: mixed (fold sign: leave2, leave3)", "SAME"), ("no verdict (no seed noise)", "SAME"),
    ("no verdict (missing fold: leave2)", "SAME"),
])
def test_rule12_mapping(label, expect):
    assert HV.rvv_primary(label) == expect


def test_seed_sigma_pools_contributing_arms_only():
    s, sds = HV.seed_sigma({"a": [1.0, 2.0, 3.0], "b": [0.0, 0.0, 0.3], "c": None})
    assert set(sds) == {"a", "b"}
    assert s == pytest.approx(math.sqrt((1.0 + B.seed_noise([0.0, 0.0, 0.3]) ** 2) / 2))
    assert HV.seed_sigma({"a": None}) == (None, {})


# ------------------------------------------------------------------ the rule file's controls
def test_control_plus_one_db_eight_blocks_is_better(tmp_path, capsys):
    three_folds(tmp_path)
    label, js, out = verdict_run(capsys, tmp_path)
    assert label == "better"
    assert js["rvv_primary_verdict"] == "BETTER"
    assert js["primary"]["refined"]["gain"] == pytest.approx(1.0, abs=1e-9)
    assert js["primary"]["refined"]["n_blocks"] == 8 and js["primary"]["refined"]["n_views"] == 32
    assert js["sigma"] == pytest.approx(B.seed_noise([0.10, 0.0, -0.05]), abs=1e-9)
    assert any("rvv compare --primary-verdict BETTER" in ln for ln in out)


def test_control_plus_one_db_five_blocks_is_underpowered(tmp_path, capsys):
    three_folds(tmp_path, n_blocks=5)
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "underpowered: candidate ahead"
    assert js["rvv_primary_verdict"] == "BETTER"


def test_control_onpath_loss_on_one_confirmation_fold(tmp_path, capsys):
    three_folds(tmp_path, leave2=pair(on=-0.8))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "mixed (on-path guard)"
    assert js["onpath_guard"]["worst_fold"] == "leave2"
    assert js["onpath_guard"]["mean_diff"] == pytest.approx(-0.8, abs=1e-9)
    assert js["rvv_primary_verdict"] == "SAME"


def test_control_lpips_rise(tmp_path, capsys):
    three_folds(tmp_path, primary=pair(lp=0.05))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "mixed (LPIPS guard)"
    assert js["lpips_diff"]["refined"] == pytest.approx(0.05, abs=1e-9)


def test_control_negative_confirmation_fold(tmp_path, capsys):
    three_folds(tmp_path, leave3=pair(off=-0.5))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "mixed (fold sign: leave3)"
    assert js["fold_sign"]["gains"]["leave3"] == pytest.approx(-0.5, abs=1e-9)


def test_fold_sign_keeps_the_underpowered_prefix(tmp_path, capsys):
    three_folds(tmp_path, n_blocks=5, leave2=pair(off=-0.2))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "underpowered: mixed (fold sign: leave2)"
    assert js["rvv_primary_verdict"] == "SAME"


def test_control_gain_inside_two_sigma(tmp_path, capsys):
    three_folds(tmp_path, primary=pair(off=0.1), leave2=pair(off=0.1), leave3=pair(off=0.1))
    label, _, _ = verdict_run(capsys, tmp_path)
    assert label == "no difference"


def _aa_arms():
    return {lab("cur", s): dict(off=SEED_OFF[s], on=SEED_OFF[s], noise=0.3, rs=300 + s) for s in (0, 1, 2)}


def test_control_a_a(tmp_path, capsys):
    write_fold(tmp_path, "leave4", _aa_arms())
    write_fold(tmp_path, "leave2", _aa_arms())
    write_fold(tmp_path, "leave3", _aa_arms())
    label, js, _ = verdict_run(capsys, tmp_path, cand="cur@s1", base="cur@s2")
    assert label in ("no difference", "underpowered: no difference")
    assert js["rvv_primary_verdict"] == "SAME"
    assert set(js["seed_sd"]) == {"cur"}
    vals = js["seed_values"]["cur"]
    assert js["sigma"] == pytest.approx(B.seed_noise(vals), abs=1e-12)


def test_control_swap_flips_gain_and_interval(tmp_path, capsys):
    arms = pair(off=0.4, noise=0.5)
    three_folds(tmp_path, primary=arms, leave2=arms, leave3=arms)
    _, a, _ = verdict_run(capsys, tmp_path)
    _, b, _ = verdict_run(capsys, tmp_path, cand="stock", base="cand")
    pa, pb = a["primary"]["refined"], b["primary"]["refined"]
    assert pb["gain"] == pytest.approx(-pa["gain"], abs=1e-12)
    assert pb["lo"] == pytest.approx(-pa["hi"], abs=1e-9) and pb["hi"] == pytest.approx(-pa["lo"], abs=1e-9)
    assert pa["lo"] != pa["hi"]


# ------------------------------------------------------------------ output contract
def test_output_contract_hashes_commit_rule_and_out(tmp_path, capsys):
    three_folds(tmp_path)
    rule = tmp_path / "RULE.md"
    rule.write_text("frozen rule\n")
    out_json = tmp_path / "v.json"
    code, out = run(capsys, "--root", tmp_path, "--cand", "cand", "--base", "stock", "--n-boot", 500, "--rule", rule,
                    "--out", out_json)
    assert code == 0
    js = json.loads(out[-1])
    assert json.loads(out_json.read_text()) == js
    assert js["rule"]["sha256"] == HV.sha256_file(rule)
    paths = {i["path"]: i["sha256"] for i in js["inputs"]}
    assert len(paths) == 6
    for fold in ("leave4", "leave2", "leave3"):
        for f in ("scores.json", "views.json"):
            p = tmp_path / fold / "score" / f
            assert paths[str(p)] == HV.sha256_file(p)
        assert js["evaluator"][fold]["commit"] == "f00dfeedcafe"
    assert "printed" in js and js["printed"]
    assert js["rvv_primary_verdict"] in ("BETTER", "SAME", "WORSE")
    # --out never overwrites
    before = out_json.read_text()
    code, out = run(capsys, "--root", tmp_path, "--cand", "cand", "--base", "stock", "--n-boot", 500, "--out", out_json)
    assert code == 2 and out[0].startswith("REFUSED: ")
    assert out_json.read_text() == before


def test_no_confirmation_fold_says_so(tmp_path, capsys):
    write_fold(tmp_path, "leave4", pair())
    label, js, out = verdict_run(capsys, tmp_path, "--confirm-folds", "")
    assert label == "better"
    assert js["fold_sign"]["checked"] is False
    assert any("nothing to check" in ln for ln in out)


def test_noise_arm_adds_three_seeds(tmp_path, capsys):
    arms = pair(seeds=(0,), extra={lab("other", s): dict(off=0.3 * s, on=0.0, rs=400 + s) for s in (0, 1, 2)})
    write_fold(tmp_path, "leave4", arms)
    label, js, _ = verdict_run(capsys, tmp_path, "--confirm-folds", "")
    assert label == "no verdict (no seed noise)"
    label, js, _ = verdict_run(capsys, tmp_path, "--confirm-folds", "", "--noise-arm", "other")
    assert set(js["seed_sd"]) == {"other"}
    assert js["sigma"] == pytest.approx(0.3, abs=1e-9)
    assert label == "better"


# ------------------------------------------------------------------ refusals (exit 2, nothing written)
def _refused(capsys, root, *extra, cand="cand", base="stock", out_json=None):
    argv = ["--root", root, "--cand", cand, "--base", base, "--n-boot", 200, *extra]
    if out_json is not None:
        argv += ["--out", out_json]
    code, out = run(capsys, *argv)
    assert code == 2, out
    assert out[0].startswith("REFUSED: "), out
    if out_json is not None:
        assert not out_json.exists()
    return out[0]


@pytest.mark.parametrize("who,how", [
    ("cand", {"meta": {"oracle": True}}), ("stock", {"meta": {"leaky": True}}),
    ("stock", {"tov": True}), ("cand", {"tov": None}), ("cand", {"meta": {"trained_on_test_views": 3}}),
])
def test_control_arm_is_refused_as_cand_or_base(tmp_path, capsys, who, how):
    arms = pair()
    over = None
    if "tov" in how:
        for k in arms:
            if k.split("@s")[0] == who:
                arms[k]["tov"] = how["tov"]
    else:
        over = {who: how["meta"]}
    write_fold(tmp_path, "leave4", arms, meta_over=over)
    write_fold(tmp_path, "leave2", pair())
    write_fold(tmp_path, "leave3", pair())
    line = _refused(capsys, tmp_path, out_json=tmp_path / "v.json")
    assert "control" in line


def test_control_noise_arm_is_refused(tmp_path, capsys):
    arms = pair(extra={lab("orc", s): dict(off=0.0, rs=500 + s) for s in (0, 1, 2)})
    write_fold(tmp_path, "leave4", arms, meta_over={"orc": {"oracle": True}})
    _refused(capsys, tmp_path, "--confirm-folds", "", "--noise-arm", "orc")


def test_arm_without_views_rows_is_refused(tmp_path, capsys):
    vs = write_fold(tmp_path, "leave4", pair(), drop_views_only={("cand", v) for v in []})
    d = json.loads((tmp_path / "leave4" / "score" / "views.json").read_text())
    d["rows"] = [r for r in d["rows"] if not r["arm"].startswith("cand")]
    (tmp_path / "leave4" / "score" / "views.json").write_text(json.dumps(d))
    assert vs
    _refused(capsys, tmp_path, "--confirm-folds", "")


def test_differing_view_sets_are_refused(tmp_path, capsys):
    vs = write_fold(tmp_path, "leave4", pair(), drop={("stock@s1", "off_03_1.jpg")})
    assert "off_03_1.jpg" in vs
    line = _refused(capsys, tmp_path, "--confirm-folds", "", out_json=tmp_path / "v.json")
    assert "view set" in line


def test_views_json_missing_a_view_is_refused(tmp_path, capsys):
    write_fold(tmp_path, "leave4", pair())
    write_fold(tmp_path, "leave2", pair(), drop_views_only={("cand", "on_01_0.jpg")})
    write_fold(tmp_path, "leave3", pair())
    line = _refused(capsys, tmp_path)
    assert "view set" in line


# ------------------------------------------------------------------ no verdict (exit 0, label "no verdict (...)")
def test_no_verdict_missing_seed(tmp_path, capsys):
    three_folds(tmp_path, primary=pair(base_seeds=(0, 1)))
    out_json = tmp_path / "v.json"
    label, js, _ = verdict_run(capsys, tmp_path, "--out", out_json)
    assert label.startswith("no verdict (missing seed")
    assert js["rvv_primary_verdict"] == "SAME"
    assert out_json.exists()


def test_no_verdict_missing_explicit_seed(tmp_path, capsys):
    write_fold(tmp_path, "leave4", _aa_arms())
    label, _, _ = verdict_run(capsys, tmp_path, "--confirm-folds", "", cand="cur@s1", base="cur@s5")
    assert label.startswith("no verdict (missing seed")


def test_no_verdict_missing_seed0_on_confirmation_fold(tmp_path, capsys):
    three_folds(tmp_path, leave3={**{lab("cand", s): dict(off=1.0, rs=1) for s in (1,)},
                                  **{lab("stock", s): dict(rs=2) for s in (0, 1)}})
    label, _, _ = verdict_run(capsys, tmp_path)
    assert label.startswith("no verdict (missing")


def test_no_verdict_no_counted_primary_view(tmp_path, capsys):
    three_folds(tmp_path, primary_counts=False)
    label, _, _ = verdict_run(capsys, tmp_path)
    assert label.startswith("no verdict (no counted primary view")


def test_no_verdict_no_arm_with_three_seeds(tmp_path, capsys):
    one = pair(seeds=(0,))
    three_folds(tmp_path, primary=one, leave2=one, leave3=one)
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "no verdict (no seed noise)"
    assert js["sigma"] is None
    assert js["primary"]["refined"]["gain"] == pytest.approx(1.0, abs=1e-9)


def test_no_verdict_missing_fold(tmp_path, capsys):
    write_fold(tmp_path, "leave4", pair())
    write_fold(tmp_path, "leave2", pair())
    label, _, _ = verdict_run(capsys, tmp_path)
    assert label == "no verdict (missing fold: leave3)"


def test_no_verdict_missing_arm(tmp_path, capsys):
    three_folds(tmp_path, leave2={lab("stock", s): dict(rs=s) for s in (0, 1, 2)})
    label, _, _ = verdict_run(capsys, tmp_path)
    assert label.startswith("no verdict (missing arm")


def test_no_verdict_non_finite(tmp_path, capsys):
    write_fold(tmp_path, "leave4", pair(), nan_at=("cand@s1", "off_02_2.jpg"))
    label, _, _ = verdict_run(capsys, tmp_path, "--confirm-folds", "")
    assert label.startswith("no verdict (non-finite")


def test_no_verdict_without_time_blocks(tmp_path, capsys):
    write_fold(tmp_path, "leave4", pair(), no_block=True)
    label, _, _ = verdict_run(capsys, tmp_path, "--confirm-folds", "")
    assert label.startswith("no verdict (missing block")


def test_null_and_check_methods_are_not_seed_noise_arms(tmp_path, capsys):
    write_fold(tmp_path, "leave4", pair())
    _, js, _ = verdict_run(capsys, tmp_path, "--confirm-folds", "")
    assert set(js["seed_sd"]) == {"cand", "stock"}
