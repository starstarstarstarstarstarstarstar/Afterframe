# Bundle budget (step 38)

Question: the viewer ships a cut-down copy of the trained model (`scene.spz`). How many splats must it keep so that what a person sees is
within 0.5 dB of the model that was scored (faithful) and still draws at 60 fps (drawable)? This applies PREREG section 19 slot S9; it does not shape it.

Tool: `tools/bundle_budget.sh NAME` (DEV scenes only; any other name exits 2) builds bundles on the CPU for budgets 1.5M / 3M / 5M / all and
three keep-orders (volume = the shipped rule, opacity, random-seeded), then ONE high-priority GPU job scores each through the model's own scoring
path (`afterframe/export/budget.py`). Results: `runs/bundle_budget/garden/grid.json`.
Reference model: `runs/dev/garden/ref_O_s0` (8,039,602 splats, the model step 26 scored; the brief named `calib_garden_30k`, step 26's honesty.json says ref_O_s0).

## Known answers (checked before any table number is trusted)
- K1 the "all splats" row scores 21.769 dB on the primary mask, the model's own scorer says 21.769 (same number): pass.
- K2 the shipped rule at 1.5M splats scores 15.694 dB (selection only) against step 26's 15.69: pass.
- K3 at "all", every order keeps the identical subset: pass. K4 the .spz holds 1,500,000 splats; one changed byte still decodes with a different hash: pass.
- K5 decoded .spz against the in-memory subset: 34.5 dB agreement (1000 views), so the file costs about 0.0 to 0.1 dB.

## Table (garden, primary mask, raw colour; model = 21.77 dB)
| splats | order | spz MB | loss vs model, selection only (dB) | loss vs model, from the .spz file (dB) | file masked PSNR (dB) |
|---|---|---|---|---|---|
| 1500000 | volume | 35.5 | 6.08 | 6.05 | 15.72 |
| 1500000 | opacity | 35.8 | 7.04 | 7.06 | 14.71 |
| 1500000 | random | 37.2 | 8.09 | 8.09 | 13.68 |
| 3000000 | volume | 71.9 | 3.32 | 3.31 | 18.46 |
| 3000000 | opacity | 73.5 | 1.55 | 1.65 | 20.12 |
| 3000000 | random | 74.2 | 4.19 | 4.19 | 17.58 |
| 5000000 | volume | 121.1 | 1.16 | 1.19 | 20.58 |
| 5000000 | opacity | 125.2 | -0.03 | 0.03 | 21.74 |
| 5000000 | random | 123.6 | 1.51 | 1.53 | 20.24 |
| all | volume | 198.5 | 0.00 | 0.05 | 21.72 |

Reading: the shipped rule (volume order, 1.5M) loses 6.1 dB. Opacity order is far better at every size. Only 5M splats in opacity order is within
0.5 dB (0.03 dB); 3M opacity loses 1.65 dB. Random order is worst. The smallest faithful bundle is 5M splats = 125 MB of .spz.

## Frame rate (Part D)
VOID: the card was not idle (60 % utilisation by other processes), nothing measured. Re-run `runs/bundle_budget/fps_job.sh`. Measured at 1920x1080 with the browser's 60 Hz limit left on; a median at 16.7 ms means the limit is what was read,
not the renderer. Pass bar fixed before any number: median >= 59.5 fps.

## What this does not show
One scene (garden). Not the slot until the other DEV scenes are run (same tool, `NAME`). No picture strips were made (cut for time).

## Proposed slot S9 text
Slot S9 (proposed, garden only, not yet the slot): the bundle budget is the smallest splat count, in the best-scoring keep-order of volume / opacity / random,
whose exported .spz scores within 0.5 dB of its own trained model on the primary mask AND draws at a median of >= 59.5 fps at 1920x1080. If none does, the label is
"no faithful drawable budget" and the bundle is reported at its measured loss. Garden: opacity order, 5,000,000 splats (0.03 dB); frame rate not measured (void run).
