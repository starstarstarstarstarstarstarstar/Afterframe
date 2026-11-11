"""Step 51 known answers for afterframe/eval/cand_table.py: tie rule, A3 minutes, fps.json reader, job-list manifest, undecided
never falls through. CPU only; every table below is made up in tmp_path or passed as a literal."""
import json
from pathlib import Path

import pytest

from afterframe.eval import cand_table as CT

REPO = Path(__file__).resolve().parents[1]
BETTER = "better"


def E(c, lower, label=BETTER): return {"candidate": c, "label": label, "lower": lower}
def OK(**kw): return {"finished": True, "minutes": 30.0, "fps": 90.0, "commercial": True, **kw}


# ---- 1 tie rule (made-up entrants: same lower bound to two decimals)
def test_tie_fewer_minutes_wins_over_lower_number():
    r = CT.choose([E("A2", 0.751), E("A3", 0.749)], {"A2": OK(minutes=50.0), "A3": OK(minutes=20.0)})      # 0.75 == 0.75
    assert r["chosen"] == "A3" and "fewer GPU minutes" in r["sentence"]


def test_tie_equal_minutes_lower_candidate_number_wins():
    r = CT.choose([E("A5", 0.75), E("A3", 0.75), E("A2", 0.75)], {c: OK(minutes=30.0) for c in ("A2", "A3", "A5")})
    assert r["chosen"] == "A2" and "lower candidate number" in r["sentence"]


def test_not_a_tie_when_the_second_decimal_differs():
    r = CT.choose([E("A2", 0.74), E("A3", 0.76)], {"A2": OK(minutes=1.0), "A3": OK(minutes=59.0)})
    assert r["chosen"] == "A3" and "tie" not in r


def test_tie_with_unknown_minutes_on_a_tied_entrant_is_undecided():
    r = CT.choose([E("A2", 0.75), E("A3", 0.75)], {"A2": OK(), "A3": OK(minutes=None)})
    assert r["chosen"] is None and r["sentence"].startswith("undecided: A3 needs")


# ---- 5 an unknown on the best entrant never lets a lower-ranked one through
def test_best_entrant_undecided_blocks_the_next():
    r = CT.choose([E("A2", 0.9), E("A5", 0.6)], {"A2": OK(fps=None), "A5": OK()})
    assert r["chosen"] is None and r["label"] == "undecided" and r["sentence"].startswith("undecided: A2 needs")
    r = CT.choose([E("A2", 0.9), E("A5", 0.6)], {"A2": OK(minutes=None), "A5": OK()})
    assert r["chosen"] is None and "A2" in r["sentence"]
    r = CT.choose([E("A2", 0.9), E("A5", 0.6)], {"A2": OK(finished=None), "A5": OK()})
    assert r["chosen"] is None


def test_a_failure_still_beats_an_unknown():
    r = CT.choose([E("A2", 0.9), E("A5", 0.6)], {"A2": OK(fps=None, minutes=61.0), "A5": OK()})
    assert r["chosen"] == "A5"


# ---- 2 minutes of A3 (made-up ledger: the chain job's end line holds the camera stage)
def _ledger(tmp_path, ends):
    p = tmp_path / "l.jsonl"
    p.write_text("\n".join(json.dumps({"event": "end", "exit_code": 0, **e}) for e in ends))
    return p


A3ROWS = [{"candidate": "A3", "variant": "chain", "scene": "g", "arm": a, "job": j} for a, j in (("on_path", "C8"), ("off_path", "CS"))]


def test_a3_minutes_are_the_chain_job_wall_which_holds_the_camera_stage(tmp_path):
    led = _ledger(tmp_path, [{"id": "C8", "wall_s": 1200.0}, {"id": "CS", "wall_s": 3300.0}])
    assert CT.gpu_minutes("A3", "chain", "g", A3ROWS, led) == pytest.approx(55.0)      # worse arm
    assert "wall_s" in CT.gpu_minutes.__doc__ and "camera" in CT.gpu_minutes.__doc__


@pytest.mark.parametrize("bad", [{"id": "CS"}, {"id": "CS", "wall_s": None}, {"id": "CS", "wall_s": 0}])
def test_a3_missing_camera_time_is_unknown_never_zero(tmp_path, bad):
    led = _ledger(tmp_path, [{"id": "C8", "wall_s": 1200.0}, bad])
    assert CT.gpu_minutes("A3", "chain", "g", A3ROWS, led) is None
    assert CT.choose([E("A3", 0.9)], {"A3": OK(minutes=None)})["sentence"].startswith("undecided: A3 needs")


