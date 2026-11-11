# Afterframe — plan for the "Braindance" research mission

## Context

The brief asks for a practical system that turns ordinary footage into something a person can
explore **beyond the original camera path**, chosen by measurement rather than by a favourite
technique, and **independently evaluated**. `~/Projects/Afterframe` is empty (and currently sits
inside the unrelated `~/Projects` git repo), so this is a from-scratch build.

Decisions already made by the owner (2026-11-11):

| Question | Answer | Consequence |
|---|---|---|
| Capture gear | one phone; two cameras at once possible; **nothing filmed yet** | start on public datasets; own footage slots in later, never blocks |
| Viewing device | **desktop browser only** | no VR lane; no comfort/sickness study |
| Testers | **owner only** | the user-testing requirement can only be *partly* met; the report says so |
| First target | **a place** (static) | moving scenes are a bounded, measurement-only lane |

What the evidence sweep says (secondary sources unless marked; each load-bearing item is re-verified in Stage 0):

- The usual "every 8th frame" test measures in-between views. "Mind the Gap" (arXiv 2607.01556,
  published 2026-07-02 — abstract read directly this session) trains two arms on the same number of
  images, holding out either evenly spread frames or one contiguous spatial sector, and reports a
  **3–12 dB gap**, two flipped method rankings, the same gap for a non-splat representation, and a gap
  that tracks angular distance to the nearest training view. Its toolkit is not released, so we build
  the instrument ourselves and adopt its matched-count design.
- No generative "repair" model was found that reports accuracy against real held-out views far from
  the path, and none exposes a per-pixel observed-vs-invented signal. That gap is ours to measure.
- One-camera reconstruction of moving scenes is documented as brittle (DyCheck; "Fast, Brittle…").
- Maintained, permissively licensed building blocks exist: COLMAP 4.2 (GLOMAP merged in), gsplat
  (Apache-2.0), Spark / PlayCanvas viewers (MIT), Apache checkpoints of MapAnything and Depth Anything 3.
- Pretrained pose/depth/splat models were trained on some of the same public scenes used as
  benchmarks (exact lists unverified) — a leak route that needs its own table.

Machine facts checked this session: RTX 4090 24 GB (2.9 GB in use), 831 GB free, 187 GB RAM,
gcc 15.2.1, system `nvcc` 13.0 but system torch is 2.10.0+cu128, COLMAP **not installed**,
no NVIDIA container toolkit, no Hugging Face token, `uv` + `conda` (with a `gcc13-env`) present,
agent-screen UP, `codex` CLI 0.159.2 present.

How the evaluation design was checked: a separate agent that never saw this draft designed the
evaluation from scratch. Where it was stricter, its version was adopted (PSNR ahead of LPIPS, methods
never see test images, 4 scenes per arm in the user test, the training-data overlap table).
Not adopted: a kernel-level file-access audit (needs root) and pushing tags to a public remote
(leaves the machine — offered below as an option).

**Intended outcome:** a one-command pipeline (phone video → explorable scene bundle), a browser
viewer that is honest about what was never filmed, a benchmark that says *how far off the path the
result stays true*, and a written report of what failed.

## The one number this project is steered by

**Off-path accuracy on surfaces that were actually filmed.** For every pixel of every held-out
photo, the evaluator (never a candidate method) works out from reference geometry:

- **observed or unobserved** — observed means the surface point in that pixel was seen by at least
  two training frames (inside the frame, depth agreeing within 1%);
- **novelty angle** — the smallest angle between this pixel's viewing ray and any training ray that
  saw the same surface point. Bands: 0–5° on-path · 5–15° leaning · 15–30° a step aside · 30–60° ·
  ≥60°. A photo counts in a band only if at least 2% of its pixels fall in it. Band edges are
  confirmed on DEV scenes and then frozen.

**Primary metric (pre-registered):** masked PSNR (pixel-accuracy score, in dB) on observed pixels
with novelty ≥ 15°, averaged per scene, compared against the stock pipeline by resampling scenes
(paired bootstrap, 95% interval). A candidate is "better" only if **all four** hold: interval lower
bound above 0 · gain ≥ 0.5 dB · on-path band no more than 0.5 dB worse · masked LPIPS (a perceptual
score) does not point the other way. If PSNR and LPIPS disagree the verdict is "mixed", not a win.
PSNR leads because LPIPS can reward convincing-but-wrong texture — the exact confusion the brief
warns about; the LPIPS veto is there because PSNR alone rewards blur.

