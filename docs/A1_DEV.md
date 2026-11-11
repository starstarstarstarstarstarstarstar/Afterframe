# A1 on every DEV scene (step 30)

A1 is the baseline: the stock pipeline on cameras it estimated itself from the arm's TRAINING photos only.

## Folder rule (one function: `afterframe.poses.sfm_dev.own_dir`)
- One-pass scene: `runs/sfm/<name>/every8` (arm on_path) and `.../sector` (arm off_path). Seed S > 0 adds `_s<S>`.
- Two-pass scene (aloe, art): one training list for both arms, so ONE folder `runs/sfm/<name>/pass_a` (`pass_a_s<S>`).
- Done marker `sfm.json`; an existing one is skipped unless `--force`. Ask the rule: `python -m afterframe.poses.sfm_dev --name N --arm A --seed S --print-dir`.
- A1 outputs: `runs/a1/<name>/<every8|sector|on_path|off_path>/seed<S>/` (scores, strips); model in `.../model`
  (two-pass: one shared model `runs/a1/<name>/pass_a/seed<S>/model`).

## Camera estimation (CPU only; always pinned to 8 cores)
    taskset -c 0-7 nice -n 10 .venv/bin/python -m afterframe.poses.sfm_dev --name NAME --arm on_path|off_path --seed S --threads 8 [--report]
`--threads` alone does not bind the library's own threads (a run once used 14 cores): the `taskset` prefix is part of the command.
`--report` prints registered / given and the fit against the reference cameras, with a control (reference cameras rolled by one image).

## The chain: `tools/a1_dev_chain.sh NAME ARM SEED` (one GPU queue job)
Train the stock trainer on the own cameras (30,000 steps, the seed, the arm's registered training photos, empty test list), then
score with `afterframe.eval.run_dev`. Last line `A1DEV DONE NAME ARM SEED`. Exit 3 + ONE line `REFUSED ...` before any GPU work, in order:
not a usable DEV scene · `run_dev.py` absent · own cameras (`sfm.json`) absent · training list file absent · mask folder or its `test.txt`
absent (the mask job has not run) · all-images model `runs/dev/NAME/ref_oracle_s0/ckpt.pt` absent (training not finished) · list on disk
differs from `scene_splits`. A refused job is failed in the queue; resubmit it once the named thing exists. Exit 4/5/6 = fewer than 3 photos
registered / training failed / scoring failed. `--stock-run` is added only if the reference-camera run for that arm is in `runs/dev/manifest.tsv`.

## Submit: `tools/a1_dev_submit.sh NAME ARM SEED [low]`
Submits the chain (timeout 7200 s, never `--small`) and appends a row to `runs/a1/manifest.tsv` (name, arm, seed, out dir, job id, time).
A second row for the same name/arm/seed is refused unless that job failed. Garden seed 0 (step 14's jobs) is in the manifest by hand.

## Queued (all low, after the mask jobs already queued; see the manifest for ids)
Seed 0 both arms: courtyard, bicycle, counter, stump. Courtyard off-path seeds 1 and 2. Barn: `dev_Barn_oracle` (all-images training) and `refgeom_Barn` (masks).

## Waits on fleet2 (`runs/sfm/fleet2.sh`, start it only when `afterframe-sfm-fleet` has finished)
fleet2 runs: aloe + art pass_a seed 0, bicycle / bonsai / counter off-path seeds 1 and 2, Barn both arms seed 0 (the slowest). Dry run: `bash runs/sfm/fleet2.sh --dry-run`.
Then the orchestrator runs (each needs its mask job and oracle training done, or the chain refuses):

    for a in on_path off_path; do for n in aloe art Barn kitchen room bonsai; do tools/a1_dev_submit.sh $n $a 0; done; done
    # (bonsai: own cameras on_path from fleet 1 are done; check `ls runs/sfm/bonsai/*/sfm.json` first. kitchen/room/bonsai need fleet 1 finished.)
    for s in 1 2; do for n in bicycle bonsai counter; do tools/a1_dev_submit.sh $n off_path $s; done; done

Aloe and art have one shared model: the second arm's chain finds it finished and only scores.

## Reading a finished chain
`tail -1 runs/queue/logs/<job id>.log` must say `A1DEV DONE NAME ARM SEED`; then
`.venv/bin/python -m afterframe.eval.run_dev --name N --arm A --seed S --a1-run OUT/model --out OUT --score-only` prints the tables and checks.
Strips: `OUT/strips/*.png` (look at one before believing a number).
