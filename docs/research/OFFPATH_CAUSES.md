# Why the picture breaks off the filmed path — the owner's room

Run `pq-20261113-rvv`; evidence sections written 2026-11-14 from the run ledger and the lane hand-backs, no new measurement. Every number is a **pointer** (a lane scorer, one seed, often a subset of views) unless it says "official". One room: descriptive. `[Sn]` = the source table at the end.

## 0. Summary
One room, one phone, three held-out clips: every statement here is "one room: descriptive". "Official" = the frozen evaluator (`bb660df`); other numbers are lane pointers (sections 2-5).

- **What happens off the path.** On filmed positions the model scores about 35 dB; on the two left-out clips that can be counted, 19 to 21 dB (official, observed pixels, colour-fitted, seed 0: leave3 19.1 to 19.4, leave4 20.7 to 21.0; leave2's off-path views are not counted because only 31 % of their pixels are observed [S47]). The reliable volume is a thin tube around the filmed path: the frontier is kappa\* = 0.023 (stock) to 0.028 (current recipe), so the viewer may move about 2 to 3 % of the distance to what it looks at (1.3 to 1.6 degrees sideways) before fewer than 80 % of views stay within 3 dB of what on-path views reach. That is 0.16 to 0.26 % of the volume the footage could cover at best (headline RVV 0.033 and 0.052 units^3; the intervals overlap) [S47].
- **Why.** Not the cameras (rolling shutter and clip offsets are bounded at 0.04 dB or less [S29]); not matter near the camera path (0.00 dB [S10]); nothing a render-time trick removes (none reaches +0.3 dB [S10]). The wrong picture is stray, half-transparent matter that sits where a TRAINING view has a surface (81 % / 99.4 % of it in a CPU proxy on older builds [S30]): right from where it was filmed, wrong from elsewhere. The depth maps that guide the model are 4.08 % off at held-back points and the model follows them [S11]. Above all, the views in question were never observed: adding the left-out clip's photos is worth +13.2 / +18.7 dB there [S12].
- **What software did tonight.** Nine training arms were scored officially on leave4 (section 4): the largest effect is per-photo exposure, +0.81 dB colour-fitted (raw -0.29 dB); every other deployable arm is under +0.4 dB or negative (the two declared controls, oracle depth at +0.82 dB and the leak control at +0.41 dB, cannot be deployed). Two were judged by an independent agent under a rule fixed before their scores. The working opacity reset (found on the way: the library's reset never fired in any build here): no difference (+0.29 dB, inside twice the seed noise of 0.51 dB); not merged (section 7). Per-photo exposure: no difference by the same rule: +0.33 dB on three seeds [+0.109, +0.544], inside twice the seed noise (0.53 dB), negative on one of the two confirmation folds (-0.39 dB), RVV not larger. The pilot's +0.81 dB was seed 0; seeds 1 and 2 alone give +0.08 dB. Not adopted (section 7b).
- **Our own recipe.** The current recipe (thin, needle, depth guidance) is not better than stock off the path by the fixed rule (-0.017 dB [-0.201, +0.196], three seeds each) and is 0.63 to 0.74 dB worse on the path on every fold [S43].
- **What the benchmark can show.** RVV is defined and frozen (`docs/RVV_PREREG.md`), computed by one command with a regression check, and blanking or inventing pixels cannot raise it. On this room it can confirm only large effects: leave4's off-path views are 6 time blocks of one clip; seed noise is 0.13 to 0.29 dB; two seeds of ONE recipe differ by 0.435 dB with an interval that excludes 0 (section 7). A single-seed gain under about 0.5 dB on this room is not evidence. Raw and colour-fitted scores disagree in sign for four of those nine lines.
- **Top three** (section 6): per-photo exposure (software; judged, not shown); filming the missing directions (capture: the only lever of the size of the gap); real pixels through a depth that is right (the largest software ceiling, +2.05 / +4.83 dB with oracle depth, blocked on depth quality).
- **Not done:** the stereo-depth check (prepared, cancelled unstarted for the GPU cap; run later, on 14 November 20:06 to 21:16: IN BETWEEN, section 8 item 2; real pixels through it, 15 November: IN BETWEEN, +0.21 dB colour-fitted and -0.59 raw off the path, 2 dB worse on it); the full-size confirmation pair and the public-scene generality check (no candidate passed, so neither was owed); the scoring fast path (built, reviewed "fix first", not merged); a mask control that passes.
- **Next:** section 8.

## 1. The question and the setup
- **Question.** The room renders at about 34 dB where the phone went and at 17.69 dB / 9.24 dB on the two left-out clips (whole picture, raw pose, first leave-one-clip-out builds) [S17]. PSNR = pixel accuracy in decibels, higher is better; 3 dB less = twice the squared error [S23]. This report asks which causes make up the off-path loss, by measurement.
- **Room.** `runs/make/owner_room4/`: clips 2-4, frames 401-1600, one day, wide lens, one joint camera solve at 0.70 px reprojection error; clip 1 unused [S18]. Clip 4 has 1/30 s between frames, clips 2-3 have 1/15 s [S25]. Scene units = the solve's units; metric scale is sealed [S22]. Reproduction check: leave4 rebuilt from the committed recipe 17.6261 dB against the stored 17.6868, PASS [S2].
- **Folds.** leaveK leaves clip K out. Training = the odd frames of the two other clips minus three removed runs per clip (16 / 32 / 8 consecutive list frames centred at 25 / 50 / 75 %) = 344 photos; test = 398 views; leave3 is the confirmation fold, nothing is tuned on it [S24]. Start points: solve points kept 35,642 / 27,512 / 35,759 of 82,261 (leave2 / 3 / 4); of these, seen by at least 2 training photos 35,644 / 27,513 / 35,760 [S39]. Depth maps inferred again from training photos only; an independent check found no defect [S7].

| view type | per fold | meaning |
|---|---|---|
| off-path | 200 | odd frames of the left-out clip [S1] [S24] |
| gap | 112 | inside a removed run of a training clip: along the path, but untrained [S1] [S24] |
| on-path | 86 | every 4th even frame outside the gaps; in no training list, at most 0.044 units from a trained camera [S24] [S18] |

- **Reach** (held-out camera to the nearest trained camera, scene units, min / median / max): leave4 0.09 / 0.30 / 0.75; leave3 0.09 / 1.23 / 3.38; leave2 0.97 / 2.43 / 3.01, a step back (for 93 % of its cameras the nearest trained camera is in front). Median frame step 0.012 units; filmed path 20.45 units; surfaces about 3 units away in clips 3-4 and about 7 in clip 2 [S18].
- **Observed pixel**: its surface point was seen by at least 2 training frames, depth agreeing within 1 %. **Novelty angle**: the smallest angle between the pixel's ray and any training ray that saw the same point [S38].
- **Official**: the frozen evaluator (masked PSNR on observed pixels at novelty >= 15 deg, paired bootstrap) run from the pinned worktree [S38] [S37]. **Pointer**: a lane scorer's number (whole picture or a view subset, one seed); descriptive, never a verdict [S7] [S12] [S15].
- **Raw / colour-fitted**: PSNR without / after a per-image colour fit of the render to the photo. The fit adds +2.30 / +5.69 dB off-path (leave4 / leave2) against +0.26 / +0.43 dB on training cameras, so it flatters bad renders; raw is printed beside it [S27].
- **Old leaky builds**: the first leave4 / leave2 models started from all 82,261 solve points (17 / 17 % seen only by the held-out clip for leave2 / leave4) and from depth maps inferred in chunks that crossed clip borders [S18]. **Clean**: built from the frozen fold inputs above. **Bound**: an arm using information no real method has (all photos, the held-out view); it says how much a lever could give.

## 2. Where the picture breaks
Fold leave4, clean models, whole picture, seed 0, lane-7 scorer: **pointers**. Mean PSNR raw / colour-fitted, dB; changes raw unless marked; +- = SD of paired differences / sqrt(n / 36); "%" = share of views where the arm is ahead [S15].

| view type | n | cur (current recipe) | stock - cur | cur_reset - cur | cur_oracle - cur (bound) |
|---|---|---|---|---|---|
| off-path | 200 | 17.56 / 19.69 | -0.19 +- 0.31 (32 %); colour +0.44 | +0.27 +- 0.19 (81 %); colour +0.59 +- 0.22 (89 %) | +0.62 +- 0.24 (94 %); colour +1.31 +- 0.39 (98 %) |
| gap | 112 | 30.01 / 30.92 | +0.48 +- 0.49 | -0.13 +- 0.11 | -0.07 +- 0.18 |
| on-path | 86 | 34.43 / 34.76 | +0.91 +- 0.38 (100 %) | -0.03 +- 0.07 | -0.16 +- 0.12 |

Stock off-path level 17.38 / 20.13 dB; stock gap and on-path levels are not recorded, only the differences [S15].
- **Observed pixels only** (clean `cur`, n = 50 off-path views): raw 18.30 dB (leave4), 10.31 dB (leave2); leave4 gap (n = 28) 30.12, on-path (n = 22) 34.70 [S12]. Earlier single-clip gap tests: 27.0 / 21.4 / 19.6 / 16.5 dB at 0-2 / 2-6 / 6-12 / > 12 camera spacings [S18].
- **What it shows** (three leave4 views, looked at): the kitchen half sharp from the new viewpoint (true only relative to the smear: by the on-path standard 63 % of leave4 off-path pixels are bad [S14]); the clock wall, the windows and the dining table a white-lavender smear with purple streaks. leave2: uniform white fog, no sofa or TV [S10].
- **How much**: 63.4 % (leave4) / 82.7 % (leave2) of off-path pixels are "bad" by the on-path standard (error above the 95th percentile of on-path views) [S14]. Off-path views cover a median 35 % / 20 % of image cells against 77-83 % on the path (lane-1 measure) [S29].
- **By pixel class** (clean `cur`, leave4, reference = all-photo depth; blend weight zoned near < 0.5 D, front 0.5-0.95 D, surface +-5 %, behind [S19]; the class rules are not restated in the sources read). Share of pixels on-path -> off-path [S12]:

| class | on-path | off-path | off-path share of squared error |
|---|---|---|---|
| FOG | .023 | .281 | .294 |
| VEILED | .133 | .206 | .164 |
| SEE_THROUGH | .204 | .200 | .256 |
| SURFACE_OK | .640 | .301 | about .20 together with floaters |
| HOLE | not recorded | not recorded | .085 |

Even SURFACE_OK pixels (depth within 5 %) sit at about 19 dB raw off-path [S12]. The instrument failed its own check (3.2): shares are indicative.

**Official baseline (frozen evaluator bb660df, root runs/rvv/rec2), one room: descriptive.** Seed 0 shown (cur and cand_reset have seeds 0-2 on leave4 only). PSNR colour-fitted / raw, in dB; LPIPS raw / colour-fitted; observed pixels, over counted views; n/a = no off-path view counted (observed share 0.312 < 0.5).

| fold | arm | off PSNR col / raw | gap PSNR col / raw | on PSNR col / raw | off LPIPS raw / col |
|---|---|---|---|---|---|
| leave2 | stock | n/a / n/a | 29.82 / 28.54 | 35.96 / 35.66 | n/a / n/a |
| leave2 | cur | n/a / n/a | 30.09 / 29.56 | 35.32 / 34.88 | n/a / n/a |
| leave2 | cand_reset | n/a / n/a | 30.17 / 29.62 | 35.28 / 34.84 | n/a / n/a |
| leave3 | stock | 19.12 / 18.44 | 30.65 / 29.47 | 35.74 / 35.31 | 0.442 / 0.430 |
| leave3 | cur | 19.39 / 19.05 | 30.97 / 30.20 | 35.00 / 34.42 | 0.436 / 0.434 |
| leave3 | cand_reset | 19.36 / 19.01 | 31.03 / 30.24 | 35.02 / 34.46 | 0.432 / 0.432 |
| leave4 | stock | 20.95 / 17.67 | 31.43 / 30.71 | 35.76 / 35.59 | 0.451 / 0.412 |
| leave4 | cur | 20.74 / 18.23 | 31.17 / 30.26 | 35.11 / 34.77 | 0.467 / 0.412 |
| leave4 | cand_reset | 21.04 / 18.23 | 30.98 / 30.08 | 35.09 / 34.76 | 0.465 / 0.408 |

- `stock`: Headline RVV (p 0.8, tier 3 dB, colour): **0.03263 units³ [0.0113, 0.06921], kappa* 0.0226, share of ceiling 0.001644** — validation: **validated** — one room: descriptive.
- `cur`: Headline RVV (p 0.8, tier 3 dB, colour): **0.05182 units³ [0.02032, 0.2669], kappa* 0.02755, share of ceiling 0.002611** — validation: **validated** — one room: descriptive.
- `cand_reset`: Headline RVV (p 0.8, tier 3 dB, colour): **0.05258 units³ [0.02354, 0.2682], kappa* 0.02774, share of ceiling 0.002649** — validation: **validated** — one room: descriptive.

full tables: docs/research/BASELINE.md

## 3. The five lanes
Labels: **cleared** = measured below a size that matters; **material** = at least 1.0 dB on leave4 with the same sign on leave2 (the Phase-4 rule [S20]); **dead** = the deployable form was tried and failed its rule; **open** = not settled.

### 3.1 Calibration and pose
Every number in this section is a pointer (lane scorer, one seed, whole picture unless said), measured on CPU against the older leaky / joint-solve builds unless it says clean.
Is camera tracking the bottleneck? [S19] Run on CPU: solve audit with a planted shear, clip-level nudge, shift-sensitivity curve (50 views per fold, 957 x 537), fold-only solve for leave4; the GPU forms were never run [S29].
- Rolling shutter: readout -0.15 / +0.21 / +0.20 ms (clips 2 / 3 / 4), at most about 0.2 px, worth <= 0.013 dB; a planted 2 px shear read back 100 % with poses fixed, 53-57 % after a pose refit [S29].
- Clip-level offset: leave4 0.080 deg, median reprojection 1.112 -> 1.157 px (no gain); leave2 0.012 deg, 0.794 -> 0.792 px. A 0.42 px block offset is worth 0.038 / 0.0065 dB (leave4 / leave2) [S29].
- Shift curve (a photo against itself shifted 0.25 / 0.5 / 1 / 2 / 4 / 8 / 16 px, leave4): 43.0 / 36.7 / 30.9 / 27.3 / 23.9 / 21.3 / 18.9 dB. Even 16 px gives 18.9 / 19.6 dB (leave4 / leave2): misregistration alone cannot make 17.69 / 9.24 dB [S29].
- Fold-only solve (leave4): 344 of 344 registered, 0.622 px; centres agree with the joint solve to a median 0.0041 units and 0.085 deg; held-out views resected against the joint pose 2.64 -> 1.25 px; the joint-solve leak (2.35 px) is worth at most 0.62 / 0.09 dB [S29].
- Per-view camera nudge fitted to the held-out photo, clean model, n = 50: +0.03 dB (leave4), +2.79 dB (leave2) [S12].

Verdicts: rolling shutter **cleared** (CPU bound only). Clip-level offset **cleared**. Per-view pose on leave2 **open** (the nudge is fitted to the test photo and can absorb other errors; lane 1's block nudge found 0.012 deg on leave2, 0.080 deg on leave4). Joint-solve leak: a bias shared by every arm; at most 0.62 dB on leave4, control arms pending.

### 3.2 Splat optimisation
Every number in this section is a pointer (lane scorer, one seed, whole picture unless said); the census and culprit numbers are on the older leaky builds, the error budget and the reset pilot on clean leave4 models.
What is the wrong picture made of? [S19] Run: zone instrument and its checks, static opacity census, culprit census (CPU proxy, old builds), error budget by pixel class (clean), opacity-reset pilot, four render-time tricks; not run: seed variance, MCMC [S30] [S12] [S10].
- The bug: gsplat 1.5.3 `strategy/default.py:195` is never true, so no build here had a reset; with the pilot switch `opacity reset at step 3000: n=226157 max 1.0000 -> 0.0100` [S3].
- Static census (old builds, leave4 / leave2 / all3): opacity < 0.1 for 0.481 / 0.509 / 0.484 of pieces; near / front share 17.4 / 11.6 / 15.0 %; optical cover of near + front matter 0.065-0.074 per view for training, off and on views alike [S30].
- Culprit proxy (older leaky builds, CPU; no clean census exists): the free-space matter seen from held-out views sits at a training view's surface for 81 % (leave4) / 99.4 % (leave2) [S30].
- Instrument check at the model's own cameras: 31.1 % surface-OK with the first zoning [S30]; 0.722 per pixel against a bar of 0.95 (not met, not moved); 9 % of blend weight lies outside +-5 % of the surface [S7].
- Reset pilot: off-path 17.56 -> 17.83 dB; FOG + FLOATER + VEILED share .488 -> .467; HOLE error .085 -> .058 [S12]; pieces 78 % of the no-reset count [S15] (624k against 797k [S16]). On-path FOG share: stock .293, the recipe .023 [S12].
- Render-time tricks on `cur`, leave4 off-path: path tube 0.00 dB (0 to 189 pieces dropped); view-direction clamp -0.22 +- 0.12; clamp + 10 deg +0.05 +- 0.11 [S10].

Verdicts: matter near the camera path **dead** (0.00 dB). Missing opacity reset **open** (pointer +0.27 raw / +0.59 colour, one seed; judged as candidate #0, section 7). View-dependent colour **not the cause by itself** (removing it costs 0.63 dB, 3.3). Fog as the largest error class **open** (share .294, but the instrument failed its own check).

### 3.3 Geometry and depth
Every number in this section is a pointer (lane scorer, one seed, whole picture unless said); the prior and carve numbers are on the older leaky leave4 build, the 2 x 2, waterfall and training arms on clean models.
Is the surface in the right place; is the depth prior the limit? [S19] Run: prior against tracked points, depth-prior 2 x 2 (clean), oracle waterfall (clean, n = 50), training arms `cur_oracle` and `cur_local`, consistent-depth test, CPU carve pilot [S31] [S12] [S15] [S11].
- Clean value first: the prior is 4.08 % off at held-back points, 3.18 % with a local correction [S11]. Older leaky build (joint maps, CPU): the prior is a median 4.3 % off at tracked points (n = 525,243 observations), more than 5 % off for 44.7 %; a local correction gives 3.1-3.2 %; in a 24-photo smoke the all-photo (oracle) depth is 1.7 % off against 5.2 % for the prior [S31].
- The model follows the map: P(map wrong with the same sign | model wrong) = 0.767 (leave4, n = 225,191 points, 171 photos) / 0.752 (leave2); slope 0.476 / 0.493, so the model takes on about half of the map's error [S12].
- Oracle depth target (all photos; a bound): off-path +0.62 raw / +1.31 colour-fitted, on-path -0.16 [S15]. By the rule written before (cut under +1.0 dB) a lever on the colour-fitted reading, small on the raw one [S15] [S6].
- Deployable: `cur_local` 24.73 dB against `cur` 24.71 dB on the mixed 398 views. Consistent depth: the maps contradict each other by 3.14 % (same clip 2.33 %, other clips 4.83 %); a fused cloud makes them agree (0.99-1.09 %) but not more right (held-back points 4.08 % -> 4.29-4.67 %); dead by its rule, no training run [S11].
- Carving: the CPU pilot (older leaky leave4 build) deletes 15.05 % of pieces and falsely carves 37.96 % of the true-surface test points [S31]. Waterfall, leave4: the view's own oracle depth +0.05, training cameras + prior (deployable) -0.86; leave2: all cameras + oracle +2.74, training cameras 0.00 / -0.08 [S12].
- Flat colour (SH degree 0): -0.63 / -0.34 dB (leave4 / leave2). The all-photo ceiling: +13.2 / +18.7 dB [S12].

Verdicts: depth accuracy **open** (bound +1.31 colour / +0.62 raw; no deployable form has gained). Deployable depth correction (local, fused) **dead**. Deployable carving **dead**. Stray matter in front of surfaces **cleared as a lever** on leave4 (bound +0.05 dB); on leave2 +2.74 dB only with the left-out cameras, which no method has: **open**. Textureless walls **open** (tracked points sit on texture) [S31].

### 3.4 Alternative architectures and the real-pixel ceiling
Every number in this section is a pointer (lane scorer, one seed, 25 + 11 views per fold unless said); clean and older leaky builds are labelled per line.
Is splatting the right representation; what can real pixels reach with no invented content? [S19] Run: training photos reprojected into off-path views through model or oracle depth (25 off-path + 11 on-path views per fold), a CPU prior-depth form, exposure normalisation of the source photos, literature against primary sources, a Difix re-score [S7] [S12] [S13] [S32].
- Clean models, leave4: model 17.72 raw / 20.06 colour; real pixels through the model's depth 17.50 / 20.73 (share 0.84); through oracle depth 18.28 / 22.11 (share 0.92), +2.05 dB colour-fitted over the model; on-path real pixels 36.4 dB, colour fit +0.04. leave2: +7.70 raw / +4.83 colour, on only 0.18 of the picture [S12].
- Old leaky builds: leave4 +0.54 raw / +1.24 colour (18.28 vs 17.74; 22.11 vs 20.87); leave2 +5.86 / +3.76 at 18 %; through the model's depth -0.28 / -0.18 [S7]. CPU, prior depth: -2.59 dB on leave4 (share 0.34), +3.04 on leave2 (share 0.06) [S32].
- Exposure normalisation (training-only gains): leave4 22.11 -> 21.92 (-0.19, SD 0.30, n = 25); leave2 23.55 -> 23.35; ghosting, doubled edges and a few seams with and without [S13].
- Literature (27 claims confirmed, 2 wrong, 4 not found): DN-Splatter +0.56 dB on another trajectory; Nerfbusters visibility loss 17.00 -> 17.81 dB; 3DGS-MCMC +0.18; 2DGS -0.07 / -0.70 / -3.63 and PGSR -0.05 / -1.15 / -0.82 dB against 3DGS; no faithful method is published with more than about 1 dB off-trajectory [S7]. Difix3D+: NVIDIA non-commercial; DN-Splatter: Apache-2.0 [S33].
- Difix (generative repair), leave4, 200 held-out views, whole picture: +0.36 dB [+0.18, +0.53] without reference [S41]. Older leaky build, mask "full", n = 10: +0.35 dB [0.14, 0.57] without reference, +0.75 colour-fitted [S32]. Earlier it closed about 2 % of the off-path gap and damaged filmed positions [S27].

Verdicts: surface splats (2DGS, PGSR) **open** (literature negative, not tried here). Real pixels through prior depth **dead** (-2.59 dB). Through the model's depth **open** (raw 17.50 below 17.72; colour-fitted 20.73 above 20.06). With oracle-level depth **open** (+2.05 dB colour bound; no deployable depth reaches it; no viewer path). Exposure patchwork **cleared** as the cause of the 22 dB ceiling (-0.19 dB; 25 views, one lean re-run). Generative repair: excluded (it invents content). Through stereo depth, tried on 15 November (X18): **not shown** (+0.21 dB colour-fitted with an interval through 0, raw -0.59, 2 dB worse on the path; section 8 item 2).

### 3.5 Measurement
Every number in this section is a pointer (lane scorer, one seed, whole picture unless said); autocorrelation, coverage and leak numbers were measured on the older leaky models, hole floors on a build not stated.
Can the benchmark be trusted? [S19] Run: reference depth against tracked points, masks against a second depth source, score autocorrelation, leak footprint, hole floors, garden known answers, mask scale control [S34] [S7] [S35].
- Reference (all-photo splat) depth within 1 % / 5 % of tracked points: 0.351 / 0.805 (n = 738,152); garden 0.813 / 0.982; the prior 0.148 / 0.577; by triangulation angle 0-5 deg 0.192 / 0.612, 30+ deg 0.559 / 0.918 [S7]. A second source (cloud z-buffer) agrees within 5 % on 0.65-0.79 of pixels [S7] (smoke: 0.674 off / 0.759 gap [S34]).
- Mask scale control (leave4, 26 views; every training depth map x 0.9 / x 1.1; bar: observed share < 0.05): own 0.885, x 0.9 0.075, x 1.1 0.273: **fails**; the room's masks are "not validated" [S35] [S21].
- Scores along a path stay correlated (older leaky models): lag 10 / 20 / 40 frames 0.76 / 0.45 / -0.15 (leave4); 5.5 / 200 and 4.9 / 200 effective samples, 8.4 / 9.9 for paired differences; the block bootstrap covers 0.74-0.82 of the time for a nominal 0.95 (simulated, 20-frame window, old leaky models) [S34] [S25].
- Leak footprint (leave4 off-path): only-leaked cells 0.37; start points seen only by the held-out clip 0.59; a demo pair (not the real leak arm) +0.357 dB [+0.031, +0.683] [S34].
- Hole floors (build not stated): black 7.07 / mean colour 13.35 dB (leave4), 7.30 / 13.85 dB (leave2). Garden: stereo vs tracked 0.954 / 0.997; observed-mask IoU 0.942 over 24 views [S34].

Verdicts (here **material** = it limits what a score can show): reference geometry **open** (good to about 5 %, not 1 %). Masks **open** (scale control failed). Statistical power **material** (about 5.5 independent samples per off-path fold). Leaks **open** (X2's leak arms pending [S4]). Colour-fit flattery **material** (hence raw beside every colour-fitted number).

## 4. What the off-path error is made of
Every number in this table is a pointer (lane scorer, one seed, whole picture unless said), mostly on clean leave4 models; carve, depth-prior, camera-bound and Difix rows come from CPU pilots or older leaky builds as their sources say.
Sizes come from different scorers, pixel sets and builds; they do not add up. Off-path, leave4 unless named; dB.

| lever | measured size | deployable today? | source |
|---|---|---|---|
| rolling shutter | <= 0.013 (bound) | not needed | [S29] |
| clip-level camera offset | 0.038 / 0.0065 (leave2) (bound) | not needed | [S29] |
| per-view camera nudge | +0.03 / +2.79 (leave2), n = 50 | no: fitted to the held-out photo | [S12] |
| joint-solve leak (a bias) | at most 0.62 / 0.09 (leave2) | bias in every arm; the leak control arm reads +0.41 colour-fitted / -0.01 raw (below) | [S29] [S42] |
| matter near the camera path | 0.00 | yes; no effect | [S10] |
| carve, view's own oracle depth / all cameras + oracle | +0.05 / +0.02; leave2 +0.24 / +2.74 | no: needs the held-out view or clip | [S12] |
| carve, training cameras + prior | -0.86; leave2 0.00 / -0.08 | yes; negative | [S12] |
| flat colour (SH 0) | -0.63 / -0.34 (leave2) | yes; negative | [S12] |
| view-direction clamp + 10 deg | +0.05 +- 0.11 (cur); +0.11 +- 0.08 (stock) | yes; under the +0.3 bar | [S10] |
| opacity reset | +0.27 +- 0.19 raw / +0.59 +- 0.22 colour; on-path -0.03 | yes (switch, default off); judged: no difference (section 7) | [S15] |
| current recipe over stock | +0.19 raw / -0.44 colour; on-path -0.91 | in use | [S15] |
| depth target at oracle level | +0.62 +- 0.24 raw / +1.31 +- 0.39 colour | no: uses all photos | [S15] |
| local depth correction | 24.73 vs 24.71 (mixed 398 views) | yes; no gain | [S11] |
| consistent fused depth | maps not more right (4.08 -> 4.29-4.67 %) | not trained | [S11] |
| real pixels, oracle depth | +2.05 colour (share 0.92); leave2 +4.83 at share 0.18 | no: oracle depth, no viewer path | [S12] |
| exposure normalisation of sources | -0.19 (SD 0.30, n = 25) | yes; negative | [S13] |
| colour drift between clips | excess 1.86 / 1.19 after gain (5-10 / 10-20 deg) | exposure arm: +0.81 dB colour-fitted in the pilot (below); candidate #2 (section 6) | [S9] [S8] [S42] |
| hiding the 30 % least supported pixels | +1.92 over random (a display choice) | yes | [S14] |
| all photos, left-out clip included | +13.2 / +18.7 (leave2) | only with new footage | [S12] |
| generative repair (Difix) | +0.36 [+0.18, +0.53], 200 held-out views [S41]; older leaky build n = 10: +0.35 [0.14, 0.57] | excluded: invents content | [S32] |

**Official numbers for the levers that got a training arm** (frozen evaluator `bb660df`, root `runs/rvv/diag4`, leave4, seed 0; 200 off-path views in 6 time blocks, 86 on-path views; primary mask, colour-fitted with the 95 % block interval, raw beside). One seed: these lines carry no seed noise, and twice the measured seed noise is 0.51 dB [S42].

| arm minus base | off-path, colour-fitted | off-path, raw | on-path, colour-fitted |
|---|---|---|---|
| per-photo exposure in training (`cur_exposure` - `cur`) | +0.811 [+0.419, +1.206] | -0.286 | -0.201 (raw -3.316) |
| per-photo exposure, three seeds, binding run (root `runs/rvv/rec4`) [S49] | +0.326 [+0.109, +0.544] | -0.382 | -0.314 (leave2 -0.352, leave3 -0.118) |
| opacity reset, pilot (`cur_reset` - `cur`) | +0.383 [+0.195, +0.546] | +0.115 | -0.042 |
| opacity reset on stock (`stock_reset` - `stock`) | +0.018 [-0.160, +0.176] | +0.152 | -0.054 |
| constant depth weight (`cur_const` - `cur`) | +0.250 [+0.082, +0.476] | -0.097 | -0.501 |
| MCMC at equal piece count (`cur_mcmc` - `cur`) | -0.778 [-1.401, -0.055] | -0.051 | +0.216 |
| MCMC on stock (`stock_mcmc` - `stock`) | -0.856 [-1.338, -0.301] | +1.138 | -0.102 |
| depth target at oracle level (declared oracle; observed mask) | +0.82 | +0.25 | -0.10 |
| leak control: all-points start + joint depth maps (declared leaky; observed mask) | +0.41 | -0.01 | -0.01 |
| current recipe over stock, three seeds each, binding run [S43] | -0.017 [-0.201, +0.196] | +0.470 | -0.633 (leave2 -0.633, leave3 -0.736) |

Raw and colour-fitted disagree in sign for exposure, for MCMC on stock, for the constant depth weight and for the recipe-over-stock line. The colour-fitted variant is the headline by `docs/PREREG.md` (fixed before these scores). It removes brightness and tone differences between a render and its photo, and it also pulls a bad render toward the photo's mean colour, so it can hide a real difference as well as a spurious one. Both are printed everywhere for that reason.

## 5. What did not work
Every number in this section is a pointer (lane scorer, one seed, whole picture unless said); X4, X8-X10 on clean leave4 models, the carve and mask rows on CPU pilots or the older leaky build.
- **X4, current recipe vs stock:** predicted +1.0 to +2.5 dB off-path; got +0.19 raw / -0.44 colour, gap -0.48, on-path -0.91 (stock better on 100 % of on-path views). REFUTED [S15] [S5].
- **X8, render-time tricks:** none reaches +0.3 dB off-path. Near-half carve m = 1 / 3 / 10: -0.28 / -0.18 / -0.14 off, -3.1 / -2.5 / -2.2 on-path; flat colour -0.47 +- 0.19 / -7.8; clamp -0.22 +- 0.12 / -1.2 [S10].
- **X9, consistent depth:** the maps agree after fusion but are not more right (4.08 % -> 4.29-4.67 %). DEAD [S11].
- **X10, exposure patchwork:** predicted 22.1 -> 23.5 to 26 dB; got 22.11 -> 21.92. REFUTED [S13].
- **X11, can training photos predict where the clip fails:** combined AUC 0.636 [0.617, 0.649] / 0.620 [0.568, 0.666] (bar 0.75); inside one view near chance (0.54-0.56); hiding 30 % gains +1.92 dB (bar +2). DOES NOT PREDICT [S14].
- **Carving:** falsely carves 37.96 % of true-surface points (CPU pilot); the deployable form costs 0.86 dB [S31] [S12].
- **Capping view-dependent colour:** it hurt in earlier work [S18]; flat colour -0.63 / -0.34 dB [S12]; on-path -7.8 dB (X8) [S10].
- **Mask controls:** the first (frame i given the depth of frame i + 5) could not collapse the mask, 0.886 vs 0.883 [S27]; the scale control stays above its bar (0.075 / 0.273 against 0.05) [S35].
- Also: the zone instrument's own-camera check (31.1 % -> 0.722 against 0.95) [S30] [S7]; the CPU clip nudge (no reprojection gain) [S29]; `cur_local` (no gain) [S11]; X7 colour drift is neither cleared nor material by its rule [S9].
- **X13, MCMC at equal piece count:** predicted at least +0.5 dB on each base; got -0.778 dB on `cur` and -0.856 dB on `stock` (colour-fitted; raw -0.051 / +1.138). CUT [S42] [S44].
- **Constant depth weight:** +0.250 dB off-path at -0.501 dB on-path: fails the on-path filter. CUT [S42].
- **Better depth as a training target:** even the oracle-level target is worth +0.82 dB colour-fitted / +0.25 dB raw (the lane pointer said +1.31 / +0.62): under the plan's 1 dB bar, so the family is cut. The stereo-depth run was cancelled unstarted for budget; whether stereo depth is more right at held-back points stays open [S42] [S44]. Run later (section 8 item 2): at sparse points it is 0.90 % off against 4.11 % for the single-photo maps, on the 47 % of the picture where it has a value.
- **X15, the current recipe against stock by the fixed rule (three seeds each):** `underpowered: no difference` off the path (-0.017 dB [-0.201, +0.196]); 0.63 to 0.74 dB WORSE on the path on every fold, beyond the 0.5 dB guard. The recipe of the last two days (thin, needle, depth guidance) is not shown better than stock on this room. All four parts of the 03:02 prediction held [S43] [S44].
- **Candidate #0, the working opacity reset:** judged independently, no difference (section 7).
- **The scoring fast path** (branch `rvv-eval-fast`, 14cdba9; the owner's 03:06 request): with its options off the output is byte-equal to the base, but its independent review showed that reused do-nothing scores are accepted after every training camera was moved (38.25 dB reported where 24.99 dB is right). NOT merged; the reviewer's six smallest fixes are in `RD/steps/FAST.review.handback.md` [S46].

## 6. The three most promising improvements
Picked by the rule fixed before the numbers (`RD/PLAN.md`, Phase 4 [S20]): expected gain = measured size x a realisation factor (1.0 when the deployable form itself was measured, 0.3 when only the mechanism was); filters: no invented content, on-path loss at most 0.5 dB, expected gain at least max(0.5 dB, twice the seed noise = 0.51 dB); rank by expected gain per unit of cost. Sizes are the official leave4 lines of section 4 [S42].

**By that rule exactly one software mechanism passes the filters.** The reset (+0.29 dB on three seeds) and the constant depth weight (+0.25 dB, on-path -0.50 dB) are under the gain bar; the better-depth family is cut by its oracle bound (+0.82 dB, bar 1 dB); MCMC is negative. The other two places therefore go to the largest levers measured, and neither is a training switch.

1. **Per-photo exposure during training** (existing switch `--exposure`, no code change; cause family: photometric). The phone's exposure and white balance move inside and between clips (excess colour error 1.86 / 1.19 after a gain fit [S9]); without an exposure term the model has to explain brightness changes with view-dependent colour and veils, which break from unfilmed directions. Pilot: +0.811 dB [+0.419, +1.206] off-path colour-fitted at -0.201 dB on-path; raw -0.286 / -3.316 dB, because the model then renders in one common exposure and no longer reproduces each photo's own. Expected gain 0.81 dB x 1.0, cost weight 1. Judged tonight as candidate #2 (section 7b): NOT SHOWN. On three seeds the gain is +0.33 dB, inside the seed noise; the +0.81 dB was the luckiest seed.
2. **Capture: film the missing directions** (not software). The only lever of the size of the gap. Filmed positions score about 35 dB, the left-out clips 19 to 21 dB (observed pixels, colour-fitted [S47]); a build that also gets the left-out clip's photos gains +13.2 / +18.7 dB there [S12]. No software arm tonight moved the off-path score by more than about 0.8 dB. What a guidance tool can rest on: coverage geometry (which surfaces fewer than two photos see), since the training photos do not predict where the picture fails (X11: AUC 0.62 to 0.64 against a bar of 0.75 [S14]). First test: the owner films one free "scribble" clip that is never trained (it measures the reliable volume directly [S28]) and the couch arc; both are scored before and after.
3. **Real pixels through a depth that is right** (hybrid rendering; cause family: geometry). The largest software ceiling measured: training photos reprojected through ORACLE depth beat the splat by +2.05 dB colour-fitted on leave4 (share 0.92) and +4.83 dB on leave2 (share 0.18) [S12]; through today's depth maps (4.08 % off at held-back points [S11]; a median 4.3 % at tracked points on the older build [S31]) the same renderer LOSES 2.6 dB [S32]. As a training target, depth is nearly spent (+0.82 dB at oracle level), so better depth pays through a renderer that uses real pixels, not through the splat's loss. Blocked on a deployable depth: fused maps are not more right (X9 [S11]); stereo depth was untested in that run (prepared in `runs/investigate/8-mvs/`, cancelled unstarted) and reads IN BETWEEN since (section 8 item 2). Realisation factor 0.3, cost weight 4 (a new viewer path): not buildable in this run; the next step is the stereo adequacy check (estimated at about 35 GPU-minutes in the plan [S18]). Both steps are done since: the adequacy check read IN BETWEEN, and real pixels through the stereo maps read IN BETWEEN on 15 November (X18, section 8 item 2): off the path no better than through the splat's own depth, on the path 2 dB below the model. Still open and unbuilt: where the carried depth is within 2 % of the oracle's the gain is +1.2 dB colour-fitted, but no depth on disk is that right on most of the picture.

## 7. Candidate #0: a working opacity reset
- **Hypothesis** (X1 = X12): without a firing reset, matter stays that training views do not need and views away from the path see. With a reset at steps 3000 / 6000 / 9000 / 12000 (opacity to 0.01) the off-path primary metric on leave4 rises by at least 0.5 dB without costing more than 0.5 dB on the path [S16].
- **Prediction, written 20:32 before any reset score:** off-path +0.2 to +0.6 dB (best guess +0.4); on-path within +-0.3 dB; pieces 60-80 % of the no-reset count; P(gain >= 0.5 dB) about 35 %; P(worse than -0.2 dB) about 20 % [S3].
- **Pointer seen before the criteria:** +0.27 dB raw / +0.59 dB colour-fitted off-path, -0.03 dB on-path, 624k against 797k pieces [S16].
- **Success criterion** (`steps/JUDGE_BRIEF.md`, sha 906501ec, 22:55): BETTER needs all of: paired interval above 0 on leave4 (seed mean per view); gain >= 0.5 dB; gain > 2 x the measured seed noise; same sign on leave2 and leave3; on-path not more than 0.5 dB worse on any fold; masked LPIPS not against. Merge when BETTER, or when RVV is LARGER and the primary verdict is neither WORSE nor MIXED [S16] [S37].
- **Kill criterion:** any other outcome; branch `rvv-imp-reset` stays unmerged and is named under failures [S16].
- **Label rule** (`steps/VERDICT_RULE.md`, sha 8883f37f, 23:39, before any score of record): leave4's off-path views are one 13.3-second clip = 5 time blocks, under the 8 units the verdict asks for; the best printable primary label is "underpowered: candidate ahead", so a merge can only come through "RVV LARGER" [S16] [S36], whose eight conditions (numbered 0-7) are in [S26].
- **Arms:** `cur` (2063dc2) against `cand_reset` (d9ca802, same command line + `--opa-reset`); leave4 seeds 0, 1, 2; leave2 seed 0; leave3 seed 0. Cost estimate: 5 trainings x about 10 min + `cur` leave3 10 min + scoring about 100 min of queue time [S16].
- **Incidents, no score affected:** 00:24 jobs refused from a dirty tree, resubmitted from `.pq/wt/pin-eval-b`; 00:41 a 900 s cap on high-priority jobs, scoring resubmitted at normal priority into new roots, the partial root abandoned unread [S16].

**Verdict (official numbers 2026-11-14 02:27; judged independently 03:02): NOT MERGED.** One room: descriptive.
- **Labels printed by code:** `VERDICT: underpowered: no difference`, `INTEGRATION: primary = NOT BETTER`, `RVV NOT LARGER` (`runs/rvv/rec2/primary_verdict.json`; `rvv compare` on `runs/rvv/rec2`).
- **Primary quantity** (leave4 off-path, primary mask, colour-fitted, mean of seeds 0-2): +0.2912 dB, 95 % block interval [+0.133, +0.465], 200 views, 6 time blocks; raw +0.039 dB. Failed checks: gain >= 0.5 dB, and gain outside twice the seed noise (2 sigma = 0.5102 dB; seed SD 0.2209 candidate, 0.2852 baseline).
- **Confirmation folds** (seed 0): leave2 -0.102 dB [-0.707, +0.519]; leave3 +0.064 dB [-0.343, +0.352].
- **Guards:** on-path -0.034 / -0.038 / +0.020 dB (leave4 / leave2 / leave3), inside the 0.5 dB guard; LPIPS -0.0026 (not against).
- **RVV:** candidate minus baseline +0.0007552 units^3 [+0, +0.004551]; failed conditions: paired_ci_excludes_0, gain_over_2x_seed_noise, same_sign_all_tiers, frontier_sheet_agrees.
- **Prediction check:** the 20:32 prediction held in size (+0.2 to +0.6 dB predicted, +0.29 dB colour-fitted measured; on-path within +-0.3 dB; 76-81 % of the no-reset piece count). The hypothesis's +0.5 dB did not.
- **Independent judge** (Opus, wrote none of the change; `RD/steps/JUDGE.report.md` P2.1-P2.8): the same labels from its own driver run (497 of 497 flattened keys equal); the gains recomputed with its own code from `scores.json`; its re-score of leave4 equals the root of record exactly (4378 rows, 207,340 score entries, largest difference 0.0); its own render and masked PSNR reproduce `psnr_raw` within 3e-6 dB on five preset views; the swap flips every sign; A/A prints "no difference".
- **A falsification attempt that found something:** two seeds of the SAME recipe (`cur` seed 1 against seed 2) differ by +0.435 dB [+0.196, +0.626] on the same statistic: more than the candidate's gain, with an interval that excludes 0. The block interval does not carry seed noise; the twice-seed-noise check is what stopped a false positive.
- **Pictures** (`runs/rvv/judge/sheets/sheet_{fixed,gains,losses}.jpg`; looked at by the judge and by the orchestrator, same reading): the four largest gains are one stretch (frames 01293-01301) where the baseline's black hole over the upper-right cabinets becomes a dark grey smudge, still wrong; the losses show a slightly larger dark smear over the stove cabinets; the dining corner is white-lavender fog with purple streaks in both builds. No type of artefact goes away. Numbers and pictures agree.
- **What the change is good for on this evidence:** a smaller, faster model at the same fidelity (19-24 % fewer pieces, 8-15 % faster training, 238-424 MiB less peak VRAM; leave2: 92 MiB). Not a fidelity gain. Branch `rvv-imp-reset` (d9ca802) stays unmerged.
- **Not verified:** the judge did not re-score leave2 or leave3 and did not reimplement the block bootstrap or the RVV geometry code.

## 7b. Candidate #2: per-photo exposure during training
- **Why this one:** the only mechanism that passed the decision rule's filters on the official diagnostic lines (section 6). An existing switch (`--exposure` of `afterframe/recon/train_a2.py`), no code change.
- **Hypothesis** (X17): the phone's exposure and white balance move inside and between clips; without an exposure term the model explains brightness changes with view-dependent colour and veils, which break from unfilmed directions. A per-photo exposure term absorbs them during training, and the off-path primary metric (colour-fitted) rises by at least 0.5 dB at an on-path cost under 0.5 dB [S44].
- **Already seen before the criteria** (disclosed in the brief): the pilot on leave4 seed 0, +0.811 dB [+0.419, +1.206] off-path colour-fitted, raw -0.286 dB; on-path -0.201 dB, raw -3.316 dB. The pilot was the best of six arms scored together, and its model is one of the three seeds of record: two selection effects. Guard: the gain on seeds 1 and 2 alone must be above 0, or the reading is "not shown" whatever the label says [S48].
- **Prediction, written 04:07 before any training of record:** leave4 seed-mean gain +0.4 to +0.8 dB (best guess +0.55); seeds 1 and 2 alone +0.2 to +0.8 dB (best guess +0.45); P(gain >= 0.5 dB and outside twice the seed noise) about 40 %; leave3 positive with P 65 %, leave2 positive with P 55 %; on-path colour-fitted -0.1 to -0.3 dB, raw -2 to -4 dB; P(RVV LARGER) about 25 %; P(pass) about 20 % [S44].
- **Criteria** (`steps/JUDGE_BRIEF_C2E.md`, sha 15596ca3, registered in `RUN.json` at 04:07, before the trainings): the rule files of candidate #0 unchanged; PASS = primary BETTER, or RVV LARGER with the primary neither WORSE nor MIXED. On this room the best printable primary label is "underpowered: candidate ahead", so a pass can only come through RVV LARGER. A pass makes the switch the recommended training setting in this report; the showcase build is not switched in this run [S48].
- **Arms:** `cur` against `cur_exposure` (both commit 2063dc2; the `cur` command line + `--exposure`, checked in the queue records); leave4 seeds 0 (the pilot model), 1, 2; leave2 seed 0; leave3 seed 0. Root of record `runs/rvv/rec4`; its method-independent stages (reference depth, masks, census, geometry) are byte-identical copies of `runs/rvv/rec2`, which the frozen script accepts by signature [S48].

**Verdict (official numbers 2026-11-14 05:19; judged independently, hand-back 05:21): NOT SHOWN.** One room: descriptive.
- **Labels printed by code:** `VERDICT: underpowered: no difference`, `INTEGRATION: primary = NOT BETTER`, `RVV NOT LARGER` (`runs/rvv/rec4/primary_verdict.{json,txt}`, `rvv_compare_colour.txt`) [S49].
- **Primary quantity** (leave4 off-path, primary mask, colour-fitted, mean of seeds 0-2): +0.326 dB [+0.109, +0.544], 200 views, 6 time blocks; raw -0.382 dB. Failed checks: gain >= 0.5 dB; gain outside twice the seed noise (2 sigma = 0.532 dB; seed SD 0.245 candidate, 0.285 baseline).
- **The selection guard did its work.** Seed 0 alone (the pilot) +0.811 dB [+0.419, +1.206]; seed 1 alone -0.204 dB [-0.530, +0.206]; seed 2 alone +0.371 dB [+0.090, +0.669]; seeds 1 and 2 together +0.084 dB [-0.196, +0.411], raw -0.430 dB [-0.756, -0.049] (`seeds12.txt`). The pilot was the luckiest of three seeds, and it had been picked as the best of six arms.
- **Confirmation folds** (seed 0): leave2 -0.386 dB [-0.754, -0.024] (raw +0.153); leave3 +0.414 dB [-0.079, +0.918] (raw +0.498). The two do not agree in sign.
- **Guards:** on-path -0.314 / -0.352 / -0.118 dB (leave4 / leave2 / leave3), inside the 0.5 dB guard on the colour-fitted variant. Raw on-path -3.28 / -6.49 / -6.08 dB: the model no longer reproduces each photo's own brightness and tone. LPIPS -0.0093 on leave4 (not against), +0.0045 on leave2.
- **RVV:** candidate minus baseline -0.00022 units^3 [-0.0246, +0.0097]; failed: paired_ci_excludes_0, gain_over_2x_seed_noise, same_sign_all_tiers, frontier_sheet_agrees. Headline 0.0516 units^3 (kappa\* 0.02751) against 0.0518 (0.02755). On the raw variant the candidate is worse: -0.0232 units^3 [-0.0943, +0], the on-path pass rate falling from 0.977 to 0.434.
- **Something that did move, printed apart and never a label:** gap views (inside a removed run of a training clip) gain +0.69 dB [-0.01, +3.14] / +0.87 dB [+0.49, +1.79] / +1.00 dB [+0.38, +2.45] colour-fitted on leave4 / leave2 / leave3 (raw -0.75 / -0.07 / +0.71). Small samples (3 to 6 time blocks), one seed on two folds, and not the quantity fixed in advance: a pointer for a later test, not a result.
- **Prediction check (X17, written 04:07): too optimistic.** Predicted seed mean +0.4 to +0.8 dB, got +0.33; predicted seeds 1 and 2 alone +0.2 to +0.8 dB, got +0.08; leave3 positive (yes), leave2 positive (no); on-path -0.1 to -0.3 dB (got -0.12 to -0.35); raw on-path -2 to -4 dB (got -3.3 to -6.5).
- **Control:** `cur` seed 1 against seed 2 prints `CONTROL (A/A): underpowered: no difference` at +0.435 dB [+0.196, +0.626]; the swap flips every sign.
- **Independent judge:** a fresh Opus agent that wrote none of the candidate, the evaluator or the rule (record `RD/steps/JUDGE_C2E.report.md`) [S48]. The same labels from its own driver run (497 of 497 keys equal). The seeds-1-2 gain recomputed with its own code: +0.0838 dB [-0.196, +0.411]. `rvv compare` re-run: NOT LARGER, and still NOT LARGER with the sheet condition set to "yes". Its own render (one small GPU job submitted 04:21, before any score existed) and masked PSNR reproduce `psnr_raw` on 10 of 10 values (5 views x 2 arms) within 1.64e-06 dB, after the same code reproduced a known answer on the first candidate's root. A never-trained view is rendered with the identity colour transform, because training does not keep the per-photo transforms. Cost side: the candidate's five trainings took 2634 s against 2720 s, peak 2508-2744 MiB, 4-10 % fewer pieces. Not verified by it: no full re-score; the leave2 / leave3 pictures were not looked at; the exposure handling was checked by reading the code plus the five-value match.
- **Pictures** (`runs/rvv/judge_c2e/sheets/sheet_{fixed,gains,losses}.jpg`; renders of seed 0, the candidate's best seed; looked at by the judge and by the orchestrator, same reading): before the colour fit the candidate is warmer and brighter. After it the two builds look alike except in two places: the black void near the upper cabinets becomes light streaky haze (the four largest gains are one stretch, frames 01483-01489 at the kitchen window; in the fixed view 01299 the baseline's black blob is a white smear in the candidate), and the purple-blue tint of the fog over the dining corner turns neutral. Neither build shows the table, the chairs, the clock or the window blind; the largest losses (-0.41 to -0.60 dB, wide dining views) show no region that is clearly worse. The change is tone, not content. Numbers and pictures agree with "no difference".
- **Decision by the brief's rule: NOT SHOWN.** The switch is not recommended as a default on this evidence. Nothing was merged or changed (it is an existing switch, default off).

## 8. Next hypothesis
**Hypothesis to refute next (H-next):** at fixed footage, the picture off the path is limited by what was never observed, and no training-side change moves the off-path primary metric by 1 dB or more. Tonight's evidence for it: nine arms, the largest +0.81 dB on one seed and +0.33 dB once three seeds were run, against +13 to +19 dB for the missing photos (section 4).

Experiments, in order of information per unit of effort:
1. **Capture, measured** (the alternative, not a refutation). The owner films (a) one free "scribble" clip through the room that is never used for training: it measures the reliable volume directly instead of extrapolating along three lines [S28]; (b) the couch arc. Written before filming: the predicted RVV per minute of the added footage, against the 0.03 to 0.09 units^3 per minute of the three existing folds [S47]. Cost: about a minute of filming and one build.
2. **Real pixels through deployable depth** (refutes H-next if it works). The stereo adequacy check is prepared in `runs/investigate/8-mvs/` (the plan estimates about 35 GPU-minutes [S18]; rule fixed before data: ADEQUATE = coverage >= 40 % and pooled median relative error <= 2 % at the training cameras). If adequate: reproject training photos through it on leave4 and leave2 and score against the splat; success = +1 dB off-path with raw and colour-fitted agreeing in sign. If dead: the hybrid route is closed for this capture style too. **Run on 14 November, 20:06 to 21:16 (`docs/research/LOG.md`, "X14 run"): IN BETWEEN.** Stereo (COLMAP patch-match, 640 wide, 2,978 GPU-s) has a value on 47.4 % of the pixels of the 344 training photos and is 2.60 % off the all-photo build's depth (bar 2 %; single-photo maps 2.95 %). Robustly not ADEQUATE: no draw of 2,000 block resamplings at or under 2 %. On the same pixels the single-photo maps read 2.72 %: a lead of 0.12 points whose interval includes 0. At 327,764 sparse-point pairs stereo is 0.90 % off, the rule's reference 1.55 %, single-photo 4.11 %: at textured pixels stereo is the most accurate depth on disk. It has no value on flat surfaces (coverage 2 % in the flattest tenth of pixels, 79 % in the most textured), and 17 % of its own pixels are more than 10 % off the reference, mostly at the fringes of its holes. By the rule neither branch follows (the reprojection test was tied to ADEQUATE, closing the route to DEAD). **Open, as a new step the rule does not call for:** the same reprojection on leave4 alone with these maps (no new stereo job), two arms (stereo where it has a value and the model's depth elsewhere; stereo and single-photo elsewhere), same views and lane scorer as the oracle figure, same bar (+1 dB off-path, raw and colour-fitted of one sign), design written before data. **Run on 15 November (`docs/research/LOG.md`, "X18"): IN BETWEEN.** Design, pass mark and two amendments were committed before any score; the tool's own known answers stopped the first form (the 13 November front-surface rule reads the near tail of a merged cloud), and the surface became a median vote of the 96 nearest photos. One scored run (561 GPU-s; 851 s for the lane), 25 off-path and 11 on-path views of leave4. Stereo with the model's depth elsewhere: +0.21 dB colour-fitted [-0.42, +0.79], raw -0.59, on 87 % of the picture; stereo with single-photo depth elsewhere: -0.03 [-0.83, +0.76], raw -0.73. The same run reproduces the oracle's +2.05 / +0.56 and the splat's own depth at +0.11 / -0.51. No resampling reaches +1 dB; LPIPS is worse than the model's (0.499 against 0.452); on the path the hybrid is 1.99 dB below the model where the splat's own depth is 2.23 dB above it. Where the carried depth is within 2 % of the oracle's (43 % of the claimed pixels) the gain is +1.20 dB colour-fitted / +0.27 raw. Not DEAD by the rule (the first arm is above 0), not a pass: no render path follows, and the route stays open only for a depth that is right on most of the picture. **How right that depth must be, measured on 15 November (`docs/research/LOG.md`, "X20 stage 1"; 0.20 GPU-hours):** the oracle depth was made wrong on purpose in three ways and real pixels were carried through each (leave4, the same 25 off-path views; gate and readings fixed before data). Real pixels keep +1.5 dB or more over the model with a smooth depth error of up to 2 % (+1.56 [+0.99, +2.13], raw +0.32) or with the oracle on three quarters of the picture and the fold model's depth elsewhere (+1.51 [+0.84, +2.14], raw +0.27); they fall under the pass mark with the oracle on half of the picture (+0.95 / -0.04) and at 4 % (+0.64 and +0.68, and 3 dB below the model on the path). Noise of the same size from pixel to pixel reads the same gain and fails on the look alone (LPIPS 0.543 against the model's 0.451 at 2 %). In shares: a depth passes with 85 % of its pixels within 2 % of the oracle's, or with 68 % within 2 % and 99 % within 5 %; the depths on disk have 38 to 50 % within 2 %. The bars are optimistic (the oracle also supplies the source maps). The gate to stage 2 is OPEN: candidates built from the footage on disk are pre-screened against these shares before any is scored.
3. **Exposure, only with more independent data.** Three seeds on one room cannot separate +0.33 dB from seed noise, and the two confirmation folds disagree in sign. It earns a re-test when a second room or the scribble clip exists; the gap-view gain (+0.7 to +1.0 dB colour-fitted on all three folds, section 7b) is the pointer to write down as a prediction first. Not before.
4. **The recipe question** (an owner decision, with evidence): stock is 0.63 to 0.74 dB better on the path and not worse off it. One full-size pair on the three folds would confirm it at the showcase size; then the default either goes back to stock or keeps the regularisers for a stated reason. **Run on 15 November (`docs/research/LOG.md`, "X19"): MIXED.** Off the path +0.25 dB [+0.01, +0.50] for the recipe on three seeds (inside twice the seed noise; +0.37 and +0.06 on the two other folds, intervals through 0); on the filmed path the recipe is 0.66 dB [0.50, 0.85] worse on leave4 and 0.31 and 0.45 dB worse on the others at full resolution. Two defects were found before the verdict was read and are recorded there: the evaluator's x2 route scores full-size models against benchmark-size photos that are not rescalings of the full-size ones (a ceiling near 35 to 36 dB on the path, about half of an on-path difference printed), and the fold trainings were told a camera 0.157 % and half a pixel off. The stock showcase is built beside the current one; the repeat with the photo set repaired is X19b.

Owed before any further "better" claim on this room: three seeds per arm; a second room or the scribble clip (6 time blocks cannot print "better"); a mask control that passes.

## 9. Limits
- **One room**, three held-out paths, one phone: every number is "one room: descriptive" [S28].
- **One seed**: every pointer above is seed 0 [S15] [S12]; the lanes never measured seed variance [S30]. Official seed noise on leave4: SD 0.13 to 0.29 dB of the scene mean over seeds 0-2 (stock 0.130, candidate #0 0.221, current recipe 0.285), and two seeds of ONE recipe differ by 0.435 dB [+0.196, +0.626] (section 7) [S43].
- **Masks not validated**: the scale control failed (0.075 / 0.273 against 0.05) [S35] [S21]. Arm-against-arm differences use the same pixels for both arms; absolute figures carry the label [S37].
- **Little independent data**: leave4's off-path views are 6 time blocks of one 13.3-second clip by the driver's count (the rule text estimated 5) [S36] [S43]; about 5.5 effective samples per 200-view fold; intervals cover 0.74-0.82 for a nominal 0.95 (simulated, 20-frame window, old leaky models) [S25].
- **1-D paths**: held-out views lie on lines, so any volume is an extrapolation along kappa; no credit beyond the tested range [S28].
- **Leaks left in every arm**: the joint camera solve (worth at most 0.62 dB on leave4 [S29]), per-photo depth scale fitted on joint-solve points, a recipe tuned on this room [S40]; the leak control arm (all-points start + joint depth maps) reads +0.41 dB colour-fitted / -0.01 dB raw on leave4 off-path, seed 0 [S42].
- **Reference geometry** is good to about 5 %, not 1 % [S7]; it and the arms can share one depth prior [S28].
- **Pointers came from lane scorers**, several on the old leaky builds [S7] [S31]; Wave 2b's pictures were not looked at [S12].
- **What would change the conclusions:** official scores whose sign or size differs from these pointers; a seed noise as large as the reset gain; a leak above 0.5 dB on masked pixels (earlier room numbers would become upper bounds [S4]); an exposure arm gaining >= 0.5 dB colour-fitted [S8]; a deployable depth that is more right at held-back points (multi-view stereo, tried on 14 November: more right at textured points, 0.90 % against 4.11 %, on 47 % of the picture, section 8 item 2 [S11]); a mask control that passes; a second room, or a never-trained "scribble" clip that measures the volume directly [S28].

## Sources
Paths relative to `/home/star/Projects/Afterframe`. `RD` = `.pq/pq-20261113-rvv`; `INV` = `runs/investigate`; `LOG` = `RD/LOG_DRAFT.md`, committed as `docs/research/LOG.md` (an identical copy made at close-out: same line numbers).

| id | file | lines / heading | id | file | lines / heading |
|---|---|---|---|---|---|
| S1 | LOG | L5-6 view types | S21 | docs/RVV_PREREG.md | L3-12 status, "masks are not validated" |
| S2 | LOG | L8-13 X0 | S22 | docs/RVV_PREREG.md | L27-76 section 2 Definition |
| S3 | LOG | L15-28 X1 | S23 | docs/RVV_PREREG.md | L78-106 sections 3-4 (error ratios L82) |
| S4 | LOG | L30-39 X2 | S24 | docs/RVV_PREREG.md | L108-115 section 5 Folds |
| S5 | LOG | L49-52 X4 | S25 | docs/RVV_PREREG.md | L140-161 section 8 Statistics |
| S6 | LOG | L54-70 X5 | S26 | docs/RVV_PREREG.md | L175-185 section 10 "RVV larger" |
| S7 | LOG | L72-95 Wave 2a | S27 | docs/RVV_PREREG.md | L187-207 section 11 What had been seen |
| S8 | LOG | L97-103 X6 | S28 | docs/RVV_PREREG.md | L226-237 section 13 Weaknesses |
| S9 | LOG | L105-130 X7 | S29 | INV/1-cameras/HARVEST.md | L4-10 Experiments |
| S10 | LOG | L132-160 X8 | S30 | INV/2-splats/HARVEST.md | L4-11 Experiments |
| S11 | LOG | L162-185 X9 | S31 | INV/3-geometry/HARVEST.md | L5-17 Experiments; L37 Open |
| S12 | LOG | L187-217 Wave 2b | S32 | INV/4-alternatives/HARVEST.md | L4-14 Experiments |
| S13 | LOG | L219-239 X10 | S33 | INV/4-alternatives/HARVEST.md | L16-31 Literature table |
| S14 | LOG | L241-267 X11 | S34 | INV/5-benchmark/HARVEST.md | L2-8 Experiments |
| S15 | LOG | L269-287 arms by view type, leave4 | S35 | RD/steps/INT.handback.md | L13 MASK SCALE CONTROL |
| S16 | LOG | L289-315 X12 | S36 | RD/steps/VERDICT_RULE.md | L69-73 what follows from the power rule |
| S17 | RD/PLAN.md | L3-20 Context | S37 | RD/steps/JUDGE_BRIEF.md | L5-12 claim; L22-34 scoring, verdict rule |
| S18 | RD/PLAN.md | L32-62 Checked on disk | S38 | docs/PLAN.md | L50-67 the one number |
| S19 | RD/PLAN.md | L186-193 Phase 2 lane table | S39 | runs/rvv/owner_room4/scenes/leave{2,3,4}/fold.json | `scene.points_kept`; the seen-by-2 counts 35,644 / 27,513 / 35,760 are from LOG L93-95 and INV/3-geometry HARVEST L16, not a top-level key of fold.json |
| S20 | RD/PLAN.md | L202-216 Phase 4 decision rule (material: L204) | S40 | RD/PLAN.md | L64-75 Ground rules |
| S41 | docs/PINS_DIFIX.md | section 10 (200-view Difix score) | S42 | RD/steps/DIAG4.result.txt | driver lines and observed-mask table of root `runs/rvv/diag4` |
| S43 | RD/steps/X15.result.txt | binding `cur` vs `stock` verdict (`runs/rvv/base3/cur_vs_stock_verdict.json`) | S44 | LOG | "Results of the leave4 diagnostics"; X13; X15 result; X17 |
| S46 | RD/steps/FAST.review.md; RD/steps/FAST.review.handback.md | independent review of the fast path: record; hand-back with the six smallest fixes | S47 | docs/research/BASELINE.md | "Bands (fold x arm x view type)", root `runs/rvv/rec2` |
| S48 | RD/steps/JUDGE_BRIEF_C2E.md; RD/steps/JUDGE_C2E_RUN.md; RD/steps/JUDGE_C2E.report.md | brief, run sheet and record of candidate #2's judge | S49 | runs/rvv/rec4/ | `primary_verdict.{json,txt}`, `rvv_compare_{colour,raw}.txt`, `seeds12.txt`, `aa_s1_s2.txt`, `rvv.md` |
