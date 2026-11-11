# Study players (step 34)

The four arms of the owner's user test and the page that shows them. Numbers below are from
`runs/study/players_demo/shot_players.out` (one full run of `node tools/shot_players.mjs`, Chrome for Testing 153.0.8010.12,
agent screen, a loaded machine: load average 12-20 of 32 threads, the GPU at 100% from a training job). Pictures are in
`runs/study/players_demo/shots/`. Everything here uses made-up clips and the garden bundle; no real test place was touched.

## What each arm shows

All four arms are shown full-window with nothing but a countdown on top. The clock is 180 s and starts when the player says it is ready.

**V, ordinary video.** A flat 16:9 clip, 1920 x 1080, cut from the middle of the prepared 360 clip with a 69 degree horizontal
field of view (a 26 mm-equivalent phone lens). The person can play, pause and scrub between the two fixed times. Looping is off,
sound is off. The picture cannot be turned or moved.

**P, 360 video.** The same prepared clip drawn on the inside of a sphere. It starts looking straight ahead (yaw 0, pitch 0) with the
same 69 degree field of view as V. Dragging turns the view (the picture follows the pointer: drag left, look right); the
arrow keys turn it 15 degrees a press. There is no zoom and no movement. Same play, pause, scrub, same two times, loop off, sound off.

**X, a third-party viewer.** `@playcanvas/supersplat-viewer` 1.43.1 exactly as shipped, showing a splat model of the place. The
person uses the viewer's own mouse and keyboard controls. The model is the same scene that arm A shows, so the difference
between X and A is the viewer, not the data.

**A, the Afterframe viewer.** The project's own viewer (`viewer/`, port 5391) with the same scene: walk with collision, snap to a
real photo, and the "not filmed" marking. It is another step's code and is not started or touched here (see Open items).

## Fixed rules

- Controls that are the same across V and P: play/pause, scrub bar, fixed start and end time (`t0`, `t1` in the URL), loop off, sound off.
- V and P share one source clip and one field of view (69 degrees); they differ only in whether the person can turn.
- The player draws a first frame, then says `{type:"ready"}` to its parent. If it cannot play it says `{type:"error", reason}`.
  Nothing else is sent. A player that says neither inside 30 s is treated as a problem by the explore page.
- A player makes no request to any other origin (counted: 129 requests over the whole run, 0 outside the study server).
- Codec: VP9 or AV1 in WebM only. H.264 is not promised: Chrome for Testing played an H.264 mp4 in both players (info only), a
  build without that codec would not.
- Hardware video decode is switched off in the test driver (`--disable-accelerated-video-decode`). With it on, on this machine, the
  3840 x 1920 clip made the browser lose its WebGL context about 0.7 s after loading (seen in every try; the picture stayed black
  and then came back). P now re-uploads the frame when the context is restored. The owner's browser decides for itself; the
  pre-flight page is the check.

## The explore screen

`/explore/<place>` (one page, any arm). It asks the server which player belongs to the place now due (the server picks the arm from
the design, the browser never sends it), shows that player full-window, and shows only a countdown. The 180 s clock starts when the
player is ready. If there is no ready within 30 s, or the player says `error`, the page shows "Technical problem - stop here and
tell the experimenter.", the server writes one line (`explore_problem`, place, arm, reason) to the session log, and the place is
NOT marked seen: the place stays due. The page and its answers carry no word of the true place and no truth value.

## What X is, and what it cannot do

