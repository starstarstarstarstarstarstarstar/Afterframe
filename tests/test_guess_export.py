"""Package E: the guess bundle exporter (DESIGN.md sections 4 E and 5 "Guess bundle"). CPU only, toy checkpoint."""
import hashlib
import json
import os
import stat
from pathlib import Path

import numpy as np
import pytest
import torch

from afterframe.export.ply import read_gs_ply
from afterframe.guess import export_guess as eg

NAMES = ["frame_00003.jpg", "frame_00001.jpg", "frame_00002.jpg"]  # F's scene.json camera order (not sorted on purpose)


def _sha(names):
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def _toy_splats(n=7, seed=0):
    g = torch.Generator().manual_seed(seed)
    return {"means": torch.randn(n, 3, generator=g), "quats": torch.randn(n, 4, generator=g),
            "scales": torch.randn(n, 3, generator=g) - 2.0, "opacities": torch.randn(n, generator=g),
            "sh0": torch.randn(n, 1, 3, generator=g), "shN": torch.randn(n, 15, 3, generator=g)}


def _fake_spz_tool(d: Path) -> Path:
    """Stands in for splat-transform: `tool -w IN.ply OUT.spz` copies the bytes (a marker in front) to OUT."""
    p = d / "fake_splat_transform"
    p.write_text("#!/bin/sh\n# args: -w in out\n{ printf 'SPZFAKE'; cat \"$2\"; } > \"$3\"\n")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


def _sha_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _guess_cfg(init, pseudo, root):
    return {"scene": "runs/x/scene", "images": "runs/x/images", "train_names": sorted(NAMES), "from_run": None,
            "guess": {"init_ckpt": str(Path(init).resolve()), "init_ckpt_sha256": _sha_file(Path(init) / "ckpt.pt"),
                      "pseudo_cams": str(pseudo), "pseudo_cams_sha256": "1" * 64, "pseudo_n": 3, "pseudo_weight": 0.5,
                      "pseudo_every": 3, "means_lr": [1.6e-5, 1.6e-6]}}


@pytest.fixture
def toy(tmp_path):
    """A faithful parent run F, the guess chain F -> round_1 -> round_2 -> round_3 (each config's init_ckpt + sha256 is the round
    before), F's bundle scene.json, a cam_depth.json of F (names in a DIFFERENT order than F's) and a pseudo file."""
    root = tmp_path / "work"
    parent = root / "faithful" / "model"
    parent.mkdir(parents=True)
    torch.save({"splats": _toy_splats(seed=9), "sh_degree": 3, "config": {}}, parent / "ckpt.pt")
    (parent / "config.json").write_text(json.dumps({"train_names": sorted(NAMES), "from_run": None}))
    pseudo = root / "guess" / "round_3" / "pseudo_all.json"
    prev = parent
    for k in (1, 2, 3):
        rk = root / "guess" / f"round_{k}" / "model"
        rk.mkdir(parents=True)
        S = _toy_splats(seed=0 if k == 3 else k)
        torch.save({"splats": S, "sh_degree": 3, "config": {}}, rk / "ckpt.pt")
        (rk / "config.json").write_text(json.dumps(_guess_cfg(prev, pseudo, root)))
        prev = rk
    run = prev
    pseudo.write_text(json.dumps({"version": 1, "views": [{"name": "r1_00000"}, {"name": "r2_00000"}, {"name": "r3_00001"}]}))
    cfg = json.loads((run / "config.json").read_text())
    fb = root / "faithful" / "bundle"
    fb.mkdir(parents=True)
    fscene = {"splats": 11, "splats_trained": 12, "cameras": [{"name": n, "c2w": np.eye(4).tolist(), "K": np.eye(3).tolist()} for n in NAMES]}
    (fb / "scene.json").write_text(json.dumps(fscene))
    cd = root / "guess" / "cam_depth.json"
    cd_names = sorted(NAMES)                       # frame_00001, 00002, 00003
    cd.write_text(json.dumps({"version": 1, "model": str(parent.resolve()), "size": [256, 144], "rule": "median ED, alpha >= 0.5",
                              "names": cd_names, "depth": [1.0, 2.0, 3.0]}))
    out = root / "guess_bundle"
    tool = _fake_spz_tool(tmp_path)
    args = ["--run", str(run), "--parent-bundle", str(fb), "--parent-name", "owner_room4_all3", "--parent-run", str(parent),
            "--cam-depth", str(cd), "--out", str(out), "--spz-tool", str(tool)]
    return {"root": root, "run": run, "parent": parent, "fb": fb, "cd": cd, "out": out, "args": args, "S": S, "cfg": cfg, "tool": tool}


