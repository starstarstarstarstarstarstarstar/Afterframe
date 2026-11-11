# Afterframe — session card

**Last updated:** 2026-11-11 16:00 — seven executors running; candidates A2 built, A3 / A5 building; moving-scene lane started; still no baseline number; resume `pq-20261111-stages`.

## What it is
A research build answering one brief ("Braindance"): turn **ordinary phone footage of a place** into
something you can **walk around in a desktop browser, beyond where the camera went** — and measure,
honestly, *how far off the filmed path the result stays true*. Three deliverables: a one-command
pipeline (video → scene bundle), a browser viewer that shows what was never filmed as "not filmed"
instead of inventing it, and a benchmark ("OffPath") plus a written report of what failed.
Owner decisions (2026-11-11): one phone, nothing filmed yet · desktop browser only · the owner is the
only tester · static places first (moving scenes = measurement-only lane).

## Current state (2026-11-11 16:00 — seven executors running; candidates A2 built, A3 / A5 building; moving lane started; no baseline number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps, `STATE.json` = step status, `QUEUE.md` = the step table (01–41).
- **Still true: no number for the baseline A1 on its OWN cameras (its first garden training was on the GPU at 15:59), no
  candidate compared, PREREG is a DRAFT (not frozen), no VAL/TEST number, no moving-scene number.**
- **Running at 16:00** (sonnet executors; their files are uncommitted until each reports — do not touch them; no verdict
  75 minutes after dispatch = stop it and record BLOCKED "cap: no verdict"):
  **25** viewer round 2 (15:07; `viewer/`, `afterframe/export/`, `tools/shot_viewer.mjs`, `tools/viewer_check.py`) ·
  **31** DEV table builder (15:53; `afterframe/eval/dev_table.py`, `docs/DEV_TABLE.md`) ·
  **32** study places (15:28; `afterframe/study/places.py`; `runs/study/places/` = the real test places: **never open — the
  owner must stay blind, and so does the session that talks to the owner**) ·
  **34** user-test players (15:45; `afterframe/study/players/`, `study/web/`, `afterframe/study/server.py`) ·
  **37** candidate A5, flat-disc splats with the installed `rasterization_2dgs` (15:59; `afterframe/recon/train_a5.py`,
  `afterframe/methods/a5.py`) · **39** moving-scene lane on paper-windmill + block (15:59; `afterframe/moving/`; those two
  scenes get NO registry row) · **41** candidate A3, cameras from Depth Anything 3 in its own environment `.venv-da3`
  (15:59; `afterframe/poses/ff_da3.py`, `ff_to_sfm.py`, `afterframe/methods/a3.py`).
  A reply of BLOCKED ("jobs queued") is the expected result for 37 / 39 / 41: their trainings sit behind ~60 queued jobs.
- **Briefs written, not dispatched:** **35** `afterframe make CLIP --out DIR` (dispatch when 25 reports).
  **Not written:** 38 bundle fidelity against the export budget (after 25) · 40 a failed A1 scored as the floor (after 31) ·
  29 `tools/sealed_run.sh` + `tools/check_report.py` (after 31) · 12 outside audit + freeze (gate G1).
- **Done since the last block** — 26 honesty instrument (`17ce08a`, `docs/HONESTY_DEV.md`) · 27 candidate A2 = stock +
  switches, built, 9 ablation jobs queued (`d8e2249`, `docs/A2.md`; only a 2,000-step wiring check exists) · 28 `run_dev`,
  one scoring path for every DEV scene, refuses a non-DEV name with exit 2 (`bc13c6a`) · 30 A1 on every DEV scene: own
  cameras by registry name, chains queued (`390b75c`, `docs/A1_DEV.md`) · 33 moving-scene data: two scenes of a THIRD-PARTY
  copy of DyCheck fetched by byte range, reader + camera check (`b1a67a2`, `docs/MOVING_DATA.md`) · 36 which candidates
  exist as packages (`c770cf0`, `docs/CANDIDATES.md`: 13 of 22 rows exist only as source repositories) · PREREG draft
  edits `ea43c74`, `ee3e65e`, `68a746d`.
