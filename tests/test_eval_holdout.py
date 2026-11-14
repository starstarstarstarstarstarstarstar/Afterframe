"""Hold-out evaluator (afterframe/eval/holdout.py) and the two keywords it adds to curves.masked_scores / run_scene.score_own_core.
CPU only, synthetic planes and cameras in the style of tests/test_eval_refgeom.py; no real scene is opened here (the live known
answers - frozen fold inputs, native PSNR, photo / shift / wrong-pose controls - run through `holdout check` and the GPU queue)."""
import hashlib
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
import pytest
import torch

from afterframe.eval import align, curves as C, holdout as HO, metrics as M, render_files as RF, run_scene as R
from afterframe.eval.nulls import FloorNull, PhotoMethod
from afterframe.eval.run_scene import CHECK_METHODS, VARIANTS, _nudged
from afterframe.methods.base import Method

W, H, PLANE_Z = 64, 48, 5.0
K = np.array([[60.0, 0, W / 2], [0, 60.0, H / 2], [0, 0, 1]])
ALL = [f"frame_{i:05d}.jpg" for i in range(1, 1601)]
MEAN = [0.5, 0.45, 0.4]


def tex(x, y):
    return 0.5 + 0.25 * torch.sin(1.3 * x + 0.5 * y) + 0.2 * torch.cos(0.7 * x - 1.1 * y)


def w2c_at(x, y=0.0, z=0.0):
    c2w = np.eye(4)
    c2w[:3, 3] = [x, y, z]
    return np.linalg.inv(c2w)


class PlaneModel(Method):
    """A differentiable toy model: the textured plane z = PLANE_Z, ray-cast in torch so gradients reach the camera."""
    differentiable = True

    def __init__(self, centres, gain=1.0, dtype=torch.float32):
        self.train_names = [f"t{i}" for i in range(len(centres))]
        self.train_c2w = np.stack([np.linalg.inv(w2c_at(*c)) for c in centres])
        self.gain, self.dtype = torch.tensor([gain], dtype=torch.float32), dtype

    def tensors(self):
        return {"gain": self.gain}

    def render(self, K_, w2c, width, height):
        Kt = (K_ if isinstance(K_, torch.Tensor) else torch.from_numpy(np.asarray(K_))).double()
        T = (w2c if isinstance(w2c, torch.Tensor) else torch.from_numpy(np.asarray(w2c))).double()
        c2w = torch.linalg.inv(T)
        v, u = torch.meshgrid(torch.arange(int(height)) + 0.5, torch.arange(int(width)) + 0.5, indexing="ij")
        d = torch.stack([(u - Kt[0, 2]) / Kt[0, 0], (v - Kt[1, 2]) / Kt[1, 1], torch.ones_like(u)], -1).double()
        dw, o = d @ c2w[:3, :3].T, c2w[:3, 3]
        p = o + dw * ((PLANE_Z - o[2]) / dw[..., 2])[..., None]
        g = (tex(p[..., 0], p[..., 1]) * self.gain.double()).clamp(0, 1)
        return {"rgb": torch.stack([g, 0.9 * g, 0.8 * g], -1).to(self.dtype), "alpha": torch.ones(int(height), int(width), dtype=self.dtype)}


class Refuser(Method):
    """A dimmer picture that refuses (claimed False) the left third and is half transparent."""
    differentiable = False

    def __init__(self, inner):
        self.inner, self.train_names, self.train_c2w = inner, inner.train_names, inner.train_c2w

    def render(self, K_, w2c, width, height):
        r = self.inner.render(K_, w2c, width, height)
        cl = torch.ones(height, width, dtype=torch.bool)
        cl[:, : width // 3] = False
        return {"rgb": r["rgb"].detach() * 0.9, "alpha": r["alpha"].detach() * 0.7, "claimed": cl}


class Scene:
    """The part of colmap_scene.ColmapScene that holdout uses."""

    def __init__(self, files, w2c, root):
        self.names, self.w2c, self.K = list(files), np.stack(w2c), np.stack([K] * len(files))
        self.width, self.height, self.root, self.image_dir = W, H, Path(root), Path(root) / "images"

    def index(self, n):
        return self.names.index(n)


# ---------------------------------------------------------------------------------------------- lists, blocks, tripwire
@pytest.mark.parametrize("held", [2, 3, 4])
def test_fold_lists_counts_disjoint_gaps_at_fixed_fractions(held):
    L = HO.fold_lists(ALL, held)
    num = HO.frame_number
    assert {k: len(v) for k, v in L.items()} == {"train": 344, "off": 200, "gap": 112, "on": 86}
    assert sum(len(set(v)) for v in L.values()) == len(set().union(*L.values())) == 742                    # disjoint
    assert all(HO.clip_index(n) != 1 for v in L.values() for n in v)                                     # clip 1 is never used
    assert L["off"] == [n for n in ALL if HO.clip_index(n) == held and num(n) % 2 == 1]
    assert all(num(n) % 2 == 1 for n in L["train"]) and all(num(n) % 2 == 0 for n in L["on"])
    for c in (2, 3, 4):
        if c == held:
            continue
        n0 = (c - 1) * 400
        g = sorted(num(n) for n in L["gap"] if HO.clip_index(n) == c)
        assert g == list(range(n0 + 93, n0 + 109)) + list(range(n0 + 185, n0 + 217)) + list(range(n0 + 297, n0 + 305))
        assert [round((float(np.mean(r)) - n0) / 400, 2) for r in (g[:16], g[16:48], g[48:])] == [0.25, 0.5, 0.75]
        even_out = [n for n in ALL if HO.clip_index(n) == c and num(n) % 2 == 0 and num(n) not in set(g)]
        assert [n for n in L["on"] if HO.clip_index(n) == c] == even_out[::4]
        assert not {num(n) for n in L["train"]} & set(g)
    assert HO.fold_lists(ALL[::-1], held) == L                                                             # the order given does not matter
    assert HO.test_views(L) == sorted(L["off"] + L["gap"] + L["on"], key=num)
    with pytest.raises(ValueError):
        HO.fold_lists(ALL, 1)


def test_lists_are_written_in_the_frozen_byte_format(tmp_path):
    L = HO.fold_lists(ALL, 4)
    sha = HO.write_lists(L, tmp_path / "lists")
    for k in ("train", "off", "gap", "on", "test"):
        b = (tmp_path / "lists" / f"{k}.txt").read_bytes()
        assert b.endswith(b".jpg\n") and hashlib.sha256(b).hexdigest() == sha[k]
    assert sha["train"] == HO.sha256_lines(L["train"]) == HO.sha256_file(tmp_path / "lists" / "train.txt")
    assert HO.read_fold_lists(tmp_path) == L


def test_a_test_photo_in_the_train_list_is_refused(tmp_path):
    L = HO.fold_lists(ALL, 4)
    test = HO.test_views(L)
    bad = dict(L, train=L["train"] + [L["gap"][0]])
    with pytest.raises(HO.Leak):
        HO.view_types(bad)
    with pytest.raises(HO.Leak):
        HO.refuse_overlap(bad["train"], test)
    with pytest.raises(HO.Leak):                                         # refused before any file is opened or written
        HO.build_masks(None, tmp_path / "none", bad["train"], test, tmp_path / "m", device="cpu")
    with pytest.raises(HO.Leak):
        HO.score_fold(None, "f", bad, {}, tmp_path / "none", tmp_path / "s", device="cpu")
    assert not (tmp_path / "m").exists() and not (tmp_path / "s").exists()
    with pytest.raises(HO.Leak, match="test photo"):                     # a model that trained on a held-out view
        HO.check_arm_lists(L["train"] + L["off"][:1], L["train"], test, "run")
    with pytest.raises(HO.Leak, match="outside"):                        # ... or on anything outside the fold's train list
        HO.check_arm_lists(L["train"] + ["frame_00001.jpg"], L["train"], test, "run")
    info = HO.check_arm_lists(ALL, L["train"], test, "all-photo build", oracle=True)
    assert info["trained_on_test_views"] == 398 and info["oracle"] and not info["leaky"]
    assert HO.check_arm_lists(L["train"], L["train"], test, "clean")["trained_outside_train_list"] == 0


def test_time_blocks_have_equal_duration_whatever_the_frame_rate():
    ts = {f"a{i}": (0, i / 30) for i in range(300)} | {f"b{i}": (1, i / 15) for i in range(300)}       # 1/30 s and 1/15 s per frame
    b = HO.time_blocks(list(ts), ts, 3.0)
    ca, cb = Counter(b[f"a{i}"] for i in range(300)), Counter(b[f"b{i}"] for i in range(300))
    assert sorted(ca.values()) == [30, 90, 90, 90] and sorted(cb.values()) == [30] + [45] * 6       # 3 s = 90 frames or 45 frames
    assert not set(ca) & set(cb)                                                                      # a block never spans two clips
    for blk in set(b.values()):
        t = [ts[n][1] for n in b if b[n] == blk]
        assert max(t) - min(t) < 3.0
    assert b["a89"] != b["a90"] and b["b44"] != b["b45"]
    assert HO.time_blocks(["a100"], ts, 3.0)["a100"] == b["a100"]                                     # not anchored on the views asked for
    assert len(set(HO.time_blocks(list(ts), ts, 2.0).values())) == 5 + 10


# ---------------------------------------------------------------------------------------------- fold scene, fold depth
def _colmap(dirp, files, w2c, points, tracks=None):
    """A COLMAP model (PINHOLE W x H, f 60) written as text and converted by pycolmap. tracks: point -> image indices (may repeat)."""
    import tempfile

    import pycolmap

    from afterframe.ingest.normalise import _quat_wxyz
    obs, tr = {i: [] for i in range(len(files))}, {j: [] for j in range(len(points))}
    for j, imgs in (tracks or {}).items():
        for i in imgs:
            tr[j].append((i + 1, len(obs[i])))
            obs[i].append((1.0, 1.0, j + 1))
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "cameras.txt").write_text(f"1 PINHOLE {W} {H} 60 60 {W / 2} {H / 2}\n")
        with open(td / "images.txt", "w") as f:
            for i, n in enumerate(files):
                q, t = _quat_wxyz(w2c[i][:3, :3]), w2c[i][:3, 3]
                f.write(f"{i + 1} " + " ".join(f"{float(x):.17g}" for x in (*q, *t)) + f" 1 {n}\n")
                f.write(" ".join(f"{x} {y} {p}" for x, y, p in obs[i]) + "\n")
        with open(td / "points3D.txt", "w") as f:
            for j, p in enumerate(points):
                f.write(f"{j + 1} {p[0]:.17g} {p[1]:.17g} {p[2]:.17g} 9 9 9 0 " + " ".join(f"{i} {k}" for i, k in tr[j]) + "\n")
        dirp.mkdir(parents=True)
        pycolmap.Reconstruction(str(td)).write_binary(str(dirp))


