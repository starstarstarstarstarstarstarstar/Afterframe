# Afterframe — session card

**Last updated:** 2026-11-11 22:30 — owner's first clip in the pipeline (70 of 150 frames placed; model training); MapAnything passes its camera check; 52d / 59b / 52g on main; 55b running; nothing frozen.

> Older state blocks are auto-archived to `CLAUDE.archive.md` (by `~/.claude/hooks/card-trim.py`). Search it with grep; never read it whole.

## What it is
A research build answering one brief ("Braindance"): turn **ordinary phone footage of a place** into
something you can **walk around in a desktop browser, beyond where the camera went** — and measure,
honestly, *how far off the filmed path the result stays true*. Three deliverables: a one-command
pipeline (video → scene bundle), a browser viewer that shows what was never filmed as "not filmed"
instead of inventing it, and a benchmark ("OffPath") plus a written report of what failed.
Owner decisions (2026-11-11): one phone, nothing filmed yet · desktop browser only · the owner is the
only tester · static places first (moving scenes = measurement-only lane).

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
  - **Next for it:** when the job is done rerun the line (bundle stage), `ln -s $PWD/runs/make/owner_passA/bundle
    viewer/public/owner_passA`, `~/.local/bin/dev-server.sh start afterframe`, open `http://localhost:5391/?bundle=owner_passA`,
    LOOK (screenshots on the path, a step aside, past the edge) before any claim, then tell the owner what the picture shows.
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

## Earlier state (2026-11-11 22:08 — renders-to-files scoring, the score-file glue and the pre-draw check are on main; three executors running: 59b, 52d, 52g)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **On main** (HEAD `b176b2f`, fast-forward 21:57):
  - 52b (`723bef9`): renders are written as 16-bit PNG files and hashed; scoring reads files only and loads no model
    (`afterframe/eval/render_files.py`; `run_dev --render-only --renders-out DIR` / `--from-renders DIR`). Largest PSNR
    difference against the old in-memory path 0.000212 dB (bar 0.001, not moved).
  - 52c (`d634e97`): `afterframe/sealed/score_file.py` (scorer's `scores.json` → the table's `score.json`) and
    `driver.finish` → table → report → `tools/check_report.py`; a failed finish is exit 32.
  - 52e (`d55c28a`): a preflight before the draw (exit 31, nothing drawn, nothing written); each stage gets an environment
    built from the short list `ENV_KEEP` (names kept / set / dropped in `<run>/env.json`, a dropped value written nowhere);
    gate G3 refuses an untracked `.py` / `.pth` in the launching checkout (exit 13).
  - 55 (`1f686bf`): `afterframe/study/prep.py` (`place`, `manifest`), 14 tests; BLOCKED "job queued" (see below).
- **Running (sonnet; cap 60 min; no hand-back 15 min after the cap = TaskStop + `pq_record.py NN blocked "cap: no verdict"`):**
  - **59b** main, started 21:55: the sealed table and the converter follow PREREG (draft) on seeds (`a1` needs {0,1,2}; a
    scene's value = mean over seeds; a failed seed counts as the floor) and on a scene with no counting image (absent from
    that number and listed; a hole still refuses). Its uncommitted files in main:
    `afterframe/sealed/{driver,report,score_file,table}.py`, `tests/test_sealed_{score_file,table,seeds}.py` — do not touch.
  - **52d** worktree `.pq/wt/pq44` (branch `pq52-sealed-recipe`, `5324a2a` at 22:01, dirty), started 21:57:
    `registry.dev_only(name, tool)` and no folder glued from a scene name. Edit nothing in that worktree while it runs.
  - **60** main, started 22:12 (cap 23:12): the FIRST candidate built from a cloned repository (MapAnything, Apache checkpoint, "A3m"):
    clone `third_party/map-anything`, environment `third_party/envs/mapanything`, `afterframe/poses/ff_mapanything.py` writing
    the same .npz as `ff_da3.py`, then A3's known answer B1 on garden through the GPU queue. Nothing trained, nothing scored.
    Plain downloads only (clone, packages, one checkpoint). It may hand back BLOCKED "job queued".
