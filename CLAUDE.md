# Afterframe — session card

**Last updated:** 2026-11-11 20:15 — TEST door on main; garden off-path 21.92 dB (one scene); 53 / 54 / 56 running; resume `pq-20261111-stages`.

> Older state blocks are auto-archived to `CLAUDE.archive.md` (by `~/.claude/hooks/card-trim.py`). Search it with grep; never read it whole.

## What it is
A research build answering one brief ("Braindance"): turn **ordinary phone footage of a place** into
something you can **walk around in a desktop browser, beyond where the camera went** — and measure,
honestly, *how far off the filmed path the result stays true*. Three deliverables: a one-command
pipeline (video → scene bundle), a browser viewer that shows what was never filmed as "not filmed"
instead of inventing it, and a benchmark ("OffPath") plus a written report of what failed.
Owner decisions (2026-11-11): one phone, nothing filmed yet · desktop browser only · the owner is the
only tester · static places first (moving scenes = measurement-only lane).

## Current state (2026-11-11 20:15 — sealed-TEST door is on main; first OFF-path baseline number exists (one scene); three executors running; sealed recipe being wired on a branch)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps, `STATE.json`, `QUEUE.md` (steps 01–59), `prompts/NN.txt` = briefs.
- **What exists as a number:** baseline A1 on its own cameras, garden (DEV), one seed: OFF-path 21.92 dB against 15.75 for the
  best do-nothing baseline; ON-path 28.27 (n=24) (`a458e71`, `docs/RESULTS_DEV.md`, `docs/DEV_TABLE.md`: 2 of 22 arms scored).
  Descriptive only: one scene, one seed, no verdict. **What does not exist:** a second scene, any candidate compared, any
  VAL / TEST number. PREREG is still a DRAFT (0 git tags).
- **The TEST door is on `main`** (`7dac254`, fast-forward at 20:01, after an opus review said FIX FIRST with 6 findings and
  step 44b fixed them: 32 tests, 14 of 14 mutations killed). It opens only for code running from the run folder's clean clone
  of THIS repository at the freeze commit, for a scene this run's seed drew (recomputed from the ledger). Rule b4 decided
  STRICT (after a `sealed_refused` line the run is shut; a rerun is a new logged folder) — the owner may overturn.
  Its stated limit: a process with the owner's file permissions can forge a whole frozen repository, and the door does not
  stop a download tool that is not `tools/fetch_data.py`. An independent re-review of the 44b fixes is still owed before the freeze.
- **Capped reference check on garden: FAIL** (0.2317 dB against the 0.10 line fixed before the run; `0dab55c`,
  `docs/REF_CAPPED.md`). By PREREG §3 (draft) aloe is "not scoreable: no reference geometry". The line is not moved; only the
  owner may overturn the rule, before the freeze.
- **Running at 20:15** (sonnet; no report by the cap = stop it, record BLOCKED "cap: no verdict"): **53** viewer walk mode
  (cap 20:59, port 5396) · **54** geometry against the courtyard laser (cap 20:59) · **56** "not filmed" signal v2 on garden
  (cap 21:13). Their uncommitted files in the main checkout (`viewer/`, `afterframe/export/`, `afterframe/eval/honesty2.py`,
  `tools/shot_viewer.mjs`, tests) are theirs — do not touch.
- **Briefs written, not dispatched (three executors at most):** **58** reference repeatability on garden · **57** user-test
  stop screen + sitting lock (port 5397) · **55** "prepare one place" by one command (port 5398; only after 53 reports) ·
  **52** sealed recipe part 1, ONE folder rule (worktree, below) · **59** sealed TEST table + report skeleton (main, new
  files only). **Not written:** 52b renders to files + scoring from files · 52c stage commands, preflight, scrubbed
  environment · 52d fetch loose ends + a real-recipe rehearsal on one DEV scene.