- **Refusing cannot help.** A refused observed pixel is scored as a flat fill of the training
  images' mean colour.
- **Unobserved pixels are never credited as reconstruction.** They get separate numbers: abstain
  rate, invention error against the real photo, and false-claim rate (how often the system presents
  never-filmed content as filmed).
- **Explorable range** (the headline for humans): the widest novelty band in which the
  reconstruction is still more accurate than the best do-nothing baseline, interval excluding zero.
  The viewer's boundary is drawn from this curve, not from taste.

## Evidence rules (written to `docs/PREREG.md` and committed before any VAL/TEST number exists)

1. **Null first, ceiling too.** Every method is scored beside: N0 nearest original frame shown
   as-is (= "just watch the video"), N1 nearest frame re-projected through depth (cheap 2.5D), a
   flat mean-colour floor, and an oracle trained on training + test views (the ceiling, showing how
   much of a gap is the scene rather than the off-path distance). Reuse the `null-control-first`
   and `visual-ab-law` skills.
2. **Instrument calibration before any custom number:** identical image scores perfect; a 1-pixel
   shift gives a known drop; blur degrades monotonically; gamma / resize / crop / background-colour
   traps each have a test; one published gsplat score on a Mip-NeRF 360 scene is reproduced within
   ±0.3 dB. Metric maths comes from maintained libraries; custom code is limited to splits, masks
   and alignment.
3. **Methods never see test images.** The evaluator alone registers training + test images together
   to get reference camera positions and depth (laser scan where one exists → multi-view stereo →
   oracle depth, flagged as weakest). Each method gets training images only, estimates its own
   cameras, and is lined up to the reference by a best-fit move/rotate/scale on the training cameras.
   Every method then gets the same capped test-camera nudge (≤100 steps, camera only) and one colour
   fit; un-nudged scores are reported beside it. Masks are recomputed from a second depth source on
   DEV — if rankings change, the masks are not trusted.
4. **Three scene sets, matched counts, seeds.** DEV (tune freely) · VAL (pick the architecture
   once) · TEST (sealed). Interpolation and off-path arms train on the same number of images.
   Three seeds for the stock pipeline and for any candidate that appears to beat it; a gap inside
   twice the seed noise is "no difference".
5. **Sealed TEST.** PREREG lists the candidate pool; the TEST scenes are drawn by a **seed the owner
   types**, and are **not on this disk** until the pipeline commit is frozen. One config for all
   scenes. TEST needs at least 8 scenes for the interval to mean anything; fewer is reported as
   underpowered. Any rerun is logged and reported.
6. **Different hands.** Before the freeze, the `codex` CLI (different vendor, clean checkout, no
   build context) audits the eval code and PREREG for leaks; its report is committed unedited. The
   sealed run itself is **one command the owner launches** (`tools/sealed_run.sh <seed>`): it draws
   and downloads the scenes, runs the frozen tag in a clean clone, hashes every render before
   scoring, and writes the score table plus an audit pack (renders, masks, novelty maps). The
   builder session only reads the result. The PREREG hash is shown to the owner and logged to the wiki.
7. **Training-data overlap table** (`docs/LANDSCAPE.md`): for every pretrained model, which
   benchmark datasets it was trained on. A score on a scene the model may have seen is flagged.
   Owner footage filmed after the freeze is the only fully clean set.
8. **Measurements that do not come from images:** against laser scans — accuracy, completeness and
   F-score at 1 / 2 / 5 cm, plus camera-path error; on own footage — tape-measured distances (half
   set the scale, the other half are the check), floor/wall flatness, right-angle checks.
9. **Claim gate.** "Works" needs a number **and** a render that was looked at **and** agreement
   between them. Every number in the report must trace to a row of the score table (checked by
   script); showcase renders follow camera paths fixed in PREREG, never hand-picked angles.

## Stages and gates

Work proceeds through the gates without check-ins; a blocked lane is recorded and skipped, it never
stops the others. GPU jobs run from a detached serial queue so nothing depends on a live session.

### Stage 0 — Foundations (gate G0: "one scene trains, renders and scores")
- `git init` **inside** `Afterframe/` (own repo, like the sibling projects). Never stage from the parent repo.
- Session card `CLAUDE.md` (starclip card shape), `.gitignore` for `data/ runs/ third_party/`.
- GPU environment ladder, stop at the first rung that passes: (1) `uv` venv, Python 3.11,
  `torch 2.14.1+cu130` (wheel confirmed on the PyTorch index this session — matches system `nvcc` 13.0)
  + gsplat from `main` (PyPI is still 1.5.3 from 2025-07, a pure-Python wheel that compiles its CUDA
  code on first use, so compiler match matters); (2) torch cu128 (newest is 2.11.0) + gsplat built in
  a conda toolchain with CUDA 12.8 + gcc 13; (3) nerfbaselines' own packaged environment.
  No sudo, no system packages.
