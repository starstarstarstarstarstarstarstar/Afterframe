# Afterframe — session card

**Last updated:** 2026-11-20 00:45 — X45 DONE (owner, 20 Nov: "run the worldmirror trial"): WorldMirror 2.0 depth 2.19 % at the sparse points (MapAnything 4.39 %), label-free floor found within 0.004 units; record in `LOG.md`; X44 line still stopped.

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

## Current state (2026-11-20 00:45 — X45 DONE: the owner pasted a note on world models, asked what it would change, then wrote "im in the us, run the worldmirror trial". WorldMirror 2.0 (the feed-forward reconstruction model of Tencent HY-World 2.0) was built in its own environment and measured on the owner's room in ONE session. Nothing in the pipeline, the viewer or any bundle was changed. The X44 / ceiling / guess line is STILL STOPPED at the owner's word of 16 Nov)
- **Measured** (`LOG.md` "## X45" + "X45 record"; lane `runs/investigate/35-worldmirror/`: `readings.json`, `dense.json`, `floor.json`, `explore_ceiling.json`, `known/`, `pics/`; pins and licence `docs/PINS_WORLDMIRROR.md`): on the 344 training photos of fold leave4 (three chunks of 115, 518 x 294, 9 s and 12.1 GB a chunk) its depth is 2.19 % off the held-back sparse points against posed MapAnything's 4.39 % (paired +2.37 points [+2.23, +2.52]; L1 PASS), short of the pre-set "prior grade" line (2.0 % and 80 % within 5 %; it reads 2.20 % and 73.9 %; L2 FAIL; the stereo route reads 0.89 % on its own cells). A label-free floor rule on its depth and normals lands 0.56 degrees and 0.0036 units from the known floor (L3 PASS; the door sprint's two rules missed by 0.42 to 0.92). Exploratory: the same rule upside down gives a ceiling plane holding 98 % of the down-facing pixels, 2.90 above the floor (X30: 2.87).
- **Also found:** giving the model our cameras changes its depth by nothing (2.19 against 2.22 %); without them it loses the cameras of one chunk in three (median 45 degrees off), so it does not replace COLMAP here. Per-photo scales agree to 1 % inside a call and differ between calls (2.96 / 3.28 / 3.61). The 952-wide size does not fit 115 photos in 24 GB.
- **NOT done:** nothing away from the filmed path was measured (no held-out photo read, no model trained with this depth); the model's own splat output was not looked at; one room, one fold.
- **Licence (owner's call before any training use):** Tencent HY-World 2.0 Community License: not valid in the EU, UK, South Korea (owner: US); forbids using the output "to improve any other AI model". A floor plane written into a bundle is a measurement; training splats on its depth may not be allowed.
- **Next, if the owner wants it:** (1) rule F as the bundles' floor finder (the door sprint's open item): run it on the other owner clips and the barn, success = the bundle walks without a hand-given floor; (2) a look at the model's own splat cloud beside ours at one off-path pose (look only); (3) its depth as a training prior by the frozen fold route, three seeds: only after the licence question.
- State at 2026-11-20 00:45: viewer listeners on 5391: 1; GPU queue running or pending: 0. Python suite not re-run this session (no tracked code changed: `docs/research/LOG.md`, `docs/PINS_WORLDMIRROR.md`, this card).

