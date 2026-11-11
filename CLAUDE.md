# Afterframe — session card

**Last updated:** 2026-11-11 16:40 — six executors running; A5 built, players built, 0 usable 360 places so far; still no baseline number; resume `pq-20261111-stages`.

> Older state blocks are auto-archived to `CLAUDE.archive.md` (by `~/.claude/hooks/card-trim.py`). Search it with grep; never read it whole.

## What it is
A research build answering one brief ("Braindance"): turn **ordinary phone footage of a place** into
something you can **walk around in a desktop browser, beyond where the camera went** — and measure,
honestly, *how far off the filmed path the result stays true*. Three deliverables: a one-command
pipeline (video → scene bundle), a browser viewer that shows what was never filmed as "not filmed"
instead of inventing it, and a benchmark ("OffPath") plus a written report of what failed.
Owner decisions (2026-11-11): one phone, nothing filmed yet · desktop browser only · the owner is the
only tester · static places first (moving scenes = measurement-only lane).

## Current state (2026-11-11 16:40 — six executors running; A5 built, user-test players built, 0 usable 360 places so far; no baseline number yet)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps, `STATE.json` = step status, `QUEUE.md` = the step table (01–42).
- **Still true: no number for the baseline A1 on its OWN cameras, no candidate compared, PREREG is a DRAFT (not frozen),
  no VAL/TEST number, no moving-scene number.**
- **Running at 16:40** (sonnet executors; their uncommitted files are theirs — do not touch; no verdict 75 minutes after
  dispatch = stop it and record BLOCKED "cap: no verdict"): **35** `afterframe make CLIP --out DIR` (16:08) · **39** moving
  lane (15:59) · **41** candidate A3 via Depth Anything 3 in `.venv-da3` (15:59) · **40** a failed A1 scored as the floor
  (16:20) · **42** 360 places, second pass (16:27; `runs/study/places/` = the real test places: **never open — the owner must
  stay blind, and so does the session that talks to the owner**) · **29** sealed run part 1: draw, gates G1–G6, hashes,
  rehearsal on DEV names only (16:34; `afterframe/sealed/`, `tools/sealed_run.sh`).
- **Brief written, not dispatched:** **38** bundle fidelity (`prompts/38.txt`; dispatch when 35 reports; it applies PREREG
  slot S9, it does not shape it). **Not written:** sealed run part 2 + `tools/check_report.py` (after 29) · a candidate table
  (A2 / A3 / A5 against A1 with the section 10 verdict; must implement slot S2: colour against colour for A5) · the study
  app's "had you seen this place before?" item and scripted pre-check · 12 outside audit + freeze (gate G1).
- **Done since the 16:00 block** — 25 viewer round 2, BLOCKED at the cap (`920dcf8`: snap bar FAIL at 0.35 dB against 2;
  grey treatment passes 1 of 3 poses; frame rate not decidable, the card was shared) · 31 DEV table builder (`017b9fc`;
  0 of 22 arms scored) · 32 360 places (`bb5c3f7`: 25 probed, 0 usable — a search cut short) · 34 study players (`41e9b34`;
  0 outside requests of 129; dropped frames 1.3–10.4% under load; arm A unchecked in the explore screen, port 5391 down) ·
  37 candidate A5 flat-disc splats (`e8f3deb`; wiring check B4 MISSED 2.48 against 3, bar not moved; no camera gradient).
- **PREREG draft additions the owner may overturn** (each written before the number it governs): section 12 a band behind
  fewer than 3 scenes ends the walk (`9dd60dd`) · section 16 the user-test branches by count of usable 360 places, and the
  fallback on the 12 two-pass captures after the sealed run (`21f520a`) · section 19 S2: a method without a camera gradient
  is headlined on "colour" and compared with A1's colour score; S9: the rule that picks the bundle's splat budget
  (0.5 dB / 60 fps) (`8f39f99`). Earlier: sections 11, 14, 21, 22.
- **CPU caps on this project's units** (set after load spikes at 15:30, 16:20, 16:37 — peak load 88 of 32 threads with 29%
  idle): `afterframe-gpuq` CPUQuota 800% + CPUWeight 20 (persistent drop-in under `~/.config/systemd/user.control/`),
  `afterframe-sfm-fleet` 400%, `afterframe-sfm-fleet2` 800%, both CPUWeight 20 (runtime). `kervyxa-verifier-worker` active,
  0 timeout / error journal lines in every check (last 16:37). Camera estimation always `taskset -c 0-7 nice -n 10`.
- **GPU queue:** ~60 jobs, 15–20 hours; high lane (≤ 900 s) exists for instruments. Never pause it to make room.
- **Church is VAL: read only `cat runs/sfm_all/Church/result.txt`.** Same rule for every VAL scene.
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around; `docs/CANDIDATES.md` section 4 says what it unlocks) ·
  the authors' DyCheck release (owner's Google Drive) · Tanks and Temples laser ground truth (sign-in; Caterpillar 403) ·
  one `reg afterframe … 5391` line was added to `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no Chrome.

### Next (in order) — supersedes the lists in the blocks below
1. For each report (29, 35, 39, 40, 41, 42): `steps/NN.report.md` has a non-empty "Verification"; LOOK at the pictures it
   names (never anything under `runs/study/places/`); record it in QUEUE / STATE / HANDOFF / API. 35 → dispatch 38.
   42 → the count and the PREREG section 16 branch. 29 → write part 2. 40 → its section 4 wording proposal.
2. When the A1 garden jobs finish: `tail -1 runs/a1/garden/null_identity/{every8,sector}/result.txt` (must say PASS), then
   `.venv/bin/python -m afterframe.eval.run_scene --cameras own --score-only --split sector --seed 0 --out
   runs/a1/garden/sector/seed0`, look at a strip, commit `docs/RESULTS_DEV.md`, refresh the DEV table
   (`taskset -c 0-3 nice -n 10 .venv/bin/python -m afterframe.eval.dev_table --manifest runs/a1/manifest.tsv --out runs/dev_table`).
3. When `afterframe-sfm-fleet2` ends: the remaining submit lines in `docs/A1_DEV.md`; masks for aloe / art / courtyard-alt.
4. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit with `codex`, freeze = gate G1.
   Only then VAL (4 scenes: the only possible label is "underpowered").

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
