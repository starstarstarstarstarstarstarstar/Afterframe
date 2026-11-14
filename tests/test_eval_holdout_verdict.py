"""holdout_verdict: the primary verdict on hold-out folds (.pq/pq-20261113-rvv/steps/VERDICT_RULE.md + VERDICT_RULE_ADDENDUM.md).

Synthetic score files are written into tmp_path in the layout `holdout score` writes (scores.json records with
methods[label][variant][mask] = {psnr, ssim, lpips, n_pixels}; views.json rows with view_type and block). Addendum F: every number
that must NOT decide carries a different cand - base difference ("poison": raw and colour variants, masks other than `primary` /
`band0`, gap views, views that do not count in the deciding mask, the observed-mask numbers of views.json), so a driver that read the
wrong one would print another gain or another label. Covers every control of the rule file, the binding / diagnostic / A/A split of
the addendum (A, B), the refused names (C), the noise arm that can only raise sigma (D), the integration mapping (E), the block
bootstrap, the label step, the rule-12 mapping, the refusals and the "no verdict" cases."""
import inspect
import json
import math

import numpy as np
import pytest

from afterframe.eval import bootstrap as B
from afterframe.eval import holdout_verdict as HV

PROV = {"set": "DEV", "evaluator": {"commit": "f00dfeedcafe", "dirty": False}, "scene": "/synthetic",
        "list_sha256": {"train": "t" * 64}, "reference_depth": {"kind": "synthetic"}}
SEED_OFF = {0: 0.10, 1: 0.0, 2: -0.05}          # per-seed scene offset: sd = 0.0764 dB, 2 sigma = 0.153 dB
# Addendum F: dB added to the cand - base difference (times the arm's `poison`) on everything that never decides.
POISON = {"raw": 5.0, "colour": 3.0, "observed": 4.5, "band1": 4.0, "band2": 4.0, "gap": 20.0, "uncounted": 9.0}
LP_POISON = -0.2                                # LPIPS on every non-deciding number: would hide an LPIPS rise
DECIDING = {"off": "primary", "on": "band0", "gap": None}
MASKS = {"off": ["observed", "band2", "primary"], "on": ["observed", "band0", "band1"], "gap": ["observed", "band2", "primary"]}


def lab(arm, s):
    return arm if s == 0 else f"{arm}@s{s}"


def _extra(var, mask, t, counted):
    """Poison units of one number (0 exactly for the deciding numbers: refined, deciding mask, counted, not gap)."""
    x = 0.0
    if var != "refined":
        x += POISON[var]
    if mask != DECIDING[t]:
        x += POISON.get(mask, 0.0)
    if t == "gap":
        x += POISON["gap"]
    if DECIDING[t] is not None and DECIDING[t] not in counted:
        x += POISON["uncounted"]
    return x


