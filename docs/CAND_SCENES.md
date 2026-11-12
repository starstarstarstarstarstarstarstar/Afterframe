# The three entrants on a second DEV scene (step 48)

One command for every entrant, scene and arm: `tools/cand_scene.sh CAND SCENE ARM` (CAND = a2 | a3 | a5, ARM = on_path | off_path,
seed 0, 30,000 steps). It runs the ENTRANT only (PREREG section 13): a2 = `full` then `full_prune3` from it; a3 = its one chain with its
own B1 gate; a5 = `a5_capped`. No other word is accepted (exit 2). Nothing is chosen per scene: the garden chains
(`tools/a2_chain.sh`, `a3_chain.sh`, `a5_chain.sh`, untouched) fix the recipe, the script only derives paths.

## Derived, never typed per scene
Own cameras `sfm_dev.own_dir` . training list = the arm's list file (`runs/dev/S/lists/{arm,every8|sector}_train.txt`, as
`a1_dev_chain.sh`), replaced by the registered-photos list only when the own cameras registered fewer photos than the list names
. A1's finished run `sfm_dev.a1_model_dir` (its `metrics.json` gives the cap; absent -> exit 3 "waiting for A1") . stock run from
`runs/dev/manifest.tsv` (I/O; optional for `run_dev`) . all-images model `runs/dev/S/ref_oracle_s0` . masks `runs/refgeom/S/<split>` . image folder
from the registry. Scoring is the path A1 used on that scene: `run_scene` when `runs/a1/S/jobs.tsv` exists (garden), else `run_dev`
(for A2 / A5 the candidate's own loader patch is kept and only `run_scene.main` is swapped for `run_dev.main`).

## Proof the recipe is the garden chains' (K1)
Dry run of each chain (`A2_DRY` / `A3_DRY` / `A5_DRY`) against `CAND_DRY=1 tools/cand_scene.sh <cand> garden <arm>`, outputs under
different roots, roots normalised: A2 (full + full_prune3, 4 lines), A3 (4 lines), A5 (2 lines), both splits: IDENTICAL, token for
token (cap value made up and the same on both sides where A1's sector model is not finished). Re-run: `tests/test_cand_scene.py::test_k1*`.

## The scene (`tools/cand_scene.sh pick`)
First DEV scene other than garden in the order `afterframe.poses.sfm_dev.seed_scenes` uses (dataset/scene ASCII; the function is
called with its cut of four lifted), for which `run_dev --ready` shows complete masks for both arms and own cameras for both splits.
Picked: **courtyard** (eth3d; first in the order, masks 5/5 both arms, own cameras every8 + sector). Not chosen for any method.

## Queue (low priority, 6 jobs behind A1's)
`bash tools/cand_scene.sh submit courtyard` -> rows in `runs/a{2,3,5}/courtyard/jobs.tsv` (the garden files' format; a3 has its header).
Each job is `bash tools/cand_scene.sh CAND courtyard ARM`; a job started before A1's run exits 3 ("waiting for A1"): resubmit.

## Gaps
- A2 / A5 on a non-garden scene go through `run_dev` by the shim; only its dry run and the import path to `run_dev.main` were run, no real scoring.
- `runs/a3/garden/settings.env` does not exist: A3 chunk / overlap are the chain's own defaults (0 / 8), same as garden used.
- courtyard has no row in `runs/dev/manifest.tsv`: no stock reference, `run_dev` skips that check (as for A1).
- Two-pass scenes (aloe, art) would train per arm; `cand_table.parse_jobs` accepts only every8 / sector splits. Not walked by the rule today.
