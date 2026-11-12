# User-test app (step 24)

Code: `afterframe/study/{server,manifest}.py`, page in `study/web/`, browser driver `tools/shot_study.mjs`,
tests `tests/test_study_server.py`. Rules and constants: `docs/STUDY.md` (not repeated here).

## Start a sitting (one command)
```
cd ~/Projects/Afterframe
.venv/bin/python -m afterframe.study.server --manifest runs/study/<name>/manifest.json --port 5392
```
Then open http://127.0.0.1:5392/ . The server listens on 127.0.0.1 only. Add `--demo` only for tests: it allows `?fast=1`
(3 s explore phase); without `--demo` the fast switch is refused (HTTP 400). Each demo start writes an `explore_fast`
line to `answers.session.jsonl` beside the log.
Reloading the page resumes exactly where it stopped, because progress is read from the log. A reload during the
explore phase (before the first answer of a place) restarts that place's 180 s.

## Manifest (`manifest.json`)
`participant`, `seed` (int), `arms` (names from V/P/X/A), `places[]` with `id`, `photos_dir`, `cameras` (a json file
`{names, c2w}`, OpenCV camera-to-world 4x4), `recognition` {`filmed`, `never_filmed`, `other_place` lists of file names},
`other_photos_dir`, `explore` {arm: URL the iframe shows}, optional `explore_photos`. Optional `blind[]`: `id`, `real`,
`renders` {`base`, `cand`}. Paths are relative to the manifest. `manifest.load` raises `ValueError` naming the field.
At start the server builds the design (`design.assign`) and every place's questions (`questions.generate`) and writes
them to `private/` (`design.json`, `questions.json`, `blind.json`, `photo_key`). **The truth lives only there.** A start
with a changed manifest or seed over an existing `private/` is refused.

## What the participant sees
Per place: the explore page in an iframe with a countdown (180 s); at zero the iframe is removed from the page. Then one
screen per question, each followed by confidence 1-5: pointing (two photos, a dial with a fixed "ahead" mark at the top and
a draggable arrow; logged = signed degrees, positive to the right), map (blank square, five photos dragged on; logged =
[x, y] per photo in the shown order, x right, y up, flipped once in `study/web/convert.js`), distance (reference + two photos),
recognition (yes / no / cannot tell). Keyboard works on every screen. Response time = question fully drawn to the moment
the answer is committed (before the confidence click). Photos are served under opaque keyed-hash ids; no file name, no
folder name and no truth value reaches the browser. The arm is chosen by the design, never by the page.

## Where things are
Answer log: `answers.jsonl` beside the manifest (or `--log`). Blind block: `answers.blind.jsonl` (own validator
`server.validate_blind`; `Study.blind_result()` refuses a p-value under 60 trials). Analysis:
```
rows = log.join_truth(log.read(LOG), all_questions)      # all_questions from private/questions.json
analysis.analyse(rows, json.load(open("private/design.json")))
```

## Proof (step 24, Part C)
`runs/study/partc.py browser|http|blind` (ignored by git) against `runs/study/demo/` (8 places from garden's cameras,
bonsai as the other place). Screenshots: `runs/study/demo/shots/`. Numbers are in the step report.

## NOT built
The arm players V / P / X / A (the explore URL is a plain slideshow in the demo), the list of 16 places and the place
preparation tool, the presence items and the preference ranking, a "sitting finished" lock. The server does not stop a
participant from skipping the explore phase by calling the answer route directly (it is a measuring instrument for one
honest person). An existing viewer for arm X is published on npm as `@playcanvas/supersplat-viewer` 1.43.1, MIT (seen
2026-11-11; not installed).

## Items added in step 46
(The "NOT built" list above predates this: the presence items, the preference ranking and the sitting lock now exist.)
- **Seen before**: after the last question of a place, "Had you seen this place before today?" yes / no. Once only (second POST 409);
  the next place is served only after it; a reload shows it again. Then three 1-7 statements (`server.OPINION_STATEMENTS`, the
  ONE wording constant; the page holds no wording), then the next place. After the last place: one ranking of the arms shown.
