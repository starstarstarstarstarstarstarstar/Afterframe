# Afterframe — session card

**Last updated:** 2026-11-16 14:46 — X36 second build: wall 0 cleaner and cheaper, exported in two colourings (`owner_room4_all3_ceil4_wall0_b2`, `..._b2c3`) and sent to the owner; wall 1 stopped again (the filmed path runs along it); next = fold reading of wall 0 and a review.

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

## Current state (2026-11-16 14:46 — X36 SECOND BUILD DONE, LOOKED AT, RECORDED (`LOG.md` "X36 record 3", 79c0d62): wall 0 is cleaner and cheaper and is EXPORTED IN TWO COLOURINGS beside the others, both sent to the owner as a pilot with their cost (not called better); wall 1 is STOPPED AGAIN (2.7 dB) and gets no third build in this form; nothing is running; NEXT = the fold reading of wall 0's second build on held-out photos (lines 0.3 / 0.5) and an independent review, unless the owner answers first)
- **Asked** (owner, 15 Nov 21:52, unchanged): walls like the ceiling; continue. Default bundle unchanged. The owner has not answered either wall pilot yet.
- **Wall 0, second build** (`28-walls/b2/`, base `all3_ceil4/model`, 60 training photos): sheet 15,183 cells (first build 19,068; cabinets, furniture and dark objects are left as the model has them). Static 1.067, C0 0.914, C1 0.801, C3 0.688 dB, none stopped (arm for arm 0.24 to 0.32 less than the first build). Wild cells 2.5 % before the repair, 0 after (first build 9.8 %). The violet tint at C is gone. My independent check passes (`28-walls/lead/open/check_composite.py`).
- **Two bundles, same geometry** (1,023,894 pieces): `owner_room4_all3_ceil4_wall0_b2` = C0, the rule's candidate (one colour per cell): 0.91 dB, 1.78 with the ceiling against the default; at A the wall is a pale cream with a green cast. `owner_room4_all3_ceil4_wall0_b2c3` = C3 (colour varies with direction), NOT the candidate: 0.69 dB, 1.56 with the ceiling; at A the wall is grey like the room, with a lighter patch near its top right. Written beside the candidate by `ceil_tune5.py write --lead-alternative RULING` (`28-walls/known/lead_ruling_b2_wall0_alt_C3.json`; job `b2/jobs/b2_write_alt.sh`). Browser sheets: `28-walls/sheets_all3_ceil4_wall0_b2c3/pair_A_C0_C3.jpg`, `sheet_A_C.jpg` (sent), `sheet_B_D.jpg`; `sheets_all3_ceil4_wall0_b2/` (default | first build | second build).
- **Look rule:** A better, C and D unchanged: NOT passed with one wall. Both are pilots.
- **Wall 1, second build:** static 3.193, C0 2.937, C1 2.863, C3 2.691, all stopped (first build 4.8 to 5.0). The bays are no longer closed (frame 681: 19.3 -> 3.0 dB) but the cost is broad (41 of 60 photos over 1 dB) and equal for C0 and C3 on the worst photos. The filmed path runs along this wall: its cameras stand a median of 1.01 from the plane (wall 0: 3.30, none under 1.23), 14 of 60 within 0.5, 3 behind it; cost 3.3 to 3.6 dB within 1.0 against 1.6 beyond 2.0. Not measured: which part (sheet, backing, hole rule) draws the dark column at 441 to 481 and the white slab over the door at 741 (`b2/look/w1/worst/stack5.jpg`).
- **If a wall is tried again:** count the cameras' distances to its plane first (the command is in record 3's wall 1 item: cameras from a bundle's `scene.json`, plane from `28-walls/planes.json`); an ablation of the static composite on wall 1 (no hole rule; no backing over hole cells; sheet only) would say which rule costs what, and needs a small script on `ceil_tune5.py`'s `compose4`.
- **Fold reading, how:** as X34 record 3 did for the ceiling (the fold's ceiling composite as base, the wall route on the fold's training photos only, then the frozen scoring route); not set up for walls yet.
- **Open:** the plane on the television stretch (the model's surface stands 0.17 in front of it there); end walls and the bays' own walls (no plane source: X37 parked); stock walls on the owner's word; the exporter's "up" rule; the hourly loop `ded50f42`.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3` (grey wall) · `...=owner_room4_all3_ceil4_wall0_b2` (cream wall, the rule's pick) · `...=owner_room4_all3_ceil4_wall0` (first build) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.

## Current state (2026-11-16 14:08 — X36 FIRST BUILD DONE AND LOOKED AT: wall 0 has a candidate (C3, 0.93 dB against its base, 1.80 dB with the ceiling; flat right wall at view A; a violet tint at C; 9.8 % wild cells) and is EXPORTED as a pilot (`owner_room4_all3_ceil4_wall0`, sent to the owner with cost and flaws, not called better); wall 1 is STOPPED (4.8 dB: its sheet and backing closed the stairwell and the desk nook); SECOND BUILD of both walls under `LOG.md` "X36 addendum 4" is RUNNING (workflow task `w3w4b8clm`, run `wf_588e45d0-e72`, stages Rules then Build2, tree `28-walls/b2/`); NEXT = when it returns: check its known answers, LOOK at `b2/look/w0`, `w1`, `final` (A first; frame 681's row for wall 1), run my own check that no sheet or backing piece lies over an open or fronted cell, then export `owner_room4_all3_ceil4_walls2`, browser shots, the offer with its cost, the fold reading (0.3 / 0.5), a review)
- **Asked** (owner, 15 Nov 21:52, unchanged): walls like the ceiling; continue. Default bundle unchanged.
- **First build** (`LOG.md` "X36 record 1", "record 2"; commits 14cae91, 82d60fb). Wall 0: static 1.102, C0 1.234, C1 1.085 stopped; C3 0.928 the candidate; wall region 35.15 -> 29.06 dB; worst photo 5.6 dB (frame 1461). Looks: A the smeared right wall becomes flat and plain; C a violet tint under the kitchen cabinets; B, D unchanged; on the filmed path the wall is mottled and the clock's numerals thinner (`look/w0/worst/stack6.jpg`). Browser sheets `28-walls/sheets_all3_ceil4_wall0/sheet_A_C.jpg`, `sheet_B_D.jpg` agree with the previews.
- **Why wall 1 failed** (`28-walls/lead/open/through.py`, `map_w1.png`): 23 % of its footprint (7,803 cells) is OPEN: over half the rays crossing the plane there end more than 0.15 behind it (the stairwell above the banister, the desk nook: the floor plan's two bays). The sheet, the backing and the hole rule (17,332 pieces) closed them: frame 681 lost 19 dB. Wall 0 has no open cell, but 13.4 % of its sheet cells are FRONTED (over half the rays end more than 0.30 in front: cabinets, furniture) and 1,587 are DARK things that passed as plain wall (74 % of its wild cells).
- **Addendum 4, the second build's rules:** open (grown two cells), fronted and unknown cells leave the footprint (no sheet, no backing, no removal); dark cells (texture luminance under 0.25) become hole cells; wild trained cells are repaired after training (both readings in the table); everything else as before. Lines sit in measured valleys. Predictions are in the addendum.
- **Correction:** wall 0's sparse points lie on the KITCHEN stretch (clock, rack, blind: x -7 to -1), not the television stretch as the 13:40 block said; the bare television stretch is where the plane is an extrapolation. The room's walls are white; the grey and cream in the textures are exposure.
- **If the session died:** `gpuq.py status`; `28-walls/HANDBACK_rules.md`, `HANDBACK_build2.md`, `b2/known/*.json` (each has "pass"); resume the workflow with its script path and run id (earlier copies of the script: `.before_addendum1` to `4`; finished stages replay). Export: `bash 28-walls/jobs/export_walls.sh <model dir> <name>` through the queue, after writing `28-walls/known/lead_looked_<name>.json`; shots: `jobs/shots_walls.sh <name>`.
- **Open:** the plane on the television stretch (extrapolated); end walls and the bays' own walls (no plane source: X37 parked, `docs/research/X37_NOTE.md`); stock walls on the owner's word; the exporter's "up" rule; the hourly loop `ded50f42`.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0` (pilot, first wall) · `...=owner_room4_all3_ceil4` · `...=owner_room4_all3_stock_ceil4`.

## Current state (2026-11-16 13:40 — X36 TWO-WALL PILOT RESUMED: the builder had STOPPED at 22:54 on 15 Nov at a tripwire on wall 0 and nothing ran until 13:33 on 16 Nov; looked at, ruled to continue (`LOG.md` "X36 addendum 3", 06aba85); wall 0's sheet training is RUNNING (queue job `x36_w0_tune`) and the builder is resumed as workflow task `wsiqx86ha` (same run `wf_588e45d0-e72`); X37 (wall stretches from rendered depth) is PARKED after two failed runs (record 1, e58c5eb); NEXT = when the builder returns, LOOK per wall before any export: face-on panels (first the "distance in front of the plane" panel), previews at the four views (A first), wild cells, islands; above all whether flat things ON a wall (the kitchen clock, the canvases, the world map) survive the hole rule)
- **Asked** (owner, 15 Nov 21:52, unchanged): walls like the ceiling; continue. Default bundle unchanged. Nothing new to walk yet.
- **Where the build stands** (`28-walls/HANDBACK_walls.md`): the wall route is built and every known answer passes (the ceiling sent through it reproduces X34's textures array for array, 62,326 sheet cells, 40,889 trained). Wall 0: 34,869 footprint cells, 19,068 sheet cells (55 %), 12,693 trained, 15,801 hole cells, 18,496 pieces removed (share rule 5,662, behind-the-plane rule 13,191, hole rule 3,929). Wall 1: texture only (15,254 sheet cells of 34,280).
- **The tripwire and the ruling** (`28-walls/lead/far_removed.py`): 120 of the share rule's 5,662 removals on wall 0 (2.12 %, line 1 % by count) lie more than 0.5 behind the plane. They are the wall's own large deep pieces: 107 stand 0.5 to 1.0 behind, together 0.63 % of the share rule's removed weight and 0.04 % of the model's; nothing was filmed behind wall 0. Ruling file `known/lead_ruling_addendum1_wall0.json` (the gate json stays false); `jobs/wall_tune.sh` accepts it; wall 1's tripwire is by WEIGHT (2 %), fixed before its number (`jobs/wall_prep.sh`; both originals kept as `*.before_addendum3`).
- **Textures looked at** (`wall0/texture2/texture.png`, `wall0/texture4/mask.png`, `wall1/texture2/texture.png`): wall 0 is two stretches with a gap: the television half (grey) and the kitchen half (cream; the clock's dots and hands are sharp; two windows); the wire rack and the plant in front of the wall come out smeared and are hole cells, as are the clock's dots and the window frames. The two halves differ in colour (seen, not explained). Wall 1: a wide plain stretch with a door and an opening; the staircase side is speckled (few votes), dark streaks at the other end.
- **Along the wall** (`28-walls/lead/along_wall.py`, `along_wall.json`): wall 0's sparse points lie almost all on the television half (216 to 561 per unit of length at x -7 to -1; 3 to 29 on the kitchen half), so the plane on the kitchen half is an extrapolation: wall pieces there sit 0.04 to 0.11 behind it, the rendered depth 0.04 to 0.19 in front. The sharp clock says the plane is within about 0.05 there. THE RISK TO LOOK FOR: over hole cells the hole rule removes pieces more than 0.10 behind the plane (more than 0.03 if large); things flat on the wall could go with them and leave a plain backing.
- **X37 parked** (`docs/research/X37_NOTE.md` record 1): both runs stopped at their known answers. What holds: rendered depth at wall pixels draws every wall of the room; a line finder returns the long walls; sequential RANSAC with a removal band is the wrong tool for short walls; NO source places a wall to 0.03 units (0.05 at best). A new plane source needs a new note.
- **Prepared, not run:** `28-walls/jobs/export_walls.sh MODEL_DIR NAME` (refuses without `known/lead_looked_<NAME>.json`, which I write only after the look; output `runs/make/owner_room4/<NAME>`, link `viewer/public/owner_room4_<NAME>`), `jobs/shots_walls.sh NAME` (default | `_ceil4` | the wall bundle at the four views). Then: the offer with its cost, the fold reading (lines 0.3 and 0.5), a review.
- **If the session died:** `gpuq.py status`; `28-walls/HANDBACK_walls.md`; `wall0/tune/`, `wall0/tables/onpath.json`, `models/w<k>/model`, `look/w<k>/`; resume the workflow with its script path and run id (the wall stage's brief carries item 9 = addendum 3; earlier copies `.before_addendum1`, `2`, `3`; finished stages replay).
- **Owner's links:** unchanged (`http://localhost:5391/?bundle=owner_room4_all3_ceil4`, `..._stock_ceil4`).

## Current state (2026-11-15 22:42 — X36 TWO-WALL PILOT IS BUILDING (workflow task `w1xwlc50l`, run `wf_588e45d0-e72`, the walls stage: route known answers, then wall 0 and wall 1 on `all3_ceil4/model`, stage 1, NO export); masks and their review are read and LOOKED AT; addendum 2 (2e5af09, applied ee81503) moved wall 1's plane 0.04 back and bounded rule A2; X37 (every wall stretch from the model's rendered depth, note `docs/research/X37_NOTE.md`) failed two known answers on its first run and is in its SECOND run under its addendum 1 (1c0f3e2; background agent, CPU only); NEXT = when the walls stage returns: per wall the face-on panels (new panel: how far in front of the plane the replaced matter stood), the wild cells, the previews at the four views A first, the count of share-rule removals more than 0.5 behind, wall 1's cost on frames 401 to 461; only then an export)
- **Asked** (owner, 21:52, unchanged): walls like the ceiling; continue. Default bundle unchanged. Nothing new to walk yet.
- **Which walls** (`28-walls/masks/look/spread16.jpg`, looked at): wall 0 = the long wall behind the television running on into the kitchen (cabinets, a window, the clock): the smeared right wall at the owner's view A (0.197 of that picture); wall 1 = the wall with the two dark canvases, the world map, a door and the staircase: the left wall at D (0.114). The two hold about half of the wall weight at A and four tenths at D (`order.json`). The masks sit on painted wall; labels keep furniture out. 54.8 % of wall-labelled pixels go to the two walls; 44 % belong to walls not found yet.
- **Review 1** (`28-walls/review1/REVIEW1.md`): planes, groups, masks all reproduced by the reviewer's own code; NOT OK on rule A2 only (its geometric test puts frames 401 to 470 on the far side of wall 1's face, inside the plane's thickness). Ruling (addendum 2): accepted as written; wall 1's masks carry no pixel on frames 401 to 470 (set by me, `masks/w1/index.json` key `lead_addendum2`); the builder asserts it and prints wall 1's cost on frames 401, 421, 441, 461 apart (over 1.0 dB: wall 1 has no candidate). Wall 1's D 1.5034 -> 1.5434 on three readings (`planes.json`; earlier files `planes_addendum1.json`, `planes_raw.json`; first masks `masks_d1503/`). The reviewer's absolute 0.10 depth limit was not taken (reason in the addendum).
- **The floor plan** (`28-walls/lead/topdown/topdown_wall_depth.png`): the model's rendered depth at wall pixels draws the whole room: 13.3 long, 4.3 to 5.4 wide, both end walls, two bays, a box on wall 0. Sparse points only find what hangs on a wall. Rendered depth gives LINES and ends but not offsets (a surface renders as a layer 0.05 to 0.07 thick, 0.01 to 0.06 in front of the truth: X37's K3); offsets come from the wall-class pieces.
- **X37** (`runs/investigate/29-wall-segments/`; first run's picture `28-walls/lead/topdown/x37_first_run_stretches.png`): real walls all found, plus haze lines in front of walls, run-on ends and a doubled end wall. Second run: ends from occupied cells, removal 0.50 in front / 0.15 behind, wall-and-layer rule, offsets from wall pieces, a second planted room that must pass first time, the floor as the offset's blind check. Checkpoint `HANDBACK_segments.md`, result `RESULT.md`. No sheet is built on a stretch before the pilot has been looked at.
- **If the session died:** `gpuq.py status`; `28-walls/HANDBACK_walls.md` (the builder's checkpoint), `28-walls/look/w0/`, `look/w1/`, `models/w<k>/model`; resume the workflow with its script path and run id (finished stages replay). X37: read its `RESULT.md`; the executor can be re-briefed from the note and its addendum.
- **After stage 1 (mine):** as in the block below (export script, browser shots default | `_ceil4` | `_ceil4_walls`, the offer with its cost, fold reading, review).
- **Owner's links:** unchanged (`...?bundle=owner_room4_all3_ceil4`, `..._stock_ceil4`).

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
- **The owner's viewer (5391) listens on `localhost` in its IPv6 form only** (added 2026-11-15): `http://127.0.0.1:5391` is refused, `http://localhost:5391` answers. A refused connection there is the address, not a dead server (`ss -ltnp | grep 5391`).
- **`gpuq.py status` also lists finished jobs** (added 2026-11-15): a wait loop that greps a job's NAME in it never ends. Wait on the job's output file.
- **A two-region colour fit hides a sheet in the wrong exposure** (added 2026-11-15, X32): the table read 29 dB where the unfitted picture showed a dark grey ceiling over light walls. Read the unfitted value beside every fitted one and look at an unfitted picture; and split a loss by zone (interior, the label's edge, the rest: `runs/investigate/26-ceiling-pixels/lead/zones.py`) before naming its cause: X32's was two thirds edge, not exposure.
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
- **Free colours on badly supported cells train to garbage** (added 2026-11-15, X33): 3.7 % of the sheet's cells came out black, white or tinted, almost all under 120 votes, and one showed as a black band at the owner's view A. Draw trained colours top-down beside the vote count the moment they exist, and open EVERY saved view's preview (A included) before an export.
- **The frozen route fits ONE colour transform per view** (added 2026-11-15, X32 fold): a surface replaced in one exposure costs far more there than in a two-region table (static sheet 3.30 against 1.16 dB on the same photos). Read both fits on the training photos before setting or reading a fold line.
- **Look pictures must contain what was changed** (added 2026-11-15): two of six fold look frames held no ceiling. Pick frames by the share of pixels the change touches.
- **A vote count is not support** (added 2026-11-15, X33 census): a ceiling cell can have 100 agreeing photos that all see it at 5 to 12 degrees above grazing, and its trained colour is then garbage. Count the photos that see a cell at a usable angle (n15: 18.5 % wild at 0, 0.09 % at 20 or more; `26-ceiling-pixels/islands/angles.py`). And a removal rule keyed to "over a sheet cell" leaves every hole untouched: three quarters of the island weight at the owner's views C and D was large pieces behind the plane in the holes.
- **A backing behind a hole must reach past the hole** (added 2026-11-15, X34): a patch 0.10 behind a surface, cut to the hole's outline, is missed by every ray that rises through the hole at a shallow angle (it reaches the patch's height 0.10 / tan(elevation) further along: 19 cells at 10 degrees). A known answer that renders the patch ALONE cannot see this: plant the surface, the hole and the patch together and look at the angles the real views use.
- **Sequential RANSAC at a tight inlier distance cuts a thick point layer into parallel slabs** (added 2026-11-15, X36): the wall finder returned six planes that were three walls (slabs 0.09 and 0.16 apart, each with the RMS of an even spread). Merge planes within 3 degrees and 0.3 units before counting walls; a wall is the BACK of its layer (wall-labelled points reach 0.45 in front of it: furniture and frames the 512-pixel labels call wall).
- **A camera-side test against an infinite plane counts cameras that stand IN the plane beyond the wall's end** (added 2026-11-15, X36): 70 frames 0.06 units "behind" a wall's plane, 3.3 units past its end, made it "seen from both sides". Count a camera as behind only beyond a margin (0.15 units).
- **Rendered depth is a blend of piece centres, nearer pieces weighing more** (added 2026-11-15, X36): a planted plane tilted 12.6 degrees read 0.99 % near with pieces of scale 0.15 and 0.21 % with 0.02. A planted depth check must use pieces small against its tolerance; on the real model big pieces at a slant read near.

- **A wall is not a ceiling: count the rays through each cell before putting a sheet on it** (added 2026-11-16, X36): the first build of the second wall cost 4.8 dB because its plane ran across two bay mouths and the sheet, the backing and the hole rule closed them (one photo lost 19 dB). For every grid cell, take the rays that cross the plane there (any label) and read where they end in the unmodified model: over half more than 0.15 behind = an opening; over half more than 0.30 in front = furniture the labels call wall (the 10 % depth test lets cabinets 0.35 to 0.6 in front through from far away). `runs/investigate/28-walls/lead/open/through.py`, ten seconds of CPU on the cached depth maps.
- **"Plain" is not "bare"** (added 2026-11-16, X36): a black screen has a low colour spread in every photo, so it passed as plain wall and its cells trained to garbage (74 % of the first wall's wild cells were four dark objects). Read the brightness histogram of a sheet's texture: paint and dark things are two peaks.
- **A stop that waits for the lead must be handled when its notification arrives** (added 2026-11-16): the wall builder stopped at a tripwire at 22:54 and nothing ran until 13:33 the next day; the look took five minutes. A tripwire is a request for a look, so the lead's ruling goes into its own file (`known/lead_ruling_*.json`) and the gate file stays as measured.
- **A flat sheet is for a wall seen from afar: count the cameras' distances to the plane before building** (added 2026-11-16, X36 record 3): the second wall failed twice (4.8 then 2.7 dB) because the filmed path runs along it: its cameras stand a median of 1.0 from the plane, 14 of 60 within 0.5 and 3 behind it (the first wall: 3.3, none under 1.2); the cost was 3.3 to 3.6 dB for cameras within 1.0 and 1.6 beyond 2.0. A sheet 0.05 to 0.10 off the surface is invisible from 3 units and a metre wide from 0.5 at a slant.
- **One colour per cell reads as a tint beside a model that carries exposure in its view-dependent colours** (added 2026-11-16, X36 record 3): the rule's arm (C0) made the wall cream against a grey room; the view-dependent arm (C3) blended in and cost less. When the rule's pick and the look disagree, keep the pick, write the other arm BESIDE it on a ruling file (`ceil_tune5.py write --lead-alternative`), and show both.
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
