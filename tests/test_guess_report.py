"""Package X (run pq-20261114-guess): tools/guess_share.py + tools/guess_report.py, CPU only.

Known answer (DESIGN section 4 X): the report's paired numbers reproduce stored ones of the frozen evaluator (bb660df) on
runs/rvv/rec4 fold leave4:
  * runs/rvv/rec4/aa_s1_s2.json (cur@s1 vs cur@s2, written by afterframe.eval.holdout_verdict): off primary refined
    +0.4345 [+0.196, +0.626], raw +0.357, LPIPS +0.0024; supplementary (observed mask) off colour +0.441 [+0.217, +0.621], raw +0.291.
  * the same file's seed_values.cur = scene means of seeds 0, 1, 2 -> cur@s1 - cur@s0 = +0.5374 dB on the off primary mask.
No stored file holds a bootstrap interval for cur@s1 vs cur@s0 itself (checked 2026-11-14: rec2 has no cur seeds, rec4 holds
aa_s1_s2 / aa_s2_s1 / seeds12 / seeds012 only), so the s1-s0 check is on the paired mean.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

REPO = Path(__file__).resolve().parents[1]
MAIN = Path("/home/star/Projects/Afterframe")
REC4 = MAIN / "runs/rvv/rec4"
AA = REC4 / "aa_s1_s2.json"
HELPER = MAIN / ".pq/pq-20261114-guess/bin/submit_guess.sh"
HELPER2 = MAIN / ".pq/pq-20261114-guess/bin/submit_guess2.sh"
SHOTS = MAIN / ".pq/pq-20261114-guess/steps/V_shots/result.json"      # written by tools/shot_guess.mjs (package V)


def _load(name):
    spec = importlib.util.spec_from_file_location(name, REPO / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


share = _load("guess_share")
report = _load("guess_report")

need_rec4 = pytest.mark.skipif(not (AA.is_file() and (REC4 / "leave4/score/views.json").is_file()),
                               reason="stored rec4 scores not on this disk")


@pytest.fixture(scope="module")
def fold():
    from afterframe.eval import holdout_verdict as HV
    return HV.load_fold(REC4, "leave4")


@pytest.fixture(scope="module")
def aa():
    return json.loads(AA.read_text())


# ------------------------------------------------------------------------------------------------ known answers
@need_rec4
def test_official_reproduces_stored_aa_control(fold, aa):
    got = report.official(fold, ["cur@s1"], ["cur@s2"], n=10000, seed=0)
    want = aa["folds"]["leave4"]
    for var in ("refined", "raw", "colour"):
        for k in ("gain", "lo", "hi", "n_views", "n_blocks"):
            assert got["off"][var][k] == pytest.approx(want["off"][var][k], abs=1e-9), (var, k)
            assert got["on"][var][k] == pytest.approx(want["on"][var][k], abs=1e-9), (var, k)
        assert got["lpips"][var]["gain"] == pytest.approx(want["lpips"][var]["gain"], abs=1e-12)
    assert got["off"]["refined"]["gain"] == pytest.approx(0.4345372783228367, abs=1e-12)
    assert (round(got["off"]["refined"]["lo"], 3), round(got["off"]["refined"]["hi"], 3)) == (0.196, 0.626)


@need_rec4
def test_observed_mask_paired_reproduces_stored_supplementary(fold, aa):
    want = aa["supplementary"]["leave4"]
    for kind in ("off", "gap", "on"):
        c = report.paired(fold, ["cur@s1"], ["cur@s2"], kind, "psnr_colour", n=10000, seed=0)
        assert c["gain"] == pytest.approx(want[kind]["gain_colour"], abs=1e-12)
        assert c["lo"] == pytest.approx(want[kind]["lo"], abs=1e-12)
        assert c["hi"] == pytest.approx(want[kind]["hi"], abs=1e-12)
        assert (c["n_views"], c["n_blocks"]) == (want[kind]["n_views"], want[kind]["n_blocks"])
        r = report.paired(fold, ["cur@s1"], ["cur@s2"], kind, "psnr_raw", n=10000, seed=0)
        assert r["gain"] == pytest.approx(want[kind]["gain_raw"], abs=1e-12)
        assert r["lo"] <= r["gain"] <= r["hi"]
        lp = report.paired(fold, ["cur@s1"], ["cur@s2"], kind, "lpips_colour", n=10000, seed=0)
        assert lp["gain"] == pytest.approx(want[kind]["lpips_colour_diff"], abs=1e-12)
        assert lp["lo"] is None                                      # no interval on LPIPS, as the evaluator
    assert report.paired(fold, ["cur@s1"], ["cur@s2"], "off", "psnr_colour", n=10000, seed=0)["gain"] == pytest.approx(0.441, abs=5e-4)


@need_rec4
def test_cur_s1_vs_cur_s0_equals_stored_seed_means(fold, aa):
    sv = aa["seed_values"]["cur"]                                   # scene means of cur seeds 0, 1, 2 (refined, off primary)
    got = report.official(fold, ["cur@s1"], ["cur@s0"], n=10000, seed=0)
    assert got["off"]["refined"]["gain"] == pytest.approx(sv[1] - sv[0], abs=1e-9)
    assert got["off"]["refined"]["gain"] == pytest.approx(0.5374, abs=1e-4)
    assert got["off"]["refined"]["base_mean"] == pytest.approx(sv[0], abs=1e-9)
    assert got["off"]["refined"]["lo"] < got["off"]["refined"]["gain"] < got["off"]["refined"]["hi"]
    # the swap flips every sign
    sw = report.official(fold, ["cur@s0"], ["cur@s1"], n=10000, seed=0)
    assert sw["off"]["refined"]["gain"] == pytest.approx(-got["off"]["refined"]["gain"], abs=1e-12)


@need_rec4
def test_unknown_label_is_refused(fold):
    with pytest.raises(report.ReportError, match="guess"):
        report.check_labels(fold, ["guess"], ["cur@s0"])
    report.check_labels(fold, ["cur@s1"], ["cur@s0"])                # present: no error


@need_rec4
def test_main_writes_labelled_report_and_reads_nothing_it_changes(tmp_path, fold):
    before = {p: p.stat().st_mtime_ns for p in (REC4 / "leave4/score").iterdir()}
    names = sorted(fold["vtype"])
    sh = {"version": 1, "label": "plausible, unverified", "K0": 0.025, "K1": 0.075,
          "views": [{"name": v, "kind": fold["vtype"][v], "kappa": 0.0 if fold["vtype"][v] == "on" else 0.2,
                     "r": 1.0 if fold["vtype"][v] == "on" else 0.0,
                     "share": 0.0 if fold["vtype"][v] == "on" else 0.4} for v in names]}
    sp = tmp_path / "share.json"
    sp.write_text(json.dumps(sh))
    out = tmp_path / "rep"
    extra = ["--filmed-check", str(SHOTS)] if SHOTS.is_file() else []
    rc = report.main(["--root", str(REC4), "--fold", "leave4", "--cand", "cur@s1", "--base", "cur@s0",
                      "--share", str(sp), "--out", str(out), "--no-sheet"] + extra)
    assert rc == 0
    doc = json.loads((out / "report.json").read_text())
    if extra:
        rj = json.loads((out / "readings.json").read_text())
        assert rj["c"]["status"] == "passed" and doc["filmed_check"]["identical"] is True
        assert "NOT CHECKED" not in (out / "report.md").read_text()
    assert doc["label"] == "plausible, unverified"
    assert doc["observed"]["off"]["psnr_colour"]["n_views"] == 200
    assert doc["viewer_proxy"]["on"]["n_r_lt1"] == 0 and doc["viewer_proxy"]["off"]["n_r0"] == 200
    assert doc["viewer_proxy"]["off"]["share_mean"] == pytest.approx(0.4)
    assert "plausible, unverified" in (out / "report.md").read_text()
    assert {p: p.stat().st_mtime_ns for p in (REC4 / "leave4/score").iterdir()} == before
    assert not list(out.glob("*.jpg"))                                # --no-sheet


# ------------------------------------------------------------------------------------------------ readings (section 7)
def _r(colour, raw_lo, raw_hi, lpips, on_lt1=0, shown_ne_f=False):
    return report.readings(off_colour_gain=colour, off_raw_lo=raw_lo, off_raw_hi=raw_hi, off_lpips_diff=lpips,
                           on_r_lt1=on_lt1, filmed_differs=shown_ne_f)


def test_readings():
    assert [x["code"] for x in _r(-0.6, -1, 1, -0.05)] == ["a"]          # colour below -0.5 dB
    assert [x["code"] for x in _r(+0.3, -1, 1, +0.01)] == ["a"]          # LPIPS not lower
    assert [x["code"] for x in _r(+0.3, -1, 1, 0.0)] == ["a"]            # equal LPIPS is "not lower"
    assert [x["code"] for x in _r(-0.5, -1, 1, -0.01)] == ["d"]          # boundary: >= -0.5 and LPIPS lower
    assert [x["code"] for x in _r(+0.2, -2, -0.1, -0.03)] == ["b", "d"]  # raw interval entirely below 0
    assert [x["code"] for x in _r(+0.2, -2, 0.0, -0.03)] == ["d"]        # touching 0 is not "entirely below"
    c = _r(+0.2, -1, 1, -0.03, on_lt1=2)
    assert c[0]["code"] == "c" and c[0]["blocks_merge"] is True
    assert _r(+0.2, -1, 1, -0.03, shown_ne_f=True)[0]["code"] == "c"
    for rs in (_r(0.9, 0.1, 2, -0.2),):
        assert all("better" not in x["text"].lower() and "truer" not in x["text"].lower() for x in rs)
    with pytest.raises(report.ReportError):
        _r(None, -1, 1, -0.01)


def test_proxy_summary_counts():
    views = [{"name": "a", "kind": "on", "r": 1.0, "share": 0.0, "kappa": 0.01},
             {"name": "b", "kind": "on", "r": 0.97, "share": 0.0, "kappa": 0.03},
             {"name": "c", "kind": "off", "r": 0.0, "share": 0.5, "kappa": 0.2},
             {"name": "d", "kind": "off", "r": 0.5, "share": 0.1, "kappa": 0.05},
             {"name": "e", "kind": "gap", "r": 1.0, "share": 0.0, "kappa": 0.02}]
    s = report.proxy_summary(views)
    assert s["on"] == {**s["on"], "n": 2, "n_r1": 1, "n_r0": 0, "n_r_lt1": 1}
    assert s["on"]["r_lt1_views"] == ["b"]
    assert s["off"]["n_r0"] == 1 and s["off"]["share_mean"] == pytest.approx(0.3) and s["off"]["share_median"] == pytest.approx(0.3)
    assert s["all"]["n"] == 5 and s["all"]["n_r1"] == 2


# ------------------------------------------------------------------------------------------------ guess_share pure parts
def test_smoothstep_and_reliability_shape():
    assert share.smoothstep(0.02, 0.10, 0.0) == 0.0 and share.smoothstep(0.02, 0.10, 1.0) == 1.0
    assert share.smoothstep(0.02, 0.10, 0.06) == pytest.approx(0.5)
    x = np.array([0.0, 0.02, 0.06, 0.1, 0.5])
    np.testing.assert_allclose(share.smoothstep(0.02, 0.10, x), [0, 0, 0.5, 1, 1])


def test_composite_on_path_is_exactly_faithful():
    rng = np.random.default_rng(0)
    F, G = rng.random((9, 16, 3)), rng.random((9, 16, 3))
    shown, d = share.composite(F, G, 1.0)
    assert np.array_equal(shown, F) and not d.any()
    assert share.marked_share(d) == 0.0
    assert np.array_equal(share.tint(shown, d), shown)


def test_composite_share_and_tint():
    F = np.zeros((32, 32, 3)); G = F.copy()
    G[:, :16, 1] = 0.5                                       # left half differs by 0.5 in green
    shown, d = share.composite(F, G, 0.25)
    np.testing.assert_allclose(shown[:, :16, 1], 0.375)
    np.testing.assert_allclose(d[:, :16], 0.375); assert not d[:, 16:].any()
    assert share.marked_share(d) == pytest.approx(0.5)
    t = share.tint(shown, d)
    assert np.array_equal(t[:, 16:], shown[:, 16:])         # unchanged pixels unmarked
    y, x = np.mgrid[0:32, 0:32]
    stripe = ((x + y) / 16.0) % 1.0 < 0.375
    a = 0.30 + 0.25 * stripe[:, :16]                        # m = 1 (d = 0.375 > 0.10)
    exp = shown[:, :16] * (1 - a[..., None]) + np.array(share.MAGENTA) * a[..., None]
    np.testing.assert_allclose(t[:, :16], exp)
    # under the 0.02 threshold nothing is counted
    _, d2 = share.composite(F, F + 0.019, 0.0)
    assert share.marked_share(d2) == 0.0


def test_view_reliability_uses_centres_and_depths():
    calls = []

    def kfn(eye, centres, depths):
        calls.append((np.asarray(eye), np.asarray(centres), np.asarray(depths)))
        return float(np.min(np.linalg.norm(np.asarray(centres) - eye, axis=1) / np.asarray(depths)))

    w2c = np.eye(4); w2c[:3, 3] = [0.0, -0.06, 0.0]          # camera centre (0, 0.06, 0)
    centres = np.array([[0.0, 0, 0], [1.0, 0, 0]]); depths = np.array([2.0, 4.0])
    k, r = share.view_reliability(w2c, centres, depths, kfn, lambda k: 1.0 if k <= 0.025 else 0.5)
    assert k == pytest.approx(0.03) and r == 0.5
    np.testing.assert_allclose(calls[0][0], [0, 0.06, 0])


def test_known_answers_check():
    def kfn(eye, c, d):
        return float(np.min(np.linalg.norm(np.asarray(c) - np.asarray(eye), axis=1) / np.asarray(d)))

    def rfn(k):
        return float(1 - share.smoothstep(0.025, 0.075, k))
    share.check_proxy(kfn, rfn)                              # section 1 answers hold
    with pytest.raises(AssertionError):
        share.check_proxy(kfn, lambda k: 1.0)


def test_train_centres_and_refusals():
    w2c = np.stack([np.eye(4)] * 3); w2c[1, :3, 3] = [-1, 0, 0]; w2c[2, :3, 3] = [0, 0, -2]
    names = ["a.jpg", "b.jpg", "t.jpg"]
    cd = {"version": 1, "names": ["b.jpg", "a.jpg"], "depth": [4.0, 2.0]}
    c, d = share.train_centres(cd, names, w2c, train_names=["a.jpg", "b.jpg"], test_names=["t.jpg"])
    np.testing.assert_allclose(c, [[1, 0, 0], [0, 0, 0]]); np.testing.assert_allclose(d, [4, 2])
    with pytest.raises(share.ShareError, match="test"):
        share.train_centres({**cd, "names": ["t.jpg", "a.jpg"]}, names, w2c, ["a.jpg", "t.jpg"], ["t.jpg"])
    with pytest.raises(share.ShareError, match="train"):
        share.train_centres(cd, names, w2c, train_names=["a.jpg"], test_names=["t.jpg"])
    with pytest.raises(share.ShareError, match="depth"):
        share.train_centres({**cd, "depth": [4.0, -1.0]}, names, w2c, ["a.jpg", "b.jpg"], ["t.jpg"])


def test_pick_sheet_views_one_per_block_median():
    names = [f"f{i:03d}" for i in range(20)]
    blocks = {n: f"b{int(n[1:]) // 7}" for n in names}       # b0: 0..6, b1: 7..13, b2: 14..19
    got = share.pick_sheet_views(names, blocks, n=6)
    assert got == ["f003", "f010", "f016"]           # even count: the lower median
    blocks8 = {n: f"b{int(n[1:]) // 2}" for n in names}      # 10 blocks -> 6 spread over them
    g8 = share.pick_sheet_views(names, blocks8, n=6)
    assert len(g8) == 6 and len({blocks8[v] for v in g8}) == 6 and g8 == sorted(g8)
    assert share.pick_sheet_views(list(reversed(names)), blocks8, n=6) == g8


def test_helper_script_parses():
    for h in (HELPER, HELPER2):
        if not h.is_file():
            continue
        r = subprocess.run(["bash", "-n", str(h)], capture_output=True, text=True)
        assert r.returncode == 0, (h, r.stderr)


# ------------------------------------------------------------------------------------------------ review 3 fixes
def _shots(tmp_path, mutate=None):
    d = json.loads(SHOTS.read_text())
    if mutate:
        mutate(d)
    p = tmp_path / "shots.json"
    p.write_text(json.dumps(d))
    return p


@pytest.mark.skipif(not SHOTS.is_file(), reason="viewer check of package V not on this disk")
def test_filmed_check_reads_shot_guess_json(tmp_path):
    ok = report.read_filmed_check(_shots(tmp_path))
    assert ok["identical"] is True and ok["n"] == 5 and ok["bad_cams"] == []
    for key, val in (("r", 0.97), ("exact", 0.99), ("maxDiff", 2)):
        def m(d, key=key, val=val):
            d["checks"]["onPath"][2][key] = val
        bad = report.read_filmed_check(_shots(tmp_path, m))
        assert bad["identical"] is False and bad["bad_cams"] == [600], key
    for m in (lambda d: d["checks"].update(onPath=[]), lambda d: d["checks"].pop("onPath"),
              lambda d: d["checks"]["onPath"][0].pop("maxDiff")):
        with pytest.raises(report.ReportError):
            report.read_filmed_check(_shots(tmp_path, m))


def test_readings_c_not_checked_is_said():
    for kw, why in (({"on_r_lt1": None, "filmed_differs": False}, "--share"),
                    ({"on_r_lt1": 0, "filmed_differs": None}, "--filmed-check")):
        rs = report.readings(off_colour_gain=0.2, off_raw_lo=-1, off_raw_hi=1, off_lpips_diff=-0.03, **kw)
        assert rs[0]["code"] == "c" and rs[0]["status"] == "not_checked" and rs[0]["blocks_merge"] is True
        assert rs[0]["line"].startswith("(c) NOT CHECKED") and why in rs[0]["line"]
    rs = report.readings(off_colour_gain=0.2, off_raw_lo=-1, off_raw_hi=1, off_lpips_diff=-0.03)   # defaults: nothing checked
    assert rs[0]["status"] == "not_checked" and "--share" in rs[0]["line"] and "--filmed-check" in rs[0]["line"]
    # a failure found by one check outranks the other check being absent
    rs = report.readings(off_colour_gain=0.2, off_raw_lo=-1, off_raw_hi=1, off_lpips_diff=-0.03, on_r_lt1=3, filmed_differs=None)
    assert rs[0]["status"] == "failed" and "NOT CHECKED" in rs[0]["line"] and "--filmed-check" in rs[0]["line"]


def _obs(n):
    return {k: {key: {"n_views": n.get(k, report.EXPECTED_VIEWS[k])} for key in report.KEYS} for k in report.KINDS}


def test_coverage_counts_and_missing():
    cov = report.coverage(_obs({}))
    assert cov == {"off": {"used": 200, "of": 200}, "gap": {"used": 112, "of": 112}, "on": {"used": 86, "of": 86}}
    assert report.missing_views(cov) == []
    cov = report.coverage(_obs({"gap": 111}))
    assert cov["gap"] == {"used": 111, "of": 112}
    assert report.missing_views(cov) == ["gap 111 of 112"]


@need_rec4
def test_main_without_c_inputs_says_not_checked(tmp_path):
    out = tmp_path / "rep"
    rc = report.main(["--root", str(REC4), "--fold", "leave4", "--cand", "cur@s1", "--base", "cur@s0", "--out", str(out), "--no-sheet"])
    assert rc == 0
    rj = json.loads((out / "readings.json").read_text())
    assert rj["c"]["status"] == "not_checked"
    assert any(x["line"].startswith("(c) NOT CHECKED") for x in rj["readings"])
    md = (out / "report.md").read_text()
    assert "(c) NOT CHECKED" in md and "--share" in md and "--filmed-check" in md
    assert rj["views_used"]["off"] == {"used": 200, "of": 200} and "off 200 of 200" in md
    assert "rvv.json" in md and "not a result" in md                  # the control arm's RVV block of the --table step


@need_rec4
def test_main_refuses_reading_when_views_missing(tmp_path, monkeypatch):
    real = report.observed

    def short(F, cl, bl, *a, **k):
        o = real(F, cl, bl, *a, **k)
        o["on"]["psnr_raw"]["n_views"] = 85
        return o
    monkeypatch.setattr(report, "observed", short)
    out = tmp_path / "rep"
    rc = report.main(["--root", str(REC4), "--fold", "leave4", "--cand", "cur@s1", "--base", "cur@s0", "--out", str(out), "--no-sheet"])
    assert rc == 3
    rj = json.loads((out / "readings.json").read_text())
    assert rj["readings"] is None and "on 85 of 86" in rj["no_reading"]
    md = (out / "report.md").read_text()
    assert "NO READING" in md and "on 85 of 86" in md and "(a)" not in md and "(d)" not in md


def test_docstring_names_the_real_commit():
    assert "8934928" in report.__doc__ and "bb660df" in report.__doc__
    assert "holdout_verdict" in report.__doc__ and "not in" in report.__doc__.lower()
