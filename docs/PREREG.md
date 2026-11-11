# PREREG — what is measured, how, and what counts as a result

**Status: DRAFT — not frozen.** Written 2026-11-11, before any VAL or TEST scene was trained or scored and
before any off-path number existed for any method.

Freezing: the freeze commit changes the status line to `FROZEN <date>`, fills the slots in §19 from DEV
results only, and records the sha256 of this file in `runs/ledger.jsonl`, the session card and the wiki.
After the freeze nothing here is edited in place. A change is an **amendment** appended at the bottom with a
date and a reason; every result says which version it was computed under.

Who may look at what: DEV — freely. VAL — nothing is trained or scored before the freeze (loading checks
only: image counts and sizes). TEST — not on this disk until the owner launches the sealed run.

## 1. Scene sets
`docs/DATA_SPLIT.md` at the freeze commit is the list. DEV and VAL are the rows with that role that are on
disk at the freeze (enumerated in §19). The TEST pool is the rows with role `TEST pool`.

**TEST draw.** The owner types an integer seed `S`. Pool entries are written `set/scene`. Order = the pool
sorted by `sha256(f"{S}:{set}/{scene}")` (hex, ascending). Walk the order and take a scene unless 4 scenes of
its dataset are already taken; stop at **10**. A scene whose download fails or whose reference cameras
cannot be computed is logged with the error and replaced by the next in the order. A scene is **never**
replaced because a method did badly on it. Fewer than 8 scored scenes = the result is reported as
underpowered, with no "better" verdict.

## 2. Training and test images
All lists come from `afterframe.eval.splits.canonical_split` (seed 0); nobody builds a list by hand.

| Kind of capture | Model trained on | ON-PATH test images | OFF-PATH test images |
|---|---|---|---|
| one pass (Mip-NeRF 360, ETH3D, Tanks and Temples) | arm I: `every8` train list · arm O: `sector` train list (same count) | arm I: every 8th image | arm O: one contiguous arc of camera directions, start angle = hash of the scene name |
| two passes (Nerfbusters, owner footage) | pass A minus every 8th image — one model | the held-out pass A images | pass B (if over 200 images: every k-th by sorted name, k = ceil(n/200)) |

Methods receive training images only and estimate their own cameras from them.

## 3. Reference geometry (evaluator only — no method sees it)
- Reference cameras: the dataset's own, where it registered all images together; otherwise the evaluator's
  registration over all images.
- Reference depth, in order of trust: laser scan → multi-view stereo → depth rendered from a model trained
  on all images ("oracle depth", flagged as weakest).
- A pixel of a test image is **observed** if its surface point projects inside at least 2 training frames
  and the reference depth seen from each of those frames agrees with the point's depth within 1%.
  **Unobserved**: reference depth exists and the test fails. **Unknown**: no reference depth; excluded from
  every masked number, share reported.
- **Novelty angle** of an observed pixel: the smallest angle between its viewing ray and the ray of any
  training frame that saw the same point. Bands 0–5°, 5–15°, 15–30°, 30–60°, ≥60°
  (`afterframe/eval/metrics.py: BAND_EDGES`). The edges are not moved (§19, slot S7).
- An image counts for a mask only if the mask covers at least 2% of **all** its pixels.
- Check on DEV: masks recomputed from a second depth source. If the ranking of methods on the primary
  metric changes, the masks are not trusted and the fallback in §18 applies.

## 4. Scores
- **Masked PSNR**: mean squared error over the masked pixels and three channels, range 1.0. Per image, then
  the mean over counting images = the scene value. A scene with no counting image is absent from that
  number and listed.
- **Masked LPIPS (VGG) and SSIM**: always on a composite — the method's pixels inside the mask, the real
  photo outside. Reason: measured leak of 30–58% from outside the mask with any other fill.
- **Refusing cannot help**: where a method does not claim an observed pixel, that pixel is scored as the
  training images' mean colour.
- **Failing cannot help**: a method that produces no model for a scene, or exceeds 60 minutes of GPU time
  on it, is scored on that scene as the mean-colour floor. Scenes are never dropped per method.
- **Unobserved pixels** are never credited as reconstruction. Reported separately: abstain rate (share not
  claimed), invention error (PSNR against the photo where content is shown), false-claim rate (share claimed
  with opacity ≥ 0.5).

## 5. Primary metric and guard
- **Primary**: masked PSNR on observed pixels with novelty ≥ 15°, OFF-PATH test images, scene mean.
- **On-path guard**: masked PSNR on observed pixels with novelty < 5°, ON-PATH test images, scene mean.
- With several seeds, a scene's value is the mean over seeds.

## 6. Baseline
The baseline for every "better" claim is **A1**: cameras estimated from the training images only, then the
stock splat trainer with library defaults. "stock-refposes" (the same trainer on reference cameras) is a
diagnostic, not the baseline: reference cameras were computed with the test images in the registration.

## 7. Same treatment for every method and every null
1. Cameras of the reference frame are moved into the method's frame by one best-fit move/rotate/scale on
   the training camera centres (`afterframe/eval/align.py`). Models are never transformed.
2. **raw**: rendered at that pose, scored as is.
3. **refined** (the headline variant): at most 100 steps adjusting the test camera only (six numbers, model
   frozen), then one 3×3 + offset colour map fitted over all pixels of the image. Both use the test photo;
   that is the evaluator lining up its camera, the same for all. The gain refinement gives to a model that
   is already at the right pose (the do-nothing gain, §19 S2) is reported and held against every refined
   score. Raw is always printed beside refined.
4. One configuration per method for all scenes. No per-scene tuning.

## 8. Image size
Mip-NeRF 360: `images_4` for bicycle, garden, stump; `images_2` for bonsai, counter, kitchen, room. Every
other set: reduced once by the smallest whole factor that brings the longer side to 1600 px or less, by
the evaluator's ingest, the same files for every method.