def test_write_fold_scene_keeps_points_two_train_photos_see_and_leaves_cameras_alone(tmp_path):
    from PIL import Image

    from afterframe.ingest.colmap_scene import load_colmap_scene
    files = [f"frame_{i:05d}.png" for i in range(1, 5)]
    w2c = np.stack([w2c_at(x) for x in (0.0, 0.2, -0.2, 0.4)])
    pts = np.array([[0, 0, 5.0], [0.3, 0.1, 5], [-0.3, 0.2, 5], [0.1, -0.2, 5], [0.5, 0.5, 5], [40, 0, 5]])
    # seen by: two train photos | one train photo twice | one train + one other | two train + one other | others only | two train, off-picture
    tracks = {0: [0, 1], 1: [0, 0], 2: [0, 3], 3: [0, 1, 2], 4: [2, 3], 5: [0, 1]}
    _colmap(tmp_path / "sfm/sparse/0", ["c01/" + f for f in files], w2c, pts, tracks)       # the solve's names carry a camera folder
    ref = tmp_path / "ref"
    _colmap(ref / "sparse/0", files, w2c, pts[::-1])                                         # undistorted model: renumbered, no tracks
    (ref / "images").mkdir()
    for f, c in zip(files, [(200, 100, 50), (100, 200, 150), (0, 0, 0), (255, 255, 255)]):
        Image.new("RGB", (W, H), c).save(ref / "images" / f)
    info = HO.write_fold_scene(ref, tmp_path / "sfm/sparse/0", files[:2], tmp_path / "fold")
    assert info == {"points_joint": 6, "points_with_2_train_obs": 3, "dropped_no_colour_sample": 1, "points_kept": 2}
    a, b = load_colmap_scene(ref, "images"), load_colmap_scene(tmp_path / "fold", "images")
    assert b.names == a.names and np.array_equal(a.w2c, b.w2c) and np.array_equal(a.K, b.K)   # cameras unchanged, all four still there
    assert sorted(map(tuple, b.points.round(9).tolist())) == sorted(map(tuple, pts[[0, 3]].tolist()))
    assert (b.points_rgb == np.array([150, 150, 100])).all()                                 # the mean of the two TRAIN photos only
    assert (tmp_path / "fold/images").resolve() == (ref / "images").resolve()
    with pytest.raises(FileExistsError):                                                     # a fold folder is never overwritten
        HO.write_fold_scene(ref, tmp_path / "sfm/sparse/0", files[:2], tmp_path / "fold")


def test_fold_depth_marks_maps_whose_chunk_held_a_left_out_frame(tmp_path):
    names = np.array([f"n{i}" for i in range(10)])
    inv = np.random.default_rng(0).random((10, 2, 3)).astype(np.float16)
    rel = np.ones(10, bool)
    rel[1] = False
    np.savez(tmp_path / "aligned.npz", names=names, inv=inv, reliable=rel)
    np.savez(tmp_path / "ff.npz", names=names, chunks=np.array([[0, 4], [3, 7], [6, 10]]))
    train = ["n0", "n1", "n5", "n6", "n7", "n9"]
    info = HO.fold_depth(tmp_path / "aligned.npz", tmp_path / "ff.npz", train, ["n8"], tmp_path / "fold.npz")
    z = np.load(tmp_path / "fold.npz")
    assert [str(n) for n in z["names"]] == train and np.array_equal(z["inv"], inv[[0, 1, 5, 6, 7, 9]])
    assert z["reliable"].tolist() == [True, False, True, False, False, False]                # n6, n7, n9 shared a chunk with n8
    assert info == {"train_photos": 6, "reliable_in_source": 5, "marked_unreliable_chunk_held_left_out_clip": 3, "reliable_in_fold_file": 2}
    with pytest.raises(HO.Leak):
        HO.fold_depth(tmp_path / "aligned.npz", tmp_path / "ff.npz", train, ["n5"], tmp_path / "x.npz")


def test_only_dev_material_is_opened(tmp_path):
    for bad in (tmp_path, HO.ROOT / "runs/sealed/x", HO.ROOT / "data/mipnerf360/garden", HO.ROOT / "runs"):
        with pytest.raises(SystemExit) as e:
            HO.refuse_unless_allowed(bad)
        assert e.value.code == 2
    HO.refuse_unless_allowed(HO.ROOT / "runs/make/anything/prepared")
    HO.refuse_unless_allowed(HO.ROOT / "runs/rvv/owner_room4/scenes/leave4")


