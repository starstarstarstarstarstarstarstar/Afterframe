# garden - first off-path table (DEV, one scene, masks from oracle depth = weakest depth source, one seed)

Descriptive only: ONE scene, ONE seed, no verdict is printed or implied (bootstrap needs 8 scenes and a seed noise). `stock` here is **stock-refposes** (the stock trainer on the dataset's REFERENCE cameras, which were computed with the test images in the registration): a diagnostic, NOT the A1 baseline of PREREG section 6 (A1 on its own cameras is step 14).

Provenance (every number below is computed from these files by `python -m afterframe.eval.run_scene --report`):
- `runs/offpath/garden/every8/seed0/scores.json` - split every8, 161 train / 24 test, rule every8, 30000 steps, seed 0, git 55a4a29, pose-nudge lr 0.001 x <= 100 steps
- `runs/offpath/garden/sector/seed0/scores.json` - split sector, 161 train / 24 test, rule sector ratio 1.68, 30000 steps, seed 0, git a40093c, pose-nudge lr 0.001 x <= 100 steps
- masks: oracle (all-image splat, weakest rung), tol 1%; N1 depth: stock-refposes model depth; alignment (reference -> method frame, stock): {'s': 0.9999999999999999, 'rms_frac': 2.959526675447702e-16, 'n_used': 146}

Variants: **raw** = rendered at the aligned reference pose as is; **colour** = plus the 3x3+offset colour fit; **refined** = plus <=100 steps of camera-only refinement (stock and oracle only; nulls get the colour fit, so refined = colour for them). PSNR is capped at 60 dB per image before the scene mean; n = number of test images that count (>= 2% of all pixels in the mask). 'no data' = no image counts, never 0 dB.

## The two numbers PREREG section 5 asks for

| method | PRIMARY: sector test images, observed & novelty >= 15 deg: raw / colour / refined (n) | ON-PATH GUARD: every8 test images, observed & novelty 0-5 deg: raw / colour / refined (n) |
|---|---|---|
| floor | 12.60 / 12.93 / 12.93 (n=23) | 14.17 / 14.33 / 14.33 (n=24) |
| N0 | 13.65 / 14.70 / 14.70 (n=23) | 14.77 / 16.10 / 16.10 (n=24) |
| N1 | 15.30 / 15.34 / 15.34 (n=23) | 21.62 / 21.62 / 21.62 (n=24) |
| N1x4 | 16.13 / 16.19 / 16.19 (n=23) | 24.90 / 25.00 / 25.00 (n=24) |
| stock | 21.77 / 21.96 / 22.20 (n=23) | 28.27 / 28.36 / 28.40 (n=24) |
| oracle | 28.54 / 28.67 / 29.23 (n=23) | 30.36 / 30.45 / 30.48 (n=24) |

Stock pose-nudge gain (refined - colour) on the primary mask: 0.23 dB; on the on-path guard: 0.04 dB. The nudge is applied to every differentiable method alike; the un-nudged (raw, colour) numbers are the first two in every cell.

## sector test images - PSNR (dB) by novelty band

Source: `runs/offpath/garden/sector/seed0/scores.json`. Cells: raw / colour / refined.  n = counting images (same for every method).

| method | 0-5 deg | 5-15 deg | 15-30 deg | 30-60 deg | 60+ deg | PRIMARY >=15 deg |
|---|---|---|---|---|---|---|
| floor | 13.15 / 13.04 / 13.04 | 13.29 / 13.48 / 13.48 | 12.65 / 13.02 / 13.02 | 12.38 / 12.40 / 12.40 | no data / no data / no data | 12.60 / 12.93 / 12.93 |
| N0 | 13.63 / 14.75 / 14.75 | 14.23 / 15.47 / 15.47 | 13.74 / 14.83 / 14.83 | 13.28 / 14.01 / 14.01 | no data / no data / no data | 13.65 / 14.70 / 14.70 |
| N1 | 17.60 / 17.64 / 17.64 | 17.33 / 17.35 / 17.35 | 15.55 / 15.59 / 15.59 | 14.22 / 14.34 / 14.34 | no data / no data / no data | 15.30 / 15.34 / 15.34 |
| N1x4 | 18.61 / 18.71 / 18.71 | 18.19 / 18.27 / 18.27 | 16.47 / 16.52 / 16.52 | 14.84 / 15.02 / 15.02 | no data / no data / no data | 16.13 / 16.19 / 16.19 |
| stock | 26.26 / 26.23 / 26.24 | 23.70 / 23.80 / 23.99 | 22.00 / 22.24 / 22.48 | 21.40 / 21.52 / 21.73 | no data / no data / no data | 21.77 / 21.96 / 22.20 |
| oracle | 30.55 / 30.57 / 30.43 | 29.64 / 29.79 / 30.12 | 28.88 / 29.00 / 29.57 | 28.26 / 28.40 / 28.87 | no data / no data / no data | 28.54 / 28.67 / 29.23 |
| n images | 16 | 24 | 22 | 12 | 0 | 23 |

Refined masked LPIPS (VGG, composite) / SSIM: floor 0.751/0.347 0.700/0.211; N0 0.516/0.306 0.573/0.185; N1 0.571/0.410 0.381/0.406; N1x4 0.516/0.425 0.343/0.423; stock 0.233/0.731 0.143/0.815; oracle 0.102/0.920 0.079/0.920 (primary, 0-5)

## every8 test images - PSNR (dB) by novelty band

Source: `runs/offpath/garden/every8/seed0/scores.json`. Cells: raw / colour / refined.  n = counting images (same for every method).

| method | 0-5 deg | 5-15 deg | 15-30 deg | 30-60 deg | 60+ deg | PRIMARY >=15 deg |
|---|---|---|---|---|---|---|
| floor | 14.17 / 14.33 / 14.33 | 13.64 / 13.62 / 13.62 | 10.23 / 9.66 / 9.66 | no data / no data / no data | no data / no data / no data | 10.47 / 9.88 / 9.88 |
| N0 | 14.77 / 16.10 / 16.10 | 14.96 / 15.85 / 15.85 | 10.52 / 11.73 / 11.73 | no data / no data / no data | no data / no data / no data | 10.86 / 12.05 / 12.05 |
| N1 | 21.62 / 21.62 / 21.62 | 19.90 / 19.91 / 19.91 | 15.05 / 15.04 / 15.04 | no data / no data / no data | no data / no data / no data | 14.54 / 14.55 / 14.55 |
| N1x4 | 24.90 / 25.00 / 25.00 | 23.17 / 23.29 / 23.29 | 18.21 / 18.25 / 18.25 | no data / no data / no data | no data / no data / no data | 18.54 / 18.61 / 18.61 |
| stock | 28.27 / 28.36 / 28.40 | 27.82 / 27.91 / 28.15 | 24.39 / 24.55 / 26.60 | no data / no data / no data | no data / no data / no data | 24.71 / 24.85 / 26.79 |
| oracle | 30.36 / 30.45 / 30.48 | 30.03 / 30.25 / 30.52 | 26.20 / 26.18 / 28.05 | no data / no data / no data | no data / no data / no data | 26.40 / 26.37 / 28.13 |
| n images | 24 | 24 | 1 | 0 | 0 | 1 |

Refined masked LPIPS (VGG, composite) / SSIM: floor 0.588/0.257 0.747/0.265; N0 0.483/0.336 0.540/0.225; N1 0.348/0.606 0.233/0.708; N1x4 0.219/0.778 0.165/0.769; stock 0.096/0.910 0.108/0.879; oracle 0.075/0.940 0.087/0.922 (primary, 0-5)

## Stock: gap every8 - sector (same model class, different split; raw / refined)

| mask | every8 (n) | sector (n) | gap every8 - sector |
|---|---|---|---|
| 0-5 | 28.27 / 28.40 (24) | 26.26 / 26.24 (16) | 2.01 / 2.16 |
| 5-15 | 27.82 / 28.15 (24) | 23.70 / 23.99 (24) | 4.12 / 4.16 |
| 15-30 | 24.39 / 26.60 (1) | 22.00 / 22.48 (22) | 2.39 / 4.12 |
| 30-60 | no data / no data (0) | 21.40 / 21.73 (12) | no data / no data |
| 60+ | no data / no data (0) | no data / no data (0) | no data / no data |
| PRIMARY >=15 | 24.71 / 26.79 (1) | 21.77 / 22.20 (23) | 2.94 / 4.59 |

A band with n=0 on one split has no gap: the splits cover different novelty ranges, so a gap is only comparable in a band both have.

## Explorable range (DESCRIPTIVE, one scene - not a tested claim)

- sector: stock (refined) beats the best null (best of floor, N0, N1, N1x4) up to band **30-60**. Per band: 0-5: 26.24 vs 18.71 (N1x4), n=16; 5-15: 23.99 vs 18.27 (N1x4), n=24; 15-30: 22.48 vs 16.52 (N1x4), n=22; 30-60: 21.73 vs 15.02 (N1x4), n=12; 60+: no data (n=0)
- every8: stock (refined) beats the best null (best of floor, N0, N1, N1x4) up to band **15-30**. Per band: 0-5: 28.40 vs 25.00 (N1x4), n=24; 5-15: 28.15 vs 23.29 (N1x4), n=24; 15-30: 26.60 vs 18.25 (N1x4), n=1; 30-60: no data (n=0)

## Unobserved pixels (never mixed into the numbers above; pooled over test images, refined)

| split | method | abstain rate | false-claim rate (claimed, alpha >= 0.5) | invention PSNR vs photo where content shown (dB) |
|---|---|---|---|---|
| sector | floor | 0.000 | 1.000 | 12.66 |
| sector | N0 | 0.000 | 1.000 | 13.09 |
| sector | N1 | 0.738 | 0.262 | 17.76 |
| sector | N1x4 | 0.583 | 0.417 | 17.16 |
| sector | stock | 0.000 | 0.976 | 17.17 |
| sector | oracle | 0.000 | 1.000 | 26.94 |
| every8 | floor | 0.000 | 1.000 | 13.10 |
| every8 | N0 | 0.000 | 1.000 | 13.19 |
| every8 | N1 | 0.711 | 0.289 | 19.78 |
| every8 | N1x4 | 0.450 | 0.550 | 18.34 |
| every8 | stock | 0.000 | 0.979 | 18.95 |
| every8 | oracle | 0.000 | 1.000 | 25.73 |

Share of all pixels (mean over test images): unobserved 0.052 (sector) / 0.058 (every8); unknown (no reference depth) 0.002 / 0.002.

## Checks that must hold (reported as they came out; nothing tuned)

- [every8] **PASS** oracle >= stock in every band (raw): holds in every band with data
- [every8] **PASS** oracle >= stock in every band (refined): holds in every band with data
- [every8] **PASS** floor is the lowest PSNR in every band (raw): holds in every band with data
- [every8] **PASS** floor is the lowest PSNR in every band (refined): holds in every band with data
- [every8] **PASS** stock every8 whole-image mean PSNR within 0.1 dB of step 02: this run 27.372 dB (raw, unnudged, uncapped) vs step 02 27.372 dB, diff +0.000
- [every8] **PASS** instrument: photo as a method = inf PSNR / LPIPS 0; photo shifted 2 px = finite drop, every band, every counting image: holds
- [sector] **PASS** oracle >= stock in every band (raw): holds in every band with data
- [sector] **PASS** oracle >= stock in every band (refined): holds in every band with data
- [sector] **PASS** floor is the lowest PSNR in every band (raw): holds in every band with data
- [sector] **PASS** floor is the lowest PSNR in every band (refined): holds in every band with data
- [sector] **n/a** stock whole-image mean PSNR vs step 02: not applicable on sector (no step-02 number for this split); this run 23.052 dB raw
- [sector] **PASS** instrument: photo as a method = inf PSNR / LPIPS 0; photo shifted 2 px = finite drop, every band, every counting image: holds

## Pictures and whether they agree with the table (claim gate)

Strips (photo | stock raw | N1 raw | oracle raw | novelty map: blue = near a training view, red = far, dark = unobserved), looked at with the image viewer:
`runs/offpath/garden/sector/seed0/strips/DSC08017_photo_stock_N1_oracle_novelty.png`, `.../DSC08047_...png`,
`runs/offpath/garden/every8/seed0/strips/DSC07972_...png`, `.../DSC07980_...png` (the two test images with the most pixels in the primary mask).
- sector: N1 (third panel) is mostly the flat mean colour (not claimed) with only the table top and a few patches re-projected; stock and oracle look
  like the photo at this reading size, the oracle slightly sharper in the grass/paving. That agrees with the table order stock > N1 > N0 > floor on the
  primary mask and with the large unclaimed share of N1 (abstain rate in the unobserved table). The table does NOT say N1 beats stock beyond 30 deg
  (it never does, in any band), and the strips show no such thing either.
- every8: the novelty map is almost all blue (near a training view), N1 claims the hedge, table and lawn but leaves a strip along the top and the area under the table unclaimed (mean colour); stock and oracle are
  indistinguishable from the photo by eye, consistent with 28 dB vs 30 dB.
- What the pictures cannot show: the 15-30 deg band has only a few dB between stock (22.2) and oracle (29.2) on the primary mask; at 0.34 x reduction
  that is not visible by eye. The table, not the picture, carries that difference.

## Deviations from the brief and caveats

- docs/PREREG.md wins over the brief where they differ (draft): the 2% rule is 2% of ALL pixels of the image (brief: of the band); the explorable range
  needs the method above the best null in EVERY band so far (brief: only in the widest band); a per-image PSNR is capped at 60 dB before the scene mean;
  the primary row is read from the SECTOR split, the on-path guard from the EVERY8 split; unknown pixels are in no mask.
- Nothing was trained by this step: `stock` = `runs/calib_garden_30k` (every8) and `runs/dev/garden/ref_O_s0` (sector); oracle = `runs/oracle_garden`.
  `run_scene` checks the stock run's config (steps, seed, training list) against the split. Brief said run_scene trains; it takes the runs as arguments.
- N1 depth = the stock-refposes model's depth (PREREG: the baseline A1's depth; step 14 swaps it in - the depth source is a parameter of `Reprojected`).
- Masks come from the oracle model (a splat trained on all images, including the test images): the weakest depth rung. The second depth source
  (step 11) was not available. Tolerance 1%, as PREREG.
