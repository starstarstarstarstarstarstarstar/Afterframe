# LANDSCAPE — what exists, what it costs, what it was trained on

Written 2026-11-11 (step 05). Every row carries a source and a mark.
**read directly** = I fetched the raw file / API / page text myself (GitHub raw, PyPI JSON, Hugging Face API, conda API).
**secondary** = the fetch tool returned a model-written summary of a page (arXiv HTML, project sites); the
numbers are as reported to me, not re-read in the source. **could not verify** = not found; never filled from memory.
Machine facts used: driver 580.159.03 (CUDA 13.0), `nvcc` 13.0.88, torch 2.14.1+cu130 (env, from PINS).

## 1. Candidates (PLAN Stage 2 A1–A7, Stage 4 D0–D2, viewer)

"Installs" decides what can run here: PyPI / conda-forge are fine; GitHub-repo-only needs the owner's permission rule
(cloned-repo builds are refused by the classifier, 2026-11-11).

| ID | Candidate | Code (licence) | Weights (commercial use?) | Stated VRAM / runtime | Evidence for views far from the path | Installs |
|---|---|---|---|---|---|---|
| A1 | COLMAP 4.2 | github.com/colmap/colmap — BSD-3 (PyPI + conda metadata: BSD-3-Clause; GitHub API says "Other"; LICENSE not read) | none | could not verify | none (camera estimation only) | **PyPI `pycolmap` 4.2.1** (cp310–cp314 manylinux_2_28 wheels; CPU-only, already in env). **conda-forge `colmap` 4.2.1 has CUDA builds** (see 1a) |
| A1 | gsplat | github.com/nerfstudio-project/gsplat — Apache-2.0 | none | README: training "up to 4x less GPU memory", "up to 15% less time" than the Inria code; nerfbaselines table: 8.3 GB, 29m19s on its Mip-NeRF 360 run (GPU not stated). Ours, measured: 5.85 GiB peak, 124 s for garden 7k | none beyond Mind-the-Gap-style gaps (§4); standard scores are every-8th-frame | **PyPI `gsplat` 1.5.3** (2025-07-04, pure-Python wheel, JIT-compiles CUDA). Local check: `DefaultStrategy`, `MCMCStrategy` present in 1.5.3; `rasterization` has no `antialiased` kwarg (a `rasterize_mode` may exist — not checked). `main` has newer features (PPISP, faster kernels) that 1.5.3 lacks |
| A2 | A1 + MCMC / priors / pruning | MCMC: inside gsplat 1.5.3 (Apache-2.0). Mono-depth priors: see A3/DAv2 rows | priors: per DAv2/DA3 rows | nerfbaselines table: 3DGS-MCMC 28.9 GB, 41m11s vs gsplat 8.3 GB (read directly, README lines ~100–112) | none far-from-path | PyPI (gsplat) for MCMC; nerfbaselines **PyPI 1.2.12** (MIT) wraps many methods but installs each into docker/apptainer/conda — no docker/NVIDIA toolkit here (PLAN), conda backend is its default; not tested |
| A3 | MapAnything | github.com/facebookresearch/map-anything — Apache-2.0 | `facebook/map-anything-apache` Apache-2.0 **yes**; `facebook/map-anything` CC-BY-NC 4.0 **no** (HF API + README) | README: up to 2000 views on 140 GB with memory-efficient mode; per-GPU figure for 24 GB: could not verify | none far-from-path (poses/depth model) | **GitHub-repo-only** (`pip install -e .`). PyPI `mapanything` 404; PyPI `uniception` 0.1.7 exists (its dependency) |
| A3 | Depth Anything 3 | github.com/ByteDance-Seed/Depth-Anything-3 — Apache-2.0 | Apache-2.0: DA3-BASE, DA3-SMALL, DA3METRIC-LARGE, DA3MONO-LARGE. **CC BY-NC 4.0 (no)**: DA3-GIANT(-1.1), DA3-LARGE(-1.1), DA3NESTED-GIANT-LARGE(-1.1). The only Gaussian-head ("GS") models are in the CC BY-NC rows | README: streaming mode "less than 12GB"; paper Table 8 (A100, 504×336): Giant 37.6 FPS, Large 78.4 FPS, Base 126.5 FPS, Small 160.5 FPS; 80 GB A100 holds ~900–1000 (Giant) images (secondary) | none far-from-path | **PyPI `depth-anything-3` / `depth_anything_3` 0.1.1** (Apache-2.0, py3.9–3.13, universal wheel). Declares `numpy<2` (our env has numpy 2.4.6 — conflict → separate venv), plus xformers, open3d, evo, `gsplat==1.5.3` (extra `gs`). Is the PyPI 0.1.1 identical to the repo `main`: could not verify |
| A3 | VGGT | github.com/facebookresearch/vggt — custom Meta licence (LICENSE.txt, "v1 July 29 2025": commercial use allowed excluding military) | `facebook/VGGT-1B` CC-BY-NC 4.0 **no**; `facebook/VGGT-1B-Commercial` gated (manual approval form) **yes** | README: "less than 1 second" per scene; VRAM not stated in README (a May-2026 note says memory use roughly halved/2–3x more frames) | none far-from-path | **GitHub-repo-only**. PyPI `vggt` 404; not in transformers `main` model dir (listing below) |
| A4 | AnySplat | github.com/InternRobotics/AnySplat — MIT (GitHub search API; the first guess `OpenRobotLabs/AnySplat` 404) | `lhjiang/anysplat` MIT on HF — **but** the model was initialised from VGGT weights (paper, secondary), whose original checkpoint is CC-BY-NC: commercial status **unclear** | paper: 0.17–0.77 s for 3–16 views, 1.4–4.1 s for 32–64 views; memory not stated | zero-shot Mip-NeRF 360 novel-view synthesis, sparse + dense settings (paper, secondary) — still held-out frames, not off-path | **GitHub-repo-only** (README pins torch 2.2.0/cu121). PyPI `anysplat` 404 |
| A4 | DA3 Gaussian head | see DA3 | **non-commercial only** (GS models are CC BY-NC) | see DA3 | none | PyPI (extra `gs`), but comparator-only |
| A5 | 2DGS | github.com/hbb1/2d-gaussian-splatting — "Gaussian-Splatting License" (Inria/MPII, research/non-commercial; text read) | none | nerfbaselines: 13.2 GB, 31m10s on Mip-NeRF 360 | none far-from-path | **GitHub-repo-only**; PyPI `2d-gaussian-splatting` 404. nerfbaselines wraps it (method page `m-2d-gaussian-splatting`) |
| A5 | PGSR | github.com/zju3dv/PGSR — "educational, research and non-profit purposes only … prohibited for commercial use" (LICENSE.md read) | none | could not verify | none | GitHub repo; PyPI `pgsr` 1.0.1 is a **third-party repackaging** by `yindaheng98` (summary: "built on gaussian-splatting"), not the authors — treat as unvetted |
| A6 | NVIDIA Fixer | github.com/nv-tlabs/Fixer — Apache-2.0 (GitHub API) | `nvidia/Fixer` NVIDIA Open Model License (HF card: "ready for commercial/non-commercial use") — terms page not read | VRAM/runtime: could not verify (card says Cosmos-Predict 0.6B based; README requires a Cosmos docker container and `hf auth login`) | card: "trained on 3DGUT data"; paper protocol: Nerfbusters + DL3DV scored on held-out views, no off-path-distance analysis found | **GitHub-repo + docker** (`nvcr.io/nvidia/cosmos/cosmos-predict2-container:1.2`); no docker here → unsupported here, owner permission pending |
| A6 | Difix3D+ | github.com/nv-tlabs/Difix3D — NVIDIA License, LICENSE.txt §3.3: "only may be used … non-commercially" (read) | `nvidia/difix`, `nvidia/difix_ref` (HF `DifixPipeline`, `trust_remote_code`, SD-Turbo based) — research-only, comparator only | paper: +76 ms on an A100 per image; memory not stated (secondary) | paper evaluates on Nerfbusters (12 captures) and DL3DV held-out scenes | HF remote code via `diffusers` — **diffusers 0.42.1 has no Difix pipeline of its own** (grep of `pipelines/__init__.py`); loading needs `trust_remote_code` from the hub. PyPI `difix` 404 |
| A7 | Radiance Meshes | github.com/half-potato/radiance_meshes — MIT | none | README: "NVIDIA GPU with 24GB or less of VRAM"; runtime could not verify | none far-from-path | GitHub repo (`uv run`, README says "uv pip install torch" then repo); build/clone refused here → owner permission pending |
| A7 | Triangle Splatting+ | github.com/trianglesplatting2/triangle-splatting2 — Apache-2.0 | none | could not verify | could not verify | GitHub repo + CMake Delaunay module; README torch 2.7.1 / CUDA 12.6 → owner permission pending |
| D0 | per-frame depth re-projection | ours; depth model from DAv2 / DA3 rows | Depth-Anything-V2: Small Apache-2.0, **Large CC-BY-NC** (HF API) | see DAv2 | — | `transformers` has `depth_anything` (v1/v2), `depth_pro`, `dpt`, `zoedepth`, `prompt_depth_anything` model dirs on `main` (GitHub contents API); **no `vggt`, `depth_anything_3`, `mapanything` dirs**. PyPI `transformers` 5.22.2 (Apache-2.0) |
| D1 | Shape of Motion | github.com/vye16/shape-of-motion — MIT | none of its own; preprocessing needs `preproc/` third-party code: DROID-SLAM, UniDepth, tapnet (dirs listed), their licences not checked | VRAM/runtime: could not verify | trained on DyCheck iPhone (README: "Evaluation on iPhone Dataset") | **GitHub-repo-only**, plus `pip install git+https://github.com/nerfstudio-project/gsplat.git` → unsupported here |
| D2 | camera-controlled video model | not chosen; no candidate verified in this step | — | — | — | could not verify; Stage 4 picks one only if it fits 24 GB |
| V | Spark (three.js viewer) | github.com/sparkjsdev/spark — MIT | — | — | — | npm (not checked here) |
| V | PlayCanvas engine / SuperSplat | github.com/playcanvas/engine, /supersplat — MIT each | — | — | — | npm / repo |