def write_fold(root, fold, arms, *, n_blocks=8, per_block=4, on_blocks=8, on_per_block=4, gap=2, uncounted=2,
               primary_counts=True, drop=(), meta_over=None, nan_at=None, no_block=False):
    """arms: label -> dict(off, on, lp, noise, rs, tov, poison). off: dB added on off-path / gap views; on: dB added on on-path
    views; lp: LPIPS added; noise: sd of a per-view jitter (generator rs); tov: trained_on_view of its rows (default False);
    poison: factor of the POISON offsets on the numbers that never decide (default 0).
    uncounted: off-path views not counted in `primary` and on-path views not counted in `band0` (each still carries the mask).
    drop: (label, view) pairs absent from both files; nan_at: (label, view) whose refined primary PSNR is NaN."""
    views = [(f"off_{b:02d}_{j}.jpg", "off", f"s4_b{b:03d}") for b in range(n_blocks) for j in range(per_block)]
    views += [(f"offu_{j}.jpg", "off", "s4_b000") for j in range(uncounted)]
    views += [(f"on_{b:02d}_{j}.jpg", "on", f"s1_b{b:03d}") for b in range(on_blocks) for j in range(on_per_block)]
    views += [(f"onu_{j}.jpg", "on", "s1_b000") for j in range(uncounted)]
    views += [(f"gap_{j}.jpg", "gap", "s2_b000") for j in range(gap)]
    rng = np.random.default_rng(sum(map(ord, fold)))
    base = {v: 20.0 + 2.0 * rng.standard_normal() for v, _, _ in views}
    jit = {label: dict(zip([v for v, _, _ in views],
                           a.get("noise", 0.0) * np.random.default_rng(a.get("rs", 0)).standard_normal(len(views))))
           for label, a in arms.items()}
    all_arms = {"floor": dict(off=-10.0, on=-10.0), **arms}
    images, rows = [], []
    for v, t, blk in views:
        masks = MASKS[t]
        counted = list(masks)
        if v.startswith(("offu_", "onu_")) or (t != "on" and not primary_counts):
            counted.remove(DECIDING[t] if t != "gap" else "primary")
        rec = {"image": v, "counted": counted, "frac": {k: 0.3 for k in counted}, "methods": {}, "unobserved": {},
               "whole_psnr": {}, "pose_info": {}, "view": {}}
        for label, a in all_arms.items():
            if (label, v) in drop:
                continue
            k = a.get("poison", 0.0)
            p = base[v] + jit.get(label, {}).get(v, 0.0) + (a.get("on", 0.0) if t == "on" else a.get("off", 0.0))
            lp = 0.4 + a.get("lp", 0.0)
            m = {}
            for var, dv in (("raw", -1.0), ("colour", 0.0), ("refined", 0.0)):
                m[var] = {}
                for mk in masks:
                    x = _extra(var, mk, t, counted)
                    m[var][mk] = {"psnr": p + dv + k * x, "ssim": 0.5, "lpips": lp + (k * LP_POISON if x else 0.0),
                                  "n_pixels": 1000}
            if nan_at == (label, v):
                m["refined"]["primary"]["psnr"] = float("nan")
            rec["methods"][label] = m
            ob = k * POISON["observed"]
            rec["view"][label] = {var: {"observed": {"psnr": p + dv + ob + (k * POISON["raw"] if var == "raw" else 0.0),
                                                     "ssim": 0.5, "lpips": lp + k * LP_POISON, "n_pixels": 5000}}
                                  for var, dv in (("raw", -1.0), ("colour", 0.0), ("refined", 0.0))}
            rec["whole_psnr"][label] = {"raw": p - 2 + k * 7.0}
            row = {"arm": label, "fold": fold, "view": v, "view_type": t, "n_pixels": 10000, "n_observed": 5000,
                   "observed_share": 0.5, "unknown_share": 0.0, "psnr_raw": p - 1.0 + ob + k * POISON["raw"],
                   "psnr_colour": p + ob, "lpips_raw": lp + k * LP_POISON, "lpips_colour": lp + k * LP_POISON, "ssim_raw": 0.5,
                   "whole_psnr_raw": p - 2 + k * 7.0, "colour_gain_db": 1.0, "trained_on_view": a.get("tov", False)}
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
        out[lab(cand, s)] = dict(off=off + SEED_OFF[s], on=on + SEED_OFF[s], lp=lp, noise=noise, rs=100 + s, poison=1.0)
    for s in (seeds if base_seeds is None else base_seeds):
        out[lab(base, s)] = dict(off=SEED_OFF[s], on=SEED_OFF[s], noise=noise, rs=200 + s)
    out.update(extra or {})
    return out


def three_folds(root, *, primary=None, leave2=None, leave3=None, n_blocks=8, l3_kw=None, **kw):
    write_fold(root, "leave4", primary or pair(), n_blocks=n_blocks, **kw)
    write_fold(root, "leave2", leave2 or pair())
    write_fold(root, "leave3", leave3 or pair(), **(l3_kw or {}))


def run(capsys, *argv):
    code = HV.main([str(a) for a in argv])
    out = capsys.readouterr().out.strip().splitlines()
    return code, out


def label_of(out):
    assert out[-2].startswith("VERDICT: ") and out[-2].endswith(" (one room: descriptive)"), out[-3:]
    return out[-2][len("VERDICT: "):-len(" (one room: descriptive)")]


def verdict_run(capsys, root, *extra, cand="cand", base="stock"):
    """A binding run on the rule's own settings: ... INTEGRATION line, VERDICT line, JSON line."""
    code, out = run(capsys, "--root", root, "--cand", cand, "--base", base, *extra)
    assert code == 0, out
    js = json.loads(out[-1])
    lb = label_of(out)
    assert js["label"] == lb and js["binding"] is True and js["off_rule"] == []
    assert out[-3] == f"INTEGRATION: primary = {js['integration_primary']}"
    assert js["integration_primary"] == HV.integration_primary(lb) and js["rvv_primary_verdict"] == HV.rvv_primary(lb)
    assert sum(ln.startswith("VERDICT:") for ln in out) == 1
    return lb, js, out


