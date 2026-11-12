# PREREG — what is measured, how, and what counts as a result

**Status: DRAFT — not frozen.** Written 2026-11-11, before any VAL or TEST scene was trained or scored and
before any off-path number existed for any method.

Freezing: the freeze commit changes the status line to `FROZEN <date>`, fills the slots in §19 from DEV
results only, and records the sha256 of this file in `runs/ledger.jsonl`, the session card and the wiki.
After the freeze nothing here is edited in place. A change is an **amendment** appended at the bottom with a
date and a reason; every result says which version it was computed under.

Who may look at what: DEV — freely. VAL — nothing is trained, rendered or scored before the freeze. Allowed
before the freeze: the evaluator's mechanical ingest (§8: undistort, resize, write the cameras in the common
layout; for a scene that ships no cameras, the evaluator's own registration over all its images, §3) and its
pass/fail self-checks, reported as image counts, sizes and PASS/FAIL only — no VAL image is
viewed, no VAL camera statistic, off-path ratio or split size is printed. (Reason: an ingest crash found after
the freeze would force a code change after the freeze.) TEST — not on this disk until the owner launches the
sealed run.

## 1. Scene sets
`docs/DATA_SPLIT.md` at the freeze commit is the list. DEV and VAL are the rows with that role that are on
disk at the freeze (enumerated in §19). The TEST pool is the rows with role `TEST pool`.

**TEST draw.** The owner types an integer seed `S`. Pool entries are written `set/scene`. Order = the pool
sorted by `sha256(f"{S}:{set}/{scene}")` (hex, ascending). Walk the order and take a scene unless 4 scenes of
its dataset are already taken; stop at **10**. A scene whose download fails or whose reference cameras
cannot be computed is logged with the error and replaced by the next in the order. A scene is **never**
replaced because a method did badly on it. Fewer than 8 scored scenes = the result is reported as
underpowered, with no "better" verdict.

**Details of the walk — written 2026-11-11, before any seed was typed and with no pool scene on this disk**
(draft: the owner may overturn them). A scene that is replaced (download failed, or no reference cameras)
does not count toward its dataset's 4. The replacement is the next scene in the order after the last one
looked at; a scene passed over earlier because its dataset was full is not revisited. If the order runs out
before 10, the run has the scenes it has. A method failing on a scene is never a reason to replace the
scene: the method is scored as the floor there (§4). In the sealed run every scene is named `set/scene`:
the pool's `mipnerf360_extra/flowers` and VAL's `nerfbusters/flowers` are two different scenes. The report
of a run is written into that run's folder, so a rerun can never overwrite an earlier report.

## 2. Training and test images
All lists come from `afterframe.eval.splits.canonical_split` (seed 0); nobody builds a list by hand.

| Kind of capture | Model trained on | ON-PATH test images | OFF-PATH test images |
|---|---|---|---|
| one pass (Mip-NeRF 360, ETH3D, Tanks and Temples) | arm I: `every8` train list · arm O: `sector` train list (same count) | arm I: every 8th image | arm O: the off-path hold-out below (same count as arm I) |
| two passes (Nerfbusters, owner footage) | pass A minus every 8th image — one model | the held-out pass A images | pass B (if over 200 images: every k-th by sorted name, k = ceil(n/200)) |

Methods receive training images only and estimate their own cameras from them.

**The off-path hold-out of a one-pass capture** (`splits.offpath_split`; `canonical_split("sector", …)`
returns its lists). Two candidate hold-outs, each fixed by a hash of the scene name and nothing else:
- **sector** — one contiguous arc of camera **positions** (not viewing directions) around the centroid of
  all cameras, measured about the cameras' mean up direction; start angle = `sector_start_deg(scene, 0)`.
- **ball** — the cameras nearest in position to one anchor camera, `ball_anchor(scene, names, 0)`.

**Off-path ratio** of a test list = (median distance from a test camera to its nearest *training* camera)
÷ (median distance from any camera to its nearest other camera). It is about 1 when test cameras sit
between their neighbours and grows as they move away from every training camera; rotating, shifting or
scaling the world does not change it.

Rule: the sector if its ratio is ≥ **1.5** (`OFFPATH_MIN_RATIO`); otherwise the ball if its ratio is ≥ 1.5;
otherwise whichever ratio is larger, and the scene is marked **"no off-path arm"**. A marked scene is kept
and scored like any other — which pixels count is still decided per pixel by the novelty angle (§3), not
by this ratio. Every results table prints, per scene, the rule used and the ratio. A pose set with a
mirrored or scaled rotation, or a NaN, is refused.

Why a fallback: on a straight walk the "arc" is a scatter of frames along the path — an every-8th split
under another name (ratio 0.97–1.16 on 12 synthetic walks, where the ball gives 4.2–4.8).
Why 1.5: measured on the 8 DEV scenes from camera positions alone — no image, render or score enters the
ratio:

| DEV scene | images / test | every 8th | sector | ball | rule |
|---|---|---|---|---|---|
| bicycle | 194 / 25 | 1.01 | 3.08 | 2.86 | sector |
| bonsai | 292 / 37 | 0.94 | 5.80 | 3.11 | sector |
| counter | 240 / 30 | 1.02 | 7.60 | 2.76 | sector |
| garden | 185 / 24 | 1.03 | 1.68 | 1.67 | sector |
| kitchen | 279 / 35 | 1.00 | 7.11 | 2.51 | sector |
| room | 311 / 39 | 1.03 | 3.06 | 3.05 | sector |
| stump | 125 / 16 | 0.87 | 2.53 | 3.59 | sector |
| ETH3D courtyard | 38 / 5 | 0.81 | 3.32 | 1.13 | sector |

1.5 lies between the largest every-8th ratio (1.03) and the smallest sector ratio (1.68). Garden is the
closest call: its off-path arm is only 1.68 camera spacings from the training path. All eight DEV scenes
keep the sector, so no list used so far has changed (garden: 161 train / 24 test, unchanged).

## 3. Reference geometry (evaluator only — no method sees it)
- Reference cameras: the dataset's own, where it registered all images together; otherwise the evaluator's
  registration over all images.
- Reference depth, in order of trust: laser scan → multi-view stereo → depth rendered from a model trained
  on all images ("oracle depth", flagged as weakest).
