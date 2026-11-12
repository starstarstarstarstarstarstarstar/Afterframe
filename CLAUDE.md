# Afterframe — session card

**Last updated:** 2026-11-11 22:55 — owner's clip: raw AND honest view looked at (honest view greys out 69 % of it); 55b recorded (arm A cannot load); 55c / 52f / 61 running; nothing frozen.

> Older state blocks are auto-archived to `CLAUDE.archive.md` (by `~/.claude/hooks/card-trim.py`). Search it with grep; never read it whole.

## What it is
A research build answering one brief ("Braindance"): turn **ordinary phone footage of a place** into
something you can **walk around in a desktop browser, beyond where the camera went** — and measure,
honestly, *how far off the filmed path the result stays true*. Three deliverables: a one-command
pipeline (video → scene bundle), a browser viewer that shows what was never filmed as "not filmed"
instead of inventing it, and a benchmark ("OffPath") plus a written report of what failed.
Owner decisions (2026-11-11): one phone, nothing filmed yet · desktop browser only · the owner is the
only tester · static places first (moving scenes = measurement-only lane).

## Current state (2026-11-11 22:55 — 55b recorded: arm A of the user test cannot load; three executors running: 55c, 52f, 61)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **Running (all sonnet, dispatched 22:44, cap 23:44; no hand-back by 23:59 = TaskStop + BLOCKED "cap: no verdict"):**
  - **55c** (main; port 5398): arm A served by the study server itself (`/players/a/app/` from `viewer/dist-study`,
    `/bundles/<id>/`), the viewer posts ready / error / stop_key in study mode (`study=1`) and hides its readout; X forwards
    the stop key; why X does not start at the clip's first camera. On hand-back LOOK at `runs/study/prep/aloe/shots/{A,X}.png`.
  - **52f** (worktree `.pq/wt/pq44`, branch `pq52-sealed-recipe`, fast-forwarded to `5547d5f`): NARROWED to the driver side:
    one chain stage per (scene, method, seed), seeds from the frozen recipe's `seeds` field, per-seed failure markers,
    exit code 41 = "own cameras failed" -> `<run>/camera_failures.json`, tokens `{seed}` `{render_dir}` `{runs}`,
    `meta_core` seed, `docs/SEALED_RUN.md:139`. Made-up stages only. Merge with `afterframe-merge` (run its tests on MAIN too).
  - **61** (main; GPU through the queue): AnySplat (MIT tag; comparator only) in `third_party/envs/anysplat`; every run-time
    fetch listed BEFORE the first run, source code never fetched by the package, jobs offline; B1 on garden.
- **55b recorded done-with-findings** (`0c4997d`; its five pictures were looked at): V 12/12 and X 12/12 load, **A 0/12**
  (`prep.VIEWER_URL` = `http://127.0.0.1:5391/`, a dev server that answers on `localhost` only; and the explore page hears
  its own origin only while the viewer posts nothing). X does not start at the clip's first camera. The readout strip of
  the viewer would be on the participant's screen. Cost of preparing one place: 1,369.97 s (x 12 = 4.57 h, a lower bound:
  7,000-step rehearsal model). The "stop screen is dark, not red" line is NOT a defect: the brief's word was wrong (the
  page shown after a stop is the app's own, dark by design; `explore.html`'s `#300` layer is under it).
- **The owner's clip, second look (22:50):** three more pictures in `runs/make/owner_passA/shots/` (`6_`, `7_`, `8_…_honest.png`,
  state in `shots_honest.json`): the honest view flags **69.3 %** of the splats as "not filmed" (`fadedShare` 0.6925). At the
  first filmed camera it turns most of the picture grey, INCLUDING parts the raw view shows correctly, and it leaves black
  streaks at one side untouched; 10 spacings forward it keeps a smeared region as "filmed". So on this clip the layer is
  neither a clean mask of the bad parts nor harmless: a finding, no number (no held-out photo of this place exists).
  The one-off scripts are in the session scratchpad (`shot_owner.mjs`, `shot_owner_honest.mjs`); `tools/shot_viewer.mjs`
  still cannot reach the 15:09 server (it answers on `localhost`, not `127.0.0.1`).
- **PREREG §11 (draft, `656e8de`, 22:45):** in the sealed TEST run a method's seeds are fixed in the frozen recipe (A1
  [0,1,2]; the VAL-selected candidate [0,1,2]; a method that rides along [0] with the `one seed:` label); no stage chooses
  seeds from a score, because the renders are hashed once before scoring. FOR THE OWNER to accept or change.
- **Not written:** **52i** (after 52f): `sealed_recipe.json` + the four REAL stage commands + a source rule for set
  `mipnerf360_extra` (`registry.py:225`, `normalise.py:265`) · the **A3m chain** (hash check of the DINOv2 hub folder +
  offline first) · **52h** rehearsal on ONE DEV scene, then ONE opus re-review before the freeze.