- **Done since the 22:08 block was written:** 52g (`9d3fd3d`): `tools/fetch_partial_zip.py` has no command line any more (any
  arguments: one REFUSED line, exit 2; checked by hand); `fetch_mipnerf360_extra` finds a scene's folder by exact name at depth
  <= 1 and refuses when it is not unique; the role check comes before any reader is made; 46 tests pass (rerun by the
  orchestrator). Open: `afterframe/ingest/registry.py:225` and `normalise.py:265` still raise "layout never read" for that set
  (a drawn extra scene would be fetched but not scored: a line for 52f); `docs/SEALED_RUN.md:139` is stale (fix after 52d
  merges); `fetch_nerfbusters` leaves `_extract` behind when a scene folder already exists.
- **After 52d hands back:** `git -C .pq/wt/pq44 merge --no-edit main`, touched tests there,
  `python3 ~/.claude/skills/afterframe-merge/premerge.py pq52-sealed-recipe`, fast-forward main, import + refusal smokes,
  status SEALS. The worktree has no `viewer/node_modules` (git-ignored): `tests/test_study_prep.py` fails there with
  FileNotFoundError unless a temporary link to main's `viewer/node_modules` is made, and removed after the run.
- **Step 55 resume:** when gpuq jobs `20261112-023841-04e590` (aloe bundle) and `…f64eb2` (art model) are done, run the
  commands in `steps/55.report.md` (X cut, entry, precheck, 3 screenshots, the 12-place manifest). Look at the pictures;
  put no picture or description of aloe / art into a reply, a report or the wiki.
