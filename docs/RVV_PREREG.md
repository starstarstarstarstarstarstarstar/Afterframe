# Reliable View Volume (RVV v1) — pre-registration

**Status: FROZEN at commit <filled by the orchestrator> — before any RVV number on the owner's room.**
Code: `afterframe/eval/rvv.py` (`VERSION = "rvv-v1.0"`), tests: `tests/test_eval_rvv.py`. The approved definition is the run plan's
section "RVV v1" (`.pq/pq-20261113-rvv/PLAN.md`); where the design notes (`design/rvv.md`) differ, the plan wins and the difference is listed in
section 12. The sha256 of this file goes into every RVV score file (`rvv.json` field `prereg_sha256`) and into `RUN.json`, never into
`runs/ledger.jsonl`. Nothing in this file was computed on the owner's room by this code.

## 1. Purpose and relation to the primary metric
RVV answers one question with one tracked number: **how large is the region around the filmed path from which the reconstruction still looks
like the real place**, at a stated reliability. It summarises the same evidence as the primary metric of `docs/PLAN.md`: the same masks
(`refgeom.observed_and_novelty`, 1 %, >= 2 views), the same masked PSNR / LPIPS on OBSERVED pixels of real held-out views. It adds no new kind
of evidence; it only says how far out that evidence reaches.

- **The claim gate does not change.** "Better" still needs the four-part test of `docs/PLAN.md` (interval lower bound > 0 · gain >= 0.5 dB ·
  on-path band not > 0.5 dB worse · masked LPIPS not pointing the other way). An RVV gain never replaces it; the "RVV larger" rule (section 10)
  requires the primary verdict not to be "worse".
- Every RVV describes ONE room. It is printed with the label **"one room: descriptive"** and is never reported as a general result.
- A method enters RVV only through pass / fail indicators of real held-out views. Generated content (any arm whose score rows carry
  `generated: true`) is scored by the same rule under the label **"plausible, unverified"** and never enters the faithful figure.

## 2. Definition
1. **Masks.** Unchanged: `refgeom.observed_and_novelty` with tolerance 1 % and >= 2 training views; reference depth from the all-photo build.
   UNKNOWN pixels (no reference depth) are in no mask and count AGAINST coverage.
2. **Descriptor kappa of a view.** For every observed ray with surface point X: (distance from the view's camera centre to the nearest training
   camera that SEES X, by exactly the refgeom rule) / (length of the view's ray to X). The view's kappa is the median over its observed rays.
   Sideways at equal distance kappa = 2 sin(theta / 2) (15 deg <-> 0.26); straight approach / retreat kappa = d / Z (magnification - 1).
   Rays: every 6th pixel from offset 3 of the view's depth map, tested against FULL-size training depth (a low-resolution training map fails
   the 1 % test on oblique surfaces). One function (`view_geometry` + `view_descriptor`) for real held-out views and virtual views. On the full
   pixel grid its observed mask equals `refgeom.observed_and_novelty` exactly (tested on random plane / occluder scenes).
   Also recorded per view: median novelty angle, observed share, unknown share, distance to the nearest training centre, motion class.
3. **Motion class.** The step from the view to its `nulls.nearest_order` frame (k = 1, poses only), expressed in the view's camera frame:
   cos(step, view axis) >= 0.5 -> the nearest frame is ahead, the view stepped **back**; <= -0.5 -> **forward**; otherwise **side**.
4. **Counting.** A view counts only if its observed share (observed pixels / all pixels, unknown against) is >= 0.5 and it has a kappa.
5. **Pass.** A counted view passes tier D (0, 3, 6 dB) when masked PSNR >= Q10 - D **and** masked LPIPS <= L90 x 10^(D/10). Q10 / L90 come from
   `limits.json` (section 3). A NaN score on a counted view is an error, never a silent drop.
6. **Reliability curve.** Counted views of all folds pooled into kappa bins: bin 0 = [0, 0.0125), bin k = [0.0125 x 2^(k-1), 0.0125 x 2^k) for
   k = 1..6, kappa >= 0.8 = overflow (listed, never in the curve). A bin **has data** only with >= 20 views from >= 3 time blocks. The walk starts
   at bin 0; **the first bin without data ends it** ("tested" bins = the unbroken run from bin 0). Monotone fit over the tested bins:
   `scipy.optimize.isotonic_regression(pass rates, weights = view counts, increasing=False)`.
7. **Frontier kappa\*(p).** 0 if the first tested bin's fitted rate is below p (or no bin is tested). Otherwise the last tested bin whose fitted
   rate is >= p; if it is the last tested bin, kappa\* = its median kappa (never beyond the last tested median); else interpolate log-linearly
   between that bin's median kappa and the next bin's median kappa at the crossing of p.
