"""Step 59b: seeds, failed seeds, absent numbers and the one-seed label of the sealed TEST table, on MADE-UP data only (temp folders,
temp repositories). Known answers K1-K11 of the brief; the mutations M1-M9 are run by hand (docs/SEALED_TABLE.md)."""
from __future__ import annotations

import copy
import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

from afterframe.sealed import driver as DR
from afterframe.sealed import report as R
from afterframe.sealed import score_file as SF
from afterframe.sealed import table as T
from tests.test_sealed_gates import POOL
from tests.test_sealed_score_file import cli, pair, write
from tests.test_sealed_table import MADE_UP, cmp_of, make_run, mean_curve, pairs, table_of

REPO = Path(__file__).resolve().parents[1]


def _json(p):
    return json.loads("\n".join(l for l in Path(p).read_text().splitlines() if not l.startswith("#")))


def edit_scene(run, i, fn):
    """fn(score dict) in place for the i-th drawn scene; rewrites the file with the made-up first line."""
    p = run / "scenes" / T.keyof(pairs(12)[i]) / "score.json"
    sc = _json(p)
    fn(sc)
    p.write_text(MADE_UP + json.dumps(sc, indent=1) + "\n")


def edit_state(run, fn):
    p = run / "state.txt"
    st = _json(p)
    fn(st)
    p.write_text(MADE_UP + json.dumps(st, indent=1) + "\n")


def set_primary(run, i, method, seed_values, floor=None):
    """Set the off-path primary psnr of a method's seeds ({'0': 20, ...}) on scene i."""
    def f(sc):
        for sd, v in seed_values.items():
            sc[method]["seeds"][sd]["off_path"]["primary"]["psnr"] = v
        if floor is not None:
            sc["floor"]["off_path"]["primary"]["psnr"] = floor
    edit_scene(run, i, f)


def three_scenes(tmp):
    run = make_run(tmp, n=3)
    for i, vals in enumerate(((20, 22, 24), (30, 30, 33), (25, 26, 27))):
        set_primary(run, i, "A1", dict(zip("012", vals)))
    return run


# ------------------------------------------------------------------------------------------------ K1 K2
def test_k1_scene_value_is_the_mean_over_seeds(tmp_path):
    t = table_of(three_scenes(tmp_path), tmp_path / "out")
    vals = {r["scene"]: r["psnr"] for r in t["rows"] if r["method"] == "A1" and r["mask"] == "primary" and r["arm"] == "off_path"}
    assert sorted(round(v, 6) for v in vals.values()) == [22.0, 26.0, 31.0]
    assert mean_curve(t, "A1")["mean_db"] == pytest.approx(26.333333, abs=1e-6)
    row = next(r for r in t["rows"] if r["method"] == "A1" and r["mask"] == "primary" and r["arm"] == "off_path" and r["scene"].endswith("scene_b"))
    assert {sd: x["psnr"] for sd, x in row["per_seed"].items()} == {"0": 30.0, "1": 30.0, "2": 33.0}


def test_k2_a_failed_seed_counts_as_the_floor(tmp_path):
    run = three_scenes(tmp_path)
    scene_b = T.name_of(pairs(3)[1])

    def f(sc):
        del sc["A1"]["seeds"]["2"]
        sc["floor"]["off_path"]["primary"]["psnr"] = 10.0
    edit_scene(run, 1, f)
    edit_state(run, lambda st: st["method_failed"].update({f"{scene_b}:A1:2": "stub: no renders"}))
    t = table_of(run, tmp_path / "out")
    vals = {r["scene"]: r for r in t["rows"] if r["method"] == "A1" and r["mask"] == "primary" and r["arm"] == "off_path"}
    assert vals[scene_b]["psnr"] == pytest.approx(23.333333, abs=1e-6)
    assert vals[scene_b]["per_seed"]["2"]["psnr"] == 10.0 and vals[scene_b]["per_seed"]["2"]["source"] == T.FLOOR_LABEL
    assert vals[scene_b]["source"].endswith("on seed 2")
    assert mean_curve(t, "A1")["mean_db"] == pytest.approx(23.777778, abs=1e-6)


# ------------------------------------------------------------------------------------------------ K3 K4 the D3 / D4 refusals
def build_refuses(run, *words):
    with pytest.raises(T.Refusal) as e:
        T.build(run)
    for w in words:
        assert w in e.value.line, e.value.line