def test_outputs_are_fenced_and_fold_lists_never_replaced(tmp_path):
    for bad in ("runs/make/owner_room4/x", "data/anything", "third_party/gsplat/out", "runs/make"):
        with pytest.raises(SystemExit) as e:
            HO.refuse_out(HO.ROOT / bad)
        assert e.value.code == 2
    assert HO.refuse_out(tmp_path / "new", fresh=True) == (tmp_path / "new").resolve()
    (tmp_path / "f").mkdir()
    HO.write_lists(HO.fold_lists(ALL, 4), tmp_path / "f" / "lists")
    HO.refuse_out(tmp_path / "f")                                        # an existing folder is fine for refdepth / masks / score
    with pytest.raises(SystemExit):                                      # ... but `lists` / `scene` never replace fold lists
        HO.refuse_out(tmp_path / "f", fresh=True)
    with pytest.raises(SystemExit):                                      # the command line runs the fence before any work
        HO.main(["masks", "--scene", "x", "--depth", "x", "--train", "x", "--test", "x", "--out", str(HO.ROOT / "data/x")])


def _cfg(scene, **kw):
    return dict({"scene": str(scene), "depth_inv": None, "depth_prior": None, "init_points": None, "from_run": None}, **kw)


def test_arm_inputs_tripwire_reads_what_a_run_trained_from(tmp_path):
    base = tmp_path / "frozen"
    scene = base / "scenes" / "leave4"
    (scene).mkdir(parents=True)
    for f in ("depth_clean/leave4/clean.npz", "depth_clean/leave2/clean.npz", "depth_oracle/leave4/oracle.npz"):
        (base / f).parent.mkdir(parents=True, exist_ok=True)
        (base / f).write_bytes(f.encode())
    man = base / "INPUTS.json"
    files = {f: hashlib.sha256(f.encode()).hexdigest() for f in ("depth_clean/leave4/clean.npz", "depth_clean/leave2/clean.npz")}
    man.write_text(json.dumps({"files": files}))
    clean = HO.check_arm_inputs(_cfg(scene), scene, "stock", manifest=man)
    assert clean["inputs_leaky"] == [] and clean["inputs"]["depth_inv"] is None
    ok = HO.check_arm_inputs(_cfg(scene, depth_inv=str(base / "depth_clean/leave4/clean.npz")), scene, "cur", manifest=man)
    assert ok["inputs_leaky"] == [] and ok["inputs_manifest"] == str(man.resolve())
    bad = {"another scene": _cfg(base / "scenes" / "prepared"), "a warm start": _cfg(scene, from_run="runs/x"),
           "not listed": _cfg(scene, depth_inv=str(base / "depth_oracle/leave4/oracle.npz")),
           "another fold's file": _cfg(scene, depth_prior=str(base / "depth_clean/leave2/clean.npz")),
           "outside the manifest": _cfg(scene, init_points=str(tmp_path / "elsewhere.ply"))}
    for why, cfg in bad.items():
        with pytest.raises(HO.Leak):
            HO.check_arm_inputs(cfg, scene, why, manifest=man)
        assert HO.check_arm_inputs(cfg, scene, why, leaky=True, manifest=man)["inputs_leaky"]   # declared: allowed, and recorded
    (base / "depth_clean/leave4/clean.npz").write_bytes(b"changed")                               # same path, other content
    with pytest.raises(HO.Leak, match="not a frozen input"):
        HO.check_arm_inputs(_cfg(scene, depth_inv=str(base / "depth_clean/leave4/clean.npz")), scene, "cur", manifest=man)
    with pytest.raises(HO.Leak, match="cannot be checked"):                                        # no manifest: a file input is refused
        HO.check_arm_inputs(_cfg(scene, depth_inv=str(base / "depth_clean/leave2/clean.npz")), scene, "cur")
    assert HO.check_arm_inputs(_cfg(scene), scene, "stock")["inputs_leaky"] == []                 # ... a run without one is fine


def test_n1_depth_never_comes_from_an_oracle_or_leaky_arm():
    clean = {"oracle": False, "leaky": False, "trained_on_test_views": 0, "trained_outside_train_list": 0, "inputs_leaky": []}
    info = {"stock": clean, "all3": dict(clean, oracle=True, trained_on_test_views=398), "bridge": dict(clean, leaky=True),
            "sly": dict(clean, trained_on_test_views=3), "wide": dict(clean, trained_outside_train_list=1),
            "fed": dict(clean, inputs_leaky=["depth_inv x is not a frozen input of fold leave4"])}
    assert HO.check_n1_source("stock", info) is clean
    for name in ("all3", "bridge", "sly", "wide", "fed"):
        with pytest.raises(HO.Leak, match="N1"):
            HO.check_n1_source(name, info)
    with pytest.raises(ValueError, match="no arm"):
        HO.check_n1_source("missing", info)


# ---------------------------------------------------------------------------------------------- the two keywords
def test_masked_scores_want_keyword():
    g = torch.Generator().manual_seed(0)
    gt = torch.rand(H, W, 3, generator=g)
    pred = (gt + 0.1 * torch.randn(H, W, 3, generator=g)).clamp(0, 1)
    mask = torch.zeros(H, W, dtype=torch.bool)
    mask[8:40, 10:50] = True
    claimed = torch.ones(H, W, dtype=torch.bool)
    claimed[:, :20] = False
    full = C.masked_scores(pred, gt, mask, claimed, MEAN)
    comp = C.composite(pred, gt, mask, claimed, MEAN)                    # the body of before, written out
    assert full == {"psnr": M.masked_psnr(comp, gt, mask)[0], "ssim": M.masked_ssim(comp, gt, mask)[0],
                    "lpips": M.masked_lpips(comp, gt, mask)[0], "n_pixels": int(mask.sum())}
    assert C.masked_scores(pred, gt, mask, claimed, MEAN, want=("psnr", "ssim", "lpips")) == full
    lean = C.masked_scores(pred, gt, mask, claimed, MEAN, want=("psnr",))
    assert lean["psnr"] == full["psnr"] and lean["n_pixels"] == full["n_pixels"] and math.isnan(lean["ssim"]) and math.isnan(lean["lpips"])
    only = C.masked_scores(pred, gt, mask, claimed, MEAN, want=("lpips",))
    assert only["lpips"] == full["lpips"] and only["psnr"] == full["psnr"] and math.isnan(only["ssim"])
    with pytest.raises(ValueError):
        C.masked_scores(pred, gt, mask, want=("psnr", "fid"))
    empty = C.masked_scores(pred, gt, torch.zeros(H, W, dtype=torch.bool), want=("psnr",))
    assert empty["n_pixels"] == 0 and math.isnan(empty["psnr"])