def _tree(root: Path):
    """Every file under root with its size and mtime (to prove nothing outside --out was written)."""
    return {str(p): (p.stat().st_size, p.stat().st_mtime_ns) for p in sorted(root.rglob("*")) if p.is_file()}


def test_writes_contract_bundle(toy):
    before = _tree(toy["root"])
    eg.main(toy["args"])
    out = toy["out"]
    assert sorted(p.name for p in out.iterdir()) == ["scene.json", "scene.ply", "scene.spz"]
    m = json.loads((out / "scene.json").read_text())
    assert set(m) == {"kind", "label", "splats", "provenance", "parent", "cam_depth"}
    assert m["kind"] == "guess" and m["label"] == "plausible, unverified"
    assert m["splats"] == 7
    pv = m["provenance"]
    assert set(pv) == {"generator", "licence", "model_run", "parent_run", "rounds", "pseudo_views", "git_commit"}
    assert pv["generator"] == "Difix3D+ difix_ref nvidia/difix_ref d4830559, code nv-tlabs/Difix3D c76edc59"
    assert pv["licence"] == "research / non-commercial only (docs/PINS_DIFIX.md)"
    assert pv["model_run"] == str(toy["run"]) and pv["parent_run"] == str(toy["parent"])
    assert pv["rounds"] == 3 and pv["pseudo_views"] == 3
    assert m["parent"] == {"bundle": "owner_room4_all3", "splats": 11, "camera_names_sha256": _sha(NAMES)}
    # cam_depth reordered into F's scene.json camera order: F = 00003, 00001, 00002 ; cam_depth file = 00001:1, 00002:2, 00003:3
    assert m["cam_depth"] == {"names_sha256": _sha(NAMES), "depth": [3.0, 1.0, 2.0]}
    # PLY = every splat (7 < 1.5M), ascending order, values unchanged
    P = read_gs_ply(out / "scene.ply")
    S = toy["S"]
    np.testing.assert_allclose(P["means"], S["means"].numpy(), rtol=0, atol=0)
    np.testing.assert_allclose(P["opacity_logit"], S["opacities"].numpy(), rtol=0, atol=0)
    np.testing.assert_allclose(P["shN"], S["shN"].numpy(), rtol=0, atol=0)
    # SPZ made by the tool from the PLY
    assert (out / "scene.spz").read_bytes() == b"SPZFAKE" + (out / "scene.ply").read_bytes()
    # nothing outside --out changed
    after = {k: v for k, v in _tree(toy["root"]).items() if not k.startswith(str(out) + os.sep)}
    assert after == before


def test_selection_by_volume_cap(toy):
    eg.main(toy["args"] + ["--max-splats", "4"])
    from afterframe.export.support import select_splats
    S = toy["S"]
    keep = select_splats(S["opacities"], S["scales"], 4, "volume")
    P = read_gs_ply(toy["out"] / "scene.ply")
    np.testing.assert_array_equal(P["means"], S["means"][torch.from_numpy(keep)].numpy())
    assert json.loads((toy["out"] / "scene.json").read_text())["splats"] == 4


def _expect_refusal(toy, match, extra=()):
    before = _tree(toy["root"])
    with pytest.raises(SystemExit, match=match):
        eg.main(toy["args"] + list(extra))
    assert not toy["out"].exists()            # a refusal writes nothing at all
    assert _tree(toy["root"]) == before


