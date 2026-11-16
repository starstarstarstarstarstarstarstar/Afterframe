# Afterframe research program — off-path fidelity

The standing page for the off-path program: what it is for, how it is measured, how to run and look at it. Evidence and causes are in
`docs/research/OFFPATH_CAUSES.md`. `[Pn]` = the source table at the end.

## Objectives
- The owner's room renders well where the phone went (about 34 dB on filmed positions) and falls apart away from it (17.69 dB and 9.24 dB on
  the two left-out clips; whole picture, raw pose) [P1].
- The run asks for: five parallel research lanes on the causes; a reproducible baseline with held-out views; one tracked objective, the
  **Reliable View Volume (RVV)**; the three most promising improvements; the best one built in an isolated worktree, benchmarked through the
  one GPU queue and judged by someone other than its author before integration; no invented content; a report with failures and the next
  hypothesis [P1].
- Scope: static scenes (ladder Level 1), footage already on disk; sealed data, VAL / TEST scenes, new filming and moving scenes stay out [P1].

## Benchmark
**Scene and folds.** One room (`runs/make/owner_room4/`, clips 2-4). Fold leaveK leaves clip K out: 344 training photos (odd frames of the two
other clips minus three removed runs per clip) and 398 test views. leave3 is the confirmation fold: nothing is tuned or piloted on it [P7].
Start points: solve points kept 35,642 / 27,512 / 35,759 of 82,261 (leave2 / 3 / 4); seen by at least 2 training photos 35,644 / 27,513 / 35,760 [P16].

| view type | per fold | meaning |
|---|---|---|
| off-path | 200 | odd frames of the left-out clip [P7] |
| gap | 112 | inside a removed run of a training clip [P7] |
| on-path | 86 | every 4th even frame outside the gaps; in no training list [P7] |

**Fixed primary metric** [P3]: masked PSNR (pixel accuracy, dB) on observed pixels with novelty angle >= 15 deg, averaged per scene, paired
bootstrap (95 % interval) against the stock pipeline. "Better" needs all four: lower bound above 0 · gain >= 0.5 dB · on-path band not more
than 0.5 dB worse · masked LPIPS (a perceptual score) not pointing the other way; PSNR and LPIPS disagreeing = "mixed", not a win.

**RVV v1** (`afterframe/eval/rvv.py`, `VERSION = "rvv-v1.0"`) in five lines [P5] [P6]:
1. Masks: observed = seen by >= 2 training views with depth within 1 %; pixels without reference depth are in no mask and count against coverage.
2. Each held-out view gets kappa = median over its observed rays of (distance to the nearest training camera that sees the point) / (ray length);
   sideways 15 deg = 0.26. A view counts when its observed share is >= 0.5.
3. A counted view passes tier D (0 / 3 / 6 dB) when masked PSNR >= Q10 - D and masked LPIPS <= L90 x 10^(D/10); Q10 / L90 come from the stock
   arm's on-path views, written once to `limits.json`.
4. Pass rates in kappa bins (edges 0.0125 doubling to 0.8; a bin needs >= 20 views from >= 3 time blocks), monotone fit; the frontier kappa\* is
   where the fitted rate drops below p, never beyond the last tested bin's median.
5. RVV(p, D) = mean over folds of the free, coverable volume (positions x 12 headings) with kappa <= kappa\*, in scene units cubed; headline
   p = 0.8, D = 3 dB, colour-fitted, the raw variant beside; no cubic metres (metric scale is sealed).