- Refined "floor" = the colour fit of a flat image against a photo = that photo's own mean colour, so refined floor is stronger than raw floor
  (it uses the test photo's mean). PREREG section 7 applies the colour fit to every method and null alike; the effect is printed (raw vs refined floor).
- stock-refposes uses reference cameras that were computed with the test images in the registration, so the stock numbers here are an optimistic
  diagnostic, not the A1 baseline.
- Seeds 1 and 2 were NOT submitted (the orchestrator's dispatch said they are not part of this step).


## garden - A1 (own cameras) beside stock-refposes (DEV, one scene, one seed, oracle-depth masks)

Descriptive only: ONE scene, ONE seed, no verdict. **A1** = cameras estimated from the training photos alone, then the stock trainer (PREREG section 6 baseline). **stock-refposes** = the same trainer on the dataset's reference cameras (diagnostic; step 09). Both are scored on the SAME masks and the same test photos, test cameras = the reference test pose moved into the model's frame. 'what own cameras cost' = stock-refposes minus A1 (positive = A1 is worse).

Source (sector): A1 `runs/a1/garden/sector/seed0/scores.json`, stock-refposes + step-09 nulls `runs/offpath/garden/sector/seed0/scores.json`.
Source (every8): A1 `runs/a1/garden/every8/seed0/scores.json`, stock-refposes + step-09 nulls `runs/offpath/garden/every8/seed0/scores.json`.

### sector: A1 fit, registered counts

- registered 161 / given 161 (failed: none); A1 failed the scene: False
- fit of reference -> A1 camera centres: photos used 161, centre residual median 0.00013 / max 0.00039 of the scene extent, scale 1.01380, determinant 1.000000 (unforced +1)
- focal A1 961.15 px vs reference 961.41 px; pose nudge lr 0.001 x <= 100 steps; steps 30000, seed 0, git 7769fdd

PSNR (dB) by novelty band; cells raw / refined. n = counting images.

| row | 0-5 deg | 5-15 deg | 15-30 deg | 30-60 deg | 60+ deg | PRIMARY >=15 deg |
|---|---|---|---|---|---|---|
| stock-refposes | 26.26 / 26.24 | 23.70 / 23.99 | 22.00 / 22.48 | 21.40 / 21.73 | no data / no data | 21.77 / 22.20 |
| A1 (own cameras) | 25.46 / 25.63 | 23.10 / 23.55 | 21.55 / 22.16 | 21.02 / 21.54 | no data / no data | 21.35 / 21.92 |
| what own cameras cost | 0.80 / 0.60 | 0.60 / 0.44 | 0.45 / 0.32 | 0.39 / 0.19 | no data / no data | 0.42 / 0.28 |
| n images | 16 | 24 | 22 | 12 | 0 | 23 |

N1 (nearest frame re-projected through a depth source), refined=colour, raw / refined:

| row | 0-5 deg | 5-15 deg | 15-30 deg | 30-60 deg | 60+ deg | PRIMARY >=15 deg |
|---|---|---|---|---|---|---|
| N1 on reference-camera depth (step 09) | 17.60 / 17.64 | 17.33 / 17.35 | 15.55 / 15.59 | 14.22 / 14.34 | no data / no data | 15.30 / 15.34 |
| N1 on A1 depth and A1 cameras | 16.07 / 16.08 | 16.87 / 16.88 | 15.25 / 15.29 | 14.09 / 14.20 | no data / no data | 15.04 / 15.08 |
| N1x4 on A1 depth and A1 cameras | 16.98 / 17.03 | 17.62 / 17.67 | 16.02 / 16.04 | 14.42 / 14.53 | no data / no data | 15.72 / 15.75 |

Checks (as they came out):
- **n/a** registered photos / given: 161 / 161; failed to register: none; A1 failed the scene: False
- **PASS** A1 refined is not more than 0.3 dB ABOVE stock-refposes refined (same band): holds in every band with data (if it failed, the refinement - not the model - would be doing the work)
- **n/a** raw vs refined gap (do-nothing nudge gain on reference cameras: 0.131 dB, HANDOFF step 08): >=15: A1 refined-raw +0.57 dB vs stock-refposes +0.43 dB; 0-5: A1 refined-raw +0.18 dB vs stock-refposes -0.02 dB; median test-camera centre shift in refinement 0.0043 neighbouring-camera spacings (max 0.0077), median rotation 0.018 deg
- **PASS** floor is the lowest PSNR in every band (refined): holds in every band with data
- **PASS** instrument: photo as a method = inf PSNR / LPIPS 0; shifted 2 px = finite drop: holds
- pictures: `runs/a1/garden/sector/seed0/strips` (photo | A1 raw | A1 refined | stock-refposes refined | novelty map); a reader must check that the A1 panels look like the photo where the table says the dB is high, and that the cost row's sign agrees with which panel is closer.

### every8: A1 fit, registered counts

- registered 161 / given 161 (failed: none); A1 failed the scene: False
- fit of reference -> A1 camera centres: photos used 161, centre residual median 0.00016 / max 0.00038 of the scene extent, scale 0.99823, determinant 1.000000 (unforced +1)
- focal A1 961.18 px vs reference 961.41 px; pose nudge lr 0.001 x <= 100 steps; steps 30000, seed 0, git 087b8b3

PSNR (dB) by novelty band; cells raw / refined. n = counting images.

| row | 0-5 deg | 5-15 deg | 15-30 deg | 30-60 deg | 60+ deg | PRIMARY >=15 deg |
|---|---|---|---|---|---|---|
| stock-refposes | 28.27 / 28.40 | 27.82 / 28.15 | 24.39 / 26.60 | no data / no data | no data / no data | 24.71 / 26.79 |
| A1 (own cameras) | 27.77 / 28.27 | 27.53 / 27.92 | 23.90 / 26.55 | no data / no data | no data / no data | 24.29 / 26.69 |
| what own cameras cost | 0.50 / 0.13 | 0.29 / 0.23 | 0.49 / 0.06 | no data / no data | no data / no data | 0.42 / 0.09 |
| n images | 24 | 24 | 1 | 0 | 0 | 1 |

N1 (nearest frame re-projected through a depth source), refined=colour, raw / refined:

| row | 0-5 deg | 5-15 deg | 15-30 deg | 30-60 deg | 60+ deg | PRIMARY >=15 deg |
|---|---|---|---|---|---|---|
| N1 on reference-camera depth (step 09) | 21.62 / 21.62 | 19.90 / 19.91 | 15.05 / 15.04 | no data / no data | no data / no data | 14.54 / 14.55 |
| N1 on A1 depth and A1 cameras | 21.39 / 21.39 | 19.81 / 19.81 | 14.97 / 14.95 | no data / no data | no data / no data | 14.50 / 14.51 |
| N1x4 on A1 depth and A1 cameras | 24.36 / 24.46 | 22.97 / 23.08 | 17.93 / 17.97 | no data / no data | no data / no data | 18.33 / 18.40 |

Checks (as they came out):
- **n/a** registered photos / given: 161 / 161; failed to register: none; A1 failed the scene: False
- **PASS** A1 refined is not more than 0.3 dB ABOVE stock-refposes refined (same band): holds in every band with data (if it failed, the refinement - not the model - would be doing the work)
- **n/a** raw vs refined gap (do-nothing nudge gain on reference cameras: 0.131 dB, HANDOFF step 08): >=15: A1 refined-raw +2.41 dB vs stock-refposes +2.08 dB; 0-5: A1 refined-raw +0.50 dB vs stock-refposes +0.13 dB; median test-camera centre shift in refinement 0.0025 neighbouring-camera spacings (max 0.0050), median rotation 0.014 deg
- **PASS** floor is the lowest PSNR in every band (refined): holds in every band with data
- **PASS** instrument: photo as a method = inf PSNR / LPIPS 0; shifted 2 px = finite drop: holds
- pictures: `runs/a1/garden/every8/seed0/strips` (photo | A1 raw | A1 refined | stock-refposes refined | novelty map); a reader must check that the A1 panels look like the photo where the table says the dB is high, and that the cost row's sign agrees with which panel is closer.

### Identity null (own-camera path fed the reference cameras; must reproduce step 09 to 0.01 dB)

- every8: `runs/a1/garden/null_identity/every8/result.txt`: IDENTITY NULL PASS (worst scene-mean diff 0.00301 dB at a1:refined:primary; tolerance 0.01; 24 of the split's test images)
- sector: `runs/a1/garden/null_identity/sector/result.txt`: IDENTITY NULL PASS (worst scene-mean diff 0.00026 dB at a1:refined:band3; tolerance 0.01; 24 of the split's test images)