- **One depth source per scene, never mixed inside a scene**: the most trusted source that scene has, for the
  test frame and for every training frame alike. A pixel that source does not cover is unknown, even where
  a weaker source has a depth for it — mixing would turn a disagreement between two sources into
  "unobserved". Where a scene has a second source, the masks are also built from it alone and the primary
  metric is printed from both (the check below). Written 2026-11-11, when masks existed for garden only
  (oracle depth) and for no scene with a laser scan. Cost, known in advance: on courtyard (DEV) the laser
  covers 0.660 of the pixels, so about a third of each photo is unknown there and enters no masked number.
- **Laser depth** is the scan's points drawn into the image at its written size: the nearest point in a
  pixel wins, nothing is widened and no hole is filled. A far point can show through the gap between two
  near points, and that pixel then carries the depth of a surface the camera cannot see. One fixed rule
  removes this, **on every laser scene alike**: a pixel whose depth is more than 5% beyond the median depth
  of the covered pixels in its 9×9 neighbourhood becomes unknown
  (`afterframe/eval/refgeom_scene.py: see_through_mask`). The rule can only remove a depth, never add one,
  and reads no photo and no method output. Known-answer test (a sparse near wall in front of a dense far
  wall): 7.8% of pixels returned the hidden wall without the rule, 0.0% with it, and no other pixel was
  removed; with the near wall taken away the far wall was returned everywhere, so the test can see it.
  On courtyard (DEV) the rule removes 0.42% of covered pixels over its 38 images (2.11% in the worst
  image). It is always on, not switched by a measured share, because for VAL and TEST scenes that share
  may not be printed (§1). Courtyard's masks, built with the rule: on-path arm observed 0.735 / unobserved
  0.002 / unknown 0.263; off-path arm 0.580 / 0.110 / 0.310 (without the rule: unknown 0.261 and 0.309).
  Control — each training frame given the depth map of the frame 5 places on: observed falls to 0.007 and
  0.009, so the depth test is what decides "observed".
- **When the evaluator's all-images model does not fit the card — written 2026-11-11 18:21, after the
  all-images training of ONE scene (aloe, DEV) had run out of memory twice (once beside a 7.1 GiB job of
  ours; once with other processes holding about 2.0 GiB, the model at 7,729,705 splats at step 9,500 of
  30,000), and before a capped model existed for any scene** (draft: the owner may overturn it).
  An out-of-memory failure of this training beside more than 3,072 MiB of other processes is the machine's
  (the line and the reading of §4) and the training is re-run unchanged. With 3,072 MiB or less beside it,
  the failure is the model's own size, and the training is re-run ONCE with one change: once the model holds
  **6,000,000** splats no splat is added (pruning and everything else as before). The scene is marked
  "capped reference" in every table. 6,000,000 is a memory number: a round count below the largest that is
  known to have trained to the end on this card (garden, 8,039,602) and below the count at which aloe
  failed. It was picked knowing those two counts and no mask or score from any capped model, and it is not
  moved. Before a mask from a capped model is used for any scene, a known-answer check on garden (DEV; the
  cap binds there): garden's all-images model is trained again with the cap, the sector-split and
  on-path masks are rebuilt from it, and the SAME renders of the stock pipeline on reference cameras are
  scored on both sets of masks. The capped reference is trusted only if all three hold: the primary number
  moves by at most 0.10 dB; the on-path guard moves by at most 0.10 dB; the count of test photos that count
  in the ≥ 15° mask changes by at most 2. The share of pixels given the same class by both sets is printed
  beside them, with no line (its noise floor between two uncapped models is not known). If the check fails,
  or the capped training itself runs out of memory by its own size, the scene is **not scoreable: no
  reference geometry** — out for every method and every null alike, logged with the error; in the TEST walk
  of §1 it is replaced like a scene whose reference cameras cannot be computed. Nothing here is decided by
  how any method scores, and a method's own out-of-memory failure stays under §4 (floor, never a cap).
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
- The 1% tolerance was written before any mask existed and is not moved. Masks at 0.5%, 2% and 5% are
  computed as a sensitivity table and printed beside the headline, never used for a verdict. First reading
  (garden, oracle depth, sector split, 24 test photos): share of pixels observed 0.899 / 0.946 / 0.969 /
  0.982 at 0.5 / 1 / 2 / 5%; photos counting in the 15–30° band 23 / 22 / 22 / 21; in the 30–60° band
  21 / 12 / 7 / 5. A looser tolerance lets more training frames count as having seen a point, so the
  smallest angle shrinks: the 30–60° band depends strongly on the tolerance, the primary mask (≥ 15°) much
  less. No method score existed when this was read.

## 4. Scores
- **Masked PSNR**: mean squared error over the masked pixels and three channels, range 1.0. Per image, then
  the mean over counting images = the scene value. A scene with no counting image is absent from that
  number and listed.
- **PSNR cap**: a per-image PSNR above **60 dB** is recorded as 60 dB (`metrics.PSNR_CAP_DB`) before the
  scene mean. Reason: a render identical to the photo has infinite PSNR and one such image would make a
  scene mean infinite; rounding a perfect image to 8 bits already costs 58.92 dB, so no honest score sits
  above the cap.
- **No number is computed around a hole**: a NaN or infinite value in an image, a scene score, the seed
  noise or the LPIPS difference stops the computation with an error.
- **Masked LPIPS (VGG) and SSIM**: always on a composite — the method's pixels inside the mask, the real
  photo outside. Reason: measured leak of 30–58% from outside the mask with any other fill.
- **Refusing cannot help**: where a method does not claim an observed pixel, that pixel is scored as the
  training images' mean colour — a refused pixel scores exactly what the floor (§9) scores there, so
  refusing can lift a render that is worse than the floor up to the floor and never past it.