- **Two findings on garden (one DEV scene, not verdicts):** the viewer's "not filmed" layer is **decorative** — it does
  not track real error (Spearman −0.019 against a 0.5 line; it greys out the sky strip, not the unseen fence and ground),
  though it lowers the false-claim rate from 0.976 to 0.779. And **the bundle the viewer ships (1.5M of 8.04M splats)
  scores 15.69 dB on the primary mask against 21.77 for the model that was scored** — what a person sees is about 6 dB
  worse than the table says. PREREG draft section 22 ("what ships is what is scored") and open slot S9 answer this.
- **PREREG draft decisions the owner may overturn:** section 14 wording (the 0.5 line is not moved) · section 21 the
  moving-scene protocol, written before any moving number · section 22 + slot S9 · section 11 seed-scene order wording.
- **Stage 2 entrants that can exist here without a cloned-repo build:** A1, A2, A3 (Depth Anything 3 from PyPI, Apache
  checkpoints only), A5 (2D splats inside the installed gsplat). A4, A6, A7 and the learned moving-scene methods are
  "unsupported here — owner permission pending" (`docs/CANDIDATES.md` section 4 says what each would unlock).
- **GPU queue at 15:59:** running `a1_garden_every8`; pending normal: `a1_garden_sector`, the A1 identity / score / report
  jobs, aloe, `reg_Church`, art and courtyard masks, two `rundev_identity_*`; pending low: ~45 (six all-image trainings →
  six mask jobs → Barn → ten `a1dev_*` → nine `a2_*` → `mvs_garden` → eleven diagnostics). 15–20 hours of work.
- **Units (all user-level):** `afterframe-gpuq` · `afterframe-sfm-fleet` (capped at 4 cores; on bonsai sector since 15:54) ·
  `afterframe-sfm-fleet2` (waits for fleet 1, then own cameras for the remaining DEV scenes at 8 cores).
  Load average 25 of 32 threads at 15:58; the production service's journal had 0 timeout / error lines since 15:30.
  At 15:30 one executor's camera run used 14 cores (load 53) — camera estimation now always runs `taskset -c 0-7 nice -n 10`.
