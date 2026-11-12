# The sealed run (`tools/sealed_run.sh <seed>`)

Written 2026-11-11 by step 29 (part 1). Part 1 = the draw, the gates, the render hashes, the ledger and a rehearsal on made-up
data. It does NOT run any real scene: the real stage commands are not wired yet (second half of this page).

## First half: for the owner who will type the command

**Why it exists.** The person who built this project also built the scorer. What keeps the final numbers from being the builder's
choice is: the test scenes are picked by a number only you type, they are not on this disk before the freeze, and every picture a
method produces is fingerprinted before anything is scored. This command is the place where all three are enforced.

**Before you type it.** Do NOT download, list or open any scene of the TEST pool (the 23 rows marked `TEST pool` in
`docs/DATA_SPLIT.md`) and do not look at pool pictures anywhere. If any of that data is already on the disk the command stops
(G5). Commit the freeze first (status line `FROZEN <date>`, tag, freeze record: see "Freeze record" below), with a clean working tree.

**The command.** `tools/sealed_run.sh 20261111` (any plain integer). Options: `--rerun "why"` for another run after one was made;
`--resume` to continue an interrupted run of the same seed. Run it detached, it takes many hours.

**What it does, in order.**
1. Six checks (below). Any failure prints ONE line, exits with its own number, and has created and fetched nothing.
2. Writes `sealed_start` to `runs/ledger.jsonl` and makes a clean copy (`git clone --local`, this repository on this disk) of the
   frozen tag in `runs/sealed/seed<S>/code/`. Every stage runs from that copy, so a file you change in the working tree afterwards
   changes nothing that runs.
3. Draws the scenes from the number you typed (PREREG section 1: sort the 23 pool scenes by sha256 of `seed:set/scene`, take in
   that order, at most 4 per dataset, 10 scenes). The draw is a pure function of the number and the names; it is given no score.
4. Per scene: fetch, then the evaluator's cameras and masks. If either fails the scene is replaced by the next one in the order and
   the failure and the replacement are written to the ledger and the report. A scene is never replaced for any other reason.
5. Each method's chain writes its renders. Then `renders.sha256` (one line per picture) is written and its own sha256 goes into the
   ledger (`sealed_manifest`). Only then does scoring start; before each scene it re-checks every picture against the list.
6. Score table, audit pack index (`audit/index.txt`: the renders, masks and novelty maps, paths only), and a report skeleton.

**What appears where.** Everything is in `runs/sealed/seed<S>/`: `state.txt` (the draw and every replacement), `markers/` (finished
stages), `logs/`, `scenes/<set>__<scene>/{renders,masks,novelty}`, `renders.sha256`, `score_table.md`, `audit/index.txt`,
`docs/TEST_REPORT.md` (seed, the drawn list with every replacement and why, the freeze hash, the rerun number, the table; fewer than
8 scored scenes says UNDERPOWERED and gives no "better" verdict). Copy the report to `docs/TEST_REPORT.md` yourself.

**The refusals.**

| exit | name | meaning |
|---|---|---|
| 11 | G1 | `docs/PREREG.md` status line is not `FROZEN <date>`: nothing was frozen |
| 12 | G2 | the file's sha256 differs from the freeze record in the ledger, or there is no record: it was edited after the freeze |
| 13 | G3 | the tag in the record is missing or points at another commit, HEAD is not the frozen commit, or a tracked file has uncommitted changes |
| 14 | G4 | the seed is not a plain integer (digits only, no sign, no leading zero) |
| 15 | G5 | data of a pool scene is already on disk: the seal is broken; the path is printed; nothing is fetched |
| 16 | G6 | a sealed run was already made: add `--rerun "reason"` (or `--resume` for an unfinished run of the same seed) |
| 21 / 22 / 23 | manifest | at scoring time: manifest absent / its hash is not in the ledger / a picture differs, is missing or was added (the file is named) |
| 20 | pool | the pool in `docs/DATA_SPLIT.md` is not the 23 names of `registry.POOL` |
| 30 / 31 | stage | a stage broke (run again with `--resume`) / a recipe stage is not wired (no scene is burned) |

