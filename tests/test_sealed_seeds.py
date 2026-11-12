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


# ====================================================================================================== step 52f: the driver
# Made-up stages in made-up repositories only (the rehearsal world). One run takes seconds: every stage is a small subprocess.
import copy as _copy
import os
import time

from afterframe.sealed import draw as DRAW
from afterframe.sealed import gates as GT
from afterframe.sealed import manifest as MF
from tests.test_sealed_preflight import recipe_repo, refused_twice
from tests.test_sealed_gates import git as _git

N2 = dict(n=2, cap=2)


def _recipe(**over):
    r = _copy.deepcopy(DR.STUB_RECIPE)
    r.update(over)
    return r


def _world(tmp_path, recipe=None, name="o"):
    return recipe_repo(tmp_path, json.dumps(recipe or DR.STUB_RECIPE), name=name)


def _go(origin, resume=False):
    return DR.run_sealed(origin, "5", resume=resume, rehearsal=True, **N2)


def _run(origin):
    return origin / "runs" / "sealed" / "seed5"


def _drawn():
    return [f"{a}/{b}" for a, b in DRAW.draw(5, POOL, 2, 2)]


def _score_args(run, scene_id):
    """The {runs} argument the score stage was given, read from its log."""
    log = (run / "logs" / f"{scene_id.replace('/', '__', 1)}__score.log").read_text().splitlines()
    return log[1].rsplit(" ", 1)[1]


# ---- K1
def _seed_cases():
    base = DR.STUB_RECIPE
    nos = {k: v for k, v in base.items() if k != "seeds"}
    chain = [t for t in base["chain"] if t != "{seed}"]
    return {"missing": (nos, "seeds"),
            "a1_one": (dict(base, seeds={"A1": [0], "A2": [0]}), "A1"),
            "a1_order": (dict(base, seeds={"A1": [0, 2, 1], "A2": [0]}), "A1"),
            "a2_two": (dict(base, seeds={"A1": [0, 1, 2], "A2": [0, 1]}), "A2"),
            "stray_key": (dict(base, seeds={"A1": [0, 1, 2], "A2": [0], "A3": [0]}), "A3"),
            "no_entry": (dict(base, seeds={"A1": [0, 1, 2]}), "A2"),
            "repeat": (dict(base, seeds={"A1": [0, 1, 2], "A2": [0, 0, 1]}), "A2"),
            "bool": (dict(base, seeds={"A1": [0, 1, 2], "A2": [True]}), "A2"),
            "no_seed_token": (dict(base, chain=chain), "{seed}"),
            "seed_in_score": (dict(base, score=base["score"] + ["{seed}"]), "{seed}")}


@pytest.mark.parametrize("case", list(_seed_cases()))
def test_f1_preflight_refuses_a_recipe_without_valid_seeds(tmp_path, capsys, case):
    rec, word = _seed_cases()[case]
    r = _world(tmp_path, rec)
    refused_twice(r, capsys, word)                      # exit 31, one line, no folder, no ledger line, twice the same


def test_f1_accepted_seed_sets(tmp_path):
    r = _world(tmp_path)
    assert DR.preflight(r, GT.check_all(r, "5", POOL), True)["seeds"] == {"A1": [0, 1, 2], "A2": [0]}
    r2 = _world(tmp_path, _recipe(seeds={"A1": [0, 1, 2], "A2": [0, 1, 2]}), name="o2")
    assert DR.preflight(r2, GT.check_all(r2, "5", POOL), True)["seeds"]["A2"] == [0, 1, 2]


# ---- K2
def test_f2_one_chain_stage_per_scene_method_seed(tmp_path, capsys):
    r = _world(tmp_path)
    t0 = time.time()
    assert _go(r) == 0
    secs = time.time() - t0
    run = _run(r)
    log = capsys.readouterr().out
    assert len(list((run / "markers").glob("*/chain:*.txt"))) == 8
    stages = [l for l in log.splitlines() if l.startswith("chains done")]
    assert len(stages) == 2
    logs = sorted(run.glob("logs/*__chain:*.log"), key=lambda p: p.stat().st_mtime_ns)
    assert len(logs) == 8
    for scene in _drawn():
        key = scene.replace("/", "__", 1)
        order = [p.name[len(key) + 2:] for p in logs if p.name.startswith(key + "__")]
        assert order == ["chain:A1:s0.log", "chain:A1:s1.log", "chain:A1:s2.log", "chain:A2:s0.log"], order
        for sub_ in ("A1/s0", "A1/s1", "A1/s2", "A2/s0"):
            assert len(list((run / "scenes" / key / "renders" / sub_).glob("*.render"))) == 3, sub_
        assert [p for p in (run / "scenes" / key / "renders" / "A1").iterdir() if p.is_file()] == []
        sc = _json(run / "scenes" / key / "score.json")
        assert set(sc["A1"]["seeds"]) == {"0", "1", "2"} and set(sc["A2"]["seeds"]) == {"0"}
        assert _score_args(run, scene) == "A1:0,A1:1,A1:2,A2:0"
    listed = set(MF.parse(run / MF.NAME))
    assert listed == set(MF.render_files(run)) and len(listed) == 8 * 3
    assert (run / "docs" / "TEST_REPORT.md").is_file()          # the table stage accepted it (finish exit 0)
    assert _json(run / "camera_failures.json") == []
    print(f"K2 whole rehearsal run: {secs:.1f} s")


