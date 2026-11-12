# Sealed run, part 3: scores.json -> score.json -> table -> checked report (step 52c)

Code: `afterframe/sealed/score_file.py` (converter), `afterframe/sealed/driver.py` (`finish`, the rehearsal stub). Tests:
`tests/test_sealed_score_file.py` (K1-K8), `tests/test_sealed_gates.py` (K9-K11). Made-up scores and made-up repositories only; no real score
file has been turned into a TEST-labelled row.

## The converter
```
python -m afterframe.sealed.score_file --nulls OFF.json ON.json --method NAME SEED OFF.json ON.json [--method NAME SEED2 OFF.json ON.json ...] --out SCENE_DIR/score.json
```
Inputs are `scores.json` of today's schema (`afterframe/eval/run_dev.py`: `{"meta", "images"}`); OFF = the off_path arm, ON = the on_path arm.
Output = the schema of `docs/SEALED_TABLE.md`: for floor, N0, N1, N1x4 (read from the `--nulls` files under their own slot names) and for each
`--method NAME SEED` (read from slot `a1` of ITS files; SEED exactly 0, 1 or 2, step 59b): a method is `{"seeds": {"0": BLOCK, ...}}`, a null is a BLOCK
without seed. A BLOCK is `off_path.band0..band4` and `off_path.primary`, `on_path.band0`, each
`{"psnr", "lpips", "n_images"}` = `curves.scene_values(images, slot, dev_table.HEADLINE)[mask]` (the one function that makes a scene value: per-image
cap at 60 dB, then the mean over the images that count). No option picks a variant, mask, band edge, cap or image subset; no environment is read.
- A mask no image counts in is written `{"psnr": null, "lpips": null, "n_images": 0}` (also `primary` and the on-path `band0`), exit 0. Never filled.
- Refused, exit 3, one line `REFUSED: <file>: <reason>`, nothing written, no temp file left: a file missing or not JSON; empty `images`; NaN or
  infinity in any field the aggregation reads (psnr, ssim, lpips, n_pixels); `meta.arm` not off_path (OFF) / on_path (ON); `meta.name` not the same in
  every file; a method's file whose test set is not the nulls file's of that arm (photo names and order, what each photo counts in, pixel counts of slot
  `floor` per mask); a method file identical to another method's file of the same arm; a NAME that is a null name, repeated, empty, or contains `/`, `:`
  or whitespace; the same (NAME, SEED) twice; a meta seed that differs from SEED (a meta without a seed is accepted: Gap, `run_dev.meta_core` carries none); a method file identical to another method's file (identical files across SEEDS of ONE method are allowed and print `note: <method>: seeds <a> and <b> are identical on <arm>`); `--out` already existing; `--out`'s folder missing. Usage errors (an unknown option such as `--variant`, a missing part, a SEED outside 0/1/2, the old three-value `--method NAME OFF ON`): exit 2.
- Written once (temp name in the same folder, hard-linked to the final name, temp removed), `json.dumps(indent=1, sort_keys=True, allow_nan=False)`:
  the same inputs give the same bytes.
- `convert(nulls, methods, labels=None, notes=None)` (methods = `[(NAME, SEED, OFF, ON)]`) is importable and pure (dicts in, dict out, raises `Refusal`).

## The finish (`driver.Run.finish`)
In this order, in the driver's process: (a) `table.main(["--run", RUN, "--out", RUN/table])`; (b) `report.render(table.build(RUN))` ->
`RUN/docs/TEST_REPORT.md.pending`; (c) `tools/check_report.py` of the driver's own repository on the pending file with `--table test=RUN/table/test_table.json
--sealed-manifest RUN/renders.sha256 --prereg RUN/code/docs/PREREG.md`, its whole output -> `RUN/docs/check_report.txt`; (d) only if c exits 0 the pending file
is renamed to `RUN/docs/TEST_REPORT.md`; (e) `RUN/docs/RUN_RECORD.md` (seed, freeze sha/commit/tag, rerun, manifest hash, drawn list, replacements, failed
methods, audit index count, the checker's last line). `audit/index.txt` is written first, as before. `score_table.md` no longer exists.

A refusal or non-zero exit in a, b or c = failed finish: `REFUSED: finish: <line>` on stderr, exit **32** (`driver.EXIT_FINISH`), one ledger line
`{"kind": "sealed_finish_failed", "run", "code", "line"}`, no `sealed_done`, nothing under the name TEST_REPORT.md. `--resume` re-runs no stage (every stage
is marked done) and tries the finish again (one more `sealed_finish_failed` line if it fails again).
Ledger kinds: `context.admitted` (context.py:138-188) reads only sealed_start, sealed_draw, sealed_replace and, for the closing rule b4 (context.py:159),
sealed_done / sealed_refused; `gates.unfinished` (gates.py:171-175) only sealed_done; `gates.sealed_starts`, `earlier_scenes` and `manifest.verify` only their
own kinds. A line of kind `sealed_finish_failed` is ignored by all of them, so no `finish_failed.txt` fallback was needed.

## D8: whose code runs the finish
The launching checkout's. On a real run `driver.main` passes `REPO` (`Path(__file__).resolve().parents[2]`, driver.py:557) as the origin, and gate G3
(`gates.g3`, gates.py:114-128, called from `check_all`) refuses unless that checkout's HEAD is the freeze commit named by the freeze record and its tracked
files are unchanged. So the table, the report and `tools/check_report.py` that run are the frozen ones. Limits, not closed here: G3 non-strict ignores
untracked files in the launching checkout (`--untracked-files=no`), and the driver's own imports happen before the gates run. In a rehearsal the origin is
a made-up repository, so the code is the launching checkout's, not that repository's (by design: the made-up repository holds only the stub).
Rehearsal repositories copy section 10 of the real `docs/PREREG.md` into their made-up PREREG so the checker can read the verdict table.

## Rehearsal stub (`driver.STUB`, command `score`)
Writes the new schema (floor, N0, N1, N1x4; every method it was given as `{"seeds": ...}`: A1 seeds 0, 1, 2, any other method seed 0; off_path band0..band4 +
primary, on_path band0), made-up numbers below 60 that depend on the sha256 of that method's render files and on the seed, first line `# REHEARSAL made-up file, not a result`. Rehearsal-only failure switch beside `STUB_FAIL_FETCH`:
`STUB_BAD_SCORE=<set>/<scene>` writes that scene's score.json without `floor`. Neither opens the TEST door, admits a scene or allows a download.

## What `score.json` still lacks (a report may want it)
SSIM; the unobserved-pixel numbers (`curves.pooled_unobserved`); per-image values and per-image counts; pixel counts; the variant used (always refined); which
candidate headline variant `cand_table.headline_variant` (cand_table.py:127) would pick for a candidate that does not reach refined: the converter has no
such option, so a candidate whose headline would be `colour` is not expressible and is a Gap for a later step. Neither `score.json` nor `RUN/table` is listed
in `renders.sha256`: they are products of the manifest-protected renders, not part of what the manifest seals.

## Seeds, step 59b (gaps for step 52f)
The driver's chain stage still writes a seedless failure marker `<set>/<scene>:<method>` (driver.py, `method_failed`), and the table now REFUSES a
seedless marker ("names no seed"). 52f must write `<set>/<scene>:<method>:<seed>` and decide which stage runs seeds 1 and 2 of a candidate (PREREG
section 11: only for a candidate that looks better than A1 on seed 0). `run_dev.meta_core` must carry `"seed": a.seed` so the converter's meta check bites.
