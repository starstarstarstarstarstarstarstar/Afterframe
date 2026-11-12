"""Step 52b, CPU only, made-up scene: renders of record as files (render_files), the render stage, the scoring stage that reads
files and nothing else. Known answers K2-K8 of the brief (K1 is test_default_path_matches_the_snapshot in test_eval_run_dev.py)."""
import argparse
import copy
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from afterframe.eval import align, metrics as M, render_files as RF, run_dev as D, run_scene as R
from test_eval_run_dev import H, W, geo_rich, make_scene, plane, rich_methods

PSNR_BAR, OTHER_BAR = 0.001, 1e-4


# ------------------------------------------------------------------------------------------------ K7: the 16-bit rule
def test_k7_round_trip_and_refusals():
    x = np.concatenate([np.random.default_rng(0).random(10000), [0.0, 1.0]])
    back = RF.from_u16(RF.to_u16(x))
    assert np.abs(back - x).max() <= 0.5 / 65535 + 1e-9
    assert RF.to_u16(np.array([0.0, 1.0])).tolist() == [0, 65535] and RF.from_u16(RF.to_u16(np.array([0.0, 1.0]))).tolist() == [0.0, 1.0]
    assert RF.to_u16(np.array([0.0])).dtype == np.uint16
    for bad in ([1.0000001], [-1e-9], [np.nan], [np.inf]):
        with pytest.raises(ValueError):
            RF.to_u16(np.array(bad))
    with pytest.raises(ValueError):
        RF.from_u16(np.zeros(3, np.uint8))


# ------------------------------------------------------------------------------------------------ the made-up world
def args(root, **kw):
    d = dict(name="garden", arm="off_path", pose_shift=0, only_first=0, refgeom_root=str(root), identity_null=False, out=str(root / "out"),
             renders_out=None, render_only=False, from_renders=None, steps=1, seed=0, a1_run="none", stock_run=None, oracle_run=None, score_only=False,
             pose_check=None)
    d.update(kw)
    return argparse.Namespace(**d)


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    root = tmp_path_factory.mktemp("w")
    sc, names = make_scene()
    img = root / "scene" / "images"
    img.mkdir(parents=True)
    photos = {}
    for i, n in enumerate(names):
        photos[n] = torch.from_numpy(RF.from_u16(RF.to_u16(plane(sc.K[i], sc.w2c[i]))).astype(np.float32))     # photos are 16-bit files
        RF.write_png(img / n, RF.to_u16(photos[n]))
    RF.write_png(img / "train0.png", RF.to_u16(photos[names[0]]))      # a training photo: the scorer must never open it
    sc.image_dir = img
    md = root / "masks"
    md.mkdir()
    for n, g in geo_rich(names).items():
        np.savez(md / f"{Path(n).stem}.npz", **g)
    (md / "summary.json").write_text(json.dumps({"depth_source": "made-up"}))
    ctx = {"scene": sc, "train": ["train0.png"], "test": names, "info": {}, "mask_dir": md, "folder": "images"}
    return SimpleNamespace(root=root, sc=sc, names=names, photos=photos, ctx=ctx)


def run_live(world, tag, render_only=False, renders=True, methods=None, mean_rgb=(0.5, 0.5, 0.5)):
    a = args(world.root, out=str(world.root / f"out_{tag}"), renders_out=str(world.root / f"files_{tag}") if renders else None, render_only=render_only)
    Path(a.out).mkdir(exist_ok=True)
    meth, ref = methods or rich_methods()
    meta = D.meta_core(a, {"dataset": "d", "set": "DEV", "kind": "k"}, world.ctx, "made-up", 4, 4) | {"git": "t", "note": "made up"}
    load = lambda n: M.load_image(world.sc.image_dir / n)
    data = D.finish_arm(a, world.ctx, {}, "made-up", geo_rich(world.names), load, meth, align.Sim3(1.0, np.eye(3), np.zeros(3)), list(mean_rgb), ref, meta,
                        "cpu", test=world.names)
    return a, data


@pytest.fixture(scope="module")
def third(world):
    return run_live(world, "third")


@pytest.fixture(scope="module")
def from_files(world, third):
    a = args(world.root, out=str(world.root / "out_ff"), from_renders=third[0].renders_out)
    Path(a.out).mkdir(exist_ok=True)
    return a, D.score_from_files(a, world.ctx)