**A rerun.** `--rerun "reason"` writes `sealed_rerun` (the reason) and a new `sealed_start` with rerun number N to the ledger, uses a
NEW folder `seed<S>_rerun<N>`, and the report prints "rerun number N". The earlier folder is never overwritten or deleted; a run folder
that exists is refused. Pool data fetched by an earlier run is allowed on the disk (the ledger names which scenes).

**Freeze record** (written by `python -m afterframe.sealed.gates freeze-record --repo . --tag TAG` at the freeze, after the tag exists
on HEAD): one ledger line `{"kind":"freeze","sha256":<PREREG.md>,"commit":<HEAD>,"tag":TAG,"time":ISO}`. G2 uses the LAST such line.
Step 29 did not run it on this repository.

**Rehearsal** (made-up data, DEV names only, a temporary repository under `runs/sealed_rehearsal/`):
`tools/sealed_run.sh --rehearsal POOLFILE SEED` (POOLFILE: lines `set/scene`; a name that is not a usable DEV registry name is refused,
exit 2). It does a failed fetch with replacement, a kill in a chain stage, G6, a resume, one flipped byte (exit 23), a restore, a
completed run, a working-tree edit during the run that changes nothing, and a `--rerun`; every file it writes starts with REHEARSAL.

## Decisions made in part 1 (change before the freeze if you disagree)
- Replacement continues the same walk (draw.py `next_after`): scenes passed over earlier because their dataset was full are not
  revisited; failed scenes do not count toward the cap of 4. PREREG section 1 says only "the next in the order".
- A method whose chain fails on a scene is NOT a reason to replace the scene: it is recorded and (part 2) scored as the floor.
- G3 also demands HEAD == the frozen commit, so the driver that runs is the frozen driver.
- The report is written to the run folder, not into `docs/` (a rerun must not overwrite an earlier report).

## Second half: what the real run still lacks (facts with file:line; nothing here was edited)

**Not wired:** `REAL_RECIPE` in `afterframe/sealed/driver.py` (all stage commands exit 97 -> exit 31). The real recipe needs: per
dataset fetch commands, the evaluator's cameras + masks for a TEST scene, GPU-queue chains (`tools/gpuq.py submit` + `wait`, never a
direct GPU job), per-method render writing (CLOSED by step 52b, below), and a scoring command per scene that reads only manifest-verified renders (CLOSED by step 52b, below). It lives in a
`sealed_recipe.json` committed before the freeze.

### Step 52d: every folder built from a scene name now goes through the ONE rule, or is refused

- SEALED PATH code (`geometry` laser folder, `floor_dev` evidence and masks, `tnt_scene` registration and ingest folders, `register_all`
  which builds nothing from a name) gets its folder from `registry.place` / `registry._where`; the two CLI mains call
  `registry.refuse_bare_in_sealed(name)` first. A drawn id lands under `<run>/<kind>/<dataset>__<scene>`.
- DEV-ONLY code (`dev_table`, `refgeom_run`, `run_scene`, `depth_mvs compare`, `tools/a1_floor.sh`, `a1_dev_submit.sh`, `cand_scene.sh`)
  calls `registry.dev_only(name, tool)` or the script's own two checks first: a qualified id is refused even when the run drew it
  (`... is a TEST id and <tool> is a DEV-only tool`), and every name is refused while a sealed run is named. Exit 2, `REFUSED:` on stderr.
- `tests/test_sealed_place_guard.py` scans the code for folders glued from a name; 8 allowance groups, each with a reason; a dead
  allowance fails. Open on that list: `afterframe/ingest/checks.py` (bare-name `INGEST_DIR / name`; it should call `registry._where`
  itself) and the unguarded DEV scripts `tools/bundle_budget.sh`, `tools/ref_capped_chain.sh`.
- **Not wired: the candidate chain (A2 / A3 / A5) on a TEST scene.** It is needed only if gate G2 selects a candidate; `tools/cand_scene.sh`
  refuses a TEST id on purpose until someone wires it through `registry.place`.

### Where today's code refuses a scene that is not DEV or not in the registry

