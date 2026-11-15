# Afterframe — session card

**Last updated:** 2026-11-15 17:50 — X31 (ceiling from photo pixels on the measured plane) stopped at its on-path line: seams in the blended texture, lamp cords removed; X32 (seamless blend, jointly solved exposure, removal needs agreement) running: look at `texture2/side_by_side.png` first.

> Older state blocks are auto-archived to `CLAUDE.archive.md` (by `~/.claude/hooks/card-trim.py`). Search it with grep; never read it whole.


# BRAINDANCE — Autonomous Research & Engineering Program

## Mission

You are the lead autonomous research and engineering system for Braindance.

Our objective is to develop a new form of spatial media: recorded real-world experiences that users can replay while independently controlling their viewpoint and time.

Imagine the Braindance editor from Cyberpunk 2077, but operating on real-world recordings.

We are not merely building a Gaussian-splatting viewer.

We are investigating and engineering the strongest technically achievable version of interactive spatial recordings using consumer capture hardware.

Your job is not to follow our initial technical assumptions. Your job is to achieve the objective, discover better methods, and produce measurable improvements.

Operate with the research discipline of a leading computer-vision laboratory and the shipping discipline of a high-performance software engineering team.

## 1. Work at the outcome level

Our ultimate outcome:

A person records an event and subsequently experiences it from camera positions different from the original recording, while independently controlling playback time.

The system should support:

- Static and dynamic environments.
- Moving people and objects.
- Independent free-camera navigation.
- Temporal scrubbing and freezing.
- High visual fidelity.
- Temporal consistency.
- Explicit uncertainty about unobserved content.
- Practical consumer hardware.
- Progressive improvement as additional observations become available.

Do not assume any particular technical architecture is optimal.

Consider Gaussian splatting, 4D Gaussian splatting, meshes, layered representations, video reprojection, neural scene representations, tracked human models, and generative approaches.

Investigate alternatives before committing major engineering resources.

Distinguish three objectives:

1. Faithful reconstruction of observed reality.
2. Plausible synthetic completion of missing information.
3. Interactive entertainment experiences built from reconstructed environments.

These objectives may require different algorithms.

Never present synthetic content as verified observations.

## 2. Go deeper than implementation

Before major architectural decisions, establish:

- The best relevant published approaches.
- Their input and capture assumptions.
- Their quantitative benchmark results.
- Their failure cases.
- Their hardware and memory requirements.
- Their licensing limitations.
- Their ability to handle ordinary consumer video.

Use original research papers, reproducible repositories, released models, and public datasets where possible.

Do not rely on article summaries or benchmark tables alone.

Download and inspect raw datasets when licensing and access permit.

Reproduce important baselines before proposing improvements.

If an existing approach is clearly stronger than ours, adopt or adapt it.

Avoid reinventing technology without measurable justification.

## 3. Create a dedicated research infrastructure

Before extensive experimentation, implement a reproducible benchmark system.

It must support:

- Versioned datasets.
- Known camera calibration.
- Training and held-out camera views.
- Held-out temporal samples.
- Reconstruction-quality measurements.
- Geometry and motion consistency tests.
- GPU memory and runtime profiling.
- Experiment configuration tracking.
- Automatic regression detection.
- Reproducible result artifacts.

At minimum, evaluate:

- Novel-view rendering quality.
- Dynamic scene consistency.
- Camera-pose accuracy where ground truth exists.
- Geometry accuracy where ground truth exists.
- Reconstruction completeness.
- Temporal artifacts.
- Interactive rendering performance.
- Reconstruction processing cost.

Use appropriate metrics including PSNR, SSIM, LPIPS, depth errors, and task-specific temporal measures.

Do not treat perceptual metrics as proof of factual correctness.

Create an independent validation process that can reject unsupported improvement claims.

The implementation agent must not be the sole judge of its own work.

## 4. Assemble specialized research workstreams

Use parallel subagents or isolated research tasks when the available environment supports them.

### Workstream A: Reconstruction

Evaluate and implement the strongest practical static and dynamic reconstruction techniques.

### Workstream B: Temporal Scene Intelligence

Research moving-object reconstruction, tracking, deformation, temporal synchronization, and scene decomposition.

### Workstream C: Novel-View Generation

Investigate how to maximize viewpoint freedom while preserving observed details and temporal consistency.

### Workstream D: Active Capture

Build systems that identify missing observations and recommend additional capture positions where new evidence would improve reconstruction.

### Workstream E: Interactive Engine

Develop the real-time viewer, independent camera, scene clock, playback controls, and renderer integration.

### Workstream F: Evaluation and Red Team

Independently challenge experimental results, reproduce measurements, detect geometric hallucinations, identify data leakage, and expose weaknesses.

All workstreams must use shared interfaces and documented scene representations.

Parallelize independent tasks, but serialize GPU-heavy experiments when necessary.

Do not launch multiple large experiments that exhaust the available RTX 4090.

## 5. Establish an ambitious research target

Our primary challenge is:

Maximize faithful free-camera movement around a recorded event while minimizing capture requirements and computational cost.

We want to expand the region in which the viewer can move without substantial reconstruction errors.

Treat this region as the **Reliable View Volume**.

Develop a quantitative definition using held-out viewpoints, perceptual errors, geometry where available, and calibrated uncertainty.

Explore whether new reconstruction architectures can increase reliable viewpoint coverage without requiring proportional increases in capture effort.

Do not presume this is always possible.

Separate improvements obtained from new observations, better reconstruction, and synthetic completion.

A larger visually plausible volume is not automatically a larger faithfully reconstructed volume.

## 6. Use hypothesis-driven experiments

For each substantial research experiment:

1. State the hypothesis.
2. Explain why it might outperform the baseline.
3. Define a measurable success criterion.
4. Estimate computational cost.
5. Implement the smallest valid experiment.
6. Run the experiment.
7. Compare with the baseline.
8. Attempt to falsify the result.
9. Record findings and limitations.
10. Decide whether to adopt, revise, or abandon the approach.

Prioritize experiments by expected information gain per unit of compute and engineering effort.

Do not run experiments simply because a method is fashionable.

Maintain a research log containing:

- Hypothesis.
- Dataset and exact split.
- Code revision.
- Configuration and random seed.
- Hardware and runtime.
- Measured results.
- Failure analysis.
- Follow-up decision.

## 7. Autonomous execution

Inspect the existing Braindance repository before changing its architecture.

Identify the current capabilities, bottlenecks, and experimental results.

Establish a reproducible baseline.

Then proceed autonomously through the highest-value work.

You are authorized to:

- Write and refactor project code.
- Create feature branches and Git worktrees.
- Run tests.
- Profile software.
- Install compatible development dependencies.
- Analyze permitted local datasets.
- Download authorized public datasets and model weights.
- Run bounded GPU experiments.
- Compare alternatives.
- Reject weak approaches.
- Build and integrate improved prototypes.

Do not delete valuable user data, publish private recordings, deploy public services, incur paid cloud charges, or make irreversible external changes without authorization.

Use bounded experiments and explicit compute budgets.

Do not wait for approval on routine reversible engineering decisions.

If you encounter uncertainty, investigate it using available evidence.

If you encounter a research dead end, document the failure and investigate the next promising approach.

Do not fabricate measurements or claim success without execution.

## 8. Maintain two complementary development tracks

### Track 1 — Reliable product development

Always preserve a functioning interactive Braindance viewer.

The product must support:

- Loading reconstructed scenes.
- Independent camera movement.
- Timeline controls.
- Static 3D environments.
- Time-indexed animated entities.
- Confidence visualization.

Experimental research must not repeatedly destabilize this baseline.

### Track 2 — Frontier research

Explore techniques that could substantially improve the experience:

- Dynamic reconstruction from sparse inputs.
- Improved geometry estimation.
- Better novel-view rendering.
- Temporally coherent view synthesis.
- Human and object motion recovery.
- Learned next-best-view selection.
- Hybrid explicit/neural rendering.

Research results enter the product only after passing defined evaluations.

## 9. Challenge assumptions

Periodically investigate whether our strategy is wrong.

Examples:

- Is Gaussian splatting the best representation for this task?
- Is the reconstruction bottleneck actually camera tracking?
- Could depth-assisted reprojection outperform a larger neural model?
- Would a hybrid static/dynamic representation provide better performance?
- Are we optimizing rendering fidelity while ignoring incorrect geometry?
- Are we attempting to solve a problem that requires more capture information?
- Are there simpler architectures that deliver a better user experience?
- Are the improvements real on held-out data?

If evidence contradicts our assumptions, recommend and implement a better technical direction within the project's constraints.

Do not defend previous decisions merely because code already exists.

## 10. Build progressively more difficult demonstrations

Establish a benchmark ladder:

**Level 1:** Static scene, free-camera movement.

**Level 2:** Static scene with synchronized animated objects.

**Level 3:** Real recording with one moving object.

**Level 4:** Real recording with one moving person.

**Level 5:** Multiple moving entities and occlusion.

**Level 6:** Sparse consumer footage with challenging novel viewpoints.

At each level, measure performance and fidelity.

Do not claim completion of a level solely because an animation renders.

Prove that reconstructed motion and appearance correspond to the source event wherever ground truth exists.

## 11. Reporting and engineering discipline

Maintain project files for:

- Research objectives.
- Experimental results.
- Current benchmark leader.
- Architecture decisions.
- Known limitations.
- Next experiments.
- User-facing demonstration instructions.

At each meaningful milestone, report:

1. What was implemented.
2. What was experimentally verified.
3. Whether results improved.
4. What failed.
5. The strongest remaining bottleneck.
6. The next highest-value action.

Keep claims proportional to the evidence.

A failed experiment that eliminates a weak technical approach is valuable, but it must not be reported as a successful product improvement.

## 12. Definition of success