- **Records** live in `<log>.items.jsonl` (the accuracy log is untouched): `seen_before`, `opinion`, `ranking`, `problem`
  (place, arm, sitting, reason, `partly_seen`). The page's item ids are opaque; item and lock screens carry no place name.
- **Problem lines**: one per attempt, written when the place now due reports `problem`; `partly_seen` when an `explore_ready`
  came since the last `offer`. The arm is always the design's. (The step-46 gap, `problem()` returning after "ready", is closed in step 57.)
- **Manifest**: `sittings` = a size (multiple of the arm count) or lists of place ids covering every place once; per place
  `nothing_to_show` = arms with nothing to explore (questions still asked, answers count).
- **Lock**: sitting k+1 only on a later local calendar date than the last record of sitting k; the same sitting resumes on its
  date. No switch anywhere; `Study(..., clock=)` is the only way to move the clock (tests). The demo `?fast=1` path is unrelated.
- **Pre-check**: `python -m afterframe.study.precheck --manifest M [--log REAL_LOG] [--port 5395]` (browser half
  `tools/study_precheck.mjs`). Runs a scratch copy of the study; hashes the real answer / session / items / blind logs before and
  after (change = exit 3); writes `runs/study/precheck.jsonl`; exit 0 only if every try is ready within 30 s.
- **Analysis**: `analysis.analyse(rows, design, items)` keeps its old keys (all places) and adds `variants` ("all places",
  "without flagged places"), `flagged_places`, `problem_lines_by_arm`, `opinion` ("Opinion — not accuracy", no test).
  `python -m afterframe.study.analysis --log L --private P` prints it. Proof: `tests/test_study_items.py`.

## A stop after exploring has started (step 57, PREREG section 16)
- `study/web/explore.html` `problem(reason)` now works while state is "loading" OR "running": player removed, clock stopped, red stop
  screen, ONE `POST /api/explore_event {event:"problem", reason, seconds}` (seconds = measured from the page's own "ready"; absent before
  ready), and `{type:"explore_problem"}` to the app. Causes: no ready in 30 s, an `{type:"error"}` from the player (before or after ready),
  and the participant's key Ctrl + Shift + P (only while running; before ready or after done it does nothing). No watchdog.
- Items line `problem`: place, arm, sitting, reason, `partly_seen`, wall_time and, when partly seen and a number came, `seconds_explored`
  (optional field, 0..100000). Reason "reported by the participant" for the key. No answer line; `/api/state` offers the same place with
  the same arm (the arm is the design's, the page cannot send one); reopening the page offers it again. Gap: after a stop the page stays on
  its stop screen (no "try again" button): the experimenter reopens the page.
- The key is named once, on the instruction page (`app.js` `instructions()`, shown once per page load before place 1). The player sits in an
  iframe: `players/common.js` (v, p) and `players/fake.html` forward the one combination by `postMessage({type:"stop_key"})`; the page
  above forwards it into the explore frame when it has focus. x.html (its inner viewer frame, since step 55c) and the A viewer (`study=1`, since step 55c) forward it too.
- Proof: `tests/test_study_stop.py` (server level + scripted browser through `tools/shot_stop.mjs`), pictures in `runs/study/stop_demo/shots/`.

## Arm A inside the study server (step 55c)
- Same origin: the viewer built by `npm --prefix viewer run build:study` (relative base, no public folder, output `viewer/dist-study`, git-ignored;
  rebuild it after any change in `viewer/src`) is served at `/players/a/app/<file>`; the scene at `/bundles/<place id>/<file>` from the folder the
  manifest names in `a_bundle` (relative to the manifest; files only, .json .bin .spz .ply .jpg .png; a path out of the folder, a folder, an unknown id = 404).
- Manifest A URL: `/players/a/app/index.html?bundle=bundles/<id>&study=1` (no scheme, host, port). `prep.VIEWER_URL` and prep's link under `viewer/public` are gone.
- `study=1` only: the viewer posts `ready` once (after a frame with splats > 0), `error` once (<= 200 chars: failed load, scene.json not OK, lost WebGL context)
  and `stop_key` (Ctrl+Shift+P) to the parent, always with `location.origin`; the fps / splats / view line is not shown (key help, the "no floor" notice and the
  `range:` line stay). Without `study=1` the viewer is as before. x.html forwards the stop key from its inner frame.