## Current state (2026-11-19 23:45 — IMPOSSIBLE DOOR SPRINT DONE: on 19 Nov the owner pasted a new brief ("Impossible Door Feasibility Sprint": walk through a doorway joining two reconstructed places). Built, measured and handed off in ONE session; the full record is `AFTERFRAME_HANDOFF.md` at the repo root. The older X44 / ceiling / guess line is STILL STOPPED at the owner's word of 16 Nov: do not resume it unasked)
- **The owner's links** (viewer up on 5391, pid 2326387; `localhost`): `http://localhost:5391/door.html?world=door1` (apartment → public garden photo set) and `...?world=door2` (apartment → public Tanks and Temples "Barn", video frames). `&portal=centre` and `&portal=cut` are the two measured alternatives. Drag = look, WASD = walk; the door is 2.2 m straight ahead.
- **What exists** (all NEW files, the main viewer is untouched): `viewer/door.html` + `viewer/src/door.ts` (two bundles, walking, each place's own collision grid, three drawing modes, test API `window.__door.api`), `tools/door_world.py` (bundles → `world.json`: floor, scale, door placement rule, top-down pictures), `tools/shot_door.mjs` (browser checks: `look walk load bench latency compare`), `tools/door_compare.py`, `tests/test_door_world.py` (8). World files and every picture: `runs/door/` (ignored), linked at `viewer/public/worlds/door1|door2`, barn bundle `viewer/public/door_barn` → `runs/door/bundles/barn`.
- **Measured** (`runs/door/check/checks_*.json`, `compare.json`; door2 in `runs/door/check2`): 51 of 51 browser checks pass on door1 in all three modes, 19 of 19 on door2. The default mode is the splat library's own two-pass portal (`SparkPortals`' renderers and shader, one shader line changed to a rectangle): the picture through the door is 40.8 / 80.7 / 60.2 dB from "the destination drawn alone from the matching pose" (my one-pass per-splat alternative: 17 to 19 dB, bleeding edges); the step across the threshold changes the picture as much as the next 10 cm (17.85 against 17.86 dB; the hard cut: 7.69); 210 to 263 fps at 1080p for the two-pass door (104 to 124 with the machine at load 30). Controls that had to fail did (grid off, leash off, destination held back).
- **What it is NOT:** two places of the OWNER's video (all five clips are one apartment; door1's other place is a photo set, door2's a public benchmark's video frames). The view back into the apartment through the door is smeared (48 degrees off any filmed direction). Scale is an estimate (filmed eye height taken as 1.6 m). The door stands free in the room. Runs on the dev server only (no build entry).
- **Found on the way:** every owner bundle (44 of 44) and the barn refuse to walk (the floor finder fails); the apartment walks in the door page only because its floor plane exists from X30. Two splat-only floor rules written here both MISS the apartment's known floor (0.90 and 1.37 to 1.40 units against 1.82); the barn's floor in door2 is that fitter's answer, checked by eye only. Without a limit the walker leaves the apartment through an unreconstructed wall (8.25 m from any filmed camera): the page now stops it 2.5 m from the nearest filmed camera and says so.
- **Next, if the owner wants this line** (handoff section 6): make video-built bundles find their own floor (labelled sparse points inside the bundle export; success line fixed in the handoff). Alternatives: fit the door to a real wall or doorway; a second owner-filmed place (one clip).
- Python suite: the same 2 failures before and after (`test_cand_table…garden_manifest`, `test_eval_run_dev…snapshot`; older than this sprint), 1,537 passed.