The project succeeds when users can explore recorded events from independent viewpoints with clearly measured fidelity, interactive playback, and understandable limits.

The long-term objective is to increase the fidelity and navigable volume of these recordings while reducing capture effort.

The system should become more capable through reproducible research and continual evaluation, rather than merely accumulating features.

Start by inspecting the existing repository, benchmarking the current implementation, identifying the most limiting subsystem, and implementing the highest-value validated improvement.

Do not stop at a plan.

Produce working code, execute tests, evaluate results, and use the evidence to guide the next implementation.

**Be ambitious about the outcome, rigorous about the evidence, and willing to abandon the original technical approach when a better one is demonstrated.**


## What it is
A research build answering one brief ("Braindance"): turn **ordinary phone footage of a place** into
something you can **walk around in a desktop browser, beyond where the camera went** — and measure,
honestly, *how far off the filmed path the result stays true*. Three deliverables: a one-command
pipeline (video → scene bundle), a browser viewer that shows what was never filmed as "not filmed"
instead of inventing it, and a benchmark ("OffPath") plus a written report of what failed.
Owner decisions (2026-11-11): one phone, nothing filmed yet · desktop browser only · the owner is the
only tester · static places first (moving scenes = measurement-only lane).

## Current state (2026-11-15 17:50 — X31 STOPPED at its on-path line (the photo-pixel ceiling sheet cost 1.86 dB (default) and 2.04 dB (90,000 steps) on the filmed views against a line of 1.0; no bundle): the plane is right (a fifth estimate agrees) but the texture was blended with hard seams and the removal rule took the lamp cords; X32 (058defe: every vote under smooth weights, per-photo exposure solved jointly, removal only where the photo agrees with the texture; lines unchanged) is RUNNING; NEXT = LOOK at `runs/investigate/26-ceiling-pixels/texture2/side_by_side.png` and write it down BEFORE opening `tables2/`, then the on-path tables, `look2/`, `sheets2/`, and only then the fold numbers)
- **Asked** (owner): unchanged from the block below (11:55 the ceiling "cleaner and not smeared", "the smeared streaks and the thin needle spikes and the holes"; 15:55 "why cant we just extroplated the 3d object from one side"). Loop ticks since ("see progress and continue it").
- **X31** (`LOG.md` "X31 record 1", 058defe): the texture's own test reads "the photos agree on this plane" (vote spread lowest at +0.02 from the plane, range 5.9 % of the mean). On the path, 60 training photos, two-region fit: default 33.17 to 31.31 (-1.86 dB), 90,000 steps 34.92 to 32.88 (-2.04): STOP for both, by the rule. The loss is the ceiling region itself (36.6 to 27.6 dB; alone it explains -1.43 of the -1.86). LOOKED AT `look/onpath_frame_00901.jpg`, `look/onpath_frame_00501.jpg`: hard grey patches and arcs in the sheet, the pendant lamps without cords, the vent smeared. Cause in the tool (`scripts/ceil_build.py`): each cell kept only its 24 steepest photos (the set switches along arcs) with one round of exposure correction; "replaceable" meant "ceiling-labelled pixel", and labels made at 512 x 512 do not resolve cords.
- **X32** (`LOG.md` "## X32", 058defe; same lane): T1 every vote, its weight fading to zero at each photo's border and mask edge; T2 one log-gain per photo and channel solved jointly (Huber corner 0.10); T3 textured = three photos or more and spread 0.10 or less; R1 replaceable needs |photo - texture| of A or less (A 0.06, 0.12); eight settings; stop line 1.0 dB unchanged; the fold composite is scored whether or not the fold's own on-path line holds (said before data). New known answers KG (planted gains), KR (a planted cord).
- **Running** (workflows die with the session; queue jobs survive): X32 = task `wtl8l86s2`, run `wf_984db07c-fd3` (showcase builder, then fold reading, then reviewer; checkpoints `26-ceiling-pixels/HANDBACK3.md`, `fold2/HANDBACK_FOLD.md`, `review3/REVIEW3.md`; script: the session scratchpad's `x32_seamless.js`). X31's workflow `wd5otf246` is still in its fold stage and review (`fold/HANDBACK_FOLD.md`; `fold/RESULT.md` only if the fold's own stop does not fire; `review2/REVIEW2.md`): read them, an addendum only if they touch the table. Queue: X23's page leave4 B6 and the snap; then X19b's low jobs.
- **If the session died:** `gpuq.py status`; `26-ceiling-pixels/HANDBACK3.md` says what exists (`scripts/ceil_build2.py`, `known2/x32_known.json`, `texture2/texture.npz` + `side_by_side.png` + `seams.json`, `share2/`, `tables2/onpath_<model>.json`, `look2/onpath_<model>_<stem>.jpg`, the two `_ceil` model folders if not stopped, `sheets2/view_*.png`); continue by the X32 note's steps (the builders' instructions are in the script); keep the order of looking above; write "X32 record 1".
- **If X32 stops at the on-path line too:** the limit named in its note applies (one colour per cell cannot follow each photo's exposure). Then: a constrained fine-tune (the sheet's geometry frozen on the plane, its colours trained; needs an opt-in trainer flag) or a plane depth target through the trainer's `--depth-inv`; a new pre-data note first.
- **Follow-ups noted, not started:** (1) the exporter's "up" rule (`afterframe/export/upright.py`, U1 = mean camera up) is 1.59 degrees off the floor here: a floor-plane rule would level the walk. (2) Walls and floor with the same tools. (3) The two research briefs (`runs/investigate/25-priors/`); licences to verify first. (4) X23 record 2 scoring when its pages are done (`bash runs/investigate/13-viewer-parity/jobs/submit_rec2.sh score`, then `rec_score_add3.sh`); X19b's close (`submit_full_b.sh verdict`).
- **Outside the project, by my command:** one marker file `~/.cache/huggingface/hub/version.txt` (1 byte, 16:36) written when I imported an old library version in `third_party/envs/difix` without the project's cache variables; left in place, told to the owner.
- **Owner's links** unchanged, nothing new offered: `http://localhost:5391/?bundle=owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`, `_stock90k_clean`, `_stock_clean`. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` e6504fb · `rvv-train-len` 2d734df · `viewer-clip` 46b023f · `rvv-size-cap` a27162f. Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.

## Current state (2026-11-15 17:04 — the ceiling's plane is FOUND, and the bundle's "up" is 1.59 degrees off the room's vertical (that tilt had smeared every height census today); X30 ended at its own gate (two lines I set by guess failed while four estimates agree within 0.03); X31 (the same build, openly exploratory on the plane, 9adc4d1) is RUNNING: ceiling from photo pixels on the plane parallel to the floor at 2.892 above it; NEXT = read X31's texture-against-height test and LOOK at `runs/investigate/26-ceiling-pixels/texture/texture.png`, then its on-path table, then LOOK at `sheets/` BEFORE any fold score)
- **Asked** (owner): 11:55 the ceiling "cleaner and not smeared", most bothered by "the smeared streaks and the thin needle spikes and the holes"; 15:55 "i mean why cant we just extroplated the 3d object from one side i feel like there is enough info for to fill the blanks". Loop ticks since ("see progress and continue it").
- **What the room is** (seen for the first time in `26-ceiling-pixels/look/masks_sheet.jpg`): an open living room and kitchen, white ceiling with a ceiling fan, three pendant lamps, recessed lights, vents, a staircase.
- **Measured today, along the FLOOR'S NORMAL** (`LOG.md` "X30 record 1", e6c2638; `26-ceiling-pixels/lead/diag_gate.py`, `diag_axis.py`, `floor_plane.json`): floor = 696 floor-labelled sparse points within 0.03 (half-thickness 0.017, no bend over 12 x 9 units); its normal is **1.59 degrees from the bundle's `up`** (= mean camera up); cameras 1.82 above the floor; **ceiling = 2.892 above the floor**, parallel to it (177 ceiling-labelled points within 0.03, slope 0.19 degrees); room height 2.89 units. The default model's filmed-view ceiling is a layer centred at 2.95 (38 % of the upper training weight within 0.05); the 90,000-step stock model has NO ceiling layer (flat from 2.5 to 3.2, 7 % beyond 3.3). **Withdrawn:** X26's "floor" (it was 0.63 above the floor), X29 step 0's "slab 0.3 thick" (mostly the tilted axis), "no re-arrangement keeps the filmed views" (X29's planes were 1.59 degrees off the ceiling; its stop stands for the plane tested; review OK).
- **X30** (`LOG.md` "## X30", "addendum 1", "record 1", "record 2"): segmenter `openmmlab/upernet-convnext-base` @ 13a9c410 (card `license: mit`) in `third_party/envs/seg`; 1,200 masks in `26-ceiling-pixels/masks/showcase/` (LOOKED AT: good). Gate: A 182 points against a line of 200; B flat (wrong axis, narrow baselines); corrected B2 peaks at 2.866 with a contrast of 0.012 to 0.015 against a line of 0.02: **not confirmed, X30 ends at its gate.** Its phase-1 workflow (task `wu5s0lu63`) may still be finishing (per-piece share, review): read `26-ceiling-pixels/HANDBACK.md`, `review/REVIEW.md`; commit `docs/PINS_SEG.md` when it exists and reads right.
- **X31** (`LOG.md` "## X31", 9adc4d1): X30's build (cells 0.03, median of photo pixels, removal by replaceable share tau or above the plane, a sheet of flat pieces, settings by the lowest tau within 0.2 dB, two-region colour fit) on the plane by procedure P; readings: texture spread against height (minimum more than 0.03 from the plane = STOP), on-path stop at 1.0 dB, the look first, fold guard (`runs/rvv/ceil1`), offer rule. Bundles to come: `owner_room4_all3_ceil`, `owner_room4_all3_stock90k_ceil` (beside the others; label "ceiling: photo pixels on an assumed plane").
- **Running** (workflows die with the session; queue jobs survive): X31 = task `wd5otf246`, run `wf_c05121de-b5b` (showcase builder → fold builder → reviewer; checkpoints `26-ceiling-pixels/HANDBACK2.md`, `fold/HANDBACK_FOLD.md`, `review2/REVIEW2.md`; its script: the session scratchpad's `x30_phase2.js`). Queue: X23's leave4 pages B2..B6 and the snap; then X19b's low jobs.
- **If the session died:** `gpuq.py status`; `26-ceiling-pixels/HANDBACK2.md` says what exists (`scripts/ceil_build.py`, `texture/texture.npz` + `texture.png` + `spread_vs_height.json`, `tables/onpath_<model>.json`, `known/phase2_known.json`, the two `_ceil` model folders with `ceil_stats.json`, `sheets/view_*.png`, `look/onpath_*.jpg`); continue by the X31 note's steps; LOOK before any fold score; write "X31 record 1".
- **Follow-ups noted, not started:** (1) the exporter's "up" rule (`afterframe/export/upright.py`, rule U1 = mean camera up) is 1.59 degrees off here: a floor-plane rule from floor-labelled points would level the walk (over the 9-unit room the eye drifts 0.26 units against the floor). (2) Walls and floor with the same tools. (3) The two research briefs (`runs/investigate/25-priors/`): normal priors in training; TRELLIS v1 / G4Splat for completion; licences to verify first. (4) X23 record 2 scoring when its pages are done; X19b's close.
- **Owner's links** unchanged, nothing new offered yet: `http://localhost:5391/?bundle=owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`, `_stock90k_clean`, `_stock_clean`. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` e6504fb · `rvv-train-len` 2d734df · `viewer-clip` 46b023f · `rvv-size-cap` a27162f. Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.

## Current state (2026-11-15 16:43 — X29 STOPPED by its own rule (moving the model's ceiling pieces onto a plane costs 8.9 dB on the filmed views: no bundle); X28 CLOSED (not offered); X30 DESIGNED (58d5ae5): build the ceiling again from the photos' own pixels on a plane the photos choose; its PHASE 1 (masks + two plane estimates, a gate, no model changed) is RUNNING; NEXT = when phase 1 hands back, LOOK at `runs/investigate/26-ceiling-pixels/look/masks_sheet.jpg`, read the gate case, then launch phase 2 by the note)
- **Asked** (owner): 11:55 the ceiling "cleaner and not smeared", most bothered by "the smeared streaks and the thin needle spikes and the holes"; 15:55, verbatim: "i mean why cant we just extroplated the 3d object from one side i feel like there is enough info for to fill the blanks" (answered: shape rules → learned surface direction → generated fill, each labelled; memory note updated). Loop ticks otherwise.
- **X28 CLOSED** (`LOG.md` "X28 record 1" 41026a8, "record 2" 953a4c4): limit 2 % / 1 % against the same code at 5 %, fold leave4, colour-fitted, one seed: off the path -0.901 / -1.629 dB, on -0.199 / -0.480; holes at three of the owner's four views; review OK. `owner_room4_all3_cap1` on disk, NOT offered; branch `rvv-size-cap` a27162f not merged.
- **X29 STOPPED** (`LOG.md` "X29 record 1", 58d5ae5; lane `runs/investigate/24-ceiling/`): flattening at +1.10 costs -8.91 dB whole picture / -15.84 dB upper region at 60 training photos (default), -9.41 / -16.61 (90,000 steps); the stop line was 1.0 dB: no export, no look, no fold. Why (measured): even with ONE filming camera, where every moved piece keeps its outline exactly, the picture changes to 21 to 28 dB (the semi-transparent pieces' order changes); ceiling pieces are filmed at about 19 degrees of elevation from 3.5 units away. The model's ceiling is a blend of camera-facing sheets 0.3 units thick (+1.05 to +1.35), not surface elements. **I do not know the ceiling's height** (+1.12 in the earlier block was the densest layer again; the solve's features stop at about +1.35). X29's workflow (task `wsxezwtw0`) may still be finishing its hand-back and review (`24-ceiling/review/REVIEW.md`): read it; an addendum only if it finds a defect touching the table. If it queued a fold job (`x29_fold*`), cancel it while pending: the experiment is over.
- **X30** (`LOG.md` "## X30", 58d5ae5; lane `runs/investigate/26-ceiling-pixels/`): segmenter `openmmlab/upernet-convnext-base` @ 13a9c410 (card `license: mit`, safetensors only) in its own env `third_party/envs/seg` (`docs/PINS_SEG.md`, to be committed by the lead once written) marks ceiling pixels in training photos; plane estimate A = sparse points seen on ceiling pixels, B = ceiling-mask overlap through horizontal planes +0.90 to +1.60; **gate fixed in the note** (A: 200 points and half-thickness 0.03; B: peak 0.02 above the curve at ±0.10; agree within 0.05; else STOP "the photos do not pin the ceiling"). Phase 2 (after the gate and MY look at the mask overlays): texture cells 0.03 by median of photo pixels, remove pieces by weight share tau, a sheet of flat pieces, settings chosen on 60 training photos, stop at -1.0 dB colour-fitted on the path, bundles `owner_room4_all3_ceil` / `_stock90k_ceil` beside the others, the look first, fold guard in `runs/rvv/ceil1`.
- **Running** (workflows die with the session; queue jobs survive): X30 phase 1 = task `wu5s0lu63`, run `wf_21615362-bb8` (builder then reviewer; checkpoint `26-ceiling-pixels/HANDBACK.md`). Queue: X23's pages all3 B4..B6, leave4 B2..B6, the snap; then X19b's low jobs.
- **If the session died:** `gpuq.py status`; `26-ceiling-pixels/HANDBACK.md` says what exists (`masks/showcase/*.png` + `index.json`, `plane/plane_a.json`, `plane/plane_b.json` + `.png`, `share/share_<model>.npz`, `look/`); finish phase 1 by the note's step list (the workflow script is in the session's `workflows/scripts/x30-phase1-*.js`), LOOK at the overlays, apply the gate to the letter, write "X30 record 1", then build phase 2 from the note.
- **Research briefs on disk** (web research by sub-agents; every licence line is the fetch tool's summary: VERIFY on the primary page before any download): `runs/investigate/25-priors/normals/BRIEF.md` (permissive single-photo normal models: Lotus-D v1-1, Marigold normals, MoGe-2; DN-Splatter is Apache-2.0 on gsplat; gsplat 1.5.3 has `render_mode="RGB+ED"` + `depth_to_normal`, no normal loss; published support on another trajectory +0.35 to +0.93 dB) and `runs/investigate/25-priors/completion/BRIEF.md` (object level: TRELLIS v1 MIT, 16 GB, no pose or scale; scene level: G4Splat Apache-2.0 with plane-guided inpainting, tested at 5 to 9 views; SAM 3D needs 32 GB). The trainer already has `--depth-inv ALIGNED.npz` (absolute inverse-depth loss on pixels with a value) and `--init-ckpt`: a plane depth target needs no trainer change.
- **X23 record 2:** unchanged (pages queued; `jobs/rec_score_add3.sh` after the record's own `score`). **Owner's links** unchanged, nothing new offered: `http://localhost:5391/?bundle=owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`, `_stock90k_clean`, `_stock_clean`. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` e6504fb · `rvv-train-len` 2d734df · `viewer-clip` 46b023f · `rvv-size-cap` a27162f. Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.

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
- **Building code from a cloned GitHub repo: allowed since 2026-11-11 22:08 by a rule the OWNER added**
  (they ran the `jq` line themselves; `jq '.autoMode.allow | length' ~/.claude/settings.json` = 2). Before
  that the classifier refused it (`uv pip install --no-build-isolation -e third_party/gsplat`), and
  Claude's own edit of `~/.claude/settings.json` was refused too: never retry that edit. The rule's limit,
  in the owner's words: clones of public research repositories under `third_party/` at recorded commits,
  build / install into the project `.venv` or a project-local env, run locally on the GPU. NOT covered:
  sudo or system packages, writes outside this project (so caches go to `third_party/cache/`), sending
  local files or credentials to outside services. Each candidate gets its OWN environment under
  `third_party/envs/` (never installed into `.venv`: gsplat `main` there would break the 1.5.3 pin), a
  `docs/PINS_<NAME>.md`, a licence quote before any weight download, and a known answer before any score.
  A refusal that still comes is not retried in another form. A candidate not yet built stays logged
  "unsupported here", with the reason.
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
- **Call Python as `/home/star/Projects/Afterframe/.venv/bin/python` from every worktree** (added 2026-11-14). A worktree's own `.venv` link spelling makes
  gsplat rebuild its kernels at each switch (about 87 s; four rebuilds cost the 13 November run several minutes before this was found).
- **Seed noise on the owner's room is 0.13 to 0.29 dB** (added 2026-11-14): never read a one-seed difference under about 0.5 dB as an effect. The exposure
  pilot read +0.81 dB on seed 0 and +0.08 dB on seeds 1 and 2. Three seeds per arm before any "better".
- **Scoring a new arm set on a fold that was scored before:** copy `refdepth/`, `masks/` and `geometry/<fold>/` (with their `.ok_` files) from `runs/rvv/rec2`
  into the new root; the frozen `tools/rvv_baseline.sh` skips them by signature and only the score stage runs (`.pq/pq-20261113-rvv/bin/submit_cand2.sh`, part `seed`).
- **Queue limits:** `--priority high` jobs are killed at 900 s; `--small` jobs are killed above 3000 MiB; `gpuq.py` has `status`, no `list`; `cancel` only on pending jobs.
- **The Read tool on a file under a pinned worktree (`.pq/wt/*`) injects that worktree's whole CLAUDE.md:** use Bash or `git -C` there.
- **Viewer screenshots:** the chrome-devtools MCP cannot launch here (no Chrome stable). Use node + playwright-core: `.pq/pq-20261113-rvv/steps/viewer_check/shot.mjs`.
- **Time stamps in log entries:** take them from `date` inside the same command (added 2026-11-14: three typed stamps ran ahead of the clock in one evening).
- **A reference depth is not ground truth** (added 2026-11-14): the all-photo build's depth is 1.5 % off the sparse points and leans a little toward the single-photo maps it was trained with; score a new depth also on the SAME pixels as its rival and against the sparse points (`runs/investigate/8-mvs/verify/s3_sparse/sparse_check.py`).
- **Merging depth from many photos** (added 2026-11-15): never take "the nearest supported points" of a merged cloud: it reads the near tail (stereo 1.6 % too near, single-photo 13 %). Take a median over photos, one vote per photo (`runs/investigate/11-stereo-reproj/scripts/stereo_lib.py`, `MedianSurface`). Neighbouring video frames agree with each other, errors included: "5 photos agree" is not confirmation.
- **A known answer must test the tool, not the method** (added 2026-11-15): write each check so that only a tool error can fail it (a photo through its OWN depth returns the photo), and keep method-quality readings beside it without a pass mark of your own.
- **Never pair a fold scene with the full-size photo folder** (added 2026-11-15, X19): `prepared_full` went through its own undistortion canvas, so its camera is 0.157 % shorter in focal length and 0.5 px off in centre against twice the benchmark camera. The trainer silently doubles the fold's camera. Use a photo set built at exactly twice the benchmark camera (`prepared_full2x`, X19b); the showcase builds (scene = `prepared_full` with its own cameras) are fine.
- **30,000 steps undertrain a full-size build of 1,000+ photos** (added 2026-11-15, X24): +1.56 dB at 90,000 steps on photos never trained on, and 2 of the 4 thirty-thousand-step models looked at (X24's two, not the showcase bundles) have a stretch of 22 to 36 filmed frames, trained ones included, where a cloud of small stray pieces close to the camera path blanks the view (X25). A mean over views hides it: read the per-view minimum against the photo at every filmed frame, and look at the worst view (`runs/investigate/17-blank-census/`). The gain was measured ON the filmed path; in the viewer the 90,000-step bundle looks no better off it.
- **A photo-free check of a render needs a reference at the SAME camera** (added 2026-11-15, X25): this clip's consecutive filmed frames differ by 18 to 21 dB even in a sound model, so a neighbouring frame cannot tell a blank view from fast motion. Compare three independently trained models at one camera (two agree, the third is off), use the photo wherever one exists, and validate the rule on models that have photo truth first.
- **Reading a WebGL canvas while a library reads back asynchronously** (added 2026-11-15, X23): three.js keeps a PIXEL_PACK buffer bound while it awaits a GPU fence (Spark's sort uses it); a `gl.readPixels` into an array in that window fails with error 1282 and returns ZEROS, so a black screenshot or an absurd frame rate (16,129 fps) is a failed read, not a black render. Unbind the pack buffer before reading, check `gl.getError()`, and wait for the library's own "sort settled" state, not a fixed delay (`runs/investigate/13-viewer-parity/scripts/parity_shots2.mjs`).
- **Give a capture or scoring tool a known answer at the SIZE of the real data** (added 2026-11-15, X23): the black read was 0 of 32 on the tiny fixtures and 19 to 86 per page on the real bundles; timing-dependent defects hide on small scenes.
- **Score the photo itself through a scoring route before trusting the route** (added 2026-11-15, X19): the full-size photo reduced 2 x 2 reads only 35 dB against the benchmark-size photo, so the evaluator's `x2` arm form caps on-path scores and halves on-path differences. For full-size models use `runs/investigate/12-recipe-fullsize/fullres/` (full-resolution on-path score, reviewed).

- **The scorer and the browser do not draw the same pieces** (added 2026-11-15, X26 follow-up): the viewer's library drops every piece centred more than 40 % outside the view and cuts pieces at a 512-pixel radius; gsplat draws all of them. At views far off the path the two pictures differ by more than 10 dB. Before reading an off-path score as "what the walk looks like", check how much of the picture such pieces carry (`runs/investigate/19-clean-export/smear/fold_bigpieces.py`, cameras only).
- **Check what a census actually measured before using its verdict** (added 2026-11-15, X29): X26's "ceiling" was the best plane among well-supported pieces or sparse points above the cameras, 0.3 units up; the ceiling is 1.2 up, where few pieces are well supported and few points exist. A rule that picks "the densest layer" finds the best-filmed layer, not the one you named. Print the found plane's height against known landmarks (floor, cameras, the pieces that carry a ceiling view).
- **A size limit that only shrinks pieces opens holes** (added 2026-11-15, X28): the trainer adds pieces only where gradients are high and only until step 15,000; on plain surfaces the big pieces shrank and nothing replaced them (piece count +3 %, summed disc area -38 %). A limit must SPLIT an oversized piece to keep the cover.
- **The bundle's `up` is NOT the room's vertical** (added 2026-11-15, X30): `scene.json`'s up is the mean camera up; on the owner's room it is 1.59 degrees off the floor's normal, which over this room is 0.26 units of height: every height histogram along it smears a flat ceiling into a "slab" and hides the sparse points' ceiling spike. Fit the floor from floor-labelled sparse points (`runs/investigate/26-ceiling-pixels/lead/diag_gate.py`) and measure heights along ITS normal. `prepared_full/sparse/0` has no observation lists (use `prepared/sfm/sparse/0`, same points and poses) and FOUR pinhole cameras, one per clip (focal 1666 and 875 px).
- **Blending photo pixels onto a surface: never keep "the K best" photos per cell** (added 2026-11-15, X31): the set of photos switches along arcs round the camera path and every switch is a visible step in brightness (the phone's exposure differs from photo to photo). Use every photo with a weight that fades to zero at the edge of what it saw, and solve the per-photo exposure for all photos together. Open the top-down texture the moment it exists and write down what it shows: X31's showed the patches fifteen minutes before the on-path table did.
- **A label map made at 512 x 512 does not resolve thin things** (added 2026-11-15, X31): lamp cords were labelled ceiling, so a rule keyed on "ceiling-labelled pixel" removed the cords' pieces. Key a removal on the pixel AGREEING with what will replace it, not on the label alone.
- **A pre-registered line needs a measured scale** (added 2026-11-15, X30): two gates failed on lines set by guess (200 points, a contrast of 0.02) while the estimate itself was right within 0.03. Before fixing a line for a new instrument, run the instrument on a planted answer of the real size and read what contrast a correct answer gives.
- **Moving a trained model's pieces changes the filmed views even when each outline is kept** (added 2026-11-15, X29; narrowed after X30): at one camera the picture moved to 21 to 28 dB from itself (order along the ray, and the moved pieces alone already differ by 8.5 to 15 dB). X29's -9 dB was measured on planes 1.59 degrees off the ceiling, so the cost of a slide onto the true plane is not known.
- **A known answer about a real model must not assume the model is tidy** (added 2026-11-15, X29): "at +10 nothing moves" failed because two pieces sit above +10 (one at +35). State such checks relative to the data ("above every piece").
- **Measure what a view is made of UNDER THE BROWSER'S RULE** (added 2026-11-15, X28 step 0): in the scoring renderer ten pieces carried half of the owner's far views and "all but the 100 heaviest" was a clear room; the browser never draws those pieces (centre rule), so two render-time rules built against them changed nothing the owner sees. Apply the centre rule first (`runs/investigate/22-top-pieces/top_pieces_proxy.py`), then count.
- **A null for a "which pieces" claim must match the WEIGHT the pieces carry, not their number** (added 2026-11-15, X27): a count-matched random drop removed 33 % of the picture's weight where the tested rule removed 7.7 %, and 3.7 % where it removed 73.7 %.
- **`echo $! > pidfile` after `cd X && setsid nohup server &` records the wrapper shell, not the server** (added 2026-11-15): the stop script then refuses. Find the listener with `ss -ltnp`, check its arguments, write ITS pid into the pidfile, stop through the script.
- **A piece never drawn in a training photo is invisible off the path too** (added 2026-11-15, X26): dropping 45 % of the pieces changed 0.1 to 0.2 % of the pixels at the owner's views. The smear there is the room's own large pieces seen huge on the screen; measure what a view is made of (`smear/what_is_smear.py`) before designing a filter for it.

## Go deeper
- `docs/PLAN.md` — the approved plan: metric, evidence rules, stages, gates, the user test.
- `docs/research/OFFPATH_CAUSES.md` · `PROGRAM.md` · `BASELINE.md` · `LOG.md` — the off-path program: causes, benchmark and commands, tables, every experiment.
- `docs/RVV_PREREG.md` — the frozen definition of the Reliable View Volume and its comparison rule.
- `docs/PINS.md` — environment rebuild, versions, dataset checksums, third-party commits.
- `docs/requirements.lock.txt` — exact package list.
- Wiki: `~/Documents/OBI/Hermes/WIKI/projects/afterframe.md`.

## Resume protocol
1. Read this card, then `bash ~/.claude/skills/afterframe-status/status.sh` (skill `afterframe-status`: git, worktrees,
   the seals, running executors and their caps, free slots, waiting briefs, load, GPU, units — one read-only output).
2. Run the environment check above (expect `OK`).
3. Take item 1 under "Next". Stages and gates are in `docs/PLAN.md`; a blocked lane is recorded and
   skipped, it never stops the others.
4. The run's four helper skills (in `~/.claude/skills/`, each read-only except `record`): `afterframe-status` ·
   `afterframe-record` (one command per hand-back; refuses DONE without pasted verification or with pictures nobody
   looked at) · `afterframe-brief` (lint + dispatch text) · `afterframe-merge` (pre-merge check + the protocol).
5. At the end: new `## Current state (date — …)` block above the old one, one-line **Last updated**.
