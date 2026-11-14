# Afterframe — session card

**Last updated:** 2026-11-13 20:55 — run pq-20261113-rvv in progress (off-path causes → Reliable View Volume → best faithful fix); resume from `.pq/pq-20261113-rvv/HANDOFF.md`.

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

## Current state (2026-11-13 20:55 — RUN pq-20261113-rvv IN PROGRESS: why the picture breaks off the path → a tracked Reliable View Volume → the best faithful fix; START HERE: `.pq/pq-20261113-rvv/HANDOFF.md`)
- **Owner brief (about 19:40) + approved plan:** run ledger `.pq/pq-20261113-rvv/` (`PLAN.md`, `HANDOFF.md` newest first, `LOG_DRAFT.md` = predictions written
  before data). T0 19:51; deadline 07:51 on 2026-11-14; GPU cap 10 h. **Owner at 20:38: "be efficient with token use and update custom skills accordingly"**
  (the Fable usage limit had killed six of seven agents: 1.5M tokens, zero hand-backs). Lean mode since: at most 3 short agents on Sonnet / Opus, checkpoint
  file first; skills `afterframe-brief` (Token rules), `afterframe-status` (`jobs.sh`), `cheap`, `delegate-economically` patched; memory entry written.
- **Committed:** the 31 uncommitted recipe paths as six commits, main = `2063dc2` (R0); fast gate green in a clean worktree (`.pq/wt/pin-recipe`).
  Reproduction from R0: leave4 at full size 17.63 dB against the stored 17.69 (tolerance 0.3).
- **Found:** gsplat 1.5.3 never fires its opacity reset (`strategy/default.py:195`, operator precedence), so no build here ever had one. A pilot switch
  (worktree `.pq/wt/pilot-reset`, `6506cb1`, not merged) makes it fire (largest opacity 1.00 -> 0.01 at step 3000). Its effect on the picture: NOT measured yet.
- **Frozen fold inputs** `runs/rvv/owner_room4/` (checked by an independent agent: no defect): per fold 344 training photos and 398 test views (200 of the
  left-out clip, 112 inside removed gap runs, 86 on-path even frames); start points seen by at least 2 training photos (35,642 / 27,512 / 35,759 of 82,261);
  depth maps inferred again from training photos only (`depth_clean/`, `INPUTS_v2.json`).
- **Pointers from the five research lanes (CPU pilots and tiny smokes on the OLD leaky builds; not verdicts; `runs/investigate/<lane>/HARVEST.md`):** camera
  error cleared at block level (rolling shutter at most 0.2 px, clip nudge no gain, joint-solve leak at most 0.62 dB) · off-path stray matter sits at the
  surface depth of the training views (81 % / 99 %) · depth maps are 4.3 % off (the all-photo build 1.7 %) and the model follows them · carving as built
  deletes 38 % of true surface · real-pixel reprojection with those maps loses to the splat by 2.6 dB · the room's masks are not yet validated by an
  independent depth source · a fold carries about 5.5 independent samples of 200.
- **In the GPU queue (survives the session; `bash ~/.claude/skills/afterframe-status/jobs.sh`):** stock on the three folds, then the current recipe on the
  three folds, the reset pilot, two more seeds, the leak controls.
- **Not done:** the evaluator is not merged (E1 `afterframe/eval/holdout.py` uncommitted in `.pq/wt/rvv-eval`; E2 `rvv.py` + `docs/RVV_PREREG.md` being
  written in `.pq/wt/rvv-rvv`); no score on the new folds, no RVV number, no decision, no candidate, no report. Nothing of the investigation is committed
  besides R0.
- **Next:** the top block of `.pq/pq-20261113-rvv/HANDOFF.md` (lean plan: diagnostics as training arms on fold leave4, one independent check per decision).

## Current state (2026-11-13 18:10 — COUCH-ONLY BUILD: trained on the 129 photos that show the couch; the streaky mass goes, the couch is not fixed; START HERE in a FRESH session, then 17:45)
- **Owner, about 17:46: "i just want to work with what we have, just pull up images that have the couch in it and train on it".** Done in-session. Everything in `runs/make/owner_compare/_couch/`.
- **Which photos have the couch (new `runs/make/owner_tools/couch_photos.py`):** couch = the surface frame 605 shows (635 of the 1,187 pieces of the view's "foreground" rectangle, 47 % of its weight;
  the rest is the streaky mass: with the full list no camera shows more than 48 % un-hidden, my first version selected 0 photos). A photo counts when at least half of that surface is in the picture
  and not hidden (model depth, tolerance 1.05). Clip 1 / 2 / 3 / 4: in the picture 112 / 284 / 114 / 130; **not hidden 0 / 129 / 0 / 0** (best photo shows 21 / 100 / 6 / 2 %).
  The 129 are frames 516 to 646 of clip 2, one sweep: fan 29.1 deg, 45.2 to 69.1 deg from the owner's view, nearest 2.32 units. All 129 were already in the all3 build.
  Contact sheet LOOKED AT (`sheet_couch_photos.jpg`): every one shows the brown sectional with the box on the seat.
