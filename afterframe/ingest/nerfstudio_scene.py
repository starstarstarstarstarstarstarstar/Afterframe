"""Nerfstudio-format scenes (Nerfbusters): transforms.json -> world-to-camera, OpenCV axes.

transforms.json holds camera-to-world matrices in OpenGL axes (x right, y up, camera looks down -z). The OpenCV
camera frame (x right, y down, looks down +z) is the OpenGL one with y and z negated: c2w_cv = c2w_gl @ diag(1,-1,-1,1);
w2c = inverse. The json's pinhole + OPENCV distortion (k1,k2,p1,p2) are per file unless a frame carries its own.

Two passes (PREREG open item S6, resolved from the dataset's own code): the Nerfbusters README trains with
`--eval-mode eval-frame-index --train-frame-indices 0 --eval-frame-indices 1`, and the nerfbusters-changes branch of
nerfstudio parses the frame index from the file name: `frame_00001.png` (two "_" parts) -> index 0, `frame_1_00001.png`
-> index 1. So pass A (train capture) = `frame_NNNNN`, pass B (evaluation capture) = `frame_1_NNNNN`.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np

FLIP = np.diag([1.0, -1.0, -1.0, 1.0])
PASS_DOC = {
    "rule": "file name frame_NNNNN = frame index 0 = train; frame_1_NNNNN = frame index 1 = eval",
    "urls": [
        "https://github.com/ethanweber/nerfbusters/blob/main/README_NERF_EXPERIMENTS.md "
        "('--eval-mode eval-frame-index --train-frame-indices 0 --eval-frame-indices 1')",
        "https://github.com/nerfstudio-project/nerfstudio/blob/nerfbusters-changes/nerfstudio/data/dataparsers/nerfstudio_dataparser.py "
        "(train_frame_indices default (0,), eval_frame_indices (1,); frame_index = 0 if len(basename.split('_')) == 2 else int(basename.split('_')[1]))",
        "https://github.com/ethanweber/nerfbusters/blob/main/README.md ('two videos where one is for training and the -eval one is for evaluation')",
    ],
}


def frame_index(basename: str) -> int:
    """Frame (pass) index from a Nerfbusters file name, exactly as the dataset's nerfstudio fork reads it."""
    parts = basename.split("_")
    return 0 if len(parts) == 2 else int(parts[1])


def c2w_gl_to_w2c_cv(c2w_gl: np.ndarray) -> np.ndarray:
    c2w = np.asarray(c2w_gl, float) @ FLIP
    return np.linalg.inv(c2w)