## Commands
Run from the repository root (`/home/star/Projects/Afterframe`) or a pinned worktree.
```bash
# environment check (must print OK)
CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH .venv/bin/python -I tools/env_check.py
# one-fold RVV baseline (refdepth, masks, score, census, geometry, limits, table) [P10]
tools/rvv_baseline.sh OUT FOLD NAME=RUN[,flags] ... [--every N] [--n1 NAME] [--only STAGES] [--table FOLDS]
tools/rvv_baseline.sh OUT --table leave2,leave3,leave4        # CPU only: limits + table over these folds
# through the one GPU queue (header example of rvv_baseline.sh; it says --priority high) [P10]
.venv/bin/python -I tools/gpuq.py submit --name rvv_base_leave4 --cwd $PWD --timeout 5400 --priority normal -- \
  nice -n 10 tools/rvv_baseline.sh runs/rvv/base leave4 stock=runs/rvv/owner_room4/models/stock/2063dc2/leave4_s0/model
# primary verdict, candidate against base [P12]
.venv/bin/python -I -m afterframe.eval.holdout_verdict --root R --cand C --base B [--primary-fold --confirm-folds --noise-arm --n-boot --seed --diagnostic --rule --out]
# RVV comparison [P9]
.venv/bin/python -I -m afterframe.eval.rvv compare --root R --views views.json --cand C --base B [--noise-arm A]... \
  --primary-verdict BETTER|SAME|WORSE [--sheet-agrees yes|no] [--variant] [--n-boot] [--seed]
# queue status
bash ~/.claude/skills/afterframe-status/jobs.sh
```
- `--priority high` caps a job's timeout at 900 s (`HIGH_TIMEOUT_S`), so a 5400 s job runs at `normal` [P11] [P14].
- `holdout_verdict` is on `main` (f3aac90 at the time of writing); it is not in the `pin-eval` worktree at bb660df (checked with git, 2026-11-14).
- Environment knobs of `rvv_baseline.sh`: `REF`, `FRAMES`, `SCENES`, `CENSUS_DEVICE`, `PY`, `GEOM_DEVICE`, `PREREG`, `INPUTS` (default
  `runs/rvv/owner_room4/INPUTS_v2.json`) [P10].

## Decisions
| decision | what it means | source |
|---|---|---|
| evaluator frozen before any number | `docs/RVV_PREREG.md` frozen at df06373 (2026-11-13 23:27 EST), before any RVV number on the owner's room | [P4] [P2] |
| clean fold inputs | methods never see test photos: clean start points and depth maps re-inferred from training photos only, per fold; an independent check found no defect | [P2] [P15] |
| pinned jobs | scores come from a pinned worktree through the one queue, `nice`; a job from a dirty tree is refused (00:24 incident: exit 64, resubmitted from `.pq/wt/pin-eval-b`) | [P2] [P14] |
| verdict rule before scores | candidate criteria in `steps/JUDGE_BRIEF.md` (sha 906501ec, 22:55); label rule in `steps/VERDICT_RULE.md` (sha 8883f37f, 23:39), before any score of record; the stock baseline stays "stock as installed" | [P12] [P13] [P2] |
| non-author judge | the candidate is judged by someone other than its author before integration; candidate branches never touch `afterframe/eval/` | [P1] [P17] [P2] |
| labelled guess layer (owner's request, 2026-11-14) | generated content may be shown as a SEPARATE, LABELLED layer ("plausible, unverified"), never in the faithful bundle, a table, a verdict or the RVV. Measured on the same 200 held-out views: a guess made for the view being looked at helps (repaint on rest +0.78 dB colour-fitted [+0.43, +1.12]; routes aimed at the camera spots +0.97 dB), a guess made blind in advance does not (blind routes +0.25 to +0.33 dB and 0.3 dB worse in raw colour); blind whole-room route bundles are abandoned; repaint on rest stays an experiment by its own pre-set line. G6 (a tool, no photo to score against): the views saved in the viewer are taught into the whole-room guess model, the couch view shows a clean, marked couch (proxy 4.74 of 255 against 10.42), no flag raised, so `owner_room4_guess_taught` is the guess link; open: against the faithful model the taught guess model is more than 1 dB worse at 213 of 1,200 filmed cameras (the first guess model at 228, twelve of them 13 to 14 dB worse). G2b: blended in by the viewer's own rule, the repaint on rest made the shown picture 0.39 dB worse than the plain picture at the 112 held-out gap views [-0.80, -0.01]; by a rule fixed before the data the viewer now repaints only where the reliability is 0 (the rule passed narrowly, +0.35 dB [+0.01, +0.96] on 73 views, and its two groups disagree) | `docs/research/GUESS_LAYER.md`, `docs/research/LOG.md` (run pq-20261114-guess) |

## Known limitations
- One room: every verdict says "one room: descriptive"; one seed per arm in the RVV table (seed 0); seed noise uses training seeds 0 / 1 / 2 on leave4 [P2] [P5].
- The room's masks are not validated by an independent depth source; absolute figures carry that label [P8].
- Held-out paths are 1-D lines; leave4's off-path views are 6 time blocks (the driver's count; the rule text estimated 5) of one 13.3-second clip, under the 8 units a verdict asks for [P8] [P13].
- Leaks left in every arm: the joint camera solve, per-photo depth scale fitted on joint-solve points, a recipe tuned on this room [P2].
- RVV is in scene units cubed only; no cubic metres [P5].