- **Build `runs/make/owner_room4/couch/` (`job_couch.sh`, queue job `20261113-224934-f724ff`, exit 0):** the all3 recipe (30,000 steps, seed 0, thin 1, needle 1, depth guidance), list
  `prepared_full/lists/train_couch.txt`; 398,852 pieces (all3: 877,006), 890 s, 2.0 GiB. Bundle linked as `owner_room4_couch`; link with the owner's view carried over by `pose_transfer.py`:
  `http://localhost:5391/?bundle=owner_room4_couch&pose=-0.1062%2C0.8852%2C-4.8479%2C1.2385%2C-0.6714%2Cf` (the viewer serves its scene.json, HTTP 200; NOT opened in the browser by me).
- **Comparison, same cameras for both builds (new `couch_compare.py`; drawn with the training renderer at 1280 x 720, 60 deg): LOOKED AT `sheet_couch_compare.jpg` and `pair_couch_compare.jpg`.**
  Stops 0 and 1: both clean. From stop 2 on, the current build grows the white streaky mass at the lower right; the couch-only build has NO such mass, it has black emptiness there instead
  (solid 0.96 0.94 0.90 0.86 0.84 0.80 over the six stops, 0.49 at the owner's view; all3: 0.98 to 0.99, 0.93). The couch itself is not cleaner: back and arm read as a shape, the surface is a
  mottled, streaky brown, the seat darker and holed; walls speckled; the kitchen and the right 40 % of the owner's view are gone (not in those photos). No photo exists from that side, so no score.
- **Reading (mine):** the streaky mass is made of pieces the OTHER photos put there (the couch photos alone do not make it); the couch surface off its 29 deg fan stays rough either way.
  Focus does not replace missing directions. What the viewer's fade does on all3 (15:40 / 16:15 blocks) is the cheap form of the same clean-up.
- **Next:** unchanged: the couch arc from the view's side. With what exists: try the fade (`&tidy=1`) on all3 against the couch-only build at the owner's view. Nothing committed.

## Current state (2026-11-13 17:45 — DIFIX SCORED AGAINST THE TRUTH on the two leave-one-clip-out builds: a little closer off the path, clearly worse on filmed positions; START HERE in a FRESH session)
- **Clock note:** the blocks below carry times 1 to 1.75 hours ahead of their files' dates (the "17:50" block's Difix files are dated 15:54 to 16:06, `walk_probe.py` 15:38; this session's status script printed 16:34 at its start). This block is the newest; its time is the machine's clock.
- **Owner: "run it on the two builds where a whole clip was held out, and check whether the repainted views are closer to the real held-out photos than the plain 3D is."** Done in-session.
  Full record: `docs/PINS_DIFIX.md` section 10. Everything in `runs/make/owner_compare/_difix/holdout/` (`scores.txt`, `scores.json`, `sheets/`). Sheets and table were sent to the owner.
- **Rule written before any score** (header of `runs/make/owner_tools/difix_holdout_score.py`): CLOSER needs the PSNR interval above 0, a gain of 0.5 dB, LPIPS not against, and not more than
  0.5 dB worse on training cameras. Known answers hit: held-out PSNR 17.6868 / 9.2410 dB = the builds' own `metrics.json`.
- **Held-out cameras, 200 per build, at 1280 x 720 (plus = closer):** clip 4 left out (plain 17.69 dB, LPIPS 0.464): no reference +0.36 dB [+0.18, +0.53], LPIPS -0.038; with the nearest training
  photo as reference +0.22 dB [+0.05, +0.39], LPIPS -0.048 (200 of 200 cameras closer by LPIPS). Clip 2 left out (plain 9.24 dB, mostly white fog): +0.58 dB [+0.30, +0.94] / +0.73 dB [+0.48, +1.03],
  LPIPS -0.011 (no clear difference) / -0.035. Blur control: +0.05 / +0.01 dB with LPIPS worse, so the gain is not smoothing. At the card's 1024 x 576: the same picture (+0.22 to +0.81 dB).
- **Training cameras, 40 per build (plain 34.07 / 33.85 dB):** no reference -3.87 / -3.84 dB (0 and 1 of 40 closer), LPIPS worse; with reference -1.94 / -1.60 dB (2 and 5 of 40 closer), LPIPS better.
- **A real photo handed in as if it were a render comes back 31.0 dB (no reference) / 33.0 to 33.7 dB (reference) from itself:** that is the model's ceiling; our filmed-position renders sit at 34 dB, above it.
- **Verdict by the rule: MIXED for all four Difix arms in both builds** (off the path closer on both measures but small; fails the training-camera condition by 1.1 to 3.4 dB).
  Scale: the gap between filmed positions and the clip-4 held-out views is 34.07 - 17.69 = 16.4 dB; the repaint closes 0.2 to 0.4 dB of it.
- **LOOKED AT (mine): `leave4_spread_a/b`, `leave4_extremes`, `leave4_controls`, `leave2_spread_a`.** Repaints are far cleaner and read as a room; content is not more right: the wall clock vanishes or
  becomes dots; with a reference the model pastes in racks, a door frame, clutter from that photo; on the fog views it draws a white room of invented white furniture. Numbers and pictures agree.
  NOT looked at: `leave2_spread_b`, `leave2_extremes`, `leave2_controls`.
- **Limits:** one scene, two left-out clips (each one continuous sweep); reference picked by nearest camera pose (7.7 to 77.1 deg away with clip 4 left out), a pick by shared content was not tried;
  all pixels counted (no "observed" mask). `difix_ref_576` ran on the memory-saving decode after an out-of-memory at 17:23 (the owner's other programs held about 7.5 GiB of the card).
- **New tools (`runs/make/owner_tools/`):** `difix_holdout_prep.py`, `difix_holdout_score.py`, `difix_holdout_sheet.py`, `difix_holdout_job.sh`; `difix_run.py` gained `--list` and `--skip-existing`.
- **Next:** the owner films the couch arc (17:05 block) and we rebuild: today's result says repainting recovers about 2 % of the off-path gap, footage is the lever with evidence. Not worth doing now:
  NVIDIA Fixer (Docker, the owner's install) unless a cheap sign appears that a repair model can pass the training-camera condition. Nothing committed.

## Current state (2026-11-13 17:50 — DIFIX3D+ run on the couch view (research-only comparator): looks like a couch WITH a reference photo, invents per reference; START HERE in a FRESH session, then 17:05)
- **Owner, 17:20: "would a diffusion model help us?" then "run difix3d+ on the couch view".** Done by a fresh agent; its hand-back is the
  source for everything here except the couch sheet, which I LOOKED AT myself. Full record: `docs/PINS_DIFIX.md` + `docs/requirements.difix.lock.txt` (untracked).
- **Installed:** clone `third_party/difix3d` @ `c76edc595586e16732c91ddee82f3a6d83a8a9cc`; env `third_party/envs/difix` (Python 3.11.15, torch 2.14.1+cu130,
  diffusers 0.25.1, transformers 4.38.0, peft 0.9.0); weights `nvidia/difix` @ `2b0c6fb` and `nvidia/difix_ref` @ `d483055`, 10.33 GB in
  `third_party/cache/hf/hub/`; `.venv` untouched. **Licence: NVIDIA License 3.3, non-commercial; model cards "research and development /
  non-commercial use only": comparator only, never in a bundle or the viewer.** No remote code run (pipeline built from the clone's classes;
  VAE weights load strict). Scripts `owner_tools/difix_env.sh`, `difix_fetch.py`, `difix_run.py`, `difix_sheet.py`.
- **Known answer:** the repo's bundled example gives a sane picture; the repo ships no expected output to compare with.
- **Runs:** prompt "remove degradation", 1 step, timestep 199, at 1280 x 720; 1.26 to 1.79 s per picture, peak 10.1 to 10.7 GiB allocated.
  Inputs: the owner's couch view (`_noise/probe/direct_all.png`), walk stop 5, walk stop 0 (control); arms: no reference, references
  frame 605 / 515 / 622. Outputs and sheets in `runs/make/owner_compare/_difix/` (`sheet_couch.jpg`, `sheet_controls.jpg`, `res576/sheet_all.jpg`).
- **Couch sheet, LOOKED AT (mine):** no reference: the streaks go but the couch becomes a flat brown surface with straight seams, not a couch.
  With any reference photo: a recognisable brown sectional with cushions, the room reads as real; desk, monitors and plant stay in place.
  **The three references give three different couches / rooms** (grey cloth on the seat with 605 and 622, a clean seat and a red flat thing
  with 515; the pink box turns into crumpled wrappers; the bright blob is kept as a glowing light). No photo exists from this viewpoint, so
  "right couch or not" cannot be said. Agent only (not looked at by me): `sheet_controls.jpg`, `res576/` (at 1024 x 576 the invention differs again).
- **Control (walk stop 0, a filmed position):** the model changes the picture by 6.91 (no reference) / 7.61 / 8.08 / 8.06 of 255
  (run-to-run floor 0.006 to 0.012); the good top half alone 5.47 to 7.18, brightened by about +1.6 to +4. It does not leave a good render alone.
- **Next (the honest test):** run it on the leave-one-clip-out builds (`owner_room4/leave4`, `leave2`), where real held-out photos exist, and
  score closer / not closer to the photo beside the plain render (PSNR and LPIPS, good pixels and bad pixels apart). Then decide whether
  NVIDIA Fixer (the model card names it as the commercially usable successor; needs Docker, the owner's install) is worth it. Nothing committed.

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

## Go deeper
- `docs/PLAN.md` — the approved plan: metric, evidence rules, stages, gates, the user test.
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