### 1a. COLMAP CUDA on conda-forge (read directly: `api.anaconda.org/package/conda-forge/colmap/files`)
- conda-forge `colmap` latest 4.2.1, licence tag BSD-3-Clause. **linux-64 CUDA builds exist**: `cuda_129…` (needs `__cuda >=12.9`, `cuda-version >=12.9,<13`) and `cuda_134…` (needs `__cuda >=13.4`), plus `cuda_129lgpl`, `cuda_134lgpl`/`gpl` variants (up to build `_6`/`_406`, uploaded 2026-10-29 / 2026-11-03), and `cpu_*` builds.
- **This machine's driver reports CUDA 13.0**, so the `cuda_134` builds (`__cuda >=13.4`) cannot be installed; the `cuda_129` build (`__cuda >=12.9`) can. It is a conda environment (not yet created) — **not installed in this step**.
- The PyPI `pycolmap` 4.2.1 wheel list has no CUDA/GPU wheel (only manylinux_2_28 x86_64 per Python) and the env check says `has_cuda False`.

### 1b. PyPI checks (read directly: `pypi.org/pypi/<name>/json`, 2026-11-11)
gsplat 1.5.3 · nerfbaselines 1.2.12 (MIT) · pycolmap 4.2.1 (BSD-3) · depth-anything-3 / depth_anything_3 0.1.1 (Apache-2.0) · transformers 5.22.2 · diffusers 0.42.1 · uniception 0.1.7 · gaussian-splatting 2.12.2 (third-party repackaging by yindaheng98) · pgsr 1.0.1 (same author).
**Not on PyPI (404): vggt, mapanything, anysplat, 2dgs, difix, `2d-gaussian-splatting`.**

