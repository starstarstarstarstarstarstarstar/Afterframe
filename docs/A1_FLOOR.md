# A failed baseline is scored as the floor

## What it means, and why the scene stays in the mean
The "floor" is the dullest possible answer: a flat picture in the average colour of the training photos. Our baseline A1 (stock
pipeline with its own camera estimation) sometimes cannot find the cameras of a scene. PREREG section 4 says such a scene is scored
as the floor for that method; scenes are never dropped per method. If a failed scene had no row, A1's average would be taken over
the scenes it happened to survive, which flatters a fragile method (and later hides the real advantage of a candidate that never
fails). The opposite mistake is as bad: writing a floor over a scene that did not fail, so the tool acts on recorded evidence only.

## The two kinds of evidence (nothing else is accepted, no flag)
- **E1** the own-camera record `runs/sfm/<scene>/<folder>/sfm.json` (folder from `afterframe.poses.sfm_dev --print-dir`) says
  `images_registered` is below `a1.MIN_REGISTERED` (3).
- **E2** two DIFFERENT queue job logs (two files in `runs/queue/logs/`) that each hold the line `FAILED NAME ARM SEED: training`
  (the chain's exit 5). One failure may be the card or a neighbour; two is the method.
Not evidence: a missing `sfm.json` (camera estimation that raises, e.g. "no reconstruction" on 0 registered photos, writes no record,
so it looks the same as "not run yet"; the chain then stops with `REFUSED ... own cameras absent`, exit 3), a scoring failure
(`FAILED ... scoring`, exit 6), a queued or running job.

## The command
When a chain job ends with exit 4 (its queue log has `FAILED NAME ARM SEED: only N photos registered (< 3) ...`):

    tools/a1_floor.sh --list                 # prints (never runs) one line per such manifest row
    tools/a1_floor.sh NAME ARM SEED          # last line: A1FLOOR DONE NAME ARM SEED   (exit 3 = refused, one line says why)

It runs on the CPU (`taskset -c 0-3 nice -n 10`, no queue needed) and writes `<row's out dir>/scores.json` from
`runs/a1/manifest.tsv`. Refusals: exit 2 not a usable DEV scene (before any scene file); exit 3 no accepted evidence, a real score
already at that path (never overwritten; a floor may be rewritten by a floor), the arm's masks absent.
After it, `python -m afterframe.eval.dev_table --manifest runs/a1/manifest.tsv --out runs/dev_table [--check]` shows the row as
"A1 failed -> floor: <dB>" and `--check` no longer lists it MISSING. In the file, `a1` is the same object as `floor`, `a1_failed` is
true, and the evidence (file + field, or log + line) is in `meta.floor_evidence`. N0, N1, N1x4 need A1's cameras: they are absent,
so the best null of that scene is the floor.

## Not covered
- A method other than A1 (a candidate's failure needs its own evidence rule).
- The 60-minute GPU-time rule of section 4. A job's GPU time could be read from `runs/ledger.jsonl`: the `end` event of the job id
  carries `wall_s` (and `peak_vram_mib`). Nothing here decides what to do with it.
- Strips (pictures) for a floor arm are not written.

## Proposal for PREREG section 4 (not applied; PREREG is not this step's file)
"Produces no model" means exactly one of: (a) the method's own-camera record for the scene registers fewer than 3 training photos
(`a1.MIN_REGISTERED`); (b) its training job fails in two different queue jobs with the chain's `training` failure line. A missing
camera record, a scoring failure, or a job still queued is not a failure of the method. The floor file is written by
`afterframe.eval.floor_dev`, which records the evidence, and never replaces a real score.
