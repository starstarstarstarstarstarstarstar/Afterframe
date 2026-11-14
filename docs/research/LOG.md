# Research log (draft, orchestrator) — run pq-20261113-rvv

Format per experiment (CLAUDE.md §6): hypothesis · why · success criterion · cost · smallest experiment · result · refutation attempt · decision.
Predictions are written BEFORE the data exists; the time of writing is on each entry. Becomes `docs/research/LOG.md` in Phase 6.
All numbers: one room, descriptive. "Off-path" = views of the left-out clip; "gap" = views inside a removed run of a training clip; "on-path" =
even frames between training frames.

## X0 — the committed recipe reproduces the uncommitted build (written 20:15, before the job ran)
- Hypothesis: `train_a2` at R0 `2063dc2` with the room recipe gives the stored leave4 score. Known answer 17.6868 dB (whole picture, raw, 200 views).
- Success: within ±0.3 dB (tolerance fixed in PLAN.md before the run). A miss is investigated, not a stop.
- Cost: ≈16 GPU-min, full size. Job `20261114-011849-637fa7` → `runs/rvv/owner_room4/models/repro/2063dc2/leave4full_s0`.
- Result (20:39): **17.6261 dB** vs stored 17.6868 → −0.06 dB, inside ±0.3: PASS. 845,188 Gaussians (stored 849,836), 950 s (933 s), 4.11 GiB.
  Source: `…/leave4full_s0/model/metrics.json` `test_psnr_mean`. Not shown: bit-identity (GPU training is not deterministic here).

## X1 — opacity reset has never fired (written 20:32, before any reset-arm score exists)
- Fact (checked 2026-11-13): gsplat 1.5.3 `strategy/default.py:195` `if step % self.reset_every == 0 & step > 0:` is never true. Smoke
  (`models/smoke_reset/6506cb1/leave4_s0_3100/log.txt`): with the pilot switch, `opacity reset at step 3000: n=226157 max 1.0000 -> 0.0100`.
- Hypothesis H1: the missing reset leaves stray semi-transparent matter that training views do not need and held-out views see as fog; a working
  reset removes part of it. Why it might help: the reset is the standard 3DGS mechanism against floaters (everything must re-earn its opacity,
  what does not is pruned). Why it might not: the room recipe already punishes matter in front of the surface on training views (depth term) and
  thick / needle shapes; resets can also cost detail in regions few cameras see.
- Prediction (L4, current recipe + reset minus current recipe, seed 0): off-path primary (masked PSNR, novelty ≥ 15°) +0.2 to +0.6 dB, best guess
  +0.4; on-path within ±0.3 dB; Gaussian count 60–80 % of the no-reset count. P(off-path gain ≥ 0.5 dB) ≈ 35 %; P(worse than −0.2 dB) ≈ 20 %.
  Refuted (as a material cause) if the off-path gain is < 0.5 dB or inside 2σ of the seed noise (arms A3).
- Cost: 1 training (≈10 GPU-min) + L2 for the sign check. Switch ≈10 lines, default off. Pilot worktree `pilot-reset` `6506cb1`, never merged.
- Decision it changes (PLAN.md Phase 4 §6): gain ≥ 0.5 dB with on-path loss ≤ 0.5 dB → judged first as candidate #0 and, if it passes the
  independent judgment, becomes the base for the next mechanism. Otherwise recorded as "bug real, effect on this room below the bar".
- Result: (pending)