## Benchmark leader
On the owner's room, by the frozen evaluator (`bb660df`); one room: descriptive. Sources: `docs/research/BASELINE.md` (root `runs/rvv/rec2`), `RD/steps/X15.result.txt` (root `runs/rvv/base3`), `RD/steps/REC4.result.txt` (root `runs/rvv/rec4`), `docs/research/OFFPATH_CAUSES.md` sections 4, 7, 7b.

| question | leader | evidence |
|---|---|---|
| on the filmed path | **stock as installed** | on-path held-out views, colour-fitted, seed 0: 35.96 / 35.74 / 35.76 dB (leave2 / 3 / 4) against 35.32 / 35.00 / 35.11 dB for the current recipe; binding three-seed run: the recipe is 0.63 to 0.74 dB worse on every fold |
| off the path, primary metric | **nobody** | recipe against stock: `underpowered: no difference`, -0.017 dB [-0.201, +0.196]; opacity reset against the recipe: `underpowered: no difference`, +0.291 dB [+0.133, +0.465], inside twice the seed noise (0.51 dB); per-photo exposure against the recipe: `underpowered: no difference`, +0.326 dB [+0.109, +0.544], inside twice the seed noise (0.53 dB), -0.386 dB on leave2 |
| Reliable View Volume (p 0.8, 3 dB, colour-fitted, seed 0) | **no arm is "larger" by the frozen rule** | stock 0.03263 units^3 [0.0113, 0.06921], kappa\* 0.0226; current recipe 0.05182 [0.02032, 0.2669], kappa\* 0.02755; recipe + reset 0.05258 [0.02354, 0.2682], kappa\* 0.02774. recipe + exposure 0.0516 [0.02043, 0.2406], kappa\* 0.02751. Reset against recipe: `RVV NOT LARGER`. Exposure against recipe: `RVV NOT LARGER` (-0.00022 units^3 [-0.0246, +0.0097]). Recipe against stock with three seeds on leave4 (root `runs/rvv/base3`, sheet not looked at): `RVV NOT LARGER`, +0.0192 units^3 [+0, +0.209]; raw +0.0057 [-0.024, +0.055]. |

Read with it: the out-of-sample part of the validation table predicts 0 off-path views reliable, so every RVV above is a thin tube around the filmed path (0.16 to 0.26 % of the volume the footage could cover at best). The showcase build (`owner_room4_all3`, current recipe, all three clips) was not changed in this run.

## Next experiments
From footage already on disk, the labelled guess layer comes first (`docs/research/GUESS_LAYER.md`). G6 is done (section 5d). G7 is done and FAILED (section 5e): giving the photos of the 213 damaged filmed cameras more training steps repairs those exact poses (+3 dB), almost nothing beside them (+0.1 dB where the viewer shows the guess), and wrecks every camera it skips (834 of 987 newly more than 1 dB below the faithful model); abandoned. Real photos beside the path (fold leave4, 112 held-out views in the gaps of the filmed path) say a guess model is not worse than the plain model there (route model +0.14 dB raw, first guess model +0.31 dB; route against first guess -0.17 dB). G2b did that (section 4b): shown by the viewer's own rule the repaint cost 0.39 dB at the gap views, not 1.96 dB, and the viewer now repaints only where the reliability is 0. The repaint helps where the plain picture is poor (below about 24 dB: better at 14 of 15 views) and hurts where it is good, and the reliability value cannot tell the two apart (30.3 dB at gap views and 22.7 dB at off-path views in the same band; 27.8 dB at the 24 gap views where it is 0, where the repaint is still shown and is 1.5 dB worse than the guess model). G2c looked for a quantity that can (section 4c): how much the repaint changes the picture it is given separates the views where it helps (area under the curve 0.94; the camera position 0.61), and a gate on it, fitted on other time blocks, beats "always repaint where the reliability is 0" by 0.25 dB [+0.05, +0.64] at the 199 such views, nearly all there is to win (0.27 dB). Most of that is 24 views in gaps of the filmed path; on the 175 off-path views alone the gate is not better (+0.08 dB [-0.00, +0.23] raw, -0.07 dB colour-fitted). The gate is built (branch `guess-repaint-gate` 3cf703f, 20 of 20 browser checks) and NOT merged: with the real service the browser reads about 1.7 of 255 higher than the batch route the line (6.79) was fitted on, and at the owner's couch view on the taught bundle it withholds a repaint that looks crisper, where no photo exists. G2d did that (section 4d, 178 GPU-s): the repaint service equals the batch tool exactly (0.00000 apart), the browser's own picture is what differs, and the repaint changes it by 0.93 of 255 more on average; in the browser's units the line is 7.77 and 55 of 56 paired readings fall on the same side. From 1280 wide up the reading does not depend on the window; at 1024 wide it is 0.54 higher, outside the bound set in advance (0.30), so by the pre-set rule the gate is still NOT merged (post hoc: no station changes side of the line at any window size). G2e did that (section 4e, 134 GPU-s): at 1600 and 3840 wide every view the gate exists for stayed below the line and every clearly smeared view above it (30 of 30, 12 of 12), 34 and 33 of 34 readings on the same side as at 1280 wide; the pre-set rule held, and the gate is MERGED with its domain (main 6ebc94b: line 7.77 of 255; kappa <= 0.373; window at least 1280 wide; elsewhere the viewer repaints as before), implemented by an executor, reviewed independently (MERGE), 21 of 21 browser checks on the live viewer. Said with it: a small gain on one fold (+0.245 dB), 3840 wide reads about 0.3 high, never tested against photos on a model taught on repaints. **The guess run is closed** (close-out at the top of `docs/research/GUESS_LAYER.md`: what was built, what the photos say, what failed, what was not done).

