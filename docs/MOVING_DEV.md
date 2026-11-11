# Moving scenes — the first measurement (step 39, 2026-11-11) — DEV, descriptive, 2 scenes

Plain words first. A phone clip of something that moves (a spinning toy windmill; a person carrying a block) was filmed
by a handheld phone while two more phones stood still beside it. We have two such clips (a THIRD-PARTY copy of a public
research set, DyCheck iPhone; not the authors' own release; see `docs/MOVING_DATA.md`). The question asked here is not "does
a method work" but: **how good is the least clever thing you could do, when the viewer asks for a view the handheld phone never
took?** The fixed phones give the true answer for two such views at every moment. Everything below is "DEV, descriptive, 2 scenes".
It chooses no method and says no method works.

## 1. What was measured, on what
- Scenes: `paper-windmill` (277 handheld frames; fixed cameras 1 and 2 with 219 and 200 frames) and `block` (447; 386 and 281).
  Neither is in the scene registry, so the static lane never sees them (`afterframe/moving/scenes.py` is the only list; a test checks).
- A method gets the handheld frames, their cameras (from the copy: camera estimation on moving footage is NOT what this
  lane measures) and, for D0 only, the handheld depth. It never gets a fixed-camera frame: the reader it is given raises on one
  (`MethodReader`; a test records every file opened during a run and finds none from a fixed camera).
- Pairing: each fixed-camera frame is paired with the handheld frame of the same time id. Known-answer test: on a clip where frame t
  shows the number t, pairing returns t; a pairing shifted by 5 is caught by `check_pairing`.
- Counted pixels: those the copy's `covisible` mask marks true in the fixed camera (what the handheld camera could have seen).
- Scores (imported from the static lane, `afterframe.eval.curves.masked_scores`): masked PSNR (capped at 60 dB per image), composite
  LPIPS (VGG) and SSIM; plus the share of counted pixels a method left as holes (holes are painted with the handheld frames'
  mean colour: refusing cannot help). Printed three ways: all counted / still only / moving only. An image counts for a
  column only if that column's pixels are at least 2% of the image (the static lane's rule).
- Known answers of the scorer (printed in the tables): the real test frame scores the cap (60); the other fixed camera's frame
  at the same instant scores far lower; an all-holes method scores exactly what a constant mean-colour picture scores.

## 2. Moving against still, and the threshold T
Each fixed camera never moves, so its own frames give the split without any model: the still background is the per-pixel median
over all that camera's frames, and a pixel is "moving" at an instant when its RGB colour (floats in 0..1) is further than **T = 0.18**
(Euclidean RGB distance) from that median. Known limit: shadows and exposure drift land in "moving".
- How T was fixed (before any method touched a real scene; commit `c1ea1cc` holds the constant and precedes the first score, commit `9ec4282`
  added the methods): a made-up 48-frame clip, 96 x 96, with a still textured background, sensor-like noise (sd 0.01), a slow +/-6% brightness
  drift and a 14-pixel bright square moving across. Rule written before running: T = the middle of the flat top of F1 (the T values
  within 0.001 of the best F1). The flat top ran from 0.11 to 0.25; T = 0.18. There: precision 1.000, recall 1.000 against the known square;
  a pure-drift control clip (same noise and drift, no square) had 0.0% of its pixels in "moving". (At T = 0.02 the control had 79% in
  "moving"; at 0.58 recall fell to 32%.)
- Then both real scenes were looked at, 3 instants x 2 cameras (`runs/moving/lane/<scene>/mask_cam<k>.jpg`: photo | photo with
  not-counted pixels blue and moving pixels red | the moving mask | the median background). Words:
  paper-windmill: the mask covers the spinning vane head and almost nothing else (about 3% of counted pixels); the pot, wall and
  ground are not marked; a few speckles in dark ground. Useful. block: the mask covers the person's torso and arms and the grey block,
  and leaves the table, couch and white blocks alone (16-23% of counted pixels); the median background still shows a smeared ghost
  of the person, because the person stands in about the same place for much of the clip, so legs and dark trousers are only partly
  marked. Useful for the block and the arms, weaker for the legs. In neither scene is the mask useless, so T stays and the
  "moving only" columns are reported as they are. T was not touched afterwards.
- The not-counted (blue) region sits at the picture's edges and, for block camera 2, in a large lower-left stretch of the couch the
  handheld camera never looked at: where the handheld camera plausibly did not see. The mask's meaning is not inverted.