- COLMAP 4.2.x ladder: `pycolmap` 4.2.1 wheel (on PyPI since 2026-09-29; check whether it is a GPU
  build and whether it includes multi-view stereo) → conda-forge CUDA build → source build in the
  conda toolchain → feed-forward poses only (recorded as a limitation).
- `tools/gpuq.py`: serial GPU job queue + `runs/ledger.jsonl`, run as `systemd --user` unit
  `afterframe-gpuq` (standing authorisation; will be reported). It refuses to start a job if another
  process holds >4 GB VRAM and logs BLOCKED — it never kills anything. The local Qwen worker (17 GB)
  cannot share the card with training, so mechanical delegation during GPU work goes to sonnet/haiku
  subagents; the local worker only when the queue is idle. `kervyxa-verifier-worker` is production:
  cap CPU threads, `nice` everything.
- `docs/LANDSCAPE.md`: the verified table (approach · licence · VRAM · runtime · evidence · training
  data), resolving the sweep's "could not verify" items the plan leans on (Mind-the-Gap protocol text,
  Nerfbusters / ETH3D / ScanNet++ access, licences of every component on the shipped path).
- Public data: Mip-NeRF 360 (calibration + spatial holdout), Nerfbusters (two-pass casual captures),
  Tanks and Temples and ETH3D (laser geometry), DyCheck iPhone (dynamic lane), and a search for
  openly licensed 360 walkthrough clips (user test; target 16 places).
- `docs/CAPTURE.md`: the owner's filming protocol (see "What needs the owner").

