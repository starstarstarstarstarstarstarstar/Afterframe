"""holdout score speed-ups that must change no number and no order: --jobs N (methods split over processes, merged back in the
serial order) and --reuse-nulls DIR (floor / N0 / N1 / N1x4 from an earlier score of the same fold, refused on any difference).
CPU, the synthetic room of test_eval_holdout."""
import json
import os
import pickle
import shutil
import subprocess
import sys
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
    es = kw.pop("es", es)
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


def rebind(d):
    """Re-bind d's reuse key to its (edited) scores.json, as if the key had been written for it: tests one check past the binding."""
    k = json.loads((Path(d) / HO.REUSE_KEY).read_text())
    k["scores_sha256"] = HO.sha256_file(Path(d) / "scores.json")
    (Path(d) / HO.REUSE_KEY).write_text(json.dumps(k))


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
    refused(room, tmp_path / "i", "not pinned by a commit", reuse_nulls=serial)                 # this evaluator dirty
    monkeypatch.setattr(HO, "evaluator_commit", lambda: dict(CLEAN))
    d2 = tmp_path / "dirty_old"
    shutil.copytree(serial, d2)
    k = json.loads((d2 / HO.REUSE_KEY).read_text())
    k["evaluator"]["dirty"] = True
    (d2 / HO.REUSE_KEY).write_text(json.dumps(k))
    refused(room, tmp_path / "j", "not pinned by a commit", reuse_nulls=d2)                     # the earlier evaluator dirty
    d3 = tmp_path / "no_n1"
    shutil.copytree(serial, d3)
    s = json.loads((d3 / "scores.json").read_text())
    for r in s["images"]:
        del r["methods"]["N1"]
    (d3 / "scores.json").write_text(json.dumps(s))
    rebind(d3)                                                   # (the scores_sha256 check would refuse first: test the next one)
    refused(room, tmp_path / "k", "no records", reuse_nulls=d3)                                  # key fine, records missing


def test_reuse_nulls_tripwire_on_tampered_records(room, serial, tmp_path):
    """The key matches but the stored check methods do not equal the ones scored now: refused, nothing written."""
    d = tmp_path / "tampered"
    shutil.copytree(serial, d)
    s = json.loads((d / "scores.json").read_text())
    s["images"][0]["view"]["check_shift2"]["raw"]["observed"]["psnr"] += 1.0
    (d / "scores.json").write_text(json.dumps(s))
    rebind(d)                                                    # key re-bound to the edited file: the tripwire is what is tested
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



# ------------------------------------------------------------------------------------------------ the review's fixes (FAST.review.handback.md)
REPO = Path(HO.__file__).resolve().parents[2]
BASE_COMMIT = "ff58e0b"            # the evaluator before the fast path (holdout.py there = the frozen evaluator bb660df's)


def blocks_of():
    return {v: "s0_b000" for v in HO.test_views(LISTS)}


def moved_train_cameras(es, dx=0.3):
    """The review's attack (blocker 1): the same scene folder, photos and masks; every TRAIN camera moved dx sideways."""
    from test_eval_holdout import Scene, w2c_at
    cams = dict(CENTRES)
    for f in LISTS["train"]:
        x, y, z = cams[f]
        cams[f] = (x + dx, y, z)
    return Scene(es.names, [w2c_at(*cams[f]) for f in es.names], es.root)


def test_fix1_reuse_refuses_moved_train_cameras(room, serial, tmp_path):
    es, _, _, _, _ = room
    moved = moved_train_cameras(es)
    score(room, tmp_path / "fresh", es=moved)                   # the attack bites: fresh N0 on the moved cameras is another number
    v = "frame_00004.png"
    n0 = lambda o: next(r for r in json.loads((o / "scores.json").read_text())["images"] if r["image"] == v)["methods"]["N0"]
    assert _canon_psnr(n0(tmp_path / "fresh")) != _canon_psnr(n0(serial))
    refused(room, tmp_path / "r", "scene_content", reuse_nulls=serial, es=moved)


def _canon_psnr(m):
    return json.dumps(m, sort_keys=True)