8. **Volume V_f(kappa)** of fold f, method-independent, cached per fold (`geometry_s<seed>.npz`):
   - Shells of distance to the nearest training camera centre: radii 0, r0, r0 x 1.5, r0 x 1.5^2, ... with r0 = the median step between
     consecutive training frames of the same clip; the last edge is the first radius >= the 95th percentile of valid training depth.
   - Shell volumes by a union-of-balls Monte-Carlo estimator (`scipy.spatial.cKDTree`): x uniform in a random camera's ball of radius b,
     weight 1 / (number of balls holding x); Vol(shell [a, b)) = N x vball(b) x mean(1{dist >= a} / m), 200,000 proposals per shell.
     100 positions per shell, uniform in the shell (proposals accepted with probability 1 / m). Two sampler seeds (0, 1), averaged.
   - **Free space:** a position counts if >= 2 training frames have it in view (in front, z > 1e-9, inside the image), with valid reference
     depth there, and z <= depth x (1 - 1 %); OR it lies within one median frame step of the filmed polyline (segments inside a clip only; the
     jumps between clips are not filmed path). Unknown depth never makes a position free.
   - **Headings:** 12 rotations of the capture itself, training frames floor((k + 0.5) x N / 12) of the sorted training list, with capture
     intrinsics at the benchmark size. Each virtual view gets a reference-depth render, the coverage rule (>= 0.5 observed) and its kappa.
   - V_f(kappa) = sum over shells of shell volume x share of that shell's (position, heading) pairs that are free, coverable and have
     kappa <= the frontier. A frontier of 0 counts nothing.
