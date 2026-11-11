# Is the viewer's "not filmed" layer telling the truth? First DEV reading (step 26)

One scene (garden, DEV). Not a verdict. Code: `afterframe/eval/honesty.py`; numbers: `runs/honesty/garden/honesty.json`
(ignored); pictures: `runs/honesty/garden/check/`. GPU job `20261111-204333-ad5a0e`, 17 s of run time.

## What is measured, in plain words
The viewer greys out splats that few training cameras saw (fewer than MIN_VIEWS, or seen from a narrow range of directions
(MIN_SPREAD_DEG); both read from `runs/honesty/constants.json`, parsed from `viewer/src/main.ts`: 3 views, 5 degrees).
We take the 23 off-path test photos of garden's "sector" split (a model trained on the training list only, 30,000 steps), render the
model, and render each per-splat support value through the same rasteriser (alpha-weighted mean). Support comes from the 161
TRAINING cameras only (asserted). We cut each image into 16 x 16 pixel blocks (blocks with any unknown pixel are left out:
3,855 of 101,088) and ask two questions: does the signal fall where the render's error is high (Spearman, expected
NEGATIVE), and does it tell blocks the evaluator calls observed (>= 90% of pixels) from unobserved (>= 90%) ones (AUC).
Signals: S1 mean n_views, S2 mean spread, S3 share not weak by the viewer's rule, S4 alpha alone, S5 = S3 x alpha
("presented as filmed", shown when >= 0.5). Blocks: 97,233 kept = 85,069 observed, 518 unobserved, 11,646 mixed.
Two arms: the full model (as scored) and the 1.5M-splat top-k selection the bundle ships (of 8,039,602).

## Table (pooled over blocks; Spearman / AUC)
| signal | full model | top-k bundle |
|---|---|---|
| S1 n_views | -0.094 / 0.849 | -0.027 / 0.935 |
| S2 spread | -0.099 / 0.875 | +0.012 / 0.916 |
| S3 not weak | -0.063 / 0.866 | +0.078 / 0.876 |
| S4 alpha | +0.053 / 0.794 | -0.413 / 0.723 |
| S5 presented as filmed | -0.019 / 0.874 | -0.363 / 0.893 |

Controls (same blocks): shuffled signals |Spearman| <= 0.004, AUC 0.49-0.52 (pass); signal = minus error -> Spearman -1.000 (pass);
signal = evaluator's observed share -> AUC 1.000 (pass); evaluator's own view count (a ceiling, never a method): Spearman -0.108 (full),
+0.077 (top-k), AUC 1.000. Even a perfect view count correlates only about -0.1 with error here.

## False claims and price
Never-filmed pixels presented as filmed (alpha >= 0.5, counted as curves.py counts): stock full model 0.9761 (step 09: 0.9761, difference 0.0000;
raw primary PSNR 21.769 also reproduces step 09). With the viewer's rule (S5 >= 0.5): **0.779**. Top-k arm: stock 0.957, with rule 0.736.
Price: the rule hides 0.9% of observed pixels (top-k 2.7%); primary-mask PSNR (observed, >= 15 deg, n=23) 21.769 -> 21.739 dB with the hidden
pixels filled by the mean colour (top-k 15.694 -> 15.954). The top-k selection itself costs 6 dB against the full model: what the viewer shows is much worse than what was scored.

## What the pictures show (DSC07979, DSC07981; photo | render | error | S3 | S5>=0.5 | evaluator mask)
The greyed-out region is the sky strip along the top edge (alpha is near zero there, so there is nothing to show). It is neither
where the error is (error is spread over foliage, table slats and edges) nor where the evaluator's unobserved mask is (fence, bushes, table rim, flower
pot outline, ground at the bottom right, which the layer shows as filmed). Neither, mostly.

## DEV reading in PREREG terms
On this one DEV scene the layer is **decorative** for error (best |Spearman| 0.099 full model; the only larger value, S4 alpha at -0.41 on top-k, is
holes in the top-k render, not support). It does separate observed from unobserved blocks (AUC 0.85-0.94, but S4 alpha alone reaches 0.79 so
part of that is just "is anything drawn") and cuts the false-claim rate from 0.976 to 0.779 at a small price. Not a VAL result.

## Limits
One DEV scene; masks from oracle depth (weakest rung); garden was filmed from all around so only 518 blocks are truly unobserved; the evaluator's
renderer (gsplat, identity camera alignment) stands in for the browser's; pixels with alpha < 1e-6 get signal 0.

## Proposed for PREREG section 14 (proposals only)
- Signal: S5 (S3 x alpha, rendered alpha-weighted) is the layer's own "presented as filmed"; Spearman and AUC reported for S3 too. Use the bundle's top-k arm as the headline (what is shown).
- Blocks: 16 x 16, full blocks only, any unknown pixel drops the block; observed / unobserved at >= 90% of pixels, otherwise mixed and out of the AUC; Spearman over all kept blocks.
- Pooling: concatenate blocks over all off-path test images, then over VAL scenes (equal weight per scene proposed: mean of per-scene Spearman).
- Threshold: keep 0.5 for "informative"; false-claim rate counted with S5 >= 0.5, reported with the price (observed share hidden, primary PSNR with and without).
- Mandatory controls beside it: shuffled, sign, ceiling, and the evaluator's view count.
