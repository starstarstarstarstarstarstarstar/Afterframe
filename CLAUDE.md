# Afterframe — session card

**Last updated:** 2026-11-15 11:07 — X24 read: longer training helps (+1.56 dB, no blank views); X20 ended (no depth admitted); 90,000-step showcase build and part B queued, then X23's pages; X19b at low priority; next: check the new bundle in the viewer.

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

## Current state (2026-11-15 11:07 — X24 part A READ: LONGER HELPS, +1.56 dB at 90,000 steps on photos never trained on, and the 30,000-step models have blank-screen views the long ones do not; X20 stage 2 READ: no depth admitted, X20 ended; the 90,000-step showcase build and part B are QUEUED ahead of X23's nine remaining pages; record: `docs/research/LOG.md` "X24 part A result" (5c5a0db), "X20 stage 2 result" (f2df823), "X23" addendum 2 (4b872e5); NEXT = check the new bundle in the viewer when its watcher reports, then part B's verdict, then X23's score)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **X24 part A** (150 held photos, whole picture, full size): A30 33.06 dB · A30b (seed 1) 33.15 · A90 34.62 (+1.56 [+0.86, +2.65], SSIM +0.011, LPIPS -0.016) ·
  A90s 34.52 (+1.46). LONGER HELPS, winner A90. Per view: each 30,000-step model has a stretch of BLANK held-out views in a different place per seed (A30
  frames 1489 to 1505 down to 4.6 dB; A30b frames 401 to 433 down to 8.4 dB); the 90,000-step models have none (lowest 30.1 / 27.8). On the 142 sound views
  A90 is +1.11 dB. Pieces are not the lever (A90 +28 %, A90s -15 %, the same gain). Pictures looked at (`sheet/sheet.png`; the two worst views from the
  trainers' renders; both sent to the owner 11:10). Whether the two 30,000-step showcase bundles have blank stretches of their own is NOT measured yet.
- **Follow-ups queued 11:05** (normal priority, in this order after X23's page all3 B0, which was running): `make_all3_stock90k`
  (`runs/make/owner_room4/job_stock90k_showcase.sh`; bundle `owner_room4_all3_stock90k` BESIDE the others; watcher `buylr7em6`) → `x24_s90` → `x24_s90s`
  (part B; watcher `btgbjtf1s` then runs `submit_x24.sh partb_score`). When the bundle exists: open `http://localhost:5391/?bundle=owner_room4_all3_stock90k`
  with playwright (`.pq/pq-20261113-rvv/steps/viewer_check/shot.mjs`), same-pose pictures against `_stock` (tool of X19:
  `runs/investigate/12-recipe-fullsize/viewer_pair/`), LOOK, then give the owner the link; the default stays the owner's call. Part B close:
  `submit_x24.sh partb_known`, `partb_verdict`. To design before running: a count of blank views between filmed frames in the three showcase bundles.
- **X20: ENDED** by its kill criterion. Pre-screen (19 s): C0 42.8 % / 69.5 % within 2 % / 5 % of the oracle's depth, C1 29.8 / 55.0, C2 34.6 / 58.3,
  C3 30.5 / 56.9, against doors of 85.25 % or 68.40 % + 98.64 %; no held-out score was run. The real-pixel route is closed for this capture by the depth alone
  (`OFFPATH_CAUSES.md` section 6 item 3, section 8 item 2).
- **X23 record 2:** page all3 B0 ran first (11:01); the other nine pages + snap were re-queued behind the X24 follow-ups (ids `20261115-160639-*`;
  `runs/investigate/13-viewer-parity/ORCH_NOTES.md`, last two sections). Watcher `bz11v2166` submits `submit_rec2.sh score` when all ten
  `shots/record2/*/*/shots.json` exist and prints the gates' pass list. Then, in order: `score_record2/gates.json` (`fail` empty), the queue-record check
  for a job overlapping an all3 page (criterion (d)), `verdict.json`, LOOK at `sheet_<arm>.png` and write criterion (e) BEFORE naming an arm, the snap
  score in `snap2/`; record; `bash runs/investigate/13-viewer-parity/jobs/serve_lane.sh stop` at the very end (lane server 5397, never 5391).
  My prediction: B0 against the gsplat render 35 dB, G 0.3 dB; PARITY HOLDS 0.40, neither 0.45, VIEWER LOSES 0.15.
- **X19b:** two more trainings done (stock and current, seed 1; stock seed 2 ran in a gap); the rest wait at low priority (watcher `bke8cfuc5`). Close:
  `submit_full_b.sh verdict`, the full-resolution job (`fullres_b/fullres_job_b.sh`), the driver on `runs/rvv/full2_fr`, pictures. Note for its reading: X24
  says 30,000-step models at full size are undertrained; X19b compares recipes at 30,000 steps by design.
- **Fast evaluator: on main** (bd28d33). **Kervyxa worker's database over quota since 14 Nov 06:15** (reported 08:53; not this project's doing; never touch the worker).
- **Unchanged:** the three viewer links; the default is the owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) ·
  `viewer-parity` (1e37b7c) · `rvv-train-len` (2d734df).