# The function below is score_own_core as it stood BEFORE the two keywords (git 2063dc2, afterframe/eval/run_scene.py lines 364-426),
# pasted by script, renamed, not edited: the defaults of the edited function must give its output byte for byte.
def _reference_score_own_core(test, K_of, w2c_of, load_photo, geo_of, methods, sim, mean_rgb, dev, size, pick, strip_cb=None, sink=None, files=None):
    """Score `methods` (name -> Method, all in ONE frame, the method's own) at the REFERENCE test poses moved into that
    frame by `sim` (align.ref_pose_in_method_frame; models are never transformed). K is the reference camera's.
    Same variants (raw / colour / refined) and same masks machinery as the reference-camera path. -> records.
    step 52b: `sink` (render_files.RenderWriter) also writes every render of record as files; `files` (render_files.RenderReader)
    replaces the models: raw / refined / alpha / claimed come from the files, nothing is rendered or nudged, `methods`, `sim`,
    `K_of`, `w2c_of` are unused (None)."""
    H, W = size
    records = []
    names = tuple(files.methods) if files is not None else tuple(methods)
    for ti, name in enumerate(test):
        g = geo_of(name)
        photo = load_photo(name).to(dev)
        masks = {k: v.to(dev) for k, v in C.image_masks(g["observed"], g["novelty_deg"], g["unknown"]).items()}
        counted = C.counting_masks(masks)
        if files is None:
            K, w2c = K_of(name), align.ref_pose_in_method_frame(sim, w2c_of(name))
        rec = {"image": name, "counted": counted,
               "frac": {k: float(masks[k].float().mean()) for k in C.MASK_ORDER + ("unobserved", "unknown")},
               "methods": {}, "unobserved": {}, "whole_psnr": {}, "pose_info": {}}
        keep = {}
        for mname in names + CHECK_METHODS:
            fr = None
            if files is not None and mname not in CHECK_METHODS:
                fr = files.load(mname, name, dev)
                raw, claimed, alpha = fr["raw"], fr["claimed"], fr["alpha"]
                diff = files.methods[mname].differentiable
            else:
                m = PhotoMethod(photo) if mname == "check_photo" else PhotoMethod(photo.clone(), 2) if mname == "check_shift2" else methods[mname]
                r0 = m.render(K, w2c, W, H) if files is None else m.render(None, None, W, H)
                raw = r0["rgb"].detach().float().clamp(0, 1)
                claimed = r0.get("claimed", torch.ones(raw.shape[:2], dtype=torch.bool, device=dev))
                alpha = r0["alpha"].detach()
                diff = m.differentiable
            imgs = {"raw": raw}
            if mname in CHECK_METHODS:
                variants = ("raw",)
            else:
                variants = VARIANTS
                Mx, bx = align.fit_colour(raw, photo)
                imgs["colour"] = align.apply_colour(raw, Mx, bx)
                pr = pinfo = None
                if diff:
                    pr, pinfo = (fr["refined"], fr["pose_info"]) if fr is not None else _nudged(m, K, w2c, photo, W, H)
                    M2, b2 = align.fit_colour(pr, photo)
                    imgs["refined"] = align.apply_colour(pr, M2, b2)
                    rec["pose_info"][mname] = {k: pinfo[k] for k in ("rot_deg", "trans_frac_extent", "loss_start", "loss_best")}
                else:
                    imgs["refined"] = imgs["colour"]
                if sink is not None:
                    sink.add(mname, name, raw, claimed, alpha, pr, pinfo, bool(diff))
            rec["methods"][mname], rec["unobserved"][mname], rec["whole_psnr"][mname] = {}, {}, {}
            for v in variants:
                rec["methods"][mname][v] = {k: C.masked_scores(imgs[v], photo, masks[k], claimed, mean_rgb) for k in counted if k in C.MASK_ORDER}
                rec["unobserved"][mname][v] = C.unobserved_numbers(imgs[v], photo, masks["unobserved"], claimed, alpha)
                rec["whole_psnr"][mname][v] = M.masked_psnr(imgs[v], photo, torch.ones_like(masks["observed"]))[0]
            if name in pick and mname in ("a1", "floor"):
                keep[mname] = imgs
        if name in pick and strip_cb is not None:
            strip_cb(name, photo, keep.get("a1", keep.get("floor")), g, K, w2c)
        records.append(rec)
        print(f"[{ti + 1}/{len(test)}] {name} counted={counted}", flush=True)
    return records


def _geo(tiny=False):
    """Masks with four novelty bands, unobserved and unknown pixels (tiny: 30 observed pixels, under the 2 % counting rule)."""
    nov = np.full((H, W), np.nan, np.float32)
    if tiny:
        nov[0, :30] = 2.0
    else:
        nov[:, :16], nov[:, 16:32], nov[:, 32:52], nov[:24, 52:60] = 2.0, 10.0, 20.0, 40.0
    unknown = np.zeros((H, W), bool)
    unknown[40:, 56:] = True
    return {"observed": np.isfinite(nov), "novelty_deg": nov, "unknown": unknown}


def _case(methods=("floor", "model", "refuser"), geo=_geo):
    centres = [(-0.4, 0, 0), (0.0, 0, 0), (0.4, 0, 0), (0.2, 0.3, 0)]
    model, truth = PlaneModel(centres, gain=0.85), PlaneModel(centres)
    w2c = {"v0.png": w2c_at(0.15, 0.05), "v1.png": w2c_at(-0.25, -0.1)}
    photos = {n: truth.render(K, w2c[n], W, H)["rgb"].detach() for n in w2c}
    every = {"floor": FloorNull(model.train_names, model.train_c2w, MEAN), "model": model, "refuser": Refuser(model)}
    return dict(test=list(w2c), K_of=lambda n: K, w2c_of=lambda n: w2c[n], load_photo=lambda n: photos[n], geo_of=lambda n: geo(),
                methods={k: every[k] for k in methods}, sim=align.Sim3(1.0, np.eye(3), np.zeros(3)), mean_rgb=MEAN, dev="cpu",
                size=(H, W), pick=[])


@pytest.fixture(scope="module")
def runs():
    dump = lambda r: json.dumps(r, allow_nan=True)
    return {"before": dump(_reference_score_own_core(**_case())), "default": dump(R.score_own_core(**_case())),
            "full": R.score_own_core(**_case(), view_masks=("observed", "band0")),
            "lean": R.score_own_core(**_case(), view_masks=("observed",), lean=True)}


def test_score_own_core_defaults_reproduce_the_output_of_before(runs):
    assert runs["default"] == runs["before"]
    rec = json.loads(runs["default"])[0]
    assert "view" not in rec and set(rec["pose_info"]) == {"model"}                          # the nudge ran, and no key was added
    assert rec["counted"] == ["band0", "band1", "band2", "band3", "primary"]
    assert all(not math.isnan(s[k]) for m in ("floor", "model", "refuser") for v in VARIANTS
               for s in rec["methods"][m][v].values() for k in ("psnr", "ssim", "lpips"))


def test_view_masks_score_whole_masks_and_change_nothing_else(runs):
    full = runs["full"]
    assert json.dumps([{k: v for k, v in r.items() if k != "view"} for r in full], allow_nan=True) == runs["default"]
    c = _case()
    for i, n in enumerate(c["test"]):
        photo, masks = c["load_photo"](n), C.image_masks(**_geo())
        for mname in ("floor", "refuser"):
            r0 = c["methods"][mname].render(K, c["w2c_of"](n), W, H)
            raw = r0["rgb"].detach().float().clamp(0, 1)
            for mk in ("observed", "band0"):
                assert full[i]["view"][mname]["raw"][mk] == C.masked_scores(raw, photo, masks[mk], r0["claimed"], MEAN)
        assert set(full[i]["view"]) == {"floor", "model", "refuser"} | set(CHECK_METHODS)
        assert full[i]["view"]["check_photo"]["raw"]["observed"]["psnr"] == float("inf")
    with pytest.raises(ValueError):
        R.score_own_core(**_case(("floor",)), view_masks=("observd",))
    # whatever the 2 % counting rule says: 30 observed pixels count in no band, yet the observed view mask is scored
    tiny = R.score_own_core(**_case(("floor",), lambda: _geo(tiny=True)), view_masks=("observed", "band3"))
    assert tiny[0]["counted"] == [] and tiny[0]["methods"]["floor"]["raw"] == {}
    assert tiny[0]["view"]["floor"]["raw"]["observed"]["n_pixels"] == 30
    assert tiny[0]["view"]["floor"]["raw"]["band3"]["n_pixels"] == 0 and math.isnan(tiny[0]["view"]["floor"]["raw"]["band3"]["psnr"])
    with pytest.raises(ValueError, match="never-filmed"):                                     # lean = the evaluator's path: fidelity only
        R.score_own_core(**_case(("floor",)), view_masks=("observed", "unobserved"), lean=True)
    diag = R.score_own_core(**_case(("floor",)), view_masks=("observed", "unobserved"))        # lean=False: a diagnostic, allowed
    assert diag[0]["view"]["floor"]["raw"]["unobserved"]["n_pixels"] == int(C.image_masks(**_geo())["unobserved"].sum()) > 0