def test_fix1_reuse_refuses_other_photo_content_behind_the_same_names(room, serial, tmp_path):
    """A test photo replaced (same name, same folder layout, another --images folder): the train mean colour does not move."""
    from test_eval_holdout import Scene
    es, root, _, _, _ = room
    img = tmp_path / "images"
    shutil.copytree(root / "images", img)
    a, b = LISTS["off"]
    shutil.copyfile(img / b, img / a)
    other = Scene(es.names, list(es.w2c), es.root)
    other.image_dir = img
    refused(room, tmp_path / "p", "scene_content", reuse_nulls=serial, es=other)


def test_fix1_the_key_names_the_scene_content(serial):
    k = json.loads((serial / HO.REUSE_KEY).read_text())["scene_content"]
    assert set(k) == {"cameras_sha256", "photos_sha256", "image_size", "names_sha256"} and k["image_size"] == [48, 64]


def test_fix2_a_scores_dump_that_dies_leaves_no_key_a_later_reuse_accepts(room, serial, tmp_path, monkeypatch):
    """Run 1 leaves key A + scores A; run 2 (another N1 depth model) dies while writing scores.json. Before the fix key B sat
    beside scores A and a reuse with B's settings took A's N1 rows silently."""
    d = tmp_path / "d"
    shutil.copytree(serial, d)

    class FarDepth(PlaneDepth):
        label = "the plane 0.5 further"

        def depth(self, K_, w2c, width, height):
            return super().depth(K_, w2c, width, height) + 0.5
    real = HO._dump

    def dies(path, obj):
        if Path(path).name == "scores.json":
            raise OSError("disk full (simulated)")
        return real(path, obj)
    monkeypatch.setattr(HO, "_dump", dies)
    with pytest.raises(OSError, match="simulated"):
        score(room, d, n1_depth=FarDepth())
    monkeypatch.setattr(HO, "_dump", real)
    refused(room, tmp_path / "r", "holds no", reuse_nulls=d, n1_depth=FarDepth())    # no key: the dead run left none


def test_fix2_the_key_is_bound_to_the_scores_beside_it(room, serial, tmp_path):
    """scores.json edited after its key was written (a do-nothing row, which no tripwire reads): refused."""
    d = tmp_path / "edited"
    shutil.copytree(serial, d)
    s = json.loads((d / "scores.json").read_text())
    s["images"][0]["view"]["N0"]["raw"]["observed"]["psnr"] += 1.0          # the number views.json's N0 row is made from
    (d / "scores.json").write_text(json.dumps(s))
    refused(room, tmp_path / "r", "scores.json", reuse_nulls=d)


def test_fix2_the_key_is_written_last(room, tmp_path, monkeypatch):
    """A stale key from an earlier run in the same folder is gone before scores.json is written; the new key comes last."""
    order, real = [], HO._dump
    o = tmp_path / "o"
    monkeypatch.setattr(HO, "_dump", lambda path, obj: order.append((Path(path).name, (o / HO.REUSE_KEY).exists())) or real(path, obj))
    o.mkdir()
    (o / HO.REUSE_KEY).write_text("{}")
    score(room, o)
    assert [n for n, _ in order] == ["scores.json", "views.json", HO.REUSE_KEY + ".tmp"] and not any(k for _, k in order), order
    assert json.loads((o / HO.REUSE_KEY).read_text())["scores_sha256"] == HO.sha256_file(o / "scores.json")
    assert not (o / (HO.REUSE_KEY + ".tmp")).exists()


def _sleeper_popen(monkeypatch, fail_names):
    """Popen for worker_spawner: real child processes; the worker of `fail_names` exits 3 at once, every other one sleeps."""
    procs, real = [], subprocess.Popen

    def popen(cmd, **kw):
        names = cmd[cmd.index("--worker-methods") + 1]
        code = "import sys; sys.exit(3)" if names == fail_names else "import time; time.sleep(120)"
        p = real([sys.executable, "-I", "-c", code], **kw)
        procs.append(p)
        return p
    monkeypatch.setattr(HO.subprocess, "Popen", popen)
    return procs