| # | where | what refuses | what the sealed run needs | smallest change that leaves every other caller DEV-only |
|---|---|---|---|---|
| 1 | `afterframe/ingest/registry.py:58-64`, `83-96` | `_refuse_pool` raises for a pool name; `row` raises KeyError for an unknown name. **Collision:** line 61 lets a pool name through when it is also a registered name, so pool `mipnerf360_extra/flowers` called as `row("flowers")` returns the VAL Nerfbusters row | a row (dataset, set `TEST`, kind, src, laser, folder, poses) for each drawn scene; never a silent VAL row | a new `register_sealed(name, dataset, ...)` that works only when the ledger holds `sealed_start` and (dataset, name) is in `POOL`; sealed code always passes `dataset=` |
| 2 | `registry.py:97-99` `scenes()` | filters by set | TEST rows must never appear in a DEV or VAL listing | set `TEST` on the new rows: the existing filters already exclude them (to verify with a test) |
| 3 | `registry.py:102-119` `source_dir` / `scene_dir`; `afterframe/ingest/normalise.py:250-264` | `data/<src>` and `runs/ingest/<name>` are keyed by NAME only: pool `flowers` would collide with `runs/ingest/flowers` (VAL; never open); `normalise.py:258` raises for Mip-NeRF 360 | a dataset-qualified folder for sealed scenes; a loader for the 360-extra layout (UNKNOWN: its layout was never read) | an `ingest_dir(dataset, name)` used only by sealed code; a `mipnerf360_extra` branch in a new function, not in `normalise.py` **CLOSED by step 52 (branch pq52-sealed-recipe): one rule `registry.place(name, kind)`; qualified id passes the door, lives under the run folder; bare name refused inside a sealed run at each CLI; see tests/test_sealed_place.py.** |
| 4 | `afterframe/eval/run_dev.py:36-51` `refuse_unless_dev` (line 44: `set != "DEV"`), called at `60`, `158`, `333` | refuses any non-DEV scene (exit 2) | the same scoring path on a TEST row | a keyword `sets=("DEV",)` default; only the sealed driver passes `("TEST",)` and only when `sealed_start` is in the ledger **CLOSED by step 52 (branch pq52-sealed-recipe): one rule `registry.place(name, kind)`; qualified id passes the door, lives under the run folder; bare name refused inside a sealed run at each CLI; see tests/test_sealed_place.py.** |
| 5 | `afterframe/poses/sfm_dev.py:29-36` `refuse_unless_dev`, callers `94`, `110`, `143`; `seed_scenes` `86` | refuses non-DEV (ValueError) | the baseline's own cameras for a TEST scene (seeds 0, 1, 2 per PREREG section 11) | same keyword; the output folder `own_dir` must be under `runs/sealed/seed<S>/` **CLOSED by step 52 (branch pq52-sealed-recipe): one rule `registry.place(name, kind)`; qualified id passes the door, lives under the run folder; bare name refused inside a sealed run at each CLI; see tests/test_sealed_place.py.** |
| 6 | `afterframe/eval/refgeom_scene.py:41`, `113`, `182`; `tools/refgeom_scene_chain.sh:3`; `tools/a1_dev_chain.sh:20` | masks and chains are keyed by `registry.row(name)` and the folder `runs/refgeom/<name>`; the chain script refuses a scene that is not a usable DEV scene | evaluator cameras + masks + novelty for a TEST scene under the run folder; laser depth for ETH3D only | a `root=` is already a parameter of `arm_dirs`; a sealed chain script that passes the run folder and the row from item 1 **CLOSED by step 52 (branch pq52-sealed-recipe): one rule `registry.place(name, kind)`; qualified id passes the door, lives under the run folder; bare name refused inside a sealed run at each CLI; see tests/test_sealed_place.py.** |
| 7 | `afterframe/eval/scene_splits.py:44-49` `arms` | calls `registry.scene_dir` / `capture_kind` | splits for a TEST scene (Nerfbusters two-pass rule S6 exists; one-pass rule exists) | none beyond item 1 and 3 **CLOSED by step 52 (branch pq52-sealed-recipe): one rule `registry.place(name, kind)`; qualified id passes the door, lives under the run folder; bare name refused inside a sealed run at each CLI; see tests/test_sealed_place.py.** |
| 8 | `afterframe/eval/dev_table.py:75`, `100-105` `refuse_non_dev`, `167` | refuses non-DEV rows before opening any file | a TEST score table with the same columns | a separate `sealed_table` module that imports the verdict code; do not loosen `refuse_non_dev` |
| 9 | `tools/fetch_data.py:24` `ALLOWED_ROLES = {"DEV","VAL"}`, `54-61` `check_allowed` (status must be `fetch`), callers `123`, `177` | refuses `TEST pool` and `name only` rows | fetch only the drawn scenes | a `check_allowed_sealed(dset, scene, roles, drawn)` called only by the sealed driver, accepting a pool row only if (dset, scene) is in the ledger's `sealed_draw` / `sealed_replace`. Without this the per-scene refusal is exactly what protects the pool, so it must stay |
| 10 | `docs/DATA_SPLIT.md` pool rows say `name only` | `fetch_data` reads them as not fetchable | nothing, by design | the freeze commit keeps them as they are |

