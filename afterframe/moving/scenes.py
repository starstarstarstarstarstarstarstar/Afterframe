"""The two public moving scenes (DEV, a third-party copy) and the two readers: one for the evaluator, one for methods.

The moving scenes are NOT in `afterframe.ingest.registry` (the static lane lists scenes from there and must never
see them). This file is the only list of them. Every number computed on them is "DEV, descriptive, 2 scenes".

A method gets a `MethodReader`: the handheld (training) frames, their depth, their cameras, and the GEOMETRY (K, pose,
size) of a fixed camera so it can draw there. It can never open a fixed camera's picture, depth or mask: those calls raise.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

from afterframe.ingest import dycheck_scene as D

ROOT = Path(__file__).resolve().parents[2]
LABEL = "DEV, descriptive, 2 scenes"
SCENES = {
    "paper-windmill": "data/dycheck/paper-windmill/paper-windmill",
    "block": "data/dycheck/block/block",
}


def folder(name: str) -> Path:
    if name not in SCENES:
        raise KeyError(f"{name!r} is not a moving scene of this lane: {sorted(SCENES)}")
    return ROOT / SCENES[name]


class TestFrameRefused(PermissionError):
    pass


class EvalReader:
    """Evaluator side: everything, including the fixed cameras' photos and covisible masks."""

    def __init__(self, name: str):
        self.name = name
        self.scene = D.load(folder(name))

    def frames(self, cam: int) -> list[D.Frame]:
        return self.scene.cameras()[cam]

    def test_frames(self) -> list[D.Frame]:
        return [self.scene.frames[n] for n in self.scene.test]

    def image(self, name: str) -> np.ndarray:
        return D.load_image(self.scene, name)

    def covisible(self, name: str) -> np.ndarray:
        return D.load_covisible(self.scene, name)

    def pair(self, test_frame: D.Frame) -> D.Frame:
        return self.scene.frames[f"{D.MOVING_CAMERA}_{test_frame.time_id:05d}"]


class MethodReader:
    """Method side. Reads only training (handheld) frames; any request for a test (fixed-camera) frame's pixels,
    depth or mask raises TestFrameRefused. Camera geometry of a test frame (`test_camera`) is allowed: a method must
    know where to draw."""

    def __init__(self, name: str):
        self.name = name
        self._s = D.load(folder(name))
        self._train = set(self._s.train)
        self._test = set(self._s.test)

    def _need_train(self, frame_name: str) -> str:
        if frame_name in self._test or frame_name not in self._train:
            raise TestFrameRefused(f"method code asked for {frame_name!r}, which is not a training frame")
        return frame_name

    @property
    def train_names(self) -> list[str]:
        return list(self._s.train)

    def frame(self, name: str) -> D.Frame:
        return self._s.frames[self._need_train(name)]

    def image(self, name: str) -> np.ndarray:
        return D.load_image(self._s, self._need_train(name))

    def depth(self, name: str) -> np.ndarray:
        return D.load_depth(self._s, self._need_train(name))

    def covisible(self, name: str):
        raise TestFrameRefused("a method never reads a covisible mask")

    def train_frame_at(self, time_id: int) -> D.Frame:
        return self.frame(f"{D.MOVING_CAMERA}_{int(time_id):05d}")

    def test_camera(self, name: str) -> dict:
        """Geometry only: K, c2w, size of a fixed camera at an instant (no pixels)."""
        if name not in self._test:
            raise KeyError(name)
        f = self._s.frames[name]
        return {"K": f.K.copy(), "c2w": f.c2w.copy(), "size": f.size, "time_id": f.time_id, "cam": f.cam}

    def train_mean_rgb(self, every: int = 5) -> np.ndarray:
        names = self._s.train[::every]
        return np.mean([self.image(n).reshape(-1, 3).mean(0) for n in names], 0).astype(np.float32)