- **Church is VAL: read only `cat runs/sfm_all/Church/result.txt`.** Same rule for every VAL scene.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around) · the authors' DyCheck release needs the owner's
  Google Drive via rclone (a third-party copy is in use, labelled so) · Tanks and Temples laser ground truth is behind a
  sign-in; Caterpillar returned 403 · the 16 user-test places (step 32 is vetting clips so the owner never sees them) ·
  one `reg afterframe … 5391` line was added to `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no Chrome.

### Next (in order) — supersedes the lists in the blocks below
1. For each report: `steps/NN.report.md` has a non-empty "Verification"; LOOK at the pictures it names; record it in
   QUEUE / STATE / HANDOFF / API. 25 → dispatch 35, write 38. 31 → write 40 and 29. 32 → PREREG section 16 branch by the
   count of usable places. 34 → section 16 wording for a player that fails to load.
2. When the A1 garden jobs finish: `tail -1 runs/a1/garden/null_identity/{every8,sector}/result.txt` (must say PASS), then
   `.venv/bin/python -m afterframe.eval.run_scene --cameras own --score-only --split sector --seed 0 --out
   runs/a1/garden/sector/seed0`, look at a strip, commit `docs/RESULTS_DEV.md`. Then
   `tail -1 runs/rundev_check/garden_identity/{on_path,off_path}/result.txt`.
3. When `afterframe-sfm-fleet2` ends: the remaining submit lines in `docs/A1_DEV.md`. Masks for aloe / art / courtyard-alt →
   tables + pictures. `mvs_garden` → the two untested `depth_mvs compare` jobs.
4. **12**: DEV table over every usable DEV scene (builder from 31), fill PREREG S1–S5, S7, S9, outside audit with `codex`,
   freeze = gate G1. Only then VAL (4 scenes: the only possible label is "underpowered").

## Earlier state (2026-11-11 15:10 — first off-path table on garden; baseline A1 queued; three executors running; no baseline number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps, `STATE.json` = step status, `QUEUE.md` = the step table (01–30).
- **The first off-path table exists (step 09, `docs/RESULTS_DEV.md`) — ONE scene, ONE seed, the weakest masks (oracle depth),
  reference cameras (a diagnostic, not the baseline).** Garden, primary mask (sector arm, observed, novelty ≥ 15°, 23 photos):
  stock 21.77 dB (22.20 with the camera nudge) · best do-nothing baseline (nearest frame through depth, ×4) 16.13 · oracle
  ceiling 28.54 · on-path guard 28.27. The stock pipeline presents 97.6% of never-filmed pixels as if filmed.
- **Still true: no number for the baseline A1 (stock on its OWN cameras), no candidate compared, PREREG is a DRAFT (not
  frozen), no VAL/TEST number.**
- **Running, dispatched 15:08** (sonnet executors; their files are uncommitted until each reports — do not touch them):
  **25** viewer round 2 (`viewer/`, `afterframe/export/`) · **26** does the "not filmed" signal track real error
  (`afterframe/eval/honesty.py`) · **27** Stage 2 candidate A2 = stock + switches (`afterframe/recon/train_a2.py`,
  `afterframe/methods/a2.py`, `tools/a2_chain.sh`). Each waits on one short high-priority GPU job; a reply of BLOCKED
  ("job queued") means: send it the job's outcome so it can finish.
- **Also running, dispatched 15:19:** **28** one scoring path for every usable DEV scene (`afterframe/eval/run_dev.py`,
  registry-driven; today's scorer only reads Mip-NeRF 360 folders). **Brief written, not dispatched (cap of 4 executors):**
  **30** the baseline A1 on every DEV scene (`prompts/30.txt`: own cameras by registry name, one chain per scene and arm).
- **Blocked on queued jobs, code committed:** 14 A1 on garden (7 jobs, list `runs/a1/garden/jobs.tsv`) · 23 masks for aloe
  and courtyard's second depth source (art's training finished 15:07, its mask job is pending) · 20 Church (VAL).
- **Church is VAL: read only `cat runs/sfm_all/Church/result.txt` (PASS/FAIL lines). Never open its logs, json or images
  before the freeze.** Same rule for every VAL scene.
- **Done since the last block** — 09 nulls + first table (`f2159d7`) · 21 video clip → chosen frames + lens estimate
  (`a40093c`; its one check missed: rotation 1.36° against a 1° line, cause open; no real phone clip tested) · 22 user-test
  design + analysis (`55a4a29`) · 24 user-test app (`3de596e`; the four arm players and the 16 places are NOT built) ·
  20 Barn (DEV) cameras: 410 of 410 photos placed, usable (`8da5d7b`) · 23 courtyard laser masks (`d3c3376`) · PREREG draft
  edits (`82d7cc5`, `929f646`, `e2ea265`).
- **Usable scenes (registry):** DEV = 7 Mip-NeRF 360 + courtyard, aloe, art, Barn · VAL = delivery_area, car, century,
  flowers (4 scenes: the only possible VAL label is "underpowered"). electro is out. Church pending.
- **Rules written after seeing data, both disclosed in PREREG section 20:** the laser see-through rule was fixed after
  courtyard's (DEV) unfiltered masks had been looked at (`e2ea265`; laser scenes lose about a third of pixels as unknown);
  step 16's report once printed three VAL check statistics.
- **GPU queue changes (this project's own queue, `tools/gpuq.py`):** a job declared "small" held 7.13 GiB and the aloe
  training beside it died out of memory → the queue now stops a small job above 3072 MiB (`727dc7d`); a third priority
  `high` for jobs under 15 minutes (`93dcc86`). The worker was restarted onto this code at 15:07 between two jobs (nothing
  was interrupted). aloe was re-queued.
- **GPU queue at 15:08:** running `dev_courtyard_oracle`; 37 pending = 1 high, 12 normal (art / courtyard masks, the seven
  A1 jobs, aloe, Church), 24 low (six all-image trainings → six mask jobs → `mvs_garden` → eleven diagnostics). Roughly
  15 hours of work.
- **Own cameras fleet** (`afterframe-sfm-fleet`): 10 of 16 done; capped at 4 cores at runtime because another project's
  tests timed out under load earlier (load 17 of 32 threads at 15:08 — raise the cap only while no executor is running).
- **Viewer, seen by eye (step 17, 7,000-step model):** layout matches the photo; the "not filmed" fade is nearly invisible;
  the snap-alignment shift control FAILS (worst 1.31 dB against a 2 dB bar — the bar stands); frame rate unknown. Step 25
  re-measures all three on the 30,000-step model.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around) · DyCheck needs the owner's Google Drive via rclone ·
  Tanks and Temples laser ground truth is behind a sign-in; Caterpillar returned 403 · ~20 candidate 360° clips need
  watching · one `reg afterframe … 5391` line was added to `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no
  Chrome (executors use playwright in the agent screen).