| | |
|---|---|
| Package | `@playcanvas/supersplat-viewer`, version pinned to 1.43.1 (`afterframe/study/players/x/package-lock.json`) |
| Licence | MIT (from `npm view`) |
| Install | anonymous npm registry, `npm install --ignore-scripts --save-exact`; no script ran; no cloned repo built |
| Served | its own `public/` folder, unmodified, from the study origin at `/players/x/app/` (loaded in an iframe by `x.html`) |
| Start camera | the first TRAINING camera of the bundle, passed through the viewer's own `settings.json` (`cameras[0].initial`) |
| Other options used | `noanim=1` (the viewer's own switch; without it the camera flies off on its own and the screen never holds still) |
| Load time | about 4.4 to 5.1 s for a 372 MB, 1.5 million splat garden file, here |

It cannot: mark anything as "not filmed", measure how far from the filmed path you are, or hold the view to places the camera
saw. It has its own on-screen buttons and an "Animation" help panel, left as shipped. I did not check whether it stops you from
walking through walls. Alternative not used: `@mkkellogg/gaussian-splats-3d` 0.4.7 (MIT).

## Known answers and results

Clip: 3840 x 1920 equirectangular VP9, made-up (`afterframe/study/players/synth.py`): a large "F" on a dark plate straight ahead, a
red disc 90 degrees to the right, blue 90 left, green 60 up, magenta behind, yellow lines at plus and minus 34.5 degrees, and a
frame counter burned in as ten squares. The V crop is
`v360=input=equirect:output=flat:h_fov=69.0:v_fov=42.2726:w=1920:h=1080:yaw=0.0:pitch=0.0:interp=cubic`.

| Check | Result |
|---|---|
| A1 P start shows F centred, not mirrored | PASS corr_F 0.995 against its mirror 0.466. Control: a deliberately mirrored clip gives corr_F 0.466, mirror 0.995, and is caught. |
| A2 look right 90 shows the red disc; look up 60 shows the green disc | PASS red at (0.500, 0.500), green at (0.500, 0.499); six Right presses = yaw 90.00 |
| A3 V start: F centred, yellow lines at the edges | PASS lines at 0.0027 and 0.9965 of the width (error 0.0035 against the 1% line). Control: a 60 degree crop shows 0 yellow pixels (69 degree: 10,945). |
| A4 seek both to 3.0 s, counters agree | PASS V 90, P 90 (expected 90) |
| A5 not-a-video and wrong-codec clips give `error` and never `ready` | PASS, 0.1 to 0.5 s, for V and P, text file renamed .webm and an mpeg4-in-avi clip |
| A6 3840 x 1920 30 s VP9 in P, dropped frames under 2% | **GAP, not reliably met on this machine.** Five runs: 1.33%, 2.67%, 9.11%, 10.44%, 1.78% (the pre-flight page: 0.44%, 3%, 0%, 4.22%). The variation follows machine load; decode is in software with hardware decode off. Chrome 153 (Chrome for Testing). The owner's browser must be re-checked by the pre-flight page. |
| B1 X loads from the study origin and gives a ready signal | PASS, 4.4 to 5.1 s |
| B2 start picture shows the garden table, upright | PASS, read by eye: round wooden table, pot with a dried plant, a green ball under it, grass behind (`shots/B2_x_start.png`) |
| B3 own navigation moves the view | PASS still-camera noise floor 0.000, after a drag 46.1 (mean absolute difference, 0 to 255); keyboard W moved it by 40.5 |
| C1 ready / error / nothing | PASS 3 branches, each with a test; error screen after 0.5 s, silent after 30.2 s, two `explore_problem` lines logged, place still due |
| C2 no leak | `pytest tests/test_study_server.py tests/test_study_players.py`: see the report for the pasted line |
| C3 A and X use keyboard and mouse inside the page | X: PASS. A: OPEN, see below |
| C4 pre-flight page | PASS, one line written to `runs/study/preflight.jsonl` (demo run: `runs/study/players_demo/preflight.jsonl`) |
| C5 four demo pictures | V, P, X taken; A not taken (open) |

## Pre-flight (`/preflight`, made-up clips only)

Open once, in the browser used for the sittings, before the first sitting. It prints the browser and which codecs it says it can
play, plays the 30 s noise clip and prints dropped frames (green under 2%, red above), shows the F and asks "is it the right way
round" (Yes or No), asks the owner to press Right six times and name the colour in the middle (Red is right), tests pointer lock,
and writes ONE line to `runs/study/preflight.jsonl`. The two clips are made with
`.venv/bin/python -m afterframe.study.players.synth --out <clips dir> --preflight` and the server is started with `--clips <dir>`.

## What the place-prep tool must deliver per place

- `p_<id>.webm` (the 360 clip) and `v_<id>.webm` (its 69 degree forward crop, made with `synth.make_v_clip`, never a separately
  filmed clip): VP9 or AV1 in WebM, no sound track needed. P at 3840 x 1920 or smaller; the dropped-frame gap above argues for
  2880 x 1440 unless the pre-flight on the owner's machine is clean.
- Yaw 0 of the 360 clip = the walking direction. The first frame must show the place from where the person stands.
- `t0` and `t1` in seconds, the same for V and P, `t1 - t0` at least the length of the clock the person gets.
- X: one `.ply` (or `.spz`) of the scene and a `settings.json` whose `cameras[0].initial` is the first training camera
  (`afterframe.study.players.demo.x_settings`).
- Manifest `explore` entries per arm, URLs as in the contract: `/players/v.html?src=URL&t0=S&t1=S`,
  `/players/p.html?src=URL&t0=S&t1=S`, `/players/x.html?content=URL&settings=URL&noanim=1`, and the A viewer URL.

## Proposed text for PREREG section 16, a player that fails to load

> If the player for a place does not say it is ready within 30 seconds, or says it cannot play, the sitting stops for that place.
> The experimenter is told. One line (place, arm, reason) is written to the session log. The place is not marked seen and no
> answer is recorded. The same place is offered again with the same arm after the cause is fixed; the arm is never changed to get
> a place through. A place that cannot be made to load for any arm is dropped from the whole test for all arms and listed as dropped
> with its reason. The number of problem lines per arm is reported beside the results.

## Open items

- Arm A inside the explore screen is not checked: port 5391 did not answer (HTTP 000) at the start and again at the end of this step.
  The viewer is another step's and was not started. Command to start it and then check: `dev-server.sh start afterframe` then
  `node tools/shot_players.mjs C5` (the manifest's A line is `http://127.0.0.1:5391/?bundle=bundle_garden_30k`).
- A6 under 2% is unproven (see above). The pre-flight page decides on the owner's machine.
- The four arm players have not been run in the owner's browser.