## Current state (2026-11-15 09:31 — X24 (training length) and X20 stage 2 (pre-screen) are QUEUED after their reviews and pre-data commits; X23's capture defect is explained and repaired (failed reads, not black renders), its independent review is running, the record is shot again only after an addendum; the fast evaluator is on main; X19b's block runs at low priority behind everything; record: `docs/research/LOG.md` "X24", "X20 stage 2", "X23" (bullet "Record run 1 is VOID"); NEXT = on each watcher: read, record, queue the next step)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **Queue order** (priority, then submission): X24 `x24_a30`, `x24_a90`, `x24_a90s`, `x24_a30b` (normal, 09:29) → `x20s2_prescreen1` (normal, 09:30) →
  `x24_score` (submitted by a watcher when the four are DONE) → X23's ten pages + snap → X19b's remaining jobs (low, ids `20261115-132549-*`). Small/high jobs of the X23 reviewer run beside.
- **X24** (note d3baef1; second review OK): watcher `btpcuf83j` submits the ONE scoring job when the four trainings are DONE and reports its end. Then:
  `bash runs/investigate/16-train-length/submit_x24.sh reading` (the label of record), `... sheet`, LOOK at `sheet/sheet.png`, record. LONGER HELPS → one more
  showcase bundle BESIDE the others (copy of `runs/make/owner_room4/job_stock_showcase.sh` with the winning arm's training; new bundle name) and part B;
  SMALL → part B (`partb_train`, `partb_score`, `partb_known`, `partb_verdict`); NOT THE LEVER → recorded. My prediction: A90 +0.6 dB, A90s +1.0, LONGER HELPS 0.60.
  Decided before data: part B against stock seed 0 alone; the scoring job runs even if the cap refuses it (recorded as an overrun).
- **X20 stage 2** (note acc5b84; lane reviews OK): watcher `bseysjteg` runs the note's step-2 checks when the pre-screen ends
  (`/tmp/claude-1000/-home-star-Projects-Afterframe/b48ccdfb-2ceb-4793-9871-f68def444acb/scratchpad/x20s2_step2.py <job id>`). Admitted candidate →
  `bash runs/investigate/15-depth-stage2/p/submit_stage2.sh score`, then `verdict`, LOOK at `score1/pic_off_{5,12,20}.png`. None admitted (my prediction, 97 %) →
  X20 ends: record in `LOG.md` and `OFFPATH_CAUSES.md` section 8 item 2 with each candidate's strict within-2 % / 5 % against the doors.
- **X23:** cause shown by an on/off experiment (60 of 60 reads): the splat library's sort holds a pixel-pack buffer while it waits on the GPU; a `readPixels`
  in that window fails and returns zeros. The canvas was never black. Record 1 is void as a whole (stale sort order at its timing; its frame-rate reads failed
  too). Repair on branch `viewer-parity` 1e37b7c (test hooks only) + driver `scripts/parity_shots2.mjs`: 210 real poses, 0 black, 0 failed, 210 of 210 late
  reads identical. On screen after a camera jump: no black frames (0 of 720); the previous view's draw order shows for about 0.15 to 1.5 s.
  Independent review OK (`review/REVIEW_FIX.md`); addendum 2 committed 4b872e5 BEFORE any picture of record 2. **Record 2 goes in right after X24's score
  job is queued** (watcher `belyqt9ll` runs `submit_rec2.sh shots` and `snap` then; the first submission of 09:43 was cancelled while pending so that X24's
  score does not wait behind ten pages: `runs/investigate/13-viewer-parity/ORCH_NOTES.md`, last section). If the watcher is gone: submit both by hand once
  `x24_score` is in the queue. The same watcher submits
  `submit_rec2.sh score` when all ten `shots/record2/*/*/shots.json` exist and prints the gates' pass list. Then, in this order: `score_record2/gates.json`
  (`fail` empty), check the queue records for a small job overlapping an all3 page (criterion (d)), `verdict.json`, LOOK at `sheet_<arm>.png` and write
  criterion (e) BEFORE naming an arm, the snap score in `snap2/`; record; `bash runs/investigate/13-viewer-parity/jobs/serve_lane.sh stop` at the very end
  (lane server 5397, never 5391). A page killed at its timeout: move its folder aside, log it, shoot that page once more (addendum 2).
  My prediction: B0 against the gsplat render 35 dB, G 0.3 dB; PARITY HOLDS 0.40, neither 0.45, VIEWER LOSES 0.15.
- **X19b:** route check passed (`known2c`: KNOWN ANSWERS PASS, 0 dB); the one-seed pair is NOT read. Watcher `bke8cfuc5` reports the end of the block; then
  `submit_full_b.sh verdict`, the full-resolution job (`fullres_b/fullres_job_b.sh`), the driver on `runs/rvv/full2_fr`, pictures.
- **Fast evaluator: on main** (bd28d33; `.pq/pq-20261113-rvv/steps/FAST.landed.md`): `SCORE_JOBS=2 REUSE_NULLS=<scored fold's score folder> tools/rvv_baseline.sh ...`.
- **LOOK, not this project's doing:** the Kervyxa production worker's database refuses every query ("exceeded the quota", Neon) since 2026-11-14 06:15 EST;
  the status script's "lower this project's load" line is about that. Reported to the owner 08:53; never touch the worker.
- **Unchanged:** the three viewer links; the default is the owner's call. Not merged: `rvv-imp-reset` d9ca802 · `rvv-pilot-reset` 6506cb1 (never) ·
  `viewer-parity` (1e37b7c) · `rvv-train-len` (2d734df).

## Current state (2026-11-15 08:07 — X23 (viewer parity) record run 1 is VOID by its own gate: the browser capture wrote all-black pictures at 129 of 800 poses, no reading was printed; a fix-and-review workflow repairs the capture before the record is shot again; the fast path LANDED on main (bd28d33); X19b's 13 remaining jobs are queued at low priority since 08:25; X20 stage 2 and X24 still in preparation; record: `docs/research/LOG.md` "X23", bullet "Record run 1 is VOID" (ac5dc45); NEXT = read the capture fix's hand-back and review, write the addendum, shoot the record again)
- **Asked** (owner): about 04:15 "no limit, keep going dont stop"; the hourly loop "see progress and continue it".
- **X23:** `score_record/gates.json` has `fail = ["KA4b"]`; the first read after a camera change is black at 19 to 86 poses per page on the real bundles (rare on the
  fixtures), and two black reads in a row were accepted. Cause not established (the hook renders and reads in one step, so the splat library drew nothing).
  Workflow `we1uhfgbm` (builder, then independent reviewer, both opus): `runs/investigate/13-viewer-parity/HANDBACK_FIX.md`, `review/REVIEW_FIX.md`. It may use
  browser-against-browser quantities only; it prepares per-page record jobs under 900 s (`submit_rec2.sh`, target `shots/record2/`) and does NOT shoot the record.
  When it returns OK: write the addendum into `LOG.md` (X23) BEFORE any shot of record: the cause, the repaired rule, the new gates, and what was already seen
  (the alignment gate printed PSNR(B0, R_ply) 32.7 to 34.6 dB at 13 on-path views). Then `submit_rec2.sh shots`, `snap`, `score`; gates, verdict, LOOK at the
  sheets, write criterion (e) before naming an arm; `bash runs/investigate/13-viewer-parity/jobs/serve_lane.sh stop` at the very end (lane server 5397, pid 1857767; never 5391).
  It also answers for the owner whether the frames ON SCREEN go black after a camera jump.
- **Fast path: LANDED on main (08:51, bd28d33).** Proof: `cmp_rec2_fullA` JITTER (LPIPS leaves only, at most 1.8e-7), `cmp_fullA_fullB` EXACT; pre-merge items
  507935b; 331 tests passed on the merged tree; smokes and seals ok (`.pq/pq-20261113-rvv/steps/FAST.landed.md`). Use: `SCORE_JOBS=2 REUSE_NULLS=<scored fold's
  score folder> tools/rvv_baseline.sh ...` (off by default; any difference is a loud refusal, exit 5). Full fold: 806 s with two jobs, 594 s with nulls reused.
  The frozen evaluator of record still runs from the pin `.pq/wt/pin-eval-b` (bb660df).
- **LOOK, not this project's doing: the Kervyxa production worker's database refuses every query** ("Your account or project has exceeded the quota", Neon) since
  2026-11-14 06:15 EST, about 337 errors an hour; unit active, pid 5592, 0 restarts. The status script prints "lower this project's load first": the cause is the
  database quota, not load. Reported to the owner 08:51; never touch the worker.
- **X19b: the 13 remaining jobs are QUEUED at LOW priority since 08:25** (ids `20261115-132549-*`; the launcher's priority is now `${PRIO:-normal}`, a scheduling
  change only, noted in `runs/investigate/14-recipe-fullsize-b/ORCH_NOTES.md`): they fill the card, and any lane's normal or high job goes ahead of those not
  started. t1 was 495 s, 851,126 pieces, `verify/t1_ok.json` PASS. Watchers: `bngq46z0k` runs `submit_full_b.sh known2c` after the first scoring job;
  `bke8cfuc5` reports the end of the block. Close: `verdict`, the full-resolution job (`fullres_b/fullres_job_b.sh`), the driver on `runs/rvv/full2_fr`, pictures.
- **X20 stage 2** (workflow `wqlfif922`) and **X24** (workflow `wfpwss8uu`): as in the block below; X24's builder was PARTIAL at 07:54 (known-answer job), no review yet;
  stage 2 has C1 ready (plane fill poor), C2 inference done, the pre-screen tool in progress.
- **Unchanged:** the three viewer links (`?bundle=owner_room4_all3` default, `_stock`, `_range`); the default is the owner's call. Not merged: `rvv-imp-reset`
  d9ca802 · `rvv-pilot-reset` 6506cb1 (never) · `viewer-parity` · `rvv-train-len`.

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
- **30,000 steps undertrain a full-size build of 1,000+ photos** (added 2026-11-15, X24): +1.56 dB at 90,000 steps on photos never trained on, and each 30,000-step model has a seed-dependent stretch of the path where the view is one blank piece (4.6 to 17 dB). A mean over views hides it: read the per-view minimum, and look at the worst view.
- **Reading a WebGL canvas while a library reads back asynchronously** (added 2026-11-15, X23): three.js keeps a PIXEL_PACK buffer bound while it awaits a GPU fence (Spark's sort uses it); a `gl.readPixels` into an array in that window fails with error 1282 and returns ZEROS, so a black screenshot or an absurd frame rate (16,129 fps) is a failed read, not a black render. Unbind the pack buffer before reading, check `gl.getError()`, and wait for the library's own "sort settled" state, not a fixed delay (`runs/investigate/13-viewer-parity/scripts/parity_shots2.mjs`).
- **Give a capture or scoring tool a known answer at the SIZE of the real data** (added 2026-11-15, X23): the black read was 0 of 32 on the tiny fixtures and 19 to 86 per page on the real bundles; timing-dependent defects hide on small scenes.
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