- **Failing cannot help**: a method that produces no model for a scene, or exceeds 60 minutes of GPU time
  on it, is scored on that scene as the mean-colour floor. Scenes are never dropped per method.
  - **"Produces no model" — written 2026-11-11, when no method had failed on any scene** (draft: the owner
    may overturn it). Exactly one of: (a) the method's own camera estimation for the scene and arm places
    fewer than 3 training photos (`a1.MIN_REGISTERED`); (b) its camera estimation ran to its end and
    returned no reconstruction at all, in two separate runs; (c) its training failed in two different queue
    jobs. A job still waiting, a missing file, a scoring failure or a crash of the evaluator is NOT a
    failure of the method: that scene is "pending" and its comparison "incomplete" (§13). The floor is
    written only by `afterframe.eval.floor_dev`, from that recorded evidence — never from a typed flag,
    never over a real score.
  - **Out of memory beside company is the machine's failure — written 2026-11-11 17:31, after ONE such
    failure had been seen and before its re-run** (draft: the owner may overturn it). What was seen: the
    baseline's first off-path training on garden (DEV, queue job `20261111-194024-2bb215`) ended in a CUDA
    out-of-memory error with the training itself holding 14.45 GiB, eight other processes holding
    3,694 MiB together (five of them this project's own test runs and jobs: 3,026 MiB), 1.07 GiB free and
    a request for 1.20 GiB refused. No score existed for that arm. Rule, the same for every method, every
    do-nothing baseline and the oracle: a training that ends in an out-of-memory error counts toward (c)
    only if the error message's own list shows the other processes on the card holding **3,072 MiB or
    less** together (`gpuq.SMALL_LIMIT_MIB`: the most this project's queue is built to run beside a
    training). Above that line it is printed as "environment failure (out of memory, others held N MiB)",
    run again by the same command and not counted. At or under the line it counts: a method that does not
    fit this card beside the owner's desktop has failed here. A message that lists no holders counts.
    **The line was chosen knowing the 3,694**: at the queue's other constant (4,096 MiB) this failure
    would have been the first of the two that (c) needs. Nothing is floored either way, and a scene that
    truly cannot be trained fails again with the card to itself. No allocator setting is changed for one
    method and not for another.
  - **The 60 minutes** (same date, same status; no method's time had been read when this was written): the
    wall time, from `runs/ledger.jsonl`, of the queue job(s) in which the method estimates cameras on the
    card and trains, per scene and arm; the worse arm counts. Where the same job also scores, its whole
    time counts (that can only push a method over the line). The evaluator's own jobs — reference geometry,
    masks, do-nothing baselines, scoring in a job of its own — are not the method's time. A time over the
    line is measured once more with nothing else of this project running; the second time counts and both
    are printed.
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
the evaluator's ingest, the same files for every method (area averaging; a remainder on the right or bottom
edge is cropped first).

Lens: a source that comes with lens-distortion coefficients (Nerfbusters) is undistorted by the ingest
**before** the reduction, with the dataset's own coefficients (OpenCV, `alpha = 0`, cropped to the valid
rectangle, so every output pixel comes from inside the source photo). Methods and the evaluator both work on
these undistorted, reduced files; no method is scored on a distorted photo. A lens model the ingest cannot
undistort exactly is refused, not approximated.

Several cameras: where a scene's images come from more than one camera or size (the three ETH3D scenes),
each image keeps its own intrinsics and all are cropped from the top-left to the common size — a crop that
moves no principal point. Methods get no intrinsics; they estimate their own.

**Accepting a scene.** A scene enters a table only if the ingest's self-checks pass on the files every method
will be given (`afterframe/ingest/checks.py`, constants there): (1) image count, finite poses, proper rotations;
(3) the written scene loads again through the common loader; (5) **reprojection** — the dataset's own 2-D
observations, carried through the ingest's own pixel mapping, land within 1.0 px (median) of its 3-D points
projected with the written cameras, while two deliberately wrong versions (an axis flip left out; each image
given the pose of the image 10 places on) are more than 20 px off; (2R) **image content** — for image pairs
chosen from poses alone, the share of feature matches that agree with the written cameras is at least 0.9 of
the share reached by a geometry fitted to those matches themselves, while two wrong versions reach at most
0.5; fewer than 6 usable pairs is a fail. No check uses a method's output. For VAL and TEST scenes only
PASS/FAIL leaves the check. A scene that fails is not used and is not looked into before the freeze; a TEST
scene that fails is logged and replaced by the next in the order (§1). Laser coverage is reported for DEV but
does not decide: pixels without laser depth are "unknown" (§3), and their share is printed.

**A scene that ships no cameras** (Tanks and Temples image sets). The evaluator registers all its images
together — one shared lens with distortion terms, estimated, then every image undistorted and reduced as
above. The scene is accepted only if at least 95% of its images register in one model AND the checks above
pass on the written files. Images that did not register are removed from the scene before any split is
drawn (they have no reference pose, so they can be neither a training nor a test image); their count is
printed for DEV and withheld for VAL. For such a scene check 5 says only that the ingest's pixel mapping
and written cameras agree with the registration they came from; whether the registration fits the photos
rests on check 2R alone. Written 2026-11-11, before either such scene (Barn, DEV; Church, VAL) was registered.

Owner footage has no calibrated lens. How its frames are prepared is slot S8 (§19).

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
| 1 | \|mean gain\| ≤ 2 × the seed noise σ (§11) — in either direction | no difference |
| 2 | interval lower bound > 0 and mean gain ≥ 0.5 dB, and the on-path guard is not more than 0.5 dB worse, and scene-mean masked LPIPS on the primary mask is not higher than the baseline's | **better** |
| 3 | interval lower bound > 0 and mean gain ≥ 0.5 dB, but the on-path guard or the LPIPS guard fails | `mixed (on-path guard)`, `mixed (LPIPS guard)` or `mixed (on-path guard, LPIPS guard)` |
| 4 | interval upper bound < 0 | worse |
| 5 | anything else (the interval contains 0, or the gain is real but under 0.5 dB) | no difference |

Edges: a gain of exactly 0.5 dB, an on-path change of exactly −0.5 dB and an equal LPIPS all pass their
check; a gain of exactly 2σ is inside the noise.
The seed noise σ is required: without it no label is given (`verdict` refuses to run).
With fewer than 8 scenes behind the primary number **or** behind the on-path guard, the label is printed
as `underpowered: <label>`, and row 2 reads `underpowered: candidate ahead` — the word "better" is not
printed.
No threshold above is changed after a number has been seen.