## 2. Training-data overlap

Reading rule: **yes** = listed as a training set; **no** = the model's source lists a training set and ours is not on it
(lists in papers say "including…", so "no" means *not listed*, not *proven absent*); **eval** = used only as a held-out
test by the authors; **unknown** = no scene-level list found. Backbone chains (DINOv2, SD-Turbo, Cosmos, VGGT) were not audited.

| Model | Training data (source) | Mip-NeRF 360 | Tanks & Temples | ETH3D | Nerfbusters | ScanNet++ | DyCheck iPhone |
|---|---|---|---|---|---|---|---|
| VGGT | Co3Dv2, BlendMVS, DL3DV, MegaDepth, Kubric, WildRGB, ScanNet, HyperSim, Mapillary, Habitat, Replica, MVS-Synth, PointOdyssey, Virtual KITTI, Aria Synthetic Environments, Aria Digital Twin, artist-asset synthetic set (arXiv 2503.11651 §3.4, secondary) | no | no | no | no | no (ScanNet is not ScanNet++) | no |
| MapAnything | 13 sets (arXiv 2509.13414 Table 1, secondary). Apache variant: BlendedMVS, Mapillary MPSD, ScanNet++ v2, Spring, TartanAirV2-WB, UnrealStereo4K. NC variant adds Aria SE, DL3DV-10K, Dynamic Replica, MegaDepth, MVS-Synth, ParallelDomain-4D, SAIL-VOS 3D | no | no (paper says T&T not used) | **eval** (held-out scenes) | no | **yes (both variants)** | no |
| Depth Anything 3 | 22 sets: AriaDigitalTwin, AriaSyntheticENV, ArkitScenes, BlendedMVS, Co3dv2, DL3DV, HyperSim, MapFree, MegaDepth, MegaSynth, MvsSynth, Objaverse, Omniobject, OmniWorld, PointOdyssey, ReplicaVMAP, ScanNet++, ScenenetRGBD, TartanAir, Trellis, vKitti2, WildRGBD; eval-only: HiRoom, ETH3D, DTU, 7Scenes, ScanNet++ (arXiv 2511.10647 Table 1, secondary). Teacher: synthetic-only mono-depth model | no | no (not in training list) | **eval** | no | **yes** (and also used as eval — paper says scenes are kept separate) | no |
| Depth Anything V2 | synthetic: BlendedMVS, Hypersim, IRS, TartanAir, Virtual KITTI 2; 62M pseudo-labelled real images: BDD100K, Google Landmarks, ImageNet-21K, LSUN, Objects365, Open Images V7, Places365, SA-1B (arXiv 2406.09414, secondary) | unknown (web-scale sets, no scene list) | unknown | unknown | unknown | unknown | unknown |
| AnySplat | Hypersim, ARKitScenes, BlendedMVS, ScanNet++, CO3D-v2, Objaverse, Unreal4K, WildRGBD, DL3DV; **initialised from VGGT** (arXiv 2505.23716, secondary) | **eval** (zero-shot) + inherits VGGT row | no | no | no | **yes** | no |
| Difix3D+ | DL3DV (112 of 140 scenes) + in-house driving set; SD-Turbo base (arXiv 2503.01774, secondary) | no | no | no | **eval** (12 captures) | no | no |
| NVIDIA Fixer | HF card: "trained on 3DGUT data"; set list not stated in README/card | unknown | unknown | unknown | unknown (Difix3D+ ancestor scored on it) | unknown | unknown |
| Shape of Motion deps (DROID-SLAM, UniDepth, tapnet, per `preproc/`) | not audited | unknown | unknown | unknown | unknown | unknown | unknown (SoM itself targets DyCheck iPhone) |

