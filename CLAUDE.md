# Afterframe — session card

**Last updated:** 2026-11-15 08:07 — X23 record run 1 void by its own gate (black captures), capture fix in a workflow; fast path step (b) running; X19b block held until 10:00 at the latest; next: addendum, then shoot the X23 record again.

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

## Current state (2026-11-15 08:07 — X23 (viewer parity) record run 1 is VOID by its own gate: the browser capture wrote all-black pictures at 129 of 800 poses, no reading was printed; a fix-and-review workflow repairs the capture before the record is shot again; fast path step (a) EXACT, its full-fold proof is running; X19b's first training passed, its 13-job block is held until the queue is empty or 10:00 at the latest; X20 stage 2 and X24 still in preparation; record: `docs/research/LOG.md` "X23", bullet "Record run 1 is VOID" (ac5dc45); NEXT = read the capture fix's hand-back and review, write the addendum, shoot the record again)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **X23:** `score_record/gates.json` has `fail = ["KA4b"]`; the first read after a camera change is black at 19 to 86 poses per page on the real bundles (rare on the
  fixtures), and two black reads in a row were accepted. Cause not established (the hook renders and reads in one step, so the splat library drew nothing).
  Workflow `we1uhfgbm` (builder, then independent reviewer, both opus): `runs/investigate/13-viewer-parity/HANDBACK_FIX.md`, `review/REVIEW_FIX.md`. It may use
  browser-against-browser quantities only; it prepares per-page record jobs under 900 s (`submit_rec2.sh`, target `shots/record2/`) and does NOT shoot the record.
  When it returns OK: write the addendum into `LOG.md` (X23) BEFORE any shot of record: the cause, the repaired rule, the new gates, and what was already seen
  (the alignment gate printed PSNR(B0, R_ply) 32.7 to 34.6 dB at 13 on-path views). Then `submit_rec2.sh shots`, `snap`, `score`; gates, verdict, LOOK at the
  sheets, write criterion (e) before naming an arm; `bash runs/investigate/13-viewer-parity/jobs/serve_lane.sh stop` at the very end (lane server 5397, pid 1857767; never 5391).
  It also answers for the owner whether the frames ON SCREEN go black after a camera jump.
- **Fast path:** step (a) both comparisons EXACT (07:59); step (b) `fastfix_full_leave4` (20261115-125949-1614e0) running, watcher `bls7v7mp2` prints
  `runs/rvv/_fast/fix/cmp_rec2_fullA.json` and `cmp_fullA_fullB.json`. Merge `rvv-eval-fast` (fa15968 plus) only if the first reads EXACT or JITTER and the second
  EXACT, after the three small CPU items of `RD/steps/FAST.review2b.md`, with the `afterframe-merge` protocol.
- **X19b:** t1 (`x19b_stockG_L4_s0`) 495 s, 851,126 pieces, `verify/t1_ok.json` PASS. `bash runs/investigate/14-recipe-fullsize-b/submit_full_b.sh rest` submits 13
  jobs as one block (about 3.8 h, cannot be split): run it when the queue is empty and nothing else is ready, or right after X24's trainings are queued, or at
  10:00 EST at the latest (watcher `b59sa6l6j`). Close: `known2c`, `verdict`, the full-resolution job, the driver on `runs/rvv/full2_fr`, pictures.
- **X20 stage 2** (workflow `wqlfif922`) and **X24** (workflow `wfpwss8uu`): as in the block below; X24's builder was PARTIAL at 07:54 (known-answer job), no review yet;
  stage 2 has C1 ready (plane fill poor), C2 inference done, the pre-screen tool in progress.
- **Unchanged:** the three viewer links (`?bundle=owner_room4_all3` default, `_stock`, `_range`); the default is the owner's call. Not merged: `rvv-imp-reset`
  d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `rvv-eval-fast` · `viewer-parity` · `rvv-train-len`.

## Current state (2026-11-15 07:04 — X20 stage 1 (depth curve) READ: gate OPEN; X21 READ: the footage ceiling holds on frames never trained on (+14.4 dB raw); X23 (viewer parity) is RUNNING in the queue; X20 stage 2 and X24 (training length at the showcase setting) are being prepared by workflows; X19b and the fast path are in their second reviews; record: `docs/research/LOG.md` "X20 stage 1 result", "X21 result", "X23"; NEXT = read X23 when its watcher reports, launch X19b once its second review says OK)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **X20 stage 1** (ce34835; leave4, X18's 25 off-path views, the oracle depth made wrong on purpose; 0.20 GPU-hours): real photo pixels keep +1.5 dB
  colour-fitted with a smooth depth error up to 2 % (+1.56 [+0.99, +2.13]) or the oracle on three quarters of the picture (+1.51 [+0.84, +2.14]); under the
  pass mark at half of the picture and at 4 %; pixel-level noise fails on the look. Pass profile: 85 % of pixels within 2 % of the oracle's depth, or 68 %
  within 2 % with 99 % within 5 %; on disk: 38 to 50 % within 2 %.