def nonbinding_run(capsys, root, *extra, cand="cand", base="stock", head="DIAGNOSTIC (off-rule: "):
    """A diagnostic or A/A control run: never a VERDICT / INTEGRATION line, both mappings null."""
    code, out = run(capsys, "--root", root, "--cand", cand, "--base", base, *extra)
    assert code == 0, out
    js = json.loads(out[-1])
    assert out[-2].startswith(head), out[-3:]
    lb = out[-2].split("): ", 1)[1]
    assert js["label"] == lb and js["binding"] is False and js["off_rule"]
    assert js["rvv_primary_verdict"] is None and js["integration_primary"] is None
    assert not any(ln.startswith(("VERDICT", "INTEGRATION")) for ln in out[:-1]), out
    assert '"VERDICT' not in out[-1]
    return lb, js, out


def diag_run(capsys, root, *extra, cand="cand", base="stock"):
    return nonbinding_run(capsys, root, "--diagnostic", *extra, cand=cand, base=base)


def _refused(capsys, root, *extra, cand="cand", base="stock", out_json=None):
    argv = ["--root", root, "--cand", cand, "--base", base, *extra]
    if out_json is not None:
        argv += ["--out", out_json]
    code, out = run(capsys, *argv)
    assert code == 2, out
    assert out[0].startswith("REFUSED: "), out
    assert len(out) == 1, out
    if out_json is not None:
        assert not out_json.exists()
    return out[0]


# ------------------------------------------------------------------ the poisoned writer (addendum F)
def test_writer_puts_different_differences_on_everything_that_does_not_decide(tmp_path):
    write_fold(tmp_path, "leave4", pair())
    S = json.loads((tmp_path / "leave4" / "score" / "scores.json").read_text())
    V = json.loads((tmp_path / "leave4" / "score" / "views.json").read_text())
    vt = {r["view"]: r["view_type"] for r in V["rows"]}

    def d(v, var, mk, q="psnr"):
        rec = next(r for r in S["images"] if r["image"] == v)
        return rec["methods"]["cand"][var][mk][q] - rec["methods"]["stock"][var][mk][q]
    off, offu, on, onu, gap = "off_01_1.jpg", "offu_0.jpg", "on_02_0.jpg", "onu_0.jpg", "gap_0.jpg"
    assert vt[off] == vt[offu] == "off" and vt[on] == vt[onu] == "on" and vt[gap] == "gap"
    gain = SEED_OFF[0] + 1.0 - SEED_OFF[0]
    assert d(off, "refined", "primary") == pytest.approx(gain)
    assert d(off, "raw", "primary") == pytest.approx(gain + 5.0)
    assert d(off, "colour", "primary") == pytest.approx(gain + 3.0)
    assert d(off, "refined", "band2") == pytest.approx(gain + 4.0)
    assert d(off, "refined", "observed") == pytest.approx(gain + 4.5)
    assert d(offu, "refined", "primary") == pytest.approx(gain + 9.0)
    assert d(gap, "refined", "primary") == pytest.approx(gain + 20.0)
    assert d(on, "refined", "band0") == pytest.approx(0.0)
    assert d(on, "raw", "band0") == pytest.approx(5.0) and d(on, "refined", "band1") == pytest.approx(4.0)
    assert d(onu, "refined", "band0") == pytest.approx(9.0)
    assert d(off, "refined", "primary", "lpips") == pytest.approx(0.0)
    assert d(off, "colour", "primary", "lpips") == pytest.approx(LP_POISON)
    rec = next(r for r in S["images"] if r["image"] == offu)
    assert "primary" in rec["methods"]["cand"]["refined"] and "primary" not in rec["counted"]


def test_driver_reads_only_the_deciding_numbers(tmp_path, capsys):
    three_folds(tmp_path)
    _, js, _ = verdict_run(capsys, tmp_path)
    row = js["folds"]["leave4"]
    assert row["off"]["refined"]["gain"] == pytest.approx(1.0, abs=1e-9)
    assert row["off"]["raw"]["gain"] == pytest.approx(6.0, abs=1e-9)          # printed beside, never decides
    assert row["off"]["colour"]["gain"] == pytest.approx(4.0, abs=1e-9)
    assert row["on"]["refined"]["gain"] == pytest.approx(0.0, abs=1e-9)
    assert row["gap"]["refined"]["gain"] == pytest.approx(21.0, abs=1e-9)     # gap views apart
    assert js["lpips_diff"]["refined"] == pytest.approx(0.0, abs=1e-12)
    assert js["lpips_diff"]["colour"] == pytest.approx(LP_POISON, abs=1e-12)
    assert js["supplementary"]["leave4"]["off"]["gain_colour"] == pytest.approx(1.0 + 4.5, abs=1e-9)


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