## 9. Do-nothing baselines and the ceiling (scored beside every method)
- **floor**: a flat image of the training images' mean colour.
- **N0** nearest training frame shown as it is. Nearest = smallest
  (angle between optical axes in degrees) + 60 × (distance between camera centres / scene extent).
- **N1** that frame re-projected through the baseline model's depth; pixels that miss the frame or whose
  depth disagrees by more than 5% are not claimed. **N1x4**: the four nearest frames, first valid wins.
- **oracle**: the stock model trained on training + test images. A ceiling, never a competitor.

## 10. Verdict (constants in `afterframe/eval/bootstrap.py`)
Paired bootstrap over scenes: 10,000 resamples, seed 0, 95% percentile interval of the mean difference
candidate − baseline on the primary metric. The label is the first row that applies:

| # | Condition | Label |
|---|---|---|
| 1 | the mean gain is inside 2 × the seed noise (§11) | no difference |
| 2 | interval lower bound > 0 and mean gain ≥ 0.5 dB, and the on-path guard is not more than 0.5 dB worse, and scene-mean masked LPIPS on the primary mask is not higher than the baseline's | **better** |
| 3 | interval lower bound > 0 and mean gain ≥ 0.5 dB, but the on-path guard or the LPIPS guard fails | mixed (say which guard) |
| 4 | interval upper bound < 0 | worse |
| 5 | anything else (the interval contains 0, or the gain is real but under 0.5 dB) | no difference |

With fewer than 8 scenes every label is printed as "underpowered: …" and "better" is not claimed.
No threshold above is changed after a number has been seen.

## 11. Seeds
VAL and TEST: seeds 0, 1, 2 for A1 on every scene, and for any candidate that looks better than A1 on
seed 0. The seed drives camera estimation and training alike.
DEV: seed 0 everywhere; seeds 1 and 2 only for A1's OFF-PATH arm on a fixed subset — the first 4 DEV scenes
on disk at the freeze in ASCII order of `set/scene`. Reason: cost (one 30,000-step run of garden took
1,271 s on this GPU, `runs/calib_garden_30k/metrics.json`), decided before any off-path number existed.
Seed noise σ = the standard deviation over seeds of A1's primary metric, averaged over those 4 scenes. It
is fixed at the freeze (§19, S4) and used unchanged on VAL and TEST.

## 12. Explorable range
On the OFF-PATH test images: counting outward from 0–5°, the widest band up to which, in every band so
far, method − best null (best of floor, N0, N1, N1x4) has a bootstrap 95% lower bound above 0 over scenes.
For a single scene it is printed as a description, not a tested claim.

## 13. Choosing the architecture (Stage 2, on VAL, once)
The candidate with the highest lower interval bound on the primary metric against A1, among those that:
finish on every VAL scene · take no more than 60 minutes per scene · render at 60 frames per second or
more at 1920×1080 on this desktop · use only commercially usable code and weights on the shipped path.
If no candidate is "better" than A1, A1 plus the honesty layer ships and the report says so.

## 14. Is the "not filmed" layer telling the truth (VAL)
Per 16×16-pixel block of the OFF-PATH test images: the viewer's support value against the method's mean
absolute error there. **Informative** if the Spearman rank correlation is ≥ 0.5 in magnitude with the
expected sign, pooled over VAL scenes; otherwise reported as **decorative**. Also reported: how well support
separates observed from unobserved blocks (area under the curve, 0.5 = chance) and the false-claim rate.

## 15. Measurements that do not come from images
Laser-scanned scenes: accuracy, completeness and F-score at 1, 2 and 5 cm after the camera-based alignment
of §7 only (no fitting of geometry to the scan); camera-path error. Owner footage: 12 taped distances — the
odd-numbered ones set the scale, the even-numbered ones are the check.

## 16. User test
As in `docs/PLAN.md`, Stage 5c. Primary comparison: pointing error, Afterframe against ordinary video,
randomisation test over the possible assignments, the place as the unit. One participant: the only sentence
allowed is "for this person, on these places, pointing error changed by Δ°".

## 17. Pictures
Showcase camera path of a scene = its OFF-PATH test cameras in name order, interpolated. Report strips per
scene = the test images at the 25th, 50th and 75th percentile of A1's per-image primary metric. No angle
and no image is picked by eye.

## 18. Deviations, reruns, fallback
Every rerun and every deviation is logged in `runs/ledger.jsonl` and listed in the report. If the masks
fail the second-depth-source check (§3), the headline becomes whole-image PSNR on the OFF-PATH test images,
labelled "unmasked — includes never-filmed pixels", and the masked numbers are shown as untrusted.

## 19. Slots filled at the freeze, from DEV only
- S1 stock trainer step count and the published score it was calibrated against: _open_
- S2 do-nothing gain of refinement (dB) and its learning rate; what "refined" means for a method whose
  render cannot be differentiated: _open_
- S3 second-depth-source check: agreement numbers and the trusted / not trusted outcome: _open_
- S4 seed noise σ (dB): _open_
- S5 the DEV and VAL scene lists on disk: _open_
- S6 how the two passes are told apart in Nerfbusters: _open_
- S7 per band, the number of DEV scenes with at least one counting image (a band with fewer than 3 is
  reported as "too few scenes"; the edges stay): _open_

## 20. Weaknesses stated up front
The builder also wrote the evaluator. Refinement and colour fit read the test photo. Reference cameras
come from a registration that included test images. Oracle depth is the weakest depth source and is what
most DEV scenes have. Seals: this file, the owner's seed, TEST scenes absent from disk, a different-vendor
audit of the evaluation code, and a sealed run the owner launches. They reduce the problem; they do not
remove it.