## 11. Seeds
VAL and TEST: seeds 0, 1, 2 for A1 on every scene, and for any candidate that looks better than A1 on
seed 0. The seed drives camera estimation and training alike.
In the sealed TEST run the seeds of each method are fixed in the frozen recipe (`sealed_recipe.json`, field
`seeds`); no stage of the run chooses them. A1: [0, 1, 2]. The candidate VAL selected (it looked better than A1
on VAL seed 0, or it would not be in the run): [0, 1, 2]. Any other method that rides along: [0], and its
comparison then carries the label `one seed:` and no verdict (§10). Reason: the renders are hashed once, before
any score is computed, so nothing inside the run may depend on a score. (Added 2026-11-11 22:45, in this draft,
before any VAL or TEST scene was trained or scored; the earlier sentence could be read as "decide on TEST seed
0", which the hash-before-score order forbids. For the owner to accept or change before the freeze.)
DEV: seed 0 everywhere; seeds 1 and 2 only for A1's OFF-PATH arm on a fixed subset — the first 4 DEV scenes
usable at the freeze in ASCII order of `dataset/scene` (the registry's dataset folder, then the scene name;
with today's registry: eth3d/courtyard, mipnerf360/bicycle, mipnerf360/bonsai, mipnerf360/counter — computed
by `afterframe.poses.sfm_dev.seed_scenes`, never typed into a script). The earlier wording said `set/scene`;
"set" meant the dataset folder, and the wording was corrected on 2026-11-11 before any A1 score existed on
any scene. Reason: cost (one 30,000-step run of garden took
1,271 s on this GPU, `runs/calib_garden_30k/metrics.json`), decided before any off-path number existed.
Seed noise σ = the standard deviation over seeds of A1's primary metric, averaged over those 4 scenes. It
is fixed at the freeze (§19, S4) and used unchanged on VAL and TEST.

## 12. Explorable range
On the OFF-PATH test images: counting outward from 0–5°, the widest band up to which, in every band so
far, method − best null (best of floor, N0, N1, N1x4) has a bootstrap 95% lower bound above 0 over scenes.
For a single scene it is printed as a description, not a tested claim.
A band counts only scenes that have at least one counting image in it (section 3: the 2% rule) for the method and
for at least one null. A band behind fewer than 3 such scenes, or with no data, ENDS the walk: the range is the last
band before it, and the table prints the number of scenes behind every band beside the range. Three is the fewest
scenes for which resampling scenes can give anything but the scenes themselves; the rule can only make the range
shorter, never longer. It was written on 2026-11-11 before any A1 score existed on any scene (the table builder,
commit `017b9fc`, had 0 of 22 arms scored).

## 13. Choosing the architecture (Stage 2, on VAL, once)
The candidate with the highest lower interval bound on the primary metric against A1, among those that:
finish on every VAL scene · take no more than 60 minutes per scene · render at 60 frames per second or
more at 1920×1080 on this desktop · use only commercially usable code and weights on the shipped path.
If no candidate is "better" than A1, A1 plus the honesty layer ships and the report says so.
VAL will hold fewer than 8 scenes (6 are on disk as this is written — two of them, century and Church, not
yet cleared for use — and no VAL scene has been scored), so
by §10 the VAL label can never read "better". For this choice only, `underpowered: candidate ahead` — all
four conditions of row 2 met — is enough to be chosen. Choosing is not claiming: the word "better" can only
come from the sealed TEST run with at least 8 scenes, and the report says which label the choice rested on.

**One entrant per candidate — written 2026-11-11, when no candidate had a score on any test image** (the
only candidate numbers in existence were 2,000-step wiring checks on training photos; draft: the owner may
overturn it). A candidate that was built in several variants enters the choice above, and every table
that prints a label of §10, as exactly one of them, named here:
- A2 = `full_prune3` (all four switches of `docs/A2.md`). `mcmc`, `aa`, `exposure`, `full` and `a1_prune3`
  are an ablation: shown beside it, never given a label, never swapped in.
- A3 = its one chain (cameras from the feed-forward model, stock trainer).
- A5 = `a5_capped` (never more splats than A1 ended with on the same scene and split, so a gain cannot be
  "more splats"). `a5` is shown beside it, never given a label.
- A3m = its one chain: cameras from MapAnything (the Apache checkpoint and the commit pinned in
  `docs/PINS_MAPANYTHING.md`), the whole training list in one pass (no chunking: `runs/a3m/garden/settings.env`),
  then A3's chain token for token with only the camera model swapped. It is a candidate of its own with its
  own label, not a variant of A3. Named 2026-11-11 at 22:24, when it had trained no model and had no score on
  any test image: its only numbers were the camera checks B1 to B3 on garden's training photos
  (`docs/A3M.md`). It enters no table before the source its package fetches at run time (DINOv2 through
  `torch.hub`) is checked against the content hash in `docs/PINS_MAPANYTHING.md` and its runs are offline
  (draft: the owner may overturn it).
A variant added later is an ablation unless it is named here before it has a score. The entrant is not
changed after a number: if an ablation row beats its entrant, the report says so in those words and the
entrant's label stands.
A candidate arm that has not run is "pending", and a comparison in which any scene is pending for either
method prints "incomplete: n of m scenes" and no label — a label over only the scenes a candidate happened
to finish would drop scenes per method (§4).

**Unknowns, ties and how the four conditions are read — written 2026-11-11, when no candidate had a score
on any test image, no frame rate and no training time read** (draft: the owner may overturn it).
- A condition whose value does not exist yet (no frame-rate measurement, a scene still pending) is neither
  met nor failed: the choice reads "undecided: <candidate> needs <what>", and no candidate ranked below it
  is chosen until the value exists.
- Two entrants whose lower bounds are equal to two decimals of a dB: the one with fewer GPU minutes on its
  worst scene (§4) is chosen; still equal, the lower number in the name (A2 before A3 before A5).
- "Finish on every scene": no scene of the set scored as the floor for that candidate.
- "60 minutes": as measured in §4, worst scene.
- "60 frames per second": the viewer's frame rate on the candidate's bundle at the budget slot S9 picks
  (§19), measured by the S9 instrument. A measurement taken while another process uses the card is void —
  neither met nor failed.
- "Commercially usable": read from the licence text shipped with each package and each checkpoint on the
  path that is actually run — not from a paper, and not from a sibling repository that is not on the path.
  It is a reading, not a legal opinion; the report prints the row with its source.

## 14. Is the "not filmed" layer telling the truth (VAL)
Per 16×16-pixel block of the OFF-PATH test images: the viewer's support value against the method's mean
absolute error there. **Informative** if the Spearman rank correlation is ≥ 0.5 in magnitude with the
expected sign, pooled over VAL scenes; otherwise reported as **decorative**. Also reported: how well support
separates observed from unobserved blocks (area under the curve, 0.5 = chance) and the false-claim rate.

Fixed on 2026-11-11, after the first DEV reading (garden only) and before any VAL number
(instrument: `afterframe/eval/honesty.py`, reading: `docs/HONESTY_DEV.md`):
- **Signal.** The layer's own "presented as filmed" value: per splat, "seen by enough training cameras" times
  opacity, drawn with the same rasteriser and averaged by alpha (S5 in the instrument). The plain support
  value without alpha (S3) is printed beside it. Support is computed from training cameras only; no test
  camera or test photo enters it.
- **Expected sign.** Negative: more support, less error.
- **Which model.** The splats the viewer actually draws (the exported bundle, section 22) are the headline;
  the full trained model is printed beside it.
- **Blocks.** Full 16×16 blocks only. A block with any pixel of unknown depth is dropped. A block is
  "observed" or "unobserved" when at least 90% of its pixels are; other blocks are "mixed" and stay out of the
  separation score but stay in the rank correlation.
- **Pooling.** One rank correlation per scene over all kept blocks of all its off-path test images; the
  pooled value is the mean of the per-scene values (each scene counts once). The same for the separation score.
- **False-claim rate and its price.** Never-filmed pixels shown as filmed, without the layer and with the
  layer's rule (signal ≥ 0.5). Beside it: the share of observed pixels the rule hides, and the primary score
  with those pixels filled by the mean colour (section 4: refusing cannot help).
- **Controls printed with every reading:** shuffled signal (correlation near 0, separation near 0.5); signal =
  minus the error (correlation −1); signal = the evaluator's observed share (separation 1); and the
  evaluator's own count of training cameras per pixel, as a ceiling no method can have.
- The first DEV reading was "decorative" (garden: correlation −0.02 on the full model against the 0.5 line;
  the greyed area was the sky, not the error). The 0.5 line is not moved because of it.

## 15. Measurements that do not come from images
Laser-scanned scenes: accuracy, completeness and F-score at 1, 2 and 5 cm after the camera-based alignment
of §7 only (no fitting of geometry to the scan); camera-path error. Owner footage: 12 taped distances — the
odd-numbered ones set the scale, the even-numbered ones are the check.

**Additions of 2026-11-11 19:20 — written before any geometry number existed for any method on any scene, before
any mark was clicked and with no tape sheet seen (draft: the owner may overturn them).** The paragraph above names
the measures and not what is measured; these lines fix it.
- **The method's geometry** is what its own depth render shows from its own training cameras: for each training
  camera the method renders expected depth at the scoring image size; a pixel counts if its accumulated opacity is
  0.5 or more; its point is back-projected with the method's own camera and moved into the reference frame by the
  camera-based alignment of §7 — nothing else moves it. One rule for every method. A method that cannot render
  depth is reported "geometry: no depth render" and has no number.
- **Where it is judged: only where the laser has an answer.** A method pixel is scored if the evaluator's laser
  depth map for that training camera (the map of §3, see-through rule included) has a point at that pixel.
  *Accuracy at τ* = the share of scored method points whose nearest laser point is within τ. *Completeness at τ* =
  the share of laser points seen by at least 2 training cameras (the §3 rule) whose nearest method point is within
  τ. *F* = their harmonic mean. τ = 1, 2 and 5 cm. Both clouds are thinned to one point per 5 mm cell before any
  distance is taken (written down because density changes completeness). Per scene only: nothing is pooled over
  fewer than 3 laser scenes.
  *Addition of 2026-11-11 19:41, written before the instrument existed and before any geometry number:* "one
  point per 5 mm cell" left open WHICH point. It is the mean position of the points that fall in the cell; the
  cells are the axis-aligned grid of the reference frame (cell index = floor(coordinate / 0.005 m)). The result
  does not depend on the order of the points.
- **Camera-path error**: after the §7 alignment, the root-mean-square and the largest distance between the
  method's training-camera positions and the reference ones, in centimetres, beside the length of the path, and
  the median rotation difference in degrees. The alignment is fitted on these same cameras, so this is a residual
  and is called one.
- **Descriptive only.** Geometry numbers get no §10 label and decide nothing in §13. They are printed for A1 and
  for every entrant on every laser scene of the set being reported.
- **Tape (owner footage).** Each numbered mark is clicked in at least 3 pass-A frames and triangulated with the
  method's own cameras; the click file is hashed into the ledger before the tape sheet leaves the phone. A mark
  whose reprojection residual is above 4 pixels at the scoring size is dropped and listed; a distance with a
  dropped end is "not measured", never guessed. Scale = the one factor that minimises the squared error on the
  odd-numbered distances. Check = the even-numbered distances: error in cm and in % each, their median and their
  largest. The tape's own repeatability (the two measures of each distance) is printed beside them, and a check
  error no larger than it is reported as "within the tape". The 4-pixel line and the 3-frame line are not moved
  after a click exists.

## 16. User test
As in `docs/PLAN.md`, Stage 5c, with the design fixed in code (`afterframe/study`, `docs/STUDY.md`; written and
tested on 2026-11-11, before any place was chosen or reconstructed and before any answer existed).
- **Assignment.** Places go to arms by a seeded Latin square (`design.assign`): every block of places holds every
  arm once. The place list is written into this file at the freeze; the assignment seed and the question seed are
  the owner-typed seed `S` of section 1, so the builder picks neither.
- **Questions** come from a fixed seeded rule over reference camera positions and photo names (`questions.generate`),
  before any bundle of that place exists. A question kind a place cannot support is left out and recorded, never
  padded. The truth is never written to the answer log.
- **Primary comparison:** A (Afterframe) against V (ordinary video) on the place mean of pointing error; the place
  is the unit; exact two-sided randomisation test over all relabelings (`analysis.randomisation_test`); effect =
  mean(A) − mean(V) with a percentile bootstrap interval over places — crude at 4 places per arm, read as a rough
  width. Fewer than 4 places in either arm: the primary result is "not testable" and no p-value is given.
- The smallest reachable p with 4 + 4 places is 2/70 = 0.0286, reached only if every A place beats every V place.
- Other arm pairs are secondary and uncorrected. P (360 video) shows more than the other arms by construction; A
  against P is reported, not claimed as like for like.
- **Method-blind block** (the only blinded part): at least 60 trials, exact two-sided binomial test against 0.5.
- **Recognition:** accuracy on filmed areas, and the confident-wrong rate (confidence 4 or 5) on never-filmed areas.
- One participant: the only sentence allowed is "for this person, on these places, pointing error changed by Δ°".
  Presence and preference answers are reported as opinion.
- The test's ability to say "no" was checked by simulation (300 seeds): no arm effect gives p ≤ 0.05 in 3.7% of
  runs, a large effect is found in 100%, shuffled labels 3.0% (`tests/test_study_analysis.py`).

**Additions of 2026-11-11** — written before any place was fixed, any sitting held or any answer given, and after
the first search for places returned 0 usable of 25 probed (`docs/STUDY_PLACES.md`). Draft: the owner may overturn them.
- **Which test runs.** `N360` = the number of 360 clips that pass the written rule of `docs/STUDY_PLACES.md` at the
  freeze. The rule's five lines are not loosened to reach a count.
  - `N360` ≥ 16: the four-arm test of the plan on the first 16 clips in the order `sha256(f"{S}:{id}")`.
  - `N360` < 16: P is not an arm. V, X and A run on the 12 two-pass captures of the Nerfbusters set
    (`docs/DATA_SPLIT.md`: 2 DEV, 3 VAL, 7 pool names), 4 places per arm, AFTER the sealed TEST run and with the
    frozen pipeline; pool captures are fetched only then. V is the capture's own pass A video if the dataset's video
    archive holds one for all 12, otherwise the pass A frames in file order at 10 frames per second — one rule for
    all 12, never mixed. X and A are built from pass A only. Every question uses pass B positions and photos.
  - The two DEV captures were used to tune the pipeline: the result is given on all 12 and, descriptively, on the
    other 10. If any of the 12 cannot be fetched or gives no reference cameras, the primary result is "not
    testable"; no place is added from elsewhere.
  - P is then shown on min(`N360`, 4) places after the other sittings and reported as opinion only, or as
    "P: not testable" when `N360` = 0.
  - After the questions of each place the page asks "had you seen this place before today?". A yes is flagged and
    the result is given with and without flagged places. The builder puts no picture of the 12 captures in a reply,
    a report or the wiki before the sittings (the two DEV ones exist in `runs/` folders the owner can open).
- **A player that does not load** (`docs/STUDY_PLAYERS.md`). Before the first sitting a scripted check, not the owner,
  loads every place with its assigned arm three times; ready within 30 s each time is a pass. A V, P or X player
  that fails is fixed only by a change applied to every place of that arm. A place for which the frozen pipeline
  produced nothing to show (no bundle for A, no model for X) is NOT a player failure: the place stays, its questions
  are asked with nothing explored, and the answers count — failing cannot help (section 4). During a sitting: not
  ready within 30 s, or "cannot play" → the place stops, one line (place, arm, reason) is logged, no answer is
  recorded, and the same place is offered again with the same arm after the cause is fixed; the arm is never
  changed to get a place through. A place whose exploring started before the stop is flagged "partly seen" and the
  result is given with and without it. A place that still cannot be shown lowers its arm's count (below 4 = "not
  testable"). The number of problem lines per arm is reported beside the results.
- **A stop after exploring has started** (added 2026-11-11 19:55, before any sitting, any real place and any answer;
  draft: the owner may overturn it). Two things stop a place once its clock is running: the player itself says
  "cannot play" (an error message from the player page), or the participant presses the one written key
  combination for "technical problem" (Ctrl + Shift + P; shown once on the instruction page, never on the explore
  screen). Both are handled alike: the player is removed, one line is logged (place, arm, reason, seconds explored;
  reason "reported by the participant" for the key), no answer is recorded, the place is flagged "partly seen" and
  is offered again with the same arm after the cause is fixed. A stop can therefore never change which arm a place
  gets or remove a place, and the number of such lines per arm and per reason is reported beside the results.
  Nothing else stops a place: there is no silent watchdog that decides a picture "looked frozen".
- **What each arm is built from on a two-pass capture** (added 2026-11-11 20:00, before any place was prepared;
  draft: the owner may overturn it). One clip per place, made by the rule above from pass A, is the ONLY input of
  all three arms: V plays that clip; A is what `afterframe make` at the frozen commit turns that clip into, opened
  in the project's viewer; X is the stock pipeline's model (A1) of the same clip, cut to the same splat budget by
  the same rule as A's bundle (slot S9), opened in the third-party viewer exactly as shipped. If the frozen
  pipeline is A1 itself, X and A hold the same model and differ only in the viewer, and the report says so in
  the sentence that gives the A-against-X result. Where a person starts in X and in A is the first camera of the
  clip, looking the way it looked; nobody places a start by hand.
  A place's questions never use the evaluator's masks except for the recognition item, which needs "filmed" and
  "never filmed" photos: a pass B photo is "filmed" if at least 80% of its pixels with reference depth are
  observed (section 3), "never filmed" if at most 20% are; photos in between are not used. A place without
  reference geometry, or with fewer than 3 photos of either kind, has no recognition item (recorded, not padded).
- **Size of the 360 clip.** 3840 × 1920 if the pre-flight page, in the browser used for the sittings and with the
  graphics card otherwise idle, shows under 2% dropped frames on two runs in a row; otherwise 2880 × 1440 for every
  place. Decided once, before the first sitting. If neither size passes, P runs at 2880 × 1440 and the dropped share
  is reported as a limit of the P arm.

## 17. Pictures
Showcase camera path of a scene = its OFF-PATH test cameras in name order, interpolated. Report strips per
scene = the test images at the 25th, 50th and 75th percentile of A1's per-image primary metric. No angle
and no image is picked by eye.

Camera path ids: showcase, strip-p25, strip-p50, strip-p75

`showcase` = a frame of the showcase path above; `strip-pNN` = the strip built on the test image at that
percentile. Every picture in a report carries one of these ids in its manifest line, or `tools/check_report.py`
refuses it. A picture made any other way (a viewer screenshot, a camera set by hand) has no id: it cannot
enter a report until its rule and its id are written in this section, before that picture exists. Added
2026-11-11, when no document of this project embedded a picture; draft: the owner may overturn it.

## 18. Deviations, reruns, fallback
Every rerun and every deviation is logged in `runs/ledger.jsonl` and listed in the report. If the masks
fail the second-depth-source check (§3), the headline becomes whole-image PSNR on the OFF-PATH test images,
labelled "unmasked — includes never-filmed pixels", and the masked numbers are shown as untrusted.

## 19. Slots filled at the freeze, from DEV only
- S1 stock trainer step count and the published score it was calibrated against: _open_
- S2 do-nothing gain of refinement (dB) and its learning rate: _open_.
  What "refined" means for a method that cannot take the camera steps — **rule written 2026-11-11, before
  any score of such a method existed on any test image** (draft: the owner may overturn it). A method takes
  the camera steps of section 7 only if the gradient that reaches the six camera numbers through its
  renderer agrees with a finite-difference gradient on a made-up scene: cosine at least 0.9 and size ratio
  between 0.5 and 2, checked once when the method is wired in. A method that fails this check, or whose
  render cannot be differentiated at all, gets no camera steps: its headline variant is **colour** (the
  aligned pose plus the same colour map, which is what the do-nothing baselines of section 9 get), and for
  the verdict of section 10 it is compared with A1's **colour** score on the same scenes — never with A1's
  refined score, which would hand A1 the do-nothing gain. The row is labelled "compared without camera
  steps" and shows both methods' raw and colour numbers. No second, method-specific nudge is built.
  First case: A5 (flat-disc splats): cosine 0.818, ratio 1.915 → no camera steps. When that was fixed the
  only A5 numbers in existence were 2,000-step wiring checks on training photos.
- S3 second-depth-source check: agreement numbers and the trusted / not trusted outcome: _open_
- S4 seed noise σ (dB): _open_
- S5 the DEV and VAL scene lists on disk: _open_
- S6 how the two passes are told apart in Nerfbusters: **filled 2026-11-11 from the dataset's documentation,
  before any Nerfbusters scene was trained or scored.** `frame_NNNNN` = pass A (training capture);
  `frame_1_NNNNN` = pass B (evaluation capture). Sources: the authors' experiment instructions
  (`ethanweber/nerfbusters`, `README_NERF_EXPERIMENTS.md`: "--eval-mode eval-frame-index
  --train-frame-indices 0 --eval-frame-indices 1"), their `README.md` ("two videos where one is for training
  and the -eval one is for evaluation"), and the nerfstudio `nerfbusters-changes` data parser (frame index
  read from the file name). URLs in `docs/PINS_DATA.md`. It rests on code and a README, not on a per-scene
  table from the authors.
- S7 per band, the number of DEV scenes with at least one counting image (a band with fewer than 3 is
  reported as "too few scenes"; the edges stay): _open_
- S8 owner footage: how frames are chosen from the video and whether and how they are undistorted before
  methods and the evaluator see them: **filled 2026-11-11** (code: `afterframe/ingest/video.py`, record:
  docs/VIDEO_INGEST.md). The clip is cut into at most 150 equal time windows by presentation timestamp; the
  sharpest frame of each window (variance of the Laplacian) is kept, turned upright, and reduced once by the
  smallest whole factor that brings the longer side to 1600 px or less. HLG / PQ video is first converted
  to 8-bit BT.709 (zscale + mobius); no other colour change. Cameras are estimated on those frames with ONE
  shared camera with two radial terms (COLMAP RADIAL, lens centre fixed at the image centre); every
  registered frame is undistorted with the estimated terms (valid rectangle, no black border) before any
  method or the evaluator sees it. Frames that do not register are listed and dropped. The same code
  prepares pass A and pass B.
  What the one check showed (a clip built from the DEV scene Nerfbusters aloe, pass A, 150 frames): 150 of
  150 registered; camera centres within 0.32% of the path length of the dataset's cameras (median 0.16%;
  control with the dataset cameras shifted by 10 places: 2.4% median). Camera directions differ from the
  dataset's by a median of 1.36 degrees after the centres-only fit — **above the 1 degree line the check
  was given** (control: 7.6). A fit that also uses the directions leaves 0.35 degrees, which points to a
  near-constant tilt, but the cause is not established; the dataset's off-centre lens centre accounts for
  0.28 degrees at most. Nothing was changed after seeing this. Not tested at all: a real phone clip, HEVC,
  a stabilised clip, rolling shutter.