For the faithful model the reasoning is in `docs/research/OFFPATH_CAUSES.md` section 8. In order:
1. **Scribble clip + couch arc** (owner films; one build): measures the reliable volume directly and the footage lever per minute.
2. **Stereo-depth adequacy check: DONE 14 November, IN BETWEEN** (`runs/investigate/8-mvs/`, 2,978 GPU-s; `docs/research/LOG.md` "X14 run"; `OFFPATH_CAUSES.md` section 8 item 2). Stereo has a value on 47.4 % of the picture at 2.60 % off the reference (bar 2 %; single-photo 2.95 %, and 2.72 % on the same pixels); at sparse points 0.90 % against 4.11 %; nothing on flat surfaces. Neither branch of the rule follows. **Open, the owner's call, a new step the rule does not call for:** real pixels through these stereo maps on leave4, scored against held-out photos with the lane scorer behind the oracle figure (+2.05 dB colour-fitted with oracle depth); no new stereo job.
   **Real pixels through those stereo maps: DONE 15 November, IN BETWEEN** (`runs/investigate/11-stereo-reproj/`, 851 GPU-s; `docs/research/LOG.md` "X18"). Off the path +0.21 dB colour-fitted [-0.42, +0.79] and -0.59 raw against the model on the same pixels (the oracle +2.05 / +0.56, the splat's own depth +0.11 / -0.51 in the same run); on the path 2 dB below the model. No render path follows. Open only for a depth that is right on most of the picture (+1.2 dB where it is within 2 % of the oracle's). Tool: `scripts/realpixel_stereo.py`, `stereo_lib.py` (`MedianSurface`), `verdict.py`. **How right the depth must be: MEASURED 15 November** (`runs/investigate/13-depth/`, 0.20 GPU-hours; `docs/research/LOG.md` "X20 stage 1"): +1.5 dB or more survives a smooth depth error of 2 % or the oracle on three quarters of the picture; it breaks between 2 % and 4 % and at half of the picture; pixel-level noise fails on the look. Pass profile: 85 % of the pixels within 2 % of the oracle's depth, or 68 % within 2 % with 99 % within 5 %; on disk: 38 to 50 % within 2 %. Stage 2 (candidates from the footage on disk, pre-screened, then scored) is in preparation in `runs/investigate/15-depth-stage2/`.
