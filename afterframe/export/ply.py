"""Standard 3D Gaussian Splatting .ply writer/reader.

Layout source (the reference implementation's `GaussianModel.save_ply` / `construct_list_of_attributes`):
https://github.com/graphdeco-inria/gaussian-splatting/blob/main/scene/gaussian_model.py
Binary little-endian, one `vertex` element, every property float32, in this order:
  x y z, nx ny nz (zeros), f_dc_0..2, f_rest_0..(3*(K-1)-1), opacity, scale_0..2, rot_0..3.
f_rest is CHANNEL-major (`features_rest.transpose(1,2).flatten`): index = channel*(K-1) + coeff.
Stored pre-activation: opacity = logit, scale = log, rot = quaternion (w,x,y,z), normalised here.
Header description cross-checked against https://developer.playcanvas.com/user-manual/gaussian-splatting/formats/ply/
"""
from __future__ import annotations

from pathlib import Path

import numpy as np


def _names(n_rest: int) -> list[str]:
    return (["x", "y", "z", "nx", "ny", "nz"] + [f"f_dc_{i}" for i in range(3)]
            + [f"f_rest_{i}" for i in range(n_rest)] + ["opacity"]
            + [f"scale_{i}" for i in range(3)] + [f"rot_{i}" for i in range(4)])


def write_gs_ply(path, means, sh0, shN, opacity_logit, scales_log, quats) -> int:
    """means [N,3]; sh0 [N,1,3]; shN [N,K-1,3]; opacity_logit [N]; scales_log [N,3]; quats [N,4] (w,x,y,z).
    Returns bytes written."""
    means = np.asarray(means, np.float32)
    N = len(means)
    sh0 = np.asarray(sh0, np.float32).reshape(N, 3)  # [N,1,3] -> channel order r,g,b
    shN = np.asarray(shN, np.float32)
    n_rest = shN.shape[1] * 3
    f_rest = np.ascontiguousarray(shN.transpose(0, 2, 1)).reshape(N, n_rest)
    q = np.asarray(quats, np.float32)
    q = q / np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-12)
    cols = np.concatenate([means, np.zeros((N, 3), np.float32), sh0, f_rest,
                           np.asarray(opacity_logit, np.float32).reshape(N, 1),
                           np.asarray(scales_log, np.float32).reshape(N, 3), q], axis=1)
    names = _names(n_rest)
    assert cols.shape[1] == len(names)
    header = ("ply\nformat binary_little_endian 1.0\n" + f"element vertex {N}\n"
              + "".join(f"property float {n}\n" for n in names) + "end_header\n").encode()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(header)
        f.write(np.ascontiguousarray(cols, "<f4").tobytes())
    return path.stat().st_size


def read_gs_ply(path) -> dict[str, np.ndarray]:
    """Inverse of write_gs_ply: dict with means, sh0 [N,1,3], shN [N,K-1,3], opacity_logit, scales_log, quats."""
    raw = Path(path).read_bytes()
    end = raw.index(b"end_header\n") + len(b"end_header\n")
    lines = raw[:end].decode().splitlines()
    N = int(next(l for l in lines if l.startswith("element vertex")).split()[2])
    names = [l.split()[2] for l in lines if l.startswith("property")]
    assert all(l.split()[1] == "float" for l in lines if l.startswith("property"))
    a = np.frombuffer(raw, "<f4", offset=end, count=N * len(names)).reshape(N, len(names))
    col = {n: i for i, n in enumerate(names)}
    n_rest = sum(n.startswith("f_rest_") for n in names)
    rest = a[:, col["f_rest_0"]:col["f_rest_0"] + n_rest] if n_rest else np.zeros((N, 0), np.float32)
    return {
        "means": a[:, :3].copy(),
        "sh0": a[:, col["f_dc_0"]:col["f_dc_0"] + 3].reshape(N, 1, 3).copy(),
        "shN": rest.reshape(N, 3, n_rest // 3).transpose(0, 2, 1).copy(),
        "opacity_logit": a[:, col["opacity"]].copy(),
        "scales_log": a[:, col["scale_0"]:col["scale_0"] + 3].copy(),
        "quats": a[:, col["rot_0"]:col["rot_0"] + 4].copy(),
    }
