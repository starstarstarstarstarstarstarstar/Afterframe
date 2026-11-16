# The guess layer: AI-generated off-path pictures, labelled (run pq-20261114-guess)

Owner, 2026-11-14, verbatim: "add a guess layer and point out where its ai gen". Everything here is **generated content**, label
**"plausible, unverified"**. None of it enters the faithful bundle, the faithful tables, the primary verdict or the Reliable View Volume.
One room, one seed: descriptive. Run ledger: `.pq/pq-20261114-guess/` (`DESIGN.md`, `DESIGN_P.md`, `LOG_DRAFT.md` = predictions written
before their data).

## Close-out of the run (2026-11-14 19:30; the sections below are the evidence)

**What the guess layer is.** A second, separate picture of the room made with a generative model (Difix3D+, research-only licence).
The viewer shows it only beyond the distance at which the faithful model is reliable, tints every pixel that differs from the
faithful picture magenta with stripes, and prints the share of the view that is AI-made. On the filmed path nothing is generated.

1. **Built and merged** (main 6ebc94b).
   - The guess model and its marking in the viewer (`&guess=...`, keys G and X): section 3.
   - Repaint on rest through a local service (`&repaint=1`, key R): section 4. Two measured rules decide where it shows: only where
     the faithful model has no say (section 4b), and, near the filmed path in a window at least 1280 wide, only if it changes the
     picture by at least 7.77 of 255 (sections 4c to 4e).
   - The teach tool (`tools/guess_teach.sh`): views saved in the viewer with key P are taught into the guess model (section 5d).
     The taught bundle `owner_room4_guess_taught` is the guess link.
2. **Measured against real photos** (fold leave4, held-out views, against the plain model; one room, one seed).

   | what | result |
   |---|---|
   | guess model, 200 off-path views | PSNR raw +0.05 dB [-0.06, +0.16], colour-fitted +0.36 dB [+0.19, +0.46] |
   | repaint on rest, the same views | raw +0.12 dB [-0.08, +0.29], colour-fitted +0.78 dB [+0.43, +1.12] |
   | routes aimed at the views later looked at (pose known in advance) | colour-fitted +0.97 dB pooled, LPIPS -0.037 |
   | routes drawn blind, in advance | colour-fitted +0.25 to +0.33 dB, raw colour 0.3 dB worse |
   | repaint blended in beside the path, as the viewer first did | 0.39 dB WORSE than the plain picture [-0.796, -0.014] |
   | the gate against "always repaint", 199 views | raw +0.245 dB [+0.051, +0.640] |

3. **Did it improve the result?** The faithful benchmark is untouched by design. What the owner sees off the path is cleaner and
   is marked. By the photos it is better in the colour-fitted and perceptual measures and not in raw colour (no form is closer by
   more than 0.12 dB), and every form that cleans the picture also erases small real things. A guess helps when it is made for the
   view being looked at and does not when it is made blind in advance.
4. **What failed or was abandoned.** Blind whole-room route models (section 5c). Repairing the damage at filmed cameras with more
   photo steps: all three arms made it worse (213 damaged cameras became 240, 844 and 836; section 5e). The first repaint rule
   (blend by reliability; section 4b). Two bounds I had set by feel were broken by the data and were not loosened (sections 4c, 4d).
5. **Strongest remaining limits.** No photo exists at a taught view: the evidence there is pictures and a proxy that is partly
   circular. Against the faithful model a guess model is more than 1 dB worse at 213 of the 1,200 filmed cameras; the viewer never
   shows a guess on the path, but blends one in just beside it. The gate is a small gain on one fold and was never tested against
   photos on a taught model. The generator's licence is research-only: nothing here can ship.
