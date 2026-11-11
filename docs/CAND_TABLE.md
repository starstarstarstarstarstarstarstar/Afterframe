# Candidate table (A2, A3, A5 against A1)

Written by `python -m afterframe.eval.cand_table table`; do not edit by hand.

## What is compared with what

Each candidate enters as exactly one variant (docs/PREREG.md section 13, written before any candidate had a score): A2 = `full_prune3`, A3 = `chain`, A5 = `a5_capped`. Every other variant is an **ablation**: its numbers are shown, it gets no label, and it is never swapped in. A candidate's primary number (masked PSNR on observed pixels at novelty >= 15 degrees, off-path arm) is set against A1's on the same scene, arm and seed, scene by scene, through the same paired bootstrap and verdict table as everything else (`bootstrap.verdict`). A1's numbers come only from the file A1's own manifest names.

## What the words mean

- **incomplete: n of m scenes** - some scene has no score for the candidate or for A1 (or a job failed with no floor scored). No label is printed, whatever the n scenes say: a label over the scenes a candidate happened to finish would drop scenes per method.
- **compared without camera steps** - the method cannot nudge the test camera (no camera gradient, or the check has not run). It is then compared on the `colour` variant on BOTH sides, and raw and colour of both are shown. A colour score is never set against A1's refined one.
- **ablation - no label** - an ablation can only be ahead by luck of being one of several tries; the entrant's label stands even when an ablation beats it, and the page says so.
- **failed -> floor** - the candidate's model failed on that scene; its slot in the file already holds the floor and it counts as a scene. **job failed - floor not scored** - a queue job failed with no score file: the scene is incomplete (this tool never writes a floor).
- **needs S4** - no seed noise yet (A1's twelve seed runs), so no label.
- **DEV rehearsal** - on DEV a label is a rehearsal, not a choice. `--set VAL` is refused until docs/PREREG.md says `FROZEN <date>`.

## Today's state (set DEV, 11 scenes: Barn, aloe, art, bicycle, bonsai, counter, courtyard, garden, kitchen, room, stump)

| candidate | variant | role | arms scored | pending | failed | headline variant | status | label |
|---|---|---|---|---|---|---|---|---|
| A2 | a1_prune3 | ablation | 0 of 22 | 22 | 0 | refined (camera steps: reaches) | ablation - no label | none |
| A2 | aa | ablation | 0 of 22 | 22 | 0 | refined (camera steps: reaches) | ablation - no label | none |
| A2 | exposure | ablation | 0 of 22 | 22 | 0 | refined (camera steps: reaches) | ablation - no label | none |
| A2 | full | ablation | 0 of 22 | 22 | 0 | refined (camera steps: reaches) | ablation - no label | none |
| A2 | full_prune3 | entrant | 0 of 22 | 22 | 0 | refined (camera steps: reaches) | incomplete: 0 of 11 scenes | none |
| A2 | mcmc | ablation | 0 of 22 | 22 | 0 | refined (camera steps: reaches) | ablation - no label | none |
| A3 | chain | entrant | 0 of 22 | 22 | 0 | refined (camera steps: reaches) | incomplete: 0 of 11 scenes | none |
| A5 | a5 | ablation | 0 of 22 | 22 | 0 | colour (compared without camera steps (no camera gradient)) | ablation - no label | none |
| A5 | a5_capped | entrant | 0 of 22 | 22 | 0 | colour (compared without camera steps (no camera gradient)) | incomplete: 0 of 11 scenes | none |

Labels printed: 0. Seed noise: 0 of 12 A1 seed runs present (needs S4).


## The choice of section 13 (a rehearsal on DEV, not a choice)

A1 plus the honesty layer ships

## fps.json (the frame-rate file, written by whoever measures; this tool measures nothing)

`runs/cand/fps.json`:

```
{"A2": {"fps_1080p": 71.4, "measured_at": "2026-11-12T09:30", "gpu_idle": true}, "A3": {...}, "A5": {...}}
```

`fps_1080p` = frames per second at 1920 x 1080 of the viewer on the entrant's bundle at the budget slot S9 picks. `gpu_idle` = true only if nothing else used the card during the measurement. Absent file, absent entrant, `gpu_idle` anything but true, or a `fps_1080p` that is not a number above 0: the 60 fps condition is `undecided` - no entrant is chosen on it and none is rejected (section 13).

## Limits

- Candidate job lists exist for one DEV scene today (garden); no seed runs of any candidate; A1's own seed runs are what sets the noise.
- Ties (section 13): lower bounds equal to two decimals of a dB -> fewer GPU minutes on the worst scene, then the lower candidate number; a tied entrant with an unknown condition makes the choice `undecided`.
- GPU minutes per scene are read from runs/ledger.jsonl `end` lines, field `wall_s` (an upper bound: scoring runs inside the same job). A3's camera stage (Depth Anything 3 on the card) is step 1 of `tools/a3_chain.sh`, so it is inside the chain job's `wall_s`; `infer_full161` (the full-set gate run) is not added. A job with no `end` line or no positive `wall_s` makes the minutes unknown and the 60-minute condition `undecided`, never 0.
- Frames per second come from runs/cand/fps.json (format in this page's source, docs/CAND_TABLE.md section 'fps.json'); absent file, absent entrant or `gpu_idle` not true reads `undecided` for any entrant that would qualify.
- Candidate rows come from each candidate's own `runs/a2|a3|a5/<scene>/jobs.tsv`; a scene with no list has no row (pending everywhere).
- Commercial-use rows: A2: True (gsplat Apache-2.0 + pycolmap BSD-3, nothing else on the path: docs/LANDSCAPE.md:16-18, docs/CANDIDATES.md:57-58) | A3: True (DA3-BASE Apache-2.0 (the only checkpoint used): docs/A3.md:8,11; docs/CANDIDATES.md:25-26; docs/LANDSCAPE.md:20) | A5: True (our code on gsplat's `rasterization_2dgs` (Apache-2.0, docs/CANDIDATES.md:57-58); the 2DGS / PGSR repositories (non-commercial, docs/LANDSCAPE.md:24-25) are NOT on the path - question for the orchestrator)

## Refresh

```
cd ~/Projects/Afterframe
taskset -c 0-3 nice -n 10 .venv/bin/python -m afterframe.eval.cand_table manifest
taskset -c 0-3 nice -n 10 .venv/bin/python -m afterframe.eval.cand_table table
```