def test_refuses_cam_depth_names_differing_from_F(toy):
    d = json.loads(toy["cd"].read_text())
    d["names"][2] = "frame_00009.jpg"
    toy["cd"].write_text(json.dumps(d))
    _expect_refusal(toy, "camera names")


def test_refuses_cam_depth_missing_a_camera(toy):
    d = json.loads(toy["cd"].read_text())
    d["names"], d["depth"] = d["names"][:2], d["depth"][:2]
    toy["cd"].write_text(json.dumps(d))
    _expect_refusal(toy, "camera names")


def test_refuses_duplicate_cam_depth_names(toy):
    d = json.loads(toy["cd"].read_text())
    d["names"] = [d["names"][0], d["names"][0], d["names"][1], d["names"][2]]
    d["depth"] = [1.0, 1.0, 2.0, 3.0]
    toy["cd"].write_text(json.dumps(d))
    _expect_refusal(toy, "camera names")


def test_refuses_model_train_names_differing_from_F(toy):
    cfg = dict(toy["cfg"], train_names=sorted(NAMES)[:2] + ["frame_00099.jpg"])
    (toy["run"] / "config.json").write_text(json.dumps(cfg))
    _expect_refusal(toy, "camera names")


def test_refuses_bad_depth(toy):
    d = json.loads(toy["cd"].read_text())
    d["depth"][1] = 0.0
    toy["cd"].write_text(json.dumps(d))
    _expect_refusal(toy, "depth")


def test_refuses_depth_length_mismatch(toy):
    d = json.loads(toy["cd"].read_text())
    d["depth"] = d["depth"][:2]
    toy["cd"].write_text(json.dumps(d))
    _expect_refusal(toy, "depth")


def test_refuses_model_without_guess_key(toy):
    cfg = {k: v for k, v in toy["cfg"].items() if k != "guess"}
    (toy["run"] / "config.json").write_text(json.dumps(cfg))
    _expect_refusal(toy, "guess")


def test_refuses_parent_that_is_itself_a_guess(toy):
    f = json.loads((toy["fb"] / "scene.json").read_text())
    f["kind"] = "guess"
    (toy["fb"] / "scene.json").write_text(json.dumps(f))
    _expect_refusal(toy, "parent")


def test_refuses_out_inside_parent_bundle(toy):
    args = list(toy["args"])
    args[args.index("--out") + 1] = str(toy["fb"] / "guess")
    before = _tree(toy["root"])
    with pytest.raises(SystemExit, match="--out"):
        eg.main(args)
    assert _tree(toy["root"]) == before and not (toy["fb"] / "guess").exists()


def test_refuses_out_holding_a_non_guess_bundle(toy):
    toy["out"].mkdir()
    (toy["out"] / "scene.json").write_text(json.dumps({"splats": 3}))
    before = _tree(toy["root"])
    with pytest.raises(SystemExit, match="--out"):
        eg.main(toy["args"])
    assert _tree(toy["root"]) == before


def test_refuses_missing_spz_tool(toy):
    args = list(toy["args"])
    args[args.index("--spz-tool") + 1] = str(toy["root"] / "no_such_tool")
    before = _tree(toy["root"])
    with pytest.raises(SystemExit, match="splat-transform"):
        eg.main(args)
    assert _tree(toy["root"]) == before and not toy["out"].exists()


def test_rerun_over_own_guess_bundle_is_allowed(toy):
    eg.main(toy["args"])
    eg.main(toy["args"] + ["--max-splats", "5"])
    assert json.loads((toy["out"] / "scene.json").read_text())["splats"] == 5


def test_rounds_from_flag_overrides_pseudo_file(toy):
    eg.main(toy["args"] + ["--rounds", "2"])
    assert json.loads((toy["out"] / "scene.json").read_text())["provenance"]["rounds"] == 2


