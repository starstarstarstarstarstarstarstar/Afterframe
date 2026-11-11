# MAKE — one command from a video to a place you can walk around in

For someone who has never seen this repository. What to film: `docs/CAPTURE.md` (landscape, slow, one continuous clip,
stabilisation off). This page is only about turning that clip into something the browser viewer opens.

## The command
```
cd ~/Projects/Afterframe
taskset -c 0-7 nice -n 10 tools/afterframe make MY_CLIP.mp4 --out runs/make/myplace
```
`--help` lists the options: `--steps` (default 30000, the stock count; use 7000 for a quick smoke model), `--max-frames`
(150), `--priority`, `--stage` (stop after this stage), `--force`, `--no-wait` (submit the GPU job, print its id and the
line that resumes, exit 0). It needs the shared GPU queue to be running (`afterframe-gpuq`).

## What it does (four stages; times are from the one test clip: 8.8 s, 150 frames, 540 x 960, aloe pass A)
1. **frames** (3 s) - picks the sharpest frame of each time window, upright, at most 150 frames, 1600 px. -> `DIR/frames`
2. **cameras** (519 s on 8 cores) - finds where the camera was for every frame and removes lens distortion. -> `DIR/prepared`
3. **model** - the baseline "A1": it finds the cameras AGAIN from the prepared frames (613 s; on purpose, because that is
   exactly what the benchmark's baseline does) and trains the 3D model with the stock trainer (7,000 steps: 166 s of
   training, 4.7 GiB peak GPU memory; 30,000 steps takes several times longer). Training goes through the GPU queue
   and may wait behind other jobs. A 5-frame check (`DIR/model/wiring.json`) draws trained frames from their own cameras
   and from a camera 10 frames away; the right camera must be 5 dB better on all five. -> `DIR/model`
4. **bundle** - packs the model for the viewer (at most 1.5 million splats, collision grid, the photos). -> `DIR/bundle`

Not done: reusing the first stage's cameras to skip the second camera search. That would be a different program from the
one the benchmark measures; it would be a speed-up nobody has measured.

## Open the result
`make` prints two lines. In short: `ln -s $PWD/DIR/bundle viewer/public/NAME`, `~/.local/bin/dev-server.sh afterframe start`,
then open `http://localhost:5391/?bundle=NAME`. Keys: W A S D walk, mouse look, F snap to the nearest filmed photo,
H switch "not filmed" shading on and off. **Not filmed** means: fewer than 3 training cameras saw that part of the model, or
they all looked from nearly the same direction (less than 5 degrees apart); it is drawn flat grey instead of guessed.
On the garden scene this shading was measured to be only partly trustworthy (`docs/VIEWER.md`, `docs/HONESTY_DEV.md`).

## Resume
Run the same command again: a stage with the same inputs is skipped ("already done"). A changed clip or `--max-frames`
redoes that stage and marks the later ones stale (their folders are deleted so a stale bundle cannot be opened).
`--stage frames --force` redoes frames. A job that is still queued is picked up again, not submitted twice.
Everything is recorded in `DIR/make.json` (inputs, start/end, seconds, outcome, peak GPU memory, job ids).

## When it stops (one sentence, exit code 2, log in `DIR/make.log`)
- "... is not a video file the tools can read" - wrong file; export it again as .mp4 or .mov.
- "fewer than 30 frames kept (N)" - the clip is too short or too still; film a longer, slower walk.
- "the cameras could not be found: N of M frames placed" - fewer than 3 frames were placed (the baseline's own rule). Film with
  more overlap, texture and light. A single repeated still image takes about 7 minutes to fail this way.
- "the GPU job ID failed; last lines of its log" - read `runs/queue/logs/ID.log`; then `--force --stage model` to retry.

## Queued full run
`runs/make/aloe`: the 30,000-step run of the aloe clip, queued at normal priority as job `20261111-213445-408496` (it
waits behind other jobs, hours). Finish it with
`tools/afterframe make runs/video/aloe_passA.mkv --out runs/make/aloe --steps 30000`.

## What this has NOT been through (honest list)
Only one clip, built from 265 still photographs of one tabletop scene, pass A of a DEV scene. No real phone video, no HEVC or
10-bit, no stabilised or rolling-shutter footage, no landscape clip (the test clip is portrait; the tool warns), no clip over
150 usable windows, no moving objects. The viewer's walking height, speed and collision were tuned on the garden scene only. On the smoke bundle of this clip
(`runs/make/aloe_smoke`, 1.5 M of 3.03 M splats) the first view and the F snap worked, but WALK mode broke: the scene's
"up" came from a downward-looking capture, the ground estimate was 92 spacings below the path, and after walking 20 spacings
the view was black (`viewer/src/main.ts:44`, `afterframe/export/collision.py:14,60`). Use fly mode (M) on such a clip. The wiring check is on images the model was trained on: it shows the cameras
are hooked up, it says nothing about quality.