### Next (in order) — supersedes the lists in the blocks below
1. When 25 / 26 / 27 report: check each `steps/NN.report.md` has a non-empty "Verification" and LOOK at the pictures it
   names. 26 → move its proposed wording into PREREG section 14. 27 → its garden ablation only means anything after A1's
   numbers exist.
2. When the A1 jobs finish: `tail -1 runs/a1/garden/null_identity/{every8,sector}/result.txt` (must say PASS), then
   `.venv/bin/python -m afterframe.eval.run_scene --cameras own --score-only --split sector --seed 0 --out
   runs/a1/garden/sector/seed0`, look at a strip, commit `docs/RESULTS_DEV.md`.
3. When `refgeom_art` / `refgeom_aloe` / `refgeom_courtyard_alt` end `REFGEOM DONE <name>`: tables + pictures for aloe and
   art, courtyard laser-against-oracle agreement. When `mvs_garden` finishes: the two untested `depth_mvs compare` jobs.
4. Write and dispatch **12** (masks + A1 on every usable DEV scene, DEV table, fill PREREG S1–S5 and S7, outside audit
   with `codex`, freeze = gate G1). Then **29** `tools/sealed_run.sh` + `tools/check_report.py` (rehearsed on DEV names
   only), `afterframe make`, the user-test arm players and place-prep tool.

## Earlier state (2026-11-11 14:20 — Stage 1: four executors running; masks, ingest and viewer done on garden; no off-path number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures of finished steps, `STATE.json` = step status, `QUEUE.md` = the step table (01–22).
- **Still true: no off-path number exists, no null baseline scored, PREREG is a DRAFT (not frozen), no VAL/TEST number.**
- **Running at 14:20** (sonnet executors; their files are uncommitted until each reports — do not touch them):
  **09** nulls + first off-path table on garden (`afterframe/eval/{curves,nulls,run_scene}.py`; 13:47) ·
  **20** reference cameras for Tanks and Temples Barn (DEV) and Church (VAL) (`afterframe/poses/register_all.py`,
  `afterframe/ingest/tnt_scene.py`, two rows of `registry.py`; 14:17) · **21** video clip → chosen frames + lens estimate
  (`afterframe/ingest/video.py`; 14:07) · **22** user-test design, question generator, analysis (`afterframe/study/`; 14:17).
- **Church is VAL: read its result only with `cat runs/sfm_all/Church/result.txt` (PASS/FAIL lines). Never open its logs
  or images before the freeze.** Same rule for every VAL scene: mechanical ingest + PASS/FAIL, nothing else.
- **Done since the last block** — 07 observed/novelty masks on garden (`2e02e1e`; depth = the oracle model, the weakest
  rung) · 16 + 19 scene registry, ingest, acceptance checks (`2772a1c`, `8f2552b`) · 17 viewer: walk + collision, snap to
  a real photo, bundle command (`1cca8ef`; screenshots looked at) · 18 queue lanes (`bd9369a`) · PREREG draft edits
  (`bdade73`, `d87bccb`, `567120a`, `0e74de3`): one depth source per scene, the scene-acceptance rule, the rule for a
  scene that ships no cameras, and three disclosures in section 20.
- **Usable scenes (registry):** DEV = 7 Mip-NeRF 360 + courtyard, aloe, art · VAL = delivery_area, car, century, flowers.
  **electro (VAL) failed the fixed acceptance rule and is out** — with 4 VAL scenes the only possible VAL label is
  "underpowered: candidate ahead". Barn / Church have no cameras until step 20 reports.
