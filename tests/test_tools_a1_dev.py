import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
PY = REPO / ".venv/bin/python"


def _tree(tmp_path):
    (tmp_path / "afterframe/eval").mkdir(parents=True)
    (tmp_path / "afterframe/eval/run_dev.py").write_text("")
    return tmp_path


def _chain(tmp_path, name, arm="on_path", seed="0"):
    env = dict(os.environ, A1DEV_REPO=str(tmp_path), A1DEV_PY=str(PY), A1DEV_PYPATH=str(REPO), A1DEV_DRY="1")
    return subprocess.run(["bash", str(REPO / "tools/a1_dev_chain.sh"), name, arm, seed], capture_output=True, text=True, env=env)


def _check(r, needle):
    assert r.returncode == 3, (r.stdout, r.stderr)
    lines = [x for x in r.stdout.splitlines() if x]
    assert len(lines) == 1 and lines[0].startswith("REFUSED") and needle in lines[0], lines


def test_refuses_non_dev(tmp_path):
    _check(_chain(_tree(tmp_path), "car"), "not a usable DEV scene")


def test_refuses_without_run_dev(tmp_path):
    _check(_chain(tmp_path, "garden"), "run_dev.py is absent")


def test_refuses_without_cameras(tmp_path):
    _check(_chain(_tree(tmp_path), "garden"), "own cameras absent")


def _with_cams(t):
    d = t / "runs/sfm/garden/every8"
    d.mkdir(parents=True)
    (d / "sfm.json").write_text("{}")
    return t


def test_refuses_without_list(tmp_path):
    _check(_chain(_with_cams(_tree(tmp_path)), "garden"), "training list absent")


def _with_list(t):
    d = t / "runs/dev/garden/lists"
    d.mkdir(parents=True)
    (d / "every8_train.txt").write_text("x.JPG\n")
    return t


def test_refuses_without_masks(tmp_path):
    _check(_chain(_with_list(_with_cams(_tree(tmp_path))), "garden"), "mask folder absent")


def test_refuses_without_test_txt(tmp_path):
    t = _with_list(_with_cams(_tree(tmp_path)))
    (t / "runs/refgeom/garden/every8").mkdir(parents=True)
    _check(_chain(t, "garden"), "test.txt")


def test_refuses_without_oracle(tmp_path):
    t = _with_list(_with_cams(_tree(tmp_path)))
    m = t / "runs/refgeom/garden/every8"
    m.mkdir(parents=True)
    (m / "test.txt").write_text("")
    _check(_chain(t, "garden"), "all-images model absent")


def test_refuses_wrong_list(tmp_path):
    t = _with_list(_with_cams(_tree(tmp_path)))
    m = t / "runs/refgeom/garden/every8"
    m.mkdir(parents=True)
    (m / "test.txt").write_text("")
    o = t / "runs/dev/garden/ref_oracle_s0"
    o.mkdir(parents=True)
    (o / "ckpt.pt").write_text("")
    if not (REPO / "data/mipnerf360/garden").exists():
        pytest.skip("no garden data")
    _check(_chain(t, "garden"), "differs from scene_splits")


def test_submit_refuses_duplicate(tmp_path):
    t = tmp_path
    (t / "runs/a1").mkdir(parents=True)
    (t / "runs/queue/failed").mkdir(parents=True)
    (t / "runs/a1/manifest.tsv").write_text("garden\ton_path\t0\truns/a1/garden/every8/seed0\tJOB1\tnow\n")
    fake = t / "fakeq.sh"
    fake.write_text("#!/bin/bash\necho NEWJOB\n")
    fake.chmod(0o755)
    env = dict(os.environ, A1DEV_REPO=str(t), A1DEV_PY=str(PY), A1DEV_PYPATH=str(REPO), A1DEV_GPUQ=str(fake))
    run = lambda *a: subprocess.run(["bash", str(REPO / "tools/a1_dev_submit.sh"), *a], capture_output=True, text=True, env=env)
    r = run("garden", "on_path", "0")
    assert r.returncode == 3 and "already in" in r.stdout
    r = run("garden", "off_path", "0")                      # a different arm is fine
    assert r.returncode == 0 and "NEWJOB" in r.stdout
    (t / "runs/queue/failed/JOB1.json").write_text("{}")   # a failed job may be re-submitted
    assert run("garden", "on_path", "0").returncode == 0
    assert run("car", "on_path", "0").returncode == 3
    assert run("garden", "on_path", "5", "high").returncode == 3