6. **Not done.** G8, "a rule in space" (remove a guess model's pieces from space the filmed cameras saw as empty). The gate on a
   taught model against photos (about 400 GPU-seconds). A second room. GPU: 8,922 of the run's 10,800 seconds used.

**How to use it.**
```bash
# 1. look (the viewer is already serving): the couch view with the taught guess
#    http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf
# 2. repaint on rest: start the service, add &repaint=1 to the address, stop the service when done
bash tools/guess_repaint.sh start      # ... then: bash tools/guess_repaint.sh stop
# 3. teach your own views: key P in the viewer copies the address; one address per line in VIEWS.txt; then the three lines under "teach saved views" in section 7
```

**Next, outside this run** (`docs/research/PROGRAM.md`, "Next experiments"): from footage already on disk, the stereo-depth
adequacy check (about 35 GPU-minutes, rule fixed), a measurement that decides whether a renderer built from real pixels is worth
building; a clip filmed for the purpose would measure the reliable volume directly.

## 0. Summary

| Form of the guess | Where it shows | Off the path, against the plain model (fold leave4, 200 held-out views) | What the pictures show |
|---|---|---|---|
| **G1: a guess model** (a copy of the room model fine-tuned on AI-repaired renders near the filmed path) | always, beyond the reliable distance, at about 50 fps | PSNR raw +0.05 dB [-0.06, +0.16], colour-fitted +0.36 dB [+0.19, +0.46], LPIPS -0.008 | the black void is filled and streaks soften; far views stay smeared; the couch view is as smeared as before |
| **G2: repaint on rest** (the same AI applied to the picture on screen when the camera stops) | at rest, 0.8 s after the camera stops (measured live), through a local service | PSNR raw +0.12 dB [-0.08, +0.29], colour-fitted +0.78 dB [+0.43, +1.12], LPIPS -0.014 (raw LPIPS -0.024); descriptive: the report's own file-route check missed its LPIPS tolerance (section 4) | far views become the right room layout (cabinets, windows, island); the wall clock and decals are erased, the table is purple, a few objects are invented |
| **G3: a route guess model** (pilot: the guess model taught one walk, from a filmed camera to the couch view, in three small steps) | always, along that walk, at about 56 fps, no service | no photo exists on the route: pictures and a proxy only (a fresh repaint changes its picture by 4.75 of 255 at poses it never trained on; G1 7.67, faithful 8.38) | the model's own picture shows a clean couch along the whole walk and at the couch view, consistent from pose to pose; streaks remain outside what the walk's cameras saw |
| **G4: route models measured** (fold leave4: routes end at the camera POSITIONS of half the left-out clip's time blocks, never at a photo; label adds "pose-leaky") | not shown: a measurement | at the 38 targeted views PSNR raw -0.24 dB, colour-fitted +1.07 dB, LPIPS -0.041; at the 69 far views no route came near: -0.33 / +0.88 / -0.034; on the path -0.10 dB raw | walls, windows and furniture in place where the plain model is smear; colours off (purple table); the wall clock is erased |
| **G5: blind route models measured** (fold leave4: routes drawn by rule and seed from the TRAINING cameras alone, no held-out pose; 111 and 504 repaints) | not shown: a measurement | 111 repaints: raw -0.32 dB [-0.50, -0.18], colour-fitted +0.33 dB [+0.06, +0.53], LPIPS -0.010; 504 repaints: -0.29 [-0.47, -0.07] / +0.25 [+0.11, +0.34] / -0.011 | like the plain model with the black void greyed and the haze a little smoother; no clean structure appears |
| **G6: teach saved views** (a tool: the pose text the viewer writes with key P becomes routes and the whole-room guess model is taught them; here 3 views, 48 repaints, 508 GPU-seconds) | always, at the taught views and the poses around them, at 51 to 54 fps, no service | no photo exists at a saved view: a proxy, pictures and a damage check only. A fresh repaint changes the taught model's couch picture by 4.74 of 255 (start guess model 10.42, faithful 10.85); the taught model is below the start model at 26 of 27 never-trained poses. At the 1,200 filmed cameras against the start guess model: mean +0.29 dB, 48 cameras (4.0 %) lose more than 1 dB, worst -2.86 dB, 46 of the 48 within one unit of a taught route | the couch view is a clean sectional couch where the start and the faithful model are a smear; the two rule-made views were clean before; G3 and G6 paint different things where nobody filmed |

**What the five measurements say together (same 200 held-out views, against the plain model):** a guess helps when it is made FOR the
view being looked at (G2 repaints the picture on screen: +0.78 dB colour-fitted; G4 aims routes at the camera spots that are then
looked at: +0.97 dB pooled, LPIPS -0.037) and does not when it is made blind in advance (G1 near the path +0.36 dB; G5 blind walks
+0.25 to +0.33 dB and 0.3 dB worse in raw colour). No form is closer in raw colour by more than 0.12 dB, and every form that cleans
the picture also erases small real things. All of it is "plausible, unverified": none of it enters the faithful bundle, a table, a
verdict or the Reliable View Volume.

**G6 makes the aimed form a tool (section 5d):** one command takes the views saved in the viewer and teaches them, and the couch view
then shows a clean, marked, AI-made couch with no service running. Its evidence is pictures and a proxy, not photos. Its cost, and
that of the first guess model it starts from, is paid where the room WAS filmed: against the faithful model the taught guess model is
more than 1 dB worse at 213 of the 1,200 filmed cameras (the start guess model: 228, twelve of them 13 to 14 dB worse). The viewer
never shows a guess on the filmed path, but it blends one in just beside it.

**G7 tried to repair that with more photo steps and failed (section 5e).** Training the damaged cameras' photos harder repairs
those exact poses (+3 dB) and almost nothing beside them (+0.1 dB where the viewer shows the guess), and it wrecks every camera it
skips (3.4 dB lost after one round without its photo). So "213 damaged cameras" is a statement about the trained poses; what the
viewer shows beside the path is a haze seen in screenshots, which no number here measures against a photo.

**G2b measured what the viewer actually SHOWS beside the path with repaint on rest (section 4b).** Blended by the reliability value,
as the viewer did, the repaint made the shown picture 0.39 dB worse than the plain picture at the 112 held-out gap views (the repaint
alone: 1.96 dB worse) and 0.58 dB worse than the guess layer without it. By a rule fixed before the data the viewer now repaints only
where the faithful model has no say (reliability 0). The repaint helps where the plain picture is poor (below about 24 dB: better at
14 of 15 views) and hurts where it is good, and the reliability value, computed from the camera position alone, cannot tell the two
apart. At one far view the repaint scored higher than the smear while the real wall clock was gone from it.

**G2c looked for a switch that reads the picture instead (section 4c).** How much the repaint changes the picture it is given
(the mean change of the colours, of 255) separates the views where the repaint ends closer to the photo from those where it ends
farther (area under the curve 0.94; the camera position: 0.61). A gate on it, fitted on other time blocks, beats "always repaint
where the reliability is 0" by 0.25 dB at the 199 such views of the fold, nearly all there is to win (0.27 dB); most of that comes
from 24 views in gaps of the filmed path where the picture was fine already, and on the 175 off-path views alone the gate is not
better. The gate is built on a branch and NOT in the viewer: the browser's own measure reads about 1.7 of 255 higher than the batch
route the line was fitted on, and at the owner's couch view on the taught bundle the gate withholds a repaint that looks crisper
to the eye, where no photo can settle it.

**G2d measured where that mismatch comes from (section 4d).** The repaint service gives exactly what the batch tool gave
(0.00000 apart); the browser's own picture is what differs (softer, a little brighter), and the repaint changes it by 0.9 of 255
more on average (0.7 near the filmed path, 1.6 far from it). In the browser's units the line is 7.77, and 55 of 56 paired readings
fall on the same side as in the batch route. From a 1280-wide window up the reading does not depend on the window; at 1024 wide it
is 0.54 higher, which broke a bound set in advance, so the gate stays out of the viewer for one more step.

**G2e confirmed the line on decisions and the gate is in the viewer (section 4e).** At two window sizes not measured before
(1600 and 3840 wide), every view the gate exists for stayed below the line and every clearly smeared view stayed above it (30 of
30 and 12 of 12); 34 and 33 of 34 readings fell on the same side as at 1280 wide. Since 14 November the viewer shows a repaint of a resting
view only if it changes the picture by at least 7.77 of 255, and only inside a stated domain: near the filmed path (kappa up to
0.373, the range the fold tested) and in a window at least 1280 wide. Everywhere else it repaints as before. It is a small gain on
one fold (+0.245 dB), and it was never tested against photos on a model taught on repaints.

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
- Repaint on rest (`&repaint=1`, section 4) is asked for and shown only where `r = 0` since 14 November (section 4b). In the band
  `0 < r < 1` the layer shows the guess model and the readout says "not used this close to the filmed path". `&repaint=band` keeps the
  first rule (any `r < 1`) for comparison.
- Since section 4e a repaint is shown only if it changes the picture by at least 7.77 of 255, inside a stated domain (near the filmed path:
  kappa up to 0.373; window at least 1280 wide). Outside it, and with `&repaint_min=0`, every repaint is shown. `&repaint_min=X` moves the line.
- **Which file and which precision the guess is read with** (X41 step 3, 16 November). The guess mesh is read the way the faithful mesh was
  read: the same kind of file (`scene.json`'s `file` when it names one, otherwise `scene.ply` when the faithful mesh came from `scene.ply` and
  the guess bundle has one, else `scene.spz`) and the same `extSplats` setting. From the parity work of 15 November until this fix the
  faithful mesh was read from `scene.ply` with `extSplats` and every guess from `scene.spz` without: the faithful model's OWN pieces shown as a
  guess then read 46 and 55 % "AI-generated" on the default bundle and speckled the constructed ceiling; with the fix they read 0, exactly
  (`tools/shot_guess.mjs`, checks `selfRaw`, `fileRule`, `fileKinds`; fixtures by `tools/guess_fixtures_self.py`). The file accounts for most of
  it; the precision alone leaves 1.5 of 255 and a share of 2 to 4 %. Every AI-made share read in the browser on 15 and 16 November before the
  fix is too high (1 to 12 points on the taught guesses measured). When the kinds still differ (a bundle that names the other kind, or has no
  `scene.ply`) the readout says so on its own line. An identity fixture is the do-nothing arm of this layer: run it first.
- Link: `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`
  (the owner's couch view; add `&repaint=1` for G2).
- Since G6 (section 5d) the bundle to open is the taught one, `guess=owner_room4_guess_taught`:
  `http://localhost:5391/?bundle=owner_room4_all3&guess=owner_room4_guess_taught&tidy=0&fov=photo&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf`.
  `owner_room4_guess` (G1, the start) and `owner_room4_guess_route` (G3, the pilot) stay linked for comparison.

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
Since section 4b the request is made only where the reliability is 0; the live check and the numbers below were taken with the first
rule (any reliability below 1).

**Why no reference photo:** at far views the reference mode copies objects from the reference into the picture (an appliance on the
clock wall; `runs/guess/owner_room4/diag/sheet_yesterday_perframe_same6.jpg`).

**Known answer K-S1:** the service returns the batch tool's picture exactly (largest difference 0/255) in 1,263 ms per picture.

**Pictures looked at** (`runs/guess/owner_room4/diag/couch_repaint/sheet_couch_repaint.jpg`, the couch walk at 10 / 30 / 47 degrees and
the couch view): the repaint of either F or G turns the streaky mass into a clean brown sectional with the box, the cushions, the desk
and both monitors recognisable; a glare patch and glassy streaks survive at the right edge. No photo exists from those positions:
clean is not the same as correct, and seams, cushions and small objects are invented.

**Status:** merged on 14 November after independent review and a second, independent verification of the fixes (all three: MERGE):
service `tools/guess_repaint_server.py` + `tools/guess_repaint.sh` (613f072), scoring scripts `tools/guess_repaint_eval.py` (90f71d9),
viewer hook in `viewer/src/guess.ts` (`?repaint=1`, key R; 46b1bc2). On the merged tree 151 guess tests passed and `tsc` is clean.

**Live check with the real service** (14:46 to 14:49, `runs/guess/owner_room4/shots_real_repaint/`, sheet looked at): the service was
started as a job of the GPU queue (164 s in all). At the couch view (reliability 0.00) the repaint replaced the picture 818 ms after
the camera stopped (707 ms inside the service), 93 % of the view was striped as AI-generated, 56.9 fps; 12 camera spacings off the
path (reliability 0.84) the repaint was shown with 1 % marked; 3 spacings off the path and on a filmed camera nothing was sent
("nothing to repaint here"). The default link made no request and drew at 58.5 fps. Four requests, no error. Seen, not fixed: toggling
only the marking sends the same picture again (one wasted 0.7 s request).

**Measured on fold leave4** (jobs `repaint_render`, `repaint_difix`, `repaint_import`, `repaint_score`, `repaint_report` under
`runs/guess/owner_room4/jobs/`; 989 GPU-seconds; prediction written 12:53 before data). The repaint of the guess model's picture at
all 398 test cameras was scored as a file arm by the frozen evaluator.

| Views | PSNR raw | PSNR colour-fitted | LPIPS colour-fitted | LPIPS raw |
|---|---|---|---|---|
| 200 off the path, against the plain model | +0.115 dB [-0.080, +0.289] | +0.781 dB [+0.431, +1.122] | -0.0136 | -0.0243 |
| the same, against the guess model G1 | +0.069 dB [-0.178, +0.261] | +0.418 dB [+0.140, +0.684] | -0.0059 | -0.0150 |
| 112 gap views (holes in the filmed path) | -1.955 dB [-2.961, -1.353] | -1.724 dB | +0.0244 | +0.0241 |
| 86 on the path (never shown) | -4.918 dB [-5.453, -4.419] | -3.947 dB | +0.0324 | +0.0347 |

- **The report printed NO READING by its own rule, and the rule was left alone.** Its known answer for the file route (the guess
  model's picture saved as an 8-bit file must score like the live model) passed on PSNR (mean absolute difference 0.006 to 0.007 dB)
  and missed on LPIPS: 0.0022 to 0.0026 mean absolute per view against a tolerance of 0.002. The signed shift on the off-path mean
  is +0.0001 to +0.0004 LPIPS. The table is therefore descriptive. The other known answers passed (nulls identical to the earlier
  run, the guess model re-scored exactly, the resize alone changes nothing, the service equals the batch tool).
- **Flag (a) is raised:** the colour-fitted LPIPS gain (-0.0136) is short of the -0.015 line fixed before data, so by that line
  the switch stays an experiment; the PSNR half of the flag is not raised. Predictions: colour-fitted and raw PSNR and the marked
  share (73.9 %) inside; LPIPS outside on the coded metric; on-path worse than predicted (-4.9 dB against -1.5 to -4.5).
- **Where it hurts:** wherever the plain model is already good. 72 of the 112 gap views have reliability below 1, so the viewer
  would blend some repaint in there although the repaint alone is about 2 dB worse; the blended picture was not scored here
  (scored in section 4b: -0.394 dB, and the viewer no longer repaints there).
- **Sheet looked at** (`runs/guess/owner_room4/jobs/repaint_report/report/sheet.jpg`): at four far views the smear and the black
  void become a clean kitchen and dining room with cabinets, windows and the island where the photo has them; the wall clock and
  the wall decals are gone, the table is purple, and the repaint of the FAITHFUL picture invents a dark hood-like object at two
  views. At two near-path views every column matches the photo.

## 4b. G2b: what the viewer SHOWS beside the path with repaint on rest (measured on fold leave4; the viewer now repaints only where the reliability is 0)

**Question.** Section 4 scored the repaint alone at the 112 gap views (-1.955 dB). The viewer never showed the repaint alone there: it
showed `r F + (1 - r) P`. That shown picture had not been scored.

**Design** (`.pq/pq-20261114-guess/DESIGN_G2B.md`, written 17:40 on 14 November, before any blended picture existed): four file arms
built from the stored pictures of section 4, no new render and no photo read: the plain picture F · the guess blend `r F + (1 - r) G` ·
the repaint blend `r F + (1 - r) P` (the viewer's rule until then) · a candidate, "repaint only where r = 0" (P where r = 0, the guess
blend elsewhere). Scored by the frozen evaluator at the 112 gap views (r = 1 at 40 of them, between 0 and 1 at 48, 0 at 24) and at
the 25 off-path views with r between 0 and 1. Rule fixed before data: change the viewer to the candidate if, on the 73 views it
alters, it beats the repaint blend in raw PSNR with a block-bootstrap interval above 0 and its colour-fitted LPIPS interval is not
wholly above 0. One deviation: scored on the GPU (one queue job, 215 s), not on the CPU as written (about 20 s per view there). Known
answers passed: the plain picture as a file against the stored live arm 0.0155 dB (limit 0.02); the four arms identical where r = 1;
the repaint blend where r = 0 equal to section 4's stored repaint (0.00000 dB).

| Compared (mean of paired per-view differences [block bootstrap 95 %]) | Views | PSNR raw | PSNR colour-fitted | LPIPS colour-fitted |
|---|---|---|---|---|
| repaint blend (shown until 14 November) against the plain picture | 112 gap | -0.394 dB [-0.796, -0.014] | -0.174 dB [-0.426, +0.005] | +0.0017 [+0.0003, +0.0041] |
| guess blend, no repaint, against the plain picture | 112 gap | +0.182 dB [-0.055, +0.363] | +0.213 dB [-0.025, +0.398] | -0.0030 [-0.0042, -0.0009] |
| repaint blended in against not blended in | 112 gap | -0.576 dB [-1.033, -0.129] | -0.387 dB [-0.677, -0.194] | +0.0047 [+0.0028, +0.0064] |
| candidate against the repaint blend | 48 gap, 0 < r < 1 | +0.602 dB [+0.144, +1.162] | +0.573 dB [+0.400, +0.807] | -0.0063 [-0.0081, -0.0048] |
| candidate against the repaint blend | 25 off-path, 0 < r < 1 (two time blocks) | -0.129 dB [-0.445, -0.050] | -0.260 dB [-0.865, -0.109] | +0.0179 [+0.0164, +0.0241] |
| **candidate against the repaint blend (the rule)** | **73 changed** | **+0.351 dB [+0.014, +0.963]** | +0.288 dB [-0.022, +0.660] | +0.0020 [-0.0066, +0.0108] |
| repaint against the guess model where r = 0 (no rule attached) | 24 gap | -1.485 dB [-3.180, -1.196] | -0.658 dB [-2.787, -0.313] | +0.0094 [+0.0065, +0.0246] |

Levels at the 112 gap views (PSNR raw / colour-fitted / LPIPS): plain 30.26 / 31.16 / 0.2011 · guess blend 30.44 / 31.38 / 0.1982 ·
repaint blend 29.86 / 30.99 / 0.2029 · candidate 30.12 / 31.23 / 0.2002. Predictions written before data: six of eight inside; outside
were the LPIPS cost of the repaint blend at gap views (+0.0017 against a predicted +0.005 to +0.02) and the 24 gap views at r = 0
(-1.007 dB against the plain picture, predicted -3.5 to -1.5): the blend hurts less than predicted.

- **What the viewer showed was 0.4 dB worse than the plain picture, not 2 dB.** The blend by reliability takes most of the repaint's
  harm away. The guess layer without the repaint is not worse than the plain picture there (+0.182 dB).
- **The rule fired, narrowly.** +0.351 dB with a lower bound of +0.014 dB. Looked for afterwards (`robust.txt`, post hoc, the rule is
  not re-decided): the lower bound stays above 0 with each of 20 other bootstrap seeds (+0.002 to +0.032) and with 200,000 resamples
  (+0.015), and leaving out any one time block keeps the mean between +0.26 and +0.52 dB. But the median difference is -0.010 dB and
  the candidate is better at only 31 of the 73 views: a minority of views with large gains carries the mean.
- **The two groups inside the 73 disagree.** At the 48 gap views the candidate wins on all three measures; at the 25 off-path views
  the repaint blend wins on all three (the design's predicted ranges already had that group at or below zero: raw -0.3 to +0.1 dB,
  colour-fitted -0.6 to 0; the rule pooled the two all the same). The gap views lie ALONG the filmed path with trained cameras
  on both sides, and the plain model scores 30.28 dB there; the off-path views lie beside it and the plain model scores 22.71 dB, in
  the same reliability band (kappa 0.025 to 0.075). In the whole-room viewer every filmed camera is trained, so a view with
  reliability below 1 is always beside the path and never in a gap: the smaller group is the closer stand-in for it. The pooled rule
  was applied as written; this is its weak point.
- **What separates help from harm is how good the plain picture already is.** The repaint's effect per view (97 views: the 73 and
  the 24 gap views at r = 0) by the plain model's raw PSNR at the view: below 24 dB (15 views) +0.296 dB, LPIPS -0.0211, better at
  14 of 15 · 24 to 27 dB (17 views) -0.395 dB · 27 to 29 dB (21) -0.962 dB · 29 to 31 dB (25) -0.744 dB · above 31 dB (19) -1.064 dB.
  The reliability value is computed from the camera position and does not know this. At the 24 gap views where it is 0 the plain
  model still scores 27.84 dB, and the repaint, which the new rule still shows there, is 1.485 dB worse than the guess model.
- **Pictures looked at** (`runs/guess/owner_room4/g2b_blend/sheet_gap.jpg`, `sheet_zoom.jpg`): at thumbnail size the arms look
  alike. In native-pixel crops of two gap views of the kitchen island (plain 31.46 dB, guess blend 32.95, repaint blend 29.82) the
  repaint adds error along nearly every object edge and nothing the eye catches at once. At the off-path view frame_01369
  (reliability 0.02; plain 16.83 dB, guess blend 17.09, repaint blend 17.62) the plain and guess pictures are a smear with faint
  traces of the wall clock; the repaint blend is a clean wall with window and plant in which the clock is gone and a small wall plate
  that is not in the photo is painted. It scores higher. A higher score there is a cleaner picture, not a truer one.
- **Viewer change** (`viewer/src/guess.ts`): with `&repaint=1` a repaint is asked for and shown only where the reliability is 0; in
  the band the readout says "AI repaint: on, not used this close to the filmed path (showing the guess model)"; `&repaint=band` keeps
  the first rule for comparison. Browser check with the real bundles and the service's own fake mode, expectations written before
  the first run (`.pq/pq-20261114-guess/steps/G2B_scratch/t_g2b.mjs`): 9 of 24 checks on the viewer before the change (a request after
  rest at reliability 0.13, 0.013 and 0.98), 25 of 25 after it: in the band no request in 9 s at rest and the shown picture equal to
  the picture with the repaint switched off (0 of 255; the do-nothing pair 0 of 255); at reliability 0 one request and the repaint
  shown; reliability pinned at 0.000001: dropped, no request; on a filmed camera nothing. Screenshot looked at.
- **Independent review** (a fresh reviewer with its own code; `.pq/pq-20261114-guess/steps/REVIEW_G2B.md`): PASS-WITH-FIXES, then MERGE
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

## 4c. G2c: a repaint gate that reads the picture, not the camera position (measured on fold leave4; built on a branch, NOT merged)

**Question.** Section 4b ended on a switch that cannot tell: the repaint helps where the guess picture is poor and hurts where it is
good, and the reliability value is computed from the camera position alone. Is there a quantity the viewer can compute without a
photo that tells the two apart, and does a gate on it beat the rule of section 4b on views it was not fitted on?

**Design and rule, written before any value** (`.pq/pq-20261114-guess/DESIGN_G2C.md`, 18:20 to 18:21 with one amendment; not in
git, so only file times show the order: design 18:21, first result 18:23). The 199 test views of fold leave4 with reliability 0
(175 off-path in 6 time blocks, 24 in gaps of the filmed path in 3), pictures and scores already on disk; no GPU. The quantity:
**mean |P - G|**, the mean change of the 8-bit colours between the repaint P and the guess picture G it was made from, of 255.
Beside it: mean |G - F| (guess picture against faithful picture), the position value kappa, and a null (the first quantity
shuffled among the views). The gate "show the repaint only if the quantity is at least t" was fitted for each time block on the
other eight and applied to that block. Rule: build the gate only if it beats today's rule (raw PSNR interval above 0, LPIPS and
colour-fitted PSNR not wholly worse) AND beats "never repaint" AND the null does not win. Three known answers held (the two score
roots agree to 0.00000 dB; the stored aggregates of section 4 come out again; the fitting code reaches the oracle when handed the
true effect and gains nothing from the shuffled quantity, -0.111 dB [-0.164, -0.051]); a fourth failed and, as the amendment had
fixed, took its quantity (the marked share) out of the report.

**Result** (`runs/guess/owner_room4/g2c_gate/verdict.txt`; against today's rule; block bootstrap, 95 %):

| rule where the reliability is 0 | raw PSNR | colour-fitted PSNR | LPIPS (lower is better) |
|---|---|---|---|
| never repaint | +0.092 dB [-0.164, +0.583] | -0.326 dB [-0.592, +0.071] | +0.0039 [-0.0040, +0.0111] |
| **gate on the repaint's change**, out of sample | **+0.245 dB [+0.051, +0.640]** | +0.014 dB [-0.121, +0.229] | -0.0000 [-0.0037, +0.0048] |
| gate on guess-against-faithful, out of sample | +0.244 dB [+0.052, +0.641] | +0.069 dB [-0.010, +0.255] | +0.0010 [-0.0023, +0.0054] |
| gate on the camera position (kappa), out of sample | +0.122 dB [-0.083, +0.507] | -0.164 dB [-0.341, +0.124] | +0.0045 [-0.0004, +0.0096] |
| oracle (per view the better of the two pictures) | +0.266 dB [+0.076, +0.657] | +0.046 dB [-0.043, +0.235] | -0.0005 [-0.0039, +0.0040] |

- The repaint is closer to the photo than the guess picture at 122 of 199 views: 122 of the 175 off-path views and none of the 24
  gap views. The change it makes: 4.29 to 5.02 of 255 at the gap views, 4.96 to 12.52 at the off-path views (median 10.13); a
  resize alone gives 0.15 to 0.19. Area under the curve for "the repaint is closer" 0.943 (the position value: 0.608).
- The gate withholds the repaint at 84 of 199 views (all 24 gap views, 60 of the 175 off-path views). Its line came out at 6.79 in
  7 of the 9 fits (6.76 and 8.50 in the other two). Against "never repaint" it is +0.340 dB [+0.076, +0.595] colour-fitted.
  **The rule fired:** "where the reliability is 0, show the repaint only if it changes the picture by at least 6.79 of 255".
- Predictions: 10 of 13 inside; the quantity separates better than predicted (0.943 against 0.60 to 0.80) and the ceiling is lower
  (+0.266 dB against +0.5 to +1.0).

**What the gain is made of** (post hoc, `g2c_gate/robust.txt`).
- Almost all of it is the 24 gap views: there the repaint is 1.485 dB worse than a guess picture that already scores 28.32 dB.
- At the 60 off-path views it withholds, the repaint is 0.219 dB worse in raw PSNR and BETTER by the other two measures
  (colour-fitted +0.215 dB, LPIPS -0.0036). On the 175 off-path views alone the gate is not better than today's rule: +0.075 dB
  [-0.002, +0.229] raw, -0.074 dB [-0.200, +0.004] colour-fitted.
- The quantity tells "closer in PSNR" (0.943 raw, 0.881 colour-fitted) and does not tell "closer in LPIPS" (0.528).
- It survived what was thrown at it: 20 bootstrap seeds (lower bound +0.043 to +0.052), each time block left out (+0.139 to
  +0.307), any fixed line from 6.5 to 9.0 (+0.24 to +0.26 in sample; 5.0 gives +0.172), and the independent review's harsher fit
  without a block's neighbours (+0.239 dB [+0.042, +0.644]). The review (`.pq/pq-20261114-guess/steps/REVIEW_G2C.md`,
  PASS-WITH-FIXES) reproduced every number with its own code and called it a narrow win made mostly of the gap views.

**Pictures looked at** (`runs/guess/owner_room4/g2c_gate/sheet_gate.jpg`, the three lowest and the three highest changes, chosen
by rule). Lowest, gap views at the kitchen island: the four pictures look alike and the repaint scores 3.1 to 3.2 dB below the
guess picture. Highest, off-path: the guess picture is a smear and the repaint is a clean room that is not this room (a purple
table, another floor), scoring +0.21 to +0.26 dB higher. The number rewards "less smeared", not "true".

**In the viewer: built, checked, not merged** (branch `guess-repaint-gate` 3cf703f, `viewer/src/guess.ts`). The answer is shown only
if it changes the posted picture by at least 6.79; otherwise the guess model stays and the readout says "AI repaint not shown: it
would change this picture by only X of 255 (shown from 6.79 up; showing the guess model)"; `&repaint_min=X` moves the line (0 = no
gate). Browser check with the service's fake modes: 6 of 20 before the change, 20 of 20 on the branch. With the REAL service
(one queue job, 71 s; predictions written first):

| bundle | view | change the browser measured | gate | predicted |
|---|---|---|---|---|
| start (`owner_room4_guess`) | the couch view | 12.12 | shown | 8.5 to 12.5: inside |
| start | beside frame_00440 | 5.47 | withheld | 4.0 to 5.6: inside |
| taught (`owner_room4_guess_taught`) | the couch view | 6.48 | withheld | 4.0 to 5.6: OUTSIDE, same side |
| taught | beside frame_00440 | 5.75 | withheld | 4.0 to 5.6: just outside |

**Why it is not merged.**
- **The browser reads higher than the batch route.** At the couch view the batch route (section 5d) gave 10.42 for the start bundle
  and 4.74 for the taught one; the browser gives 12.12 and 6.48: +1.70 and +1.74. Both routes compare lossless pictures at
  the service's work size, so the difference is most likely in the picture the browser draws (its renderer against the trainer's):
  read from the code, not tested. The line was fitted in the batch route's units. In the browser it would sit near 5.1 in those
  units, and the gap views it exists for (4.29 to 5.02) would stay below it by less than 0.1 at the top of their range (still withheld, with no margin left). Two pairs at one pose are not a
  conversion.
