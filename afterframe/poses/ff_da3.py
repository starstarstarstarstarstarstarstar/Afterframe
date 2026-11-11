"""A3 camera estimation, step 1 of 2. Runs INSIDE `.venv-da3` (numpy 1.x, depth-anything-3 0.1.1). Imports nothing else from
this repository: plain numpy / torch / the DA3 package; writes one .npz.

    .venv-da3/bin/python afterframe/poses/ff_da3.py --images DIR --list FILE --out X.npz [--chunk N --overlap K] [--res 504]

Input: a folder of TRAINING photos and a text file with the names to use (one per line, in the order the output keeps).
Nothing else is read: no reference camera, no reference intrinsics, no test photo.

Output arrays (N photos, processed size h x w, original size W x H):
  names [N]            file names, list order
  w2c [N,4,4]          world-to-camera, OpenCV axes (x right, y down, z forward), the model's own scale (then the join's)
  K_proc [N,3,3]       intrinsics for the processed image (h x w), as the package returns them
  K [N,3,3]            the SAME intrinsics for the ORIGINAL photo: fx*W/w, fy*H/h, cx*W/w, cy*H/h  (each axis rescaled on its own,
                       because the package resizes to a multiple of 14 and so changes the aspect ratio a little)
  depth [N,h,w], conf [N,h,w]   per-view depth (camera-z units, same scale as w2c translations) and the model's confidence
  proc_hw [2], orig_wh [N,2]
  chunks, seams        chunk index ranges and, per seam, the rotation / position residual of the similarity join
  meta_json            timings, peak GPU memory, process_res, checkpoint, chunk settings

Chunking (`--chunk N --overlap K`): consecutive chunks of N photos sharing K photos; chunk i+1 is moved onto the running result
by the best-fit similarity (scale, rotation, translation) of the camera centres of the shared photos; shared photos keep the earlier
chunk's value. Nothing smarter: a poor join is a finding, printed per seam.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

import numpy as np

# Never talk to the model host from a queued job: the weights were fetched once (docs/PINS_DA3.md) and are read from the local cache.
for _k, _v in (('HF_HUB_OFFLINE', '1'), ('HF_HUB_DISABLE_TELEMETRY', '1'), ('DO_NOT_TRACK', '1')):
    os.environ.setdefault(_k, _v)
os.environ.pop('HF_TOKEN', None)

CHECKPOINT = "depth-anything/DA3-BASE"   # Apache-2.0 (the only checkpoint this step may load)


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


def _pad44(e: np.ndarray) -> np.ndarray:
    e = np.asarray(e, dtype=np.float64)
    if e.shape[-2] == 4:
        return e
    out = np.tile(np.eye(4), (len(e), 1, 1))
    out[:, :3, :] = e
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--images", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--chunk", type=int, default=0, help="photos per call (0 = all at once)")
    ap.add_argument("--overlap", type=int, default=8)
    ap.add_argument("--res", type=int, default=504, help="the package's default processing size (long side)")
    a = ap.parse_args()

    import torch
    from PIL import Image
    from depth_anything_3.api import DepthAnything3

    names = [l.strip() for l in Path(a.list).read_text().splitlines() if l.strip()]
    paths = [str(Path(a.images) / n) for n in names]
    orig = np.array([Image.open(p).size for p in paths])      # (W, H) per photo; header only
    model = DepthAnything3.from_pretrained(CHECKPOINT).to("cuda").eval()
    ranges = chunk_ranges(len(names), a.chunk, a.overlap)
    parts, depth, conf, Kp = [], [None] * len(names), [None] * len(names), [None] * len(names)
    secs = []
    torch.cuda.reset_peak_memory_stats()
    for (lo, hi) in ranges:
        t = time.time()
        pred = model.inference(paths[lo:hi], process_res=a.res, process_res_method="upper_bound_resize")
        torch.cuda.synchronize()
        secs.append(time.time() - t)
        parts.append({"w2c": _pad44(pred.extrinsics)})
        for j in range(hi - lo):
            depth[lo + j], conf[lo + j], Kp[lo + j] = pred.depth[j], pred.conf[j], pred.intrinsics[j]
        print(f"chunk {lo}:{hi} {secs[-1]:.1f}s peak {torch.cuda.max_memory_allocated() / 2**30:.2f} GiB", flush=True)
    peak = torch.cuda.max_memory_allocated() / 2**30
    n = len(names)
    w2c, dscale, seams = join_chunks(parts, ranges, n)
    depth = np.stack(depth).astype(np.float32) * dscale[:, None, None].astype(np.float32)
    conf = np.stack(conf).astype(np.float32)
    Kp = np.stack(Kp).astype(np.float64)
    h, w = depth.shape[1:]
    K = Kp.copy()
    sx, sy = orig[:, 0] / w, orig[:, 1] / h
    K[:, 0, 0] *= sx; K[:, 0, 2] *= sx; K[:, 1, 1] *= sy; K[:, 1, 2] *= sy
    meta = {"checkpoint": CHECKPOINT, "model_name": model.model_name, "process_res": a.res, "proc_hw": [int(h), int(w)],
            "chunk": a.chunk, "overlap": a.overlap, "seconds_per_chunk": secs, "peak_gpu_gib": peak, "n": n,
            "intrinsics_rescale": "fx,cx *= W_orig/w_proc ; fy,cy *= H_orig/h_proc (separate axes)",
            "weights_format": "safetensors (huggingface_hub PyTorchModelHubMixin)"}
    np.savez(a.out, names=np.array(names), w2c=w2c, K=K, K_proc=Kp, depth=depth, conf=conf, proc_hw=np.array([h, w]),
             orig_wh=orig, chunks=np.array(ranges), seams=json.dumps(seams), meta_json=json.dumps(meta))
    print(json.dumps({"n": n, "chunks": len(ranges), "peak_gpu_gib": round(peak, 2), "seams": seams}))


if __name__ == "__main__":
    main()
