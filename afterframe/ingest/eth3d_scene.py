"""ETH3D high-res multi-view scenes: reference cameras, sparse points and the laser scan.

Layout (verified with ls, step 16): <scene>/<scene>/{images/dslr_images_undistorted/*.JPG,
dslr_calibration_undistorted/{cameras,images,points3D}.txt, dslr_scan_eval/{scan*.ply,scan_alignment.mlp}, scan_clean/}.
The images are already undistorted (PINHOLE). They are NOT all the same size and the scene has several cameras
(one intrinsics set per source camera, a few pixels apart in size): normalise keeps every image's own K and crops
all to the common top-left size (a crop moves no principal point).
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np


def load_eth3d(name: str, src: Path):
    import pycolmap
    from afterframe.ingest.normalise import RawScene

    cal = src / "dslr_calibration_undistorted"
    img_dir = src / "images" / "dslr_images_undistorted"
    rec = pycolmap.Reconstruction(str(cal))
    ims = sorted(rec.images.values(), key=lambda im: Path(im.name).name)
    names = [Path(im.name).name for im in ims]
    missing = [n for n in names if not (img_dir / n).exists()]
    if missing:
        raise FileNotFoundError(f"{len(missing)} images listed in the model are not on disk, e.g. {missing[:2]}")
    on_disk = sorted(p.name for p in img_dir.iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
    if on_disk != names:
        raise ValueError("images on disk and images in the model differ")
    cams = {}
    for cid, c in rec.cameras.items():
        if c.model.name != "PINHOLE":
            raise ValueError(f"{name}: camera {cid} is {c.model.name}, expected PINHOLE (undistorted set)")
        fx, fy, cx, cy = c.params
        cams[int(cid)] = dict(width=int(c.width), height=int(c.height), fx=fx, fy=fy, cx=cx, cy=cy, model="PINHOLE", dist=[])
    w2c = np.tile(np.eye(4), (len(ims), 1, 1))
    for i, im in enumerate(ims):
        M = im.cam_from_world().matrix()
        U, _, Vt = np.linalg.svd(M[:, :3])      # the text quaternions carry 6 digits: use the nearest exact rotation
        w2c[i, :3, :3] = U @ Vt
        w2c[i, :3, 3] = M[:, 3]
    pts = list(rec.points3D.values())
    return RawScene(
        name=name, dataset="eth3d", names=names, paths=[img_dir / n for n in names],
        cam_of=[int(im.camera_id) for im in ims], cameras=cams, w2c=w2c,
        points=np.array([p.xyz for p in pts], float).reshape(-1, 3),
        points_rgb=np.array([p.color for p in pts], np.uint8).reshape(-1, 3),
        passes=None,
        notes=dict(points=dict(source="dslr_calibration_undistorted/points3D.txt (dataset's own sparse model)"),
                   rotations="projected to the nearest exact rotation (SVD) from the 6-digit text quaternions", note="mixed image sizes / several cameras: each image keeps its own K, all cropped to the common top-left size"),
    )


# ------------------------------------------------------------------------------------------------ laser

def _ply_xyz(path: Path, stride: int = 1) -> np.ndarray:
    """First element of a binary little-endian PLY whose first three properties are float x,y,z (PCL layout)."""
    with open(path, "rb") as f:
        header = b""
        while not header.endswith(b"end_header\n"):
            line = f.readline()
            if not line:
                raise ValueError(f"{path}: no end_header")
            header += line
        offset = f.tell()
    lines = header.decode("ascii").splitlines()
    if "format binary_little_endian 1.0" not in lines:
        raise ValueError(f"{path}: only binary_little_endian PLY is read")
    n, props, seen = 0, [], False
    for ln in lines:
        t = ln.split()
        if t[:2] == ["element", "vertex"]:
            n, seen = int(t[2]), True
        elif t[:1] == ["element"] and seen:
            break
        elif t[:1] == ["property"] and seen:
            props.append((t[2], {"float": "<f4", "double": "<f8", "uchar": "u1", "uint": "<u4", "int": "<i4"}[t[1]]))
    if [p[0] for p in props[:3]] != ["x", "y", "z"]:
        raise ValueError(f"{path}: expected x y z first, got {props[:3]}")
    arr = np.memmap(path, dtype=np.dtype(props), mode="r", offset=offset, shape=(n,))
    return np.stack([np.asarray(arr[k][::stride], np.float64) for k in ("x", "y", "z")], 1)


def _mlp_matrices(path: Path) -> dict[str, np.ndarray]:
    txt = Path(path).read_text()
    out = {}
    for m in re.finditer(r'<MLMesh[^>]*filename="([^"]+)"[^>]*>\s*<MLMatrix44>(.*?)</MLMatrix44>', txt, re.S):
        v = np.array(m.group(2).split(), float)
        if v.size != 16:
            raise ValueError("bad MLMatrix44")
        out[m.group(1)] = v.reshape(4, 4)
    return out


def load_laser(name: str, stride: int = 1, folder: str = "dslr_scan_eval") -> np.ndarray:
    """Laser points of an ETH3D scene as (N,3) float32 in the world frame of the dataset's cameras.

    Source of the placement rule: https://www.eth3d.net/documentation ("scan_alignment.mlp gives the relative poses
    of each scan ... The transformation bringing points from the scan (mesh) coordinate system into the global
    coordinate system is given as a 4x4 transformation matrix within the MLMatrix44 tag ...: p_global = M p_local").
    That the "global" frame is the cameras' frame is checked, not assumed: `checks.check4` projects the points into
    the images. `stride` keeps every stride-th point of each scan."""
    from afterframe.ingest import registry
    d = registry.source_dir(name) / folder
    mats = _mlp_matrices(d / "scan_alignment.mlp")
    parts = []
    for fn, M in sorted(mats.items()):
        p = _ply_xyz(d / fn, stride)
        parts.append((p @ M[:3, :3].T + M[:3, 3]).astype(np.float32))
    if not parts:
        raise ValueError(f"{name}: no scans in {d}")
    return np.concatenate(parts)
