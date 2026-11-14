"""Guess chain (package R), CPU checks: the per-camera depth rule, filmed cameras only (a held-out pose or photo is never read),
placement wrapper (K scaled per axis, anchors inside the train names), round render + Difix job list (every reference a TRAINING
photo, three tab-separated absolute paths), pseudo_all union across rounds, chain.json, and the shell chain (bash -n, --dry-run
writes nothing and prints every GPU command in full, a rerun resumes from the DONE markers).

The GPU parts (gsplat renders, Difix, the trainer) are stubbed; `place_round` (package C) is stubbed by its section 4 signature."""
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from afterframe.guess import render_views as R
from afterframe.ingest.colmap_scene import ColmapScene

REPO = Path(__file__).resolve().parents[1]
CHAIN = REPO / "tools" / "guess_chain.sh"
PY = "/home/star/Projects/Afterframe/.venv/bin/python"


# ---------------------------------------------------------------- fixtures

def look_w2c(eye, target, up=(0.0, -1.0, 0.0)):
    """OpenCV camera at eye looking at target (x right, y down, z forward)."""
    eye, target, up = (np.asarray(v, float) for v in (eye, target, up))
    z = target - eye
    z /= np.linalg.norm(z)
    x = np.cross(z, up)
    x /= np.linalg.norm(x)
    y = np.cross(z, x)
    c2w = np.eye(4)
    c2w[:3, 0], c2w[:3, 1], c2w[:3, 2], c2w[:3, 3] = x, y, z, eye
    return np.linalg.inv(c2w)


def fake_scene(tmp_path, n=12, held=(3, 7), W=100, H=60):
    """n cameras on a line looking at +z; the HELD-OUT ones get NaN poses and NaN K and have no photo on disk,
    so any code that touches them produces NaN or a missing file."""
    img = tmp_path / "images"
    img.mkdir(parents=True, exist_ok=True)
    names = [f"f{i:04d}.png" for i in range(n)]
    w2c, K = [], []
    for i in range(n):
        if i in held:
            w2c.append(np.full((4, 4), np.nan))
            K.append(np.full((3, 3), np.nan))
            continue
        w2c.append(look_w2c((0.1 * i, 0, 0), (0.1 * i, 0, 5)))
        K.append(np.array([[80.0, 0, 50.0], [0, 81.0, 30.0], [0, 0, 1]]))
        Image.new("RGB", (W, H), (i, i, i)).save(img / names[i])
    sc = ColmapScene(root=tmp_path, image_dir=img, names=names, w2c=np.stack(w2c), K=np.stack(K), width=W, height=H,
                     points=np.zeros((0, 3)), points_rgb=np.zeros((0, 3), np.uint8))
    train = [nm for i, nm in enumerate(names) if i not in held]
    test = [names[i] for i in held]
    cfg = {"scene": str(tmp_path), "images": "images", "train_names": train, "test_names": test}
    return sc, cfg


def stub_place_round(calls):
    """Stub of package C's place_round(k, target, names, c2w, K, depths, up, depth_fn, W, H) -> cams.json document.
    One view per 4th anchor starting at k-1, offset sideways by target * D along camera x."""
    def place_round(k, target, names, c2w, K, depths, up, depth_fn, W=1024, H=576):
        calls.append(dict(k=k, target=target, names=list(names), c2w=np.array(c2w), K=np.array(K), depths=np.array(depths),
                          up=np.array(up), W=W, H=H))
        d, a = depth_fn(K[0] * np.array([[256 / W], [144 / H], [1]]), np.linalg.inv(c2w[0]), 256, 144)
        assert d.shape == (144, 256) and a.shape == (144, 256)
        views, tried = [], 0
        for i, a_idx in enumerate(range(k - 1, len(names), 4)):
            tried += 1
            m = np.array(c2w[a_idx], float)
            m[:3, 3] += target * depths[a_idx] * m[:3, 0]
            views.append({"name": f"r{k}_{len(views):05d}", "anchor": names[a_idx], "w2c": np.linalg.inv(m).tolist(),
                          "K": np.asarray(K[a_idx]).tolist(), "kappa_proxy": target, "dir_deg": 0.0})
        return {"version": 1, "round": k, "kappa_target": target, "W": W, "H": H, "anchors_tried": tried,
                "anchors_skipped": 0, "views": views}
    return place_round


