# Preparing one user-test place (step 55)

One command turns one DEV capture into the three things the sitting needs for that place:
a clip (arm V), a splat file with its settings (arm X), and a scene bundle (arm A), plus
the quiz questions, the recognition photos and the entry point. Code: `afterframe/study/prep.py`.

## The two commands

```bash
# one place (rehearsal setting shown; the real setting is the pipeline default step count)
.venv/bin/python -m afterframe.study.prep place --scene SCENE --seed N --out runs/study/prep/SCENE \
    [--video FILE.mp4] [--steps 7000] [--priority high] [--no-wait]
# all prepared places -> one study manifest
.venv/bin/python -m afterframe.study.prep manifest --seed N --out DIR --participant ID PLACE_DIR...
```

Run the same `place` command again to resume: a finished stage (same key, outputs present) is
skipped. With `--no-wait` the GPU jobs are submitted through `tools/gpuq.py` and the command
returns `waiting`, recording the job ids and the resume line in `prep.json`.

## Single connection point for the sealed door

`resolve_scene(name)` in `prep.py` is the ONE function that turns a name into frames, photos and
poses. Today it accepts only a bare `[a-z0-9_]+` name, then calls `refuse_unless_dev` (exit 2) and
loads the registry scene. After the freeze, the sealed door connects here and nowhere else.
Nothing in `prep.py` opens `runs/study/places/`, the ledger, or a VAL / TEST name.

## Stages and outputs

Order: clip, recognition, questions, make, x, entry. `prep.json` (public) holds only stage names,
inputs, timings, job ids and the resume line. Everything that is truth lives in
`OUT/private/` (`cameras.json`, `questions.json`, `recognition.json`, `place_entry.json`); a test
(K6) fails if a truth value reaches `prep.json`.

- Clip rule: pass-A frames at 10 fps, VP9 (crf 24, keyframe every 10), no audio. `--video` takes
  a phone video and transcodes it by the same rule.
- Recognition: photos from pass B, split by the mask folder into filmed / never filmed with
  thresholds 0.80 / 0.20, at least 3 of a kind, 12 "other place" photos. Names are opaque
  (sha256 of seed, place id, name). Without masks or with fewer than 3 of a kind, the place
  carries no recognition item and says why.
- Questions: `questions.generate`, deterministic given place id and names.
- make: `tools/afterframe make` (cameras, A1 camera search, model, bundle). A place with no
  reference geometry still gets a bundle; it is just "not scoreable".
- X: the bundle's splat count `k` and the same "volume" rule as the A bundle, so X and A show
  the same amount of scene.

## Decisions (the owner may overturn each)

1. Recognition runs before questions, because `generate` takes the lists.
2. The manifest's `other_place` photos are filled at manifest time (next place in a seeded order, last wraps to first).
3. The X cut uses the same k and "volume" rule as A's bundle.
4. The assignment preview is "not computed" for fewer than 12 places (`design.assign` needs a multiple of the arm count, at least 4 per arm).
5. A clip is the filmed pass only: 26.5 s for aloe, shorter than the 180 s explore clock (EXPLORE_SECONDS). The sitting does not loop it; the owner decides whether a longer pass is needed.

## Cost per place (aloe, seconds, one run)

See the table in `.pq/pq-20261111-stages/steps/55.report.md`; times 12 places it is the budget for
a full sitting. The CPU stages (cameras about 519 s, A1 camera search about 613 s) dominate and
run before any GPU job is queued.

## Not done

Real phone footage, the frozen training setting, and the owner's own check of the pictures.

## Step 55c: what changed for arm A
- `build_manifest` writes, for a place with an A arm, `explore.A` = `/players/a/app/index.html?bundle=bundles/<id>&study=1` and a new field `a_bundle` (the place's
  `make/bundle`, relative to the manifest). `manifest.validate` checks it is a folder; the server serves it at `/bundles/<id>/`.
- `prepare`'s entry stage no longer links the bundle under `viewer/public`; `viewer_public` is still accepted and ignored. Run `npm --prefix viewer run build:study`
  once before a sitting; no dev server (port 5391) is needed.
