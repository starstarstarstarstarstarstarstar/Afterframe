"""N-time: the handheld frame at the same time id, shown as it is (resized to the test frame's size, no warping).
Method code: it gets a MethodReader, so it can never open a fixed-camera frame."""
from __future__ import annotations

import numpy as np
from PIL import Image

from afterframe.moving.scenes import MethodReader


def n_time(reader: MethodReader, test_name: str) -> tuple[np.ndarray, np.ndarray]:
    """-> (image (H,W,3) float32 at the test frame's size, holes (H,W) bool: always none)."""
    cam = reader.test_camera(test_name)
    W, H = cam["size"]
    src = reader.image(f"0_{cam['time_id']:05d}")
    if src.shape[:2] != (H, W):
        src = np.asarray(Image.fromarray((src * 255 + 0.5).astype(np.uint8)).resize((W, H), Image.BILINEAR), np.float32) / 255.0
    return src.astype(np.float32), np.zeros((H, W), bool)
