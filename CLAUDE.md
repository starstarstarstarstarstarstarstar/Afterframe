# Afterframe — session card

**Last updated:** 2026-11-11 — Stage 0 environment + first dataset in place; gate G0 not yet passed.

## What it is
A research build answering one brief ("Braindance"): turn **ordinary phone footage of a place** into
something you can **walk around in a desktop browser, beyond where the camera went** — and measure,
honestly, *how far off the filmed path the result stays true*. Three deliverables: a one-command
pipeline (video → scene bundle), a browser viewer that shows what was never filmed as "not filmed"
instead of inventing it, and a benchmark ("OffPath") plus a written report of what failed.
Owner decisions (2026-11-11): one phone, nothing filmed yet · desktop browser only · the owner is the
only tester · static places first (moving scenes = measurement-only lane).

## Current state (2026-11-11 — Stage 0 checkpoint)
- Own git repo (`git init` inside this folder; branch `main`). One commit: the Stage 0 checkpoint.
- **Environment works**: `.venv` (uv, Python 3.11.15), torch 2.14.1+cu130, **gsplat 1.5.3 from PyPI**
  (compiles its GPU code on first use against system `nvcc` 13.0 / gcc 15.2.1 — 71.7 s, then cached).
  `tools/env_check.py` prints `OK` (fixed-seed render mean 0.1460).
- **pycolmap 4.2.1 is a CPU-only wheel** (`has_cuda False`): camera estimation works, dense depth does not.
- **Mip-NeRF 360 unpacked**: 7 scenes in `data/mipnerf360/` (bicycle 194 images, bonsai 292, counter 240,
  garden 185, kitchen 279, room 311, stump 125), all load through pycolmap. Zip md5 verified.
- **Nothing trained, nothing scored, no viewer, no systemd units installed.** No number in this
  project exists yet except the environment check.
- **Blocked on the owner (does not block G0/G1):** the permission classifier refused building code from
  a cloned outside repo (gsplat `main`). Most Stage 2 / Stage 4 candidates exist only as such repos —
  see "Gotchas".

### Next (in order)
1. **G0** — write `afterframe/recon/train_gsplat.py`: our own minimal trainer on the gsplat 1.5.3
   library API (pycolmap loader, L1 + D-SSIM loss, `DefaultStrategy` densification, every-8th-frame
   hold-out). Train `garden` at `images_4`, render the held-out views, print PSNR / SSIM / LPIPS from
   torchmetrics. Read `third_party/gsplat/examples/simple_trainer.py` for reference; do not run it.
2. Calibration: reproduce one published gsplat Mip-NeRF 360 score within ±0.3 dB (look the published
   number up — do not quote it from memory).
3. `tools/gpuq.py` serial GPU queue as `systemd --user` unit `afterframe-gpuq`.
4. Stage 1: `afterframe/eval/` + `docs/PREREG.md` (frozen before any VAL/TEST number).
5. `docs/LANDSCAPE.md`, `docs/CAPTURE.md` (the owner's filming protocol).

## Run it
```bash
cd ~/Projects/Afterframe
CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH .venv/bin/python -I tools/env_check.py   # must print OK
```
Rebuild steps and every version: `docs/PINS.md`.

## Hard constraints / invariants
- **The primary metric is fixed** (docs/PLAN.md): masked PSNR on *observed* pixels at novelty angle
  ≥ 15°, scene mean, paired bootstrap against the stock pipeline. "Better" needs all four: interval
  lower bound > 0 · gain ≥ 0.5 dB · on-path band not > 0.5 dB worse · masked LPIPS not pointing the
  other way. Do not move a threshold after seeing a number.
- **Methods never see test images.** Only the evaluator registers train + test together.
- **Null first**: nearest frame, depth-reprojected frame, mean-colour floor, oracle ceiling — scored
  beside every method.
- **Sealed TEST** scenes are drawn by an owner-typed seed and are *not on this disk* until the freeze.
  The owner's pass B footage and tape sheet stay on the phone until the freeze hash is reported.
- **Claim gate**: "works" needs a number AND a render that was looked at AND agreement between them.
- Metric maths comes from torchmetrics / lpips; custom code only for splits, masks, alignment.
- $0: local GPU, open data, open code. Ask before anything paid.
- Commit only inside this repo, explicit paths (never `git add -A`). `data/ runs/ third_party/ .venv/`
  are git-ignored.
- `kervyxa-verifier-worker.service` is production on this machine: `nice` everything, never kill a
  process to free the GPU. The local Qwen worker (17 GB VRAM) cannot share the card with training.

## Gotchas that keep biting
- **Building/running code from a cloned GitHub repo is refused by the permission classifier**
  (denied 2026-11-11: `uv pip install --no-build-isolation -e third_party/gsplat`). PyPI installs are
  fine. Do not retry or route around it. Candidates that are repo-only (2DGS/PGSR, AnySplat,
  MapAnything, Depth Anything 3, Shape of Motion, NVIDIA Fixer, a COLMAP source build, SuperSplat
  self-host) need the owner: `! <command>` in the prompt, or a permission rule. Until then they are
  logged "unsupported here — owner permission pending", not silently dropped.
- Anything importing gsplat needs `CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH`.
- gsplat's first import after an environment rebuild compiles for ~72 s and needs `packaging` +
  `setuptools` installed (the wheel does not declare them).
- The gsplat `main` examples pin torch 2.9.1 and need extra packages (fused-ssim, fused-bilagrid,
  ppisp, nerfview, nvidia-ncore); 1.5.3 has none of that — write against the **1.5.3** API, check
  signatures with `help()`, not from the clone.
- `unzip … && for s in */; do [ -d "$s/sparse/0" ] && …; done` exits 1 when the last folder fails the
  test — that is not an unzip failure. Verify with `unzip -tq`.
- Mip-NeRF 360 `flowers` and `treehill` are not public; the zip holds 7 scenes, not 9.
- Run Python that reads downloaded data with `-I`; keep our scripts out of `data/`.

## Go deeper
- `docs/PLAN.md` — the approved plan: metric, evidence rules, stages, gates, the user test.
- `docs/PINS.md` — environment rebuild, versions, dataset checksums, third-party commits.
- `docs/requirements.lock.txt` — exact package list.
- Wiki: `~/Documents/OBI/Hermes/WIKI/projects/afterframe.md`.

## Resume protocol
1. Read this card; `git -C ~/Projects/Afterframe status --short && git log --oneline | head -5`.
2. Run the environment check above (expect `OK`); `nvidia-smi` to see who holds the GPU.
3. Take item 1 under "Next". Stages and gates are in `docs/PLAN.md`; a blocked lane is recorded and
   skipped, it never stops the others.
4. At the end: new `## Current state (date — …)` block above the old one, one-line **Last updated**.