# ---- K3
def test_f3_a_failed_seed_is_marked_with_its_seed_and_the_others_run(tmp_path, monkeypatch):
    a, b = _drawn()
    monkeypatch.setenv("STUB_CHAIN_FAIL", f"{b}:A1:1")
    r = _world(tmp_path)
    assert _go(r) == 0
    run = _run(r)
    st = _json(run / "state.txt")
    assert list(st["method_failed"]) == [f"{b}:A1:1"] and st["method_failed"][f"{b}:A1:1"].startswith("chain: ")
    key = b.replace("/", "__", 1)
    assert not any((run / "scenes" / key / "renders" / "A1" / "s1").glob("*")) if (run / "scenes" / key / "renders" / "A1" / "s1").exists() else True
    assert len(list((run / "scenes" / key / "renders" / "A1" / "s0").glob("*"))) == 3 and len(list((run / "scenes" / key / "renders" / "A1" / "s2").glob("*"))) == 3
    assert _score_args(run, b) == "A1:0,A1:2,A2:0" and _score_args(run, a) == "A1:0,A1:1,A1:2,A2:0"
    assert set(_json(run / "scenes" / key / "score.json")["A1"]["seeds"]) == {"0", "2"}
    assert f"- {b}:A1:1: chain: " in (run / "docs" / "RUN_RECORD.md").read_text()
    assert _json(run / "camera_failures.json") == []
    assert (run / "docs" / "TEST_REPORT.md").is_file()           # the table takes a failed seed as the floor


# ---- K4
def test_f4_code_41_is_a_camera_failure_and_is_listed_once(tmp_path, monkeypatch):
    a, b = _drawn()
    monkeypatch.setenv("STUB_CAM_FAIL", f"{b}:A2:0")
    r = _world(tmp_path)
    assert _go(r) == 0
    run = _run(r)
    st = _json(run / "state.txt")
    assert list(st["method_failed"]) == [f"{b}:A2:0"] and st["method_failed"][f"{b}:A2:0"].startswith("cameras: ")
    cams = _json(run / "camera_failures.json")
    assert len(cams) == 1 and set(cams[0]) == {"scene", "method", "seed", "reason", "log"}
    assert (cams[0]["scene"], cams[0]["method"], cams[0]["seed"]) == (b, "A2", 0) and cams[0]["reason"].startswith("cameras: ")
    assert (run / cams[0]["log"]).is_file()
    rec = (run / "docs" / "RUN_RECORD.md").read_text()
    assert "camera runs that failed: 1" in rec and f"- {b}:A2:0: cameras: " in rec


def test_f4_no_failure_prints_zero(tmp_path):
    r = _world(tmp_path)
    assert _go(r) == 0
    assert "camera runs that failed: 0" in (_run(r) / "docs" / "RUN_RECORD.md").read_text()