def test_job_without_end_line_is_unknown(tmp_path):
    led = _ledger(tmp_path, [{"id": "C8", "wall_s": 1200.0}])
    assert CT.gpu_minutes("A3", "chain", "g", A3ROWS, led) is None


# ---- 3 fps.json reader: three routes to undecided, one to a number
def _fps(tmp_path, obj):
    (tmp_path / "runs/cand").mkdir(parents=True, exist_ok=True)
    (tmp_path / "runs/cand/fps.json").write_text(obj if isinstance(obj, str) else json.dumps(obj))


def test_fps_absent_file_all_none(tmp_path):
    assert CT.read_fps(tmp_path) == {"A2": None, "A3": None, "A5": None}


def test_fps_absent_entrant_and_gpu_not_idle_and_garbage(tmp_path):
    _fps(tmp_path, {"A2": {"fps_1080p": 75.0, "measured_at": "t", "gpu_idle": True},
                    "A3": {"fps_1080p": 80.0, "measured_at": "t", "gpu_idle": False},
                    "A5": {"fps_1080p": "fast", "measured_at": "t", "gpu_idle": True}})
    r = CT.read_fps(tmp_path)
    assert r == {"A2": 75.0, "A3": None, "A5": None}
    _fps(tmp_path, {"A2": {"fps_1080p": 75.0}})                 # no gpu_idle key at all
    assert CT.read_fps(tmp_path)["A2"] is None
    _fps(tmp_path, "{not json")
    assert CT.read_fps(tmp_path) == {"A2": None, "A3": None, "A5": None}


def test_fps_none_is_neither_chosen_nor_rejected():
    r = CT.choose([E("A2", 0.9)], {"A2": OK(fps=None)})
    assert r["chosen"] is None and r["label"] == "undecided"              # not "A1 ships": it is not rejected
    assert CT.choose([E("A2", 0.9)], {"A2": OK(fps=59.9)})["chosen"] == "A1"       # a real 59.9 is a fail


# ---- 4 manifest from the job lists
def test_manifest_from_real_job_lists_equals_todays_garden_manifest():
    today = REPO / "runs/cand/manifest.tsv"
    if not today.exists():
        pytest.skip("no runs/cand/manifest.tsv on this checkout")
    rows = CT.build_manifest(REPO)
    got = "\n".join("\t".join(str(r[c]) for c in CT.MANIFEST_COLS) for r in rows) + "\n"
    assert got == today.read_text()


def test_manifest_other_scene_and_scene_without_list(tmp_path):
    for c, scene, body in (("a2", "garden", "full_prune3\tsector\truns/a2/garden/full_prune3/sector/seed0\tI1\n"),
                           ("a2", "bonsai", "full_prune3\tevery8\truns/a2/bonsai/full_prune3/every8/seed0\tI2\n"),
                           ("a5", "bonsai", "a5_capped\tsector\truns/a5/bonsai/a5_capped/sector/seed0\tI3\n")):
        d = tmp_path / "runs" / c / scene
        d.mkdir(parents=True)
        (d / "jobs.tsv").write_text(body)
    (tmp_path / "runs/a2/stump").mkdir()                     # a scene folder with no job list: no row
    (tmp_path / "runs/a2/smoke").mkdir()
    rows = CT.build_manifest(tmp_path)
    assert [(r["candidate"], r["scene"], r["variant"], r["arm"]) for r in rows] == [
        ("A2", "bonsai", "full_prune3", "on_path"), ("A2", "garden", "full_prune3", "off_path"), ("A5", "bonsai", "a5_capped", "off_path")]
    assert not [r for r in rows if r["scene"] in ("stump", "smoke")]


def test_manifest_list_naming_another_scenes_folder_is_refused(tmp_path):
    d = tmp_path / "runs/a2/bonsai"
    d.mkdir(parents=True)
    (d / "jobs.tsv").write_text("full\tsector\truns/a2/garden/full/sector/seed0\tI1\n")
    with pytest.raises(CT.CandError):
        CT.build_manifest(tmp_path)
