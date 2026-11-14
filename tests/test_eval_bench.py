"""afterframe.eval.bench: summarize / compare (the regression rule, its refusals, controls) / report. CPU, synthetic roots."""
import contextlib
import copy
import io
import json
import shutil
from pathlib import Path

import pytest

from afterframe.eval import bench as B
from afterframe.eval import rvv as R
from test_eval_rvv import DEPTH_SRC, arm_info, holdout_file, write_root

FOLDS = ("leave2", "leave4")


def quiet(fn, *a):
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        return fn(*a)


def make_root(out, cand=None, orc=None, table=True, drop_view=False):
    """A root as tools/rvv_baseline.sh leaves it: <fold>/score/views.json (holdout's shape), geometry/<fold>/ (census +
    descriptors + geometry), then `rvv limits` + `rvv table` (short bootstrap) when `table`. Arms: stock (seeds 0, 1, 2 on
    leave4), cand; `cand(row) -> dB` is taken off a cand row's PSNR; `orc` (dB taken off) adds an arm declared oracle;
    `drop_view` removes every row of the first leave4 view."""
    out.mkdir(parents=True)
    rows = write_root(out)
    (out / "views.json").unlink()
    drop_view = sorted(r["view"] for r in rows if r["fold"] == "leave4")[0] if drop_view else None
    paths = []
    for f in FOLDS:
        (out / "geometry" / f / "census.json").write_text(json.dumps({"reference_depth": DEPTH_SRC, "fold": f}))
        fr = []
        for r in rows:
            if r["fold"] != f or (f == "leave4" and r["view"] == drop_view):
                continue
            s = int(r.get("seed", 0))
            r = dict(r, arm=r["arm"] + (f"@s{s}" if s else ""))
            if r["arm"] == "cand" and cand is not None:
                d = cand(r)
                r = dict(r, psnr_colour=r["psnr_colour"] - d, psnr_raw=r["psnr_raw"] - d)
            fr.append(r)
            if orc is not None and r["arm"] == "stock":
                fr.append(dict(r, arm="orc", psnr_colour=r["psnr_colour"] - orc, psnr_raw=r["psnr_raw"] - orc))
        meta = {"stock": arm_info(0), "cand": arm_info(0), "stock@s1": arm_info(1), "stock@s2": arm_info(2)}
        if orc is not None:
            meta["orc"] = arm_info(0, oracle=True)
        (out / f / "score").mkdir(parents=True)
        holdout_file(out / f / "score" / "views.json", f, fr, meta)
        paths.append(str(out / f / "score" / "views.json"))
    if table:
        (out / "prereg.md").write_text("frozen text")
        v = ["--root", str(out), "--views", ",".join(paths)]
        assert quiet(R.main, ["limits"] + v) == 0
        assert quiet(R.main, ["table"] + v + ["--n-boot", "60", "--prereg", str(out / "prereg.md")]) == 0
    return out


