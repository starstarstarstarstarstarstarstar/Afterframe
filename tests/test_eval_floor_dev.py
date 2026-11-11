"""Known answers for afterframe/eval/floor_dev.py and tools/a1_floor.sh (CPU only; made-up scene and tree)."""
import hashlib
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from afterframe.eval import align, dev_table as DT, floor_dev as F, run_dev as D
from afterframe.eval.nulls import FloorNull

REPO = Path(__file__).resolve().parents[1]
PY = REPO / ".venv/bin/python"
W, H = 64, 48
NAME, ARM = "garden", "off_path"           # a real DEV name (the registry answers); the scene itself is made up
TRAIN, TEST = ["t0.png", "t1.png"], ["t2.png", "t3.png"]


def make_scene(n=4):
    names = [f"t{i}.png" for i in range(n)]
    K, w2c = [], []
    for i in range(n):
        K.append(np.array([[55.0 + 6 * i, 0, W / 2], [0, 55.0 + 6 * i, H / 2], [0, 0, 1]]))
        c2w = np.eye(4)
        c2w[:3, 3] = [0.5 * i - 0.7, 0.2 * i, 0]
        w2c.append(np.linalg.inv(c2w))
    return SimpleNamespace(names=names, K=np.stack(K), w2c=np.stack(w2c), width=W, height=H, index=names.index,
                           image_dir=Path("/nonexistent")), names


def photo(n):
    g = torch.Generator().manual_seed(int(n[1]))
    return (torch.rand(H, W, 3, generator=g) * 0.6 + 0.2).float()


def world(tmp_path, monkeypatch, n_masks=2):
    """Mask folder `<root>/garden/sector` (the arm_dirs layout) for the two made-up test photos."""
    from afterframe.ingest import registry
    monkeypatch.setattr(registry, "scene_dir", lambda n, d=None: (tmp_path / "scene", "images"))
    d = tmp_path / "refgeom" / NAME / "sector"
    d.mkdir(parents=True)
    (d / "train.txt").write_text("\n".join(TRAIN) + "\n")
    (d / "test.txt").write_text("\n".join(TEST) + "\n")
    (d / "summary.json").write_text(json.dumps({"depth_source": "made-up"}))
    for m in TEST[:n_masks]:
        nov = np.linspace(0, 40, H * W, dtype=np.float32).reshape(H, W)
        np.savez(d / f"{Path(m).stem}.npz", observed=np.ones((H, W), bool), novelty_deg=nov, unknown=np.zeros((H, W), bool))
    sc, _ = make_scene()
    hooks = dict(loader=lambda p, images=None: sc, arms_fn=lambda n: {"on_path": (TRAIN, TEST), "off_path": (TRAIN, TEST), "info": {}},
                 load_photo=photo, refgeom_root=str(tmp_path / "refgeom"))
    return hooks


def sfm_record(tmp_path, registered, seed=0):
    from afterframe.poses import sfm_dev
    p = tmp_path / sfm_dev.own_dir(NAME, ARM, seed, root="sfm") / "sfm.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"images_registered": registered, "images_given": 2}))
    return str(tmp_path / "sfm")


def log(tmp_path, job, text):
    p = tmp_path / "logs" / f"{job}.log"
    p.parent.mkdir(exist_ok=True)
    p.write_text(text)
    return str(p)


FAIL = f"FAILED {NAME} {ARM} 0: training\n"


def run(tmp_path, hooks, **kw):
    return F.floor_scores(NAME, ARM, 0, tmp_path / "out", **{**hooks, **kw})