def test_lean_equals_the_full_path_on_shared_fields(runs):
    full, lean = runs["full"], runs["lean"]
    assert R.LEAN_FULL == ("observed", "primary", "band0")
    for rf, rl in zip(full, lean):
        assert all(rf[k] == rl[k] for k in ("image", "counted", "frac", "unobserved", "whole_psnr", "pose_info"))
        for m in rf["methods"]:
            for v in rf["methods"][m]:
                assert set(rl["methods"][m][v]) == set(rf["methods"][m][v])
                for mk, s in rf["methods"][m][v].items():
                    got = rl["methods"][m][v][mk]
                    assert got["psnr"] == s["psnr"] and got["n_pixels"] == s["n_pixels"]
                    if mk in R.LEAN_FULL:
                        assert got == s
                    else:
                        assert math.isnan(got["ssim"]) and math.isnan(got["lpips"])           # not computed, and it says so
                assert rl["view"][m][v]["observed"] == rf["view"][m][v]["observed"]
        for m in ("floor", "refuser"):                                                       # no camera steps: refined is the colour result
            assert rl["methods"][m]["refined"] == rl["methods"][m]["colour"] and rl["methods"][m]["refined"] is not rl["methods"][m]["colour"]
        assert rl["methods"]["model"]["refined"] != rl["methods"]["model"]["colour"]         # a nudged method is still nudged


# ---------------------------------------------------------------------------------------------- adapters
class Const(Method):
    differentiable = False

    def __init__(self, value=0.3):
        self.value, self.train_names, self.train_c2w, self.calls = value, ["a"], np.eye(4)[None], []

    def render(self, K_, w2c, width, height):
        self.calls.append((np.asarray(K_), width, height))
        return {"rgb": torch.full((height, width, 3), self.value), "alpha": torch.full((height, width), 0.6)}


class Checker(Const):
    def render(self, K_, w2c, width, height):
        v, u = torch.meshgrid(torch.arange(height), torch.arange(width), indexing="ij")
        c = ((u + v) % 2).float()
        return {"rgb": c[..., None].expand(height, width, 3).contiguous(), "alpha": c, "claimed": c > 0.5}


def test_supersampled_constant_checkerboard_and_camera():
    inner = Const()
    s = HO.Supersampled(inner, 2)
    out = s.render(K, np.eye(4), W, H)
    assert out["rgb"].shape == (H, W, 3) and torch.allclose(out["rgb"], torch.full((H, W, 3), 0.3))     # a constant stays constant
    assert torch.allclose(out["alpha"], torch.full((H, W), 0.6)) and "claimed" not in out
    K2, w2, h2 = inner.calls[0]
    assert (w2, h2) == (2 * W, 2 * H) and np.allclose(K2, np.diag([2, 2, 1.0]) @ K)                    # the same camera, twice the pixels
    ch = HO.Supersampled(Checker(), 2).render(K, np.eye(4), W, H)
    assert torch.allclose(ch["rgb"], torch.full((H, W, 3), 0.5)) and torch.allclose(ch["alpha"], torch.full((H, W), 0.5))   # 2x checkerboard averages
    assert ch["claimed"].all() and ch["claimed"].dtype == torch.bool
    assert s.differentiable is False and s.train_names == ["a"] and s.scene_extent() == inner.scene_extent()
    truth = PlaneModel([(0, 0, 0), (1, 0, 0)], dtype=torch.float64)                                    # a smooth picture: the average of the
    one, two = truth.render(K, w2c_at(0.1), W, H)["rgb"], HO.Supersampled(truth, 2).render(K, w2c_at(0.1), W, H)["rgb"]   # 2x render = the 1x render
    assert float((one - two).abs().max()) < 2e-3
    assert torch.allclose(HO.scale_K(torch.from_numpy(K), 2), torch.from_numpy(np.diag([2, 2, 1.0]) @ K))
    with pytest.raises(ValueError):
        HO.Supersampled(inner, 1.5)


def test_supersampled_gradients_match_finite_differences():
    s = HO.Supersampled(PlaneModel([(0, 0, 0), (1, 0, 0)], dtype=torch.float64), 2)
    assert s.differentiable and set(s.tensors()) == {"gain"}
    W0 = torch.from_numpy(w2c_at(0.1, -0.05))
    wgt = torch.linspace(0.5, 1.5, H * W * 3, dtype=torch.float64).reshape(H, W, 3)
    loss = lambda p: (s.render(K, align.delta_pose(p, 1.0) @ W0, W, H)["rgb"] * wgt).sum()
    p = torch.tensor([0.01, -0.02, 0.015, 0.03, -0.01, 0.02], dtype=torch.float64, requires_grad=True)
    g, = torch.autograd.grad(loss(p), p)
    for i in range(6):
        d = torch.zeros(6, dtype=torch.float64)
        d[i] = 1e-6
        fd = float(loss(p.detach() + d) - loss(p.detach() - d)) / 2e-6
        assert abs(fd - float(g[i])) <= 1e-5 * max(1.0, abs(fd)), (i, fd, float(g[i]))
    assert float(g.abs().min()) > 1e-3


def test_wrong_pose_control_and_no_nudge():
    truth = PlaneModel([(0, 0, 0), (1, 0, 0)])
    poses = [w2c_at(0.1 * i) for i in range(6)]
    wp = HO.WrongPose(truth, poses, shift=2)
    assert torch.equal(wp.render(K, poses[1], W, H)["rgb"], truth.render(K, poses[3], W, H)["rgb"])
    assert torch.equal(wp.render(K, poses[5], W, H)["rgb"], truth.render(K, poses[1], W, H)["rgb"]) and not wp.differentiable
    with pytest.raises(ValueError):
        wp.render(K, w2c_at(9.0), W, H)
    nn = HO.NoNudge(truth)
    assert not nn.differentiable and torch.equal(nn.render(K, poses[0], W, H)["rgb"], truth.render(K, poses[0], W, H)["rgb"])
    assert nn.tensors() is truth.tensors() or set(nn.tensors()) == {"gain"}