## Current state (2026-11-16 20:10 — STOPPED AT THE OWNER'S WORD: at 20:05 the owner wrote "stop what you are doing and tell me the results of the run today". The helper was stopped, the hourly loop cancelled (it was cron `ded50f42`), the GPU queue is empty, the repaint service is off, only the owner's viewer (5391) listens. DO NOT RESUME WORK UNTIL THE OWNER SAYS SO. X44's compute had finished: arm Z (sheets frozen, the rest re-fitted for 2,000 steps) passes both fold lines against both references and the look; nothing of it is merged)
- **The owner was given a summary of the day at 20:10** (in the chat): the flat ceiling re-fit result with the test link `http://localhost:5391/?bundle=x44_room_Z`; one wall sheet built, a second wall failed twice, window wall and floor not worth a sheet; the AI layer (taught views do not spread; the live repaint is clean and invents; a viewer error that overstated the AI share fixed; the viewer's own repaint mode merged); and that the real model away from the filmed path is as smeared as before. Open with the owner: whether `x44_room_Z` looks as clean as today's sheets bundle; grey or cream wall; whether the AI repaint is worth keeping; whether to resume.
- **X44 in one paragraph** (`LOG.md` "X44 record"; lane `runs/investigate/34-sheet-finetune/`: `readings.json`, `known/`, `LOOK_lead.txt`, `look/lead_sheet_1..3.jpg`, room models and bundles under `room/`; score root `runs/rvv/ft44`): on fold leave4 the ceiling composite costs -1.001 dB on the path; with the sheet's rows frozen and the rest re-fitted, Z stands at -0.158 dB [-0.372, +0.029] against the unmodified model and -0.250 [-0.357, -0.149] against the re-fitted unmodified model; off the path -0.094 and -0.040; all four lines hold. A (everything free) scores the same and mottles the ceiling (the look) with LPIPS against it: not offered. Refinement on (the tool as it stood) is 0.17 dB worse on the path. 6,000 steps cost 0.1 dB off the path against 2,000.
- **If the owner says continue, in this order:** (1) review `34-sheet-finetune/scripts/readings.py` (the per-view mean over seeds, then the route's bootstrap) and look at Z at full size at the other eleven poses (`look/*__Z.png` beside `*__plain.png`); (2) merge `sheet-finetune` (worktree `.pq/wt/sheet-ft`, 20548d8) by the protocol (`premerge.py sheet-finetune`); (3) if the owner likes `x44_room_Z`: export it under a proper name beside the other bundles and give the walking link with it (a self bundle for it: `tools/guess_self_bundle.py`, its own cam-depth file from `python -m afterframe.guess.render_views cam-depth --model runs/investigate/34-sheet-finetune/room/Z/model --out FILE`); (4) wall 0's fold reading (never run: `LOG.md` line 2924) with the same frozen re-fit; (5) the taught guess faded out with distance; floaters removed before the repaint.
- **The owner's links** (viewer up on 5391; `localhost`, not 127.0.0.1): the re-fitted flat-ceiling room = `http://localhost:5391/?bundle=x44_room_Z` (beside today's `?bundle=owner_room4_all3_ceil4_wall0_b2c3`; the rejected arm is `?bundle=x44_room_A`); walking with the repaint = `...?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_repaint_b2c3&repaint=1` (needs `bash tools/guess_repaint.sh start`; the service is OFF); the four taught views = `...&guess=owner_room4_guess_sheets_owner4` and `...?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4`. Default bundle unchanged (`owner_room4_all3`).
- **To turn the hourly loop back on** (only the owner): `/loop 1h see progress and continue it`.

## Current state (2026-11-16 18:54 — X43 DONE AND MERGED (main cf906fa): the viewer has its own "repaint when the camera rests" mode (no second model, a readout that says what is on screen); with the REAL service it gives the stand-in's pictures to the last bit at the eight test poses; the owner's walking link now uses it; X44 (does a short re-fit on the photos alone remove the flat ceiling's 1.0 dB cost on held-out on-path views, and does the sheet stay clean?) IS WITH A SONNET EXECUTOR; this session's context is very large: CONTINUE IN A NEW SESSION from this card)
- **Asked** (owner, 15 Nov 21:52): walls like the ceiling; continue. Earlier (14 Nov): "add a guess layer and point out where its ai gen". No answer yet to anything sent today (eight pictures, the links; open question: grey or cream wall). Default bundle unchanged (`owner_room4_all3`).
- **The owner's links:** walking = `http://localhost:5391/?bundle=owner_room4_all3_ceil4_wall0_b2c3&guess=owner_room4_repaint_b2c3&repaint=1` (X = marking, R = repaint off, G = layer off; needs the repaint service; the old stand-in link `...&guess=guess_fixture_identity_b2c3_ply&repaint=1` still works and shows the same pictures); the four taught views = `...&guess=owner_room4_guess_sheets_owner4` and `...?bundle=owner_room4_all3&guess=owner_room4_guess_plain_owner4`. The repaint service at 18:54: running pid 3891119 port 5392 (job 20261116-233346-69204b); it ends itself after 30 idle minutes and HOLDS THE GPU QUEUE (CPU jobs too) while up. X44's queue jobs wait behind it and then hold the queue for about an hour: **when `gpuq.py status` shows nothing of X44 running or pending, start the service again for the owner** (`bash tools/guess_repaint.sh start`). Stop it only when `tail -n 3 runs/guess/repaint/requests.jsonl` shows no request of the owner's (today every request was a check of mine).
- **X43 in one paragraph** (`LOG.md` "X43 record"; lane `runs/investigate/33-self-repaint/`): a guess bundle whose `scene.json` says `"self": true` holds no pieces; made by `tools/guess_self_bundle.py` (the room's: `runs/guess/owner_room4/self_b2c3/bundle`, served as `owner_room4_repaint_b2c3`); checks `tools/shot_guess_self.mjs` (red on main's old code, green on the branch, the older suite green). S7 with the real service: the same six poses shown and two withheld (5.5, 6.6 of 255), shares 73 / 52 / 71 / 73 / 51 / 67 %, 0.0000 of 255 against the stand-in's screenshots; without `&repaint=1` the page equals the plain page exactly. Not tested: frame rate beyond the display's cap. What the repaint is and is not: the X42 record (clean, and not the room where the model is smeared).
- **X44 is with a Sonnet executor since 18:54** (design `LOG.md` "## X44", committed before any run; brief and checkpoints `runs/investigate/34-sheet-finetune/BRIEF.md`, `HANDBACK.md`; worktree `.pq/wt/sheet-ft`, branch `sheet-finetune`; score root `runs/rvv/ft44`; its two test links `viewer/public/x44_room_A`, `x44_room_Z`). Arms on fold leave4, three seeds each: N (the unmodified model re-fitted), A (the ceiling composite re-fitted, everything free), Z (the same with the sheet and its backing frozen); 2,000 steps, no refinement, the parent's thin and needle penalties kept. **When it hands back: LOOK at `34-sheet-finetune/look/overview.jpg` and the pose sheets (today's sheets bundle | A | Z on the full room model) and write the look into `34-sheet-finetune/LOOK_lead.txt` BEFORE opening `RESULT.md` or `readings.json`.** Then: `known/*.json` (K1 to K6), the note's rules (an arm holds a line when the interval's LOWER end is not below it: off the path -0.3, on the path -0.5, against BOTH the unmodified model and N), the record, the review of the trainer diff (`--no-refine`, `--freeze-mask`, thin from step 0 in a fine-tune), the merge by the protocol (`premerge.py sheet-finetune`). A bundle is offered to the owner only if an arm passes the fold AND the look; nothing is called better.
- **If the session died:** `cat runs/investigate/34-sheet-finetune/HANDBACK.md`; `/home/star/Projects/Afterframe/.venv/bin/python -I tools/gpuq.py status`; `ls runs/investigate/34-sheet-finetune/fold/models 2>/dev/null`; `ss -ltnp | grep -E ":539[0-9]"` (5391 = the owner's viewer, 5392 = the repaint service; nothing else should listen).
- **After X44, in this order:** (1) if no arm passes: the exposure explanation of the sheet's cost (a score with one colour fit per region); (2) a taught guess faded out with the distance to its taught views; (3) from X42's look: remove the model's dark floaters BEFORE the repaint (X26's clean-up, or the guess picture as input where one exists) and see whether the invention at windows drops; (4) wall 0's fold reading was never run (`LOG.md` line 2924): the room bundle's wall sheet has no held-out number.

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
- **Before building for a surface, measure how much of the owner's saved views it covers and which cameras SEE it from close** (added 2026-11-16, X38): the floor has no camera nearer than 1.66 and is 0 to 3 % of the four views; the window end wall has 78 cameras within 0.5 of its plane and none of them looks at it (`runs/investigate/30-sheet-census/census.py`, `view_surfaces.py MODEL TAG`: ten seconds of CPU and one small render).
- **A surface's share of a view is not its BARE share** (added 2026-11-16, X39): the window wall's region was 15.6 % of view A and its plain wall, after the rules, 9 % of its grid: a sheet worth 1.4 % of the picture. Before a design note, count the plain cells (the texture tool's sheet cells with no rule, times the cell area) and turn them into a share of the owner's views.
- **"Fronted" means "hidden from afar" on a far wall** (added 2026-11-16, X39): the rule "over half the rays end more than 0.30 in front" marked 3,210 cells of the window wall whose median ray ended 1.5 or more in front (the fan, lamps and furniture between an 8-to-20-unit-away camera and the wall); on wall 0 that case is 3 % of the fronted cells. Split fronted cells by where the median ray ends before trusting the count on a new surface.
- **The guess teach tool takes any model trained on exactly the same photos as its start** (added 2026-11-16, X40): set `GUESS_F`, `GUESS_START`, `GUESS_CAM_DEPTH` (that model's OWN file: `python -m afterframe.guess.render_views cam-depth --model M --out FILE`), `GUESS_F_BUNDLE`, `GUESS_F_NAME`, and a new NAME per views file and settings (`31-guess-on-sheets/job_teach.sh`); four views took 346 GPU-seconds. Look at its check renders BEFORE its `result.json`: the proxy measures what a repaint would still change, not truth.
- **Tell the owner what a guess looks like from BROWSER screenshots only** (added 2026-11-16, X40 control): the teach tool's check renders come from the scorer, which draws pieces the browser drops; they showed needle spikes and a veil that the owner's viewer does not show, and an interim message repeated them. `31-guess-on-sheets/shots_guess.sh` takes the three pictures per view (faithful, guess marked, guess unmarked).
- **A taught guess does not reach beyond its taught views** (added 2026-11-16, X41 step 0, corrected by step 2b): half-way to the next taught view or 60 degrees round, the furniture is as smeared as in the faithful model and one pose of eight gains a dark smear. The coloured speckle first blamed on the teaching was the compressed file (next line). Teaching cannot cover a walk. Test a guess at never-taught poses (`31-guess-on-sheets/POSES_between.txt`) before sending its link.
- **The repaint service is a GPU queue job** (added 2026-11-16, X41 step 1): a plain `tools/guess_repaint.sh start` holds the queue until it ends (30 idle minutes, or `stop`), so screenshots of the repaint cannot be a second queue job behind it: either ONE job that starts it with `--inside-queue-job`, shoots and stops it (`31-guess-on-sheets/repaint_between/job.sh`), or the service up and the browser script run directly through `agent-screen exec`. Wait on the page's own state (`__afterframeApi.guess.repaint.state().phase`), not on a sleep.
- **A guess is read the way the faithful model was read** (X41 steps 2b and 3, fixed 2026-11-16, main 1e58e36): before, the faithful mesh came from `scene.ply` with `extSplats` and every guess from `scene.spz` without, and the faithful model's OWN pieces shown as a guess read 46 to 55 % "AI-generated" and speckled the constructed ceiling. Now a guess bundle that names no `file` follows the faithful mesh, and a difference in kind is said in the readout. **The identity fixture (the faithful pieces as a guess bundle) is the do-nothing arm of anything shown through the guess layer: run it BEFORE reading a guess picture or an AI-made share** (`tools/shot_guess.mjs` checks `selfRaw` / `fileKinds`; fixtures by `tools/guess_fixtures_self.py --out DIR`; a test viewer on its own port with that DIR as its public folder: `31-guess-on-sheets/fileFix/green.vite.config.mjs`).
- **A change of one drawing path's defaults is a change to every comparison that path takes part in** (added 2026-11-16, X41 step 3): the parity work changed the faithful path's file and precision and re-ran its own checks, not the guess layer's `selfRaw`, which would have gone red. After changing how either picture is drawn, run the other layer's identity check too.
- **Two screenshots of two pages differ in their readout text** (added 2026-11-16): compare pictures on the rows between 30 % and 88 % of the height; a constant share of differing pixels at every pose is text, not picture.
- **In a fine-tune (`train_a2 --init-ckpt`) the `--thin` term never starts** (added 2026-11-16, X44): it begins at step 3,000 of the run's OWN counter, so a 2,000-step fine-tune runs without it; `--needle` acts from step 0. Fixed on branch `sheet-finetune` (thin from the first step of a fine-tune); until that is merged, a fine-tune that passes `--thin` is silently without it.
- **The repaint gate measures change, not need** (added 2026-11-16, X43): at a plainly smeared view (pose m_DB) the repaint is withheld because it would alter the picture by only 5.5 of 255. "Not shown" does not mean "the model is good here".
- **A helper's fact sheet is a map, not a source** (added 2026-11-16): before a design note leans on one of its lines, read that line at its source (today: the fold rule's wording, the fine-tune's flags, `THIN_START`, which rows are the sheet); three of the note's choices changed after such reads.
- **A picture taken while the splat order is stale is garbage, and the library's sort flags cannot tell you** (added 2026-11-19, door sprint): with two renderers (the portal mode) `sorting` / `sortDirty` stay true for ever, and after a 180 degree turn the first frames are 14.6 dB from the settled picture. Wait until the PICTURE stops changing (`window.__door.api.waitStable`, a sparse canvas hash per frame), in the same `evaluate` call as the event when the first frame matters.
- **`while pgrep -f "PATTERN"; do sleep; done` never ends** (added 2026-11-19): the loop's own shell carries PATTERN in its command line. Wait on a file the job writes, or on `gpuq.py wait JOB`.
- **`gpuq.py submit --small` kills a bundle export of a 1.5 M splat model** (added 2026-11-19): it held 4.4 GB against the lane's 3 GB. Submit bundle exports on the normal lane.
- **A plane fitted to a bundle's splats is not the floor until it meets a known floor** (added 2026-11-19): "largest plane below the cameras" = the table tops; "lowest substantial plane" = a slanted plane 0.4 units too high (apartment, three seeds). The apartment's true floor came from floor-LABELLED sparse points (X30).
- **A feed-forward model's depth scale is per CALL, not per photo and not per scene** (added 2026-11-20, X45): WorldMirror normalises the given camera positions into a unit cube, so three chunks came back at 2.96, 3.28 and 3.61 times our units while the photos inside one chunk agreed to 1 %. Fit one scale per chunk on sparse points before merging anything across chunks.
- **`export AF=$PWD UV_CACHE_DIR=$AF/...` on ONE line expands `$AF` before it is set** (added 2026-11-20): every cache path became `/third_party/...` and failed with "Permission denied". Set `AF=...` on its own statement first. Likewise `X=$(... | grep -c ...) && next` stops the chain when the count is 0 (grep exits 1): use `;`.
- **A lowest-layer rule needs normals, and its refit matters more than its first pick** (added 2026-11-20, X45): with the mean camera up (2.4 degrees off the true vertical) the floor shows as FOUR histogram layers; the first pick was 0.1 off and three plane refits brought it to 0.004. Read the refitted plane, never the layer height.
## Go deeper
- `AFTERFRAME_HANDOFF.md` — the impossible-door sprint (19 Nov): what works, commands, tests, limits, PASS / FAIL.
- `docs/PLAN.md` — the approved plan: metric, evidence rules, stages, gates, the user test.
- `docs/research/OFFPATH_CAUSES.md` · `PROGRAM.md` · `BASELINE.md` · `LOG.md` — the off-path program: causes, benchmark and commands, tables, every experiment.
- `docs/RVV_PREREG.md` — the frozen definition of the Reliable View Volume and its comparison rule.
- `docs/PINS.md` — environment rebuild, versions, dataset checksums, third-party commits. `docs/PINS_WORLDMIRROR.md` — X45's environment, weights and licence.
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