@pytest.mark.parametrize("who", ["worker", "parent"])
def test_fix3_a_failure_stops_every_worker_still_running(room, tmp_path, monkeypatch, who):
    """jobs=3: groups [floor, N1x4] (parent), [N0, perfect], [N1, dim]. A failing worker, or the parent's own part failing:
    afterwards no worker process is left running (before the fix the others kept their GPU memory and wrote after the parent)."""
    procs = _sleeper_popen(monkeypatch, "N0,perfect" if who == "worker" else "none")
    if who == "parent":
        from afterframe.eval import run_scene as R

        def boom(*a, **k):
            raise RuntimeError("parent part failed (simulated)")
        monkeypatch.setattr(R, "score_own_core", boom)
    out = tmp_path / "j"
    out.mkdir()
    try:
        with pytest.raises(RuntimeError, match="failed"):
            score(room, out, jobs=3, spawn=HO.worker_spawner(["score", "--jobs", "3"], out))
        assert len(procs) == 2
        assert [p.poll() is not None for p in procs] == [True, True], "a worker outlived the parent's failure"
        assert not list(out.glob(".worker_*.pkl")) and not (out / "scores.json").exists()
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
                p.wait()


DRIVER = r"""
import sys
from pathlib import Path
code, room, out, nudge_every = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4])
sys.path[:0] = [str(code), str(code / "tests")]
from afterframe.eval import holdout as HO
import test_eval_holdout as T
assert Path(HO.__file__).resolve().is_relative_to(code.resolve()), HO.__file__
HO.evaluator_commit = lambda: {"commit": "0" * 40, "dirty": False}
files = sorted(T.CENTRES)
es = T.Scene(files, [T.w2c_at(*T.CENTRES[f]) for f in files], room)
c = [T.CENTRES[f] for f in T.LISTS["train"]]
HO.score_fold(es, "leaveX", T.LISTS, {"perfect": T.PlaneModel(c), "dim": T.PlaneModel(c, gain=0.8)}, room / "masks", out,
              nudge_every=nudge_every, n1_depth=T.PlaneDepth(), device="cpu", blocks={v: "s0_b000" for v in HO.test_views(T.LISTS)},
              block_s=3.0)
"""


@pytest.fixture(scope="module")
def base_code(tmp_path_factory):
    """afterframe/ + tests/test_eval_holdout.py of the BASE commit, exported from git: never HEAD (HEAD is the code under test)."""
    d = tmp_path_factory.mktemp("base")
    tar = subprocess.run(["git", "-C", str(REPO), "archive", BASE_COMMIT, "afterframe", "tests/test_eval_holdout.py"], capture_output=True,
                         check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(d)], input=tar, check=True)
    assert (d / "afterframe/eval/holdout.py").read_bytes() != (REPO / "afterframe/eval/holdout.py").read_bytes(), "reference = code under test"
    return d


def _comparable(out):
    """views.json + scores.json as text with key order, the wall-clock fields (seconds, seconds_per_view, peak_vram_gib) left out."""
    docs = []
    for f in ("views.json", "scores.json"):
        d = json.loads((out / f).read_text())
        for k in ("seconds", "seconds_per_view", "peak_vram_gib"):
            d["meta"].pop(k, None)
        docs.append(json.dumps(d))
    return docs


@pytest.mark.parametrize("nudge_every", [0, 2])
def test_fix4_flags_off_equals_the_base_commit(room, base_code, tmp_path, nudge_every):
    """Flags off: views.json and scores.json of THIS code equal those of ff58e0b's code, run now on the same room (pinned, not
    new against new); the only new file is the reuse key."""
    _, root, _, _, _ = room
    env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
    for code, o in ((base_code, "base"), (REPO, "new")):
        p = subprocess.run([sys.executable, "-I", "-c", DRIVER, str(code), str(root), str(tmp_path / o), str(nudge_every)],
                           capture_output=True, text=True, env=env)
        assert p.returncode == 0, p.stderr[-3000:]
    assert _comparable(tmp_path / "base") == _comparable(tmp_path / "new")
    assert sorted(p.name for p in (tmp_path / "new").iterdir()) == sorted([p.name for p in (tmp_path / "base").iterdir()] + [HO.REUSE_KEY])
    assert ("nudge_control" in json.loads((tmp_path / "new" / "scores.json").read_text())) == (nudge_every > 0)