# ---- K5
def test_f5_kill_in_a_seed_stage_and_resume_equals_an_uninterrupted_run(tmp_path, monkeypatch):
    a, b = _drawn()
    ref = _world(tmp_path, name="ref")
    assert _go(ref) == 0
    r = _world(tmp_path, name="cut")
    monkeypatch.setenv("STUB_CAM_FAIL", f"{a}:A2:0")           # a listed camera failure that must not be listed twice after the resume
    sub = DR.sub(r, 5, ["--n", "2", "--cap", "2"], {"SEALED_DIE_MID": f"{a}:chain:A1:s1", "STUB_CAM_FAIL": f"{a}:A2:0"})
    assert sub.returncode == 137
    run = _run(r)
    s0 = sorted(run.glob(f"scenes/{a.replace('/', '__', 1)}/renders/A1/s0/*"))
    before = {p: p.stat().st_mtime_ns for p in s0}
    stray = run / "scenes" / a.replace("/", "__", 1) / "renders" / "A1" / "s1" / "stray.render"
    assert stray.parent.is_dir()
    stray.write_text("left behind by the killed stage\n")
    assert DR.sub(r, 5, ["--n", "2", "--cap", "2", "--resume"], {"STUB_CAM_FAIL": f"{a}:A2:0"}).returncode == 0
    assert not stray.exists()                                  # s1's folder was emptied and refilled
    assert {p: p.stat().st_mtime_ns for p in s0} == before     # s0 was not run again
    mine = MF.parse(run / MF.NAME)
    # the reference world had no camera failure: compare every file that both worlds rendered
    both = [k for k in MF.parse(_run(ref) / MF.NAME) if k in mine]
    assert both and all(mine[k] == MF.parse(_run(ref) / MF.NAME)[k] for k in both)
    assert not any("stray" in k for k in mine)
    cams = _json(run / "camera_failures.json")
    assert [(c["scene"], c["method"], c["seed"]) for c in cams] == [(a, "A2", 0)]


def test_f5b_resume_equals_uninterrupted_when_nothing_fails(tmp_path):
    ref = _world(tmp_path, name="ref")
    assert _go(ref) == 0
    r = _world(tmp_path, name="cut")
    a, _ = _drawn()
    assert DR.sub(r, 5, ["--n", "2", "--cap", "2"], {"SEALED_DIE_MID": f"{a}:chain:A1:s1"}).returncode == 137
    assert DR.sub(r, 5, ["--n", "2", "--cap", "2", "--resume"]).returncode == 0
    assert MF.parse(_run(r) / MF.NAME) == MF.parse(_run(ref) / MF.NAME)
    for scene in _drawn():
        k = scene.replace("/", "__", 1)
        assert _json(_run(r) / "scenes" / k / "score.json") == _json(_run(ref) / "scenes" / k / "score.json")
    assert _json(_run(r) / "camera_failures.json") == []


# ---- K6
def test_f6_a_seedless_marker_refuses_the_resume_and_rewrites_nothing(tmp_path, capsys):
    r = _world(tmp_path)
    assert DR.sub(r, 5, ["--n", "2", "--cap", "2"], {"SEALED_STOP_AFTER": "manifest"}).returncode == 0
    run = _run(r)
    a, _ = _drawn()
    edit_state(run, lambda st: st["method_failed"].update({f"{a}:A1": "old run"}))
    snap = {p: p.read_bytes() for p in run.rglob("*") if p.is_file() and "code" not in p.relative_to(run).parts}
    led = GT.ledger_path(r).read_bytes()
    capsys.readouterr()
    assert _go(r, resume=True) == DR.EXIT_STAGE == 30
    err = capsys.readouterr().err.strip().splitlines()
    assert len(err) == 1 and err[0].startswith("REFUSED: resume: state holds a seedless failure marker")
    assert {p: p.read_bytes() for p in run.rglob("*") if p.is_file() and "code" not in p.relative_to(run).parts} == snap
    assert GT.ledger_path(r).read_bytes() == led


# ---- K7
def test_f7_stub_cam_fail_is_dropped_in_a_real_run(tmp_path):
    base = {"PATH": "/usr/bin", "STUB_CAM_FAIL": "a/b:A1:0", "STUB_CHAIN_FAIL": "a/b:A1:1"}
    env, dropped = DR.stage_env(base, tmp_path, tmp_path, rehearsal=False)
    assert "STUB_CAM_FAIL" in dropped and "STUB_CHAIN_FAIL" in dropped and not any(k.startswith("STUB_") for k in env)
    env2, dropped2 = DR.stage_env(base, tmp_path, tmp_path, rehearsal=True)
    assert env2["STUB_CAM_FAIL"] == "a/b:A1:0" and "STUB_CAM_FAIL" not in dropped2


def test_f8_fill_tokens():
    run = DR.Run("/o", Path("/o/runs/sealed/seed5"), 5, True, 2, 2, POOL, {})
    cmd = run.fill(["{seed}", "{run_seed}", "{render_dir}", "{methods}", "{runs}"], ("s", "x"), "A1", ["A1", "A2"], 2, [("A1", 0), ("A2", 0)])
    assert cmd == ["2", "5", "/o/runs/sealed/seed5/scenes/s__x/renders/A1/s2", "A1", "A2", "A1:0,A2:0"]