def test_zbuffer_nearest_point_wins_and_cloud_depth_drops_see_through(tmp_path):
    xs, ys = np.meshgrid(np.linspace(-4, 4, 400), np.linspace(-3, 3, 300))
    far = np.stack([xs.ravel(), ys.ravel(), np.full(xs.size, 5.0)], 1)
    px, py = np.meshgrid(np.linspace(-0.3, 0.3, 60), np.linspace(-0.3, 0.3, 60))
    patch = np.stack([px.ravel(), py.ravel(), np.full(px.size, 3.0)], 1)
    pts = torch.from_numpy(np.concatenate([far, patch]).astype(np.float32))
    D = HO.zbuffer_depth(pts, K, w2c_at(0.0), W, H, chunk=50_000)
    assert D.shape == (H, W) and torch.isfinite(D).all()
    assert abs(float(D[H // 2, W // 2]) - 3.0) < 1e-5 and abs(float(D[2, 2]) - 5.0) < 1e-5              # the nearer point wins
    assert torch.isnan(HO.zbuffer_depth(pts, K, np.diag([-1.0, 1.0, -1.0, 1.0]), W, H)).all()          # looking away: nothing
    # a near wall (z = 3) with a two-pixel hole: the far plane shows through it and is dropped by the see-through rule
    nx, ny = np.meshgrid(np.linspace(-2, 2, 800), np.linspace(-1.5, 1.5, 600))
    keep = ~((np.abs(nx) < 0.06) & (np.abs(ny) < 0.06))
    near = np.stack([nx[keep], ny[keep], np.full(int(keep.sum()), 3.0)], 1)
    np.savez(tmp_path / "cloud.npz", points=np.concatenate([far, near]).astype(np.float32))
    es = Scene(["frame_00001.png", "frame_00002.png"], [w2c_at(0.0), w2c_at(0.2)], tmp_path)
    raw = HO.zbuffer_depth(torch.from_numpy(np.load(tmp_path / "cloud.npz")["points"]), K, es.w2c[0], W, H)
    assert abs(float(raw[H // 2, W // 2]) - 5.0) < 1e-5
    meta = HO.ref_depth(es, es.names, tmp_path / "depth", cloud=tmp_path / "cloud.npz", device="cpu")
    d0 = np.load(tmp_path / "depth" / "frame_00001.npy")
    assert d0.dtype == np.float32 and np.isnan(d0[H // 2, W // 2]) and abs(d0[5, 5] - 3.0) < 1e-5
    assert 0 < np.isnan(d0).sum() <= 6 and meta["set"] == "DEV" and meta["reference_depth"]["kind"] == "cloud" and meta["rendered_now"] == 2
    again = HO.ref_depth(es, es.names, tmp_path / "depth", cloud=tmp_path / "cloud.npz", device="cpu")   # resumable: nothing redone
    assert again["rendered_now"] == 0 and again["views"] == sorted(es.names)
    with pytest.raises(ValueError):
        HO.ref_depth(es, es.names, tmp_path / "depth")
    other = Scene(es.names, list(es.w2c), tmp_path / "elsewhere")                          # same source, another scene
    with pytest.raises(ValueError, match="already holds depth maps for scene"):
        HO.ref_depth(other, es.names, tmp_path / "depth", cloud=tmp_path / "cloud.npz", device="cpu")
    small = Scene(es.names, list(es.w2c), tmp_path)
    small.width = W // 2                                                                    # same source and scene, another size
    with pytest.raises(ValueError, match="already holds depth maps for image_size"):
        HO.ref_depth(small, es.names, tmp_path / "depth", cloud=tmp_path / "cloud.npz", device="cpu")
    assert HO.ref_depth(other, es.names, tmp_path / "depth", cloud=tmp_path / "cloud.npz", device="cpu", overwrite=True)["rendered_now"] == 2


# ---------------------------------------------------------------------------------------------- masks and scores, end to end
CENTRES = {f"frame_{i:05d}.png": (-0.5 + 0.1 * i, 0.0, 0.0) for i in range(1, 12, 2)}                    # six train cameras on a line
CENTRES |= {"frame_00002.png": (-0.35, 0.0, 0.0), "frame_00004.png": (-0.15, 0.02, 0.0), "frame_00006.png": (0.05, 0.02, 0.0),
            "frame_00021.png": (0.1, 0.5, 0.0), "frame_00023.png": (0.3, 0.6, -0.3)}
LISTS = {"train": [f"frame_{i:05d}.png" for i in range(1, 12, 2)], "on": ["frame_00002.png"],
         "gap": ["frame_00004.png", "frame_00006.png"], "off": ["frame_00021.png", "frame_00023.png"]}


class PlaneDepth:
    label = "analytic plane"

    def depth(self, K_, w2c, width, height):
        return torch.full((int(height), int(width)), PLANE_Z - float(np.linalg.inv(np.asarray(w2c, dtype=np.float64))[2, 3]))


@pytest.fixture(scope="module")
def room(tmp_path_factory):
    root = tmp_path_factory.mktemp("room")
    files = sorted(CENTRES)
    es = Scene(files, [w2c_at(*CENTRES[f]) for f in files], root)
    truth = PlaneModel([(0, 0, 0), (1, 0, 0)])
    (root / "images").mkdir()
    (root / "depth").mkdir()
    for f in files:
        RF.write_png(root / "images" / f, RF.to_u16(truth.render(K, es.w2c[es.index(f)], W, H)["rgb"].detach()))
        np.save(root / "depth" / (Path(f).stem + ".npy"), np.full((H, W), PLANE_Z - CENTRES[f][2], np.float32))
    (root / "depth" / "meta.json").write_text(json.dumps({"reference_depth": {"kind": "analytic plane"}}))
    summary = HO.build_masks(es, root / "depth", LISTS["train"], HO.test_views(LISTS), root / "masks", device="cpu")
    arms = {"perfect": PlaneModel([CENTRES[f] for f in LISTS["train"]]), "dim": PlaneModel([CENTRES[f] for f in LISTS["train"]], gain=0.8)}
    res = HO.score_fold(es, "leaveX", LISTS, arms, root / "masks", root / "score", nudge_every=2, n1_depth=PlaneDepth(), device="cpu",
                        blocks={v: "s0_b000" for v in HO.test_views(LISTS)}, block_s=3.0)
    return es, root, summary, arms, res


def test_build_masks_is_run_arm_with_provenance(room):
    es, root, summary, _, _ = room
    test = HO.test_views(LISTS)
    assert sorted(p.name for p in (root / "masks").glob("*.npz")) == sorted(Path(v).stem + ".npz" for v in test)
    z = np.load(root / "masks" / "frame_00002.npz")
    assert set(z.files) == {"observed", "n_views", "novelty_deg", "unknown"} and z["observed"].mean() > 0.9
    assert summary["set"] == "DEV" and summary["reference_depth"] == {"kind": "analytic plane"} and summary["tol_saved"] == 0.01
    assert summary["list_sha256"] == {"train": HO.sha256_lines(LISTS["train"]), "test": HO.sha256_lines(test)}
    assert summary["views"]["frame_00002.png"]["observed_share"] == float(z["observed"].mean())
    assert json.loads((root / "masks" / "summary.json").read_text())["evaluator"]["commit"]
    c = HO.build_masks(es, root / "depth", LISTS["train"], test, root / "control", device="cpu", shift=3)   # the control saves no mask
    assert c["shift"] == 3 and sorted(p.name for p in (root / "control").iterdir()) == ["control_shift3.json"]
    assert summary["image_size"] == [H, W] and summary["nv_strata"] == [2, 5, 10] and len(summary["calls"]) == 1 and not summary["control"]
    for v in test:                                            # >= 2 seeing frames IS the observed rule; more frames, fewer pixels
        s = summary["views"][v]
        assert s["observed_share_nv2"] == s["observed_share"] and s["observed_share_nv10"] <= s["observed_share_nv5"] <= s["observed_share_nv2"]
    assert summary["strata"]["observed_share"] == pytest.approx(np.mean([summary["views"][v]["observed_share"] for v in test]))


def test_mask_scale_control_collapses_the_observed_share(room, tmp_path):
    es, root, summary, _, _ = room
    test = HO.test_views(LISTS)
    for s in (0.9, 1.1):
        c = HO.build_masks(es, root / "depth", LISTS["train"], test, tmp_path / "ctl", device="cpu", scale=s)
        assert c["control"] and c["scale"] == s and c["strata"]["observed_share"] < 0.05 < summary["strata"]["observed_share"]
    assert sorted(p.name for p in (tmp_path / "ctl").iterdir()) == ["control_scale0.9.json", "control_scale1.1.json"]   # no mask, no summary
    with pytest.raises(ValueError, match="one mask control"):
        HO.build_masks(es, root / "depth", LISTS["train"], test, tmp_path / "ctl2", device="cpu", shift=3, scale=1.1)


def test_build_masks_merges_later_calls_and_refuses_another_train_list(room, tmp_path):
    es, root, summary, _, _ = room
    test, out = HO.test_views(LISTS), tmp_path / "m"
    HO.build_masks(es, root / "depth", LISTS["train"], test[:2], out, device="cpu")
    s = HO.build_masks(es, root / "depth", LISTS["train"], test[2:], out, device="cpu")
    assert s["n_test"] == 5 and sorted(s["views"]) == sorted(test) and s["list_sha256"]["test"] == HO.sha256_lines(test)
    assert [c["n_test"] for c in s["calls"]] == [2, 3] and (out / "test.txt").read_text().split() == test
    assert all(s["views"][v] == summary["views"][v] for v in test)                         # a view's mask needs only train + that view
    assert sorted(p.name for p in out.glob("*.npz")) == sorted(Path(v).stem + ".npz" for v in test)
    with pytest.raises(ValueError, match="another train list"):
        HO.build_masks(es, root / "depth", LISTS["train"][:3], test, out, device="cpu")
    assert json.loads((out / "summary.json").read_text())["n_test"] == 5                  # refused before anything was drawn


def test_score_fold_writes_scores_and_view_rows_with_provenance(room):
    es, root, _, _, res = room
    test = HO.test_views(LISTS)
    scores, views = json.loads((root / "score" / "scores.json").read_text()), json.loads((root / "score" / "views.json").read_text())
    for d in (scores, views):
        assert d["set"] == "DEV" and len(d["evaluator"]["commit"]) >= 7 and d["scene"] == str(root.resolve())
        assert d["list_sha256"]["train"] == HO.sha256_lines(LISTS["train"]) and set(d["list_sha256"]) == {"train", "on", "gap", "off"}
        assert d["reference_depth"] == {"kind": "analytic plane"}
    rows = HO.read_views(root / "score" / "views.json")
    assert rows == views["rows"] == res["rows"] and HO.read_views(root / "score" / "views.json") == rows
    arms = ["floor", "N0", "N1", "N1x4", "perfect", "dim"]
    assert [(r["view"], r["arm"]) for r in rows] == [(v, a) for v in test for a in arms]
    vt = {"frame_00002.png": "on", "frame_00004.png": "gap", "frame_00006.png": "gap", "frame_00021.png": "off", "frame_00023.png": "off"}
    for r in rows:
        assert tuple(r)[:len(HO.ROW_KEYS)] == HO.ROW_KEYS and r["fold"] == "leaveX" and r["view_type"] == vt[r["view"]]
        obs = np.load(root / "masks" / (Path(r["view"]).stem + ".npz"))["observed"]
        assert r["n_pixels"] == H * W and r["n_observed"] == int(obs.sum()) and r["observed_share"] == r["n_observed"] / (H * W)
        assert r["block"] == "s0_b000" and r["trained_on_view"] is (False if r["arm"] in arms[:4] else None)
        assert r["colour_gain_db"] == pytest.approx(r["psnr_colour"] - r["psnr_raw"])
    by = {(r["view"], r["arm"]): r for r in rows}
    for v in test:
        assert by[v, "perfect"]["psnr_raw"] > 55 and by[v, "perfect"]["lpips_raw"] < 1e-3 and by[v, "perfect"]["ssim_raw"] > 0.999
        assert by[v, "dim"]["psnr_raw"] < 30 and by[v, "dim"]["colour_gain_db"] > 15                    # the colour fit undoes a gain
        assert by[v, "floor"]["psnr_raw"] < by[v, "dim"]["psnr_raw"] and by[v, "perfect"]["whole_psnr_raw"] > 55
    assert by["frame_00021.png", "N1"]["psnr_raw"] > by["frame_00021.png", "N0"]["psnr_raw"] + 3       # re-projection beats the unmoved frame
    recs = scores["images"]
    assert all(r["pose_info"] == {} for r in recs)                                                    # nudge=False: no camera step was taken
    assert all(r["methods"]["perfect"]["refined"] == r["methods"]["perfect"]["colour"] for r in recs)
    ctl = scores["nudge_control"]
    assert ctl["every"] == 2 and [r["image"] for r in ctl["images"]] == test[::2]
    assert all(set(r["pose_info"]) == {"perfect", "dim"} for r in ctl["images"])
    assert all(("psnr_nudged" in by[v, a]) == (v in test[::2]) for v in test for a in ("perfect", "dim")) and "psnr_nudged" not in by[test[0], "floor"]
    assert scores["checks"]["photo_as_method_all_identical"] and scores["checks"]["photo_shifted_2px_all_finite"]
    m = scores["meta"]
    assert m["lean"] and not m["nudge"] and m["n_views"] == 5 and m["methods"] == arms and m["seconds_per_view"] > 0 and m["n1_depth"] == "analytic plane"
    vm = views["meta"]                                                   # the file rvv reads names the N1 depth source too
    assert vm["n1_depth"] == "analytic plane" and vm["n_train"] == 6 and vm["view_masks"] == ["observed"] and vm["train_mean_rgb"] == m["train_mean_rgb"]
    assert vm["block_s"] == m["block_s"] == 3.0 and vm["mask_strata"] == m["mask_strata"] and vm["mask_strata"]["n_views"] == 5
    assert vm["mask_strata"]["observed_share"] == pytest.approx(np.mean([r["observed_share"] for r in rows if r["arm"] == "floor"]))
    assert m["refined"].startswith("a COPY of 'colour'")
    with pytest.raises(ValueError, match="more than once"):
        HO.score_fold(es, "leaveX", LISTS, {}, root / "masks", root / "x", views=[test[0], test[0]], device="cpu")
    with pytest.raises(ValueError, match="block_s"):
        HO.score_fold(es, "leaveX", LISTS, {}, root / "masks", root / "x", blocks={v: "s0_b000" for v in test}, device="cpu")
    with pytest.raises(ValueError, match="never-filmed"):
        HO.score_fold(es, "leaveX", LISTS, {}, root / "masks", root / "x", view_masks=("observed", "unobserved"), lean=False, device="cpu")
    assert not (root / "x").exists()
    with pytest.raises(ValueError):
        HO.score_fold(es, "leaveX", LISTS, {}, root / "masks", root / "x", views=["frame_00001.png"], device="cpu")   # a train photo is no view
    # nudge=True: the camera nudge runs on every scored view, and the rows carry its result
    arms2 = {"dim": PlaneModel([CENTRES[f] for f in LISTS["train"]], gain=0.8)}
    full = HO.score_fold(es, "leaveX", LISTS, arms2, root / "masks", root / "score_nudged", nudge=True, lean=False, views=test[:2], device="cpu")
    assert [r["image"] for r in full["scores"]["images"]] == test[:2] and all(set(r["pose_info"]) == {"dim"} for r in full["scores"]["images"])
    assert all("psnr_nudged" in r for r in full["rows"] if r["arm"] == "dim") and "nudge_control" not in full["scores"]
    assert full["scores"]["meta"]["nudge"] and not full["scores"]["meta"]["lean"] and len(full["rows"]) == 2 * 3


def test_file_arm_is_imported_and_scored_beside_the_baselines(room):
    import cv2
    es, root, _, arms, res = room
    test = HO.test_views(LISTS)
    (root / "png").mkdir()
    u8 = {}
    for v in test:
        u8[v] = (arms["dim"].render(K, es.w2c[es.index(v)], W, H)["rgb"].detach().numpy() * 255 + 0.5).astype(np.uint8)
        cv2.imwrite(str(root / "png" / (Path(v).stem + ".png")), np.ascontiguousarray(u8[v][..., ::-1]))
    mean = HO.train_mean_rgb(HO.photo_loader(es), LISTS["train"])
    info = HO.import_files(root / "png", test, "dimfile", root / "files", (H, W), mean)
    assert info["views"] == 5 and info["source_sizes"] == [(H, W)]
    reader = RF.RenderReader(root / "files", (H, W), test)
    back = reader.load("dimfile", test[0])
    assert torch.allclose(back["raw"], torch.from_numpy(u8[test[0]]).float() / 255, atol=1e-7) and back["claimed"].all() and back["refined"] is None
    out = HO.score_fold(es, "leaveX", LISTS, {}, root / "masks", root / "score_files", files=reader, device="cpu")
    by = {(r["view"], r["arm"]): r for r in out["rows"]}
    live = {(r["view"], r["arm"]): r for r in res["rows"]}
    assert sorted({a for _, a in by}) == ["N0", "dimfile", "floor"]
    for v in test:
        assert abs(by[v, "dimfile"]["psnr_raw"] - live[v, "dim"]["psnr_raw"]) < 0.5 and by[v, "dimfile"]["trained_on_view"] is None
        assert by[v, "floor"]["psnr_raw"] == live[v, "floor"]["psnr_raw"]
    assert out["scores"]["meta"]["file_arms"]["root"] == str(root / "files")
    with pytest.raises(ValueError, match="resize"):
        HO.import_files(root / "png", test, "other", root / "files2", (H + 2, W), mean)
    with pytest.raises(ValueError, match="not 2 x the benchmark"):                          # resampling is refused outright
        HO.import_files(root / "png", test, "other", root / "files2", (H, W), mean, resize=True)
    assert not (root / "files2").exists()
    import shutil                                                                           # two methods, two source folders, one folder
    shutil.copytree(root / "png", root / "png2")
    HO.import_files(root / "png2", test, "dimfile2", root / "files", (H, W), mean, run_meta={"scene": str(root)})
    with pytest.raises(RF.RenderRefusal) as e:                                              # dimfile was imported without run_meta
        RF.RenderReader(root / "files", (H, W), test)
    assert "disagree on the run-level meta" in e.value.msg
    HO.import_files(root / "png", test, "dimfile", root / "files", (H, W), mean, run_meta={"scene": str(root)})
    two = RF.RenderReader(root / "files", (H, W), test)
    assert sorted(two.methods) == ["dimfile", "dimfile2"] and two.run["scene"] == str(root)
    assert {k: fm.method_meta["source"] for k, fm in two.methods.items()} == {"dimfile": str((root / "png").resolve()),
                                                                             "dimfile2": str((root / "png2").resolve())}
    short = dict(LISTS, train=LISTS["train"][:3])
    with pytest.raises(ValueError, match="another train list"):                                       # masks of another train list
        HO.score_fold(es, "leaveX", short, {}, root / "masks", root / "y", files=reader, device="cpu")
    HO.build_masks(es, root / "depth", short["train"], test, root / "masks_short", device="cpu")
    with pytest.raises(ValueError, match="training mean"):                                            # another training mean than the fold's
        HO.score_fold(es, "leaveX", short, {}, root / "masks_short", root / "y", files=reader, device="cpu")


def test_view_rows_cap_psnr_and_write_null_for_an_empty_observed_mask(tmp_path):
    s = lambda p, n: {"psnr": p, "ssim": float("nan") if n == 0 else 0.9, "lpips": float("nan") if n == 0 else 0.1, "n_pixels": n}
    rec = {"image": "v", "frac": {"unknown": 0.25}, "whole_psnr": {"a": {"raw": float("inf")}, "b": {"raw": 12.0}},
           "view": {"a": {"raw": {"observed": s(float("inf"), 100)}, "colour": {"observed": s(70.0, 100)}},
                    "b": {"raw": {"observed": s(float("nan"), 0)}, "colour": {"observed": s(float("nan"), 0)}}}}
    ra, rb = HO.view_rows([rec], ["a", "b"], "f", {"v": "gap"}, 400)
    assert tuple(ra) == HO.ROW_KEYS and ra["psnr_raw"] == ra["psnr_colour"] == ra["whole_psnr_raw"] == M.PSNR_CAP_DB
    assert ra["colour_gain_db"] == 0.0 and ra["observed_share"] == 0.25 and ra["unknown_share"] == 0.25 and ra["view_type"] == "gap"
    assert rb["n_observed"] == 0 and all(rb[k] is None for k in ("psnr_raw", "psnr_colour", "lpips_raw", "lpips_colour", "ssim_raw", "colour_gain_db"))
    assert rb["whole_psnr_raw"] == 12.0
    (tmp_path / "bare.json").write_text(json.dumps([ra]))
    assert HO.read_views(tmp_path / "bare.json") == [ra]


def test_score_fold_binds_masks_and_refuses_an_arm_trained_on_a_test_view(room, tmp_path):
    es, root, _, _, _ = room
    test = HO.test_views(LISTS)
    with pytest.raises(ValueError, match="summary.json missing"):                                     # a folder without summary.json
        HO.score_fold(es, "leaveX", LISTS, {}, tmp_path, tmp_path / "a", device="cpu")
    HO.build_masks(es, root / "depth", LISTS["train"], test[:2], tmp_path / "m2", device="cpu")
    with pytest.raises(ValueError, match="no mask"):                                                  # a scored view without a mask
        HO.score_fold(es, "leaveX", LISTS, {}, tmp_path / "m2", tmp_path / "b", views=test[:3], device="cpu")
    sly = PlaneModel([CENTRES[f] for f in LISTS["train"]])
    sly.train_names = LISTS["train"] + [LISTS["off"][0]]                                              # direct call: no load_splat_arm
    with pytest.raises(HO.Leak, match="test view"):
        HO.score_fold(es, "leaveX", LISTS, {"sly": sly}, root / "masks", tmp_path / "c", device="cpu")
    with pytest.raises(HO.Leak):                                                                      # ... nor through a wrapper
        HO.score_fold(es, "leaveX", LISTS, {"sly": HO.Supersampled(sly, 2)}, root / "masks", tmp_path / "c", device="cpu")
    assert not any((tmp_path / d).exists() for d in ("a", "b", "c"))                                  # refused before anything is written
    HO.refuse_trained_on_views({"sly": sly}, {"sly": {"leaky": True, "_trained": set(sly.train_names)}}, HO.view_types(LISTS))


def test_same_frame_refuses_a_model_from_another_solve(room):
    es = room[0]

    class Mdl:
        train_names = LISTS["train"]
        train_c2w = np.linalg.inv(es.w2c[[es.index(n) for n in LISTS["train"]]])
    assert HO.same_frame(Mdl, es) == 0.0
    Mdl.train_c2w = Mdl.train_c2w.copy()
    Mdl.train_c2w[:, :3, 3] *= 1.01
    with pytest.raises(ValueError):
        HO.same_frame(Mdl, es)


def test_supersample_must_match_the_size_the_run_trained_at():
    bench = (537, 957)
    assert HO.check_supersample((537, 957), bench, 1, "r")["trained_photos_kind"] == "benchmark-size photos"
    two = HO.check_supersample((1074, 1914), bench, 2, "r")
    assert two["trained_size"] == [1074, 1914] and two["trained_photos_kind"].startswith("OTHER photos")
    with pytest.raises(ValueError, match="x2 is only for"):                       # benchmark-size photos rendered at 2x
        HO.check_supersample((537, 957), bench, 2, "r")
    with pytest.raises(ValueError, match="pass ,x2"):                             # full-size photos scored without x2
        HO.check_supersample((1074, 1914), bench, 1, "r")
    with pytest.raises(ValueError, match="neither 1 x nor 2 x"):
        HO.check_supersample((720, 1280), bench, 1, "r")
    assert HO.check_supersample(None, bench, 2, "r")["trained_size"] is None       # photo not on disk: not checked, and it says so


def test_read_views_refuses_scores_json(tmp_path):
    (tmp_path / "scores.json").write_text(json.dumps({"rows": []}))
    with pytest.raises(ValueError, match="never scores.json"):
        HO.read_views(tmp_path / "scores.json")
    (tmp_path / "v.json").write_text(json.dumps({"images": []}))
    with pytest.raises(ValueError, match="no 'rows'"):
        HO.read_views(tmp_path / "v.json")