**Consequence for scoring:** any ScanNet++ score of MapAnything, DA3 or AnySplat is flagged "possible training-set scene";
Nerfbusters scores of Difix3D+/Fixer are flagged. Mip-NeRF 360 is not on any listed training list, but AnySplat's own
evaluation uses it, so its numbers there are comparable to published ones, not "unseen by authors".

## 3. Datasets

Constraint: scenes must come **one at a time** (sealed TEST pool must never be on this disk).

| Set | URL | Licence | Size | One scene at a time? | Login? | Scenes | Reference geometry |
|---|---|---|---|---|---|---|---|
| Mip-NeRF 360 | storage.googleapis.com/gresearch/refraw360/360_v2.zip (have it) and …/360_extra_scenes.zip (HTTP HEAD: 12,535,427,936 B and **4,488,140,217 B**) — read directly | not stated on jonbarron.info/mipnerf360 (secondary) | see URLs | **No** — two whole zips, no per-scene files offered (the extra zip's size is 4.49 GB for two scenes, so a TEST-pool draw from it would put both on disk) | none | 360_v2: bicycle, bonsai, counter, garden, kitchen, room, stump (local, 7). **360_extra_scenes.zip holds `flowers` (173 images) and `treehill` (141 images)** — read from its zip directory via HTTP range, nothing downloaded | no |
| Nerfbusters | `python nerfbusters/download_nerfbusters_dataset.py dataset` (12.6 GB processed) or `captures` (381 MB videos), Google Drive ids in that script — read directly | none stated for the data (repo sidebar MIT; unclear if it covers the data) | 12.6 GB / 381 MB | **No** (script fetches the whole set; the shared Drive folder may allow per-file — not checked) | none stated | project page: two trajectories per capture (one train, one eval); capture count and names: could not verify (only "aloe" named in the README) | no |
| Tanks and Temples | tanksandtemples.org/download/ (secondary) | non-commercial research/teaching only (secondary) | not stated | **Yes** — per-scene links + group downloads | sign-up links exist; whether required: not stated | Training: Barn, Caterpillar, Church, Courthouse, Ignatius, Meeting room, Truck. Intermediate: Family, Francis, Horse, Lighthouse, M60, Panther, Playground, Train. Advanced: Auditorium, Ballroom, Courtroom, Museum, Palace, Temple | **laser scans: training set only** (7 scenes); none stated for intermediate/advanced |
| ETH3D high-res multi-view | eth3d.net/datasets, 7z per scene e.g. `eth3d.net/data/courtyard_dslr_jpg.7z` (secondary) | not stated on the page | train undistorted JPG 5.5 GB, test 4.5 GB; per scene ≈0.1–2.7 GB | **Yes** — separate archives per scene | not stated (login only for submission) | Training (13): courtyard, delivery_area, electro, facade, kicker, meadow, office, pipes, playground, relief, relief_2, terrace, terrains. Test (12): botanical_garden, boulders, bridge, door, exhibition_hall, lecture_room, living_room, lounge, observatory, old_computer, statue, terrace_2 | **training scenes: yes** (1.8 GB ground-truth pack; not stated whether "laser" explicitly); **test: no GT listed** |
| ScanNet++ | scannetpp.mlsg.cit.tum.de/scannetpp/ (old kaldir.vc.in.tum.de redirects) (secondary) | ScanNet++ Terms of Use, accepted at sign-up | >1,000 scenes | not stated (download script) | **Yes — register, apply, token after approval** | not enumerated without access | sub-mm laser scans + 33 MP DSLR images + iPhone RGB-D; whether test GT is hidden: check its submission page (not read) |
| DyCheck iPhone | Google Drive folder linked from github.com/KAIR-BAIR/dycheck README; `scripts/download_iphone_dataset.sh <DRIVE_NAME>` (read directly) | **Apache-2.0** (code and dataset, README) | not stated | **Yes** — docs: "download one sequence first … into `datasets/iphone/<SEQUENCE>`" | none stated | sequence names: could not verify except `paper-windmill` (README example); count not found | **LiDAR metric depth for training frames** only; co-visibility masks included for multi-camera validation frames |

## 4. "Mind the Gap" — arXiv 2607.01556 (secondary: abstract page + HTML, via the fetch tool)
Title *Mind the Gap: Standard 3DGS Evaluation Primarily Measures Near-Trajectory Interpolation*, Jia and Appia, submitted 2026-07-02.
- Split design: "Both arms train on exactly N−K images and evaluate on exactly K genuinely unseen images." Interpolation arm = every 8th image by sorted filename, K = ⌈N/8⌉. Extrapolation arm = cameras sorted by azimuth around the scene centroid, "starting from a random position (seed 42), hold out K contiguous cameras".
- Reported: 3–12 dB gap; mean angular distance to nearest training view ≈15.2° (sector) vs 3.7° (every-8th); 16 scenes (nine Mip-NeRF 360, one T&T "truck", six generated-view scenes); methods 3DGS, Mip-Splatting, 3DGS-MCMC, Instant-NGP, MVSplat, DepthSplat.
- **Code released? No.** The paper says a toolkit is "preparing for public release … in a future revision"; no URL on the page.

## 5. Openly licensed 360° clips for the user test (target 16 places)

**Result: 0 of 16 confirmed as a continuous walk through a real place.** I did not watch any clip; "continuous walk" is not
confirmable from metadata. Found (licence is machine-read from the host's metadata):

Wikimedia Commons, `Category:360-degree videos` (Commons API via the fetch tool, secondary; first 17 of ~60 files, list was truncated):
- Esino Lario 360 — CC BY-SA 4.0, 1920×960, 14 s. Wikimania 2016 Hackathon 360 — CC BY-SA 4.0, 1920×960, 18 s. Škraltica 360 — CC BY 3.0, 3840×1920, 114 s. Hundra knektars marsch på Forum Vulgaris — CC BY-SA 4.0, 1920×960, 227 s (a march; may be moving camera). Chicago Women's March 360 — CC BY 3.0, 3840×1920, 106 s. Part of State of Video 2017 — CC BY 3.0, 1920×960, 645 s. Other entries are events, flights, rocket/space (public domain, not places). Each is `commons.wikimedia.org/wiki/File:<title>`; download URL pattern `upload.wikimedia.org/wikipedia/commons/…`.
Internet Archive (advancedsearch, secondary; 158 hits, first 40 read):
- `youtube-dHi_BHzydh0` Tokyo Akihabara 360° VR — CC BY-SA 4.0, length not listed. `youtube-b7RFJNWwTBQ` 360° visit to Bangkok Maker Faire (Insta360 One X on a moving platform) — CC BY-SA 4.0, length not listed. NPS (US public-domain mark) 360° tours: `nps-video-fost-fort-stanwix-national-monument-360-tour-audio-accessible-version`, `…marinus-willett-visitor-center-360-tour…`, `nps-video-tapr-360-degree-view-from-the-second-overlook-area-on-the-southwind-nature-trail` — runtimes not listed; whether they are video walks or stitched still panoramas: not confirmed. URLs `archive.org/details/<identifier>`.
Pexels / Pixabay: a web search found no 360° equirectangular walking clips there. Mettle 360/VR Master Series offers free 360 clips (licence terms not read).
**Gap:** reaching 16 would need a manual pass (watch ≈20 candidate clips, check licence on each file page). Pose-estimation difficulty of equirectangular input is a separate, unmeasured issue.

## 6. What this changes

**Runnable here today (PyPI / conda-forge, no owner permission):**
- A1 gsplat 1.5.3 + `pycolmap` 4.2.1 (CPU; sparse SfM works); COLMAP CUDA via conda-forge `cuda_129` build (needs a new conda env — not done).
- A2: MCMC strategy inside gsplat 1.5.3; priors from transformers' `depth_anything` models or PyPI `depth-anything-3` (separate venv because of `numpy<2`).
- A3 partial: Depth Anything 3 Apache models (BASE, SMALL, METRIC-LARGE, MONO-LARGE) via PyPI. MapAnything-Apache and VGGT are repo-only.
- D0 depth re-projection: DAv2-Small (Apache) or DA3 Apache models.

**Need the owner's permission rule or a `! command` (repo-only):** MapAnything, VGGT(-Commercial also needs `hf auth login`), AnySplat, 2DGS, PGSR, Fixer (plus docker), Radiance Meshes, Triangle Splatting+, Shape of Motion, any COLMAP source build.

**Non-commercial, so comparator-only:** VGGT-1B original, MapAnything default (CC-BY-NC), DA3 Giant/Large/Nested and its Gaussian head, DAv2-Large, Difix3D+ (NVIDIA License §3.3), 2DGS and PGSR (research licences), Tanks and Temples data; AnySplat is MIT but VGGT-initialised (unclear). Commercial-usable shipped path candidates: gsplat, pycolmap/COLMAP, MapAnything-Apache, DA3 Apache models, Fixer (NVIDIA Open Model License terms not read), Spark, PlayCanvas.

**Corrections to earlier notes:** `flowers` and `treehill` ARE downloadable (inside `360_extra_scenes.zip`, 4.49 GB) — CLAUDE.md says they are not public; `diffusers` 0.42.1 has no Difix pipeline (Difix loads via hub remote code); a conda-forge CUDA COLMAP exists but the 13.4 builds do not match driver CUDA 13.0.

**Mind-the-Gap toolkit is unreleased**, so our own sector split (`afterframe/eval/splits.py`) stays the only implementation.
