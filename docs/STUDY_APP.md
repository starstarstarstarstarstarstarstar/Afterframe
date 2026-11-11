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