- **X21** (d9f05b5; all gates pass, three pictures looked at): every second frame of the left-out clip added, scored on its other frames: +14.4 dB raw /
  +12.0 colour-fitted on observed pixels [+10.3, +13.7]; the training-set premium is 0.24 to 0.34 dB; the old "+13.2" sentences in `OFFPATH_CAUSES.md` are
  replaced. **Side reading:** 100 more photos at a fixed 30,000 steps cost 0.58 dB [0.44, 0.74] on the other clips' filmed path. The showcase builds have
  1,200 photos at 30,000 steps (25 passes per photo; folds 87) and training length was never varied: that is X24.
- **X23 viewer parity** (note 351843b, second review OK): jobs `v1_rec_refs`, `v1_rec_shots`, `v1_rec_snap` queued 07:01; a watcher queues `v1_rec_score`
  when refs and shots are done. Then: `runs/investigate/13-viewer-parity/score_record/gates.json` (`fail` must be empty), `verdict.json`, LOOK at
  `sheet_<arm>.png` and write criterion (e) BEFORE naming an arm, `snap/score_record.json`; record; `bash runs/investigate/13-viewer-parity/jobs/serve_lane.sh stop`
  (lane server on 5397, node pid 1857767; never 5391). An arm becomes the default only on the owner's word.
- **X20 stage 2** (workflow `wqlfif922`, `runs/investigate/15-depth-stage2/`; fixed before data in the workflow's brief): candidates C0 (the fold model's own
  depth at its training cameras, median vote), C1 (stereo cleaned + planes), C2 (stereo + posed MapAnything), C3 (C1 then C0); pre-screen at the 25 off-path
  cameras, depth only, missing = not within: door 1 within-2 % >= 0.8525; door 2 within-2 % >= 0.6840 AND within-5 % >= 0.9864 (door 2 widens the stage-1
  note's sentence; the note says so); only admitted candidates are scored. When it ends: read hand-backs and reviews, add my prediction, commit
  `PREDATA_NOTE.md`, `bash runs/investigate/15-depth-stage2/p/submit_stage2.sh prescreen`, then `score`. Owner's figure: `runs/investigate/13-depth/figure/x20_curve.png`.
- **X24 training length** (workflow `wfpwss8uu`, `runs/investigate/16-train-length/`; design fixed in the brief): stock, full size, 1,050 of the 1,200 photos
  (every 8th held out), arms 30,000 steps, 90,000 same schedule, 90,000 with the schedule stretched x3 (new flag on branch `rvv-train-len`, worktree
  `.pq/wt/train-len`, not merged), a second seed of 30,000. LONGER HELPS = +0.5 dB whole-picture PSNR on the 150 held-out frames, interval above 0, more
  than twice the seed pair, LPIPS and SSIM not worse; NOT THE LEVER = both under +0.2. Then one more showcase bundle BESIDE the others; part B (fold
  leave4, frozen evaluator) reads what longer training does off the path. When it ends: add my prediction, commit the note, `submit_x24.sh a30`, `a90`, `a90s`, `a30b`.
- **X19b** (workflow `wozb3kxjp`; fix round done 06:45, second review running): once OK: add my prediction, commit `runs/investigate/14-recipe-fullsize-b/PREDATA_NOTE.md`
  into `LOG.md`, `bash runs/investigate/14-recipe-fullsize-b/submit_full_b.sh t1`, check it, then `rest`; close with `known2c`, `verdict`, the
  full-resolution score. Its photo-set check failed by its letter on 1 of 48 frames (0.1013 against 0.1 px); the set was accepted on a second tool's
  reading (0.036 px): a decision, not a pass. If X24's note is ready before `rest` is submitted, queue X24's trainings first (they are shorter).
- **Fast path** (workflow `w1gj2ners`, branch `rvv-eval-fast`): second fix round; then the full-fold proof job from `RD/steps/FAST.fix.handback.md`; merge only after it.
- **Unchanged:** both showcase bundles are in the viewer (`?bundle=owner_room4_all3` the default, `?bundle=owner_room4_all3_stock`, and the range band
  `?bundle=owner_room4_all3_range`); the default is the owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `rvv-eval-fast` · `viewer-parity`.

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