# ------------------------------------------------------------------------------------------------ review 2's fixes (FAST.review2.md)
def nulls_of(out):
    """view -> null arm -> its scores.json records (methods + view parts) as text."""
    s = json.loads((Path(out) / "scores.json").read_text())
    return {r["image"]: {m: json.dumps([r[p][m] for p in ("methods", "view")], sort_keys=True) for m in HO.NULL_NAMES if m in r["methods"]}
            for r in s["images"]}


def test_review2_fix2_another_build_of_the_render_path_is_refused(room, serial, tmp_path, monkeypatch):
    """Review 2 attack A6: another torch build (grid_sample one float step off; N1 / N1x4 warp through it) that reports another
    version, as a real other build does. Before the fix nothing in the key named the build: the reuse was ACCEPTED and carried
    the old build's nulls while a fresh score under the new build differs."""
    import torch
    real = torch.nn.functional.grid_sample

    def other_build(inp, grid, *a, **k):
        out = real(inp, grid, *a, **k)
        return out * (1 + 1e-3) if out.dtype.is_floating_point and k.get("mode", "bilinear") == "bilinear" else out
    monkeypatch.setattr(torch.nn.functional, "grid_sample", other_build)
    monkeypatch.setattr(torch, "__version__", str(torch.__version__) + "+another.build")
    score(room, tmp_path / "fresh")
    fresh, old = nulls_of(tmp_path / "fresh"), nulls_of(serial)
    assert any(fresh[v][m] != old[v][m] for v in fresh for m in fresh[v]), "the simulated build did not move a null (attack did not bite)"
    refused(room, tmp_path / "r", "environment", reuse_nulls=serial)


def _changed_dist(name, field):
    def change(monkeypatch):
        real = HO.dist_info
        monkeypatch.setattr(HO, "dist_info", lambda n: dict(real(n) or {}, **{field: "another"}) if n == name else real(n))
    return change


ENV_CHANGES = {
    "torch_version": lambda mp: mp.setattr(__import__("torch"), "__version__", "9.9.9+other"),
    "cudnn_version": lambda mp: mp.setattr(__import__("torch").backends.cudnn, "version", lambda: 1),
    "cuda_version": lambda mp: mp.setattr(__import__("torch").version, "cuda", "99.9"),
    "numpy_version": lambda mp: mp.setattr(np, "__version__", "0.0.1"),
    "gpu_name": lambda mp: mp.setattr(HO, "gpu_name", lambda dev: "another GPU"),
    "gsplat_binary": lambda mp: mp.setattr(HO, "gsplat_binary", lambda device_type: {"file": "gsplat_cuda.so", "sha256": "f" * 64}),
    "gsplat_version": _changed_dist("gsplat", "version"),
    "lpips_version": _changed_dist("lpips", "version"),
    "torchmetrics_version": _changed_dist("torchmetrics", "version"),
    "cudnn_benchmark": lambda mp: mp.setattr(__import__("torch").backends.cudnn, "benchmark", not __import__("torch").backends.cudnn.benchmark),
    "tf32_override_env": lambda mp: mp.setenv("NVIDIA_TF32_OVERRIDE", "0"),
    "driver_line": lambda mp: mp.setattr(HO, "_driver", lambda dev: "NVRM version: another driver"),
    "torch_threads": lambda mp: mp.setattr(__import__("torch"), "get_num_threads", lambda n=__import__("torch").get_num_threads(): n + 1),
    "torch_files": _changed_dist("torch", "record_sha256"),           # a rebuild behind the same version string
}


@pytest.mark.parametrize("what", sorted(ENV_CHANGES))
def test_review2_fix2_any_change_of_the_environment_is_refused(room, serial, tmp_path, monkeypatch, what):
    ENV_CHANGES[what](monkeypatch)
    refused(room, tmp_path / "r", "environment", reuse_nulls=serial)


