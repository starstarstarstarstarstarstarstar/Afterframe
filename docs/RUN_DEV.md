# run_dev: one scoring path for every usable DEV scene

`python -m afterframe.eval.run_dev` scores a scene's arm (`on_path` = guard, `off_path` = primary) the same way for every
dataset. It takes the scene folder from the registry, the train / test lists from `scene_splits.arms` (they must equal the
`train.txt` / `test.txt` next to the masks, or it stops), gives every test photo its own camera lens, and scores the
do-nothing baselines, A1 on its own cameras and, if given, the two reference-camera models. The output
`scores.json` has the same layout as `run_scene --cameras own`, so its table and check readers work unchanged. It refuses any
scene that is not DEV before opening a file. It trains nothing and decides no number about any method.

Score one scene and arm once its A1 run exists (always through the GPU queue):

    .venv/bin/python tools/gpuq.py submit --name score_NAME_ARM -- .venv/bin/python -m afterframe.eval.run_dev \
      --name NAME --arm off_path --seed 0 --a1-run runs/a1/NAME/<arm>/seed0/model \
      --oracle-run runs/dev/NAME/ref_oracle_s0 [--stock-run runs/dev/NAME/ref_O_s0] --out runs/a1/NAME/<arm>/seed0
    # tables + checks again, no GPU:   ... --name NAME --arm off_path --out DIR --score-only
    # lens / pose reader check, no masks needed:  ... --name NAME --arm off_path --pose-check RUN --out DIR
    # readiness table:                 .venv/bin/python -m afterframe.eval.run_dev --ready

Outputs in DIR: `scores.json` (meta adds name, dataset, set, capture kind, arm, split info, masks folder, the masks' depth
source read from the mask folder's `summary.json`), `strips/*.png` (photo | A1 raw | A1 refined | stock-refposes refined |
novelty), `result.txt` (identity null only, last line `RUNDEV IDENTITY PASS|FAIL max_abs_diff_db=X n_images=N`),
`pose_check.json` + `pose_check_NAME.png` (pose check only).

## Readiness (15:3x, 11 usable DEV scenes: bicycle, garden, stump, bonsai, counter, kitchen, room, courtyard, aloe, art, Barn)

| name | kind | arm | train | test | size | intrinsics | masks | depth_source | own_cameras | oracle_model |
|---|---|---|---|---|---|---|---|---|---|---|
| bicycle | one-pass | on_path | 169 | 25 | 1237x822 | 1 | none (0/25 files) | - | every8,sector | no |
| bicycle | one-pass | off_path | 169 | 25 | 1237x822 | 1 | none (0/25 files) | - | every8,sector | no |
| garden | one-pass | on_path | 161 | 24 | 1297x840 | 1 | 24/24 | oracle | every8,every8_global,every8_rep,sector | yes |
| garden | one-pass | off_path | 161 | 24 | 1297x840 | 1 | 24/24 | oracle | every8,every8_global,every8_rep,sector | yes |
| stump | one-pass | on_path | 109 | 16 | 1245x825 | 1 | none (0/16 files) | - | every8,sector | no |
| stump | one-pass | off_path | 109 | 16 | 1245x825 | 1 | none (0/16 files) | - | every8,sector | no |
| bonsai | one-pass | on_path | 255 | 37 | 1559x1039 | 1 | none (0/37 files) | - | no | no |
| bonsai | one-pass | off_path | 255 | 37 | 1559x1039 | 1 | none (0/37 files) | - | no | no |
| counter | one-pass | on_path | 210 | 30 | 1558x1038 | 1 | none (0/30 files) | - | every8,sector | no |
| counter | one-pass | off_path | 210 | 30 | 1558x1038 | 1 | none (0/30 files) | - | every8,sector | no |
| kitchen | one-pass | on_path | 244 | 35 | 1558x1039 | 1 | none (0/35 files) | - | no | no |
| kitchen | one-pass | off_path | 244 | 35 | 1558x1039 | 1 | none (0/35 files) | - | no | no |
| room | one-pass | on_path | 272 | 39 | 1557x1038 | 1 | none (0/39 files) | - | no | no |
| room | one-pass | off_path | 272 | 39 | 1557x1038 | 1 | none (0/39 files) | - | no | no |
| courtyard | one-pass | on_path | 33 | 5 | 1549x1032 | 4 | 5/5 | laser | no | no |
| courtyard | one-pass | off_path | 33 | 5 | 1549x1032 | 4 | 5/5 | laser | no | no |
| aloe | two-pass | on_path | 231 | 34 | 538x958 | 1 | none (0/34 files) | - | no | no |
| aloe | two-pass | off_path | 231 | 186 | 538x958 | 1 | none (0/186 files) | - | no | no |
| art | two-pass | on_path | 171 | 25 | 537x957 | 1 | none (0/25 files) | - | no | yes |
| art | two-pass | off_path | 171 | 179 | 537x957 | 1 | none (0/179 files) | - | no | yes |
| Barn | one-pass | on_path | 358 | 52 | 958x538 | 1 | none (0/52 files) | - | no | no |
| Barn | one-pass | off_path | 358 | 52 | 958x538 | 1 | none (0/52 files) | - | no | no |

