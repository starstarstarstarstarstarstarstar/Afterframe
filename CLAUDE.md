# Afterframe — session card

**Last updated:** 2026-11-11 12:38 — Stage 1 mid-flight (steps 02/08/10/13 running); resume via prompt queue `pq-20261111-stages`.

## What it is
A research build answering one brief ("Braindance"): turn **ordinary phone footage of a place** into
something you can **walk around in a desktop browser, beyond where the camera went** — and measure,
honestly, *how far off the filmed path the result stays true*. Three deliverables: a one-command
pipeline (video → scene bundle), a browser viewer that shows what was never filmed as "not filmed"
instead of inventing it, and a benchmark ("OffPath") plus a written report of what failed.
Owner decisions (2026-11-11): one phone, nothing filmed yet · desktop browser only · the owner is the
only tester · static places first (moving scenes = measurement-only lane).

## Current state (2026-11-11 12:38 — Stage 1 mid-flight: four executors running, data split fixed)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** `.pq/pq-20261111-stages/HANDOFF.md` is the freshest
  record; `STATE.json` says which steps are done; `QUEUE.md` is the step table (01–15 so far).
- **Running at 12:38** (sonnet executors): 02 calibration (garden 30k-step job in the GPU queue), 08 frame alignment
  + methods interface, 10 export + browser viewer spike, 13 camera estimation from training images only.
  Their files are uncommitted in the tree until each one reports — do not touch `afterframe/{methods,export,poses}/`,
  `afterframe/eval/align.py`, `viewer/` by hand.
- **Done since the last block:** `canonical_split` (commit `75b371f`) — the only source of split lists; "sector"
  holds out one arc of camera directions whose start is a hash of the scene name (garden: 161 train / 24 test in
  both kinds, zero training cameras inside the held-out arc). Step 06 (commit `d2c0ec6`): `docs/DATA_SPLIT.md`,
  `tools/fetch_data.py`, ETH3D courtyard (DEV) + delivery_area, electro (VAL) on disk with laser scans.
- **Sets today:** DEV = 7 Mip-NeRF 360 + courtyard · VAL = 2 scenes · TEST pool = 23 names, none on disk.
- **Queued, briefs written:** 07 (observed mask + novelty angle; starts when 02 reports), 09 (nulls + first
  off-path table; needs 07 + 08), 11 (second depth source), 15 (Nerfbusters DEV/VAL scenes by byte range so no
  pool image touches the disk, + Tanks and Temples DEV/VAL image sets). **Not written:** 14 (pipeline on its own
  cameras, scored beside reference-camera stock), 12 (DEV table + `docs/PREREG.md` → gate G1).
- **Still true:** no off-path number exists, no null baseline scored, no PREREG, no viewer verified by eye.
- **Waiting on the owner (nothing here blocks the queue):** the permission rule for cloned-repo builds (below);
  DyCheck needs the owner's Google Drive via rclone; Tanks and Temples laser ground truth is behind a sign-in;
  ~20 candidate 360° clips need watching to confirm 16 walkthroughs for the user test.

### Next (in order) — supersedes the list in the block below
1. Record each running step when it reports (check `steps/NN.report.md` has a non-empty "Verification"); dispatch
   07 after 02, 15 into the next free slot, 11 once 07 has submitted its oracle job, 09 after 07 + 08.
2. Write and dispatch 14 (own cameras end to end) and 12 (DEV table over all DEV scenes + frozen PREREG = G1).
3. Stage 2 bake-off briefs (A2 upward), then G2. An independent review of the evaluation code before the freeze.

## Earlier state (2026-11-11 12:25 — G0 passed, Stage 1 running from a prompt queue)
- **Work is driven by a prompt queue**: run dir `.pq/pq-20261111-stages/` (git-ignored). `QUEUE.md` = the step
  table, `STATE.json` = which steps are done, `HANDOFF.md` = what each step left for the next (APIs, commands,
  numbers), `prompts/NN.txt` = the briefs, `steps/NN.report.md` = each step's evidence. Resume with
  `/prompt-queue --resume pq-20261111-stages`. **Read `HANDOFF.md` before anything else — it is fresher than this card.**
- **G0 PASSED** (commit `6ed04f9`): our own trainer `afterframe/recon/train_gsplat.py` on the gsplat 1.5.3
  API + loader `afterframe/ingest/colmap_scene.py`. Garden, `images_4`, 7000 steps, every 8th image held out
  (24 views): PSNR 25.94 dB · SSIM 0.805 · LPIPS-vgg 0.236 (`runs/g0_garden/metrics.json`).
  This is a 7k-step run, not yet compared with a published score — that is queue step 02.
- **Eval core** (commit `8b0378b`): `afterframe/eval/{metrics,calibrate,bootstrap,splits}.py`.
  Finding: a masked perceptual score (LPIPS) is contaminated by pixels outside the mask (up to 58%); masked
  PSNR is not. Decision: LPIPS/SSIM are always computed on a composite — method pixels inside the mask, the
  real photo outside.
- **GPU job queue** (commit `7b68176`): `tools/gpuq.py`; user unit `afterframe-gpuq` **installed, enabled,
  active** (`~/.config/systemd/user/afterframe-gpuq.service`). All GPU work goes through it:
  `ID=$(.venv/bin/python tools/gpuq.py submit --name X -- .venv/bin/python -m …)`, then `… gpuq.py wait $ID`.
  It refuses to start a job while another process holds > 4 GB of VRAM (seen in tests only, not live).
- **Dispatched 12:17–12:22, results not in yet:** step 02 (calibration vs published score, garden 30k),
  step 05 (`docs/LANDSCAPE.md` + `docs/CAPTURE.md`), step 10 (export + browser viewer spike with Spark).
  Briefs written and waiting: 06 (scene sets + downloads), 07 (observed mask + novelty angle), 08 (frame
  alignment + capped test-camera refinement).
- **Not done:** no off-path number exists. No null baseline scored. No PREREG. No viewer verified. No method
  bake-off. Only one scene (garden) has ever been trained.
- **Permission rule for cloned-repo builds: NOT applied.** The owner said to add it; the classifier refused
  the edit to `~/.claude/settings.json` (2026-11-11 12:08) and it was not worked around. The owner can apply
  it by hand (the `jq` line is in the wiki page). Until then repo-only candidates stay
  "unsupported here — owner permission pending".

### Next (in order)
1. Collect steps 02 / 05 / 10; dispatch 07 + 08 (GPU via queue) and 06 (downloads).
2. Write and dispatch 09 (nulls + band curves, first off-path table on garden), 11 (second depth source),
   12 (DEV table over all DEV scenes + `docs/PREREG.md` → gate G1).
3. Stage 2 bake-off (A1 must estimate its own cameras from training images only), then G2.

## Earlier state (2026-11-11 — Stage 0 checkpoint)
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
- Mip-NeRF 360: the main zip holds 7 scenes, not 9. A second archive `360_extra_scenes.zip` exists
  (4,488,140,217 bytes, HEAD-checked 2026-11-11; `docs/LANDSCAPE.md` lists `flowers` + `treehill` inside).
  **Those two are sealed-TEST-pool scenes: never download, list or open that zip before the freeze.**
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