- S9 the export budget of the viewer bundle (section 22): how many splats, chosen by which rule, and the
  measured loss against the trained model on the DEV scenes: _open_.
  **The rule that will fill it — written 2026-11-11, when exactly one budget on one DEV scene had been
  scored (garden, 1.5 million: 15.69 dB against 21.77) and no other budget, order or scene** (draft: the
  owner may overturn it):
  1. Budgets tried: 1.5 million, 3 million, 5 million, and all splats. Orders tried: the exporter's order
     as it stood on 2026-11-11 (largest opacity × volume first), opacity alone, and a seeded random order
     (the do-nothing order: an order that does not beat it is not an order).
  2. A (budget, order) pair is **faithful** if, on every DEV scene that has a trained A1 model at the
     freeze, the bundle as shipped — decoded from the bundle file itself, not from the trainer's
     checkpoint — is at most 0.5 dB below its trained model on the primary mask (colour variant).
  3. It is **drawable** if the viewer holds a median of at least 60 frames per second at 1920 × 1080 on
     this desktop with the graphics card otherwise idle. A measurement taken while another job holds the
     card is void and counts as not measured.
  4. Picked: the smallest budget that is faithful and drawable, with the best-scoring order at that
     budget. If no pair is both, drawable wins: the largest drawable budget ships and the bundle is called
     "lossy" as section 22 says. If no valid frame-rate measurement exists at the freeze, the slot says
     "frame rate not measured", the smallest faithful budget ships, and the report carries that sentence
     beside every frame-rate claim; if nothing is faithful either, 1.5 million stays and is called lossy.
  5. A model with fewer splats than the budget ships whole. The 0.5 dB and 60 lines are not moved after
     a number is seen.