## X2 — leaks in the fold builds (written 20:32, before any fold score exists)
- Arms on L4, benchmark size, seed 0: `cur` (clean start points, depth v2) · `cur_leaky` (today's all-82,261-point start + joint depth maps) ·
  `cur_depthv1` (clean start, depth v1 = joint maps with the 55 photos beside the left-out clip switched off) · `cur_jointdepth` (clean start,
  joint maps, all on; backfill).
- Predictions: `cur_leaky` − `cur`: whole-picture raw off-path +0.3 to +1.0 dB (points seen only by the left-out clip carry its colours);
  masked observed pixels +0.1 to +0.4 dB. `cur` − `cur_depthv1`: off-path +0.2 to +0.8 dB (guidance at the nearest training cameras).
  `cur_jointdepth` − `cur`: within ±0.3 dB (the depth-context leak itself is small).
- Decision it changes: a leak effect > 0.5 dB on masked pixels means every earlier room number (17.69 / 9.24 dB) is quoted as an upper bound and
  the bridge arms are labelled "leaky"; a v1-vs-v2 gap > 0.5 dB confirms depth guidance beside the test path is a lever (lane 3).
- Result: (pending)

## X3 — depth maps from training photos only (fold inputs v2; written 20:32, before the maps exist)
- Why: the independent check of the fold inputs showed v1 removed depth guidance from exactly the training cameras nearest the off-path views
  (200/200, 65/200, 184/200) and that every joint map was inferred together with same-clip test frames.
- Known answers expected: names = lists/train.txt; ≥ 330 of 344 maps reliable per fold (joint run: 1,585 of 1,599); held-back relative depth
  error median near the joint run's 0.040; against the joint maps on photos v1 kept: median |new/old − 1| ≤ 0.03.
- Refuted / investigate if: reliable < 300, or held-back error median > 0.06, or the disagreement with the joint maps exceeds 0.05.
- Result: (pending)

## X4 — stock vs current recipe on clean folds (written 20:32, before any fold score exists)
- Prediction: current − stock, off-path primary on L4: +1.0 to +2.5 dB; on-path within ±0.3 dB; L2 (step back, ≈9 dB whole-picture): both near
  the floor, difference within ±1 dB.
- Result: (pending)

## X5 — is depth accuracy the cause? (written 20:50, before any of these arms exists)
- Pointers from the harvested lanes (CPU pilots and 2-to-30-view smokes on the old leaky full-size builds; not yet decisive):
  off-path "free-space matter" sits at the surface depth of the TRAINING views for 81 % (leave4) / 99.4 % (leave2) of its weight
  (`runs/investigate/2-splats/HARVEST.md`); the depth maps are 4.3 % off (median, n = 525k points) against 1.7 % for the all-photo build's depth;
  where the model is wrong at training cameras the prior is wrong with the same sign in 75 % of cases (20-photo smoke;
  `runs/investigate/3-geometry/HARVEST.md`); the deployable carve deletes 38 % of true-surface points (not safe as is); the zone instrument
  failed its own check (31 % surface-OK at own cameras, bar 95 %), so no error budget by class is quoted.
- Hypothesis H5: the model's surfaces are a few percent off along the training rays because it follows the depth maps; seen from another
  direction that is displaced matter. Not stray junk, so a reset would not remove it.
- Arms on L4, seed 0, benchmark size: `cur_oracle` (depth target = the all-photo build's depth at the training cameras, constant weight;
  uses all photos, so it is a BOUND and never a candidate) · `cur_const` (`--depth-inv-final 1.0`) · `cur_local` (maps with the smooth
  per-photo correction of `depth_align --local`: deployable, no new code).
- Predictions (off-path primary, minus `cur`): oracle +1.0 to +3.0 dB, best guess +1.5; const −0.3 to +0.5; local +0.1 to +0.6.
  Refuted as a material cause if the oracle arm gains < 1.0 dB (then every "better depth" idea is cut).
- Decision it changes: oracle gain ≥ 1 dB → the candidate is the best deployable depth improvement (local correction, a multi-view fused
  depth target), built on top of the reset if X1 holds.
- Result: (pending)

## Wave 2a results (21:30; five agents on Sonnet / Opus; all on EXISTING models, the fold models being the old leaky full-size builds)
- **Zone instrument** (`runs/investigate/2-splats/ZONES_DEBUG.md`): the "surface pieces at r = 1.07" headline was an artefact of the first zoning
  with the depth prior as reference. Against the camera solve's own sparse points the all-photo model's depth is 0.997 x the point depth (per view
  0.994-1.001): NO offset. With per-pixel zoning the own-camera check is 0.722 surface-OK (bar 0.95 not met; bar not moved): 9 % of blend weight
  lies outside +-5 % of the surface (5.0 % in front, 4.0 % behind): streaks on the ceiling, a band along picture borders, the couch. Use the
  model's own-camera shares (OK 0.72, veiled ~0.11, see-through ~0.10) as the do-nothing baseline of any budget. Picture looked at by the agent.
- **Reference depth** (`runs/investigate/5-benchmark/out/w2*`): all-photo splat depth vs tracked points within 1 % / 5 %: 0.351 / 0.805
  (n = 738,152); garden known answer reproduced 0.813 / 0.982; depth prior on the room 0.148 / 0.577. By triangulation angle: 0-5 deg 0.192 / 0.612,
  30+ deg 0.559 / 0.918 (so part of the disagreement is the sparse points' own noise). Cloud z-buffer vs splat depth agree within 5 % on
  0.65-0.79 of pixels. Reading: on the room the reference geometry is good to about 5 %, not to 1 %; masks are an upper bound on trust.
- **Real-pixel ceiling** (`runs/investigate/4-alternatives/out/gpu_leave{4,2}_old/realpixel.json`, 25 off-path views per fold): training photos
  reprojected through ORACLE depth vs the fold model on the same pixels: leave4 +0.54 dB raw / +1.24 dB after colour fit at 92 % of the picture
  (18.28 vs 17.74 raw; 22.11 vs 20.87 colour); leave2 +5.86 / +3.76 dB but only 18 % of the picture. Through the MODEL's own depth: -0.28 / -0.18 dB
  (leave4). Reading: a hybrid of real pixels does not beat the splat without better geometry; even with oracle geometry real pixels reach only
  about 22 dB after a colour fit, and the colour fit is worth 3.8 dB on REAL reprojected pixels: the clips differ photometrically (or the
  reprojection is misregistered); not separated yet.
- **Literature, checked against primary sources** (`runs/investigate/4-alternatives/out/lit_verified.md`: 27 claims confirmed, 2 wrong, 4 not
  found): DN-Splatter (Apache-2.0; depth + optional normals) +0.56 dB on a different trajectory (MuSHRoom, Table 3, arXiv 2403.17822); Nerfbusters
  visibility loss (MIT; a NeRF fork) 17.00 -> 17.81 dB on a second video (arXiv 2304.10532); 3DGS-MCMC +0.18 dB on an azimuth sector (arXiv
  2607.01556); 2DGS and PGSR are WORSE than 3DGS on extrapolation (EUVS, arXiv 2412.05256: -0.07 / -0.70 / -3.63 and -0.05 / -1.15 / -0.82 dB).
  Reference code of 2DGS, PGSR, Mip-Splatting, 3DGS-MCMC is non-commercial. No faithful method is published with more than about 1 dB off-trajectory.
- **Depth inputs v2, independent check** (`.pq/pq-20261113-rvv/steps/depthv2_check.md`): no defect. Names equal the train lists, 0 test names;
  filtered solve min 2 train observers (35,644 / 35,760 points); 6 of 6 hashes per fold match; reliable maps 339 (leave2) and 343 (leave4), the
  few without one are not next to the left-out clip; against the joint maps median 0.9-1.1 %; scale error at own points 3.5 %.

## X6 — exposure differences between clips (written 21:32, before the arm exists)
- Why: the colour fit is worth 3.8 dB on real reprojected pixels of the left-out clip (above), so part of the raw off-path error may be the
  phone's exposure / white balance moving between clips, which a per-photo exposure term absorbs during training.
- Arm on L4, seed 0: `cur_exposure` = the recipe + `--exposure` (existing switch, no new code).
- Prediction (minus `cur`, off-path): raw variant 0.0 to +1.0 dB; colour-fitted primary -0.2 to +0.5 dB; on-path within +-0.3 dB.
  Refuted as a lever if the colour-fitted primary gain is < 0.5 dB (the colour fit of the protocol already removes a global difference).
- Result: (pending)

## X7 — do the clips disagree about colour? (CPU only; written 21:55, before the data exists)
- Why: real pixels warped through near-true depth reach only about 22 dB on the left-out clip after a colour fit (Wave 2a), far under the 34 dB of
  filmed positions. If the same surface point has different pixel values in different clips (auto exposure, white balance, the phone's local tone
  mapping), no faithful method can predict the left-out clip better than that, and the model is pushed to hide the difference in view-dependent colour.
- Measure (`runs/investigate/6-photometry/`): colours sampled at the 2-D observations of the joint solve's points; pairs of observations of one
  point; RMS difference as a PSNR-equivalent; same clip against different clips at EQUAL angle between the two rays; again after a per-photo gain fit.
- Prediction: same clip, under 2 deg: 30 to 34 dB (floor of the sampling). Different clips at 5 to 15 deg: 20 to 25 dB raw, 24 to 28 dB after the
  per-photo gain; same clip at 5 to 15 deg: 26 to 30 dB. Excess of different-clip over same-clip at equal angle, after gain: 1 to 3 dB.
  P(excess >= 2 dB) about 45 %.
- Decision it changes: excess >= 2 dB after gain -> colour drift between clips is a material cause: the exposure arm (X6) is judged with priority,
  capture guidance gains "lock exposure and white balance", and the off-path ceiling is quoted with this bound. Excess < 1 dB -> cleared as a cause.
- Result (22:00 by the machine's clock; sonnet agent, CPU; `runs/investigate/6-photometry/REPORT.md`, `out/tables.txt`, `out/gain_vs_frame.png` looked at by the agent):
  known answers pass (planted gain (1.15, 1.00, 0.90) recovered as (1.141, 0.995, 0.899); shuffled clip labels within 0.3 dB; self pair 60 dB).
  1.26 M pairs from 58,202 points; different-clip pairs are almost all clips 3-4 and 2-3 (no 2-4 cell reached the floor).
  Excess of same-clip over different-clip at equal angle, 5-10 / 10-20 deg: RAW 3.25 / 3.46 dB (same clip 24.6 / 23.6 dB, different 21.4 / 20.2);
  after per-photo gain 1.86 / 1.19 dB (flat patches 1.46 / 0.07); after gain + offset 2.1 / 2.7 (not anchored; unstable across variants).
  By the rule fixed above: NEITHER cleared (< 1 dB) NOR material (>= 2 dB) after gain: indicative only. Prediction check: raw levels predicted
  20-25 dB different-clip (got 21.4 / 20.2: inside), same clip 26-30 (got 24.6 / 23.6: LOWER than predicted), excess after gain 1-3 dB (inside).
  Not predicted and larger than expected: the per-photo gain swings 0.60 to 1.22 inside clip 4 (2x), 0.75-1.2 in clip 3, 0.9-1.28 in clip 2;
  clip medians differ 1.31x (clips 2 vs 4); B/G differs up to 13 %, R/G within 0.5 %; gains are smooth in time (lag-1 autocorrelation 0.997-0.999):
  auto exposure following the scene (the fit also absorbs real shading change). Same clip, under 2 deg, raw, by frame gap: 34.3 dB (0-1 frames),
  32.7 (2-4), 30.5 (5-14), 28.0 (15-39), 23.1 (40-99); gain does not help inside 15 frames and recovers 1-4 dB beyond 40.
  Reading (mine): the recipe has no exposure handling, so a 2x exposure swing inside a clip must be explained by the model itself (view-dependent
  colour or veils), which is the kind of thing that breaks from unfilmed directions; raw scores against a clip whose exposure swings 2x are partly
  an exposure number, so the colour-fitted variant is the one to read. This raises the stake of the exposure arm (X6); it does not prove it.
  Limits: tracked points sit on textured corners; 5x5 patch, no sub-pixel sampling; in-sample gain fit; no local tone-mapping test; one room.

## X8 — four render-time tricks on models that already exist (no training; written 21:55, before the data exists)
- V1 path tube ("the phone moved through here, so this space is empty"): drop pieces within r of the training camera path.
  V2 near-half carve: drop pieces lying in the near half of at least m training rays (the training photos' own depth maps, margin 50 %).
  V3 flat colour only (no view-dependent colour). V4 view-direction clamp: outside the cone of directions a piece was filmed from, keep the colour
  it had at the cone's edge instead of letting the colour polynomial extrapolate.
- Predictions (off-path, whole picture, raw PSNR, minus the unmodified render of the same model; current recipe): V1 at r = 2 % of scene depth:
  L4 -0.1 to +0.3 dB, L2 0.0 to +1.0 (a step back looks through the path); V2 (m = 3): L4 0.0 to +0.5, L2 0.0 to +1.0; V3: L4 -1.0 to +0.3;
  V4: L4 -0.1 to +0.5, L2 -0.1 to +0.8. On-path change of V1 / V2 / V4 within 0.1 dB. P(any variant >= +0.5 dB off-path on L4 with on-path loss
  <= 0.1 dB) about 30 %. Lane 2's earlier pointer (stray matter sits at the training views' surface depth) predicts V1 and V2 near 0.
- Nulls: an equal number of random pieces of similar opacity dropped; a tube of the same radius around a copy of the path shifted into the room.
- Decision it changes: a variant >= +0.5 dB off-path on L4, same sign on L2, on-path loss <= 0.1 dB -> scored officially as a file arm and ranked
  with realisation factor 1.0 (the deployable form itself was measured). All under 0.3 dB -> "render-time clean-up does not help on this room".
- Result (22:24 by the machine's clock; opus agent; `runs/investigate/7-tricks/REPORT.md`, `out/table.txt`; whole-picture pointers, seed 0):
  known answers hold (unmodified render = stored mean for all four models to 1e-6: cur L4 24.7098, cur L2 19.9342, stock L4 24.9489, stock L2
  19.3219; clamp disabled = unmodified exactly). Paired raw change on `cur`, leave4 off / on | leave2 off / on, dB:
  V1 path tube, r = 0.5 to 8 %: 0.00 / 0.00 | 0.00 / 0.00 (0 to 189 pieces dropped: the model holds almost nothing near the camera path).
  V2 near-half carve, m = 1 / 3 / 10: -0.28 / -0.18 / -0.14 off (SE 0.09 to 0.19), -3.1 / -2.5 / -2.2 on | 0.00 off, -3.9 / -3.4 / -3.0 on.
  V3 flat colour: -0.47 +- 0.19 / -7.8 | -0.03 / -8.8. V4 clamp: -0.22 +- 0.12 / -1.2 | +0.01 / -2.3. V4b clamp + 10 deg: +0.05 +- 0.11 / -0.84
  | +0.03 / -1.6. Best on stock: V4b +0.11 +- 0.08 off. Nulls: random opacity-matched drops about 0.00 off, -0.2 to -0.65 on.
  **Verdict by the bar fixed above: no render-time trick helps on this room (none reaches +0.3 dB off-path); no combination was run.**
  Prediction check: V1 and V3 inside their ranges; V2 on L4 (-0.18) and V4 on L4 (-0.22) BELOW their ranges; my on-path prediction ("within
  0.1 dB") was wrong for V2 / V3 / V4 (the maps delete real surface; pieces are seen from outside their filmed cone on-path too).
  Side fact: on the mixed 398 views stock L4 (24.95) is above the current recipe (24.71).
  Picture LOOKED AT by me (`out/sheet_cur_leave4_V4b.jpg`; frames 1249 / 1299 / 1349; real, unmodified, V4b, difference x4): the left-out clip's
  views are NOT a haze over the whole room. The kitchen half (cabinets, stove, island, pendant lamp, counter, floor) is sharp and readable from
  the new viewpoint. The clock wall, the windows beside it and the dining table are a white-lavender smear with purple streaks and a black blob
  where cabinet meets wall; the wall clock survives as faint marks. Unmodified and clamped look the same. Reading (mine, from three views): the
  loss sits in the part of the room the two training clips saw poorly (far or grazing), not everywhere: a coverage map, and what a faithful
  viewer should mark as weakly filmed. The agent also looked at the leave2 sheet: uniform white fog, no sofa or TV in either column.

## X9 — do the per-photo depth maps contradict each other, and does a consistent target help? (written 21:58 by the machine's clock, before the data exists)
- Why: each training photo's depth map is fitted to the camera solve with two numbers per photo (scale error about 3.5 %). On surfaces with few
  tracked points (walls, ceiling) two photos can put the same wall at two depths; the depth term then asks the model for both, and a thick,
  layered wall is a way to satisfy both that looks right only from the filmed side. The oracle arm (X5) uses a target rendered from ONE model, so
  it is consistent by construction; a consistent target built from the fold's own photos is its deployable form.
- Measure (`runs/investigate/8-consistent-depth/`): photo A's map reprojected into photo B standing elsewhere (parallax >= 5 deg), relative
  disagreement where both see the same surface, split by flat / textured pixels. Known answer: the oracle maps (one model) must give under 0.5 %.
- Build: `depth_fuse` on the training photos only -> cloud of points where photos from different places agree -> each photo's map gets a smooth
  correction towards the cloud (dense anchors instead of sparse points) -> `aligned_fused.npz` -> arm `cur_fused` = the recipe with that file.
- Predictions: disagreement of the present maps (median, flat pixels) 2 to 4 %; after correction under 1.5 %; error at held-back tracked points
  4.1 % -> 2.5 to 3.5 %; `cur_fused` minus `cur` off-path primary on L4: +0.2 to +1.0 dB, P(>= +0.5 dB) about 35 %, bounded above by the oracle
  arm's gain. Dead if the corrected maps are not better at held-back points than the present ones.
- Result (22:57 by the machine's clock; opus agent, CPU only; `runs/investigate/8-consistent-depth/REPORT.md`; pictures looked at by the agent):
  **DEAD by the clause fixed above.** The briefed known answer failed and was replaced: one splat model's own maps disagree by 1.00 % (expected
  depth changes with the viewpoint), analytic box-and-sphere maps give 0.02 %, so the instrument is right and 1 % is the floor of splat depth.
  Disagreement between photos, median: present maps 3.14 % (same clip 2.33 %, different clips 4.83 %; flat 3.25 %, textured 3.04 %), local
  correction 2.68 %, oracle 1.00 %: the maps DO contradict each other, per photo and at low frequency, twice as much across clips (prediction
  2 to 4 %: inside). The fused cloud (7.7 M points, median 42 agreeing photos, covers 85 % of a photo) makes the corrected maps agree (0.99 to
  1.09 %) but NOT more right: error at held-back tracked points 4.08 % before, 4.29 to 4.67 % after; against the oracle 2.84 % -> 2.69 to 2.82 %.
  Why: seen from each photo the cloud sits 2.4 % in front of the tracked points; agreement on a cloud that sits in front does not buy
  correctness, and the remaining error is finer than a smooth field can carry. No `cur_fused` training was run.
  Related pointer: the `cur_local` arm (maps with the smooth per-photo fit on tracked points; held-back error 3.18 %) trained to 24.73 dB on
  the mixed 398 views against 24.71 dB for `cur`: no gain. So no deployable depth improvement worked tonight; the oracle bound (+1.31 dB
  colour-fitted off-path, pointer) has no deployable form yet. Next hypothesis: depth from real multi-view stereo on the training photos.

## Wave 2b results (22:05 by the machine's clock; three sonnet agents on the CLEAN fold models `cur` / `stock` / `cur_reset`, seed 0; lane scorers, so pointers)
Files: `runs/investigate/{3-geometry,2-splats,4-alternatives}/WAVE2B.md` and the JSON they name. Pictures looked at: none (agents said so).
- **Oracle waterfall** (observed pixels, `cur`; known answer: the 398-view list reproduces the stored 24.7098 / 19.9342 dB to 2e-6; nulls <= 0.18 dB):
  leave4 off-path (n = 50 of 200): raw 18.30 dB; camera nudge +0.03; carve with the view's own oracle depth +0.05; carve all cameras + oracle
  +0.02; carve training cameras + oracle -0.01; carve training cameras + prior (the deployable form) **-0.86**; flat colour (SH 0) **-0.63**;
  all-photo ceiling **+13.2**. Gap views (n = 28) raw 30.12, ceiling +1.34; on-path (n = 22) raw 34.70.
  leave2 off-path (n = 50): raw 10.31; nudge **+2.79**; carve own-view oracle +0.24; carve all cameras + oracle **+2.74**; carve training cameras
  0.00 / -0.08; SH 0 -0.34; ceiling +18.7.
  Reading: on leave4 deleting matter gains nothing even with perfect knowledge of the surface for that very view: what is behind the veil is not a
  correct surface either. On leave2 the matter that hurts lies where only the left-out cameras could carve it. Flat colour is worse, so
  view-dependent colour is not the villain by itself.
- **Depth prior 2x2** (`cur`, training cameras, clean maps): P(map wrong with the same sign | model wrong) = 0.767 (leave4, n = 225,191 points,
  171 photos) / 0.752 (leave2); slope 0.476 / 0.493: the model follows about half of the map's error. (Held-out cells used the old joint maps:
  a deviation, not read.)
- **Error budget by pixel class** (leave4, all 200 off / 112 gap / 86 on views; reference = all-photo depth; one seed):
  `cur` on -> off: FOG .023 -> .281 · VEILED .133 -> .206 · SEE_THROUGH .204 -> .200 · SURFACE_OK .640 -> .301. Off-path squared-error share:
  FOG .294, SEE_THROUGH .256, VEILED .164, HOLE .085 (so about .20 on SURFACE_OK and floaters, with .30 of the pixels).
  `stock`: on-path FOG .293 (the recipe's thickness term removes on-path fog: .293 -> .023), off-path FOG .354; off-path whole-picture PSNR
  17.38 (`stock`) -> 17.56 (`cur`) -> 17.83 (`cur_reset`): **the recipe is worth +0.18 dB off-path over stock on the clean fold, the reset
  +0.27 dB on top** (one seed, no interval, lane scorer). Reset: FOG + FLOATER + VEILED share .488 -> .467; HOLE error .085 -> .058.
  Reading: class shares move far more than PSNR. Even SURFACE_OK pixels (depth within 5 %) carry error at about 19 dB raw off-path.
- **Real-pixel ceiling on the clean models** (25 off-path and 11 on-path views per fold; same claimed pixels; machinery check: self-reprojection
  60 dB): on-path, training photos warped through oracle depth give 36.4 dB and the colour fit adds +0.04 dB; off-path leave4: model 17.72 raw /
  20.06 colour-fitted; real pixels through the MODEL's depth 17.50 / 20.73 (share 0.84); through ORACLE depth 18.28 / **22.11** (share 0.92):
  +2.05 dB colour-fitted over the model. Off-path the colour fit adds +3.8 dB (leave4) / +3.25 dB (leave2) to REAL pixels. leave2: +7.70 raw /
  +4.83 colour at a share of only 0.18.
  Reading: with near-true depth and real pixels the left-out clip is reached at only about 22 dB after a global colour fit, against 36 dB
  on-path. Geometry at the oracle's level buys about 2 dB over the model; the rest of the way to 36 is not geometry.
- **What this cuts and keeps (rule of PLAN Phase 4):** deployable carving and flat colour are CUT (negative). Clean-up of stray matter is cut as
  a lever on leave4 (bound +0.05 dB). Kept: depth accuracy (bound about +2 dB by real pixels; the oracle-depth training arm X5 is the direct
  bound), the reset (+0.27 dB pointer), exposure (X6), and the question why real pixels through near-true depth stop at 22 dB (X10).

## X10 — is the 22 dB real-pixel ceiling an exposure patchwork? (written 22:08 by the machine's clock, before the data exists)
- Why: the off-path real-pixel picture is assembled from many training photos of other clips, whose per-photo gains differ by up to 2x (X7); one
  global colour fit per test picture cannot undo a patchwork. On-path the sources are neighbouring frames and the fit is worth +0.04 dB.
- Experiment (`runs/investigate/9-expnorm/`): the same real-pixel job with every SOURCE photo divided by its own gain (gains fitted on the
  fold's training photos only: deployable), oracle depth, leave4 and leave2, off-path and on-path; known answer: without gains it reproduces
  22.11 / 18.28 dB (leave4 colour-fitted / raw) and 36.38 dB on-path.
- Prediction: leave4 off-path colour-fitted 22.1 -> 23.5 to 26 dB; P(gain >= +2 dB) about 45 %; on-path unchanged within 0.3 dB.
- Decision it changes: gain >= +2 dB -> brightness drift between clips is the largest single limit that software can remove; an
  exposure-normalised training set becomes a candidate next to the learned exposure arm (X6), and "lock exposure" goes into capture guidance.
  Gain < +1 dB -> the patchwork is not the limit; the remaining suspects are local tone mapping, reflectance and residual misregistration.
- Result (22:44 by the machine's clock; sonnet agent; `runs/investigate/9-expnorm/REPORT.md`, `out/table.txt`): **prediction REFUTED.**
  Known answers reproduced exactly (no gains: leave4 off 18.28 raw / 22.11 colour-fitted, on 36.38; leave2 off 20.30 / 23.55). Training-only
  gains correlate 0.940 (leave4) / 0.953 (leave2) with the all-photo fit (0.940 is just under the 0.95 expected).
  Colour-fitted, same claimed pixels, without -> with source gains: leave4 off-path 22.11 -> 21.92 (-0.19, SD 0.30, n = 25, 24 % of views
  better); leave4 on-path 36.42 -> 36.35; leave2 off-path 23.55 -> 23.35 (-0.20); through the MODEL's depth 20.73 -> 20.63.
  By the bar fixed above (under +1 dB): **the exposure patchwork is NOT what holds real pixels at 22 dB.** Picture looked at by the agent
  (`out/pictures_off_5_12_20.jpg`): the visible defects are ghosting, doubled edges and a few diagonal seams, the same with and without gains:
  depth and registration error, not brightness blocks. So the "22 dB ceiling" is the limit of the oracle's own depth (the expected depth of a
  splat model is not one surface: its maps disagree with each other by 1.0 %, lane 8), not a limit of what the photos contain.
  Consequence for the ranking: brightness drift is real (X7) but is not the main limit; what limits off-path reuse of real pixels is
  geometry finer than the all-photo model's depth. Caveats: 25 views per fold; one arm was a lean re-run after a timeout.

## X11 — can the training photos alone predict WHERE the left-out clip fails? (written 22:24 by the machine's clock, before the data exists)
- Why: the looked-at sheet (X8) shows the loss sitting in the part of the room the training clips saw poorly, while the well-filmed kitchen
  holds from the new viewpoint. If evidence computed from the training photos and the fold model alone predicts the bad pixels of held-out
  views, the viewer can mark them honestly ("weakly filmed") and the same map says where to film next (PLAN Phase 4, point 7: the retrospective
  check of guidance).
- Experiment (`runs/investigate/10-support/`): per pixel of off-path views (leave4, leave2; `cur`), predictors from training data only: how many
  training cameras see the surface point, the widest angle between their rays, the angle from the test ray to the nearest training ray, the
  distance ratio (nearest training camera / test camera), the model's own ray thickness and coverage, the per-piece support count the viewer's
  evidence overlay uses. Target: the pixel's colour-fitted error against the real photo (bad = above the 95th percentile of on-path views).
  One score fitted on one fold and tested on the other. Nulls: shuffled predictors give AUC 0.5.
- Prediction: best single predictor AUC 0.65 to 0.80; cross-fold combined AUC 0.70 to 0.85, P(>= 0.75) about 50 %; hiding the 30 % least
  supported pixels raises the PSNR of the rest by +1.5 to +4 dB.
- Decision it changes: cross-fold AUC >= 0.75 and >= +2 dB at 30 % hidden -> the map is reported as the validated limits signal and drives the
  next-capture guidance; AUC < 0.65 -> the evidence signals do not predict failure and uncertainty needs another basis.
- Result (22:55 by the machine's clock; opus agent; `runs/investigate/10-support/REPORT.md`, `out/stats.txt`, `out/sheet_leave4.jpg` looked at
  by the agent): **by the bar fixed above: DOES NOT PREDICT. Prediction missed low.** Known answers hold (renders equal lane 7 to 0.00 dB;
  shuffled null AUC 0.501 / 0.500). 63.4 % (leave4) / 82.7 % (leave2) of off-path pixels are "bad" by the on-path standard.
  Single predictors, off-path AUC leave4 | leave2: widest ray angle 0.633 | 0.553; novelty 0.629 | 0.552; distance ratio 0.622 | 0.608; ray
  thickness 0.552 | 0.594; support count 0.544 | 0.592; the viewer's not-filmed signal 0.520 | 0.600. Combined, cross-fold: 0.636 [0.617, 0.649]
  and 0.620 [0.568, 0.666]; weights unstable across folds. Hiding the 30 % least supported pixels: +1.92 dB over random on leave4 (bar +2;
  the oracle that hides the truly worst gets +8.25), +0.32 to +0.70 on leave2.
  Post-hoc (cannot change the verdict): inside one view the ranking is near chance (median AUC 0.54 to 0.56); the gain comes from telling bad
  VIEWS from better ones (Spearman -0.878 on leave4). The picture: the hidden 30 % lands on the dining table and window wall but misses the
  clock wall and the dark cabinet smear.
  Consequence: the evidence signals this project has (the viewer's overlay included) do not mark failing pixels well enough to be called a
  validated limits display; they rank whole views. No film-next list was made (gated out). My reading of the X8 sheet ("the kitchen holds")
  is true only relative to the smear: by the on-path standard 63 % of leave4 off-path pixels are bad.

## Arms by view type on leave4: first split (22:25 by the machine's clock; lane-7 scorer; WHOLE PICTURE, seed 0: pointers until the evaluator scores them)
Source: `runs/investigate/7-tricks/out/arms_leave4.txt` and REPORT.md "Arms by view type". Known answer per model: its 398-view mean equals the
stored test_psnr_mean to 1e-6. SE = SD of paired differences / sqrt(n / 36). Mean PSNR raw / colour-fitted, dB; n = 200 off, 112 gap, 86 on.
| arm | off-path | change vs cur (raw; colour-fitted) | gap, raw change | on-path, raw change |
|---|---|---|---|---|
| cur (current recipe) | 17.56 / 19.69 | reference | 30.01 / 30.92 | 34.43 / 34.76 |
| stock | 17.38 / 20.13 | -0.19 +- 0.31 (32 % of views better); +0.44 | +0.48 +- 0.49 | +0.91 +- 0.38 (100 %) |
| cur_reset | 17.83 / 20.28 | +0.27 +- 0.19 (81 %); +0.59 +- 0.22 (89 %) | -0.13 +- 0.11 | -0.03 +- 0.07 |
| cur_oracle (bound) | 18.18 / 21.00 | +0.62 +- 0.24 (94 %); +1.31 +- 0.39 (98 %) | -0.07 +- 0.18 | -0.16 +- 0.12 |
- **X1 (reset), pointer:** off-path +0.27 raw / +0.59 colour-fitted, on-path even. Predicted +0.2 to +0.6 (best guess +0.4): inside. Piece count 78 %
  of the no-reset count (predicted 60 to 80 %). Not yet judged: needs the official metric, seeds and the second fold.
- **X5 (oracle depth bound), pointer:** off-path +0.62 raw / +1.31 colour-fitted. Predicted +1.0 to +3.0 (best guess +1.5): the colour-fitted
  figure is inside, the raw one below. By the rule fixed in X5 (refuted under +1.0 dB) depth stays a lever on the colour-fitted reading and is
  small on the raw reading; the official primary decides. The deployable depth forms can at most reach this.
- **X4 (stock vs current recipe), pointer: prediction REFUTED.** Predicted current minus stock off-path +1.0 to +2.5 dB and on-path within 0.3 dB.
  Got: off-path +0.19 raw and -0.44 colour-fitted; gap -0.48; on-path **-0.91** (stock better in 100 % of on-path views). On the clean fold at
  benchmark size the current recipe (thickness + needle limit + depth guidance) is not better than stock off the path and is worse on it.
  Follow-up queued: `stock_reset` (stock + working reset) on leave4.
- Queue reordered at 22:25: cur_local, cur_exposure, cur s1, cur s2, cur_reset L2, stock_reset L4, cur L3, cur_const, cur_leaky, cur_depthv1.

## X12 — candidate #0: a working opacity reset, judged by someone else (criteria fixed 22:55 in `steps/JUDGE_BRIEF.md`, before any training of record; this entry written 23:41)
- **Hypothesis** (= X1): gsplat 1.5.3 never fires its periodic opacity reset, which leaves matter the training views do not need and views away
  from the path see. With a reset that fires (steps 3000 / 6000 / 9000 / 12000, opacity to 0.01) the off-path primary metric on fold leave4
  rises by at least 0.5 dB without costing more than 0.5 dB on the path.
- **Why it might beat the baseline:** the pilot (lane scorer, whole picture, one seed; a pointer, not evidence) gave off-path +0.27 dB raw /
  +0.59 dB colour-fitted, on-path -0.03 dB, with 624k pieces against 797k.
- **Success criterion** (fixed, `steps/JUDGE_BRIEF.md` sha 906501ec, 22:55): BETTER needs all of: paired interval above 0 on leave4 (seed mean
  per view) · gain >= 0.5 dB · gain > 2 x measured seed noise · same sign on leave2 and leave3 · on-path not more than 0.5 dB worse on any fold ·
  masked LPIPS not against. Merge when BETTER, or when RVV is LARGER and the primary verdict is neither WORSE nor MIXED.
- **Kill criterion:** any other outcome: the branch `rvv-imp-reset` stays unmerged and is named under failures.
- **How the primary label is computed:** `steps/VERDICT_RULE.md` (sha 8883f37f, 23:39, before any score of record). Said in advance there:
  leave4's off-path views are 5 time blocks, under the 8 independent units `bootstrap.verdict` asks for, so the best printable primary label
  on this room is "underpowered: candidate ahead" and a merge can only come through "RVV LARGER".
- **Cost estimate:** 5 trainings x about 10 min + cur L3 10 min + scoring about 100 min of GPU queue time.
- **Arms:** `cur` (commit 2063dc2) against `cand_reset` (commit d9ca802 = E + the switch; same command line + `--opa-reset`); leave4 seeds 0, 1, 2;
  leave2 seed 0; leave3 seed 0 (confirmation fold, trained once). Submitted 23:33-23:36 (`bin/submit_cand0.sh`).
- **Result (official numbers 02:27; independent judge returned 03:02): NOT MERGED.** Binding label `VERDICT: underpowered: no difference (one room:
  descriptive)`, `INTEGRATION: primary = NOT BETTER`; `RVV NOT LARGER`. leave4 off-path primary PSNR (colour-fitted, seed mean, 200 views, 6 time
  blocks): +0.2912 dB [+0.133, +0.465]; raw +0.039; per seed +0.253 / +0.130 / +0.490 (judge). Seed noise sigma 0.2551 dB (2 sigma 0.5102; cand sd
  0.2209, cur sd 0.2852): the gain is under 0.5 dB and inside the noise. Confirmation folds, seed 0: leave2 -0.102 [-0.707, +0.519], leave3 +0.064
  [-0.343, +0.352]. On-path -0.034 / -0.038 / +0.020 dB (leave4 / leave2 / leave3). LPIPS -0.0026. RVV difference +0.0007552 units^3 [+0, +0.004551];
  failed: paired_ci_excludes_0, gain_over_2x_seed_noise, same_sign_all_tiers, frontier_sheet_agrees (the judge's own "no" after looking). Headline
  RVV: stock 0.03263, cur 0.05182, cand_reset 0.05258 units^3 (`runs/rvv/rec2/rvv.md` prints "validated"; its out-of-sample part predicts 0 off-path
  views reliable, precision n/a).
- **Prediction check:** at least +0.5 dB off-path: MISSED (+0.29 colour-fitted, +0.04 raw). On-path cost within 0.5 dB: held. The rule text said
  leave4 has 5 time blocks; the evaluator's blocks are 6 (still under 8, so "underpowered" as announced).
- **Judge (independent, Opus; `steps/JUDGE.report.md` P2.1-P2.8):** its driver run equals `primary_verdict.json` on all 497 flattened keys; its own
  code reproduces the gains from `scores.json`; its re-score of leave4 is bit-identical (4378 rows, 207,340 score entries, largest difference 0.0);
  its own render + masked PSNR reproduces `psnr_raw` within 3e-6 dB on the 5 preset views; the swap flips every sign; A/A prints "no difference";
  tripwires pass for all 13 arms (344 photos, 0 test views). Not verified by it: re-scores of leave2 / leave3, the block bootstrap and the RVV
  geometry code (not reimplemented), the reset firing (checked in phase 1 only).
- **Falsification attempt that found something (judge):** two seeds of the SAME recipe (cur s1 against s2) differ by +0.435 dB [+0.196, +0.626] on
  the same statistic: more than the candidate's gain, with an interval that excludes 0. The block interval does not carry seed noise; only the
  2-sigma seed check stopped a false positive. Any future verdict from this driver without three seeds per arm is not to be trusted.
- **Pictures (three sheets under `runs/rvv/judge/sheets/`, looked at by the judge and, at 03:11, by the orchestrator; both read them the same way):**
  the four largest gains are one stretch (frames 01293-01301) where the baseline's black hole over the upper-right cabinets shrinks to a dark grey
  smudge, still wrong; the losses show a slightly larger dark smear over the stove cabinets (01495, 01497); the dining corner (01437, 01439 and the
  fixed 01249, 01349) is white-lavender fog with purple streaks in both builds, the clock wall unrecognisable. No type of artefact goes away.
  Pictures and numbers agree with "no difference".
- **Cost side (judge):** the candidate trains 8-15 % faster, 238-424 MiB less peak VRAM (leave2: 92), 19-24 % fewer pieces.
- **Decision:** branch `rvv-imp-reset` (d9ca802) stays unmerged and is listed under failures. What it is good for, on this evidence: a smaller
  model at the same fidelity, not a fidelity gain.
- **00:24 incident (no score affected).** The four official scoring jobs queued at 23:36 were REFUSED by the pinned-job wrapper (exit 64, 0 s:
  "modified tracked files in .pq/wt/pin-eval"). Cause: the orchestrator's shell had moved into the pin-eval worktree at 23:30, and the
  card-trim Stop hook (cwd from the session) trimmed that worktree's tracked `CLAUDE.md` / `CLAUDE.archive.md` at 23:44. Nothing was scored from
  a dirty tree. Fix at 00:27: a second pinned worktree `.pq/wt/pin-eval-b` at the same commit E (never entered by a session shell); the four
  jobs resubmitted with job folders `runs/rvv/jobs/score_*_r2`. The clean-tree check did what it is for.
- **00:41 second scoring incident (no score read).** The judge, in its phase 1, found that the queue caps a HIGH-priority job at 900 s
  (`tools/gpuq.py` HIGH_TIMEOUT_S; verified: the scoring jobs' records said timeout_s 900). The running leave4 scoring job would be killed in its
  score stage. Pending high jobs cancelled; scoring resubmitted at NORMAL priority into NEW roots `runs/rvv/rec2` (of record) and `runs/rvv/diag2`;
  the partial `runs/rvv/rec` is abandoned and never read. The judge's own re-score job was resubmitted by the orchestrator with the judge's
  exact command (normal priority, job folder `judge_leave4_r2`); the judge verifies the queue record. Controls requeued behind the scoring.

## X13 — MCMC strategy at equal piece count (written 01:16, before either arm exists)
- **Hypothesis:** the default grow-and-prune strategy leaves stray matter where few views constrain it; the MCMC strategy (relocation + noise, a fixed
  budget) spreads the same 800k pieces more evenly and helps away from the path. Earlier pointer: +1.5 dB off-path on the public scene garden, one seed.
- **Arms (fold leave4, seed 0, commit 2063dc2):** `cur_mcmc` = current recipe + `--mcmc --cap 800000`; `stock_mcmc` = plain trainer + `--mcmc --cap 800000`.
- **Prediction:** each arm at least +0.5 dB on the off-path primary quantity against its own base (`cur`, `stock`), on-path not more than 0.5 dB worse.
- **Decision rule:** a hit on both conditions makes MCMC the next candidate (three seeds + the two other folds + an independent judge, as for
  candidate #0); a miss cuts it. One seed, one fold: a pointer either way. Cost: 2 trainings of about 10-15 min + one scoring job.

## X14 — real stereo depth as the depth target (written 01:16, before the stereo run exists)
- **Hypothesis:** the depth maps the trainer follows come from a single-photo network and are about 4 % off; depth from multi-view stereo on the
  SAME 344 training photos is more accurate where it exists, and would deliver part of the oracle-depth bound (X5: +0.62 dB raw / +1.31 dB
  colour-fitted off-path, lane scorer).
- **Adequacy test first (no training):** at the training cameras, against the all-photo build's depth: stereo is ADEQUATE when it covers at least
  40 % of pixels and its median relative error is at most 2 %. Under 25 % coverage, or an error not below the single-photo maps': DEAD, no training.
- **If adequate:** one arm `cur_mvs` (stereo where valid, the fold's maps elsewhere) on leave4 seed 0; prediction: at least half of the oracle bound.
- **Cost:** one patch-match job (low priority) + one training + one scoring job.
- **X14 preparation (01:22-01:35, builder + independent leak checker; no stereo number yet).** Workspace `runs/investigate/8-mvs/workspace`: exactly the
  344 training photos, 35,585 start points, 12 source photos per photo, all training photos; leak check: NO LEAK FOUND (6 of 6). Deviation from the
  brief, by the builder, with its reason: the 12 NEAREST frames are neighbouring video frames (median triangulation angle 0.79 deg; COLMAP drops a pixel
  without two sources at 3 deg or more), so the source lists prefer photos at 3 deg or more (median 4.52 deg). Known answer for the adequacy script:
  the single-photo maps are 2.95 % off (median, coverage 0.997) against the all-photo build's depth at the training cameras; that reference was itself
  trained with single-photo depth guidance, so it may lean their way. The DEAD bar for stereo is therefore "not below 2.95 %". Patch-match job
  `20261114-062330-4652db` queued at low priority. `cur_depthv1` cancelled at 01:42 to protect the GPU cap (low value).

## X15 — is the current recipe better than stock by the project's own rule? (written 03:02, before stock seeds 1 and 2 exist and before any paired cur-vs-stock number)
- **Question:** the official seed-0 table (root `runs/rvv/rec2`, 02:27) shows `cur` under `stock` on the path on every fold. The fixed rule
  (`steps/VERDICT_RULE.md`, sha 8883f37f, unchanged) needs equal seed sets on leave4 and `stock` has one seed (driver at 02:27: "no verdict
  (missing seed: seed sets differ on fold leave4 (candidate [0, 1, 2], base [0]))"). Plan item A6 (stock seeds 1, 2 on leave4) fills that.
- **Already seen (disclosed):** seed 0, observed pixels, counted views, colour-fitted / raw (`docs/research/BASELINE.md`): on-path leave2
  35.96 / 35.66 (stock) against 35.32 / 34.88 (cur); leave3 35.74 / 35.31 against 35.00 / 34.42; leave4 35.76 / 35.59 against 35.11 / 34.77.
  Off-path leave3 19.12 / 18.44 against 19.39 / 19.05; leave4 20.95 / 17.67 against 20.74 / 18.23. Headline RVV 0.03263 (stock) against
  0.05182 (cur) units^3. No primary-mask paired number of this pair has been read.
- **Hypothesis:** the recipe's regularisers (thin, needle, depth guidance) trade on-path fidelity for raw off-path fidelity; by the fixed rule
  that is not "better".
- **Prediction:** the binding label of `--cand cur --base stock` is not "better" and not "candidate ahead"; the on-path guard quantity (band0,
  colour-fitted) is worse than -0.5 dB on at least two folds; the off-path primary gain (colour-fitted) lies within +/- 0.5 dB; the raw
  off-path gain on leave4 is positive.
- **Decision rule:** the label as printed by the driver on the rule's own settings. If "worse" or "mixed (on-path guard)": the report's
  benchmark-leader line says the current recipe is not shown better than stock on this room and names the on-path cost. The showcase default is
  NOT changed tonight (one room; a default change is the owner's call).
- **Cost estimate:** 2 trainings of about 6.6 min + one leave4 scoring job of 6 arms (about 15 min).
- **Arms:** `stock` seeds 1, 2 on leave4 (commit 2063dc2, the seed-0 command line + the seed; `train_gsplat`, no switches); scored with `stock`
  seed 0 and `cur` seeds 0-2 in root `runs/rvv/base3` (leave4, pinned evaluator E); leave2 / leave3 read from `runs/rvv/rec2` through links.
- **Changed at 03:00 (cost, not method):** the pending scoring jobs `diag2` and `diag3` were cancelled and replaced by ONE leave4 job (root
  `runs/rvv/diag4`, the union of both arm lists, `--only refdepth,masks,score`): the fixed stages run once, and census / geometry are not
  needed without an RVV table. The arms and predictions of X5 - X13 are unchanged.
- **Result (04:12; binding run, the rule's own settings; `steps/X15.result.txt`, `runs/rvv/base3/cur_vs_stock_verdict.json`):**
  `VERDICT: underpowered: no difference (one room: descriptive)`, `INTEGRATION: primary = NOT BETTER`.
  - leave4 off-path primary (colour-fitted, mean of seeds 0-2 per arm): `cur` minus `stock` -0.017 dB [-0.201, +0.196], 200 views, 6 blocks;
    raw +0.470 dB. LPIPS -0.0004 (raw +0.021).
  - On-path guard (band0, colour-fitted): leave4 -0.633 dB [-0.846, -0.455]; leave2 -0.633 [-1.022, -0.276]; leave3 -0.736 [-1.182, -0.398]:
    the check `onpath_not_worse_than_0.5` is FALSE on every fold (raw: -0.804 / -0.781 / -0.886).
  - Confirmation folds, off-path (seed 0): leave2 +0.249 [-0.079, +0.579] (raw +1.551); leave3 +0.487 [-0.282, +1.253] (raw +0.650).
  - Gap views of leave4 (printed apart, never a label): -1.210 dB [-2.650, -0.693], 44 views, 4 blocks.
  - Seed noise: sigma 0.2217 dB (2 sigma 0.4435); `cur` SD 0.2852, `stock` SD 0.1303.
  - **Against the prediction:** all four parts held (label neither "better" nor "candidate ahead"; on-path worse than -0.5 dB on three folds of
    three; off-path within +/- 0.5 dB; raw off-path positive on leave4).
  - **Decision (by the rule written above):** the benchmark-leader line says: the current recipe (thin, needle, depth guidance) is NOT shown
    better than stock off the path on this room, and it costs 0.63 to 0.74 dB on the path, beyond the 0.5 dB guard. The printed label is
    "no difference", not "worse" or "mixed": the on-path check fails inside row 1. The raw variant favours the recipe off the path on all three
    folds (+0.47 / +1.55 / +0.65 dB) and the colour-fitted headline does not: the colour fit removes most of that difference. The showcase
    default is not changed tonight (one room; the owner's call). Cost: 2 trainings (319 s, 362 s) + one scoring job (score stage 662.6 s, 6 arms).

- **Added after the result above (04:25; exploratory, not part of the 03:02 decision rule):** the frozen "RVV larger" comparison for the same
  pair (`runs/rvv/base3`: geometry linked from rec2, table rebuilt, `rvv compare --cand cur --base stock --primary-verdict SAME
  --sheet-agrees no`): `RVV NOT LARGER`, paired difference +0.01919 units^3 [+0, +0.209]; failed: paired_ci_excludes_0,
  gain_over_2x_seed_noise, same_sign_all_tiers (tiers 0 / 3 / 6 dB: 0.0 / +0.0192 / +0.1865), frontier_sheet_agrees (no sheet was looked
  at). Raw variant: +0.005742 [-0.0238, +0.0547]. Files `runs/rvv/base3/rvv_compare_cur_vs_stock_{colour,raw}.txt`. So neither the primary
  metric nor the RVV rule separates the recipe from stock off the path; on the path stock is ahead.

## X16 — where the wall-clock goes, and a lossless scoring fast path (owner's request 02:58-03:06; measured before anything was changed)
- **Question (owner):** "what takes so long in between runs?"; "shrink/compress runtime greatly without quality loss"; "make the scoring faster and
  more efficient".
- **Measured (queue records since T0, read at 03:00):** GPU busy 5.64 h, idle between jobs 0.55 h (largest gap 15.0 min before 00:47 = the two
  scoring incidents). 24 trainings 3.11 h (median 8.4 min); 5 scoring jobs 1.59 h (median 21.1 min, longest 44.5); 72 small jobs 1.26 h. One
  leave4 scoring job (7 method arms + 4 do-nothing arms, 398 views): refdepth 6.8 s, masks 145 s, score 734 s, census 118 s, geometry 131 + 130 s.
  The same stages ran 2-4 x slower while agent lanes shared the CPU (masks 594 s, score 1293 s on leave3).
- **Found:** gsplat's JIT kernel build is recompiled in full (about 87 s) whenever consecutive processes spell the venv path differently (scoring
  jobs used the worktree's `.venv` link, trainings the main path): `.ninja_log` held four builds (00:33:18, 02:58:45, 03:00:16, 03:03:37) with two
  alternating command hashes; three trainings started 89-99 s late (stock leave4, stock leave2, cur_leaky). Fix without touching frozen code:
  scoring jobs get `env PY=<main python>` (`PYENV=1` in `bin/submit_cand0.sh`). No rebuild since 03:03:37: stock seeds 1, 2 started in 2 s and 1 s.
- **Done tonight, no score changed:** `diag2` + `diag3` scoring merged into one job without census / geometry; trainings ordered before scoring;
  refdepth + masks of leave4 copied from `rec2` into `diag4` and `base3` with their `.ok_` signatures (the frozen script printed "skip refdepth",
  "skip masks" at 03:43:38).
- **Fast path (branch `rvv-eval-fast` @ 14cdba9, Opus builder, NOT merged; independent review started 03:52):** `tools/rvv_baseline.sh --share DIR`
  (refdepth, masks, census, geometry reused across roots by signature), `holdout score --reuse-nulls DIR` and `--jobs N`; all default off; 4 files,
  +665 / -16 lines; 17 new tests, 246 eval tests pass (builder's count).
  Builder's GPU evidence (23 views of leave4; the small lane's memory limit cut the subset): plain run against fast run equal on every leaf
  (views.json 2346, scores.json 10289); masks 125 / 125 and refdepth 743 / 743 files byte-equal to rec2. Stage times on that subset: score 52.4 s
  (6 methods) -> 26.4 s (2 arms + reused do-nothing rows); census 42.0 s -> 0 s. Projection for a 3-arm job on a fold whose shared stages exist:
  about 1000 s -> about 200-215 s (about 5 x): PROJECTED, not measured.
  Profile (18 views x 6 methods, 28.3 s): masked LPIPS 14.4 s (61 % of the loop), one-off setup 4.6 s, colour fit 3.5 s, masked PSNR 1.65 s,
  masked SSIM 1.16 s, all renders about 1.1 s. Scoring time is LPIPS on masks, not rendering.
- **Correction to an earlier statement of the orchestrator:** "scoring is bit-reproducible" holds for the judge's re-score (largest difference 0.0
  on 207,340 entries) but not in general: both of the builder's runs differ from rec2 in LPIPS only, by at most 1.19e-7 (131 row leaves, 339 image
  leaves; identical between its two runs). Run-to-run LPIPS jitter of one or two float32 steps exists; reused do-nothing rows carry the bits of
  their source run.
- **Not verified (builder):** `--jobs` on the GPU; the geometry share on the GPU; the full fold (commands in the hand-back, `steps/FAST.handback.md`).
- **Rule deviation, declared by the builder:** two of its small-lane jobs were submitted while `rvv_score_diag4_leave4` was running, against its
  brief. Cost: some speed of that job; no score affected.
- **Decision rule:** merge only on a MERGE-READY verdict of the independent review (`steps/FAST.review.md`); the frozen evaluator of this run is
  not touched either way.

## Results of the leave4 diagnostics (root `runs/rvv/diag4`, frozen evaluator E, seed 0, scored 03:43-04:01; `steps/DIAG4.result.txt`)
Driver lines are non-binding (one seed: "no verdict (no seed noise)"). Primary mask, colour-fitted [95 % block interval], raw beside. For scale:
twice the seed noise is 0.51 dB.
- **X6 exposure (`cur_exposure` minus `cur`):** off-path +0.811 dB [+0.419, +1.206], raw -0.286; on-path -0.201 [-0.397, +0.028], raw -3.316;
  LPIPS -0.0117. Against the prediction (colour-fitted -0.2 to +0.5; raw 0.0 to +1.0; on-path within +-0.3): the colour-fitted gain EXCEEDED the
  range, the raw sign was wrong, on-path held on the colour-fitted variant only. Not refuted as a lever (>= 0.5 dB). The exposure term moves
  absolute brightness: raw on-path loses 3.3 dB.
- **X13 MCMC:** `cur_mcmc` minus `cur`: off-path -0.778 [-1.401, -0.055], raw -0.051; on-path +0.216 [+0.131, +0.292]. `stock_mcmc` minus `stock`:
  off-path -0.856 [-1.338, -0.301], raw +1.138; on-path -0.102. Prediction (each at least +0.5 dB): MISSED on the headline variant for both; by
  X13's rule MCMC is cut, and the trigger of `steps/JUDGE_BRIEF_C2.md` did not fire. Raw and colour-fitted disagree in sign for `stock_mcmc`.
- **Reset pilots:** `cur_reset` minus `cur` +0.383 [+0.195, +0.546] (the judged candidate gave +0.29 on three seeds); `stock_reset` minus `stock`
  +0.018 [-0.160, +0.176].
- **Constant depth weight (`cur_const` minus `cur`):** off-path +0.250 [+0.082, +0.476]; on-path -0.501 [-0.606, -0.405]: fails the on-path
  filter. Cut.
- **Oracle depth (X5; a bound, declared oracle; observed pixels, `bin/diag_table.py`):** minus `cur`: off-path +0.25 raw / +0.82 colour-fitted;
  on-path -0.10. Under the plan's 1 dB bar ("bounds every better-depth idea: < 1 dB cuts them"): the better-depth family is cut.
  **X14 decision:** the stereo job `mvs_pm_leave4` was cancelled unstarted at 04:03 (its best case is a share of +0.82 dB; its GPU time goes to
  candidate #2). The workspace `runs/investigate/8-mvs/` stays for a later session. The adequacy question is OPEN, not answered.
- **Leak control (`cur_leaky`, declared leaky = all-points start + joint depth maps):** minus `cur`: off-path -0.01 raw / +0.41 colour-fitted;
  on-path -0.01. The leak is worth about 0.4 dB colour-fitted on this fold: under the 0.5 dB bar that would have turned earlier room numbers
  into upper bounds.
- **`cur` minus `stock` (seed 0):** off-path -0.274 [-0.533, +0.030], raw +0.396; on-path -0.639 [-0.818, -0.479]. Binding answer: X15.
- **Same models scored twice** (`stock`, `cur` here against root rec2, built with the other interpreter path spelling): 398 views, 9 float
  columns, largest difference 0.0.
- **Cost of this job:** score stage 1025.4 s for 10 method arms + 4 do-nothing arms; refdepth and masks skipped (seeded); 17.6 min in all.

## X17 — candidate #2: per-photo exposure during training (`--exposure`), judged like candidate #0 (written 04:07, AFTER the pilot above, BEFORE any training of record)
- **Why this one (the plan's Phase-4 rule on the lines above):** the only mechanism measured in deployable form with an expected gain of at least
  max(0.5 dB, twice the seed noise 0.51): +0.81 dB, an existing switch (cost weight 1). Reset: judged, no difference. Constant depth: fails
  on-path. Better depth: cut by the oracle bound. MCMC: negative.
- **Hypothesis:** the phone's exposure and white balance move inside and between clips (X7); without an exposure term the model explains
  brightness changes with view-dependent colour and veils, which break from unfilmed directions. A per-photo exposure term absorbs them during
  training, and the off-path primary metric (colour-fitted) rises by at least 0.5 dB at an on-path cost under 0.5 dB.
- **Already seen (disclosed):** every line above, including the pilot's +0.81 dB on seed 0, which is one of the three seeds of record; the pilot
  is the best of six arms scored together (selection). Raw off-path -0.29 dB and raw on-path -3.32 dB: the headline variant is the colour-fitted
  one by `docs/PREREG.md` (not chosen here).
- **Prediction (written now):** leave4 seed-mean gain +0.4 to +0.8 dB (best guess +0.55); seeds 1 and 2 alone +0.2 to +0.8 (best guess +0.45);
  P(gain >= 0.5 dB and outside twice the seed noise) about 40 %; leave3 positive with P 65 %, leave2 positive with P 55 %; on-path colour-fitted
  -0.1 to -0.3 dB, raw -2 to -4 dB; P(RVV LARGER) about 25 %; P(pass) about 20 %.
- **Success / kill criteria:** `steps/JUDGE_BRIEF_C2E.md` (hash in `RUN.json` before the trainings): the frozen rule files unchanged; PASS =
  primary BETTER, or RVV LARGER with the primary neither WORSE nor MIXED; the seeds-1-2 gain must be above 0 or the reading is "not shown".
  Anything else: NOT SHOWN, under failures. A pass does not switch the showcase build tonight.
- **Arms:** `cur` against `cur_exposure` (both commit 2063dc2; the `cur` command line + `--exposure`); leave4 seeds 0 (the pilot model), 1, 2;
  leave2 seed 0; leave3 seed 0. Root of record `runs/rvv/rec4` (shared stages copied from rec2).
- **Cost estimate:** 4 trainings of about 9 min + 3 scoring jobs (score stage only, about 12 + 10 + 10 min) + the table (about 4 min, CPU).
- **Result (official, 05:19; `steps/REC4.result.txt`; files under `runs/rvv/rec4/`): NOT SHOWN.**
  `VERDICT: underpowered: no difference (one room: descriptive)`, `INTEGRATION: primary = NOT BETTER`, `RVV NOT LARGER`.
  - leave4 off-path primary (colour-fitted, seeds 0-2): +0.3261 dB [+0.109, +0.544], 200 views, 6 blocks; raw -0.382. sigma 0.2659 (2 sigma
    0.5319); SD 0.2451 (`cur_exposure`), 0.2852 (`cur`). Checks: lower bound above 0 yes; gain >= 0.5 NO; outside seed noise NO; on-path yes; LPIPS yes.
  - Per seed: seed 0 (the pilot) +0.8108 [+0.4191, +1.2064]; seed 1 -0.2035 [-0.5304, +0.2056]; seed 2 +0.3711 [+0.0904, +0.6685].
    Seeds 1 and 2 together (the guard): +0.0838 [-0.1955, +0.4106]; raw -0.4296 [-0.7562, -0.0494].
  - Confirmation, off-path (seed 0): leave2 -0.3860 [-0.754, -0.024] (raw +0.153); leave3 +0.4137 [-0.079, +0.918] (raw +0.498).
  - On-path guard: leave4 -0.3138 [-0.475, -0.101]; leave2 -0.3516 [-0.567, -0.072]; leave3 -0.1178 [-0.472, +0.297]; raw -3.279 / -6.489 / -6.083.
  - Gap views (apart, never a label): +0.6942 [-0.014, +3.139] / +0.8698 [+0.487, +1.792] / +1.0041 [+0.375, +2.454] (leave4 / 2 / 3);
    raw -0.747 / -0.074 / +0.709.
  - LPIPS: -0.0093 (leave4), +0.0045 (leave2), -0.0131 (leave3).
  - RVV (colour): -0.0002237 units^3 [-0.02459, +0.009697]; tiers 0.0 / -0.00022 / -0.00982; on-path pass 0.99612 against 0.9845; seed-noise
    floor 0.01963; failed paired_ci_excludes_0, gain_over_2x_seed_noise, same_sign_all_tiers, frontier_sheet_agrees. Raw: -0.02317
    [-0.09426, +0], on-path pass 0.43411 against 0.97674 (also fails onpath_drop_le_0.05). Headline RVV: `cur_exposure` 0.0516 units^3
    [0.02043, 0.2406] (kappa* 0.02751), `cur` 0.05182 (0.02755), `stock` 0.03263 (0.0226).
  - A/A `cur@s1` vs `cur@s2`: `CONTROL (A/A): underpowered: no difference`, +0.4345 [+0.196, +0.626]; the swap flips every sign.
  - **Against the prediction: too optimistic.** Seed mean predicted +0.4 to +0.8, got +0.33. Seeds 1 and 2 predicted +0.2 to +0.8, got
    +0.08. leave3 positive: yes. leave2 positive: no. On-path -0.1 to -0.3: got -0.12 to -0.35. Raw on-path -2 to -4: got -3.3 to -6.5.
    P(pass) about 20 %: did not happen. What I got wrong: I anchored on a pilot that had been selected as the best of six arms; its seed
    was also the luckiest of three (seed 0 +0.81 against +0.08 for the other two).
  - **Decision (the brief's rule):** NOT SHOWN; the switch is not recommended as a default. The gap-view gain on all three folds is a pointer
    for a later pre-registered test, not a result. Cost: 4 trainings + 3 scoring jobs (score stages 711.3 s, 488.2 s, 470.3 s; every
    method-independent stage skipped by signature).

## X16 result — the fast path's independent review (reviewer returned 04:11; `steps/FAST.review.md`): FIX FIRST, branch `rvv-eval-fast` (14cdba9) NOT merged
- Holds: with every new option off, the outputs are byte-equal to the base (rows and images text-equal, meta equal apart from seconds); 107 tests pass.
- Blocker 1: the `--reuse-nulls` key holds the scene path, the lists, the masks and the settings, but no scene content. A fixture with every training
  camera moved 0.3 units is accepted without a warning: the reused nearest-frame score reads 38.25 dB where the fresh one reads 24.99 dB.
- Blocker 2: `--jobs` stops at the first failing worker and leaves the others running (GPU memory held, files written after the parent died); the
  parent loads every arm, so VRAM is about N times the serial peak. `--jobs` never ran as real processes or on the GPU.
- Should fix: `reuse_key.json` is written before `scores.json` and is not tied to its content; the before/after tests compare the new code with itself;
  the share key holds the interpreter's path, not its content.
- Decision: no implementation after 03:51 (the plan's clock), so the six fixes are listed for the next session. In use tonight: only the hand-seeding of
  shared stages with the frozen script (first used 03:43; twice-scored arms equal rec2 with largest difference 0.0). The measured saving of that alone:
  diag4 leave4 took 17.6 min for 10 arms against 21-45 min per fold before.
  - **Independent judge (hand-back 05:21; `steps/JUDGE_C2E.report.md`): NOT SHOWN confirmed.** Own driver run equal on 497 of 497 keys;
    seeds 1 and 2 alone recomputed with its own code: +0.0838 dB [-0.196, +0.411]; `rvv compare` NOT LARGER also with the sheet condition
    "yes"; 10 of 10 per-view values reproduced with its own render within 1.64e-06 dB; a test view gets the identity colour transform.
    Pictures (`runs/rvv/judge_c2e/sheets/`, looked at by the judge and by me, same reading): warmer and brighter before the colour fit;
    after it the builds look alike except that the black void near the upper cabinets becomes light haze and the purple tint of the fog
    turns neutral; table, chairs, clock and blind appear in neither. Tone, not content. Not verified by the judge: no full re-score;
    leave2 / leave3 pictures; exposure handling beyond code reading and the five-value match.