Only garden and courtyard have masks; own cameras exist for bicycle, garden, stump, counter only; all-images models exist for garden, art
(courtyard's finished later, aloe's is queued). Courtyard has 4 different lenses; every test photo uses its own.

## Known answers (queue job 20261111-202238-20c6d1, `runs/rundev_check/b23.sh`)

- B2 identity: garden off_path through run_dev with a reference-camera run, first 6 test images, against step 09's stock entries:
  `RUNDEV IDENTITY PASS max_abs_diff_db=0.00992 n_images=6` (bar 0.01: it passes by 0.00008 dB; the worst entry is a1 refined 0-5 band).
  Control `--pose-shift 1` (3 images): `FAIL max_abs_diff_db=12.18016` (bar: more than 1 dB).
- B3 pose check (right pose against the pose 10 images on; bar 5 dB on every image): garden min gap 16.96 dB, art 6.73, courtyard 23.59. All PASS.
  The pictures (photo | right | wrong) show the right-pose render matching the photo in all three; wrong pose is a clearly different view.
  Art's right-pose floor is blurry (a sparse, off-path area), which is why its gap is smallest.
- Full garden identity runs on both arms are queued: `runs/rundev_check/jobs.tsv`, results `runs/rundev_check/garden_identity/{on_path,off_path}/result.txt`.

## Identity check on all of garden — result (2026-11-11 18:50; the 0.01 dB bar is not moved)

Plain meaning: `run_dev` and the older `run_scene` were given the same garden model and must print the same scores. They do for everything that is computed once. They differ slightly in the one variant that runs a short optimisation on the graphics card ("refined": the 100-step camera nudge), and on the on-path arm that difference is above the bar.

| arm | verdict line | where the difference sits |
|---|---|---|
| on_path | `RUNDEV IDENTITY FAIL max_abs_diff_db=0.01179 n_images=24` | only `a1 refined`: worst image 0.00386 dB (0-5 degrees), 0.01179 (5-15), 0.00143 (15-30, one image); scene means differ by 0.00023 / 0.00077 / 0.00143 dB |
| off_path | `RUNDEV IDENTITY PASS max_abs_diff_db=0.00966 n_images=24` | only `a1 refined`: worst image 0.00966 dB (0-5), 0.00588 (15-30), 0.00535 (>= 15); scene means differ by at most 0.00067 dB |

- `a1 raw` and every do-nothing baseline (floor, N0, N1, N1x4), raw and refined, on both arms: 0.00000 dB.
- **The on-path FAIL stands.** It is 0.0018 dB over a bar that was fixed before the run.
- Noise null, one repeat: `run_dev` scored the on-path arm a second time and was compared with its own first run (`runs/rundev_check/cmp_scores.py`, `garden_identity_repeat/on_path/scores.json`). 41 of 268 score fields differ, all under `a1.refined`; the worst is 0.00399 dB (5-15 degrees), then 0.00259 (0-5) and 0.00045 (>= 15). So the refined variant is not repeatable to the last digit even inside one program, and the cross-program difference is about three times the one repeat measured.
- Three more repeats, read 2026-11-11 20:43 (`runs/rundev_check/garden_identity_repeat{2,3,4}/on_path/noise.txt`, each compared with the same first `run_dev` run, last line "max over psnr-like fields"): **0.004167, 0.014005, 0.011918 dB**. With the first repeat (0.00399) that is four same-program repeats, worst 0.0140 dB; two of the four are themselves above the 0.01 dB bar. The cross-program difference (0.01179) is therefore no larger than what one program shows against itself. Every difference is again under `a1.refined`.
- The verdict line above is not rewritten and the bar is not moved: the report states the FAIL and the measured repeat noise side by side. What the four repeats do say is that a 0.01 dB identity bar is tighter than the refined variant can repeat; a bar for any later identity check has to be fixed from these four numbers before that check is run (the owner decides; nothing is decided here).
- What it means for the tables: scene means, which are what PREREG section 10 compares, moved by at most 0.0015 dB against lines of 0.5 dB.

## Three modes (step 52b)
- Default: `run_dev --name N --arm A --a1-run RUN --out OUT` renders and scores in memory, unchanged. Adding `--renders-out DIR` also writes the render files (the third mode).
- Render stage: `--render-only --renders-out DIR` writes the files of docs/SEALED_RUN.md and no `scores.json`, prints no dB and no loss. Scoring stage: `--from-renders DIR --out OUT` scores those files only (no `--a1-run`; `scores.json` gets `meta.scored_from = "files"`).
- On the GPU two renders of one model are not bit-identical (garden repeats above: 0.004 to 0.014 dB), so the seal hashes the files and the scorer reads them; on the CPU two render stages give identical bytes.
