"""A3m camera estimation, step 1 of 2: MapAnything (Apache-2.0 checkpoint). Runs INSIDE `third_party/envs/mapanything`
(torch 2.14.1+cu130, mapanything 1.1.4). Imports nothing else from this repository: the model package is imported INSIDE
`main`, so every pure function below imports under any environment that has numpy + PIL. Writes ONE .npz of the same layout as
`afterframe/poses/ff_da3.py`, so `afterframe.poses.ff_to_sfm` reads it unchanged.

    third_party/envs/mapanything/bin/python afterframe/poses/ff_mapanything.py --images DIR --list FILE --out X.npz [--chunk N --overlap K]
        [--fit --settings runs/a3m/garden/settings.env]

Input: a folder of TRAINING photos and a text file with the names to use (one per line, in the order the output keeps). Only the
listed files are opened. Nothing else is read: no reference camera, no intrinsics given to the model (image-only mode), no test photo.

The model's own convention (authors' text, third_party/map-anything @ 3d10cf7):
  * mapanything/models/mapanything/model.py:1555-1556: "camera_pose_quats / camera_pose_trans ... Camera pose is opencv (RDF)
    cam2world transformation"; mapanything/utils/inference.py:362-378 turns them into `camera_poses` (B,4,4) = cam2world,
    world frame = the first view of the call. Metric scale (README line 109 / the model docstring "metric 3D reconstruction").
  * `intrinsics` (B,3,3): pinhole intrinsics of the PROCESSED image (README "Access results": recovered from ray directions);
    `depth_z` (B,H,W,1): Z depth in the camera frame (model.py:2110 block of `infer`'s docstring); `conf` (B,H,W).
Conversion done here: w2c = inverse of camera_poses (OpenCV axes already, so no axis flip); K = K_proc with each axis rescaled on
its own to the ORIGINAL photo size. The authors' loader resizes to a fixed mapping and then centre-CROPS; this adapter resizes
each axis on its own with NO crop (same resolution table, Lanczos, same normalisation), so every original pixel keeps a
counterpart and the K rescale is exact. The aspect changes by well under 1 percent on the garden photos (1297x840 -> 518x336).

Output arrays (N photos, processed size h x w, original size W x H) - same names, shapes, dtypes, meaning as ff_da3.py:
  names [N] str, w2c [N,4,4] f8 world-to-camera OpenCV axes, K_proc [N,3,3] f8, K [N,3,3] f8 (ORIGINAL photo size),
  depth [N,h,w] f4 (camera-z units on the scale of w2c, after the join's per-chunk scale), conf [N,h,w] f4 = the model's own
  `conf` output (same role as DA3's conf; the numbers are not on the same scale), proc_hw [2] i8, orig_wh [N,2] i8,
  chunks [C,2] i8, seams (json str), meta_json (json str). Model run with apply_mask=False, mask_edges=False so every pixel has a
  depth (DA3's output has none either); bf16 autocast (the authors' default).

Chunking (`--chunk N --overlap K`) and the join: copied verbatim from ff_da3.py (chunk_ranges, join_chunks, umeyama, ...).
`--fit` (D5 of step 60): whole list first; on an out-of-memory error chunk 64, then 32, then 16, overlap = chunk/4; the first
setting that completes is written, with the error lines of the ones that failed, to --settings. Never chosen by a score.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np

for _k, _v in (('HF_HUB_OFFLINE', '1'), ('HF_HUB_DISABLE_TELEMETRY', '1'), ('DO_NOT_TRACK', '1')):
    os.environ.setdefault(_k, _v)
os.environ.pop('HF_TOKEN', None)

CHECKPOINT = "facebook/map-anything-apache"   # Apache-2.0 card (docs/PINS_MAPANYTHING.md); the non-commercial one is never loaded

# mapanything/utils/image.py:40-50 (518 set), copied: aspect ratio -> (width, height), all multiples of 14.
RES518 = {1.000: (518, 518), 1.321: (518, 392), 1.542: (518, 336), 1.762: (518, 294), 2.056: (518, 252), 3.083: (518, 168),
          0.757: (392, 518), 0.649: (336, 518), 0.567: (294, 518), 0.486: (252, 518)}


# ---- copied VERBATIM from afterframe/poses/ff_da3.py (the join of chunks); that file is not edited ---------------------------
def umeyama(src: np.ndarray, dst: np.ndarray):
    """Similarity dst ~ s R src + t (rows are points). Returns s, R (proper rotation), t."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    a, b = src - mu_s, dst - mu_d
    cov = b.T @ a / len(src)
    U, S, Vt = np.linalg.svd(cov)
    D = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        D[2, 2] = -1
    R = U @ D @ Vt
    var = (a ** 2).sum() / len(src)
    s = float(np.trace(np.diag(S) @ D) / var)
    return s, R, mu_d - s * R @ mu_s