def ed_const(depth=2.0):
    calls = []

    def fn(K, w2c, W, H):
        calls.append((np.array(K), np.array(w2c), W, H))
        assert np.isfinite(K).all() and np.isfinite(w2c).all()
        return np.full((H, W), depth, np.float32), np.ones((H, W), np.float32)
    fn.calls = calls
    return fn


def rgb_grey(K, w2c, W, H):
    assert np.isfinite(K).all() and np.isfinite(w2c).all()
    return np.full((H, W, 3), 128, np.uint8)


# ---------------------------------------------------------------- definitions

def test_camera_depth_is_median_over_alpha_half_at_256x144_with_K_scaled():
    seen = []

    def ed(K, w2c, W, H):
        seen.append((K, W, H))
        d = np.zeros((H, W), np.float32)
        a = np.zeros((H, W), np.float32)
        d[:, : W // 2], a[:, : W // 2] = 3.0, 0.9        # left half: solid at 3
        d[:, W // 2:], a[:, W // 2:] = 50.0, 0.4         # right half: thin haze at 50 -> ignored
        d[0, 0], a[0, 0] = 9.0, 0.5                      # alpha exactly 0.5 counts
        return d, a
    K = np.array([[[800.0, 0, 478.5], [0, 790.0, 268.5], [0, 0, 1]]])
    w2c = np.eye(4)[None]
    D = R.camera_depths(w2c, K, 957, 537, ed)
    assert D.shape == (1,) and D[0] == pytest.approx(3.0)
    Ks, W, H = seen[0]
    assert (W, H) == (256, 144)
    assert Ks[0, 0] == pytest.approx(800 * 256 / 957) and Ks[0, 2] == pytest.approx(478.5 * 256 / 957)
    assert Ks[1, 1] == pytest.approx(790 * 144 / 537) and Ks[1, 2] == pytest.approx(268.5 * 144 / 537)


def test_camera_depth_refuses_a_camera_that_sees_nothing():
    def ed(K, w2c, W, H):
        return np.ones((H, W), np.float32), np.full((H, W), 0.1, np.float32)
    with pytest.raises(ValueError, match="alpha"):
        R.camera_depths(np.eye(4)[None], np.eye(3)[None], 100, 60, ed, names=["x.png"])


def test_cam_depth_doc_layout():
    doc = R.cam_depth_doc("/m", ["a.png", "b.png"], np.array([1.5, 2.5]))
    assert doc["version"] == 1 and doc["model"] == "/m" and doc["size"] == [256, 144]
    assert doc["names"] == ["a.png", "b.png"] and doc["depth"] == [1.5, 2.5] and "alpha >= 0.5" in doc["rule"]


def test_train_cameras_never_touch_held_out_poses(tmp_path):
    sc, cfg = fake_scene(tmp_path)
    names, w2c, c2w, K = R.train_cameras(sc, cfg)
    assert names == cfg["train_names"]
    assert np.isfinite(w2c).all() and np.isfinite(c2w).all() and np.isfinite(K).all()
    up = R.scene_up(c2w)
    assert np.allclose(up, [0, -1, 0])                   # -y_cam: the fixture cameras have y_cam = world +y
    bad = dict(cfg, train_names=cfg["train_names"] + [cfg["test_names"][0]])
    with pytest.raises(ValueError, match="held-out"):
        R.train_cameras(sc, bad)
    with pytest.raises(ValueError, match="not in the scene"):
        R.train_cameras(sc, dict(cfg, train_names=["nope.png"]))


# ---------------------------------------------------------------- placement wrapper

def test_place_passes_train_cameras_K_scaled_per_axis_and_marks_parent(tmp_path):
    sc, cfg = fake_scene(tmp_path)
    names, w2c, c2w, K = R.train_cameras(sc, cfg)
    D = np.full(len(names), 2.0)
    calls = []
    ed = ed_const()
    doc = R.place(2, 0.10, names, c2w, K, (sc.width, sc.height), D, ed, parent_model="/parent", place_round=stub_place_round(calls))
    c = calls[0]
    assert c["k"] == 2 and c["target"] == 0.10 and c["names"] == names and (c["W"], c["H"]) == (1024, 576)
    assert c["K"][0, 0, 0] == pytest.approx(80 * 1024 / 100) and c["K"][0, 1, 1] == pytest.approx(81 * 576 / 60)
    assert c["K"][0, 0, 2] == pytest.approx(50 * 1024 / 100) and c["K"][0, 1, 2] == pytest.approx(30 * 576 / 60)
    assert np.allclose(c["up"], [0, -1, 0]) and np.allclose(c["depths"], 2.0)
    assert doc["parent_model"] == "/parent"
    assert all(v["file"] == f"render/{v['name']}.png" for v in doc["views"])
    assert {v["anchor"] for v in doc["views"]} <= set(names)


def test_place_caps_views_and_refuses_bad_documents(tmp_path):
    sc, cfg = fake_scene(tmp_path, n=40, held=(3,))
    names, w2c, c2w, K = R.train_cameras(sc, cfg)
    D = np.full(len(names), 2.0)
    doc = R.place(1, 0.05, names, c2w, K, (sc.width, sc.height), D, ed_const(), "/p", max_views=3, place_round=stub_place_round([]))
    assert len(doc["views"]) == 3 and doc["max_views"] == 3 and doc["views_placed"] == 10

    def outside(*a, **k):
        d = stub_place_round([])(*a, **k)
        d["views"][0]["anchor"] = cfg["test_names"][0]
        return d
    with pytest.raises(ValueError, match="anchor"):
        R.place(1, 0.05, names, c2w, K, (sc.width, sc.height), D, ed_const(), "/p", place_round=outside)

    def empty(*a, **k):
        d = stub_place_round([])(*a, **k)
        d["views"] = []
        return d
    with pytest.raises(ValueError, match="no view"):
        R.place(1, 0.05, names, c2w, K, (sc.width, sc.height), D, ed_const(), "/p", place_round=empty)

    def wrong_round(*a, **k):
        d = stub_place_round([])(*a, **k)
        d["round"] = 2
        return d
    with pytest.raises(ValueError, match="round"):
        R.place(1, 0.05, names, c2w, K, (sc.width, sc.height), D, ed_const(), "/p", place_round=wrong_round)


# ---------------------------------------------------------------- render + Difix jobs

def test_nearest_training_reference_by_the_frozen_rule():
    c2w = np.stack([np.linalg.inv(look_w2c((x, 0, 0), (x, 0, 5))) for x in (0.0, 1.0, 2.0)])
    w2c = look_w2c((1.1, 0.0, 0.0), (1.1, 0, 5))
    assert R.nearest_training(c2w, w2c, R.extent_of(c2w)) == 1


def test_render_round_writes_pngs_and_a_three_column_tsv_with_training_references(tmp_path):
    sc, cfg = fake_scene(tmp_path / "scene")
    names, w2c, c2w, K = R.train_cameras(sc, cfg)
    doc = R.place(1, 0.05, names, c2w, K, (sc.width, sc.height), np.full(len(names), 2.0), ed_const(), "/p",
                  place_round=stub_place_round([]))
    rd = tmp_path / "round_1"
    jobs = R.render_round(doc, rd, rgb_grey, names, c2w, sc.image_dir)
    assert len(jobs) == len(doc["views"])
    lines = (rd / "difix_jobs.tsv").read_text().splitlines()
    assert len(lines) == len(doc["views"])
    for line, v in zip(lines, doc["views"]):
        f = line.split("\t")
        assert len(f) == 3 and all(os.path.isabs(x) for x in f)
        assert f[0] == str((rd / v["file"]).resolve()) and f[2] == str((rd / "repaired" / f"{v['name']}.png").resolve())
        assert Path(f[1]).name in names and Path(f[1]).name not in cfg["test_names"]
        assert Path(f[1]).parent == sc.image_dir.resolve() and Path(f[1]).is_file()
        with Image.open(f[0]) as im:
            assert im.size == (1024, 576) and im.mode == "RGB"


def test_render_round_refuses_a_missing_training_photo(tmp_path):
    sc, cfg = fake_scene(tmp_path / "scene")
    names, w2c, c2w, K = R.train_cameras(sc, cfg)
    doc = R.place(1, 0.05, names, c2w, K, (sc.width, sc.height), np.full(len(names), 2.0), ed_const(), "/p",
                  place_round=stub_place_round([]))
    for nm in names:                                     # whichever training photo is nearest, it is gone
        os.remove(sc.image_dir / nm)
    with pytest.raises(FileNotFoundError):
        R.render_round(doc, tmp_path / "round_1", rgb_grey, names, c2w, sc.image_dir)


# ---------------------------------------------------------------- pseudo_all

def make_round(td, k, n, W=1024, H=576, repaired=True, size=None):
    rd = td / f"round_{k}"
    (rd / "repaired").mkdir(parents=True, exist_ok=True)
    views = []
    for i in range(n):
        nm = f"r{k}_{i:05d}"
        views.append({"name": nm, "anchor": f"f{i:04d}.png", "w2c": np.eye(4).tolist(), "K": np.eye(3).tolist(),
                      "kappa_proxy": 0.05 * k, "dir_deg": 30.0 * i, "file": f"render/{nm}.png"})
        if repaired:
            Image.new("RGB", size or (W, H)).save(rd / "repaired" / f"{nm}.png")
    doc = {"version": 1, "round": k, "kappa_target": 0.05 * k, "W": W, "H": H, "parent_model": "/p",
           "anchors_tried": n, "anchors_skipped": 0, "views": views}
    (rd / "cams.json").write_text(json.dumps(doc))
    return rd


def test_pseudo_all_is_the_union_of_rounds_1_to_k_with_absolute_repaired_paths(tmp_path):
    make_round(tmp_path, 1, 3)
    make_round(tmp_path, 2, 2)
    make_round(tmp_path, 3, 4)
    p1 = R.pseudo_union(tmp_path, 1)
    p2 = R.pseudo_union(tmp_path, 2)
    assert p1["rounds"] == [1] and len(p1["views"]) == 3
    assert p2["version"] == 1 and p2["rounds"] == [1, 2] and p2["n_views"] == 5 and (p2["W"], p2["H"]) == (1024, 576)
    assert [v["name"] for v in p2["views"]] == ["r1_00000", "r1_00001", "r1_00002", "r2_00000", "r2_00001"]
    for v in p2["views"]:
        assert os.path.isabs(v["file"]) and Path(v["file"]).is_file()
        assert v["file"] == str((tmp_path / f"round_{v['round']}" / "repaired" / f"{v['name']}.png").resolve())
        assert np.array(v["w2c"]).shape == (4, 4) and np.array(v["K"]).shape == (3, 3)
    assert not any(v["round"] == 3 for v in p2["views"])
    assert [s["round"] for s in p2["sources"]] == [1, 2] and all(len(s["cams_sha256"]) == 64 for s in p2["sources"])


def test_pseudo_all_refuses_missing_or_wrong_size_repairs(tmp_path):
    make_round(tmp_path, 1, 2, repaired=False)
    with pytest.raises(FileNotFoundError):
        R.pseudo_union(tmp_path, 1)
    make_round(tmp_path / "b", 1, 2, size=(1280, 720))
    with pytest.raises(ValueError, match="size"):
        R.pseudo_union(tmp_path / "b", 1)


# ---------------------------------------------------------------- shell chain

def test_chain_script_parses():
    r = subprocess.run(["bash", "-n", str(CHAIN)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_dry_run_prints_every_step_in_full_and_writes_nothing(tmp_path):
    env = dict(os.environ, GUESS_OUT_ROOT=str(tmp_path / "out"), CUDA_VISIBLE_DEVICES="")
    r = subprocess.run(["bash", str(CHAIN), "--dry-run", "leave4_s0"], capture_output=True, text=True, env=env, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr
    out = r.stdout
    assert not (tmp_path / "out").exists()
    td = str(tmp_path / "out" / "leave4_s0")
    assert "runs/rvv/owner_room4/models/cur/2063dc2/leave4_s0/model" in out
    for k, tgt in ((1, "0.05"), (2, "0.10"), (3, "0.20")):
        assert f"r{k}_place" in out and f"r{k}_render" in out and f"r{k}_difix" in out and f"r{k}_train" in out
        assert f"place --round {k} --target {tgt}" in out
        assert f"--pseudo-cams {td}/round_{k}/pseudo_all.json --pseudo-weight 0.5 --pseudo-every 3" in out
    assert out.count("difix_run.py --mode ref") == 3
    assert "--size 1024x576 --decode-first-view-only --seed 0" in out and "difix_env.sh" in out
    assert out.count("-m afterframe.recon.train_a2") == 3
    assert f"--init-ckpt {td}/round_2/model" in out                       # round 3 starts from round 2
    assert "--steps 2000 --seed 0" in out and f"--test-list {td}/none.txt" in out and f"--train-list {td}/train_list.txt" in out
    for line in out.splitlines():
        if "afterframe.recon.train_a2" in line:
            assert "--scene /" in line and "--images images" in line   # resolved from the parent's config
    assert "[GPU]" in out and "cam_depth" in out


def test_dry_run_smoke_is_one_round_eight_views_fifty_steps(tmp_path):
    env = dict(os.environ, GUESS_OUT_ROOT=str(tmp_path / "out"))
    r = subprocess.run(["bash", str(CHAIN), "--dry-run", "smoke"], capture_output=True, text=True, env=env, cwd=REPO)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "--max-views 8" in r.stdout and "--steps 50 " in r.stdout and "r2_place" not in r.stdout


def test_chain_refuses_unknown_target(tmp_path):
    r = subprocess.run(["bash", str(CHAIN), "--dry-run", "nope"], capture_output=True, text=True, cwd=REPO,
                       env=dict(os.environ, GUESS_OUT_ROOT=str(tmp_path)))
    assert r.returncode == 2


FAKE_GPU = r'''
import json, os, sys
from pathlib import Path
import numpy as np
from PIL import Image
a = sys.argv[1:]
log = os.environ["FAKE_LOG"]
open(log, "a").write(" ".join(a) + "\n")
def opt(k):
    return a[a.index(k) + 1]
mod = a[1]
if mod == "afterframe.recon.train_a2":
    o = Path(opt("--out")); o.mkdir(parents=True, exist_ok=True)
    assert Path(opt("--pseudo-cams")).is_file() and Path(opt("--init-ckpt"), "ckpt.pt").is_file()
    for f in ("ckpt.pt", "config.json", "metrics.json"):
        (o / f).write_text("{}")
    sys.exit(0)
sub = a[2]
if sub == "cam-depth":
    cfg = json.loads(Path(opt("--model"), "config.json").read_text())
    Path(opt("--out")).write_text(json.dumps({"version": 1, "model": opt("--model"), "size": [256, 144], "rule": "fake",
                                              "names": cfg["train_names"], "depth": [2.0] * len(cfg["train_names"])}))
elif sub == "place":
    k = int(opt("--round")); o = Path(opt("--out")); o.parent.mkdir(parents=True, exist_ok=True)
    views = [{"name": f"r{k}_{i:05d}", "anchor": "a.png", "w2c": np.eye(4).tolist(), "K": np.eye(3).tolist(),
              "kappa_proxy": 0.05, "dir_deg": 0.0, "file": f"render/r{k}_{i:05d}.png"} for i in range(2)]
    o.write_text(json.dumps({"version": 1, "round": k, "kappa_target": float(opt("--target")), "W": 1024, "H": 576,
                             "parent_model": opt("--model"), "anchors_tried": 2, "anchors_skipped": 0, "views": views}))
elif sub == "render":
    rd = Path(opt("--out")).resolve(); (rd / "render").mkdir(parents=True, exist_ok=True)
    doc = json.loads(Path(opt("--cams")).read_text())
    lines = []
    for v in doc["views"]:
        Image.new("RGB", (1024, 576)).save(rd / v["file"])
        lines.append(f"{rd / v['file']}\t{rd / v['file']}\t{rd / 'repaired' / (v['name'] + '.png')}")
    (rd / "difix_jobs.tsv").write_text("\n".join(lines) + "\n")
else:
    sys.exit(f"fake: unexpected {sub}")
'''

FAKE_DIFIX = r'''
import os, sys
from PIL import Image
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write("difix " + " ".join(a) + "\n")
assert "-I" in a and "--mode" in a and a[a.index("--mode") + 1] == "ref"
lines = open(a[a.index("--list") + 1]).read().splitlines()
if os.environ.get("FAKE_DIFIX_DROP"):
    lines = lines[:-1]
trunc = os.environ.get("FAKE_DIFIX_TRUNCATE")
for i, line in enumerate(lines):
    f = line.rstrip("\n").split("\t")
    os.makedirs(os.path.dirname(f[2]), exist_ok=True)
    if trunc and i == len(lines) - 1:                 # a killed save: the PNG header is there, the data is cut short
        Image.new("RGB", (1024, 576), (200, 10, 10)).save(f[2])
        data = open(f[2], "rb").read()
        open(f[2], "wb").write(data[: len(data) // 2])
        continue
    Image.new("RGB", (1024, 576)).save(f[2])
open(a[a.index("--log") + 1], "w").write(os.environ.get("FAKE_DIFIX_LOG", "{}"))
'''


def fake_tools(tmp_path):
    """A python wrapper that fakes the GPU steps (cam-depth, place, render, train_a2) and runs the CPU steps for real,
    plus a Difix environment file whose DIFIX_PY writes blank repaired pictures."""
    (tmp_path / "fake_gpu.py").write_text(FAKE_GPU)
    (tmp_path / "fake_difix.py").write_text(FAKE_DIFIX)
    py = tmp_path / "py"
    py.write_text(f'''#!/bin/bash
if [ "$1" = -m ] && {{ [ "$2" = afterframe.recon.train_a2 ] || {{ [ "$2" = afterframe.guess.render_views ] && case "$3" in cam-depth|place|render) true;; *) false;; esac; }}; }}; then
  exec {PY} {tmp_path}/fake_gpu.py "$@"
fi
exec {PY} "$@"
''')
    py.chmod(0o755)
    dpy = tmp_path / "difix_py"
    dpy.write_text(f'#!/bin/bash\nexec {PY} {tmp_path}/fake_difix.py "$@"\n')
    dpy.chmod(0o755)
    env_file = tmp_path / "difix_env.sh"
    env_file.write_text(f"DIFIX_PY={dpy}\n")
    parent = tmp_path / "parent"
    parent.mkdir()
    (parent / "ckpt.pt").write_text("x")
    (parent / "config.json").write_text(json.dumps({"scene": str(tmp_path / "scene"), "images": "images",
                                                    "train_names": ["a.png", "b.png"], "test_names": ["c.png"]}))
    return py, env_file, parent


def run_chain(tmp_path, py, env_file, parent, target="smoke"):
    env = dict(os.environ, GUESS_OUT_ROOT=str(tmp_path / "out"), GUESS_PY=str(py), GUESS_DIFIX_ENV=str(env_file),
               GUESS_PARENT=str(parent), FAKE_LOG=str(tmp_path / "calls.log"), CUDA_VISIBLE_DEVICES="")
    return subprocess.run(["bash", str(CHAIN), target], capture_output=True, text=True, env=env, cwd=REPO)


def test_chain_runs_end_to_end_with_stubs_and_a_rerun_resumes(tmp_path):
    py, env_file, parent = fake_tools(tmp_path)
    r = run_chain(tmp_path, py, env_file, parent)
    assert r.returncode == 0, r.stdout + r.stderr
    td = tmp_path / "out" / "smoke"
    log1 = (tmp_path / "calls.log").read_text().splitlines()
    assert sum(l.split()[2:3] == ["cam-depth"] for l in log1) == 1 and sum(l.startswith("difix ") for l in log1) == 1
    assert sum("afterframe.recon.train_a2" in l for l in log1) == 1
    assert (td / "train_list.txt").read_text().split() == ["a.png", "b.png"] and (td / "none.txt").read_text() == ""
    assert (td / "round_1" / "model" / "DONE").is_file()
    pa = json.loads((td / "round_1" / "pseudo_all.json").read_text())
    assert pa["rounds"] == [1] and pa["n_views"] == 2
    ch = json.loads((td / "chain.json").read_text())
    assert ch["target"] == "smoke" and ch["settings"]["rounds"] == 1 and ch["settings"]["steps"] == 50
    assert ch["settings"]["max_views"] == 8 and ch["counts"]["rounds"][0]["views"] == 2
    assert ch["counts"]["rounds"][0]["repaired"] == 2 and ch["git_commit"]
    assert {s["step"] for s in ch["seconds"]} >= {"prepare", "cam_depth", "r1_place", "r1_render", "r1_difix", "r1_pseudo", "r1_train"}
    for s in ("prepare", "cam_depth", "r1_place", "r1_render", "r1_difix", "r1_pseudo", "r1_train"):
        assert (td / "done" / s).is_file()
    # rerun: every step is DONE, nothing runs again
    r2 = run_chain(tmp_path, py, env_file, parent)
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert (tmp_path / "calls.log").read_text().splitlines() == log1
    assert r2.stdout.count("DONE already") >= 7
    # resume after a lost step: only that step and the ones after it run
    os.remove(td / "done" / "r1_train")
    r3 = run_chain(tmp_path, py, env_file, parent)
    assert r3.returncode == 0, r3.stdout + r3.stderr
    new = (tmp_path / "calls.log").read_text().splitlines()[len(log1):]
    assert len(new) == 1 and "afterframe.recon.train_a2" in new[0]


def test_chain_stops_without_marker_when_difix_leaves_a_picture_out(tmp_path, monkeypatch):
    py, env_file, parent = fake_tools(tmp_path)
    monkeypatch.setenv("FAKE_DIFIX_DROP", "1")
    r = run_chain(tmp_path, py, env_file, parent)
    assert r.returncode != 0
    td = tmp_path / "out" / "smoke"
    assert (td / "done" / "r1_render").is_file() and not (td / "done" / "r1_difix").exists()
    assert "missing" in (r.stdout + r.stderr)


def test_chain_json_doc(tmp_path):
    make_round(tmp_path, 1, 3)
    (tmp_path / "round_1" / "model").mkdir()
    (tmp_path / "round_1" / "model" / "DONE").write_text("")
    (tmp_path / "steps.tsv").write_text("prepare\t1\t2026-11-14T00:00:00\t2026-11-14T00:00:01\t0\n")
    doc = R.chain_doc(tmp_path, {"target": "smoke", "rounds": 1}, git_commit="abc1234")
    assert doc["target"] == "smoke" and doc["git_commit"] == "abc1234"
    r1 = doc["counts"]["rounds"][0]
    assert r1 == {"round": 1, "kappa_target": 0.05, "anchors_tried": 3, "anchors_skipped": 0, "views": 3, "repaired": 3,
                  "model_done": True}
    assert doc["seconds"] == [{"step": "prepare", "seconds": 1.0, "start": "2026-11-14T00:00:00", "end": "2026-11-14T00:00:01"}]
    assert doc["total_seconds"] == 1.0


# ---------------------------------------------------------------- review 1 fixes: no stale reuse, decoded repairs

def _new_calls(tmp_path, before):
    return (tmp_path / "calls.log").read_text().splitlines()[len(before):]


def test_rerun_of_an_upstream_step_reruns_every_later_step_in_every_later_round(tmp_path):
    py, env_file, parent = fake_tools(tmp_path)
    r = run_chain(tmp_path, py, env_file, parent, target="leave4_s0")
    assert r.returncode == 0, r.stdout + r.stderr
    td = tmp_path / "out" / "leave4_s0"
    log1 = (tmp_path / "calls.log").read_text().splitlines()
    os.remove(td / "done" / "r1_place")                  # round 1 is placed again: nothing downstream may be reused
    r2 = run_chain(tmp_path, py, env_file, parent, target="leave4_s0")
    assert r2.returncode == 0, r2.stdout + r2.stderr
    new = _new_calls(tmp_path, log1)
    for sub in ("place", "render"):
        assert sum(l.split()[2:3] == [sub] for l in new) == 3, new
    assert sum(l.startswith("difix ") for l in new) == 3
    assert sum("afterframe.recon.train_a2" in l for l in new) == 3
    assert not any(l.split()[2:3] == ["cam-depth"] for l in new)      # earlier steps stay done
    assert "r1_render: DONE already" not in r2.stdout and "cam_depth: DONE already" in r2.stdout


def test_a_failed_upstream_rerun_leaves_no_later_marker_behind(tmp_path, monkeypatch):
    py, env_file, parent = fake_tools(tmp_path)
    assert run_chain(tmp_path, py, env_file, parent).returncode == 0
    td = tmp_path / "out" / "smoke"
    os.remove(td / "done" / "r1_render")
    monkeypatch.setenv("FAKE_DIFIX_TRUNCATE", "1")       # the re-render runs, Difix then fails (a half-written picture)
    r = run_chain(tmp_path, py, env_file, parent)
    assert r.returncode != 0
    for s in ("r1_difix", "r1_pseudo", "r1_train"):
        assert not (td / "done" / s).exists(), s
    assert not (td / "round_1" / "model" / "DONE").exists()
    assert (td / "done" / "r1_render").is_file() and (td / "done" / "r1_place").is_file()


def test_render_round_clears_old_render_and_repaired_pictures(tmp_path):
    sc, cfg = fake_scene(tmp_path / "scene")
    names, w2c, c2w, K = R.train_cameras(sc, cfg)
    doc = R.place(1, 0.05, names, c2w, K, (sc.width, sc.height), np.full(len(names), 2.0), ed_const(), "/p",
                  place_round=stub_place_round([]))
    rd = tmp_path / "round_1"
    for sub in ("render", "repaired"):
        (rd / sub).mkdir(parents=True)
        Image.new("RGB", (8, 8)).save(rd / sub / "r1_09999.png")          # left by an earlier placement
        Image.new("RGB", (8, 8)).save(rd / sub / f"{doc['views'][0]['name']}.png")
    (rd / "cams.json").write_text("{}")
    R.render_round(doc, rd, rgb_grey, names, c2w, sc.image_dir)
    assert not (rd / "render" / "r1_09999.png").exists()
    assert not (rd / "repaired").exists() or list((rd / "repaired").iterdir()) == []
    assert (rd / "cams.json").is_file()                                   # only the two picture folders are cleared
    assert sorted(p.name for p in (rd / "render").iterdir()) == sorted(f"{v['name']}.png" for v in doc["views"])


def _truncate(p):
    data = p.read_bytes()
    p.write_bytes(data[: len(data) // 2])


def test_pseudo_union_decodes_every_repair_and_deletes_a_broken_one(tmp_path):
    rd = make_round(tmp_path, 1, 3)
    (tmp_path / "done").mkdir()
    for s in ("r1_render", "r1_difix"):
        (tmp_path / "done" / s).write_text("")
    bad = rd / "repaired" / "r1_00001.png"
    Image.new("RGB", (1024, 576), (200, 10, 10)).save(bad)
    _truncate(bad)
    with pytest.raises(ValueError, match="r1_00001.png"):
        R.pseudo_union(tmp_path, 1)
    assert not bad.exists()                                               # gone, so Difix repairs it again
    assert not (tmp_path / "done" / "r1_difix").exists() and (tmp_path / "done" / "r1_render").is_file()
    assert (rd / "repaired" / "r1_00000.png").is_file()


def test_check_repaired_decodes_deletes_and_names(tmp_path):
    rd = tmp_path / "round_1"
    (rd / "repaired").mkdir(parents=True)
    good, bad, gone = (rd / "repaired" / f"r1_{i:05d}.png" for i in range(3))
    Image.new("RGB", (64, 36)).save(good)
    Image.new("RGB", (64, 36), (9, 200, 9)).save(bad)
    _truncate(bad)
    tsv = rd / "difix_jobs.tsv"
    tsv.write_text("".join(f"/r/{p.name}\t/ref.png\t{p}\n" for p in (good, bad, gone)))
    problems = R.check_repaired(tsv)
    assert len(problems) == 2
    assert any(str(bad) in p for p in problems) and any(str(gone) in p for p in problems)
    assert good.is_file() and not bad.exists()
    tsv.write_text(f"/r/x\t/ref.png\t{good}\n")
    assert R.check_repaired(tsv) == []


def test_chain_deletes_a_truncated_repair_fails_with_its_name_and_a_rerun_repairs_it(tmp_path, monkeypatch):
    py, env_file, parent = fake_tools(tmp_path)
    monkeypatch.setenv("FAKE_DIFIX_TRUNCATE", "1")
    monkeypatch.setenv("FAKE_DIFIX_LOG", '{"run": 1}')
    r = run_chain(tmp_path, py, env_file, parent)
    assert r.returncode != 0
    td = tmp_path / "out" / "smoke"
    bad = td / "round_1" / "repaired" / "r1_00001.png"
    assert str(bad) in (r.stdout + r.stderr)
    assert not bad.exists() and not (td / "done" / "r1_difix").exists()
    monkeypatch.delenv("FAKE_DIFIX_TRUNCATE")
    monkeypatch.setenv("FAKE_DIFIX_LOG", '{"run": 2}')
    r2 = run_chain(tmp_path, py, env_file, parent)
    assert r2.returncode == 0, r2.stdout + r2.stderr
    with Image.open(bad) as im:
        im.load()
    logs = sorted(p.name for p in (td / "round_1").glob("difix_log*.json"))
    assert len(logs) == 2 and "difix_log.json" in logs                    # the earlier log is kept beside the new one
    assert json.loads((td / "round_1" / "difix_log.json").read_text()) == {"run": 2}
    old = [p for p in logs if p != "difix_log.json"][0]
    assert json.loads((td / "round_1" / old).read_text()) == {"run": 1}