@pytest.mark.parametrize("label,expect", [
    ("better", "BETTER"),
    ("underpowered: candidate ahead", "NOT BETTER"),
    ("worse", "WORSE"), ("underpowered: worse", "WORSE"),
    ("no difference", "NOT BETTER"), ("underpowered: no difference", "NOT BETTER"),
    ("mixed (on-path guard)", "MIXED"), ("mixed (LPIPS guard)", "MIXED"), ("mixed (on-path guard, LPIPS guard)", "MIXED"),
    ("underpowered: mixed (on-path guard)", "MIXED"), ("underpowered: mixed (LPIPS guard)", "MIXED"),
    ("mixed (fold sign: leave2)", "MIXED"), ("mixed (fold sign: leave2, leave3)", "MIXED"),
    ("underpowered: mixed (fold sign: leave2, leave3)", "MIXED"),
    ("no verdict (no seed noise)", "NOT BETTER"), ("no verdict (missing fold: leave2)", "NOT BETTER"),
    ("no verdict (non-finite value: off primary psnr refined on fold leave3)", "NOT BETTER"),
    ("Better", "NOT BETTER"), ("better ", "NOT BETTER"), ("underpowered: better", "NOT BETTER"), ("", "NOT BETTER"),
])
def test_integration_primary_mapping(label, expect):
    assert HV.integration_primary(label) == expect


def test_seed_sigma_pools_contributing_arms_only():
    s, sds = HV.seed_sigma({"a": [1.0, 2.0, 3.0], "b": [0.0, 0.0, 0.3], "c": None})
    assert set(sds) == {"a", "b"}
    assert s == pytest.approx(math.sqrt((1.0 + B.seed_noise([0.0, 0.0, 0.3]) ** 2) / 2))
    assert HV.seed_sigma({"a": None}) == (None, {})


# ------------------------------------------------------------------ the rule's own settings (addendum A)
def test_recorded_defaults_are_the_rule(tmp_path, capsys):
    assert (HV.RULE_PRIMARY, tuple(HV.RULE_CONFIRM), HV.RULE_N_BOOT, HV.RULE_SEED) == ("leave4", ("leave2", "leave3"), 10000, 0)
    sig = inspect.signature(HV.evaluate).parameters
    assert sig["primary_fold"].default == "leave4" and tuple(sig["confirm_folds"].default) == ("leave2", "leave3")
    assert sig["n_boot"].default == 10000 and sig["seed"].default == 0 and tuple(sig["noise_arms"].default) == ()
    assert sig["diagnostic"].default is False
    three_folds(tmp_path)
    _, js, out = verdict_run(capsys, tmp_path)
    assert js["n_boot"] == 10000 and js["boot_seed"] == 0
    assert js["primary_fold"] == "leave4" and js["confirm_folds"] == ["leave2", "leave3"] and js["noise_arms"] == []
    assert js["run_kind"] == "verdict"


def test_binding_run_ends_with_integration_verdict_json(tmp_path, capsys):
    three_folds(tmp_path)
    label, js, out = verdict_run(capsys, tmp_path)
    assert label == "better"
    assert out[-3] == "INTEGRATION: primary = BETTER"
    assert out[-2] == "VERDICT: better (one room: descriptive)"
    assert js["rvv_primary_verdict"] == "BETTER" and js["integration_primary"] == "BETTER"
    assert js["final_line"] == out[-2]


def test_confirmation_folds_in_another_order_are_the_rule(tmp_path, capsys):
    three_folds(tmp_path, leave3=pair(off=-0.5))
    a, ja, _ = verdict_run(capsys, tmp_path)
    b, jb, _ = verdict_run(capsys, tmp_path, "--confirm-folds", "leave3,leave2")
    assert a == b == "mixed (fold sign: leave3)"
    assert jb["confirm_folds"] == ["leave2", "leave3"]


