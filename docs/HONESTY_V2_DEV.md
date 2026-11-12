# "Not filmed" layer, second attempt (step 56): signals that depend on where you look from

One DEV scene (garden), full trained model `runs/dev/garden/ref_O_s0` (8,039,602 splats, 161 training cameras), 24 off-path test photos,
masks `runs/refgeom/garden/sector`, 16x16 blocks, same as step 26 (`docs/HONESTY_DEV.md`). Code `afterframe/eval/honesty2.py`, tests
`tests/test_honesty2.py` (12 pass), numbers `runs/honesty2/garden/{honesty2.json,table.txt}` (ignored), pictures `runs/honesty2/garden/check/`.
GPU jobs: `20261112-005955-2c4f48` (failed: device bug, fixed), `…-011140-fc1ae7` (half A maps + 4 leak poses), `…-011846-cd6cae` (rest + leak on all 24).
Not a verdict on the layer: one scene.

## Controls (printed before any V number)
C1 shuffled max |Spearman| 0.0043 PASS; C2 minus error -1.0000 PASS; C3 leak: every test photo swapped for noise, all 24 poses recomputed,
largest absolute difference 0.0, test photos actually read 0 PASS (note: the per-splat residual V4 is computed once from training data and
cached; the query-time part is what was recomputed; gradient atomics make the residual itself not bit-repeatable). C4 texture alone (std of the
render in the block) Spearman -0.438. C5 (distance to nearest training camera, one number per photo) -0.298.
A half-A-only dry run (to find crashes) was printed after C1-C3 had passed on 4 poses; half B was loaded once, in the final run.

## Half A (12 photos; Spearman / partial given texture / AUC observed vs never-filmed)
V1 -0.325/-0.377/0.800 · V2 -0.292/-0.267/0.927 · V3 -0.607/-0.519/0.837 · V4 -0.574/-0.456/0.611 · V5 -0.161/-0.169/0.625 · S3 -0.081/-0.065/0.898 ·
S5 -0.030/-0.008/0.915. Combined = rank average of the two strongest partials, V3 and V4: -0.711/-0.626/0.781.

## Half B (12 photos, once)
| signal | Spearman | texture taken out | AUC | observed blocks hidden / never-filmed claimed (half A threshold) |
|---|---|---|---|---|
| V1 | -0.336 | -0.400 | 0.695 | 5.4% / 51.5% |
| V2 | -0.239 | -0.244 | 0.862 | 3.9% / 28.1% |
| V3 | -0.575 | -0.491 | 0.734 | 0.0% / 100% (threshold lands on "no answer") |
| V4 | -0.591 | -0.476 | 0.542 | 5.4% / 83.6% |
| V5 | -0.189 | -0.221 | 0.654 | 1.4% / 66.1% |
| S3 | -0.069 | -0.071 | 0.803 | 4.9% / 38.6% |
| S5 | -0.009 | +0.002 | 0.789 | 4.8% / 39.8% |
| **V3+V4** | **-0.725** | **-0.645** | 0.681 | 5.2% / 76.0% |
Pixel level, half B (never-filmed shown as filmed, stock 0.984): combined at half A's threshold 0.791, hiding 6.2% of observed pixels, primary PSNR 21.961 -> 20.300;
S5 at half A's threshold 0.620, hiding 7.8%, 20.979; S5 at the viewer's 0.5: 0.831, hiding 0.7%, 21.940.

## Verdict words (PREREG s14 line -0.5, not moved; the combined signal is the one the rule fixes)
Combined V3+V4: **informative on garden** (plain -0.725, texture out -0.645). Best single by half A, V3: plain -0.575 beyond the line, texture-free -0.491
just short of it: the signal follows texture partly, not only filming. S5: **decorative on garden** (-0.009). So SOME training-only signals do follow
error here; the step-26 signal does not. They follow "how wrong", NOT "never filmed": their AUC for never-filmed blocks (0.54-0.73) is worse than S3/S5 (0.80),
and as a claim rule the combined signal cuts the false-claim rate less than S5 does at the same 5% hiding budget (0.79 vs 0.62).

## Pictures (DSC07980, DSC07982; looked at)
The combined signal darkens (untrusted) hedge foliage, grass, leaf clutter and table-slat edges, i.e. where the error map is bright; the table top and flat paving stay trusted.
It only partly coincides with the evaluator's red mask (fence strip, bottom-left ground, vase foliage are marked; much red foliage is still shown as filmed). Agrees with the numbers:
error-following with a large texture component.

## Cost to the viewer (text only)
V4 alone: 1 byte per splat (8 bit residual), 1.5 MB for the 1.5M-splat bundle, one extra alpha-weighted varying in the shader: runs in a browser. V3 needs the 4 nearest training
photos and their depth maps at runtime plus a warp per frame: offline only. So the combined signal is offline only; V4 (-0.591 plain, -0.476 texture-free, half B) is the deployable candidate,
and the bundle top-k selection (step 38) changes it, which was not measured here. V1/V2 need all 161 depth maps: offline only.

## Repeat on another DEV scene (once its scored run and support exist)
`.venv/bin/python -m afterframe.eval.honesty --run RUN --name courtyard --out runs/honesty/courtyard --support-only` (GPU, via gpuq) then
`gpuq submit --name honesty2_courtyard --priority high --timeout 900 -- env CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH .venv/bin/python -m afterframe.eval.honesty2 --stage maps --half all --leak-n 24 --run RUN --name courtyard --masks runs/refgeom/courtyard/sector --out runs/honesty2/courtyard`
then `CUDA_VISIBLE_DEVICES= .venv/bin/python -m afterframe.eval.honesty2 --stage table --run RUN --name courtyard --masks runs/refgeom/courtyard/sector --out runs/honesty2/courtyard`.

## Gaps
V1-V5 all built. 12.2% of splats were never seen by a training pixel (V4 gives them the 99th-percentile residual). Half B has 171 never-filmed blocks only. Full model, not the shipped top-k bundle.
Oracle-depth masks. The half-B claim threshold is on a rank scale for the combined signal. Own picture function used instead of honesty._picture (its panel labels are fixed to step 26's signals).
