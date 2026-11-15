# Afterframe — session card

**Last updated:** 2026-11-15 13:25 — clean-up looked at (spikes shorter, smear unchanged); the scorer draws matter the browser never shows (8 to 19 % off the path): X27 running, X23 next.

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

## Current state (2026-11-15 13:25 — X26's clean-up LOOKED AT: it shortens needle spikes at the lamp mounts and leaves the smear, the ceiling and the holes as they were; the smear is the room's own large pieces, not stray matter; NEW and more important: the SCORER draws matter the BROWSER never shows (8 % of the off-path picture at 30,000 steps, 19 % at 90,000), so X27 (the browser's cut applied in the scorer) is RUNNING; NEXT = read X27 and its review, read X26's fold numbers, then resubmit X23)
- **Asked** (owner, about 11:55): a ceiling "cleaner and not smeared"; most bothered by "the smeared streaks and the thin needle spikes and the holes". Loop ticks since. Sent to the owner 13:15: `19-clean-export/look_early/owner_sheet_clean_tidy.png` (their four views: as walked · cleaned · cleaned with tidy on) with the links below.
- **X26, the look** (`LOG.md` "X26 record 2, part 1", 2fcb278; written before any off-path number): `owner_room4_all3_stock90k_r1` and `..._clean` built (481,356 never-drawn pieces dropped, 73,869 squeezed; matches the review's reference). Dropping never-drawn pieces changes 0.1 to 0.2 % of the pixels at the owner's views: invisible. The squeeze changes about 1 %: the needle starburst at the lamp mounts is smaller (clear at D), smear / ceiling / holes unchanged, one new band of glitter at B. Tidy (T key) on the cleaned bundle calms the ceiling at B, C, D and wipes part of the couch and table at A and a real object at the standing pose `couch`: a switch, not a default.
- **What the owner's views are made of** (`LOG.md` "X26 follow-up result", 16df528; `19-clean-export/smear/`): B is NOT high up: it is a quarter of a unit above the floor looking 48 degrees up; C and D are 0.8 to 0.9 units above the cameras. 94 to 99 % of the picture's weight is pieces drawn by 200 or more training photos; 42 / 84 / 68 / 78 % (A / B / C / D) is pieces with an on-screen standard deviation of 64 pixels or more. No "was it filmed" rule can remove the smear without removing the ceiling and walls from the filmed views.
- **Scorer against browser** (same record): at B and C the scoring renderer's picture and the browser's screenshot differ by more than 10 dB (the scorer draws a veil). The viewer's library (Spark 2.4.0 defaults, `main.ts` sets neither) drops every piece centred more than 40 % outside the view (`clipXY` 1.4) and cuts pieces at a 512-pixel radius. Cameras-only count at leave4's held-out views (`smear/fold_bigpieces.json`): such pieces carry 7.7 % of the off-path picture for stock at 30,000 steps and 18.6 % for s90 (79 of 200 views above 20 %); 4.4 % and 5.0 % on the path. **X24 part B's "longer training costs 0.59 dB off the path" may be partly a statement about pieces the browser drops.**
- **Ceiling:** neither the model's pieces nor the camera solve's sparse points hold a flat ceiling (`LOG.md` "X26 census 2 result", 9cc14b6: 1,344 points on the best plane, half-thickness 0.032 units; rule 2,000 and 0.0162).
- **Running** (both die with the session): (1) workflow task `w41ge215s`: job `x26_showcase30` (`20261115-180518-14f424`, high) → `owner_room4_all3_stock_clean`, then the five-bundle shots (`19-clean-export/shots/`, `sheets/`); and the off-path check of the clean-up (`19-clean-export/fold/RESULT.md`, root `runs/rvv/clean1`, job `x26_fold_score`). (2) workflow task `wbjty191n` = X27 (`LOG.md` "## X27", 9733ab7; lane `runs/investigate/20-viewer-clip/`: `HANDBACK.md`, `known/`, `RESULT.md`, `sheets/`, then `review/REVIEW.md`).
- **If the session died:** `gpuq.py status`; X26: look at `19-clean-export/sheets/` for the 30,000-step pair, THEN read `fold/RESULT.md`, write record 2 part 2. X27: read `20-viewer-clip/HANDBACK.md`; if no `RESULT.md`, the tool is `scripts/clip_score.py` (a copy of X8's `7-tricks/scripts/tricks.py` plus the per-view cut); readings R1 to R3 are in the note; LOOK at `sheets/` before believing a number.
- **Then:** X23 record 2 resubmit, now the most important measurement (`bash runs/investigate/13-viewer-parity/jobs/submit_rec2.sh shots`, then `snap`, `score`; no screenshots or small jobs while an all3 page runs; steps in the 11:07 block) · X19b closes when its low-priority jobs end.
- **Owner's links:** `http://localhost:5391/?bundle=owner_room4_all3_stock90k_clean` (T switches tidy) · `...&tidy=1` · unchanged: `owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`, `_stock90k_r1`. The default stays the owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` (1e37b7c) · `rvv-train-len` (2d734df). Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.

## Current state (2026-11-15 12:51 — X24 part B READ: longer training COSTS off the path (-0.59 dB) while it gains on it; X26's tool PASSED its known answers, the held-out gate (arm R2b) and its review (one defect, fixed); the cleaned bundles are being EXPORTED and the off-path check of the clean-up is RUNNING (workflow `wf_a3365e41-9dd`); NEXT = LOOK at the owner's four views in the cleaned bundles and write what is seen BEFORE opening the off-path numbers, then give the owner the links)
- **Asked** (owner, about 11:55, after walking `owner_room4_all3_stock90k`): the ceiling "cleaner and not smeared"; "what bother me the most is the smeared streaks and the thin needle spikes and the holes". Since then loop ticks "see progress and continue it".
- **X24 part B** (`LOG.md` "X24 part B result", a0d1f8d): stock at 90,000 steps against 30,000 on fold leave4: off the path colour-fitted -0.587 dB [-0.785, -0.426], on the path +0.771 [+0.586, +0.949]:
  "Longer training costs off the path" by the fixed rule; the stretched schedule -0.411 (no statement). The 90,000-step bundle is better where the camera went and worse away from it; the owner called
  it "kinda cleaner"; the default stays their call.
- **X26 so far** (`LOG.md` "X26 record 1", 053f653; lane `runs/investigate/19-clean-export/`): 45.4 % of the 90,000-step showcase model's pieces were never drawn in a training photo. Gate on 150 photos
  never trained on: R1 0.000 dB, R2a 0.000, R2b -0.021 dB (worst photo -0.155): all pass, so the clean-up is R2b (drop never-drawn pieces, then squeeze depth extent seen from one side only; 73,869 pieces).
  Review: one defect (`showcase.sh` used the bundle's rounded evidence), fixed 12:47 (`--evidence-cache`; old file kept as `showcase.sh.before_fix`). Flat ceiling, floor, walls: NOT supported by the
  model's pieces (ceiling 3.2 % thick against the rule's 1.5 %).
- **Running now** (workflow task `w41ge215s`, dies with the session): (1) job `x26_showcase` (`20261115-174753-27fdb0`, high) → bundles `owner_room4_all3_stock90k_r1` and `..._stock90k_clean`; then
  `scripts/showcase30.sh` → `owner_room4_all3_stock_clean`; then the owner's four views in five bundles (`19-clean-export/shots/`, sheets `19-clean-export/sheets/view_*.png`, `crop_*.png`). (2) the
  clean-up on both leave4 fold models (stock at 30,000 steps, and s90) through the frozen route of part B: `19-clean-export/fold/RESULT.md` (stub `fold/HANDBACK.md`), scoring root `runs/rvv/clean1`.
- **If the session died:** `gpuq.py status`; when `runs/make/owner_room4/all3_stock90k_clean/DONE` exists, check `model/filter_stats.json` against `review/show_compare.json` (evidence computed, about
  481,356 never drawn, about 73,869 squeezed); shoot with `node runs/investigate/12-recipe-fullsize/viewer_pair/shot_pair.mjs OUT http://localhost:5391 <bundles, comma-separated>
  "$(cat runs/investigate/18-owner-views/poses.txt)" ""`; LOOK and write what is seen for spikes, streaks, holes and ceiling BEFORE reading `fold/RESULT.md`.
- **Then:** links and pictures to the owner (the default is their call) · X26 record 2 · X23 record 2 resubmit once X26's GPU work is done (`bash runs/investigate/13-viewer-parity/jobs/submit_rec2.sh shots`,
  then `snap`, then `score`; steps in the 11:07 block) · X19b closes when its low-priority jobs end (`submit_full_b.sh verdict`, the full-resolution job, pictures).
- **Unchanged:** viewer links `owner_room4_all3` (default), `_stock`, `_range`, `_stock90k`. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` (1e37b7c) ·
  `rvv-train-len` (2d734df). Kervyxa worker's database over quota since 14 Nov 06:15: the owner's decision, never touch the worker.

## Current state (2026-11-15 12:13 — the OWNER WALKED the 90,000-step bundle and named what bothers them (smeared ceiling, streaks, thin needle spikes, holes, fog; worst looking down from near the ceiling); X26 (clean-up of matter the footage never constrained, no retraining) is DESIGNED (4c5b9cf) and its workflow is RUNNING; X23's nine remaining jobs are CANCELLED and must be resubmitted after X26; part B's score job is queued; NEXT = read the X26 workflow's hand-back, LOOK at its sheets, give the owner the links)
- **Asked** (owner, about 11:55, after walking `owner_room4_all3_stock90k`): "it looks kinda cleaner"; "the ceiling needs to be cleaner and not smeared"; "there still alot of streaks and fogginess"; "the walk
  breakdowns when I look down form the ceiling"; "what bother me the most is the smeared streaks and the thin needle spikes and the holes". Their four saved views: `runs/investigate/18-owner-views/poses.txt`.
- **Seen at those views** (`runs/investigate/18-owner-views/owner_views_3bundles.png`, `owner_views_modes.png`, sent to the owner): the current-recipe bundle has fewer thin spikes and is softer and greyer; the
  90,000-step stock bundle is crispest and has the most spikes around the ceiling lamps; the ceiling is a smear in all three. `&tidy=1` (key T) clears much of the ceiling smear at two of the four views;
  `mode=clean` tears holes; `mode=honest` greys most of the picture. The viewer draws no haze of its own at default settings: the fog is the bundle's pieces.
- **X26** (`docs/research/LOG.md` "## X26"; lane `runs/investigate/19-clean-export/`; workflow run `wf_574f9e37-2ae`, task `wj2253wzn`, dies with the session): arms R1 (drop pieces never drawn in a training
  photo: 45.4 % of the 90,000-step bundle by its own evidence file), R2a / R2b (squeeze depth extent that every camera saw end-on). Order: known answers → gate on X24's A90 against its 150 held photos
  (within 0.10 dB, no photo worse by 0.5 dB) → independent review → bundles `owner_room4_all3_stock90k_r1` and `..._clean` BESIDE the others → the owner's four views shot as walked
  (`19-clean-export/sheets/owner_views_clean.png`). THEN, by me: LOOK and write what I see BEFORE any off-path number; the same filter on the leave4 fold's stock model scored off the path; links to the owner.
  If the session died: read `19-clean-export/HANDBACK.md`, `known/known.json`, `gate/gate.json`, `review/REVIEW.md`; `scripts/showcase.sh` is ONE queue job (`--priority high`, not small).
  Flat-surface census (measurement only): `19-clean-export/planes/planes.json`. Records pass on what was tried before: `runs/investigate/18-owner-views/levers_map.json`.
- **X23 record 2: NINE JOBS CANCELLED at 12:11** (eight pages + snap; page leave4 B0 ran alone; page all3 B0 is from 11:01) so that X26's render jobs do not overlap the all3 pages' frame-rate reads. Resubmit when
  X26's GPU work is done: `bash runs/investigate/13-viewer-parity/jobs/submit_rec2.sh shots`, then `snap`, then `score` when ten `shots/record2/*/*/shots.json` exist (`ORCH_NOTES.md`, last section).
  No viewer screenshots and no small GPU jobs while an all3 page runs.
- **X24 part B:** both trainings done (12:06:59); `x24_partb_score` (queue `20261115-170659-fed73f`) is queued at normal priority; then `bash runs/investigate/16-train-length/submit_x24.sh partb_known`,
  `partb_verdict`. X19b's low-priority jobs follow.

## Current state (2026-11-15 11:39 — X25 CLOSED: no blank position in any showcase bundle (1,200 filmed frames and 1,197 midpoints each); the blank stretches belong to X24's two test models only; the 90,000-step showcase bundle is BUILT and was looked at in the viewer: a little crisper near the path, no better off it, so NO default advice before part B reads; record: `docs/research/LOG.md` "X25" (amendment 1, records 1 and 2, 4f9b4c7) and "X24 addendum"; NEXT = part B's verdict, then X23 record 2, then X19b)
- **Asked** (owner): loop ticks "see progress and continue it" (last at 11:33). Standing: "no limit, keep going dont stop".
- **X25** (`runs/investigate/17-blank-census/`; rule amended before any count, cd4cb2f): the first rule (neighbouring frames as the reference) failed its own known
  answers: this clip's consecutive frames differ by 18 to 21 dB in a sound model. New rule: three models at the SAME camera, plus the photo at filmed frames;
  it found 58 of 58 photo-truth blank cases on X24's models and misnamed no sound one. Census: BLANK 0 in `all3`, `all3_stock`, `all3_stock90k`; lowest filmed
  frame against its photo 25.2 / 25.3 / 27.2 dB. `all3` (the default) is about 3 dB under stock on frames 1258 to 1279 by BRIGHTNESS (looked at), not by geometry.
- **X24's blank stretches, corrected:** A30 is under 18 dB on 22 filmed frames in a row (1486 to 1507), A30b on 36 (401 to 436), trained frames included; A90 and
  the three showcase bundles on none: 2 of 4 thirty-thousand-step models. Cause by a deletion test with pictures: a cloud of a few thousand small pieces close to
  the camera path (silencing 3,083 of 844,027 pieces takes A30's stretch from 13.4 to 23.9 dB); large pieces play no part.
- **90,000-step showcase bundle:** `http://localhost:5391/?bundle=owner_room4_all3_stock90k` (1,060,406 pieces, beside the others). Viewer pictures at the four
  saved poses against `_stock` (`runs/investigate/16-train-length/viewer_pair90k/`, sent to the owner): `saved2` (near the path) a little crisper; `couch`, `p3`,
  `p4` (off the path) not better, `p3` hazier. The measured +1.56 dB (+1.1 dB on sound views) is for views ON the filmed path.
- **Queue now:** `x24_s90` (running since about 11:35) → `x24_s90s` → X23's nine pages + snap (ids `20261115-160639-*`) → X19b low (ids `20261115-132549-*`).
  Watchers (die with the session): `btgbjtf1s` part B (submits `submit_x24.sh partb_score`), `bz11v2166` X23 (submits `submit_rec2.sh score`), `bke8cfuc5` X19b.
- **Part B close** (`runs/investigate/16-train-length/`): `bash submit_x24.sh partb_score` if the watcher is gone, then `partb_known`, `partb_verdict`. A statement only
  if the off-path colour-fitted difference is under -0.5 dB with the interval's upper end under 0 (base stock seed 0). My prediction, written before the viewer
  pictures: s90 -0.15, s90s -0.2, no statement 0.75. Then tell the owner which bundle the numbers and the pictures favour; the default stays the owner's call.
- **X23 record 2 and X19b:** steps unchanged, in the 11:07 block below (X23: `score_record2/gates.json`, criterion (d) overlap check, `verdict.json`, LOOK and write
  criterion (e) before naming an arm, snap score, then `serve_lane.sh stop`; X19b: `submit_full_b.sh verdict`, the full-resolution job, pictures).
- **Candidate, not designed:** removing pieces that sit close to where a camera stood. X25's deletion test supports it; X24's held-out photos in those stretches are
  used up, so a design needs a distance rule fixed in advance and the benchmark folds as held-out data.
- **Unchanged:** the default bundle is the owner's call (links: `owner_room4_all3` default, `_stock`, `_range`, now `_stock90k`). Not merged: `rvv-imp-reset` d9ca802 ·
  `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` (1e37b7c) · `rvv-train-len` (2d734df). Kervyxa worker's database over quota since 14 Nov 06:15: the owner's
  decision, never touch the worker. This session is very long (the context-cost hook asks for a fresh one); this card and `LOG.md` carry everything.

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