@pytest.fixture(scope="module")
def roots(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("bench")
    m = {"a": make_root(tmp / "a"), "b": make_root(tmp / "b"), "worse": make_root(tmp / "worse", cand=lambda r: 3.0)}
    s = B.summarize(m["a"])
    nz = {vt: d["psnr_colour"]["value"] for vt, d in s["band_noise"].items() if (d["psnr_colour"]["value"] or 0) > 0}
    assert nz, s["band_noise"]                                             # the stock seeds 0, 1, 2 carry measurable noise
    vt = max(nz, key=nz.get)
    delta = min(0.25 * B.NOISE_SIGMAS * nz[vt], 0.002)                     # half of the floor at most: a drop inside the noise
    m["small"] = make_root(tmp / "small", cand=lambda r: delta if (r["fold"] == "leave4" and r["view_type"] == vt) else 0.0)
    m["small_info"] = (vt, delta, nz[vt])
    m["ctrl_a"] = make_root(tmp / "ctrl_a", orc=0.0)
    m["ctrl_w"] = make_root(tmp / "ctrl_w", orc=3.0)
    m["dropped"] = make_root(tmp / "dropped", table=False, drop_view=True)
    m["bare"] = make_root(tmp / "bare", table=False)
    return m


def run(capsys, argv):
    capsys.readouterr()
    code = B.main(argv)
    c = capsys.readouterr()
    return code, c.out, c.err


def test_summary_holds_bands_grid_noise_and_provenance(roots):
    a = roots["a"]
    rep = json.loads((a / "rvv.json").read_text())
    s = B.summarize(a)
    assert s["kind"] == B.SUMMARY_KIND and set(s["faithful"]) == {"stock", "cand"} and s["controls"] == {}
    assert s["census_gate_ok"] == rep["census"]["gate_ok"]
    # known answers: the headline cell's measured noise is rvv's own seed-noise figure; the grid is rvv.json's
    assert s["grid_noise"][f"{R.HEADLINE_VARIANT}|p0.8_d3"]["value"] == pytest.approx(rep["seed_noise"]["value"])
    assert s["grid"]["cand|colour|p0.8_d3"]["rvv_units3"] == rep["arms"]["cand"]["colour"]["grid"]["p0.8_d3"]["rvv_units3"]
    b = s["bands"]["leave4|stock|s1|on"]
    assert b["n"] > 0 and 0 < b["n_counted"] <= b["n"] and set(b["pass"]["colour"]) == {"d0", "d3", "d6"}
    assert "stock" in s["band_noise"]["on"]["psnr_colour"]["by_arm"] and "cand" not in s["band_noise"]["on"]["psnr_colour"]["by_arm"]
    p = s["provenance"]
    assert sorted(p["folds"]) == list(FOLDS) and p["evaluator_commits"] == ["test"] and len(p["score_files"]) == 2
    assert p["folds"]["leave4"]["counted_by"] == "descriptors" and len(p["folds"]["leave4"]["views_sha256"]) == 64


def test_identical_roots_are_no_regression(roots, tmp_path, capsys):
    a, b = roots["a"], roots["b"]
    base = tmp_path / "base.json"
    code, out, _ = run(capsys, ["summarize", "--root", str(a), "--out", str(base)])
    assert code == 0 and out.startswith("wrote")
    code, out, _ = run(capsys, ["compare", "--root", str(a), "--baseline", str(base)])
    lines = out.strip().splitlines()
    assert code == 0 and lines[-1] == "NO REGRESSION" and not any(ln.startswith("REGRESSION ") for ln in lines)
    assert any(ln.startswith("NO REGRESSION band leave4|cand|s0|off psnr_colour") and ln.endswith("(same)") for ln in lines)
    assert any(ln.startswith("NO REGRESSION RVV cand|colour|p0.8_d3 units3") for ln in lines)
    reg, ok, notes = B.compare(B.summarize(b), json.loads(base.read_text()))     # an independent rebuild of the same rows
    assert reg == [] and ok and all(x.endswith("(same)") or "status" in x for x in ok)
    assert run(capsys, ["compare", "--root", str(a), "--baseline", str(a / "rvv.json")])[0] == 0   # rvv.json as the baseline
    # a stored baseline is never rewritten: the same summary is "unchanged", another one is refused
    assert run(capsys, ["summarize", "--root", str(a), "--out", str(base)])[1].startswith("unchanged")
    code, _, err = run(capsys, ["summarize", "--root", str(roots["worse"]), "--out", str(base)])
    assert code == 2 and "never rewritten" in err


def test_planted_drop_above_the_floor_is_a_regression(roots, tmp_path, capsys):
    base = tmp_path / "base.json"
    base.write_text(json.dumps(B.summarize(roots["a"])))
    code, out, _ = run(capsys, ["compare", "--root", str(roots["worse"]), "--baseline", str(base)])
    lines = out.strip().splitlines()
    assert code == B.EXIT_REGRESSION and lines[-1] == "REGRESSION"
    assert any(ln.startswith("REGRESSION    band leave4|cand|s0|") and "psnr_colour" in ln and "seed noise" in ln for ln in lines)
    assert any(ln.startswith("REGRESSION    band leave2|cand|s0|") and "psnr_raw" in ln for ln in lines)
    assert not any(ln.startswith("REGRESSION") and "|stock|" in ln for ln in lines)            # stock untouched
    assert not any(ln.startswith("REGRESSION") and "lpips" in ln for ln in lines)              # LPIPS untouched


def test_drop_inside_the_floor_is_no_regression(roots, tmp_path, capsys):
    vt, delta, noise = roots["small_info"]
    assert 0 < delta <= 0.5 * B.NOISE_SIGMAS * noise
    base = tmp_path / "base.json"
    base.write_text(json.dumps(B.summarize(roots["a"])))
    code, out, _ = run(capsys, ["compare", "--root", str(roots["small"]), "--baseline", str(base)])
    lines = out.strip().splitlines()
    assert code == 0 and lines[-1] == "NO REGRESSION", [ln for ln in lines if ln.startswith("REGRESSION")]
    hit = [ln for ln in lines if ln.startswith(f"NO REGRESSION band leave4|cand|s0|{vt} psnr_colour")]
    assert len(hit) == 1 and f"within {B.NOISE_SIGMAS:g} x seed noise" in hit[0]
    # the same drop with no measured noise anywhere counts (any worsening beyond SAME_TOL)
    s_new, s_base = B.summarize(roots["small"]), json.loads(base.read_text())
    for s in (s_new, s_base):
        for d in s["band_noise"].values():
            for x in d.values():
                x["value"] = None
    reg, _, _ = B.compare(s_new, s_base)
    assert any(f"band leave4|cand|s0|{vt} psnr_colour" in x and "not measured" in x for x in reg)


def test_different_view_lists_masks_or_evaluator_are_refused(roots, tmp_path, capsys):
    a = roots["a"]
    base = tmp_path / "base.json"
    base.write_text(json.dumps(B.summarize(a)))
    code, out, err = run(capsys, ["compare", "--root", str(roots["dropped"]), "--baseline", str(base)])
    assert code == B.EXIT_REFUSED and "view lists" in err and "fold leave4" in err and "REGRESSION" not in out
    s = B.summarize(a)
    for path, val, word in ((("masks", "observed_sha256"), "0" * 64, "masks"), (("masks", "reference_depth"), ["{}"], "masks"),
                            (("lists_sha256",), ["{\"on\": \"x\"}"], "fold lists"), (("counted_sha256",), "1" * 64, "counts another")):
        m = copy.deepcopy(s)
        d = m["provenance"]["folds"]["leave2"]
        for k in path[:-1]:
            d = d[k]
        d[path[-1]] = val
        with pytest.raises(B.Refused, match=word):
            B.compare(m, s)
    m = copy.deepcopy(s)
    m["provenance"]["evaluator_commits"] = ["df06373"]
    p = tmp_path / "other_eval.json"
    p.write_text(json.dumps(m))
    code, _, err = run(capsys, ["compare", "--root", str(a), "--baseline", str(p)])
    assert code == B.EXIT_REFUSED and "evaluator commits" in err


def test_control_arm_never_enters_the_comparison(roots, tmp_path, capsys):
    ca, cw = roots["ctrl_a"], roots["ctrl_w"]
    s = B.summarize(ca)
    assert "orc" in s["controls"] and "orc" not in s["faithful"]
    assert all("orc" not in d[k]["by_arm"] for d in s["band_noise"].values() for k in d)       # never the noise floor
    base = tmp_path / "base.json"
    base.write_text(json.dumps(s))
    code, out, _ = run(capsys, ["compare", "--root", str(cw), "--baseline", str(base)])          # orc 3 dB worse
    lines = out.strip().splitlines()
    assert code == 0 and lines[-1] == "NO REGRESSION"
    assert not any("|orc|" in ln or "RVV orc" in ln for ln in lines if ln.startswith(("REGRESSION", "NO REGRESSION")))
    assert any(ln.startswith("NOT COMPARED arm orc") and "declared" in ln for ln in lines)
    # a faithful arm of the baseline that is a control now is a regression (its figures are gone)
    m = copy.deepcopy(B.summarize(cw))
    m["faithful"].remove("cand")
    m["controls"]["cand"] = "declared leaky"
    reg, _, _ = B.compare(m, s)
    assert any(x.startswith("REGRESSION    arm cand") for x in reg)


def test_missing_band_gate_status_and_grid_are_regressions(roots):
    s = B.summarize(roots["a"])
    gone = copy.deepcopy(s)
    del gone["bands"]["leave4|cand|s0|off"]
    assert any("leave4|cand|s0|off: in the baseline, missing now" in x for x in B.compare(gone, s)[0])
    n = copy.deepcopy(s)
    n["bands"]["leave4|cand|s0|off"]["n_counted"] -= 1
    assert any("view count changed" in x for x in B.compare(n, s)[0])
    if s["census_gate_ok"]:
        gate = copy.deepcopy(s)
        gate["census_gate_ok"] = False
        reg, _, notes = B.compare(gate, s)
        assert any("census gate" in x for x in reg) and any("RVV grid not compared" in x for x in notes)
    weak = copy.deepcopy(s)
    st = weak["grid"]["cand|colour|status"]["status"]
    weak["grid"]["cand|colour|status"]["status"] = "no claim"
    reg, _, _ = B.compare(weak, s)
    assert (st == "no claim") or any("RVV cand|colour|status" in x for x in reg)
    bare = B.summarize(roots["bare"])                                      # the same rows, no rvv.json, no limits
    assert bare["grid"] is None and "not_computed" in bare["grid_noise"] and "pass" not in bare["bands"]["leave4|cand|s0|on"]
    reg, _, _ = B.compare(bare, s)
    assert any("no rvv.json under this root" in x for x in reg)
    reg, ok, notes = B.compare(s, bare)                                    # a grid where the baseline had none: a note
    assert reg == [] and any("baseline has no rvv.json" in x for x in notes)


def test_summary_refuses_score_files_changed_after_the_table(roots, tmp_path):
    a = roots["a"]
    c = tmp_path / "copy"
    shutil.copytree(a, c)
    rep = json.loads((c / "rvv.json").read_text())
    for f in rep["views_files"]:
        f["path"] = f["path"].replace(str(a), str(c))
    (c / "rvv.json").write_text(json.dumps(rep))
    B.summarize(c)
    v = c / "leave4" / "score" / "views.json"
    v.write_text(v.read_text().replace('"fold": "leave4"', '"fold":  "leave4"', 1))
    with pytest.raises(ValueError, match="changed after"):
        B.summarize(c)
    assert B.main(["summarize", "--root", str(tmp_path / "nothing_here"), "--out", str(tmp_path / "x.json")]) == B.EXIT_REFUSED


def test_report_sections_and_withholding(roots, tmp_path, capsys):
    a = roots["a"]
    g = tmp_path / "gate"
    shutil.copytree(a, g)
    (g / "leave4" / "timing.tsv").write_text("score\t12.5\tok\t2026-11-14T01:00:00\ncensus\t3.0\texit=7\t2026-11-14T01:01:00\n")
    md = B.report(g)
    for h in ("## Census", "## Bands", "## RVV (rvv table", "## Training cost", "## Stage timing", "one room: descriptive",
              "| leave4 | stock | 1 | faithful | on |", "| leave4 | score | 12.5 |"):
        assert h in md, h
    assert "\n# RVV v1" not in md and "| leave4 | census |" not in md        # rvv's own title dropped; a failed stage not listed
    assert "Capture effort (beside every RVV)" not in md and "\n```" not in md   # rvv's JSON block becomes the table below
    rep = json.loads((g / "rvv.json").read_text())
    rep["census"]["gate_ok"] = False
    rep["capture_effort"] = {"leave4": {"cand": {"clips": [1, 2, 3], "seconds": 60.0, "photos": 344, "path_len": 10.0,
                                                 "path_len_depths": 3.0, "rvv_per_minute": 12.345, "rvv_per_100_photos": 6.789}}}
    for f in rep["views_files"]:
        f["path"] = f["path"].replace(str(a), str(g))
    (g / "rvv.json").write_text(json.dumps(rep))
    md = B.report(g)
    assert "not reported (census gate failed)" in md and "12.35" not in md and "12.345" not in md and "6.789" not in md
    assert "Capture effort (beside every RVV)" not in md and "| leave4 | cand | [1, 2, 3] | 60.0 | 344 |" in md
    code, out, _ = run(capsys, ["report", "--root", str(g), "--out", str(tmp_path / "r.md")])
    assert code == 0 and (tmp_path / "r.md").read_text() == md
    md_bare = B.report(roots["bare"])
    assert "No rvv.json under this root" in md_bare and "| leave4 | cand | 0 | faithful | on |" in md_bare