- **At the owner's couch view the picture and the gate disagree.** On the taught bundle the gate withholds the repaint; with the
  gate off the repaint is the crisper picture (cleaner cushions, a straighter table edge; two screenshots looked at side by
  side). No photo exists there. The taught model was trained on repaints, so a fresh repaint changes it little for a reason that
  has nothing to do with being right, and the fold has no taught model to test the gate on.

The viewer on main is unchanged: with `&repaint=1` it repaints the resting view wherever the reliability is 0. Next: the same
views through both routes, the conversion rule fixed before the data, then merge with the converted line or drop the gate.

## 4d. G2d: the gate's line in the browser's own units (measured; the small-window check failed, so still NOT merged)

**Question.** Section 4c stopped at a mismatch: at one view the browser read about 1.7 of 255 more than the batch route the line was
fitted on. What browser reading corresponds to the line 6.791, how tightly, and does it depend on the window?

**Design and rule, before any value** (`.pq/pq-20261114-guess/DESIGN_G2D.md`, 18:56; not in git). One session of the real repaint
service (178 GPU-seconds); the batch side was already stored. Merge with the converted line only if (1) the service reproduces
stored batch values, (2) the fold's own pictures read the same through the service, (3) browser against stored value is a tight line
(at least 40 pairs, residual SD at most 0.59, the two bundles alike), and (4) at three other window sizes the reading stays within
0.30 on average. In the same file, before any value: **the gate may withhold only where kappa <= 0.373**, the largest value among
the 199 fold views it was tested on; beyond that (the couch view: 0.697) the viewer keeps repainting. That amendment was prompted by
section 4c's couch observation, so it is post hoc with respect to section 4c.