def test_review2_fix2_the_key_names_the_environment(serial):
    env = json.loads((serial / HO.REUSE_KEY).read_text())["environment"]
    assert {"python", "torch", "torch_git", "cuda", "cudnn", "gpu", "driver", "dists", "nvidia", "gsplat_binary", "torch_flags",
            "env_vars"} <= set(env), sorted(env)
    assert {"torch", "numpy", "lpips", "torchmetrics", "gsplat"} <= set(env["dists"])
    assert env["dists"]["torch"]["version"] and len(env["dists"]["torch"]["record_sha256"]) == 64
    assert env["gpu"] is None and env["gsplat_binary"] is None          # device cpu: no GPU, gsplat's CUDA binary is not loaded


def test_premerge_thread_count_is_in_the_key_and_equal_counts_reuse(room, serial, tmp_path, monkeypatch):
    import torch
    key = json.loads((serial / HO.REUSE_KEY).read_text())["environment"]
    assert key["torch_threads"] == torch.get_num_threads()
    score(room, tmp_path / "same", reuse_nulls=serial)                    # equal count: reused, not refused
    ENV_CHANGES["torch_threads"](monkeypatch)
    refused(room, tmp_path / "other", "torch_threads", reuse_nulls=serial)


def test_premerge_run_environment_passes_the_device_type_to_gsplat_binary(monkeypatch):
    """The binary hashed is the one of the device the nulls run on: the call site hands gsplat_binary dev.type (a cpu key holds None)."""
    import types
    seen = []
    monkeypatch.setattr(HO, "gsplat_binary", lambda t: seen.append(t) or {"file": "x.so", "sha256": t})
    monkeypatch.setattr(HO, "gpu_name", lambda dev: "gpu")
    monkeypatch.setattr(HO, "_driver", lambda dev: "drv")
    env = HO.run_environment(types.SimpleNamespace(type="cuda", index=0))
    assert seen == ["cuda"] and env["gsplat_binary"]["sha256"] == "cuda"


def test_premerge_driver_line_is_read_on_cuda(monkeypatch):
    import types
    real = Path.read_text
    monkeypatch.setattr(Path, "read_text", lambda self, *a, **k: "NVRM version: 999.1\nsecond" if str(self) == "/proc/driver/nvidia/version" else real(self, *a, **k))
    assert HO._driver(types.SimpleNamespace(type="cuda")) == "NVRM version: 999.1"
    assert HO._driver(types.SimpleNamespace(type="cpu")) is None


def test_premerge_env_vars_and_nvidia_packages_are_in_the_key(monkeypatch):
    import importlib.metadata as im, types
    dev = types.SimpleNamespace(type="cpu")
    monkeypatch.delenv("CUBLAS_WORKSPACE_CONFIG", raising=False)
    base = HO.run_environment(dev)
    monkeypatch.setenv("CUBLAS_WORKSPACE_CONFIG", ":4096:8")
    assert HO.run_environment(dev)["env_vars"]["CUBLAS_WORKSPACE_CONFIG"] == ":4096:8" != base["env_vars"]["CUBLAS_WORKSPACE_CONFIG"]
    fake = types.SimpleNamespace(metadata={"Name": "nvidia-fake-cu99"}, version="1.2.3")
    real = im.distributions
    monkeypatch.setattr(im, "distributions", lambda *a, **k: list(real(*a, **k)) + [fake])
    assert HO.run_environment(dev)["nvidia"].get("nvidia-fake-cu99") == "1.2.3" and "nvidia-fake-cu99" not in base["nvidia"]


def test_review2_fix2_gsplat_binary_hashes_the_loaded_file(tmp_path, monkeypatch):
    """On cuda the key holds the sha256 of the binary gsplat's backend actually loaded (its _C.__file__), not of a path guessed."""
    import types
    so = tmp_path / "gsplat_cuda.so"
    so.write_bytes(b"build 1")
    monkeypatch.setitem(sys.modules, "gsplat.cuda._backend", types.SimpleNamespace(_C=types.SimpleNamespace(__file__=str(so))))
    a = HO.gsplat_binary("cuda")
    assert a == {"file": "gsplat_cuda.so", "sha256": HO.sha256_file(so)}
    so.write_bytes(b"build 2")
    assert HO.gsplat_binary("cuda")["sha256"] != a["sha256"]
    monkeypatch.setitem(sys.modules, "gsplat.cuda._backend", types.SimpleNamespace(_C=None))
    assert "error" in HO.gsplat_binary("cuda")                         # no binary loaded: named, so it can never equal a real one
    assert HO.gsplat_binary("cpu") is None


