# Pins — how this environment was built, and exactly what is in it

Everything here was read from the machine on 2026-11-11. Re-check before trusting it later:
`.venv/bin/python -I tools/env_check.py` (with the two environment variables below).

## Machine

| Thing | Value |
|---|---|
| GPU | NVIDIA GeForce RTX 4090, 24 GB, driver 580.159.03 |
| CUDA compiler | `/usr/local/cuda/bin/nvcc` release 13.0 (V13.0.88) |
| C compiler | gcc 15.2.1 (Red Hat 15.2.1-7) |
| Python tool | uv 0.11.19 |

## Rebuild from scratch

```bash
cd ~/Projects/Afterframe
uv venv --python 3.11 .venv
uv pip install --python .venv/bin/python torch torchvision --index-url https://download.pytorch.org/whl/cu130
uv pip install --python .venv/bin/python -r docs/requirements.lock.txt   # everything else, exact versions
CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH .venv/bin/python -I tools/env_check.py
```

The last line must print `OK`. Its first run compiles gsplat's GPU code (71.7 s here; log in
`runs/gsplat_jit.log`); later runs are instant. **Every command that imports gsplat needs
`CUDA_HOME=/usr/local/cuda` and `/usr/local/cuda/bin` on `PATH`**, or the compile step cannot find `nvcc`.

## Python packages (the ones that matter; full list in `requirements.lock.txt`)

| Package | Version | Note |
|---|---|---|
| python | 3.11.15 | |
| torch | 2.14.1+cu130 | from the PyTorch CUDA 13 index; matches system `nvcc` 13.0 |
| torchvision | 0.29.1+cu130 | |
| gsplat | 1.5.3 | **PyPI release**, not `main` — see "Third-party source" |
| pycolmap | 4.2.1 | **CPU-only wheel** (`pycolmap.has_cuda` is `False`) |
| numpy | 2.4.6 | |
| opencv-python-headless | 5.0.0.93 | |
| torchmetrics | 1.9.0 | metric maths comes from here, not hand-written |
| lpips | 0.1.4 | |

`packaging` and `setuptools` must be installed too: gsplat's first-run compile imports them and the
wheel does not declare them (`ModuleNotFoundError: No module named 'packaging'` otherwise).

## What the CPU-only pycolmap means

Camera estimation works (`extract_features`, `match_exhaustive`, `match_sequential`,
`incremental_mapping`, `global_mapping`, `undistort_images` are all present). Dense depth
(`patch_match_stereo`) is present as a function but needs a CUDA build to run, so the evaluator's
reference depth cannot come from this wheel. Ladder, not yet climbed:

1. conda-forge CUDA build of COLMAP (availability **not yet checked**);
2. source build in the conda toolchain (this is "building code from a cloned repo" — see below);
3. depth rendered from an oracle reconstruction trained on train + test views (weakest; flagged in every table that uses it).

## Third-party source

| What | Where | Commit | Used for |
|---|---|---|---|
| gsplat | `third_party/gsplat` (git-ignored) | `512d366b67073d77ca099ede742683c165dfc23b` | **reading only** — reference for the trainer |

Building or running code from a cloned outside repository is blocked by the Claude Code permission
classifier in this setup (`uv pip install --no-build-isolation -e third_party/gsplat` was denied on
2026-11-11). Packages installed from PyPI are allowed. Consequence: the trainer is our own code on
the gsplat 1.5.3 library API, and every candidate that exists only as a GitHub repo needs the owner
to either run its build with `! <command>` or add a permission rule. Nothing is worked around.

## Data

| Set | Source | Bytes | md5 | State |
|---|---|---|---|---|
| Mip-NeRF 360 (`360_v2.zip`) | `http://storage.googleapis.com/gresearch/refraw360/360_v2.zip` | 12,535,427,936 | `cef2ef3aeaf0c062dbe65130bc249870` | unpacked to `data/mipnerf360/`, zip kept in `data/mipnerf360/_zip/` |

Unpacked scenes, each with `images/`, `images_2/`, `images_4/`, `images_8/`, `poses_bounds.npy`,
`sparse/0/` (read with pycolmap 4.2.1 on 2026-11-11):

| Scene | Images | Sparse points | Full size | Camera |
|---|---|---|---|---|
| bicycle | 194 | 54,275 | 4946×3286 | PINHOLE, 1 camera |
| bonsai | 292 | 206,613 | 3118×2078 | PINHOLE, 1 camera |
| counter | 240 | 155,767 | 3115×2076 | PINHOLE, 1 camera |
| garden | 185 | 138,766 | 5187×3361 | PINHOLE, 1 camera |
| kitchen | 279 | 241,367 | 3115×2078 | PINHOLE, 1 camera |
| room | 311 | 112,627 | 3114×2075 | PINHOLE, 1 camera |
| stump | 125 | 32,049 | 4978×3300 | PINHOLE, 1 camera |

`flowers` and `treehill` are **not** in the public zip (a `.txt` in their place says the authors may
not share them). `360_extra_scenes.zip` exists on the same server and has not been downloaded.

Rules for downloaded data: each archive gets its own directory; any Python that reads it runs with
`-I`; our scripts never live inside `data/`.

## 2026-11-11 — step 01 (G0)
Own trainer `afterframe/recon/train_gsplat.py` on gsplat 1.5.3; garden images_4, 7000 steps, every8, seed 0: PSNR 25.94, SSIM 0.805, LPIPS-alex 0.153, LPIPS-vgg 0.236, 3.64M Gaussians, 124 s, 5.85 GiB. LPIPS backbone weights downloaded from download.pytorch.org to ~/.cache/torch/hub.

## 2026-11-11 — GPU job queue (step 04)
`tools/gpuq.py` (stdlib only) installed as `systemd --user` unit `afterframe-gpuq`
(`~/.config/systemd/user/afterframe-gpuq.service`, enabled + started). Queue: `runs/queue/`, ledger: `runs/ledger.jsonl`.
Gate: a `needs_gpu` job waits while a non-queue process holds > 4096 MiB (BLOCKED logged once per episode).

## 2026-11-11 — viewer spike (step 10)
npm (registry, installed in `viewer/`, lockfile committed): `@sparkjsdev/spark` 2.4.0 (MIT; peer `three>=0.180`), `three` 0.180.0,
`@types/three` 0.180.0, `vite` 8.3.8, `typescript` 7.0.2, `@playcanvas/splat-transform` 3.11.1 (PLY -> SPZ; SPZ keeps splat order, SOG reorders).
Measurement browser: Playwright-core 1.65.0 driving `~/.cache/ms-playwright/chromium-1243` headed in the agent screen
(the chrome-devtools MCP could not find `/opt/google/chrome/chrome`). Dev server: `~/.local/bin/dev-server.sh afterframe start|stop` (port 5391; registry line added there).

## GPU queue lanes (2026-11-11, step 18)
`tools/gpuq.py submit --priority {normal,low}` (normal jobs always start before low ones; nothing is pre-empted),
`--small` (declares < 3 GB VRAM and < 15 min; one small job may run beside the big job, timeout capped at 900 s,
starts only with >= 4096 MiB free), `gpuq.py pause` / `resume` (file `runs/queue/PAUSE`: nothing new starts in
either lane). The foreign-process gate (> 4096 MiB, big jobs only) ignores the queue's own children. Safe unit
restart: `pause`, wait until `runs/queue/running/` is empty, restart `afterframe-gpuq`, `resume`.