- **A rule was broken once** (disclosed in PREREG section 20): step 16's report printed three VAL check statistics
  where only PASS/FAIL was allowed. No VAL image was viewed; nothing was trained or scored.
- **Viewer, seen by eye:** layout matches the photo; the "not filmed" fade is nearly invisible (still unconfirmed);
  the snap-alignment shift control FAILS (worst 1.31 dB against a 2 dB bar — the bar stands; re-check on a 30k bundle);
  frame-rate readings are not credible while the card is shared (unknown).
- **GPU queue at 14:18:** running `offpath_garden_every8` (step 09); pending normal `offpath_garden_sector`, `reg_Barn`;
  pending low, in this order: six all-image trainings → six mask jobs (`runs/dev/refgeom_jobs.tsv`) → `mvs_garden` →
  eleven diagnostics. `runs/dev/manifest.tsv` lists them.
- **Own cameras fleet** (`afterframe-sfm-fleet`, transient user unit): 9 of 16 done at 14:18. It is CPU-capped at
  runtime (8 cores since 14:19, after another project's tests timed out at load 60–100 earlier).
- **Orchestrator actions on this machine to know about:** stopped one of this project's own stereo jobs (13:37, re-queued
  low) · stopped this project's leftover viewer dev server pid 427169 (port 5391 is free) · cancelled and re-queued its
  own pending low jobs to change their order.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around) · DyCheck needs the owner's Google Drive via
  rclone · Tanks and Temples laser ground truth is behind a sign-in; Caterpillar returned 403 · ~20 candidate 360°
  clips need watching · one `reg afterframe … 5391` line was added to `~/.local/bin/dev-server.sh` · chrome-devtools MCP
  finds no Chrome (executors use playwright in the agent screen).

### Next (in order) — supersedes the lists in the blocks below
1. When 09 reports: check `steps/09.report.md` has a non-empty "Verification", read the table, look at a strip picture,
   then dispatch **14** (A1 on its own cameras; `prompts/14.txt` ready).
2. When 21 reports: fill PREREG slot S8 (lens wording). When 20 reports: record Barn; Church = PASS/FAIL only.
   When 22 reports: move its proposed wording into PREREG section 16.
3. When the six `refgeom_<scene>` jobs finish: check each log ends `REFGEOM DONE <scene>`. When `mvs_garden` finishes
   (186 files in `runs/refgeom/garden/depth_mvs`): run the two `depth_mvs compare` jobs (untested function).
4. Write and dispatch **12** (masks + A1 on every usable DEV scene, DEV table, fill PREREG S1–S5 and S7, outside audit
   with `codex`, freeze = gate G1). Then: `afterframe make` (video front half + A1 + bundle), Stage 2 brief A2, the
   user-test web app, `tools/sealed_run.sh`, `tools/check_report.py`.

## Earlier state (2026-11-11 13:40 — Stage 1: three executors running, 20 GPU jobs queued, no off-path number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** `.pq/pq-20261111-stages/HANDOFF.md` is the freshest record
  (APIs, commands, numbers); `STATE.json` = step status; `QUEUE.md` = the step table (01–18).
- **Still true: no off-path number exists, no null baseline scored, PREREG is a DRAFT (not frozen), no VAL/TEST number.**
- **Running at 13:40** (sonnet executors; their files are uncommitted until each reports — do not touch
  `afterframe/eval/refgeom*.py`, `afterframe/recon/render_depth.py`, `afterframe/ingest/`, `afterframe/eval/scene_splits.py`,
  `afterframe/export/`, `viewer/`): **07** observed mask + novelty angle on garden (started 12:56) · **16** scene registry
  + ingest for ETH3D / Nerfbusters (13:24) · **17** viewer proper: walk + collision, snap to a real photo (13:40).
- **GPU queue** (`afterframe-gpuq`, restarted 13:32 on the new code, commit `bd9369a`): `--priority low`, `--small` lane,
  `pause`/`resume`. Queued low: 18 reference-camera trainings of the Mip-NeRF 360 DEV scenes (`runs/dev/manifest.tsv`,
  submitted 13:33 by `runs/dev/submit_ref_trainings.sh`) + the garden stereo job (id in `runs/mvs/garden/job_id`).
  `gpuq.py cancel` works on PENDING jobs only.