## 20. Weaknesses stated up front
The builder also wrote the evaluator. Refinement and colour fit read the test photo. Reference cameras
come from a registration that included test images. Oracle depth is the weakest depth source and is what
most DEV scenes have. Seals: this file, the owner's seed, TEST scenes absent from disk, a different-vendor
audit of the evaluation code, and a sealed run the owner launches. They reduce the problem; they do not
remove it.
The off-path threshold of §2 (1.5 camera spacings) was set after looking at the camera positions of the 8
DEV scenes; it has not been checked on any walk-through capture, only on synthetic ones. Garden clears it
by 0.18.
The learning rate of the test-camera nudge (0.001) was chosen on garden alone, by a test that knocks a
camera off by a known amount and measures how much is recovered — no method comparison enters it. On
reference cameras, where there is nothing to recover, the nudge still adds 0.131 dB to the stock model;
that is why it is applied to every method alike and the un-nudged score is always printed beside it.
A rule above was broken once: on 2026-11-11 the ingest step's report printed three VAL check statistics
(electro: laser coverage 0.581 against a bar of 0.60, and 0.26 for one image; century: the control shares of
the axis check, about 0.02) where only PASS/FAIL was allowed. No VAL image was viewed and nothing was
trained, rendered or scored; the numbers are outputs of ingest self-checks, not of any method. They are
listed here so a reader can weigh it.
Where a scene ships no cameras, and for the seven Mip-NeRF 360 scenes, the reference cameras come from the
same family of software (COLMAP) that the baseline A1 uses on the training images. A method that estimates
cameras another way is lined up to a reference that A1 resembles by construction; the size of that
advantage is not measured here. The laser-scanned ETH3D scenes are the only ones whose reference cameras
were refined against something other than the photos.
The scene-acceptance rule of §8 is a second version. The first image check failed two scenes (art, DEV;
century, VAL) and was then found to rest on a control that cannot work: leaving out the axis flip gives the
true geometry with the image mirrored, and for two cameras that differ by a sideways move that is the same
geometry — shown on synthetic cameras, where the "wrong" version kept over 95% of matches. The replacement
(checks 5 and 2R, thresholds 1.0 px / 20 px / 0.9 / 0.5) was written down before it was run on any scene and
no threshold was changed afterwards. It was, however, written knowing which scenes the first version had
failed. Under it art and century pass and **electro (VAL) fails** — on our files and again on the dataset's
own images with the dataset's own cameras — so electro is out of VAL. Why it fails is not known: VAL
statistics are withheld and the scene was not looked at. VAL is therefore 4 scenes with cameras
(delivery_area, car, century, flowers) plus Church if its cameras can be computed.
The see-through rule for laser depth (§3) was written after courtyard's (DEV) unfiltered laser masks and
one of its depth pictures had been looked at, and its two numbers (5%, a 9×9 neighbourhood) were proposed
by the step that measured the problem. They were fixed on a synthetic two-wall test before the masks were
rebuilt, and the rebuild moved courtyard's unknown share by 0.2 points. No method had been scored on
courtyard, and no VAL or TEST laser scene had been opened, when the rule was fixed.
The out-of-memory rule of §4 reads the error message's own list of other processes, and that list is
incomplete (disclosed 2026-11-11 19:00; the 3,072 MiB line is not moved because of it). In both failures
seen so far the listed numbers do not fill the card: garden's off-path training (job
`20261111-194024-2bb215`) — card 24,074 MiB, the training 14,797, the listed others 3,694, free 1,096,
leaving about 4,490 MiB held by something the message does not name; the evaluator's all-images training
on aloe (job `20261111-195606-86b792`) — the training 16,650, the listed others 1,992, free 223, leaving
about 5,210 MiB unnamed. The rule therefore undercounts the company a training had, which can only push a
failure toward "counts against the method", never away from it. It is kept because the message's list is
the one record written at the moment of failure that every method gets alike. The report must print the
unnamed share beside any failure the rule counts, so a reader can weigh it (`failure_cause` does not
compute it yet on 2026-11-11: open work, and a counted failure is not reported without it). The second failure above is the
evaluator's own model, not a method's: it falls under §3 (capped reference), not under §4.