Table 1 has 10 rows.

### Per dataset: how the drawn scenes would be fetched, and what is unknown
| dataset (pool scenes) | one by one with the existing tools | unknown |
|---|---|---|
| ETH3D (10) | per scene `https://www.eth3d.net/data/<scene>_dslr_undistorted.7z` (+ `scan_clean`, `scan_eval`) through `tools/fetch_data.py eth3d <scene>` (`download`, `unpack_7z`); one archive per scene so the others never touch the disk | sizes "not recorded" (DATA_SPLIT); the 7z tool must be present; licence CC BY-NC-SA 4.0 (per DATA_SPLIT) |
| Nerfbusters (7) | `fetch_nerfbusters` (`tools/fetch_data.py:120`) + `tools/fetch_partial_zip.py`: reads the 12.6 GB zip's index and requests only the drawn scenes' byte ranges (step 15 did this for 5 DEV/VAL scenes with `SEAL OK`) | whether the Drive link still answers anonymously on the day; pass A / pass B per scene follows PREREG S6 (rests on a README) |
| Tanks and Temples (4) | `image_sets/<Scene>.zip` answered anonymously for Barn and Church (DATA_SPLIT, RD/API.md step 15); images only, no cameras | the laser pack (`training.zip`) is login-gated; Caterpillar answered 403, so a pool scene may too; reference cameras come from the evaluator's own registration which has a 95% gate (a scene that fails it is replaced); which depth source a T&T TEST scene would get without laser is undecided; licence ambiguous (CC BY 4.0 and a non-commercial grant). Nothing was requested in step 29 |
| Mip-NeRF 360 extra (2) | the 4.49 GB zip holds both scenes (`360_extra_scenes.zip`, HEAD-checked in an earlier step); the partial-zip tool could take one scene's byte range in principle | its internal layout and licence (not stated) were never read; whether the range tool works on it is untested; the name `flowers` collides with the Nerfbusters VAL scene (item 1) |

### Cost estimate (from DEV costs in `runs/ledger.jsonl`, read in step 29)
Wall times of finished jobs (ledger `end` lines; ids): `20261111-194024-1635f7` a1_garden_every8 1830.7 s, peak 18092 MiB;
`20261111-171726-aa37ff` calib_garden_30k 1282.5 s; `20261111-175704-b09e41` oracle_garden_30k 1489.3 s; `20261111-183329-a56243`
dev_garden_O 1959.2 s; `20261111-192803-2803bc` dev_art_oracle 1130.2 s; `20261111-192803-fa0e02` dev_courtyard_oracle 1795.3 s;
`20261111-191500-6b86dd` reg_Barn 896.9 s. So one 30,000-step training is about 0.3 to 0.55 GPU-hours, about 18 GiB VRAM at most.
Per scene, as an estimate (not a measurement on a TEST scene): the reference model 0.3-0.55 h + A1 on both arms 2 x ~0.5 h + masks
(a few minutes) = about 1.5 h for the baseline alone; PREREG section 11 asks for seeds 0, 1, 2 on VAL and TEST, so about 3 x 1 h more
for A1, plus each candidate that looks better on seed 0. 10 scenes: roughly 20-45 GPU-hours for A1 and the reference models, before any
candidate. Disk: DEV scenes today: garden 2.9 GB data, courtyard 1.4 GB, Nerfbusters 7.5 GB for 5 scenes (the byte-range fetch), and
`runs/dev` 5.0 GB + `runs/a1` 1.8 GB for the DEV chains so far: about 4-6 GB per scene, 40-60 GB for ten, more if the whole Nerfbusters
or 360-extra archive is taken. The GPU queue is shared and has about 15-20 h pending today.

