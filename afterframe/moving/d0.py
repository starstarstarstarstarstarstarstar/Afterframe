"""D0: carry each frame's depth across. The handheld frame at the same time id is lifted by ITS OWN depth and drawn into the
fixed camera (nearest depth wins); holes stay holes and are filled with the training frames' mean colour (refusing cannot help,
PREREG section 4). Uses the phone's depth sensor: a phone without one cannot do this.
The carrying geometry is `afterframe.ingest.dycheck_scene.carry` (imported, the function step 33's camera check used)."""
from __future__ import annotations

import numpy as np

from afterframe.ingest import dycheck_scene as D
from afterframe.moving.scenes import MethodReader

LABEL = "D0 (uses the phone's depth sensor: a phone without one cannot do this)"


def d0(reader: MethodReader, test_name: str, mean_rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """-> (image with holes filled by mean_rgb, holes (H,W) bool)."""
    cam = reader.test_camera(test_name)
    mov = reader.train_frame_at(cam["time_id"])
    img, hit, _ = D.carry(None, mov, cam["K"], cam["c2w"], cam["size"], depth=reader.depth(mov.name), rgb=reader.image(mov.name))
    out = img.copy()
    out[~hit] = mean_rgb
    return out, ~hit