## 21. Moving scenes (Stage 4) — measured, never claimed
- This lane is outside the sealed TEST and outside the verdict of section 10. Every moving-scene number is DEV,
  descriptive and labelled so. No method is chosen by it and no sentence says a method "works" on moving scenes.
- Before the first moving-scene number is computed, this section is extended with: the data source actually used
  (the authors' release of the planned set needs a sign-in; a third-party copy is used only if its file list shows
  the fixed test cameras, and it is named as a copy), the scene list, which cameras train and which test, which
  pixels count (only those the training clip could have seen), how the moving region is separated from the still
  background, and the two do-nothing baselines (a still reconstruction that ignores motion; the training frame
  nearest in time). A number computed before that text exists is not reported.
- A scene where the camera in effect circles a frozen subject is listed and not counted as evidence.

Extension written 2026-11-11, before any moving-scene number of any method exists (data: `docs/MOVING_DATA.md`):
- **Source.** A third-party copy (Hugging Face `sibicatleychandar/iphonedataset-shapeofmotion`, tagged
  Apache-2.0), not the authors' release, which needs a Google sign-in. Not verified: that the copy equals the
  release, the data licence beyond the host's tag, metres, and that its depth is the phone's lidar.
- **Scenes.** paper-windmill and block — the only 2 of the 7 listed scenes whose file lists show the two
  fixed cameras. Both DEV. Two scenes: nothing here can be called more than descriptive.
