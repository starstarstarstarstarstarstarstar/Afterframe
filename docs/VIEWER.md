# Viewer (viewer/) - short guide

Build a bundle: `.venv/bin/python -m afterframe.export.bundle --run runs/<train_run> --out runs/<bundle> --rebuild-splats [--frame-max-side 1297] [--range FILE.json] [--min-views 3 --min-spread-deg 5]`
(GPU job: submit through `tools/gpuq.py`). Open: `dev-server.sh afterframe start`, link the bundle into `viewer/public/`, then
`http://localhost:5391/?bundle=<name>` (`?pr=2` = render scale 2).

Keys: W/A/S/D walk (collision), mouse look, F snap to the nearest filmed photo, H toggle honest ("not filmed") treatment.
F picks the camera minimising `|p-c_i|/median_spacing + angle(look, look_i)[deg]/10`: position and viewing direction.

Honest: a splat seen by fewer than `honest.min_views` (3) training cameras, or whose viewing directions spread less than
`honest.min_spread_deg` (5), is drawn as a flat grey (0.5) at full opacity, no texture. Both values live in `scene.json`.
Range: `scene.json` `range` (null -> HUD "range: not measured yet"); nothing is invented, no boundary is drawn.
Debug API (`window.__afterframeApi`): `setDebug(0..3)` (1 weak magenta, 2 weak only, 3 classify), `setRule(mv,ms)`, `measure()`,
`nearestFilmed()`, `bench(n)`, `setSplatCount(k)`, `setPathLine(bool)`.

Measured (garden 30k bundle, 1.5M of 7.87M splats exported; run `tools/shot_viewer.mjs`, `tools/viewer_check.py`; files `runs/viewer25/b30k`):
- Snap alignment at native 1297x840: match 14.4-15.7 dB, +10 control 10.5-11.8, shift-8 control 13.8-15.0. Margin of the
  8 px control over the 2 dB bar: 0.35-0.75 dB at all frames -> FAIL (bar unchanged). Peak of the shift sweep is at 0 at 3/3 frames;
  the low absolute PSNR comes from the 5x splat thinning of the bundle, not from misalignment.
- Honest at 3 high-weak-share poses: weak diff 56.3/48.7/52.2 (>= 30 ok); strong diff 0.56/1.72/1.18 against floors 0.00/0.96/0.32
  -> pose 2 passes, poses 1 and 3 fail the 3x-floor bar (floor ~0 makes the bar unreachable). Control (rule off) = raw.
- Frame rate: NOT decidable (see report); the bench loop does not wait for the GPU. Card was shared with a 13.5 GB process.
Not built: soft boundary from a range, slopes / stairs, mobile, a valid frame-rate meter.

## Round 3: up and ground (step 53)
A phone clip carries no gravity reading here, so "up" is an ESTIMATE; the scene file says how (`up_source`, `up_strength`, `up_candidates`).
Code: `afterframe/export/upright.py`; re-derive a bundle's fields without retraining: `python -m afterframe.export.upright BUNDLE_DIR [--write]`
(first `--write` keeps `scene.json.pre53`). Tests: `tests/test_export_upright.py` (`pytest -s` prints the table).

Candidates: U1 mean of the cameras' up axes (the old rule) · U2 normal of the plane through the camera centres (strength = 1 - s3/s2; no answer
when the centres lie on a line, s2 < 0.05 s1) · U3 floor plane (RANSAC + SVD) of solid cells below the cameras, normal within 50 deg of U1
(strength = inlier share). Pass line fixed in the brief: 5 degrees.

Errors against the true gravity up on made-up captures (degrees; strength in brackets):

| case | U1 | U2 | U3 | selected |
|---|---|---|---|---|
| M1 level curved walk | 0.0 (1.00) | none | 0.0 (0.88) | U3 0.0 |
| M2 full orbit, 40 deg down | 0.0 (0.77) | 0.0 (1.00) | 0.0 (0.88) | U3 0.0 |
| M3 third of an orbit, 40 deg down | 34.6 (0.93) | 0.1 (0.98) | 0.0 (0.95) | U3 0.0 |
| M4 straight walk, 30 deg down | 30.0 (1.00) | none | 0.1 (0.74) | U3 0.1 |
| M5 M2 with random roll +-10 | 0.4 (0.76) | 0.0 (0.99) | 0.0 (0.88) | U3 0.0 |
| M6 10 deg ramp, phone level | 0.0 (1.00) | 10.0 (0.97) | 10.0 (0.86) | U3 10.0 |

Selection rule, written from this table before any real bundle was run: U3 if strength >= 0.50 and >= 200 solid cells; else U2 if strength
>= 0.90; else U1 with its own (weak) strength shown. M6 is MISSED (10 deg): "up: not recoverable from this kind of clip" when the only floor
filmed is a tilted one; U2 and U3 answer the walking-surface normal, which is what walking needs, U1 answers gravity. Not hidden.

Ground: solid cells within 2 cells horizontally below the cameras, dominant height layer (2-cell bins, 3-bin window); found only if it lies
below at least half the cameras; eye height = median camera height above it. `walk: false` (with `walk_reason`) when no ground is found or the
eye plane lies outside the collision grid. The viewer then starts in fly mode, shows "No floor was filmed here: flying", and the M key stays fly.

Real bundles (DEV): numbers and picture lines are in `.pq/pq-20261111-stages/steps/53.report.md`; pictures in `runs/viewer53/r3_{garden,aloe}/`
(`tools/shot_viewer.mjs round3`, env PORT, SHOT_TIMEOUT_MS). Garden: up unchanged (0.0 deg from old, line 2 deg), walk checks same verdicts
before and after. Aloe: up moved 18.5 deg (U3), ground found, `walk: false` (eye plane outside the collision grid).
Gaps: placeholder constants in `upright.py` (top of file), `collision.py:13-14`, `viewer/src/main.ts` constants; M6; frame rate not reported.
