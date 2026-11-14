"""holdout score speed-ups that must change no number and no order: --jobs N (methods split over processes, merged back in the
serial order) and --reuse-nulls DIR (floor / N0 / N1 / N1x4 from an earlier score of the same fold, refused on any difference).
CPU, the synthetic room of test_eval_holdout."""
import json
import pickle
import shutil
from pathlib import Path

import numpy as np
import pytest

from afterframe.eval import holdout as HO
from test_eval_holdout import LISTS, PlaneDepth, PlaneModel, CENTRES, room  # noqa: F401  (room: the module fixture)

CLEAN = {"commit": "0" * 40, "dirty": False}


@pytest.fixture(autouse=True)
def clean_commit(monkeypatch):
    monkeypatch.setattr(HO, "evaluator_commit", lambda: dict(CLEAN))


def arms_of():
    return {"perfect": PlaneModel([CENTRES[f] for f in LISTS["train"]]), "dim": PlaneModel([CENTRES[f] for f in LISTS["train"]], gain=0.8)}


def score(room, out, **kw):
    es, root, _, _, _ = room
    kw = dict(dict(n1_depth=PlaneDepth(), device="cpu", blocks={v: "s0_b000" for v in HO.test_views(LISTS)}, block_s=3.0), **kw)
    return HO.score_fold(es, kw.pop("fold", "leaveX"), kw.pop("lists", LISTS), kw.pop("arms", None) or arms_of(), kw.pop("masks", root / "masks"),
                         out, **kw)


def in_process_spawn(room, log, **kw):
    """spawn for score_fold(jobs=N) without processes: the worker call (only=names) + a pickle round trip, like a worker's."""
    def spawn(names):
        log.append(list(names))
        recs = pickle.loads(pickle.dumps(score(room, Path("/nonexistent/worker"), only=list(names), **kw)["records"]))
        return lambda: recs
    return spawn


def outputs(out):
    """(views.json rows, scores.json images) as canonical text: values, key order and row order."""
    v, s = json.loads((Path(out) / "views.json").read_text()), json.loads((Path(out) / "scores.json").read_text())
    return json.dumps(v["rows"]), json.dumps(s["images"]), s


@pytest.fixture(scope="module")
def serial(room, tmp_path_factory):
    out = tmp_path_factory.mktemp("serial")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(HO, "evaluator_commit", lambda: dict(CLEAN))
        score(room, out)
    return out


def test_flags_off_is_the_one_serial_call_of_before(room, serial, monkeypatch, tmp_path):
    monkeypatch.setattr(HO, "merge_records", lambda *a, **k: pytest.fail("flags off must not merge"))
    score(room, tmp_path / "s")
    rows, imgs, s = outputs(tmp_path / "s")
    assert (rows, imgs) == outputs(serial)[:2]
    assert "fast" not in s["meta"] and (tmp_path / "s" / HO.REUSE_KEY).exists()
    vm = json.loads((tmp_path / "s" / "views.json").read_text())["meta"]
    assert list(vm) == ["fold", "lean", "nudge", "nudge_every", "n_views", "n_views_fold", "n_train", "view_masks", "methods", "arms",
                        "n1_depth", "train_mean_rgb", "psnr_cap_db", "image_size", "block_s", "mask_strata"]
    assert s["meta"]["methods"] == ["floor", "N0", "N1", "N1x4", "perfect", "dim"]


@pytest.mark.parametrize("jobs", [2, 3, 7])
def test_jobs_equals_serial_exactly(room, serial, tmp_path, jobs):
    log = []
    score(room, tmp_path / "j", jobs=jobs, spawn=in_process_spawn(room, log))
    rows, imgs, s = outputs(tmp_path / "j")
    assert (rows, imgs) == outputs(serial)[:2]
    groups = [["floor", "N0", "N1", "N1x4", "perfect", "dim"][i::jobs] for i in range(min(jobs, 6))]
    assert log == groups[1:] and s["meta"]["fast"]["groups"] == groups


