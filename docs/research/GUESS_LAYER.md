# The guess layer: AI-generated off-path pictures, labelled (run pq-20261114-guess)

Owner, 2026-11-14, verbatim: "add a guess layer and point out where its ai gen". Everything here is **generated content**, label
**"plausible, unverified"**. None of it enters the faithful bundle, the faithful tables, the primary verdict or the Reliable View Volume.
One room, one seed: descriptive. Run ledger: `.pq/pq-20261114-guess/` (`DESIGN.md`, `DESIGN_P.md`, `LOG_DRAFT.md` = predictions written
before their data).

## 0. Summary

| Form of the guess | Where it shows | Off the path, against the plain model (fold leave4, 200 held-out views) | What the pictures show |
|---|---|---|---|
| **G1: a guess model** (a copy of the room model fine-tuned on AI-repaired renders near the filmed path) | always, beyond the reliable distance, at about 50 fps | PSNR raw +0.05 dB [-0.06, +0.16], colour-fitted +0.36 dB [+0.19, +0.46], LPIPS -0.008 | the black void is filled and streaks soften; far views stay smeared; the couch view is as smeared as before |
| **G2: repaint on rest** (the same AI applied to the picture on screen when the camera stops) | at rest, after about 1.3 s, through a local service | not scored yet (jobs p1 to p4 of `.pq/pq-20261114-guess/bin/submit_repaint.sh` have not run) | the couch walk and the couch view read as a clean room with a recognisable couch; details are invented |
| **G3: a route guess model** (pilot: the guess model taught one walk, from a filmed camera to the couch view, in three small steps) | always, along that walk, at about 56 fps, no service | no photo exists on the route: pictures and a proxy only (a fresh repaint changes its picture by 4.75 of 255 at poses it never trained on; G1 7.67, faithful 8.38) | the model's own picture shows a clean couch along the whole walk and at the couch view, consistent from pose to pose; streaks remain outside what the walk's cameras saw |
| **G4: route models measured** (fold leave4: routes end at the camera POSITIONS of half the left-out clip's time blocks, never at a photo; label adds "pose-leaky") | not shown: a measurement | at the 38 targeted views PSNR raw -0.24 dB, colour-fitted +1.07 dB, LPIPS -0.041; at the 69 far views no route came near: -0.33 / +0.88 / -0.034; on the path -0.10 dB raw | walls, windows and furniture in place where the plain model is smear; colours off (purple table); the wall clock is erased |

The marking is the same for every form: each pixel where the shown picture differs from the faithful one is tinted magenta with
diagonal stripes, a readout gives the share of the view that is AI-generated, and on the filmed path nothing is generated.

## 1. The rule change and the licence

`CLAUDE.md` section 1: "Never present synthetic content as verified observations". The owner chose a generated layer after run
pq-20261113-rvv found no truthful software lever above about 1 dB off the path. The layer is therefore separate and labelled:
- a guess bundle has `kind: "guess"` and refuses to open as the main picture; it is shown only beside its parent through `?guess=NAME`;
- the generator is Difix3D+ (NVIDIA), research and non-commercial use only: private evaluation on this machine, never shipped or
  distributed, never baked into a faithful bundle (`docs/PINS_DIFIX.md` section 1d and its addendum of 2026-11-14).

## 2. How the viewer shows it (`viewer/src/guess.ts`)

- `kappa(eye)` = the smallest over filmed cameras of (distance from the eye to that camera) / (scene depth at that camera).
  Reliability `r = 1 - smoothstep(0.025, 0.075, kappa)`: 0.025 is the measured frontier of the Reliable View Volume.
- Shown picture = `r F + (1 - r) G`. F is the faithful bundle exactly as the viewer draws it today (every mode included); G is the guess.
  At `r = 1` the layer is not drawn at all. Marking weight = `smoothstep(0.02, 0.10, difference to F)`.
- Keys: `G` layer on / off, `X` marking on / off, `R` repaint on rest (with `&repaint=1`). Without `guess=` in the address nothing of
  this runs and the picture is the one drawn before this run (checked: identical frames).
- Link: `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
  (the owner's couch view; add `&repaint=1` for G2).

## 3. G1: the guess model

**Recipe** (`tools/guess_chain.sh`, `afterframe/guess/`): three rounds; virtual cameras at every 4th filmed camera, moved sideways by
kappa 0.05 / 0.10 / 0.20 with the look-at point kept and free-space checks; render at 1024 x 576; repair each render with Difix
(reference = the nearest training photo); fine-tune 2,000 steps per round on the real photos with every third step on a repaired view
at weight 0.5. Full room: 300 views per round, 1,530 s of GPU, 693,416 pieces (parent 877,006), bundle `owner_room4_guess`.

**Measured** (frozen evaluator `bb660df`, fold leave4, G against `cur@s0`, observed pixels; `runs/guess/owner_room4/report_leave4_v2/`):

| Views | PSNR raw (dB) | PSNR colour-fitted (dB) | LPIPS (colour-fitted) |
|---|---|---|---|
| off the path (200, 6 time blocks) | 18.27 against 18.23: +0.046 [-0.056, +0.157] | 21.11 against 20.74: +0.362 [+0.192, +0.463] | 0.405 against 0.412: -0.0077 |
| inside removed gaps (112) | +0.309 [-0.304, +0.694] | +0.239 [-0.243, +0.567] | +0.0000 |
| on the path, G alone (86; never shown, the viewer draws F there) | -0.188 [-0.466, +0.089] | -0.086 [-0.308, +0.140] | +0.0025 |

Viewer proxy on the same views: 175 of 200 off-path views sit at r = 0; share of the view marked, mean 0.51 / median 0.54; every
on-path view at r = 1 with share 0. Reading printed by the report tool: **(d) "looks closer, not verified"**. Seed noise on this room is
0.13 to 0.29 dB, so the raw difference reads as none.

**Against the prediction** (written 11:14 before any data): PSNR ranges and marked share hit; LPIPS missed (predicted -0.02 to -0.08);
"walls and large surfaces clean" did not hold at the far views.

**Pictures looked at:** `report_leave4_v2/sheet.jpg` (far held-out views stay smeared; near-path rows identical) and, in the real viewer
at commit 60a6293, `runs/guess/owner_room4/shots_real_g1/sheet_real_g1.jpg` (couch view: r = 0, 69 % marked, 50 fps, as smeared as the
faithful picture; filmed path: r = 1, no AI).

**Why it is weak (reading):** its virtual cameras reach kappa 0.2 with the same look-at point, the far views are rotated well beyond
that; and a 3D model fitted to repaints that disagree averages them.

## 4. G2: repaint on rest

**Design** (`.pq/pq-20261114-guess/DESIGN_P.md`): when the camera rests for 0.4 s away from the filmed path, the guess model's plain
picture is sent to a local service (`tools/guess_repaint_server.py`: loopback only, offline, nothing written to disk), repainted by
Difix without a reference photo (one step, seed 0, work size 1024 x 576) and shown in place of G until the camera moves. Same cross-fade,
same marking. Nothing is repainted on the filmed path (there the repaint costs 1.9 to 3.9 dB on yesterday's numbers).

**Why no reference photo:** at far views the reference mode copies objects from the reference into the picture (an appliance on the
clock wall; `runs/guess/owner_room4/diag/sheet_yesterday_perframe_same6.jpg`).

**Known answer K-S1:** the service returns the batch tool's picture exactly (largest difference 0/255) in 1,263 ms per picture.

**Pictures looked at** (`runs/guess/owner_room4/diag/couch_repaint/sheet_couch_repaint.jpg`, the couch walk at 10 / 30 / 47 degrees and
the couch view): the repaint of either F or G turns the streaky mass into a clean brown sectional with the box, the cushions, the desk
and both monitors recognisable; a glare patch and glassy streaks survive at the right edge. No photo exists from those positions:
clean is not the same as correct, and seams, cushions and small objects are invented.

**Status:** service on branch `guess-repaint-svc` (66f0930), viewer hook on `guess-repaint-view` (9913925), scoring scripts on
`guess-repaint-eval` (8b29538): built, under independent review, NOT merged; no held-out score and no live viewer check yet.

## 5. G3: route distillation (pilot)

**Idea** (Difix3D+'s own recipe, applied to one route): move the virtual cameras step by step from a filmed view toward the target view,
so each next render is already nearly clean and the repaints stay consistent. Pilot: the couch walk (filmed camera frame_00605 to the
owner's saved couch view, aimed at the couch) cut into 30 poses plus the saved view; three rounds advancing along it (10 / 20 / 31
repaints, no reference photo), each round a 2,000-step fine-tune on the real photos plus all repaints so far, starting from G1.
10 poses in between were held back and never trained. Job `.pq/pq-20261114-guess/bin/job_g3_route_pilot.sh`, 379 GPU-seconds.

**Proxy number** (no truth exists there): the mean change a fresh repaint makes to a model's picture at the held-back poses, of 255:
faithful 8.38, G1 7.67, route model 4.75 (0.62 of G1's; flat along the walk at 4.6 to 4.9, where the other two climb from 6 to 10).

**Side effect on the filmed path:** route model against the photo, minus G1: +0.14 / -2.26 / +0.06 / -0.13 dB at filmed frames
00605 / 00401 / 01000 / 01500. One of four cameras lost 2.26 dB (looked at: no damage visible at thumbnail size; the foreground couch
is the part the repaints changed). The viewer never shows a guess at filmed positions, but this needs all filmed cameras before G3
replaces G1.

**Pictures looked at:** `runs/guess/owner_room4/g3_route/sheet_route.jpg` (held-back poses at 7 to 45 degrees and the couch view: a clean
brown sectional in the model's own picture where faithful and G1 show the streaky mass), `sheet_between.jpg` (eight consecutive poses,
trained and held-back alike: no popping), and the real viewer, bundle `owner_room4_guess_route` (713,474 pieces):
`runs/guess/owner_room4/shots_real_route/sheet_real_route.jpg` (couch view: the couch reads as a couch, 90 % of the view marked,
56 fps; streaks remain at the bottom and right edge, outside the 60-degree field the walk's cameras covered; filmed path untouched).

**Against the prediction** (written about 13:12, before any file): clean couch in the model's own picture hit; no popping hit; "filmed path
unchanged" partly missed (one camera); repaint delta "under half of G1's" missed (0.62); the drop flag (a fall under a third) did not
trigger. **Reading:** distillation works where the cameras go step by step; G1 failed because its cameras never went there. It is one
walk: other directions are still G1.

Link: `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_route&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`

## 5b. G4: is a route model closer to the real photo? (measured, fold leave4)

**Design** (`.pq/pq-20261114-guess/DESIGN_G4.md`, fixed before data; reviewed for leaks before any GPU job): the 200 off-path views of the
left-out clip are cut into six time blocks. In blocks 0, 2, 4 every third view is a TARGET (38): a route of three steps runs from the
nearest suitable filmed camera to its POSE (median 0.44 units and 54 degrees away); the other views of those blocks are NEIGHBOURS (72).
Blocks 1, 3, 5 are FAR (90; no route ends there; 69 of them have no route pose within 0.10 units: FAR-interior). No step reads a
held-out photo: only renders are repainted, without a reference. 114 repaints in three rounds on top of the fold's G1 model; chain
219 GPU-seconds, scoring 572.

| group (views) | route against plain: PSNR raw (dB) | colour-fitted (dB) | LPIPS (colour-fitted) | G1 against plain: colour-fitted | route against G1: colour-fitted |
|---|---|---|---|---|---|
| TARGET (38) | -0.235 | +1.071 | -0.0414 | +0.407 | +0.664 |
| NEIGHBOUR (72) | -0.214 | +1.059 | -0.0409 | +0.417 | +0.642 |
| FAR (90) | -0.300 | +0.856 | -0.0329 | +0.300 | +0.556 |
| FAR-interior (69) | -0.326 | +0.879 | -0.0341 | +0.293 | +0.586 |
| inside removed gaps (112) | +0.138 | +0.098 | +0.0003 | +0.239 | -0.141 |
| on the path (86; never shown) | -0.097 | -0.073 | +0.0020 | -0.086 | +0.013 |

Label "plausible, unverified; pose-leaky"; one seed; three time blocks per off-path group, so no interval is claimed for a group. The new
scoring root reproduces the stored `cur@s0` and stock scores exactly.

**Reading.** Closer in structure and to the eye (LPIPS down 0.033 to 0.041, about five times G1 and the size of the per-frame repaint;
+0.9 to +1.1 dB once each picture's colours are fitted), also at views no route was aimed at. NOT closer in raw pixel values (-0.2 to
-0.3 dB, at this room's seed-noise level): the repaints shift colour. And it deletes small real things: on the sheet
(`runs/guess/owner_room4/g4_route/report/sheet.jpg`, chosen by rule before scores, looked at) the wall clock is gone in three of five
rows, the table is purple where the photo's is dark, while walls, windows, rack and table stand where the photo has them and the
plain model shows smear and a black void.

**Against the prediction:** targets and neighbours hit; far views and the on-path views came out better than predicted; no flag raised.

## 6. What is not claimed

- Not truer: no arm here has a "better" verdict (G4's gain is perceptual and colour-fitted, its raw PSNR is lower); the labels above are the report tool's. Not a Reliable View Volume: none is computed for a guess.
- Not consistent: two rests at nearby poses are repainted independently and differ in detail.
- Not shippable: the generator's licence is research-only.

## 7. Commands

```bash
# the guess model for a target (queue job; --dry-run prints the plan)
bash tools/guess_chain.sh all3
# the repaint service (a job of the GPU queue; idle exit after 30 min)
bash tools/guess_repaint.sh start | status | stop
# report of a scored guess arm
python tools/guess_report.py --root ROOT --fold leave4 --cand guess --base cur@s0 --share SHARE.json --out OUT
```