- **For the owner (added now):** the seeds rule above · whether X must start at the clip's first camera (55c reports why
  it does not) · re-film (landscape, light, half speed, no bare wall filling the frame) and whether the 40 s clip was pass A.
- **Seals at 22:38:** 0 tags · PREREG DRAFT · 0 freeze / sealed lines · 0 sealed run folders · 23 pool names, 0 on disk ·
  extra zip absent · production journal 0 bad lines in 30 min.

### Next (in order) — supersedes every list below
1. Hand-backs of 55c, 52f, 61: `pq_record.py --check NN`, look at every picture, record; merge 52f (`afterframe-merge`).
2. Write and dispatch 52i; then the A3m chain brief; then 52h.
3. `cat runs/ref_noise/garden/result.txt` when it exists -> ONE of the two sentences in `docs/REF_NOISE.md`.
4. Standing follow-ups: as item 5 of the 22:30 list below. Then **12**: DEV table, PREREG slots, outside audit, freeze = G1.

## Current state (2026-11-11 22:30 — the owner's first clip is in the pipeline; the first cloned-repository candidate passes its camera check; 52d / 59b / 52g on main; 55b running)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **THE OWNER'S CLIP (first own footage, arrived 22:20):** `data/owner/passA/IMG_1052.MOV` (copied unchanged from `~/Downloads`,
  sha256 `aa7db3da…7942`; 40.07 s, 1080 x 1920 PORTRAIT, 30 fps, SDR). The owner said only "check downloads for .mov": it was
  TREATED AS PASS A and the owner was told so (if it was meant as pass B it is no longer unseen).
  - `tools/afterframe make data/owner/passA/IMG_1052.MOV --out runs/make/owner_passA --steps 30000 --seed 0 --max-frames 150`
    (rerun the SAME line to go on): frames 150 kept, two warnings (sharpness 0.30 of the sharpest tenth, line 0.5; portrait) ·
    cameras **70 of 150 placed** (picked-frame indices 0-28, 107-139, 142-149: the middle 21 s lost; the frames there pass close
    to bare white walls and are motion-blurred) · the baseline's own search 69 of 70 · model job `20261112-032305-be68bc`
    (high priority) RUNNING at 22:28.
  - **Result (22:35, LOOKED at):** model done (30,000 steps, 1,447,606 splats, peak 2.34 GiB, wiring check passed: 34-39 dB on
    trained frames, NOT a quality number), bundle done (`scene.spz` 30 MB); 6.8 min of recorded work for 0.67 min of footage.
    Linked as `viewer/public/owner_passA` (untracked); the owner opens `http://localhost:5391/?bundle=owner_passA` (the vite
    server from 15:09, pid 2326387, answers on `localhost` only, NOT on 127.0.0.1: `tools/shot_viewer.mjs` cannot reach it;
    the one-off script used is in the session scratchpad). Five screenshots in `runs/make/owner_passA/shots/` (raw view):
    at the first filmed camera the filmed portrait strip is recognisable and sharp, with smears and black to both sides of
    it; 10 camera spacings forward (2.7 m, 5.8 spacings from the nearest filmed camera) it is smeared and dark; 10 spacings
    aside (14.6 from any filmed camera) only streaks on black. The viewer says `canWalk: false` ("No floor was filmed here:
    flying"). No number exists for this scene: that needs held-out photos (pass B, after the freeze). The honest view (H) was
    not looked at.
  - **Privacy:** the clip shows the owner's home. No picture or description of it in the wiki, a report, a commit or any outside
    service; executors are told to stay out of `data/owner/` and `runs/make/owner_passA` unless a brief needs it.
  - The owner was advised to re-film: landscape, every light on or daylight, half the walking speed, never a bare wall filling
    the frame. Pass B and the tape sheet still stay on the phone until the freeze hash is reported.
- **On main** (HEAD `01240dd`):
  - 52d (`d339cc7`, merged by fast-forward `c0db452`): `registry.dev_only(name, tool)`; no folder glued from a scene name
    (guard test `tests/test_sealed_place_guard.py`, 8 allow-list groups). Two orchestrator fixes were needed on the combined code:
    the guard lists one line of 59b's table (`<scene>/<method>` is a LABEL in a refusal, not a path; `e06d383`), and
    `dev_table.refuse_non_dev` now refuses a TEST id for every row BEFORE `reg.dev()` reads a DEV scene's state file (`01240dd`;
    two 52d tests failed ONLY on the main checkout, where `runs/sfm_all/Barn/gate.json` exists: the worktree has no `runs/`, so
    a "refuses before any file is opened" test proves less there). Open: `afterframe/ingest/checks.py` (9 lines) and
    `tools/bundle_budget.sh`, `tools/ref_capped_chain.sh` are unguarded (listed in the guard, with the reason).
  - 59b (`b8c4157`): sealed table + converter follow PREREG on seeds (`a1` {0,1,2}; scene value = mean over seeds; failed seed =
    floor; one-seed candidate labelled `one seed: …`) and on a scene with no counting image (absent and listed; a hole still
    refuses). 81 tests pass (rerun by the orchestrator). It changed one assertion in `tests/test_sealed_gates.py` (not on its list).
  - 52g (`9d3fd3d`): `tools/fetch_partial_zip.py` has no command line; layout-blind reader for `mipnerf360_extra` (made-up zips only).
  - 60 (`6543cff`): **MapAnything, Apache checkpoint ("A3m")**, the first candidate built from a cloned repository:
    `third_party/map-anything` (commit in `docs/PINS_MAPANYTHING.md`), env `third_party/envs/mapanything`,
    `afterframe/poses/ff_mapanything.py` writes the same .npz as `ff_da3.py`. Garden, 161 training photos, one pass (19.1 s,
    16.65 GiB): B1 rotation median 1.516 deg, max 3.65 (bar 5, PASS) · B2 6 of 6 (DA3: 4 of 6) · B3 intrinsics ratio 0.9285.
    One scene, camera checks only, no model trained, no verdict. The B2 picture was looked at and agrees.
    **OPEN before any chain:** its package fetched DINOv2 source (branch main, unpinned, 4.6 MB) through `torch.hub` at run time
    into `third_party/cache/torch/hub/` (content hash in `docs/PINS_MAPANYTHING.md`): a chain must check that hash and run
    offline. K8 (the two existing environments untouched) is shown by file times, not by before / after freezes. Its B1
    reference is A1's `sector` folder (161 photos); `docs/A3.md`'s B1 row is 24 photos.
  - PREREG §13 (draft; `dbbdc0f`, `e44a1dc`): A3m named as a candidate of its own, at 22:24, before it trained a model or had a
    score; it enters no table before the hub source is hash-checked and its runs are offline.