- **Train / test.** Train = the handheld camera's frames (`splits/train.json`). Test = the frames of the two
  fixed cameras (`splits/val.json`). Methods get the training frames and the copy's cameras for them (camera
  estimation on moving footage is not what this lane measures; this is said beside every number).
- **Pixels that count.** Those the copy's `covisible` mask marks true in the fixed camera (what the handheld
  camera could have seen).
- **Moving against still.** Each fixed camera never moves, so its own frames give the split with no model:
  the still background is the per-pixel median over that camera's frames; a pixel at one instant is "moving"
  when it differs from that median by more than a threshold. The threshold is fixed by the step that builds
  the lane, from a made-up clip with a known moving square and from mask pictures of the two scenes, before
  any method is scored. Known limit: shadows and exposure drift land in "moving".
- **Do-nothing baselines.** (a) A still reconstruction: the stock trainer on all training frames as if nothing
  moved. (b) The training frame nearest in time, shown as it is.
- **Scores.** The scores of section 4 on the counted pixels, printed three ways: all, still only, moving only.
  Each fixed camera gives one point: its score against the median angle between its viewing direction and
  the handheld camera's at the same instant.
- **"Circles a frozen subject".** No exclusion line is set: the two scenes' camera-swing numbers (10.7 and
  11.5 degrees per second; 21.7 and 13.3 degrees net from first to last frame) were seen before a line could
  be fixed, so a line now would be chosen knowing which scenes it removes. Both scenes are reported with
  these numbers beside them.
- The camera conversion of the reader was proven by a depth-carrying check with two wrong-camera controls
  (`docs/MOVING_DATA.md` section 4): a wiring check, not a result.

## 22. What ships is what is scored
A trained model can hold more splats than a browser can draw, so the viewer bundle may be a selection of
them. On garden (DEV), 2026-11-11, the bundle then in use (1.5 million of 8.04 million splats) scored 15.69 dB
on the primary mask against 21.77 dB for the full model — a loss larger than any gain this study hopes to find.
- The verdict of section 10 stays on the model as trained (the primary metric is not changed).
- Beside every headline score the report prints the same score for the exported bundle ("as shipped").
- Everything that describes what a person sees — the explorable range (section 12), the viewer's boundary,
  section 14 and the user test's Afterframe arm — is computed on the bundle as shipped.
- If a bundle is more than 0.5 dB below its trained model on the primary mask, the report calls that bundle
  "lossy" in the same sentence as the method's verdict, and no verdict label is quoted for the viewer.
- The export budget (how many splats, chosen how) is picked on DEV by a written rule and fixed in section 19
  before the freeze.
