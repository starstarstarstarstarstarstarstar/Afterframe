"""tools/cand_scene.sh: the three entrants on any DEV scene. K1 recipe == the garden chains' dry runs, K2 inputs named, K3 VAL refused,
K4 variant / arm words refused, K5 A1 absent -> exit 3 and nothing written, K6 `pick` on made-up ready tables. No GPU, no scene data."""
import os
import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SH = REPO / "tools/cand_scene.sh"
ENV0 = dict(os.environ, CUDA_VISIBLE_DEVICES="")


def sh(args, env=None, script=SH):
    e = dict(ENV0)
    e.update(env or {})
    return subprocess.run(["bash", str(script), *args], capture_output=True, text=True, env=e, cwd=REPO)


def test_k3_val_scene_refused_with_registry_line():
    r = sh(["a2", "car", "on_path"])
    assert r.returncode == 2
    assert "not a usable DEV scene" in r.stdout and "'set': 'VAL'" in r.stdout


def test_k3_unknown_scene_refused():
    r = sh(["a5", "no_such_scene_xyz", "off_path"])
    assert r.returncode == 2 and "REFUSED" in r.stdout


@pytest.mark.parametrize("args", [["a2_mcmc", "courtyard", "on_path"], ["a2_full", "garden", "on_path"], ["a1", "garden", "on_path"],
                                  ["a5", "courtyard", "on_path", "full"], ["a2", "courtyard", "sideways"], ["a3", "courtyard"],
                                  ["a5", "garden", "every8"]])
def test_k4_variant_and_arm_words_refused(args):
    r = sh(args)
    assert r.returncode == 2 and r.stdout.startswith("REFUSED"), (r.stdout, r.stderr)


def test_k5_a1_absent_exit3_nothing_written(tmp_path):
    empty, out = tmp_path / "a1", tmp_path / "out"
    empty.mkdir()
    for cand in ("a2", "a3", "a5"):
        r = sh([cand, "garden", "on_path"], {"CAND_A1_ROOT": str(empty), "CAND_OUT": str(out)})
        assert r.returncode == 3 and "waiting for A1" in r.stdout, (cand, r.stdout, r.stderr)
    assert not out.exists() and list(empty.iterdir()) == []


# ---- K6: the pick rule on made-up tables
HEAD = "name\tkind\tarm\ttrain\ttest\tsize\tintrinsics\tmasks\tdepth_source\town_cameras\toracle_model\n"


def row(name, arm, masks, cams="every8,sector", kind="one-pass"):
    return f"{name}\t{kind}\t{arm}\t10\t2\t1x1\t1\t{masks}\toracle\t{cams}\tyes\n"


def pick(tmp_path, rows, order):
    t = tmp_path / "ready.tsv"
    t.write_text(HEAD + "".join(rows))
    return sh(["pick"], {"CAND_READY_TABLE": str(t), "CAND_ORDER": order})


def test_k6_first_scene_ready(tmp_path):
    r = pick(tmp_path, [row("garden", "on_path", "5/5"), row("garden", "off_path", "5/5"), row("aa", "on_path", "5/5"), row("aa", "off_path", "5/5"),
                        row("bb", "on_path", "5/5"), row("bb", "off_path", "5/5")], "garden aa bb")
    assert r.returncode == 0 and r.stdout.strip().endswith("PICKED aa")
    assert "garden: skipped" in r.stdout and "bb" not in r.stdout


def test_k6_first_scene_missing_one_arms_masks(tmp_path):
    r = pick(tmp_path, [row("aa", "on_path", "5/5"), row("aa", "off_path", "3/5"), row("bb", "on_path", "5/5"), row("bb", "off_path", "5/5")],
             "aa bb")
    assert r.returncode == 0 and r.stdout.strip().endswith("PICKED bb")
    assert "aa: skipped - off_path: masks not complete (3/5)" in r.stdout


def test_k6_missing_own_cameras_and_none_ready(tmp_path):
    r = pick(tmp_path, [row("aa", "on_path", "5/5", cams="every8"), row("aa", "off_path", "5/5", cams="every8"),
                        row("bb", "on_path", "none (0/5 files)"), row("bb", "off_path", "none (0/5 files)")], "garden aa bb")
    assert r.returncode == 3 and r.stdout.strip().endswith("no second scene yet")
    assert "own cameras missing ['sector']" in r.stdout


