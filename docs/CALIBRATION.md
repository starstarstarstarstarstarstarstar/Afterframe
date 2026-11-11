# Calibration — does our trainer reproduce a published gsplat score?

## Reference
- URL: https://docs.gsplat.studio/main/tests/eval.html (fetched 2026-11-11 via WebFetch, which summarises the page; rows below are as returned).
- Row "gsplat-30k" (default strategy), Mip-NeRF 360, 1 GPU (TITAN RTX), repro `bash benchmarks/basic.sh` at gsplat commit 6acdce4:

| Scene | PSNR | SSIM | LPIPS | Num GSs | Train mem (GB) |
|---|---|---|---|---|---|
| Garden | 27.32 | 0.865 | 0.075 | 5.84M | 9.88 |
| Bonsai | 32.06 | 0.941 | 0.132 | 1.25M | 2.29 |

- Page states: 30k steps; LPIPS via torchmetrics `LearnedPerceptualImagePatchSimilarity`. Page does NOT state downscale, normalisation, hold-out, SH degree, antialiasing. Those come from the repo script `third_party/gsplat/examples/benchmarks/basic.sh` (read locally, not run): data factor 4 for garden/bicycle/stump, 2 for bonsai/counter/kitchen/room; default `simple_trainer.py` hold-out every 8th image. The LPIPS net is not stated; our alex numbers match the reference (0.0749 vs 0.075), our vgg numbers (0.12) do not, so the reference is alex (inference from the match).

## Our settings (afterframe/recon/train_gsplat.py, unchanged from step 01 — no fix was needed)
30000 steps, seed 0, every-8th hold-out (`split_every8`), images_4 (garden) / images_2 (bonsai), SH degree 0->3 (+1 per 1000 steps), L1 0.8 + D-SSIM 0.2, `DefaultStrategy` gsplat 1.5.3 defaults, means lr 1.6e-4*scene_scale with exponential decay to 1%, init opacity 0.1, packed=False, no antialiasing, no bilateral grid, random background none (black), batch 1. torchmetrics PSNR/SSIM (data_range 1), LPIPS alex/vgg with `normalize=True`.

## Runs (every run listed)
| Scene | Steps | PSNR | SSIM | LPIPS alex | LPIPS vgg | Gaussians | Minutes | Peak VRAM GiB | dPSNR vs ref |
|---|---|---|---|---|---|---|---|---|---|
| garden images_4 | 30000 | 27.372 | 0.8652 | 0.0749 | 0.1216 | 7.87M | 21.2 | 12.0 | +0.05 |
| bonsai images_2 | 30000 | 32.199 | 0.9433 | 0.1284 | 0.2555 | 1.87M | 10.4 | 4.0 | +0.14 |
(run dirs `runs/calib_garden_30k`, `runs/calib_bonsai_30k`; earlier smoke run G0 garden 7k = 25.94 is not a calibration run.)

SSIM differences: garden +0.0002, bonsai +0.0023. LPIPS(alex) differences: garden -0.0001, bonsai -0.0036 (ours better).

## Verdict: PASS (both scenes within +-0.3 dB; first attempt, no rerun needed)
Residual differences worth knowing: our Gaussian counts are higher (garden 7.87M vs 5.84M, bonsai 1.87M vs 1.25M) and memory is higher; the page's counts may come from a different gsplat commit / the page's own default settings. PSNR is nonetheless inside tolerance. We did not investigate the count gap (tolerance was met); one seed per scene, so run-to-run noise is unmeasured.

## What the instrument can be trusted for
- Stock-pipeline PSNR/SSIM/LPIPS(alex) on Mip-NeRF 360 garden and bonsai at the benchmark's resolutions and hold-out, to about +-0.15 dB of the published trainer.
- NOT established: other scenes (5 not run), other resolutions, other hold-out rules (sector/contiguous/two-pass), seed noise, and the Gaussian-count gap.
- Looked at renders: held-out garden DSC07956 (23.64 dB) and worst view DSC07988 (19.81 dB; best DSC08092 30.78). Both renders read as faithful to the scene; the worst view shows soft foliage/sky at the top edge and a small floater under the table rim, consistent with its low score. Spread across views (19.8-30.8) means a scene mean hides large per-view variance.