# ---------------------------------------------------------------------------------------------------- K1
def test_k1_the_floor_does_not_depend_on_the_cameras(tmp_path, monkeypatch):
    hooks = world(tmp_path, monkeypatch)
    sc, _ = make_scene()
    geo = D.load_masks(tmp_path / "refgeom" / NAME / "sector", TEST, (H, W))
    mean = [0.4, 0.5, 0.3]
    floor = FloorNull(TRAIN, np.linalg.inv(sc.w2c[:2]), mean, "cpu")
    ident = align.Sim3(1.0, np.eye(3), np.zeros(3))
    c, sn = np.cos(0.5), np.sin(0.5)
    odd = align.Sim3(2.5, np.array([[c, -sn, 0], [sn, c, 0], [0, 0, 1.0]]), np.array([3.0, -1, 2]))
    with F._no_cuda(True):
        base = D.score_arm(TEST, sc, geo, photo, {"floor": floor}, ident, mean, torch.device("cpu"), None, 0, [], None)
        shifted = D.score_arm(TEST, sc, geo, photo, {"floor": floor}, ident, mean, torch.device("cpu"), None, 1, [], None)
        moved = D.score_arm(TEST, sc, geo, photo, {"floor": floor}, odd, mean, torch.device("cpu"), None, 0, [], None)
    n = 0
    for other in (shifted, moved):
        for a, b in zip(base, other):
            for v in ("raw", "colour", "refined"):
                for band, x in a["methods"]["floor"][v].items():
                    for k in ("psnr", "ssim", "lpips"):
                        assert abs(x[k] - b["methods"]["floor"][v][band][k]) < 1e-6, (v, band, k)
                        n += 1
    assert n > 50


# ---------------------------------------------------------------------------------------------------- E1 / E2 and the schema
def test_e1_writes_a_failed_arm_that_dev_table_reads(tmp_path, monkeypatch):
    hooks = world(tmp_path, monkeypatch)
    d = run(tmp_path, hooks, sfm_root=sfm_record(tmp_path, 2))
    m = d["meta"]
    assert m["a1_failed"] is True and m["registered"] == 2 and m["floor_evidence"][0]["kind"] == "E1"
    assert set(d["images"][0]["methods"]) >= {"floor", "a1"} and "N0" not in d["images"][0]["methods"]
    for r in d["images"]:
        for v in ("raw", "colour", "refined"):
            assert r["methods"]["a1"][v] == r["methods"]["floor"][v]            # the same object, scored once as each
    s = DT.summarise_arm(d, "x")
    assert s["a1_failed"] is True and DT._best_null(s, DT.PRIMARY)[0] == "floor"


def test_e2_needs_two_different_logs(tmp_path, monkeypatch):
    hooks = world(tmp_path, monkeypatch)
    a, b = log(tmp_path, "j1", "x\n" + FAIL), log(tmp_path, "j2", FAIL)
    with pytest.raises(F.Refused):
        run(tmp_path, hooks, job_logs=[a])
    with pytest.raises(F.Refused):
        run(tmp_path, hooks, job_logs=[a, a])                                   # one job twice is one failure
    other = log(tmp_path, "j3", f"FAILED {NAME} on_path 0: training\n")       # another arm's failure is not ours
    with pytest.raises(F.Refused):
        run(tmp_path, hooks, job_logs=[a, other])
    d = run(tmp_path, hooks, job_logs=[a, b])
    assert d["meta"]["floor_evidence"][0]["kind"] == "E2" and len(d["meta"]["floor_evidence"][0]["logs"]) == 2
    assert d["meta"]["registered"] is None and d["meta"]["a1_failed"]


# ---------------------------------------------------------------------------------------------------- K4
def test_k4_non_dev_is_refused_before_any_scene_file(tmp_path):
    def boom(*a, **k):
        raise AssertionError("a scene file was reached")
    for name in ("car", "delivery_area", "kicker", "Church"):
        with pytest.raises(SystemExit) as e:
            F.floor_scores(name, ARM, 0, tmp_path, loader=boom, arms_fn=boom, load_photo=boom)
        assert e.value.code == 2
    r = subprocess.run([str(PY), "-m", "afterframe.eval.floor_dev", "--name", "car", "--arm", ARM, "--seed", "0", "--out", str(tmp_path / "o")],
                       cwd=REPO, capture_output=True, text=True, env=dict(os.environ, CUDA_VISIBLE_DEVICES=""))
    assert r.returncode == 2 and not (tmp_path / "o").exists()


def test_k4_no_evidence_and_a_flag_is_not_evidence(tmp_path, monkeypatch):
    hooks = world(tmp_path, monkeypatch)
    with pytest.raises(F.Refused, match="no accepted evidence"):
        run(tmp_path, hooks, sfm_root=str(tmp_path / "sfm"))
    with pytest.raises(F.Refused, match="no accepted evidence"):
        run(tmp_path, hooks, sfm_root=sfm_record(tmp_path, 3))                 # 3 registered = A1 did not fail
    assert not (tmp_path / "out" / "scores.json").exists()