def centres(w2c: np.ndarray) -> np.ndarray:
    R, t = w2c[:, :3, :3], w2c[:, :3, 3]
    return -np.einsum("nji,nj->ni", R, t)       # -R^T t


def rot_angle_deg(Ra: np.ndarray, Rb: np.ndarray) -> np.ndarray:
    M = np.einsum("nij,nkj->nik", Ra, Rb)        # Ra Rb^T
    c = np.clip((np.trace(M, axis1=1, axis2=2) - 1) / 2, -1, 1)
    return np.degrees(np.arccos(c))


def apply_sim(w2c: np.ndarray, s: float, R: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Move cameras by x_new = s R x_old + t. Rotations of the cameras turn with R; centres follow the similarity."""
    c = centres(w2c)
    Rc = np.swapaxes(w2c[:, :3, :3], 1, 2)       # camera-to-world rotation
    c_new = s * c @ R.T + t
    Rc_new = np.einsum("ij,njk->nik", R, Rc)
    out = np.tile(np.eye(4), (len(w2c), 1, 1))
    Rw = np.swapaxes(Rc_new, 1, 2)
    out[:, :3, :3] = Rw
    out[:, :3, 3] = -np.einsum("nij,nj->ni", Rw, c_new)
    return out


def chunk_ranges(n: int, chunk: int, overlap: int):
    if chunk <= 0 or chunk >= n:
        return [(0, n)]
    if overlap >= chunk:
        raise ValueError("overlap must be smaller than chunk")
    out, a = [], 0
    while True:
        b = min(a + chunk, n)
        out.append((a, b))
        if b == n:
            break
        a = b - overlap
    if len(out) > 1 and out[-1][1] - out[-1][0] <= overlap:     # a last chunk holding only shared photos adds nothing
        out.pop()
        out[-1] = (out[-1][0], n)
    return out


def join_chunks(parts: list[dict], ranges, n: int):
    """parts[i] = dict(w2c, depth) for photos ranges[i]. Returns global w2c [n,4,4], depth scale per photo, seam records."""
    w2c = np.zeros((n, 4, 4))
    dscale = np.ones(n)
    have = np.zeros(n, bool)
    seams = []
    a, b = ranges[0]
    w2c[a:b] = parts[0]["w2c"]
    have[a:b] = True
    for i in range(1, len(parts)):
        a, b = ranges[i]
        idx = np.arange(a, b)
        shared = idx[have[a:b]]
        loc = shared - a
        src = centres(parts[i]["w2c"][loc])
        dst = centres(w2c[shared])
        s, R, t = umeyama(src, dst)
        moved = apply_sim(parts[i]["w2c"], s, R, t)
        ext = float(np.linalg.norm(dst - dst.mean(0), axis=1).max()) or 1.0
        rot = rot_angle_deg(moved[loc][:, :3, :3], w2c[shared][:, :3, :3])
        pos = np.linalg.norm(centres(moved[loc]) - dst, axis=1) / ext
        seams.append({"seam": i, "shared": int(len(shared)), "scale": s,
                      "rot_median_deg": float(np.median(rot)), "rot_max_deg": float(rot.max()),
                      "pos_median_frac": float(np.median(pos)), "pos_max_frac": float(pos.max())})
        new = ~have[a:b]
        w2c[a:b][new] = moved[new]
        dscale[a:b][new] = s
        have[a:b] = True
    return w2c, dscale, seams
# ---- end of the copy -------------------------------------------------------------------------------------------------------


def c2w_to_w2c(c2w: np.ndarray) -> np.ndarray:
    """camera-to-world [N,4,4] (the model's `camera_poses`, OpenCV axes) -> world-to-camera [N,4,4]."""
    c2w = np.asarray(c2w, dtype=np.float64)
    R, t = c2w[:, :3, :3], c2w[:, :3, 3]
    out = np.tile(np.eye(4), (len(c2w), 1, 1))
    out[:, :3, :3] = np.swapaxes(R, 1, 2)
    out[:, :3, 3] = -np.einsum("nji,nj->ni", R, t)
    return out


def rescale_K(K_proc: np.ndarray, proc_hw, orig_wh: np.ndarray) -> np.ndarray:
    """K of the processed image -> K of the ORIGINAL photo; each axis on its own (the resize changes the aspect a little)."""
    h, w = proc_hw
    K = np.array(K_proc, dtype=np.float64, copy=True)
    sx, sy = orig_wh[:, 0] / w, orig_wh[:, 1] / h
    K[:, 0, 0] *= sx; K[:, 0, 2] *= sx; K[:, 1, 1] *= sy; K[:, 1, 2] *= sy
    return K


def convert_chunk(c2w: np.ndarray, K_proc: np.ndarray, proc_hw, orig_wh: np.ndarray):
    """The pure conversion: model side (cam2world, K of the processed image) -> (w2c, K for the original size)."""
    return c2w_to_w2c(c2w), rescale_K(K_proc, proc_hw, orig_wh)


def target_size(orig_wh: np.ndarray) -> tuple[int, int]:
    """(width, height) for all photos: the 518-set entry closest to the MEAN aspect ratio (as the authors' loader chooses)."""
    ar = float(np.mean(orig_wh[:, 0] / orig_wh[:, 1]))
    key = min(RES518, key=lambda k: abs(k - ar))
    return RES518[key]


def load_listed(images_dir, names, open_fn=None):
    """Open ONLY the listed files. Returns (list of RGB PIL images, orig_wh [N,2]). `open_fn(path)` is a test hook (a recorder)."""
    from PIL import Image
    from PIL.ImageOps import exif_transpose
    opener = open_fn or Image.open
    imgs, wh = [], []
    for n in names:
        im = exif_transpose(opener(str(Path(images_dir) / n))).convert("RGB")
        imgs.append(im)
        wh.append(im.size)
    return imgs, np.array(wh, dtype=np.int64)


def resize_all(imgs, size_wh):
    from PIL import Image
    return [np.asarray(im.resize(size_wh, Image.LANCZOS)) for im in imgs]   # uint8 [h,w,3]; no crop


def write_npz(path, names, w2c, K, K_proc, depth, conf, proc_hw, orig_wh, ranges, seams, meta):
    np.savez(path, names=np.array(names), w2c=np.asarray(w2c, np.float64), K=np.asarray(K, np.float64),
             K_proc=np.asarray(K_proc, np.float64), depth=np.asarray(depth, np.float32), conf=np.asarray(conf, np.float32),
             proc_hw=np.array(proc_hw, dtype=np.int64), orig_wh=np.asarray(orig_wh, np.int64),
             chunks=np.array(ranges, dtype=np.int64), seams=json.dumps(seams), meta_json=json.dumps(meta))


def _infer_chunk(model, arrs, torch, norm):
    mean = torch.tensor(norm.mean).view(1, 3, 1, 1)
    std = torch.tensor(norm.std).view(1, 3, 1, 1)
    views = []
    for i, a in enumerate(arrs):
        x = (torch.from_numpy(a).permute(2, 0, 1)[None].float() / 255.0 - mean) / std
        views.append(dict(img=x, true_shape=np.int32([a.shape[:2]]), idx=i, instance=str(i), data_norm_type=["dinov2"]))
    preds = model.infer(views, memory_efficient_inference=True, use_amp=True, amp_dtype="bf16",
                        apply_mask=False, mask_edges=False, apply_confidence_mask=False)
    c2w = np.stack([p["camera_poses"][0].float().cpu().numpy() for p in preds]).astype(np.float64)
    Kp = np.stack([p["intrinsics"][0].float().cpu().numpy() for p in preds]).astype(np.float64)
    depth = np.stack([p["depth_z"][0, :, :, 0].float().cpu().numpy() for p in preds])
    conf = np.stack([p["conf"][0].float().cpu().numpy() for p in preds])
    return c2w, Kp, depth, conf


def run(model, arrs, ranges, torch, norm):
    parts, depth, conf, Kp, secs = [], [None] * len(arrs), [None] * len(arrs), [None] * len(arrs), []
    for (lo, hi) in ranges:
        t = time.time()
        c2w, kp, dp, cf = _infer_chunk(model, arrs[lo:hi], torch, norm)
        torch.cuda.synchronize()
        secs.append(time.time() - t)
        parts.append({"w2c": c2w_to_w2c(c2w)})
        for j in range(hi - lo):
            depth[lo + j], conf[lo + j], Kp[lo + j] = dp[j], cf[j], kp[j]
        print(f"chunk {lo}:{hi} {secs[-1]:.1f}s peak {torch.cuda.max_memory_allocated() / 2**30:.2f} GiB", flush=True)
    return parts, depth, conf, Kp, secs


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--images", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chunk", type=int, default=0, help="photos per call (0 = all at once)")
    ap.add_argument("--overlap", type=int, default=8)
    ap.add_argument("--fit", action="store_true", help="whole list, then chunk 64 / 32 / 16 on out-of-memory (D5)")
    ap.add_argument("--settings", help="with --fit: where to write the setting that completed")
    a = ap.parse_args()

    import torch
    from mapanything.models import MapAnything
    from uniception.models.encoders.image_normalizations import IMAGE_NORMALIZATION_DICT

    names = [l.strip() for l in Path(a.list).read_text().splitlines() if l.strip()]
    imgs, orig = load_listed(a.images, names)
    size = target_size(orig)
    arrs = resize_all(imgs, size)
    del imgs
    h, w = size[1], size[0]
    model = MapAnything.from_pretrained(CHECKPOINT).to("cuda").eval()
    norm = IMAGE_NORMALIZATION_DICT["dinov2"]
    n = len(names)
    torch.cuda.reset_peak_memory_stats()
    settings = [(0, a.overlap)] if not a.fit else [(0, 0), (64, 16), (32, 8), (16, 4)]
    if not a.fit and a.chunk:
        settings = [(a.chunk, a.overlap)]
    failed = []
    for ch, ov in settings:
        ranges = chunk_ranges(n, ch, ov)
        try:
            parts, depth, conf, Kp, secs = run(model, arrs, ranges, torch, norm)
            break
        except torch.OutOfMemoryError as e:
            msg = str(e).splitlines()[0][:300]
            failed.append(f"chunk={ch} overlap={ov}: {msg}")
            print("OOM", failed[-1], flush=True)
            torch.cuda.empty_cache()
    else:
        raise SystemExit("every setting ran out of memory: " + " | ".join(failed))
    peak = torch.cuda.max_memory_allocated() / 2**30
    w2c, dscale, seams = join_chunks(parts, ranges, n)
    depth = np.stack(depth).astype(np.float32) * dscale[:, None, None].astype(np.float32)
    conf = np.stack(conf).astype(np.float32)
    Kp = np.stack(Kp).astype(np.float64)
    K = rescale_K(Kp, (h, w), orig)
    meta = {"checkpoint": CHECKPOINT, "process_size_wh": [w, h], "chunk": ch, "overlap": ov, "seconds_per_chunk": secs,
            "peak_gpu_gib": peak, "n": n, "failed_settings": failed, "apply_mask": False, "mask_edges": False,
            "amp": "bf16", "intrinsics_rescale": "fx,cx *= W_orig/w_proc ; fy,cy *= H_orig/h_proc (separate axes, no crop)",
            "pose_convention": "model camera_poses = OpenCV cam2world, inverted here to w2c", "weights_format": "safetensors"}
    write_npz(a.out, names, w2c, K, Kp, depth, conf, (h, w), orig, ranges, seams, meta)
    if a.fit and a.settings:
        Path(a.settings).write_text(f"CHUNK={ch}\nOVERLAP={ov}\n" + "".join(f"# failed before: {f}\n" for f in failed))
    print(json.dumps({"n": n, "chunks": len(ranges), "chunk": ch, "peak_gpu_gib": round(peak, 2), "seconds": round(sum(secs), 1),
                      "failed": failed, "seams": seams}))


if __name__ == "__main__":
    main()