## Part 2a: the TEST door (step 44)

`afterframe/sealed/context.py`. `SealedContext.from_env()` reads one variable, `AFTERFRAME_SEALED_RUN` = a run folder
`<origin>/runs/sealed/<run>`. `require("dataset/scene")` re-reads files on every call and passes only if (a) the code's repo
passes G1-G3 (FROZEN line, PREREG sha256 = the freeze record in the origin ledger, HEAD = frozen tag, clean tracked tree),
(b) the origin ledger holds this run's `sealed_start` and a `sealed_draw`/`sealed_replace` naming the scene, (c) the id is a
qualified pool pair in the frozen `docs/DATA_SPLIT.md`. Else one line `REFUSED TEST door (a|b|c): ...`. No flag, no force.
- TEST rows live only in `<run>/test_rows.json` (written by the driver at draw/replace); `registry.row("dataset/scene")` reads
  them only through the door; plain names and no-environment behaviour are byte-for-byte as before.
- Folders: data `<run>/data/<dataset>/<scene>`, ingest `<run>/ingest/<dataset>/<scene>`, work folders `<run>/<sfm|a1|refgeom>/<dataset>__<scene>`.
- Rows 1-7 and 9 of the table above are done (registry, normalise, run_dev, sfm_dev, refgeom_scene, scene_splits via registry,
  fetch_data `check_allowed` + `data_root`); step 52d put every folder built from a scene name behind one rule, and the shell chains
  (`a1_dev_chain.sh`, `refgeom_scene_chain.sh`) accept a TEST id only inside a run's own clone. Row 8 (`dev_table`) refuses a TEST id.
  Steps 52e-52f: the driver judges the recipe before the draw and runs one chain stage per (scene, method, seed). Step 52g: a layout-blind
  reader for the 360-extra zip (made-up zips only). NOT done as of step 52f: the real `sealed_recipe.json` and the four real stage
  commands (step 52i); the 360-extra source rule (`registry.py:235`, `normalise.py:266` still raise "layout was never read");
  `afterframe/ingest/checks.py`, `tools/bundle_budget.sh`, `tools/ref_capped_chain.sh` are not behind the rule; the driver's stub
  `data_dir` is the run folder's `data/` (the real fetch stage is not wired).

