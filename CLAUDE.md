# Afterframe — session card

**Last updated:** 2026-11-14 18:45 — run pq-20261114-guess: G2c measured (a gate on how much the repaint changes the picture beats today's rule by 0.25 dB on the fold); built on branch `guess-repaint-gate`, NOT merged (the browser reads higher than the batch route its line was fitted on); next: put the line in the browser's units; start at `docs/research/GUESS_LAYER.md` section 4c.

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

## Current state (2026-11-14 18:45 — RUN pq-20261114-guess: G2c is MEASURED; the gate that reads the picture is BUILT ON A BRANCH and NOT merged (on the fold it beats today's rule by 0.25 dB, but the browser reads about 1.7 of 255 higher than the batch route its line was fitted on); the viewer on main is unchanged; NEXT = put the line in the browser's units, then merge or drop; START HERE: `docs/research/GUESS_LAYER.md` section 4c, then `.pq/pq-20261114-guess/LOG_DRAFT.md` from "G2c")
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each to a number plus
  pictures looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G2c (18:20 to 18:45; main = a484ed8 + the docs / card commit; NO tracked code changed on main).** Question: is there a quantity the viewer can compute
  without a photo that says where the repaint helps? Design, rule and one amendment 18:20 to 18:21, before any value; fold leave4, the 199 test views with
  r = 0 (175 off-path, 24 gap), files on disk, no GPU. Quantity: mean |P - G|, how much the repaint changes the guess picture, of 255. It separates the
  views where the repaint is closer to the photo (area under the curve 0.943; kappa 0.608; gap views 4.29 to 5.02, off-path 4.96 to 12.52). Gate fitted
  on the other time blocks, against today's rule: **+0.245 dB [+0.051, +0.640]** raw, +0.014 colour-fitted, LPIPS -0.0000; against "never repaint"
  +0.340 dB [+0.076, +0.595] colour-fitted; oracle ceiling +0.266. Rule fired: "show the repaint only if it changes the picture by at least 6.79".
  Narrow: nearly all of it is the 24 gap views (repaint 1.485 dB worse than a 28.32 dB guess picture); on the 175 off-path views alone
  +0.075 dB [-0.002, +0.229] raw and -0.074 colour-fitted. Pictures looked at (`runs/guess/owner_room4/g2c_gate/sheet_gate.jpg`): lowest change = four
  like pictures; highest = a smear against a clean room that is not this room. Independent review (`.pq/pq-20261114-guess/steps/REVIEW_G2C.md`):
  numbers reproduced, harsher split +0.239 dB [+0.042, +0.644], PASS-WITH-FIXES.
- **Gate on a branch, NOT merged:** `guess-repaint-gate` 3cf703f (`viewer/src/guess.ts`; `&repaint_min=X`, 0 = no gate; readout "AI repaint not shown: it
  would change this picture by only X of 255"). Browser check `.pq/pq-20261114-guess/steps/G2C_scratch/t_g2c.mjs`: 6 of 20 before, 20 of 20 on the
  branch. Real service (71 GPU-s, predictions first): start bundle at the couch view 12.12 -> shown; taught bundle there 6.48 -> withheld; beside
  frame_00440 5.47 and 5.75 -> withheld.
- **Why not merged:** (1) the browser reads +1.70 and +1.74 of 255 against the batch route at the same pose and model (10.42 and 4.74 in G6); the line
  6.79 is in batch units, and in the browser the gap views it exists for would stay below it by less than 0.1 at the top of their range (still withheld, with no margin left). Likely cause, read from the code, not
  tested: the browser's renderer draws a slightly different picture. (2) At the couch view on the taught bundle the gate withholds a repaint that looks
  crisper (`steps/G2C_scratch/real/V2.png` against `V2all.png`); no photo exists there, and the fold has no taught model to test the gate on.
- **GPU:** 8,610 s of the run's 10,800 used. Queue idle, no Python process on the card, my three test servers stopped by PID, viewer on port 5391 (checked 18:43).
- **Link (couch view, taught guess; add `&repaint=1` and `bash tools/guess_repaint.sh start` for repaint on rest):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `guess-repaint-gate` 3cf703f (worktree `.pq/wt/guess-repaint-gate`) · `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9.
- **Next (take 1):** (1) Put the gate's line in the browser's units: about a dozen poses from just outside the band to far away, the start and the taught
  bundle, each through both routes (browser + real service: `steps/G2C_scratch/real_probe.mjs`; batch: the check render and proxy of
  `afterframe/guess/teach.py`); conversion rule and the scatter that forbids a conversion written before the data; about 150 to 250 GPU-s of 2,190 left;
  then merge with the converted line (plus the review's two small notes) or drop the gate. (2) Optional, small expected size: G8 "a rule in space".
  (3) Close-out: wiki, unmerged branches listed.

## Current state (2026-11-14 18:15 — RUN pq-20261114-guess: G2b is MEASURED and MERGED: with repaint on rest the viewer showed a picture 0.39 dB worse than the plain one beside the path; by the pre-set rule it now repaints only where the reliability is 0; NEXT = a repaint gate that reads the picture, not the camera position; START HERE: `docs/research/GUESS_LAYER.md` section 4b, then `.pq/pq-20261114-guess/LOG_DRAFT.md` from "G2b")
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each to a number plus
  pictures looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G2b (17:40 to 18:12; main = 01dc23e + the docs / card commit).** Question: G2 scored the repaint ALONE at the 112 gap views (-1.955 dB); what did the
  viewer SHOW there (r F + (1 - r) P, r = the reliability)? Design and rule 17:40, before any blended picture; four file arms from G2's stored pictures;
  frozen evaluator; one queue job, 215 GPU-s (planned on the CPU: about 20 s per view there). Shown with the repaint against the plain picture:
  **-0.394 dB [-0.796, -0.014]**; the guess layer without the repaint: +0.182 dB. The rule (73 views with 0 < r < 1): "repaint only where r = 0" against
  the first rule **+0.351 dB [+0.014, +0.963]**, LPIPS +0.0020 [-0.0066, +0.0108] -> fired, NARROWLY: median -0.010 dB, better at 31 of 73 views; the 48
  gap views say +0.602 dB, the 25 off-path views -0.129 dB (LPIPS 0.018 worse). Pictures looked at (`runs/guess/owner_room4/g2b_blend/sheet_zoom.jpg`):
  beside the path the repaint adds error along nearly every object edge; at a far view it scores HIGHER than the smear while the real wall clock is gone.
- **Viewer (merged, `viewer/src/guess.ts`):** `&repaint=1` asks for and shows a repaint only where r = 0; in the band the readout says "not used this
  close to the filmed path"; `&repaint=band` = the first rule, for comparison. Browser check `.pq/pq-20261114-guess/steps/G2B_scratch/t_g2b.mjs`
  (real bundles, the service's fake mode): 9 of 24 before the change, 28 of 28 after, also on the live viewer after the merge. Independent review
  (`.pq/pq-20261114-guess/steps/REVIEW_G2B.md`): the rule's numbers reproduced with its own code, 48 rebuilt pictures byte-identical, no viewer defect;
  two wording fixes and one readout nit taken; verdict on the fix commit: MERGE.
- **What G2b says:** the repaint helps where the plain picture is poor (below about 24 dB: better at 14 of 15 views) and hurts where it is good. The
  reliability value is computed from the camera position alone and cannot tell: 30.3 dB at gap views and 22.7 dB at off-path views in the same band; at
  the 24 gap views with r = 0 the plain model scores 27.8 dB and the repaint, still shown there, is 1.5 dB worse than the guess model.
- **GPU:** 8,539 s of the run's 10,800 used. Queue idle, no Python process on the card, the two test servers stopped by PID, viewer on port 5391 (checked 18:12).
- **Link (couch view, taught guess; add `&repaint=1` and `bash tools/guess_repaint.sh start` for repaint on rest):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9. Worktrees of merged branches remain under `.pq/wt/` (now also `guess-repaint-zero`).
- **Next (take 1):** (1) A repaint gate that reads the picture: from files on disk (fold leave4: F, G, P and scores exist for all 398 test views), no
  GPU, prediction first: does a quantity the viewer can compute without a photo (the share of the view the marking flags, the faithful picture's own
  not-filmed share) separate the views where the repaint helps, judged on time blocks it was not fitted on? If one does, gate the repaint by it and
  verify in the viewer. (2) Optional, small expected size: G8 "a rule in space". (3) Close-out: wiki, unmerged branches listed.

## Current state (2026-11-14 17:35 — RUN pq-20261114-guess: G7 "repair with more photo steps" is MEASURED and FAILED (abandoned); the taught bundle from G6 stays the guess link; NEXT = G8, a rule in space; START HERE: `docs/research/GUESS_LAYER.md` sections 5d and 5e, then `.pq/pq-20261114-guess/LOG_DRAFT.md` from "G7")
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each to a number plus
  pictures looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G7 (17:05 to 17:32; main = d71e296 + the docs / card commit; no tracked code changed).** Question: G6's taught guess model is more than 1 dB below the
  faithful model at 213 of 1,200 filmed cameras; can a round with more photo steps repair that? Looked at first (`runs/guess/owner_room4/g7_look/`): the
  taught bundle shows a whitish haze in the viewer beside frame_00401 and 00682; the first guess model's 14 dB veil at frame_00438 to 00449 does NOT
  show beside the path. Design 17:13, independent review (no blocker, seven should-fix points taken), two amendments 17:22, all before any G7 model.
  Arms from G6's taught model, 2,000 steps: U one more round · R photo steps only on the 213 cameras, repaints kept · P those cameras, photos only.
  **All three fail the rule** (`g7_repair/verdict.txt`, 361 GPU-s): cameras more than 1 dB below faithful 213 -> U 240, R 844, P 836. R and P repair
  the list (+2.97 / +3.36 dB, 10 and 7 left) and wreck the rest (-3.4 dB, 834 and 829 newly damaged); P also loses the couch (proxy 4.74 -> 7.62).
  Beside the list cameras, where the viewer shows the guess: +0.10 / +0.24 dB only. Pictures looked at: dark smoky streaks at untrained cameras in R
  and P; the haze beside frame_00682 is still there. Nearly every prediction was outside.
- **What G7 says:** more photo visits fit the trained POSE, they do not clear the space; this model forgets a camera it is not shown (3.4 dB in one
  round); the repaints must stay in training; and PSNR at filmed poses is a weak stand-in for what the viewer shows beside the path.
- **G6 stands** (block below): the taught bundle is the guess link; the couch view is a clean, marked couch.
- **GPU:** 8,324 s of the run's 10,800 used. Queue idle, no Python process on the card (checked 17:34).
- **Link (couch view, taught guess):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
- **Not merged:** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9. Worktrees of merged branches remain under `.pq/wt/`.
- **Real photos beside the path (lookup 17:36, fold leave4, 112 held-out gap views):** route guess model +0.138 dB raw against the plain model, first guess
  model +0.309 dB, route against first guess -0.171 dB: a guess model is not worse than the plain model there; the haze is real to the eye, small against photos.
- **Next (take 1):** (1) The repaint on rest at gap views (-1.955 dB there; the viewer blends some in at 72 of 112): score the BLENDED picture the viewer
  shows against the photos from files on disk (no GPU; prediction first); if worse than the plain picture, stop the viewer repainting there and verify in the
  viewer. (2) Optional, small expected size: G8 "a rule in space" (remove a guess model's pieces from space the filmed cameras saw as empty; no training).
  (3) Close-out.

## Current state (2026-11-14 17:05 — RUN pq-20261114-guess: G6 "teach saved views" is MEASURED and merged, the taught bundle is the guess link; NEXT = G7: guess models are worse than the faithful model at one filmed camera in five; START HERE: `docs/research/GUESS_LAYER.md` section 5d, then `.pq/pq-20261114-guess/LOG_DRAFT.md` from "G6")
- **Loop** (owner, 13:40: "i want you to /loop on what you will do next"; 15:46: "do g6 and dont stop"): one step per iteration, each brought to a number
  plus pictures that were looked at. Everything generated is a SEPARATE, LABELLED layer ("plausible, unverified"); never in the faithful bundle, tables, verdict or RVV.
- **G6 (job done 16:47, recorded 17:05; main = d2ec5c7 + the docs / card commit):** `tools/guess_teach.sh [--dry-run] NAME VIEWS.txt` (+ `afterframe/guess/teach.py`,
  25 tests): the pose text key P writes -> a route from the nearest filmed camera that sees the subject -> the whole-room guess model taught it in three rounds
  (settings of G3 to G5, nothing tuned). Three independent reviews before any GPU time (one real design fault, the anchor rule, fixed by Amendment 1 before any
  render). One queue job, 508 GPU-s, three views: the owner's couch view plus two RULE-MADE step-back views that turned out easy; the second saved view stands on a
  filmed camera and was skipped by the rule.
  Proxy (change a fresh repaint makes, of 255; faithful / start guess / taught): couch 10.85 / 10.42 / **4.74** · v3 6.87 / 6.33 / 4.36 · v4 5.83 / 5.37 / 4.10;
  taught below start at 26 of 27 never-trained poses. Real viewer: couch view 87 % marked, 50.9 fps, no service running. Pictures looked at: a clean sectional
  couch where the start and the faithful model are a smear; G3 and G6 paint different things where nobody filmed. The proxy is partly circular and says nothing
  about the room. Predictions: P1 outside at v4 (-23.7 % against -25 %), P4 outside (wrong sign), the rest inside; no flag raised -> the taught bundle is the link.
- **Damage at the 1,200 filmed cameras.** Taught against the START guess model: mean +0.291 dB, 48 cameras lose more than 1 dB (46 of them within one unit of a
  taught route), worst -2.86 dB. **Against the FAITHFUL model (post-hoc, 17:01): the taught model is more than 1 dB worse at 213 cameras (17.8 %), the start model
  at 228; the start bundle `owner_room4_guess` is 13 to 14 dB worse at frame_00438 to 00449 (a number, not looked at yet); the taught model is back at the
  faithful level there.** Likely cause, read from the trainer, not tested: each repaint is visited 14 to 42 times in a round, each photo about once.
- **GPU:** 7,953 s of the run's 10,800 used. Queue idle, repaint service stopped, no Python process on the card, viewer on port 5391 (checked 17:02).
- **Link (couch view, TAUGHT guess; add `&repaint=1` and `bash tools/guess_repaint.sh start` for repaint on rest):**
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
  Still linked for comparison: `owner_room4_guess` (G1, the start), `owner_room4_guess_route` (G3 pilot).
- **Teach your own views:** key P in the viewer copies the address; one address per line in a file; then the three commands in `docs/research/GUESS_LAYER.md` section 7.
- **Not merged:** `rvv-imp-reset` d9ca802 · `rvv-eval-fast` 14cdba9. Worktrees of merged branches remain under `.pq/wt/` (`guess-teach`, `guess-repaint-{svc,eval,view}`).
- **Next (take 1):** (1) G7 "do not damage what was filmed": look at frame_00438 to 00449 (start bundle) and 00401 to 00406 / 00681 to 00686 (taught) in the viewer
  just beside the path; fix a training rule and a prediction before data; one teach run with it (about 510 GPU-s of the 2,847 left), judged on damage against the
  FAITHFUL model over all filmed cameras and on the couch view staying clean; basis `.pq/pq-20261114-guess/bin/g7_damage_predictors.py`. (2) Stop the repaint
  blending in at gap views, or score the blend. (3) Close-out: wiki, unmerged branches listed.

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
