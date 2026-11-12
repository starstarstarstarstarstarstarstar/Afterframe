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