- **Not written:** 52f (`sealed_recipe.json` + the four REAL stage commands; take 59b's Gaps: per-seed failure markers, the
  seed in `meta`, which stage decides a candidate's seeds 1 and 2; a separate one-entry-per-failed-camera-run record, NOT
  step 47's patch) · 52h (a real-recipe rehearsal on ONE DEV scene, then ONE opus re-review before the freeze).
- **For the owner to decide (nothing here was decided for them):** every item of the 21:15 block, plus: 52b's seal is
  "hash the files, then score the hashed files" (GPU renders are not bit-identical; 16-bit rounding could flip a pixel whose
  alpha is near 0.5) · the finish runs the launching checkout's code · 52e's preflight checks only `{code}/` tokens · an
  untracked `.py` in the checkout stops a real launch (exit 13) · 55: the aloe clip is 26.5 s against the 180 s explore
  clock, and there is no recognition item for aloe / art.
- **Still missing from the owner:** pass A footage of a place per `docs/CAPTURE.md` · optional: `hf auth login`; a Google
  sign-in for the Tanks and Temples laser pack. (The permission rule is no longer missing: see "Gotchas".)
- **Seals at 22:01:** 0 git tags · PREREG "DRAFT — not frozen" · 0 `freeze` / `sealed_*` ledger lines · 0 sealed run folders ·
  23 TEST-pool names, 0 on disk · `360_extra_scenes.zip` absent.
- **Machine at 22:01:** load 11.7 of 32 threads · GPU 6,759 MiB, 95% · `afterframe-gpuq` and `kervyxa-verifier-worker` active,
  `afterframe-sfm-fleet2` inactive; production journal 0 bad lines in 30 min · queue 1 running (`refgeom_bonsai`), 53 pending ·
  garden reference seed-noise result (step 58): no file yet.

### Next (in order) — supersedes every list below
1. Hand-backs of 59b, 52d, 60: `pq_record.py --check NN`, read `steps/NN.report.md`, record. 52d: the merge protocol above.
2. Write 52f (after 59b + 52d are on main) and dispatch it; then 52h.
2b. Candidates from cloned repositories, one own environment each, in this order: 60 MapAnything-Apache (running) → name the
   entrant "A3m" in PREREG §13 (draft) BEFORE it has a score, then its chain (copy of A3's, only the camera model swapped) ·
   61 AnySplat (MIT; not written) · then Shape of Motion (moving lane), an A7 wildcard, Fixer (its README wants docker: not
   installed). The plan gives each candidate 3 hours of integration; past that it is logged "unsupported here" with the error.
3. Step 55 resume · `cat runs/ref_noise/garden/result.txt` when it exists → ONE of the two sentences in `docs/REF_NOISE.md`.
4. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM`) · frame-rate bench when the card is
   idle · bundle budget → slot S9 · uncited numbers (482 / 82) · an own-camera A1 courtyard model for the geometry instrument ·
   `codex` audit on a scrubbed export · full pytest sweep once at queue end.
5. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

## Earlier state (2026-11-11 21:15 — the sealed-scene folder rule and the user-test stop screen are on main; three executors running: 55, 52b, 52c)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **On main since 20:46** (HEAD `b7eafc4`): step 52 ONE folder rule `registry.place(name, kind)` (fast-forward, merge `edfe468`; after it
  `run_dev --name eth3d/kicker` and `--name nosuchscene` print `REFUSED: … is not a registered DEV/VAL scene`, exit 2, nothing written) ·
  step 57 user-test stop screen (`50e6356`; its six pictures were looked at and agree with the report) · `756cc7b` test K8 of the geometry
  instrument no longer reads the live `runs/` folder (it failed in a checkout without `runs/`; both answers are now pinned) ·
  `docs/RUN_DEV.md` identity repeats (`b7eafc4`).
- **Running (sonnet; no hand-back by the stop line = TaskStop + `pq_record.py NN blocked "cap: no verdict"`):**
  - **55** "prepare one place" by one command, main, port 5398, started 21:01, stop line 22:16. Its uncommitted files in main:
    `afterframe/study/prep.py`, `tests/test_study_prep.py`, `docs/STUDY_PREP.md` — do not touch. On its hand-back: look at its pictures,
    and put NO picture or description of aloe / art into a reply, a report or the wiki (the owner is the test's only participant).
  - **52b** renders written to files and hashed before a scoring stage that loads no model; worktree `.pq/wt/pq44`, branch
    `pq52-sealed-recipe` (`ecf27b3` at 21:11, dirty), started 21:01, stop line 22:16. Edit nothing in that worktree while it runs.
  - **52c** the scorer's `scores.json` → the sealed table's `score.json` (`afterframe/sealed/score_file.py`), and `driver.finish` →
    table → report → `tools/check_report.py`; main, made-up scores only, started 21:12, stop line 22:27. New exit code 32 = failed finish.
- **After 52b hands back:** merge main into the branch inside the worktree, touched tests there,
  `python3 ~/.claude/skills/afterframe-merge/premerge.py pq52-sealed-recipe` (smoke line needs `--out <scratch>`), fast-forward main,
  import + refusal smokes, status SEALS. 52b and 52c touch different files (52c: `afterframe/sealed/driver.py`, `score_file.py`, sealed tests).
- **Sealed recipe, what is still not written:** 52d (R3 in the pure path helpers + the name-built folders listed in `steps/52.report.md`) ·
  52e (the four stage commands with the render stage before the manifest, preflight, scrubbed environment) · 52f (fetch loose ends + a
  real-recipe rehearsal on one DEV scene) · then ONE opus re-review of the 44b door fixes before the freeze.
- **For the owner to decide (nothing here was decided for them):** PREREG §4 (draft) says a scene with no counting image is "absent from
  that number and listed", while the sealed table refuses such a scene's score file ("no number is computed around a hole") — 52c pins the
  converter and reports the mismatch · step 59's report drops the freeze sha / rerun / drawn-list lines the old skeleton had (52c moves
  them to `RUN_RECORD.md`) · step 57: Ctrl+Shift+P is Firefox's private-window key; no stop path from `x.html` / the A viewer; no
  "try again" button; it edited `log.py` and `players/common.js` outside its list · everything listed for the owner in the 20:46 block.
- **Seals at 21:11:** 0 git tags · PREREG "DRAFT — not frozen" · 0 `freeze` / `sealed_*` ledger lines · 0 sealed run folders · 23 TEST-pool
  names, 0 on disk · `360_extra_scenes.zip` absent.
- **Machine at 21:11:** load 28.6 of 32 threads · GPU 8,668 MiB, 98% · `afterframe-sfm-fleet2` finished at 21:00 (Result=success, now
  inactive) · `afterframe-gpuq` and `kervyxa-verifier-worker` active; production journal 0 bad lines in 30 min · queue 1 running
  (`dev_kitchen_oracle`), 56 pending · garden reference seed-noise result (step 58): no file yet.

### Next (in order) — supersedes every list below
1. Hand-backs of 55, 52b, 52c: `pq_record.py --check NN`, read `steps/NN.report.md`, look at every named picture, record. 52b: the merge
   protocol above. Then write 52d (worktree) and 52e; one slot may take the camera-record patch below.
2. **Do NOT apply step 47's proposed `afterframe/poses/sfm.py:97` patch as written** (checked 21:14). It would write an `sfm.json` with 0
   registered images after ONE run that found no reconstruction, and the floor rule's E1 (`afterframe/eval/floor_dev.py`; PREREG §4 draft,
   case (a): fewer than 3 photos placed) would then accept that single run, where case (b) demands "no reconstruction … in two separate
   runs". If a permanent record is wanted it is a SEPARATE file (one entry per failed run) that only E3 reads; design it inside 52e, where
   the sealed run's camera stage and its retry are written. Fleet2 is idle, so nothing else blocks it.
3. `cat runs/ref_noise/garden/result.txt` when it exists → ONE of the two sentences in `docs/REF_NOISE.md`.
4. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM`) · frame-rate bench when the card is idle ·
   bundle budget → slot S9 · uncited numbers (482 / 82) · an own-camera A1 courtyard model for the geometry instrument · `codex` audit on a
   scrubbed export · full pytest sweep once at queue end (the slow batch-B files were not rerun after the step 57 re-merge).
5. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

## Earlier state (2026-11-11 20:46 — four run-helper skills exist; steps 52 / 53 / 54 / 56 / 59 done, 58 waits on a queued job, 57 running; the step 52 branch is tested but NOT yet on main)
- **Resume with `/prompt-queue --resume pq-20261111-stages`**; first command `bash ~/.claude/skills/afterframe-status/status.sh`.
- **Skills written this session** (`~/.claude/skills/afterframe-{status,record,brief,merge}/`, see "Resume protocol"): use them instead of
  hand-typed checks. `<run>/WATCH.txt` lists queued result files; the status prints their last lines.
- **Step 52 (ONE folder rule, `registry.place(name, kind)`) is on branch `pq52-sealed-recipe`** (worktree `.pq/wt/pq44`, `d6dc05c` = main
  merged in, clean). Merged-tree tests: batch A exit 0; batch B (`test_eval_run_dev`, `test_eval_floor_dev`, `test_geometry`,
  `test_moving_methods`, `test_ref_state`, `test_eval_dev_table`) still running at 20:45. **Not fast-forwarded.** If this session ended first:
  `python3 ~/.claude/skills/afterframe-merge/premerge.py pq52-sealed-recipe` and follow its protocol from step 2.
- **New numbers since 20:15** (all DEV, descriptive, one scene each, no verdict):
  - 54 geometry instrument, courtyard: the laser scored as its own method F 0.9724 / 0.9997 / 1.0000 at 1 / 2 / 5 cm (bar 0.99 at 5 cm);
    the all-images model F 0.0226 / 0.0508 / 0.1328: a finding, nothing tuned; no second check yet separates model from instrument.
  - 56 "not filmed" signal v2, garden half B: V3+V4 Spearman -0.725 (texture-free -0.645) against the fixed -0.5 line; it tracks
    "how wrong", not "never filmed"; S5 is decorative on garden (`docs/HONESTY_V2_DEV.md`).
  - 53 viewer: "up" and ground from evidence; aloe `walk: false` → fly mode with a notice; the snap check still FAILS (0.35 dB).
  - Identity repeats (same program, on-path): 0.00399 / 0.004167 / 0.014005 / 0.011918 dB — the on-path identity FAIL (0.01179, bar 0.01)
    is no larger than what one program shows against itself. Verdict not rewritten, bar not moved (`docs/RUN_DEV.md`, edit uncommitted).
  - 58: aloe prints "not scoreable: no reference geometry"; its chain ended `REFUSED: capped reference not trusted` (queue log `…7f0fc1`);
    garden seed-noise job `20261112-013213-38045e` pending → `cat runs/ref_noise/garden/result.txt`, then ONE of the two sentences in `docs/REF_NOISE.md`.
  - 59 sealed TEST table + report skeleton on main (`72db4c6`), tested on made-up scores only.
- **Running:** 57 user-test stop screen (sonnet, started 20:38, cap 21:38, stop line 21:53, port 5397). Its uncommitted files in main
  (`afterframe/study/`, `study/web/`, `tests/test_study_stop.py`, `tools/shot_stop.mjs`) are its own — do not touch.
- **Briefs waiting:** 55 (main, port 5398, after the 52 merge) · 52b (worktree, after the merge; it LISTS what step 59's `score.json` lacks,
  changes no schema). **Not written:** 52c (stage commands, preflight, scrubbed environment, the `score.json` writer, `driver.finish` →
  `table.main` / `report.main`, R3 in the pure path helpers, the name-built folders listed in `steps/52.report.md`) · 52d.
- **Decided by the orchestrator since 20:15 (the owner may overturn each):** step 44's tests on the pure helpers stay, R3 enforced at
  `registry.place` and the CLI mains · S4 `_open_` in PREREG = no verdict label in the TEST table · the table reads `state.txt`, then `state.json`.
- **Seals at 20:42:** 0 git tags · PREREG "DRAFT — not frozen" · 0 `freeze` / `sealed_*` ledger lines · 0 sealed run folders · 23 TEST-pool
  names, 0 on disk · `360_extra_scenes.zip` absent.
- **Machine at 20:42:** load 115 of 32 threads (the heaviest processes belong to another project's session at nice 0; this project's run
  at nice 10–19) · GPU 15,979 MiB, 96% · three units active · production journal 0 bad lines in 30 min · queue 1 running, 59 pending.

### Next (in order) — supersedes every list below
1. Land 52 (skill `afterframe-merge`), then commit this card and `docs/RUN_DEV.md` by explicit path.
2. Dispatch 55 (main) and 52b (worktree) with `afterframe-brief`; on 57's hand-back `afterframe-record` (look at its pictures first).
3. After 52b: write 52c and 52d. An independent re-review of the 44b door fixes is still owed before the freeze.
4. Standing follow-ups: candidate resubmits (`bash tools/cand_scene.sh CAND courtyard ARM`) · `afterframe/poses/sfm.py:97` when fleet2 is
   idle · frame-rate bench when the card is idle · bundle budget → slot S9 · uncited numbers (482 / 82) · an own-camera A1 courtyard model for
   the geometry instrument · `codex` audit on a scrubbed export · full pytest sweep once at queue end.
5. **12**: DEV table over every usable DEV scene, fill PREREG S1–S5, S7, S9, outside audit, freeze = gate G1. Only then VAL.

## Earlier state (2026-11-11 20:15 — sealed-TEST door is on main; first OFF-path baseline number exists (one scene); three executors running; sealed recipe being wired on a branch)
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
- Everything under "Waiting on the owner" in the 19:00 block still stands (that block is now in `CLAUDE.archive.md`: `grep -n -A14 "Waiting on the owner" CLAUDE.archive.md`). VAL rule unchanged: Church = only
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