@pytest.mark.parametrize("opts,what", [
    (("--primary-fold", "leave2", "--confirm-folds", "leave4,leave3"), "primary fold"),
    (("--confirm-folds", ""), "confirmation folds"),
    (("--confirm-folds", "leave2"), "confirmation folds"),
    (("--confirm-folds", "leave2,leave3,leave1"), "confirmation folds"),
    (("--n-boot", "1"), "draws"),
    (("--n-boot", "2000"), "draws"),
    (("--seed", "7"), "generator seed"),
    (("--noise-arm", "other"), "noise arm"),
])
def test_off_rule_setting_refused_without_diagnostic_and_non_binding_with_it(tmp_path, capsys, opts, what):
    other = {lab("other", s): dict(off=0.3 * s, on=0.0, rs=400 + s) for s in (0, 1, 2)}
    three_folds(tmp_path, primary=pair(extra=other), leave2=pair(extra=other), leave3=pair(off=-0.5, extra=other))
    write_fold(tmp_path, "leave1", pair())
    out_json = tmp_path / "v.json"
    line = _refused(capsys, tmp_path, *opts, out_json=out_json)
    assert "off-rule" in line and what in line and "--diagnostic" in line
    label, js, out = diag_run(capsys, tmp_path, *opts)
    assert what in out[-2].split("): ", 1)[0]
    assert js["run_kind"] == "diagnostic"
    assert any(what in x for x in js["off_rule"])


def test_no_confirmation_fold_is_off_rule(tmp_path, capsys):
    """Blocker 1: leaving out a confirmation fold no longer prints a binding label (here leave3's fold sign fails)."""
    three_folds(tmp_path, leave3=pair(off=-0.5))
    assert verdict_run(capsys, tmp_path)[0] == "mixed (fold sign: leave3)"
    line = _refused(capsys, tmp_path, "--confirm-folds", "")
    assert "confirmation folds" in line
    label, js, out = diag_run(capsys, tmp_path, "--confirm-folds", "")
    assert label == "better"                               # the off-rule label, never binding
    assert js["fold_sign"]["checked"] is False
    assert any("nothing to check" in ln for ln in out)
    label, js, out = diag_run(capsys, tmp_path, "--confirm-folds", "leave2")
    assert label == "better" and js["rvv_primary_verdict"] is None


def test_same_arm_on_both_sides_without_seeds_is_off_rule(tmp_path, capsys):
    three_folds(tmp_path)
    line = _refused(capsys, tmp_path, cand="cand", base="cand")
    assert "same arm" in line
    label, js, _ = diag_run(capsys, tmp_path, cand="cand", base="cand")
    assert js["primary"]["refined"]["gain"] == pytest.approx(0.0, abs=1e-12)


# ------------------------------------------------------------------ seed suffixes: the A/A control only (addendum B)
def _aa_arms():
    return {lab("cur", s): dict(off=SEED_OFF[s], on=SEED_OFF[s], noise=0.3, rs=300 + s, poison=float(s)) for s in (0, 1, 2)}


def test_control_a_a(tmp_path, capsys):
    write_fold(tmp_path, "leave4", _aa_arms())
    write_fold(tmp_path, "leave2", _aa_arms())
    write_fold(tmp_path, "leave3", _aa_arms())
    label, js, out = nonbinding_run(capsys, tmp_path, cand="cur@s1", base="cur@s2", head="CONTROL (A/A): ")
    assert label in ("no difference", "underpowered: no difference")
    assert js["run_kind"] == "control"
    assert set(js["seed_sd"]) == {"cur"}
    vals = js["seed_values"]["cur"]
    assert js["sigma"] == pytest.approx(B.seed_noise(vals), abs=1e-12)
    assert js["seeds_used"]["leave4"] == {"cand": [1], "base": [2]}
    # an A/A control on otherwise off-rule settings needs --diagnostic and is then a DIAGNOSTIC
    line = _refused(capsys, tmp_path, "--seed", "3", cand="cur@s1", base="cur@s2")
    assert "generator seed" in line
    label, js, out = diag_run(capsys, tmp_path, "--seed", "3", cand="cur@s1", base="cur@s2")
    assert "A/A" in out[-2].split("): ", 1)[0] and js["run_kind"] == "diagnostic"


@pytest.mark.parametrize("cand,base", [
    ("cand@s0", "stock@s1"), ("cand@s0", "stock@s0"), ("cand@s1", "stock@s1"), ("cand", "stock@s1"), ("cand@s2", "stock"),
    ("cur", "cur@s1"), ("cur@s1", "cur"), ("cur@s1", "cur@s1"),
])
@pytest.mark.parametrize("diag", [False, True])
def test_seed_suffix_outside_the_a_a_control_is_refused(tmp_path, capsys, cand, base, diag):
    """Blocker 2: no seed picking on two different arms, with or without --diagnostic."""
    arms = pair(extra=_aa_arms())
    three_folds(tmp_path, primary=arms, leave2=arms, leave3=arms)
    line = _refused(capsys, tmp_path, *(["--diagnostic"] if diag else []), cand=cand, base=base, out_json=tmp_path / "v.json")
    assert "seed" in line


