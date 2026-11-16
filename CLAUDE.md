# Afterframe — session card

**Last updated:** 2026-11-15 21:29 — X34's corrected ceiling (G2-C3) built on BOTH models and exported beside the others (`owner_room4_all3_ceil4`, `owner_room4_all3_stock_ceil4`); browser shots, the wild-cell look and the fold reading are running; X35 census recorded; nothing offered to the owner yet.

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

## Current state (2026-11-15 21:29 — X34 geometry G2 BUILT, previews LOOKED AT and RECORDED (ea9a8ed): the full backing closes the black slits; candidate C3 on BOTH models (on-path cost 0.736 dB default, 0.881 dB stock); both EXPORTED beside the others (`owner_room4_all3_ceil4`, `owner_room4_all3_stock_ceil4`; exit 0, 1,000,309 and 988,072 pieces, full-size frames); RUNNING: browser shots of the owner's four views (`26-ceiling-pixels/sheets5/`), renders that look at the wild-cell clusters (`look5/wild_views/`), the fold reading of both candidates (`fold5/`); X35 census DONE and recorded (ea9208e); NEXT = LOOK at `sheets5/` (D's lamp mounts first: does the browser draw the backing?), apply the look rule, look at the wild views, THEN show the owner the pictures and links with the cost stated (never "better" before the look rule AND both fold lines hold), then read `fold5/RESULT.md` (pictures first), then a review)
- **Asked** (owner): unchanged (a ceiling "cleaner and not smeared"; "the smeared streaks and the thin needle spikes and the holes"; loop ticks "see progress and continue it"). Sent 21:01: the G1 preview sheet with the halos named as my error. The default decision is stated, not answered; nothing waits on it.
- **X34 record 2 part 1** (`LOG.md`, ea9a8ed): K8 (a planted hole seen from 10 to 90 degrees) passes with the full backing (alpha 0.98 or more) and fails with G1's (0.00 to 0.13 at 10 to 30 degrees); costs default S0 1.137, C0 1.501, C1 1.007 (stopped by 0.007), C3 0.736; stock C3 0.881 (the only stock arm under the line); backing only (G2a-C3) 0.692; wild cells 106 of 40,889 trained (0.26 %) on default, 467 (1.14 %) on stock, clustered in one small WING at the sheet's left edge (white, orange, yellow flecks in the top-down picture; not in any of the four saved views); islands A 26.3 / B 17.2 / C 4.3 / D 7.0 % of the zone; alpha under one half 0 / 0.23 / 0 / 0 %. Previews: halos at D gone, clean plane at all four views on both models.
- **X35 record** (`LOG.md`, ea9208e; lane `runs/investigate/27-surface-census/`, per-piece classes `class_default.npz`, `class_stock.npz`): on the default model the oversized pieces (64 px and more) WERE the ceiling (5.6 / 16.4 / 26.9 / 46.8 % of the picture at A / B / C / D, under 3.2 % with the sheet); the stock model keeps big wall pieces (17.6 / 9.3 / 7.4 / 9.6 % left with the sheet). Reading by the fixed rule "mixed"; my predictions were wrong. The smear left on the walls at A and D is wall-class pieces of 8 to 64 px: the 64 px line does not describe it. For the default decision: stock is 0.7 to 0.9 dB truer on the path, the current recipe draws far fewer oversized pieces at A and B: both go to the owner.
- **Running** (background agents die with the session; checkpoints survive): (1) queue job `x34_shots5` -> `sheets5/` (exit code in `jobs5/shots.rc`; bundles today's default, `_ceil`, `_ceil4`, stock, `_stock_ceil4`); (2) the builder, resumed: `look5/wild_views/` (straight-up and walking views of each wild cluster, unmodified | G1 | G2); (3) the fold reader: `fold5/HANDBACK_FOLD.md` (no scores there), scores only in `fold5/RESULT.md`, scoring root `runs/rvv/ceil5`, candidates `ceil5` (on the current-recipe fold model) and `stock_ceil5` (on the stock fold model), look pictures chosen by changed-pixel share.
- **If the session died:** `gpuq.py status`; if `sheets5/` is missing: `bash runs/investigate/26-ceiling-pixels/jobs5/shots.sh` through the queue (it refuses when `sheets5/` exists). Look rule (X30's): better at two or more of B, C, D, not worse at A, no new holes. The offer rule (X34 note): a candidate that passes the look rule and fails a fold line is shown with its cost, never as better; the default changes only on the owner's word. Fold reader's brief = X33's eight steps (`fold3/HANDBACK_FOLD.md`) with `scripts/ceil_tune5.py`, geometry G2, n15 minimum 6, two candidates. After the fold: an independent review of X34 (tool, tables, exports), then the session card and the wiki.
- **Open after X34:** a wall design needs its own measured scale first (what makes a wall-class region smeared when its pieces are 8 to 64 px); the wild wing (is the plane wrong there, or the label?); the exporter's "up" rule.
- **Owner's links:** new, NOT yet offered: `http://localhost:5391/?bundle=owner_room4_all3_ceil4` and `...=owner_room4_all3_stock_ceil4`; the others unchanged (the blocks below). Branches not merged and the Kervyxa worker: unchanged.

## Current state (2026-11-15 21:01 — X34 stage 1 (geometry G1) READ, LOOKED AT and RECORDED (1feb77f): the support rule works, the islands shrink, but the hole-only backing leaves BLACK SLITS round the lamp mounts at shallow views (D): nothing exported; the corrected geometry G2 (addendum 1: a FULL backing layer + an untrained two-cell margin) is BUILDING (resumed builder, stage 1b, NO export); the snap photo's frames were upgraded to full size in 14 existing bundles (7216ccc); NEXT = read the builder's hand-back (`runs/investigate/26-ceiling-pixels/HANDBACK5.md`), LOOK at `look5/` (top-down first, then all four views, A first, and the lamp mounts at D), then export the candidate, shoot it in the browser, then fold reading and review)
- **Asked** (owner): unchanged (a ceiling "cleaner and not smeared"; "the smeared streaks and the thin needle spikes and the holes"; loop ticks "see progress and continue it"). Sent 21:01: `26-ceiling-pixels/look4/default/lead_BCD_unmod_x33_g1c3.jpg` (previews B, C, D: today | X33 | G1), captioned as previews with the halos at D named as my error. The default decision (stock recommended) is stated, not answered; nothing waits on it.
- **X34 record 1** (`LOG.md`, 1feb77f): known answers pass; sheet 62,326 cells, trained 45,402; on-path cost default C3 0.907 dB (the only arm under the 1.0 line; C0 1.608, C1 1.151), stock every arm stopped (C3 1.050); X33's geometry with the support rule only 0.728 (the rule is free on the path); wild cells 0.08 % on X33's cells, 0.80 % on G1's trained cells (rim cells the margin used to exclude); islands A 27.0 / B 17.3 / C 8.3 / D 8.1 % of the zone (X33 36.0 / 26.5 / 18.4 / 24.3); zone pixels with alpha under one half 0.19 / 0.50 / 0.34 / 0.91 %. Look: A's black band gone; B and C cleaner; **D: black ragged halos round two lamp mounts** (a ray rising through a hole reaches the backing's height 0.10 / tan(e) further along: 19 cells at 10 degrees).
- **X34 addendum 1 = G2** (same commit, declared before any G2 number): backing on EVERY footprint cell; cells within two cells of a non-sheet cell are not trained (extended); arms G2 x C0, C1, C3 on both models, G2a-C3 (backing only) for information; new known answers K8 (a planted hole seen at 10 to 90 degrees; G1's backing must FAIL it at 10 and 20), K9 (trained set = erosion and n15), K10 (G1 reproduced bit for bit); predictions recorded (alpha under one half below 0.2 % at each view; wild under 0.2 %; default C3 0.75 to 0.90; stock C3 0.90 to 1.05).
- **Running:** the X34 builder, resumed (background agent, dies with the session; checkpoint `26-ceiling-pixels/HANDBACK5.md`; new folders `tune5/`, `tables5/`, `look5/`, `known5/`, `islands5/`, `jobs5/`; the tool is `scripts/ceil_tune4.py` extended, or a copy `ceil_tune5.py`; G1's copy `ceil_tune4.py.g1`).
- **If the session died:** `gpuq.py status`; read `HANDBACK5.md`; the brief = addendum 1 plus the outputs of stage 1 in the `*5/` folders. After the look: export `owner_room4_all3_ceil4` (and `..._stock_ceil4` if the stock model has a candidate) beside the others with the note's label, browser shots after `26-ceiling-pixels/jobs3/shots.sh` (today's default, `_ceil`, the candidate), the look rule (better at two or more of B, C, D, not worse at A, no new holes), the fold reading by X33's route (`fold3/HANDBACK_FOLD.md`), a review. A candidate that passes the look rule and fails a fold line is shown with its cost, never as better.
- **Snap photos** (`LOG.md` "X23 follow-up", 7216ccc): 14 bundles now serve frames of up to 1,914 px at quality 92 (old sets kept as `frames.q85_1297`, undo in `runs/make/owner_room4/FRAMES_UPGRADE.md`); in the browser 40 dB before, 49 dB after.
- **Owner's links, branches not merged, the Kervyxa worker:** unchanged (the blocks below).

## Current state (2026-11-15 20:30 — X19b CLOSED: STOCK CONFIRMED at full size (both readings); X33 CLOSED (worse at A, its on-path fold line fails at -0.79 dB) and its two flaws measured by a census; X34 note written (f7bdf36), its builder is RUNNING (stage 1: tool, arms, tables, previews, census; NO export); NEXT = read the builder's hand-back (`runs/investigate/26-ceiling-pixels/HANDBACK4.md`), LOOK at the top-down pictures and the previews at all four views (A first), then export the candidate, shoot it in the browser, then fold reading and review)
- **Asked** (owner): unchanged. Said to the owner 20:13: stock confirmed, with the recommendation to make `owner_room4_all3_stock` the default "if you agree"; no answer yet, the default is unchanged, nothing waits on it.
- **X19b record** (`LOG.md`, c3457e7): on the path the current recipe is 0.726 / 0.804 / 0.876 dB below stock on the three folds (upper ends of the intervals below -0.45; at full resolution 0.685 / 0.762 / 0.824); off the path +0.580 [+0.225, +1.021] on leave4, -0.328 and +0.325 (through 0) on the other two. Reading: "Stock confirmed at full size". `OFFPATH_CAUSES.md` item 4 and `PROGRAM.md` item 4 updated. Packet `14-recipe-fullsize-b/close/`.
- **X33 record 2 part 2** (2162117): fold, off the path -0.055 dB [-0.109, -0.013], on the path -0.787 [-1.419, -0.347] (the 0.5 line fails). Census (`26-ceiling-pixels/islands/part1.json`, `part2.json`, `angles.json`, `cell_angles.npz`): islands are 18 to 36 % of the ceiling zone at the owner's views, 81 to 86 % of their weight in pieces over 0.10 units, at C and D three quarters of it more than 0.03 above the plane in the holes; wild cells are cells never seen at 15 degrees or more (n15 = 0: 18.5 % wild; n15 >= 20: 0.09 %). No photo sees any ceiling cell above 30 degrees.
- **X34** (`LOG.md` "## X34", f7bdf36): no margin; colours trained only on cells with n15 >= photos / 60, the rest by smooth extension; a plain backing 0.10 above the plane in the holes; in the holes, pieces more than 0.10 above the plane, or more than 0.03 above and larger than 0.10, are removed; arms G1 x C0, C1, C3 on the default AND the stock model (G0-C3 for information); stop line 1.0 dB; candidate = least view dependence under the line; the offer rule is CHANGED (a candidate that passes the look rule but fails a fold line is shown with its cost, never as better; the owner may overturn).
- **Running:** the X34 builder (background agent, dies with the session; checkpoint `26-ceiling-pixels/HANDBACK4.md`; new files only: `scripts/ceil_tune4.py`, `texture4/`, `share4/`, `tune4/`, `tables4/`, `look4/`, `known4/`, `jobs4/`, `islands4/`). Stage 1 ends without export.
- **If the session died:** `gpuq.py status`; read `HANDBACK4.md`. The brief = the X34 note plus known answers K1 to K7 (n15 equals `cell_angles.npz`; a planted ratio is extended; the backing alone gives alpha of 0.97 or more; planted pieces of each hole class; untrained cells do not move; X33's C3 reproduced; `write` refuses a stopped arm). After the look: export `owner_room4_all3_ceil4` and `owner_room4_all3_stock_ceil4` beside the others (label in the note), browser shots after the pattern of `26-ceiling-pixels/jobs3/shots.sh` (today's default, `_ceil`, the candidate), the fold reading by X33's route (`fold3/HANDBACK_FOLD.md` is the recipe), a review.
- **Owner's links, branches not merged, the Kervyxa worker:** unchanged (the blocks below).

## Current state (2026-11-15 19:45 — X33's candidate bundle `owner_room4_all3_ceil` is BUILT and LOOKED AT in the browser: NOT offered (worse at A: a black band = the trained colours of badly supported sheet cells; every fixture sits in a ragged island); its seed check passed; X32's fold reading recorded (on the path -2.72 dB, its line fails); the exporter writes full-size frames (f4dee7b); NEXT = read the census (`runs/investigate/26-ceiling-pixels/islands/`), the X33 fold reading (`fold3/RESULT.md`, pictures first) and the X19b packet (`runs/investigate/14-recipe-fullsize-b/close/RECORD_B_PACKET.md`, pictures first), then write the next ceiling note (X34) BEFORE any arm runs)
- **Asked** (owner): unchanged (a ceiling "cleaner and not smeared"; "the smeared streaks and the thin needle spikes and the holes"; "why cant we just extroplated the 3d object from one side"). Loop ticks since. Sent 19:45: `26-ceiling-pixels/sheets3/pair_B_ceiling.jpg` and `pairs_A_C_D.jpg` (browser, today's bundle beside the candidate) with the reading "not offered as better yet".
- **X33 record 2 part 1** (`LOG.md`, cb886ae): B and D better (smear and streaks gone, one flat surface), C undecided, **A worse** (black band top left, a larger dark blob above the fan, flecks): the offer rule fails at A. The band is in C0, C1, C3 and not in S0 (`sheets3/offline_A_top_by_arm.jpg`): trained colours. Top-down (`lead/topdown_trained_C0.png`, tool `lead/topdown_trained.py`): black and white swirls in three zones where few photos voted; 1,985 of 53,926 cells wild (3.7 %); by votes: under 60: 11 to 30 % wild; 60 to 120: 4 to 6 %; 120 to 200: 0.9 %; 200 and more: 0.0 %. The blob and flecks at A are in S0 too: the holes round fixtures. Why a cell with a sane texture colour trains to black: not established (the census, part 2).
- **X33 addenda 2 and 3** (c61e192, 91b55df): the review reproduces everything (three wording corrections); seeds 0.718 / 0.705 / 0.700 dB: the stop margin is real.
- **X32 addendum 4** (91b55df): fold, off the path -0.115 dB [-0.207, -0.035] (holds), on the path -2.715 [-3.680, -1.806] (FAILS), LPIPS +0.0138. The frozen route fits one colour transform per view, where a sheet costs far more than in the two-region table (S0 3.30 against 1.16 dB, C3 0.84 against 0.72, same photos). On record before X33's fold is opened: its on-path line fails, -0.8 to -1.3 dB.
- **Exporter** (f4dee7b): pipeline bundles write the snap photo's frames up to 1,914 px at JPEG quality 92 (`--frame-quality`; 38 tests pass). Existing bundles are unchanged until rebuilt.
- **Running** (background agents die with the session; checkpoints survive): (1) census `26-ceiling-pixels/islands/HANDBACK.md` (what the islands at the four views and the three largest wild patches are made of; no design); (2) X33 fold reading `fold3/HANDBACK_FOLD.md`, scores only in `fold3/RESULT.md`; (3) X19b closing packet `14-recipe-fullsize-b/close/` (numbers under its separator line; `verdict_stdout.txt` is there); (4) X32's review (`review3/REVIEW3.md`, jobs `x32rev_*`).
- **If the session died:** `gpuq.py status`. Census brief: part 1 = per view the ceiling zone, the island pixels (kept pieces carry half the weight or more), those pieces by footprint (sheet cell / plain cell lost to the margin / non-plain / outside) x height from the plane x size, and the dark marks at A; part 2 = the three largest wild patches: how many training photos see each, what the label says there, crops photo | label | unmodified | C0. X19b: `bash runs/investigate/14-recipe-fullsize-b/submit_full_b.sh verdict`, the full-resolution job, pictures with `12-recipe-fullsize/sheet_pair.py`, pictures before numbers.
- **X34, to write after the census and before any arm:** on the table: sheet cells need support as well as plainness (120 votes keeps 37,326 of the 53,926 cells before the margin); what is kept in the holes round fixtures; fold lines stated for the route's own fit, with a measured scale. Nothing from X33 is offered; the default changes only on the owner's word.
- **Owner's links:** as in the block below, plus `http://localhost:5391/?bundle=owner_room4_all3_ceil` (exists, NOT offered as better). Not merged and the Kervyxa worker: unchanged.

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