def compare(mem, fil):
    """-> (largest PSNR diff dB, where, largest other diff, where); asserts same images, counted sets, keys."""
    worst_p, wp, worst_o, wo = 0.0, None, 0.0, None
    assert [r["image"] for r in mem] == [r["image"] for r in fil]
    for a, b in zip(mem, fil):
        assert a["counted"] == b["counted"], a["image"]
        assert set(a["methods"]) == set(b["methods"])
        for k, x in a["frac"].items():
            assert abs(x - b["frac"][k]) <= OTHER_BAR
        for m in a["methods"]:
            assert set(a["methods"][m]) == set(b["methods"][m]) and a["pose_info"].get(m) == b["pose_info"].get(m)
            for v in a["methods"][m]:
                for mk, sa in a["methods"][m][v].items():
                    sb = b["methods"][m][v][mk]
                    d = abs(M.cap_psnr(sa["psnr"]) - M.cap_psnr(sb["psnr"]))
                    if d > worst_p:
                        worst_p, wp = d, (a["image"], m, v, mk)
                    for key in ("ssim", "lpips"):
                        e = abs(sa[key] - sb[key])
                        if e > worst_o:
                            worst_o, wo = e, (a["image"], m, v, mk, key)
                    assert sa["n_pixels"] == sb["n_pixels"]
                ua, ub = a["unobserved"][m][v], b["unobserved"][m][v]
                for key in ua:
                    e = abs(ua[key] - ub[key]) if "sse" in key else float(ua[key] != ub[key])
                    if e > worst_o:
                        worst_o, wo = e, (a["image"], m, v, key)
                e = abs(M.cap_psnr(a["whole_psnr"][m][v]) - M.cap_psnr(b["whole_psnr"][m][v]))
                if e > worst_p:
                    worst_p, wp = e, (a["image"], m, v, "whole")
    return worst_p, wp, worst_o, wo


def test_k2_files_equal_memory(third, from_files):
    mem = third[1]["images"]
    fil = from_files[1]["images"]
    wp, where_p, wo, where_o = compare(mem, fil)
    print(f"K2 largest PSNR diff {wp:.6f} dB at {where_p}; largest other diff {wo:.3g} at {where_o}")
    assert wp <= PSNR_BAR and wo <= OTHER_BAR, (wp, where_p, wo, where_o)
    assert from_files[1]["meta"]["scored_from"] == "files" and from_files[1]["meta"]["renders_dir"] == third[0].renders_out
    assert third[1]["meta"]["scored_from"] == "memory"


def test_the_stand_ins_are_imperfect_and_claim_less(third):
    r = third[1]["images"][0]
    for m in ("floor", "N0", "N1", "N1x4", "a1", "oracle"):
        assert 20 < r["methods"][m]["raw"]["primary"]["psnr"] < 35, m
        u = r["unobserved"][m]["raw"]
        assert 0 < u["n_abstained"] < u["n_unobserved"] and 0 < u["n_false_claim"] < u["n_claimed"]
    assert r["pose_info"]["a1"]["loss_start"] > 0 and "floor" not in r["pose_info"]


def test_file_set_of_a_differentiable_and_a_plain_method(third):
    d = Path(third[0].renders_out)
    assert sorted(p.name for p in (d / "floor").iterdir()) == sorted(
        [f"t{i}.{k}.png" for i in range(4) for k in ("raw", "alpha", "claimed")] + ["meta.json"])
    assert sorted(p.name for p in (d / "a1").iterdir()) == sorted(
        [f"t{i}.{k}.png" for i in range(4) for k in ("raw", "refined", "alpha", "claimed")] + ["meta.json"])
    meta = json.loads((d / "a1" / "meta.json").read_text())
    assert meta["differentiable"] and meta["image_size"] == [H, W] and meta["images"] == [f"t{i}.png" for i in range(4)]
    assert meta["mean_rgb"] == [0.5] * 3 and len(meta["pose_info"]) == 4 and set(meta["pose_info"]["t0.png"]) == {"rot_deg", "trans_frac_extent", "loss_start", "loss_best"}
    import cv2
    assert cv2.imread(str(d / "a1" / "t0.raw.png"), cv2.IMREAD_UNCHANGED).dtype == np.uint16
    assert cv2.imread(str(d / "a1" / "t0.alpha.png"), cv2.IMREAD_UNCHANGED).dtype == np.uint16
    c = cv2.imread(str(d / "a1" / "t0.claimed.png"), cv2.IMREAD_UNCHANGED)
    assert c.dtype == np.uint8 and set(np.unique(c)) == {0, 255}