# ------------------------------------------------------------------ names that are not arms (addendum C)
@pytest.mark.parametrize("name", ["floor", "N0", "N1", "N1x4", "check_photo", "check_shift2", "floor@s1", "N1@s2",
                                  "check_photo@s1"])
@pytest.mark.parametrize("role", ["cand", "base", "noise"])
def test_null_and_check_names_are_refused(tmp_path, capsys, name, role):
    three_folds(tmp_path)
    if role == "cand":
        line = _refused(capsys, tmp_path, cand=name)
    elif role == "base":
        line = _refused(capsys, tmp_path, base=name)
    else:
        line = _refused(capsys, tmp_path, "--diagnostic", "--noise-arm", name)
    assert "not an arm" in line


def test_trained_label_beside_a_null_name_cannot_be_the_base(tmp_path, capsys):
    """Review atk_6e: labels floor@s1 / floor@s2 next to the null `floor` would merge with it; `floor` is never an arm."""
    extra = {lab("floor", s): dict(off=-9.0, on=0.0, rs=600 + s) for s in (1, 2)}
    three_folds(tmp_path, primary=pair(extra=extra))
    line = _refused(capsys, tmp_path, base="floor")
    assert "not an arm" in line


def test_null_and_check_methods_are_not_seed_noise_arms(tmp_path, capsys):
    three_folds(tmp_path)
    _, js, _ = verdict_run(capsys, tmp_path)
    assert set(js["seed_sd"]) == {"cand", "stock"}


# ------------------------------------------------------------------ noise arms only raise sigma (addendum D)
def test_noise_arm_adds_three_seeds(tmp_path, capsys):
    arms = pair(seeds=(0,), extra={lab("other", s): dict(off=0.3 * s, on=0.0, rs=400 + s) for s in (0, 1, 2)})
    three_folds(tmp_path, primary=arms, leave2=arms, leave3=arms)
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "no verdict (no seed noise)"
    label, js, _ = diag_run(capsys, tmp_path, "--noise-arm", "other")
    assert set(js["seed_sd"]) == {"other"}
    assert js["sigma"] == pytest.approx(0.3, abs=1e-9)
    assert label == "better"


def test_noise_arm_cannot_lower_sigma(tmp_path, capsys):
    flat = {lab("flat", s): dict(off=0.0, on=0.0, rs=700 + s) for s in (0, 1, 2)}
    loud = {lab("loud", s): dict(off=0.5 * s, on=0.0, rs=800 + s) for s in (0, 1, 2)}
    arms = pair(extra={**flat, **loud})
    three_folds(tmp_path, primary=arms, leave2=arms, leave3=arms)
    _, j0, _ = verdict_run(capsys, tmp_path)
    s0 = B.seed_noise([0.10, 0.0, -0.05])
    assert j0["sigma"] == pytest.approx(s0, abs=1e-9)
    _, jf, _ = diag_run(capsys, tmp_path, "--noise-arm", "flat")
    assert jf["sigma_pooled"] < s0 - 0.01                  # pooling the flat arm alone would lower it ...
    assert jf["sigma"] == pytest.approx(s0, abs=1e-9)        # ... the noise arm cannot
    assert jf["sigma_compared"] == pytest.approx(s0, abs=1e-9)
    _, jl, _ = diag_run(capsys, tmp_path, "--noise-arm", "loud")
    assert jl["sigma"] == pytest.approx(jl["sigma_pooled"], abs=1e-12) and jl["sigma"] > s0 + 0.1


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
    label, js, out = verdict_run(capsys, tmp_path)
    assert label == "underpowered: candidate ahead"
    assert js["rvv_primary_verdict"] == "BETTER"
    assert js["integration_primary"] == "NOT BETTER" and out[-3] == "INTEGRATION: primary = NOT BETTER"


def test_control_onpath_loss_on_one_confirmation_fold(tmp_path, capsys):
    three_folds(tmp_path, leave2=pair(on=-0.8))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "mixed (on-path guard)"
    assert js["onpath_guard"]["worst_fold"] == "leave2"
    assert js["onpath_guard"]["mean_diff"] == pytest.approx(-0.8, abs=1e-9)
    assert js["rvv_primary_verdict"] == "SAME" and js["integration_primary"] == "MIXED"


