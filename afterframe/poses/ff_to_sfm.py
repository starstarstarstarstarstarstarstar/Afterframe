"""A3 camera estimation, step 2 of 2. Runs in OUR environment (.venv): turns the .npz of `ff_da3.py` into the folder `run_sfm` writes,
so `a1.build(..., reuse_sfm=DIR)` and the stock trainer read it without knowing where the cameras came from.

    .venv/bin/python -m afterframe.poses.ff_to_sfm --npz X.npz --images DIR --out SFM_DIR [--points 130000] [--seed 0]

Folder written (same layout as run_sfm):  images/ (symlinks to the training photos) · sparse/0/{cameras,images,points3D,...}.bin ·
sfm.json (keys a1.sfm_matches reads: mapper, camera_model, seed, images_given, images_registered; plus `source`).
Cameras: one PINHOLE camera per photo (fx, fy, cx, cy for the ORIGINAL photo size, from the npz `K`); poses = the npz `w2c`.
Starting points: `--points` (default 130,000; COLMAP's A1 folder for the same scene has 129,573) taken from the model's own depth:
per photo keep pixels whose confidence is in the top half of that photo, draw an equal share of the points at random
(seeded), lift each with depth + K_proc + w2c, colour from the photo resized to the processed size. Printed: the count written
and the count COLMAP's folder has, when `--compare-with DIR` is given.

`sfm.json` says mapper "incremental" and camera_model "PINHOLE" ONLY because `a1.sfm_matches` compares those two strings to decide
a folder may be reused; the true source is the key `source`.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
from pathlib import Path

import numpy as np

SOURCE = "depth-anything-3 0.1.1, depth-anything/DA3-BASE"


def rotmat_to_quat_wxyz(R: np.ndarray) -> np.ndarray:
    m = R
    t = np.trace(m)
    if t > 0:
        s = np.sqrt(t + 1) * 2
        q = [0.25 * s, (m[2, 1] - m[1, 2]) / s, (m[0, 2] - m[2, 0]) / s, (m[1, 0] - m[0, 1]) / s]
    else:
        i = int(np.argmax(np.diag(m)))
        j, k = (i + 1) % 3, (i + 2) % 3
        s = np.sqrt(m[i, i] - m[j, j] - m[k, k] + 1) * 2
        q = [0.0] * 4
        q[0] = (m[k, j] - m[j, k]) / s
        q[1 + i] = 0.25 * s
        q[1 + j] = (m[j, i] + m[i, j]) / s
        q[1 + k] = (m[k, i] + m[i, k]) / s
    q = np.array(q)
    q = q / np.linalg.norm(q)
    return q if q[0] >= 0 else -q


def sample_points(d: dict, images_dir: Path, n_points: int, seed: int):
    """-> xyz [P,3], rgb [P,3] uint8 from the confident part of each photo's depth."""
    from PIL import Image
    rng = np.random.default_rng(seed)
    n = len(d["names"])
    h, w = (int(x) for x in d["proc_hw"])
    per = max(1, n_points // n)
    uu, vv = np.meshgrid(np.arange(w), np.arange(h))
    xs, cs = [], []
    for i in range(n):
        conf, depth = d["conf"][i], d["depth"][i]
        ok = np.isfinite(depth) & (depth > 0) & (conf >= np.median(conf))
        sel = np.flatnonzero(ok.ravel())
        if len(sel) == 0:
            continue
        sel = rng.choice(sel, size=min(per, len(sel)), replace=False)
        u, v, z = uu.ravel()[sel], vv.ravel()[sel], depth.ravel()[sel].astype(np.float64)
        K = d["K_proc"][i]
        cam = np.stack([(u - K[0, 2]) / K[0, 0] * z, (v - K[1, 2]) / K[1, 1] * z, z], 1)
        T = d["w2c"][i]
        xs.append((cam - T[:3, 3]) @ T[:3, :3])               # R^T (x_cam - t)
        with Image.open(images_dir / str(d["names"][i])) as im:
            rgb = np.asarray(im.convert("RGB").resize((w, h), Image.LANCZOS))
        cs.append(rgb[v, u])
    return np.concatenate(xs), np.concatenate(cs).astype(np.uint8)


def write_text_model(path: Path, d: dict, xyz, rgb):
    path.mkdir(parents=True, exist_ok=True)
    n = len(d["names"])
    with open(path / "cameras.txt", "w") as f:
        for i in range(n):
            K, (W, H) = d["K"][i], d["orig_wh"][i]
            f.write(f"{i + 1} PINHOLE {int(W)} {int(H)} {float(K[0, 0])!r} {float(K[1, 1])!r} {float(K[0, 2])!r} {float(K[1, 2])!r}\n")
    with open(path / "images.txt", "w") as f:
        for i in range(n):
            T = d["w2c"][i]
            q = rotmat_to_quat_wxyz(T[:3, :3])
            f.write(f"{i + 1} {float(q[0])!r} {float(q[1])!r} {float(q[2])!r} {float(q[3])!r} {float(T[0, 3])!r} {float(T[1, 3])!r} {float(T[2, 3])!r} {i + 1} {d['names'][i]}\n\n")
    with open(path / "points3D.txt", "w") as f:
        for j in range(len(xyz)):
            f.write(f"{j + 1} {float(xyz[j, 0])!r} {float(xyz[j, 1])!r} {float(xyz[j, 2])!r} {int(rgb[j, 0])} {int(rgb[j, 1])} {int(rgb[j, 2])} 0.0\n")


def convert(npz, images_dir, out_dir, *, n_points: int = 130000, seed: int = 0, compare_with=None) -> dict:
    import pycolmap
    z = np.load(npz, allow_pickle=False)
    d = {k: z[k] for k in z.files}
    names = [str(x) for x in d["names"]]
    out = Path(out_dir)
    img = out / "images"
    img.mkdir(parents=True, exist_ok=True)
    for nme in names:
        dst = img / nme
        if not dst.exists():
            os.symlink((Path(images_dir) / nme).resolve(), dst)
    stray = sorted(set(p.name for p in img.iterdir()) - set(names))
    if stray:
        raise ValueError(f"images folder holds photos outside the npz list: {stray[:5]}")
    xyz, rgb = sample_points(d, Path(images_dir), n_points, seed)
    tmp = out / "_text"
    write_text_model(tmp, d, xyz, rgb)
    rec = pycolmap.Reconstruction(str(tmp))
    sp = out / "sparse" / "0"
    sp.mkdir(parents=True, exist_ok=True)
    for f in sp.iterdir():
        f.unlink()
    rec.write_binary(str(sp))
    shutil.rmtree(tmp)
    meta = json.loads(str(d["meta_json"]))
    info = {"mapper": "incremental", "camera_model": "PINHOLE", "seed": seed, "images_given": len(names),
            "images_registered": int(rec.num_reg_images()), "num_points3D": int(rec.num_points3D()),
            "model_sizes": {"0": int(rec.num_reg_images())}, "other_model_sizes": {},
            "source": SOURCE, "ff": meta, "seams": json.loads(str(d["seams"])),
            "points_rule": f"top-half confidence per photo, {n_points // len(names)} random pixels per photo, seed {seed}",
            "camera_params": [float(x) for x in d["K"][0][[0, 1, 0, 1], [0, 1, 2, 2]]],
            "camera_size": [int(x) for x in d["orig_wh"][0]], "note": "mapper/camera_model strings exist only so a1.sfm_matches accepts the folder"}
    if compare_with is not None:
        info["colmap_points"] = json.loads((Path(compare_with) / "sfm.json").read_text()).get("num_points3D")
    (out / "sfm.json").write_text(json.dumps(info, indent=1))
    return info


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--npz", required=True)
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--points", type=int, default=130000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--compare-with")
    a = ap.parse_args()
    info = convert(a.npz, a.images, a.out, n_points=a.points, seed=a.seed, compare_with=a.compare_with)
    print(json.dumps({k: info[k] for k in ("images_given", "images_registered", "num_points3D", "points_rule")}))
    if a.compare_with:
        print("COLMAP folder points:", info["colmap_points"])


if __name__ == "__main__":
    main()
