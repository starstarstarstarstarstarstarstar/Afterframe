"""Load a COLMAP scene (pycolmap 4.2.1) for training/evaluation. No image decoding at import time."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass
class ColmapScene:
    root: Path
    image_dir: Path
    names: list[str]            # sorted by file name
    w2c: np.ndarray             # [N,4,4] world-to-camera
    K: np.ndarray               # [N,3,3] intrinsics for the ACTUAL size of image_dir
    width: int
    height: int
    points: np.ndarray          # [P,3]
    points_rgb: np.ndarray      # [P,3] uint8

    def __len__(self):
        return len(self.names)

    def index(self, name: str) -> int:
        return self.names.index(name)


def split_every8(names: list[str]) -> tuple[list[str], list[str]]:
    """Mip-NeRF 360 convention: sorted by name, index % 8 == 0 is test. Returns (train, test)."""
    s = sorted(names)
    test = [n for i, n in enumerate(s) if i % 8 == 0]
    ts = set(test)
    return [n for n in s if n not in ts], test


def read_list(path) -> list[str]:
    return [l.strip() for l in Path(path).read_text().splitlines() if l.strip()]


def load_colmap_scene(scene_dir, images: str = "images_4", sparse: str = "sparse/0") -> ColmapScene:
    import pycolmap
    from PIL import Image

    root = Path(scene_dir)
    rec = pycolmap.Reconstruction(str(root / sparse))
    image_dir = root / images
    imgs = sorted(rec.images.values(), key=lambda im: im.name)
    cam0 = rec.cameras[imgs[0].camera_id]
    with Image.open(image_dir / imgs[0].name) as f:  # reads the header only
        W, H = f.size
    sx, sy = W / cam0.width, H / cam0.height
    w2c, Ks = [], []
    for im in imgs:
        cam = rec.cameras[im.camera_id]
        if cam.model.name != "PINHOLE":
            raise ValueError(f"only PINHOLE supported, got {cam.model.name}")
        m = np.eye(4)
        m[:3, :] = im.cam_from_world().matrix()
        w2c.append(m)
        fx, fy, cx, cy = cam.params
        Ks.append(np.array([[fx * W / cam.width, 0, cx * W / cam.width],
                            [0, fy * H / cam.height, cy * H / cam.height],
                            [0, 0, 1.0]]))
    pts = list(rec.points3D.values())
    return ColmapScene(
        root=root, image_dir=image_dir, names=[im.name for im in imgs],
        w2c=np.stack(w2c), K=np.stack(Ks), width=W, height=H,
        points=np.array([p.xyz for p in pts], dtype=np.float64),
        points_rgb=np.array([p.color for p in pts], dtype=np.uint8),
    )