def test_control_lpips_rise(tmp_path, capsys):
    three_folds(tmp_path, primary=pair(lp=0.05))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "mixed (LPIPS guard)"
    assert js["lpips_diff"]["refined"] == pytest.approx(0.05, abs=1e-9)
    assert js["integration_primary"] == "MIXED"


def test_control_negative_confirmation_fold(tmp_path, capsys):
    three_folds(tmp_path, leave3=pair(off=-0.5))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "mixed (fold sign: leave3)"
    assert js["fold_sign"]["gains"]["leave3"] == pytest.approx(-0.5, abs=1e-9)
    assert js["integration_primary"] == "MIXED"


def test_fold_sign_keeps_the_underpowered_prefix(tmp_path, capsys):
    three_folds(tmp_path, n_blocks=5, leave2=pair(off=-0.2))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "underpowered: mixed (fold sign: leave2)"
    assert js["rvv_primary_verdict"] == "SAME" and js["integration_primary"] == "MIXED"


def test_control_gain_inside_two_sigma(tmp_path, capsys):
    three_folds(tmp_path, primary=pair(off=0.1), leave2=pair(off=0.1), leave3=pair(off=0.1))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "no difference"
    assert js["integration_primary"] == "NOT BETTER"


def test_control_worse(tmp_path, capsys):
    three_folds(tmp_path, primary=pair(off=-1.0), leave2=pair(off=-1.0), leave3=pair(off=-1.0))
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label == "worse"
    assert js["rvv_primary_verdict"] == "WORSE" and js["integration_primary"] == "WORSE"


def test_control_swap_flips_gain_and_interval(tmp_path, capsys):
    arms = pair(off=0.4, noise=0.5)
    three_folds(tmp_path, primary=arms, leave2=arms, leave3=arms)
    _, a, _ = verdict_run(capsys, tmp_path)
    _, b, _ = verdict_run(capsys, tmp_path, cand="stock", base="cand")
    pa, pb = a["primary"]["refined"], b["primary"]["refined"]
    assert pb["gain"] == pytest.approx(-pa["gain"], abs=1e-12)
    assert pb["lo"] == pytest.approx(-pa["hi"], abs=1e-9) and pb["hi"] == pytest.approx(-pa["lo"], abs=1e-9)
    assert pa["lo"] != pa["hi"]


def test_non_degenerate_interval_matches_an_independent_computation(tmp_path, capsys):
    """Seed noise > 0 and per-view jitter: lo < gain < hi, and gain / lo / hi equal a computation made here from the files."""
    arms = pair(off=0.7, noise=0.6)
    three_folds(tmp_path, primary=arms, n_blocks=10, per_block=3)
    _, js, _ = verdict_run(capsys, tmp_path)
    p = js["primary"]["refined"]
    assert js["sigma"] > 0 and p["lo"] < p["gain"] < p["hi"] and p["n_blocks"] == 10
    S = json.loads((tmp_path / "leave4" / "score" / "scores.json").read_text())
    V = json.loads((tmp_path / "leave4" / "score" / "views.json").read_text())
    vt = {r["view"]: (r["view_type"], r["block"]) for r in V["rows"]}
    views, d = [], []
    for rec in sorted(S["images"], key=lambda r: r["image"]):
        if vt[rec["image"]][0] != "off" or "primary" not in rec["counted"]:
            continue
        c = np.mean([rec["methods"][lab("cand", s)]["refined"]["primary"]["psnr"] for s in (0, 1, 2)])
        b = np.mean([rec["methods"][lab("stock", s)]["refined"]["primary"]["psnr"] for s in (0, 1, 2)])
        views.append(rec["image"])
        d.append(c - b)
    d = np.array(d)
    blocks = sorted({vt[v][1] for v in views})
    members = [[i for i, v in enumerate(views) if vt[v][1] == bk] for bk in blocks]
    rng = np.random.default_rng(0)
    draws = rng.integers(0, len(blocks), size=(10000, len(blocks)))
    stats = np.array([np.mean(np.concatenate([d[members[j]] for j in row])) for row in draws])
    lo, hi = np.percentile(stats, [2.5, 97.5])
    assert p["gain"] == pytest.approx(float(d.mean()), abs=1e-12)
    assert p["lo"] == pytest.approx(lo, abs=1e-9) and p["hi"] == pytest.approx(hi, abs=1e-9)
    sd = {a: B.seed_noise([np.mean([r["methods"][lab(a, s)]["refined"]["primary"]["psnr"] for r in S["images"]
                                    if vt[r["image"]][0] == "off" and "primary" in r["counted"]]) for s in (0, 1, 2)])
          for a in ("cand", "stock")}
    assert js["sigma"] == pytest.approx(math.sqrt((sd["cand"] ** 2 + sd["stock"] ** 2) / 2), abs=1e-12)