- **Worktree `.pq/wt/pq44`** now holds branch `pq52-sealed-recipe` (cut from main `4a14fff`, `.venv` is a symlink to main's).
  One executor at a time there. Merge to main only after its touched tests pass on main's tree and the nine modules import
  (the protocol used for the door). `isolation: worktree` cuts from `~/Projects` here — never use it.
- **PREREG draft additions since 19:00 (the owner may overturn each):** §15 geometry measures and the 5 mm thinning
  (`6edcad4`, `afcc333`) · §16 a stop after exploring has started, and what V / X / A are built from on a two-pass capture
  (`ab6a184`, `763fd12`) · §17 the four camera path ids a report picture may carry (`4a14fff`).
- **Machine at 20:12:** load 60.6 of 32 threads · GPU 12,160 MiB, 91% · `afterframe-gpuq`, `afterframe-sfm-fleet2`,
  `kervyxa-verifier-worker` active; 0 timeout / error / failed / unreachable production-journal lines since 20:00 ·
  queue: 1 running (`rundev_noise_on_path_r2`), 62 pending.
- Everything under "Waiting on the owner" in the 19:00 block still stands. VAL rule unchanged: Church = only
  `cat runs/sfm_all/Church/result.txt`; `runs/study/places/` never opened.

### Next (in order) — supersedes the lists in the blocks below
1. On each report (53, 54, 56): `steps/NN.report.md` has a non-empty "Verification"; LOOK at the pictures it names; record
   in QUEUE / STATE / HANDOFF (at its 120-line cap: replace, do not append) / API. Then dispatch, as slots free: 52 (in the
   worktree), 58, 57, 59, and 55 after 53.
2. After 52: merge main into the branch inside the worktree, touched tests there, fast-forward main, import smoke; then
   write 52b, 52c, 52d from the "Draft plan" in HANDOFF / QUEUE rows.
3. `tail -1 runs/rundev_check/garden_identity_repeat{2,3,4}/on_path/noise.txt` (no file yet at 20:12) → three numbers into
   `docs/RUN_DEV.md`; the identity FAIL line is not rewritten. Confirm the aloe chain ended `REFUSED: capped reference not trusted`.
4. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM` through gpuq; logs end
   `CAND DONE`) · `afterframe/poses/sfm.py:97` only when fleet2 is idle · frame-rate bench when the card is idle · bundle
   budget → slot S9 · uncited numbers (482 / 82) · `codex` audit on a scrubbed export · full pytest sweep once at queue end.
5. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

## Current state (2026-11-11 19:00 — first baseline number exists (on-path only); off-path training re-running; sealed-TEST door built on a branch, under review; one executor running)
- **Resume with `/prompt-queue --resume pq-20261111-stages`.** In `.pq/pq-20261111-stages/`: `HANDOFF.md` = freshest record,
  `API.md` = signatures and numbers of finished steps (and "orchestrator notes 18:40"), `STATE.json`, `QUEUE.md` (steps 01–52).
- **What exists as a number:** baseline A1 on its own cameras, garden (DEV), ON-path: 28.27 dB (n=24). `docs/DEV_TABLE.md`:
  1 of 22 arms scored. **What does not exist:** A1 OFF-path on any scene (the number the project is steered by), any
  candidate compared, any VAL / TEST number. PREREG is still a DRAFT (not frozen).
- **Why off-path is late:** garden's first off-path training died out of memory beside 3,694 MiB of other processes (five
  of them this session's executors' test runs). PREREG §4 draft rule (`423bd3e`): above 3,072 MiB of listed company = the
  machine's failure, re-run, not counted. Re-run `a1_garden_sector` (`20261111-223141-063600`) was on the card at 19:00;
  `a1_score_sector` (`…-12d1bc`) follows. §20 (`e198e51`) discloses that the message's list undercounts (about 4,490 and
  5,210 MiB unnamed in the two failures seen); the line is not moved. Its identity check: PASS (0.00026 dB against 0.01).
- **Running at 19:00:** step **50** capped all-images trainer for the evaluator (sonnet, since 18:28, waits on
  `k3_capped_gate` [high]; no verdict by 19:43 = stop it, record BLOCKED "cap: no verdict") · an opus reviewer attacking
  branch `pq44-test-door` (read-only; answers `MERGE AS IS` / `FIX FIRST` / `REDESIGN`).
- **Step 44, the TEST door: built, NOT merged.** Branch `pq44-test-door` `68597f0`, worktree `.pq/wt/pq44` (cut from
  `42706cc`; tests there run with main's `.venv/bin/python`). A sealed scene opens only on evidence: frozen PREREG + tag +
  clean tree, this run's draw record in the ledger, a real pool name. No flag. **Do not merge until the review is answered
  AND the touched tests pass on main's tree** — the branch edits `registry.py`, `sfm_dev.py`, `refgeom_scene.py`,
  `run_dev.py`, which ~66 queued jobs and `afterframe-sfm-fleet2` import. Sealed part 2b (step 52: recipe commands,
  `sealed_table`, `Camera path ids:` line, report skeleton) is not written and goes on that branch. A first attempt landed
  in a worktree of `~/Projects` (wrong repo, nothing written); `isolation: worktree` cuts from the parent repo here —
  make the worktree by hand with `git worktree add`.
- **Done since 16:40:** 29 sealed driver, gates G1–G6, rehearsal (`a1b691d`; real tree: `REFUSED G1`) · 35 `afterframe make`
  (`56c7117`; walk mode goes black on a downward-looking clip) · 37 A5, 41 A3, 39 moving lane: built, jobs queued · 38 bundle
  budget (`dcb33a4`: the shipped 1.5M rule loses 6.05 dB on garden; frame rate VOID, card shared) · 40 floor tool (`6b2b15f`) ·
  42 360 places, second pass (`70bc34a`: **0 usable of 36** → section 16: "P: not testable", V / X / A on the 12 two-pass
  captures after the sealed run) · 43 + 51 candidate table (`087b8b3`, `490d8b4`; every arm pending) · 45 report checker +
  `docs/REPORT_FORMAT.md` (`6ac0f0d`, `0a1ff96`; refuses RESULTS_DEV with 482 uncited numbers, HONESTY_DEV with 82) ·
  46 user-test items, sitting lock, scripted pre-check (`82d929d`) · 47 failures recorded as failures (`350c6ad`) ·
  48 candidates on a second DEV scene, courtyard, by one command (`713fd0a`; 6 jobs queued, scoring goes through an
  untested shim) · 50 capped trainer built, jobs queued (`f73b360`).
- **Findings that are not verdicts:** `run_dev` identity on garden ON-path FAILS by 0.0018 dB over a 0.01 bar fixed
  before the run (`5ca6315`; one same-path repeat differed by 0.0040; three repeats queued; the FAIL line is not
  rewritten) · moving lane, two third-party-copy DyCheck scenes: showing the nearest moment's frame scores BELOW the
  mean-colour floor on both, per-frame depth re-projection above it; "ignore motion" baseline still queued (`fef741b`).
- **PREREG draft additions the owner may overturn** (each dated before the number it governs): §1 / §4 / §13 sealed-walk
  details, "produces no model", commercial-use reading (`2d44a02`) · §13 one entrant per candidate (`a708d4c`) · §4
  out-of-memory rule (`423bd3e`) · §3 capped all-images model, 6,000,000 ceiling chosen knowing both counts (`ad5982d`) ·
  §16 user-test branches (`21f520a`) · API.md "orchestrator notes 18:40": A3's one-time gate job does not count toward a
  scene's 60 GPU minutes; minutes compared to 2 decimals.
- **Executor contract additions:** a step runs only its own test files (full sweep once, at queue end) · never signal a
  test run, not even your own (the permission system refused such kills in this session and in three executors) · a run
  that does not need the card starts with `CUDA_VISIBLE_DEVICES=` · hand-off block → `API.md`, one entry in `HANDOFF.md`.
- **Machine at 19:00:** load 31.5 of 32 threads · GPU 19,912 MiB, 100% · `afterframe-gpuq` (CPUQuota 800%, CPUWeight 20),
  `afterframe-sfm-fleet2`, `kervyxa-verifier-worker` active; 0 timeout / error / failed production-journal lines since
  18:47 (one database-unreachable line at 17:18, the same message as 18 lines in the 09:00 hour) · ~66 jobs pending.
- **Church (VAL): `result.txt` says "USABLE yes". Read only `cat runs/sfm_all/Church/result.txt`.** Same for every VAL scene.
  `runs/study/places/`: never open (owner and this session stay blind).
- **Waiting on the owner (none of it blocks the queue):** the permission rule for cloned-repo builds (the `jq` line is on
  the wiki page; the classifier refused the edit, not worked around; `docs/CANDIDATES.md` section 4) · the authors' DyCheck
  release (owner's Google Drive) · Tanks and Temples laser ground truth (sign-in; Caterpillar 403) · leftover full-suite
  pytest runs the permission system would not let anyone here stop (check `pgrep -af "pytest tests"`) · `study/web/explore.html`
  needs a "stop after ready" report (outside step 46's edit list) · the outside `codex` audit sends the evaluator code
  to another vendor (approved in the plan; to be run on a scrubbed export without the card, `.pq/` or `runs/`) ·
  one `reg afterframe … 5391` line in `~/.local/bin/dev-server.sh` · chrome-devtools MCP finds no Chrome.

### Next (in order) — supersedes the lists in the blocks below
1. Reviewer's answer on `pq44-test-door` → fixes by a new executor IN `.pq/wt/pq44`, re-test, import smoke on main's tree;
   merge only then; then write and dispatch step 52 on that branch.
2. When `a1_garden_sector` + `a1_score_sector` finish: read `runs/a1/garden/sector/seed0/scores.json`, LOOK at a strip,
   rebuild the table (`CUDA_VISIBLE_DEVICES= taskset -c 0-3 nice -n 10 .venv/bin/python -m afterframe.eval.dev_table
   --manifest runs/a1/manifest.tsv --out runs/dev_table`), commit `docs/RESULTS_DEV.md` + `docs/DEV_TABLE.md`. Then
   `tail -1 runs/rundev_check/garden_identity_repeat{2,3,4}/on_path/noise.txt` → three numbers into `docs/RUN_DEV.md`.
3. Step 50's report → the garden known-answer check decides whether aloe may use the capped model (PREREG §3).
4. Step 47 / 48 follow-ups: `afterframe/poses/sfm.py:97` patch only when fleet2 is idle · a first training failure stays
   "pending" → re-submit once · courtyard candidate logs must end `CAND DONE`; a job that exits 3 "waiting for A1" is
   resubmitted (`bash tools/cand_scene.sh CAND courtyard ARM` through gpuq) · `failure_cause` must print the unnamed
   memory share (PREREG §20).
5. Later: viewer round 3 (walk mode, `explore.html` stop-after-ready) · frame-rate bench when the card is idle · bundle
   budget on other DEV scenes → slot S9 · step 49 early `codex` audit on a scrubbed export · remaining submit lines in
   `docs/A1_DEV.md` when fleet2 ends · full pytest sweep once at queue end · **12**: DEV table over every usable DEV
   scene, fill S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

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