def test_k3_seed_sets_and_failure_markers_are_exact(tmp_path):
    # the baseline without seed 2 anywhere
    run = make_run(tmp_path / "a", n=3)
    for i in range(3):
        edit_scene(run, i, lambda sc: sc["A1"]["seeds"].pop("2"))
    build_refuses(run, "baseline needs exactly")
    # a candidate with {0, 1}
    run = make_run(tmp_path / "b", n=3)
    for i in range(3):
        edit_scene(run, i, lambda sc: sc["A2"]["seeds"].pop("2"))
    build_refuses(run, "A2", "{0} or {0, 1, 2}")
    # a seed neither in score.json nor listed
    run = make_run(tmp_path / "c", n=3)
    edit_scene(run, 1, lambda sc: sc["A2"]["seeds"].pop("1"))
    build_refuses(run, "neither in score.json nor listed")
    # a seed both in score.json and listed
    run = make_run(tmp_path / "d", n=3)
    edit_state(run, lambda st: st["method_failed"].update({f"{T.name_of(pairs(3)[0])}:A2:1": "x"}))
    build_refuses(run, "also listed failed")
    # a marker with no seed
    run = make_run(tmp_path / "e", n=3)
    edit_state(run, lambda st: st["method_failed"].update({f"{T.name_of(pairs(3)[0])}:A2": "x"}))
    build_refuses(run, "names no seed")


def test_k4_n_images_must_agree_in_every_entry(tmp_path):
    run = make_run(tmp_path, n=3)
    edit_scene(run, 0, lambda sc: sc["A2"]["seeds"]["1"]["off_path"]["band2"].update(n_images=4))
    build_refuses(run, "n_images differs")


# ------------------------------------------------------------------------------------------------ K5 K6 absence and holes
def blank(sc, mask="primary", arm="off_path", only=None):
    for name, ent in sc.items():
        for blk in ([ent] if name in T.NULLS else ent["seeds"].values()):
            if only is None or name in only:
                blk[arm][mask] = {"psnr": None, "lpips": None, "n_images": 0}


def test_k5_a_scene_with_no_counting_image_is_absent_from_that_number(tmp_path):
    run = three_scenes(tmp_path)
    edit_scene(run, 2, blank)
    t = table_of(run, tmp_path / "out")
    assert t["absent"] == {"primary": [T.name_of(pairs(3)[2])], "guard": []}
    assert t["n_behind"] == {"primary": 2, "guard": 3}
    assert mean_curve(t, "A1")["mean_db"] == pytest.approx(26.5)
    assert mean_curve(t, "A1")["n_scenes"] == 2 and t["underpowered"]
    md = (tmp_path / "out" / "test_table.md").read_text()
    assert T.absent_sentence("primary", [T.name_of(pairs(3)[2])]) in md


def test_k6_every_other_hole_still_refuses(tmp_path):
    run = three_scenes(tmp_path / "a")                       # mixed: only the candidate has no counting image
    edit_scene(run, 2, lambda sc: blank(sc, only={"A2"}))
    build_refuses(run, "hole")
    run = three_scenes(tmp_path / "b")                       # a null without numbers while images count
    edit_scene(run, 0, lambda sc: sc["N0"]["off_path"].update(primary={"psnr": None, "lpips": None, "n_images": 5}))
    build_refuses(run)
    run = three_scenes(tmp_path / "c")                       # a number beside n_images 0
    edit_scene(run, 0, lambda sc: sc["N0"]["off_path"].update(primary={"psnr": 20.0, "lpips": 0.3, "n_images": 0}))
    build_refuses(run)
    sc = _json(make_run(tmp_path / "d", n=3) / "scenes" / T.keyof(pairs(3)[0]) / "score.json")
    sc["A2"]["seeds"]["0"]["off_path"]["primary"]["psnr"] = float("nan")
    with pytest.raises(T.Refusal):
        T.check_scene_score(sc, "x")


# ------------------------------------------------------------------------------------------------ K7 the converter
def conv_pairs():
    return pair()


def test_k7_converter_seeds(tmp_path):
    pr = conv_pairs()
    a2 = pair(psnr=lambda s, m, i: 23.0 + i)
    out = SF.convert(pr, [("A1", "0", *pr), ("A1", "1", *pr), ("A1", "2", *pr), ("A2", "0", *a2)])
    assert set(out["A1"]["seeds"]) == {"0", "1", "2"} and set(out["A2"]["seeds"]) == {"0"}
    notes = []
    SF.convert(pr, [("A1", "0", *pr), ("A1", "1", *pr)], notes=notes)
    assert notes == ["note: A1: seeds 0 and 1 are identical on off_path", "note: A1: seeds 0 and 1 are identical on on_path"]
    with pytest.raises(SF.Refusal):                           # same (name, seed) twice
        SF.convert(pr, [("A1", "0", *pr), ("A1", "0", *a2)])
    with pytest.raises(SF.Refusal) as e:                      # different methods, identical file
        SF.convert(pr, [("A1", "0", *pr), ("A2", "0", *pr)])
    assert "identical" in e.value.line
    for bad in ("3", "00", " 1", "-1", ""):
        with pytest.raises(SF.Refusal):
            SF.convert(pr, [("A1", bad, *pr)])
    m = copy.deepcopy(pr)
    for d in m:
        d["meta"]["seed"] = 1
    with pytest.raises(SF.Refusal) as e:                      # a meta seed that differs from SEED
        SF.convert(pr, [("A1", "0", *m)])
    assert "seed" in e.value.line
    SF.convert(pr, [("A1", "1", *m)])