3. **Exposure, only with more independent data.** Three seeds on one room cannot separate +0.33 dB from seed noise, and the two confirmation folds disagree in sign. It earns a re-test when a second room or the scribble clip exists; the gap-view gain (+0.7 to +1.0 dB colour-fitted on all three folds, `OFFPATH_CAUSES.md` section 7b) is the pointer to write down as a prediction first. Not before.
4. **Recipe against stock at full size** on the three folds, then the owner decides the default. **DONE 15 November: MIXED** (`docs/research/LOG.md` "X19"). At full size the recipe is not shown better off the path (+0.25 dB [+0.01, +0.50] on three seeds, inside twice the seed noise) and is 0.31 to 0.66 dB worse on the filmed path at full resolution (0.15 to 0.37 dB through the evaluator's x2 route, which caps the on-path score near 35 to 36 dB and prints about half of a real on-path difference: the full-size and benchmark-size photo sets are not rescalings of one another). Both arms were trained with a camera 0.157 % and half a pixel off (a fold scene combined with the full-size photo folder); the repeat with the photo set repaired is X19b. Both showcase bundles are in the viewer (`owner_room4_all3`, `owner_room4_all3_stock`); the default changes on the owner's word. **X19b, DONE 15 November: STOCK CONFIRMED at full size** (`docs/research/LOG.md` "X19b record"): with the photo set repaired the recipe is 0.73 to 0.88 dB below stock on the filmed path on all three folds (0.69 to 0.82 at full resolution) and ahead off the path on the primary fold only (+0.58 dB [+0.22, +1.02]). This reading replaces X19's.
5. **Fast path fixes** (branch `rvv-eval-fast`; the reviewer's six smallest fixes are in `RD/steps/FAST.review.handback.md`), then an independent re-review, then merge. Its builder PROJECTS a 3-arm fold dropping from about 1000 s to about 200-215 s: a projection from a 23-view proof, not a measurement on a full fold.
6. **Benchmark power:** three seeds per arm as the default; a second room; a mask control that passes.

## How to look at it
1. Start the viewer: `~/.local/bin/dev-server.sh afterframe start` (port 5391; or `npm run dev` in `viewer/`) [P15].
2. Open `http://localhost:5391/?bundle=owner_room4_all3`. Checked 2026-11-14 04:16 in the agent screen (screenshots looked at:
   `RD/steps/viewer_check/view_default.png`, `view_after_h.png`): the room loads (877,006 pieces, 58 frames per second while a training ran),
   the filmed path is drawn, **H** switches raw to honest ("faded 6.6 %"). The one failed request is `/favicon.ico` (the site icon).
   Nothing in the viewer changed in this run.
3. Keys [P15]: W A S D or arrow keys move, mouse looks, Shift x 3 speed, Q / E down / up; **H** raw / honest ("not filmed" shading: fewer than 3
   training cameras saw it, or all within 5 degrees, drawn flat grey; uncalibrated: the thresholds are placeholders and the not-filmed signal scored AUC 0.520 / 0.600, not a validated limits display); **C** clean; **M** walk / fly; **F** snap to the nearest filmed photo;
   **[ ]** previous / next frame; **T** tidy; **P** save the view.

## Sources
Paths relative to `/home/star/Projects/Afterframe`; `RD` = `.pq/pq-20261113-rvv`.

| id | file | lines | id | file | lines |
|---|---|---|---|---|---|
| P1 | RD/PLAN.md | L3-20 Context | P10 | tools/rvv_baseline.sh | L4-7, L21-22, L27-30 header |
| P2 | RD/PLAN.md | L64-75 Ground rules | P11 | tools/gpuq.py | L7, L172-173 |
| P3 | docs/PLAN.md | L62-67 primary metric | P12 | RD/steps/JUDGE_BRIEF.md; `afterframe/eval/holdout_verdict.py` on main | L5-34; L630-631 |
| P4 | docs/RVV_PREREG.md | L3 status | P13 | RD/steps/VERDICT_RULE.md | L69-73 |
| P5 | docs/RVV_PREREG.md | L27-76 section 2 | P14 | RD/LOG_DRAFT.md | L289-315 X12 (incidents) |
| P6 | docs/RVV_PREREG.md | L78-82 section 3 | P15 | viewer/src/main.ts L435-440, 460, 560, 680; viewer/package.json L7; docs/PINS.md L106; docs/MAKE.md L28-32; RD/LOG_DRAFT.md L93 | as listed |
| P7 | docs/RVV_PREREG.md | L108-115 section 5 | P16 | runs/rvv/owner_room4/scenes/leave{2,3,4}/fold.json | `scene.points_kept`; seen-by-2 counts in LOG L93-95 |
| P8 | docs/RVV_PREREG.md | L9-12, L226-237 section 13 | P17 | RD/PLAN.md | L193 Red team row |
| P9 | docs/RVV_PREREG.md | L239-254 section 14 | | | |
