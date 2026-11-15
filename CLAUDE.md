# Afterframe — session card

**Last updated:** 2026-11-15 06:55 — X20 depth curve read (gate open: real pixels need a smooth depth within 2 % on most of the picture; on disk 38 to 50 %); stage 2, X19b, viewer parity and the fast path are in preparation or review; X21 is scoring; next: X21 reading, then launch X19b.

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

## Current state (2026-11-15 06:55 — X20 stage 1 (the depth sensitivity curve) is READ: gate OPEN; stage 2 (depth candidates from the footage on disk, pre-screened before any score) is being built by a workflow; X21 is scoring; X19b, the viewer-parity check and the fast-path fixes are in their second reviews; record: `docs/research/LOG.md` "X20 stage 1 result" (ce34835, 456cfeb); NEXT = the X21 reading, then commit the X19b note and launch it once its second review says OK)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **X20 stage 1 result** (leave4, the 25 off-path views of X18, the oracle depth made wrong on purpose; known answers at 0.0; 0.20 GPU-hours): real photo
  pixels keep +1.5 dB colour-fitted over the model with a smooth depth error up to 2 % (+1.56 [+0.99, +2.13]) or with the oracle on three quarters of the
  picture (+1.51 [+0.84, +2.14]); under the pass mark at half of the picture (+0.95 / -0.04 raw) and at 4 % (+0.64, +0.68; 3 dB below the model on the
  path); pixel-level noise fails on the look (LPIPS). Pass profile: 85 % of the pixels within 2 % of the oracle's depth, or 68 % within 2 % with 99 %
  within 5 %; the depths on disk have 38 to 50 % within 2 %. Three pictures looked at; they agree. My noise prediction was wrong by about 1 dB.
