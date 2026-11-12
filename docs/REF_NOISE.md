# Reference repeatability (step 58): is 0.232 dB the cap, or the reference's own noise?

A measurement, not a check: no pass / fail word, no new line. PREREG section 3 (draft) and its 0.10 dB line are untouched; this cannot bring aloe back.

## Part A - "not scoreable: no reference geometry" is a state word
`afterframe.eval.failure_cause.reference_state(scene, root)` reads only files: `runs/dev/manifest.tsv` (arm `oracle`, last row = latest attempt), that job's queue log, `runs/capped_check/garden/result.txt`.
| state | when |
|---|---|
| ok | model has `ckpt.pt`, or no failure recorded |
| environment_failure | last attempt out of memory with MORE than 3,072 MiB of other processes in the error message: re-run, never the word |
| incomplete | out of memory, no other process listed in the message: nothing inferred |
| pending | own-size out of memory, check file missing / no verdict yet |
| capped_trusted | own-size out of memory, check file ends `CAPPED REF CHECK PASS` |
| not_scoreable | own-size out of memory AND check file ends `CAPPED REF CHECK FAIL` |
aloe (recorded): `runs/queue/logs/20261111-195606-86b792.log` line 68, `torch.OutOfMemoryError`, others 1,992.39 MiB (limit 3,072) + `runs/capped_check/garden/result.txt` last line `CAPPED REF CHECK FAIL primary (|diff| 0.2316837506996734 > 0.1 dB)`. (First attempt f3fab3: 8,909.51 MiB beside it = environment, so the scene was re-run, as the rule says.)
Not implemented: the "or the scene's own capped training failed by its own size" branch (no manifest row carries capped trainings; nothing records one for aloe: its capped job 7f0fc1 ended `REFUSED: capped reference not trusted`).
`dev_table` prints the word for every arm of such a scene (status `not_scoreable`), no number, and one line under table 1 says which scenes are left out of every mean ("10 of 11 usable DEV scenes can be scored").

## Part B - garden, two UNCAPPED all-images models that differ only in the seed
`bash tools/ref_seed_noise.sh submit garden 1` (queue job `20261112-013213-38045e`, low priority, normal lane, one chained job, timeout 7,200 s; `REFNOISE_DRYRUN=1` prints every command).
Chain: train `runs/dev/garden/ref_all_s1` (stock trainer, seed 1, same lists, images_4, 30,000 steps) -> masks `runs/refgeom_seed/garden_s1/{sector,every8}` (scorers read them through `runs/refgeom_seed/root_s1/garden`) -> the step-50 scorer on the SAME stock-refposes renders under both mask sets -> A1 (own cameras) and stock (reference cameras) re-scored under the new masks -> `runs/ref_noise/garden/result.{txt,json}`. Last line of a finished chain: `REFNOISE DONE garden 1`.
Reads: `cat runs/ref_noise/garden/result.txt`.

Known answers (CPU, 2026-11-11): uncapped masks against themselves -> primary 21.769 / guard 28.264 dB, 23 photos, same-class share 1.0000, A1 minus stock unchanged; capped masks against uncapped -> primary moved 0.2317 dB, guard 0.0467, share 0.8794 / 0.9273 (the step-50 numbers).

## What will be written (before the number exists)
- Primary moves by 0.10 dB or more between two uncapped seeds: "the 0.10 line of section 3 was tighter than the reference's own repeatability; the capped check could not tell the ceiling from the seed".
- Less than 0.10 dB: "the ceiling moved the masks more than a seed does".
Neither sentence changes aloe's state or the line. The seed-0 side of the A1-minus-stock comparison is the stored scores of steps 14 / 09; a same-path re-score of A1 refined alone moves 0.004-0.012 dB (docs/RUN_DEV.md).