- **Running:** **55b** (sonnet, main, started 22:24, cap 23:24; ports 5398 / 5391): the rest of step 55's rehearsal on the
  prepared place aloe (`place aloe: ready` since 22:20): rehearsal manifest, precheck 3 loads per arm, one screenshot per arm,
  cost table, the stop screen on a real place. On its hand-back LOOK at its PNGs under `runs/study/prep/aloe/shots/`; put no
  picture or description of aloe anywhere. art's model job `…f64eb2` is still pending (low priority).
- **Not written (all three executor slots but one are free):**
  - **52f** (now unblocked): `sealed_recipe.json` + the four REAL stage commands. Must include: per-seed failure markers
    `<set/scene>:<method>:<seed>` in the driver's chain stage (today seedless: the table refuses them) · `"seed"` in
    `run_dev.meta_core` (`run_dev.py:215`) · which stage decides a candidate's seeds 1 and 2 · a source rule for set
    `mipnerf360_extra` (`registry.py:225` and `normalise.py:265` raise "layout never read") · a separate
    one-entry-per-failed-camera-run record (NOT step 47's patch) · fix the stale `docs/SEALED_RUN.md:139`.
  - **A3m chain** (a copy of A3's, only the camera model swapped; hash check + offline first) · **61** AnySplat (MIT) in its own
    environment, with the lessons of step 60 (run-time fetches: set `TORCH_HOME` / `HF_HUB_OFFLINE`, list every `torch.hub` /
    `from_pretrained` call BEFORE the first run) · **52h** rehearsal on ONE DEV scene, then ONE opus re-review before the freeze.
- **For the owner to decide (nothing here was decided for them):** every item of the 22:08 and 21:15 blocks, plus: A3m as a
  candidate of its own (one more comparison against A1) · the unrequested DINOv2 fetch (inside the project, hashed) · whether
  the 40 s clip was pass A · `check_report.py` cannot trace a `one seed:` label (printed untagged).
- **Seals at 22:28:** 0 git tags · PREREG "DRAFT — not frozen" · 0 `freeze` / `sealed_*` ledger lines · 0 sealed run folders ·
  23 TEST-pool names, 0 on disk · `360_extra_scenes.zip` absent.
- **Machine at 22:28:** load 11.1 of 32 threads · `afterframe-gpuq` and `kervyxa-verifier-worker` active; production journal 0
  bad lines in 30 min · queue 1 running (`make_owner_passA_model`), 48 pending · the 59b executor was stopped by the
  orchestrator after its hand-back (leftover timers kept re-sending its report).

### Next (in order) — supersedes every list below
1. The owner's clip: finish `make`, open it in the viewer, LOOK, report to the owner (see above).
2. 55b's hand-back: `pq_record.py --check 55b`, look at its PNGs, record.
3. Write and dispatch 52f; then the A3m chain brief and 61 (AnySplat); then 52h.
4. `cat runs/ref_noise/garden/result.txt` when it exists → ONE of the two sentences in `docs/REF_NOISE.md`.
5. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM`) · frame-rate bench · bundle budget →
   slot S9 · uncited numbers (482 / 82) · an own-camera A1 courtyard model · `codex` audit on a scrubbed export · full pytest
   sweep once at queue end (run it on the MAIN checkout: data-dependent tests prove less in the worktree).
6. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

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