- **13:37 — the orchestrator stopped one of this project's own jobs**: step 11's stereo run (normal priority, ~2 h, 5 min
  in, 24 complete depth maps, none truncated) was holding the queue in front of step 07's two scoring jobs. It was
  stopped by its own process group (SIGTERM, queue child pid 1636645) and re-queued low. No other process was touched.
- **Own cameras for six more scenes**: transient user unit `afterframe-sfm-fleet` (started 13:22, `runs/sfm/fleet.sh`,
  log `runs/sfm/fleet.out`; done marker `runs/sfm/<scene>/<split>/sfm.json`). At 13:39 stump ×2 and bicycle every8 were
  done. It drove the load average to ~83 and another project's tests timed out, so at 13:39 it was capped to 16 cores
  (`CPUQuota=1600%`, runtime only).
- **Done since the last block** — 02 calibration PASS (garden 27.372 dB vs published 27.32; bonsai 32.199 vs 32.06;
  `68eaf0f`) · 10 viewer spike (`caf9b22`; the "not filmed" fade has NOT been confirmed by eye) · 13 own cameras on
  garden, 161/161 registered (`3cf7f5a`; the reference is COLMAP on the same photos, so agreement was expected) ·
  15 Nerfbusters DEV/VAL scenes by byte range + Tanks and Temples Barn/Church images (`ea091b1`) · eval-code review
  (17 findings) fixed (`5ae4d64`) · 18 queue lanes (`bd9369a`) · 11 COLMAP CUDA from conda-forge + stereo depth reader
  (`4b3f1f1`; the stereo run and the mask-agreement comparison are NOT done) · 08 closed (`9fa22d5`): pose-nudge
  learning rate 0.001 recovers 101.6% of a 0.5° camera error and 101.2% of a 2° one (bar 80%); picture looked at.
  **The nudge adds 0.131 dB even on reference cameras** — it is applied to every method and the un-nudged score is
  printed beside it. The rate was chosen on garden only.