def test_names_sha256_rule():
    assert eg.names_sha256(["a", "b"]) == hashlib.sha256(b"a\nb").hexdigest()


# ---------------------------------------------------------------- review 1: the lineage must end at --parent-run

def _set_guess(run, **kw):
    cfg = json.loads((run / "config.json").read_text())
    cfg["guess"].update(kw)
    (run / "config.json").write_text(json.dumps(cfg))


def test_refuses_a_parent_run_the_chain_did_not_start_from(toy):
    other = toy["root"] / "other" / "model"
    other.mkdir(parents=True)
    torch.save({"splats": _toy_splats(seed=5)}, other / "ckpt.pt")
    (other / "config.json").write_text(json.dumps({"train_names": sorted(NAMES)}))
    args = list(toy["args"])
    args[args.index("--parent-run") + 1] = str(other)
    before = _tree(toy["root"])
    with pytest.raises(SystemExit, match="lineage"):
        eg.main(args)
    assert not toy["out"].exists() and _tree(toy["root"]) == before


def test_refuses_a_parent_checkpoint_changed_after_the_chain_started(toy):
    torch.save({"splats": _toy_splats(seed=6)}, toy["parent"] / "ckpt.pt")      # same folder, different checkpoint
    _expect_refusal(toy, "sha256")


def test_refuses_an_intermediate_round_checkpoint_changed(toy):
    r1 = toy["root"] / "guess" / "round_1" / "model"
    torch.save({"splats": _toy_splats(seed=7)}, r1 / "ckpt.pt")
    _expect_refusal(toy, "sha256")


def test_refuses_a_lineage_that_ends_at_a_non_guess_run_that_is_not_the_parent(toy):
    stray = toy["root"] / "stray" / "model"
    stray.mkdir(parents=True)
    torch.save({"splats": _toy_splats(seed=8)}, stray / "ckpt.pt")
    (stray / "config.json").write_text(json.dumps({"train_names": sorted(NAMES)}))
    r1 = toy["root"] / "guess" / "round_1" / "model"
    _set_guess(r1, init_ckpt=str(stray.resolve()), init_ckpt_sha256=_sha_file(stray / "ckpt.pt"))
    _expect_refusal(toy, "lineage")


def test_refuses_a_lineage_with_a_missing_link(toy):
    r2 = toy["root"] / "guess" / "round_2" / "model"
    _set_guess(r2, init_ckpt=str(toy["root"] / "guess" / "gone" / "model"))
    _expect_refusal(toy, "lineage")


def test_refuses_a_lineage_cycle(toy):
    r1 = toy["root"] / "guess" / "round_1" / "model"
    r2 = toy["root"] / "guess" / "round_2" / "model"
    _set_guess(r1, init_ckpt=str(r2.resolve()), init_ckpt_sha256=_sha_file(r2 / "ckpt.pt"))
    _expect_refusal(toy, "lineage")


def test_lineage_without_recorded_sha_still_has_to_reach_the_parent(toy):
    r1 = toy["root"] / "guess" / "round_1" / "model"
    cfg = json.loads((r1 / "config.json").read_text())
    del cfg["guess"]["init_ckpt_sha256"]
    (r1 / "config.json").write_text(json.dumps(cfg))
    eg.main(toy["args"])                                                          # path still ends at --parent-run: accepted
    assert json.loads((toy["out"] / "scene.json").read_text())["kind"] == "guess"


def test_refuses_cam_depth_of_another_model(toy):
    d = json.loads(toy["cd"].read_text())
    d["model"] = str((toy["root"] / "guess" / "round_3" / "model").resolve())
    toy["cd"].write_text(json.dumps(d))
    _expect_refusal(toy, "cam_depth")


def test_refuses_cam_depth_without_model(toy):
    d = json.loads(toy["cd"].read_text())
    del d["model"]
    toy["cd"].write_text(json.dumps(d))
    _expect_refusal(toy, "cam_depth")