9. **RVV(p, D)** = mean over folds of V_f(kappa\*(p, D)), in scene units cubed. **Headline: p = 0.8, D = 3 dB, colour-fitted variant.** The
   grid p in {0.5, 0.8, 0.9} x D in {0, 3, 6} is always printed, and the raw variant beside.
   Forms beside it: kappa\* itself ("you may move kappa\* of the distance to what you are looking at"); per fold the equivalent sideways reach
   r_eq = sqrt(V_f / (pi L_f)) (L_f = filmed path length of the fold's training clips) in units, as a fraction of median training depth and in
   camera spacings (median frame step); share of the ceiling V_f(kappa\*) / V_f(last tested median). **No cubic metres**: metric scale is
   sealed with the tape sheet.
10. **Monotone by construction.** Flipping any view from fail to pass can only raise its bin's rate; the weighted isotonic fit is
    order-preserving; the frontier is non-decreasing in every fitted rate; V is non-decreasing in kappa. Blanking, refusing (scored as mean
    colour on observed pixels) or inventing pixels can only lower masked scores, so none of them can raise RVV. Tested.
    A summed "expected volume" (pass rate x bin volume) was rejected: far shells grow with distance squared and would outweigh the near-path tube.

## 3. Limits rule (`limits.json`)
Q10 = 10th percentile of masked PSNR, L90 = 90th percentile of masked LPIPS (numpy `percentile`, linear), over the **stock** arm's on-path held-out
views (`view_type == "on"`, seed 0, observed share >= 0.5) pooled over folds, separately for the colour and the raw variant; >= 20 such views or
refusal. `rvv limits` writes `<root>/limits.json` once. Rerun on the same scores: unchanged, exit 0. Different scores: refused, exit 2, the file
is never rewritten. A retrained baseline does not move the limits. Tiers D = 0 / 3 / 6 dB are error ratios 1 / 2 / 4.

## 4. Constants (as implemented; `tests/test_eval_rvv.py::test_constants_equal_the_approved_plan` pins them)
| Constant | Value |
|---|---|
| kappa bin edges | 0.0125, 0.025, 0.05, 0.1, 0.2, 0.4, 0.8 (bin 0 below the first; >= 0.8 overflow) |
| Bin has data | >= 20 views from >= 3 time blocks |
| Coverage (real and virtual views) | observed share >= 0.5, unknown against |
| Visibility | tolerance 0.01, >= 2 training views (refgeom, unchanged) |
| Ray step | every 6th pixel, offset 3 |
| Tiers; headline | 0 / 3 / 6 dB; 3 dB |
| Reliability levels; headline | 0.5 / 0.8 / 0.9; 0.8 |
| Anchors | Q10 PSNR, L90 LPIPS of the stock arm's on-path views, seed 0 |
| Variant | colour headline, raw beside |
| Free space | >= 2 frames, margin 1 %, or within one median frame step of the polyline |
| Headings | 12, floor((k + 0.5) N / 12) of the sorted training list |
| Shells | ratio 1.5, r0 = median frame step, last edge >= p95 of training depth; 100 positions each; 200,000 proposals; seeds 0 and 1 |
| Motion class | abs(cos) >= 0.5 against the view axis, step to the `nearest_order` frame |
| Time block | 3.0 s by timestamp, within fold x clip x view type; sensitivity 2.0 s and 4.0 s |
| Bootstrap | 2,000 resamples, seed 0, 95 % percentile interval |
| Validation gate | precision >= 0.7 pooled; no stratum with >= 20 predicted-reliable views under 0.5 |
| "RVV larger" | gain > 2 x seed noise; on-path pass rate drop <= 0.05 |
| Baseline arm | `stock` |

## 5. Folds, gap rule, census gate
- Folds leave2 / leave3 / leave4 of `runs/rvv/owner_room4/scenes/` (frozen by the run plan, Phase 0 step 6): **train** = odd frames of the two
  training clips minus three gap runs per clip (16, 32 and 8 consecutive list frames centred at 25 / 50 / 75 %) = 344 photos; **test** = 200
  off-path (odd frames of the left-out clip) + 112 gap (the removed runs) + 86 on-path (every 4th even frame outside the gaps) = 398 views.
- **leave3 is a confirmation fold**: no constant here was chosen on it, and nothing is tuned on it.
- **Census gate** (`rvv census`, geometry only, no scores): kappa of every test view per bin. Gate OK when every bin from 0 up to the highest
  populated bin has data. If it fails, one supplementary gap arm is trained before any score is read (run plan). An RVV whose census gate failed
  is not reported as a result.

## 6. Arms, seeds, leaks
- Arms per fold (run plan, Phase 3): floor · nearest frame · reprojected frame(s) · stock · current recipe · oracle (`all3`) · bridge (the
  existing leaky models) · Difix (files on the masks; no RVV: it has no near-path views, and it is non-commercial, research comparison only).
  Nulls and the oracle get an RVV by the same rule as live controls.
- Limits come from **stock, seed 0** only. Seed noise for comparisons comes from three seeds of the stock recipe on leave4 (`--seed-noise`).
- Leak handling is the fold builder's (Phase 0): start points only those with >= 2 training-list observations; per-fold depth copy with every map
  marked unreliable where its inference chunk held a held-out frame. The existing leave2 / leave4 models were seeded with held-out-clip geometry
  and colour: they are scored as the "bridge" arm and never set limits.
- Methods never see test images; only the evaluator registers train and test together.

## 7. Depth sources
- **Masks and descriptor of real views:** reference z-depth per view at the benchmark size (`<stem>.npy`, 0 or NaN = unknown), from the
  all-photo build (`nulls.SplatDepth`, alpha >= 0.5) unless a fold's score file names another source. The source is named wherever a result is
  reported.
- **Virtual views:** the same reference splat rendered at the virtual pose (`rvv geometry --ckpt`). Floaters can only shrink the volume because
  unknown counts against coverage.
- **Free space:** the training frames' reference depth (same source).

## 8. Statistics
- **Block bootstrap.** Time blocks: within each stratum fold x clip x view type, views sorted by `timestamp_s` (`frames.json`); a new block
  starts when a view is >= 3.0 s after the current block's first view (cut by timestamp, not frame count: clip 4 is 1/30 s per frame, clips 2-3
  1/15 s). 2,000 resamples (seed 0): blocks redrawn with replacement within their stratum; the curve, kappa\* and RVV recomputed; the bin medians
  (the curve's knots) are those of the full data; a bin's block count in a replicate is the number of drawn blocks with a view in it. 95 %
  percentile intervals for pass rate, kappa\* and RVV. Geometry is held fixed (its sampling error is the two-seed spread).
- **Paired differences** draw the same blocks for both arms, on the views counted in both.
- **Also printed:** intervals at 2-s and 4-s blocks, per-fold kappa\* (each fold alone), the share of the headline volume within one camera
  spacing of a tested passing station (the rest is extrapolation along kappa), the false-claim share on never-filmed pixels when the score rows
  carry it, the on-path pass rate.
- **Stated limit:** intervals are conditional on these three held-out paths and say so.

## 9. Validation gate and fallbacks (mandatory beside every RVV)
- Leave-one-fold-out at the headline cell: each fold's views are predicted reliable (kappa <= kappa\*) from a curve fitted without that fold's
  off-path views. 2 x 2 table predicted against measured pass; **precision** = measured passes among the predicted reliable.
- Strata: fold · view type (on-path / gap / left-out clip) · motion class (forward / side / back).
- **Gate:** precision >= 0.7 pooled and no stratum with >= 20 predicted-reliable views under 0.5 -> "validated". Otherwise the figure prints as
  **"RVV (not validated)"**, the pass table leads, and the pre-declared fallback is printed: one kappa\* per motion class (each class fitted on
  its own views), volume counted per heading with its class's frontier. No view predicted reliable -> "no claim".

## 10. The "RVV larger" rule (all required; a missing input fails its condition)
1. paired 95 % interval of the RVV difference excludes 0 (lower bound > 0);
2. gain > 2 x seed noise;
3. same sign (> 0) at all three tiers;
4. on-path pass rate at most 0.05 lower than the base;
5. primary-metric verdict not "worse";
6. the frontier sheet looked at and agreeing (`--sheet-agrees yes`; not looked at = fails);
7. printed with "one room: descriptive".
Output: "RVV LARGER" or "RVV NOT LARGER" with the failed conditions named.

## 11. What had already been seen when this was written (disclosed)
- Whole-picture held-out PSNR of the existing, leaky leave-one-clip-out models: **17.69 dB (leave4) / 9.24 dB (leave2)**, against about
  34 dB on training cameras. Both models were seeded with held-out-clip geometry and colour.
- Colour-fit gain off-path **+2.30 / +5.69 dB** against **+0.26 / +0.43 dB** on training cameras (leave4 / leave2): the colour fit flatters
  bad renders, hence raw beside.
- Pose-only fold distances (held-out camera to nearest trained camera, scene units, min / median / max): leave2 0.97 / 2.43 / 3.01 (93 % of its
  views step back), leave3 0.09 / 1.23 / 3.38, leave4 0.09 / 0.30 / 0.75. Even frames of the training clips sit <= 0.044 units from a trained
  camera. The kappa bin edges were set after these distances were seen.
- Stated expectation before measuring: clip-level held-out views will very likely fail every tier, and **the first frontier will sit within a
  few camera spacings** of the filmed path.
- Generative repainting (Difix3D+) closed about 2 % of the off-path gap and damaged filmed positions.

## 12. Choices made in this step, where the design notes differ or say nothing
- Time block 3.0 s (run plan) instead of the design's 2.0 s; sensitivity at 2.0 s and 4.0 s.
- The outermost shell edge (not fixed by the plan) is the first radius >= the 95th percentile of training depth: volume farther out is never
  counted (conservative; a truncation, not an estimate).
- Shell r0 = the median within-clip frame step (the plan fixes ratio and count only).
- The evidence share uses one camera spacing (median frame step) around each passing held-out view's centre; the design said "one bin-width".
- Bootstrap knots (bin medians) are held at the full-data values; the 2-s / 4-s sensitivity reports the headline cell only.
- Not in v1 code (design section E robustness rows, not in the plan): coverage sensitivity at 0.25 / 0.75, half-octave-shifted bins, a
  uniform-ring heading run, out-of-fold skill of angle and distance / depth, descriptor transfer. They can be added later as printed checks; they
  never change the headline.

## 13. Weaknesses (no estimator removes these)
- **Held-out views lie on 1-D paths**, so any volume is an extrapolation along kappa. No credit is given beyond the tested kappa range; the share
  of the volume near a tested passing station is printed. A never-trained "scribble" clip from the owner would measure the volume directly
  (a next-capture request).
- **One reference geometry decides masks, descriptor and free space.** If it is wrong, all three are wrong together; unknown counts against
  coverage so holes cannot inflate the volume, but a confident wrong surface can.
- **Shared depth prior:** the reference geometry and the arms can share a depth prior (MapAnything), so agreement can be partly shared error.
- **kappa is one number** for forward, side and back motion; motion strata and the per-class fallback are the check.
- **Gap views are along-path**, not off-path: the view-type stratum keeps them apart.
- **One room**, three paths, one phone: every number is "one room: descriptive".

## 14. Commands (`python -m afterframe.eval.rvv <sub>`)
- `census --scene <fold scene> --depth <folder of <stem>.npy> --frames frames.json --fold leaveK --out <root>/geometry/leaveK [--images images]
  [--device cpu]` -> `descriptors.json` + `census.json` (geometry only).
- `geometry --scene ... --depth ... --frames ... --fold leaveK --out <root>/geometry/leaveK --ckpt <reference run> [--seed 0|1] [--device]`
  -> `geometry_s<seed>.npz`.
- `limits --root <root> --views views.json [--arm stock]` -> `limits.json` (write once).
- `table --root <root> --views views.json --prereg docs/RVV_PREREG.md [--set DEV] [--n-boot 2000] [--seed 0] [--frames frames.json]`
  -> `rvv.json` + `rvv.md` (grid, curve, validation table, census, capture effort).
- `compare --root <root> --views views.json --cand <arm> --base <arm> --seed-noise <x> --primary-verdict <BETTER|SAME|WORSE>
  [--sheet-agrees yes|no] [--variant colour|raw] [--n-boot] [--seed]` -> the "RVV larger" verdict (last line JSON).
