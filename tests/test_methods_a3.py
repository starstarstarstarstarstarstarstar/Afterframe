"""A3: the chain's refusals and its command order (dry run), the input guard. No GPU, no DA3 package."""
import json
import os
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
CHAIN = REPO / "tools" / "a3_chain.sh"


def chain(tmp_path, split="sector", gate=None, dry=True):
    root = tmp_path / "a3"
    root.mkdir(exist_ok=True)
    if gate is not None:
        (root / "b1_full.json").write_text(json.dumps({"gate": gate}))
    env = dict(os.environ, A3_ROOT=str(root), A3_DRY="1" if dry else "0")
    return subprocess.run(["bash", str(CHAIN), split], cwd=REPO, env=env, capture_output=True, text=True)


def test_chain_refuses_without_the_full_set_gate(tmp_path):
    r = chain(tmp_path)
    assert r.returncode == 3 and "absent" in r.stderr


def test_chain_refuses_when_the_gate_failed(tmp_path):
    r = chain(tmp_path, gate="FAIL")
    assert r.returncode == 3 and "not PASS" in r.stderr
    assert "DRY" not in r.stdout                      # nothing was queued to run


def test_chain_refuses_a_bad_split(tmp_path):
    assert chain(tmp_path, split="nope", gate="PASS").returncode == 2


@pytest.mark.parametrize("split", ["sector", "every8"])
def test_chain_dry_run_order_and_last_line(tmp_path, split):
    r = chain(tmp_path, split=split, gate="PASS")
    assert r.returncode == 0, r.stderr
    lines = [l for l in r.stdout.splitlines() if l.startswith("DRY")]
    kinds = [next(k for k in ("methods.a3 cameras", "methods.a3 b1", "recon.train_gsplat", "eval.run_scene") if k in l) for l in lines]
    assert kinds == ["methods.a3 cameras", "methods.a3 b1", "recon.train_gsplat", "eval.run_scene"]
    assert "--steps 30000" in lines[2] and f"--train-list runs/dev/garden/lists/{split}_train.txt" in lines[2]
    # the scoring command is step 14's, only folders changed
    assert "--cameras own --scene garden --images images_4" in lines[3] and f"--split {split}" in lines[3] and "--a1-run" in lines[3]
    assert r.stdout.strip().splitlines()[-1] == f"A3 DONE {split}"


def test_input_dir_guard_is_a1s(tmp_path):
    from afterframe.methods import a1
    d = tmp_path / "in"
    d.mkdir()
    (d / "a.JPG").write_bytes(b"x")
    (d / "sparse.txt").write_text("a test file must not reach the adapter")
    with pytest.raises(ValueError):
        a1.check_input_dir(d)


def test_subset_is_24_photos_ending_on_the_last():
    from afterframe.methods import a3
    names = [f"{i:03d}.JPG" for i in range(161)]
    s = a3._subset(names)
    assert len(s) == 24 and s[0] == names[0] and s[-1] == names[-1] and s[1] == names[7]
