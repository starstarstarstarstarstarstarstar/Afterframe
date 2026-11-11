"""Wrap a checkpoint written by afterframe/recon/train_gsplat.py as a `Method`.

Uses the trainer's own `render`. The "method frame" is the COLMAP frame the trainer worked in.
Needs CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH (gsplat).
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch

from afterframe.ingest.colmap_scene import load_colmap_scene
from afterframe.methods.base import Method
from afterframe.recon.train_gsplat import render as trainer_render


def _t(x, device, shape):
    x = torch.as_tensor(np.asarray(x) if not isinstance(x, torch.Tensor) else x).float().to(device)
    return x.reshape(shape)


class SplatModel(Method):
    differentiable = True  # checked against finite differences in tests/test_methods_splat.py

    def __init__(self, splats: dict, sh_degree: int, train_names, train_c2w, device="cuda", max_sh_degree=None):
        self.device = torch.device(device)
        self.splats = {k: v.detach().to(self.device).requires_grad_(False) for k, v in splats.items()}
        self.sh_degree = sh_degree if max_sh_degree is None else min(sh_degree, max_sh_degree)
        self.train_names = list(train_names)
        self.train_c2w = np.asarray(train_c2w)

    @classmethod
    def from_run(cls, run_dir, device="cuda") -> "SplatModel":
        run = Path(run_dir)
        ck = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)
        cfg = ck["config"]
        names = json.loads((run / "config.json").read_text())["train_names"]
        scene = load_colmap_scene(cfg["scene"], cfg["images"])
        c2w = np.linalg.inv(scene.w2c[[scene.index(n) for n in names]])
        return cls(ck["splats"], ck["sh_degree"], names, c2w, device)

    def tensors(self):
        return self.splats

    def render(self, K, w2c, width, height):
        w = _t(w2c, self.device, (1, 4, 4))
        k = _t(K, self.device, (1, 3, 3))
        rgb, alpha, _ = trainer_render(self.splats, w, k, int(width), int(height), self.sh_degree)
        return {"rgb": rgb[0], "alpha": alpha[0, ..., 0]}