## 3. The two baselines and the one simple method
- **N-time** (nearest moment, shown as it is): the handheld frame at the same time id, no warping.
- **D0** (carry each frame's depth across; uses the phone's depth sensor: a phone without one cannot do this): that handheld frame is lifted by its own
  depth and drawn into the fixed camera, nearest depth wins, holes painted with the mean colour. The carrying code is step 33's
  `dycheck_scene.carry` (imported, not repeated). It draws single pixels, so stretched surfaces show pin-holes; these count as holes.
- **N-still** (a still reconstruction that ignores motion): the stock gsplat trainer on all handheld frames with the copy's cameras, 30,000 steps;
  initial points = the handheld depth lifted at every 10th frame on a stride-6 pixel grid, at most 250,000 chosen at random (seed 0).
  Wiring check run in the queue (1,000 steps, paper-windmill): a held-in handheld frame renders at **19.57 dB** against **12.03 dB** with another
  frame's camera, a gap of 7.54 dB (bar 5): PASS (`runs/moving/lane/paper-windmill/still_check/meta.json`).

## 4. Pictures (looked at)
`runs/moving/lane/<scene>/compare.jpg`: 3 instants x 2 fixed cameras (rows 1-3 camera 1, rows 4-6 camera 2); columns: real photo | N-time | D0 | moving mask
(N-still gets a column when its renders exist).
- paper-windmill: N-time shows the right moment but from a different place (the pot is larger, the wall cut differently). D0 puts pot, wall and vane at the
  right place and size in the fixed view; large stretches the handheld camera never saw are the tan hole colour (nearly the colour of the wall), and
  the pot's far side is missing. The moving mask sits on the vane only.
- block: N-time shows the right moment from a different angle (the person and block are in the wrong place on the frame). D0 places the table, couch,
  white blocks, torso and grey block roughly right with grey holes at the edges and pin-hole cracks on slanted surfaces; the moving mask follows the
  person and the grey block.
- Numbers against pictures: see section 5 once the tables exist. Not verified yet: any table-versus-picture agreement, because the scored tables did not
  finish inside the step (below).


## 5. Tables
<!-- TABLES BEGIN -->
#### paper-windmill  (DEV, descriptive, 2 scenes; T = 0.18; counted = covisible)