# ------------------------------------------------------------------------------------------------ K3: no model at scoring
def test_k3_no_model_no_render_no_nudge_no_training_photo(world, third, from_files, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("a model was used at scoring")
    from test_eval_run_dev import ImperfectPlane, PlaneMethod
    monkeypatch.setattr(align, "refine_test_pose", boom)
    monkeypatch.setattr(ImperfectPlane, "render", boom)
    monkeypatch.setattr(PlaneMethod, "render", boom)
    opened = []
    real = M.load_image
    monkeypatch.setattr(M, "load_image", lambda p, *a, **k: (opened.append(Path(p).name), real(p, *a, **k))[1])
    a = args(world.root, out=str(world.root / "out_k3"), from_renders=third[0].renders_out)
    Path(a.out).mkdir(exist_ok=True)
    data = D.score_from_files(a, world.ctx)
    assert set(opened) == set(world.names), opened
    wp, _, wo, _ = compare(from_files[1]["images"], data["images"])
    assert wp == 0 and wo == 0                           # the same files, the same numbers, to the last digit
    wp, w, wo, _ = compare(third[1]["images"], data["images"])
    assert wp <= PSNR_BAR and wo <= OTHER_BAR


# ------------------------------------------------------------------------------------------------ K4: refusals
def refusal_case(world, third, tmp_path, tweak, needle):
    d = tmp_path / "files"
    shutil.copytree(third[0].renders_out, d)
    tweak(d)
    a = args(world.root, out=str(tmp_path / "out"), from_renders=str(d))
    Path(a.out).mkdir()
    with pytest.raises(SystemExit) as e:
        D.score_from_files(a, world.ctx)
    assert e.value.code not in (0, None) and needle in e.value.msg, e.value.msg
    assert not (Path(a.out) / "scores.json").exists()
    return e.value.msg


def test_k4_missing_file(world, third, tmp_path):
    msg = refusal_case(world, third, tmp_path, lambda d: (d / "a1" / "t2.refined.png").unlink(), "t2.refined.png")
    assert "render file missing:" in msg


def test_k4_truncated_file(world, third, tmp_path):
    def cut(d):
        p = d / "N1" / "t1.raw.png"
        b = p.read_bytes()
        p.write_bytes(b[: len(b) // 2])
    refusal_case(world, third, tmp_path, cut, "t1.raw.png")


def test_k4_one_pixel_larger(world, third, tmp_path):
    def resize(d):
        p = d / "floor" / "t3.alpha.png"
        RF.write_png(p, np.zeros((H + 1, W), np.uint16))
    msg = refusal_case(world, third, tmp_path, resize, "t3.alpha.png")
    assert f"{H + 1}x{W}" in msg


def test_k4_image_in_meta_without_files(world, third, tmp_path):
    def add(d):
        p = d / "N0" / "meta.json"
        m = json.loads(p.read_text())
        m["images"].append("t9.png")
        p.write_text(json.dumps(m))
    refusal_case(world, third, tmp_path, add, str(Path("N0") / "meta.json"))


def test_k4_an_image_without_files_is_not_skipped(world, third, tmp_path):
    def drop(d):
        p = d / "N0" / "meta.json"
        m = json.loads(p.read_text())
        m["images"].remove("t3.png")
        p.write_text(json.dumps(m))
    refusal_case(world, third, tmp_path, drop, str(Path("N0") / "meta.json"))


def test_k4_through_main_exit_code(world, third, tmp_path, monkeypatch):
    d = tmp_path / "files"
    shutil.copytree(third[0].renders_out, d)
    (d / "floor" / "t0.claimed.png").unlink()
    monkeypatch.setattr(D, "refuse_unless_dev", lambda n: {})
    monkeypatch.setattr(D, "load_arm", lambda *a, **k: world.ctx)
    with pytest.raises(SystemExit) as e:
        D.main(["--name", "garden", "--arm", "off_path", "--out", str(tmp_path / "o"), "--from-renders", str(d)])
    assert e.value.code == 2 and not (tmp_path / "o" / "scores.json").exists()


# ------------------------------------------------------------------------------------------------ K5: the files ARE what is scored
def test_k5_a_changed_file_changes_exactly_its_scores(world, third, from_files, tmp_path):
    d = tmp_path / "files"
    shutil.copytree(third[0].renders_out, d)
    p = d / "a1" / "t1.raw.png"
    arr = RF.from_u16(RF.read_png(p, (H, W), np.uint16, 3))
    arr[5:25, 24:44] = np.clip(arr[5:25, 24:44] + 0.25, 0, 1)                 # 20 x 20 patch inside the primary mask (novelty >= 15 deg)
    RF.write_png(p, RF.to_u16(arr))
    a = args(world.root, out=str(tmp_path / "out"), from_renders=str(d))
    Path(a.out).mkdir()
    new = D.score_from_files(a, world.ctx)["images"]
    base = from_files[1]["images"]
    changed = []
    for rb, rn in zip(base, new):
        for m in rb["methods"]:
            for v in rb["methods"][m]:
                same = (rb["methods"][m][v] == rn["methods"][m][v] and rb["unobserved"][m][v] == rn["unobserved"][m][v]
                        and rb["whole_psnr"][m][v] == rn["whole_psnr"][m][v])
                if not same:
                    changed.append((rb["image"], m, v))
    assert sorted(changed) == [("t1.png", "a1", "colour"), ("t1.png", "a1", "raw")], changed
    b, n = base[1]["methods"]["a1"], new[1]["methods"]["a1"]
    assert n["raw"]["primary"]["psnr"] < b["raw"]["primary"]["psnr"] - 0.5 and n["colour"]["primary"]["psnr"] != b["colour"]["primary"]["psnr"]
    assert n["refined"] == b["refined"]


# ------------------------------------------------------------------------------------------------ K6, K8: render stage
def tree_bytes(d):
    return {p.relative_to(d).as_posix(): p.read_bytes() for p in sorted(Path(d).rglob("*")) if p.is_file()}


def test_k6_render_only_writes_files_and_no_score(world, third, capsys):
    capsys.readouterr()
    a, data = run_live(world, "ro", render_only=True)
    cap = capsys.readouterr()
    assert data is None
    assert not list(world.root.glob("out_ro/**/scores.json")) and not list(Path(a.renders_out).rglob("scores.json"))
    text = cap.out + cap.err
    assert "dB" not in text
    losses = [v for m in Path(a.renders_out).glob("*/meta.json") for pi in json.loads(m.read_text())["pose_info"].values()
              for k, v in pi.items() if k.startswith("loss")]
    assert losses and all(f"{x}" not in text and f"{x:.4g}" not in text and f"{x:.3f}" not in text for x in losses)
    assert tree_bytes(a.renders_out) == tree_bytes(third[0].renders_out)         # K6: identical to the third mode's files


def test_k8_two_render_stages_are_byte_identical(world):
    a1, _ = run_live(world, "r1", render_only=True)
    a2, _ = run_live(world, "r2", render_only=True)
    assert tree_bytes(a1.renders_out) == tree_bytes(a2.renders_out) and len(tree_bytes(a1.renders_out)) > 30


def test_render_only_needs_renders_out_and_refuses_pose_shift(world):
    with pytest.raises(SystemExit):
        D.main(["--name", "garden", "--out", "x", "--render-only"])
    a = args(world.root, renders_out=str(world.root / "z"), pose_shift=1)
    with pytest.raises(SystemExit):
        D.finish_arm(a, world.ctx, {}, "s", {}, None, {}, None, [0.5] * 3, {}, {}, "cpu", test=world.names)


def test_a_sealed_style_refusal_still_comes_first(monkeypatch):
    """D7: all three modes keep refuse_unless_dev; a VAL scene is refused before any render file is opened."""
    with pytest.raises(SystemExit) as e:
        D.main(["--name", "car", "--arm", "off_path", "--out", "x", "--from-renders", "nowhere"])
    assert e.value.code == 2