# review 2 fix 3: the remaining cases of the reuse key, each with a fresh score showing the difference reaches the nulls
def scene_with(es, K=None, cams=None):
    """The same scene folder, names and photos with other intrinsics (name -> K) or other camera centres (name -> (x, y, z))."""
    from test_eval_holdout import Scene, w2c_at
    s = Scene(es.names, [w2c_at(*(cams or {}).get(f, CENTRES[f])) for f in es.names], es.root)
    s.K = s.K.copy()
    for f, k in (K or {}).items():
        s.K[s.index(f)] = k
    return s


def _nulls_moved(room, serial, out, **kw):
    score(room, out, **kw)
    fresh, old = nulls_of(out), nulls_of(serial)
    return sorted({m for v in fresh for m in fresh[v] if fresh[v][m] != old[v][m]})


def _other_K(es, f, s=1.001):
    k = np.array(es.K[es.index(f)], dtype=np.float64)
    k[0, 0] *= s
    return k


@pytest.mark.parametrize("which", ["every camera", "one test camera"])
def test_review2_fix3_changed_intrinsics_are_refused(room, serial, tmp_path, which):
    """K 0.1 % longer in focal length (the size of X19's own camera defect), on every camera or on the gap view frame_00004 only."""
    es = room[0]
    names = es.names if which == "every camera" else ["frame_00004.png"]
    other = scene_with(es, K={f: _other_K(es, f) for f in names})
    assert _nulls_moved(room, serial, tmp_path / "fresh", es=other), "the other K did not move a null (attack did not bite)"
    refused(room, tmp_path / "r", "differs from this score in ['scene_content']", reuse_nulls=serial, es=other)


def test_review2_fix3_a_moved_test_camera_is_refused(room, serial, tmp_path):
    """One TEST camera (the gap view frame_00004) moved 5 cm sideways; train cameras, photos, masks and lists unchanged."""
    es = room[0]
    x, y, z = CENTRES["frame_00004.png"]
    other = scene_with(es, cams={"frame_00004.png": (x + 0.05, y, z)})
    assert _nulls_moved(room, serial, tmp_path / "fresh", es=other), "the moved test camera did not move a null"
    refused(room, tmp_path / "r", "differs from this score in ['scene_content']", reuse_nulls=serial, es=other)


BAD_EVALUATORS = {"dirty": dict(CLEAN, dirty=True), "dirty unknown": dict(CLEAN, dirty=None),
                  "commit unknown": {"commit": "unknown", "dirty": False}, "no commit": {"commit": None, "dirty": False}}


@pytest.mark.parametrize("bad", sorted(BAD_EVALUATORS))
def test_review2_fix3_a_dirty_or_unknown_evaluator_on_either_side_is_refused(room, serial, tmp_path, monkeypatch, bad):
    """This run bad, the earlier run bad, and BOTH bad with the same stamp: then every key field is equal and only the gate can
    refuse (review 2: the dirty_ok mutant was not caught by any test of that shape)."""
    ev = BAD_EVALUATORS[bad]
    monkeypatch.setattr(HO, "evaluator_commit", lambda: dict(ev))
    refused(room, tmp_path / "this", "this run's evaluator", reuse_nulls=serial)
    score(room, tmp_path / "earlier_bad")                                # an earlier score written under the bad stamp
    assert json.loads((tmp_path / "earlier_bad" / HO.REUSE_KEY).read_text())["evaluator"] == ev
    refused(room, tmp_path / "both", "earlier run's evaluator", reuse_nulls=tmp_path / "earlier_bad")
    assert "not pinned by a commit" in _why(room, tmp_path / "both2", reuse_nulls=tmp_path / "earlier_bad")
    monkeypatch.setattr(HO, "evaluator_commit", lambda: dict(CLEAN))
    refused(room, tmp_path / "earlier", "earlier run's evaluator", reuse_nulls=tmp_path / "earlier_bad")


def _why(room, out, **kw):
    with pytest.raises(HO.ReuseRefused) as e:
        score(room, out, **kw)
    return e.value.why