- N-time (nearest moment, as is): 419 of the scene's test frames scored (every 1).
- D0 (carry depth across; uses the phone's depth sensor: a phone without one cannot do this): 419 of the scene's test frames scored (every 1).

Fixed camera 1: 219 frames, counted share 0.971, moving share of counted 0.028, viewing-angle gap median 19.4 deg (range 0.3-49.4).

| method | PSNR all | PSNR still | PSNR moving | LPIPS all | SSIM all | holes (share of counted) | frames |
|---|---|---|---|---|---|---|---|
| N-time (nearest moment, as is) | 12.18 | 12.29 | 9.54 | 0.59 | 0.14 | 0.000 | 219 |
| D0 (carry depth across; uses the phone's depth sensor: a phone without one cannot do this) | 15.80 | 16.04 | 11.29 | 0.54 | 0.32 | 0.438 | 219 |

Fixed camera 2: 200 frames, counted share 0.982, moving share of counted 0.031, viewing-angle gap median 25.6 deg (range 7.3-45.5).

| method | PSNR all | PSNR still | PSNR moving | LPIPS all | SSIM all | holes (share of counted) | frames |
|---|---|---|---|---|---|---|---|
| N-time (nearest moment, as is) | 12.32 | 12.47 | 9.11 | 0.59 | 0.14 | 0.000 | 200 |
| D0 (carry depth across; uses the phone's depth sensor: a phone without one cannot do this) | 14.69 | 14.96 | 10.07 | 0.61 | 0.20 | 0.470 | 200 |

One line per fixed camera: viewing-angle gap (median, deg) -> PSNR on all counted pixels:

- camera 1, 19.4 deg -> ntime 12.18 dB; d0 15.80 dB
- camera 2, 25.6 deg -> ntime 12.32 dB; d0 14.69 dB

Scorer known answers (paper-windmill, 29 frames, PSNR all counted): real frame 60.00 (cap 60); the OTHER fixed camera's frame 11.90; all holes 14.5662 = constant mean-colour image 14.5662.

#### block  (DEV, descriptive, 2 scenes; T = 0.18; counted = covisible)

- N-time (nearest moment, as is): 667 of the scene's test frames scored (every 1).
- D0 (carry depth across; uses the phone's depth sensor: a phone without one cannot do this): 667 of the scene's test frames scored (every 1).

Fixed camera 1: 386 frames, counted share 0.766, moving share of counted 0.229, viewing-angle gap median 24.3 deg (range 4.4-38.4).

| method | PSNR all | PSNR still | PSNR moving | LPIPS all | SSIM all | holes (share of counted) | frames |
|---|---|---|---|---|---|---|---|
| N-time (nearest moment, as is) | 10.13 | 10.50 | 9.27 | 0.67 | 0.29 | 0.000 | 386 |
| D0 (carry depth across; uses the phone's depth sensor: a phone without one cannot do this) | 14.21 | 14.83 | 12.76 | 0.64 | 0.33 | 0.456 | 386 |

Fixed camera 2: 281 frames, counted share 0.713, moving share of counted 0.157, viewing-angle gap median 11.3 deg (range 1.4-38.9).

| method | PSNR all | PSNR still | PSNR moving | LPIPS all | SSIM all | holes (share of counted) | frames |
|---|---|---|---|---|---|---|---|
| N-time (nearest moment, as is) | 10.23 | 10.41 | 9.65 | 0.66 | 0.28 | 0.000 | 281 |
| D0 (carry depth across; uses the phone's depth sensor: a phone without one cannot do this) | 14.59 | 14.93 | 12.90 | 0.63 | 0.32 | 0.455 | 281 |

One line per fixed camera: viewing-angle gap (median, deg) -> PSNR on all counted pixels:

- camera 1, 24.3 deg -> ntime 10.13 dB; d0 14.21 dB
- camera 2, 11.3 deg -> ntime 10.23 dB; d0 14.59 dB

Scorer known answers (block, 44 frames, PSNR all counted): real frame 60.00 (cap 60); the OTHER fixed camera's frame 10.09; all holes 12.3511 = constant mean-colour image 12.3511.

<!-- TABLES END -->

## 6. What is queued, and the commands that fill it in
- The short high-priority job (`moving_quick`, id 20261111-210659-b82e39) hit its 900 s timeout on the loaded machine: it printed the wiring check
  (PASS above) and scored paper-windmill N-time (417 s) and D0 (224 s more) but died while computing the scorer's known answers, BEFORE writing any
  scores file (an ordering bug fixed since: files are now written as each method finishes; known answers use every 10th frame). Nothing from it is a score.
- Full scoring, normal priority: `moving_score_paper-windmill` (20261111-213439-3f46e2) and `moving_score_block` (20261111-213439-bde3ab).
- N-still, low priority, 5400 s: `moving_still_paper-windmill` (20261111-212248-0b1b97), `moving_still_block` (20261111-212248-e18622); they render the 2
  fixed cameras and write `scores_still.json` themselves. Each finished job writes its rows;
  then `tools/moving_chain.sh tables` fills the table block above, `python -m afterframe.moving.pictures --scene S` adds the N-still column, and the allowed
  sentence in section 7 can be completed.
- 2026-11-11 18:20: both full scoring jobs finished and the table block above was rebuilt from them (`tools/moving_chain.sh tables`); N-still is still queued.
  Read the rows beside the scorer's own known answer: a constant mean-colour picture scores 14.57 dB on a 29-frame subsample of paper-windmill and 12.35 dB on a
  44-frame subsample of block. Showing the nearest moment as it is scores BELOW that on both scenes (12.2-12.3 and 10.1-10.2 dB); carrying depth across scores
  14.7-15.8 and 14.2-14.6 dB with 44-47% of the counted pixels left as holes. A mean-colour row over ALL frames is not in the table yet (gap), so the
  comparison with the floor is approximate. Picture looked at: `runs/moving/lane/paper-windmill/compare.jpg` (real fixed camera | nearest moment | depth
  carried across, holes in the mean colour | moving mask = the windmill's blades): the pot and fence land roughly in place with about half the frame missing.
- A CPU subsample (every 8th test frame, files `scores_*_every8.json`) was started as a stand-in; the tables use it only where the full file is absent and print how many frames were scored.

## 7. What is NOT here, and the sentence allowed
- No learned moving-scene method: the candidates exist only as source repositories, which this machine may not build: "unsupported here — owner permission pending".
- No camera estimation on moving footage (the copy's cameras are used).
- Two scenes, one copy, no VAL, no seeds. The camera swing of both scenes (10.7 and 11.5 deg/s) was seen before any exclusion line, so none is set (PREREG section 21).
- Allowed sentence, once the tables hold the numbers: "on these two scenes, from a camera N degrees to the side, <method> scored X against Y for just showing
  the nearest moment". Nothing stronger. Threads for every command of this lane are capped at 8.