def test_k7b_converter_cli_exit_codes(tmp_path):
    pr = pair()
    f_off, f_on = write(tmp_path, "off.json", pr[0]), write(tmp_path, "on.json", pr[1])
    base = ["--nulls", f_off, f_on]
    out = tmp_path / "score.json"
    r = cli(tmp_path, *base, "--method", "A1", "0", f_off, f_on, "--method", "A1", "1", f_off, f_on, "--out", str(out))
    assert r.returncode == 0 and "note: A1: seeds 0 and 1 are identical on off_path" in r.stdout, r.stderr
    out2 = tmp_path / "s2.json"
    r = cli(tmp_path, *base, "--method", "A1", "0", f_off, f_on, "--method", "A1", "0", f_off, f_on, "--out", str(out2))
    assert r.returncode == 3 and not out2.exists()
    assert cli(tmp_path, *base, "--method", "A1", "5", f_off, f_on, "--out", str(out2)).returncode == 2
    assert cli(tmp_path, *base, "--method", "A1", f_off, f_on, "--out", str(out2)).returncode == 2


# ------------------------------------------------------------------------------------------------ K8 K9 one seed
def eight_scene_run(tmp, n, cand_seeds):
    return make_run(tmp, n=n, gain=1.0, cand_seeds=cand_seeds)


def test_k8_the_one_seed_label(tmp_path):
    t = table_of(eight_scene_run(tmp_path / "a", 10, ("0", "1", "2")), tmp_path / "oa")
    c = cmp_of(t)
    assert c["verdict"]["verdict"] == "better" and c["label"] == "better" and not c["one_seed"] and c["seeds"] == [0, 1, 2]
    t = table_of(eight_scene_run(tmp_path / "b", 10, ("0",)), tmp_path / "ob")
    c = cmp_of(t)
    assert c["one_seed"] and c["seeds"] == [0] and c["label"] == "one seed: candidate ahead" and c["verdict"]["verdict"] == "better"
    t = table_of(eight_scene_run(tmp_path / "c", 7, ("0",)), tmp_path / "oc")
    assert cmp_of(t)["label"] == "one seed: underpowered: candidate ahead"
    assert t["seeds"] == {"A1": [0, 1, 2], "A2": [0]}


def test_k9_a_failed_seed_of_a_candidate_is_marked_not_hidden(tmp_path):
    run = make_run(tmp_path, n=10, cand_failed=(3,))
    t = table_of(run, tmp_path / "out")
    c = cmp_of(t)
    assert c["floor_scenes"] == [T.name_of(pairs(10)[3])] and c["status"] == "labelled"
    md = (tmp_path / "out" / "test_table.md").read_text()
    assert "stub: no renders" in md and "A2:2" in md


# ------------------------------------------------------------------------------------------------ K10 K11 end to end
def test_k10_rehearsal_end_to_end_with_seeds(tmp_path, capsys):
    f = tmp_path / "p.txt"
    f.write_text("\n".join(f"{s}/{n}" for s, n in POOL) + "\n")
    assert DR.rehearse(f, "5", tmp_path / "r", n=4, cap=2) == 0
    reports = list((tmp_path / "r").glob("**/TEST_REPORT.md"))
    assert reports, "no report was written"
    txt = reports[0].read_text()
    assert "seeds: A1 0, 1, 2; A2 0" in txt


def test_k11_report_has_the_seeds_line_and_no_old_sentence(tmp_path):
    run = three_scenes(tmp_path)
    edit_scene(run, 2, blank)
    out = tmp_path / "out"
    table_of(run, out)
    assert R.main(["--run", str(run), "--out", str(out / "TEST_REPORT.md")]) == 0
    txt = (out / "TEST_REPORT.md").read_text()
    assert "seeds: A1 0, 1, 2; A2 0, 1, 2" in txt
    assert T.absent_sentence("primary", [T.name_of(pairs(3)[2])]) in txt
    assert "One capture per scene, one run" not in txt


def test_k11b_the_unchanged_checker_passes_a_one_seed_report_and_an_absent_scene(tmp_path):
    for tag, kw, ab in (("one", dict(n=10, cand_seeds=("0",)), False), ("abs", dict(n=10), True)):
        run = make_run(tmp_path / tag, **kw)
        if ab:
            edit_scene(run, 2, blank)
        out = tmp_path / tag / "out"
        table_of(run, out)
        assert R.main(["--run", str(run), "--out", str(out / "R.md")]) == 0
        r = subprocess.run([sys.executable, str(REPO / "tools" / "check_report.py"), str(out / "R.md"), "--table", f"test={out / 'test_table.json'}",
                            "--sealed-manifest", str(run / "renders.sha256"), "--prereg", str(REPO / "docs" / "PREREG.md")],
                           capture_output=True, text=True, cwd=REPO)
        assert r.returncode == 0 and r.stdout.strip().splitlines()[-1] == "OK", (tag, r.stdout[-400:])
        if tag == "one":
            assert "one seed: candidate ahead" in (out / "R.md").read_text()