# ------------------------------------------------------------------ output contract
def test_output_contract_hashes_commit_rule_and_out(tmp_path, capsys):
    three_folds(tmp_path)
    rule = tmp_path / "RULE.md"
    rule.write_text("frozen rule\n")
    out_json = tmp_path / "v.json"
    code, out = run(capsys, "--root", tmp_path, "--cand", "cand", "--base", "stock", "--rule", rule, "--out", out_json)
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
    assert js["integration_primary"] in ("BETTER", "MIXED", "WORSE", "NOT BETTER")
    # --out never overwrites
    before = out_json.read_text()
    code, out = run(capsys, "--root", tmp_path, "--cand", "cand", "--base", "stock", "--out", out_json)
    assert code == 2 and out[0].startswith("REFUSED: ")
    assert out_json.read_text() == before


# ------------------------------------------------------------------ refusals (exit 2, nothing written)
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
    write_fold(tmp_path, "leave2", pair())
    write_fold(tmp_path, "leave3", pair())
    line = _refused(capsys, tmp_path, "--diagnostic", "--noise-arm", "orc")
    assert "control" in line


def test_arm_without_views_rows_is_refused(tmp_path, capsys):
    three_folds(tmp_path)
    d = json.loads((tmp_path / "leave4" / "score" / "views.json").read_text())
    d["rows"] = [r for r in d["rows"] if not r["arm"].startswith("cand")]
    (tmp_path / "leave4" / "score" / "views.json").write_text(json.dumps(d))
    line = _refused(capsys, tmp_path)
    assert "no views.json rows" in line


def test_differing_view_sets_are_refused(tmp_path, capsys):
    three_folds(tmp_path, drop={("stock@s1", "off_03_1.jpg")})
    line = _refused(capsys, tmp_path, out_json=tmp_path / "v.json")
    assert "view set" in line


def test_differing_uncounted_view_sets_are_refused(tmp_path, capsys):
    three_folds(tmp_path, drop={("cand@s2", "offu_1.jpg")})
    line = _refused(capsys, tmp_path)
    assert "view set" in line


def test_views_json_missing_a_view_is_refused(tmp_path, capsys):
    three_folds(tmp_path)
    p = tmp_path / "leave2" / "score" / "views.json"
    d = json.loads(p.read_text())
    d["rows"] = [r for r in d["rows"] if not (r["arm"] == "cand" and r["view"] == "on_01_0.jpg")]
    p.write_text(json.dumps(d))
    line = _refused(capsys, tmp_path)
    assert "view set" in line


# ------------------------------------------------------------------ no verdict (exit 0, label "no verdict (...)")
def test_no_verdict_missing_seed(tmp_path, capsys):
    three_folds(tmp_path, primary=pair(base_seeds=(0, 1)))
    out_json = tmp_path / "v.json"
    label, js, _ = verdict_run(capsys, tmp_path, "--out", out_json)
    assert label.startswith("no verdict (missing seed")
    assert js["rvv_primary_verdict"] == "SAME" and js["integration_primary"] == "NOT BETTER"
    assert out_json.exists()


def test_no_verdict_missing_explicit_seed(tmp_path, capsys):
    write_fold(tmp_path, "leave4", _aa_arms())
    write_fold(tmp_path, "leave2", _aa_arms())
    write_fold(tmp_path, "leave3", _aa_arms())
    label, _, _ = nonbinding_run(capsys, tmp_path, cand="cur@s1", base="cur@s5", head="CONTROL (A/A): ")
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
    three_folds(tmp_path, nan_at=("cand@s1", "off_02_2.jpg"))
    label, _, _ = verdict_run(capsys, tmp_path)
    assert label.startswith("no verdict (non-finite")


def test_no_verdict_non_finite_on_a_confirmation_fold(tmp_path, capsys):
    three_folds(tmp_path, l3_kw={"nan_at": ("stock", "off_01_0.jpg")})
    label, js, _ = verdict_run(capsys, tmp_path)
    assert label.startswith("no verdict (non-finite") and "leave3" in label
    assert js["rvv_primary_verdict"] == "SAME" and js["integration_primary"] == "NOT BETTER"


def test_no_verdict_without_time_blocks(tmp_path, capsys):
    three_folds(tmp_path, no_block=True)
    label, _, _ = verdict_run(capsys, tmp_path)
    assert label.startswith("no verdict (missing block")