| step | what was compared | result | rule |
|---|---|---|---|
| 1 | service against six stored renders | 0.00000 apart, the stored repaint reproduced exactly | holds |
| 2 | the fold's 40 pictures through the service | -0.0031 on average, residual SD 0.0037 | holds |
| 3 | browser against stored value, 56 pairs at G6's check stations | browser reads +0.931 more (SD 0.516); w = 0.557 + 1.063 b, residual SD 0.503; start +0.942, taught +0.920 | holds |
| 4 | window 1920 / 2560 / 1024 wide against 1280, 11 stations | -0.052 / +0.102 / **+0.539** (mean \|difference\| 0.137 / 0.164 / **0.539**, bound 0.30) | **fails at 1024** |

- **The line in the browser's units is 7.77.** 55 of 56 pairs fall on the same side of the two lines.
- The service is the batch route and is deterministic; the whole difference is the picture the browser draws. Looked at
  (`runs/guess/owner_room4/g2d_calib/sheet_crops.png`, the stored render beside what the browser posted at three window sizes): the
  same view, softer and a little brighter in the browser, framed a few pixels differently.
- At a window of 1024 x 576 the viewer posts the picture as drawn; at larger windows it posts an area average, which the repaint
  changes less. From 1280 wide up the reading is the same.
- Predictions: 11 of 17 inside. The browser's offset is smaller than predicted (+0.93 against +1.2 to +2.2): the couch view, the one
  place I had extrapolated from, sits near the top of the offsets (+1.69 and +1.74).

