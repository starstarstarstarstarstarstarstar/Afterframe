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