### Stage 1 — "OffPath" benchmark (gate G1: calibration passes, nulls scored, PREREG frozen)
- `afterframe/eval/`: `splits.py` (multi-view sets: one contiguous run of the capture is "the
  footage", the rest is held out; two-pass sets: pass A trains, pass B tests), `refgeom.py`
  (reference cameras, depth, observed/unobserved masks, per-pixel novelty), `align.py`,
  `metrics.py`, `nulls.py`, `curves.py`, `calibrate.py`, `bootstrap.py`.
- The standard every-8th-frame split is also run and labelled "interpolation", so the gap is visible.
- Also recorded per run: wall time, peak VRAM, splat count, bundle bytes, viewer frame rate.

### Stage 2 — Static bake-off on DEV + VAL (gate G2: architecture chosen by the frozen rule)
Each candidate is a thin adapter behind one interface (`frames → renderable scene + own cameras`),
with a 3-hour integration time-box; failing that it is logged as "unsupported here" with the error.

| ID | Candidate | Why it is in the race |
|---|---|---|
| A1 | COLMAP 4.2 + gsplat defaults | the stock pipeline; also the "existing 3D viewer" content |
| A2 | A1 + MCMC, anti-aliasing, exposure compensation, mono-depth/normal priors, low-support pruning | cheapest known fixes for off-path floaters |
| A3 | feed-forward poses (MapAnything-Apache / DA3 / VGGT-Commercial if a token exists) + gsplat | robustness when COLMAP fails; speed |
| A4 | feed-forward splats (AnySplat, DA3 Gaussian head) | seconds instead of minutes; preview/initialiser |
| A5 | surface-aligned splats (2DGS / PGSR class) | better geometry → better extrapolation and collision mesh |
| A6 | generative repair on the best of A1–A5 (NVIDIA Fixer; Difix3D+ as research-only comparator) | measured with the observed/invented split |
| A7 | one non-splat wildcard if its code runs (Radiance Meshes / Triangle Splatting+) | "do not assume splats" — time-boxed |

Selection rule: best lower interval bound of the primary metric on VAL, subject to success rate
across scenes, time per minute of footage, ≥60 fps at 1080p on this desktop, and a commercially
usable licence for everything on the shipped path. If nothing meets the four-part "better" test
against A1, the finding is "stock + honesty layer" and that is what ships.

### Stage 3 — The small experience: "place explorer" (gate G3: rendered and looked at)
- `afterframe make video.mp4 → bundle/`: frames (sharpness-selected) → poses → reconstruction →
  cleanup → per-splat **support** (how many, and how angularly spread, training views saw it) → proxy
  collision mesh → compressed splats + `scene.json` (original path, scale, bounds, range curve).
- `viewer/` (TypeScript + Vite + Spark on three.js, `three-mesh-bvh` for collision; PlayCanvas is the
  fallback if a spike shows Spark cannot do per-splat fading):
  - walk / fly with collision, starting on the original camera path;
  - **the rail**: the filmed path is drawn in the scene; one key snaps to the nearest real frame and
    cross-fades to the actual video frame, so the ground truth is always one keypress away;
  - **honesty layer**: low-support regions fade to a neutral "not filmed" treatment instead of
    floaters or invention; a soft boundary at the measured explorable range; a toggle shows raw
    output, and any generated pixels are tinted;
  - frame-rate / splat-count readout.
- Honesty-layer validity check (pre-registered, on VAL): predicted confidence must rank-correlate
  with real held-out error (Spearman ≥ 0.5) and must separate never-filmed from filmed pixels
  (reported as a 0.5–1.0 separation score plus the false-claim rate); otherwise the layer is
  reported as decorative.
- Verified by rendering through the `chrome-devtools` MCP inside the agent screen (screenshots + fps),
  dev server via `~/.local/bin/dev-server.sh` (`dev-up` skill).

### Stage 4 — Moving-scene lane (measurement only; gate G4: a range number or a documented failure)
- Data: DyCheck iPhone — train on the handheld clip, test on its two fixed cameras, scoring only
  pixels the training clip could have seen, split into static background and moving region by the
  evaluator's segmentation. Scenes where the camera effectively circles a frozen subject are not
  counted as evidence.
- Nulls: a static reconstruction that ignores motion; the nearest-in-time training frame.
- D0 per-frame depth re-projection · D1 Shape of Motion (MIT) · D2 one camera-controlled video
  model **only if it fits 24 GB**, scored with the same observed/invented split.
- Output: "how far is the real braindance" — the same range curve as for static scenes, side by side.
- In the v1 prototype, people who walk through a "place" capture are masked as transients and
  listed under unsupported.

### Stage 5 — Independent evaluation (gate G5: report written, misses included)
- **5a Sealed TEST** — rule 6 above → `docs/TEST_REPORT.md`. Until the owner runs it, every result
  is labelled "VAL only — sealed run pending".
- **5b Non-image measurements** — rule 8 above.
- **5c User test, one participant (`study/` web app on localhost):**
  - Arms: V ordinary video (scrub-able player) · P 360 video (drag-to-look player) · X existing 3D
    viewer (self-hosted SuperSplat showing the stock reconstruction) · A Afterframe.
  - Source: public 360 walkthrough clips of places the owner has never seen. P is the 360 clip, V a
    forward normal-lens crop of it, X and A are reconstructed **from that crop only** — so all arms
    show the same walk and P legitimately has more.
  - Size: **16 places, 4 per arm**, each seen once, arm chosen by a seeded Latin square, three
    sittings on separate days. Four is the minimum that can prove anything: a two-arm comparison with
    2 places each has only 6 possible assignments (smallest possible two-sided p = 0.33); with 4 each
    it has 70 (p ≈ 0.03).
  - Pre-registered fallback: with fewer than 16 usable 360 places, P is reported descriptively on
    what exists (or as **not testable**) and V / X / A run on ordinary two-pass public captures,
    still 4+ per arm. P is never faked from a reconstruction.
  - Per place: 180 s of exploring, then the medium is hidden. Questions are generated by a fixed
    rule from the evaluator's reference camera positions and held-out real photos, before any bundle
    exists, so nobody picks them:
    - **pointing (primary):** "you stand where photo A was taken, facing its way — point to where
      photo B was taken" → angular error;
    - **map:** place five photo locations on a blank top-down canvas → error after best-fit alignment;
    - **distance:** which of two photo locations is farther from a third;
    - **recognition with a "cannot tell" option:** real photos of filmed areas, real photos of areas
      the footage never showed, photos of other places → accuracy on the first, and the
      **confident-wrong rate** on the never-filmed ones (does invented content mislead?).
    - every answer logs confidence (1–5) and response time.
  - A method-blind block: two renders at the same held-out pose beside the real photo, "which is
    closer?" (≥60 randomised trials, exact binomial test). This is the only blinded part; the arms
    themselves cannot be blinded.
  - Presence items and a preference ranking, reported as opinion, not as accuracy.
  - Analysis: the place is the unit. Primary comparison A vs V on pointing error, by a randomisation
    test over the possible assignments, with an effect estimate and bootstrap interval. The only
    sentence allowed: "for this person, on these places, pointing error changed by Δ°." The log has a
    participant column, so more people need no code change.
- **5d `docs/REPORT.md`** + `docs/FAILURES.md`: results, misses, unsupported capabilities,
  trade-offs, costs, licences; plus session card and a Hermes wiki page (`wiki-page-add`).

## Files to be created (nothing exists yet)

```
Afterframe/
  CLAUDE.md  docs/{PREREG,LANDSCAPE,CAPTURE,RESULTS,FAILURES,TEST_REPORT,REPORT,PINS}.md
  afterframe/{cli.py, ingest/, poses/, recon/, eval/, export/}     # Python 3.11, uv
  viewer/        # TS + Vite + Spark/three.js
  study/         # user-test app + analysis
  tools/{gpuq.py, sealed_run.sh, check_report.py}  tests/
  data/ runs/ third_party/   # git-ignored; third-party commits pinned in docs/PINS.md
```

Reused, not rebuilt: COLMAP, gsplat, nerfbaselines (calibration reference), Spark, SuperSplat,
`three-mesh-bvh`, `splat-transform`; local helpers `dev-server.sh`, agent-screen + `chrome-devtools`
MCP; skills `null-control-first`, `visual-ab-law`, `hypothesis-result-card`, `wiki-page-add`.

## What needs the owner (none of it blocks the start)

1. **Film a place, twice** (per `docs/CAPTURE.md`): pass A as you would naturally film it (30–90 s);
   pass B from spots off that path (0.5–1.5 m sideways, kneeling or arms raised, walking the other
   way); plus 12 tape-measured distances between marked points, each measured twice. Pass A can be
   handed over any time. **Pass B and the tape sheet stay on the phone until the freeze hash is
   reported** — that makes this the one scene no model and no builder has seen.
   Optional, for the moving-scene lane: one clip with two cameras — A handheld, B fixed off to the
   side — started with a clap, with the gap between cameras tape-measured.
2. **Run one command with a seed** at the Stage 5 freeze (`! tools/sealed_run.sh <seed>`).
3. **Take the user test**: about 2 hours in total over three sittings.
4. Optional: `! hf auth login` (unlocks the gated VGGT-Commercial checkpoint); a ScanNet++ access
   application (off-path DSLR test views + laser geometry); a yes/no on stamping the PREREG hash with
   an outside timestamp service (sends a hash only — asked before doing).

## Cost

Expected $0: local GPU, open data, open code. Anything paid gets asked about first.

## Known risks, stated plainly

- Off-path quality may be poor for **every** method. Then the deliverable is a bounded-range explorer
  with an honest boundary, and the report says how small the range is.
- One tester means the "compare against video / 360 / 3D viewers" requirement is only partly met.
- Sixteen openly licensed 360 walkthroughs may not exist; the fallback above is already pre-registered.
- The builder is an AI that also writes the eval. Seals: PREREG, owner seed, TEST absent from disk,
  different-vendor audit, owner-launched sealed run, method-blind human trials, owner footage held
  back. These reduce the problem; they do not remove it — nothing here can stop a process with the
  owner's file permissions from reading a file, so the seals rest on data not being present.
- Toolchain friction (gcc 15, CUDA 13 vs cu128 torch) could eat Stage 0; the ladders bound it.
- No shipped component may be non-commercial; several strong models are, and will appear only as comparators.

## Verification (end to end)

- G0: `afterframe recon` on one Mip-NeRF 360 scene finishes; `afterframe eval` prints a score.
- G1: `afterframe eval calibrate` passes every known-answer check; nulls and oracle scored;
  `docs/PREREG.md` committed and its hash recorded in the ledger.
- G2: `docs/RESULTS.md` has one result card per candidate (hypothesis, null, numbers, verdict) and the
  selection rule's output.
- G3: `afterframe make <clip>` then `dev-server.sh start`; viewer opened in the agent screen;
  screenshots on-path, a step aside and past the boundary; fps read from the page.
- G4: range curves for the nulls and D0/D1 on DyCheck, or the failure evidence.
- G5: `docs/TEST_REPORT.md` from the owner-launched sealed run; `tools/check_report.py` passes on
  `docs/REPORT.md`; study log + analysis output.
- `pytest` for `afterframe/eval` (masks, banding, alignment, metrics, bootstrap) runs green at every gate.