**Post hoc, no rule attached.** No station changes side of the line at any window size (0 of 11 at each). The 26 pairs at or below the
highest gap view read 4.53 to 6.95 (room to the line: 0.82); the 10 pairs at 8.0 or more read 8.88 to 12.29. Inside the
gate's scope the offset is +0.72 and a line fitted there alone would be 7.42; beyond it +1.55. So the bound of step 4 was tighter
than the decision needs. It was set before the data and is not loosened after it: the gate is not merged in this step.

**Next:** one confirmation on readings not yet taken, judged on decisions (the side of the line), then merge with the line 7.77 and
a stated domain (kappa <= 0.373, a drawing buffer at least 1.25 times the service's work size), or drop the gate.

## 4e. G2e: the confirmation on decisions, and the gate in the viewer (merged, main 6ebc94b)

**Design and rule, before any reading** (`.pq/pq-20261114-guess/DESIGN_G2E.md`). The gate as merged: line 7.77; it may withhold a
repaint only where kappa <= 0.373 AND the drawing buffer's long side is at least 1.25 times the service's work size (1280 for 1024);
outside that domain the viewer repaints as before and says nothing about a gate. Confirmation: both bundles at the 17 stations with
a reading that section 4d's window check had not used, at 1600 x 900 and 3840 x 2160, judged on the side of the line: D1 views the
gate exists for (stored value at or below 5.02) stay below · D2 clearly smeared views (9.0 or more) stay at or above · D3 at least
31 of 34 on the same side as at 1280 wide. Any failure would have dropped the gate.

| window | D1 | D2 | D3 | reading against 1280 wide |
|---|---|---|---|---|
| 1600 x 900 | 15 of 15 | 6 of 6 | 34 of 34 | mean -0.029, mean \|difference\| 0.066 |
| 3840 x 2160 | 15 of 15 | 6 of 6 | 33 of 34 | mean +0.324, mean \|difference\| 0.399 |

- **The rule holds.** The one change of side lies outside the domain (the taught bundle at v1_turn_m, kappa 0.697); inside it all 26
  readings keep their side at both sizes.
- **3840 wide runs about 0.3 high** (predicted: at most 0.25 apart; one reading moved by +2.24). The highest reading of a view the gate
  exists for is 7.33 there, 7.01 inside the domain (line 7.77). On a denser display such a view could cross the line; the viewer
  would then show the repaint, as it did before the gate.
- **In the viewer** (`viewer/src/guess.ts`): with `&repaint=1`, where the reliability is 0, the answer is shown only if it changes the
  posted picture by at least 7.77; otherwise the guess model stays and the readout says "AI repaint not shown: it would change this
  picture by only X of 255 (shown from 7.77 up; showing the guess model)". Outside the domain, with `&repaint_min=0` and with
  `&repaint=band` there is no gate. `&repaint_min=X` moves the line.
- **Checked:** the browser check with a stand-in service 10 of 21 before the change and 21 of 21 after, written by an executor
  that did not design the rule; an independent review (MERGE: numbers recomputed with its own code, its own probes of the cases the
  check left out); the merge protocol; the same check on the live viewer after the merge, 21 of 21; a screenshot of the live viewer
  holding a repaint back beside the filmed path, looked at.

**What must be said with this gate.** Its line is a linear conversion (residual SD 0.50) of a line fitted on one fold of one room
with the first kind of guess model, where it was worth +0.245 dB [+0.051, +0.640], mostly at 24 views in gaps of the filmed path;
on off-path views alone it was not better than repainting always. It acts only inside its domain. It was read at 1280, 1600 and
3840 wide at pixel ratio 1 and one aspect. The stations that fitted the line were used again for the confirmation. Nothing was
checked against photos on the taught bundle. The kappa scope was added after section 4c's couch observation.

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

## 5c. G5: does the route gain survive without knowing where the test cameras are? (measured, fold leave4: no)

**Question.** G4's routes ended at the left-out clip's camera positions. A viewer cannot know in advance where it will be asked to
look. G5 draws the routes blind: by rule and seed from the 344 TRAINING cameras alone (`.pq/pq-20261114-guess/DESIGN_G5.md`, fixed
14:38 before any G5 file existed). No held-out pose, name or photo is used before the models exist.

**Rule.** From every Nth training camera one target: move 0.2 to 0.7 units in a random horizontal direction, up or down by at most
0.1, turn by -60, -40, -20, +20, +40 or +60 degrees, pitch by at most 10 degrees; keep it only if the straight route to it stays in
free space by the parent model's depth (up to five redraws). Three rounds as G4 (render, repaint without reference, fine-tune).
Two arms: `genA` every 9th camera, seed 0 (37 routes, 111 repaints: G4's budget); `genB` every 2nd, seed 1 (168 routes, 504 repaints).

**Independent review before the chain** (`.pq/pq-20261114-guess/steps/REVIEW_G5.md`): leak audit clean; all 317 draws replayed from
the seeds with independent code, 615 poses equal to 4e-15. One blocker, in the report only (it would have refused after the GPU
work), and three smaller points: all fixed before any render existed, none touching poses or training; the job refuses poses other
than the reviewed ones. Two things the review made known before data, both written down then: the move range was chosen knowing
how far this fold's held-out cameras sit from the training cameras (a soft leak), and the free-space test keeps the blind cameras
AWAY from where the left-out clip stood (8 of 200 held-out views have a `genB` camera within 0.10 units; 39 expected without that test).

**Result** (`runs/guess/owner_room4/g5_generic/report/`; chain 691 GPU-seconds, scoring 551; frozen evaluator; the plain model's rows
reproduce the earlier runs exactly; G4's table recomputed from its own scores: difference 0.0). Against the plain model:

| Arm | 200 off-path views: PSNR raw | colour-fitted | LPIPS | 69 FAR-interior views: raw / colour-fitted / LPIPS | on the path, raw |
|---|---|---|---|---|---|
| `genA` (111 repaints, blind) | -0.319 dB [-0.503, -0.181] | +0.333 dB [+0.061, +0.534] | -0.0099 | -0.585 / +0.244 / -0.0118 | -0.259 dB |
| `genB` (504 repaints, blind) | -0.289 dB [-0.473, -0.070] | +0.245 dB [+0.109, +0.339] | -0.0109 | -0.501 / +0.162 / -0.0119 | -0.261 dB |
| G4 `route` (114 repaints, aimed; pose-leaky) | -0.257 dB [-0.619, +0.072] | +0.970 dB [+0.474, +1.366] | -0.0374 | -0.326 / +0.879 / -0.0341 | -0.097 dB |
| G1 (near the path) | +0.046 dB [-0.056, +0.157] | +0.362 dB [+0.192, +0.463] | -0.0077 | | -0.188 dB |

- **Predictions:** for `genB` LPIPS (-0.015 to -0.035) and colour-fitted PSNR (+0.4 to +0.9) both missed on the low side; for
  `genA` LPIPS and colour-fitted PSNR were inside, raw PSNR was 0.02 dB below its range. The hypothesis (the gain comes from cameras
  that turn and move far enough, and grows with the number of repaints) is not supported.
- **Flags raised:** (a) `genB`'s LPIPS gain is not below a third of G4's far-view figure (-0.0109 against -0.011): blind coverage
  at this budget does not carry the route gain. (c) 4.5 times the repaints bought -0.0010 LPIPS and -0.09 dB: nothing.
- **Sheet looked at** (`runs/guess/owner_room4/g5_generic/report/sheet.jpg`, G4's five views): both blind models look like the plain
  model with the black void filled grey and the haze a little smoother; the clean wall, window and table of G4's aimed model do
  not appear. Number and picture agree.
- **Reading.** Blind route models are no closer to the photos than the first guess model, and 0.3 dB worse in raw colour. G4's
  gain needed virtual cameras at or beside the views that were then looked at. Written before data: this result cannot tell
  "blind poses fail because they are blind" from "the free-space test keeps them out of the unfilmed region". **Decision:** no
  blind whole-room route bundle is built; the two forms the measurements support are guesses made for the view being looked at.

## 5d. G6: teach the views you save (a tool; pictures, a proxy and a damage check, because no photo exists there)

**Question.** G3 taught one hand-made walk, G4 measured the recipe (it helps when routes are aimed at the views that are then looked
at), G5 showed blind routes do not carry the gain. G6 asks whether the recipe can be driven by nothing but the pose text the viewer
writes with key P, for several views at once, into ONE whole-room guess model (`.pq/pq-20261114-guess/DESIGN_G6.md`, written 15:55
before any G6 render existed; Amendment 1 at 16:24, also before any render). No photo exists at a saved view, so G6 cannot say
"closer to the room": that stays G4's measurement.

**Tool** (`afterframe/guess/teach.py`, `tools/guess_teach.sh`, 25 CPU tests in `tests/test_guess_teach.py`; main d2ec5c7).
- Saved view to camera: the viewer's own formula (known answer: both saved views reproduce the viewing direction the viewer
  recorded to 4 decimals). Subject point = position + viewing direction x the faithful model's median depth there.
- Anchor = the nearest filmed camera that has the subject point in its picture, at most twice as far as the nearest filmed camera;
  otherwise the nearest one. Route = the straight segment from the anchor to the saved view, cut into stations that are each aimed
  at the subject; the last station is the saved view.
- Three rounds as in G3 to G5, nothing tuned: render the round's stations from the previous model, repaint them without a
  reference, fine-tune 2,000 steps on the photos plus all repaints so far (weight 0.5, every third step). Start = the whole-room
  guess model of G1.
- A view where the viewer shows the filmed picture anyway (reliability 0.9 or more) is not taught. Never trained, kept for
  checking: five route midpoints and four poses around each saved view (5 % of the subject depth to each side, 15 degrees of yaw).
- A name belongs to one views file and one set of settings: a rerun with others is refused. Output only under `runs/guess/`.

**Independent review before any GPU time** (three reviews, `.pq/pq-20261114-guess/steps/REVIEW_G6_geometry.md`,
`REVIEW_G6_process.md`, `REVIEW_G6_round2.md`). The camera maths was confirmed by a reviewer's own copy of the viewer code. One real
design fault was found on the real cameras, with no picture made: the anchor rule taken from G4 (viewing direction within 60
degrees) would have started the couch route 6.98 units away; Amendment 1 replaced it by the rule above. A guard that would have
accepted another chain's folder was fixed. Predictions and flags were not touched.

**Views.** V1 is the owner's couch view (135.8 camera spacings off the path). V2, the other view saved on this bundle, stands on a
filmed camera and was skipped by the rule, as expected. Two RULE-MADE views filled up to three: a step back of 0.75 units from
frame_01001 (45.0 spacings off the path) and from frame_00701 (12.3 spacings off, reliability 0.10). The planned 1.5-unit step
failed the free-space reading at both cameras, so these two are easy views: they test "does teaching harm a view that was fine",
not "does it rescue a far view". The only hard view is the couch.

**Result** (`runs/guess/owner_room4/teach/g6/result.json`, `verdict.json`; one queue job, 508 GPU-seconds, peak 10.4 GB; 48 training
repaints, 90 check repaints). The proxy is the mean change (of 255) a fresh repaint makes to the model's own picture:

| View | Route | Proxy at the saved view: faithful / start guess / TAUGHT | Against start | Never-trained route midpoints below start | Poses around the view below start |
|---|---|---|---|---|---|
| v1 couch (owner-saved) | anchor frame_00541, 2.91 units, 30 stations 6.6 spacings apart | 10.85 / 10.42 / **4.74** | -54.5 % | 5 of 5 | 4 of 4 |
| v3 step back from frame_01001 (rule-made) | anchor frame_00992, 0.66 units, 12 stations 3.8 apart | 6.87 / 6.33 / 4.36 | -31.0 % | 5 of 5 | 4 of 4 |
| v4 step back from frame_00701 (rule-made) | anchor frame_00652, 0.32 units, 6 stations 3.6 apart | 5.83 / 5.37 / 4.10 | -23.7 % | 5 of 5 | 3 of 4 |

- **The proxy is partly circular.** The taught model was trained on this generator's pictures of these routes, so a low value says
  the model took the generator's picture on, at the trained poses and at the never-trained ones beside them. It says nothing
  about the room.
- **Damage at all 1,200 filmed cameras** (PSNR against the photo, whole picture; these are training cameras, so a damage check and
  not a held-out score). Means: faithful 32.743 dB, start guess 32.256, taught 32.548. Taught against start: mean +0.291 dB,
  median +0.119; 102 / 48 / 9 cameras lose more than 0.5 / 1 / 2 dB (4.0 % over 1 dB), 290 / 93 / 15 gain as much; worst -2.86 dB
  (frame_00401).
- **Post-hoc, not pre-declared: the damage is local.** Of the 48 cameras that lose more than 1 dB, 36 stand within 0.5 units of a
  taught station (248 cameras, mean -0.237 dB, none gains more than 1 dB) and 46 within one unit; beyond one unit 2 of 782 lose.
  24 are beside the couch route, 24 beside v3's, none beside v4's.
- **Post-hoc: against the FAITHFUL model.** The taught model is more than 1 dB worse at 213 filmed cameras (17.8 %), more than 2 dB
  at 52, none more than 5 dB (worst -3.66 dB, frame_00682). The start guess model, the one linked since G1: 228 (19.0 %), 78, and
  13 more than 5 dB. **Twelve consecutive cameras, frame_00438 to 00449, are 13.3 to 14.2 dB worse in the start model** (20.3 dB
  where the faithful model has 34.1); the taught model is back at 34.4 dB there. Those twelve carry 0.140 of the +0.291 dB mean;
  over the other 1,188 cameras the mean is +0.152 dB. A number only: no picture of that stretch has been looked at yet.
- **Predictions (15:55):** proxy at least 25 % below the start model at each taught view: inside at v1 and v3, OUTSIDE at v4
  (-23.7 %). Route midpoints 12 or more of 15: inside (15). Poses around 8 or more of 12: inside (11). Damage: mean between -0.6 and
  0 dB: OUTSIDE, wrong sign (+0.291); at most 5 % over 1 dB: holds (4.0 %); worst camera below -2 dB: holds. Viewer: inside.
- **Flags:** none raised. (a) damage (mean worse than -0.5 dB, or more than 10 % of cameras over 1 dB, both against the start
  model): not raised. (b) a taught view not cleaner than the start model's, by looking: not raised. (c) proxy not lower: not raised.
  The flags were written against the start model; the comparison with the faithful model above was not a flag and is not made one.
- **In the real viewer** (bundle `owner_room4_guess_taught`, 734,058 pieces, provenance 6 rounds / 48 pseudo views, label
  "plausible, unverified"; 1280 x 720, `fov=photo`): the viewer draws at each saved pose the framing the tool rendered. Couch view
  87 % of the picture marked, 50.9 fps; v3 72 %, 53.9 fps; v4 58 %, 53.9 fps. No failed request, no page error, no request to the
  repaint service (not running).
- **Pictures looked at** (`runs/guess/owner_room4/teach/g6/check/sheet_views.jpg`, `sheet_v1_checks.jpg`,
  `runs/guess/owner_room4/g6_teach/shots/sheet_viewer.jpg`, `sheet_couch_g1_g3_g6.jpg`): at the couch view the faithful and the start
  model are a smear with a bright blob; the taught model's own picture is a clean sectional couch with the magazine and the
  patterned cushion, the desk and plant behind, consistent over the nine never-trained poses; the right third is a white haze and
  the floor a dark speckle. v3 and v4 were clean before and stay clean. **G3 and G6 disagree where nobody filmed** (G3 paints a dark
  object right of the chaise, G6 a grey chaise side and a haze): at least one of them is wrong there.

**Reading.** The route recipe runs from the pose text alone: one command, 508 GPU-seconds for three views, and the saved view and
the poses around it show a clean, labelled, AI-made picture with no service running. One hard view only; a proxy and pictures, no
truth. **Decision** (rule fixed before data: no flag raised): `owner_room4_guess_taught` is the guess link. **Open:** a guess model
should not be worse than the faithful model where the room was filmed, and both guess models are, at about one filmed camera in
five. The likely cause is read from the trainer, not tested: every third step is a repaint, so each repaint is visited 14 to 42
times in a round and each photo about once. G7 (section 5e) tested that cause: not supported.

## 5e. G7: can photo steps repair the damage at filmed cameras? (measured: no; the idea is abandoned)

**Looked at first** (`runs/guess/owner_room4/g7_look/`, rows chosen by rule from the damage file; renders equal the file to 0.0000 dB).
At the filmed poses: the first guess model lays a grey veil over the whole picture at frame_00440 (20.06 dB against 34.29); the
taught model has a veil over the ceiling at frame_00401 and a band at the right edge at frame_00682. In the real viewer just beside
the path, where the guess is shown in full: the taught bundle shows a whitish haze beside frame_00401 and frame_00682 (55 % and 53 %
of the picture marked, against 38 % and 39 % for the first guess bundle); the first guess bundle's veil is NOT visible beside
frame_00440 (its picture is 30.80 dB from the faithful one, the taught bundle's 30.18 dB).

**Hypothesis** (`.pq/pq-20261114-guess/DESIGN_G7.md`, 17:13; two amendments at 17:22 after an independent review with no blocker;
all before any G7 model). The haze is semi-transparent matter that the repaints call for and too few photo steps contradict (each
repaint is visited about 14 times a round, each photo about once). A round whose photo steps go to the damaged cameras removes it,
and the taught views stay.

**Arms** (from G6's taught model, 2,000 steps, seed 0, tracked code unchanged): **U** one more round of the same, the control ·
**R** the photo steps go only to the 213 damaged cameras, repaints kept · **P** those cameras, photos only.

**Result** (`runs/guess/owner_room4/g7_repair/verdict.txt`; one queue job, 361 GPU-seconds). All three arms fail the rule fixed before data:

| | G6 taught | U | R | P |
|---|---|---|---|---|
| filmed cameras more than 1 dB below the faithful model (of 1,200) | 213 | 240 | 844 | 836 |
| the 213 list cameras: still more than 1 dB below / change against G6 | 213 | 202 / +0.012 dB | 10 / +2.970 dB | 7 / +3.361 dB |
| the 987 other cameras: change against G6 / newly more than 1 dB below | | -0.042 dB / 38 | -3.386 dB / 834 | -3.477 dB / 829 |
| 210 cameras outside the list near a list camera, against their photo | | -0.039 dB | -0.833 dB | -0.803 dB |
| proxy at the couch view (limit 5.45) | 4.74 | 4.33 | 4.43 | 7.62 |
| side poses beside the list cameras, against the faithful picture: 0.02 x depth / 0.08 x depth | 33.858 / 33.105 dB | -0.399 / -0.206 | +0.548 / +0.097 | +0.706 / +0.242 |

- **Predictions:** nearly all outside. I predicted R would leave 110 to 180 cameras damaged and cost the others at most 0.3 dB; it
  left 844 and cost them 3.4 dB. The gains on the list (+2.97, +3.36 dB) are above the predicted ranges.
- **Pictures looked at** (`g7_repair/sheet_views.jpg`, `sheet_damage.jpg`, `sheet_beside.jpg`): the couch is the same clean couch in
  G6, U and R and comes apart in P. At the list cameras R and P score ABOVE the faithful model (frame_00401: faithful 28.97, R 35.97
  dB): the photos were learnt by heart. The control frame_01210 has dark smoky streaks over the wall in R and P (24.46 and 25.20 dB
  against 32.37). Beside frame_00682 the white blotches are still there in R and P.
- **What it says.** One more round of the same does not repair (202 of the 213 stay damaged: the set belongs to the recipe, it is
  not noise). This model forgets a camera it is not shown, 3.4 dB in one round. The repaints must stay in training or the couch
  comes apart. And photo steps repair the trained POSE, not the space: +3 dB at the pose, +0.5 dB three frame steps to the side,
  +0.1 dB where the viewer shows the guess.
- **Checked afterwards against REAL photos beside the path** (fold leave4, the 112 held-out views in the gaps of the filmed path, the
  zone where the viewer blends a guess in; `runs/guess/owner_room4/g4_route/report/report.md`): against the plain model the route
  guess model is +0.138 dB raw and the first guess model +0.309 dB; route against first guess -0.171 dB. Where photos exist beside
  the path a guess model is not worse than the plain model, and teaching routes cost 0.17 dB there, inside this room's seed noise
  (0.13 to 0.29 dB). The haze in the screenshots is real to the eye; its size against photos is small.
- **Decision:** photo-focus repair is abandoned; no sampler switch is built; the taught bundle is unchanged. A rule in space (a guess
  may add matter only where no filmed camera saw empty space) is kept as an option of small expected size. The larger measured
  hazard beside the path is the repaint on rest: -1.955 dB at the same 112 views (section 4).
  Measured next (section 4b): what the viewer showed there was -0.394 dB, and the viewer no longer repaints in that zone.

## 6. What is not claimed

- Not measured against a photo beside the path: the haze the taught bundle shows there is seen in screenshots; PSNR at the filmed poses moves by 3 dB while the picture beside them does not (G7).
- Not truth at a taught view: G6's evidence is pictures and a proxy that is partly circular, and two runs of the same recipe (G3, G6) paint different things beside the couch.
- Not truer: no arm here has a "better" verdict (G4's gain is perceptual and colour-fitted, its raw PSNR is lower); the labels above are the report tool's. Not a Reliable View Volume: none is computed for a guess.
- Not consistent: two rests at nearby poses are repainted independently and differ in detail.
- Not a switch that knows where the repaint helps: it helps where the plain picture is poor and hurts where it is good, and the reliability value cannot tell the two apart (30.3 dB at gap views and 22.7 dB at off-path views in the same band). At one far view the repaint scored higher than the smear while erasing the real wall clock (G2b). A quantity that can tell exists on the fold (how much the repaint changes the picture, section 4c): the gate built on it is in the viewer since section 4e, inside a stated domain, and on off-path views alone it is not better than repainting always.
- Not shippable: the generator's licence is research-only.

## 7. Commands

```bash
# the guess model for a target (queue job; --dry-run prints the plan)
bash tools/guess_chain.sh all3
# the repaint service (a job of the GPU queue; idle exit after 30 min)
bash tools/guess_repaint.sh start | status | stop
# in the viewer: &repaint=1 repaints the resting view only where the reliability is 0; &repaint=band = the first rule (any reliability below 1), comparison only
# &repaint_min=X moves the gate's line (default 7.77 of 255; 0 = show every repaint); the gate acts only near the filmed path (kappa <= 0.373) and in a window at least 1280 wide (section 4e)
# report of a scored guess arm
python tools/guess_report.py --root ROOT --fold leave4 --cand guess --base cur@s0 --share SHARE.json --out OUT

# teach saved views (G6). In the viewer, key P puts the view into the address and copies the address; paste one address (or just
# the pose text x,y,z,yaw,pitch,f) per line into VIEWS.txt. A line starting with # above a view is kept as that view's note.
bash tools/guess_teach.sh --dry-run NAME VIEWS.txt        # checks every line, prints every step, writes nothing
.venv/bin/python -I tools/gpuq.py submit --name teach_NAME --cwd "$PWD" --timeout 1500 --priority normal -- bash tools/guess_teach.sh NAME VIEWS.txt
ln -s "$PWD/runs/guess/owner_room4/teach/NAME/bundle" viewer/public/owner_room4_guess_NAME   # then open ...&guess=owner_room4_guess_NAME
# G6 itself ran as one queue job: views file by rule, then this chain (508 s for three views): .pq/pq-20261114-guess/bin/job_g6_teach.sh
```