- **Sets on disk:** DEV = 7 Mip-NeRF 360 + courtyard + aloe, art + Barn (no cameras yet) · VAL = delivery_area, electro,
  car, century, flowers + Church (no cameras yet) · TEST pool = 23 names, none on disk.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit and it was not worked around) · DyCheck needs the owner's Google Drive
  via rclone · Tanks and Temples laser ground truth is behind a sign-in and Caterpillar returned 403 (VAL there =
  Church only) · ~20 candidate 360° clips need watching · step 10 added one `reg afterframe … 5391` line to
  `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no Chrome (executors use playwright in the agent screen).

### Next (in order) — supersedes the lists in the blocks below
1. When 07 reports: check `steps/07.report.md` has a non-empty "Verification", then dispatch **09** (nulls + band curves
   + first off-path table on garden; brief + addendum ready), then **14** (A1 on its own cameras; brief + addendum ready).
2. When 16 reports: fill PREREG open item S6 (which Nerfbusters pass trains) from its cited source; add the undistortion
   wording to PREREG §8. When 17 reports: look at its screenshots before recording it.
3. When the stereo job finishes (186 files in `runs/refgeom/garden/depth_mvs`): run the two `depth_mvs compare` jobs
   (HANDOFF "step 11") — the compare function is untested.
4. Write and dispatch **12** (DEV table over all DEV scenes + frozen PREREG = gate G1); then a step for Tanks and Temples
   reference cameras; then Stage 2 briefs.

## Earlier state (2026-11-11 12:38 — Stage 1 mid-flight: four executors running, data split fixed)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** `.pq/pq-20261111-stages/HANDOFF.md` is the freshest
  record; `STATE.json` says which steps are done; `QUEUE.md` is the step table (01–15 so far).
- **Running at 12:38** (sonnet executors): 02 calibration (garden 30k-step job in the GPU queue), 08 frame alignment
  + methods interface, 10 export + browser viewer spike, 13 camera estimation from training images only.
  Their files are uncommitted in the tree until each one reports — do not touch `afterframe/{methods,export,poses}/`,
  `afterframe/eval/align.py`, `viewer/` by hand.
- **Done since the last block:** `canonical_split` (commit `75b371f`) — the only source of split lists; "sector"
  holds out one arc of camera directions whose start is a hash of the scene name (garden: 161 train / 24 test in
  both kinds, zero training cameras inside the held-out arc). Step 06 (commit `d2c0ec6`): `docs/DATA_SPLIT.md`,
  `tools/fetch_data.py`, ETH3D courtyard (DEV) + delivery_area, electro (VAL) on disk with laser scans.
- **Sets today:** DEV = 7 Mip-NeRF 360 + courtyard · VAL = 2 scenes · TEST pool = 23 names, none on disk.
- **Queued, briefs written:** 07 (observed mask + novelty angle; starts when 02 reports), 09 (nulls + first
  off-path table; needs 07 + 08), 11 (second depth source), 15 (Nerfbusters DEV/VAL scenes by byte range so no
  pool image touches the disk, + Tanks and Temples DEV/VAL image sets). **Not written:** 14 (pipeline on its own
  cameras, scored beside reference-camera stock), 12 (DEV table + `docs/PREREG.md` → gate G1).
- **Still true:** no off-path number exists, no null baseline scored, no PREREG, no viewer verified by eye.
- **Waiting on the owner (nothing here blocks the queue):** the permission rule for cloned-repo builds (below);
  DyCheck needs the owner's Google Drive via rclone; Tanks and Temples laser ground truth is behind a sign-in;
  ~20 candidate 360° clips need watching to confirm 16 walkthroughs for the user test.

### Next (in order) — supersedes the list in the block below
1. Record each running step when it reports (check `steps/NN.report.md` has a non-empty "Verification"); dispatch
   07 after 02, 15 into the next free slot, 11 once 07 has submitted its oracle job, 09 after 07 + 08.
2. Write and dispatch 14 (own cameras end to end) and 12 (DEV table over all DEV scenes + frozen PREREG = G1).
3. Stage 2 bake-off briefs (A2 upward), then G2. An independent review of the evaluation code before the freeze.

## Earlier state (2026-11-11 12:25 — G0 passed, Stage 1 running from a prompt queue)
- **Work is driven by a prompt queue**: run dir `.pq/pq-20261111-stages/` (git-ignored). `QUEUE.md` = the step
  table, `STATE.json` = which steps are done, `HANDOFF.md` = what each step left for the next (APIs, commands,
  numbers), `prompts/NN.txt` = the briefs, `steps/NN.report.md` = each step's evidence. Resume with
  `/prompt-queue --resume pq-20261111-stages`. **Read `HANDOFF.md` before anything else — it is fresher than this card.**
- **G0 PASSED** (commit `6ed04f9`): our own trainer `afterframe/recon/train_gsplat.py` on the gsplat 1.5.3
  API + loader `afterframe/ingest/colmap_scene.py`. Garden, `images_4`, 7000 steps, every 8th image held out
  (24 views): PSNR 25.94 dB · SSIM 0.805 · LPIPS-vgg 0.236 (`runs/g0_garden/metrics.json`).
  This is a 7k-step run, not yet compared with a published score — that is queue step 02.
- **Eval core** (commit `8b0378b`): `afterframe/eval/{metrics,calibrate,bootstrap,splits}.py`.
  Finding: a masked perceptual score (LPIPS) is contaminated by pixels outside the mask (up to 58%); masked
  PSNR is not. Decision: LPIPS/SSIM are always computed on a composite — method pixels inside the mask, the
  real photo outside.
- **GPU job queue** (commit `7b68176`): `tools/gpuq.py`; user unit `afterframe-gpuq` **installed, enabled,
  active** (`~/.config/systemd/user/afterframe-gpuq.service`). All GPU work goes through it:
  `ID=$(.venv/bin/python tools/gpuq.py submit --name X -- .venv/bin/python -m …)`, then `… gpuq.py wait $ID`.
  It refuses to start a job while another process holds > 4 GB of VRAM (seen in tests only, not live).
- **Dispatched 12:17–12:22, results not in yet:** step 02 (calibration vs published score, garden 30k),
  step 05 (`docs/LANDSCAPE.md` + `docs/CAPTURE.md`), step 10 (export + browser viewer spike with Spark).
  Briefs written and waiting: 06 (scene sets + downloads), 07 (observed mask + novelty angle), 08 (frame
  alignment + capped test-camera refinement).
- **Not done:** no off-path number exists. No null baseline scored. No PREREG. No viewer verified. No method
  bake-off. Only one scene (garden) has ever been trained.
- **Permission rule for cloned-repo builds: NOT applied.** The owner said to add it; the classifier refused
  the edit to `~/.claude/settings.json` (2026-11-11 12:08) and it was not worked around. The owner can apply
  it by hand (the `jq` line is in the wiki page). Until then repo-only candidates stay
  "unsupported here — owner permission pending".

### Next (in order)
1. Collect steps 02 / 05 / 10; dispatch 07 + 08 (GPU via queue) and 06 (downloads).
2. Write and dispatch 09 (nulls + band curves, first off-path table on garden), 11 (second depth source),
   12 (DEV table over all DEV scenes + `docs/PREREG.md` → gate G1).
3. Stage 2 bake-off (A1 must estimate its own cameras from training images only), then G2.

## Earlier state (2026-11-11 — Stage 0 checkpoint)
- Own git repo (`git init` inside this folder; branch `main`). One commit: the Stage 0 checkpoint.
- **Environment works**: `.venv` (uv, Python 3.11.15), torch 2.14.1+cu130, **gsplat 1.5.3 from PyPI**
  (compiles its GPU code on first use against system `nvcc` 13.0 / gcc 15.2.1 — 71.7 s, then cached).
  `tools/env_check.py` prints `OK` (fixed-seed render mean 0.1460).
- **pycolmap 4.2.1 is a CPU-only wheel** (`has_cuda False`): camera estimation works, dense depth does not.
- **Mip-NeRF 360 unpacked**: 7 scenes in `data/mipnerf360/` (bicycle 194 images, bonsai 292, counter 240,
  garden 185, kitchen 279, room 311, stump 125), all load through pycolmap. Zip md5 verified.
- **Nothing trained, nothing scored, no viewer, no systemd units installed.** No number in this
  project exists yet except the environment check.
- **Blocked on the owner (does not block G0/G1):** the permission classifier refused building code from
  a cloned outside repo (gsplat `main`). Most Stage 2 / Stage 4 candidates exist only as such repos —
  see "Gotchas".

### Next (in order)
1. **G0** — write `afterframe/recon/train_gsplat.py`: our own minimal trainer on the gsplat 1.5.3
   library API (pycolmap loader, L1 + D-SSIM loss, `DefaultStrategy` densification, every-8th-frame
   hold-out). Train `garden` at `images_4`, render the held-out views, print PSNR / SSIM / LPIPS from
   torchmetrics. Read `third_party/gsplat/examples/simple_trainer.py` for reference; do not run it.
2. Calibration: reproduce one published gsplat Mip-NeRF 360 score within ±0.3 dB (look the published
   number up — do not quote it from memory).
3. `tools/gpuq.py` serial GPU queue as `systemd --user` unit `afterframe-gpuq`.
4. Stage 1: `afterframe/eval/` + `docs/PREREG.md` (frozen before any VAL/TEST number).
5. `docs/LANDSCAPE.md`, `docs/CAPTURE.md` (the owner's filming protocol).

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
- **Building/running code from a cloned GitHub repo is refused by the permission classifier**
  (denied 2026-11-11: `uv pip install --no-build-isolation -e third_party/gsplat`). PyPI installs are
  fine. Do not retry or route around it. Candidates that are repo-only (2DGS/PGSR, AnySplat,
  MapAnything, Depth Anything 3, Shape of Motion, NVIDIA Fixer, a COLMAP source build, SuperSplat
  self-host) need the owner: `! <command>` in the prompt, or a permission rule. Until then they are
  logged "unsupported here — owner permission pending", not silently dropped.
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
1. Read this card; `git -C ~/Projects/Afterframe status --short && git log --oneline | head -5`.
2. Run the environment check above (expect `OK`); `nvidia-smi` to see who holds the GPU.
3. Take item 1 under "Next". Stages and gates are in `docs/PLAN.md`; a blocked lane is recorded and
   skipped, it never stops the others.
4. At the end: new `## Current state (date — …)` block above the old one, one-line **Last updated**.