def test_k4_a_real_score_is_never_overwritten(tmp_path, monkeypatch):
    hooks = world(tmp_path, monkeypatch)
    sp = tmp_path / "out" / "scores.json"
    sp.parent.mkdir()
    sp.write_text(json.dumps({"meta": {"a1_failed": False}, "images": []}))
    h = hashlib.sha256(sp.read_bytes()).hexdigest()
    with pytest.raises(F.Refused, match="real score"):
        run(tmp_path, hooks, sfm_root=sfm_record(tmp_path, 1))
    assert hashlib.sha256(sp.read_bytes()).hexdigest() == h
    sp.write_text("not json")                                                   # unreadable: not ours to overwrite either
    with pytest.raises(F.Refused, match="real score"):
        run(tmp_path, hooks, sfm_root=str(tmp_path / "sfm"))


def test_k4_masks_absent(tmp_path, monkeypatch):
    hooks = world(tmp_path, monkeypatch, n_masks=1)                             # the second test photo has no mask file
    with pytest.raises(F.Refused, match="masks are absent"):
        run(tmp_path, hooks, sfm_root=sfm_record(tmp_path, 0))


def test_a_floor_may_be_rewritten_by_a_floor(tmp_path, monkeypatch):
    hooks = world(tmp_path, monkeypatch)
    sfm = sfm_record(tmp_path, 2)
    run(tmp_path, hooks, sfm_root=sfm)
    assert run(tmp_path, hooks, sfm_root=sfm)["meta"]["a1_failed"]


# ---------------------------------------------------------------------------------------------------- the shell tool and K3 (cheap half)
def _tree(tmp_path, job="JOBX", chain_line=True):
    t = tmp_path / "tree"
    (t / "runs/a1").mkdir(parents=True)
    (t / "runs/queue/logs").mkdir(parents=True)
    (t / "runs/a1/manifest.tsv").write_text(f"{NAME}\t{ARM}\t0\truns/a1/{NAME}/sector/seed0\t{job}\t0\n"
                                            f"bicycle\ton_path\t0\truns/a1/bicycle/every8/seed0\tJOBY\t0\n")
    (t / f"runs/queue/logs/{job}.log").write_text(
        f"FAILED {NAME} {ARM} 0: only 2 photos registered (< 3): A1 fails this scene; the scorer needs a model\n" if chain_line else "x\n")
    (t / "runs/queue/logs/JOBY.log").write_text("A1DEV DONE bicycle on_path 0\n")
    return t


def _sh(t, *args):
    env = dict(os.environ, A1FLOOR_REPO=str(t), A1FLOOR_PY=str(PY), A1FLOOR_PYPATH=str(REPO), CUDA_VISIBLE_DEVICES="")
    return subprocess.run(["bash", str(REPO / "tools/a1_floor.sh"), *args], capture_output=True, text=True, env=env)


def test_list_prints_only_exit_4_rows_and_never_runs(tmp_path):
    t = _tree(tmp_path)
    r = _sh(t, "--list")
    assert r.returncode == 0 and r.stdout.splitlines() == [f"tools/a1_floor.sh {NAME} {ARM} 0"], r.stdout
    assert not (t / "runs/a1" / NAME).exists()
    t2 = _tree(tmp_path / "b", chain_line=False)
    assert _sh(t2, "--list").stdout == ""


def test_shell_refuses_without_evidence_and_for_non_dev(tmp_path):
    t = _tree(tmp_path)
    r = _sh(t, NAME, ARM, "0")                       # a manifest row and a log, but no own-camera record and no two logs
    assert r.returncode == 3 and r.stdout.startswith("REFUSED") and "no accepted evidence" in r.stdout, (r.stdout, r.stderr)
    assert not (t / f"runs/a1/{NAME}/sector/seed0/scores.json").exists()
    assert _sh(t, "car", ARM, "0").returncode == 3    # no manifest row: refused before anything runs