def test_merge_refuses_parts_that_disagree(room, serial):
    a = score(room, Path("/nonexistent"), only=["floor", "N0"])["records"]
    b = score(room, Path("/nonexistent"), only=["perfect"])["records"]
    assert [r["image"] for r in HO.merge_records([b, a], ["floor", "N0", "perfect"])] == [r["image"] for r in a]
    with pytest.raises(ValueError, match="wanted"):
        HO.merge_records([a, b], ["floor", "N0", "perfect", "dim"])                       # a method nobody scored
    with pytest.raises(ValueError, match="two parts"):
        HO.merge_records([a, a], ["floor", "N0"])
    bad = pickle.loads(pickle.dumps(b))
    bad[1]["view"]["check_shift2"]["raw"]["observed"]["psnr"] += 1e-9
    with pytest.raises(ValueError, match="check method"):
        HO.merge_records([a, bad], ["floor", "N0", "perfect"])
    with pytest.raises(ValueError, match="numbers of views"):
        HO.merge_records([a, b[:2]], ["floor", "N0", "perfect"])


def test_reuse_nulls_equals_serial_exactly(room, serial, tmp_path):
    score(room, tmp_path / "r", reuse_nulls=serial)
    rows, imgs, s = outputs(tmp_path / "r")
    assert (rows, imgs) == outputs(serial)[:2]
    assert s["meta"]["fast"]["reused_nulls"]["methods"] == ["floor", "N0", "N1", "N1x4"]
    log = []
    score(room, tmp_path / "rj", reuse_nulls=tmp_path / "r", jobs=2, spawn=in_process_spawn(room, log))   # a reuse of a reuse
    assert outputs(tmp_path / "rj")[:2] == outputs(serial)[:2] and log == [["dim"]]


def test_reuse_nulls_scores_only_the_arms(room, serial, tmp_path, monkeypatch):
    from afterframe.eval import run_scene as R
    seen, real = [], R.score_own_core
    monkeypatch.setattr(R, "score_own_core", lambda test, methods, **k: seen.append(sorted(methods)) or real(test, methods=methods, **k))
    score(room, tmp_path / "r", reuse_nulls=serial)
    assert seen == [["dim", "perfect"]]


def refused(room, out, why, **kw):
    with pytest.raises(HO.ReuseRefused) as e:
        score(room, out, **kw)
    assert e.value.code == 5 and why in e.value.why, e.value.why
    assert not (Path(out) / "scores.json").exists()


