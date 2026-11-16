"""Hold-out evaluator for ANY prepared scene plus explicit lists (run pq-20261113-rvv, step E1).

Turns (scene folder, train / test lists, checkpoints or render files) into observed-pixel masks and per-view scores by the
project's own protocol, nothing re-typed: masks = refgeom_scene.run_arm (1 %, >= 2 views), scores = run_scene.score_own_core
(raw / colour / camera-nudged, the do-nothing baselines beside every arm) in its lean mode. DEV material only.

  P="python -m afterframe.eval.holdout"     (from the repository root: run folders store relative scene paths)
  $P lists    --tracks SPARSE --heldout 4 --out DIR                            fold lists by the frozen rule
  $P scene    --ref-scene DIR --tracks SPARSE --aligned NPZ --ff NPZ --heldout 4 --out DIR    lists + clean start points + clean depth
  $P check    --frozen runs/rvv/owner_room4 --ref-scene DIR --tracks SPARSE --aligned NPZ --ff NPZ --tmp DIR [--folds 2,3,4]
  $P blocks   --frames-json F --list L [--block-s 3.0]
  $P refdepth --scene DIR --list L[,L..] --out DIR (--run RUN | --cloud NPZ)                  GPU
  $P masks    --scene DIR --depth DIR --train L --test L[,L..] --out DIR [--scale S | --shift N]   GPU
              (--scale S = mask validity control: every TRAINING depth map x S, nothing saved but control_scale<S>.json; the
               observed share must collapse (PREREG: below 0.05 at x0.9 / x1.1). --shift N is NOT a valid control on dense video:
               frame i+N sees nearly the same surface at nearly the same depth, so it keeps most pixels "observed"; use --scale.
               Every summary prints the observed share at >= 2 / 5 / 10 seeing training frames.)
  $P score    --scene FOLD_DIR --masks DIR --out DIR --arm NAME=RUN[,x2][,oracle][,leaky] ... [--n1-depth NAME] [--files DIR]
              [--views L] [--every N] [--first N] [--no-lean] [--nudge | --nudge-every N] [--pose-shift-control NAME]
              [--frames-json F]                                                              GPU
              (x2 = trained on photos twice the benchmark size: rendered at 2x and 2 x 2 averaged; REQUIRED when the run's photos
               are twice the benchmark size and refused when they are the benchmark size (check_supersample); oracle / leaky = the arm is
               allowed to have trained on test photos / outside the fold's train list, and its rows say so)
  $P import   --src DIR --list L --method NAME --out DIR --scene FOLD_DIR [--pattern '{stem}.png']
              (the PNGs must be at the benchmark size, drawn in the benchmark camera; --resize is refused: see import_files)
  $P native   --run RUN                                                                      GPU

Fold rule (the SAME rule as .pq/pq-20261113-rvv/bin/make_fold_inputs.py; clip c = frames (c-1)*400+1 .. c*400):
  train  odd frames of the training clips outside the gap runs          off  odd frames of the left-out clip
  gap    every frame inside the gap runs of the training clips          on   every 4th even frame of the training clips outside them
  gap runs per training clip: 16, 32 and 8 consecutive frames centred at 25 / 50 / 75 % of the clip.
Start points: the joint solve's points with >= 2 observations in TRAIN photos, coloured from train photos only. Depth (`scene`,
fold_depth): depth rule v1 = the train photos' rows of aligned.npz, a map marked not reliable when its inference chunk held a
frame of the left-out clip. v1 is SUPERSEDED (run pq-20261113-rvv, 20:20) by depth_clean/<fold>/aligned_clean.npz (maps inferred
again from train photos only; frozen in runs/rvv/owner_room4/INPUTS_v2.json). The residual of v1: its maps were inferred in
chunks that also held on-path and gap TEST frames of the training clips, so a v1 map can carry information from a test view.
Arms trained from a file that is not a frozen input of the fold are refused unless declared (check_arm_inputs).

Every json written here carries: "set": "DEV", the evaluator's git commit, the scene path, the sha256 of each list, and the
reference-depth source. views.json = {..., "rows": [one row per (arm, view), keys ROW_KEYS]}: masked scores on the view's OBSERVED
pixels (all of them, any novelty); PSNR capped at metrics.PSNR_CAP_DB; null = no observed pixel.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.metadata
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import torch

from afterframe.eval import align
from afterframe.eval import metrics as M
from afterframe.methods.base import Method

ROOT = Path(__file__).resolve().parents[2]
SET = "DEV"
ALLOWED_ROOTS = ("runs/make", "runs/rvv")      # the owner's own DEV builds and the fold scenes cut from them
CLIP_LEN = 400
CLIPS = (2, 3, 4)
GAPS = ((0.25, 16), (0.50, 32), (0.75, 8))     # (centre as a fraction of the clip, run length in consecutive frames)
ON_EVERY = 4
MIN_OBS = 2
BLOCK_S = 3.0
VIEW_TYPES = ("on", "gap", "off")
TOL = 0.01                                     # = refgeom_scene.TOL_SAVED (PREREG section 3)
NV_STRATA = (2, 5, 10)                         # observed share printed at >= k seeing training frames (k = 2 is the rule itself)
ROW_KEYS = ("arm", "fold", "view", "view_type", "n_pixels", "n_observed", "observed_share", "unknown_share", "psnr_raw", "psnr_colour",
            "lpips_raw", "lpips_colour", "ssim_raw", "whole_psnr_raw", "colour_gain_db")
ROW_DOC = ("masked scores on the view's OBSERVED pixels (curves.masked_scores; refused pixels scored as the training mean colour); "
           "psnr_* capped at psnr_cap_db; null = no observed pixel; colour_gain_db = psnr_colour - psnr_raw; whole_psnr_raw = all pixels; "
           "trained_on_view = the arm's own training list holds this view (oracle / leaky arms only; null = unknown, file arms); "
           "block = time block of the view (time_blocks; only with --frames-json); psnr_nudged = observed-pixel PSNR after the camera "
           "nudge and the colour fit (only on views where the nudge ran); trained_photos = only on x2 arms: they were trained on OTHER "
           "(full-size) photos and are rendered at 2x and averaged 2 x 2")
SIZE_NOTE = ("rendered directly at the benchmark camera (the scene's own K, pose and size); a run trained on larger photos is not "
             "supersampled for depth: a 2 x 2 mean of depth would invent depths across an edge")


class Leak(ValueError):
    """A test photo would reach a method, or a method trained on one. Never caught in this module: the run stops."""


def _js(o):
    return o.item() if hasattr(o, "item") else str(o)


def _dump(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1, allow_nan=True, default=_js))


# ------------------------------------------------------------------------------------------------ provenance
def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


def sha256_lines(lines) -> str:
    """sha256 of a list as `write_lists` writes it (one name per line, trailing newline) = the sha256 of that file."""
    return hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest()


def evaluator_commit() -> dict:
    """HEAD of the repository this code lives in, and whether afterframe/ had uncommitted changes when it ran."""
    here = str(Path(__file__).resolve().parents[1])

    def git(*a):
        try:
            return subprocess.check_output(["git", "-C", here, *a], text=True, stderr=subprocess.DEVNULL).strip()
        except Exception:                                       # noqa: BLE001
            return None
    dirty = git("status", "--porcelain", "--", ".")
    return {"commit": git("rev-parse", "HEAD") or "unknown", "dirty": None if dirty is None else bool(dirty)}


def provenance(scene_dir, lists, depth_source) -> dict:
    return {"set": SET, "evaluator": evaluator_commit(), "scene": None if scene_dir is None else str(Path(scene_dir).resolve()),
            "list_sha256": {k: sha256_lines(v) for k, v in lists.items()}, "reference_depth": depth_source}


def refuse_unless_allowed(scene_dir):
    """DEV material only: the folder must sit under runs/make/ or runs/rvv/ of this project. Anything else: exit 2."""
    p = Path(scene_dir).resolve()
    roots = [(ROOT / r).resolve() for r in ALLOWED_ROOTS]
    if not any(p == r or r in p.parents for r in roots):
        print(f"REFUSED: {p} is not under {' or '.join(ALLOWED_ROOTS)} (the hold-out evaluator opens DEV material only)", file=sys.stderr)
        raise SystemExit(2)
    return p


FENCED_OUT = ("runs/make", "data", "third_party")      # never written by this module (the owner's builds, downloads, clones)


def refuse_out(out, fresh=False):
    """An output folder: never under FENCED_OUT (exit 2). fresh=True (lists / scene): a folder that already holds fold lists or a
    fold.json is never replaced (exit 2)."""
    p = Path(out).resolve()
    for r in FENCED_OUT:
        rr = (ROOT / r).resolve()
        if p == rr or rr in p.parents:
            print(f"REFUSED: {p} is under {r}/ (this module never writes there)", file=sys.stderr)
            raise SystemExit(2)
    if fresh and ((p / "fold.json").exists() or (p / "lists").exists()):
        print(f"REFUSED: {p} already holds fold lists / fold.json: frozen fold inputs are never replaced; use another --out", file=sys.stderr)
        raise SystemExit(2)
    return p


# ------------------------------------------------------------------------------------------------ lists
def frame_number(fname) -> int:
    return int(Path(fname).name.split("_")[1].split(".")[0])


def clip_index(fname, clip_len=CLIP_LEN) -> int:
    return (frame_number(fname) - 1) // clip_len + 1


def gap_numbers(clip, gaps=GAPS, clip_len=CLIP_LEN) -> set:
    n0 = (clip - 1) * clip_len
    out = set()
    for frac, length in gaps:
        centre = n0 + int(round(frac * clip_len))
        out |= set(range(centre - length // 2 + 1, centre + length // 2 + 1))
    return out


def refuse_overlap(train, test):
    both = sorted(set(train) & set(test))
    if both:
        raise Leak(f"REFUSED: {len(both)} test photo(s) in the train list, e.g. {both[:3]}")


def view_types(lists) -> dict:
    """{view: "on" | "gap" | "off"}. Raises Leak when a photo sits in two lists (a test photo in the train list is refused)."""
    seen = {}
    for n in lists["train"]:
        if n in seen:
            raise ValueError(f"{n} is twice in the train list")
        seen[n] = "train"
    out = {}
    for k in VIEW_TYPES:
        for n in lists.get(k, ()):
            if n in seen:
                raise Leak(f"REFUSED: {n} is in the {seen[n]} list and in the {k} list")
            seen[n] = out[n] = k
    return out


def test_views(lists) -> list:
    return sorted(view_types(lists), key=frame_number)


def fold_lists(names, heldout, clips=CLIPS, gaps=GAPS, on_every=ON_EVERY, clip_len=CLIP_LEN) -> dict:
    """{"train", "off", "gap", "on"} by the frozen rule (module docstring). `names`: every registered frame."""
    if heldout not in clips:
        raise ValueError(f"left-out clip {heldout} is not one of {clips}")
    names = sorted(names, key=frame_number)
    train, off, gap, on = [], [], [], []
    for c in clips:
        frames = [n for n in names if clip_index(n, clip_len) == c]
        if c == heldout:
            off += [n for n in frames if frame_number(n) % 2 == 1]
            continue
        g = gap_numbers(c, gaps, clip_len)
        gap += [n for n in frames if frame_number(n) in g]
        train += [n for n in frames if frame_number(n) % 2 == 1 and frame_number(n) not in g]
        on += [n for n in frames if frame_number(n) % 2 == 0 and frame_number(n) not in g][::on_every]
    out = {"train": train, "off": off, "gap": gap, "on": on}
    view_types(out)
    return out


def write_lists(lists, out_dir) -> dict:
    """lists/{train,off,gap,on,test}.txt in the frozen byte format -> {list: sha256}."""
    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    full = {k: list(lists[k]) for k in ("train", "off", "gap", "on")}
    full["test"] = test_views(lists)
    for k, v in full.items():
        (d / f"{k}.txt").write_text("\n".join(v) + "\n")
    return {k: sha256_lines(v) for k, v in full.items()}


def read_fold_lists(fold_dir) -> dict:
    from afterframe.ingest.colmap_scene import read_list
    return {k: read_list(Path(fold_dir) / "lists" / f"{k}.txt") for k in ("train", "off", "gap", "on")}


# ------------------------------------------------------------------------------------------------ time blocks
def load_timestamps(frames_json) -> dict:
    """frames.json of `make` -> {file: (source index, timestamp_s on that source's own clock)}."""
    return {f["file"]: (int(f["source"]), float(f["timestamp_s"])) for f in json.loads(Path(frames_json).read_text())["frames"]}


def time_blocks(names, timestamps, block_s=BLOCK_S) -> dict:
    """{name: block id "s<source>_b<k>"}: k = floor(timestamp / block_s) on the clip's own clock, so a block is `block_s` seconds of
    filming whatever the frame rate (clip 4 is 1/30 s per frame, clips 2-3 1/15 s) and never spans two clips.
    `timestamps`: {name: (source, seconds)} (load_timestamps)."""
    if not block_s > 0:
        raise ValueError("block_s must be positive")
    out = {}
    for n in names:
        src, t = timestamps[n]
        out[n] = f"s{int(src)}_b{int(math.floor(round(float(t) / block_s, 9))):03d}"
    return out


# ------------------------------------------------------------------------------------------------ fold scene, fold depth
def train_tracks(rec_t, train_names, min_obs=MIN_OBS) -> dict:
    """point id -> sorted distinct TRAIN photos that observe it, for points with >= min_obs such photos. The solve's image names
    carry a camera folder (c01/...): the base name is the photo."""
    base = {iid: Path(im.name).name for iid, im in rec_t.images.items()}
    train = set(train_names)
    keep = {}
    for pid, P in rec_t.points3D.items():
        obs = {base[e.image_id] for e in P.track.elements if base[e.image_id] in train}
        if len(obs) >= min_obs:
            keep[pid] = sorted(obs)
    return keep


def write_fold_scene(ref_scene, tracks_sparse, train_names, out_dir, min_obs=MIN_OBS, rec_t=None) -> dict:
    """out_dir/sparse/0 = the cameras of `ref_scene` (unchanged) with ONLY the start points that >= min_obs train photos observe,
    coloured from train photos only; out_dir/images -> ref_scene/images. Tracks come from `tracks_sparse` (the solve's own model:
    the undistorted model carries none and renumbers its points, so positions are taken from the solve's model; both are one
    world frame, asserted by position)."""
    import pycolmap
    from PIL import Image
    from scipy.spatial import cKDTree

    ref, out_dir = Path(ref_scene), Path(out_dir)
    rec_t = rec_t if rec_t is not None else pycolmap.Reconstruction(str(tracks_sparse))
    keep = train_tracks(rec_t, train_names, min_obs)
    rec = pycolmap.Reconstruction(str(ref / "sparse/0"))
    Xu = np.array([P.xyz for P in rec.points3D.values()])
    Xt_all = np.array([P.xyz for P in rec_t.points3D.values()])
    nn = cKDTree(Xu).query(Xt_all)[0]
    assert len(Xu) == len(Xt_all) and float(nn.max()) < 1e-6, f"the two models differ as point sets (max gap {nn.max()})"
    by_file = {im.name: im for im in rec.images.values()}
    per_image = {}
    for pid, obs in keep.items():
        for n in obs:
            per_image.setdefault(n, []).append(pid)
    sums = {pid: np.zeros(3) for pid in keep}
    cnt = {pid: 0 for pid in keep}
    for n, pids in sorted(per_image.items()):
        im = by_file[n]
        cam = rec.cameras[im.camera_id]
        fx, fy, cx, cy = cam.params
        T = im.cam_from_world().matrix()
        X = np.array([rec_t.points3D[p].xyz for p in pids])
        Xc = X @ T[:3, :3].T + T[:3, 3]
        z = Xc[:, 2]
        with Image.open(ref / "images" / n) as f:
            rgb = np.asarray(f.convert("RGB"))
        H, W = rgb.shape[:2]
        sx, sy = W / cam.width, H / cam.height
        u = np.floor((fx * Xc[:, 0] / np.maximum(z, 1e-9) + cx) * sx).astype(int)
        v = np.floor((fy * Xc[:, 1] / np.maximum(z, 1e-9) + cy) * sy).astype(int)
        ok = (z > 1e-6) & (u >= 0) & (u < W) & (v >= 0) & (v < H)
        for p, uu, vv, o in zip(pids, u, v, ok):
            if o:
                sums[p] += rgb[vv, uu]
                cnt[p] += 1
    uncoloured = [p for p in keep if cnt[p] == 0]
    kept = [p for p in keep if cnt[p] > 0]
    for pid in list(rec.points3D.keys()):
        rec.delete_point3D(pid)
    for pid in sorted(kept):
        rec.add_point3D(np.asarray(rec_t.points3D[pid].xyz, dtype=np.float64), pycolmap.Track(),
                        np.clip(np.round(sums[pid] / cnt[pid]), 0, 255).astype(np.uint8))
    (out_dir / "sparse/0").mkdir(parents=True, exist_ok=False)
    rec.write(str(out_dir / "sparse/0"))
    os.symlink((ref / "images").resolve(), out_dir / "images")
    back = pycolmap.Reconstruction(str(out_dir / "sparse/0"))
    assert len(back.points3D) == len(kept) and len(back.images) == len(rec_t.images)
    assert sorted(im.name for im in back.images.values()) == sorted(by_file)
    return {"points_joint": len(rec_t.points3D), "points_with_2_train_obs": len(keep), "dropped_no_colour_sample": len(uncoloured),
            "points_kept": len(kept)}


def _fold_depth_arrays(aligned_npz, ff_npz, train_names, heldout_names):
    z, ff = np.load(aligned_npz), np.load(ff_npz)
    names = [str(n) for n in z["names"]]
    assert names == [str(n) for n in ff["names"]], "aligned.npz and ff.npz list different photos"
    held_set = set(heldout_names)
    refuse_overlap(train_names, held_set)
    held = np.array([n in held_set for n in names])
    tainted = np.zeros(len(names), bool)
    for a, b in ((int(x), int(y)) for x, y in ff["chunks"]):
        if held[a:b].any():
            tainted[a:b] = True
    idx = {n: i for i, n in enumerate(names)}
    rows = np.array([idx[n] for n in train_names])
    rel = z["reliable"][rows].astype(bool)
    flag = tainted[rows]
    rel_fold = rel & ~flag
    info = {"train_photos": len(train_names), "reliable_in_source": int(rel.sum()),
            "marked_unreliable_chunk_held_left_out_clip": int((flag & rel).sum()), "reliable_in_fold_file": int(rel_fold.sum())}
    return np.array(train_names), z["inv"][rows], rel_fold, info


def fold_depth(aligned_npz, ff_npz, train_names, heldout_names, out_npz) -> dict:
    """Depth rule v1 (superseded by depth_clean, see the module docstring): per-fold copy of the train photos' rows of aligned.npz
    (names, inv, reliable). A map is marked NOT reliable when the chunk its depth was inferred in (ff.npz 'chunks') held any photo
    of `heldout_names` (every frame of the left-out clip). Residual: chunks holding on-path / gap test frames are kept."""
    names, inv, rel, info = _fold_depth_arrays(aligned_npz, ff_npz, train_names, heldout_names)
    np.savez(out_npz, names=names, inv=inv, reliable=rel)
    return info


def check_frozen(frozen, ref_scene, tracks_sparse, aligned_npz, ff_npz, tmp, folds=CLIPS) -> dict:
    """Known answer: this module's fold_lists / write_fold_scene / fold_depth against the frozen Phase-0 folders
    `frozen`/scenes/leaveK. Writes only under `tmp`; the frozen folders are opened for reading."""
    import pycolmap
    rec_t = pycolmap.Reconstruction(str(tracks_sparse))
    names = sorted((Path(im.name).name for im in rec_t.images.values()), key=frame_number)
    out = {}
    for k in folds:
        fold = f"leave{k}"
        fz, d = Path(frozen) / "scenes" / fold, Path(tmp) / fold
        L = fold_lists(names, k)
        full = dict(L, test=test_views(L))
        res = {"lists_identical": all((fz / "lists" / f"{key}.txt").read_bytes() == ("\n".join(v) + "\n").encode() for key, v in full.items()),
               "counts": {key: len(v) for key, v in full.items()}}
        res["scene"] = write_fold_scene(ref_scene, tracks_sparse, L["train"], d, rec_t=rec_t)
        res["files_identical"] = {f: sha256_file(d / "sparse/0" / f) == sha256_file(fz / "sparse/0" / f)
                                  for f in ("points3D.bin", "images.bin", "cameras.bin")}
        a, b = (pycolmap.Reconstruction(str(p / "sparse/0")) for p in (d, fz))
        pts = lambda r: sorted((tuple(P.xyz), tuple(int(c) for c in P.color)) for P in r.points3D.values())
        res["same_points_and_colours"] = pts(a) == pts(b)
        held = [n for n in names if clip_index(n) == k]
        nm, inv, rel, info = _fold_depth_arrays(aligned_npz, ff_npz, L["train"], held)
        zf = np.load(fz / "aligned_fold.npz")
        res["depth"] = dict(info, same_names=[str(x) for x in zf["names"]] == [str(x) for x in nm],
                            same_reliable=bool(np.array_equal(zf["reliable"], rel)), same_inv=bool(np.array_equal(zf["inv"], inv)))
        res["pass"] = bool(res["lists_identical"] and res["same_points_and_colours"] and res["depth"]["same_names"]
                           and res["depth"]["same_reliable"] and res["depth"]["same_inv"])
        out[fold] = res
    return out


# ------------------------------------------------------------------------------------------------ scene, photos, adapters
def load_eval_scene(scene_dir, images="images"):
    """colmap_scene.load_colmap_scene of an allowed (DEV) folder, at its own size: the benchmark camera IS the scene's camera."""
    from afterframe.ingest.colmap_scene import load_colmap_scene
    refuse_unless_allowed(scene_dir)
    return load_colmap_scene(scene_dir, images)


def photo_loader(es):
    """file name -> (H,W,3) float photo of the scene at its own size (metrics.load_image); another size raises."""
    def load(fname):
        t = M.load_image(Path(es.image_dir) / fname)
        if tuple(t.shape[:2]) != (es.height, es.width):
            raise ValueError(f"{fname}: photo is {tuple(t.shape[:2])}, the scene is {(es.height, es.width)}")
        return t
    return load


def train_mean_rgb(load, train) -> list:
    return torch.stack([load(n).reshape(-1, 3).mean(0) for n in train]).mean(0).tolist()


def scale_K(K, factor):
    """Intrinsics of the same camera with `factor` x the pixels per side (pixel centres at +0.5: u' = factor * u)."""
    if isinstance(K, torch.Tensor):
        return torch.diag(torch.tensor([factor, factor, 1.0], dtype=K.dtype, device=K.device)) @ K
    return np.diag([factor, factor, 1.0]) @ np.asarray(K, dtype=np.float64)


class Supersampled(Method):
    """A method rendered at `factor` x the asked camera and averaged over factor x factor blocks: how a model trained on photos
    `factor` x the benchmark size is scored at benchmark size (direct rendering at the small size would alias). Gradients pass
    through the average, so the camera nudge works unchanged. A pixel is claimed when at least half of its block is."""

    def __init__(self, inner, factor=2):
        if int(factor) != factor or factor < 1:
            raise ValueError("factor must be a positive whole number")
        self.inner, self.factor = inner, int(factor)
        self.train_names, self.train_c2w = inner.train_names, inner.train_c2w
        self.differentiable = bool(inner.differentiable)

    def tensors(self):
        return self.inner.tensors()

    def scene_extent(self):
        return self.inner.scene_extent()

    def render(self, K, w2c, width, height):
        f = self.factor
        r = self.inner.render(scale_K(K, f), w2c, int(width) * f, int(height) * f)
        pool = lambda x: torch.nn.functional.avg_pool2d(x[None, None], f)[0, 0]
        out = {"rgb": torch.nn.functional.avg_pool2d(r["rgb"].permute(2, 0, 1)[None], f)[0].permute(1, 2, 0), "alpha": pool(r["alpha"])}
        if "claimed" in r:
            out["claimed"] = pool(r["claimed"].to(out["alpha"].dtype)) >= 0.5
        return out


class NoNudge(Method):
    """The same pictures, declared without camera steps: score_own_core then takes the colour picture as "refined" and the camera
    nudge (the one place a test photo meets a model) never runs."""
    differentiable = False

    def __init__(self, inner):
        self.inner, self.train_names, self.train_c2w = inner, inner.train_names, inner.train_c2w

    def tensors(self):
        return self.inner.tensors()

    def scene_extent(self):
        return self.inner.scene_extent()

    def render(self, K, w2c, width, height):
        with torch.no_grad():
            return self.inner.render(K, w2c, width, height)


class WrongPose(Method):
    """Control: every asked camera is answered with the picture at the pose `shift` places further in `w2cs` (the fold's test
    views in order). A sound evaluator scores it far below the same arm at the right pose."""
    differentiable = False

    def __init__(self, inner, w2cs, shift=10):
        self.inner, self.w2cs, self.shift = inner, np.asarray(w2cs, dtype=np.float64), int(shift)
        self.train_names, self.train_c2w = inner.train_names, inner.train_c2w

    def render(self, K, w2c, width, height):
        q = np.asarray(w2c.detach().cpu() if isinstance(w2c, torch.Tensor) else w2c, dtype=np.float64)
        d = np.abs(self.w2cs - q).reshape(len(self.w2cs), -1).max(1)
        j = int(d.argmin())
        if d[j] > 1e-9:
            raise ValueError("WrongPose: the asked camera is not one of the listed views")
        with torch.no_grad():
            return self.inner.render(K, self.w2cs[(j + self.shift) % len(self.w2cs)], width, height)


def same_frame(model, es, tol=1e-6) -> float:
    """Largest difference between the model's training cameras and the scene's for the same photos. The fold scenes, `prepared`
    and `prepared_full` share ONE solve, so it must be ~0: anything else raises (no similarity is fitted or applied here)."""
    idx = [es.index(n) for n in model.train_names]
    d = float(np.abs(np.asarray(model.train_c2w, dtype=np.float64) - np.linalg.inv(es.w2c[idx])).max()) if idx else 0.0
    if d > tol:
        raise ValueError(f"the model's cameras are not the scene's (largest difference {d:.3g}): another solve, another frame")
    return d


def check_arm_lists(trained, train, test, label, oracle=False, leaky=False) -> dict:
    """Tripwire for a trained arm: a model that trained on a test photo of this fold, or on any photo outside the fold's train
    list, is refused unless it is declared `oracle` (the all-photo build) or `leaky` (a bridge arm); declared arms get every
    row marked `trained_on_view`."""
    on_test, outside = sorted(set(trained) & set(test)), sorted(set(trained) - set(train))
    if on_test and not (oracle or leaky):
        raise Leak(f"REFUSED: {label} trained on {len(on_test)} test photo(s) of this fold, e.g. {on_test[:3]}")
    if outside and not (oracle or leaky):
        raise Leak(f"REFUSED: {label} trained on {len(outside)} photo(s) outside this fold's train list, e.g. {outside[:3]}")
    return {"trained_photos": len(trained), "trained_outside_train_list": len(outside), "trained_on_test_views": len(on_test),
            "trained_list_sha256": sha256_lines(list(trained)), "oracle": bool(oracle), "leaky": bool(leaky)}


ARM_INPUT_KEYS = ("depth_inv", "depth_prior", "init_points", "from_run")     # what a run trains FROM besides its photos
FILE_INPUT_KEYS = ("depth_inv", "depth_prior", "init_points")


def check_arm_inputs(cfg, scene_dir, label, oracle=False, leaky=False, manifest=None) -> dict:
    """Second tripwire for a trained arm (the first, check_arm_lists, reads train lists only): what the run trained FROM. Refused
    unless the arm is declared `oracle` or `leaky`: a run made on another scene than the scored fold scene; a warm start
    (`from_run`); a depth or start-point file that is not one of THIS fold's frozen inputs. `manifest` = the frozen fold inputs
    (json {"files": {path relative to the manifest's folder: sha256}}, e.g. runs/rvv/owner_room4/INPUTS_v2.json): a file input
    counts as clean only when it is listed there under a folder named after the fold, with the same sha256. Without a manifest a
    file input cannot be checked and is refused the same way. Returns {"inputs", "inputs_manifest", "inputs_leaky"} for meta.arms."""
    inputs = {k: cfg.get(k) for k in ARM_INPUT_KEYS}
    why = []
    trained_scene = cfg.get("scene")
    if scene_dir is not None and (not trained_scene or Path(trained_scene).resolve() != Path(scene_dir).resolve()):
        why.append(f"trained on scene {trained_scene}, scored on {Path(scene_dir).resolve()}")
    if inputs["from_run"]:
        why.append(f"warm start from run {inputs['from_run']}")
    files, base = {}, None
    if manifest is not None:
        files, base = json.loads(Path(manifest).read_text()).get("files") or {}, Path(manifest).resolve().parent
    fold = None if scene_dir is None else Path(scene_dir).resolve().name
    for k in FILE_INPUT_KEYS:
        p = inputs[k]
        if not p:
            continue
        if manifest is None:
            why.append(f"{k} {p} cannot be checked without the frozen fold-input manifest (--inputs-manifest)")
            continue
        rp = Path(p).resolve()
        rel = rp.relative_to(base).as_posix() if base in rp.parents else None
        if rel is None or rel not in files or fold not in Path(rel).parts[:-1] or not rp.is_file() or sha256_file(rp) != files[rel]:
            why.append(f"{k} {p} is not a frozen input of fold {fold} in {manifest}")
    if why and not (oracle or leaky):
        raise Leak(f"REFUSED: {label}: " + "; ".join(why) + " (declare the arm oracle or leaky)")
    return {"inputs": inputs, "inputs_manifest": None if manifest is None else str(Path(manifest).resolve()), "inputs_leaky": why}


def check_n1_source(name, info) -> dict:
    """N1 / N1x4 re-project training photos with the depth of arm `name`: that arm must be faithful to this fold. Refused (Leak)
    when it is declared oracle or leaky, trained on a test view or outside the fold's train list, or trained from inputs that are
    not this fold's (check_arm_inputs). Returns the arm's info."""
    if name not in info:
        raise ValueError(f"--n1-depth {name}: no arm of that name (arms: {sorted(info)})")
    i = info[name]
    why = [k for k in ("oracle", "leaky") if i.get(k)]
    why += [f"{k} = {i[k]}" for k in ("trained_on_test_views", "trained_outside_train_list") if (i.get(k) or 0) > 0]
    why += list(i.get("inputs_leaky") or [])
    if why:
        raise Leak(f"REFUSED: --n1-depth {name}: the N1 / N1x4 baselines would work from the geometry of a model that is not "
                   f"faithful to this fold ({'; '.join(why)})")
    return i


def trained_size(cfg):
    """(H, W) of the photos a run trained on: the header of its first training photo under cfg["scene"] / cfg["images"] (what
    load_colmap_scene reads). None when that photo is not on disk."""
    from PIL import Image
    trained_dir = Path(cfg["scene"])                  # the folder path the run recorded (absolute or repo-relative), not a bare name
    p = (trained_dir if trained_dir.is_absolute() else ROOT / trained_dir) / cfg.get("images", "images") / cfg["train_names"][0]
    if not p.is_file():
        return None
    with Image.open(p) as f:
        return int(f.height), int(f.width)


def check_supersample(trained_hw, bench_hw, supersample, label) -> dict:
    """x2 must match what the run trained on: photos twice the benchmark size need supersample 2, photos at the benchmark size
    refuse it, any other ratio is refused. trained_hw None (photo not on disk): not checked, and the info says so."""
    H, W = int(bench_hw[0]), int(bench_hw[1])
    if trained_hw is None:
        return {"trained_size": None, "trained_photos_kind": "unknown (the run's first training photo is not on disk; x2 not checked)"}
    h, w = int(trained_hw[0]), int(trained_hw[1])
    ratio = {(H, W): 1, (2 * H, 2 * W): 2}.get((h, w))
    if ratio is None:
        raise ValueError(f"{label}: trained on {h}x{w} photos, the benchmark is {H}x{W}: neither 1 x nor 2 x, no rule to score it")
    if ratio != int(supersample):
        raise ValueError(f"{label}: trained on {h}x{w} photos, the benchmark is {H}x{W}: "
                         + ("pass ,x2 (render at 2x, average 2 x 2)" if ratio == 2 else "x2 is only for runs trained on photos twice the benchmark size"))
    return {"trained_size": [h, w], "trained_photos_kind": "benchmark-size photos" if ratio == 1 else
            f"OTHER photos: full-size {h}x{w} (2 x the benchmark), rendered at 2x and averaged 2 x 2"}


def load_splat_arm(run, train, test, device="cuda", supersample=1, oracle=False, leaky=False, es=None, manifest=None):
    """A train_gsplat / train_a2 run folder -> (arm, bare model, info). Loader: methods.a2.load (= a1.A1Model.load + the run's
    recorded rasterize mode), which opens both trainers' folders. `x2` arms are wrapped in Supersampled. Both tripwires run first
    (check_arm_lists on the run's photos, check_arm_inputs on what it trained from; the scored scene is es.root)."""
    from afterframe.methods import a2
    run = Path(run)
    cfg = json.loads((run / "config.json").read_text())
    trained = list(cfg["train_names"])
    info = check_arm_lists(trained, train, test, str(run), oracle, leaky)
    info.update(check_arm_inputs(cfg, getattr(es, "root", None), str(run), oracle, leaky, manifest))
    if es is not None:
        info.update(check_supersample(trained_size(cfg), (es.height, es.width), supersample, str(run)))
    model = a2.load(run, trained, device)
    if es is not None:
        info["camera_frame_max_abs_diff"] = same_frame(model, es)
    info.update(run=str(run), ckpt_sha256=sha256_file(run / "ckpt.pt"), supersample=int(supersample), steps=cfg.get("steps"),
                seed=cfg.get("seed"), trained_scene=cfg.get("scene"), trainer_commit=cfg.get("git_commit"),
                rasterize_mode=cfg.get("rasterize_mode", "classic"), splats=int(len(model.splats["means"])))
    info["_trained"] = set(trained)
    return (Supersampled(model, supersample) if supersample != 1 else model), model, info


# ------------------------------------------------------------------------------------------------ reference depth
def zbuffer_depth(points, K, w2c, W, H, chunk=8_000_000) -> torch.Tensor:
    """(H,W) float32 z-buffer of a point cloud (torch (N,3), any device): the nearest camera-space z per pixel, one point = one
    pixel (floor of the continuous coordinate, the pixel convention of refgeom). NaN = no point."""
    dev = points.device
    Kt = torch.as_tensor(np.asarray(K), dtype=torch.float32, device=dev)
    T = torch.as_tensor(np.asarray(w2c), dtype=torch.float32, device=dev)
    depth = torch.full((int(H) * int(W),), float("inf"), dtype=torch.float32, device=dev)
    for s in range(0, len(points), chunk):
        Q = points[s:s + chunk].float() @ T[:3, :3].T + T[:3, 3]
        Q = Q[Q[:, 2] > 1e-3]
        z = Q[:, 2]
        u = torch.floor(Kt[0, 0] * Q[:, 0] / z + Kt[0, 2])
        v = torch.floor(Kt[1, 1] * Q[:, 1] / z + Kt[1, 2])
        m = (u >= 0) & (u < W) & (v >= 0) & (v < H)
        depth.scatter_reduce_(0, v[m].long() * int(W) + u[m].long(), z[m], reduce="amin", include_self=True)
    depth[~torch.isfinite(depth)] = float("nan")
    return depth.reshape(int(H), int(W))


def ref_depth(es, names, out_dir, *, run=None, cloud=None, device="cuda", alpha_min=0.5, overwrite=False) -> dict:
    """Reference z-depth at benchmark size for `names` -> out_dir/<stem>.npy (float32, NaN = unknown) + meta.json.
    (a) run=RUN: expected depth of a splat run through nulls.SplatDepth (NaN where alpha < alpha_min), rendered DIRECTLY at the
        benchmark camera (SIZE_NOTE): no picture is compared, so the size the run was trained at enters only through the
        rasteriser's fixed pixel low-pass.
    (b) cloud=NPZ ('points', in the solve's world frame): z-buffer, then refgeom_scene.see_through_mask (9 x 9 window, 5 %) -> NaN.
    Existing maps are kept when meta.json names the same source, scene and image size (resumable); anything else in the folder
    raises (overwrite=True redraws)."""
    if (run is None) == (cloud is None):
        raise ValueError("ref_depth needs exactly one of run= / cloud=")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    names = list(dict.fromkeys(names))
    if run is not None:
        src = {"kind": "splat", "label": "oracle-style splat depth (nulls.SplatDepth)", "run": str(run),
               "ckpt_sha256": sha256_file(Path(run) / "ckpt.pt"), "alpha_min": alpha_min, "size": SIZE_NOTE}
    else:
        st = Path(cloud).stat()
        src = {"kind": "cloud", "label": "z-buffer of a fused point cloud + refgeom_scene.see_through_mask", "cloud": str(cloud),
               "cloud_bytes": st.st_size, "cloud_mtime": int(st.st_mtime), "see_through": "window 9, factor 1.05"}
    mp = out_dir / "meta.json"
    old = json.loads(mp.read_text()) if mp.exists() else None
    if old is not None and old.get("reference_depth") != src and not overwrite:
        raise ValueError(f"{out_dir} already holds depth from another source ({old.get('reference_depth')})")
    here = {"scene": None if getattr(es, "root", None) is None else str(Path(es.root).resolve()), "image_size": [int(es.height), int(es.width)]}
    for k, v in here.items():                   # the same source drawn for another scene / size is another set of maps
        if old is not None and not overwrite and old.get(k) != v:
            raise ValueError(f"{out_dir} already holds depth maps for {k} {old.get(k)}, not {v}: use another folder or --overwrite")
    done = set(old["views"]) if old is not None and not overwrite else set()
    todo = [n for n in names if not (n in done and (out_dir / (Path(n).stem + ".npy")).exists())]
    share = dict(old["finite_share"]) if old is not None and not overwrite else {}
    t0 = time.time()
    if todo and run is not None:
        from afterframe.eval.nulls import SplatDepth
        from afterframe.methods.splat_model import SplatModel
        model = SplatModel.from_run(run, device)
        src_frame = same_frame(model, es)
        depth_of = lambda i: SplatDepth(model, alpha_min).depth(es.K[i], es.w2c[i], es.width, es.height)
    elif todo:
        from afterframe.eval.refgeom_scene import see_through_mask
        pts = torch.from_numpy(np.load(cloud)["points"]).to(device)
        src_frame = None

        def depth_of(i):
            D = zbuffer_depth(pts, es.K[i], es.w2c[i], es.width, es.height).cpu().numpy()
            D[see_through_mask(D)] = np.nan
            return torch.from_numpy(D)
    for n in todo:
        D = depth_of(es.index(n)).detach().cpu().numpy().astype(np.float32)
        np.save(out_dir / (Path(n).stem + ".npy"), D)
        share[n] = float(np.isfinite(D).mean())
    meta = provenance(getattr(es, "root", None), {"views": sorted(share)}, src)
    meta.update(views=sorted(share), finite_share=share, finite_share_mean=float(np.mean(list(share.values()))) if share else None,
                image_size=[int(es.height), int(es.width)], rendered_now=len(todo), seconds=time.time() - t0)
    if todo and src_frame is not None:
        meta["camera_frame_max_abs_diff"] = src_frame
    _dump(mp, meta)
    return meta


# ------------------------------------------------------------------------------------------------ masks
def view_strata(r) -> dict:
    """One view's RefGeom -> observed share (of all pixels), unknown share and the observed share at >= k seeing training frames
    (k in NV_STRATA). k = 2 IS the observed rule (refgeom: observed = valid & n_views >= 2; n_views = 0 where unknown): checked."""
    nv = r.n_views.int()
    if not torch.equal(nv >= 2, r.observed.bool()):
        raise ValueError("RefGeom: observed is not n_views >= 2 (the observed rule changed?)")
    out = {"observed_share": float(r.observed.float().mean()), "unknown_share": float(r.unknown.float().mean())}
    out.update({f"observed_share_nv{k}": float((nv >= k).float().mean()) for k in NV_STRATA})
    return out


def strata_mean(views) -> dict:
    """Mean over views of the per-view shares of view_strata (None for a share no view carries)."""
    keys = ["observed_share"] + [f"observed_share_nv{k}" for k in NV_STRATA]
    return {k: (float(np.mean([v[k] for v in views.values() if k in v])) if any(k in v for v in views.values()) else None) for k in keys}


def build_masks(es, depth_dir, train, test, out_dir, tols=(TOL,), device="cuda", label="holdout", shift=0, scale=1.0) -> dict:
    """Observed / novelty masks of `test` against the TRAIN cameras of the fold: refgeom_scene.run_arm, unchanged (1 %, >= 2
    views; <stem>.npz per view under out_dir) + summary.json (per view and as a mean: observed share, and the share at >= 2 / 5 /
    10 seeing training frames, view_strata). summary.json describes EVERY view of the folder: a later call with the same train
    list, depth source, scene and image size merges its views in (their masks redrawn); anything else is refused.
    Controls (run_arm's own; nothing is saved but control_shift<N>.json / control_scale<S>.json, summary.json is not touched):
    scale != 1 = every TRAINING depth map x scale: the valid control, the observed share must collapse. shift > 0 = training
    frame i given the depth map of frame i+shift: NOT a valid control on dense video (frame i+N sees nearly the same surface at
    nearly the same depth, so most pixels stay "observed"); kept for the record."""
    from afterframe.eval import refgeom_scene as RS
    from afterframe.eval.refgeom_run import table
    refuse_overlap(train, test)
    scale = float(scale)
    if shift and scale != 1.0:
        raise ValueError("one mask control at a time (--shift or --scale)")
    control = f"control_shift{int(shift)}.json" if shift else f"control_scale{scale:g}.json" if scale != 1.0 else None
    out_dir, depth_dir = Path(out_dir), Path(depth_dir)
    dm = depth_dir / "meta.json"
    source = json.loads(dm.read_text()).get("reference_depth") if dm.exists() else {"kind": "unknown", "folder": str(depth_dir)}
    size = [int(es.height), int(es.width)] if es is not None else None
    prov = provenance(getattr(es, "root", None), {"train": list(train), "test": list(test)}, source)
    sm = out_dir / "summary.json"
    old = json.loads(sm.read_text()) if control is None and sm.exists() else None
    if old is not None:                                          # merge only into the same masks: checked BEFORE anything is drawn
        for what, a, b in (("train list", (old.get("list_sha256") or {}).get("train"), prov["list_sha256"]["train"]),
                           ("reference depth", old.get("reference_depth"), source), ("scene", old.get("scene"), prov["scene"]),
                           ("image size", old.get("image_size", size), size)):
            if a != b:
                raise ValueError(f"{out_dir} holds masks of another {what} ({a} != {b}): use another --out")
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    res = RS.run_arm(es, depth_dir, list(train), list(test), tuple(tols), device, label, None if control else out_dir, shift=shift, scale=scale)
    what = f" CONTROL depth shifted by {shift} frames" if shift else f" CONTROL training depth x {scale:g}" if scale != 1.0 else ""
    tables = {f"{t:g}": table(res[t], f"{label} tol={t:g}{what}") for t in res}
    views = {n: view_strata(r) for n, r in zip(test, res[TOL])} if TOL in res else None
    call = {"n_test": len(test), "test_sha256": prov["list_sha256"]["test"], "seconds": time.time() - t0, "evaluator": prov["evaluator"]}
    if old is not None and views is not None:
        views = dict(old.get("views") or {}, **views)
        test = list(dict.fromkeys(list(old.get("views") or {}) + list(test)))
        prov["list_sha256"]["test"] = sha256_lines(test)
    summary = dict(prov, rule="refgeom.observed_and_novelty via refgeom_scene.run_arm, >= 2 training views", tol_saved=TOL,
                   shift=int(shift), scale=scale, control=bool(control), image_size=size, n_train=len(train), n_test=len(test),
                   seconds=call["seconds"], tables=tables, tables_of="this call's views" if old is None else f"the latest call's {call['n_test']} views",
                   calls=(list(old.get("calls") or []) if old is not None else []) + [call], nv_strata=list(NV_STRATA))
    if views is not None:
        summary["views"] = views
        summary["strata"] = strata_mean(views)
    _dump(out_dir / (control or "summary.json"), summary)
    if control is None:
        (out_dir / "train.txt").write_text("\n".join(train) + "\n")
        (out_dir / "test.txt").write_text("\n".join(test) + "\n")
    return summary


# ------------------------------------------------------------------------------------------------ scoring
def _val(x, cap=False):
    x = float(x)
    if math.isnan(x):
        return None
    return min(x, M.PSNR_CAP_DB) if cap else x


def view_rows(records, arm_names, fold, vtype, n_pixels, extra=None) -> list:
    """views.json rows (ROW_KEYS) from score_own_core records made with view_masks=("observed", ...)."""
    rows = []
    for rec in records:
        v = rec["image"]
        for arm in arm_names:
            raw, col = rec["view"][arm]["raw"]["observed"], rec["view"][arm]["colour"]["observed"]
            n_obs = int(raw["n_pixels"])
            pr, pc = _val(raw["psnr"], True), _val(col["psnr"], True)
            row = {"arm": arm, "fold": fold, "view": v, "view_type": vtype[v], "n_pixels": int(n_pixels), "n_observed": n_obs,
                   "observed_share": n_obs / n_pixels, "unknown_share": float(rec["frac"]["unknown"]),
                   "psnr_raw": pr, "psnr_colour": pc, "lpips_raw": _val(raw["lpips"]), "lpips_colour": _val(col["lpips"]),
                   "ssim_raw": _val(raw["ssim"]), "whole_psnr_raw": _val(rec["whole_psnr"][arm]["raw"], True),
                   "colour_gain_db": None if pr is None or pc is None else pc - pr}
            row.update(extra(arm, v) if extra is not None else {})
            rows.append(row)
    return rows


def read_views(path) -> list:
    """Rows of a views.json (this module writes {"rows": [...]} with the provenance beside; a bare list is accepted too).
    scores.json is refused: rvv reads views.json rows (null + the 60 dB cap), never scores.json (NaN / Infinity literals)."""
    if Path(path).name == "scores.json":
        raise ValueError(f"{path}: read views.json (rows: null + the 60 dB cap), never scores.json (NaN / Infinity literals)")
    d = json.loads(Path(path).read_text())
    if isinstance(d, dict) and "rows" not in d:
        raise ValueError(f"{path} holds no 'rows': rvv reads views.json rows, never scores.json")
    return d["rows"] if isinstance(d, dict) else d


def instrument_checks(records) -> dict:
    """The two built-in controls of score_own_core on the observed view mask: the photo handed in as a method, and the photo
    shifted by 2 px."""
    ph = [r["view"]["check_photo"]["raw"]["observed"] for r in records if r["view"]["check_photo"]["raw"]["observed"]["n_pixels"]]
    sh = [r["view"]["check_shift2"]["raw"]["observed"] for r in records if r["view"]["check_shift2"]["raw"]["observed"]["n_pixels"]]
    return {"views_with_observed_pixels": len(ph),
            "photo_as_method_all_identical": bool(ph) and all(p["psnr"] == float("inf") and p["lpips"] < 1e-6 and abs(p["ssim"] - 1) < 1e-4 for p in ph),
            "photo_as_method_min_psnr_db_capped": min((_val(p["psnr"], True) for p in ph), default=None),
            "photo_shifted_2px_max_psnr_db": max((p["psnr"] for p in sh), default=None),
            "photo_shifted_2px_all_finite": bool(sh) and all(math.isfinite(p["psnr"]) for p in sh)}


def refuse_trained_on_views(arms, arm_info, vtype):
    """The tripwire inside score_fold (load_splat_arm's check_arm_lists runs only on the command line): an arm whose model
    trained on a test view of this fold (arm_info's recorded photo set, else the model's `train_names`) is refused unless
    arm_info declares it oracle or leaky. The check against the train list stays in check_arm_lists (toy arms carry made-up
    train names)."""
    for k, m in arms.items():
        i = (arm_info or {}).get(k) or {}
        names = i.get("_trained")
        if names is None:
            names = getattr(m, "train_names", None)
            if names is None and getattr(m, "inner", None) is not None:
                names = getattr(m.inner, "train_names", None)
        on_test = sorted(set(names or ()) & set(vtype))
        if on_test and not (i.get("oracle") or i.get("leaky")):
            raise Leak(f"REFUSED: arm {k} trained on {len(on_test)} test view(s) of this fold, e.g. {on_test[:3]}, and is not "
                       "declared oracle or leaky")


def bind_masks(mask_dir, train, views):
    """The masks must be THIS fold's: mask_dir/summary.json (written by build_masks) must exist, name the same train list
    (sha256) and hold every scored view. Returns its reference-depth source."""
    sm = Path(mask_dir) / "summary.json"
    if not sm.exists():
        raise ValueError(f"{sm} missing: masks come from `holdout masks`, whose summary binds them to a train list and a depth source")
    s = json.loads(sm.read_text())
    if (s.get("list_sha256") or {}).get("train") != sha256_lines(list(train)):
        raise ValueError(f"the masks in {mask_dir} were made against another train list than this fold's")
    have = s.get("views") or {}
    miss = [v for v in views if v not in have]
    if miss:
        raise ValueError(f"{len(miss)} scored view(s) have no mask in {mask_dir}, e.g. {miss[:3]}")
    return s.get("reference_depth")


# ------------------------------------------------------------------------------------------------ fast scoring (lossless)
# Two speed-ups that change no number and no order: --reuse-nulls takes the do-nothing arms of an earlier score of the SAME fold
# (refused on any difference of its reuse key), --jobs N scores the method arms in N processes on the one card. Both run every
# per-row number through the unchanged score_own_core; merge_records only puts the parts back in the serial call's key order.
NULL_NAMES = ("floor", "N0", "N1", "N1x4")
REC_PARTS = ("methods", "unobserved", "whole_psnr", "pose_info", "view")
REUSE_KEY = "reuse_key.json"


class ReuseRefused(SystemExit):
    """--reuse-nulls refused: never a silent fall-back to scoring the nulls again (exit 5)."""

    def __init__(self, why):
        print(f"REFUSED --reuse-nulls: {why}", file=sys.stderr)
        super().__init__(5)
        self.why = why


def _canon(x) -> str:
    return json.dumps(x, sort_keys=True, allow_nan=True, default=_js)


def merge_records(parts, order) -> list:
    """Partial records of the same views (score_own_core on disjoint subsets of the methods, in this or another process, or read
    back from an earlier scores.json) -> the records ONE score_own_core call on all `order` methods gives: same keys, same key
    order (order + CHECK_METHODS). image / counted / frac and the check methods must agree exactly across the parts (they
    depend on the view only), every method of `order` must come from exactly one part; anything else -> ValueError."""
    from afterframe.eval.run_scene import CHECK_METHODS
    if len({len(p) for p in parts}) != 1:
        raise ValueError(f"merge_records: parts hold different numbers of views {[len(p) for p in parts]}")
    out = []
    for recs in zip(*parts):
        first = recs[0]
        owner = {}
        for r in recs:
            for k in ("image", "counted", "frac"):
                if _canon(r[k]) != _canon(first[k]):
                    raise ValueError(f"merge_records: view {first['image']}: parts disagree on {k}")
            for p in REC_PARTS:
                for c in CHECK_METHODS:
                    if p in r and c in r[p] and _canon(r[p][c]) != _canon(first[p].get(c)):
                        raise ValueError(f"merge_records: view {first['image']}: parts disagree on check method {c} ({p})")
            for m in r["methods"]:
                if m not in CHECK_METHODS:
                    if m in owner:
                        raise ValueError(f"merge_records: method {m} scored in two parts")
                    owner[m] = r
        if sorted(owner) != sorted(order):
            raise ValueError(f"merge_records: view {first['image']}: parts hold methods {sorted(owner)}, wanted {sorted(order)}")
        rec = {k: first[k] for k in ("image", "counted", "frac")}
        for p in REC_PARTS:
            if p in first:
                rec[p] = {m: (first if m in CHECK_METHODS else owner[m])[p][m] for m in list(order) + list(CHECK_METHODS)
                          if m in (first if m in CHECK_METHODS else owner[m])[p]}
        out.append(rec)
    return out


def masks_signature(mask_dir, views, source) -> dict:
    """What the scored masks are: sha256 over (view, sha256 of its .npz) in scored order + the masks' reference-depth source."""
    h = hashlib.sha256()
    for v in views:
        h.update(f"{v} {sha256_file(Path(mask_dir) / (Path(v).stem + '.npz'))}\n".encode())
    return {"npz_sha256": h.hexdigest(), "reference_depth": source}


def scene_content(es, names) -> dict:
    """What the nulls are computed FROM besides masks, lists and settings (review blocker 1: the scene PATH alone let a moved
    camera or another photo behind the same name through): sha256 over (name, K, w2c as float64 bytes) of every camera in
    `names`, sha256 over (name, sha256 of the photo file photo_loader reads) of the same names, and the size."""
    cams, photos = hashlib.sha256(), hashlib.sha256()
    for n in names:
        i = es.index(n)
        cams.update(n.encode() + b"\0" + np.ascontiguousarray(es.K[i], dtype=np.float64).tobytes()
                    + np.ascontiguousarray(es.w2c[i], dtype=np.float64).tobytes())
        photos.update(f"{n} {sha256_file(Path(es.image_dir) / n)}\n".encode())
    return {"names_sha256": sha256_lines(list(names)), "cameras_sha256": cams.hexdigest(), "photos_sha256": photos.hexdigest(),
            "image_size": [int(es.height), int(es.width)]}


# What the nulls ran THROUGH besides this code (review 2, attack A6: another torch / gsplat build behind the same commit gave other
# N1 numbers and the reuse was accepted): the packages the floor / N0 / N1 / N1x4 numbers are computed with, the CUDA stack and card,
# the gsplat binary actually loaded, the numeric switches. Any difference refuses a reuse; nothing here enters scores.json / views.json.
ENV_DISTS = ("torch", "torchvision", "numpy", "lpips", "torchmetrics", "gsplat", "opencv-python-headless", "opencv-python")
ENV_VARS = ("NVIDIA_TF32_OVERRIDE", "TORCH_ALLOW_TF32_CUBLAS_OVERRIDE", "CUBLAS_WORKSPACE_CONFIG")


def dist_info(name):
    """version + sha256 of the installed RECORD (every file of the package with its own sha256) of one distribution; None if absent.
    The RECORD catches a rebuild behind the same version string."""
    try:
        d = importlib.metadata.distribution(name)
    except importlib.metadata.PackageNotFoundError:
        return None
    rec = d.read_text("RECORD")
    return {"version": d.version, "record_sha256": None if rec is None else hashlib.sha256(rec.encode()).hexdigest()}


def gsplat_binary(device_type):
    """name + sha256 of the gsplat CUDA binary this process renders with: on cuda its backend is loaded first (the JIT build the
    renders load; already built it takes well under a second) and the file of the loaded module is hashed. None off cuda (gsplat's
    kernels run on cuda only); a load that fails is named, so it can never equal a real binary."""
    if device_type != "cuda":
        return None
    try:
        backend = importlib.import_module("gsplat.cuda._backend")
    except Exception as e:                                     # noqa: BLE001
        return {"error": f"{type(e).__name__}: {e}"[:300]}
    f = getattr(getattr(backend, "_C", None), "__file__", None)
    if not f:
        return {"error": "gsplat's CUDA binary did not load"}
    return {"file": Path(f).name, "sha256": sha256_file(f)}


def gpu_name(dev):
    return torch.cuda.get_device_name(dev) if dev.type == "cuda" else None


def _driver(dev):
    if dev.type != "cuda":
        return None
    try:
        return Path("/proc/driver/nvidia/version").read_text().splitlines()[0].strip()
    except (OSError, IndexError):
        return "unknown"


def run_environment(dev) -> dict:
    """The environment the nulls of a score run through (reuse key field "environment")."""
    nv = {}
    for d in importlib.metadata.distributions():
        n = d.metadata["Name"] or ""
        if n.lower().startswith("nvidia-"):
            nv[n] = d.version
    cudnn = torch.backends.cudnn
    return {"python": sys.version, "torch": str(torch.__version__), "torch_git": torch.version.git_version, "cuda": torch.version.cuda,
            "cudnn": cudnn.version(), "gpu": gpu_name(dev), "driver": _driver(dev), "numpy": np.__version__,
            "dists": {n: dist_info(n) for n in ENV_DISTS}, "nvidia": dict(sorted(nv.items())), "gsplat_binary": gsplat_binary(dev.type),
            "torch_threads": torch.get_num_threads(),
            "torch_flags": {"matmul_tf32": bool(torch.backends.cuda.matmul.allow_tf32), "cudnn_tf32": bool(cudnn.allow_tf32),
                            "cudnn_benchmark": bool(cudnn.benchmark), "cudnn_deterministic": bool(cudnn.deterministic),
                            "float32_matmul_precision": torch.get_float32_matmul_precision(),
                            "deterministic_algorithms": bool(torch.are_deterministic_algorithms_enabled())},
            "env_vars": {k: os.environ.get(k) for k in ENV_VARS}}


def check_reuse(old_dir, key, nulls) -> list:
    """The records of the null arms `nulls` from the earlier score in old_dir, or ReuseRefused (exit 5) when its reuse key
    is missing, either evaluator is dirty or unknown, scores.json is not the file the key was written with (scores_sha256),
    or any field differs from `key` (fold lists, views, masks, scene content: cameras + photos, evaluator, environment: packages,
    CUDA stack, card, gsplat binary, settings, N1 depth model). The parts come back in score_own_core's record layout for merge_records."""
    from afterframe.eval.run_scene import CHECK_METHODS
    old_dir = Path(old_dir)
    kp, sp = old_dir / REUSE_KEY, old_dir / "scores.json"
    if not kp.exists() or not sp.exists():
        raise ReuseRefused(f"{old_dir} holds no {REUSE_KEY} + scores.json (only a score written by this evaluator version can be reused)")
    old = json.loads(kp.read_text())
    bound = old.pop("scores_sha256", None)
    if bound is None or bound != sha256_file(sp):
        raise ReuseRefused(f"{sp} is not the scores.json its {REUSE_KEY} was written with (scores_sha256 {bound}): a run that "
                           "died between the two writes, an edited file, or a key from before this check")
    for who, k in (("earlier", old), ("this", key)):
        ev = k.get("evaluator") or {}
        if ev.get("dirty") is not False or ev.get("commit") in (None, "unknown"):
            raise ReuseRefused(f"the {who} run's evaluator is {ev} (dirty or unknown: its code is not pinned by a commit)")
    diff = sorted(f for f in set(old) | set(key) if _canon(old.get(f)) != _canon(key.get(f)))
    if diff:
        o, k = old.get("environment"), key.get("environment")
        sub = sorted(s for s in set(o) | set(k) if _canon(o.get(s)) != _canon(k.get(s))) if isinstance(o, dict) and isinstance(k, dict) else []
        raise ReuseRefused(f"{old_dir} differs from this score in {diff}" + (f" (environment: {sub})" if sub else ""))
    s = json.loads(sp.read_text())
    imgs = s.get("images") or []
    if [r["image"] for r in imgs] != list(key["views"]):
        raise ReuseRefused(f"{sp} holds other views than its reuse key")
    miss = [m for m in nulls if any(m not in r["methods"] for r in imgs)]
    if miss:
        raise ReuseRefused(f"{sp} holds no records of {miss}")
    keep = list(nulls) + list(CHECK_METHODS)
    return [dict({k: r[k] for k in ("image", "counted", "frac")},
                 **{p: {m: r[p][m] for m in keep if m in r[p]} for p in REC_PARTS if p in r}) for r in imgs]


def score_fold(es, fold, lists, arms, mask_dir, out_dir, *, lean=True, view_masks=("observed",), nudge=False, nudge_every=0, files=None,
               n1_depth=None, views=None, device="cuda", blocks=None, block_s=None, arm_info=None, reuse_nulls=None, jobs=1,
               spawn=None, only=None) -> dict:
    """Score one fold: floor, N0 (and N1 / N1x4 when `n1_depth`, a depth source with .depth(K, w2c, W, H), is given), the `arms`
    (name -> Method living in the scene's own frame, e.g. from load_splat_arm) and the file arms of `files` (RenderReader) on the
    fold's test views (or the subset `views`), through run_scene.score_own_core -> out_dir/scores.json + out_dir/views.json.
    nudge=False (default): no camera nudge, "refined" = "colour". nudge_every=N: the nudge is run for every Nth scored view as a
    control (scores.json "nudge_control"; rows get psnr_nudged). Train cameras = lists["train"]; a photo in two lists is refused,
    a view named twice is refused. `blocks` (view -> time block, time_blocks) needs the `block_s` it was cut with, recorded in
    meta (rvv draws its own blocks from the descriptors and never reads this column). views.json meta "mask_strata" = the mean
    observed share of the scored views at >= 2 / 5 / 10 seeing training frames (from the masks' summary.json).
    Lossless speed-ups (defaults off = the behaviour of before; out_dir/reuse_key.json is always written beside, LAST and
    atomically, with the sha256 of the scores.json it describes; an earlier key there is removed before scores.json is written):
    reuse_nulls=DIR takes floor / N0 / N1 / N1x4 from the earlier score in DIR (check_reuse: refused, exit 5, on any difference);
    jobs=N splits the methods still to score round-robin over N parts, part 0 here, the others through spawn(names) -> a
    callable returning that part's records (main: a worker process `score ... --worker-methods`); merge_records puts them back
    in the serial order. only=NAMES (worker mode): score just those methods and return {"records": ...}, write nothing."""
    if blocks is not None and block_s is None:
        raise ValueError("blocks given without the block_s they were cut with")
    jobs = int(jobs)
    if jobs < 1 or (jobs > 1 and spawn is None):
        raise ValueError(f"jobs={jobs} needs jobs >= 1 and, above 1, a spawn callable")
    if jobs > 1 and nudge:
        raise ValueError("jobs > 1 with nudge=True is refused (the nudged path is not proven equal across processes)")
    from afterframe.eval import run_scene as R
    from afterframe.eval.nulls import FloorNull, NearestFrame, Reprojected
    train = list(lists["train"])
    vtype = view_types(lists)
    test = list(views) if views is not None else sorted(vtype, key=frame_number)
    stray = [v for v in test if v not in vtype]
    if stray:
        raise ValueError(f"views outside the fold's test lists: {stray[:3]}")
    twice = sorted({v for v in test if test.count(v) > 1})
    if twice:
        raise ValueError(f"view(s) named more than once (each view gives one row per arm): {twice[:3]}")
    if "observed" not in view_masks:
        raise ValueError('views.json is made from the "observed" view mask: keep it in view_masks')
    unfilmed = [k for k in view_masks if k in ("unobserved", "unknown")]
    if unfilmed:
        raise ValueError(f"view mask(s) {unfilmed} are never-filmed pixels: the hold-out evaluator scores fidelity on observed pixels only")
    dev, out_dir, mask_dir = torch.device(device), Path(out_dir), Path(mask_dir)
    refuse_trained_on_views(arms, arm_info, vtype)
    source = bind_masks(mask_dir, train, test)
    mviews = json.loads((mask_dir / "summary.json").read_text()).get("views") or {}
    strata = dict(strata_mean({v: mviews.get(v, {}) for v in test}), n_views=len(test), nv_strata=list(NV_STRATA))
    if only is None:
        out_dir.mkdir(parents=True, exist_ok=True)
    photos = photo_loader(es)
    mean_rgb = train_mean_rgb(photos, train)
    if files is not None and max(abs(a - b) for a, b in zip(files.mean_rgb, mean_rgb)) > 1e-6:
        raise ValueError("the render files were written with another training mean colour than this fold's")
    idx = [es.index(n) for n in train]
    tr_c2w, tr_K = np.linalg.inv(es.w2c[idx]), es.K[idx]
    floor = FloorNull(train, tr_c2w, mean_rgb, dev)
    ext = floor.scene_extent()
    methods = {"floor": floor, "N0": NearestFrame(train, tr_c2w, tr_K, photos, ext, dev)}
    if n1_depth is not None:
        methods["N1"] = Reprojected(train, tr_c2w, tr_K, photos, n1_depth, mean_rgb, 1, extent=ext, device=dev)
        methods["N1x4"] = Reprojected(train, tr_c2w, tr_K, photos, n1_depth, mean_rgb, 4, extent=ext, device=dev)
    clash = sorted((set(methods) | set(R.CHECK_METHODS)) & (set(arms) | set(files.methods if files is not None else ())))
    if clash or (files is not None and set(arms) & set(files.methods)):
        raise ValueError(f"arm name(s) used twice: {clash or sorted(set(arms) & set(files.methods))}")
    methods.update({k: (m if nudge or not m.differentiable else NoNudge(m)) for k, m in arms.items()})
    core = dict(K_of=lambda v: es.K[es.index(v)], w2c_of=lambda v: es.w2c[es.index(v)], load_photo=photos,
                geo_of=lambda v: np.load(mask_dir / (Path(v).stem + ".npz")), sim=align.Sim3(1.0, np.eye(3), np.zeros(3)),
                mean_rgb=mean_rgb, dev=dev, size=(es.height, es.width), pick=[], view_masks=tuple(view_masks), lean=lean)
    if only is not None:                        # worker mode: one part of the methods, nothing written
        miss = [m for m in only if m not in methods]
        if miss:
            raise ValueError(f"worker methods {miss} not loaded here")
        return {"records": R.score_own_core(test, methods={m: methods[m] for m in only}, **core)}
    settings = {"lean": bool(lean), "view_masks": list(view_masks), "nudge": bool(nudge), "nudge_every": int(nudge_every),
                "block_s": None if blocks is None else float(block_s),
                "blocks_sha256": None if blocks is None else hashlib.sha256(_canon(blocks).encode()).hexdigest(),
                "train_mean_rgb": mean_rgb, "image_size": [int(es.height), int(es.width)], "psnr_cap_db": M.PSNR_CAP_DB,
                "pose_nudge_lr": align.DEFAULT_LR, "pose_nudge_steps": align.MAX_REFINE_STEPS, "device": str(dev)}
    nulls = [m for m in methods if m in NULL_NAMES]
    key = dict(provenance(getattr(es, "root", None), {k: list(lists[k]) for k in ("train",) + VIEW_TYPES if k in lists}, source),
               fold=fold, views=list(test), masks=masks_signature(mask_dir, test, source),
               scene_content=scene_content(es, train + [v for v in test if v not in train]), environment=run_environment(dev),
               settings=settings, nulls=nulls,
               n1_depth=None if n1_depth is None else dict(getattr(n1_depth, "identity", {}),
                                                           label=getattr(n1_depth, "label", type(n1_depth).__name__),
                                                           alpha_min=getattr(n1_depth, "alpha_min", None)))
    parts = [check_reuse(reuse_nulls, key, nulls)] if reuse_nulls is not None else []
    todo = [m for m in methods if not (parts and m in nulls)]
    groups = [g for g in (todo[i::jobs] for i in range(jobs)) if g]
    if dev.type == "cuda":
        torch.cuda.reset_peak_memory_stats()
    t0 = time.time()
    if not parts and len(groups) == 1:
        records = R.score_own_core(test, methods=methods, **core)          # the serial call of before
    else:
        waits = []
        try:
            for g in groups[1:]:
                waits.append(spawn(g))
            if groups:
                parts.append(R.score_own_core(test, methods={m: methods[m] for m in groups[0]}, **core))
            for w in waits:
                parts.append(w())
        finally:                                # a part failed (here or in a worker): no worker outlives this call
            for w in waits:
                if getattr(w, "stop", None) is not None:
                    w.stop()
        records = merge_records(parts, list(methods))
    arm_names = list(methods)
    if files is not None:
        for rec, fr in zip(records, R.score_own_core(test, methods=None, files=files, **core)):
            for part in ("methods", "unobserved", "whole_psnr", "view"):
                rec[part].update({m: fr[part][m] for m in files.methods})
        arm_names += list(files.methods)
    secs = time.time() - t0
    control, diffable = None, {}
    if nudge_every and not nudge:
        diffable = {k: m for k, m in arms.items() if m.differentiable}
        if diffable:
            control = {"every": int(nudge_every), "images": R.score_own_core(test[::nudge_every], methods=diffable, **core)}
    if nudge:                                   # every view was nudged: "refined" of a differentiable arm is the nudged result
        diffable = {k: m for k, m in arms.items() if m.differentiable}
    nudged = {(r["image"], a): _val(r["view"][a]["refined"]["observed"]["psnr"], True)
              for r in (records if nudge else control["images"] if control else []) for a in diffable}
    info = {k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")} for k, v in (arm_info or {}).items()}
    trained = {k: v.get("_trained") for k, v in (arm_info or {}).items()}

    def extra(arm, v):
        e = {"trained_on_view": (v in trained[arm]) if trained.get(arm) is not None else (False if arm in ("floor", "N0", "N1", "N1x4") else None)}
        if int(info.get(arm, {}).get("supersample", 1)) != 1:
            e["trained_photos"] = info[arm].get("trained_photos_kind") or f"other photos (supersample {info[arm]['supersample']})"
        if blocks is not None:
            e["block"] = blocks[v]
        if (v, arm) in nudged:
            e["psnr_nudged"] = nudged[(v, arm)]
        return e
    rows = view_rows(records, arm_names, fold, vtype, es.height * es.width, extra)
    prov = provenance(getattr(es, "root", None), {k: list(lists[k]) for k in ("train",) + VIEW_TYPES if k in lists}, source)
    meta = {"fold": fold, "lean": bool(lean), "view_masks": list(view_masks), "nudge": bool(nudge), "nudge_every": int(nudge_every),
            "refined": ("a COPY of 'colour' for every arm (nudge false: no arm was nudged in the main records; psnr_nudged rows come "
                        "from nudge_control)") if not nudge else
                       "the nudged result for differentiable arms; a COPY of 'colour' for the others (nulls, file arms)",
            "block_s": None if blocks is None else float(block_s), "mask_strata": strata, "n_train": len(train), "n_views": len(test), "n_views_fold": len(vtype), "methods": arm_names, "arms": info,
            "file_arms": None if files is None else {"root": str(files.root), "commit": files.commit, "run": files.run,
                                                     "method_meta": {k: fm.method_meta for k, fm in files.methods.items()}},
            "n1_depth": None if n1_depth is None else getattr(n1_depth, "label", type(n1_depth).__name__),
            "cameras": "reference cameras of the joint solve; every arm lives in the scene's own frame (identity; same_frame checked)",
            "train_mean_rgb": mean_rgb, "image_size": [int(es.height), int(es.width)], "psnr_cap_db": M.PSNR_CAP_DB,
            "pose_nudge_lr": align.DEFAULT_LR, "pose_nudge_steps": align.MAX_REFINE_STEPS, "seconds": secs,
            "seconds_per_view": secs / max(len(test), 1), "device": str(dev),
            "peak_vram_gib": torch.cuda.max_memory_allocated() / 2 ** 30 if dev.type == "cuda" else None}
    if reuse_nulls is not None or jobs > 1:     # only when a speed-up ran: where the nulls came from, how the arms were split
        meta["fast"] = {"jobs": jobs, "groups": groups, "reused_nulls": None if reuse_nulls is None else
                        {"from": str(Path(reuse_nulls).resolve()), "methods": nulls}}
    scores = dict(prov, meta=meta, images=records, checks=instrument_checks(records))
    if control is not None:
        scores["nudge_control"] = control
    (out_dir / REUSE_KEY).unlink(missing_ok=True)          # never an earlier run's key beside the scores.json written now
    _dump(out_dir / "scores.json", scores)
    _dump(out_dir / "views.json", dict(prov, meta={k: meta[k] for k in ("fold", "lean", "nudge", "nudge_every", "n_views", "n_views_fold",
                                                                         "n_train", "view_masks", "methods", "arms", "n1_depth",
                                                                         "train_mean_rgb", "psnr_cap_db", "image_size", "block_s",
                                                                         "mask_strata")},
                                       row_keys=list(ROW_KEYS), row_doc=ROW_DOC, rows=rows))
    tmp = out_dir / (REUSE_KEY + ".tmp")                     # last, atomically: a key exists only beside the scores it describes
    _dump(tmp, dict(key, scores_sha256=sha256_file(out_dir / "scores.json")))
    os.replace(tmp, out_dir / REUSE_KEY)
    return {"scores": scores, "rows": rows}


RESIZE_REFUSED = ("resampling a render to the benchmark size is refused: on this room the full-size camera is not 2 x the benchmark "
                  "camera (focal -1.37 px, centre -0.50 px), so a picture resized that way is drawn in another camera (a perfect "
                  "full-size picture tops out at 33-37 dB instead of 42.7). Draw the file arm again at the benchmark size, or at 2x in "
                  "the camera holdout.scale_K(K, 2) that Supersampled uses and average 2 x 2 yourself.")


def import_files(src_dir, names, method, out_root, size, mean_rgb, pattern="{stem}.png", resize=False, run_meta=None) -> dict:
    """8-bit PNG renders of a file arm (src_dir/<pattern>, one per view) -> the render_files.RenderWriter layout under
    out_root/<method>/ (16-bit, value * 257: lossless), every pixel claimed, alpha 1, no camera steps. Another size than the
    benchmark's is refused, and so is resize=True (RESIZE_REFUSED: not camera-correct). run_meta = what every method under
    out_root shares (the scene); where THIS method's files came from (source folder, pattern, evaluator commit) is per method
    (meta.json "method_meta"), so several methods can be imported into one folder."""
    import cv2
    from afterframe.eval import render_files as RF
    if resize:
        raise ValueError(RESIZE_REFUSED)
    H, W = int(size[0]), int(size[1])
    names = list(names)
    run = dict(run_meta or {}, set=SET, list_sha256={"views": sha256_lines(names)},
               reference_depth="none (render files; the masks are applied when they are scored)", imported_from="8-bit PNG files")
    own = {"source": str(Path(src_dir).resolve()), "pattern": pattern, "evaluator": evaluator_commit()}
    w = RF.RenderWriter(out_root, (H, W), mean_rgb, run_meta=run, method_meta=own)
    one = torch.ones(H, W)
    seen = set()
    for fname in names:
        p = Path(src_dir) / pattern.format(stem=Path(fname).stem)
        arr = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        if arr is None:
            raise ValueError(f"cannot read {p}")
        if arr.dtype != np.uint8 or arr.ndim != 3 or arr.shape[2] != 3:
            raise ValueError(f"{p}: need an 8-bit RGB image, got {arr.dtype} {arr.shape}")
        seen.add(tuple(arr.shape[:2]))
        if tuple(arr.shape[:2]) != (H, W):
            raise ValueError(f"{p} is {arr.shape[0]}x{arr.shape[1]} (H x W), the benchmark is {H}x{W}: {RESIZE_REFUSED}")
        w.add(method, fname, torch.from_numpy(np.ascontiguousarray(arr[..., ::-1])).float() / 255.0, one.bool(), one, None, None, False)
    w.finish()
    return {"method": method, "views": len(names), "source_sizes": sorted(seen), "out": str(Path(out_root) / method)}


def native_test_psnr(run, device="cuda") -> dict:
    """Whole-picture raw PSNR of a run's OWN test list at its native size, the way the trainer computed `test_psnr_mean`: the
    trainer's render in the recorded rasterize mode, the trainer's photo loader, torchmetrics PSNR per photo, plain mean."""
    from torchmetrics.image import PeakSignalNoiseRatio

    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.recon import train_gsplat as stock
    from afterframe.recon.train_a2 import render_mode
    run = Path(run)
    cfg = json.loads((run / "config.json").read_text())
    refuse_unless_allowed(cfg["scene"])
    ck = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)
    sc = load_colmap_scene(cfg["scene"], cfg["images"])
    splats = {k: v.to(device) for k, v in ck["splats"].items()}
    psnr = PeakSignalNoiseRatio(data_range=1.0).to(device)
    per = {}
    with torch.no_grad():
        for fname in cfg["test_names"]:
            i = sc.index(fname)
            pred, _, _ = render_mode(splats, torch.from_numpy(sc.w2c[i]).float().to(device)[None], torch.from_numpy(sc.K[i]).float().to(device)[None],
                                     sc.width, sc.height, ck["sh_degree"], cfg.get("rasterize_mode", "classic"))
            gt = stock.load_images(sc, [fname], device).float() / 255.0
            per[fname] = psnr(pred.permute(0, 3, 1, 2), gt.permute(0, 3, 1, 2)).item()
    mp = run / "metrics.json"
    met = json.loads(mp.read_text()) if mp.exists() else {}
    stored = met.get("test_psnr_mean", (met.get("mean") or {}).get("psnr"))
    mean = float(np.mean(list(per.values()))) if per else float("nan")
    return {"set": SET, "evaluator": evaluator_commit(), "run": str(run), "scene": str(Path(cfg["scene"]).resolve()),
            "list_sha256": {"test": sha256_lines(list(cfg["test_names"]))}, "reference_depth": "none (whole picture, no mask)",
            "image_size": [int(sc.height), int(sc.width)], "n": len(per), "psnr_mean": mean, "stored_test_psnr_mean": stored,
            "diff": None if stored is None else mean - stored}


def known_answer_native(run_dir) -> float:
    return native_test_psnr(run_dir)["psnr_mean"]


# ------------------------------------------------------------------------------------------------ command line
def _names(arg) -> list:
    from afterframe.ingest.colmap_scene import read_list
    return list(dict.fromkeys(n for p in arg.split(",") for n in read_list(p)))


def _summary(rows):
    arms = list(dict.fromkeys(r["arm"] for r in rows))
    mean = lambda xs: float(np.mean(xs)) if xs else float("nan")
    print(f"{'arm':14}{'type':>5}{'n':>5}{'obs share':>10}{'psnr raw':>10}{'colour':>9}{'lpips raw':>10}{'whole raw':>10}   (observed pixels; DEV)")
    for a in arms:
        for t in VIEW_TYPES:
            rs = [r for r in rows if r["arm"] == a and r["view_type"] == t]
            if rs:
                g = lambda k: mean([r[k] for r in rs if r[k] is not None])
                print(f"{a:14}{t:>5}{len(rs):>5}{g('observed_share'):>10.3f}{g('psnr_raw'):>10.2f}{g('psnr_colour'):>9.2f}{g('lpips_raw'):>10.3f}{g('whole_psnr_raw'):>10.2f}")


class _Worker:
    """One score worker process of worker_spawner. Calling it waits for the worker and returns its records (a worker that failed
    raises: never a silent gap); stop() ends it if it still runs (SIGTERM, then SIGKILL after `grace` s), closes its log and
    removes its pickle. score_fold stops every worker in a finally, so a failing part never leaves the others running."""

    def __init__(self, names, cmdline, pkl, log):
        self.names, self.pkl, self.log, self.done = list(names), pkl, log, False
        self._f = open(log, "w")
        self.proc = subprocess.Popen(cmdline, stdout=self._f, stderr=subprocess.STDOUT, cwd=os.getcwd())

    def __call__(self):
        import pickle
        rc = self.proc.wait()
        self.done = True
        self._f.close()
        if rc != 0 or not self.pkl.exists():
            raise RuntimeError(f"score worker {self.names} failed (exit {rc}); log {self.log}")
        recs = pickle.loads(self.pkl.read_bytes())
        self.pkl.unlink()
        return recs

    def stop(self, grace=30.0):
        if not self.done:
            if self.proc.poll() is None:
                self.proc.terminate()
                try:
                    self.proc.wait(timeout=grace)
                except subprocess.TimeoutExpired:
                    self.proc.kill()
                    self.proc.wait()
            self.done = True
        self._f.close()
        self.pkl.unlink(missing_ok=True)


def worker_spawner(argv, out_dir):
    """spawn(names) for score_fold(jobs=N): starts `python -m afterframe.eval.holdout <the same score argv> --worker-methods
    NAMES --worker-out PKL` (same interpreter, same -I) at once and returns a _Worker: calling it gives that worker's records.
    A worker that fails raises (never a silent gap); its stdout + stderr go to out_dir/worker_<i>.log, i = 0, 1, ... in the
    order of the spawns of this spawner."""
    import itertools
    keep, skip, count = [], 0, itertools.count()
    for x in argv:                              # the worker scores its part only: no --jobs / --reuse-nulls of its own
        if skip:
            skip -= 1
        elif x in ("--jobs", "--reuse-nulls"):
            skip = 1
        elif not x.startswith(("--jobs=", "--reuse-nulls=")):
            keep.append(x)

    def spawn(names):
        i = next(count)
        pkl, log = Path(out_dir) / f".worker_{i}.pkl", Path(out_dir) / f"worker_{i}.log"
        pkl.unlink(missing_ok=True)
        cmdline = [sys.executable] + (["-I"] if sys.flags.isolated else []) + ["-m", "afterframe.eval.holdout", *keep,
                                                                                 "--worker-methods", ",".join(names), "--worker-out", str(pkl)]
        return _Worker(names, cmdline, pkl, log)
    return spawn


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def cmd(label, *opts):
        p = sub.add_parser(label)
        for o in opts:
            flag, kw = (o, {}) if isinstance(o, str) else o
            p.add_argument(flag, **kw)
        p.add_argument("--images", default="images")
        p.add_argument("--device", default="cuda")
        return p
    INT0, FLAG = {"type": int, "default": 0}, {"action": "store_true"}
    cmd("lists", "--tracks", ("--heldout", {"type": int}), "--out")
    cmd("scene", "--ref-scene", "--tracks", "--aligned", "--ff", ("--heldout", {"type": int}), "--out")
    cmd("check", "--frozen", "--ref-scene", "--tracks", "--aligned", "--ff", "--tmp", ("--folds", {"default": "2,3,4"}))
    cmd("blocks", "--frames-json", "--list", ("--block-s", {"type": float, "default": BLOCK_S}))
    cmd("refdepth", "--scene", "--list", "--out", "--run", "--cloud", ("--overwrite", FLAG))
    cmd("masks", "--scene", "--depth", "--train", "--test", "--out", ("--shift", INT0), ("--scale", {"type": float, "default": 1.0}),
        ("--every", INT0), ("--first", INT0))
    cmd("score", "--scene", "--fold", "--masks", "--out", ("--arm", {"action": "append", "default": []}), "--n1-depth", "--files", "--views",
        ("--every", INT0), ("--first", INT0), ("--no-lean", FLAG), ("--nudge", FLAG), ("--nudge-every", INT0), "--pose-shift-control",
        ("--pose-shift", {"type": int, "default": 10}), "--frames-json", ("--block-s", {"type": float, "default": BLOCK_S}), "--inputs-manifest",
        "--reuse-nulls", ("--jobs", {"type": int, "default": 1}), "--worker-methods", "--worker-out")
    cmd("import", "--src", "--list", "--method", "--out", "--scene", ("--pattern", {"default": "{stem}.png"}), ("--resize", FLAG))
    cmd("native", "--run")
    a = ap.parse_args(argv)
    pick = lambda v: (v[::a.every] if a.every else v)[:a.first or None]
    for attr in ("out", "tmp"):
        if getattr(a, attr, None):
            refuse_out(getattr(a, attr), fresh=a.cmd in ("lists", "scene") and attr == "out")

    if a.cmd in ("lists", "scene"):
        import pycolmap
        rec_t = pycolmap.Reconstruction(str(a.tracks))
        L = fold_lists([Path(im.name).name for im in rec_t.images.values()], a.heldout)
        out = Path(a.out)
        info = {"counts": {k: len(v) for k, v in L.items()}, "tracks": str(Path(a.tracks).resolve()), "heldout_clip": int(a.heldout)}
        if a.cmd == "scene":
            refuse_unless_allowed(a.ref_scene)
            info["scene"] = write_fold_scene(a.ref_scene, a.tracks, L["train"], out, rec_t=rec_t)
            held = [Path(im.name).name for im in rec_t.images.values() if clip_index(im.name) == a.heldout]
            info["depth"] = fold_depth(a.aligned, a.ff, L["train"], held, out / "aligned_fold.npz")
        out.mkdir(parents=True, exist_ok=True)
        hashes = write_lists(L, out / "lists")
        _dump(out / "fold.json", dict(provenance(a.ref_scene if a.cmd == "scene" else None, L, "none (fold inputs)"), **info, lists_sha256=hashes))
        print(json.dumps(info))
    elif a.cmd == "check":
        res = check_frozen(a.frozen, a.ref_scene, a.tracks, a.aligned, a.ff, a.tmp, tuple(int(x) for x in a.folds.split(",")))
        print(json.dumps(dict(provenance(a.ref_scene, {}, "none (fold inputs check)"), frozen=str(Path(a.frozen).resolve()),
                              tracks=str(Path(a.tracks).resolve()), folds=res), indent=1, default=_js))
        raise SystemExit(0 if all(r["pass"] for r in res.values()) else 1)
    elif a.cmd == "blocks":
        names = _names(a.list)
        b = time_blocks(names, load_timestamps(a.frames_json), a.block_s)
        print(json.dumps(dict(provenance(None, {"list": names}, "none (time blocks)"), frames_json=str(Path(a.frames_json).resolve()),
                              block_s=a.block_s, views=len(b), blocks=len(set(b.values())), by_view=b)))
    elif a.cmd == "refdepth":
        m = ref_depth(load_eval_scene(a.scene, a.images), _names(a.list), a.out, run=a.run, cloud=a.cloud, device=a.device, overwrite=a.overwrite)
        print(json.dumps({k: m[k] for k in ("reference_depth", "finite_share_mean", "rendered_now", "seconds")}, default=_js))
    elif a.cmd == "masks":
        s = build_masks(load_eval_scene(a.scene, a.images), a.depth, _names(a.train), pick(_names(a.test)), a.out, device=a.device,
                        shift=a.shift, scale=a.scale)
        print(json.dumps({k: s.get(k) for k in ("tables", "seconds", "shift", "scale", "control", "n_test", "strata")}, default=_js))
    elif a.cmd == "score":
        from afterframe.eval.nulls import SplatDepth
        from afterframe.eval.render_files import RenderReader
        es, lists = load_eval_scene(a.scene, a.images), read_fold_lists(a.scene)
        test_all = test_views(lists)
        views = pick(_names(a.views) if a.views else test_all)
        arms, inner, info = {}, {}, {}
        work = None if a.worker_methods is None else a.worker_methods.split(",")
        if work is not None and (a.reuse_nulls or a.jobs != 1 or not a.worker_out):
            raise SystemExit("--worker-methods is the worker side of --jobs: give --worker-out, no --reuse-nulls / --jobs")
        need = None if work is None else set(work) | ({a.n1_depth} if {"N1", "N1x4"} & set(work) else set()) | \
            ({a.pose_shift_control} if a.pose_shift_control and f"{a.pose_shift_control}_pose{a.pose_shift}" in work else set())
        for spec in a.arm:
            label, rest = spec.split("=", 1)
            if need is not None and label not in need:          # a worker loads only the arms of its part
                continue
            run, flags = rest.split(",")[0], set(rest.split(",")[1:])
            if flags - {"x2", "oracle", "leaky"}:
                raise SystemExit(f"--arm {spec}: unknown flag(s) {sorted(flags - {'x2', 'oracle', 'leaky'})}")
            arms[label], inner[label], info[label] = load_splat_arm(run, lists["train"], test_all, a.device, 2 if "x2" in flags else 1,
                                                                   "oracle" in flags, "leaky" in flags, es, a.inputs_manifest)
        if a.pose_shift_control and (need is None or a.pose_shift_control in need):
            src = a.pose_shift_control
            label = f"{src}_pose{a.pose_shift}"
            arms[label] = WrongPose(arms[src], [es.w2c[es.index(v)] for v in test_all], a.pose_shift)
            info[label] = dict(info[src], control=f"answers with the picture at the pose {a.pose_shift} test views on")
        n1 = None
        if a.n1_depth and (need is None or a.n1_depth in need):
            check_n1_source(a.n1_depth, info)                      # never the depth of an oracle / leaky arm
            n1 = SplatDepth(inner[a.n1_depth])
            n1.label = f"splat depth of arm {a.n1_depth} at benchmark size ({info[a.n1_depth]['run']})"
            n1.identity = {"arm": a.n1_depth, **{k: info[a.n1_depth].get(k) for k in ("run", "ckpt_sha256", "rasterize_mode", "supersample")}}
        files = RenderReader(a.files, (es.height, es.width), views) if a.files else None
        blocks = time_blocks(views, load_timestamps(a.frames_json), a.block_s) if a.frames_json else None
        kw = dict(lean=not a.no_lean, nudge=a.nudge, nudge_every=a.nudge_every, files=files, n1_depth=n1, views=views, device=a.device,
                  blocks=blocks, arm_info=info, block_s=a.block_s if a.frames_json else None)
        if work is not None:
            res = score_fold(es, a.fold or Path(a.scene).name, lists, arms, a.masks, a.out, only=work, **dict(kw, files=None, nudge_every=0))
            import pickle
            tmp = Path(a.worker_out + ".tmp")
            tmp.write_bytes(pickle.dumps(res["records"], protocol=pickle.HIGHEST_PROTOCOL))
            tmp.replace(a.worker_out)
            return
        res = score_fold(es, a.fold or Path(a.scene).name, lists, arms, a.masks, a.out, reuse_nulls=a.reuse_nulls, jobs=a.jobs,
                         spawn=worker_spawner(sys.argv[1:] if argv is None else list(argv), a.out), **kw)
        _summary(res["rows"])
        m = res["scores"]["meta"]
        print(json.dumps({"views": m["n_views"], "seconds": m["seconds"], "seconds_per_view": m["seconds_per_view"],
                          "peak_vram_gib": m["peak_vram_gib"], "checks": res["scores"]["checks"]}, default=_js))
    elif a.cmd == "import":
        es, lists = load_eval_scene(a.scene, a.images), read_fold_lists(a.scene)
        print(json.dumps(import_files(a.src, _names(a.list), a.method, a.out, (es.height, es.width), train_mean_rgb(photo_loader(es), lists["train"]),
                                      a.pattern, a.resize, {"scene": str(Path(a.scene).resolve())})))
    elif a.cmd == "native":
        print(json.dumps(native_test_psnr(a.run, a.device), default=_js))


if __name__ == "__main__":
    main()