def test_k6_real_order_is_the_registry_rule_not_retyped():
    """Without CAND_ORDER the walk comes from sfm_dev.seed_scenes (dataset/scene ASCII order): courtyard (eth3d) before bicycle (mipnerf360)."""
    t = Path("/dev/null")
    r = sh(["pick"], {"CAND_READY_TABLE": str(t)})
    assert r.returncode == 3 and "no second scene yet" in r.stdout
    names = re.findall(r"^  (\S+):", r.stdout, re.M)
    assert names[:2] == ["courtyard", "bicycle"] and "garden" in names


# ---- K1: the recipe is the garden chains', token for token
needs_garden = pytest.mark.skipif(not (REPO / "runs/a1/garden/every8/seed0/model/metrics.json").exists()
                                  or not (REPO / "runs/a3/garden/b1_full.json").exists(), reason="garden A1 / A3 gate files absent")


def _norm(txt, root, tag):
    return [l.replace(str(root), "ROOT") for l in txt.splitlines() if l.strip() and not l.startswith(("INPUT", "A2 DONE", "A3 DONE", "A5 DONE", "CAND DONE"))]


@needs_garden
@pytest.mark.parametrize("split,arm", [("every8", "on_path"), ("sector", "off_path")])
def test_k1_garden_dry_run_equals_the_chains(tmp_path, split, arm):
    a1 = tmp_path / "a1"
    for sp in ("every8", "sector"):                         # a made-up cap where A1's own file is not there yet
        m = a1 / "garden" / sp / "seed0" / "model"
        m.mkdir(parents=True)
        (m / "metrics.json").write_text('{"num_gaussians": 1234567}')
    ck = tmp_path / "chain_a2" / "full" / split / "seed0" / "model"
    ck.mkdir(parents=True)
    (ck / "ckpt.pt").write_text("")
    cenv = {"CAND_DRY": "1", "CAND_A1_ROOT": str(a1), "CAND_OUT": str(tmp_path / "cand")}
    # A2: the chain's `full` then `full_prune3`
    ch = sh(["full", split], {"A2_DRY": "1", "A2_A1_ROOT": str(a1 / "garden"), "A2_ROOT": str(tmp_path / "chain_a2")}, REPO / "tools/a2_chain.sh").stdout \
        + sh(["full_prune3", split], {"A2_DRY": "1", "A2_A1_ROOT": str(a1 / "garden"), "A2_ROOT": str(tmp_path / "chain_a2")}, REPO / "tools/a2_chain.sh").stdout
    me = sh(["a2", "garden", arm], cenv).stdout
    assert _norm(ch, tmp_path / "chain_a2", "") == _norm(me, tmp_path / "cand/a2/garden", "") and len(_norm(ch, "", "")) == 4
    # A3
    ch = sh([split], {"A3_DRY": "1"}, REPO / "tools/a3_chain.sh").stdout.replace("runs/a3/garden", "ROOT")
    me = sh(["a3", "garden", arm], cenv).stdout.replace(str(tmp_path / "cand/a3/garden"), "ROOT")
    assert _norm(ch, "", "") == _norm(me, "", "") and len(_norm(ch, "", "")) == 4
    # A5 (a5_capped)
    ch = sh(["a5_capped", split], {"A5_DRY": "1", "A5_A1_ROOT": str(a1 / "garden"), "A5_ROOT": str(tmp_path / "chain_a5")}, REPO / "tools/a5_chain.sh").stdout
    me = sh(["a5", "garden", arm], cenv).stdout
    assert _norm(ch, tmp_path / "chain_a5", "") == _norm(me, tmp_path / "cand/a5/garden", "") and len(_norm(ch, "", "")) == 2


# ---- K2: every input path exists or is named "awaited: <job>"
@pytest.mark.skipif(not (REPO / "runs/dev/courtyard/lists/none.txt").exists(), reason="courtyard lists absent")
@pytest.mark.parametrize("cand", ["a2", "a3", "a5"])
@pytest.mark.parametrize("arm", ["on_path", "off_path"])
def test_k2_dry_run_on_courtyard_names_every_input(cand, arm):
    r = sh([cand, "courtyard", arm], {"CAND_DRY": "1"})
    assert r.returncode == 0, (r.stdout, r.stderr)
    inputs = [l for l in r.stdout.splitlines() if l.startswith("INPUT")]
    assert inputs and all(re.match(r"INPUT (ok: \S+|awaited: \S+ <- .+|note: .+)$", l) for l in inputs), inputs
    assert not any("<-  " in l for l in inputs)
    assert r.stdout.strip().endswith(f"CAND DONE {cand} courtyard {arm}")
    # the scene-dependent paths are the derived ones
    assert "runs/sfm/courtyard/" + ("every8" if arm == "on_path" else "sector") in r.stdout
    assert "--steps 30000 --seed 0" in r.stdout
