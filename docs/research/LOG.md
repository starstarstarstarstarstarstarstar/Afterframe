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


---

# Research log — run pq-20261114-guess: the labelled guess layer, experiments G1 to G5 (moved verbatim from the run ledger `.pq/pq-20261114-guess/LOG_DRAFT.md` on 2026-11-14; times are EST; every item is "plausible, unverified")

## G1. A labelled guess layer distilled from Difix repairs (written 2026-11-14 11:14 EST, before any guess model or repaired pseudo-view exists)

- **Owner instruction (verbatim):** "add a guess layer and point out where its ai gen".
- **Hypothesis:** a copy of the room model fine-tuned on the real photos plus Difix-repaired renders at virtual off-path cameras (G) looks
  closer to the real held-out photos than the plain model does, perceptually, without being measurably truer. Shown through a cross-fade
  that keeps the faithful picture near the filmed path, it changes nothing on the path.
- **Why it might hold:** yesterday's per-frame repair on the held-out clip read as a clean room and scored +0.36 dB [+0.18, +0.53] (no
  reference, clip 4 left out), with lower LPIPS on the three sheet views; distillation trades some of that sharpness for consistency
  between views.
- **Prediction, fold leave4, off-path views, G against the plain `cur` seed-0 model, frozen evaluator `bb660df`:**
  - masked LPIPS lower by 0.02 to 0.08;
  - PSNR on observed pixels, colour-fitted: -0.3 to +0.8 dB; raw: -0.5 to +0.8 dB;
  - on-path views of G alone (NOT what the viewer shows on the path): -0.3 to -1.5 dB;
  - share of off-path pixels marked as AI-changed under the fixed tint rule: 30 to 70 %;
  - looks: walls and large surfaces clean; small things (clock, chairs, table top) wrong or missing; soft where repairs disagree.
- **Label:** "plausible, unverified". Never enters the faithful table, the primary verdict or RVV.
- **Flags fixed now:** (a) G off-path colour-fitted PSNR more than 0.5 dB below plain, or LPIPS not lower: reported as "does not help",
  the guess link is offered as an experiment only. (b) On the filmed path the shown picture must equal the faithful one (difference
  under 0.1 dB at filmed positions): anything else is a bug in the cross-fade, not a result.
- **Cost cap:** 3 GPU-hours for the run (`RUN.json`).
- **Result:** (pending)

## G1 result (filled 2026-11-14 12:36 EST; fold leave4, one room, one seed, label "plausible, unverified")
- Off the path (200 views, 6 time blocks), G against `cur@s0`: raw 18.27 / 18.23 dB, +0.046 [-0.056, +0.157]; colour-fitted 21.11 / 20.74,
  +0.362 [+0.192, +0.463]; LPIPS -0.0077. Gap views (112): raw +0.309 [-0.304, +0.694], LPIPS 0.0000. On-path views of G alone (86, never
  shown by the viewer): raw -0.188 [-0.466, +0.089], LPIPS +0.0025. Viewer proxy: 175 of 200 off-path views at r = 0, marked share mean
  0.507 / median 0.539; on-path views all at r = 1, share 0. Reading printed by the report tool: (d) "looks closer, not verified".
- Against the prediction: PSNR ranges and marked share HIT; LPIPS MISSED (predicted -0.02 to -0.08, measured -0.0077); "walls and large
  surfaces clean" did NOT hold at the far views (contact sheet looked at: the void is filled and streaks soften, the picture stays smeared).
- Reading (mine): the virtual cameras keep the look-at point and reach kappa 0.2 only, the far held-out views are rotated well beyond
  that; and a distilled model averages repaints that disagree. The teacher itself is far better per frame: see G2.

## G2. AI repaint of the resting view ("P"): per-frame Difix, no reference photo, served locally (written 2026-11-14 about 12:53 EST; an earlier stamp here read 12:56, ahead of the clock)
- **What is already known when this is written (so it is not a blind prediction):** yesterday's per-frame repaints of the OLD leaky leave4
  build, whole picture at 1280 x 720 (`runs/make/owner_compare/_difix/holdout/scores.txt`): no reference +0.36 dB [+0.18, +0.53], LPIPS
  -0.038; with a reference photo +0.22 dB, LPIPS -0.048; on training cameras -3.87 / -1.94 dB. Pictures looked at today at the six
  views of the G1 sheet (`runs/guess/owner_room4/diag/sheet_yesterday_perframe_same6.jpg`) and at the owner's couch view
  (`runs/make/owner_compare/_difix/sheet_couch.jpg`): the no-reference repaint reads as a clean room with recognisable furniture;
  the reference mode copies objects from the reference photo into far views (an appliance on the clock wall). No repaint of a clean-fold
  render or of G exists yet, and nothing has been scored by the frozen evaluator.
- **Hypothesis:** shown when the viewer camera rests away from the filmed path, a no-reference repaint of the guess model's plain
  picture looks several times closer to the held-out photo than G1 does (perceptually), without being measurably truer.
- **Prediction, fold leave4, off-path views, repaint of G against `cur@s0`, frozen evaluator `bb660df`, observed pixels:**
  - masked LPIPS lower by 0.02 to 0.06;
  - PSNR colour-fitted +0.2 to +1.0 dB; raw -0.3 to +0.6 dB;
  - on-path views of the repaint alone (never shown: the viewer repaints nothing at r = 1): raw -1.5 to -4.5 dB;
  - share of the view marked as AI-changed at off-path views (difference to F above 5/255, r from the viewer proxy): 70 to 95 %;
  - looks: walls, floor, large furniture clean and recognisable; the wall clock and small objects missing or wrong; colours wrong where
    the model's own colour is wrong (the purple table); fine detail invented; two rests at nearby poses do not agree in detail.
- **Label:** "plausible, unverified". Never enters the faithful table, the primary verdict or RVV.
- **Flags fixed now:** (a) LPIPS not lower by at least 0.015, or colour-fitted PSNR more than 0.5 dB below plain: "does not help", the
  switch stays an experiment. (b) Nothing is repainted on the filmed path: a request at r = 1 is a bug. (c) The service's output equals
  the batch tool's output for the same picture (same model call, same seed, same resize) within 1/255: otherwise the scored arm is not
  what the viewer shows. (d) With the switch off the viewer makes no request and draws the picture it draws today.
- **Cost cap:** 45 GPU-minutes of the run's 3 hours.
- **Result:** (pending)
- **G2 input diagnostic (2026-11-14 13:09 EST, queue job 20261114-180841-cb6a6e, 28 s; pictures only, no score):** along the owner's couch
  walk (stops 0 to 5, then the saved couch view; 1280 x 720 renders of all3 and of the all3 guess model, repainted without a reference at
  1024 x 576, seed 0). LOOKED AT `runs/guess/owner_room4/diag/couch_repaint/sheet_couch_repaint.jpg`: both repaints turn the streaky
  mass into a clean brown sectional with the box, the cushions, the desk and both monitors recognisable at stops 1, 3, 5 and at the
  couch view; the repaint of F keeps a dark object at the right of the couch view where the repaint of G shows a flat grey wall; a white
  glare patch and glassy streaks survive at the right edge in both. Neither input is clearly better: the design's choice (G's plain
  picture, which the viewer has without overlays) stands. No photo exists from these positions: clean is not the same as correct.
- **G1 in the real viewer (13:07):** `owner_room4_guess` (693,416 pieces) loads beside `owner_room4_all3` in the main viewer at
  commit 60a6293: couch view r = 0, 69 % of the view marked, 50 fps; on the filmed path r = 1 and no composite; 12 spacings off
  r = 0.84, under 1 % marked; the default link without `guess=` has no guess API and 58 fps. Screenshots LOOKED AT
  (`runs/guess/owner_room4/shots_real_g1/sheet_real_g1.jpg`): at the couch view the guess model is as smeared as the faithful one.
- **G2 flag (c), K-S1 (13:11 EST, queue job 20261114-181034-fcef5f, service at commit cf449a9):** the same 1024 x 576 picture through the
  batch tool and through the service: largest difference 0/255, 0 differing pixels; 1,263 ms for the repaint with the desktop's
  other GPU program running. So a file arm made with the batch tool IS what the viewer's service returns for the same input.

## G3 (pilot). Route distillation: teach the guess model the walk to the couch view, step by step (written 2026-11-14 about 13:12 EST, before any G3 file exists; an earlier stamp here read 13:16, ahead of the clock)
- **Why:** the repaint is clean per picture (G2 diagnostic) but only at rest and through a service; G1 stayed smeared because its virtual
  cameras never reached such views (kappa at most 0.2, same look-at point). Difix3D+'s own recipe moves the cameras step by step from
  filmed views toward the target views, so each next render is already nearly clean and the repaints stay consistent.
- **Pilot:** the couch walk of `couch_compare.py` (filmed camera frame_00605 to the owner's saved view, aimed at the couch) cut into
  about 30 poses, three rounds advancing along it (each round: render from the model of the round before, repaint without a reference,
  fine-tune on the real photos plus all repaints so far), starting from the all3 guess model of G1. Pictures only: no photo exists there.
- **Prediction:** the model's OWN picture at stops 1 to 5 and at the couch view shows a recognisable couch without the streaky mass:
  cleaner than G1, softer than the per-frame repaint; poses between the trained ones look like their neighbours (no popping); the
  filmed-path picture is unchanged to the eye. Proxy number (no truth exists): the mean change a fresh repaint makes to the model's
  picture at in-between poses that were never trained ("repaint delta", of 255) falls to under half of G1's.
- **Flag:** if the couch view is not visibly cleaner than G1's or the repaint delta does not fall by a third, route distillation is
  dropped as the next step and repaint-on-rest stays the only strong form.
- **Cost cap:** 12 GPU-minutes. **Result:** (pending)
- **Incident (13:13 to 13:24 EST):** while the service fix was written, its new test was first run against the OLD wrapper, whose plain
  `start` launched the REAL server: two real repaint servers (PIDs 1641063, 1642812; 5.4 GiB of GPU memory each) were left running from
  pytest temp folders, against the "no GPU" rule of the package. Found from the fixer's own note; stopped by PID after checking their
  command lines (SIGTERM, both gone, card back to 7.1 GiB used). They made no repaint. In the fixed wrapper (66f0930) a plain `start`
  only submits a queue job, and the tests were re-run with the GPU hidden: nothing left behind. The pilot job waited about a minute.
- **G3 result (2026-11-14 13:30 EST; queue job 20261114-182312-02593f, 379 GPU-seconds; pictures and a proxy, no truth exists there):**
  31 trained poses along the couch walk in three rounds (10 / 20 / 31 repaints), 10 held-back poses never trained.
  - Repaint delta at the held-back poses (mean change a fresh repaint makes, of 255): faithful 8.38, G1 7.67, route model 4.75
    (ratio to G1 0.62; flat along the walk at 4.6 to 4.9, where faithful and G1 climb from about 6 to about 10).
  - Filmed cameras, route model against G1's own picture: 39.6 / 28.7 / 39.9 / 37.1 dB; against the photo, route minus G1:
    +0.14 / -2.26 / +0.06 / -0.13 dB (frames 00605 / 00401 / 01000 / 01500). One of four filmed cameras lost 2.26 dB.
  - LOOKED AT `runs/guess/owner_room4/g3_route/sheet_route.jpg` and `sheet_between.jpg`: at held-back poses 7 / 17 / 27 / 37 / 45
    degrees off and at the saved couch view the route model's OWN picture shows a clean brown sectional where faithful and G1 show the
    streaky mass; trained and held-back neighbours look alike (no popping); a glare patch remains at the lower right mid-walk and a
    dark soft patch at the right of the couch view.
  - In the real viewer (bundle `owner_room4_guess_route`, exported with the lineage check; 713,474 pieces): couch view r = 0, 90 % of
    the view marked, 56 fps; LOOKED AT `runs/guess/owner_room4/shots_real_route/sheet_real_route.jpg`: the couch reads as a couch
    (three back cushions, seat, the box on the side table); streaks remain at the bottom and right edge, outside what the 60-degree
    training poses covered; the filmed-path stop is untouched (r = 1, no composite).
  - Against the prediction: clean couch in the model's own picture HIT; no popping HIT; "filmed path unchanged" PARTLY MISSED (one
    camera -2.26 dB, not looked at yet); repaint delta "under half of G1's" MISSED (0.62); the drop flag (a fall under a third) did
    not trigger (fall 38 %). Reading: route distillation works where the route goes; it is one walk, and its side effect on the
    filmed path needs a check over all filmed cameras before it replaces G1.

## G4. Route distillation measured against held-out photos, fold leave4 (written 2026-11-14 13:44 EST, before any G4 file exists; design `DESIGN_G4.md`)
- **Known when written:** G3's pictures and proxy on the couch walk (no truth there); G1's scores on this fold (off the path: colour-fitted
  +0.36 dB, LPIPS -0.008 against `cur@s0`); yesterday's per-frame repaint on the old build (LPIPS -0.04, PSNR +0.2 to +0.4 dB).
- **Hypothesis:** where its routes end, the route model is perceptually closer to the held-out photo than the plain model and than G1;
  a little closer next to the routes; no closer far from them.
- **Prediction against `cur@s0` (frozen evaluator, observed pixels):**
  - TARGET views: LPIPS lower by 0.03 to 0.10; PSNR colour-fitted +0.3 to +1.5 dB; raw -0.3 to +1.0 dB.
  - NEIGHBOUR views: within 30 % of the TARGET figures.
  - FAR views: LPIPS -0.03 to +0.005; PSNR colour-fitted -0.3 to +0.5 dB (about G1's level).
  - gap views: within +-0.3 dB; on-path views of the route model alone (never shown): -0.1 to -1.0 dB raw.
- **Flags:** (a) TARGET LPIPS not lower by at least 0.02: "looks clean, is not closer to the photo": said so in the report and the owner
  is told route models are cosmetic. (b) FAR views more than 0.5 dB (colour-fitted) below `cur@s0`: routes damage what they do not
  cover: a route model does not become the default guess bundle. (c) on-path worse than -1.0 dB raw: same consequence as (b).
- **Label:** "plausible, unverified; pose-leaky". **Result:** (pending)
- **G2 reviews (14:04 EST):** viewer hook 9913925 = MERGE (K-V1 to K-V7 re-run by the reviewer, also against the real server in
  fake identity mode: P against G largest difference 0); two should-fix items (a HUD wording; the capture is posted at the full buffer
  size: 11 MB and a 161 to 166 ms hitch at pixel ratio 2). Scoring scripts 8b29538 = FIX FIRST (stored J2 scores reused without a
  checkpoint check; SKIP / DONE checks ignore the upstream job's commit; p3 estimate 28 min, total about 37 of 40). Service: fixed
  earlier in 66f0930, not yet independently verified. Fixes + one verifier per package dispatched (wf_8911b42d-60d). Nothing merged.
- **G4 additions fixed at 14:19 EST, after the independent review (verdict RUN, `steps/REVIEW_G4.md`) and BEFORE any G4 repaint, model or score
  exists (the chain job 20261114-191912-6923fd was queued at 14:19 and scores nothing):**
  - Split as built: TARGET 38, NEIGHBOUR 72, FAR 90 (six time blocks), gap 112, on-path 86; 114 route poses from 25 anchors; anchor to
    target median 0.44 units and 54 degrees.
  - **New row FAR-interior:** the FAR views whose camera is farther than 0.10 scene units from every route pose (69 of 90 by the
    reviewer's count; 9 of the 90 lie within 0.05 units of a route pose at a block edge). Flag (b) is read on FAR and on FAR-interior;
    the prediction for FAR applies to FAR-interior unchanged.
  - **New flag (r):** the new scoring root must reproduce J2's stored `cur@s0` and `stock` per-view scores within 0.01 dB and 0.001
    LPIPS; otherwise no reading is taken from it.
  - **Scoring cost cap raised from 30 to 36 GPU-minutes** (four arms; J2's three took 25.3 minutes), job timeout 3600 s. Chain cap unchanged (12).
- **G4 result (14:34 EST; chain job 20261114-191912-6923fd 219 s, scoring job 20261114-192312-0846bf 572 s = 9.5 min; frozen evaluator
  `bb660df`, new root `runs/guess/owner_room4/eval_leave4_g4`; label "plausible, unverified; pose-leaky"; one seed, three time blocks
  per off-path group: descriptive).** Flag (r) held: stock and `cur@s0` reproduce J2 exactly (largest difference 0.0).

  | group (views) | route - cur: PSNR raw | colour-fitted | LPIPS (colour-fitted) | G1 - cur: colour-fitted | route - G1: colour-fitted |
  |---|---|---|---|---|---|
  | TARGET (38) | -0.235 | +1.071 | -0.0414 | +0.407 | +0.664 |
  | NEIGHBOUR (72) | -0.214 | +1.059 | -0.0409 | +0.417 | +0.642 |
  | FAR (90) | -0.300 | +0.856 | -0.0329 | +0.300 | +0.556 |
  | FAR-interior (69) | -0.326 | +0.879 | -0.0341 | +0.293 | +0.586 |
  | gap (112) | +0.138 | +0.098 | +0.0003 | +0.239 | -0.141 |
  | on-path (86; never shown) | -0.097 | -0.073 | +0.0020 | -0.086 | +0.013 |

  - **Against the prediction:** TARGET all three HIT (LPIPS -0.0414 in -0.03..-0.10; colour-fitted +1.071 in +0.3..+1.5; raw -0.235 in
    -0.3..+1.0, at its low end). NEIGHBOUR within 30 % of TARGET: HIT. FAR: MISSED on the good side (LPIPS -0.0329 against a predicted
    -0.03..+0.005; colour-fitted +0.856 against -0.3..+0.5): views no route was aimed at gained almost as much as the targets. gap HIT.
    on-path -0.097 raw, just outside the predicted -0.1..-1.0 on the good side. No flag raised: (a) LPIPS is lower by more than 0.02;
    (b) FAR and FAR-interior are above, not below, the plain model; (c) on-path is not worse than -1.0 dB.
  - **What the two PSNRs say together:** after a per-picture colour fit the route model is about 0.9 to 1.1 dB closer and perceptually
    closer (LPIPS -0.033 to -0.041, the size of yesterday's per-frame repaint and about five times G1's -0.008); in raw pixel values it is
    0.2 to 0.3 dB FARTHER (seed noise on this room 0.13 to 0.29 dB). The structure is closer, the colours are not.
  - **Sheet chosen by rule before scores, LOOKED AT (`runs/guess/owner_room4/g4_route/report/sheet.jpg`):** at the first target
    (19.56 dB / 0.417 against 16.88 / 0.461 plain), the middle neighbour (19.97 / 0.460 against 17.66 / 0.519) and the middle views of
    FAR blocks 1 and 3 the route model shows clean walls, windows, the rack and the table in place where the plain model and G1 show
    smear and a black void; the table is purple where the photo's is dark; **the wall clock is erased** in three of the five rows (the
    repaint takes its numerals for noise). The near-path row (FAR block 5) is the same in all four columns. Numbers and pictures agree.
  - **Reading:** route distillation is not cosmetic: it is measurably closer to the real photo in structure, also at views nobody aimed
    at. It is not truer in colour, and it deletes small real things. The leak is real but did not decide the result: FAR-interior
    views (no route pose within 0.10 units) gained +0.88 dB colour-fitted. Still one room, one seed, a guess.

## G5. Generic routes, no held-out pose (written 2026-11-14 14:38 EST, before any G5 file exists; design `DESIGN_G5.md`)
- **Known when written:** G4's table above (targeted routes: LPIPS -0.033 to -0.041, colour-fitted +0.86 to +1.07 dB, raw -0.2 to -0.3 dB,
  far views gaining almost as much as targets); G1 on the same fold (kappa at most 0.2, same look-at point: LPIPS -0.008, +0.36 dB).
- **Hypothesis:** the gain comes from virtual cameras that turn and move far enough, not from knowing the test poses; with the same
  number of repaints spread over the whole filmed path it is smaller, and it grows with the number of repaints.
- **Prediction against `cur@s0`, pooled 200 off-path views:**
  - `genB` (about 516 repaints): LPIPS -0.015 to -0.035; PSNR colour-fitted +0.4 to +0.9 dB; raw -0.4 to +0.2 dB.
  - `genA` (about 114 repaints): LPIPS -0.005 to -0.020; colour-fitted +0.2 to +0.6 dB; raw -0.3 to +0.2 dB.
  - both: gap views within +-0.3 dB; on-path (never shown) -0.05 to -0.6 dB raw.
- **Flags:** (a) `genB` LPIPS gain under a third of G4's FAR figure (not below -0.011): blanket coverage at this budget does not carry
  the route gain; the next step is routes toward where the viewer actually goes (poses logged by the viewer), not more blanket poses.
  (b) on-path worse than -1.0 dB raw for either arm: generic poses damage the filmed path; no blanket model becomes a default bundle.
  (c) `genB` not better than `genA` in LPIPS by at least 0.005: the gain does not scale with repaints in this range.
- **Label:** "plausible, unverified". **Result:** (pending)

## G2 live check: repaint on rest in the real viewer with the REAL service (2026-11-14 14:46 to 14:49 EST; label "plausible, unverified")
- **Merged first:** `guess-repaint-view` (4ad49b1 + merge 46b1bc2) after VERIFY_PV = MERGE; on the merged branch 151 guess tests passed (GPU hidden),
  `npx tsc --noEmit` exit 0; main = 46b1bc2 (service 613f072, scoring scripts 90f71d9, viewer hook 46b1bc2).
- **Run:** `bash tools/guess_repaint.sh start --max-seconds 900` (queue job 20261114-194646-0908ce, 164 s of queue time), then
  `node steps/real_shots.mjs runs/guess/owner_room4/shots_real_repaint http://localhost:5391 1 owner_room4_guess_route`, then `stop` (pid 1836788, checked by the wrapper).
- **Readings (`real_shots.json`):** couch view r 0.00, kappa 0.697: repaint shown, 818 ms from rest to picture (707 ms in the service), 93 % of the view
  marked, 56.9 fps; 12 spacings off the path r 0.84: shown, 837 ms, 1 % marked, 54.4 fps; 3 spacings off the path and the filmed camera: r 1.00,
  "nothing to repaint here", no request; the default link: no guess API, 58.5 fps, 0 requests. 4 requests in all, no error, no failed response.
- **Looked at (`shots_real_repaint/sheet_real_repaint.jpg`):** couch view faithful = smear; repaint = a clean sectional couch, striped magenta over
  almost the whole view with marking on; at r 0.84 the three pictures are the same kitchen counter. The picture is generated, not filmed.
- **Seen, not fixed:** at one stop the same picture was posted twice (same sha256 14:48:19 and 14:48:22) when only the marking was toggled; a wasted
  0.7 s request, no wrong picture. **Not done:** the P scores p1..p4 (about 37 GPU-min).

### G5 additions, written 2026-11-14 14:55 EST: tool and job exist, NO G5 pose, render or score exists yet
- **Points the design left open, fixed in the tool's header (`runs/guess/owner_room4/g5_generic/tools/g5.py`):** anchors = training-list indices
  0, N, 2N, ...; one draw = five numbers in a fixed order (length, direction, vertical, yaw, pitch) from the arm's RandomState; horizontal
  basis from the world x axis made perpendicular to up; rotation = pitch about the camera's right axis after the yaw about up; route = straight
  line + slerp at f = 1/3, 2/3, 1; free space = each of the three poses rendered from the parent F as depth at 256 x 144 and passed to the
  chain's `free_space_ok` with the anchor's depth; "at most 5 times" = 5 redraws (6 draws), then the anchor is skipped.
- **Declared soft leak:** the move range 0.2 to 0.7 units was written by me knowing that leave4's held-out cameras sit 0.09 / 0.30 / 0.75 units
  (min / median / max) from the nearest training camera (the plan's fold table). A viewer would set this range from how far it lets the user go.
- **Declared confound:** genB trains 4.5 times the pseudo views in the same 2,000 steps per round, so each of its repaints is seen about a
  quarter as often as genA's. Flag (c) reads "more repaints at the same training cost", not "more repaints, each learnt equally well".
- **Descriptive rows added before data (not readings):** per arm, the number of the 200 off-path views with a generic pose within 0.05 / 0.10 /
  0.20 units, and the arm's difference against `cur@s0` on "covered" (a pose within 0.10 units) and "uncovered" views. Evaluation side only.
- **Known answer built into the report:** G4's `route` rows read from G4's root must give G4's own table again (max abs difference under 1e-9),
  and the `cur@s0` rows of the two roots must agree within 0.01 dB / 0.001 LPIPS, else no reading.
- **Order:** poses job (under 1 GPU-min) -> independent review of the tool, the job and the poses (leaks first) -> chain -> score -> report.

### G5 independent review and fixes (written 2026-11-14 15:13 EST; still NO G5 render, repaint, model or score; only the poses exist)
- **Review (`steps/REVIEW_G5.md`, an agent that wrote none of the code, CPU only): FIX FIRST, one blocker, in the report only.** Leak audit clean:
  no held-out pose, name or photo is used before the models exist; all 62 + 255 draws were replayed from the seeds with independent code and the
  615 poses agree to 4e-15. Standing leaks of the parent F only (start points from the joint solve; F rendered held-out views for its own
  end-of-run test PSNR; F's depth decides free space).
- **Fixed, all four, none touching poses, renders or training:** (1, blocker) the report merged G4's rows and then asked the new root's
  scores.json for them, so it would have refused after the GPU work: now each root is checked on its own labels before the merge; (2) the job
  erased MODELS_DONE when the sheet render started: it now stays; (3) a genA round step removed genB's poses marker: no longer; and the job
  refuses to run a round on poses other than the reviewed ones (sha256, first 16: genA d46868d26dec611e, genB 33377ee1b94ae6d5); (4) the known
  answer is now computed on G4's root alone. `g5.py` lines 1 to 400 (poses, renders, pseudo file) are byte-identical to the reviewed copy
  (`steps/review_G5_scratch/g5.py.reviewed_2f3a25da`). The fixes were checked by me, not re-reviewed: marker simulation in a scratch folder, and
  a rehearsal of the whole report on G4's existing scores with the arms renamed (`steps/g5_report_dryrun/`): it returned J2's pooled G1 row
  (+0.046 / +0.362 / -0.0077) and G4's table (TARGET -0.235 / +1.071 / -0.0414) exactly, known answer 0.0.
- **Readings that existed only in code, now written before data (review finding 5):** "LPIPS" = the colour-fitted LPIPS (`lpips_colour`), as in
  G4; "gap within +-0.3 dB" is checked on raw AND colour-fitted PSNR; flag (a) is NOT raised at exactly -0.011 (raised when genB's pooled
  LPIPS difference is above -0.011); flag (c) is raised unless genB's LPIPS difference is at least 0.005 below genA's.
- **Coverage numbers I have now seen (the reviewer's evaluation-side audit; the pose rule was NOT changed after seeing them):** off-path views
  with a pose within 0.10 units: training cameras 7, genA 5, genB 8 of 200; within 0.20: 41 / 11 / 98; median distance to the nearest pose
  0.302 / 0.329 / 0.210. The same rule WITHOUT the free-space test gives a median of 10 (genA) and 39 (genB) within 0.10 over 100 seeds: genB's
  8 is below the 5th percentile (17). The free-space test (the parent's depth) steers generic poses AWAY from where the left-out clip stood.
- **Declared before data (review finding 7):** (a) the "covered" rows rest on 5 and 8 views: printed, not readable. (b) The row to lay beside
  G4 is G4's FAR-interior, 69 views where G4 had no route pose within 0.10 units: G4's route there read -0.326 raw / +0.879 colour-fitted /
  -0.0341 LPIPS; G5's arms are read on the same 69 views (descriptive, 3 time blocks, no threshold added). (c) A null result here would not
  separate "the gain needed to know the test poses" from "the free-space test keeps generic poses out of the region the left-out clip looks
  at": it would say blanket poses placed by this rule do not carry the gain, nothing more.

## G2 result: repaint on rest measured on fold leave4 (filled 2026-11-14 15:31 EST; label "plausible, unverified"; the tool's own gate printed NO READING, see first bullet)
- **The report refused a reading by its own rule and I did not change the rule:** known answer `G1file` (the guess model's picture saved as an 8-bit
  file and scored through the file route must equal the live arm) passed on PSNR (mean absolute difference 0.006 / 0.007 dB against 0.01, largest
  0.03 against 0.1) and FAILED on LPIPS: mean absolute per-view difference 0.0022 (raw) / 0.0026 (colour-fitted) against a tolerance of 0.002.
  The signed mean shift of the file route on the 200 off-path views is +0.0001 / +0.0004 LPIPS and -0.0006 / -0.0008 dB. Every number below is
  therefore "descriptive, file route not within its LPIPS tolerance"; the tolerance was written by the package's author before data.
- **Other known answers passed:** nulls bit-identical to J2's (floor, N0: 0.0); the guess model re-scored live = J2's `guess` exactly (0.0); resize
  null (to 1024 x 576 and back) against the file arm: +0.0003 dB off the path; the service returns the batch tool's picture (0/255); 404 repaints, 0 problems.
- **Repaint of the guess picture against the plain model `cur@s0`, 200 off-path views, observed pixels:** PSNR raw +0.115 dB [-0.080, +0.289];
  colour-fitted +0.781 dB [+0.431, +1.122]; LPIPS colour-fitted -0.0136, raw -0.0243. Primary-metric rows of the same run: raw +0.479 [+0.315, +0.636],
  colour-fitted +0.969 [+0.666, +1.277], LPIPS -0.0175 (colour-fitted) / -0.0315 (raw).
- **Against the guess model G1 itself:** raw +0.069 [-0.178, +0.261], colour-fitted +0.418 [+0.140, +0.684], LPIPS -0.0059 / -0.0150.
- **Where it hurts:** gap views (holes in the filmed path, plain model about 30 dB): raw -1.95 dB [-2.96, -1.35], colour-fitted -1.72, LPIPS +0.024;
  on the filmed path (never shown): raw -4.92 dB [-5.45, -4.42].
- **Predictions (12:53):** colour-fitted +0.2 to +1.0: inside (+0.781). Raw -0.3 to +0.6: inside (+0.115). LPIPS lower by 0.02 to 0.06: OUTSIDE on the
  coded metric (colour-fitted LPIPS -0.0136; the raw LPIPS -0.0243 would be inside). On-path -1.5 to -4.5 dB: OUTSIDE, worse (-4.92). Share of the
  view marked at off-path views 70 to 95 %: inside (73.9 % above 5/255; mean share 71.3 %; G1 alone 50.7 %).
- **Flags:** (a) "LPIPS not lower by at least 0.015": RAISED on the coded metric (-0.0136; short by 0.0014, and the file route's shift is +0.0004), so by
  the line fixed before data the switch "stays an experiment"; the colour-fitted PSNR half of (a) is not raised (+0.78 dB). (b) nothing repainted on
  the filmed path: ok (0 of 86 on-path views have reliability below 1). (c) service = batch tool: ok (0/255). (d) switch off = no request: ok (K-V5, live check).
- **Seen in the share table, not fixed:** 72 of the 112 gap views have reliability below 1 (mean marked share 18 %), so the viewer would blend some repaint
  in at views where the repaint alone is about 2 dB WORSE than the plain model. The blended picture itself was not scored.
- **Sheet looked at (`runs/guess/owner_room4/jobs/repaint_report/report/sheet.jpg`, six views: photo | faithful | guess | repaint of guess | repaint of
  faithful | marked):** at the four far views the repaint turns smear and the black void into a clean kitchen / dining room with cabinets, windows and
  the island where the photo has them; the wall clock and the wall decals are gone; the table is purple; at two views the repaint of the FAITHFUL
  picture invents a dark hood-like object at the top left; glassy diagonal streaks survive in one view. At the two near-path views all columns match the photo.
  Number and picture agree: closer in layout and tone, small real things erased, some things invented.
- **Cost:** 82 + 276 + 631 = 989 GPU-seconds (cap 45 min).

## G5 result: generic routes, no held-out pose (filled 2026-11-14 15:40 EST; fold leave4, one room, one seed; label "plausible, unverified")
- **Chain:** genA 37 routes / 111 repaints (2 anchors skipped), genB 168 routes / 504 repaints (4 skipped); 691 s of queue time (cap 14 min); poses equal
  the reviewed ones; MODELS_DONE 15:28:54 before the sheet render. **Scoring:** 551 s (cap 14 min), frozen evaluator bb660df, root
  `runs/guess/owner_room4/eval_leave4_g5`. Flag (r) ok (stock and `cur@s0` reproduce J2: 0.0); `cur@s0` rows equal across the two roots (0.0);
  G4's table recomputed from G4's root: difference 0.0.
- **Pooled 200 off-path views against `cur@s0` (PSNR raw [interval] | colour-fitted [interval] | LPIPS colour-fitted):**
  - `genA`: -0.319 [-0.503, -0.181] | +0.333 [+0.061, +0.534] | -0.0099
  - `genB`: -0.289 [-0.473, -0.070] | +0.245 [+0.109, +0.339] | -0.0109
  - for comparison, same views: G1 +0.046 [-0.056, +0.157] | +0.362 [+0.192, +0.463] | -0.0077; G4 route (pose-leaky, pools its targets)
    -0.257 [-0.619, +0.072] | +0.970 [+0.474, +1.366] | -0.0374
  - `genB - genA`: +0.030 [-0.100, +0.195] | -0.088 [-0.232, +0.091] | -0.0010. `genB - route`: -0.032 | -0.725 [-1.124, -0.225] | +0.0265.
- **On G4's FAR-interior views (69 views, the row named before data; G4's route there -0.326 / +0.879 / -0.0341):** genA -0.585 / +0.244 / -0.0118;
  genB -0.501 / +0.162 / -0.0119. Gap views: genA +0.206 / +0.198, genB +0.257 / +0.206. On the path: -0.259 and -0.261 dB raw.
- **Predictions (14:38):** genA: LPIPS inside (-0.0099 in -0.005..-0.020), colour-fitted inside (+0.333 in +0.2..+0.6), raw OUTSIDE (-0.319, below -0.3);
  genB: LPIPS OUTSIDE (-0.0109, predicted -0.015..-0.035), colour-fitted OUTSIDE (+0.245, predicted +0.4..+0.9), raw inside (-0.289); gap and
  on-path inside for both. The hypothesis "the gain comes from cameras that turn and move far enough, and grows with the number of repaints" is NOT supported.
- **Flags:** (a) RAISED: genB's LPIPS difference -0.0109 is not below -0.011 (by 0.0001; a third of G4's FAR figure): blanket coverage at this budget
  does not carry the route gain. (b) not raised (on-path -0.26 dB raw). (c) RAISED: genB against genA -0.0010 LPIPS: 4.5 times the repaints at the same
  training cost bought nothing.
- **Coverage rows (printed, not readable: 5 and 8 views):** genA covered -0.339 dB colour-fitted, uncovered +0.350; genB covered -0.279, uncovered +0.267.
- **Sheet looked at (`runs/guess/owner_room4/g5_generic/report/sheet.jpg`, G4's five views: photo | cur | G4 route | genA | genB):** at the three far
  views both generic models look like the plain model with the black void filled grey and the haze a little smoother; no clean wall, window or table
  appears. G4's pose-aimed model on the same rows shows the clean structure. The near-path row is the same in every column. Number and picture agree.
- **Reading:** a guess model taught along blind walks from the filmed cameras is no closer to the photos than G1 (colour-fitted +0.25 to +0.33 dB
  against G1's +0.36; LPIPS -0.010 to -0.011 against -0.008) and is 0.3 dB WORSE in raw colour, with the interval clear of zero. G4's gain needed
  virtual cameras at or beside the views that were then looked at. By the caveat written before data, this does not say whether blind poses fail
  because they are blind or because the free-space test keeps them out of the unfilmed region; it says this rule at this budget does not work.
- **Decision:** blanket generic route models are abandoned (no whole-room "blind" bundle is built). What the two measurements support is a guess made
  FOR the view being looked at: the repaint on rest (G2: +0.78 dB colour-fitted, no pose known in advance) and routes to visited views (G4's reading).

## G6. Teach the views you save (owner, 2026-11-14 about 15:46 EST: "do g6 and dont stop"; design `DESIGN_G6.md` written 15:55 EST, before any G6 render exists; result filled 16:55 EST; one room, one seed; label "plausible, unverified")
- **Design and prediction BEFORE data:** `DESIGN_G6.md` (file time 15:55; the first G6 render is the queue job's `plan` step, later than that).
  Hypothesis: the route recipe (G3 one walk, G4 measured, G5 blind = no gain) can be driven by the pose text the viewer writes with key P,
  for several views at once, into ONE whole-room guess model. No truth exists at a saved view: G6 measures a proxy (the change a fresh
  repaint makes), pictures, and the DAMAGE against the photos at all 1,200 filmed cameras.
- **Views (rule fixed in the design):** V1 the owner's couch view (135.8 camera spacings off the path, kappa 0.70, r 0.00; read on the CPU before the job).
  V2 the other view saved on this bundle stands ON frame_00915 (distance 0.0, r 1.00): the tool's skip rule (r >= 0.9) drops it, as the design
  expected. So two RULE-MADE step-back views fill up to three: from frame_01001 (list index 600), then frame_00701 (300), spare frame_01301 (900).
- **Prediction:** P1 proxy at each taught view at least 25 % below the start guess model · P2 held-back route midpoints: taught below start at
  12 or more of 15 · P3 "around" poses: 8 or more of 12 · P4 damage mean between -0.6 and 0 dB against the start guess model, at most 5 % of
  cameras lose more than 1 dB, the worst camera more than 2 dB · P5 viewer 50 fps or more, 70 % or more marked where r = 0. Flags (a) (b) (c)
  as in the design, section 5.
- **Tool (tracked, branch `guess-teach` 8b62deb, three new files, nothing existing changed):** `afterframe/guess/teach.py` (pose text to
  camera by the viewer's own formula; anchor; route; plan; check renders; proxy; damage; report), `tools/guess_teach.sh` (the chain: the
  settings of G3 / G4 / G5, nothing tuned), `tests/test_guess_teach.py` (22 CPU tests). Known answer before any render: the formula
  reproduces the `look` vector the real viewer reported for both saved views to 4 decimals; the lineage count gives 6 for G3's route model
  (its recorded figure). Independent review (two reviewers, camera maths / leaks and script) started 16:05, before any GPU time.
- **Independent review 1 (two reviewers, 16:05 to 16:17, CPU only, `steps/REVIEW_G6_geometry.md` verdict FAIL, `steps/REVIEW_G6_process.md`
  verdict pass-with-fixes), before any GPU time:**
  - Camera maths confirmed by a reviewer's own numpy copy of the viewer code (three.js lookAt + flip): the tool's camera is the viewer's;
    the bundle's `up` differs 1.46 degrees from the cameras' mean, so the tool must use the bundle's (it does, `--bundle`).
  - **Real design problem found:** the anchor rule taken from G4 (viewing direction within 60 degrees) sent the couch route to frame_01600,
    6.98 units away (15.9 camera spacings per station, up to 2.31 units from the path); G3's own working anchor is 83.8 degrees off and
    fails that test. **Amendment 1 to the design (16:24, before any picture):** anchor = nearest filmed camera with the subject point in
    its picture, at most twice as far as the nearest filmed camera; else the nearest. CPU what-if: the couch route starts 2.0 to 2.7 units
    away with about 30 stations 4.5 to 6.1 spacings apart, whatever the subject depth turns out to be.
  - "Blocker" as the reviewer saw it: the rule-made step-back views were not in the tool. Answer: they are an experiment device, made by
    `bin/g6_rule_views.py` (halving rule, free-space reading, r test); the tool now keeps the comment line above each view as its note,
    so plan, report and sheet say which view is owner-saved and which is rule-made. The script goes through review 2.
  - Fixed on the branch (efea234): duplicates found by the camera (not the text: mode letter and yaw + 2 pi no longer slip through) ·
    errors name the views-file line · a NAME is tied to one views file AND one set of settings (a rerun with others is refused, exit 3) ·
    the output folder must lie under `runs/guess/` · the views file is parsed before anything runs · labels on the small documents ·
    the turn poses are described as 15 degrees of yaw. Tests 22 to 25 in the file (99 with the neighbouring guess files, all passed),
    now with a stubbed end-to-end run of the script: whole chain, rerun resumes, lost step, failing step, missing repaint.
- **Independent review 2 (one reviewer, started 16:25, about 11 minutes, CPU only, `steps/REVIEW_G6_round2.md`, verdict pass-with-fixes):**
  every finding of review 1 fixed or answered by the design; its own numpy anchor rule agrees with the tool on the 1,200 real cameras at five
  subject depths; the step-back script's logic replayed with a stub depth (order, halving, drop, poses parse back to 4.75e-5 in position).
  New should-fix: the output guard accepted an existing `guess_chain` folder (same marker names; its models could be overwritten). Fixed
  (d2ec5c7): a folder this script did not make, or one that would hold its own inputs, is refused; the settings record now holds the
  repair environment and the interpreter; every launch is logged with its commit; a straight-down view is caught by the early check.
  Its note, kept: the couch anchor jumps with the subject depth, so the station spacing must be read from the plan, not assumed.
- **Merged by the protocol:** main = d2ec5c7 (fast-forward; 99 tests passed on the merged tree in the worktree, import smoke, both refusal
  smokes print REFUSED and write nothing). Status script: seals ok. Its one LOOK line is the production worker's journal: the lines are the
  known database quota error ("exceeded the quota"), unit active, PID 5592, 0 restarts; nothing of this project, nothing touched.
- **Job `g6_teach` (queue id 20261114-213819-ac0103, submitted 16:38:19, code d2ec5c7, one job: views file then the chain):**
  - Views file by the rule: V1 couch r 0.00 taught; V2 r 1.00 skipped by the tool; step back from frame_01001: 1.5 FAILS the free-space
    reading (median depth 0.02 there: the spot is inside something), 0.75 passes; from frame_00701: 1.5 fails (median depth 0.47), 0.75
    passes at r 0.10. So three views are taught, and the two rule-made ones are MUCH nearer the path than the design hoped.
  - Plan (the tool's own lines): v1 couch 135.8 camera spacings off the path, subject depth 2.17 (94 % opaque), anchor frame_00541 (rule
    "subject", 2.91 units; the nearest camera is 1.98 away), 30 stations **6.6 spacings apart** (G3's walk: 4.7; the amendment's what-if
    said 5 to 6), 28 of 30 pass the rough free-space reading · v3 (step back from frame_01001) 45.0 spacings off, anchor frame_00992
    0.66 units, 12 stations 3.8 apart · v4 (step back from frame_00701) 12.3 spacings off, r 0.10, anchor frame_00652 0.32 units,
    6 stations 3.6 apart. 48 stations in all (16 per round), 9 check poses per view.
  - Round 1 pictures looked at while it trained (`runs/guess/owner_room4/g6_teach/sheet_round1.jpg`): the couch stations look down at the
    sectional couch; the start model's render is smeared from the first station on and the repaint is a clean couch with dark streaks
    at the edges. The two step-back views (kitchen island; desk and plant) are ALREADY clean in the start model, and their repaints
    hardly differ: they are easy views, not the far views the design wanted. Said here, before any result.
- **Job done 16:46:53 (queue exit 0, wall 507.65 s, peak 10,446 MiB; chain steps 501 s: three fine-tunes 65.7 / 70.4 / 59.6 s, three repaint
  steps 21 to 23 s for 16 pictures each, 90 check repaints 89.5 s, damage renders of 3 x 1,200 cameras 113.9 s).** GPU: 7,953 of 10,800 s used.
- **Result, everything "plausible, unverified" (`runs/guess/owner_room4/teach/g6/result.json`, `verdict.json` by `bin/g6_verdict.py`):**

  | view | off the path | proxy: faithful / start guess / TAUGHT | against start | never-trained route midpoints below start | "around" poses below start |
  |---|---|---|---|---|---|
  | v1 couch (owner-saved) | 135.8 spacings, r 0.00 | 10.85 / 10.42 / **4.74** | -54.5 % | 5 of 5 (mean 9.59 to 5.30) | 4 of 4 (10.52 to 5.21) |
  | v3 step back from frame_01001 (rule-made) | 45.0 spacings, r 0.00 | 6.87 / 6.33 / 4.36 | -31.0 % | 5 of 5 (5.09 to 4.11) | 4 of 4 (6.57 to 5.15) |
  | v4 step back from frame_00701 (rule-made) | 12.3 spacings, r 0.10 | 5.83 / 5.37 / 4.10 | -23.7 % | 5 of 5 (5.00 to 3.97) | 3 of 4 (5.62 to 4.89) |

  The proxy is the mean change (of 255) a fresh repaint makes to the model's own picture. It is partly circular: the taught model was
  trained on this generator's pictures of these routes, so a low value says the model took the generator's picture on, at the trained
  poses and at the never-trained ones beside them. It says nothing about the room.
- **Damage at all 1,200 filmed cameras (PSNR against the photo, whole picture, torchmetrics; training cameras, a damage check):** mean
  faithful 32.743 dB, start guess 32.256, taught 32.548. Taught against start: mean **+0.291 dB**, median +0.119; lose more than 0.5 / 1 / 2 dB:
  102 / 48 / 9 cameras (4.0 % over 1 dB); gain more than 0.5 / 1 / 2 dB: 290 / 93 / 15; worst -2.86 dB (frame_00401; then 00402 -2.77,
  00403 -2.48, 00685 -2.40, 00686 -2.29). Taught against faithful: mean -0.195 dB (the start guess model: -0.486).
- **Post-hoc breakdown (NOT pre-declared; by distance from each filmed camera to the nearest taught station): the damage is local.**
  Within 0.5 units (248 cameras): mean -0.237 dB, 36 lose more than 1 dB (14.5 %), none gains more than 1 dB · 0.5 to 1.0 units (170):
  mean +1.086, 10 lose (5.9 %) · beyond 1 unit (782): 2 lose. The losers come in runs of neighbouring frames beside the three routes
  (00401-00408, 00661-00670, 00681-00687, 00988-01009, 01313-01314). The overall plus is not teaching: the per-camera change against the
  start model follows the faithful model's lead over the start model (correlation 0.83), i.e. 6,000 more steps on the photos pull the
  guess model back toward them; next to a taught route they do not.
- **Prediction against outcome:** P1 inside at v1 and v3, OUTSIDE at v4 (-23.7 % against the predicted -25 %) · P2 inside (15 of 15) ·
  P3 inside (11 of 12) · P4 OUTSIDE: the mean is +0.291 dB where I predicted between -0.6 and 0 (wrong sign: I did not expect the extra
  photo steps to outweigh the damage); the 5 % line holds (4.0 %); the worst camera is below -2 as predicted · P5 inside.
  **Flags:** (a) not raised (mean not below -0.5 dB; 4.0 % under the 10 % line) · (b) not raised, by looking (below) · (c) not raised.
- **Pictures looked at (four sheets):**
  - `teach/g6/check/sheet_views.jpg` (faithful | start | taught | taught repainted again, the tool's own renders): at the couch view the
    faithful and the start model are a smear with a bright blob; the taught model's own picture is a clean sectional couch with the
    magazine and the patterned cushion on the chaise, the desk and plant behind; the right third is a white haze and the floor a dark
    speckle. At v3 (kitchen island) and v4 (desk and plant) all three models show the same clean scene; the taught one is slightly crisper
    at the edges. Nothing is worse.
  - `teach/g6/check/sheet_v1_checks.jpg` (nine never-trained poses of the couch route): start = smears at all nine; taught = a recognisable,
    clean couch at all nine, including the poses 5 % of the depth to each side and the two turned 15 degrees in yaw. Magazine and cushion
    stay in the same place from pose to pose.
  - `g6_teach/shots/sheet_viewer.jpg` (the REAL viewer, 1280 x 720, `fov=photo`; bundle `owner_room4_guess_taught`, 734,058 pieces,
    provenance: 6 rounds, 48 pseudo views, commit d2ec5c7, label "plausible, unverified"): the viewer draws at each saved pose the same
    framing as the tool rendered (the pose conversion holds end to end). Couch view: layer off = smear; start guess = smear; taught =
    the clean couch; with the marking on, 87 % of the view is magenta-striped and the HUD says "AI guess (Difix3D+, research-only, not
    filmed) ... may be wrong". v3 72 % marked, v4 58 % (r 0.10). Frame rate 50.9 / 53.9 / 53.9 fps. No failed request, no page error,
    no request to the repaint service (it was not running): the saved views are clean without it.
  - `g6_teach/sheet_couch_g1_g3_g6.jpg` (couch view, viewer: start guess | G3 pilot bundle | G6 taught bundle): G3's hand-made walk and
    G6's tool both give a clean couch (G3 90 % marked, 58.5 fps). The two DISAGREE where nobody filmed: G3 paints a dark object right of
    the chaise, G6 a grey chaise side and a haze. At least one of them is wrong there, which is what "plausible, unverified" means.
- **Reading:** the route recipe now runs from nothing but the pose text the viewer writes: one command, 508 GPU-seconds for three views,
  and the saved view and the poses around it show a clean, labelled, AI-made picture in the viewer with no service running. What it costs:
  filmed cameras within half a unit of a taught route lose up to 2.9 dB in the guess model (never shown ON the path, where the viewer
  shows the faithful model, but blended in a little off it). What it does not show: truth. The only hard view here is the couch; the
  step-back rule gave two easy views (the 1.5 unit step failed its free-space reading at both cameras), so they test "does teaching harm
  a view that was already fine" (no), not "does it rescue a far view".
- **Decision (rule fixed before data: no flag raised):** `owner_room4_guess_taught` becomes the card's guess link; `owner_room4_guess`
  (start) and `owner_room4_guess_route` (G3 pilot) stay linked. The tool is merged (main d2ec5c7), default behaviour of everything
  else unchanged. Open: the local damage beside a route (a pre-declared flag did not cover it; say so, do not move the flag).
- **Added 17:01, POST-HOC, from `check/damage.json` read again (`.pq/pq-20261114-guess/bin/g7_damage_predictors.py`, CPU only; every damage
  figure above reproduced: 102 / 48 / 9, 290 / 93 / 15, the three distance bands, correlation 0.83):**
  - **Against the FAITHFUL model** (not the pre-declared comparison, which is against the start guess model): the start guess model is more
    than 1 dB below it at 228 of the 1,200 filmed cameras (19.0 %), more than 2 dB at 78, more than 5 dB at 13; the taught model at 213
    (17.8 %), 52 and 0. Worst taught camera -3.66 dB (frame_00682).
  - **The start guess model (bundle `owner_room4_guess`, linked since 13:06) is broken at twelve consecutive filmed cameras:** frame_00438 to
    00449 are 13.3 to 14.2 dB below the faithful model (means: faithful 34.12 dB, start 20.32, taught 34.35). It went unseen because the
    viewer shows the faithful picture on the path and G1 was scored on fold leave4's model, not on this one. A number only: no picture of
    it has been looked at yet.
  - Those twelve cameras carry 0.140 of the +0.291 dB mean; over the other 1,188 cameras the mean is +0.152 dB, the median +0.111. So the
    wrong sign of P4 has two parts: teaching happened to repair damage the start model had, and the extra photo steps.
  - What would have covered the 48 cameras that lose more than 1 dB against the start model: "within 1.0 units of a taught station" 46 of
    48 (a set of 418 cameras); within 0.5 units 36 (248 cameras); "sees a taught subject point" all 48, but that set is 975 cameras. By the
    nearest route: 24 beside the couch route, 24 beside v3's, none beside v4's. The worst four (frame_00401 to 00404) stand 0.82 units
    from the nearest station.
  - Mechanism on the table, read from the trainer (`afterframe/recon/train_a2.py`, the pseudo step), NOT tested: every third step is a
    repaint, drawn in turn, so in a 2,000-step round each of the 16 to 48 repaints is visited 14 to 42 times and each of the 1,200 photos
    about 1.1 times.

## G7. Can photo steps repair the damage a guess model has at filmed cameras? (started 2026-11-14 17:05 EST; design `DESIGN_G7.md` 17:13, amendments 17:22, all before any G7 model; result filled 17:32 EST: NO, all three arms fail; label "plausible, unverified")
- **Why:** G6's damage file read again (entry above): against the FAITHFUL model the taught guess model is more than 1 dB worse at 213
  of 1,200 filmed cameras, the start guess model at 228 and 13 to 14 dB worse at frame_00438 to 00449.
- **Step 1, LOOK (job `g7_look`, queue id 20261114-220635-bfed44, 9.5 s, peak 1.6 GB; `bin/g7_look.py`; rows chosen by rule from the
  damage file before any picture; known answer: every render equals the damage file to 0.0000 dB):**
  - `runs/guess/owner_room4/g7_look/sheet_damage.jpg` (photo | faithful | start | taught | two error maps), looked at: frame_00440 in the
    START model is a grey veil over the whole picture (the black television is grey; 20.06 dB against 34.29); the taught model has no
    veil there (34.38). frame_00401 in the TAUGHT model has a veil over the upper left, the ceiling (25.50 against 28.97); frame_00682
    a band at the right edge and a small blob (33.31 against 36.97); frame_01007, 01250, 01290, 01461, 01598: mild, spread-out
    differences along edges; the control frame_01210 is mixed better and worse. Number and picture agree.
  - **In the real viewer, just beside the path** (`g7_look/sheet_beside.jpg`; poses 0.08 x the camera's scene depth to the side, free
    space read from the faithful model; layer off | first guess | taught, plain and marked; no failed request, no page error):
    beside frame_00401 (r 0.01) and frame_00682 (r 0.13) the taught bundle shows a whitish haze in the air, at the top left and as a
    blotch at the right edge; marked share 55 % and 53 % against 38 % and 39 % for the first guess bundle. Beside frame_00440 (r 0.00)
    the first guess bundle's veil is NOT visible: its picture is 30.80 dB from the faithful one (the taught bundle's: 30.18 dB;
    marked 30 % and 43 %). So that 14 dB loss hugs the filmed positions and is not what the viewer shows; the haze beside the couch
    route is.
- **Step 2, design and prediction BEFORE any G7 model:** `DESIGN_G7.md` (file time 17:13). Hypothesis: the visible damage is
  semi-transparent matter in free space that the repaints call for and too few photo steps contradict; a round whose photo steps go
  to the filmed cameras that got worse removes it and the taught views stay. Three arms from G6's taught model, 2,000 steps, seed 0,
  tracked code as is: U all photos + the 48 repaints (one more round of the same) · R the damaged list (213 photos) + the repaints ·
  P the damaged list, photos only. Measures: damage against the faithful model at all 1,200 cameras; the proxy at the 30 check
  poses; never-trained poses beside the filmed cameras against the faithful model's own picture (the only measure at poses no arm
  trained on); pictures. Predictions and the five-line pass rule are in the design, sections 4 and 5. Scripts: `bin/job_g7_repair.sh`,
  `bin/g7_measure.py`, `bin/g7_verdict.py`; the dry run prints nine steps and writes nothing. Independent review started 17:16,
  before any GPU time.
- **Independent review (one reviewer, 17:16 to 17:20, CPU only, `steps/REVIEW_G7.md`, verdict pass-with-fixes, NO blocker), before any
  GPU time:** every step runs as written (dry run, argument names, the 213-name train list with `--init-ckpt` and the repaint file,
  `teach damage` with one model, the repaint call, markers); nothing is written outside `g7_repair/`; the side-pose maths checked
  numerically on frame_00501; the verdict script ran on stub files and matches the design. Seven should-fix points, all taken:
  - **Amendment 1 to the design (17:22, before any G7 model):** the control U enters the rule (new line (f): at most half of U's
    count; the rule is applied to U too), because cameras picked for being bad look better after any further training · the side
    poses at 0.02 x depth are almost trained views for R and P and decide nothing; line (d) now reads on **measure 3c**: the 210
    filmed cameras OUTSIDE the list, within 0.5 units of a list camera, 0.3 to 1.0 dB below faithful in G6, PSNR against their photo
    (no step in R and P) · declared: P has 2,000 photo steps, U and R 1,334; one seed; the "other" cameras are training cameras ·
    corrected: 30 check poses; proxy limits 5.45 / 5.02 / 4.71 · said out loud: by my own predictions R fails line (a).
  - Scripts: the verdict prints NO VERDICT on a failed known answer, a non-finite value, a thin measure 3c or too many dropped side
    poses; `g7_measure.py` refuses any other output folder; a training must leave `ckpt.pt` and `config.json` before its step is marked.
  - **Amendment 2 (17:22, before any G7 model; reason: a synthetic run of the verdict script, no G7 data):** G6's own values plus
    0.2 dB of per-camera noise put 26 cameras across the 1 dB line, so line (b) is read against the control (at most 12 more newly
    damaged cameras than U); U's count is the churn baseline.
- **Job `g7_repair` (queue id 20261114-222334-286427, submitted 17:23:34, code d71e296; exit 0, wall 361 s, peak 10,446 MiB; steps:
  three trainings 55 / 43 / 49 s, damage 85 s, check renders 9 s, 90 check repaints 66 s, side poses and sheets 49 s).** GPU: 8,324 of
  10,800 s used. Known answer ok: G6's taught model rendered again at 30 cameras equals the stored file to 0.0000 dB.
- **Result (filled 17:32; `runs/guess/owner_room4/g7_repair/verdict.txt`, `verdict.json`, by `bin/g7_verdict.py`): ALL THREE ARMS FAIL
  the rule. Everything "plausible, unverified".**

  | | G6 taught (start) | U: one more round | R: photo steps on the list, repaints kept | P: the list, photos only |
  |---|---|---|---|---|
  | filmed cameras more than 1 dB below the faithful model (of 1,200) | 213 | 240 | **844** | **836** |
  | more than 2 dB below | 52 | 48 | 666 | 676 |
  | the 213 list cameras: still more than 1 dB below / change against G6 | 213 / - | 202 / +0.012 dB | 10 / +2.970 dB | 7 / +3.361 dB |
  | the 987 other cameras: change against G6 / newly more than 1 dB below | - | -0.042 dB / 38 | **-3.386 dB / 834** | **-3.477 dB / 829** |
  | measure 3c (210 cameras outside the list near a list camera; against their photo) | - | -0.039 dB | -0.833 dB | -0.803 dB |
  | proxy at the couch view / v3 / v4 (limits 5.45 / 5.02 / 4.71) | 4.74 / 4.36 / 4.10 | 4.33 / 4.33 / 3.93 | 4.43 / 4.36 / 3.88 | 7.62 / 5.64 / 4.64 |
  | never-trained check poses below the start guess model (of 27) | 26 | 26 | 27 | 22 |
  | side poses beside the LIST cameras, 0.02 x depth (against the faithful picture) | 33.858 dB | -0.399 | +0.548 | +0.706 |
  | the same at 0.08 x depth (where the viewer shows the guess in full) | 33.105 dB | -0.206 | +0.097 | +0.242 |
  | side poses beside the OTHER cameras, 0.02 x depth | 35.895 dB | -0.267 | -4.345 | -4.510 |

  Rule lines: U fails (a) (240 against 106). R fails (a), (b), (d), (f) and passes (c). P fails all five.
- **Prediction against outcome: nearly everything OUTSIDE.** I predicted R would leave 110 to 180 cameras damaged and cost the others at
  most 0.3 dB; it left 844 and cost the others 3.4 dB. I predicted P at 20 to 90; it left 836. The list gains (+2.97, +3.36 dB) are
  ABOVE the predicted ranges. U: 240 against the predicted 190 to 230; couch proxy 4.33 against 4.4 to 5.0. Inside: U's mean against
  faithful (-0.227), R's side poses at 0.02 (+0.548). I did not foresee how fast this model forgets a camera it is not shown.
- **Pictures looked at (three sheets, `runs/guess/owner_room4/g7_repair/`):**
  - `sheet_views.jpg` (saved views; faithful | start | G6 | U | R | P): the couch is a clean sectional couch in G6, U and R, the three
    alike; in P it is blurred and streaky again (its proxy says 7.62). v3 and v4 are clean in every model, P a little smeared at the edge.
  - `sheet_damage.jpg` (photo | faithful | G6 | U | R | P at the photo's own size): the list cameras frame_00401, 00682, 01007 look
    alike in every column, and R and P score ABOVE the faithful model there (frame_00401: faithful 28.97, G6 25.50, U 27.20, R 35.97,
    P 34.10 dB): the photos were learnt by heart. The control frame_01210, not in the list: R 24.46 and P 25.20 dB against 32.37, and
    the picture has dark smoky streaks over the wall and the clock. Number and picture agree.
  - `sheet_beside.jpg` (the three beside-the-path poses; faithful | G6 | U | R | P): the white blotches at the right edge beside
    frame_00682 are still there in R and P (27.74 dB against the faithful picture in G6, 29.05 in R, 28.37 in P); beside frame_00401,
    a list camera that R repaired to 35.97 dB at its own pose, R is WORSE than G6 a quarter of a unit to the side (28.46 against 30.11).
- **Reading.** (1) One more round of the same does not repair: 202 of the 213 cameras stay damaged, so the damaged set is a property of
  the recipe, not noise. (2) This model forgets fast: 2,000 steps without a camera's photo cost that camera 3.4 dB on average. (3) The
  repaints must stay in training: without them the couch comes apart (4.74 to 7.62). (4) Photo steps on the damaged cameras repair
  THOSE POSES and little else: +3 dB at the trained pose, +0.5 dB three frame steps to the side, +0.1 dB where the viewer shows the
  guess. So the hypothesis is not supported: more photo visits do not clear the haze, they fit the photo. (5) It also weakens the
  number this step started from: PSNR at filmed poses moves by 3 dB while the picture beside them does not, and the first guess
  model's 14 dB veil did not show beside the path either. "213 damaged cameras" is a statement about the trained poses; what the
  viewer shows is the haze seen in the screenshots, which no number here measures against truth.
- **Decision (rule fixed before data):** photo-focus repair is ABANDONED; no sampler switch is built; the taught bundle stays as it is.
  Next idea, from reading (4): a rule in SPACE instead of more photo visits. A guess may add matter only where no filmed camera saw
  empty space: remove the guess model's pieces that lie in front of the faithful model's surface as seen from the filmed cameras
  (no training), then measure the same things.
- **Added 17:36, a lookup of results that already existed (no new render): what do REAL photos beside the path say?** Fold leave4 has
  112 held-out views in the gaps of the filmed path, the zone where the viewer blends a guess in (`runs/guess/owner_room4/g4_route/report/report.md`,
  frozen evaluator). Against the plain model there: the route guess model +0.138 dB raw (+0.098 colour-fitted), the first guess model
  +0.309 dB raw (+0.239); route against first guess -0.171 dB. On the 86 held-out on-path views: -0.097 and -0.188 dB (never shown:
  the viewer shows the faithful picture there). So where photos exist beside the path, a guess model is NOT worse than the plain model,
  and teaching routes cost 0.17 dB there, inside this room's seed noise (0.13 to 0.29 dB). The haze in the screenshots is real to
  the eye; its size against photos is small. For scale, the repaint on rest is -1.955 dB [-2.961, -1.353] at the same 112 views.
- **Order of the next steps changed by that lookup:** first the repaint on rest at gap views (a measured 2 dB hazard in a merged
  switch), then the rule in space (G8), whose expected size against photos is under 0.2 dB.

## G2b. What the viewer SHOWS beside the path with repaint on rest (loop iteration after G7; design `DESIGN_G2B.md` 17:40, before any blended picture or score; scored 17:45 to 17:49; verdict 17:50; viewer change 17:55 to 18:10; one room, one fold, one seed; label "plausible, unverified")

- **Question.** G2 scored the repaint ALONE at the 112 gap views (-1.955 dB against the plain model). The viewer does not show the repaint
  alone there: it shows r F + (1 - r) P, r = the reliability at the camera position. Is that shown picture worse than the plain picture, and
  than the guess layer without the repaint? Would "repaint only where r = 0" be better?
- **Arms** (files built on the CPU from G2's stored pictures by `bin/g2b_blend.py`; no photo read, no new render): `Ffile` = F ·
  `blendG` = r F + (1 - r) G · `blendP` = r F + (1 - r) P (the viewer's rule until today) · `fixP` = P where r = 0, else blendG (the
  candidate). 137 views: the 112 gap views (r = 1 at 40, 0 < r < 1 at 48, r = 0 at 24) and the 25 off-path views with 0 < r < 1.
- **Deviation from the design.** The design said "scored on the CPU". Measured: about 20 s per view on the CPU, and a first try on two
  views was REFUSED by the evaluator ("image list differs from the scene's test list": it scores a fold's whole list or a prefix it
  knows). Scored on the GPU instead as one queue job `g2b_score` (frozen evaluator bb660df from `.pq/wt/pin-eval-b`, 137 views, 208 s
  inside, queue wall 214.71 s, peak 2,056 MiB). My own CPU process was stopped by its PID. Known answer K3 therefore compares GPU with
  GPU (exactly 0), not CPU with GPU as written.
- **Known answers, all passed:** K1 the plain picture as a file against the stored live arm: largest gap 0.0155 dB (limit 0.02) · K2 the
  four arms at the 40 views with r = 1: identical · K3 `blendP` at the 24 gap views with r = 0 against G2's stored repaint: 0.00000 dB.
- **Result** (mean of paired per-view differences [block bootstrap 95 %]; PSNR raw | colour-fitted | LPIPS colour-fitted; `verdict.txt`):
  - shown with repaint on rest against the plain picture, 112 gap views: **-0.394 dB [-0.796, -0.014]** | -0.174 [-0.426, +0.005] |
    +0.0017 [+0.0003, +0.0041]. Not the -1.955 dB of the repaint alone: the blend takes most of it away.
  - guess layer WITHOUT the repaint against the plain picture, same views: +0.182 dB [-0.055, +0.363] | +0.213 | -0.0030 [-0.0042, -0.0009].
  - repaint blended in against not blended in (blendP - blendG), same views: -0.576 dB [-1.033, -0.129] | -0.387 [-0.677, -0.194] |
    +0.0047 [+0.0028, +0.0064]; at the 24 gap views with r = 0: -1.485 dB [-3.180, -1.196] | -0.658 | +0.0094.
  - the candidate against today's rule (fixP - blendP): 48 gap views with 0 < r < 1 **+0.602 dB [+0.144, +1.162]** | +0.573
    [+0.400, +0.807] | -0.0063 [-0.0081, -0.0048]; 25 off-path views with 0 < r < 1 **-0.129 dB [-0.445, -0.050]** | -0.260
    [-0.865, -0.109] | +0.0179 [+0.0164, +0.0241] (two time blocks only).
  - levels at the 112 gap views (raw / colour-fitted / LPIPS): plain 30.26 / 31.16 / 0.2011 · guess blend 30.44 / 31.38 / 0.1982 ·
    repaint blend 29.86 / 30.99 / 0.2029 · candidate 30.12 / 31.23 / 0.2002.
- **Predictions (section 4 of the design):** six of eight inside (the three raw-PSNR ones at gap views, the guess blend, both off-path
  ones). OUTSIDE: LPIPS of the repaint blend at gap views +0.0017 against a predicted +0.005 to +0.02 (the blend hurts less to the eye
  than predicted); the 24 gap views with r = 0 at -1.007 dB against -3.5 to -1.5 (milder than predicted).
- **The rule of section 5 fired.** On the 73 views the change alters: fixP - blendP raw PSNR **+0.351 dB [+0.014, +0.963]** (interval
  above 0), colour-fitted LPIPS +0.0020 [-0.0066, +0.0108] (not wholly above 0) -> "change the viewer: repaint only where r = 0".
- **How fragile, looked for afterwards** (`bin/g2b_robust.py`, `robust.txt`; post hoc, the rule is not re-decided): the lower bound is
  above 0 with each of 20 bootstrap seeds (+0.002 to +0.032) and with 200,000 resamples ([+0.015, +0.978], 1.9 % of resampled means at or
  below 0; stratified by view kind [+0.058, +0.761]); leaving out any one time block keeps the mean between +0.256 and +0.515. BUT the
  median difference is -0.010 dB and the candidate is better at only 31 of the 73 views (25 of 48 gap, 6 of 25 off-path): a minority of
  views with large gains carries the mean. One gap block of 18 views goes the other way in raw PSNR (-0.148 dB; colour-fitted +0.347).
- **What separates help from harm is how good the plain picture already is, not the reliability value.** The repaint's effect per view
  (blendP - blendG, 97 views = the 73 plus the 24 gap views at r = 0) by the plain model's raw PSNR at the view: below 24 dB (15 views,
  all off-path) +0.296 dB, LPIPS -0.0211, repaint better at 14 of 15 · 24 to 27 dB (17) -0.395 dB, better at 5 · 27 to 29 dB (21)
  -0.962 dB, better at 5 · 29 to 31 dB (25) -0.744 dB, better at 12 · above 31 dB (19) -1.064 dB, better at 5. At the SAME reliability
  band the plain model scores 30.28 dB at the gap views (kappa 0.025 to 0.074) and 22.71 dB at the off-path views (kappa 0.045 to
  0.075): the reliability value is computed from the camera position alone and does not know this.
- **Pictures looked at.** `sheet_gap.jpg` (photo | plain | guess blend | repaint blend | repaint alone | candidate; three largest losses,
  three largest gains): at thumbnail size the columns look alike. `sheet_zoom.jpg` (native-pixel crops with a map of where the repaint
  blend is further from the photo than the guess blend): at two gap views of the kitchen island (frame_00901 / 00902; plain 31.46, guess
  blend 32.95, repaint blend 29.82 dB) the repaint adds error along nearly every object edge and nothing obvious to the eye; at the
  off-path view frame_01369 (r 0.02; plain 16.83, guess blend 17.09, repaint blend 17.62 dB) the plain and guess pictures are a smear
  with faint traces of the wall clock, and the repaint blend is a clean wall with window and plant in which the CLOCK IS GONE and a
  small wall plate that is not in the photo is painted. It scores higher. Number and picture agree on the gap views; at the off-path
  view the higher score belongs to a cleaner picture with an invented wall.
- **Viewer change** (branch `guess-repaint-zero`, 4ea4082; `viewer/src/guess.ts`): with `?repaint=1` a repaint is asked for and shown
  only where r = 0; in the band the HUD says "AI repaint: on, not used this close to the filmed path (showing the guess model)";
  `?repaint=band` keeps the first rule for comparison. `tsc` clean; 28 tests of `tests/test_guess_repaint_eval.py` passed in the
  worktree (a docstring note in the scoring tool says its share table describes the first rule).
- **Browser check** (`steps/G2B_scratch/t_g2b.mjs`, real bundles, the service's own FAKE mode, no GPU; expectations written before the
  first run): on the viewer BEFORE the change 9 of 24 checks (a POST after rest at r 0.13, 0.013 and 0.98); AFTER the change 25 of 25:
  in the band no POST in 9 s at rest and the shown picture equals the picture with the repaint switched off (0/255; null 0/255; equal
  to a page without `?repaint` 0/255) · at r = 0 (kappa 0.0766 beside the path, and the couch view) one POST each and the repaint shown ·
  r pinned at 0.000001: dropped, no POST; pinned at 0: asked for again · on a filmed camera nothing · `?repaint=band` in the band: one
  POST, shown · the service's own count 5 = the 5 expected. Screenshot looked at (`green/A_band.png`: the band beside frame_00682,
  53 % marked, the new HUD line).
- **Independent review** (a fresh reviewer with its own code; `steps/REVIEW_G2B.md`): PASS-WITH-FIXES, then MERGE
  on the fix commit. It rebuilt 12 views in all four arms (48 pictures) byte-identical to the scored files, recomputed the rule's two
  numbers (+0.3514 dB with lower bounds +0.002 and +0.022 on its two seeds; LPIPS +0.0020 [-0.0068, +0.0110]), found the same views and
  masks in every arm and no photo in any arm, and found the code's rule equal to the design's. Its own browser probe (key R, layer off
  and on, window resize, reliability pinned at 0.5, 1, 0.0001 and 0) passed 21 of 22, the one miss being its own baseline read. Fixes
  taken: the code comment now gives the median, the 31 of 73, the two groups that disagree and the caveat at reliability 0; a readout
  nit the new rule made visible (resting in the band with the service down said "service not running") is fixed, red first (the
  extended check 27 of 28, then 28 of 28). Its caveats stand: the design file is not in git, so only file times show it was written
  before the scores (17:40:42 against 17:48:47); and nothing here shows that the repaint helps at reliability 0 on this fold, where it
  is still shown: the switch stays an experiment.
- **Merged** by the merge protocol (main = 01dc23e; commits 4ea4082, 877e640, 01dc23e; the 28 tests of `tests/test_guess_repaint_eval.py`
  passed in the worktree, `tsc` clean, import and refusal smokes passed, seals unchanged). The same browser check against the owner's
  live viewer after the merge: 28 of 28. Not run with the real repaint service: at reliability 0 nothing changed, and in the band the
  picture is now exactly the one without the switch (0 of 255).

## G2c. A repaint gate that reads the picture, not the camera position (loop iteration after G2b; design `DESIGN_G2C.md` 18:20 to 18:21 with Amendment 1, before any predictor value; fitted 18:23; viewer gate on a branch; real-service check 18:32 to 18:34; recorded 18:45; NOT merged; one room, one fold, one seed; label "plausible, unverified")

- **Question.** G2b: the repaint helps where the guess picture is poor and hurts where it is good, and the reliability value (camera
  position only) cannot tell which. Is there a quantity the viewer can compute WITHOUT a photo that tells, and does a gate on it beat
  today's rule (always repaint where the reliability is 0) on time blocks it was not fitted on?
- **Design and rule, before data** (`.pq/pq-20261114-guess/DESIGN_G2C.md`: first clock read of the step 18:19:56, Amendment 1 18:21:28,
  fitting script 18:23:17, first result file 18:23:48; the design is not in git, so only file times show the order). Fold leave4, the
  199 test views with r = 0 (175 off-path in 6 time blocks, 24 gap in 3), pictures and scores already on disk: no render, no score, no
  GPU. Quantities: **q1 = mean |P - G|** over the 8-bit colours, of 255 (how much the repaint changes the guess picture; primary) ·
  q2 = mean |G - F| (how far the guess picture is from the faithful one) · kappa (camera position only; the baseline) · a null, q1
  shuffled among the views. Gate "repaint if q >= t", t chosen on the OTHER time blocks and applied to the held-out one; paired block
  bootstrap over the 9 blocks. Rule: build the gate only if it beats today (raw PSNR interval above 0, LPIPS and colour-fitted PSNR not
  wholly worse) AND beats "never repaint" (Amendment 1: otherwise a gate could pass by learning to withhold almost always) AND the
  null does not win.
- **Known answers.** K1 the two score roots agree at the 24 gap views (largest gap 0.00000 dB). K2 the stored G2 aggregates come out
  again (+0.0693 dB raw, +0.4190 dB colour-fitted, LPIPS -0.0063). K3 the fitting code: given the true effect as the quantity it
  reaches the oracle's +0.266 dB; given the shuffled q1 its gain over the better simple rule is -0.111 dB [-0.164, -0.051]. K4 FAILED
  (my marked share against the stored one: mean gap 0.0259, limit 0.01): by Amendment 1 the marked share was dropped as a quantity
  and nothing rests on it.
- **Result** (`runs/guess/owner_room4/g2c_gate/verdict.txt`; 199 views; mean of paired differences against TODAY, block bootstrap 95 %):

  | rule where r = 0 | raw PSNR | colour-fitted PSNR | LPIPS (lower is better) |
  |---|---|---|---|
  | never repaint | +0.092 dB [-0.164, +0.583] | -0.326 dB [-0.592, +0.071] | +0.0039 [-0.0040, +0.0111] |
  | **gate on q1**, out of sample | **+0.245 dB [+0.051, +0.640]** | +0.014 dB [-0.121, +0.229] | -0.0000 [-0.0037, +0.0048] |
  | gate on q2, out of sample | +0.244 dB [+0.052, +0.641] | +0.069 dB [-0.010, +0.255] | +0.0010 [-0.0023, +0.0054] |
  | gate on kappa, out of sample | +0.122 dB [-0.083, +0.507] | -0.164 dB [-0.341, +0.124] | +0.0045 [-0.0004, +0.0096] |
  | oracle (per view the better of the two) | +0.266 dB [+0.076, +0.657] | +0.046 dB [-0.043, +0.235] | -0.0005 [-0.0039, +0.0040] |

  The gate on q1 against "never repaint": +0.153 dB [+0.042, +0.241] raw, +0.340 dB [+0.076, +0.595] colour-fitted, LPIPS -0.0039
  [-0.0098, +0.0027]. The repaint is closer to the photo than the guess picture at 122 of 199 views (off-path 122 of 175, gap 0 of
  24). q1 at the gap views 4.29 to 5.02 of 255 (median 4.78), at the off-path views 4.96 to 12.52 (median 10.13); a resize alone
  gives 0.15 to 0.19. Spearman of q1 with the repaint's effect +0.744, area under the curve 0.943 (q2 0.850, kappa 0.608). The gate
  withholds the repaint at 84 of 199 views (24 of 24 gap, 60 of 175 off-path); its line is 6.79 in 7 of the 9 fits (6.76 and 8.50 in
  the other two) and 6.791 on all views. **The rule fired: build the gate "where r = 0, show the repaint only if it changes the
  picture by at least 6.79 of 255".**
- **Predictions:** 10 of 13 inside. Outside: the Spearman (+0.744 against +0.2 to +0.6) and the area under the curve (0.943 against
  0.60 to 0.80), both better than I predicted, and the oracle's ceiling (+0.266 dB against +0.5 to +1.0): there is less to win here
  than I thought, and the gate takes nearly all of it.
- **What the gain is made of** (post hoc, `g2c_gate/robust.txt`). The 24 gap views, all withheld: the repaint there is 1.485 dB worse
  in raw PSNR (LPIPS +0.0094) than a guess picture that already scores 28.32 dB. The 60 off-path views withheld: raw -0.219 dB but
  colour-fitted +0.215 dB and LPIPS -0.0036 (guess picture 21.44 dB): there the gate gives up a small perceptual gain for a raw
  one. The 115 off-path views where the repaint is shown: +0.264 dB raw, +0.589 dB colour-fitted, LPIPS -0.0067 (guess picture
  15.59 dB). **On the 175 off-path views ALONE the gate is not better than today:** +0.075 dB [-0.002, +0.229] raw, -0.074 dB
  [-0.200, +0.004] colour-fitted, LPIPS +0.0012 [-0.0022, +0.0067]. q1 tells "closer in raw PSNR" (0.943) and "closer in
  colour-fitted PSNR" (0.881) and does NOT tell "closer in LPIPS" (0.528). Spearman of q1 with the guess picture's own PSNR -0.760:
  a large change goes with a poor picture, the mechanism the design expected.
- **Attempts to break it** (post hoc). 20 bootstrap seeds: lower bound +0.043 to +0.052, above 0 in all 20. Each time block left
  out of the evaluation: +0.139 to +0.307. A fixed line anywhere from 6.5 to 9.0 gives +0.24 to +0.26 in sample; 5.0 gives +0.172,
  5.5 +0.214. Independent review (`.pq/pq-20261114-guess/steps/REVIEW_G2C.md`, PASS-WITH-FIXES): q1 recomputed from the picture
  files at 30 views, identical; the show flags identical; fitted without the held-out block AND its neighbours +0.239 dB [+0.042,
  +0.644]; off-path views split in halves, fitted on one half and tested on the other, +0.049 [-0.016, +0.129] and +0.112 [0.000,
  +0.593], pooled +0.080 [+0.003, +0.229] with colour-fitted -0.069 [-0.173, -0.000]. Its judgement: defensible because the pre-set
  rule fired and the gate is cheap and reversible, and a narrow win made mostly of the 24 gap views.
- **Pictures looked at** (`runs/guess/owner_room4/g2c_gate/sheet_gate.jpg`, chosen by rule: the three lowest and the three highest
  q1). Lowest (gap views at the kitchen island): all four pictures look alike and the repaint is 3.1 to 3.2 dB below the guess
  picture: withheld, and the eye agrees. Highest (off-path): the guess picture is a smear, the repaint is a clean room that is not
  this room (a purple table, another floor) and scores +0.21 to +0.26 dB higher: shown. The number rewards "less smeared", not "true".
- **The gate in the viewer, on a branch, NOT merged** (`guess-repaint-gate` 3cf703f, `viewer/src/guess.ts`, 47 lines added, 8
  removed). The request is made as before; the answer is shown only if its mean change against the posted picture is at least 6.79;
  otherwise the guess model stays and the readout says "AI repaint not shown: it would change this picture by only X of 255 (shown
  from 6.79 up; showing the guess model)". `&repaint_min=X` moves the line (0 = no gate); `&repaint=band` is untouched. `tsc` clean.
  Browser check `.pq/pq-20261114-guess/steps/G2C_scratch/t_g2c.mjs` (real bundles, the service's fake modes): 6 of 20 on the viewer
  before the change, 20 of 20 on the branch (a fake that inverts the picture reads 115.9, a resize alone 0.448). Review: no viewer
  defect; two small notes open (after a withheld answer, keys R or G off and on do not ask again; `repaint_min` of -1 or Infinity
  silently means 6.79).
- **Real service, real viewer** (predictions `.pq/pq-20261114-guess/steps/G2C_real_predictions.md` at 18:32:22, before the service
  was started; one queue job, 71 s, peak 10,442 MiB; results and screenshots `steps/G2C_scratch/real/`). Start bundle at the
  couch view 12.12 -> shown (predicted 8.5 to 12.5: inside) · start bundle beside frame_00440 5.47 -> withheld (predicted 4.0 to 5.6:
  inside) · taught bundle at the couch view 6.48 -> withheld (predicted 4.0 to 5.6: OUTSIDE, on the predicted side of the line)
  · taught bundle beside frame_00440 5.75 -> withheld (just outside) · the fifth view was my probe's fault (it landed inside the
  band, so no request was made). The stop fixed beforehand (the first two on the wrong side of the line) did not fire.
- **Why it is not merged: the browser does not read what the batch route reads.** At the same pose and model the batch route (G6,
  `teach/g6/result.json`, the view itself) gave 10.42 and 4.74; the browser gives 12.12 and 6.48: +1.70 and +1.74 of 255.
  Both routes compare lossless pictures at the service's work size, so the difference is most likely in the picture the browser
  draws (its own renderer against the trainer's): read from the code, not tested. The line 6.79 was fitted in the batch route's
  units. Taken into the browser as it is, it sits near 5.1 in batch units, and the views it exists for (gap views: 4.29 to 5.02
  in batch units, so about 6.0 to 6.7 in the browser) would stay below it by less than 0.1 at the top of their range (still withheld, with no margin left). Two pairs at one pose are not a
  conversion. Correction to the prediction file: it called 10.42 and 4.74 "the mean over nine poses"; they are the values at the
  view itself (the nine other poses average 10.00 and 5.26).
- **At the owner's couch view the picture and the gate disagree.** On the taught bundle the gate withholds the repaint there
  (6.48); with the gate off (`&repaint_min=0`; `real/V2.png` and `real/V2all.png` looked at side by side) the repaint is the crisper
  picture: cleaner cushions, a straighter table edge. No photo exists there, so neither is known to be closer to the room. The
  taught model was trained on repaints, so a fresh repaint changes it little for a reason that has nothing to do with being right
  (the design's section 8 said this could happen). The fold has no taught model, so nothing here tests the gate on one.
- **Decision.** The gate does what the rule asked on the fold, the review reproduces it and the viewer code does what it says. It is
  NOT merged: its line is in the wrong units for the browser. The viewer on main is unchanged (repaint only where r = 0). GPU: 71 s
  for the real-service check, everything else on the CPU; the run has used 8,610 of 10,800 s.
- **Next.** Put the line in the browser's units: the same views through both routes (about a dozen poses from just outside the band
  to far away, the start and the taught bundle), with the conversion rule and the scatter that would forbid a conversion fixed
  before the data; then merge with the converted line, or drop the gate.

## G2d. The gate's line in the browser's own units (loop iteration after G2c; design `DESIGN_G2D.md` 18:56, two amendments by 18:58, all before any value; one real-service session 19:00 to 19:03; recorded 19:08; NOT merged by the pre-set rule: the small-window check failed; label "plausible, unverified")

- **Question.** G2c's gate was held back because at one view the browser read about 1.7 of 255 more than the batch route. What browser
  reading corresponds to the fold's line 6.791, is the correspondence tight enough to carry the gate, and does the reading depend on
  the size of the window?
- **Design and rule, before data** (`.pq/pq-20261114-guess/DESIGN_G2D.md`, 18:56:45; amendments 18:57:14 and 18:58:06 on the camera
  check only; not in git, so file times show the order). One session of the real repaint service; the batch side is what G6 and the
  fold already stored. Four parts: **K** six stored G6 renders through the service · **A** 40 of the fold's own pictures (all 24 gap
  views, 16 off-path) through the service · **B** the browser at G6's 30 check stations on the start and the taught bundle, window
  1280 x 720 · **S** 12 of those stations at 1024, 1920 and 2560 wide. Rule: merge with the converted line only if K holds, A's
  residual SD is at most 0.30, B has at least 40 pairs with a residual SD of at most 0.59 (a third of the room between the line and
  the highest gap view) and each bundle's mean residual within 0.40, AND at each other window size the mean |difference| to 1280 x 720
  is at most 0.30. Written at the same time, before any value, prompted by G2c's couch observation and so post hoc with respect to
  G2c: **the gate may withhold only where kappa <= 0.373**, the largest kappa among the 199 fold views it was fitted and tested on;
  beyond that the viewer keeps today's rule (the couch view, 0.697, lies beyond).
- **Known answers.** Every station camera has no roll (rebuilt from its yaw and pitch to 3e-15; from the four-decimal text the viewer
  receives to 2.2e-04). The service gives the stored value at all six renders (0.00000 apart) and the stored repaint itself
  (0.00000): the service IS the batch route, and it is deterministic. My own reading from the saved files equals the viewer's
  (0.00000). Every posted picture shows the stored view (lowest thumbnail correlation 0.868; none dropped). The probe
  was run against the stand-in service first (no GPU).
- **Result** (`runs/guess/owner_room4/g2d_calib/verdict.txt`).
  - **A:** the fold's pictures through the service give the stored q1 (brought back to 957 x 537: within 0.0000; on the service's own grid
    -0.0031 on average, residual SD 0.0037). Batch units and service units are the same; the line there is 6.788.
  - **B:** 56 pairs, 28 per bundle (4 of the 60 stand on the filmed path, where no repaint is asked for). Browser minus stored:
    mean +0.931 (SD 0.516, -1.07 to +2.03); start +0.942, taught +0.920; around the couch view +1.26 / +1.30,
    at the two step-back views +0.88 / +0.70 and +0.65 / +0.72. Least squares w = 0.557 + 1.063 b, residual SD 0.503
    (limit 0.59), mean residuals -0.066 and +0.066: holds. **Line in the browser's units: 7.77.** 55 of 56 pairs fall on the
    same side of the two lines.
  - **S:** 11 stations with a reading (the twelfth stands on the path). Against 1280 x 720: 1920 wide -0.052 (mean |difference|
    0.137), 2560 wide +0.102 (0.164): inside the bound. **1024 wide +0.539 (0.539): outside.** At a
    window of 1024 x 576 the viewer posts the picture as drawn; at larger windows it posts an area average, and the repaint changes
    the averaged picture less.
  - **Rule: step 4 fails alone -> NOT merged.** By the bound I set, one line does not hold for every window.
- **Predictions:** 11 of 17 inside. Outside: the service's grid adds nothing (-0.003 against 0.0 to +0.5); the browser's offset is smaller
  than I thought (+0.93 against +1.2 to +2.2, so the line is 7.77, not 8.0 to 9.3); the reading does not keep falling as the window
  grows (-0.05 at 1920 against -1.0 to -0.1). The one view I had extrapolated from, the couch, sits near the top of the offsets (+1.69 and +1.74; the largest of all is +2.03, taught bundle at v1_side_m; the mean is +0.93).
- **Post hoc, no rule attached** (`g2d_calib/posthoc.txt`). No station changes side of the line 7.77 at any window size (0 of 11 at each
  of the three). The 26 pairs at or below the highest gap view (5.02) read 4.53 to 6.95 in the browser (room to the line 0.82); the
  10 pairs at 8.0 or more read 8.88 to 12.29. The offset grows with the distance from the filmed path: inside the gate's scope
  (kappa <= 0.373, 42 pairs) +0.723 and the line would be 7.42 (residual SD 0.383); beyond it (14 pairs) +1.554. G2c's two couch
  readings repeat (12.11 and 6.47 against 12.12 and 6.48). So the bound of step 4 was tighter than the decision needs; I may not
  loosen it after the number, and the gate stays unmerged in this step.
- **Pictures looked at** (`g2d_calib/sheet_crops.png`: the stored batch render beside what the browser posted at 1024, 1280 and 2560
  wide, 1:1 centre crops, four stations). The same view each time. The browser's picture is softer and a little brighter, and framed
  a few pixels differently; a smear is a smear in both; the three window sizes look alike to the eye. That agrees with the numbers:
  another renderer, not another view.
- **What stands.** The cause of G2c's mismatch is measured: the service equals the batch tool exactly and the browser's own picture is
  what differs. The line in the browser's units is 7.77. The gate branch is unchanged (`guess-repaint-gate` 3cf703f; it has no scope by
  kappa yet). The viewer on main is unchanged. GPU: 178 s (one service job, peak 10,446 MiB); the run has used 8,788 of 10,800 s.
- **Next.** One last step for the gate, then the close-out: a confirmation on readings not yet taken, judged on DECISIONS (the side of
  the line), written before the data: the taught bundle, window sizes not yet measured, the stations not used in part S; the gate's
  domain = kappa <= 0.373 and a drawing buffer at least 1.25 times the service's work size. Then merge with the line 7.77 and that
  domain, or drop the gate.

## G2e. The gate's last step: a confirmation judged on decisions, then the merge (loop iteration after G2d; design `DESIGN_G2E.md` 19:12, before any reading; one real-service session 19:12 to 19:15; implemented, reviewed and merged by 19:25; recorded 19:27; MERGED with a stated domain; label "plausible, unverified")

- **Question.** G2d left the gate unmerged: the conversion to the browser's units was tight (line 7.77), but the reading was 0.54 higher
  in a 1024-wide window, outside a bound I had set by feel. Does the gate, with a stated domain, make the same DECISIONS at window
  sizes not yet measured?
- **Design and rule, before any reading** (`.pq/pq-20261114-guess/DESIGN_G2E.md`, 19:12:28; data 19:14:57; file times, not in git).
  The gate as it would be merged: line 7.77; it may withhold only where **kappa <= 0.373** (the fold's tested range) AND the
  **drawing buffer's long side is at least 1.25 times the service's work size** (1280 for 1024: the smallest size G2d found stable);
  outside that domain the viewer keeps repainting and says nothing about a gate. Data: both bundles at the 18 stations kept out of
  G2d's window check, at 1600 x 900 and 3840 x 2160 (17 stations have a reading: 34 readings per size); reference: the same at
  1280 x 720 from G2d. Rule, on the side of the line: D1 every reading whose stored batch value is at or below 5.02 (the views the
  gate exists for) is below it · D2 every reading whose stored value is 9.0 or more is at or above it · D3 at least 31 of 34 on
  the same side as at 1280 wide. All three at both sizes -> implement and merge; any fails -> the gate is dropped.
- **Result** (`runs/guess/owner_room4/g2e_confirm/verdict.txt`; one service job, 134 GPU-s).

  | window | D1 | D2 | D3 | reading against 1280 wide (no rule) |
  |---|---|---|---|---|
  | 1600 x 900 | 15 of 15 | 6 of 6 | 34 of 34 | mean -0.029, mean \|difference\| 0.066 |
  | 3840 x 2160 | 15 of 15 | 6 of 6 | 33 of 34 | mean +0.324, mean \|difference\| 0.399 |

  **The rule holds at both sizes.** The one reading that changed side is the taught bundle at v1_turn_m (7.14 at 1280 wide, 9.38 at
  3840): kappa 0.697, outside the gate's domain. Inside the domain all 26 readings fall on the same side at both sizes.
- **What did not go as predicted:** 6 of 8 inside; both misses are the size of the drift at 3840 wide (mean +0.32 and mean |difference|
  0.40 against at most 0.25; one reading moved by +2.24). "Stable from 1280 wide up" (G2d: 1920 and 2560) does not carry to
  3840: the reading runs about 0.3 high there. The room that is left: the highest reading of a view the gate exists for is
  6.38 at 1600 wide and 7.33 at 3840 wide (line 7.77; inside the domain 6.05 and 7.01). If such a view crossed the line on a
  denser display, the gate would show a repaint it meant to withhold, which is what the viewer did before the gate.
- **Pictures looked at.** `g2e_confirm/sheet_sizes.png`: what the browser posted at 1280, 1600 and 3840 wide, three stations: alike
  to the eye. On the live viewer after the merge (`.pq/pq-20261114-guess/steps/G2E_scratch/live_near.png`): beside frame_00440 the
  room is clear, and the readout says "AI repaint not shown: it would change this picture by only 0.0 of 255 (shown from 7.77 up;
  showing the guess model)" (stand-in service); at the couch view the repaint is shown and nothing is said about a gate.
- **Implemented by an executor that did not design it** (`viewer/src/guess.ts`, 64 lines added, 12 removed against the old main; commit
  6ebc94b on top of 3cf703f): `REPAINT_MIN_CHANGE = 7.77`, `REPAINT_GATE_KAPPA = 0.373`, `REPAINT_GATE_BUFFER = 1.25`; the gate
  withholds only inside the domain, both conditions read at the moment the picture is captured; `repaint.state().gate` says which
  case the last answer was ("on", "off: far from the filmed path", "off: small window", "off: repaint_min=0", "off: band"); after
  a withheld answer, keys R or G off and on ask the service again; `&repaint_min=X` still moves the line (0 = show every repaint).
  Browser check `.pq/pq-20261114-guess/steps/G2E_scratch/t_g2e.mjs` (stand-in service): **10 of 21 before the change, 21 of 21
  after**; tsc clean.
- **Independent review** (`.pq/pq-20261114-guess/steps/REVIEW_G2E.md`): **MERGE.** D1 to D3 recomputed with its own code, identical;
  the design's file time precedes the data's; the code matches the design (no path withholds outside the domain; a stale capture
  cannot be judged; kappa that is not a number gives "off"); tsc 0 and the check 21 of 21 on its own run; its own probes: key G
  off and on at a withheld pose asks again, the far pose ends "shown" on the branch and on main alike, a resize to 1024 x 576 gives
  "off: small window". Minor, left as it is: `state().gate` keeps the last answer's label while the pose moves.
- **Merged** by the merge protocol (main = 6ebc94b, fast-forward; tsc 0 on my own run; import and refusal smokes passed). The same
  check against the owner's LIVE viewer after the merge: **21 of 21**.
- **What must be said with it** (the reviewer's list, adopted): the line is a linear conversion (residual SD 0.50) of 6.79 from one
  fold, one room and the first guess model, where the gate was worth +0.245 dB [+0.051, +0.640], mostly at 24 views in gaps of the
  filmed path · it acts only inside its domain · it was read at 1280, 1600 and 3840 wide, pixel ratio 1, one aspect, and 3840 runs
  about 0.3 high · the stations that fitted the line were used again here, and nothing was checked against photos on the taught
  bundle. The kappa scope was added after G2c's couch observation: post hoc with respect to G2c.
- **GPU:** 134 s; the run has used 8,922 of 10,800 s.
- **Next:** the close-out of the guess run (what was built, what is merged, what failed, what was not done), in a fresh session.

## X14 run. The stereo-depth adequacy check is run (owner, 2026-11-14 about 20:00 EST: "Run the stereo-depth adequacy check from footage already on disk"; this entry written 20:06 EST, before any stereo depth map exists; the job cancelled at 04:03 never started)
- **Question** (unchanged from X14, and from `OFFPATH_CAUSES.md` section 8 item 2): is depth from multi-view stereo on the 344 training photos
  of fold leave4 good enough, at the training cameras, to carry real photo pixels to other views?
- **Job** (the prepared one, nothing changed): COLMAP 4.2.1 `patch_match_stereo` on `runs/investigate/8-mvs/workspace`, geometric consistency
  on, largest image side 640, source lists `angle3` (12 training photos per photo, all at 3 deg or more), COLMAP's own filter only; through
  the one GPU queue, wrapper `pinned_job.sh` at 2063dc2, output `runs/investigate/8-mvs/job_pm`, cap 5400 s. Then `scripts/after_pm.sh`.
  Checked again at 20:05: the workspace holds exactly the 344 names of `lists/train.txt`, 0 of the 398 names of `lists/test.txt`, in the
  images folder and in the source lists; both cameras are PINHOLE 957 x 537; environment check OK.
- **Rule (fixed 01:16 in X14, not touched):** on the `.geometric.bin` maps, measured the trainer's way against the all-photo build's depth:
  ADEQUATE = coverage >= 40 % and pooled median relative error <= 2 %; DEAD = coverage < 25 % or the error not below the single-photo
  maps' error read in the same run; otherwise IN BETWEEN.
- **Known answer inside the same run:** part (a) must read the single-photo maps at coverage 0.997 and 2.95 % again; if not, no verdict.
- **Declared before data, NOT part of the rule (none of these can change the verdict):**
  S1 the two rule figures measured again by code written by someone else from the rule's text: must agree within 0.002 (coverage) and
  0.1 percentage points (error), or no verdict until the difference is explained ·
  S2 the reader checked on a file COLMAP itself wrote, against a second reader: exact ·
  S3 stereo against the fold's sparse points (depth of the point in the photo's camera against the map's value at its pixel, on COLMAP's own
  640-wide maps), and the same for the single-photo maps: a second reference that was not trained with single-photo depth guidance ·
  S4 stereo against single-photo, where both have a value ·
  S5 one sheet of 8 photos picked by rule (every 43rd of the training list: positions 0, 43, ..., 301), looked at: photo, stereo,
  single-photo, reference, error ·
  S6 the same two rule figures for the photometric maps (description only).
- **Known before data:** the reference is good to about 5 %, not 1 % (Wave 2a), and was trained with single-photo depth guidance, so a 2 %
  bar may sit at or under the reference's own floor. The bar stays; S3 and S4 are there to say which side limits a reading above it.
- **What each verdict leads to** (section 8, unchanged): ADEQUATE: the reprojection test on leave4 and leave2 becomes the next step (a
  separate step; success = +1 dB off-path, raw and colour-fitted of one sign). DEAD: the real-pixel hybrid is closed for this capture
  style. IN BETWEEN: reported as that; no reprojection test by this rule; any further knob (a cross-view consistency mask, another image
  size, other source lists) would be a new step and is labelled post hoc.
- **Amendment 1 (20:39 EST; the job's second pass was running, 131 of 344 geometric maps written; no geometric coverage or error figure had
  been computed or displayed by anyone).** While the job ran, a workflow (`wf_46a50422-009`, 7 agents) built the three check tools and
  reviewed them and the prepared scripts. The script review (`runs/investigate/8-mvs/verify/script_review/REVIEW.md`) found ONE defect in
  the scorer `scripts/adequacy.py` (sha 23872d82...), and the reviewer of the second measurement met the same defect from the other side
  (`verify/s1_remeasure/review/`): line 42 clips every relative error >= 2.0 into the last regular bin and line 44 counts it again in the
  overflow bin. The script then reads the (1 + f) / 2 quantile instead of the median (f = share of compared pixels with an error >= 2),
  always upward, against stereo; in the reviewer's synthetic case with 8.6 % such errors it printed IN BETWEEN where the rule gives ADEQUATE.
  On the single-photo maps f = 0.026 % (45,099 of 176,270,542 pixels): the median stays 0.02949, within 1 % 0.18664 -> 0.18669, within 5 %
  0.70145 -> 0.70163. **Decision:** the rule's figure is the pooled median, so line 42 becomes `np.histogram(err[err < 2.0], bins=EDGES)`;
  the script as prepared is kept beside it (`scripts/adequacy.as_prepared.py`) and is run too; both readings are reported; if their verdicts
  differ, the corrected one is the rule's. No threshold, quantity, map or stereo parameter changes.
- **Review notes with no change made:** the scorer's median is the lower edge of a 0.00001 bin (it matters only for a true median in
  [0.02, 0.02001)) · `after_pm.sh` prints a verdict with fewer than 344 maps (the count is checked first) · a filtered depth under 1 / 65504
  becomes an infinite inverse in float16 and counts as covered with error 1.0 (the number of such cells is reported) · the scorer's row index
  differs from torch's at 2 of 537 rows (single-photo median 0.0294900 against 0.0294918).
- **The check tools, all three reviewed OK by an agent that did not write them:** `verify/s1_remeasure/remeasure.py` (its author never
  opened the prepared scripts; known answer reproduced: coverage 0.997093, 343 reliable photos, exact pooled median 0.029492; wrong-pairing
  control 0.30139, ten times worse) · `verify/s3_sparse/sparse_check.py` (426,690 true feature observations of sparse points inside the 344
  training photos, frames identical to 4e-15, projection known answer 0.53 pixels; against these points the reference depth reads 1.60 %
  median and the single-photo maps 4.24 %, the latter in-sample because their scale was fitted on these points; on the 4,900 pairs outside
  that fit 7.09 % and 3.26 %) · `verify/s5_sheet/sheet.py`. So the reference's own floor at textured pixels is about 1.6 %: the 2 % bar is
  tight against it, as noted before data.
- **RESULT (filled 21:05 EST; fold leave4, one room, one stereo configuration; every figure below was computed after 20:56:29, when the job
  ended): IN BETWEEN by the fixed rule.** Job `20261115-010651-9733c8`: exit 0, 344 of 344 geometric and photometric maps, **2,978
  GPU-seconds** (49.6 minutes; 3.9 s per photo in the first pass, 5.3 s in the second), COLMAP 4.2.1, 640 x 359 maps.

  | map set (344 training photos, against the all-photo build's depth, the trainer's way) | coverage | pooled median error | within 1 % | within 5 % |
  |---|---|---|---|---|
  | single-photo maps (known answer, same run: 0.997 / 2.95 % expected) | 0.9971 | **2.949 %** | 18.7 % | 70.2 % |
  | **stereo, geometric maps (the rule's figures)** | **0.4736** | **2.603 %** | 23.6 % | 69.2 % |
  | stereo where it has a value, single-photo elsewhere | 0.9987 | 2.912 % | 20.1 % | 69.1 % |

  Coverage 0.4736 is above 0.40 and above 0.25; the error 2.603 % is above the 2 % bar and below the single-photo maps' 2.949 %: neither
  ADEQUATE nor DEAD. The script as prepared (double count, 119,618 errors >= 2.0 = 0.143 % of the compared pixels) reads 0.4736 / 2.608 %:
  IN BETWEEN as well, so amendment 1 did not decide the verdict. No infinite and no not-a-number cell in either stored file. By thirds:
  rows top / middle / bottom 3.69 / 2.41 / 2.41 % at coverage 0.32 / 0.56 / 0.55; columns 2.60 / 2.42 / 2.87 % at 0.35 / 0.60 / 0.46.
  Per photo: median of the medians 2.54 % (10th to 90th percentile 2.18 to 3.29 %).
- **S1, the second measurement (other author, other code, never saw the prepared scripts):** coverage 0.473598 with the rule's index
  (0.473591 with torch's own row index), exact pooled median 2.603 %: equal to the official figures to five digits (bounds set in advance:
  0.002 and 0.1 points). Applied to the official stored file: the same, and 1,523 of 52,388,448 grid cells differ by one rounding step.
  Its reviewer's own end-to-end code: every difference 0. In one step without the 294 x 518 grid: 0.4739 / 2.564 %. Wrong pairing
  (photo i against the reference of photo i + 172): 36.4 %, fourteen times worse. Other figures of the stereo error: quartiles 1.07 % and
  6.43 %, 90th percentile 17.0 %, 41.8 % of pixels within 2 % (the bar needs 50 %), signed median +0.93 % (stereo farther than the reference).
- **S2, the reader on files COLMAP wrote:** two readers bit-equal on all 688 maps, shape 359 x 640.
- **S3, against 426,690 true observations of sparse points in the 344 training photos** (a reference that was not trained with single-photo
  depth guidance; points sit at textured pixels; the single-photo maps' scale was fitted on them): stereo has a value at 77.0 % of the
  pairs. On the 327,764 pairs where all three have a value: **stereo 0.90 %** (signed -0.18 %; within 1 % 53.1 %, within 5 % 87.5 %),
  **the rule's reference depth 1.55 %** (signed -0.51 %; 36.0 % / 80.8 %), **single-photo 4.11 %** (13.1 % / 57.2 %). Points seen by 10
  photos or more: 0.84 / 1.46 / 3.96 %; points with reprojection error under 1 pixel: 0.75 / 1.32 / 3.81 %; the 3,959 pairs outside the
  single-photo fit: 2.07 / 3.21 / 6.88 %. The reviewer's own parser gives the same three figures; shifting the read-out by a quarter of a
  map pixel changes the stereo figure by less than 0.0001, so the maps are registered. At textured pixels stereo is closer to the
  triangulated points than the rule's reference is; how much of the 2.60 % that explains was put to three skeptics (below).
- **S4, stereo against single-photo** where both have a value: median difference 4.22 %, signed +1.43 %.
- **S5, the sheet, looked at** (`runs/investigate/8-mvs/verify/s5_sheet/geometric/sheet_1.png`, `sheet_2.png`; 8 photos by rule; white =
  no value): stereo has values on furniture, clutter, shelves, the kitchen counter and the stair railing, and NONE on walls, ceiling, the
  plain floor, the white door, cabinet fronts and the television screen (coverage of the 8: 22 to 64 %). Where it has values the layout
  is the room's, and the error is blue (under about 3 %) inside surfaces and dark red (10 % or more) at silhouettes, chair legs and the
  stair railing. The single-photo error is smooth and broad (whole walls and ceilings 5 to 10 % off). Per-photo medians on the sheet 2.2 to
  3.2 %: the pictures and the numbers agree.
- **S6, the first-pass (photometric, unfiltered) maps, description only:** coverage 0.988, pooled median 12.2 %; at the sparse points 1.38 %.
- **What this is and is not.** It is one classical stereo method at one setting (640 wide, COLMAP defaults, 12 sources per photo), one
  fold, one room, measured against a reference that is itself 1.5 % off at textured pixels. By the rule written before data the
  reprojection test does not follow from this verdict; the hybrid route is neither opened nor closed.
- **Challenged by three skeptics** (workflow `wf_80b01f50-4ed`, Opus, each with its own code and told to refute one reading of mine; folders
  `runs/investigate/8-mvs/verify/redteam/`; reported 21:16 EST; all three answered "partly"; each first reproduced the rule figures,
  0.473598 / 2.603 % and 0.997093 / 2.949 %). Figures marked (1) come from one skeptic's code and were not recomputed by a second.
  - **Is IN BETWEEN a near miss?** Not on the ADEQUATE side: resampling photos in blocks of 20 (2,000 draws) puts stereo's median at
    [2.44, 2.80] % with no draw at or under 2.0 %; the lowest reading under any path, reference filter, clip, block or one global scale is
    2.16 %; 41.8 % of stereo's pixels are within 2 % (the bar needs 50 %) (1). Under the rule as written stereo is below single-photo in
    99.9 % of draws (difference [-0.56, -0.14] points) (1). **On the same pixels** (single-photo scored only where stereo has a value,
    83.4 million; three skeptics agree) single-photo reads **2.72 %** against stereo's 2.60 %: the lead shrinks to 0.12 points
    [-0.27, +0.02] and 4 to 8 % of draws read DEAD (1). About two thirds of stereo's lead under the rule comes from answering only on
    easier pixels. Coverage is thinly clear of 40 %: lower bound 41.1 to 42.2 %, 92 of 344 photos under 40 %, 26 under 25 %; one of 8
    natural segments reads DEAD on its own (frames 909 to 983) (1).
  - **Where stereo has no value** (1). Coverage rises steadily with texture: 2.1 % in the flattest tenth of pixels, 79.3 % in the most
    textured; the flattest three tenths hold 51 % of all holes; 14.7 % of holes are on clearly textured pixels (the bookshelf in
    frame_00401; nearly half of them in the left third of the picture). The holes are made by the consistency filter: the first pass has
    a value on 99.6 % of even the flattest tenth. **My sheet reading "the error sits at silhouettes" is refuted as a summary:** 17.2 % of
    stereo's pixels are more than 10 % off the reference and only 40 % of those lie near a depth edge; 63 % lie within 4 pixels of a
    hole, 35 % in the top third (on 22 % of the pixels), and the rate is 26 to 29 % on weakly textured pixels against 12 to 14 % on
    textured ones (a flat upper wall in frame_00401 is 36 to 65 % off). On the same pixels stereo has more pixels within 1 % than
    single-photo (23.6 against 20.6 %) and FEWER within 5 % (69.2 against 71.5 %; more than 10 % off: 17.2 against 11.8 %): a tighter
    core and a heavier tail, against this reference.
  - **Is the reference to blame for the 2.60 %?** (1) It does lean toward the single-photo maps, a little: it follows their local error
    with slope about 0.1 (stereo control 0.015). At the sparse points stereo is closer to the points than the reference is (0.94 against
    1.55 % on the rule's grid; 0.53 against 0.97 % on the best points; 2.13 against 3.20 % at points seen by only one training photo).
    But stereo against the reference AT those pixels is 1.45 %, under the bar, and it rises with the distance to the nearest sparse
    point: 1.77 % at 3 to 5 pixels, 2.89 % at 11 to 20, **4.11 % beyond 20 pixels, where a quarter of stereo's pixels lie.** Whose error
    that rise is cannot be decided from what is on disk (no independent depth away from texture); a variance split leans toward stereo
    (reference share 24 to 48 %). **My first reading, "there the 2 % bar measured mostly the reference", is not shown and is withdrawn.**
  - Corrected fact (checked in the camera solve): the fold's 344 training photos come from two clips (c01 and c02, 172 each).
- **What stands.** (1) IN BETWEEN by the rule, robustly not ADEQUATE. (2) Stereo at this setting is two things: at textured pixels the
  most accurate depth on disk (0.90 % from the triangulated points; single-photo 4.11 %; the rule's reference 1.55 %), and elsewhere
  absent (53 % of the pixels) or unreliable (17 % of its own pixels more than 10 % off the reference, mostly at the fringes of its
  holes). (3) Against the rule's reference it is not shown better than the single-photo maps on the same pixels. (4) Nothing here says
  what real photo pixels carried through this depth look like: only a reprojection test against held-out photos can, and the rule does
  not call for one. **Next:** the owner's call on that test as a new step (leave4 maps exist, no new stereo job; arms and bar in
  `OFFPATH_CAUSES.md` section 8, item 2).
- **GPU:** 2,978 s (the one stereo job); every check after it on the CPU. Agents: 10 (7 building and reviewing, 3 skeptics).

## X18. Real pixels through the stereo maps, against held-out photos (owner, 2026-11-14 about 22:36 EST, after the X14 run's recommendation: "Do what u would do"; this entry written 22:45 EST, before the tool exists and before any reprojection through a stereo map)
- **Status of this step.** A NEW step that the X14 rule does not call for: X14 read IN BETWEEN and its reprojection test was tied to ADEQUATE. Design, pass mark and readings are fixed in this entry, before the tool exists and before any training pixel has been carried through a stereo map. It is a measurement only: nothing changes in the viewer. One room, one fold, one model seed, a lane scorer: a pointer, "one room: descriptive".
- **Question.** Do real training pixels, carried by the stereo depth of the X14 run, give a better picture at held-out off-path cameras than the splat model does on the same pixels?
- **Hypothesis H-x18.** They do, by the pass mark of `OFFPATH_CAUSES.md` section 8 item 2: +1 dB colour-fitted off the path, raw of the same sign. For it: at 327,764 sparse-point pairs stereo is 0.90 % off (the all-photo reference 1.55 %), and through oracle depth the same renderer gains +2.05 dB colour-fitted / +0.56 raw on 92 % of the picture. Against it: stereo has a value on 47 % of the pixels and none on flat surfaces, 17 % of its own pixels are more than 10 % off the reference, the model's own depth through the same renderer gains +0.11 dB colour-fitted / -0.51 raw, and single-photo depth lost 2.59 dB in the CPU pilot.
- **My prediction, written before data.** Arm A (below): +0.5 dB colour-fitted, -0.2 raw, share about 0.8: IN BETWEEN. Arm B: -0.8 colour-fitted, -1.5 raw. Pixels carried by stereo alone: about +1 dB colour-fitted on about a third of the picture.
- **Data.** Fold leave4, the frozen lists; the 25 off-path views `off[::8]` and the 11 on-path views `on[::8]` of the earlier lane (`--kinds off,on --every 8`), 957 x 537. Sources: the 344 training photos. Model: `runs/rvv/owner_room4/models/cur/2063dc2/leave4_s0/model` (clean, seed 0). Control only: the all-photo model `runs/make/owner_room4/all3/model`. Held-out photos are read as the truth only; no arm below takes anything from them.
- **Renderer, unchanged.** The earlier lane's nearest-ray renderer (`RayAll` in `runs/investigate/9-expnorm/scripts/realpixel_gpu.py`, `--ray-k 96`): per target pixel the surface point at the target depth; among the 96 pose-nearest training photos whose own depth agrees with that point within 5 % (`nulls.DEPTH_TOL`, frozen), the photo whose ray to the point is closest in angle to the target ray; bilinear colour. A pixel no photo passes is unclaimed.
- **New: where the depth comes from.**
  - Per training photo, three maps brought to 537 x 957 by torch nearest: STEREO (the raw `.geometric.bin` map of X14, 640 x 359, depth > 0 = a value); SINGLE-PHOTO (`runs/rvv/owner_room4/depth_clean/leave4/aligned_clean.npz`, 1 / inv where inv > 0, reliable photos only); MODEL (the fold model's splat depth at that camera, alpha >= 0.5).
  - At the target camera, three surfaces. `Zs`: the front surface of the stereo cloud (every stereo value of the 344 training photos as a point; native 640 x 359 grid, pixel centres at +0.5, intrinsics rescaled per axis) by the earlier lane's `CloudDepth` rule with its constants as fixed on 13 November for another depth source: 192 log-depth bins from 0.15 to 80 scene units, cells of 2 x 2 target pixels, the surface = the nearest pair of neighbouring bins that holds at least 3 points and at least 2 % of the cell's points, depth = mean z of those points, upsampled bilinear (nearest at edges and holes). `Zm`: the same rule on the cloud of the single-photo maps (native 294 x 518). `Zg`: the model's splat depth at the target.
  - One new rule, mine, fixed here: a fallback surface that lies more than 10 % in front of the stereo surface hides it (an untextured wall in front of textured matter that other photos saw from elsewhere). The 10 % is the constant `FREE` of `afterframe/recon/depth_fuse.py`, used there for "a camera sees past a piece".
- **Arms.** Verdict arms: **A `ray_stereo_model`**: target depth = `Zs` where it exists, `Zg` elsewhere and wherever `Zg < 0.9 Zs`; a source photo's depth = its stereo map where it has a value, the model's depth elsewhere. **B `ray_stereo_mono`**: the same with `Zm` and the single-photo maps in place of the model's depth, so nothing of the splat enters the geometry. Supplementary, never for the verdict: `ray_mono` (single-photo only: what the fallback of B does alone), `ray_stereo_model_nohide` and `ray_stereo_mono_nohide` (A and B without the 10 % rule: what that rule does).
- **Scores, the earlier lane's.** Per view on an arm's claimed pixels: PSNR raw and colour-fitted of the real-pixel picture and of the model's picture on the same pixels, claimed share, LPIPS of both; whole picture: the hybrid (real pixels where claimed, the model elsewhere), raw; added here: the same whole-picture pair colour-fitted. `gain_raw` = mean over the 25 off-path views of (claimed - model on the same pixels), `gain_cc` the same colour-fitted: exactly the statistic behind the oracle's +0.56 / +2.05.
- **Verdict rule, fixed now.**
  - **WORKS** when arm A or arm B has `gain_cc >= +1.0 dB` and `gain_raw > 0` (the pass mark), and also: the 95 % interval of `gain_cc` has its lower end above 0 (views in time order cut into 6 blocks of 4, 4, 4, 4, 4, 5; blocks drawn with replacement 2,000 times, seed 0, percentiles 2.5 and 97.5); mean claimed share at least 0.40; LPIPS on the claimed pixels not worse than the model's; on the 11 on-path views the hybrid's whole-picture PSNR not more than 0.5 dB below the model's. The pass mark met with one of these guards failing reads IN BETWEEN, the guard named.
  - **DEAD** when `gain_cc <= 0` for both A and B.
  - **IN BETWEEN** otherwise. An arm with a colour-fitted score on fewer than 20 of the 25 views gets no reading.
  - Two verdict arms are two chances; both are printed with their intervals.
- **Known answers, all before any held-out score of a new arm is looked at.** K1 `ray_oracle` off-path: share 0.9229, 18.2802 raw / 22.1119 colour-fitted against the model's 17.7198 / 20.0645 on the same pixels; on-path 36.3801 against 34.0448 (`runs/investigate/4-alternatives/out/clean_leave4/realpixel.json`), to three decimals. K2 `ray_model` off-path: share 0.8404, 17.5002 / 20.7310 against 18.0138 / 20.6212. K3 a training photo re-projected into its own pose through arms A and B returns itself (at least 40 dB on claimed pixels). K4 a planted +10 % on arm A's target depth cuts its claimed share by at least a third. K5 gross-error check of the cloud path: the stereo cloud's front surface at three training cameras against that photo's own stereo map, median relative difference at most 2 %. K6 synthetic, no real data: a tilted plane with a nearer occluder that has no stereo value: the front surface at a new camera is within 0.5 % of the plane; with the 10 % rule the occluder's pixels take the fallback depth, without it they take the plane's. K7 the card version of `CloudDepth` equals the lane's CPU class on one random cloud.
- **Diagnostics declared now** (measurement only; the all-photo model's depth at the held-out cameras is a ruler here, as in X14, never an input). D1 per arm, the target depth against the oracle's at the 25 off-path cameras: share with a value, pooled median relative difference, share within 2 % and 5 %, split by origin (stereo / fallback / fallback in front). D2 the gain split by the origin of the target depth (a view counts for a class when the class has more than 4,096 claimed pixels). D3 the gain on claimed pixels whose target depth is within 2 % of the oracle's. D4 pictures at off-path positions 5, 12, 20: held-out photo, model, arm A, arm B, oracle real pixels (magenta = unclaimed), and the origin map; looked at before any "works".
- **What each verdict leads to.** WORKS: not a product claim; next the same on leave2 and leave3 (two new stereo jobs of about 50 GPU-minutes) and three model seeds, and only then a render path in the viewer. DEAD: the real-pixel route is closed for this capture with this stereo output and this fusion; section 6 item 3 of the causes document closes and the program moves to recipe against stock. IN BETWEEN: recorded as it reads; D1 to D3 say whether the limit is the fused surface, its coverage or the renderer; no further knob without a new design written first.
- **Cost and stop.** One GPU job through the queue, estimated 3 to 6 minutes at under 12 GB (the earlier lane: 84 s for 8 arms and 36 views), plus one known-answer run; cap 15 GPU-minutes. CPU for K6 and K7. A failed known answer stops the run before any new arm's score.
- **Limits known in advance.** 25 off-path views are about 6 time blocks of one 13-second clip, so the interval is crude; one seed of the model (seed noise 0.13 to 0.29 dB); a lane scorer on claimed pixels, not the frozen evaluator; poses from the joint solve; the fusion constants were fixed for single-photo depth; a negative reading is a reading of this fusion, and D1 says how much of stereo's accuracy it carried to the held-out camera.

### X18, amendment 1: the run stopped at its known answers; the tool is right, the fusion was not; one change before any held-out score (written 23:17 EST)
- **The stop was taken.** The tool is built (`runs/investigate/11-stereo-reproj/scripts/`); known answers K3, K4 and K5 failed at the three training cameras, and by the entry above that stops the run. No new arm has been rendered at a held-out camera and no new-arm score exists. GPU so far: 50 s in two queue jobs.
- **What passed.** K1 and K2: every listed `ray_oracle` and `ray_model` figure equals the stored file (difference 0.0). K6 (synthetic plane, 0.06 % median; the occluder takes the fallback with the 10 % rule and the plane without it). K7 on the CPU: exactly equal; on the card 8 of 445,251 pixels differ (a point on a bin edge): accepted as it is. The verdict script reproduces the oracle's +2.0474 / +0.5604 and the model depth's +0.1098 / -0.5136.
- **What failed, at training cameras `frame_00401`, `frame_00677`, `frame_00929`.** K5: the fused stereo surface against the photo's own stereo map: 1.85 %, 0.64 %, 6.53 % (bar 2 %); at `frame_00929` the fused surface is nearer by more than 2 % on 70 % of the pixels. K3: a training photo through arm A / arm B returns 28.96 / 27.83, 37.44 / 36.90, 22.29 / 21.17 dB (bar 40). K4: planted-to-normal share 0.22, 0.31, 0.82 (bar 0.667).
- **Why, from two controls at the same cameras.** A cloud of the photo's own points alone matches its map to 0.30 %, and both arms with the photo's own map as the target depth return 60.0 dB on 100 % of the picture: projection, pose, scale, cell rule and renderer wiring are right. With the fused target, pixels within 5 % of the photo's own map still read 60.0 dB; the rest, 12 / 10 / 33 % of the picture in arm A, read 20.2 / 27.3 / 18.3 dB because another photo is chosen. So one cause: stereo values of OTHER photos lie in front, and under the front-surface rule 3 points and 2 % of a cell are enough to make them the surface. This is the 17 % of stereo pixels that X14's skeptics found more than 10 % off, seen from the side. `frame_00929` lies in the segment (frames 909 to 983) that read DEAD on its own in X14.
- **My error in the entry above.** K3 to K5 mixed two questions: "is the tool right" and "is the fusion good". The oracle passes K3 only because its target depth and its source depth are the same model.
- **Amendment 1, fixed now, before any held-out score of a new arm.**
  1. **Known answers restated as checks of the tool.** K3' with the photo's own composed map as the target depth, arms A and B return the photo: at least 40 dB on at least 99 % of the picture. K4' a planted +10 % on that target cuts the claimed share to two thirds or less. K5' a cloud of the photo's own points alone against its own map: median at most 1 %. K8 (synthetic, for the filter below): every value of the plane is kept; a value planted 20 % off in one photo is dropped; a patch that only three photos see is dropped.
  2. **One change to the method: a stereo value enters only if other photos confirm it.** A value of photo i is kept when at least 4 other training photos have, at the cell where its point lands in their own stereo map, a depth within 1 % of the point's depth there: 5 photos including its own, 1 %. These are the two constants of the stereo pipeline's own last stage (COLMAP `stereo_fusion`: `min_num_pixels` 5, `max_depth_error` 0.01; to be read off the binary's help before use), not mine. Run on the card over all 343 other photos, on the maps that exist: no new stereo job, training photos only. The confirmed values replace the stereo values everywhere in arms A and B and their `nohide` forms: in the cloud behind `Zs` and in each source photo's map.
  3. **The arms as first written stay, as supplementary arms** `ray_stereo_model_asfirst` and `ray_stereo_mono_asfirst` (unconfirmed stereo, with the 10 % rule). The verdict arms are A and B with confirmed values.
  4. **Not changed:** the front-surface rule and its constants, the 10 % rule, the renderer, the scores, the views, the pass mark, the guards. The single-photo cloud's front surface is known from the same check to lie near (13.3 % at `frame_00929`); arm B's fallback is left as declared. Said in advance: arm B is expected to fail on its fallback, so a DEAD reading rests on arm A, and B's failure says nothing about a renderer without a splat.
  5. **A new reading S1, training cameras only**, at the 12 cameras `train[::29][:12]`: the fused surface of the confirmed cloud (the photo's own points included) against that photo's own confirmed map, on pixels where both have a value: median relative difference, signed median, share within 2 % and 5 %. S1 holds when the mean share within 5 % is at least 0.95 and the mean of the medians at most 1 %. The same for the unconfirmed cloud is printed beside it, with each arm's self-reprojection through the fused target, as readings.
  6. **One change to the verdict rule:** a DEAD reading closes the route only if S1 holds. If S1 fails, the held-out run still happens once (the tool is verified by K1, K2, K3', K4', K5'), WORKS and IN BETWEEN read as written, and DEAD is recorded as "this fusion fails; the route is not closed".
- **Why this fix and no other.** The cause found is values that one or two photos support. The stereo pipeline's own fusion step exists to remove exactly those, and its two constants were set by its authors. Nothing here was chosen on a score, and no held-out photo has been involved: the evidence is three training cameras.
- **Prediction, unchanged for the scores** (arm A +0.5 dB colour-fitted, -0.2 raw). Added: confirmation cuts stereo's coverage from 47 % to about 30 %, and S1 holds.
- **Accepted readings of the executor:** the three training cameras are `train[::114][:3]`; 302 negative cells in 21 stereo maps count as no value; one bootstrap draw pools the views of its 6 drawn blocks, the same draws for every arm; an arm without a reading beside one at or below 0 prints IN BETWEEN with a flag.

### X18, amendment 2: the confirmation filter kept 92 % and the fused surface still reads near; the cause is the front-surface rule; it is replaced by a median over photos, as the last change before the held-out run (written 23:34 EST)
- **Where things stand.** Amendment 1 is built and its known answers are rerun (`job_known2`, 44 s, peak 9,738 MiB; lane GPU total about 94 s). Still no new arm at a held-out camera, no new-arm score.
- **Tool checks, all pass.** K1, K2: difference 0.0. K3': 60.0 dB on 100 % of the picture, arms A and B, three cameras. K4': planted-to-normal share 0.12 to 0.51 (bar 0.667). K5': 0.26 to 0.30 % (bar 1 %). K6, K7 as before. K8: all 2,081,178 plane values kept, 0 of 3,000 planted cells kept, 0 of 5,440 three-photo cells kept.
- **The confirmation filter did little, and my prediction of it was wrong.** Coverage 0.4736 -> 0.4353: 91.9 % of the 37.4 million values are kept (I predicted a cut to about 30 %); the median value is confirmed by 44 photos. Reason, mine: the photos are video frames, and a frame agrees with its neighbours, errors included. Agreement between near-duplicate frames is not independent confirmation.
- **S1 fails.** Confirmed cloud at the 12 training cameras: mean share within 5 % of the photo's own map 0.749 (bar 0.95), mean median 1.67 % (bar 1 %), signed -1.59 %, nearer at all 12 cameras (unconfirmed: 0.650, 2.86 %, -2.76 %). A training photo through the fused target, arm A: 30.66, 40.30, 22.74 dB (first form 28.96, 37.44, 22.29).
- **The cause is the front-surface rule itself, not the values.** "The nearest pair of bins that holds 3 points and 2 % of a cell's points" returns roughly the nearest fiftieth of what lands in a cell. For one photo's map that is the surface (K5': 0.3 %). For a cloud merged from hundreds of photos it is the near tail of their errors: about 1.6 % too near at the median with a quarter of the pixels beyond 5 % for stereo, and 13.3 % too near at `frame_00929` for the single-photo maps. I took that rule over from the 13 November lane as "fixed before its first number" without testing it on a merged cloud; its -2.59 dB for single-photo depth may carry the same defect.
- **About amendment 1's sentence "if S1 fails, the held-out run still happens once".** Not taken yet: the cause is now known and lies in the fusion rule, and a held-out look through a rule known to read near would answer a question nobody asked. It is still before any held-out score. To bound this: **amendment 2 is the last change to the method. Whatever its sanity reading says, the held-out run then happens once.**
- **Amendment 2, fixed now, before any held-out score of a new arm.**
  1. **The fused surface at a camera is the median over photos, not the near tail of a cloud.** Take the 96 pose-nearest training photos (the set the renderer may take pixels from; same ordering function and extent). Each photo votes once per cell of 2 x 2 target pixels: the nearest of its own points that land in the cell (depths between 0.15 and 80 as before). A cell with at least 3 votes gets the median vote (lower middle for an even count); otherwise no value. Upsampling to the picture as before (bilinear, nearest at edges and holes). No histogram, no bins. Used for `Zs` (confirmed stereo values) and for `Zm` (single-photo maps) alike, so arm B's fallback is repaired by the same rule. Constants: 96 (the renderer's), 3 votes (the old `MIN_PTS`), 2 x 2 cells (the old `DOWN`): none new.
  2. **Verdict arms: A `ray_stereo_model` and B `ray_stereo_mono` with this median surface** (confirmed values, the 10 % rule, everything else as written). Supplementary, never for the verdict: the `nohide` forms of both, `ray_mono` (median surface of the single-photo maps), `ray_stereo_model_frontrule` and `ray_stereo_mono_frontrule` (amendment 1 exactly: confirmed values, the old front rule), `ray_stereo_model_asfirst` and `ray_stereo_mono_asfirst` (the first entry exactly).
  3. **Known answers added.** K5'' with the photo as its own only voter (one vote enough), the median surface at its own camera against its own map: median at most 1 %. K9 synthetic: the median surface is within 0.5 % of the plane; a patch planted 20 % near in 4 of 12 photos does not move it, while the old front rule on the same data reads the planted depth; the 10 % rule behaves as in K6.
  4. **Sanity reading S, replacing S1, training cameras only**, at the 12 cameras `train[::29][:12]`, the photo itself NOT among the voters (the 96 nearest others). Ruler: the all-photo build's depth at that camera (`runs/rvv/rec2/leave4/refdepth/`, the X14 ruler; the 12 training files only). On pixels where the fused stereo surface, the photo's own confirmed map and the ruler all have a value: pooled median relative difference of the fused surface from the ruler, and of the photo's own map from the ruler. **S holds when the fused surface is not further from the ruler than the photos' own maps are** (pooled median, same pixels). No number of mine is in that bar. Printed beside it: the same for the single-photo surface against the photos' own single-photo maps; share within 2 % and 5 %; signed medians; fused against own map; the old front rule in the same table; a training photo through the fused target for arms A and B.
  5. **Verdict rule:** as in amendment 1 with S in place of S1: a DEAD reading closes the route only if S holds. The held-out run happens once in either case.
- **Not changed:** the confirmation filter of amendment 1 (kept, though it removes only 8 %), the 10 % rule, the renderer, the scores, the views, the pass mark, the guards, the diagnostics D1 to D4.
- **Why this rule.** A median over photos gives each photo one vote, is not moved by a minority of wrong values, and does not lean near or far when errors are symmetric; taking it over the photos near the target view keeps surfaces that those photos cannot see out of the vote. It is the plain form of median depth-map fusion. Its known weakness, said now: where most of the 96 photos have no value on a front surface (a blank wall) and see textured matter behind it, the median is the matter behind; the 10 % rule with the fallback depth is what stands against that.
- **Evidence used for this change:** twelve training cameras and synthetic scenes. No held-out photo, no score.
- **Prediction for the scores, unchanged** (arm A +0.5 dB colour-fitted, -0.2 raw). Added: S holds for stereo; arm B stays below arm A.

### X18, launch note (written 00:09 EST, before the held-out run is submitted)
- **Tool checks after amendment 2, all pass** (`job_known3`, 194 s, peak 11,619 MiB): K1, K2 difference 0.0; K3' 60.0 dB on 100 % of the picture; K4' 0.12 to 0.51 (bar 0.667); K5' 0.26 to 0.30 %; K5'' stereo 0.16 to 0.18 %, single-photo 0.07 to 0.17 % (bar 1 %); K6 to K8 as before; K9: the median surface is 0.081 % off the synthetic plane, and a patch planted 20 % near in 4 of 12 photos moves it by 0.031 % where the old front rule reads 19.6 %.
- **S holds.** At the 12 training cameras, each photo out of its own vote, 2,629,888 pixels: the median stereo surface is 2.165 % from the ruler, the photos' own maps 2.338 % (the same order at all 12 cameras); single-photo 2.519 % against 2.945 %. The old front rule: 2.680 % and 5.179 %. A narrow pass, against a ruler that is not ground truth. The median surface has a value on 0.669 of a picture (a photo's own confirmed map 0.427); a training photo through it, arm A: 34.51 dB over the 12 cameras (old rule 28.24), arm B 33.01 (26.09).
- **Independent review** (`runs/investigate/11-stereo-reproj/review/REVIEW.md`): OK, no defect. The reviewer re-derived the median surface, the composition, the filter, the pooled histogram and the summary with its own code and ran the verdict script on 11 hand-made cases. Its notes: the +0.5 pixel-centre convention was not checked against COLMAP's own (worst case about 0.75 pixel sideways); torch nearest shifts maps by about half a pixel, as in the earlier lane. **Not covered by any execution: the full-run loop itself.** Code at launch (sha256, first 8): `realpixel_stereo.py` b32904d8, `stereo_lib.py` 726c6b35, `verdict.py` 86f1b9ba.
- **Rule for a run that does not finish, fixed now:** it is not a reading. Its partial file is not opened for scores; the cause is fixed and recorded; the job is submitted again in a new folder, and that is the one run.
- **Card and budget.** At launch the card is shared with the owner's own program (7.5 GB, 95 % busy), so the timeout is 2,400 s and the job may run slow. GPU so far about 290 s; the run is estimated at 527 s alone: about 820 s against the 900 s cap of the entry, more if shared.

### X18 result: IN BETWEEN by the rule; real pixels through the stereo surface are not shown better than the model off the path and are 2 dB worse on it (filled 00:24 EST on 15 November; one room, one fold, one model seed, lane scorer)
- **Run.** Job `x18_full` (queue `20261115-050924-3e1ab6`, folder `runs/investigate/11-stereo-reproj/job_full1/`): exit 0, 561 s, peak 11,861 MiB, the card shared with the owner's own program. Inside the run K1, K2, K3', K4', K5', K5'' passed and S holds. It finished at the first attempt, so the rule for an unfinished run was not needed. Lane GPU total 851 s of the 900 s cap. 11 arms, 25 off-path and 11 on-path views.
- **Verdict by the rule: IN BETWEEN.**

| arm | claimed share | gain colour-fitted [95 %] | gain raw | LPIPS real / model | whole picture, hybrid minus model, raw / colour | on-path, hybrid minus model |
|---|---|---|---|---|---|---|
| **A** stereo, the model's depth elsewhere | 0.872 | **+0.207** [-0.424, +0.792] | **-0.589** | 0.499 / 0.452 | -0.525 / +0.122 | **-1.99** |
| **B** stereo, single-photo elsewhere | 0.855 | -0.030 [-0.830, +0.755] | -0.725 | 0.535 / 0.447 | -0.636 / -0.125 | -3.12 |
| known: oracle depth | 0.923 | +2.047 [+1.311, +2.774] | +0.560 | 0.397 / 0.452 | +0.395 / +1.429 | +2.31 |
| known: the model's own depth | 0.840 | +0.110 [-0.242, +0.553] | -0.514 | 0.446 / 0.448 | -0.460 / -0.013 | +2.23 |

  Neither arm meets the pass mark (+1.0 colour-fitted with raw above 0), and three guards fail for both (interval, LPIPS, on-path). Not DEAD by the letter: arm A's gain is above 0. My own recomputation of the gains from the per-view file equals the verdict script's to four decimals.
- **How far from a pass.** None of the 2,000 block resamplings puts arm A at +1.0 (arm B: 4 of 2,000); 25 % of them put arm A at or below 0 (arm B 51 %). Arm A is above the model in 15 of 25 views colour-fitted and in 8 of 25 raw.
- **Against the splat's own depth as the carrier.** Arm A minus `ray_model`, per view: +0.10 dB colour-fitted [-0.34, +0.60]; raw -0.59 against -0.51. Off the path, stereo carries real pixels no better than the splat's own depth does. On the path it is 4.2 dB worse (-1.99 against +2.23; single views from -8.6 to +5.2).
- **What each change did** (arm A form; off-path colour-fitted / raw, then on-path): as first written -1.40 / -1.96, -7.71 · confirmed values with the old front rule -1.06 / -1.66, -6.90 · median surface without the 10 % rule -0.005 / -0.70, -3.09 · median surface with the rule (arm A) +0.21 / -0.59, -1.99. Single-photo maps alone through the median surface (`ray_mono`): -1.07 / -1.33, -2.78.
- **Diagnostics declared before data.**
  - D1, target depth against the oracle's at the 25 off-path cameras (pooled median, share within 2 %): arm A as a whole 3.10 %, 38 % · its stereo pixels (51 % of the picture) 1.97 %, 50 % · the model's depth where stereo has none (40 %) 4.33 % · the model's depth in front (9 %) about 9.8 % · for comparison the model's own depth everywhere 2.78 %, 41 %. Stereo pixels under the old front rule 3.18 %, as first written 3.69 %.
  - D2, by origin of the target depth (arm A, colour-fitted / raw): stereo +0.53 / -0.45 · fallback -0.28 / -0.68 · fallback in front -1.21 / -1.59.
  - D3, where the target depth is within 2 % of the oracle's (43 % of arm A's claimed pixels): +1.20 colour-fitted / +0.27 raw (arm B +1.64 / +0.45). When the carried depth is right, real pixels gain; it is right on under half of the pixels.
  - Post hoc, descriptive only: the first 13 views of the clip read arm A +0.88, model depth +0.39, oracle +2.83; the last 12 read -0.52, -0.19, +1.20.
- **Pictures looked at** (`job_full1/pic_off_5.png`, `pic_off_20.png`; position 12 not opened). Position 5 (arm A +1.51): the model has a large dark smear on the wall beside the cabinets, and the real pixels put the wall there; arm A leaves the ceiling unclaimed, sprinkles the blank wall with grey specks and stretches the wire rack. Position 20 (arm A -2.04): the model's picture is good, and arm A adds specks on the wall and the fridge and a wrong dark patch above the fridge. The oracle tile is clean in both. The specks sit where the stereo surface has isolated cells on blank surfaces. Numbers and pictures agree.
- **Predictions against outcome.** Arm A: predicted +0.5 / -0.2, read +0.21 / -0.59 (the verdict class was predicted). Arm B: predicted -0.8 / -1.5, read -0.03 / -0.73 (the median repaired its fallback; not foreseen). Stereo-carried pixels: predicted about +1 dB on a third of the picture, read +0.53 on 51 %. Coverage after confirmation: predicted about 30 %, read 43.5 %. S: predicted to hold, held, narrowly.
- **What stands.**
  1. By the rule, IN BETWEEN. Real pixels through this stereo output are not shown better than the model off the path (+0.21 dB colour-fitted with an interval through 0, raw -0.59, LPIPS worse) and are 2 dB worse on it. No render path follows.
  2. The route is not closed. Where the carried depth is within 2 % of the oracle's the gain is +1.2 dB colour-fitted, and the oracle keeps its +2.05. What is missing is a depth that is right on most of the picture at a camera nobody filmed from; stereo's fused surface is within 2 % on half of its own pixels and absent on half of the picture.
  3. Found on the way, at training cameras and on synthetic scenes, before any score: (a) the 13 November front-surface rule returns the near tail of a merged cloud (stereo 1.6 % too near with a quarter of the pixels beyond 5 %; single-photo 13 % at one camera); against a median over photos it costs 1.3 dB off the path and 4 dB on it. That lane's "real pixels through prior depth: dead, -2.59 dB" was measured through this rule; through the median surface the single-photo maps read -1.07 colour-fitted / -1.33 raw here: still below the model. (b) Agreement between neighbouring video frames is not independent confirmation: asking 5 photos to agree within 1 % kept 92 % of the values.
- **Limits.** One room, one fold, one seed of the model; 25 views in about 6 time blocks, with two visibly different halves; a lane scorer on claimed pixels, not the frozen evaluator; the oracle depth is a ruler, not truth, and S held by 0.17 points against it; the fusion (a median vote in 2 x 2 cells) is mine and was amended twice before any score, so a better fusion may read differently; the on-path loss says the fused surface is rougher than the splat's own depth.
- **Not done.** Position 12's picture not opened. No separate skeptic agents: the tool was built by one agent, reviewed by a second with its own code, and the gains recomputed by me. leave2, leave3 and other model seeds (owed only after a WORKS).
- **Decision by the entry's own text:** recorded as it reads; no further knob without a new design written first. Section 6 item 3 of the causes document stays open and unbuilt; the program moves to recipe against stock.

## X19. The current recipe against stock at FULL size on the three folds (owner, 15 November about 00:40 EST: "i want you to continue, dont stop", with an hourly loop; this entry written 01:07 EST, before any full-size clean training exists)
- **Why now.** X18 closed without a render path; the program's next item is the recipe question (`OFFPATH_CAUSES.md` section 8 item 4, `PROGRAM.md` "Next experiments" 4). It is the one open step that can change what the viewer shows: the showcase bundle is built with the current recipe.
- **What is known (X15, benchmark size 957 x 537, frozen evaluator).** `cur` minus `stock`, colour-fitted: off the path -0.017 dB [-0.201, +0.196] on leave4 (three seeds each), +0.249 and +0.487 on leave2 and leave3 (seed 0, intervals through 0); on the path -0.633, -0.633, -0.736 dB, the 0.5 dB guard failing on all three folds. Verdict then: "underpowered: no difference", primary NOT BETTER, RVV NOT LARGER.
- **Question.** Does that hold at the showcase size (photos 1914 x 1074)?
- **Hypotheses.** H-a: at full size stock is more than 0.5 dB better than the current recipe on the path on each of the three folds. H-b: off the path the current recipe is not better than stock by the project's rule. **My prediction:** both hold; on-path gap 0.4 to 0.8 dB; off-path difference inside +/- 0.3 dB on leave4.
- **Arms.** `stock` = `afterframe.recon.train_gsplat`, no switches. `cur` = `afterframe.recon.train_a2 --thin 1.0 --needle 1.0 --depth-inv runs/rvv/owner_room4/depth_clean/leaveK/aligned_clean.npz`. Both from the pinned commit 2063dc2 (X15's), 30,000 steps, the clean fold scenes `runs/rvv/owner_room4/scenes/leaveK` with their lists (344 training photos), start points and clean depth maps unchanged; the ONLY difference from X15 is the photo folder: the full-size pictures of `runs/make/owner_room4/prepared_full/images` (same names). Seeds as in X15: leave4 seeds 0, 1, 2 per arm; leave2 and leave3 seed 0. Ten trainings.
- **Scoring.** The frozen evaluator (bb660df) in the existing folds with its full-size arm form `NAME=RUN,x2` (rendered at twice the benchmark camera, averaged 2 x 2), new root `runs/rvv/full1`, reference depth, masks and geometry copied from `runs/rvv/rec2` with their signatures. Verdict by the X15 driver and rule unchanged (`afterframe.eval.holdout_verdict --cand cur --base stock`, `RD/steps/VERDICT_RULE.md`), then the RVV comparison as in X15.
- **Known answers, before any full-size score is read.** (1) Each new model's own record shows the full-size photo folder and the clean fold scene, and the evaluator accepts it WITHOUT the `leaky` mark and only WITH `x2`. (2) In every scoring job the benchmark-size seed-0 models of X15 are scored again as extra arms and must reproduce their stored official scene means to 0.01 dB. (3) The first full-size stock training is checked (photo size, piece count, time) before the other nine are queued.
- **Readings for the default, fixed now.** **Stock confirmed at full size:** the driver does not label the current recipe better or ahead, AND the on-path guard fails again on all three folds (the current recipe more than 0.5 dB below stock, interval's upper end below 0). **Recipe holds at full size:** the driver labels the current recipe better or ahead on leave4 AND its on-path loss is at most 0.5 dB on every fold. **Anything else: mixed**, the table goes to the owner as it is. No stopping early on the leave4 seed-0 pair: all ten trainings run whatever it reads.
- **What follows.** Stock confirmed: build the all-photo showcase with stock at full size as a SECOND bundle beside the current one (`owner_room4_all3_stock`), check it in the viewer, give the owner both links; the default changes only on the owner's word. Recipe holds: nothing changes. Mixed: both bundles are still built, so the owner can look.
- **Cost.** Estimate 4.1 GPU-hours (stock about 450 to 700 s and the current recipe about 950 s per full-size training; three scoring chains; one showcase build); cap 6 GPU-hours. Cut first if short: the RVV chain on leave2 and leave3, then the showcase build. Everything goes through the queue with the pinned wrappers, so it does not depend on this session.
- **Limits known in advance.** One room; leave4's off-path views are 6 time blocks, so the driver's best label for a gain is "underpowered: candidate ahead"; leave2 and leave3 have one seed; scored at the benchmark size after averaging, not at the size the viewer shows; the joint camera solve is shared with the held-out photos.
- **Addendum, 15 November 01:42 EST, before any full-size score is read: the pictures and two prepared follow-ups.** The note above names no pictures, and the project's claim rule needs a render that was looked at. Fixed now: after the verdict, fold leave4, the seed-0 pair, at off-path positions 5, 12, 20 and on-path positions 2, 5, 8 of `LIST[::8]` (the view subsets of X18): six views chosen by position, not by score. Tool: `runs/investigate/12-recipe-fullsize/sheet_pair.py` through the frozen evaluator's own loader and tripwires (held-out photo, stock, current recipe; the whole picture at benchmark size as the scorer starts from it, and one fixed box at twice the size); it computes no score. Looked for: on the path, whether one picture is visibly sharper or cleaner; off the path, smears and floating pieces. The pictures cannot move the readings; they are reported as agreeing with the numbers or not. The tool was tried on X15's benchmark-size seed-0 models, which are already scored (queue job `20261115-064203-b81e25`, small, 517 MiB; one sheet looked at: photo, stock and current recipe line up). Prepared and NOT submitted: `runs/make/owner_room4/job_stock_showcase.sh` (the all-photo stock build of "What follows": training code from the pinned worktree at 2063dc2, export from the main tree as for the current showcase, a new folder and a new link, nothing replaced; its check mode passes) and `runs/investigate/12-recipe-fullsize/viewer_pair/shot_pair.mjs` (the same poses on two bundles in the viewer; tried on the current showcase alone, two pictures looked at). State at this stamp: the first training is done, the second is running, no scoring job has started.
- **Route check, 15 November 02:21 EST (no full-size score read).** The route-check scoring job (`x19_score_full1c_leave4`, the leave4 seed-0 full-size pair plus the two benchmark-size models) is done: score stage 1,478.5 s. Known answers on it (`submit_full.sh known1c`): PASS. `bstock`, `bcur` and the four do-nothing rows (floor, N0, N1, N1x4) equal the stored X15 scores on every counted view (200 off-path, 86 on-path, 44 gap views): largest scene-mean and largest per-view difference 0 dB. So the full-size scoring route leaves the benchmark-size answers untouched; the nine remaining jobs stay queued. Times against the estimate: the current recipe's first full-size training took 1,393 s (estimated about 950; 3.80 GiB, 855,429 pieces), stock 578 s; one full-size arm costs about 600 s to score against about 95 s for a benchmark-size arm (my split of the 1,478 s by the earlier 663 s for six benchmark-size arms). Projection from here: trainings until about 04:40, scoring until about 06:40; GPU about 1.0 hour used and about 4.3 to come, 5.3 of the 6-hour cap before the showcase build (about 0.3 to 0.4). Nothing is cut now; if the cap would be passed, the cuts go in the order written above.
- **Budget amendment, 15 November 02:34 EST, before any full-size score is read.** The cap of 6 GPU-hours was written as queue time on a card of our own. The card is shared for the whole run with the owner's own programs (a game, a browser, the desktop; my training process had 44 % of it at 02:33), and the same job now takes about 1.5 times as long: the second stock training reached step 27,500 at 800 s, the first at 529 s. Used so far, as queue time: about 1.2 hours (694 + 1,403 + 1,478 s, a 20 s sheet test, and the running job). At this pace the fixed job list would end at about 6 to 6.5 hours before the showcase build, so by the cap as written the showcase build would be cut for a reason that has nothing to do with the work. Restated now, on a measurement that involves no score: **the bound is the fixed job list (ten trainings, four scoring jobs, the picture sheet, one showcase build; no job is added) and 9 hours of queue time for it (6 hours times the measured 1.5).** If the 9 hours would be passed, the cuts go in the order already written (the RVV chain on leave2 and leave3, then the showcase build). Nothing of the owner's is touched or slowed on purpose; every job stays `nice`d and in the queue, one at a time.
- **Pointer read, and a defect of the scoring route found, 15 November 04:24 to 04:29 EST, before any score of record exists** (the three `full1` scoring jobs had not started). On the owner's question (about 04:20: "have we learned anything?") the leave4 seed-0 pair on the route-check root was read with a lane script (`runs/investigate/12-recipe-fullsize/pointer_full1c/pointer.py`: scene means with the driver's masks, no interval; the note above forbids stopping on this pair, not reading it). Current recipe minus stock, one seed, a pointer: off the path +0.567 dB colour-fitted / +0.524 raw, above stock in 71 % of 200 views (the benchmark-size seed-0 pair in the same job: -0.274 / +0.396); on the path -0.379 / -0.454 (benchmark-size pair -0.639 / -0.812); gap views -0.715 / -0.748. The same table shows BOTH full-size models 2.4 to 2.7 dB below their benchmark-size counterparts on the path (stock 33.12 against 35.81 dB, in 0 of 86 views above) and within about 0.5 dB of them off it.
  - **Cause, looked for at once (CPU, photos only, no model):** the full-size held-out photo itself, reduced 2 x 2 exactly as the x2 route reduces a render, reads **34.91 dB** against the benchmark-size photo of the same frame on 11 on-path views (whole picture; bilinear 35.33, bicubic 35.09, lanczos 34.82; 36.41 dB on 25 off-path views, 35.50 on 14 gap views; `route_ceiling/ceiling.py`, tool check: a photo against itself reads as identical). The two photo sets are not rescalings of one another: on 6 on-path photos a shift of the full-size photo by one full-size pixel in x and in y raises 34.27 to 36.44 dB, a per-channel gain and offset does nothing (34.41), and the difference sits in luma (34.60), not chroma (45.91) (`route_ceiling/why.py`).
  - **What it means:** through the x2 route a PERFECT full-size model would read about 35 dB on the path. The two full-size arms sit 1.8 and 2.2 dB under that ceiling, so on-path differences between full-size arms are compressed by this route (if the two errors add, 33.12 and 32.74 dB correspond to about 37.8 and 36.8 dB against the photos the models were trained on: about 1 dB apart, where the route prints 0.38). Off the path (about 20 dB) the ceiling does not matter. My error: before launch I tested the route with the benchmark-size arms only, never with the photo itself; "scored at the benchmark size after averaging" was listed as a limit without its size.
  - **What stays:** the readings above, by the letter, from the driver on the scores of record. No threshold is moved.
  - **What is added, declared now, before any full-resolution score exists:** a supplementary on-path score at the size the models were trained at. Each full-size model is rendered at its full-size training camera against the FULL-SIZE held-out photo, with the official on-path mask doubled (nearest) and the frozen evaluator's own scoring functions, raw and colour-fitted. The values are written into a copy of the scores file in which only the on-path values of the full-size arms are replaced (root `runs/rvv/full1_fr`; gap views beside them as a descriptive line), and that root is read by the SAME driver with the SAME rule. Known answers before it is read: (K1) the tool at benchmark size returns the official per-view values of `bstock`; (K2) the tool in x2-route mode returns the official per-view values of the full-size arms, and the driver on a root rebuilt that way returns the official verdict file unchanged; (K3) a photo as its own render reads as identical. Reading: printed beside the official one; where the two disagree about the on-path guard, the result goes to the owner as "mixed" in the sense above, and I say which of the two I believe and why.
  - **Showcase:** the stock showcase bundle is now built in every case, as a SECOND bundle (the owner, about 04:15: "no limit, keep going dont stop": the budget that the skip under "recipe holds" served is lifted). The default still changes only on the owner's word.
- **Second finding, 15 November 05:35 EST, before the verdict of record is read: the fold trainings were told a camera that is not the full-size photos' camera.** Measured on the CPU by a separate lane (32 frames, 8 per clip; `runs/investigate/12-recipe-fullsize/route_ceiling/OFFSET.md`; its tool returns planted shifts and scales to 0.002 px): the full-size photo set is the benchmark set shifted by -0.50 full-size pixels and shrunk by 0.155 % about the centre (about +0.9 px at the left edge, -1.9 px at the right), the same in every clip. Cause: the full-size set went through its own undistortion canvas (`runs/make/owner_tools/prepare_full.py`: valid rectangle [1,1,1917,1077] squeezed onto 1914 x 1074), so its camera has a focal length 0.157 % shorter and a centre 0.50 px lower than twice the benchmark camera. The X19 trainings combined the fold scene (benchmark cameras) with the full-size photo folder; the trainer doubles the benchmark camera and never reads the full-size set's own cameras. So all ten X19 models were trained with photos that disagree with their cameras by up to about 2 px at the picture edge. Both arms carry the same handicap.
  - **Not affected:** the showcase builds (`all3` and the prepared `all3_stock`: scene = the full-size set with its own cameras) and every benchmark-size result. **Affected:** X19 only; nothing before it combined a fold scene with full-size photos.
  - **The ceiling on the official masks** (the frozen evaluator's own functions, every on-path view): a perfect full-size model reads 35.38 / 36.38 / 36.08 dB colour-fitted on the path on leave4 / leave2 / leave3 through x2 (raw 35.16 / 36.11 / 35.82); with the camera put right it would read 43.5 to 43.9 dB. If the two errors add independently the route prints about 0.4 of a real on-path difference (leave4 seed 0: -0.38 becomes about -0.88 colour-fitted, raw -0.45 becomes about -1.05); independence is not tested. So the on-path guard is easier to pass through this route: the readings lean away from "stock confirmed".
  - **What this changes:** nothing in the readings above (reported by the letter) and nothing in the supplementary full-resolution score (it renders each model at the camera it was trained with, against the photos it was trained on; its tool passed K1 to K3 at 0.000000 dB and is under independent review). Added to the limits of X19: its arms are full-size models trained with a slightly wrong camera, and how that handicap interacts with either recipe is unknown.
  - **Decided now, whatever the verdict reads: the comparison is repeated with the defect removed (X19b)**: the full-size photo set rebuilt on a canvas camera of exactly twice the benchmark camera (on 8 frames such a set reads 42.1 dB against the benchmark photos with no offset left), the same ten trainings, the same scoring, readings and driver. It runs after the steps that change what the owner sees (the stock showcase build, the viewer check), with its own pre-data note. The owner's "no limit, keep going" covers its cost (about 3 GPU-hours).
- **Result, 15 November 06:28 EST: MIXED by the readings fixed above, with either reading of the on-path guard.**
  - **Run.** Ten trainings (stock 518 to 883 s, current recipe 1,066 to 1,424 s, 3.65 to 4.10 GiB, 762,394 to 1,090,569 pieces) and four scoring jobs (route check 1,478 s; of record 1,134 + 686 + 1,258 s): queue time 01:19 to 05:37, 4 h 18 min of the 9 h bound; the full-resolution job 39 min (05:46 to 06:25); the picture sheet a small job. Known answers on the scores of record: PASS, 0 dB on every counted view of the three folds (`verify/known_full1.json`).
  - **Official table** (driver f3aac90, rule 8883f37f, the x2 route; current recipe minus stock, colour-fitted with the 95 % block interval, raw beside):

    | fold | off the path | on the path (route) | gap views | off-path LPIPS |
    |---|---|---|---|---|
    | leave4, seeds 0 1 2 | +0.249 [+0.014, +0.499], raw +0.586 | -0.374 [-0.477, -0.284], raw -0.464 | -0.367 [-1.237, -0.139] | -0.0009 (raw +0.020) |
    | leave2, seed 0 | +0.369 [-0.330, +0.956], raw -0.961 | -0.155 [-0.682, +0.598], raw -0.199 | +0.419 [+0.019, +0.969] | -0.0122 |
    | leave3, seed 0 | +0.063 [-0.499, +0.555], raw +0.307 | -0.241 [-0.487, +0.045], raw -0.501 | +0.469 [-2.772, +1.800] | +0.0111 |

    Driver: "underpowered: no difference", integration NOT BETTER (lower bound above 0: yes; gain at least 0.5 dB: no; outside twice the seed noise of 0.304 dB: no; on-path within 0.5 dB: yes; LPIPS not against: yes). RVV NOT LARGER: colour-fitted +0.0946 units^3 [+0.0315, +0.1859] (fails gain over twice the seed noise and same sign in all tiers), raw +0.1257 [-0.0026, +0.262].
  - **By the readings:** not "stock confirmed" (the on-path guard does not fail on the three folds through the route: -0.374 / -0.155 / -0.241 dB), not "recipe holds" (the driver does not label the recipe better or ahead): **mixed**.
  - **Full-resolution on-path score** (declared 04:29 before any such value; tool reviewed OK at 05:48 by an agent whose own code agrees to 0.000004 dB on 8 views; its route mode reproduces the scores of record at 0.000000 dB on every arm of the three folds before any value is kept; root `runs/rvv/full1_fr`, 2,580 on-path values replaced and nothing else; the same driver and rule, `fullres/verdict_fr.txt`): current recipe minus stock **-0.662 dB [-0.850, -0.499]** (raw -0.804) on leave4, -0.306 [-0.895, +0.477] (raw -0.372) on leave2, -0.449 [-0.734, -0.144] (raw -0.727) on leave3. The driver's on-path check turns from passed to failed; its label does not change. By the readings again **mixed** (the guard now fails on leave4, not on the other two). The two readings disagree about the guard on leave4, which by the rule declared at 04:29 is "mixed" as well.
  - **Which on-path figure I believe: the full-resolution one.** It compares each model with the photos it was trained on at their own size, so the second photo set never enters; its tool returns the official values exactly; and the route's ceiling is measured (35.2 to 36.4 dB on the official masks). The route printed 0.57 / 0.51 / 0.54 of the full-resolution difference on leave4 / leave2 / leave3; the independent-errors arithmetic had said 0.4. To state beside it, as the reviewer asked: only the on-path guard changes in that root; the driver's supplementary observed-mask line and the on-path SSIM, LPIPS and pixel counts there still show route values; both arms carry the camera handicap of the second finding.
  - **Levels, descriptive** (`fullres/descriptive_levels.txt`): at full resolution against their own photos the full-size models read 35.34 to 35.41 dB (stock) and 34.68 to 34.73 dB (current recipe) on the path of leave4 (leave2 35.09 / 34.79, leave3 35.02 / 34.57): the level the benchmark-size models reach at benchmark size (35.81 / 35.17). Through x2 the same models read 33.04 to 33.12 and 32.67 to 32.74. Gap views at full resolution: -0.45 colour-fitted / -0.27 raw on leave4, +0.49 / +1.24 on leave2, +0.44 / +3.19 on leave3 (stock reads 22.46 dB raw there against 25.65: a colour error the fit removes).
  - **Full-size against benchmark-size training** (same recipe, seed 0, off the path, colour-fitted; the benchmark-size arms were scored in the same jobs): stock -0.320 / -0.080 / +0.404, current recipe +0.521 / +0.039 / -0.019 on leave4 / leave2 / leave3: no consistent effect. The one-seed pointer of 04:24 (+0.567 off the path) is +0.249 on three seeds.
  - **Pictures looked at** (all six declared views, `sheet_full_L4s0/`, three tiles of 957 px side by side). On the path (positions 2, 5, 8): both arms look like the photo, no gross artefact in either; at that size I cannot see the 0.7 dB. Off the path, position 5: the kitchen centre holds in both, the ceiling and the right third are broken in both (stock: a dark streak across the ceiling and light smears; current recipe: a dark veil over the upper cabinets). Position 12, the dining corner: both unusable, smeared and spiked, the current recipe with a stronger purple-blue cast. Position 20: both hold the island and the sink, both lay dark veils over the fridge and the microwave. Neither arm is visibly better off the path. Numbers and pictures agree: no visible off-path difference, an on-path difference too small to see at this size.
  - **Predictions against outcome.** Off the path within 0.3 dB on leave4: held (+0.25). Stock 0.4 to 0.8 dB ahead on the path: through the route 0.15 to 0.37 (missed low: the route compresses); at full resolution 0.31 to 0.66 (inside on two folds of three).
  - **What stands.** (1) At full size, as at the benchmark size, the current recipe is not shown better than stock off the path (+0.25 dB [+0.01, +0.50] on three seeds, inside twice the seed noise; the two other folds +0.37 and +0.06 with intervals through 0 and raw of the other sign on leave2) and it is worse on the filmed path: 0.66 dB [0.50, 0.85] on leave4, 0.31 and 0.45 dB on the others, at full resolution. (2) Scoring full-size models against the benchmark-size photos caps the on-path score near 35 to 36 dB and prints about half of a real on-path difference. (3) The fold trainings of this run were told a camera 0.157 % and half a pixel off; both arms alike.
  - **Limits.** One room: descriptive. Both arms carry the camera defect, and its interaction with either recipe is unknown: X19b repeats the run with the photo set repaired. One seed on leave2 and leave3. Off-path views of leave4 are 6 time blocks. The pictures were looked at reduced.
  - **Decision by the note.** Mixed: both showcase bundles are built so that the owner can look (the stock build is running; its links and the same-pose pictures follow below); the default changes only on the owner's word.

- **Showcase and pictures, 15 November 06:40 EST.** The stock showcase is built beside the current one (`runs/make/owner_room4/job_stock_showcase.sh`, queue job `20261115-103428-7b061b`): the same 1,200 photos, 30,000 steps, seed 0, the pinned trainer 2063dc2, scene = the full-size set with its own cameras (so the second finding does not touch it): 860,059 pieces, 565 s, 8.68 GiB (the current showcase: 877,006 pieces, 912 s, 8.74 GiB). Bundle 345 MB in 1,207 files; 46 fields of `scene.json` equal the current bundle's and the rest are counts and statistics of the model. One statistic differs much: pieces seen by fewer than 3 photos are 28.2 % of the stock build against 5.4 % of the current one (`n_views_hist.lt3`). Links: `http://localhost:5391/?bundle=owner_room4_all3` (current, unchanged) and `http://localhost:5391/?bundle=owner_room4_all3_stock`.
  - **Same poses in the owner's viewer** (4 saved poses, `runs/investigate/12-recipe-fullsize/viewer_pair/pair_all3_vs_stock/`, 8 pictures, no page error; all looked at as two side-by-side sheets `pairs_a.png`, `pairs_b.png`): at the kitchen-island pose near the filmed path the two look alike. At the two poses pulled back from the path the current recipe covers what it does not know with smooth grey veils and dark blobs, and stock shows more structure there with more streaks and specks. At the couch pose both are unusable. Neither is visibly better overall. The HUD of both prints "range: not measured yet".
  - **Where it stands.** X19 is closed as MIXED; both bundles are in the viewer; the default is unchanged and changes only on the owner's word. On the evidence (this entry and X15) stock is the better build on the filmed path by 0.3 to 0.7 dB and the current recipe is not shown better anywhere; the clean repeat (X19b) is still to run.

## X20 stage 1 (pre-data note, written 2026-11-15 05:19 EST before any perturbed arm is rendered at a held-out camera; known-job result and cost added 05:47): how right must the carried depth be for real training-photo pixels to beat the splat model off the path?

Spec: `runs/investigate/13-next/proposals/depth.md` "Stage 1" (design panel 19.5 of 30). Code: `runs/investigate/13-depth/scripts/`
(git-ignored): `curve.py` sha256 46a072a1f98e09d8 (the known job ran c9dd34366952ce2f: one docstring line differs, the
VRAM figure), `perturb.py` 1eb602ea363beccf, `gate.py` 7b62fafc5427b61d, `test_curve.py` 2edb954aabdb55ea, `submit_curve.sh` 7510346e4f87ea02. Renderer and scorer code pinned at 2063dc2 (worktree `.pq/wt/pin-recipe`); main at e154623 when this note was committed.
MEASUREMENT ONLY: nothing here changes the viewer.

**Question.** X18 measured real pixels through ONE depth at a time: the all-photo model's depth (the "oracle", a ruler, not ground truth)
gains +2.047 dB colour-fitted [+1.311, +2.774] / +0.560 raw off the path; the fold model's own depth gains +0.110 / -0.514; stereo
+0.207 / -0.589. Nobody has varied the carried depth in a controlled way, so nothing says how right a depth must be, on how much of the
picture, with what error shape. Stage 1 draws that curve with the oracle as the known world.

**Why it could matter.** If the route survives only near-oracle depth, no depth build on disk or in the literature (MapAnything posed
~5-7 % rel., stereo 47 % coverage) is worth a night, and the route is closed for this capture. If it survives a quarter of the picture
wrong, stage 2 (two candidate depths, own design) is worth up to ~1 GPU-hour.

**What is run (exactly).** Fold leave4, X18's 36 views (25 off-path `off[::8]`, 11 on-path `on[::8]`, 957 x 537), RayAll of
`runs/investigate/9-expnorm/scripts/realpixel_gpu.py` unchanged, 96 pose-nearest training photos, SOURCE maps = the oracle's own
(`d_or`, the list `ray_oracle` uses), visibility test DEPTH_TOL 0.05 (`afterframe/eval/nulls.py`). Only the TARGET depth is perturbed:
- I: oracle x exp(s n), n iid N(0, 1) per 2 x 2 cell, s = 0.5, 1, 2, 4 %. Not renormalised (KP1 checks the realised std).
- S: the same with n = white noise filtered by a Gaussian of sigma 24 px (scipy, reflect, truncate 4), divided by its std over the pixels
  where the oracle has a value at that camera; the mean is NOT removed. s = 1, 2, 4 %.
- M: oracle on round(p x 510) of the 17 x 30 blocks of 32 x 32 px (459 / 382 / 255 blocks: p = 0.9, 0.749, 0.5), the fold model's depth
  elsewhere; NaN stays NaN. One permutation per view, its first blocks oracle, so the masks are nested (0.5 inside 0.75 inside 0.9).
- Seeds: view index vi = position in the job list (off 0-24 in time order, then on 25-35); noise seed 1000 + vi (I and S of one view
  share it, so the field is nested in s), block seed 2000 + vi. A camera not registered under a view index raises.
- Known arms `ray_oracle`, `ray_model`; X18's fields and bootstrap (6 time blocks 4,4,4,4,4,5, 2,000 draws, seed 0) through X18's
  `verdict.arm_reading` imported unchanged (KG: it reproduces all 9 stored X18 arm readings exactly through `gate.py`).
- curve.py runs its whole known pass first and exits 1 on any failure before any perturbed arm is rendered at a held-out camera.

**Reading (no pass mark of mine).** meets(arm) = X18's pass mark (gain_cc >= +1.0 and gain_raw > 0) AND no X18 guard failed (interval
lower end > 0, claimed share >= 0.40, LPIPS on claimed pixels not worse than the model's, on-path hybrid not more than 0.5 dB below
the model; fewer than 20 colour-fitted views = no reading). Family reading: I, S the largest s, M the smallest p, such that this level
AND every milder level meet; "none" if the mildest fails. A level that meets after a milder one failed is flagged NON-MONOTONE.
**Gate of record:** the proposal says "stage 2 runs only if M passes at p = 0.75 or lower OR I passes at s = 2 % or higher" (a necessary
condition) and, in its kill criterion, "Stage-1 gate closed (M fails at p = 0.75 and I fails at s = 2 %) -> stop". Both hold only if
**OPEN = meets(mix_0.75) or meets(iid_2pct)**; otherwise CLOSED. Printed beside it, never instead: the first sentence read level by
level (also mix_0.50, iid_4pct) and the gate from the family readings; they differ only for a non-monotone family, and any
difference is printed (CPU truth table, 14 cases, pass). Command: `gate.py job_full1/curve.json` (refuses unless done and every known
answer passed).

**Known answers (each fails only on a tool error).** K1, K2: ray_oracle, ray_model on the 36 views equal the stored X18 figures
(`runs/investigate/4-alternatives/out/clean_leave4/realpixel.json`) within 5e-4, same view counts. KP0: iid / smooth s = 0 and mix p = 1
render bit for bit as ray_oracle (rgb, claimed, frames used, median angle; every score field difference 0.0) at the three training
cameras `train[::114][:3]`, the training photo standing as truth. KP2: mix p = 0 renders bit for bit as `SL.TargetDepth(model, AllNaN,
hide=False)` with oracle sources there. KP0, KP1, KP2 on the TARGET DEPTH at those 3 cameras and at the 36 held-out cameras (depth only:
no held-out photo read, no render; a gate refuses a perturbed render at a held-out camera until the known pass ends). KP1: |std log(T /
oracle) / s - 1| <= 0.02; M: no mixed block, no block against the declared draw, drawn share within 0.01 of p (blocks NaN in both depths
cannot be classified from the output: counted as drawn, the classified-only share kept as a reading); the same seed gives the same array.
CPU tests: 23 of 23 pass (synthetic maps). **Known job (05:46, before any perturbed arm met a held-out photo): ALL PASS**: K1 (7 summary
values) and K2 (5) differ from the stored figures by 0.0, every per-view field 0.0; KP0 9 of 9 and KP2 3 of 3 renders bit for bit, score
fields 0.0; KP1 worst |std/s - 1| 0.0060 and worst |share - p| 0.0010 over 39 cameras, 0 mixed, 0 against the draw, 0 ambiguous blocks.

**Prediction (mine, +-0.5 dB).** M by linear mixing of the stored MSE ratios (oracle 10^-0.205, model 10^-0.011 colour-fitted; 10^-0.056,
10^+0.051 raw): mix_0.90 +1.8 / +0.4, mix_0.75 +1.5 / +0.25, mix_0.50 +1.0 / 0.0 -> M reading 0.75. I and S by parallax: shift ~ f sin(theta)
s with f = 439 px at 957 wide and theta 15-30 deg: 0.6-1.1 px at 0.5 %, 2.3-4.4 px at 2 %, 4.6-8.8 px at 4 % (plus the 5 % test dropping
~21 % of pixels at s = 4 %): iid_0.5 +1.7 / +0.4, iid_1 +1.2 / +0.2, iid_2 +0.4 / -0.2, iid_4 -0.4 -> I reading 1 %; smooth_1 +1.1 / +0.2,
smooth_2 +0.5, smooth_4 -0.3 -> S reading 1 % or none. Gate OPEN through mix_0.75 (probability about 0.7), I fails at 2 %. The proposal's
own prediction: below the pass mark once more than about a quarter of the picture is wrong, iid errors up to 2 % tolerated; stage 2 fails.

**Cost.** Known job: 396 s wall, peak 6,184 MiB (queue reading). Its timing smoke (all 12 arms at one training camera: 41.5 s, then 19.9 s)
puts the run of record at about 1,107 s (18.5 min) on the shared card; timeout 2,700 s, VRAM request 8,000 MiB. X20 so far 0.11 GPU-hours
of its 1.5 cap; after the run of record about 0.42.

**Limits.** The oracle is a ruler, not truth (1.5 % off the sparse points, trained on the held-out photos): the curve measures closeness
to the oracle, whose depth suits the held-out photo better than any true depth would, so every bar it gives is optimistic. Oracle
SOURCE maps favour the 5 % test; real candidates have noisy sources too. M's p is a BLOCK share: where the model's depth is already within
2 % of the oracle (about 41 % of pixels in X18 D1) a model block is right too, so the right-pixel share of mix_p is about p + 0.41 (1 - p);
curve.json records each arm's measured within-2 % share beside its score (`target_pooled_off`), and stage 2's pre-screen must compare a
candidate with that measured share, not with p. One room, one fold, one model seed, 6 time blocks: a curve, not a verdict.

**What follows.** CLOSED: X20 ends; "route needs near-oracle depth" goes to `OFFPATH_CAUSES.md` section 8 item 2 as closed for deployable
depth on this capture; no candidate is built. OPEN: stage 2 (C1 stereo cleaned + planes, C2 stereo + posed MapAnything) under its own design
written before data, with p* = the M reading and its measured within-2 % share as the pre-screen bar. Any known answer failing in the run of
record: no reading; one fix and one rerun; a second failure stops X20 with the tool fault recorded. NON-MONOTONE: the gate of record stands,
the curve is recorded as noise-limited at one seed. Either way the owner gets the figure: gain against depth error by error type.

**Commands.** Known job (executor): `bash runs/investigate/13-depth/scripts/submit_curve.sh known` (queue id 20261115-101713-779b52, exit 0).
Run of record (orchestrator, after this note is in LOG.md; refused unless job_known1 is DONE with every known answer passing):
`bash runs/investigate/13-depth/scripts/submit_curve.sh full`, i.e. `.venv/bin/python -I tools/gpuq.py submit --name x20_full1 --cwd
/home/star/Projects/Afterframe/.pq/wt/pin-recipe --timeout 2700 --priority normal -- bash .pq/pq-20261113-rvv/bin/pinned_job.sh
<pin-recipe> 2063dc212b223c5d9bc5e4aacf58e0f9e6ad0d16 runs/investigate/13-depth/job_full1 8000 -- nice -n 10 .venv/bin/python
runs/investigate/13-depth/scripts/curve.py --out runs/investigate/13-depth/job_full1` (absolute paths in the script). Reading:
`bash runs/investigate/13-depth/scripts/submit_curve.sh verdict` (= `gate.py job_full1/curve.json --out verdict_full1/gate.json`), then
look at `job_full1/pic_off_{5,12,20}.png` before any claim.

- **Committed by the orchestrator 06:34 EST, 15 November, after an independent review of the tool and of this note returned OK (`runs/investigate/13-depth/review/REVIEW.md`); the run of record is submitted only after this commit.**
- **X20 stage 1 result (recorded 06:45 EST, 15 November; job `x20_full1`, queue `20261115-113411-bebaf7`, folder `runs/investigate/13-depth/job_full1/`): the gate of record is OPEN, through mix_0.75.** Exit 0; 326 s from start to DONE (06:35:23 to 06:40:49), 323 s of it computing, peak 6,238 MiB. The known pass ran first inside the run and passed: K1 and K2 at difference 0.0, KP0, KP2 and the depth checks at the training and the held-out cameras. 36 views (25 off the path, 11 on it), 12 arms. X20's GPU so far: 396 s (known job) + 326 s = 0.20 GPU-hours of its 1.5 cap, plus the reviewer's one small job.

| arm | meets | gain colour-fitted [95 %] | gain raw | claimed share | LPIPS arm / model | on-path, hybrid minus model | guards failed |
|---|---|---|---|---|---|---|---|
| known: oracle depth | yes | +2.047 [+1.311, +2.774] | +0.560 | 0.923 | 0.397 / 0.452 | +2.308 | none |
| known: the model's own depth | no | +0.110 [-0.242, +0.553] | -0.514 | 0.840 | 0.446 / 0.448 | +2.228 | interval |
| I, independent noise 0.5 % | yes | +1.999 [+1.280, +2.702] | +0.536 | 0.922 | 0.437 / 0.452 | +2.301 | none |
| I, 1 % | no | +1.893 [+1.205, +2.561] | +0.484 | 0.920 | 0.471 / 0.452 | +2.292 | LPIPS |
| I, 2 % | no | +1.562 [+0.939, +2.155] | +0.306 | 0.903 | 0.543 / 0.451 | +1.750 | LPIPS |
| I, 4 % | no | +0.641 [-0.016, +1.177] | -0.261 | 0.828 | 0.642 / 0.450 | -3.144 | interval, LPIPS, on-path |
| S, smooth noise 1 % | yes | +1.884 [+1.222, +2.531] | +0.485 | 0.919 | 0.404 / 0.452 | +2.284 | none |
| S, 2 % | yes | +1.562 [+0.992, +2.125] | +0.321 | 0.903 | 0.419 / 0.451 | +1.714 | none |
| S, 4 % | no | +0.680 [+0.062, +1.268] | -0.219 | 0.827 | 0.463 / 0.450 | -2.929 | LPIPS, on-path |
| M, oracle on 0.90 of the blocks | yes | +1.833 [+1.119, +2.527] | +0.448 | 0.912 | 0.410 / 0.451 | +2.085 | none |
| M, 0.75 | yes | +1.514 [+0.837, +2.144] | +0.273 | 0.896 | 0.425 / 0.451 | +1.882 | none |
| M, 0.50 | no | +0.954 [+0.390, +1.488] | -0.038 | 0.866 | 0.442 / 0.449 | +1.527 | none (under the pass mark) |

- **Family readings; no family is non-monotone.** I: 0.5 %. S: 2 %. M: 0.75. The gate read from the proposal's first sentence level by level and the gate from the family readings both come out OPEN, as the gate of record does. The I arm at 2 % does NOT meet: its gains clear the pass mark (+1.562 / +0.306) and one guard fails (LPIPS 0.543 against the model's 0.451). The gate is open through mix_0.75 alone.
- **The curve in words.** Real photo pixels beat the model off the path by 1.5 dB colour-fitted or more as long as the carried depth stays within about 2 % of the oracle's everywhere, or is the oracle's on three quarters of the picture with the fold model's depth on the rest. They fall under the pass mark with the oracle on half of the picture (+0.954 / -0.038, the raw gain just under 0) and at 4 % error (+0.64 and +0.68 colour-fitted, raw -0.26 and -0.22).
- **The size of the error decides the gain; its shape decides the look.** Independent and smooth noise of the same size read the same gain: +1.89 and +1.88 at 1 %, +1.56 and +1.56 at 2 %, +0.64 and +0.68 at 4 %. Independent noise makes LPIPS worse than the model's from 1 % on (0.471, 0.543, 0.642 against 0.45); smooth noise stays better than the model's up to 2 % (0.404, 0.419) and is worse at 4 % (0.463). A depth that is right on average and noisy from pixel to pixel fails on the look alone.
- **It breaks between 2 % and 4 %.** At 4 % both noise families lose the on-path guard by about 3 dB (-3.14, -2.93, where 2 % still reads +1.75 and +1.71) and the claimed share falls from 0.90 to 0.83.
- **Measured closeness of each arm's target depth to the oracle** (the 25 off-path cameras, mean over views, all pixels; `verdict_full1/gate.json`, `target_pooled_off`): share within 2 %: M 0.90 0.942, M 0.75 0.853, M 0.50 0.702; I and S at 1 % 0.954, at 2 % 0.683 and 0.684, at 4 % 0.383 and 0.390. Share within 5 %: M 0.967, 0.916, 0.828; I and S at 2 % 0.987 and 0.986, at 4 % 0.789. Median difference: I and S 0.67 % at 1 %, 1.35 % and 1.33 % at 2 %, 2.70 % and 2.66 % at 4 %.
- **The pre-screen bar for stage 2, by the note: p* = 0.75, measured share within 2 % = 0.853** (0.882 on claimed pixels). The depths on disk at the same 25 cameras against the same oracle (X18, D1): stereo with the model's depth elsewhere 38 % within 2 % (median 3.10 %); its stereo pixels alone 50 % (1.97 %) on 51 % of the picture; the fold model's own depth 41 % (2.78 %). They sit at this curve's 4 % level (38 to 39 % within 2 %, median 2.7 %), and their measured gains (+0.11 and +0.21 dB in X18) lie below that level's +0.64 and +0.68, as the note's limits say they should (oracle sources flatter the curve).
- **A reading beside the bar, post hoc, not instead of it.** The share within 5 % orders the arms better than the share within 2 %: 0.79 gives +0.64 and +0.68, 0.83 gives +0.95, 0.92 gives +1.51, 0.97 gives +1.83, 0.99 gives +1.56, 1.00 gives +1.88 to +2.00. The S arm at 2 % meets with only 0.684 of its pixels within 2 % (0.986 within 5 %), and the M arm at 0.50 has 0.702 within 2 % (0.828 within 5 %) and falls short. What the route needs is few badly wrong pixels more than many exactly right ones. Where the target depth is within 2 % of the oracle's, every arm still gains +1.62 to +2.00 dB colour-fitted (`depth_right`).
- **Predictions against outcome.** M: predicted +1.8 / +0.4, +1.5 / +0.25, +1.0 / 0.0 and reading 0.75; read +1.83 / +0.45, +1.51 / +0.27, +0.95 / -0.04 and reading 0.75: the linear mixing of the stored error ratios holds to 0.05 dB. I and S: wrong by 0.7 to 0.8 dB at 1 % and by about 1 dB at 2 % and 4 % (I predicted +1.2, +0.4, -0.4 and read +1.89, +1.56, +0.64; S predicted +1.1, +0.5, -0.3 and read +1.88, +1.56, +0.68), outside the +-0.5 dB I gave. A depth error of 2 % costs far less than my pixel-shift estimate said; my reason, not tested: a shift of 2 to 4 pixels on mostly smooth indoor surfaces costs little against a model whose off-path errors are large smears. Readings: I predicted 1 %, read 0.5 % (the LPIPS guard, which I had not thought of); S predicted "1 % or none", read 2 %. Gate: predicted OPEN through mix_0.75 with I failing at 2 %: so read, though I fails by its look and not by its gain. The proposal's prediction ("below the pass mark once more than about a quarter of the picture is wrong, iid errors up to 2 % tolerated; stage 2 fails") holds for M and for the gains of I; stage 2 is not run yet.
- **Pictures looked at, all three (`job_full1/pic_off_{5,12,20}.png`: photo, fold model, oracle depth above; I 2 %, S 2 %, M 0.75 below; magenta = unclaimed).** Position 5 (model 16.3 dB): the model has a black hole and smears beside the cabinets, and the three arms put the wall and the window there (+2.27, +1.77, +2.25 colour-fitted against the oracle's +2.81). Position 12 (model 15.1 dB): the model is an unreadable blur of the dining corner; every arm shows the room, with a stretched rack and table (+2.31, +2.16, +2.44 against +2.69). Position 20 (model 24.0 dB): the model's picture is good and the arms gain little (+0.31, +0.46, +0.31 against +0.70). In all three the I arm is covered with fine specks and dotted holes, the S arm is clean with a few large holes and slight bends in straight edges, and the M arm is the oracle's picture with square holes and block seams. This is what the LPIPS column says. Numbers and pictures agree.
- **Descriptive, post hoc.** Views above the model, colour-fitted / raw, of 25: oracle 25 / 18; S 2 % 25 / 16; I 2 % 25 / 14; M 0.75 23 / 15; M 0.50 20 / 11; the 4 % arms 15 / 10 and 15 / 11; the model's own depth 10 / 7. The two halves of the clip differ as in X18 (first 13 views, last 12): oracle +2.83, +1.20; M 0.75 +2.17, +0.81; S 2 % +2.15, +0.92; M 0.50 +1.48, +0.39; S 4 % +1.20, +0.12.
- **What stands.** (1) The gate is OPEN by the rule fixed before data. (2) The route does not need near-oracle depth. It needs a SMOOTH depth within about 2 % of the oracle's over nearly the whole picture, or right on about 85 % of the pixels; nothing on disk is nearer than 38 to 50 % within 2 %. (3) Limits as written in the note: the bars are optimistic (oracle source maps; the oracle's depth suits the held-out photo), one room, one fold, one model seed, six time blocks. A curve, not a verdict.
- **Decision by the note's own text:** stage 2 under its own design written before data (C1 stereo cleaned + planes, C2 stereo + posed MapAnything). Pre-screen with no held-out photo read: a candidate's share within 2 % of the oracle at the 25 off-path cameras against the bar 0.853; a candidate under the bar is not scored.

## X22. Shingle gate: do the room's flat splats stand at an angle to the surface they sit on, more so where the path saw it obliquely? (lane "shingle", stage 0 of `runs/investigate/13-next/proposals/splat.md`; the proposal fixed the tool's settings, the gate and the kill rule before any data; it is git-ignored and was never committed, so the order is checkable by its hash and file time only: sha256 df53b87197dceb1e7ba70b8f5616207381a7458ad360c501b3f642674e7b420e, last changed 04:44:55 EST, against `gate.json` written at 04:59:33 EST; the tool and its test were last changed at 04:59:02 and 04:59:15 EST, after the first real run (the count-share fix below), and the gate of record was written at 04:59:33 EST; this entry written 05:04 EST on 15 November, these times corrected at 05:20 EST after an independent review; CPU only, no held-out photo, no render, no score; X number to be given on commit)
- **Gate result, first: FAILS on both conditions; by kill criterion 1 no GPU is spent.** Stock, leave4, seed 0: oblique-bin shingle share 0.187 by area (bar 0.25), frontal 0.213, so oblique minus frontal is -0.027 (bar +0.10). Recorded in the proposal's words: "flat splats already lie in the surface; orientation is not the mechanism", with this precision: on the splats the gate can test, about a quarter by area stand more than 30 deg off their sheet, but no more where the path saw the surface obliquely (that rise is what the hypothesis needs), and on the cleanest sheets the share falls to 0.076 (descriptive bullet below), so part of the quarter is likely noise in the sheet normal itself.
- **Why it was asked.** The Wave 2b error budget puts about 80 % of the off-path squared error in density in the wrong place (FOG .294, SEE_THROUGH .256, VEILED .164, HOLE .085). The proposal argued that one cause no measured bound covers is the orientation of flat splats: pieces that face the training cameras instead of lying in a wall seen at a grazing angle would copy the photo from the path and open see-through gaps and streaks 15 to 30 deg aside. A depth target, even the oracle's (+0.82 colour-fitted), fixes depth along training rays, not orientation; `--needle` spares flat patches and `--thin` acts only along training rays. The proposed fix (`--normal-align`: PGSR flattening plus the 2DGS depth-normal term in `train_a2`) costs about 2 GPU-hours at benchmark size and 4 to 4.5 more at full size, so the proposal put a CPU gate in front of it.
- **What was run.** New tool `runs/investigate/13-next/shingle/shingle_gate.py` (sha256 ffa8a5a0) on `runs/rvv/owner_room4/models/{stock,cur}/2063dc2/leave4_s0/model/ckpt.pt` (X15's benchmark-size models) and the 344 training camera centres of `runs/rvv/owner_room4/scenes/leave4` (read from the camera solve by name from `lists/train.txt`; no image file is opened). Settings copied from the proposal, none tuned: counted = opacity > 0.5, flat (short / middle axis < 0.33), on a sheet (PCA of the 32 nearest opaque centres, the splat's own included, smallest / middle eigenvalue < 0.1, normal from the model's own centres); theta = short axis against the sheet normal, shingle if > 30 deg; obliquity = sheet normal against the direction to the mean of the 10 nearest training cameras; bins frontal < 30, mid 30 to 60, oblique > 60 deg; share weighted by opacity x the two long axes. Quaternions (w, x, y, z), axis j = column j of R times scale j, as in gsplat 1.5.3.
- **Criterion, fixed in the proposal before any data.** PASS iff, for stock, the oblique share >= 0.25 AND oblique minus frontal >= 0.10. Anything else: KILL, no GPU at all.
- **Known answers (`test_shingle_gate.py`, sha256 aab57680; 5 of 5 pass, re-run at 05:04 with output identical to `test_output.txt`).** Three patches of 82 x 82 flat splats (20,172) at 10, 45 and 75 deg to a cluster of 20 cameras. (a) laid in the plane: every share 0.0, all counted, each patch in its own bin; (b) all tilted 45 deg: every share 1.0; (c) splats and cameras moved rigidly: worst share difference 0.0 (the mixed 0 to 90 deg set reads 0.665, the two thirds a uniform tilt gives); (d) opacities shuffled among flat splats: counted 4,000 becomes 3,000 (cyclic shift) and 3,573 (random), each reported exactly, opaque and opaque-flat counts unchanged; (e, added by me) the quaternion and axis convention equals gsplat's `_torch_impl` to 2.2e-16. Planted bugs in scratch copies are caught: middle axis taken for the short one fails (a); opacity filter off fails (d); wrong camera direction fails (a).
- **A tool bug found on the first real run and fixed before the gate was read again:** the by-count share divided by all counted splats instead of by the bin. The gate's quantity (the area-weighted share) was not affected; (a) and (b) now check the count share too, and the old line fails (b).
- **Numbers (`gate.json`, `gate_output.txt`).** Stock: 799,169 splats, 318,168 opaque, 163,179 opaque and flat, **5,648 counted (3.5 % of the opaque flat ones)**. Frontal n = 1,158 (420 shingles) share 0.213 by area / 0.363 by count; mid n = 1,637 (747) 0.337 / 0.456; oblique n = 2,853 (934) 0.187 / 0.327; all 0.232 / 0.372. The current recipe (`cur`, same fold and seed) shows the same pattern: 4,428 counted of 170,327; frontal 892 (504) 0.260, mid 1,575 (618) 0.317, oblique 1,961 (683) 0.187.
- **Looked at: 24 stock splats drawn by seed 20261115, 4 per bin and label, axes printed against the sheet normal (`samples_table.txt`): 24 of 24 labels match their numbers.** The 12 shingles have their short axis 39.3 to 81.3 deg from the sheet normal, the 12 others 2.3 to 27.6 deg. An independent recomputation (brute-force neighbours, SVD normal, scipy rotations) gives the same theta and sheet ratio on all 24, normals within 0.000 deg. Many sheet ratios sit at 0.05 to 0.10, near the line; some shingles are edge-on discs with the middle axis near the normal.
- **Descriptive only, written after the gate was read; the verdict above does not move (`robust_descriptive.txt`, `ribbons_descriptive.txt`).** Oblique minus frontal stays under the 0.10 bar in all five settings tried: sheet bar 0.2 (19,714 counted) -0.060; 0.3 (41,430) -0.050; 16 neighbours (9,529) -0.097; 64 neighbours (4,104) +0.044; the proposal's setting -0.027. The other condition is NOT robust: the oblique share reads 0.322 at bar 0.2, 0.437 at 0.3 and 0.250 at 16 neighbours. That rise cannot be read as more shingles, because a looser sheet test gives noisier normals and so larger angles by itself. Without the 930 ribbon-shaped splats (middle axis < 0.1 x long; 16.5 % of the counted, shingle rate 0.55 against 0.34 for the rest): frontal 0.203, oblique 0.167. By how planar the sheet is (the proposal's setting, four bands of the sheet ratio): [0, 0.025) n = 970 share 0.076 (frontal 0.075, oblique 0.038); [0.025, 0.05) n = 1,170 0.182 (0.187, 0.151); [0.05, 0.075) n = 1,555 0.285 (0.252, 0.248); [0.075, 0.1) n = 1,953 0.331 (0.328, 0.303). The share climbs with the sheet's own noise, and the oblique bin is at or under the frontal one in every band. In the 24 looked at, 11 of the 12 shingles have a ratio of 0.065 or more, against 4 of the 12 others.
- **Prediction.** The proposer's, written before the data: P(gate passes) about 55 %; gain +0.2 to +0.8 dB (best guess +0.4) and P(REFUTED) about 12 % had it passed. I wrote no prediction of my own before the gate ran; any I wrote now would be after the data.
- **Limits known now.** The gate sees only splats whose neighbours form a clean sheet: 3.5 % of the opaque flat ones. If shingles make the centres themselves non-planar (thick, layered surfaces), it cannot see them; the looser settings above are the only probe of that and show no rise with obliquity either. One fold, one seed per model, benchmark size. The sheet normal is the model's own, never a reference surface. A failed gate says the mechanism the fix targets is not visible here; it does not show that a normal-alignment loss could not help for another reason.
- **What is NOT run, by kill criterion 1 (kept for the record, as the proposal fixed it).** Step 1: switch `--normal-align` in `afterframe/recon/train_a2.py` on branch `rvv-normal-align` from 2063dc2 (flattening `100 * mean(min axis / scene_scale)` from step 0; `0.05 * mean alpha (1 - n_rend . n_depth)` from step 7000, `n_rend` from a second rasterization with `render_mode="RGB+ED"`, `n_depth` from `gsplat.utils.depth_to_normal`); test: switch off byte-equal to the 2063dc2 trainer on a 300-step smoke, switch on lowers mean theta of a planted shingle plane in 200 steps. Step 2: pilot `stock_na` leave4 seed 0, 30,000 steps, normal priority, timeout 3600 s; stop unless (i) training-photo PSNR on 8 photos within 1.5 dB of stock and (ii) this gate's oblique share at most half of stock's. Steps 3 to 6: four more trainings, scoring in `runs/rvv/na1` with the frozen evaluator against the X15 stock models, the six pictures (off 5, 12, 20; on 2, 5, 8), full size only on REFUTED or LEVER. Readings: REFUTED needs a leave4 off-path colour-fitted gain >= +1.00 dB (interval above 0, > 2 x seed noise, raw >= 0, leave2 and leave3 the same sign, on-path loss <= 0.5 dB on every fold, LPIPS not against); LEVER the same with [+0.50, +1.00); DEAD below +0.50 or any on-path guard failure. Cost had it passed: about 2 GPU-hours (cap 3), then 4 to 4.5 (cap 8 in all).
- **Two facts for whoever reopens it.** (1) `stock_na` would be trained by `train_a2` and compared with X15 stock trained by `train_gsplat`; `docs/A2.md` measured `train_a2` with every switch off at 0.004 dB and 0.05 % of pieces from `train_gsplat` (garden, 2,000 steps), close but not byte-equal, and the step-1 byte test compares `train_a2` only with itself. (2) The test pattern the proposal names, `tests/test_recon_guess_flags.py`, is not in 2063dc2; it exists only in main.
- **Cost.** GPU 0. CPU: seconds (the five descriptive settings, loading included, took 14 s together). Agent: the lane's hand-back stub is stamped 04:52 and this entry 05:04, plus the reading before the stub; the proposal allowed about 1 hour for kill criterion 1.
- **What follows.** Nothing of steps 1 to 6 runs, and the proposal's runners-up stay unrun too: the NCC arm was conditional on this arm lowering the share without moving the score. The free reading the proposal lists (full size against benchmark size from `runs/rvv/base3` plus `runs/rvv/full1`, 0 GPU) remains open once X19 closes.

- **Recorded by the orchestrator 06:34 EST, 15 November: the lane is closed by its own kill criterion; an independent review reproduced the gate result with its own code (`runs/investigate/13-next/shingle/review/REVIEW.md`: OK). No GPU was used and nothing is queued for it.**

## X21. The "film more" size restated on frames the model was NOT trained on: every second frame of the left-out clip added to training, scored on the other frames (workflow lane "ceiling", from `runs/investigate/13-next/proposals/challenge.md` lines 113-115; this entry written 2026-11-15 05:23 EST, before the half-clip model exists)
- **Why.** The program's capture headline, "the all-photo ceiling: +13.2 / +18.7 dB" (`OFFPATH_CAUSES.md` lines 113, 163, 207, from "Wave 2b" in this log: leave4 off-path n = 50 of 200, raw, observed pixels, base `cur` 18.30 dB), was scored with `all3`, "a model TRAINED on those very frames" (`challenge.md` line 114; `runs/investigate/3-geometry/WAVE2B.md` line 17: "ceiling uses all3 model (1914x1074) at 957x537 cameras"). It is a training-set score. The proposal asks for "an even-frames-of-clip-4 build scored on its odd frames ... so the 'film more' size is not a training-set score".
- **Question.** How much does a build that also sees half of the left-out clip gain on that clip's OTHER frames, which it never saw, over the same recipe without the clip?
- **Lists** (`runs/investigate/13-next/ceiling/lists/`, made by `scripts/make_lists.py`, every check passes, `lists.json`). Fold leave4 as it is. Its 200 off-path views (clip 4, frame_01201 ... frame_01599) sorted by frame number: positions 0, 2, 4 ... = `off_even` (100, frames 1201, 1205, ..., 1597) go into training; positions 1, 3, 5 ... = `off_odd` (100, frames 1203, 1207, ..., 1599) are scored and never trained on. `train_half` = the fold's 344 training photos + `off_even` = 444 (sha256 30cdc48a...). `scored` = the fold's 398 test views minus `off_even` = on 86 + gap 112 + off_odd 100 = 298 (sha256 08a8fd44...). Descriptive, no pass mark: the off_odd views sit 0.023 scene units (median) from the nearest `train_half` camera against 0.302 from the nearest fold camera; on-path views sit at 0.0116; each off_odd frame is 0.067 s from a trained frame of its own clip. off_odd falls into 6 time blocks (18, 18, 19, 18, 18, 9 views).
- **Arms.** `half` = the stock recipe (`afterframe.recon.train_gsplat`, no switches, pinned code 2063dc2), 30,000 steps, seed 0, `--train-list lists/train_half.txt --test-list lists/scored.txt`, the fold scene's benchmark-size photos (957 x 537), start points from the fold's own sparse model. `stock` = the existing stock leave4 seed-0 model (`runs/rvv/owner_room4/models/stock/2063dc2/leave4_s0/model`, ckpt sha256 095a2092..., 799,169 pieces), not retrained. Like for like: same recipe, same seed, same steps; the only difference is the 100 added photos.
- **Scoring.** The frozen evaluator (bb660df, `holdout score`) on `lists/scored.txt`, arms `stock=...` and `half=...,leaky` (`leaky` is the evaluator's own mark for a model trained on photos outside the fold's training list; it is refused without it, and refused as the N1 depth source), `--n1-depth stock`, the fold's stored masks (`runs/rvv/base3/leave4/masks`, made from the 344 fold cameras), new root `runs/investigate/13-next/ceiling/rec`. Then the same two arms on `lists/off_even.txt` (the frames `half` WAS trained on) into `rec/even`, descriptive only.
- **Known answers, all run before this note, none on the new model** (`runs/investigate/13-next/ceiling/known/`). K1: the frozen evaluator re-scores the existing stock model alone on the 298 views: 49,490 numbers of `floor`, `N0`, `stock` equal the stored base3 scores (max difference 0.0 dB; tolerance 0.01 dB, the X19 `known1c` tolerance); n pixels, counted lists, view types, time blocks and `trained_on_view` exactly; 312 s, 1.72 GiB. K2: the record's training command at 50 steps records exactly `train_half` (444) as trained and `scored` (298) as test, overlap 0; the evaluator's own loader accepts it only with `leaky` (444 photos, 100 on test views, 100 outside the fold list, no leaky inputs, benchmark size, camera frame difference 0), refuses it without, and refuses it as N1 source. KA2 (synthetic, CPU): a fake `half` = stock + 1.000 dB off / +0.250 gap / -0.100 on, on every PSNR: the reading code returns those offsets with collapsed intervals (to 1e-9), LPIPS 0, stock-against-stock 0, 6 off blocks; four planted defects (a trained row, a wrong photo count, a missing view, stock drifting 0.02 dB) are each caught by their own gate. KA2 caught one tool error first: the view-set gate also checked the evaluator's self-check entries (`check_photo`, `check_shift2`), which never have rows; they are now left out as the frozen driver does; rerun: pass.
- **Readings, fixed now.** No threshold of the lane's own; these are sizes. (a) **The restated headline:** `half` minus `stock` on the 100 off_odd views, observed pixels: colour-fitted, with the driver's block-bootstrap interval (10,000 draws, seed 0), which is on the colour-fitted observed-pixel difference only; and raw (the like-for-like replacement of "+13.2 raw, observed"), a mean with no interval (`holdout_verdict.supplementary` bootstraps only the colour-fitted per-view difference; raw gets a mean). (b) **Beside it, the program's primary form:** primary mask, refined (colour-fitted) with interval, raw and colour; gap views; on-path views on the guard band; masked LPIPS; stock's seed noise on the same counted views (stock seeds 0, 1, 2 stored in base3). (c) The frozen label (`bootstrap.verdict`) is printed and marked descriptive: one leaky arm by design, one seed, one fold; it is not a verdict. (d) **The training-set premium** (descriptive): the same difference on off_even (frames `half` was trained on) minus the off_odd difference: how much of a "trained on the scored frames" number is memory. This within-build difference, not "+13.2 minus the new figure", is the training-set premium: that subtraction also carries the change of base (`cur` to `stock`), of size (all3 trained at 1914 x 1074, `half` at 957 x 537) and of scorer (the Wave 2b waterfall script, no colour-fit step, 50 of the 200 off views, against the frozen evaluator on the 100 off_odd). (e) Levels of both arms beside every difference, and the stock-against-stock reading (must be 0).
- **Replacement wording, filled from the reading** (`OFFPATH_CAUSES.md` sections 0, 4, 6, 8 and their table row): "every second frame of the left-out clip added to training, scored on its other frames (never trained on): +X dB raw / +Y dB colour-fitted on observed pixels [colour-fitted interval lo, hi]; +A raw / +B colour-fitted on the primary mask [lo, hi] (n = 100 views, 6 time blocks, stock recipe, benchmark size, one seed, fold leave4)", as `ceiling_verdict.py sentence()` prints it. Both brackets are intervals of the colour-fitted difference only (observed pixels; primary mask, refined variant); the raw figures are means: on observed pixels raw has no interval at all, on the primary mask its interval is in `reading.json` only. The old +13.2 / +18.7 stays quoted as "on trained frames (all3)". leave2's +18.7 is NOT restated here.
- **Every outcome** (fixed now). A reading with every gate passed: the numbers in `OFFPATH_CAUSES.md` sections 0 (line 9), 4 (line 113 and the table row, line 163), 6 (item 2, line 207) and 8 (H-next, line 256) are replaced by the filled sentence, whatever its value. Any gate refusal: no sentence is filled; +13.2 is relabelled "on trained frames (all3), not restated", with the cause (the failed gate's name from `reading.json`). Renders of `half` and `stock` that contradict the number: no sentence changes, and the contradiction is recorded in this entry. The size-dependent words, section 0 "Above all ... +13.2 / +18.7" (line 9), "the only lever of the size of the gap" (section 6 item 2, line 207, echoed in section 0's top three, line 13) and H-next's "+13 to +19" (section 8, line 256), are NOT re-judged by a comparison here: writing one now would be a bar of the lane's own. They are left to the owner, who reads the restated figure beside the anchors the reading prints (the largest software arm, about 0.8 dB off the path, line 207). Until the owner's word they stand as written, with only their numbers replaced.
- **Prediction (not a pass mark).** Between +12 and +16 dB raw on observed pixels: the off_odd views sit at about twice the on-path distance from a trained camera, and the old trained-frame figure was +13.2 on a different base.
- **Run of record (orchestrator only, after this note is committed):** `cd /home/star/Projects/Afterframe/runs/investigate/13-next/ceiling && bash scripts/submit.sh train`; when `models/stock_half_leave4_s0/DONE` exists: `bash scripts/submit.sh score`; when `rec/DONE` exists: `bash scripts/submit.sh reading` (gates first: evaluator, view sets, `half` meta incl. 30,000 steps, trainer 2063dc2, ckpt on disk, its config's train list = `train_half`, every `half` row `trained_on_view` false, stock meta, and the in-run K1 of floor, N0, N1, N1x4, stock against base3; any gate failure = no reading). Then look at renders of `half` and `stock` on at least two off_odd views before any sentence is changed.
- **Cost.** Training about 7 to 11 minutes (stock leave4 took 433 s on a free card; the card is shared and runs about 1.5 times slower), scoring about 10 to 15 minutes (K1 alone took 312 s), reading on CPU. Cap: 45 minutes of queue time each (the job timeouts).
- **Limits known in advance.** One fold, one seed; leave4 only (leave2 has no equivalent here). The masks, novelty angles and "off" types are defined by the 344 fold cameras, not by `train_half`. Start points come from the fold's sparse model (35,759 points of the joint model seen by at least 2 of the 344 fold photos, `fold.json`), so none is seeded by clip 4; the 100 added photos keep the camera poses of the joint registration, as every fold view does. At fixed 30,000 steps each photo gets fewer passes (444 against 344), and the scene scale is set from the training cameras, which now include clip 4. Base is `stock`, not `cur` (the old ceiling's base); scored at benchmark size, not all3's full size. Neighbouring video frames share lighting, blur and exposure, so off_odd is easier than a new pass by the owner would be: it measures "half the clip filmed", the upper end of a re-film. The trainer prints a whole-picture mean over the 298 scored views and the score log prints `_summary` means: neither is the reading.

- **Committed by the orchestrator 06:34 EST, 15 November, after an independent review returned OK (`runs/investigate/13-next/ceiling/review/REVIEW.md`); the training of record is submitted only after this commit.**

- **X21 result (recorded 07:00 EST, 15 November): every gate passes; on frames the build never trained on, half of the left-out clip is worth +14.4 dB raw / +12.0 dB colour-fitted on observed pixels.** Training `x21_train_half` (queue `20261115-113449-59c83c`): 305 s (06:40:49 to 06:45:54), 756,245 pieces (stock has 799,169). Scoring `x21_score_half` (`20261115-114611-a72315`): 586 s (06:46:12 to 06:55:58) for the 298 scored views and the 100 trained ones. Reading on the CPU at 06:56 (`runs/investigate/13-next/ceiling/reading.json`). Eight gates pass (fold, evaluator bb660df clean, view sets, the `half` record with 30,000 steps and the `train_half` list, no scored row trained on, stock's record, and the in-run K1: 80,894 numbers of floor, N0, N1, N1x4 and stock equal the stored base3 scores at 0.00 dB). GPU: 891 s, 0.25 GPU-hours, inside the two 45-minute caps.
- **(a) The restated headline** (the sentence as `ceiling_verdict.py` prints it): "every second frame of the left-out clip added to training, scored on its other frames (never trained on): +14.4 dB raw / +12.0 dB colour-fitted on observed pixels [colour-fitted interval +10.3, +13.7]; +16.0 raw / +13.7 colour-fitted on the primary mask [+12.4, +15.0] (n = 100 views, 6 time blocks, stock recipe, benchmark size, one seed, fold leave4)".
- **(b) Beside it.** Primary mask, off_odd: colour-fitted +13.71 [+12.39, +14.95], raw +16.01 [+13.61, +18.30]; levels 33.62 against 19.91 dB colour-fitted, 32.66 against 16.64 raw; masked LPIPS 0.179 against 0.456. Stock's seed noise on the same views: 0.128 dB (seeds 0, 1, 2: 19.91, 19.96, 19.72). **Gap views:** primary mask -0.10 [-0.67, +0.76] colour-fitted, raw -0.44 [-1.00, -0.10] (44 views, 4 blocks); observed pixels -0.76 colour-fitted [-0.98, -0.56], raw -0.73 (112 views, 9 blocks). **On the filmed path of the other clips:** -0.58 dB [-0.74, -0.44] colour-fitted, raw -0.58 [-0.75, -0.43] (86 views, 19 blocks; 35.24 against 35.81 dB).
- **(c) The frozen label, descriptive only** (one leaky arm by design, one seed, one fold): "underpowered: mixed (on-path guard)": the gain passes every check and the on-path guard fails (the -0.58 dB above).
- **(d) The training-set premium is small.** The same build on the 100 clip-4 frames it WAS trained on, against stock: primary mask +13.95 [+12.60, +15.25] colour-fitted, +16.31 raw; observed pixels +12.30 [+10.46, +14.14], +14.70 raw. Trained frames minus never-trained frames: **+0.24 dB** (primary mask, colour-fitted), **+0.34 dB** (observed pixels, raw). The old headline was a training-set score in its form; in its size, memory is about a third of a dB out of fourteen.
- **Prediction against outcome.** Predicted +12 to +16 dB raw on observed pixels; read +14.4.
- **Pictures looked at** (three off_odd views fixed before any X21 score was read, positions 10, 50, 90 of the sorted list: frame_01243, frame_01403, frame_01563; `runs/investigate/13-next/ceiling/sheet_off_odd/`, tool `scripts/sheet_x21.py` = X19's `sheet_pair.py` with the evaluator's `leaky` mark and a refusal of any view an arm was trained on; job `x21_sheet`, small, exit 0). Positions 10 and 50: stock's picture is streaks, blown-out blobs and a purple smear where the wall with the clock, the window and the table are; `half` shows the photo, down to the clock's numerals and the things on the table. Position 90: stock is already readable, with dark smears on the fridge and round the far window; `half` is the photo. Numbers and pictures agree.
- **A side reading nobody predicted, to be tested before it is believed.** At a fixed 30,000 steps, 100 more photos made the picture 0.58 dB worse on the filmed path of the OTHER clips and 0.7 dB worse at gap views (observed pixels), with 5 % fewer pieces. The note named the candidates in its limits (fewer passes per photo: 68 against 87; the scene scale now includes clip 4). It matters beyond this lane: the two showcase builds the owner looks at are trained on 1,200 photos at the same 30,000 steps, 25 passes per photo, and training length has never been varied in this program. One seed; intervals are over views.
- **What stands.** (1) The size of "the camera goes there" holds on frames that were never trained on: +12 to +16 dB, against at most about +0.8 dB for any software arm and +1.5 to +2 dB for the oracle-depth route. (2) off_odd frames sit 0.067 s from a trained frame of their own clip and 0.023 scene units from a trained camera: this is the upper end of a re-film, as the note says, not what a new, different pass would give. (3) leave2's +18.7 is not restated.
- **Replacement wording applied** in `OFFPATH_CAUSES.md` (section 0 line 9, section 4 line 113 and the table row, section 6 item 2, section 8 H-next), as fixed above: the numbers are replaced by the restated sentence; the earlier +13.2 / +18.7 stays quoted as scored on trained frames (all3); the size-dependent words are left as they stand, for the owner.

## X23 (lane V1). Viewer parity: does the browser show what was scored? (workflow lane `viewer`, proposal `runs/investigate/13-next/proposals/viewer.md`; this note written 15 November 05:53 EST, before any score of record exists)
- **Asked.** The workflow's lane `viewer` (a script's task, not an owner message): build V1 up to the run of record, which starts only after this note is committed. Standing owner words, quoted in X19: "i want you to continue, dont stop" (about 00:40) and "no limit, keep going dont stop" (about 04:15). Nothing here changes a default: the run is a measurement; an arm becomes the viewer's default only by the readings below and the owner's word.
- **Question.** At native size (1914 x 1074, pixel ratio 1), how far below the gsplat render of the SAME pieces is the browser's picture (Spark 2.4.0 drawing `scene.spz` in Chromium), against the real photo at filmed cameras? And how much of any gap do viewer switches and the load format recover, without retraining?
- **Why it matters.** Every dB in this program is a gsplat render; the owner sees Spark. He spends nearly all his time on or beside the filmed path (the reliable range is a thin tube, kappa* 0.023 to 0.028), where the model reads 30 to 35 dB. A renderer loss there is fully visible, and getting it back needs no training. G2d saw "the same view, softer and a little brighter in the browser". The room's browser picture has never been put in dB.
- **What is run** (code under `runs/investigate/13-viewer-parity/`, git-ignored; viewer hooks on branch `viewer-parity`, commit 05a0dcc, not merged).
  - **Bundles.** The showcase `owner_room4_all3` (= `runs/make/owner_room4/all3/bundle`, 877,006 pieces, `scene.ply` 217,499,019 B). The fold bundle `vp_leave4` (= `b_leave4`, exported from `runs/rvv/owner_room4/models/stockF/2063dc2/leave4_s0` with `--rebuild-splats --max-splats 2000000 --frame-max-side 1914`: 862,422 pieces, 344 cameras, no held-out name among them).
  - **Views (written before any picture, `poses/`).** S_on = 60 all3 training cameras: 20 per clip, indices 0, 20, ... 380 of each clip's name-sorted list, at the all3 bundle's own cameras. S_held = fold leave4 on / gap / off, 30 / 30 / 40. "Every k-th entry from entry 1" has no whole k for 86 or 112 entries, so k = length / target (on 2.8667, gap 3.7333, off 5.0) and entries 1 + floor(i k). Cameras come from `load_colmap_scene(<scene>, prepared_full/images)`, the trainer's call. For S_on (`<scene>` = `prepared_full`, its own camera at 1914 x 1074) that call scales by 1: these are the all3 bundle's own cameras. For S_held (`<scene>` = the fold scene, benchmark camera 957 x 537) it scales the benchmark camera by exactly 2, as the fold trainer did (on_00: fx 876.52 = 2 x 438.26, centre 958.0, 538.0); see change (8). The proposal is inconsistent here (`viewer.md` lines 36-38): it asks for "the call X19's trainer made" and also says "never rescale benchmark-size cameras", and that call is such a rescaling. The trainer's call is kept: it is the camera the fold model was fitted at, the same for R_ply and every arm. (Wording corrected 06:35 after the review, finding F1; no camera changed.)
  - **Arms (browser).** Every arm carries `pr=1&tidy=0&haze=0&sync=1`. B0 = defaults · B1 = `ext=1` · B2 = `file=ply&ext=1` · B3 = B2 + `stddev=3.33&maxpx=4096&minalpha=0.00392` · B4 = `sort=radial` (diagnostic, never adopted). For B3 the proposal wrote 3 and 0.0039. The values used are read from gsplat 1.5.3 before any data: `ProjectionEWA3DGSFused.cu:164` `extend = 3.33f`, `ALPHA_THRESHOLD` = 1/255. gsplat has no pixel-radius cap, hence 4096. Spark's defaults (`spark.module.js:12268-12273`): maxStdDev sqrt 8 = 2.828, maxPixelRadius 512, minAlpha 0.5/255. The page reports them (`A.cut`).
  - **Driver** `scripts/parity_shots.mjs`, one page per (bundle, arm), viewport 1914 x 1074, deviceScaleFactor 1, path line off, photo alpha 0. Per pose:
    - `setCameraExact` (full K, principal point included), then 10 animation frames + 300 ms.
    - Then the **settle** loop. Read twice, 3 frames + 150 ms apart. The pair is accepted when it is identical or at least 50 dB apart. Otherwise the later read starts the next pair, at most 12 extra pairs.
    - The accepted first read is written losslessly.
    - At the first 6 poses of every page, one **late read** 10 frames + 1500 ms later (`late_db`).
  - **Frame rate.** `bench(200)` twice at the first view; the second call is the reading. The view is the exact pose released by `clearCameraExact` (bench turns by yaw and pitch, so it runs at the viewer's explore field of view, the same for every arm). `fps_raf` (the frame loop's own rate, `sync=1`) is descriptive.
  - **References** `scripts/gs_ref.py`: R_ply (the bundle's `scene.ply`) and R_spz (the decoded `scene.spz`), by `tricks.raster` (the lane scorer's call: classic, eps2d 0.3, near 0.01, black).
  - **Scorer** `scripts/score.py`: gates KA1 to KA5 first (exit 4, no reading), then PSNR raw and colour-fitted and LPIPS (vgg) on the whole picture against the photo and against R_ply, with 2,000 paired bootstrap draws, seed 0.
  - **Sheet** `scripts/sheet.py`: photo | R_ply | B0 | best arm, 1:1 centre crops at on3_c0_000, on3_c1_000, on3_c2_000, off_00, off_01, off_02.
  - **Snap photo (step 6)** `scripts/snap_frames.py` + `snap_overlay.mjs` + `snap_score.py`. The all3 frames are rebuilt at max side 1914, quality 92, by the exporter's own `export_frames`, in a linked copy of the bundle. Then snap at the 60 S_on cameras with the photo fully on, old frames (today: max side 1297, quality 85) against new.
- **Changes against the proposal, all fixed before any score of record.**
  - (1) B3's values and the fractional strides, as above.
  - (2) Step 6 is read from a **page screenshot**, not `readRGB`: the snapped photo is an `<img>` over the canvas, not in the WebGL buffer. Every element but the photo and the canvas is hidden. Its known answer KA_S6 needs at least 45 dB.
  - (3) "Under 1 GB" = the rebuilt bundle folder with every link followed.
  - (4) The fixture bundles are padded to 123,457 pieces with pieces that are never drawn. The viewer refuses a smaller bundle: the first fixture run at 05:29 failed with "Invalid index", HTTP 416.
  - (5) KA2's wording (below).
  - (6) The settle loop and the late read (below). Neither changes a written pixel's meaning.
  - (7) A torn-capture guard on step 6 (below).
  - (8) S_held is drawn at the fold trainer's camera (twice the benchmark camera). The X19 second finding (05:35) says this camera is off the full-size photos' own by focal 0.157 % and centre 0.5 px. R_ply and every arm share it, because it is the camera the fold model was fitted at. So the error against the photo, up to about 1.5 px at the picture's edge, is common to all arms. S_on (all3, own cameras) is not affected.
  - (9) In (b), "on S_held on + gap the raw mean gains" reads the proposal's "it gains (mean > 0)" (`viewer.md` line 84), which names no PSNR form, as RAW PSNR against the photo: the mean over the 60 pooled on + gap views of [PSNR(Bk) - PSNR(B0)] above 0. Colour-fitted PSNR there has no pass mark (the per-view rows hold it). This reading was in this note (05:53) and in `score.py` (saved 05:55:51, lines 15 and 168-172) before any score of record; it is declared here as a change at 06:35, after the review (finding F2).
- **Known answers, run on fixtures and training cameras before any score of record** (tool checks, no pass mark on method quality):
  - **KA1 (pose and lens):** each piece's centroid within 0.5 px of K[R|t]X at 4 fixture poses (camera 0, principal point moved twice, camera moved sideways). PASS: worst B0 0.192 px, B2 0.011, R_ply 0.0057, R_spz 0.0053.
  - **KA2 (colour path):** the plane's interior **median** per channel equals 64 / 128 / 192 within 1 level, for B0, B2 and R_ply. PASS: medians exactly 64 / 128 / 192 in every row.
    - Restated at 05:44 by the file clock, before any score. The first form ("EVERY interior pixel within 1") failed on the gsplat reference itself: 5,354 of 1,315,129 pixels were 4 or more levels dark where the fixture's pieces meet. That is a rasterizer property; a gamma, channel-order or scale error moves the median by tens of levels.
    - Descriptive: share of pixels within 1 level is B0 0.984, B2 0.926, R_ply 0.991. Mean minus exact: B0 -0.77 / -0.72 / -0.47, B2 -0.59 / -0.69 / -0.24.
  - **KA3 (export):** R_ply at 10 fold training cameras against `tricks.raster` on the fold checkpoint, at least 60 dB. PASS: min 105.54 dB.
  - **KA4 (repeatability):** the accepted pair agrees (identical or at least 50 dB) at every pose. PASS on 32 of 32 fixture poses (run 3).
    - The **first** pair disagreed at 4 of 32: fx_tex `cam0_side`, every arm, 5.87 dB, one extra pair each.
    - In run 2, before the settle loop existed, the first read at 2 of 32 poses was all black and the next one right. The cause is not established: Spark sorts in a worker and sets its draw count when the sort returns.
  - **KA5 (alignment):** the horizontal shift sweep of PSNR(B0, R_ply) peaks at 0. PASS on 4 of 4 fixture poses, horizontally and vertically. On the record it is a gate: at least 57 of 60 S_on views.
  - **KA_S6 (step-6 overlay):** frames that are byte copies of the photos come back at 58.23 / 59.75 / 59.61 dB (bar 45), natural size 1914 x 1074, at 0,0, full size.
  - **Defaults unchanged:** the branch's default page and the base tree's page are identical pixel for pixel at 1914 x 1074. The evidence is the reviewer's own check (`review/defaults/r_defaults.json`, job rv_v1_defaults): default pages in the order base / branch / base / branch, at the default start and 3 saved poses, read by `gl.readPixels` after drawDirect (no screenshot): 20 of 20 comparisons identical byte for byte. The existing playwright check, base against branch (1280 x 720), reads 50.27 dB at the default view and 49.80 dB after H; it compares page screenshots with the HUD on, and its two pairs differ only in 55 pixels, a 7 x 9 px box at x 77-83, y 21-29: the last digit of the HUD's frame rate ("fps 56.9" against "fps 56.4", looked at). Those four screenshots are not torn (0 mirrored rows); the torn ones of incident iii are `defaults_base` and `defaults_branch2` (170 rows each), the first evidence offered for "identical", now replaced by the readPixels check. (Cited 06:36 by the clock after the review, finding F3.)
  - **Rerun, decided 05:50.** The driver (late read) and the overlay (torn-capture guard) changed after these ran, so the fixture shots and KA_S6 are run again. The record jobs refuse to start unless `ka_fixtures.json` and `snap/ka_s6.json` say pass. Results go in the first addendum.
- **Readings, fixed before data (the proposal's section 5, with change (9)).** G = mean over S_on of [PSNR(R_ply, photo) - PSNR(B0, photo)], raw, with the interval from 2,000 bootstrap draws over views.
  - **PARITY HOLDS:** G at most 0.5 dB AND mean PSNR(B0, R_ply) at least 35 dB. No viewer change, measurement only.
  - **VIEWER LOSES:** G at least 1.0 dB with lower bound above 0.5. An arm Bk is adopted only if ALL of these hold:
    - (a) it recovers at least 50 % of G on S_on (raw), lower bound above 0;
    - (b) on S_held off, raw and colour-fitted are each not below B0 by more than 0.1 dB, and on S_held on + gap the raw mean gains (above 0);
    - (c) LPIPS on S_on is at most B0 + 0.005;
    - (d) the frame rate is at least 30 fps or at least 0.7 x B0's, same session;
    - (e) the sheet agrees: looked at and written down before the verdict.
    - The smallest passing arm wins, in the order B1, B2, B3.
  - **SMALL GAP:** anything else. An arm is adopted only if it passes (a) to (e) and recovers at least 0.4 dB.
  - **Snap photo:** adopted if the overlay's PSNR against the photo rises by at least 3 dB at S_on AND the rebuilt bundle stays under 1 GB.
  - **Descriptive:** R_ply - R_spz = quantisation; R_spz - B0 = Spark's path; B1 to B3 split it. B4 is never adopted.
- **Predictions.**
  - The proposer's: gap 1.5 to 4 dB on the path, under 0.5 dB off it; P(gap at least 1 dB) about 0.6.
  - **Mine:**
    - G = 1.2 dB raw, likely range 0.5 to 2.5. P(VIEWER LOSES) 0.45, P(SMALL GAP) 0.40, P(PARITY HOLDS) 0.15: B0 against R_ply at 35 dB or more is a strict bar.
    - B1 recovers under 0.3 dB, and B2 recovers about what B1 does: Spark packs the pieces itself whatever the file, and the SPZ file alone was within 0.03 dB in gsplat.
    - B3 recovers the most.
    - Off the path every arm is within 0.3 dB of B0.
    - Snap photo: a rise of 3 to 6 dB, and a bundle under 1 GB (frames today 102,812,785 B at 1297 px).
- **Cost.** Estimate about 0.6 GPU-hours with the shared-card slowdown of X19. The browser part (10 pages, 800 poses, about 1 s each) is about 20 minutes, references about 5, LPIPS scoring about 5, step 6 about 10 (frames on the CPU). Job timeouts: references 1,800 s, shots 3,600 s, snap 1,800 s, score 3,600 s. Every job goes through `tools/gpuq.py`, never beside a training, and the owner's viewer on port 5391 is never touched.
- **Limits known in advance.**
  - Readback is the canvas, not the monitor: colour management after the canvas is not measured.
  - One room. The pieces are the same in every arm, so seed noise does not enter; view noise is in the interval.
  - B2 and B3 load a 217 MB PLY: a slower first load, recorded in seconds.
  - The frame rate at fixture scale (12,000 to 27,000 fps on 200,000 pieces) is noise; only the record pages' figures are read.
  - S_held carries the camera error in change (8). It is common to all arms, but a sharper arm may lose a little more to it than a softer one, which would bias (b) against B2 and B3, not for them.
  - The settle loop cannot tell a picture that is still changing slowly from a final one. The late reads measure that at 6 poses per page.
- **What follows each outcome.**
  - **PARITY HOLDS:** record "the owner sees what was scored" with the figure; this lens closes; no viewer change.
  - **VIEWER LOSES or SMALL GAP with a passing arm:** write (e) from the sheet. Then the arm goes to the owner as a proposed default with its numbers, sheet and frame rate. It is set on `main` only on his word, through the merge protocol.
  - **No arm passes:** record the gap and its split (quantisation against Spark's path). The next step is a design note on Spark's path (the cut-offs and SH packing named by the split), not a default.
  - **Snap photo adopted:** the rebuilt frames go to the owner as a second bundle beside `owner_room4_all3`, not replacing it.
- **Incidents before data** (recorded, none changes a reading).
  - (i) The two lane vite servers (5397 and 5398) first started with vite's default cache folder. Through the worktree's `node_modules` link that is main's `viewer/node_modules/.vite/deps`, and they re-optimised it. The lane config `jobs/vite.lane.config.mjs` (own cache folder) is used for any new start. The owner's viewer on 5391 was not restarted or contacted. After the review (finding F4), 5397 was stopped by PID at 06:36:48 (args checked first) and started again at 06:36:52 with the lane config (node pid 1857767); main's cache file is unchanged since 05:27:22. Every known answer was run again on it and passes with the pre-review figures, except the descriptive late-read count (29 of 32 identical, was 28) (`HANDBACK.md`, "After review").
  - (ii) The first branch page of the defaults check started at another height, with the toast "No floor was filmed here: flying", 15.14 dB from both other pages. The second load was identical to the base. This looks like a start-up race in the existing viewer; the hooks are not called on a default page.
  - (iii) Torn page captures: in 3 of 11 viewer-check screenshots (`defaults_base`, `defaults_branch2`, `range_on_path`), the bottom 170 rows are an exact copy of the top 170. readRGB is not a screenshot and is not affected. Step 6 is a screenshot, so it gets a guard: `png_wrap.mjs` retakes a torn capture up to 4 times, else it is a driver error. `snap_score.py` checks again on its own and refuses to score a torn picture. Both agree with the Python scan on the 9 lane screenshots tested.
  - (iv) Two time stamps typed into code comments ran ahead of the clock (05:55 and 05:58 for edits saved at 05:44); corrected to the file times.
- **Run of record (in order, by the orchestrator after this note is committed).**
  - `bash jobs/serve_lane.sh start`
  - `rec_refs.sh`, `rec_shots.sh` and `rec_snap.sh` as normal gpuq jobs.
  - Then `rec_score.sh`.
  - Then the sheet is looked at and (e) written.
  - The verdict is read from `score_record/verdict.json` and `snap/score_record.json`.
  - Exact lines: `HANDBACK.md`.
- **Addendum 1 (15 November 06:10 EST, by the clock; still before any score of record: no record reference, shot, snap or score exists).**
  - **Rerun of the fixture shots** (run 4, job 20261115-105054-b06d34, exit 0, end 05:55:46) with the late read in the driver. KA1, KA2, KA5 as above. KA4: the accepted pair agreed at 32 of 32 poses, and the FIRST pair already agreed at all 32 (no extra pair; run 3 needed one at 4 of 32, run 2 read black twice). The first-read cause stays unestablished: it is timing-dependent, so the settle loop and the gate below stay.
  - **KA4b (late read), added to the record gates in `score.py` at 05:55 by the file clock (file saved 05:55:51):** at the first min(6, n) poses of every page, the late read (10 frames + 1500 ms after the accepted read) is identical to the written picture or at least 50 dB from it; a failure prints no reading (exit 4). The count of first pairs that disagreed per page is written beside it, descriptive. On the fixtures: 32 late reads, 28 identical, 4 at 81.09 dB or more.
  - **KA5 bar written as ceil(57 n / 60)** in `score.py` (= 57 at the record's 60 views, unchanged); only the scorer known answer below, with 3 views, uses another n.
  - **KA_S6 rerun with the torn-capture guard** (job 20261115-105054-f7c1a7, exit 0, 05:55:51): 58.23 / 59.75 / 59.61 dB (bar 45), 0 retakes at every view.
  - **KA_SC (the scorer itself)**, `scripts/score_smoke.py`, synthetic pictures only (photo = a fixed textured picture, each image = photo + Gaussian noise of a set sigma, so every answer is known from numpy): 3 S_on + 5 S_held views at 1914 x 1074, run on the CPU (05:56:39 to 06:10:02). PASS. Positive pass: gates pass, G = 6.00436 dB (numpy 6.00436), reading VIEWER LOSES, B1 fails (a), B3 fails (d), candidates [B2], sheet written and looked at (photo | R_ply 36.07 | B0 30.06 | B2 35.05 dB, as the sigmas give). Negative pass (one late read at 30 dB): exit 4, gate KA4b named, no verdict written. Output `logs/score_smoke/score_smoke.json`. The GPU copy of this job (20261115-110807-69ed74) was cancelled while pending.
  - Nothing above changes a reading, an arm, a view or a bar of the record.

- **Committed by the orchestrator 07:00 EST, 15 November, as X23, after the lane's second independent review returned OK (`runs/investigate/13-viewer-parity/review/REVIEW.md`; the first review, `REVIEW_round1.md`, asked for the wording fixes F1 to F4 recorded above); the run of record (references, browser shots, snap frames, then the score) is submitted only after this commit. The reviewer's own rerun of the fixture known answers (`review/r2/`) is read before the record is. Nothing in this run changes what the owner's viewer on port 5391 shows.**
- **Record run 1 is VOID by the note's own gate (recorded 08:06 EST, 15 November, by the orchestrator; no reading exists).**
  - Jobs: references exit 0, browser shots exit 0 (07:01 to 07:44), snap frames exit 0, score exit 4 at 07:59: `score_record/gates.json` has `fail = ["KA4b"]` and no `verdict.json` was written. KA1 to KA5 passed (KA4: 800 pairs, worst 50.2 dB; KA5: 59 of 60 views peak at 0).
  - What failed: at 11 of the 60 poses with a late read, the late read is about 7 dB from the written picture, because the written picture is ALL BLACK. Counted from the shot records and the pictures' brightness alone (no photo, no reference): 129 of the 800 written pictures are black (all3: 1 / 17 / 17 / 16 / 20 of 60 for B0 to B4; leave4: 0 / 21 / 9 / 13 / 15 of 100). The FIRST read after a camera change was black at 19 to 45 of 60 poses per page on all3 and 24 to 86 of 100 on leave4; the settle rule ("two reads that agree") accepted two black reads in a row. On the fixtures a black first read was rare (0 of 32 in run 4), so the fixtures did not exercise this.
  - The capture hook renders and reads in one step, so the splat library drew nothing in that render: a defect of the capture on scenes of real size, cause not yet established.
  - Seen of the record data by the orchestrator: `gates.json` only. Its alignment rows print PSNR(B0, R_ply) at shift 0 for on-path views of all3: 32.7 to 34.6 dB at the first 13 views. That is the quantity of PARITY HOLDS' second clause (bar 35 dB); it is recorded here as seen before the rerun. No browser-against-photo number was printed or read.
  - What stays: the gsplat references (`refs/`), the arms, views, readings and bars as committed. What is void: every browser picture of `shots/record/` and the snap scores (kept on disk as evidence, never scored).
  - What follows: the capture is repaired using browser-against-browser quantities only (black count, agreement of two reads, late read), with the cause shown by an experiment that switches the black reads on and off, an independent review, and an addendum here BEFORE the record is shot again (`runs/investigate/13-viewer-parity/ORCH_NOTES.md`, last section; `HANDBACK_FIX.md` when it exists). The repair also answers a question for the owner: whether the frames on screen go black after a camera jump, or only the capture's own render does.
- **Addendum 2 (09:42 EST, 15 November, by the orchestrator; before any picture of record 2 exists). The capture defect is explained and repaired; record 2 is shot with the arms, views, references, readings and bars of the note unchanged.**
  - **Cause, shown by an on/off experiment and confirmed by an independent reviewer in the library's code.** The splat library's depth sort (Spark 2.4.0 `driveSort` -> `readbackDepth`) reads back through three.js 0.180.0 `readRenderTargetPixelsAsync`, which keeps a PIXEL_PACK buffer bound while it awaits a GPU fence (three.module.js lines 17811 to 17834). A `gl.readPixels` into an array issued in that window fails with INVALID_OPERATION (1282) and leaves the array all zeros, alpha included. The canvas held the drawn frame all along: the black pictures were failed reads, not black renders. Switching data (`shots/diag_before/`, 60 reads on all3 B2 and leave4 B1): black exactly when the buffer is bound (15 of 15 black reads bound with error 1282; 0 bound and not black; the repaired read of the same draw is never black; repaired = old on 45 of 45 unbound reads).
  - **What else was wrong with record 1, so that it is void as a whole and not only at its 129 black pictures.** (1) At record 1's timing (10 frames + 300 ms after a camera change) the sort for the new view was still running at 17 of 20 reads per page: its non-black pictures may be drawn in the previous view's order. The reviewer measured such pictures: not black, down to 11.0 dB against the settled picture of the same pose. (2) Its frame-rate figures are invalid: the bench's 1-pixel read failed the same way and returned at once (16,129 to 95,238 fps printed; I had seen 16,129 in a shot record this morning and passed over it). (3) Its snap frames were taken with the same settle.
  - **The repaired capture** (branch `viewer-parity` at 1e37b7c291cb, worktree clean at 09:42 EST; test hooks only: `viewer/src/main.ts` +72 / -5; the default page is byte-identical to the base tree on 20 of 20 comparisons by the reviewer; the owner's viewer on port 5391 is not served from this branch). `readRGB` reads with the pack buffer unbound and binds it back. Driver `scripts/parity_shots2.mjs`: after the camera is set it waits for the library's own state (`sparkState().settled`: no sort running or queued, the last sort made for this view by the library's own rule, pieces > 0); a read counts only if settled, GL error 0 and not all black (rejections counted by reason); the pair rule is unchanged (two reads identical or at least 50 dB apart, at most 12 extra pairs); a late read (10 frames + 1,500 ms) at EVERY pose; 30 s per pose at most, then a FAILED row with no picture. Frame rate for criterion (d) from `benchSafe` (the same bench with a read that cannot fail silently; failures counted); the criterion's wording is unchanged.
  - **Gates of record 2, fixed now.** KA1 to KA5 as committed, read from the repaired fixture run (`ka_fixtures2.json`). KA4b is now the late read at every pose of every page (it was the first 6). New gate CAPTURE: the driver is `parity_shots2`, no all-black written picture (counted in the driver and again from every PNG), no FAILED row, the all3 frame rates present with 0 bench errors. Any gate failing prints no reading (exit 4). The scorer refuses record 1's folder (exit 3).
  - **Proofs, browser against browser only on the real bundles** (no browser picture of a real bundle was compared with a photo or a reference by the builder or the reviewer; the reviewer checked the scripts and logs for it). Fixtures: KA1 worst 0.192 px, KA2 exact, KA4 32 of 32, KA4b 32 of 32 at every pose, KA5 4 of 4; 29 of 32 fixture pictures byte-identical to the run before the repair. Scorer known answers: 8 of 8 cases, each new gate failing on its planted case (builder), 6 of 6 planted cases (reviewer). Real bundles: builder 210 poses on all3 B2, leave4 B1, leave4 B3: 0 failed, 0 black, 210 of 210 late reads identical, 0 rejected reads, including the 37 poses that were black in record 1; reviewer 100 poses on all3 B4 and leave4 B2 with a training on the card throughout: 0 failed, 0 black, 100 of 100 late reads identical. Stale pictures that are not black: 64 early reads rejected by the settle rule, 64 of 64; the accepted picture is byte-identical whichever pose the camera came from, 16 of 16.
  - **For the owner (not a reading of this experiment): what the screen shows after a camera jump.** No black frames (0 of 720 of the frame loop's own frames after a jump on two pages; black frames exist only in the first 0.16 s after the page loads, before the first sort). After a jump the previous view's draw order is shown for about 0.15 to 1.5 s (measured with a training on the card and a probe that slows each frame); after a far jump that brief picture is far from the final one (11 to 14 dB on all3).
  - **Record 2.** Ten page jobs `v2_rec_<page>_<arm>` (normal priority, one at a time in the queue's big lane; `jobs/submit_rec2.sh shots`) into `shots/record2/`; the same arm queries and pose files as record 1 (the reviewer compared the strings). The gsplat references of record 1 (`refs/`) are kept: they do not depend on the browser, and KA3 passed. **The snap frames are retaken** (`submit_rec2.sh snap`, into `snap2/`): record 1's used the old settle, and its score file has not been opened by anyone and will not be. Then `submit_rec2.sh score` into `score_record2/`. A page job killed at its timeout leaves pictures without a record: that folder is moved aside, logged and never scored, and the page is shot once more; a second failure of the same page ends X23 with the tool fault recorded.
  - **Frame rate (d) and other work on the card.** The pages run alone in the big lane; a small job of another lane can still run beside one. Before (d) is read, the queue records are checked for a job overlapping an all3 page; an overlap is named beside the figure and that arm's (d) is then not used to adopt or reject it.
  - **Seen before record 2, declared.** By the orchestrator: record 1's `gates.json` only, whose alignment rows print PSNR(B0, R_ply) at shift 0 for the first on-path views of all3 (32.7 to 34.6 dB at 13 views); those pictures may be in a stale order, so the figures are not a preview of record 2. No browser-against-photo number of record 1 was printed or read by anyone; `score_record/` holds only that gates file.
  - **Orchestrator's prediction for record 2 (written with the above seen).** Mean PSNR(B0, R_ply) on S_on 35 dB (33 to 38); G 0.3 dB (0.0 to 0.8). Reading: PARITY HOLDS 0.40, neither 0.45, VIEWER LOSES 0.15. Arms: B2 (`file=ply&ext=1`) the likeliest to close most of whatever gap there is; none adopted by all of (a) to (e) more likely than not (0.6).

## X19b. X19 again with the camera defect removed: the current recipe against stock at FULL size on photos whose camera is exactly twice the benchmark camera (decided in the X19 entry, 15 November 05:35 EST, commit c5b5d70; this note written 06:12 to 06:16 EST, before any X19b training exists; its writer has not seen any X19 score of record)
- **Why.** X19's second finding: the ten X19 fold trainings were told twice the benchmark camera while the full-size photos (`prepared_full`) came out of their own undistortion canvas (focal length 0.157 % shorter, centre 0.50 px lower), so photos and cameras disagree by up to about 2 px at the picture edge in both arms; and through the x2 route a perfect full-size model reads only 35.2 to 36.4 dB on the path, which compresses on-path differences (X19's estimate: to about 0.4 of their size, independence not tested). X19b removes the defect from the trainings AND from the route.
- **Question.** With photos that agree with their cameras, does X19's comparison read the same way? Hypotheses as X19's: H-a, stock is more than 0.5 dB better than the current recipe on the path on each of the three folds; H-b, off the path the current recipe is not better than stock by the project's rule.
- **What differs from X19, and nothing else: the photo folder** `runs/make/owner_room4/prepared_full2x/images` (1,599 photos, 1914 x 1074, JPEG quality 95; `runs/investigate/14-recipe-fullsize-b/build_repaired.py`, sha256 7c99827f; record `prepared_full2x/prepare_full2x.json`, sha256 07264f76). Each photo is the source video frame undistorted (cv2 remap, cubic) straight onto a canvas whose camera is exactly 2 x the benchmark camera of its clip (clip 0: fx 1668.844, fy 1670.372, cx 958.0, cy 538.0 = 2 x 834.422, 835.186, 479.0, 269.0; the old set's 1666.213, 1667.750, 957.499, 537.499), so the trainer's doubled camera is the photos' own camera (checked: 0.0 px on all 1,599 photos through the pinned loader). Names change with it: models `runs/rvv/owner_room4/models/stockG/2063dc2/leaveK_sS` and `curG/...`, roots `runs/rvv/full2c` (route check, leave4) and `runs/rvv/full2` (of record), job names `x19b_...`, launcher `runs/investigate/14-recipe-fullsize-b/submit_full_b.sh` (X19's `submit_full.sh` with only these names and the photo folder changed: after renaming, the two files differ in their header comment and, added after review, in one test in `verdict`: the photo folder of the ten models, known answer (1) below).
- **The same as X19** (4929e83 and its amendments): `stock` = `afterframe.recon.train_gsplat`, no switches; `cur` = `afterframe.recon.train_a2 --thin 1.0 --needle 1.0 --depth-inv runs/rvv/owner_room4/depth_clean/leaveK/aligned_clean.npz`; pinned trainer 2063dc2, 30,000 steps, the clean fold scenes `runs/rvv/owner_room4/scenes/leaveK` with their lists, start points and clean depth maps; seeds: leave4 0, 1, 2 per arm, leave2 and leave3 seed 0 (ten trainings). Scoring: frozen evaluator bb660df, arm form `NAME=RUN,x2`, reference depth, masks and geometry copied from `runs/rvv/rec2` with their signatures, X15's benchmark-size seed-0 models as extra arms `bstock` and `bcur` in every scoring job; verdict by the X15 driver (pin-eval2 f3aac90, `afterframe.eval.holdout_verdict --cand cur --base stock`, `RD/steps/VERDICT_RULE.md`), then the RVV comparison as in X15.
- **Readings for the default, X19's, word for word, applied to the X19b scores of record (root `runs/rvv/full2`):** "**Stock confirmed at full size:** the driver does not label the current recipe better or ahead, AND the on-path guard fails again on all three folds (the current recipe more than 0.5 dB below stock, interval's upper end below 0). **Recipe holds at full size:** the driver labels the current recipe better or ahead on leave4 AND its on-path loss is at most 0.5 dB on every fold. **Anything else: mixed**, the table goes to the owner as it is. No stopping early on the leave4 seed-0 pair: all ten trainings run whatever it reads." **How the on-path clauses are read (added after review, before any X19b data; X19's words above unchanged):** each on-path clause is read per fold from `folds.<fold>.on.refined` of the verdict json (`verdict/cur_vs_stock_verdict.json`; refined = colour-fitted), and raw is never read; "fails" means gain < -0.5 AND hi < 0; "loss at most 0.5 dB" means gain >= -0.5; "again" adds no condition; the driver's worst-fold point check (`onpath_not_worse_than_0.5`) is not the reading.
- **Supplementary full-resolution on-path score, declared now, before any X19b model exists.** As declared for X19 (5c8eff6), with the X19b names: each full-size model rendered at the camera it was trained with against the full-size held-out photo of the folder it was trained on (the scorer reads that folder from the model's own record), the official on-path mask doubled (nearest), the frozen evaluator's own scoring functions, raw and colour-fitted; the values replace only the on-path values of the full-size arms in a copy of the scores (root `runs/rvv/full2_fr`, gap views beside them as a descriptive line), read by the SAME driver with the SAME rule. Tool: `runs/investigate/14-recipe-fullsize-b/fullres_b/` (scorer and root builder byte-identical to X19's, checked by sha256 at start; the wrapper refuses, exit 68, when any x2 arm it reads was not trained on `prepared_full2x/images`). **Reading: printed beside the official one; where the two disagree about the on-path guard, the result is mixed** (in the sense above), and the writer of the result says which of the two they believe and why. **Pinned after the second review, before any X19b data:** the full-resolution reading uses the definitions of the bullet above word for word, on `folds.<fold>.on.refined` of `runs/investigate/14-recipe-fullsize-b/verdict/cur_vs_stock_verdict_fr.json`, written by the same driver from pin-eval2 (`afterframe.eval.holdout_verdict --root runs/rvv/full2_fr --cand cur --base stock --rule RD/steps/VERDICT_RULE.md --out` that file); "disagree" means that the two roots give different readings among stock confirmed / recipe holds / mixed.
- **Known answers, before any X19b score is read.** X19's three, with the X19b names: (1) each new model's record shows `prepared_full2x/images` and the clean fold scene, and the evaluator accepts it WITHOUT the `leaky` mark and only WITH `x2` (`submit_full_b.sh verify_t1`; its control `verify_control` was run at 06:14: X15's benchmark-size stock model accepted at x1 and refused at x2, PASS, again at 06:43; `verify_t1` prints the photo folder without testing it, and its trained-size check cannot tell the old set from the repaired one, both 1914 x 1074; corrected after review: the photo folder is tested by `submit_full_b.sh verdict` before the known answers and the driver, the realpath of each of the ten models' recorded `images` must be `prepared_full2x/images` or it stops (exit 3) and no verdict is read; it stops on X19's ten real models (10 of 10 not on the folder) and passes or stops as built on 60 constructed ones, `after_review/photo_check_test.log`; `fullres_job_b.sh` exit 68 tests the x2 arms it reads as before); (2) in every scoring job `bstock` and `bcur` reproduce their stored official scene means to 0.01 dB (`known2c` on the route check; `verdict` runs it on the three folds first and stops on a failure); (3) the first training (stock, leave4, seed 0) is checked (photo size, piece count, time) before the other nine are queued. For the full-resolution score, X19's K1 to K3 (`fullres_job_b.sh known` on `full2c`).
- **Photo-set checks, measured before this note (CPU; `14-recipe-fullsize-b/CHECKS.json`).** The map builder equals the reference canvas map (4 clips); the OLD canvas through the same code reproduces 8 stored `prepared_full` photos byte for byte; the maps agree with cv2.projectPoints to 6.1e-5 source px; the trainer's camera equals the target camera (0.0 px, 1,599 photos). Whole picture, each repaired photo reduced 2 x 2 against its benchmark photo: mean 42.28 dB (sd 0.90, min 38.56 at frame_00373, 45 frames under 40 dB), the old set 35.47 (min 29.64); higher than the old set on all 1,599 frames (by 1.78 to 11.04 dB, mean +6.81). No output pixel samples outside its source frame (0 per frame, every clip; the old set: 43 pixels per frame of clip 0 reached past the edge). Offset tool (X19's `route_ceiling/offset.py`): planted shifts and scales returned to 0.0025 px; on 48 frames spread over the four clips the largest offset at any probe point is 0.034 px on average, centre (-0.00008, +0.00019) px, against 1.88 to 1.98 px on the old set. **The written bar, under 0.1 full-size pixel at every probe point on all 48 frames, FAILS by the letter on one frame**: frame_00837 (clip 2) reads 0.1013. Then measured (`PAIRED_OFFSET.json`, 11 frames): the same tool on the OLD set of the same frames, against that set's geometry known from its cameras, errs by up to 0.111 px (0.111 on frame_00837 itself); a second, independent tool (`review/analyse.json`) reads frame_00837 at 0.036 px; the two tools differ by 130 to 190 ppm in slope on that frame in both sets; per clip, the repaired set is within 0.005 px and 44 ppm of the benchmark (24 other frames, 6 per clip). The set was accepted after the failure (06:05, on the paired reading; the second tool's reading is from the review, 06:39), and this is recorded as a decision after the check, not as a pass.
- **Route ceiling of the repaired set (CPU, photos only; `14-recipe-fullsize-b/ceiling_b.json`, script sha256 1eb564db).** A perfect model trained on the repaired photos, through the x2 route on the official masks, with the frozen evaluator's own functions. Tool checks first: the floor and shifted-photo rows of `runs/rvv/rec2/<fold>` reproduced per view to 1e-14 dB on the three folds (bar 1e-4), and the same code on the OLD photos reproduces X19's own ceiling file per view to 1.4e-14 dB (10,772 values, every counted mask, raw and colour-fitted). **On the path (band0), colour-fitted / raw: leave4 43.59 / 42.45, leave2 43.86 / 42.65, leave3 43.93 / 42.71 dB** (X19's photos, same code: 35.38 / 35.16, 36.38 / 36.11, 36.08 / 35.82, as recorded in X19); higher than X19's on every on-path view (raw, by 1.84 to 9.99 dB; fold means +7.29, +6.54, +6.88); lowest single on-path view 41.63 raw. Off the path (primary): 44.26 / 42.91, 44.08 / 42.90, 43.92 / 42.65 (X19's 36.91 / 36.59, 36.09 / 35.81, 37.23 / 36.89); gap views 43.61 / 42.23, 43.86 / 42.59, 44.48 / 43.26. What it means: the route keeps a ceiling, about 7 dB higher than X19's; if the errors add independently (not tested), a 1.0 dB difference between models at about 37.8 and 36.8 dB against their training photos prints as 0.77 dB raw (0.81 colour-fitted) through this route, against 0.38 through X19's.
- **Prediction (mine, before data).** H-a and H-b both hold, reading "stock confirmed". The current recipe minus stock on the path, colour-fitted, -0.5 to -1.1 dB on each fold through the route of record (X15 at benchmark size: -0.633, -0.633, -0.736; X19's leave4 seed-0 pointer: -0.379, which X19 estimated at about -0.88 without the route's compression), and somewhat larger in size in the full-resolution reading; off the path on leave4 inside +/- 0.3 dB, the driver not labelling the current recipe better. Stock on the path on leave4 between 35.0 and 38.0 dB colour-fitted through the route (X15's benchmark-size stock 35.81; X19's full-size stock pointer 33.12). Against X19's verdict of record, not seen by me (filled by the orchestrator from e154623): X19 official on-path differences per fold, through the route, refined (= colour-fitted): leave4 -0.374 [-0.477, -0.284], leave2 -0.155 [-0.682, +0.598], leave3 -0.241 [-0.487, +0.045] (raw -0.464 / -0.199 / -0.501); X19 verdict label: mixed by the readings (driver "underpowered: no difference"); I expect X19b's on-path differences to be at least as negative as X19's on every fold.
- **Cost.** Measured on X19's identical job list on the shared card: trainings 3,653 s (stock) and 6,520 s (current recipe), scoring 4,556 s (four jobs): about 4.1 hours of queue time; the full-resolution score about 42 minutes (X19's tool estimate, about 65 at 1.5 x contention); the picture sheet a small job. **The bound: the fixed job list (ten trainings, four scoring jobs, one full-resolution score with its two known-answer jobs, the picture sheet; no job is added) and 7 hours of queue time for it.** If the 7 hours would be passed, the RVV chain on leave2 and leave3 is cut first; nothing else is cut: the jobs still waiting then wait for the owner's word. One job at a time, `nice`d, through the queue; nothing of the owner's is touched.
- **Pictures.** As X19's addendum: after the verdict, fold leave4, the seed-0 pair, off-path positions 5, 12, 20 and on-path positions 2, 5, 8 of `LIST[::8]`, with X19's `sheet_pair.py` and `--full-photos runs/make/owner_room4/prepared_full2x/images`; reported as agreeing with the numbers or not; they cannot move the readings.
- **What follows.** The default changes only on the owner's word. X19b's reading replaces X19's as the answer to the recipe question at full size (`OFFPATH_CAUSES.md` section 8 item 4, `PROGRAM.md` item 4); X19's table is kept beside it as the defective run.
- **Limits known in advance.** X19's limits (one room; leave4's off-path views are 6 time blocks, so the driver's best label for a gain is "underpowered: candidate ahead"; one seed on leave2 and leave3; the joint camera solve is shared with the held-out photos), plus: the repaired set still differs from the benchmark photos by about 42 dB after reduction (not a rescaling of them: the two sets come from different resampling chains), so the route keeps a ceiling, now 42.5 to 43.9 dB on the path (raw to colour-fitted, by fold); the offset check failed by its letter on one frame (above); the repaired photos are a new resampling of the source frames, so X19b's models are not X19's models with a corrected camera: any difference between X19 and X19b mixes the camera with the resampling.
- **Orchestrator's addendum (07:16 EST, 15 November, before any X19b training exists).** (1) **The photo set is accepted, as a decision after a failed check, not as a pass.** Its written check failed by its letter on one frame of 48 (frame_00837: 0.1013 against 0.1 px). Two further tools, each independent of the builder's and each run with planted answers first, read that frame at 0.036 px (first review) and 0.060 px (second review); on 24 fresh frames per review the set is within 0.005 px and 44 ppm of the benchmark per clip, and the same tools return the old set's known defect (-0.50 px, -0.157 %). By construction the trainer's camera equals the photos' camera at 0.0 px on all 1,599 photos. (2) The sentence pinning the full-resolution reading (above) was added after the second review (`runs/investigate/14-recipe-fullsize-b/review/round2/REVIEW.md`: FIX, that one sentence; every other check OK). (3) **My prediction, having seen X19's result:** final reading mixed (probability 0.70), stock confirmed (0.25), recipe holds (0.05). Current recipe minus stock on the path, colour-fitted through the route: leave4 -0.60, leave2 -0.40, leave3 -0.50 dB (each +-0.3); at full resolution -0.75, -0.50, -0.60; off the path on leave4 +0.2 dB (+-0.3), the driver not labelling the recipe better or ahead; stock on the path on leave4 through the route 36.8 dB colour-fitted (36.0 to 38.0). (4) **The 7 hours of the bound count the time X19b's own jobs run** (the sum of their wall times): other experiments' jobs (X23, X24, X20 stage 2) share the queue tonight and may run between them. The run of record is submitted only after this commit: the first training, its check, then the other nine and the scoring.

## X24. Training length of the stock recipe at the showcase setting: 30,000 against 90,000 steps (same schedule, and the schedule stretched x 3) at full size, scored on 150 photos of the owner's room that no model of the comparison was trained on; then, only if it is not ruled out, what the longer training does off the path on fold leave4 (design fixed in the workflow brief of 15 November, after X21's side reading; this note written 07:50 to 07:54 EST and revised after the independent review (`review/REVIEW.md`, FIX, eight fixes) 08:53 to 08:56 EST, both before any X24 training exists; neither writer has seen any X24 score)
- **Why.** X21's side reading (LOG "X21", "a side reading nobody predicted, to be tested before it is believed"): at a fixed 30,000 steps, 100 more photos made the picture 0.58 dB [0.44, 0.74] worse on the other clips' filmed path, with 5 % fewer pieces; the first candidate named there is fewer passes per photo (68 against 87). The two showcase builds the owner looks at are trained on all 1,200 photos at the same 30,000 steps (25 passes per photo, the folds 87), and training length has never been varied in this program. X24 varies it, and nothing else, at the showcase setting.
- **Question.** Does longer training make the stock model of the owner's room better on photos it was not trained on? H-1: 90,000 steps with the 2063dc2 schedule (A90; growth stops at 15,000 as at 30,000, so the extra steps only refine; 86 passes per photo, the folds' figure) is at least 0.5 dB better than 30,000 (A30) on the 150 held photos, whole picture. H-2: 90,000 steps with the growth schedule stretched x 3 (A90s: refinement from 1,500 to 45,000 every 300, opacity reset every 9,000) is at least 0.5 dB better than A30. H-0 (the null): neither moves the picture by 0.2 dB. Part B asks, only after part A: does a 90,000-step model of fold leave4 lose off the path against the stored 30,000-step stock model?
- **Lists** (`scripts/make_lists.py`, sha256 9623afb5; `lists/lists.json`): HELD = every 8th name of sorted `runs/make/owner_room4/prepared_full/lists/train_all3.txt` (positions 0, 8, 16, ...: 150 names, frames 401, 409, ..., 1593, 50 per clip); TRAIN = the other 1,050 (350 per clip); disjoint, union = the source exactly; sha256 source 30b65f37, train_1050 ac21ad69, held_150 0354778d. Bootstrap blocks: the held list cut into 15 runs of 10 consecutive positions, each inside one clip. Picture views: held positions 10 (frame_00481, clip 2), 70 (frame_00961, clip 3), 130 (frame_01441, clip 4).
- **Arms (part A), the design's, word for word in substance.** Scene `runs/make/owner_room4/prepared_full`, `--images images`, its own cameras (1914 x 1074), full size; stock `afterframe.recon.train_gsplat`, seed 0, `--train-list lists/train_1050.txt --test-list lists/held_150.txt`. **A30**: 30,000 steps, pinned trainer 2063dc2 (`.pq/wt/pin-recipe`). **A90**: 90,000 steps, pinned 2063dc2 (growth stops at 15,000). **A90s**: 90,000 steps, `--sched-scale 3` (refine_start 1,500, refine_stop 45,000, reset_every 9,000, refine_every 300), branch `rvv-train-len` at 2d734df (`.pq/wt/train-len`, NOT merged). **A30b**: A30 with seed 1, queued last. Queue order a30, a90, a90s, a30b.
- **What differs between the arms, and nothing else:** the number of steps (A90, A90s), the growth schedule (A90s), the seed (A30b). Against the showcase build `owner_room4_all3_stock`: the 150 held photos are left out of every arm. **The new code** (2d734df on 2063dc2; only `afterframe/recon/train_gsplat.py`, sha256 2b47ede2, and the new `tests/test_sched_scale.py`, 031e3016, change): `--sched-scale K`, integer, default 1, refused below 1; K = 1 runs the 2063dc2 line `DefaultStrategy(verbose=False)` unchanged; K > 1 passes refine_start_iter, refine_stop_iter, reset_every, refine_every = K x the library's own defaults (500, 15000, 3000, 100, read from the dataclass); the means learning-rate decay (already spread over `--steps`), the SH degree ramp and every threshold stay as at 2063dc2. Tests 10 of 10 (written red first); neighbouring tests 48 passed, 8 skipped, before and after.
- **The same as the showcase build and the X19/X19b stock arm:** stock trainer, 2063dc2 for A30, A90, A30b; the full-size photo folder with the cameras it was made with (the X19 camera defect concerns fold scenes paired with this folder, not this scene: here scene and photos are the same build); no depth, no start points other than the scene's own, no switches.
- **Score of record (part A)** (`scripts/score_heldout.py`, sha256 eb8b6113 after review, was 0e37f61b; run inside the frozen evaluator `.pq/wt/pin-eval-b` at bb660df through `pinned_job.sh`): per held view, the whole picture, full size, that photo's own camera (`holdout.load_eval_scene` on `prepared_full`; the model through `holdout.load_splat_arm` with the evaluator's tripwires, size check and camera-frame check): PSNR (`metrics.cap_psnr` of the evaluator's masked PSNR on an all-true mask, cap 60 dB), SSIM (the evaluator's SSIM map mean, uncropped), LPIPS vgg (lpips package, map mean); photo through `holdout.photo_loader` (cv2). Beside them, as a tool check, the trainer's own convention (PIL photo, torchmetrics modules); the run's own metrics.json PSNR must equal it within 0.01 dB on every view, and (after review, fix 3) on every view the columns of record must agree with that convention on the same render: |PSNR uncapped - trainer-convention PSNR| <= 0.01 dB, |SSIM - trainer-convention SSIM| <= 1e-4, |LPIPS - trainer-convention LPIPS vgg| <= 1e-3 (`tool_check`); otherwise nothing is written for that arm. The review planted five scorer bugs (neighbour photo, BGR photo, SSIM of the render against itself, camera off by one, half the picture masked): the old check caught one, this one catches all five (`tests/review_fixes.py` F3). Refusals before anything loads (also re-checked by the reader): trained names not TRAIN in order, any HELD name trained on, test names not HELD, another scene or photo folder, any depth / start-point / from-run input, no checkpoint. The score job prints counts and checks only, never a value.
- **Reading (part A)** (`scripts/reading.py`, sha256 3f5f815e, CPU): d = arm PSNR - A30 PSNR per held view; gain = mean d over the 150; block bootstrap over the 15 blocks of 10, 2,000 draws, `numpy.random.default_rng(0)`, one draw matrix shared by every arm, 95 % percentile interval. Noise = |mean(A30b - A30)|. **Readings, the design's words:** "**LONGER HELPS** = A90 or A90s gain >= +0.5 dB, interval lower end > 0, gain > 2 x |A30b - A30|, LPIPS not above A30's by more than 0.005, SSIM not below. **NOT THE LEVER** = both gains < +0.2. **SMALL** = anything else. Both pass -> the larger gain wins; within 0.1 dB -> A90." How the bars are compared (fixed before any score, HANDBACK P8 and its addendum): gain >= 0.5 - 1e-9; lower end > 0; gain > 2 x noise exactly as written; mean LPIPS(arm) - mean LPIPS(A30) <= 0.005 + 1e-9; mean SSIM(arm) >= mean SSIM(A30) - 1e-12; "< +0.2" as gain < 0.2 - 1e-9; "within 0.1" as |difference| <= 0.1 + 1e-9. Without A30b, LONGER HELPS cannot be given: an arm that meets the other bars is labelled "INCOMPLETE: A30b needed" (NOT THE LEVER and SMALL do not use the noise). The interval of A30b against A30 is printed beside, descriptive.
- **Part B (only after LONGER HELPS or SMALL; the script refuses otherwise).** Fold leave4, benchmark size, stock seed 0, scene and lists as the stored `runs/rvv/owner_room4/models/stock/2063dc2/leave4_s0` (scene `runs/rvv/owner_room4/scenes/leave4`, `--images images`, its `lists/train.txt` 344 / `lists/test.txt` 398; the command is that job's word for word except `--steps 90000`, `--out` and, for s90s, `--sched-scale 3`): **s90** = 90,000 steps pinned 2063dc2; **s90s** = 90,000 steps `--sched-scale 3` (2d734df). Scored by the frozen evaluator (bb660df, `tools/rvv_baseline.sh`) on the new root `runs/rvv/len1` with the stored base model as `stock` and `--n1 stock`, after the seed copy of `runs/rvv/rec2` (`leave4/refdepth`, `leave4/masks`, `geometry/leave4` with their signature files), as `submit_cand2.sh` part `seed` does, so only the score stage runs. Known answer first (below). Then `afterframe.eval.holdout_verdict` (pin-eval2 f3aac90, `RD/steps/VERDICT_RULE.md`) `--cand s90|s90s --base stock --primary-fold leave4 --confirm-folds "" --diagnostic`; with one seed per arm it prints no label of its own ("no verdict (no seed noise)") and still computes the per-fold numbers. **Number of record per arm:** the colour-fitted off-path paired difference arm - stock seed 0 (`folds.leave4.off.colour`: primary mask, observed pixels, novelty >= 15 degrees, scene mean) with the driver's own block-bootstrap 95 % interval (10,000 draws, seed 0), reported beside seed noise 0.13 dB. **"Longer training costs off the path" = below -0.5 dB with the interval's upper end < 0** (compared as gain < -0.5 - 1e-9 and hi < 0); otherwise no statement (after review, fix 7: the design's "no other label"; `reading.json` stores null and `reading.md` prints "—"). Beside it, descriptive only: refined and raw variants, the on-path guard, the supplementary observed-mask figure, LPIPS, the driver's final line (`scripts/partb_reading.py`, sha256 c1c6ed72 after review, was b7b476d5). **Decision after review (fix 5):** part B's base stays stock seed 0 alone; the stored stock seeds 1 and 2 (`runs/rvv/owner_room4/models/stock/2063dc2/leave4_s1`, `leave4_s2`) are NOT scored in `runs/rvv/len1`. Reason, shown on base3's stored scores with the frozen driver called exactly as part B calls it (`tests/review_fixes.py` F5, CPU): with stock seeds 0, 1 and 2 beside one candidate seed the driver stops at "no verdict (missing seed: seed sets differ on fold leave4 (candidate [0], base [0, 1, 2]))" before computing any per-fold number, so the number of record would not exist and `partb_reading.py` refuses; with stock seed 0 alone (the control) it computes the per-fold numbers. The seeds' spread enters as the design's seed-noise figure instead: 0.13 dB is the sample sd of the stored stock seeds 0, 1, 2 on this fold (off the path, colour-fitted: 19.8844, 19.9431, 19.6939 dB; sd 0.130; `runs/rvv/base3/cur_vs_stock_verdict.json`, seed_values / seed_sd). No extra GPU time. Recorded as a deviation from the design's "seeds 1 and 2 beside seed 0", for the orchestrator to accept or overrule before part B.
- **Known answers.** Each is written so that only a tool error can fail it. **Trainer flag** (GPU smoke, small lane): equality (P4, job 20261115-121538-de76ad, 77.8 s): the branch with the flag absent and with `--sched-scale 1` against the pinned trainer, 300 steps, 20 photos: PASS as "no larger than the run-to-run noise", NOT bit identity (the pinned trainer does not repeat itself: 28 to 40 % of values bit-equal in every pair, inside and across the groups alike); all five runs 82,261 pieces, the same scene scale and config, the same logged loss at steps 0 and 299; largest across-group difference over largest within-group, per tensor, 0.999 to 1.147 against a bar of 2 (the job exited 1 on a bug of my compare script, shN's exact 0 turned into infinity; fixed, rule unchanged, rerun on the same checkpoints on the CPU; both outputs kept). Schedule (P5, job 20261115-121538-581387, 104.8 s): K = 1 first refinement between 500 and 1,000 steps, K = 3 not before 1,500 and changed by 1,999, each log carrying its schedule line 500/15000/3000/100 and 1500/45000/9000/300: PASS, five of five. **Scorer on existing models** (K1 to K3, one GPU job, normal lane). First run (job 20261115-123316-b01c70 `x24_known`, 131 s, `known/k123/known.json`, kept unchanged): FAILED on K2's mark alone: the photo against itself read SSIM 0.99993646 at its lowest against a mark of 1 - 1e-6, 150 of 150 under it; the review traced it to float32 rounding in torchmetrics' SSIM (float64: 1 - 1e-14), not to the scorer. After review (fixes 1 and 3; scorer sha256 eb8b6113): K2's mark is PSNR infinite (60 dB at the cap), LPIPS 0 and SSIM >= 0.9999, which only a tool error can fail (a held photo scored against the next held photo fails it; `tests/review_fixes.py` F1); K1 also requires the per-view tool check of the columns of record. Rerun (job 20261115-133656-eec9bf `x24_known_b`, 212 s of queue time, DONE 13:46:17 UTC; `known/k123b/known.json`, sha256 00d2f275): **PASS**. K1, the stored stock `leave4_s0` on its own 398 test views: trainer-convention mean 24.8223 dB, difference from the run's own metrics.json +0.00000 dB, largest per-view difference 0.00000 dB; per-view tool check, largest gaps 0.0 dB (trainer convention), 5.18e-6 dB (PSNR uncapped), 1.55e-6 (SSIM), 1.15e-4 (LPIPS), 0 of 398 views over; bridge PASS. K2 150 of 150, lowest SSIM 0.99993646. K3 the 150 views scored twice, 0 differ. Peak memory 5,415 MiB allocated, 6,608 MiB seen. **Gate (after review, fix 2):** `train`, `trainA` and `score` refuse (and `check` fails) unless `known/k123b/known.json` says pass with `scorer_sha256` equal to the current `score_heldout.py`, `tests/k45_result.json` passes for the current `score_heldout.py` and `reading.py`, and `tests/k6_result.json` passes for the current `partb_reading.py`; a `DRY=1` run prints what a real one would refuse. **Reader** (K4, K5, CPU, `tests/k45.py` sha256 d515d31f after review, was 49c4c731; `tests/k45_result.json`, sha256 f3f47957, for scorer eb8b6113 and `reading.py` 3f5f815e, which the fixes did not change): K4 15 of 15 planted cases: after review (fix 4) one block-correlated boundary case was added (blocks 7 x +2.15 / 8 x -0.70, mean +0.63), read SMALL with the printed interval [-0.13, +1.39] against an independent 200,000-draw block bootstrap [-0.13, +1.39], required within 0.02 dB; the 14 earlier ones labelled as the rule says (+0.50 at the bar, +0.49, a negative lower end, LPIPS +0.006 and +0.005 at the bar, SSIM lower, +0.19 / +0.10, negative gains, both passing 0.10 and 0.30 apart, gain 0.5 against noise 0.3 and against A30b 0.3 below, no A30b); K5 14 of 14 refusals (the showcase `all3_stock`, trained on the 150 held photos, refused naming them; TRAIN minus one, reordered, a fold scene, another photo-folder spelling, a depth input, HELD not the test list, one HELD photo trained on, no checkpoint; the control accepted; a per-view file with two rows swapped, a checkpoint changed after scoring, a missing A90s). **Part B reader** (K6, `tests/k6.py` sha256 174f672b after review, was 7350c3d3; `tests/k6_result.json` 02bc99e5): 15 of 15, `reading.md` checked too ("—" when the bar is not met, the old label nowhere) (8 planted statement cases including -0.5 exactly, -0.4999999999, -0.5000001 and an upper end of exactly 0; 7 refusals: failed known answer, another root, wrong candidate, a confirmation fold, three seeds, another root's scores, reading exists). **Part B known answer** (`scripts/check_known.py`, X19b's, byte for byte, sha256 50fb7ae0): on `runs/rvv/len1` the stored stock seed-0 model must reproduce its base3 scene means to 0.01 dB for every kind (off / on / gap) and variant, the four do-nothing rows likewise; controls run now: base3 against itself PASS at 0.0 dB, a different model (stock@s1) FAIL at 0.6048 dB, so the check can say no. If it fails, no part B verdict is read and the cause is recorded.
- **Cost and bound.** Nominal per job (HANDBACK P11, from the showcase's 565 s / 8.7 GiB at 30,000 steps on 1,200 full-size photos, the stored leave4 base's 395 s, the shared card's x 1.5): A30 1,000 s, A90 3,000, A90s 3,300, A30b 1,000, part A scoring ONE job of 750 s after all four are DONE (after review, fix 6: 150 + 150 x 4; timeout 2,100 s); s90 1,900, s90s 2,200, part B scoring 900. **The bound, the design's: part A at most 3 h of queue time (10,800 s; nominal 9,050 after review: 8,300 of training + 750 of scoring), part B at most 1.5 h (5,400 s; nominal 5,000); one job at a time** (normal lane only; the queue runs it serially). Counted as the sum of the queue's own wall times of this experiment's jobs (`scripts/queue_time.py`, sha256 1a253c7f; a running job counts at least its nominal, a pending one its nominal); before every submit the script refuses a job that would pass its part's cap, including the scoring reserve; a job that runs past its nominal is never stopped or cancelled; when the room is gone, the next part refuses and the orchestrator decides, recorded. **Worst case (after review, fix 8):** the training timeouts sum to 16,500 s (A30 2,400 + A90 5,700 + A90s 6,000 + A30b 2,400), above part A's 10,800 s cap before any scoring; the cap is checked on nominals at each submit and a running job is never stopped, so if the trainings run that long the `score` submit is refused by the cap (750 s would not fit) and the orchestrator decides, recorded. Preparation used (not counted in either part): the two smoke jobs 77.8 + 104.8 s, the K1 to K3 jobs 131 s (b01c70, failed on K2's mark) and 212 s (eec9bf, pass). `nice -n 10` everywhere; nothing of the owner's is touched; port 5391 is not contacted by any X24 job.
- **Pictures.** After the reading of record, before any claim: `sheet/sheet.png` (`scripts/sheet.py`, sha256 9e399892): held positions 10, 70, 130, columns held photo | A30 | A90 | A90s, the whole picture at 480 px wide and a 1:1 centre crop 480 x 270, from the scorer's saved renders; reported as agreeing with the numbers or not; they cannot move the reading.
- **What follows, the design's.** LONGER HELPS -> a showcase bundle from all 1,200 photos with the winning arm's training BESIDE the existing ones (`owner_room4_all3`, `owner_room4_all3_stock` unchanged), same-pose viewer pictures, the owner decides; part B runs. SMALL -> recorded; part B runs. NOT THE LEVER -> recorded; nothing else is trained. The default changes only on the owner's word. (Not prepared by this step: the showcase job for LONGER HELPS; it is a copy of `runs/make/owner_room4/job_stock_showcase.sh` with `--steps 90000`, and for A90s the branch worktree and `--sched-scale 3`, and a new bundle name.)
- **Limits known in advance.** (1) Each held photo has a trained photo of its own clip one frame index away on each side, except the three clip starts, frames 401, 801 and 1201 (3 of 150; clips 401 to 800, 801 to 1200, 1201 to 1600), which have one only after them (corrected after review, fix 8): part A measures the filmed path only, not off-path novelty; part B is the only off-path reading, and it is on a different model size (benchmark size, 344 photos). (2) One seed per arm plus one noise pair (A30, A30b): the noise bar is one draw of seed noise, and the interval is over views, not over seeds. (3) One room, one pass of footage. (4) The stretched arm is new code (2d734df): its equality to the pinned trainer at K = 1 is shown to the run-to-run noise, not bit for bit. (5) A90 and A90s differ in the growth schedule, so A90s - A90 mixes more pieces with a different refinement timing; the reading does not separate them. (6) The means learning-rate decay is spread over `--steps` in both 90,000-step arms, so they differ from A30 in the decay rate too, not only in length. (7) Whole-picture scores include pixels near the frame edge and any region the trained frames saw only obliquely; no mask is used in part A. (8) Part B's base is the stored stock model (30,000 steps), scored again in the new root: the comparison is against seed 0 alone, beside a seed-noise figure measured on other seeds (0.13 dB); the stored seeds 1 and 2 are not scored beside it (Decision after review (fix 5), under Part B). (9) The trainer starts from the scene's own SfM points, and every pose comes from the same solve of `prepared_full`: 1,599 registered photos (frame_00001 to frame_01600, read from `sparse/0/images.bin` at 08:54), all 150 held photos among them. The same for every arm, so differences stay fair, but the absolute held-view PSNR is not a clean novel-view figure (added after review, fix 8). (10) float32 SSIM: the SSIM of record is torchmetrics' computed in float32, which reads identical pictures below 1 (the first K1 to K3 run's lowest over the 150 held photos against themselves: 0.99993646): float32 minus float64 on three photos against themselves -1.7e-5, -1.2e-5, -1.4e-5, on three of the review's renders against their photos -4.6e-6, -2.4e-6, -4.1e-6 (`tests/ssim_bias.py`, `tests/ssim_bias.json`); negligible against the reading's SSIM bar, which compares arms on the same arithmetic (added after review, fix 8).
- **Prediction (mine, before data).** A30 mean held-view PSNR 30.5 dB (28 to 33), SSIM 0.90 to 0.95, LPIPS vgg 0.15 to 0.30. A90 - A30: +0.45 dB (+0.15 to +0.9), LPIPS 0.005 to 0.02 lower. A90s - A30: +0.6 dB (+0.2 to +1.2), with 1.3 to 2 x A30's pieces (A30 about 850,000; A90 within 10 % of A30). A30b - A30: within +/- 0.15 dB. Label: SMALL 0.45, LONGER HELPS 0.40 (A90s the winner more often than A90), NOT THE LEVER 0.15. Part B: s90 - stock off the path, colour-fitted, -0.1 dB (-0.4 to +0.2), s90s -0.15 (-0.5 to +0.2): no statement ("—") for both, probability 0.8. Training time A30 600 to 1,000 s, A90 1,800 to 3,000 s, A90s 2,000 to 3,300 s.
- **After review** (`review/REVIEW.md`: FIX, eight fixes; applied by a fixer before any X24 training, pre-fix copies in `after_review/`, one test per fix in `tests/review_fixes.py` that fails on the pre-fix files and passes on these, result `tests/review_fixes_result.json`): (1) K2's mark SSIM >= 0.9999 and (3) the per-view tool check of the record columns, in the scorer (eb8b6113), rerun as K1 to K3 into `known/k123b` (PASS, job eec9bf); (2) every training and the scoring refuse unless the known answers on file cover the scripts as they are; (4) K4's block-correlated boundary case; (5) part B's seed decision above; (6) one part A scoring job after all four trainings; (7) part B's reader prints no statement below the bar; (8) limits (1), (9), (10) and the worst-case cost. The design, the arms, the lists, the bars and the readings are unchanged; `reading.py`, `sheet.py`, `check_known.py`, `queue_time.py`, `make_lists.py` and the trainer branch are byte for byte as reviewed.
- **Orchestrator's prediction (written 09:29 EST, 15 November, before any X24 training exists; it differs from the builder's).** A90 - A30: +0.6 dB (+0.2 to +1.2). A90s - A30: +1.0 dB (+0.3 to +1.8), with 1.3 to 2 x the pieces. |A30b - A30| 0.05 to 0.15 dB. Label: LONGER HELPS 0.60 (A90s the winner in two cases of three), SMALL 0.30, NOT THE LEVER 0.10. Why higher than the builder's: at 1,050 photos the 30,000 steps give 29 passes per photo against the folds' 87, and X21's side reading put 0.58 dB on a 22 % drop in passes per photo; I do not take that slope at face value (a straight extrapolation would say +2.6 dB), because the extra photos there also spread the same pieces over more of the room. Part B: s90 - stock off the path, colour-fitted, -0.15 dB (-0.5 to +0.2), s90s -0.2 (-0.7 to +0.3); no statement for both, probability 0.75. What would surprise me: a gain above +1.5 dB (then the showcase builds have been badly undertrained all along), or A90s below A90 (then growing more pieces is not what the room needs).
- **Commands, in order** (from `/home/star/Projects/Afterframe`; `submit_x24.sh` sha256 50e90d20 after review (was eb29b5c2); every part refuses to submit twice and `DRY=1` prints without changing anything):
  1. `bash runs/investigate/16-train-length/submit_x24.sh check` (must end `CHECK PASS`)
  2. `bash runs/investigate/16-train-length/submit_x24.sh trainA` (= `a30`, `a90`, `a90s`, `a30b`, in this queue order; each refuses unless the known answers on file cover the scripts as they are); `... status` to follow them
  3. when all four (A30, A90, A90s, A30b) are DONE: `... score` (ONE job for the four arms; it refuses while any of them is not DONE)
  4. `... reading` (the label of record); then `... sheet`, and look at `sheet/sheet.png`
  5. only after LONGER HELPS or SMALL: `... partb_train` (s90, then s90s)
  6. when both are DONE: `... partb_score` (seed copy into `runs/rvv/len1`, then one scoring job)
  7. when it is DONE: `... partb_known` (stops on a failure: no verdict is read)
  8. `... partb_verdict` (the two driver runs, then `partb_reading.py`)
  9. on a wrapper exit 75 (not enough free memory, OUT never made): `... retry PART`
- **Orchestrator's addendum (09:29 EST, 15 November, before the first training is submitted).** (1) The second independent review (`review/REVIEW2.md`) says OK; the note is committed as it stands, with the two orchestrator bullets filled. (2) **Part B's base is stock seed 0 alone: accepted** (the frozen driver gives no per-fold number for unequal seed sets, shown by the fixer on stored scores); its only statement stays "below -0.5 dB with the interval's upper end below 0", which is also this program's floor for reading a one-seed difference. (3) **The cap and a slow card, decided now:** if the trainings run so long that the `score` submit is refused by part A's 10,800 s cap, the one scoring job (750 s nominal) is still run and the overrun is recorded: the cap bounds what is spent on trainings, it does not discard trained models. No further training is submitted past the cap. (4) **Queue:** the four trainings go in at normal priority; X19b's remaining jobs were queued at low priority at 08:25 and wait behind them (queue order: priority, then submission). (5) Seen so far of X24: the known answers and the reviews. No X24 model exists.

## X20 stage 2 (pre-data note, written 2026-11-15 09:07 EST; six rules added at 09:28 EST after its skeptic review `runs/investigate/15-depth-stage2/review_note/REVIEW.md`, no code changed; both before the pre-screen is run on any candidate and before any stage-2 score exists): does a depth built from the training photos alone come close enough to the oracle, off the path, for real training-photo pixels to beat the splat model?

Spec: `runs/investigate/13-next/proposals/depth.md` "Stage 2", "Known answers", "Risks"; the X20 stage 1 result above (ce34835). Code (git-ignored,
`runs/investigate/15-depth-stage2/`), sha256 first 8 hex, recomputed 09:00 EST: lane p `p/stage2.py` 8576ab4d, `p/stage2lib.py` 118de8dc,
`p/test_stage2.py` 381c2f15, `p/ka6.py` c7773b81, `p/c0_maps.py` 272112dc, `p/write_stereo_cand.py` 2b5ec080, `p/submit_stage2.sh` 2058dd4e; lane c1
`c1/planes.py` 3a4f44a6, `c1/test_planes.py` b961d7ee, `c1/readings.py` 55a70033; lane c2 `c2/ma_posed.py` dc2fc91b, `c2/test_ma_posed.py` e5227d06,
`c2/job.sh` b9ef9c7c. Called unchanged: X18 `realpixel_stereo.py` b32904d8, `stereo_lib.py` 726c6b35, `verdict.py` 86f1b9ba (X18's
`confirmed/kept.npz` 6b3f6749); stage 1 `perturb.py` 1eb602ea, `gate.py` 7b62fafc; wrapper `pinned_job.sh` 52678b02 at pin 2063dc2 (worktree
`.pq/wt/pin-recipe`). main at 607cdb1 when this note was written. Lanes: p READY (08:26:50, review OK 08:58:37), c1 READY (07:28:45, review OK
07:41), c2 READY (08:05, review OK 08:20:36); no lane missing, so no candidate is left out. MEASUREMENT ONLY: nothing here changes the viewer.

**Question, and why stage 2 runs.** Stage 1 made the oracle's depth wrong on purpose at X18's 25 off-path views and found the gate of record
OPEN through mix_0.75 alone: the oracle on three quarters of the picture (the fold model elsewhere) +1.514 dB colour-fitted [+0.837, +2.144] /
+0.273 raw, meets X18's mark; smooth 2 % +1.562 [+0.992, +2.125] / +0.321, meets; iid 2 % +1.562 / +0.306 fails on LPIPS only (0.543 against
0.451); mix_0.50 +0.954 / -0.038 and both 4 % arms (+0.64, +0.68) under the mark; oracle +2.047, fold model's own depth +0.110 / -0.514.
Readings I 0.5 %, S 2 %, M 0.75; no family non-monotone. Measured on the depth itself (`runs/investigate/13-depth/verdict_full1/gate.json`,
sha256 24aa6ee3, `target_pooled_off`, mean over the 25 views): mix_0.75 has 85.25 % of pixels within 2 % of the oracle (91.59 % within 5 %);
smooth 2 % has 68.40 % within 2 % and 98.64 % within 5 %. The depths X18 carried at the same views, re-aggregated from stored numbers the same
way: fold model 40.7 % / 65.7 %, stereo + model 38.3 % / 62.9 %. The proposal runs stage 2 only if M passes at p = 0.75 or lower or I at 2 % or
higher: it did (M). Stage 2 asks whether any of four depths built from the 344 training photos alone reaches one of the two measured profiles
at the off-path cameras, and, only for one that does, whether real pixels through it beat the model by X18's mark on held-out photos.

**What is run (exactly).** Each candidate is a `cand.npz`: `names` = the 344 training names in `lists/train.txt` order; `depth` float32
[344, 359, 640] at `SL.stereo_Km` (0 = no value); `origin` uint8 (1 confirmed stereo, 2 plane fill, 3 MapAnything, 4 fold model); `meta`.
The list is closed, in this order (the stage-1 note named C1 and C2; C0 and C3 were added by the stage-2 brief before any of them was built):
- C0 `p/c0/cand.npz` 7132b35f: the fold model (`runs/rvv/owner_room4/models/cur/2063dc2/leave4_s0/model`) through `nulls.SplatDepth`
  (alpha_min 0.5) at each training camera; value where finite and > 0; origin 4. Share 0.99999913 (69 of 79,037,440 cells empty), z 0.604 to
  13.084. Job `x20s2_c0` 3.7 s; KA4: three cameras re-rendered equal the file bit for bit.
- C1 `c1/cand.npz` 2d0685d5 (CPU, 3 min 37.6 s): X18's confirmed stereo (`kept.npz` AND raw d > 0) cleaned of 8-connected components of <= 97
  cells (64 px at 518 wide); then RANSAC planes over the cleaned stereo points and the fold scene's EVEN-id sparse points (17,818 of 35,759):
  512 hypotheses a round (least squares in a 9 x 9 window, >= 40 values), scored on 1,000,000 points, inlier = within 1 % of depth along the
  point's own ray, 3 total-least-squares refits, accept >= 5,000 inliers from >= 20 photos, stop at 12 planes / best < 5,000 / 24 rounds,
  seed 20261115; extent = 0.5 to 99.5 percentile rectangle; fill only cells without stereo, only where the hit is within +-10 % of the photo's
  single-photo map, nearest hit; fill components <= 97 cells dropped. 12 planes (7 near-horizontal, 5 near-vertical). Origin 1 42.79 %,
  origin 2 25.37 %, none 31.84 %.
- C2 `c2/cand.npz` 2fe9b5b6 (job `x20c2_full` 37.0 s, peak 15,822 MiB, no network): confirmed stereo where present (origin 1, 43.5 %), else
  MapAnything (Apache checkpoint, snapshot 00f9c245, env `third_party/envs/mapanything`), posed with the given training cameras, 3 chunks 115 /
  115 / 114 (seed = farthest from the mean centre, plus its nearest), 518 x 294 Lanczos, K per axis, cx, cy -0.5, bf16, seed 0, `depth_z`; one
  scale per photo in inverse depth, Huber (8 rounds, 1.345) on EVEN sparse ids (344 of 344 reliable, median scale 1.334); bilinear in inverse
  depth to 640 x 359, edge guard 1.05 (origin 3, 56.5 %).
- C3 = C1+C0, built at load: C1 where its depth > 0, C0 elsewhere (share 0.99999991).
- `p/stereo_confirmed/cand.npz` 6a449801 (X18 arm A's input, 43.53 % share) is used by known answers only and is never a candidate.
Fusion at a held-out camera (P4, X18 amendment 2 unchanged): target = `SL.TargetDepth(Cached(MedianSurface(world points of every candidate map,
offset 0.5; training c2w; extent 6.090274572710693; 96 nearest voters, >= 3 votes, one vote per photo, 2 x 2 cells)), fallback = the fold
model's own depth at that camera, hide True)`. Score sources (P5): the candidate maps nearest-resized to 957 x 537, combined with the fold model's
depth stack; the rest of X18's RayAll unchanged (96 pose-nearest training photos, DEPTH_TOL 0.05). Ruler (P7): the all-photo model ("oracle",
`runs/make/owner_room4/all3/model`), SplatDepth alpha_min 0.5. Views (P6): pre-screen = X18's 25 off-path views `off[::8]`, depth only, no
photo read; score = those 25 + the 11 on-path `on[::8]`, 957 x 537, asserted equal to X18's stored lists.

**Pre-screen and its two doors.** Per candidate, per view: target D against ruler R on the pixels where R is finite and > 0; D missing there =
not within (error inf, the strict convention); within 2 % and 5 % relative; mean over the 25 views (`gate.target_pool`, the stage-1 pooling).
The stage-1 convention is printed beside, never a door. Bars read from gate.json: **door 1** within-2 % >= 0.8525373533758038 (mix_0.75);
**door 2** within-2 % >= 0.6839909738298448 AND within-5 % >= 0.986381532495937 (smooth_2pct). A value at the bar opens; None, NaN or fewer than
25 views opens none; admitted = door 1 or door 2. **Door 2 widens the stage-1 note's sentence** "p* = the M reading and its measured within-2 %
share as the pre-screen bar": that sentence names one bar, door 1. Why: stage 1 found two error profiles that meet X18's mark, most pixels
exact with the rest model-wrong (M) and every pixel a little wrong (S), and a real depth looks more like the second; the stage-1 result also
read, after the fact, that the within-5 % share orders the arms better than the within-2 % share (mix_0.50 has 70.2 % within 2 % and failed;
smooth 2 % has 68.4 % and met, at 98.6 % within 5 % against 82.8 %). Door 2 is that measured arm's profile, taken before any candidate was
compared. What the widening can cost: GPU minutes to score a candidate that then fails; it cannot make a candidate pass, because the verdict is
X18's mark and guards on held-out photos, unchanged. Not admitted by either door: the iid 2 % profile (68.26 % / 98.74 %, just under door 2 on
within 2 %; it failed on LPIPS). The pre-screen reads the oracle at held-out cameras to decide WHETHER a candidate is scored, never how one is
built: the four files are frozen by sha256 before it, none is rebuilt after it, and the score refuses a changed sha (P15).

**Verdict (unchanged from X18).** Per admitted candidate, through `verdict.arm_reading` imported unchanged: meets = gain_cc >= +1.0 dB AND
gain_raw > 0 against the fold model's own reading, AND no guard failed: interval lower end > 0 (6 time blocks 4, 4, 4, 4, 4, 5; 2,000 draws;
seed 0), claimed share >= 0.40, masked LPIPS on claimed pixels not worse than the model's, on-path hybrid not more than 0.5 dB below the model;
fewer than 20 colour-fitted views = no reading. WORKS (a candidate meets): nothing is adopted; a new LOG entry with its own pre-data note
repeats it on leave2 before any render path or viewer work. DEAD (gain_cc <= 0 for every scored candidate) closes the real-pixel route for
this capture only for a candidate whose S holds (`S_training_cameras.holds` in prescreen.json; X18 amendment 2 item 5); otherwise it is recorded
as "this depth through this fusion fails; the route is not closed" (C0's S already reads `holds: false` at the 12 training cameras: merged
surface 1.12 % from the ruler against its own maps' 1.01 %, known.json `readings.C0_S`). IN BETWEEN (otherwise) is recorded as it reads, and no
further candidate or knob is tried without a new design written first. **No candidate admitted:** X20 ends with no held-out score (no held-out photo is read), and "no depth on disk
reaches the bar" goes to `OFFPATH_CAUSES.md` section 8 item 2 with each candidate's strict within-2 % / 5 % against the doors. Claim gate: the
three pictures `score1/pic_off_{5,12,20}.png` are looked at before any reading is written.

**Known answers and results (each fails only on a tool error).** Lane p's known job `x20s2_known1` (queue 20261115-132443-f0099e, 39 s,
peak 6,530 MiB): 12 of 12 PASS: KREF; GUARD (an open of a training photo and PIL.Image.open refused under the prescreen's own build order); KSO
(splat_only depth = SplatModel depth, bit for bit); KX (extent 6.090274572710693, diff 0); KA1a (pooling = gate.json, 1e-9); KA1b (stage-1
targets at the 25 off cameras = stored, 1e-6, equal n); KA1c (fold model depth = X18 ray_model depth, 1e-6); KA1d (stereo_confirmed through the
candidate path = X18 ray_stereo_model depth; strict within-count = stage-1 within-count, diff 0); KA2 (candidate path = X18's build_stereo path
at `train[::114][:3]`, 344 of 344 parts and maps equal); KA3 (one photo's own voters against its own map, median rel 0.0006 to 0.0014 for C0,
0.0016 to 0.0018 for stereo; bound 0.01); KA4; KAS (stereo S = stored). Every reproduction differs by 0.0. In the score job, before any
candidate arm exists: K1 ray_oracle and K2 ray_model against X18's stored summary (5e-4, equal n), KS ray_stereo_model through the candidate
path against X18's per-view rows (5e-4); any failure exits 1. CPU: lane p 18 of 18 tests; KA6 19 of 19 one-change mutants caught (reviewer
20 of 20); lane c1 26 of 26 synthetic known answers; lane c2 KA1 to KA6 pass (scale 1 recovered to 1.2e-9, poses handed to the model = an
independent pycolmap read within 8.1e-8).
Readings at TRAINING cameras only, no pass mark (the ruler there is the oracle, which saw those photos): C0 at `train[::29][:12]`, merged
surface against the ruler 70.1 % within 2 % / 92.1 % within 5 % / median 1.12 %; the photo's own map 73.9 % / 94.6 % / 1.01 % (the merge is
not closer than the own map); prescreen-path smoke at 3 training cameras, strict 64.7 % / 91.3 %. C1 against the all-photo build: cleaned
stereo median 2.33 % (73.3 % within 5 %), plane fill 5.20 % (48.2 %), C1 all 3.23 % (64.0 %), single-photo map 2.95 % (70.2 %); at held-back
odd sparse ids 0.89 % / 7.63 % / 1.14 %. C2: MapAnything against odd ids 4.39 %, its fill cells 4.38 % (single-photo stand-in 4.76 %), stereo
cells 0.89 %, against the all-photo build 3.35 % (65.0 % within 5 %; stand-in 2.79 %). Review c2 N1: reading the depth along the model's
returned rays doubles the error (8.09 % against 4.39 %), so the returned intrinsics (fx, fy 12 to 17 % short) are NOT the cause of the 4.4 %;
the cause stays open.

**Prediction (mine, strict within 2 % / within 5 %, before any stage-2 data).** C0 0.52 (0.42 to 0.62) / 0.82 (0.72 to 0.90); C1 0.38 / 0.62;
C2 0.33 / 0.62; C3 0.45 / 0.74. No door opens for any candidate; probability that any is admitted under 5 %; most likely outcome: X20 ends
with no held-out score. Reasons: even at its own training cameras, where the model saw the photo, C0's own map sits at 73.9 % / 94.6 %, under
both doors, and off the path the depths on disk sit at 38 to 41 % / 63 to 66 %; C1's fill is twice as far off as the single-photo map that
gated it, and C2's fill is 4.4 % off at held-back points against the 2 % the doors count. If one were admitted (C0 the likeliest), IN BETWEEN.
**Orchestrator's prediction (written 09:30 EST, 15 November, before the pre-screen; strict within 2 % / within 5 %).** C0 0.40 (0.33 to 0.50) / 0.66 (0.58 to 0.76): I expect the median vote of the fold model's training-view depths to land where the model's directly rendered depth already sits (40.7 % / 65.7 %), not above it as the note's writer expects. C1 0.34 / 0.60; C2 0.30 / 0.58; C3 0.37 / 0.63. No door opens; probability that any candidate is admitted 3 %. X20 then ends with no held-out score, and the statement of record is "no depth that can be built from these training photos with the tools on disk reaches either measured profile". What would surprise me: any candidate above 0.60 within 2 %.
**Orchestrator's addendum (09:30 EST).** The three lane reviews say OK; this note's own review asked for six fixes in words (F1 to F6), applied before this commit, no code changed. The pre-screen is submitted at normal priority behind X24's four trainings, which were queued at 09:29; X19b's remaining jobs wait at low priority behind both. Seen so far of stage 2: training-camera readings and known answers only.

**Cost and cap.** Stage 2 so far (queue wall): c2 smoke 25.08 s + c2 full 37.04 s + C0 7.28 s + known job 42.62 s + reviewer recompute 3.44 s
= 115.5 s; CPU builds besides (C1 3 min 37.6 s). X20 so far: 722 s (stage 1) + 7.9 s (stage-1 reviewer) + 115.5 s = 845 s = 0.235 GPU-hours
of its 1.5 cap. Pre-screen: not measured; estimate 5 to 15 min (four candidates x 25 views, each a 344-map median surface plus two renders);
timeout 1,800 s, request 8,000 MiB. Score, only for admitted candidates: smoke 3.1 to 4.2 s per view, so about 2 to 2.5 min per arm over 36
views, three known arms first; estimate 10 min for one candidate, 20 for four; timeout 3,000 s, request 12,000 MiB. Worst case by the timeouts:
0.235 + 0.50 + 0.83 = 1.57 GPU-hours, 0.07 over the cap. Rule written now: if the pre-screen's wall time exceeds 1,550 s (5,400 - 845 - 3,000 = 1,555, rounded down),
the score is not submitted without an amendment written before its submission; wall time = `wall_s` in the job's queue record
`runs/queue/done/<id>.json`, the same measure as the 845 s (the known job: `wall_s` 42.62 s, not known.json's `meta.seconds` 38.98 s). One job at a time, normal priority, nice 10.

**Limits known in advance.** The oracle is a ruler trained on the held-out photos, not truth: the doors measure closeness to it, so a true
depth could fail them and every bar is optimistic. Stage 1's source maps were the oracle's own, which favour the 5 % visibility test; here
the sources are the candidates' maps and the model's, noisier, so a candidate at a door can lose more on the score than its stage-1 twin did.
The pre-screen looks at held-out geometry (never photos): a pass here is one fold and must be repeated on leave2. The doors are two pooled
shares at 25 views of one fold; where the errors fall (edges, texture) is not in them. One room, one fold, one model seed, 6 time blocks.
C0 cannot add information the fold model lacks; at most the median vote over training views removes geometry seen from no training camera.
C1's plane fill is about twice as far off as the map that gated it (the +-10 % gate is wider than the relief of furniture). C2's 4.4 % has no
known cause. Neighbouring video frames agree with each other, errors included, so many votes are not confirmation. Lane p's review: six
mutants at the pre-screen's fallback and ruler construction, its door pooling and the score loop pass every test (two of them oracle leaks);
the lines were read and are right as they stand; the CPU recompute of the doors below covers the pooling part. The photo guard patches
open, io.open and PIL only; nothing on the path uses os.open, cv2, imageio or torchvision.io.

**What follows (orchestrator, in order; one queue job at a time).**
0. Add the prediction above; commit this note into `docs/research/LOG.md` (explicit path). Before submitting anything, on the CPU:
   `sha256sum runs/investigate/15-depth-stage2/p/c0/cand.npz runs/investigate/15-depth-stage2/c1/cand.npz runs/investigate/15-depth-stage2/c2/cand.npz`
   must print 7132b35f..., 2d0685d5..., 2fe9b5b6...f110; and the five files in `p/job_known1/known.json` meta.code (stage2.py, stage2lib.py,
   stereo_lib.py, realpixel_stereo.py, perturb.py) must hash to their recorded values. Any difference: stop, no pre-screen.
1. `bash runs/investigate/15-depth-stage2/p/submit_stage2.sh prescreen` (job `x20s2_prescreen1`, -> `runs/investigate/15-depth-stage2/prescreen1/
   prescreen.json`). Refused (exit 2) unless `p/job_known1` is DONE with every item passing; refused (exit 65) if `prescreen1` exists.
2. On the CPU, once `prescreen1` ended DONE (otherwise the rule for an unfinished run, last paragraph): confirm in `prescreen.json` that
   `skipped` is `{}`; `candidates` holds exactly C0, C1, C2, C3; each one's `files[].sha256` equals the sha256 step 0 printed for that file (C3:
   C1's, then C0's); `meta.code` equals known.json's `meta.code` for stage2.py, stage2lib.py and stereo_lib.py. A skipped or missing candidate,
   or any difference, is a tool fault (last paragraph), never "no depth reaches the bar". Then recompute each candidate's doors from
   `candidates.<name>.pooled.strict` (within-2 %, within-5 %, n_views) with the three bars from gate.json; they must equal the stored doors.
   Check the pre-screen's wall time (`wall_s` in its queue record `runs/queue/done/<id>.json`, the same measure as the 845 s) against 1,550 s.
3. `bash runs/investigate/15-depth-stage2/p/submit_stage2.sh score` (job `x20s2_score1`, -> `score1/`). Refused (exit 2) unless prescreen1 is
   DONE (and known1 passing); exit 3 "no candidate admitted" = the kill: open prescreen.json, confirm `done: true` and `admitted: []`, and
   also step 2's checks (`skipped` is `{}`; `candidates` exactly C0, C1, C2, C3; every `files[].sha256` as step 0 printed; `meta.code` equal to
   known.json's for stage2.py, stage2lib.py and stereo_lib.py), record, X20 ends; if any of these fails, exit 3 is a tool fault (last
   paragraph), not the kill; refused (exit 65) if `score1` exists; inside, a changed sha or a failed K1 / K2 / KS stops it before any candidate arm.
4. `bash runs/investigate/15-depth-stage2/p/submit_stage2.sh verdict` (CPU, -> `verdict1/verdict.json`). Refused unless score1 is DONE with its
   known pass passed; refused if verdict1 exists. Then `verdict.json` `ray_stereo_model_largest_diff_from_stored_x18_reading` must be <= 1e-3
   (twice TOL_K12); a larger value, or null, is a tool fault and no label is read. Why this bar: KS holds every numeric field of
   ray_stereo_model's per-view rows to 5e-4 (the model's same-pixel figures are fields of that row), and each compared field of the reading is a
   mean of one such field or of a difference of two, so a correct tool stays within 1e-3 (CPU, X18's stored rows through run_verdict's own
   comparison: 0.0 as stored; 0.00099999999999996 with every row field moved to the KS bound; `review_note/fix_scratch/f6_check.py`). One input
   is held by no known check: the fold model's whole-picture PSNR at the 11 on-path views (row field `model_whole`, inside `on_hybrid_minus_model`
   and so inside every candidate's on-path guard; K2 holds the model's off-path summary only), so this bar is the run's one check of it (moved by
   2e-3 with KS passing, the field reads 0.002).
5. Look at `score1/pic_off_{5,12,20}.png`; then record in LOG.md and `OFFPATH_CAUSES.md`. Watch: `bash runs/investigate/15-depth-stage2/p/submit_stage2.sh status`.
Never rerun the c1 or c2 build commands (their meta clock changes the sha and the score refuses). A known answer failing in the run of record:
no reading; the fix and the new folder names are one recorded tool change with new sha256s (stage2.py hard-codes `job_known1`, `prescreen1`,
`score1` at lines 42 to 44 and submit_stage2.sh the same folders plus `verdict1`; an existing folder is refused, exit 65, by submit_stage2.sh
`fresh`, pinned_job.sh line 8 and stage2.py's verdict mode); the known job is rerun on the changed code first; no rerun is submitted unless
X20's queue wall so far (`wall_s` summed over X20's queue records, `runs/queue/done/` and `runs/queue/failed/`) plus the rerun's timeout stays
within 5,400 s, otherwise an amendment is written first; a second failure stops X20 with the tool fault recorded. A pre-screen or score that
ends without DONE (timeout, crash, FAILED) is not a reading: its partial prescreen.json / score.json is not opened for doors, labels or scores;
the cause is read from its `log.txt` and recorded, and the rerun rule applies; exit 75 (ENVIRONMENT: not enough free memory, pinned_job.sh
line 21, folder not created) is resubmitted unchanged and is not a rerun.

## X20 stage 2 result (15 November, recorded 10:50 EST): NO candidate is admitted by the pre-screen; X20 ends without any held-out score, as its kill criterion says
- **Run.** Job `x20s2_prescreen1` (queue `20261115-143042-28cc0f`): DONE, exit 0, started 10:47:58, 15.8 s inside the run (queue record `wall_s` 18.77 s, bar 1,550 s). Depth only, at X18's 25 off-path cameras of leave4; no photo was read. The note's step-2 checks, on the CPU: `skipped` is empty; the candidates are exactly C0, C1, C2, C3; every file's sha256 equals the one printed before the run; `meta.code` equals the known job's for the three files named; the doors recomputed from the stored strict shares equal the stored doors. `submit_stage2.sh score` then answered "REFUSED: no candidate admitted" (exit 3): the kill, not a tool fault.
- **Result** (strict: a pixel with no depth counts as not within; mean over the 25 views; pooled median relative difference from the oracle's depth):

| candidate | within 2 % | within 5 % | median | door 1 (>= 85.25 %) | door 2 (>= 68.40 % and >= 98.64 %) |
|---|---|---|---|---|---|
| C0, the fold model's own depth at its training cameras, median vote | 42.76 % | 69.51 % | 2.80 % | no | no |
| C1, stereo cleaned + planes | 29.79 % | 55.02 % | 4.46 % | no | no |
| C2, stereo + posed MapAnything | 34.61 % | 58.32 % | 3.91 % | no | no |
| C3, C1 with C0 where C1 has no value | 30.48 % | 56.92 % | 4.16 % | no | no |

  The best candidate is 26 points short of door 2's first bar and 29 points short of its second.
- **Predictions against outcome.** Mine (acc5b84): C0 0.40 / 0.66 (read 0.43 / 0.70, inside my range), C1 0.34 / 0.60 (0.30 / 0.55), C2 0.30 / 0.58 (0.35 / 0.58), C3 0.37 / 0.63 (0.30 / 0.57); no door opens: correct. I had C1 above C2; it is the other way round. The note writer's C0 0.52 / 0.82 was too high; "no door opens" was correct there too.
- **What stands.**
  1. No depth that can be built from these training photos with the tools on disk comes near either profile that stage 1 measured. The route "real photo pixels through a deployable depth" is closed for this capture by the depth alone, before any picture is rendered.
  2. The model's own geometry is the least wrong: every candidate that brings in stereo, planes or the posed single-pass model is further from the oracle off the path than the fold model's own depth (30 to 35 % within 2 % against 43 %). X18 had read the same for stereo on the pictures (+0.10 dB between the two carriers); here it is read on the depth.
  3. Voting over the model's training-view depths helps a little: 42.9 % / 69.8 % within 2 % / 5 % in the stage-1 convention, against 40.7 % / 65.7 % for the model's depth rendered directly at the held-out camera. Two to four points, against a gap of 26 or more.
- **Limits.** The oracle is a ruler (the all-photo model, which saw the held-out photos), not truth: a true depth could fail these doors, and the doors themselves are optimistic. One fold, one model seed, 25 views in 6 time blocks. The doors are two pooled shares taken from stage 1's two passing error profiles; a depth with another error profile is not covered by them. C1's plane fill is twice as far off as the single-photo map that gated it, and C2's fill is 4.4 % off at held-back points with no known cause: better fills of the same kinds are conceivable, and none is on disk.
- **Not done.** No held-out score (by design: nothing was admitted). No repeat on leave2 (owed only after an admission).
- **Cost.** X20 in total: 845 s before the pre-screen + 18.8 s = 864 s = 0.24 GPU-hours of its 1.5 cap.
- **Decision by the note's own text.** X20 ends. "No depth on disk reaches the bar" goes to `OFFPATH_CAUSES.md` section 8 item 2 with these figures. No further candidate or knob without a new design written first. What would reopen it is a depth of another kind (measured, not inferred from these photos), which is not something this footage holds.

## X24 part A result (15 November, recorded 11:05 EST): LONGER HELPS, winner A90; the reading of record, then what the per-view scores and the pictures add
- **Run.** Four trainings on the 1,050 photos, full size, the pinned stock trainer (A90s from the branch): A30 502 s, 844,027 pieces · A90 1,545 s, 1,083,032 pieces · A90s 1,379 s, 713,372 pieces · A30b (seed 1) 497 s, 851,776 pieces; peak memory 7.7 to 8.1 GiB; every job exit 0. One scoring job (`x24_score`, exit 0): 150 held photos, whole picture, full size, each arm's per-view tool check passed (otherwise nothing is written). Queue time counted for part A: 4,839 s of its 10,800 s cap.
- **Reading of record** (`reading/reading.json`; block bootstrap over 15 blocks of 10 held views, 2,000 draws):

| arm | mean PSNR | gain over A30 | 95 % interval | SSIM | LPIPS | every bar |
|---|---|---|---|---|---|---|
| A30 (30,000 steps) | 33.063 | - | - | 0.9555 | 0.2177 | - |
| A30b (30,000, seed 1) | 33.147 | +0.084 | [-1.646, +1.698] | 0.9548 | 0.2200 | - |
| A90 (90,000, same schedule) | 34.622 | **+1.559** | [+0.859, +2.648] | 0.9661 | 0.2015 | met |
| A90s (90,000, schedule x 3) | 34.521 | +1.458 | [+0.724, +2.617] | 0.9660 | 0.2029 | met |

  Noise |A30b - A30| 0.084 dB. **LONGER HELPS; winner A90** (both pass and are within 0.1 dB, so the rule names A90).
- **What the per-view scores add (descriptive; the reading above stands by its letter).** The wide intervals come from a few views, not from spread everywhere. Each 30,000-step model has one stretch of the path where the held-out views are destroyed, in a different place per seed: A30 at frames 1489, 1497, 1505 (14.8, 13.5 and 4.6 dB), A30b at frames 401 to 433 (five views, 8.4 to 17.1 dB). The 90,000-step models have no view under 27.8 dB (A90 lowest 30.1). On the 142 views where both 30,000-step seeds are sound, A90 is +1.11 dB above A30 and +0.84 above A30b (median over all 150 views +0.89), better than A30 on 125 of 142 and better than both seeds on 113. So longer training does two things: about +1 dB everywhere, and it removes the destroyed stretches. About 0.5 dB of the +1.56 is the second.
- **Pieces are not the lever.** A90 ends with 28 % more pieces than A30 (the position learning-rate decay is spread over the run, so growth is stronger before it stops at 15,000), A90s with 15 % fewer; both gain the same. More optimisation, not more pieces.
- **Pictures looked at.** (1) `sheet/sheet.png` and an enlargement of two of its crops: at frame_00481 the box's printed line, the fridge and the shelf are soft in A30 and crisp in A90; at frame_00961 the glass lamp shades are ghosted in A30 and cleaner in A90 (the large shade still doubled); frame_01441's photo is itself motion-blurred and the arms look alike. A90 and A90s cannot be told apart. (2) The two worst views, from the trainers' own saved renders: at frame_01505 A30 shows a blank cream picture (4.6 dB) where A30b and A90 show the kitchen (33.9, 34.4 dB); at frame_00425 A30b shows a blank grey-cream picture (8.4 dB) where A30 and A90 show the room (33.8, 35.7 dB). One piece covers the whole view there. Numbers and pictures agree.
- **Predictions against outcome.** Mine: A90 +0.6 (range to +1.2), A90s +1.0, LONGER HELPS 0.60: the label was the likeliest one, the size was under-predicted (I wrote that above +1.5 dB would surprise me), and I had A90s ahead, which it is not. The builder's +0.45 / +0.6 and "SMALL 0.45" were further off. Nobody predicted the destroyed stretches.
- **What stands.** At the showcase setting, 30,000 steps undertrain the room: three times the steps is worth +1.56 dB on photos never trained on [+0.86, +2.65], with SSIM and LPIPS agreeing, and it removes blank views that each 30,000-step model has somewhere on the path. Stretching the growth schedule adds nothing over training longer.
- **Limits.** One room, the filmed path only (each held photo has trained neighbours one frame away): nothing here says what longer training does off the path; part B asks that. One seed per long arm; the two long arms are two different runs and agree to 0.1 dB, the two short seeds to 0.08 dB in the mean. The showcase builds differ from these arms by 150 more photos. Whether the two showcase bundles in the viewer have blank stretches of their own has not been measured.
- **What follows, as the note fixed.** (1) One more showcase bundle from all 1,200 photos with A90's training, BESIDE the others: `runs/make/owner_room4/job_stock90k_showcase.sh` (the stock showcase job with `--steps 90000` and the name `owner_room4_all3_stock90k`; its check passes), then same-pose viewer pictures; the default stays the owner's call. (2) Part B (`partb_train`, `partb_score`, `partb_known`, `partb_verdict`). (3) Added by me, to be designed before it is run: count blank views at positions between filmed frames in the three showcase bundles.

## X25. Blank-view census: do the showcase bundles the owner looks at have positions on the filmed path where the screen is one blank piece? (pre-data note, 11:08 EST, 15 November; descriptive, no pass mark on the bundles; written before any showcase model is rendered between its frames)
- **Why.** X24's per-view scores: each 30,000-step model trained on 1,050 photos renders a blank picture at a few held-out views between trained frames (4.6 to 17 dB), in a different place per seed; the 90,000-step models do not. The two showcase bundles in the viewer are 30,000-step models. They were trained on every filmed frame, so no held-out photo exists for them; whether they have such positions between their frames has never been looked at.
- **What is rendered.** Models: `runs/make/owner_room4/all3/model` (current recipe, 30,000 steps), `all3_stock/model` (stock, 30,000), and `all3_stock90k/model` (stock, 90,000) once it is built. Cameras: for every pair of consecutive filmed frames inside a clip (frames 401 to 800, 801 to 1200, 1201 to 1600: 1,197 pairs) the midpoint camera (centre = mean of the two centres, rotation = halfway on the shortest arc, the scene's own intrinsics), and the two filmed cameras of the pair. Size: one quarter of the full size (478 x 268, intrinsics scaled), the bare model through gsplat as the evaluator renders it.
- **Criterion, fixed now.** With P = PSNR between two renders of the same model: a midpoint is **BLANK** when P(midpoint, previous frame) < 18 dB and P(midpoint, next frame) < 18 dB while P(previous, next) >= 22 dB (the two filmed views agree, so the scene is continuous there and the midpoint alone is off). **DEGRADED** (printed beside, softer): both P(midpoint, neighbour) more than 6 dB under P(previous, next). Pairs with P(previous, next) < 22 dB are counted as "fast motion, not judged". Renders against renders, so exposure and blur of the photos play no part.
- **Known answers first (each fails only on a tool error).** K1: X24's A30 model, at the cameras of its held-out frames 1489, 1497, 1505 with the trained frames one index away as neighbours: BLANK at frame 1505 at least (its own score there is 4.6 dB); A90 at the same cameras: none BLANK. K2: X24's A30b at frame 425: BLANK; A30 at frame 425: not BLANK. K3: every model at 20 of its own filmed cameras against the photo reduced to the same size: at least 25 dB (the camera convention is right). K4: a midpoint render of A90 between two frames reads within 3 dB of P(previous, next) on at least 95 of 100 pairs (midpoints are ordinary views for a sound model). Any failure: no count is read.
- **What is reported.** Per bundle: BLANK count of 1,197, DEGRADED count, not-judged count, the frame pairs, runs of consecutive BLANK pairs (a run is a stretch of the path), and a sheet of up to six BLANK views beside their neighbours, looked at before any sentence about a bundle. Nothing is adopted from this; it tells the owner what to expect in each bundle and whether the 90,000-step bundle removes it.
- **Prediction (mine).** Each 30,000-step bundle has 1 to 3 BLANK runs (5 to 40 midpoints in all); the current-recipe bundle (its regularisers remove thin pieces) fewer than stock; the 90,000-step bundle 0. Probability that both 30,000-step bundles are clean: 0.2.
- **Limits.** Midpoints on the filmed path only: a blank piece off the path is not counted. Quarter size. One threshold pair chosen from X24's two cases. The viewer draws with another renderer (X23 measures that difference); a piece that blanks the gsplat render should blank the browser picture too, which one screenshot at a BLANK position will check.
- **X25 amendment 1 (11:18 EST, 15 November; before any showcase model is rendered between its frames and before any census count exists).**
  - **What the known answers read** (job `x25_known`, queue `20261115-161010-312360`, 11 s; X24's models at frames 1489, 1497, 1505 and 425, 100 midpoints of A90, and 20 filmed cameras of each of five models against their photos). K1 fails: A30 at frame 1505 is blank in the render (5.2 and 2.9 dB against its neighbours' renders), but the neighbours' renders agree only to 14.8 dB, so the rule says "not judged"; at 1489 and 1497 it says DEGRADED; A90 at the same three cameras is "not judged" as well (17.9 to 18.8 dB between its neighbours), so its "none BLANK" was empty. K2 fails: A30b at 425 is "not judged" (16.1 dB between frames 424 and 426). K3 fails for A30b alone: one of its 20 filmed cameras reads 16.6 dB against the photo; the other 99 model-camera pairs read 25.7 to 35.5 dB. K4 passes read one-sided (100 of 100); read two-sided it would be 21 of 100: my sentence was ambiguous.
  - **What that shows (mine).** (1) The note's rule cannot work on this capture: the camera moves fast enough that two filmed views one or two frames apart differ by 18 to 21 dB in a sound model, under the 22 dB the rule asks before it judges, and where a model is blank its neighbours are affected too. (2) K1 to K3 as I wrote them tested the rule and the models, not the tool: the card's own gotcha ("a known answer must test the tool, not the method"), repeated. (3) A30b is blank or close to it at one of its own TRAINED cameras: a blank stretch is not only between frames. One known-answer value, not a count.
  - **Amended rule: the reference is another model at the SAME camera, and the photo where one exists.**
    1. **Part 1, filmed frames against their photos** (direct, no rule): each model at each of its 1,200 filmed cameras, P = PSNR of the render against the photo reduced to the same size. Reported: the frames under 18 dB (blank at a filmed frame), runs of consecutive such frames, the counts under 22 and under 25 dB, the minimum.
    2. **Part 2, midpoints (and filmed frames) by agreement between three models.** Trio: `all3`, `all3_stock`, `all3_stock90k`, rendered at the same camera. For model a with the other two b and c: **BLANK** when P(a,b) < 18 dB and P(a,c) < 18 dB while P(b,c) >= 25 dB; **DEGRADED** (softer, printed beside) when not BLANK, P(b,c) >= 25 dB and both P(a,b) and P(a,c) are more than 6 dB under P(b,c); the camera is **not judged** when no two models agree to 25 dB. The camera is the same for all three, so its motion plays no part. The numbers 18, 25 and 6 are the note's own (25 was its floor for a correct render in K3); the 22 dB "views agree" clause goes with the neighbour reference.
    3. Known weakness, said now: two models blank at the same camera in the same flat colour agree with each other, and the rule then names the sound third. Guard: the sheet shows, for every flagged view, all three renders and the two neighbouring photos, and I look before any sentence; at filmed cameras part 1 says which model is right.
  - **Known answers, replaced.**
    - K3' (camera convention, tool only): every model reads at least 25 dB against the photo at 18 or more of its 20 sampled filmed cameras (a wrong convention fails all 20; a blank view fails one or two).
    - K4' (midpoint camera, tool only): at 20 pairs the midpoint centre is the mean of the two centres (1e-6), its rotation is at equal angles from both neighbours (1e-4 rad), and those two angles sum to the angle between the neighbours.
    - V (the rule against photo truth: X24's trio A30, A30b, A90 at all 1,200 filmed cameras, 1,050 trained and 150 held out, each with its photo). Photo truth for a model at a camera: BLANK when its render is under 18 dB against the photo while at least one other model of the trio is at or above 25 dB against the same photo (the photo can be rendered); sound when at or above 25 dB. **V1:** at least 90 % of the truth-BLANK cases are flagged by the rule (BLANK or DEGRADED), with at least one truth-BLANK case for A30 and one for A30b (X24 found them). **V2:** no truth-sound case is classed BLANK, and at most 5 % of truth-sound cases sit on cameras "not judged". Printed beside, no pass mark: the whole table (truth under 18 / 18 to 25 / 25 and over, against BLANK / DEGRADED / ok / not judged), every truth-BLANK case with its numbers, the share of truth-sound cases classed DEGRADED (how to read that word).
    - V1 or V2 failing: part 2's counts are not read; part 1 stands alone (it needs K3' only).
  - **What is reported** (replaces the note's list): per bundle, part 1's frames and runs; part 2's BLANK, DEGRADED and not-judged counts over the 1,197 midpoints with their runs; part 2 at the 1,200 filmed cameras beside part 1 (the rule checked once more against photos, on the showcase models themselves); a sheet per bundle of up to 12 flagged views, each with the three renders and the two neighbouring photos, looked at.
  - **Order:** the census of the three bundles is one job and waits for the 90,000-step model.
  - **Not changed:** the cameras, the size, the renderer, the bundles, the prediction, the limits. Added limit: the trio is the reference, so a place where two of the three models are wrong is "not judged" or misnamed.
  - **Evidence used for this change:** the known-answer job above. No showcase model was rendered between its frames.
- **X25 record 1 (11:29 EST, 15 November): the amended rule passes against photo truth; the two existing bundles are clean at every filmed frame; what the blank stretch of X24's models is.** Part 2 (positions between frames) waits for the 90,000-step model.
  - **Validation** (job `x25_validate`, queue `20261115-161937-3334ed`, 73.5 s, peak 571 MiB; `runs/investigate/17-blank-census/known/validate.json`; X24's trio A30, A30b, A90 at all 1,200 filmed cameras, quarter size). K3' holds (A30 20 of 20 at 25 dB or more, A30b 19 of 20, A90 20 of 20); K4' holds (1.8e-15 in centre, 4e-16 rad). V1 holds: 58 of 58 truth-BLANK cases are classed BLANK. V2 holds: 0 of 3,536 truth-sound cases classed BLANK, 0 on cameras not judged. Whole table, photo truth against the rule's class: under 18 dB: 58 BLANK; 18 to 25 dB: 6 DEGRADED; 25 dB and over: 9 DEGRADED, 3,527 ok. DEGRADED among truth-sound cases: A30 0.77 %, the others 0. Pairwise agreement of the three models where all are sound: 1st / 5th / 50th percentile 29.6 / 31.9 / 34.1 dB (the 25 dB floor is clear of it). Not tested by this table: two models blank at one camera (no such case in the trio).
  - **Found by the validation itself, about X24's models.** A30 is under 18 dB against its photo on 22 consecutive filmed frames (1486 to 1507: 19 trained, 3 held out); A30b on 36 (401 to 436: 31 trained, 5 held out); A90 on none. The blank stretch is not a between-frames effect: each 30,000-step model of X24 is blank at frames it was trained on. Looked at (`x25_x24_trained_blank.png` in the session scratchpad; A30 at trained frames 1499 and 1493, A30b at 435 and 427, each beside A90 and the photo): a flat grey or brown screen, or a bright fog with the room faintly behind it; A90 shows the room as the photo does. Numbers and pictures agree.
  - **Part 1 on the two existing bundles** (job `x25_part1`, queue `20261115-162246-a2db73`, 39 s; run with `--part1-only`, which needs K3' and K4' alone; `census/census.json` at that time). `owner_room4_all3` (current recipe, 30,000 steps): 0 of 1,200 filmed frames under 18, under 22 or under 25 dB against the photo; minimum 25.24, 1st percentile 25.44, median 28.07 dB. `owner_room4_all3_stock` (stock, 30,000 steps): 0 of 1,200 under 25 dB; minimum 25.32, 1st percentile 27.03, median 28.82 dB. Looked at (`x25_part1_worst.png`, the three lowest frames of each bundle, both bundles and the photo side by side): ordinary pictures of the kitchen; the current recipe a little harder in contrast than the photo at its lowest frames, stock a little hazier at its lowest. No blank frame, no fog. Numbers and pictures agree.
  - **What this corrects.** My X24 text and the card's gotcha said "each 30,000-step model has a stretch of blank views". That holds for X24's two models (trained on 1,050 photos) and not for the two showcase models (the same trainer commit 2063dc2, the same steps, seed 0, trained on all 1,200): 2 of the 4 thirty-thousand-step models looked at have a blank stretch at filmed frames. For the bundles the owner looks at, the measured part of X24's gain that carries over is the +1.1 dB on sound views, not the removal of blank screens at filmed frames.
  - **Post hoc, descriptive: what the blank stretch is** (not in the note; job `x25_ablate`, queue `20261115-162711-fbf144`; `scripts/ablate.py`, `known/ablate.json`; pieces silenced by set, the stretch scored against its photos again, 58 frames elsewhere as the control). My first guess, one large piece around the camera, was wrong twice: an index of large pieces enclosing a camera reads 0 on both stretches (CPU, `x25_piece.py` in the scratchpad), and silencing every piece larger than 50, 20, 10, 5 or 2 % of the camera path's extent (1 to 5,951 pieces) leaves both stretches where they were (A30 13.39 dB, A30b 15.21 dB). Silencing the pieces whose centre lies near a camera of the stretch: A30, within 1 % of the path's extent (2,554 pieces) 13.13 dB; within 2 % (3,083 of 844,027 pieces) **23.90 dB**, lowest frame 22.05, control frames unchanged (28.92); within 5 % 23.44; within 10 % 23.50 with the control down to 27.97. A30b: within 1 % (992) 7.01; 2 % (3,471) 12.84; 5 % (5,758) 16.98; 10 % (12,247) 20.28 with the control at 28.44 against 29.17. Reading (mine): the blank stretch is a cloud of small pieces close to the camera path, a few hundred to a few thousand of them, that training has not removed by step 30,000; in A30 the cloud sits within 2 % of the path's extent of the cameras, in A30b it is wider and deletion restores only part. One job, two models, no held-out design: a description, not a method. The deletion sets were scored on frames that include X24's held-out photos of those stretches, so those photos are no longer untouched for any carving rule.
  - **Prediction against outcome so far.** I predicted 1 to 3 blank runs in each 30,000-step bundle, and 0.2 for both being clean: at filmed frames both are clean.
- **X25 record 2 (11:39 EST, 15 November): the census of the three showcase bundles: no blank position in any of them. X25 is closed.**
  - **Run.** Job `x25_census` (queue `20261115-163518-d9930b`, 68.5 s, peak 561 MiB; `runs/investigate/17-blank-census/census/census.json`), after the 90,000-step model existed (`all3_stock90k/DONE` 16:34:06Z). K3' holds for the three bundles (20 of 20 each; lowest 25.7, 27.5, 27.9 dB).
  - **Part 1, the 1,200 filmed frames against their photos** (training photos for all three bundles, so a description of fit, not held-out evidence). `all3` (current recipe, 30,000 steps): none under 25 dB, minimum 25.24, 1st percentile 25.44, median 28.07. `all3_stock` (stock, 30,000): none under 25, minimum 25.32, 1st percentile 27.03, median 28.82. `all3_stock90k` (stock, 90,000): none under 25, minimum 27.24, 1st percentile 27.74, median 29.48.
  - **Part 2, the 1,197 positions halfway between filmed frames, by agreement of the three models.** BLANK: 0, 0, 0. DEGRADED: 17 (`all3`), 0, 0. Not judged: 0, 0, 0. The rule at the 1,200 filmed cameras beside part 1: no BLANK anywhere; `all3` DEGRADED at 15 cameras whose photo score is 25 dB or more, the two stock bundles at none.
  - **The 17 flagged positions of `all3`** lie between frames 1258 and 1279: it agrees with each stock model to 23.1 to 26.8 dB there while the two stock models agree with each other to 31.2 to 33.1 dB. Looked at (`sheets/all3.png`, first four rows: frames 1263 to 1270, the three renders and the two neighbouring photos): the current-recipe render is a whole picture of the kitchen, brighter and harder in contrast than both stock renders and than the photos, which are darker in this stretch (the phone lowered its exposure as the windows came into view). A difference of brightness, not a missing or blank region. Part 1 says the same from the photo's side: these are the lowest frames of `all3` (25.2 dB against 28.4 to 28.9 for stock).
  - **Looked at besides:** `sheets/all3_stock90k.png` (first three rows) and `sheets/all3_stock.png` (first two rows), the positions where each stock bundle agrees least with the others, none flagged: whole pictures of the kitchen in all three models. And the deletion test's picture (`sheets/ablate_pic.png`, job `x25_ablate_pic`, queue `20261115-163006-ede076`): with the pieces near the stretch's cameras silenced the room is back at all four frames (A30 at 1499 11.18 to 23.67 dB, at 1493 13.93 to 22.93; A30b at 435 7.34 to 26.12, at 427 15.83 to 23.28), with damage to near objects (the red canister, streaks at the left edge of 427). Numbers and pictures agree throughout.
  - **Prediction against outcome.** I predicted 1 to 3 blank runs in each 30,000-step bundle (5 to 40 positions), fewer for the current recipe, none at 90,000 steps, and gave "both 30,000-step bundles clean" 0.2. Outcome: all three clean. The viewer screenshot at a BLANK position falls away: there is none.
  - **What stands.** (1) No bundle the owner looks at shows a blank screen at a filmed frame or halfway between two. (2) Blank stretches exist in X24's two 30,000-step models and in none of the other four models looked at (two showcase bundles at 30,000 steps, A90, the showcase bundle at 90,000): 2 of 4 thirty-thousand-step models, 0 of 2 ninety-thousand-step models (A90s was not in a trio; its lowest held-out view is 27.8 dB). The cause in both cases is a cloud of small pieces close to the camera path. (3) The current-recipe bundle is about 3 dB under stock against the photos on frames 1258 to 1279, by brightness.
  - **Limits.** The filmed path and its midpoints only: nothing here says what a bundle shows off the path. Quarter size. Three models as each other's reference. Fit to training photos in part 1.
  - **Candidate, not designed.** Removing pieces that sit close to where a camera stood ("the camera was there, so nothing else was") restored X24's blank frames in the deletion test. As a method it needs a rule fixed in advance for the distance and held-out data it has not touched (the benchmark folds; X24's held-out photos in those stretches are used up).
- **X24 addendum (11:39 EST, 15 November): the 90,000-step showcase bundle is built and was looked at in the viewer; no advice on the default until part B reads.**
  - **Built.** Job `make_all3_stock90k` (queue `20261115-160554-a301a6`; `runs/make/owner_room4/job_stock90k_showcase.sh`): stock recipe, 90,000 steps, seed 0, the same 1,200 photos and full-size folder as `owner_room4_all3_stock`; 1,060,406 pieces (the 30,000-step stock bundle: 860,059); linked as `owner_room4_all3_stock90k` BESIDE the others, nothing replaced; the owner's viewer serves it (`scene.json` HTTP 200).
  - **Viewer pictures** (`runs/investigate/16-train-length/viewer_pair90k/`: the four saved poses of X19, 1280 x 720, page loads only, 0 failed requests and 0 page errors on all eight; 30,000 against 90,000 steps, both stock). Pose `saved2` (close to the filmed path): the 90,000-step picture is a little crisper (the map on the wall, the tap, the lamp shades). Poses `couch`, `p3`, `p4` (off the path): not better. At `p3` a cream haze covers the right half of the 90,000-step picture where the 30,000-step picture shows the door and the window behind streaks; at `p4` it is a little hazier; at `couch` both are broken, with more thin needle-like streaks at 90,000 steps. Screenshot against screenshot the two bundles differ by 18.9 (couch), 26.7 (saved2), 22.7 (p3), 23.2 dB (p4): a difference, with no truth to say which is right.
  - **Reading (mine).** In the viewer the gain of longer training shows where X24 measured it, near the filmed path, and off the path the 90,000-step bundle looks no better, and worse at one pose of three. That is the question of part B (trainings queued, base stock seed 0), and its verdict comes before any sentence about a cost off the path. Not claimed: that the 90,000-step bundle is the better one to walk around in.

## X26. Export-time removal of matter the footage never constrained (no retraining): never-drawn pieces, and depth extent no camera saw from the side; with a census of flat surfaces (pre-data note, 12:10 EST, 15 November; written before any filtered model exists)
- **Why (the owner's walk, 15 November about 11:55, in their words).** Walked `owner_room4_all3_stock90k`: "it looks kinda cleaner"; "the ceiling needs to be cleaner and not smeared"; "there still alot of streaks and fogginess"; "the walk breakdowns when I look down form the ceiling"; "what bother me the most is the smeared streaks and the thin needle spikes and the holes". Four saved views (`runs/investigate/18-owner-views/poses.txt`: A_cleaner, B_ceiling, C_down, D_streaks), all off the filmed path, three of them high up.
- **Looked at before this note** (`runs/investigate/18-owner-views/`, the owner's four views, page loads only, 0 failed requests; sheets `owner_views_3bundles.png`, `owner_views_modes.png` in the session scratchpad, sent to the owner). Across bundles, as walked: the current-recipe bundle shows fewer thin spikes than both stock bundles and is softer and greyer; the 90,000-step stock bundle is crispest on windows and cabinets and has the most thin spikes around the ceiling lamps; the ceiling is a smear in all three (B, D). Viewer modes on the 90,000-step bundle: `tidy=1` replaces much of the ceiling smear by the flat pale backdrop at B and D and changes A and C little; `mode=clean` tears holes into walls and furniture; `mode=honest` turns most of the picture grey. The viewer draws no haze of its own at the owner's settings (records pass, `main.ts:580-677`): the fog is the bundle's pieces.
- **What the records already say** (pass over `OFFPATH_CAUSES.md`, `LOG.md`, the trainers, the viewer and the exporter by three agents, key claims re-opened by a verifier; digest `levers_map.json` in the session scratchpad). The only lever against spikes is the shape limit `--needle 1.0` of the current recipe (longest axis at most 10 times the middle one), not applied to stock bundles; it has no held-out number. The recipe as a whole is no better off the path and 0.3 to 0.7 dB worse on it (X15, X19). No step of the exporter or the viewer looks at a piece's shape or size. The bundle's own evidence file says 45.4 % of the 90,000-step bundle's pieces were never drawn in any training photo. Render-time tricks (X8) and the camera-path tube moved nothing; carving by depth is dead; the guess layer is a separate labelled layer.
- **Hypothesis.** A large part of the spikes and streaks the owner sees off the path is matter the footage never constrained: (a) pieces with no blending weight in any training photo; (b) the extent of a piece along the direction it was filmed from, where every camera that drew it looked from nearly the same direction (the spike "pointing back at the filmed path" of `afterframe/recon/shape.py`). Removing (a) and squeezing (b) leaves filmed views unchanged to first order and removes spikes and streaks elsewhere. It does not fill anything: holes stay holes, and may grow where a streak covered one.
- **Arms, fixed now** (applied to a trained stock model, nothing retrained; the filtered model is exported as a NEW bundle beside the others):
  - R1: drop every piece never drawn in a training photo (evidence "looks" = 0, computed at the training size).
  - R2a: R1, then for each piece whose drawing cameras span a fan under 15 degrees: if its standard deviation along its mean filmed direction exceeds 3 times its largest standard deviation across that direction, squeeze it along that direction to 3 times.
  - R2b: R1, then the same with a fan under 45 degrees and a limit of 1 times.
- **Known answers, tool only.** KA1: a model saved through the tool with no filter renders identically at 20 cameras. KA2: R1 changes no training view: at 20 trained cameras, full size, at least 55 dB against the unfiltered render. KA3: the squeeze on a synthetic piece: the deviation along the chosen direction equals the target and the two across it are unchanged (1e-5 relative); a piece under the limit or over the fan is returned untouched.
- **Gate on the filmed path, held-out photos** (X24's A90, stock 90,000 steps trained on 1,050 photos, against its 150 held photos; quarter size, the census's cached photos). An arm passes when its mean over the 150 held photos is within 0.10 dB of unfiltered A90 and no held photo is worse by more than 0.5 dB. The clean-up is the most aggressive arm that passes (R2b before R2a before R1). An arm that fails is recorded as costing on the path.
- **Then, in this order.** (1) The clean-up applied to the 90,000-step showcase model, exported as `owner_room4_all3_stock90k_clean` (R1 alone as `..._r1` beside it), the owner's four views shot as walked; I write what I see for spikes, streaks, holes and ceiling BEFORE any off-path number. (2) The same filter on the leave4 fold's stock model, scored off the path against held-out photos by the lane's scorer: reported with its interval; "better" only by the plan's fixed rule; "no harm" means not under -0.10 dB colour-fitted. (3) The links go to the owner; the default stays the owner's call.
- **Flat-surface census (measurement only, CPU).** Whether a flat ceiling, floor and walls are supported by what was measured: planes fitted to well-supported pieces (drawn by at least 10 cameras over a fan of at least 20 degrees). Per plane: pieces on it, the half-thickness holding 68 % of them as a share of the floor-to-ceiling height, the share of the room's footprint it spans, and the share of all pieces lying beyond the ceiling plane by more than three thicknesses. A flat layer is "supported" for a surface at a half-thickness of at most 1.5 % with at least 2,000 pieces. Nothing is built from it in X26.
- **Predictions (mine).** R1: held photos unchanged to 0.01 dB; pictures like `tidy=1` at B and D without the backdrop tint. R2a: -0.02 dB on held photos, passes; spikes around the lamps visibly fewer at C and D. R2b: -0.15 dB, fails the gate. Off the path on leave4: between 0.0 and +0.2 dB colour-fitted, interval through 0 (spikes cover few pixels). Ceiling plane: supported; walls: partly. Probability that the owner prefers the cleaned bundle to the one walked: 0.55.
- **Cost.** No training. Render-only jobs of seconds; two bundle exports of under a minute each. Limits said now: one room; the gate uses one model; a filter chosen on the filmed path is tested once off it.
- **X24 part B result (12:39 EST, 15 November): longer training COSTS off the path, by the rule fixed in advance.** Fold leave4, benchmark size, the frozen route, against stock seed 0 at 30,000 steps (`runs/rvv/len1` against `runs/rvv/base3/leave4`; jobs `x24_s90` 1,021 s, `x24_s90s` 938 s, `x24_partb_score` `20261115-170659-fed73f` 1,144 s; group B 3,104 s of 5,400). Known answers pass (`partb_known`: stock, floor, N0, N1, N1x4 reproduce the base's scores with 0 dB difference on 200 off-path, 86 on-path and 44 gap views).
  - **s90 (stock, 90,000 steps):** off the path colour-fitted **-0.587 dB [-0.785, -0.426]** (19.30 against 19.88; 200 views in 6 blocks), raw -0.385 [-0.542, -0.248], masked LPIPS worse by 0.016 colour-fitted and 0.026 raw; on the path **+0.771 dB [+0.586, +0.949]** (36.58 against 35.81; 86 views); gap band -0.36 [-1.11, +1.05]. Statement by the rule (under -0.5 dB with the interval's upper end under 0): "Longer training costs off the path".
  - **s90s (growth schedule stretched):** off the path colour-fitted -0.411 [-0.657, -0.157]: no statement by the rule (not under -0.5), though its interval excludes 0 too.
  - **What it means.** On this capture more steps buy fit to the filmed walk (+0.77 dB on the fold's on-path views here, +1.56 dB at full size in part A) and pay for it away from the walk (-0.59 dB). The viewer pictures of the 90,000-step showcase bundle said the same before the number existed (a little crisper near the path, hazier at one off-path pose of three). The owner, after walking it, called it "kinda cleaner": their views and their eye stay the judge of the default.
  - **Prediction against outcome.** I predicted s90 -0.15 dB and "no statement" at 0.75: wrong; the cost is four times my figure.
  - **Limits.** One fold, one seed per arm, benchmark size (the showcase is full size), seed noise 0.13 dB taken from the design; the rule's confirmation folds (leave2, leave3) were not run, so the route prints "no verdict (no seed noise)" as a diagnostic beside the rule's statement.
  - **Mishap, mine.** I ran `partb_verdict` a second time to see its head: the verdict tool refused to overwrite its JSON (intact, the record) and the launcher's redirect replaced `partb/verdict/s90_vs_stock.txt` (the first run's printed text for s90) by the refusal line. Nothing of record is lost; the text can be printed again from the JSON.
  - **Follows.** X26's off-path check takes both bases: the fold's stock model at 30,000 steps and s90, each with and without the clean-up, to see whether removing never-constrained matter gives back what longer training costs off the path.
- **X26 record 1 (12:46 EST, 15 November): the tool passes its known answers and the held-out gate, the most aggressive arm included; the flat-surface census is negative; the review found one defect in the showcase script, fixed before any filtered showcase bundle exists. No filtered bundle has been looked at yet.**
  - **Known answers** (`runs/investigate/19-clean-export/known/known.json`, job `x26_known` `20261115-172839-609bf3`): KA1 bitwise and 0.0 at 20 full-size cameras; KA2 60 dB (the cap) at all 20 full-size trained cameras for A90 and for the showcase model (reviewer's own 5 cameras: identical or 145.9 dB); KA3 passes to 1e-6 on 320 synthetic pieces. Evidence is the exporter's own `compute_evidence` at the training size (1914 x 1074).
  - **Never drawn in any training photo:** A90 494,120 of 1,083,032 pieces (45.6 %); the 90,000-step showcase model 481,355 of 1,060,406 (45.4 %).
  - **Gate, 150 photos A90 never trained on** (`gate/gate.json`, job `x26_gate` `20261115-172902-9e92c5`; quarter size; recomputed independently by the reviewer from the stored renders): R1 -0.000004 dB, worst photo -0.0002; R2a -0.00005 dB, worst -0.0025 (2,528 pieces squeezed); **R2b -0.021 dB, worst photo -0.155 dB (76,849 pieces squeezed of 309,168 under a 45-degree fan)**. All pass (within 0.10 dB, no photo worse by 0.5). The clean-up by the note's order is **R2b**. Looked at by the builder (`gate/sheet/worst_held.png`): no visible change for R1 and R2a, a faint difference on the window blinds for R2b's worst photo.
  - **Prediction against outcome.** R1 as predicted. R2a predicted -0.02 dB: measured 400 times smaller, because it touches 2,528 pieces. R2b predicted -0.15 dB and failing: measured -0.021 dB and passing.
  - **Tool choices accepted, mine to accept.** The first clean job stopped on the tool's own rebuild check: 12 (R2a) and 349 (R2b) squeezed pieces come out thinner than the tool's floor of 1e-7 scene units and are written at the floor. The builder changed the CHECK (written pieces must rebuild their floored target), not a number of the design; the reviewer accepts it and so do I: the floor moves a deviation by at most 1e-7 units. The showcase's R1 by computed evidence differs from the bundle's own figure by one piece that sits exactly at the 1/255 opacity cut.
  - **Review** (`review/REVIEW.md`; own float64 test of the squeeze on 80,000 random pieces and end to end on 4,000; gate recomputed; one GPU spot check): everything verified EXCEPT one defect: `showcase.sh` fed the squeeze the bundle's ROUNDED evidence (fan in whole degrees, direction to 1/127), which squeezes 73,206 pieces of the showcase model where the gated construction squeezes 73,869 (788 pieces near the 45-degree limit left out, 125 added). Verdict NOT OK until the script uses computed evidence. Fix: the reviewer's one-line change, applied before any export; the export is checked against the reviewer's reference numbers (`review/show_compare.json`: source "computed", about 481,356 never drawn, about 73,869 squeezed).
  - **Flat-surface census: NOT supported, by the note's rule** (`planes/planes.json`, CPU; 470,402 well-supported pieces). Half-thickness holding 68 % of a plane's pieces, as a share of the room height: ceiling 3.20 %, floor 2.90 %, walls 2.45, 2.63, 3.05 and 1.76 %, against the 1.5 % of the rule. The band the fit called "ceiling" lies BELOW every camera (it is the densest flat band of the top 15 % of well-supported pieces, cabinet tops and the like); a ceiling fitted above the cameras has 11,603 well-supported pieces at 3.21 %. Only 34,631 well-supported pieces lie above the mean camera height at all. My prediction (ceiling supported, walls partly) was wrong. What it does and does not say: the model's pieces do not sit on tight planes and the ceiling is barely held by well-supported pieces; it does not test whether the photos themselves agree on a plane (a different measurement, not run).
  - **Additions, written before any filtered showcase bundle or off-path score exists, because of X24 part B** (longer training costs 0.59 dB off the path): (1) the clean-up is also exported for the 30,000-step stock bundle, as `owner_room4_all3_stock_clean`, so the owner can compare both bases with and without it; (2) the off-path check runs on both fold models, stock at 30,000 steps and s90, each under R1 and R2b, through the frozen route of part B (not a lane scorer), with these readings: each filtered arm against its own unfiltered model ("no harm" = not under -0.10 dB colour-fitted off the path; on the path not under -0.10 dB), and s90 with R2b against stock at 30,000 steps (does the clean-up give back what longer training costs?). Predictions (mine): stock R2b against stock +0.05 dB off the path with the interval through 0; s90 R2b against s90 +0.10; s90 R2b against stock -0.45 (the cost stays); on the path all within 0.05 dB.
- **X26 census 2, pre-data note (12:55 EST, 15 November; CPU only, measurement only, nothing built): does the camera solve's own sparse cloud hold a flat ceiling?** The first census asked the model's pieces and found no ceiling above the cameras worth the name. The sparse points of the 1,200-photo solve (`runs/make/owner_room4/prepared_full/sparse/0/points3D.bin`) are an independent source: each is triangulated from matched image features, with no splat fitting. Why now: the owner's first wish is a ceiling that is "cleaner and not smeared", the clean-up of X26 fills nothing and flattens nothing, and a flat ceiling can only be built honestly if something measured says where it is.
  - **Rule, fixed before the file is opened** (the first census's numbers, in scene units): up direction and floor height from `planes/planes.json`; points with a reprojection error of at most 2 px; candidates are the points higher than the highest camera centre plus 0.05 units; a plane within 15 degrees of horizontal fitted by the census's RANSAC (inlier threshold 0.0241 units). **"Supported by the sparse points" = at least 2,000 points within 0.054 units of the plane AND a half-thickness holding 68 % of them of at most 0.0162 units** (5 % and 1.5 % of the first census's H = 1.081).
  - **Printed beside it, descriptive:** points in the file and above the cameras; the plane's height above the floor and above the cameras, its tilt, the share of the sparse cloud's footprint its points span; a histogram of heights above the cameras; the same fit on the model's well-supported pieces for comparison (the first census's "alternative ceiling").
  - **Prediction (mine):** NOT supported: under 2,000 points in any band above the cameras (a white ceiling seen at a grazing angle gives few features); a weak band about 0.9 to 1.1 units above the floor's level plus the camera height.
  - **What follows:** supported: a design note for a ceiling built from that plane (not in X26). Not supported: the flat-ceiling idea stays unbuilt; the only untested route left is asking the photos themselves (a plane sweep), and that is a separate design.
- **X26 census 2 result (12:56 EST, 15 November): NOT supported, by the note's rule; the sparse cloud holds no flat ceiling either** (`runs/investigate/19-clean-export/planes2/sparse_ceiling.json`, `side_sparse.png`, CPU, seconds).
  - **By the rule.** 82,261 sparse points in the file; 6,027 lie above the highest camera plus 0.05 units. The best plane within 15 degrees of horizontal among them sits 0.37 units above the mean camera height (1.55 above the floor), holds **1,344 points** within 0.054 units and has a half-thickness of **0.0320 units** (2.96 % of the first census's H): under the 2,000 points and twice the 0.0162 of the rule. The same fit on the model's well-supported pieces: 6,560 pieces, 0.0350 units (3.23 %), 0.26 above the cameras.
  - **What the heights say** (histogram in the file, and the side picture, looked at): above the cameras the points thin out evenly, about 450 to 530 per 0.05 units up to 0.6 above the highest camera, then 120 to 180 per bin up to about 1.3, then nothing. There is no band. The plane the fit found is not a ceiling: it is the densest level of things above head height (tops of doors and cabinets, by its height). The room's top edge, where the points stop, is about 1.2 to 1.3 units above the cameras and is held by a few hundred scattered points.
  - **Two things the file could not give** (said because the rule named one of them): this copy of the solve carries no reprojection errors (all 0) and no track lengths, so the "error at most 2 px" filter removed nothing.
  - **Prediction against outcome.** Predicted NOT supported with under 2,000 points in any band: so it reads (1,344). The "weak band" I expected is not there at all.
  - **What stands.** Neither the model's pieces nor the camera solve's points say where a flat ceiling is to better than about 3 % of the floor-to-camera height, and the level they agree on best is not the ceiling. A ceiling sheet built from either would be a guess with a measured-looking name. The one untested source is the photos themselves (a plane sweep scored by agreement between photos); it gets its own design or none.
- **X26 record 2, part 1 (13:09 EST, 15 November): THE LOOK at the owner's four views in the cleaned 90,000-step bundles, written before any off-path number exists** (the fold's scoring job `x26_fold_score` is still running and `fold/RESULT.md` does not exist; pictures `runs/investigate/19-clean-export/look_early/look_<view>.png`, `crops_first_look.png`; the as-walked pictures are those of `18-owner-views/default/`, same tool, same settings; all page loads without a failed request).
  - **Export checked against the review's reference:** job `x26_showcase` (`20261115-174753-27fdb0`, exit 0, 118 s). `owner_room4_all3_stock90k_r1` and `owner_room4_all3_stock90k_clean`: evidence computed (not the bundle's rounded file), 481,356 never drawn and dropped, 73,869 of 303,553 candidates squeezed in the cleaned one (the reference: 481,356 and 73,869), 579,050 pieces each; both links answer 200.
  - **Dropping the never-drawn pieces alone changes nothing one can see.** Between the bundle as walked and `_r1`, 0.12 to 0.21 % of the pixels of a view differ by more than 16 of 255 (mean difference 0.12 to 0.23 of 255). 45 % of the pieces are as invisible from the owner's off-path views as from the filmed ones. **The note's first hypothesis (a large part of the spikes and streaks is never-drawn matter) is wrong at these views**, and so is my prediction that R1 would look like the tidy style.
  - **The squeeze (the cleaned bundle) changes about 1 % of the pixels** (0.26 % at A, 1.02 % at B, 0.67 % at C, 1.08 % at D beyond 16 of 255). What I see:
    - **Thin needle spikes: fewer and shorter around the ceiling lamp mounts.** Clear at D (the white starburst is more compact, its long needles are gone), modest at C and at B's lamp tops (several needles remain). The lamp cords themselves stay.
    - **Smeared streaks, the smeared ceiling, the fog: unchanged at all four views.** The large soft blobs that make up the smear are not touched by either rule.
    - **Holes: unchanged** (share of near-black pixels equal to the fourth decimal in all four views).
    - **One new defect:** at B's lower left a blurred bright edge has turned into a band of sharp glittering specks.
    - A: no difference I can find.
  - **Reading, mine, before the numbers.** The clean-up does a small part of one of the owner's three complaints (needle spikes) and nothing for the other two (smeared streaks, holes) or for the ceiling. The smear is made of pieces that training photos did draw, large and soft, seen here from close by and from above; an evidence rule that only asks "was it ever drawn" or "was its depth seen from one side" does not reach them. Whether the squeeze helps or costs at held-out photos off the path is what the fold says next; a gain there would not change what is seen here.
  - **Prediction against outcome.** "R1 like tidy at B and D": wrong. "Spikes around the lamps visibly fewer at C and D": holds for D, weakly for C. My 0.55 that the owner prefers the cleaned bundle: I would now say the two are hard to tell apart in a walk.
- **X26 follow-up, pre-data note (13:18 EST, 15 November; descriptive, one small render job, no score): what are the owner's four views made of?** Written after the look (the smear is untouched by the clean-up) and before the job's output is read (job `x26_smear_made_of`, `20261115-181813-5fac6f`; tool `runs/investigate/19-clean-export/smear/what_is_smear.py`).
  - **Measured.** At each of the four views of the bundle as walked, every piece's blending weight in the picture (the exporter's evidence trick at the viewer's own camera: up, yaw, pitch, vertical angle 60 degrees), and the picture's total weight split by: fan of the directions the piece was filmed from; number of cameras that drew it; its largest axis; its distance from the eye; its size on the screen (standard deviation of the largest axis in pixels); above or below the cameras. Known answers: the weights sum to the summed alpha picture; the offline picture is the viewer's view (looked at beside the screenshot).
  - **Hypothesis (mine).** The smear is made of pieces the training photos did draw, seen here from close by: large on the screen. **Prediction:** at B and D more than half of the picture's weight sits in pieces whose on-screen standard deviation is 64 pixels or more, and most of that weight belongs to pieces with a fan of 45 degrees or more.
  - **What follows.** If so: no rule on training evidence at export reaches the smear; the levers are a display rule for pieces that are huge on the screen (judged by the owner's eye, there is no photo from up there) or a limit on piece size in training (a retraining, scored on the fold). If the weight sits instead in pieces with a narrow fan: a stricter evidence rule at export gets its own gate.
- **X26 follow-up result (13:22 EST, 15 November): the smear is made of pieces that hundreds of training photos drew, huge on the screen from where the owner stands; and at two of the four views the scoring renderer draws a veil the browser does not show** (`runs/investigate/19-clean-export/smear/what_is_smear.json`, `made_of_<view>.png`; job `20261115-181813-5fac6f`, 478 MiB; the bundle as walked).
  - **Known answers.** Weights sum to the alpha picture to 1e-6 at all four views. The offline picture shows the viewer's view (B and C looked at beside the screenshots: lamps, cords, windows and furniture sit in the same places), but its agreement with the screenshot is 23.6 dB at A, 22.4 at D and only **12.1 at B and 14.1 at C**: see the last point.
  - **Where the owner stands** (corrects the X26 note's "three of them high up"): A 0.13 units below the mean camera height; **B 0.94 below it, about a quarter of a unit above the floor, looking 48 degrees UP at the ceiling**; C 0.89 and D 0.78 above it (the cameras span 0.16 in height). The nearest filmed camera is 0.35, 0.94, 1.11 and 0.75 units away.
  - **What the pictures are made of** (share of the scoring renderer's blending weight; A / B / C / D): never drawn 0.0 / 0.1 / 0.0 / 0.0 %; drawn by 200 cameras or more 94 / 99 / 98 / 98 %; on-screen standard deviation of 64 pixels or more **42 / 84 / 68 / 78 %**, of 256 pixels or more 3 / 41 / 49 / 10 %; largest axis of 16 camera spacings or more 50 / 91 / 69 / 78 %; the ten heaviest pieces alone 12 / 56 / 54 / 41 %; fan of filmed directions of 45 degrees or more 68 / 71 / 36 / 46 %.
  - **Prediction against outcome.** "More than half of the weight in pieces of 64 pixels or more at B and D": holds (84 and 78 %). "Most of that from pieces with a fan of 45 degrees or more": holds at B (60 of 84), fails at D (31 of 78) and at C (13 of 68): there the big pieces were filmed from a fan of 15 to 45 degrees.
  - **What it means for the clean-up.** The smear is not stray matter. It is the room's own large pieces (walls, ceiling, the big soft ones that plain surfaces are built from), each drawn in hundreds of training photos, seen from so near or so far off the filmed directions that a handful of them fill the screen. No rule that asks whether a piece was filmed can remove them without removing the ceiling and the walls from the filmed views too. What remains is a rule that depends on where the viewer stands: the tidy style's fade by filmed direction is one (looked at: it calms B, C and D and wipes part of the couch and table at A, and a real object at the standing pose `couch`), a limit on on-screen size would be another.
  - **The scoring renderer and the browser do not draw the same picture at B and C.** At C the offline picture lies under a pale fog that the screenshot does not have; at B under a blue-violet veil. The viewer's library (Spark 2.4.0; `viewer/src/main.ts` sets neither value) does not draw a piece whose centre lies more than 40 % outside the view (`clipXY` 1.4) and cuts every piece at a radius of 512 pixels (`maxPixelRadius`); the scoring renderer draws every piece that reaches the picture, at full extent. Where a few giant pieces carry half the picture, the two differ by more than 10 dB. **Open, and it bears on every off-path number of this program:** whether this also happens at the benchmark's held-out views. A cameras-only count is running (`smear/fold_bigpieces.py`: no photo read, no score); X23 (browser pictures at held-out poses against the photos) is the experiment that settles it.

## X27. Does the scorer draw what the browser never shows? The browser's own cut (pieces centred more than 40 % outside the view) applied in the scorer at held-out views (pre-data note, 13:23 EST, 15 November; written before any score under the cut exists)
- **Why.** Two things measured in the last hour (X26 follow-up result, above). (1) At the owner's views B and C the scoring renderer's picture and the browser's screenshot of the same pose differ by more than 10 dB: the scorer draws a veil over the picture, the browser does not. The viewer's library does not draw a piece whose centre lies more than 40 % outside the view (`clipXY` 1.4, its default; `viewer/src/main.ts` does not set it) and cuts every piece at a radius of 512 pixels; the scoring renderer draws every piece that reaches the picture, at full extent. (2) A count with cameras only, no photo read (`runs/investigate/19-clean-export/smear/fold_bigpieces.json`, job `20261115-182145-b2c6a3`): at the 200 off-path held-out views of fold leave4, pieces centred more than 40 % outside the view carry on average **7.7 %** of the scorer's picture for the stock model at 30,000 steps (9 in 10 views under 12.4 %, largest 16.6 %) and **18.6 %** for s90, the 90,000-step model of X24 part B (9 in 10 under 36.0 %, largest 47.1 %; 79 of 200 views above 20 %). On the path: 4.4 % and 5.0 %. So the benchmark scores matter the product never shows, off the path more than on it, and for the longer-trained model more than twice as much.
- **What is at stake.** Every off-path number of this program was read as "what the walk-around looks like". X24 part B ("longer training costs 0.59 dB off the path") may be, in part or whole, a statement about pieces the browser drops. The 512-pixel cut is NOT part of this experiment (it cannot be reproduced in the scoring renderer without changing it); the browser's true picture at held-out poses is X23's question and X23 runs next.
- **Hypothesis.** At held-out views, the picture without the pieces the browser drops differs from the scorer's picture by a measurable amount against the photos, off the path more than on it, and s90's off-path deficit against stock shrinks under the browser's cut.
- **Arms** (render-time only, on models that exist; fold leave4; the lane scorer of X8, `runs/investigate/7-tricks/scripts/tricks.py`, copied, with its known answers; whole picture, raw and colour-fitted PSNR per view against the held-out photo):
  - V0: the model as scored.
  - V5: per view, a piece is not drawn when its centre projects more than 1.4 times the half-width or half-height from the picture's centre (the library's number; none of mine).
  - N5 (null): per view, as many pieces as V5 drops, drawn at random among pieces of matching opacity (X8's null).
  - Models: stock seed 0 at 30,000 steps and s90, both on leave4; stock seed 0 on leave2 as the second fold.
- **Known answers, tool only.** V0 reproduces each model's stored per-view scores as in X8 (1e-5). V5 with the factor set to 1e9 equals V0 exactly. At three views the set V5 drops equals an independent count in numpy. The dropped pieces' share of the weight at the 200 off-path views reproduces the cameras-only count above (7.7 % and 18.6 %, to 0.1 point).
- **Readings, fixed now** (paired per view, intervals by resampling the lane's time blocks; colour-fitted unless said):
  - R1 "the browser's cut changes the off-path score": the difference V5 minus V0 off the path is at least 0.3 dB in size, with an interval excluding 0, for at least one model, and N5 minus V0 is under 0.1 dB in size.
  - R2 "part B's cost belongs to the scorer": s90 minus stock off the path is under -0.4 dB as scored (part B's sign reproduced in this scorer) AND above -0.2 dB under V5. "Part B's cost is real under the browser's cut too": under -0.4 dB under V5 as well. Anything between: recorded as between.
  - R3 "the path is not touched": V5 minus V0 on the path within 0.1 dB for both models; otherwise the cut matters on the path as well and is reported so.
- **Predictions (mine).** V5 minus V0 off the path: stock +0.2 dB, s90 +0.6 dB; on the path within 0.05 dB; s90 minus stock under V5: -0.2 dB (between). N5: 0.0. Probability that R1 holds: 0.6.
- **What follows.** R1 holds: the program's tables get a second column "as the browser draws it" from here on, X23 moves to the front, and whether the benchmark's fixed metric changes is the owner's decision (the plan's metric is frozen; nothing is moved here). R1 fails: the difference seen at the owner's views is a matter of extreme poses; recorded, and the tables stand as they are.
- **Cost.** No training. Render-only lane jobs of minutes (X8's took 836 s in all, under 1 GiB). Limits said now: one room, one seed per model; a lane scorer, not the frozen route; the cut is the library's centre rule only.
- **X27 addendum 1 (13:26 EST, 15 November): the premise holds at the owner's four views (no held-out photo involved, no score of the experiment read)** (`runs/investigate/19-clean-export/smear/clip_vs_shot.json`, `clip_vs_shot_<view>.png`, job `20261115-182608-69710a`; the bundle as walked). Agreement of the scoring renderer's picture with the browser's screenshot of the same pose, below the viewer's help text, A / B / C / D: as scored **23.6 / 12.1 / 14.1 / 22.4 dB**; with the library's centre rule at 1.4 **27.4 / 26.9 / 26.1 / 26.8 dB**; with the rule at 1.0 (a number that is not the library's) 25.4 / 24.4 / 24.7 / 24.7. Looked at for C: the fog over the scored picture is gone under the rule and the picture is the screenshot's, a little paler. So the centre rule is what separates the two renderers at these poses, and 1.4 is the factor that fits. What is left (26 to 27 dB) includes the 512-pixel cut, the yellow path line and the note box in the screenshot.
- **X26 record 2, part 2 (13:42 EST, 15 November): the 30,000-step pair looked at, THEN the off-path numbers opened; by the note's readings the clean-up is a trade, not a free gain; it is not adopted and the bundles stay as options beside the others.**
  - **The 30,000-step pair, looked at first** (`owner_room4_all3_stock_clean`, job `x26_showcase30` `20261115-180518-14f424`: 147,918 of 860,059 pieces never drawn (17.2 %), 82,063 squeezed, 712,141 pieces out; shots `19-clean-export/shots/` by the workflow's agent, 20 pictures, no failed request; its pictures of the cleaned 90,000-step bundle equal mine to 0.01 of 255; stacks `look_early/look30_<view>.png`). 0.3 / 1.9 / 0.5 / 1.4 % of the pixels change at A / B / C / D. At B the long pale needles of the lower-left starburst are gone and the lamp's spike is shorter; a sprinkle of glitter appears below it. At D the 30,000-step model has no needle starburst to begin with (soft blobs where the 90,000-step model has spikes), and the cleaned picture adds a few specks above the map. Smear, ceiling, holes: unchanged, as in the 90,000-step pair.
  - **Off the path, the frozen route of part B** (`19-clean-export/fold/RESULT.md`; fold leave4, benchmark size, root `runs/rvv/clean1`; job `x26_fold_score` `20261115-175455-aa95ff`, 1,684 s; known answers pass: stock, floor and the nulls reproduce `base3` and s90 reproduces `len1` with 0 dB difference; the filtered models at 10 trained cameras 60 dB). Candidate minus base, colour-fitted, 95 % block interval; 200 off-path, 86 on-path views:

    | comparison | off the path | off the path, raw | on the path |
    |---|---|---|---|
    | stock + R1 against stock | +0.002 [-0.000, +0.005] | +0.003 | +0.000 |
    | stock + R2b against stock | +0.092 [-0.029, +0.194] | +0.179 [+0.052, +0.317] | **-0.218 [-0.332, -0.127]** |
    | s90 + R1 against s90 | -0.000 [-0.003, +0.002] | +0.000 | +0.000 |
    | s90 + R2b against s90 | **+0.272 [+0.083, +0.543]** | +0.307 [+0.103, +0.588] | **-0.310 [-0.449, -0.201]** |
    | s90 + R2b against stock | -0.315 [-0.441, -0.213] | -0.078 [-0.292, +0.115] | +0.461 [+0.273, +0.652] |

    Masked LPIPS moves by 0.002 or less within a base. Never drawn in the fold models: 17.9 % of stock's pieces, 47.2 % of s90's; squeezed: 117,010 and 105,734.
  - **By the note's readings.** R1: no harm and no gain anywhere (0.00 dB): 18 to 47 % of the pieces are dead weight, off the path as on it. R2b: "no harm" holds off the path (+0.09 and +0.27 dB, the second with an interval above 0) and **fails on the path (-0.22 and -0.31 dB against the -0.10 of the note)**. "Better" by the plan's rule (0.5 dB and the on-path guard): no. On s90 the squeeze gives back about half of what longer training costs off the path (-0.59 becomes -0.32 against stock) and takes 0.31 of the 0.77 dB it gains on the path.
  - **Why the gate did not see the on-path cost.** The gate's 150 held photos are frames of the trained clips themselves (every eighth frame): -0.021 dB. The fold's on-path views are another clip's frames near the trained paths, a few degrees and centimetres away: -0.22 to -0.31 dB. A piece squeezed along the direction it was filmed from looks the same from exactly there and different from a step aside. The gate tested the one place where the squeeze cannot show.
  - **Prediction against outcome.** Off the path: stock +0.05 predicted, +0.09 measured; s90 +0.10 predicted, +0.27 measured; s90 with the clean-up against stock -0.45 predicted, -0.32 measured. On the path "within 0.05 dB": wrong by four to six times.
  - **Numbers and pictures agree.** Small changes on about 1 % of the pixels: fewer needle spikes (the off-path gain), glitter where a blur was (a cost the scores do not single out), nothing on the smear.
  - **Decision.** The clean-up is not made part of the exporter. The three bundles stay beside the others as the owner's options (`_stock90k_r1`, `_stock90k_clean`, `_stock_clean`); the default is the owner's call. R1 (dropping never-drawn pieces) is safe and worth having for size alone (the 90,000-step bundle loses 45 % of its pieces with no visible or measured change); it gets its own small change with the exporter's tests, not today.
  - **Limits.** One fold, one seed per base; the scores are the scoring renderer's, which draws pieces the browser never shows (X27, running); the look is four views of one room.
- **X23 addendum 3 (13:52 EST, 15 November; before any picture of the added arms exists; record 2 holds two pages so far, all3 B0 and leave4 B0, neither scored nor read): two added arms that switch the library's centre rule, because X27 found that none of B0 to B4 tests it.**
  - **Why.** The browser's library does not draw a piece whose centre lies more than 40 % outside the view (`clipXY` 1.4) and cuts every piece at a radius of 512 pixels. X27 applied the centre rule in the lane scorer: it costs 0.61 to 0.84 dB at held-out views ON the path and 0.18 to 0.33 dB at gap views (whole picture, colour-fitted; `runs/investigate/20-viewer-clip/RESULT.md`, review pending), and the loss sits at the picture's edges (sheet looked at). B3 lifts the radius cut (4,096) and keeps the centre rule, so no arm of the note measures it. If the browser loses the same on the path, that is a part of G that one setting gives back.
  - **Added arms** (branch `viewer-parity` gets `?clipxy=FACTOR` beside `stddev`, `maxpx`, `minalpha`; absent = the library's 1.4, so B0 to B4 draw what they drew):
    - **B5 = B0 + `clipxy=3`**: the centre rule out of reach, every other default kept, the 512-pixel cut included. With that cut on, a piece centred more than 1.54 (across) or 1.95 (up) times the half-picture away cannot reach a 1914 x 1074 picture at all, so 3 stands for "off" down to a window 512 pixels tall. Checked browser against browser at the owner's four views, no photo involved (`runs/investigate/21-viewer-params/shots/clip_3`, `clip_off`): centre rule 3 against 1,000 agree at 46.5 to 50.2 dB, two shots of the default agree at 47.3 to 51.3 dB (the repeat noise), and either differs from the default by 35 to 43 dB.
    - **B6 = B3 + `clipxy=1000`**: the scorer's footprint and no centre rule, the nearest this library comes to drawing every piece gsplat draws. Diagnostic only, never adopted here: with both limits off the owner's view C turns into a flat veil (lane 21, `variants_C_down.png`, looked at).
  - **Unchanged.** Arms B0 to B4, the views, the references, the gates, readings (a) to (e), the bars and the adoption order B1, B2, B3 of the note. The record's verdict is produced first by the unchanged `scripts/score.py` on B0 to B4. The added arms are scored by a copy whose only difference is the arm list (checked by diff), into a folder of its own.
  - **Readings for the added arms, fixed now** (raw PSNR against the photo unless said; intervals as in the note: 2,000 bootstrap draws over views):
    - **"The centre rule costs on the path in the browser":** mean over S_on of [PSNR(B5) - PSNR(B0)] is at least 0.3 dB with a lower bound above 0. **"It does not":** under 0.1 dB in size. Otherwise: small, reported with its interval.
    - **B5 is offered to the owner as the viewer's setting** only if ALL hold: that reading; (b) as written (S_held off raw and colour-fitted each not below B0 by more than 0.1 dB, S_held on + gap raw mean gains); (c) LPIPS on S_on at most B0 + 0.005; (d) frame rate at least 30 fps or 0.7 x B0's, same session; (e) the sheet agrees, looked at before the verdict; and (f) the owner's four saved views are not worse (browser against browser; pictures looked at; measured above at 35 to 43 dB from the default, no veil). The default changes only on the owner's word.
    - **B6, descriptive:** mean PSNR(B6, R_ply) beside B3's and B0's on S_on and on S_held off: how much of the browser-to-scorer distance the four limits together explain.
  - **Predictions (mine).** B5 - B0 on S_on: +0.4 dB (range 0.1 to 0.8); S_held on + gap +0.3; S_held off within 0.1; frame rate within 5 % of B0's; PSNR(B5, R_ply) on S_on at least 1 dB above B0's. B6 is the arm nearest R_ply on S_on (at least 0.5 dB above B3's) and reads within 0.2 dB of B3 against the photo at S_held off. Probability that B5 meets every clause: 0.45.
  - **Order of the pages.** The eight missing pages of the note (B1 to B4 on all3 and leave4) and the four added ones (B5, B6), one queue job each at normal priority, leave4 pages first; no screenshot and no small GPU job of mine while an all3 page runs (criterion (d)).
  - **Limits.** S_on are training cameras of the all3 bundle (X27's on-path loss was at held-out on-path views of a fold model); one room; the added arms were chosen after X27's numbers were seen, which is why their bars are stated here and the note's arms keep their own.
- **X27 result (13:58 EST, 15 November): applied in the scorer, the browser's centre rule hardly moves the off-path score on the note's two models and costs 0.6 to 0.8 dB ON the path; R1 does not hold, R2 "between" (its premise was not reproduced), R3 fails; independent review OK. The fixed metric and the program's tables stay as they are; the question moves to the browser itself (X23, addendum 3).**
  - **Run** (`runs/investigate/20-viewer-clip/`: `RESULT.md`, `out/result.json`, `HANDBACK.md`, tool `scripts/clip_score.py` = X8's `tricks.py` plus the per-view cut; nine lane jobs, all exit 0, peak 0.27 GiB; workflow `wf_d291509e-818`, builder then reviewer). Known answers K1 to K4 pass (stored per-view scores reproduced to 5e-6; factor 1e9 equals as scored bitwise; drop sets equal an independent numpy count; dropped weight share equals the cameras-only count to 6e-8). Whole picture, dB, colour-fitted unless said; V5 = the centre rule (factor 1.4), V0 = as scored, N5 = the null; intervals = the evaluator's 3 s time blocks, 2,000 draws.

    | model, fold | V5 - V0 off the path (200 views) | the same, raw | gap (112) | on the path (86) | dropped share of the picture's weight, off |
    |---|---|---|---|---|---|
    | stock 30,000 steps, leave4 | +0.016 [-0.053, +0.108] | +0.031 | -0.175 [-0.304, -0.060] | **-0.613 [-0.873, -0.380]** | 7.7 % |
    | stock 90,000 steps (s90), leave4 | +0.160 [+0.083, +0.292] | -0.269 [-0.537, +0.033] | -0.180 [-0.315, -0.085] | **-0.784 [-1.048, -0.533]** | 18.6 % |
    | stock 30,000 steps, leave2 | -0.338 [-0.669, -0.054] | +1.242 [+0.460, +2.075] | -0.333 [-0.735, -0.136] | **-0.839 [-1.151, -0.493]** | 73.7 % |

    s90 minus stock on leave4, off the path: as scored -0.117 [-0.281, +0.059], under the rule +0.027 [-0.123, +0.228]; on the path +0.741 and +0.569. On the path the rule lowers 83 of 86, 86 of 86 and 82 of 86 views. Leave4's off-path lists have 6 time blocks, under the evaluator's 8: underpowered by the program's own convention (the review's point; the builder's files dropped the flag).
  - **By the note's readings.**
    - **R1 ("the browser's cut changes the off-path score") does not hold.** The note's models are stock and s90 on leave4: stock +0.016 (interval includes 0), s90 +0.160 (interval excludes 0, size under 0.3). On the second fold, leave2, the size and interval clauses are met in the NEGATIVE direction (-0.338) and only with 3 s blocks (6 s blocks: [-0.752, +0.053]); raw has the opposite sign (+1.242).
    - **R2: "between", and it settles nothing.** Its premise, part B's sign in this scorer (under -0.4 dB), was not reproduced: this lane scores the whole picture at every off-path view and reads -0.117; part B's -0.587 is the frozen route's masked score on observed pixels at 15 degrees and more. X27 therefore says nothing about where part B's cost comes from.
    - **R3 ("the path is not touched") fails**: -0.61, -0.78, -0.84 dB, every interval below -0.3 under 1.5 s, 6 s and per-view resampling (review).
    - **The null was badly designed (mine).** N5 drops as many pieces as V5, matched by opacity, from every piece V5 keeps: it removes 33 % and 28 % of the off-path picture's weight on leave4 (V5: 7.7 % and 18.6 %) and 3.7 % on leave2 (V5: 73.7 %), and reads -0.9 to -4.8 dB. It is count-matched, not weight-matched, so R1's null clause tests a different thing per fold. A null for a "which pieces" claim must match the weight the pieces carry, not their number.
  - **Looked at** (before writing this): `sheets/sheet_stock_leave4_on_worst.jpg`: the loss on the path is a greyer, flatter band at the picture's edges, the centre is unchanged; `sheet_s90_leave4_off_topshare.jpg` and `sheet_s90_leave4_off_fixed.jpg`: off the path as scored and under the rule are both far from the photo, the rule clears part of a veil at the views where it drops 43 to 47 % of the weight and changes little elsewhere; `sheet_stock_leave2_off_fixed.jpg`: as scored the leave2 off-path views are an almost uniform pale wash (5 dB raw, 15 dB colour-fitted, the level of a flat colour), and the rule uncovers a distorted, hazy room that scores LOWER colour-fitted than the wash and higher raw. Numbers and pictures agree. A flat wash scoring above a recognisable room is the colour-fitted score behaving like the mean-colour floor; it is one more reason the leave2 line is not read as "the rule hurts".
  - **Review** (`review/REVIEW.md`, own numpy and gsplat code): verdict OK. All 12 recomputed drop counts equal the tool's; 24 own renders agree within 6.5e-5 dB; every mean and interval recomputed, 0 mismatches. Defects, both reporting: the underpowered flag was dropped, and R1 was printed as two lines without saying which the note selects (written out above).
  - **Predictions against outcome.** V5 - V0 off the path: stock +0.2 predicted, +0.016 measured; s90 +0.6, +0.160. On the path "within 0.05": wrong by 12 to 16 times. s90 minus stock under the rule: -0.2 predicted, +0.027. Null 0.0 predicted, -0.9 to -1.3 measured. I gave R1 a probability of 0.6.
  - **The browser side, measured apart** (lane `runs/investigate/21-viewer-params/`; branch `viewer-clip`: opt-in `?clipxy=` and `?maxr=`, defaults unchanged, served on port 5398; the owner's four views on `owner_room4_all3_stock90k`; browser against browser and against the scoring renderer, no photo; `offline.json`, `variants_<view>.png`, `maxr_<view>.png`).
    - The branch's default picture is the owner's viewer's picture (identical bytes). Two shots of one setting agree at 47 to 51 dB (the repeat noise).
    - Centre rule off, radius cut kept: 35 to 42 dB from the default: a small change. Centre rule 3 against 1,000: 46.5 to 50.2 dB, the repeat noise: a rule of 3 is "off".
    - Centre rule off AND radius cut off: 9.5 to 15.6 dB from the default; view C becomes a flat veil (looked at). So in the browser the **512-pixel radius cut** is what keeps the veil out; the scorer's centre rule (addendum 1: 26 to 27 dB from the browser) stood in for both limits.
    - With every limit lifted the browser is NOT the scorer either: 12.5 to 17.5 dB from the scoring renderer's picture at the owner's views, and at five held-out poses of the fold (a by-product of the known answer of X23's addendum 3, no photo) the all-lifted arm is 9.5 dB from the default at an ON-path pose and 18 to 25 dB at the others, while the centre-rule-off arm is 43 to 58 dB from the default. gsplat projects a piece far off the axis with its position clamped to 1.3 times the view (a smaller footprint); the library does not, and drops it at 1.4 instead. The two renderers treat such pieces differently by design, and no setting makes them equal.
    - **A smaller radius cut is not a clean-up** (`maxr_<view>.png`, looked at): at 256 pixels 1 to 15 % of the pixels change and the smear is the same; at 128 and 64 pixels the smooth smear breaks into blotches and black gaps (near-black share at 64 pixels: 9.5 / 7.7 / 6.9 / 3.3 % at B / D / C / A against 0.1 / 0.1 / 4.4 / 0.4 %). It trades the smear the owner named for the holes the owner named. Not offered.
  - **What this changes.**
    - Off the path, at the benchmark's views, applying the browser's rule moves the note's two models by +0.02 and +0.16 dB: the program's off-path tables are not materially a statement about pieces the browser drops. The large disagreement (more than 10 dB) is at views far beyond the benchmark's, where the owner flies, and on folds whose off-path picture is a wash (leave2).
    - On the path the scorer credits 0.6 to 0.8 dB, at the picture's edges, to pieces the browser's default does not draw. Whether the browser's picture is that much below the scores is what X23 measures against the photos; the five-pose by-product (centre rule off: 43 to 58 dB from the default) says the browser's own radius cut leaves those pieces little to add, so I now expect addendum 3's B5 to read "it does not" (seen before the record pages, after the bars were committed).
    - Nothing is adopted. No second column in the tables (R1 failed on the note's models). The fixed metric is untouched.
  - **Limits.** One room; one seed per model; a lane scorer on the whole picture; the scorer-side rule is the centre rule alone; the browser side is four views and five poses.

## X28. A tighter size limit in training: does a ceiling built from smaller pieces stop the smear at the owner's views? (step 0 measured, then this pre-data note, 14:10 EST, 15 November; no model of this experiment exists yet)
- **Asked.** Owner, about 11:55 after walking `owner_room4_all3_stock90k`: the ceiling "needs to be cleaner and not smeared"; "what bother me the most is the smeared streaks and the thin needle spikes and the holes". Since then loop ticks "see progress and continue it". Standing: lead with what changes the picture from footage on disk.
- **Step 0, descriptive, already seen (no held-out photo, no score; lane `runs/investigate/22-top-pieces/`, four small jobs, known answers pass: weights sum to the summed alpha to 1e-6, index sets partition, same call twice identical).** The owner's four saved views, three bundles (stock at 90,000 steps, stock at 30,000, the current recipe = the default), 1280 x 720.
  - **In the scoring renderer** (`top_pieces.json`, `top_<bundle>_<view>.png`): ten pieces carry 56 / 54 / 41 % of the picture at B / C / D in the 90,000-step bundle, and "all but the 100 heaviest pieces" is a clear room at C where the picture as drawn is a veil. At B the three heaviest are opaque blades 1.1 to 13 units long (the room is about 10 across).
  - **Two render-time rules against that veil.** "The eye is inside the piece" (Mahalanobis distance under k; `near_eye.json`): drops 0 to 21 pieces, hits 0 to 3 of the 100 heaviest: wrong idea, the heavy pieces are paper-thin discs and the eye is many thin-sigmas off their plane. "The piece's extent along the line of sight reaches the eye within k sigma" (`los_rule.json`, `los_<bundle>_<view>.png`): at k = 3 it drops 53 pieces carrying 48 % of the weight at C in the 90,000-step bundle and brings the picture from 13.5 to 21.9 dB of the 100-piece oracle; at eight training cameras it changes nothing for the current recipe and up to 2.7 % of the weight for stock.
  - **But the browser never draws those pieces** (same files, "browser proxy" = the library's centre rule): with that rule applied first, the line-of-sight rule drops 0 to 33 further pieces carrying 0 to 3 % of the weight, and the pictures agree at 37 dB to identical. The veil is the scoring renderer's (X27); it is not what the owner sees. No render-time rule is proposed.
  - **What carries the picture the owner sees** (`top_pieces_proxy.json`, `proxy_<bundle>_<view>.png`; the proxy matches the browser's screenshot at 26.1 to 27.4 dB): no small set (ten pieces 11 to 31 %, a hundred 30 to 61 %, a thousand 53 to 88 %; without its hundred heaviest the smear is still there, looked at). Pieces at ceiling height carry 73 to 77 % (B), 37 to 40 % (C), 55 to 60 % (D). **In the current recipe, pieces whose largest axis is 2 to 5 % of the scene scale carry 85 / 51 / 75 % of the picture at B / C / D, and the heaviest sit exactly at the recipe's size limit (4.85 to 4.97 %; the limit is 5 % = 0.32 units)**; in the stock bundles 19 to 58 % is carried by pieces over 5 %. View-dependent colour adds the coloured blotches (flat colour alone is 24 to 26 dB from the picture as drawn and looks calmer), but X8 measured flat colour at -7.8 dB on the path: not a lever.
- **Hypothesis.** The smear at the owner's ceiling views is the ceiling's own pieces: discs 0.3 units in sigma (about 2 units across) with their own shades and tilts, 100 pixels in sigma on the screen. If the trainer may not make a piece larger than 1 % of the scene scale (0.064 units), it must build ceiling and walls from pieces five times smaller, and a piece with a wrong tilt, depth or shade then spoils five times less of the picture.
- **Why it may fail.** The error may only change its grain (mottle or glitter where a smear was). New pieces are created only until step 15,000, and plain surfaces give small gradients: the ceiling may end thin or holed, on the path too. More pieces: a larger file and a lower frame rate.
- **Arms** (the current recipe exactly, `train_a2 --thin 1.0 --needle 1.0 --depth-inv`, 30,000 steps, seed 0; ONE thing changed, the size limit `BIG_SHARE` of `afterframe/recon/shape.py`, through a new option whose default leaves every existing run as it was; needle ratio 10 and the 1 % short-piece floor unchanged):
  - C5 = limit 5 % (the recipe as it is), retrained with the new code as the same-code control; C2 = limit 2 %; C1 = limit 1 %.
  - Fold leave4 at benchmark size, all three arms, scored through the frozen route of X24 part B (stored cur and stock seed-0 models beside them as the known answer: they must reproduce their stored scores).
  - The showcase: all 1,200 photos at full size with C1, built and exported exactly as `owner_room4_all3` was (`job_clear.sh`), as bundle `owner_room4_all3_cap1` BESIDE the others. Nothing replaced, nothing deleted.
- **Known answers (tool only).** With the option absent or at 0.05 the limit functions return what they returned (unit tests of `tests/test_recon_shape.py` pass unchanged, plus equality on random scales); the stored models reproduce their stored fold scores; in each trained arm the share of pieces over its own limit is counted (a count, not a pass mark: it says whether the limit was reached).
- **Readings, fixed now.**
  - **The look first (primary: no photo exists at the owner's views).** Browser screenshots of the owner's four views for the default bundle and `owner_room4_all3_cap1`, looked at by me and written down BEFORE any fold score of the new arms is opened: smear and blobs on the ceiling (B, C, D), needle spikes, holes, and whether anything real is lost at A.
  - **The census, as a number beside the look** (browser proxy, `top_pieces_proxy.py` on the new bundle): the share of the picture carried by pieces with an on-screen sigma of 64 pixels or more (default bundle: 16 / 27 / 47 % at B / C / D). "Smaller pieces carry the view": that share falls to half or less at two of the three views at least.
  - **The guard (fold leave4, frozen route, colour-fitted, one seed: a pilot, seed noise is 0.13 to 0.29 dB).** C1 and C2 against C5: off the path not lower by more than 0.3 dB; on the path not lower by more than 0.5 dB (the plan's band). A pilot never reads "better": three seeds per arm before that word.
  - **Offered to the owner as a bundle to walk** if the look is better at two or more of B, C, D, not worse at A, no blank or holed view at the filmed frames (X25's per-frame minimum against the photo on the new bundle), and the guard holds. The default changes only on the owner's word.
- **Predictions (mine).** Showcase pieces: 877,006 now, 1.3 to 2.0 million with C1. Fold, C1 minus C5: off the path within 0.3 dB either way; on the path -0.1 to -0.4 dB. On-screen share of 64 pixels or more at B / C / D: under half of the default's. The look: big blobs replaced by a finer mottle; probability that I call it better at two of three ceiling views: 0.5; probability of holes or thin patches on the path: 0.3.
- **Cost.** Three fold trainings at benchmark size (about 10 to 15 minutes each), one showcase training at full size with its export (about 40 minutes), one fold scoring job, one small census and one page of screenshots. All through the queue; the six full-room pages of X23 are moved behind these jobs (scheduling only, their lines unchanged).
- **Limits known now.** One room; one seed (pilot); four saved views; the benchmark's off-path views lie near the path, the owner's far from it; the look is mine before it is the owner's.
- **X28 record 1 (15:44 EST, 15 November): the counts, then THE LOOK, both written before any fold score of the new arms was opened: the tighter limit makes the owner's four views WORSE (holes open, mottle replaces smear, needle streaks at A). Not offered.**
  - **Counts first** (CPU, from the checkpoints; counts, not scores). The trainer did NOT add pieces: fold leave4 c5 / c2 / c1 = 796,711 / 808,508 / 814,613 pieces (the stored cur seed 0: 797,038); the showcase with the 1 % limit 902,943 against the default's 877,006. The limit was reached (pieces over their own limit: 0.03 / 0.11 / 0.21 %; largest axis at the 99th percentile 3.6 / 1.95 / 0.99 % of the scene scale). The summed one-sigma disc area of all pieces fell from 2,344 (c5) to 1,696 (c2) and 1,458 (c1), by 38 %: the big pieces shrank and nothing took their place. My prediction (1.3 to 2.0 million pieces) was wrong; the failure I had listed ("new pieces are created only until step 15,000, and plain surfaces give small gradients") is what happened.
  - **The look** (browser, the owner's viewer by page loads, 1280 x 720; `runs/investigate/23-size-cap/look_early/pair_<view>.png`: default bundle | `owner_room4_all3_cap1`; taken by me at 15:43 while the fold scoring job ran, no full-room page of X23 running; near-black share of the picture, default against new: A 0.9 / 2.2 %, B 0.0 / 11.6 %, C 4.5 / 6.0 %, D 0.1 / 3.8 %; 35 to 67 % of the pixels differ by more than 16 levels).
    - **B (the ceiling from the floor):** the smooth smear of large blobs is gone and in its place there is a lumpy, mottled surface torn by large black holes across the upper left and the middle. Worse: holes.
    - **D:** the pale smear over the upper half becomes blurry mottled patches with purple and green tints and one large black hole at the left. The wall map and the window are as before. Worse: a hole; the smear is not gone, it has a different grain.
    - **C (down from near the ceiling):** the room is much the same, a little darker and more brush-stroked on the cupboards; the ceiling gains coloured blotches and a starburst of thin streaks at the upper right. Not better.
    - **A:** the right wall and the ceiling above it, smooth in the default, are torn by dark needle streaks and patches, with translucent round blobs on the wall. Worse, and A is the view the note says must not get worse.
  - **By the note's rule** ("offered if the look is better at two or more of B, C, D, not worse at A, no holed view"): no. The bundle `owner_room4_all3_cap1` stays on disk beside the others and is NOT offered; the default is unchanged.
  - **What it says about the hypothesis.** "Smaller pieces smear less" was not tested cleanly: the limit shrank the pieces without multiplying them, so plain surfaces lost cover. Where the ceiling is still covered (B) it is lumpy rather than smooth, which is the second failure the note named (the error changes its grain). A limit that SPLITS an oversized piece instead of shrinking it would keep the cover; whether a ceiling of small pieces then reads as clean is not shown by anything here, and the mottle at B argues against it.
  - **Predictions against outcome.** Pieces 1.3 to 2.0 million: 0.90 million. "Big blobs replaced by a finer mottle": yes, plus holes. Probability I would call it better at two ceiling views 0.5: it is better at none. Probability of holes 0.3: holes at B, D and A.

### X28 record 2: the fold guard, the census and the review (16:14 EST, 15 November; read after the look of record 1 was written and committed, 41026a8). CLOSED: not offered, nothing adopted
- **Order kept.** Record 1 (counts and the look) was written before any fold score existed for me; `fold/RESULT.md` was opened at 16:13 after the workflow handed back. The builder disclosed one slip: it saw the control arm's (c5) trainer-printed held-out mean in a log tail; nothing of c2 or c1.
- **The guard** (fold leave4, frozen route in a new root `runs/rvv/cap1`, colour-fitted, arm minus C5 = the same code at the 5 % limit, seed 0, a pilot; `runs/investigate/23-size-cap/fold/RESULT.md`, `result.json`; the reviewer recomputed the means and paired differences from `scores.json` to under 0.005 dB):

| arm | off the path (200 views) | on the path (86 views) | gap (44 views) | off-path LPIPS |
|---|---|---|---|---|
| C2 (limit 2 %) | -0.901 dB [-1.517, -0.276] | -0.199 dB [-0.272, -0.130] | -0.194 [-0.296, -0.004] | +0.0150 (worse) |
| C1 (limit 1 %) | -1.629 dB [-2.584, -0.521] | -0.480 dB [-0.599, -0.370] | -0.712 [-1.053, +0.370] | +0.0340 (worse) |

  - Absolute off-path means: C5 20.01, C2 19.11, C1 18.38 dB. Worst single off-path view: C2 -2.79, C1 -5.29 dB.
  - **Guard: fails off the path for both limits** (line: not lower by more than 0.3 dB). On the path C2 holds (-0.20); C1 holds at the point value only (-0.48; the interval's lower end, -0.60, is past the 0.5 line).
  - Known answers on the same root passed first: stock, cur seed 0, the floor and the three nulls reproduce their stored scores with a largest difference of 0 dB (`known/stored_repro.json`).
  - How much weight this carries: one seed, and the off-path lists rest on 6 time blocks (the underpowered flag is set). Seed noise on this room is 0.13 to 0.29 dB; -0.9 and -1.6 dB are three to six times that, both intervals exclude zero, the loss grows with the tightness of the limit, LPIPS points the same way, and the look said the same before the number existed. A loss of this size needs no further seeds to stop an offer; it would need them to be quoted as a size.
- **The census reading** (`census/top_pieces_proxy.json`, browser proxy): the share of the picture carried by pieces with an on-screen sigma of 64 pixels or more was 16 / 27 / 47 % at B / C / D in the default bundle and is 0 / 0 / 0 % with the limit. The note's reading "smaller pieces carry the view" therefore holds, and it says nothing about a cleaner picture: the reviewer points out that under a 1 % limit (0.064 units) a piece is 64 pixels wide only within about 0.6 units of the eye, so this reading could hardly have failed. I fixed a reading that the treatment satisfies by construction: a design error of mine. Pieces by largest axis, default against limit 1 %: 2 to 5 % of the scene scale 29,578 against 9; 1 to 2 % 56,846 against 2,380; 0.5 to 1 % 248,193 against 374,489.
- **The filmed frames of the showcase** (X25's per-frame census, `census/blank_part1.json`): no frame under 18 dB in either bundle (the note's rule passes); with the limit the minimum is 23.6 dB against 25.2 and 57 of 1,200 filmed frames are under 25 dB against 0. The limit costs on the filmed frames too.
- **Review** (`review/REVIEW.md`, first line OK; own scripts, no GPU): the code change is the option alone (exact equality of the four functions at the default on 100,000 random scales; 0 mismatches in 600,000 flags at 1 % and 2 %); configs differ only in the limit, the commit and the output path; its own counts of pieces over each arm's limit equal the builder's; the showcase job is the default's job plus the option. Things to know, none changing the verdict: (1) the showcase has no same-code control (the default bundle was trained at 96ddc35, the new one at a27162f, about 520 lines of the trainer apart; the fold's control c5 is same-code), and the two bundles are not provably from the same exporter revision; (2) the census field "over the recipe limit" still uses 5 % for the new bundle; (3) at a 1 % limit the needle ratio's floor equals the limit, so the needle term is moot for C1.
- **By the note's rule: NOT offered.** The look was worse at A, B and D and not better at C (record 1), and the guard fails off the path. `owner_room4_all3_cap1` stays on disk beside the others; the default is unchanged. The option `--needle-big` stays on branch `rvv-size-cap` (a27162f), not merged: nothing uses it.
- **Predictions against outcome.** Fold C1 minus C5 off the path "within 0.3 dB either way": -1.63 (wrong by a factor of five). On the path -0.1 to -0.4: -0.48 (just outside). Share of 64 pixels or more "under half": 0, by construction.
- **What it says** (the first sentence is measured, the second is my reading). Shrinking the big pieces by a loss term removes cover on plain surfaces (summed disc area -38 %, holes at three of four owner views) and costs 0.9 to 1.6 dB at held-out views off the path. Reading: on a plain surface a large piece is the model's only smoothness assumption (it carries a filmed colour sideways into places no camera pinned), so a limit on size takes away exactly what an off-path view of a plain surface lives on. A limit that SPLITS instead of shrinking would keep the cover but not that assumption; it is not queued. The ceiling's geometry is addressed directly by X29 below.

## X29. The ceiling as a plane chosen by the photos: slide the model's ceiling slab onto one plane along each piece's own line of sight, sweep the plane's height against the training photos, then look (step 0 measured and a CORRECTION of X26's censuses, then this pre-data note, 15:49 EST, 15 November; no flattened model exists yet)
- **Asked.** As X28: the owner wants the ceiling "cleaner and not smeared" and is most bothered by "the smeared streaks and the thin needle spikes and the holes"; loop ticks since. X28's tighter size limit made the four views worse (record 1).
- **Correction of X26's two flat-surface censuses (mine).** They did not look at the ceiling. Census 1 took "the top 15 % of well-supported heights" and census 2 the best plane among sparse points above the cameras: both found a plane 0.26 to 0.37 units above the mean camera height and called the floor-to-"ceiling" distance 1.08 units. The pieces that carry the owner's ceiling views sit 1.1 to 1.3 units above the mean camera (X28 step 0), the floor is 1.19 below it: the room is about 2.3 units tall and the censuses measured a mid-height structure. The card's sentence "neither the model's pieces nor the sparse points hold a flat ceiling" was a statement about the wrong plane and is withdrawn; the rule's verdict on THAT plane stands as recorded.
- **Step 0, descriptive, already seen (CPU, no photo, no score; `runs/investigate/24-ceiling/where_is_ceiling.py`, `.json`).** Heights along the bundle's up, from the mean camera height.
  - Sparse points: 1,267 of 82,261 lie above +0.8 and 721 above +1.0; no sharp layer (a plane fitted around the small bump at +1.0 holds 460 points, 28 % of those within 0.3 of it). The camera solve says little about the ceiling: it is plain.
  - The default bundle's pieces (weight = opacity x area): a clear step at +1.05 to +1.20, then matter going on to +1.8. Of everything above +0.8, **20 % lies within 0.05 of the fitted plane (+1.12), 50 % lies more than 0.10 ABOVE it and 18 % more than 0.10 below**. The 90,000-step stock bundle has no layer at all (35 % above, 43 % below a plane fitted at +1.31).
  - So the model's ceiling is a slab several tenths of a unit thick, half of it beyond where a ceiling can be. Cameras saw it only from below, along rays on which a plain surface fixes nothing; from a new place the slab reads as smear and hanging sails (X28 step 0: the heavy ceiling pieces are tilted 20 to 70 degrees).
- **Hypothesis.** If every piece of the slab is slid along the line of sight of the cameras that filmed it onto ONE plane, and laid flat in it with the outline it had from those cameras, the filmed views stay what they were to first order and the ceiling becomes a surface: from the owner's views it should read as a plain ceiling, not as smear.
- **The assumption, said plainly.** "The ceiling is flat" is an ASSUMPTION about this room, not a finding of the camera solve. Its test is the photos: the plane's height is chosen by the training photos (sweep below), and the flattened model must not cost on held-out photos (fold). A bundle built this way is labelled as carrying the assumption.
- **FLATTEN(h), fixed now.** Plane P: normal = the bundle's up, height h above the mean camera. A piece is moved if (a) its centre is above P minus 0.05, (b) its largest axis is at least 0.5 % of the scene scale (small detail such as lamp mounts stays), (c) if its centre is below P it must lie within 60 degrees of flat (upper walls stay), and (d) at least one training camera drew it. A moved piece is slid along the ray from its mean filming camera (the weight-averaged centre of the training cameras that drew it) through its centre to P, scaled by the distance ratio, and replaced by the flat disc on P that has the same outline from that camera (its covariance projected onto P along that ray), with a thickness of 0.1 % of the scene scale. Everything else is untouched, bit for bit. Opacity and colour are kept.
- **The sweep (real pixels choose the plane).** h = +0.95 to +1.30 in steps of 0.05 (eight values) and the unflattened model, at 60 training cameras (every twentieth), against the TRAINING photos (the method may see them): PSNR over the whole picture and over the upper region (rays pointing more than 0.2 up). h* = the height with the best upper-region PSNR. **"The photos pin the height"**: h* beats h* - 0.10 and h* + 0.10 by 0.2 dB or more each. **"Not pinned"**: otherwise; then h = +1.10 (the lower edge of the default's slab) is used and said to be a choice.
- **Known answers (tool only).** K1: for synthetic pieces above P, after FLATTEN the centre is on P, the thin axis is the normal, and the projected 2D covariance at the mean filming camera equals the original's to 1e-6 relative. K2: every piece failing (a) to (d) is bit-identical. K3: FLATTEN at h = +10 changes nothing. K4: the mean filming camera of a piece drawn by exactly one camera is that camera.
- **Readings, fixed now.**
  - **On the path, showcase (the method's own cost):** at the 60 training cameras, flattened at the chosen height against unflattened, whole picture: recorded; a loss above 1.0 dB stops the experiment before any look (the flattening is then not "the same from the filmed views").
  - **The look, first.** Browser screenshots of the owner's four views, default bundle against `owner_room4_all3_flat` (and the 90,000-step bundle against its flattened copy), written down by me before any fold score: the ceiling at B, C, D (smear, sails, streaks, holes) and view A.
  - **The guard (fold leave4, frozen route, colour-fitted; the fold's own cur seed-0 model, flattened with a plane swept on the fold's own training photos).** Against the unflattened model: on the path not lower by more than 0.5 dB, off the path not lower by more than 0.3 dB. A single model is a pilot and never reads "better".
  - **Offered to the owner as a bundle to walk** if the look is better at two or more of B, C, D, not worse at A, no new holes, and the guard holds; labelled "ceiling assumed flat". The default changes only on the owner's word.
- **Predictions (mine).** The sweep: "not pinned" (probability 0.6): the ceiling is plain, the photos will not care by 0.2 dB. On-path cost on the showcase at 60 training cameras: -0.1 to -0.5 dB whole picture. Pieces moved: 20,000 to 80,000 of 877,006. The look: the ceiling band at C and D becomes thin and even (probability 0.6); at B the surface is flat with blotchy shades left (the colours are untouched); A unchanged. Fold: on the path -0.1 to -0.4 dB, off the path within 0.2 dB either way.
- **Cost.** No training. One evidence pass over the 1,200 training views per model (mean filming camera), one sweep render job, two bundle exports, one page of screenshots, later one fold scoring job. Short jobs go at high priority (under 900 s each); the fold scoring queues at normal priority behind X23's pages.
- **Limits known now.** One room; one plane (no walls, no floor, no sloped ceiling); colours and shades are not changed, so blotches may remain; a wrong height shifts ceiling features against each other on the path; the look is mine before it is the owner's.

### X29 record 1: STOPPED by its own rule before any bundle: sliding the slab onto a plane costs 9 dB on the filmed views (16:41 EST, 15 November; no look, no fold score: by the note the experiment ends at the on-path reading)
- **The sweep** (`runs/investigate/24-ceiling/sweep/sweep_<model>.json`; 60 training photos = every twentieth, full size 1914 x 1074; PSNR against the photo, mean over cameras; "upper" = pixels whose ray rises more than 0.2 along up, 13 % of the pixels, present in 51 of the 60 photos):

| plane height | default: whole / upper | pieces moved (default) | stock 90,000: whole / upper |
|---|---|---|---|
| not flattened | 32.71 / 34.71 | 0 | 34.73 / 37.09 |
| +0.95 | 21.84 / 17.29 | | 22.98 / 18.04 |
| +1.00 | 22.80 / 18.00 | | 23.45 / 18.76 |
| +1.05 | 23.23 / 18.40 | | 24.95 / 19.57 |
| +1.10 | 23.80 / 18.87 | 11,167 | 25.32 / 20.48 |
| +1.15 | 24.96 / 19.23 | 8,751 | 25.98 / 21.06 |
| +1.20 | 25.53 / 20.01 | 6,413 | 26.79 / 21.98 |
| +1.25 | 26.10 / 20.63 | 4,642 | 27.26 / 23.33 |
| +1.30 | 26.68 / 21.77 | 3,401 | 27.69 / 23.54 |

  - By the note's rule: the best height is the top edge of the range for both models, so "not pinned" and +1.10 is used; the cost there is **-8.91 dB whole picture and -15.84 dB in the upper region (default), -9.41 and -16.61 (90,000 steps)**. The stop line was 1.0 dB: **STOP, both models, no export, no screenshot, no fold job.** The score rises with the height only because fewer pieces are moved: the sweep says nothing about where the ceiling is.
  - Predictions against outcome: on-path cost -0.1 to -0.5 dB: -8.9 (wrong by a factor of 20 to 90). Pieces moved 20,000 to 80,000: 11,167. "Not pinned" (0.6): yes, for a reason I did not foresee.
- **Why, measured.** (1) The builder's own check (`known/diag_single_camera.json`): with ONE camera taken as the only filming camera, so that every moved piece keeps its outline in that camera exactly (known answer K1), the flattened picture is still only 20.7 to 28.4 dB from the unflattened one at six cameras. The outlines are the same and the picture is not: the pieces are semi-transparent and their order along the ray changes when they are put on one plane. (2) From the evidence files (mine, CPU): the ceiling pieces are filmed from a median distance of 3.5 units (10 to 90 %: 2.4 to 5.6) and 1.07 to 1.33 above the camera, so at about 19 degrees of elevation: a grazing view, where 0.1 units of height is 0.3 units along the ceiling, and each piece is filmed from cameras metres apart. (3) Where the filmed views' upper weight sits (share of the training-view weight of everything above +0.8): default +1.05 to +1.15 33 %, +1.15 to +1.25 20 %, +1.25 to +1.35 15 %, above +1.5 2 %; 90,000 steps: 14 %, 12 %, 10 %, and 11 % above +1.5. No far "sky" layer; a slab 0.3 units thick.
- **What it says.** The model's ceiling is a blend of semi-transparent, camera-facing sheets that reproduces the filmed views as a whole; it is not a set of surface elements at slightly wrong depths. No rearrangement of those pieces keeps the filmed views. "The filmed views stay what they were to first order" (the hypothesis) is false. A flat ceiling has to be FITTED AGAIN from the photos, or forced during training.
- **Two errors of mine in X29's note.** (a) Known answer K3 ("FLATTEN at +10 changes nothing") was false for real models (two pieces of the default lie above +10, the highest at +35.5); the builder replaced it by "a height above every piece" and kept the first run's failure on file. (b) I named +1.12 "the ceiling" in step 0 from the densest upper layer of the default model: the same inference I had just corrected in X26. The camera solve's features stop at about +1.35; I do not know the ceiling's height from anything measured so far. X30 measures it from the photos.
- **Still running:** the independent review of the tool and the sweep (`24-ceiling/review/REVIEW.md`), so that this negative result does not rest on the builder alone. An addendum follows only if the review finds a defect that touches the table.

## X30. The ceiling from the photos' own pixels on a plane the photos choose (pre-data note, 16:41 EST, 15 November; nothing below exists yet; staged: phase 1 is a measurement with a gate, phase 2 the build)
- **Asked.** The owner, 15 November about 11:55: the ceiling "cleaner and not smeared"; most bothered by "the smeared streaks and the thin needle spikes and the holes". At 15:55, verbatim: "i mean why cant we just extroplated the 3d object from one side i feel like there is enough info for to fill the blanks".
- **Where it stands.** X28 (smaller pieces) and X29 (move the pieces onto a plane) both failed, and X29 showed why any re-arrangement of the model's ceiling pieces fails. What is left is to stop using those pieces: decide from the photos which pixels are ceiling and where the ceiling is, and build it again from the photos' own pixels. This is "extrapolate from one side" for the one object where a shape rule is nearly the truth: a ceiling is only ever seen from below, and a flat one is fixed by one height and one tilt.
- **Hypothesis.** This room's ceiling is a plane within a few hundredths of a unit. If (1) a segmentation network marks the ceiling pixels of each training photo, (2) the plane is fitted from the photos (never from the model), (3) the model's pieces that draw those pixels are removed and (4) a sheet of small flat pieces on that plane, each coloured by the median of the photo pixels that see it, is put in their place, then the filmed views lose little (they are re-drawn from real pixels through exact geometry) and the ceiling reads as a clean surface from anywhere in the room.
- **What is assumed and what is placed.** Assumed: "the ceiling is one plane" (tested in phase 1 by two estimates from the photos; the experiment stops if they do not pin it). Placed from footage: every colour on the sheet is a median of real photo pixels. Nothing is generated. A bundle built this way is labelled "ceiling: photo pixels on an assumed plane". Plane cells no photo saw stay as the model has them.
- **The segmenter (a learned prior, used only to say WHICH pixels are ceiling).** `openmmlab/upernet-convnext-base` at revision 13a9c410ff779f25236a8d24802d2742e4694e9c: model card front matter `license: mit` (read on the hub's raw README at 16:39 today), not gated, `model.safetensors` 489 MB (the safetensors file is used, never the pickle). Run through `transformers` in its own environment `third_party/envs/seg`, weights cached under `third_party/cache/hf`, recorded in `docs/PINS_SEG.md`. It is trained on ADE20K (150 labels, one of them "ceiling"). It sees training photos only; in the fold, the fold's training photos only.
- **Phase 1: masks, and where the photos put the ceiling (a gate; no model is changed).**
  - Masks: the label map of each of the 1,200 training photos of the showcase. Tool checks that only a tool error can fail: the label named "ceiling" exists in the model's own label table; a photo run alone gives the same mask as in a batch; the mirrored photo gives the mirrored ceiling mask (overlap 0.9 or more). Method quality is LOOKED at by me on twelve photos with the mask drawn over them (every hundredth photo) before phase 2: not a pass mark of the tool.
  - Plane estimate A (features): the camera solve's sparse points whose observations fall on ceiling-labelled pixels in at least 70 % of the training photos that observe them (three observations or more); a plane with a free normal fitted to them (RANSAC at 0.03 units, then least squares): number of points on it, height above the mean camera at the centre of the camera path, tilt against the bundle's up, half-thickness (68 %).
  - Plane estimate B (outlines): for horizontal planes at +0.90 to +1.60 in steps of 0.01, the ceiling mask of photo i carried through the plane into photo j (60 photos i = every twentieth, partners j at 15 and 45 list positions later, pairs with fewer than 2,000 carried pixels dropped) and compared with j's own ceiling mask (overlap over union); the mean over pairs as a curve over height; beside it the colour agreement on pixels that are ceiling in both (median absolute luminance difference after one gain per pair).
  - Descriptive, beside them: for each showcase model, the share of every piece's training-view weight that falls on ceiling-labelled pixels, and from it the height histogram of "what the photos call ceiling" in the model.
  - **The gate, fixed now.** A qualifies if it has 200 points or more on its plane with a half-thickness of 0.03 or less. B qualifies if its curve's peak exceeds the curve 0.10 below and 0.10 above it by 0.02 or more each. Both qualify and agree within 0.05 at the centre of the camera path: the plane is A's (its tilt included). Only B qualifies: the horizontal plane at B's peak. Only A qualifies: A's plane. Both qualify and disagree by more than 0.05, or neither qualifies: **STOP, "the photos do not pin the ceiling"**, recorded with both curves; no phase 2.
- **Phase 2: the build (only after the gate and my look at the masks).**
  - Texture: square cells of 0.03 units on the plane. Every ceiling-labelled pixel of every training photo (a 2 x 2 grid of pixel centres; rays rising at least 8 degrees, hitting the plane within 12 units) votes its colour into its cell; one vote per photo per cell (that photo's mean there), weight = the ray's rise times min(1, pixels / 4); a cell keeps its 24 heaviest votes; its colour is their weighted median per channel; its spread is the weighted median absolute deviation of their luminance. One round of per-photo, per-channel gains (median ratio of cell colour to vote over that photo's votes, limited to 0.7 to 1.4), then the medians again. A cell is VALID with five votes or more and a spread within the limit S.
  - Removal: a pixel is REPLACEABLE if it is ceiling-labelled and its cell is valid. One pass over the training views gives each piece the share of its weight on replaceable pixels. A piece is removed if that share is tau or more, or if its centre lies at or above the plane (less 0.01) over a valid cell. Every other piece is kept bit for bit.
  - Sheet: one flat piece per valid cell at the cell's centre, thin axis = the plane's normal, in-plane sigma 0.7 cells (0.021), thickness sigma 0.002, opacity 0.9, colour without view dependence (computed cover of such a grid: 97.5 to 98.7 %).
  - The two settings (tau in 0.5, 0.7, 0.9; S in 0.05, 0.10, none) are chosen on 60 TRAINING photos (every twentieth) by the best whole-picture PSNR after a per-photo colour fit; ties go to the higher tau and the tighter S. Recorded beside it: raw PSNR, the ceiling-labelled region, and a 15-pixel band around the mask's edge.
  - Bundles BESIDE the others: `owner_room4_all3_ceil` and `owner_room4_all3_stock90k_ceil`, exported by the main tree's exporter as X26's showcase script did. Nothing is replaced; the default is unchanged.
- **Known answers of the phase 2 tools (tool only).** A synthetic textured plane at a known height seen by synthetic cameras: estimate B peaks at that height (0.01); estimate A recovers a planted tilted plane among outliers (0.2 degrees, 0.005 units); the texture built from the synthetic photos returns the planted texture (35 dB or more); the sheet built from one colour draws that colour (1 / 255) with a cover of 0.97 or more at 100 pixels of five cameras, one of them at 20 degrees of elevation; pieces not removed are bit-identical and removed plus kept is all.
- **Readings, fixed now.**
  - **On the path, showcase:** at the 60 training photos, composite against the unmodified model, whole picture after the per-photo colour fit: recorded with the raw value and the ceiling region. **More than 1.0 dB lower (colour-fitted, whole picture) at the chosen settings: STOP for that model before any export.** (A median texture cannot follow each photo's exposure; the colour fit takes a global shift out, as the benchmark's scorer does.)
  - **The look, first:** browser screenshots of the owner's four views, each bundle beside its `_ceil` copy, written down by me before any fold score: the ceiling at B, C, D (smear, sails, streaks, holes, the edge where it meets the walls, the lamps) and view A.
  - **The guard (fold leave4, frozen route, colour-fitted, the fold's stored cur seed-0 model):** the whole pipeline on the fold's TRAINING photos only (masks, plane, texture, settings), against the stored model: on the path not lower by more than 0.5 dB, off the path not lower by more than 0.3 dB. One model is a pilot; a gain is recorded and never read as "better" from one seed.
  - **Offered to the owner as a bundle to walk** if the look is better at two or more of B, C, D, not worse at A, no new holes, and the guard holds; labelled as above. The default changes only on the owner's word.
- **Predictions (mine).** Masks: clean on the open ceiling, ragged within a few pixels of the wall edge and around lamps. A: 100 to 400 points, half-thickness 0.02 to 0.04 (qualifies with probability 0.4). B: a peak that qualifies with probability 0.7. Height: +1.20 to +1.32 (where the solve's features stop), not +1.12. On the path, showcase, colour-fitted: whole picture -0.2 to -0.8 dB, ceiling region -2 to -5 dB. Pieces removed 10,000 to 25,000 (default); sheet 60,000 to 150,000 pieces. The look: the ceiling at B, C, D reads as one plain surface with the lamps left in place (0.6); a visible seam where it meets the walls (0.7); A unchanged. Fold: off the path +0.0 to +0.5 dB, on the path -0.1 to -0.5 dB.
- **Cost.** No training. One environment (PyPI packages into `third_party/envs/seg`, the torch wheel from the project's cache), one 489 MB download, about 3 minutes of GPU for the masks, then short jobs (weight passes, the sweeps, exports, one page of screenshots) and one fold scoring job. Short jobs at high priority between X23's pages.
- **Limits known now.** One room. One plane: no beams, slopes or second rooms (cells where photos disagree are left to the model). The sheet has no view dependence and one exposure. The segmenter's errors at the wall edge become the seam. Walls and floor are not touched here; if this works they are the next use of the same tools, with furniture in front of them.

**X30 addendum 1 (16:46 EST, 15 November; written while phase 1 is at its first step: no mask, no plane estimate and no phase 2 output exists; three rules of the note are changed before any data they concern).**
- **(1) The two settings are chosen differently.** The note said "by the best whole-picture PSNR on the training photos". That rule rewards KEEPING the model's ceiling pieces (they reproduce the filmed views), which is what the experiment removes, and a score on the filmed path cannot see smear off it. New rule: tau in 0.3, 0.5, 0.7, 0.9 and S in 0.05, 0.10, none; among the settings whose whole-picture PSNR at the 60 training photos (fitted as in (2)) is within 0.2 dB of the best setting's, take the LOWEST tau (most removal), then the loosest S (most of the ceiling textured). The whole table is recorded.
- **(2) The colour fit of the showcase's on-path readings is done separately inside and outside the ceiling-labelled region of each photo** (two fits per photo and channel, each a gain and an offset). Reason: the sheet has one exposure for the whole clip, the model's other pieces follow each photo's exposure through their view-dependent colour; one fit over the whole picture would charge that difference to the sheet's geometry. The raw value and the one-fit value are recorded beside it. The stop line (1.0 dB lower than the unmodified model, whole picture) applies to the two-region value. Blur, holes, a misplaced edge or a wrong plane are not removed by such a fit.
- **(3) What a failed guard means, fixed now.** The guard's lines on the frozen route stay (off the path not lower by more than 0.3 dB, on the path not by more than 0.5 dB). If the off-path line holds and only the on-path line fails, AND the two-region reading of (2) on the fold's own training photos is within 0.5 dB of the stored model's, the failure is read as exposure: the bundle may then be shown to the owner with both numbers stated, and is not called better. Any other guard failure: not offered.
- **(4) Information only, no decision:** the mean spread of the texture's votes at plane heights 0.03 below to 0.03 above the gate's plane in steps of 0.01 (a wrong height doubles lamps and edges and raises the spread). The plane stays the gate's.
- **A risk named now:** at about 19 degrees of elevation a height error of 0.01 units displaces a ceiling feature by about 0.03 units between cameras far apart; a bent camera path (drift of the solve) would look like a ceiling that is not flat. If estimate A has the points for it, I will look at its residuals over the room before phase 2.

### X30 record 1: phase 1's gate says STOP by its letter; the diagnosis shows the gate's instruments used a wrong axis (mine); a corrected instrument with its own line, fixed here before it runs (16:59 EST, 15 November; phase 2 has not started; no model changed)
- **The masks, looked at first** (`runs/investigate/26-ceiling-pixels/look/masks_sheet.jpg`, twelve photos; 1,200 masks in 31 s; ceiling share per photo median 9.9 %, max 33.7 %, none in 282 photos). The place is an open living room and kitchen with a white ceiling, a ceiling fan, three pendant lamps, recessed lights, vents and a staircase. The ceiling masks are clean on the open ceiling, leave out the fan and the pendants, and follow the wall line within a few pixels; small ragged spots at lamp cords and at one window top. Good enough to use. (The tool resizes each photo to 512 x 512 before the network: an aspect squeeze, a known limit of this first pass.)
- **The gate, by the note's letter.** Estimate A (sparse points seen on ceiling pixels, free normal): 521 candidates, 182 on the plane within 0.03 (line: 200), half-thickness 0.018, tilt 2.34 degrees against the bundle's up, +1.087 above the cameras at the centre of the path: **does not qualify (182 against 200)**. Estimate B (overlap of ceiling outlines through horizontal planes): the curve runs from 0.839 at +0.90 through a peak of 0.868 at +1.26 to 0.838 at +1.60 and exceeds its values 0.10 away by 0.004 and 0.006 (line: 0.02): **does not qualify**. Neither qualifies: **STOP, "the photos do not pin the ceiling"**. That is the outcome of the gate as I wrote it.
- **Why I do not take that sentence as a finding about the room: both instruments were built on the bundle's "up", and that axis is not the room's vertical** (`lead/diag_gate.py`, `lead/diag_axis.py`, CPU, training photos' masks and the camera solve only; written after the gate was read, so everything in this bullet is post hoc).
  - The floor, from the 2,661 sparse points seen on floor-labelled pixels: a plane with 696 points within 0.03, half-thickness 0.017, no bend over 12 x 9 units (quadratic terms under 0.0002 per unit squared; rms 0.0155 before and 0.0154 after removing them: the camera solve is not bent). **Its normal is 1.59 degrees from the bundle's up.** Over the 9.3 units of the camera path that is 0.26 units of height.
  - Heights measured along the floor's normal: the cameras are 1.82 above the floor (1.66 to 2.01). The ceiling-labelled points have a sharp peak: 177 of 522 within 0.03 and 247 within 0.05 of **2.892 above the floor** (rms 0.021), with a slope against position of 0.19 degrees: a plane parallel to the floor, over 12 x 6.7 units. Every sparse point, labels ignored, shows the same peak (130 and 139 points in the two bins at 2.88 and 2.90). Estimate A's free plane is this plane: it is 0.56 degrees from the floor's normal.
  - Estimate B could not have peaked: it swept planes 1.59 degrees off the ceiling, and its partner photos were 0.24 units (15 positions) and 0.71 units (45 positions) from their reference, against 3.5 units to the ceiling they see at 19 degrees: a height change of 0.10 moves an outline by about 5 to 14 mask pixels. Both are design errors of mine, visible from the cameras alone.
- **Corrections that follow (third of this kind today; the gotcha is in the card).**
  - X26's census "floor" (1.19 below the cameras) was not the floor: the floor is 1.82 below. The room is 2.89 units high (floor to ceiling), not "about 2.3" (X29's note) and not 1.08 (X26).
  - X29 step 0's "slab" was measured along the tilted axis. Along the floor's normal, the default model's ceiling as the filmed views draw it is a layer centred at 2.95 above the floor (0.06 above the sparse points' ceiling) with 38 % of the training-view weight above 2.4 within 0.05 of it, 54 % within 0.10 and 8 % more than 0.10 above (upper walls, fan and lamps are in that total). The 90,000-step stock model has NO such layer: its training-view weight is flat from 2.5 to 3.2 above the floor, 7 % beyond 3.3; by opacity times area 25 % of its upper matter lies beyond 3.3.
  - **X29's stop stands as an outcome of the rule, but its reading is narrowed.** The planes it flattened onto were 1.59 degrees off the ceiling (up to 0.13 units wrong at the ends of the room), so its 8.9 dB is not the cost of putting the pieces on the ceiling. The one-camera check (the picture changes although every outline is kept) stands. "No re-arrangement of those pieces keeps the filmed views" is withdrawn as a general statement.
- **A corrected instrument, B2, and its line, fixed now before it is run.** Statement to test: the ceiling is the plane parallel to the floor at 2.892 above it. B2 = B's overlap of ceiling outlines, with planes parallel to the FLOOR at 2.70 to 3.10 above it in steps of 0.01, and partners chosen for a wide baseline: reference photos = every twentieth training photo with 5 % ceiling or more; candidates = every tenth training photo with 5 % ceiling or more whose camera is 1.5 to 4 units from the reference; the three candidates with the most carried samples landing inside them (mean of the counts at 2.70, 2.90 and 3.10, labels not used) are the partners; pairs under 2,000 samples dropped. **B2 confirms if its peak exceeds the curve 0.10 below and 0.10 above it by 0.02 or more each AND lies within 0.03 of 2.892.** Confirmed: phase 2 runs with the plane parallel to the floor at 2.892 above it, and the record says the gate was overridden on post hoc evidence plus this one test fixed in advance. Not confirmed: the STOP stands and X30 ends here.
- **My prediction for B2:** peak at 2.88 to 2.91; contrast 0.03 to 0.10; confirms with probability 0.75.

### X30 record 2: the corrected instrument B2 does NOT meet its line; X30 ends at its gate, as written (17:02 EST, 15 November)
- **B2** (`runs/investigate/26-ceiling-pixels/lead/plane_b2.py`, `.json`; CPU; 35 reference photos, 58 pairs, baselines 1.50 to 3.59 units, median 1.78; planes parallel to the floor): the mean overlap rises from 0.891 at 2.70 above the floor to a peak of **0.9225 at 2.866** and falls to 0.881 at 3.10: one smooth peak, 0.026 from 2.892 (inside the 0.03 line). It exceeds the curve 0.10 below and above by **0.012 and 0.015; the line was 0.02: NOT confirmed.** Per pair: the median peak is 2.88; 30 of 58 pairs peak within 0.03 of 2.892. The median-over-pairs curve peaks at 2.90.
- **By the rule I fixed before running it: the STOP stands and X30 ends here.** No phase 2 is run under X30. My prediction (contrast 0.03 to 0.10, confirms with probability 0.75) was wrong on the contrast; my rule took the three partners with the most carried samples, which are the nearest ones allowed (median baseline 1.78 where up to 4 was open), and the 0.02 line had no basis in a measured scale of this overlap.
- **What is known about the plane, stated without a pass mark.** Four location estimates agree within 0.03: ceiling-labelled sparse points 2.892 (177 points within 0.03, rms 0.021, slope 0.19 degrees against the floor); the unlabelled spike of all sparse points at 2.88 to 2.90; B2's mean curve 2.866; B2's per-pair median 2.88. Two formal gates failed: a count line (182 against 200) and a contrast line (0.012 against 0.02), each set by me without a scale. Nothing measured contradicts a flat ceiling parallel to the floor at 2.88 to 2.89 above it.

## X31. The ceiling from the photos' own pixels, on the plane the labelled points give (pre-data note, 17:02 EST, 15 November; EXPLORATORY ON THE PLANE: the plane is taken from evidence seen after X30's gate failed, said here; every reading that judges the result is fixed below before any texture exists)
- **Why this is not X30 continued.** X30's gate was there to stop a build on a plane the photos do not fix. It failed on two lines I had set by guess, while every estimate of where the plane is agrees within 0.03. I do not rewrite those lines. X31 is a new experiment that says openly its plane was chosen after the fact, and judges itself only by readings that do not depend on how the plane was chosen: the texture's own sharpness against height, the cost on the filmed path, the look, and the fold guard on the frozen benchmark. A wrong plane shows in all four (doubled lamps and vents, a misplaced wall edge, a loss on held-out views). What a wrong plane can cost here is compute, not a false claim.
- **The plane, by a procedure P fixed now and used identically on the showcase and, with its own photos only, on the fold.** (1) Floor: sparse points with three or more observations in training photos of which 70 % or more project onto floor-labelled pixels; RANSAC at 0.03, then least squares; its normal, signed towards the cameras, is the room's vertical. (2) Ceiling: the same rule with ceiling-labelled pixels; heights above the floor along its normal; histogram in bins of 0.02; the plane's height = the mean height of the candidates within 0.04 of the centre of the fullest bin. (3) The plane is parallel to the floor at that height. P needs 100 points or more within 0.04 of the height; with fewer it gives no plane and the build for that scene stops. For the showcase P gives 2.8923 above the floor (already seen).
- **The vertical.** Everything X30's phase 2 called "up" (rays rising at least 8 degrees, "at or above the plane", the sheet's thin axis) uses the floor's normal, not the bundle's up (1.59 degrees off it on this scene).
- **The build: X30's phase 2 and addendum 1, unchanged** (cells of 0.03; one vote per photo per cell, the 24 heaviest, weighted median, one round of gains; valid cells; removal by replaceable share tau or by lying at or above the plane less 0.01 over a valid cell; the sheet of flat pieces; settings = the lowest tau, then the loosest S, within 0.2 dB of the best on 60 training photos with the two-region colour fit; the same known answers; bundles `owner_room4_all3_ceil` and `owner_room4_all3_stock90k_ceil` beside the others).
- **Readings, fixed now.**
  - **The texture tests the plane (new, before any composite).** The mean spread of the votes over cells with ten votes or more, at heights 0.10 below to 0.10 above P's plane in steps of 0.02, every training photo voting (so the baselines are the whole walk). "The photos agree on this plane": the minimum lies within 0.03 of P's plane. **The minimum lies more than 0.03 away: STOP before any composite.** If the curve is flat (its range under 2 % of its mean) the reading is "the texture does not test the height", said so, and the build goes on.
  - **On the path, showcase:** as X30 with addendum 1 (two-region fit, whole picture, 60 training photos): more than 1.0 dB below the unmodified model at the chosen settings: STOP for that model before any export.
  - **The look, first:** the owner's four views, each bundle beside its `_ceil` copy, plus the top-down picture of the texture, written down by me before any fold score.
  - **The guard and what a failed guard means:** as X30 with addendum 1 (fold leave4, frozen route, the fold's training photos only, P applied to them; off the path not lower by more than 0.3 dB, on the path not by more than 0.5 dB; an on-path failure alone with the two-region reading within 0.5 dB is read as exposure and the bundle may be shown with both numbers; any other failure: not offered).
  - **Offer rule:** as X30 (better at two or more of B, C, D, not worse at A, no new holes), under the guard rule above; the label says "ceiling: photo pixels on an assumed plane"; the default changes only on the owner's word.
- **Predictions (mine).** Texture spread: minimum within 0.02 of the plane (0.7); flat curve (0.15). On the path, showcase, two-region fit: default -0.1 to -0.6 dB, 90,000-step model -0.3 to -1.2 dB (its ceiling is a diffuse volume, more of it is cut, and more of its upper walls go with it): stopped with probability 0.35. The look: the ceiling at B, C, D reads as one surface (0.65), with a seam along the walls (0.7) and a darker or lighter ceiling than the walls next to it in places (0.5). Fold: off the path -0.1 to +0.5 dB, on the path -0.6 to -0.1 dB.
- **Cost.** As X30's phase 2: no training; short jobs at high priority; one fold scoring job at normal priority.
- **Limits known now.** The plane is post hoc for the showcase. One room, one plane; the fan, the pendants and the staircase opening are left to the model. The masks come from a network run at 512 x 512. The sheet has one exposure and no view dependence.

**X29 addendum: the independent review (17:04 EST, 15 November; `runs/investigate/24-ceiling/review/REVIEW.md`, first line OK; own flatten code, own renders).** The reviewer's own code moves exactly the builder's pieces at all eight heights and reproduces the sweep's PSNR to three decimals at 15 cameras, two models and three settings; the 60 cameras are training photos; the rule recomputed gives the same stop. Things it found, none changing the stop: (1) about 1 % of flattened pieces render empty when drawn alone (not explained); (2) the sheet's thickness makes "the same outline" approximate (median change of the projected shape 0.3 to 2.2 %; 2 to 14 % of moved pieces change by more than 10 %), and a move that keeps each piece's own shape loses the same amount, so shape is not the cause; (3) the moved pieces drawn alone already differ before and after by 8.5 to 15 dB, so the loss is not only an interaction with pieces that stay; (4) my sentence "no re-arrangement keeps the filmed views" claimed more than was tested (withdrawn in X30 record 1); (5) it could not reproduce my "3.5 units, 19 degrees" figures on its own set of moved pieces (its median distance is 4.1 to 4.3 units; mine was over a different set: every large drawn piece above +1.05); (6) the export and fold scripts of X29 were never run and are untested. With X30 record 1's finding that the tested planes were 1.59 degrees off the ceiling, X29 says: sliding these pieces onto THAT plane wrecks the filmed views; it does not say what a slide onto the ceiling itself would cost, and that was not run.

**X30 addendum 2: the independent review of phase 1 (17:25 EST, 15 November; `runs/investigate/26-ceiling-pixels/review/REVIEW.md`, first line OK).** The environment equals its lock file and `docs/PINS_SEG.md`; the model file's sha256 equals the hub's own; no pickle was downloaded; six masks recomputed on the CPU agree at 0.9999 (ceiling overlap 0.998 or more); mask k belongs to photo k; the per-piece share over 60 cameras correlates 0.994 with the full pass. The gate case is confirmed to the letter (A under 200, B under 0.02). Notes for the record: (1) estimate A's count depends on the RANSAC seed: 182 to 191 over 30 seeds with the builder's recipe, 189 with the reviewer's own, 193 by the widest search it tried: always under 200; (2) estimate B's top is flat (0.8675 to 0.8695 from +1.20 to +1.30), the reviewer's own curve peaks at +1.24 against the builder's +1.26, and under the literal reading of "carried pixels" (ceiling-labelled only) the peak moves to +1.14: the instrument did not locate anything, as X30 record 1 says for another reason (the axis); (3) a file `~/.cache/huggingface/hub/version.txt` dated 16:36:18 lies outside the project; it predates the builder's start (16:43) and holds no model file. Its cause is mine: at 16:36 I surveyed the project's environments by importing `transformers` in `third_party/envs/difix` without the project's cache variables set, and that old library version printed its cache-migration notice (0 files moved) and wrote this marker into the owner's existing cache folder. One small file written outside the project by my command; left in place, reported to the owner.