def test_reuse_nulls_refuses_every_kind_of_difference(room, serial, tmp_path, monkeypatch):
    es, root, _, _, _ = room
    test = HO.test_views(LISTS)
    refused(room, tmp_path / "a", "holds no", reuse_nulls=tmp_path)                            # nothing there
    refused(room, tmp_path / "b", "'views'", reuse_nulls=serial, views=test[:3])               # another scored view list
    refused(room, tmp_path / "c", "settings", reuse_nulls=serial, lean=False)                   # another score setting
    refused(room, tmp_path / "c2", "settings", reuse_nulls=serial, block_s=4.0)
    refused(room, tmp_path / "d", "['fold']", reuse_nulls=serial, fold="leaveY")                 # another fold name
    other = PlaneDepth()
    other.label = "another depth model"
    refused(room, tmp_path / "e", "n1_depth", reuse_nulls=serial, n1_depth=other)              # another N1 depth model
    refused(room, tmp_path / "e2", "n1_depth", reuse_nulls=serial, n1_depth=None)              # no N1 now
    m2 = tmp_path / "masks2"
    shutil.copytree(root / "masks", m2)
    f = m2 / (Path(test[1]).stem + ".npz")
    g = dict(np.load(f))
    g["observed"] = g["observed"].copy()
    g["observed"].flat[0] = not g["observed"].flat[0]
    np.savez(f, **g)
    refused(room, tmp_path / "f", "masks", reuse_nulls=serial, masks=m2)                         # other masks, same names
    lists2 = {k: list(v) for k, v in LISTS.items()}
    lists2["gap"], lists2["off"] = LISTS["gap"][:1], LISTS["off"] + LISTS["gap"][1:]
    refused(room, tmp_path / "g", "list_sha256", reuse_nulls=serial, lists=lists2,
            views=sorted(HO.test_views(LISTS), key=HO.frame_number))                         # other fold lists
    monkeypatch.setattr(HO, "evaluator_commit", lambda: {"commit": "1" * 40, "dirty": False})
    refused(room, tmp_path / "h", "evaluator", reuse_nulls=serial)                              # another evaluator commit
    monkeypatch.setattr(HO, "evaluator_commit", lambda: dict(CLEAN, dirty=True))
    refused(room, tmp_path / "i", "dirty", reuse_nulls=serial)                                  # this evaluator dirty
    monkeypatch.setattr(HO, "evaluator_commit", lambda: dict(CLEAN))
    d2 = tmp_path / "dirty_old"
    shutil.copytree(serial, d2)
    k = json.loads((d2 / HO.REUSE_KEY).read_text())
    k["evaluator"]["dirty"] = True
    (d2 / HO.REUSE_KEY).write_text(json.dumps(k))
    refused(room, tmp_path / "j", "dirty", reuse_nulls=d2)                                      # the earlier evaluator dirty
    d3 = tmp_path / "no_n1"
    shutil.copytree(serial, d3)
    s = json.loads((d3 / "scores.json").read_text())
    for r in s["images"]:
        del r["methods"]["N1"]
    (d3 / "scores.json").write_text(json.dumps(s))
    refused(room, tmp_path / "k", "no records", reuse_nulls=d3)                                  # key fine, records missing


def test_reuse_nulls_tripwire_on_tampered_records(room, serial, tmp_path):
    """The key matches but the stored check methods do not equal the ones scored now: refused, nothing written."""
    d = tmp_path / "tampered"
    shutil.copytree(serial, d)
    s = json.loads((d / "scores.json").read_text())
    s["images"][0]["view"]["check_shift2"]["raw"]["observed"]["psnr"] += 1.0
    (d / "scores.json").write_text(json.dumps(s))
    with pytest.raises(ValueError, match="check method"):
        score(room, tmp_path / "t", reuse_nulls=d)
    assert not (tmp_path / "t" / "scores.json").exists()


def test_jobs_refuses_nudge_and_a_missing_spawn(room, tmp_path):
    with pytest.raises(ValueError, match="nudge"):
        score(room, tmp_path / "n", jobs=2, spawn=lambda g: None, nudge=True, lean=False)
    with pytest.raises(ValueError, match="spawn"):
        score(room, tmp_path / "n", jobs=2)


def test_worker_argv_drops_the_parent_flags(tmp_path, monkeypatch):
    got = []

    class P:
        def __init__(self, cmd, **k):
            got.append(cmd)
            Path(cmd[cmd.index("--worker-out") + 1]).write_bytes(pickle.dumps(["recs"]))

        def wait(self):
            return 0
    monkeypatch.setattr(HO.subprocess, "Popen", P)
    spawn = HO.worker_spawner(["score", "--jobs", "2", "--scene", "S", "--reuse-nulls", "R", "--jobs=3", "--arm", "a=b"], tmp_path)
    assert spawn(["N0", "dim"])() == ["recs"]
    cmd = got[0]
    assert cmd[cmd.index("-m") + 1:] == ["afterframe.eval.holdout", "score", "--scene", "S", "--arm", "a=b", "--worker-methods", "N0,dim",
                                          "--worker-out", str(tmp_path / ".worker_0.pkl")]
    assert not (tmp_path / ".worker_0.pkl").exists()
