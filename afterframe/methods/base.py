"""The one interface every method adapter implements.

A method estimates its OWN cameras, in its OWN world frame, from training images only. The evaluator moves
CAMERAS into that frame (afterframe.eval.align); it never transforms a model.

Convention (checked against afterframe/ingest/colmap_scene.py, which stores `w2c`, world-to-camera):
OpenCV axes — x right, y down, z forward; a camera-to-world matrix is inv(w2c); intrinsics K are 3x3 pixels
for the ACTUAL render size. Images are float [0,1] torch tensors (H,W,3).
"""
from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
import torch


class Method(ABC):
    #: names of the training images, in the order of train_c2w
    train_names: list[str]
    #: (N,4,4) camera-to-world in the METHOD's frame, OpenCV axes
    train_c2w: np.ndarray
    #: True when gradients flow from render()["rgb"] back to the `w2c` argument
    differentiable: bool = False

    @abstractmethod
    def render(self, K, w2c, width: int, height: int) -> dict:
        """K (3,3), w2c (4,4) — numpy or torch, w2c in THIS method's frame.

        Returns dict: rgb (H,W,3) float [0,1] torch; alpha (H,W); optional depth (H,W) in this method's
        units; optional claimed (H,W) bool (True = the method presents the pixel as filmed; default all True).
        """

    def tensors(self) -> dict[str, torch.Tensor]:
        """Every tensor of the frozen model (used to prove refinement leaves it untouched)."""
        return {}

    def scene_extent(self) -> float:
        """Largest distance of a training camera from the mean of the training cameras (method units)."""
        c = np.asarray(self.train_c2w)[:, :3, 3]
        return float(np.linalg.norm(c - c.mean(0), axis=1).max())
