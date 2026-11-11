"""Environment smoke check: torch sees the GPU and gsplat renders a known random scene.

Run:  CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH .venv/bin/python -I tools/env_check.py

The first run compiles gsplat's CUDA code (about 70 s on this machine); later runs are instant.
Exit code 0 means the environment is usable. The render mean is a fixed-seed known answer:
a change means torch, gsplat or the compiler changed behaviour, not that the scene changed.
"""

import sys

import torch

EXPECTED_MEAN = 0.146  # gsplat 1.5.3, torch 2.14.1+cu130, seed 0 (measured 2026-11-11)
TOLERANCE = 0.005


def main() -> int:
    if not torch.cuda.is_available():
        print("FAIL: torch cannot see a CUDA device")
        return 1
    import gsplat
    from gsplat import rasterization

    torch.manual_seed(0)
    n, dev = 2000, "cuda"
    means = torch.randn(n, 3, device=dev) * 0.5
    means[:, 2] += 4
    quats = torch.nn.functional.normalize(torch.randn(n, 4, device=dev), dim=-1)
    scales = torch.rand(n, 3, device=dev) * 0.05 + 0.01
    opacities = torch.rand(n, device=dev)
    colors = torch.rand(n, 3, device=dev)
    intrinsics = torch.tensor([[300.0, 0, 160], [0, 300.0, 120], [0, 0, 1]], device=dev)[None]
    view = torch.eye(4, device=dev)[None]
    image, alpha, _ = rasterization(means, quats, scales, opacities, colors, view, intrinsics, 320, 240)
    mean = float(image.mean())
    print(f"torch {torch.__version__} | gsplat {gsplat.__version__} | {torch.cuda.get_device_name(0)}")
    print(f"render {tuple(image.shape)} mean {mean:.4f} (expected {EXPECTED_MEAN} +/- {TOLERANCE}) alpha {float(alpha.mean()):.4f}")
    if abs(mean - EXPECTED_MEAN) > TOLERANCE:
        print("FAIL: render mean moved")
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