- **X20 stage 2, fixed before data** (in the workflow's brief; its note is committed BEFORE the pre-screen runs): candidates C0 (the fold model's own
  depth at its 344 training cameras, fused by the median vote), C1 (stereo cleaned + planes), C2 (stereo + posed MapAnything), C3 (C1, then C0); pre-screen
  at the 25 off-path cameras, depth only, missing = not within: door 1 within-2 % >= 0.8525; door 2 within-2 % >= 0.6840 AND within-5 % >= 0.9864 (door 2
  widens the stage-1 note's sentence; the note must say so); only admitted candidates are scored (X18 tool, pass mark and guards unchanged). Folder
  `runs/investigate/15-depth-stage2/` (`p/`, `c1/`, `c2/`, `PREDATA_NOTE.md`, `NOTE_HANDBACK.md`, `review_note/`). Owner's figure: `runs/investigate/13-depth/figure/x20_curve.png`.
- **Running in this session** (they die with it; their files stay): workflows `wqlfif922` (stage 2: three builders, reviews, note, figure) · `wu3wguoyu`
  (viewer parity: second review, `runs/investigate/13-viewer-parity/review/REVIEW.md`) · `wozb3kxjp` (X19b: fix round done 06:45, second review;
  `runs/investigate/14-recipe-fullsize-b/`) · `w1gj2ners` (fast path: second fix round, `RD/steps/FAST.fix.handback.md`) · the X21 watcher
  (`cd runs/investigate/13-next/ceiling && bash scripts/submit.sh reading` once `rec/DONE` exists).
- **To do, in order:** (1) X21: reading, look at two off_odd renders of `half` and `stock`, replace the "+13.2" sentences in `OFFPATH_CAUSES.md` as its
  note fixes. (2) X19b, once its second review says OK: add my prediction, commit `PREDATA_NOTE.md` into `LOG.md`, `bash
  runs/investigate/14-recipe-fullsize-b/submit_full_b.sh t1`, then `rest`; close with `known2c`, `verdict`, the full-resolution score. Its photo-set check
  failed by its letter on 1 of 48 frames (0.1013 against 0.1 px) and the set was accepted on a second tool's reading (0.036 px): a decision, not a pass.
  (3) Viewer parity, once its second review says OK: commit its note, run the four jobs of its hand-back. (4) Stage 2, when the workflow ends: read
  hand-backs and reviews, add my prediction, commit the note, `bash runs/investigate/15-depth-stage2/p/submit_stage2.sh prescreen`, then `score` for
  admitted candidates only. (5) Fast path: the full-fold proof job from its hand-back; merge only after it.
- **Unchanged:** both showcase bundles are in the viewer (`?bundle=owner_room4_all3` the default, `?bundle=owner_room4_all3_stock`); the default is the
  owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `rvv-eval-fast` · `viewer-parity`.

## Current state (2026-11-15 06:40 — X19 is CLOSED: MIXED by the readings fixed before data; BOTH showcase bundles are in the viewer and the default is the owner's call; two defects of the run were found and recorded before its verdict was read; X20 and X21 run in the queue, X22 closed on its CPU gate, X19b and the viewer-parity check are being prepared; record: `docs/research/LOG.md` "X19" to "X22"; NEXT = read X20 and X21, then commit and launch X19b and the viewer-parity run once their reviews say OK)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; about 04:20 "have we learned anything?"; the hourly loop "see progress and continue it".
- **X19 result** (current recipe minus stock, full-size models, three folds; known answers at 0 dB): off the path +0.25 dB [+0.01, +0.50] on three seeds
  of leave4 (inside twice the seed noise of 0.30; +0.37 and +0.06 on the other folds, intervals through 0); on the filmed path -0.66 dB [-0.85, -0.50] on
  leave4, -0.31 and -0.45 at FULL RESOLUTION (-0.37 / -0.15 / -0.24 through the evaluator's x2 route). Driver: "underpowered: no difference"; RVV not
  larger. Six pictures looked at: no visible off-path difference; the on-path one is too small to see at reduced size.
- **Links for the owner:** `http://localhost:5391/?bundle=owner_room4_all3` (current recipe, unchanged default) · `http://localhost:5391/?bundle=owner_room4_all3_stock`
  (stock, built 06:35, 860,059 pieces). Same-pose pictures: `runs/investigate/12-recipe-fullsize/viewer_pair/pair_all3_vs_stock/pairs_a.png`, `pairs_b.png`
  (near the path alike; pulled back, the recipe shows smooth veils and stock more structure with more streaks). The default changes only on the owner's word.
- **Two defects of X19, both logged before the verdict** (5c8eff6, c5b5d70): (1) the x2 route scores full-size models against benchmark-size photos that
  are not rescalings of the full-size ones: a ceiling near 35 to 36 dB on the path, about half of an on-path difference printed; a reviewed
  full-resolution scorer (`runs/investigate/12-recipe-fullsize/fullres/`, root `runs/rvv/full1_fr`) gives the figures above. (2) The fold trainings combined
  a fold scene with the full-size photo folder: their camera is 0.157 % and half a pixel off (the showcase builds are NOT affected). X19b repeats the
  run with the photo set rebuilt at exactly twice the benchmark camera (`runs/investigate/14-recipe-fullsize-b/`).
- **Design panel** (five proposals, three judges; `runs/investigate/13-next/proposals/`): viewer parity 22.5 of 30, depth sensitivity curve 19.5,
  surface-aligned splats 17, public-scene benchmark 9.5, moving-scene lane 8. Started: **X20** depth curve (note b841e98, job `x20_full1` queued 06:34)
  · **X21** the "+13.2 dB with the left-out clip" headline restated on frames not trained on (note 47c0dbd, training queued 06:34) · **X22** shingle
  gate: FAILED on the CPU, the surface-aligned training is not run (278f06e) · viewer parity + a second bundle link with the measured range
  (`runs/investigate/13-viewer-parity/`, branch `viewer-parity` in `.pq/wt/viewer-parity`; its note is in a fix round).
- **Running in this session** (they die with it; their files stay): workflows `wu3wguoyu` (lanes), `wozb3kxjp` (X19b preparation), `w1gj2ners`
  (fast-path fixes on `rvv-eval-fast`, hand-backs `RD/steps/FAST.fix.handback.md`, `FAST.review2.md`; no merge); watchers that run the declared
  readings when the jobs end (X20: `bash runs/investigate/13-depth/scripts/submit_curve.sh verdict`; X21: `cd runs/investigate/13-next/ceiling && bash
  scripts/submit.sh score`, then `reading`).
- **To do, in order:** (1) X20: verdict, look at `job_full1/pic_off_{5,12,20}.png`, record. (2) X21: reading, look at two renders, restate the headline
  in `OFFPATH_CAUSES.md`. (3) X19b: read `runs/investigate/14-recipe-fullsize-b/HANDBACK.md` and its review, commit `PREDATA_NOTE.md` to the log,
  launch. (4) Viewer parity: the same with `runs/investigate/13-viewer-parity/`. (5) Fast path: full-fold proof job from its hand-back, merge only after it.
- **GPU:** X19 used 4 h 18 min of queue time for its job list plus 39 min (full-resolution score) and about 10 min (showcase); the owner's viewer on
  port 5391 was read, never restarted. Orchestrator notes: `runs/investigate/12-recipe-fullsize/ORCH_NOTES.md`.
- **Not merged (unchanged):** `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (a pilot, never to be merged) · `rvv-eval-fast` (14cdba9 plus tonight's fix commits) · new `viewer-parity`.

## Current state (2026-11-15 04:35 — X19: nine of ten trainings done, the tenth and then the scoring of record follow (end about 06:10); a DEFECT of the full-size scoring route was found BEFORE any score of record: a perfect full-size model reads only about 35 dB on the path through `x2`; a full-resolution on-path scorer and two more lanes are being built by workflows; record: `docs/research/LOG.md` "X19", last bullet (5c8eff6); NEXT = when scoring is done: `submit_full.sh verdict`, then the full-resolution score, both read by the same driver)
- **Asked** (owner, about 04:15 and 04:20): "no limit, keep going dont stop" and "have we learned anything?".
- **Pointer** (leave4, seed 0, route-check root; one seed, NOT a verdict): recipe minus stock +0.57 dB off the path, -0.38 dB on it, -0.72 dB at gap views
  (`runs/investigate/12-recipe-fullsize/pointer_full1c/pointer.py`). The note forbids stopping on this pair, not reading it; all jobs run on.
- **Defect:** the full-size photo reduced 2 x 2 reads 34.9 dB against the benchmark-size photo of the same frame (11 on-path views; an offset of one
  full-size pixel explains part: 34.3 to 36.4 dB on 6 photos). Both full-size arms read 2.4 to 2.7 dB below their benchmark-size counterparts on the
  path, so on-path differences at full size are compressed (0.38 dB printed, about 1 dB if the errors add). `runs/investigate/12-recipe-fullsize/route_ceiling/`.
- **Declared before any full-resolution score** (5c8eff6): the readings stay by the letter; a supplementary on-path score at full resolution (root
  `runs/rvv/full1_fr`, same driver, same rule, known answers K1 to K3); the stock showcase is built in every case, as a second bundle.
- **Running (workflows of this session; they die with it, their files stay):** `w9946l1ag` full-resolution scorer + photo-offset measurement +
  independent review (`runs/investigate/12-recipe-fullsize/fullres/HANDBACK.md`, `route_ceiling/OFFSET.md`) · `weduuotch` design panel for the next
  experiments (`runs/investigate/13-next/proposals/`) · `w1gj2ners` fast-path fixes on `rvv-eval-fast` + re-review (`RD/steps/FAST.fix.handback.md`; no merge).
- **To close X19:** the steps of the block below, plus: after `verdict`, submit the full-resolution job (line in `fullres/HANDBACK.md`, only if its
  review says OK), run the driver on `runs/rvv/full1_fr`, report both readings side by side; submit the showcase build; pictures; records.

## Current state (2026-11-15 01:39 — X19 is LAUNCHED and runs detached in the GPU queue: current recipe against stock at FULL size (1914 x 1074) on the three folds, 10 trainings + 4 scoring jobs, expected end about 06:40 (re-projected 02:21); NO full-size score is read yet; route-check known answers PASS at 0 dB; record: `docs/research/LOG.md` "X19" (pre-data note 4929e83); NEXT = close it by the readings fixed there: `bash runs/investigate/12-recipe-fullsize/submit_full.sh status`, then `known1c`, then `verdict`)
- **Asked** (owner, 15 November about 01:00, after the X18 report): "i want you to continue, dont stop" plus an hourly loop in the session (cron `7 * * * *`, "see
  progress and continue it"; it dies with the session, the queue does not).
- **Design, fixed before data** (4929e83): `stock` = `train_gsplat`; `cur` = `train_a2 --thin 1.0 --needle 1.0 --depth-inv <the fold's clean depth>`; code pinned
  at 2063dc2, 30,000 steps, photos `runs/make/owner_room4/prepared_full/images`; leave4 seeds 0, 1, 2, leave2 and leave3 seed 0. Scoring: frozen evaluator
  bb660df, arm form `NAME=RUN,x2`, known-answer arms `bstock` and `bcur` in every scoring job; verdict by X15's driver.
- **Readings for the default:** "stock confirmed" = the driver does not label the current recipe better or ahead AND the on-path guard fails on all three
  folds · "recipe holds" = better or ahead on leave4 AND on-path loss at most 0.5 dB on every fold · anything else "mixed". No early stop. The default
  changes only on the owner's word.
- **State at 01:39:** first training (stock, leave4, seed 0) done: 578 s, 3.76 GiB, 862,422 pieces, trained size confirmed by the evaluator's own checks.
  Second training running; 12 jobs pending in order (route-check scoring `full1c` third in line, the three scoring jobs of record `full1` last).
- **To close** (`runs/investigate/12-recipe-fullsize/`: `submit_full.sh`, `LEDGER.md`, `HANDBACK.md`): (1) when `score full1c leave4` is done:
  `bash submit_full.sh known1c` (stored figures must come back to 0.01 dB; if not, cancel my PENDING jobs and record the cause). (2) when the three `full1`
  scoring jobs are done: `bash submit_full.sh verdict`, read by the readings above, look at renders, record in `LOG.md`, `OFFPATH_CAUSES.md` section 8
  item 4, `PROGRAM.md` item 4. (3) on "stock confirmed" or "mixed": submit the prepared showcase build (below), check both bundles in the viewer.
- **Prepared, NOT submitted:** `runs/make/owner_room4/job_stock_showcase.sh` (all 1,200 photos with the stock recipe, linked as `owner_room4_all3_stock`
  BESIDE `owner_room4_all3`; `CHECK=1 bash …` passes; submit line: `.venv/bin/python -I tools/gpuq.py submit --name x19_showcase_stock --cwd
  /home/star/Projects/Afterframe --timeout 3600 --priority normal -- bash runs/make/owner_room4/job_stock_showcase.sh`) ·
  `runs/investigate/12-recipe-fullsize/viewer_pair/shot_pair.mjs` (the same poses on two bundles; tried on `owner_room4_all3`, both pictures looked at).
- **GPU:** the card is shared with the owner's own programs and jobs run about 1.5 times slower; cap restated before any score (02:34, `LOG.md`): the
  fixed job list and 9 hours of queue time (was 6); about 1.2 hours used at 02:34; owner's viewer on port 5391 untouched.
- **Not merged (unchanged):** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9 · `rvv-pilot-reset` 6506cb1 (a pilot, never to be merged).
- **Next (take 1):** (1) Close X19 as above: the one step here that can change what the viewer shows. (2) Only with a new design written first, and a
  measurement only: real pixels that keep the splat's own depth and take stereo where both agree (X18 caps it at about +0.5 dB colour-fitted on the
  stereo pixels). (3) The owner's scribble clip + couch arc, if filmed.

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
- **Score the photo itself through a scoring route before trusting the route** (added 2026-11-15, X19): the full-size photo reduced 2 x 2 reads only 35 dB against the benchmark-size photo, so the evaluator's `x2` arm form caps on-path scores and halves on-path differences. For full-size models use `runs/investigate/12-recipe-fullsize/fullres/` (full-resolution on-path score, reviewed).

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