def umeyama(src: np.ndarray, dst: np.ndarray):
    """Similarity (s, R, t) minimising |dst - (s R src + t)|."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    X, Y = src - mu_s, dst - mu_d
    U, S, Vt = np.linalg.svd(Y.T @ X / len(src))
    D = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        D[2, 2] = -1
    R = U @ D @ Vt
    s = np.trace(np.diag(S) @ D) / X.var(0).sum()
    return s, R, mu_d - s * R @ mu_s


def parse_transforms(tj: dict):
    """-> names, cameras{0: ...}, w2c (N,4,4), cam_of, from a transforms.json dict. Per-frame intrinsics become cameras."""
    glob = {k: tj[k] for k in ("fl_x", "fl_y", "cx", "cy", "w", "h", "camera_model", "k1", "k2", "k3", "k4", "p1", "p2") if k in tj}
    frames = sorted(tj["frames"], key=lambda f: os.path.basename(f["file_path"]))
    cams, key_of, names, w2c, cam_of = {}, {}, [], [], []
    for fr in frames:
        g = {**glob, **{k: fr[k] for k in glob if k in fr}}
        for need in ("fl_x", "fl_y", "cx", "cy", "w", "h"):
            if need not in g:
                raise ValueError(f"transforms.json: no {need} for {fr['file_path']}")
        model = g.get("camera_model", "OPENCV" if any(k in g for k in ("k1", "k2", "p1", "p2")) else "PINHOLE")
        if model == "OPENCV_FISHEYE":
            dist = [g.get(k, 0.0) for k in ("k1", "k2", "k3", "k4")]
        elif model in ("OPENCV", "PINHOLE", "SIMPLE_PINHOLE"):
            dist = [g.get(k, 0.0) for k in ("k1", "k2", "p1", "p2")] + ([g["k3"]] if "k3" in g else [])
            if g.get("k4"):
                raise ValueError("k4 on a non-fisheye model: cannot undistort exactly")
            model = "OPENCV" if any(dist) else "PINHOLE"
        else:
            raise ValueError(f"camera_model {model!r} cannot be undistorted exactly here")
        key = (model, tuple(dist), g["fl_x"], g["fl_y"], g["cx"], g["cy"], g["w"], g["h"])
        if key not in key_of:
            key_of[key] = len(key_of)
            cams[key_of[key]] = dict(width=int(g["w"]), height=int(g["h"]), fx=g["fl_x"], fy=g["fl_y"], cx=g["cx"], cy=g["cy"],
                                     model=model, dist=dist)
        cam_of.append(key_of[key])
        names.append(os.path.basename(fr["file_path"]))
        w2c.append(c2w_gl_to_w2c_cv(np.array(fr["transform_matrix"], float)))
    return names, cams, np.stack(w2c), cam_of


def load_nerfbusters(name: str, src: Path):
    import pycolmap
    from afterframe.ingest.normalise import RawScene

    tj = json.loads((src / "transforms.json").read_text())
    names, cams, w2c, cam_of = parse_transforms(tj)
    if len(cams) != 1:
        raise ValueError(f"{name}: {len(cams)} camera/intrinsics sets; not guessing, scene skipped")
    paths = [src / "images" / n for n in names]
    missing = [p.name for p in paths if not p.exists()]
    if missing:
        raise FileNotFoundError(f"{len(missing)} frames missing on disk, e.g. {missing[:2]}")
    if "ply_file_path" in tj or "applied_transform" in tj or "applied_scale" in tj:
        raise ValueError(f"{name}: json carries ply_file_path/applied_transform/applied_scale; frame handling not written")
    # sparse points: the original COLMAP model; brought into the json's frame by a similarity fit on camera centres
    pts, rgb, notes = np.zeros((0, 3)), np.zeros((0, 3), np.uint8), {}
    sp = src / "colmap" / "sparse" / "0"
    if sp.exists():
        rec = pycolmap.Reconstruction(str(sp))
        by = {Path(im.name).name: im for im in rec.images.values()}
        common = [n for n in names if n in by]
        if len(common) >= 10:
            ci = np.array([np.linalg.inv(np.vstack([by[n].cam_from_world().matrix(), [0, 0, 0, 1]]))[:3, 3] for n in common])
            idx = [names.index(n) for n in common]
            cj = np.array([np.linalg.inv(w2c[i])[:3, 3] for i in idx])
            s, R, t = umeyama(ci, cj)
            res = np.linalg.norm(cj - (s * ci @ R.T + t), axis=1)
            nn = np.sort(np.linalg.norm(cj[:, None] - cj[None], axis=-1), 1)[:, 1]
            # orientation agreement: R_json_c2w vs R @ R_colmap_c2w
            ang = []
            for n, i in zip(common, idx):
                Rc = np.linalg.inv(np.vstack([by[n].cam_from_world().matrix(), [0, 0, 0, 1]]))[:3, :3]
                Rj = np.linalg.inv(w2c[i])[:3, :3]
                # json c2w (OpenCV) = R @ Rc  up to the camera-axis convention (colmap is OpenCV too)
                d = Rj.T @ (R @ Rc)
                ang.append(np.degrees(np.arccos(np.clip((np.trace(d) - 1) / 2, -1, 1))))
            pl = list(rec.points3D.values())
            P = np.array([p.xyz for p in pl], float).reshape(-1, 3)
            pts = s * P @ R.T + t
            rgb = np.array([p.color for p in pl], np.uint8).reshape(-1, 3)
            notes["points"] = dict(
                source="colmap/sparse/0 points3D, similarity-fitted to the json's cameras",
                fit_scale=float(s), fit_rms_over_camera_spacing=float(np.sqrt((res ** 2).mean()) / np.median(nn)),
                fit_n_cameras=len(common), fit_orientation_median_deg=float(np.median(ang)), fit_orientation_max_deg=float(np.max(ang)))
    else:
        notes["points"] = dict(source="none: no colmap/ folder; points3D is empty (needs another initialiser)")
    if len(pts) == 0:
        notes.setdefault("points", {})["warning"] = "zero points: the trainer needs another initialiser"
    pa = [n for n in names if frame_index(n) == 0]
    pb = [n for n in names if frame_index(n) == 1]
    if len(pa) + len(pb) != len(names):
        raise ValueError(f"{name}: file names with a frame index other than 0/1")
    notes["pass_documentation"] = PASS_DOC
    return RawScene(name=name, dataset="nerfbusters", names=names, paths=paths, cam_of=cam_of, cameras=cams, w2c=w2c,
                    points=pts, points_rgb=rgb, passes={"A": pa, "B": pb}, notes=notes)