## What the door checks (step 44b)
A TEST scene opens only when all of these hold, re-read from files at every call. Each refusal is one line, `REFUSED TEST door (a|b|c): ...`.
- (a) The code asking is the frozen code: it sits in `<run>/code`, a clone with its own git root, at the commit the origin's freeze record names, with the origin tag on that commit, no modified or untracked file, a PREREG that passes G1 and whose sha256 equals the record's. The clone and origin must be the same kind of world (the project's own history, or a rehearsal).
- (b) The origin ledger holds exactly one `sealed_start` for this folder after the freeze line, a `sealed_draw` equal to the draw recomputed from the seed and the clone's pool, replacements in `next_after` order, and no `sealed_done` / `sealed_refused`. In the real world the start must not be a rehearsal and must carry the draw's N and cap. The run folder must be an absolute path.
- (c) The pool is the clone's own `docs/DATA_SPLIT.md`; ids are qualified (`dataset/scene`).
- `tools/fetch_data.py` refuses a mixed TEST + non-TEST call (exit 2), refuses a rehearsal world, and writes TEST output and caches only inside the run folder.

## What the door does not stop
- A process with the owner's file permissions can forge a whole frozen repository (see docs/PLAN.md "Known risks"); the door raises the cost of an accident, not of a forgery.
- `tools/fetch_partial_zip.py` has its own command line with no role check; the TEST paths in `refgeom_scene.py`, `run_dev.py`, `sfm_dev.py`, `normalise.py` and the chain scripts are step 52's.
- After `sealed_refused` the door is shut; the driver can still `--resume` after one (rehearsal does), so a real score stage that calls the door on resume would be refused.

### Renders as files (step 52b, branch pq52-sealed-recipe; commit named in the step report)
`run_dev --render-only --renders-out DIR` writes, per method and test image, `<stem>.raw.png` (16-bit, round(x * 65535)), `<stem>.refined.png`
(differentiable methods only: the render at the nudged pose, before any colour fit), `<stem>.alpha.png` (16-bit), `<stem>.claimed.png` (8-bit)
and one `meta.json` per method, and scores nothing. `run_dev --from-renders DIR --out OUT` scores those files with no model, no render, no nudge
and no training photo, and refuses (exit 2, naming the file, no `scores.json`) when a file is missing, unreadable, of another size, or an image
has no files. The render stage opens test photos for exactly one thing: the capped camera nudge of `align.refine_test_pose`, the evaluator's own
step with the same cap for every method. On the GPU two renders of one model are NOT bit-identical (repeat noise: docs/RUN_DEV.md), which is why the
seal is "hash, then score the hashed files" and never "render again and compare". `DIR` is given by the caller (52c passes `<run>/scenes/<key>/renders`).

## Part D: what is checked before the draw, and what a stage inherits (step 52e)
`preflight` (driver.py) runs on every fresh launch (first run and `--rerun`, not `--resume`) after gates G1-G6 and before the folder
check, any clone or any ledger line. It reads `sealed_recipe.json` from the FREEZE COMMIT (`git show <sha>:sealed_recipe.json`, the
sha the gates established; never the working tree; none there = `REAL_RECIPE`). It refuses with exit 31 and one line
`REFUSED: preflight: <what>; nothing was drawn, nothing was written` when: (P1) the file is not JSON, `methods` is not a non-empty list
of strings, or one of fetch / cameras / chain / score is missing or not a non-empty list of strings; (P2) a stage is `NOT_WIRED`;
(P3) a stage token starting with `{code}/` names a file that is not at the freeze commit. Nothing is written, so an identical second
launch gives the same refusal and consumes no rerun number. The in-loop exit-97 handling stays as a second line of defence.

A stage runs with ONLY these names from the launching shell (`ENV_KEEP`): `PATH HOME USER LOGNAME LANG LC_ALL LC_CTYPE TZ TMPDIR
CUDA_HOME CUDA_VISIBLE_DEVICES XDG_CACHE_HOME TORCH_HOME`, plus `PYTHONPATH=<clone>`, `PYTHONDONTWRITEBYTECODE=1`, `SEALED_RUN=1`,
`AFTERFRAME_SEALED_RUN=<run folder>` set by the driver. In a rehearsal the made-up stages' `STUB_*` switches pass too; in a real run
they are dropped. `<run>/env.json` ({"kept": {name: value}, "set": {name: value}, "dropped": [names]}) is written once at the start; a dropped
variable's value is written nowhere. Gate G3 also refuses a launching checkout holding an untracked, not-ignored `.py` or `.pth` file.

## Seeds (step 52f)
- The frozen recipe decides the seeds, nothing else: `"seeds": {"<method>": [ints]}`, an entry for every method of `methods` and no other
  key; A1 exactly `[0, 1, 2]`; any other method `[0]` or `[0, 1, 2]`. A repeat, another order, a non-integer or a bool: `preflight` refuses
  (exit 31, nothing drawn, nothing written). No stage, score or flag changes a seed; a `[0]` candidate gets the table's `one seed:` label.
- One chain stage per (scene, method, seed), recipe order then list order, named `chain:<method>:s<seed>`. The chain command must hold
  `{seed}` (else refused). `{render_dir}` = `<scene>/renders/<method>/s<seed>`; a retry empties only that folder. The run's own draw seed
  is `{run_seed}` now; a command may use only the tokens its stage fills.
- A failed seed is `method_failed["<set>/<scene>:<method>:<seed>"]` (reason `chain: ...`); the other seeds still run. Exit 41 from a chain
  command = "this method's own camera estimation failed": reason `cameras: ...` and one {scene, method, seed, reason, log} object in
  `<run>/camera_failures.json` (`[]` from the start of the chains; once per run). RUN_RECORD.md prints `camera runs that failed: <n>`.
- The score stage gets `{runs}` = surviving pairs (`A1:0,A1:1,A1:2,A2:0`); `{methods}` = methods with a surviving seed.
- Exit 31: recipe refused before the draw. Exit 30: `--resume` of a state holding a seedless marker from an older run (one line, nothing
  rewritten). `STUB_CHAIN_FAIL` / `STUB_CAM_FAIL` (`<set>/<scene>:<method>:<seed>`) are rehearsal-only and dropped in a real run.
