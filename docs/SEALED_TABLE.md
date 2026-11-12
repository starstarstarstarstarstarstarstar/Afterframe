# Sealed TEST table and report (step 59)

Code: `afterframe/sealed/table.py` (table + verdicts), `afterframe/sealed/report.py` (report skeleton). Tests: `tests/test_sealed_table.py`
(made-up numbers only, in pytest tmp folders). No real score file has been turned into a TEST row; the example below is made up.

## Commands
```
python -m afterframe.sealed.table  --run RUN --out OUT      # writes OUT/test_table.{tsv,md,json}
python -m afterframe.sealed.report --run RUN --out RUN/docs/TEST_REPORT.md
python3 tools/check_report.py RUN/docs/TEST_REPORT.md --table test=OUT/test_table.json \
        --sealed-manifest RUN/renders.sha256 --prereg RUN/code/docs/PREREG.md
```
Exit codes: 0 ok, 2 usage, 3 refused (nothing is written on a refusal). There is no flag or environment variable that points the table at
anything but a run folder; the sources contain no `os.environ`, no `runs/ledger`, no `study/places` (a test asserts it).

## What is read from a run folder
- `RUN/state.txt` (the driver writes `state.txt`: one comment line then JSON; `state.json` is accepted as a fallback). Keys: `active`,
  `initial`, `replacements`, `failed`, `method_failed`, `seed`, `rehearsal`.
- `RUN/scenes/<dataset>__<scene>/score.json`, one per active scene: `{METHOD: {"off_path": {"band0".."band4": {...}, "primary": {"psnr",
  "lpips", "n_images"}}, "on_path": {"band0": {...}}}}`. `floor` is required; nulls are floor, N0, N1, N1x4. NaN, a missing primary or
  guard value, PSNR above 60 dB (`metrics.PSNR_CAP_DB`), a score for a scene not in `active`, or a score for a method listed failed on that scene: REFUSED.
- `RUN/renders.sha256` and the render files it lists (self-consistency only; the ledger is not opened). Missing or changed: REFUSED.
- `RUN/code/docs/PREREG.md`, line `- S4 seed noise σ (dB): <number>`. If it is `_open_` or absent, the comparison reads "needs S4" and gets no label.

## Rules applied
- A method that failed a scene is scored with the floor's own numbers, marked `floor (method failed)` (PREREG section 4).
- A scene that failed and was replaced is in no number and is named in the report. A scene with no score.json: "incomplete: k of m scenes", no label.
- Fewer than 8 scored scenes: every label is prefixed underpowered and the top label is never printed.
- Explorable range and band rules come from `dev_table.explorable_range` (min 3 scenes per band).

## Bars (imported, not retyped)
`afterframe/eval/bootstrap.py`: MIN_GAIN_DB = 0.5 (line 10), ONPATH_MAX_LOSS_DB = 0.5 (11), MIN_SCENES = 8 (13), SEED_SIGMAS = 2.0 (14);
`bootstrap.verdict` (gain_ok line 89, on-path line 90); `dev_table.compare` calls it; `dev_table.MIN_SCENES_BAND` = 3 (line 38).
PREREG section 10 prints 0.5 dB, 0.5 dB, 8 scenes, 10,000 resamples seed 0 95%, 2 sigma; a test asserts agreement. No disagreement found.

## Outputs
`test_table.tsv` columns: set, id, scene, method, arm, band, mask, n_images, psnr, lpips, source, units, manifest_sha256. `test_table.json`
is the file `check_report` reads (nodes `rows[id=scene:method:arm:mask]`, `curve`, `ranges[method=..]`, `comparisons[candidate=..]`, `run`).
Output is deterministic and independent of scene order.

## Wiring needed (not done here)
1. Step 52b's scorer must write the score.json above. 2. `driver.finish` currently writes `score_table.md` and `TEST_REPORT.md` itself from a
different schema; replace with `table.main(["--run", run, "--out", run/"table"]); report.main(["--run", run, "--out", run/"docs"/"TEST_REPORT.md"])`.
