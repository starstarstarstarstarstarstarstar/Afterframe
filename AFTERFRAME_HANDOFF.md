# Afterframe — Impossible Door feasibility sprint: handoff

Written 2026-11-19, 22:36 to 23:45 local. One sprint, one question: can a player walk through a doorway that joins two separately
reconstructed real places, in the existing browser viewer stack, with collision, without hiding what was never filmed?

**Open it** (the viewer's dev server on 5391 must be up; it was, pid 2326387):
`http://localhost:5391/door.html?world=door1` (apartment → garden) · `http://localhost:5391/door.html?world=door2` (apartment → barn, see 1.7)
Drag to look, W/A/S/D to walk, shift = fast. Walk straight ahead: the door is 2.2 m in front of you.

All numbers below are from this sprint's own runs; files under `runs/door/` (git-ignored, on this disk).

## 1. Confirmed working capabilities

Before the sprint (Phase 1, measured this session):

1.1 The viewer (`viewer/src/main.ts`, Spark 2.4 + three.js) loads ONE bundle, has fly and walk modes, a bit-grid collision test,
    snap-to-photo, the honest / tidy views and the guess layer. No video upload in the browser: video goes through the command
    line (`tools/afterframe make CLIP…`), about 1 h for the four-clip apartment (SfM 56 min, training 8 min: `runs/make/owner_room4/make.json`).
1.2 Walking worked in exactly one bundle family: the public garden photo set. Reproduced: `shot_viewer.mjs collide` on
    `bundle_garden_30k`: 29 of 29 path legs reached, worst stall 0 s (`runs/door/phase1/garden`).
1.3 **Every bundle built from the owner's video refuses to walk** (`walk: false` in all 44 owner bundles in `viewer/public`; the
    apartment's reason: "the dominant surface lies below only 24% of the path cameras"). The floor finder fails on them.
1.4 **All five owner clips are one apartment** (`data/owner/{passA,land1,corners}`: IMG_1052 to IMG_1056; frames looked at).
    There is no second owner-filmed place on this disk.
1.5 Python tests before any change: 2 failures, both older than this sprint and unrelated to it
    (`test_cand_table…todays_garden_manifest`, `test_eval_run_dev…matches_the_snapshot`: stored snapshots that later runs outgrew).
    After the sprint: the same 2 failures, 1,537 passed (1,530 before + 7 new; an 8th was added after that run and passes on its own). Logs: `runs/door/pytest_before.log`, `pytest_after.log`.
1.6 The existing frame-rate command (`shot_viewer.mjs bench`) returns impossible rates (34,285 fps; the known failed canvas read).
    This sprint's bench uses the repaired read and counts read errors (0).

Built in the sprint and verified (Phases 2 and 3):

1.7 **Two independently reconstructed places in one page**, each loaded from its own unmodified bundle:
    door1 = the owner's apartment (phone video, 1,200 frames, 877,006 splats) + the public garden (photo set, 1,500,000 splats);
    door2 = the same apartment + "Barn" (public Tanks and Temples scene, 410 video frames, 1,500,000 splats; bundle exported in
    this sprint from the existing model `runs/dev/Barn/ref_oracle_s0`, no new training). door2 needed no code change: one spec file.
1.8 **A doorway you can walk through in both directions.** 0.9 m × 2.0 m opening; position, heading, pitch and eye height are
    carried across exactly (the crossing changes x by the layout offset and nothing else: asserted to 1e-9).
1.9 **Seeing through the door**, by the splat library's own two-pass portal machinery (`SparkPortals`' two renderers and clipping
    shader, one shader line changed from a disk to a rectangle). Checked against an independent reference (the destination drawn
    alone from the matching pose): 40.8 / 80.7 / 60.2 dB inside the opening at three poses, 81 to 83 dB outside it.
1.10 **Continuity at the threshold:** the picture 5 cm before the door plane against 5 cm after it = 17.85 dB; the next 10 cm
    step inside the garden, no door involved = 17.86 dB. The crossing is as smooth as any other step. First frame after a
    crossing: 70.4 dB from the settled picture.
1.11 **Collision in both places** from each place's own occupancy grid: 16 six-second walks (8 headings × 2 places) never stand
    in a solid cell; with the grid switched off the same walks do (146 steps), so the check can fail. Grid reading known answer:
    516 of 516 and 505 of 505 sampled solid cells read solid through the place's matrix.
1.12 **Walking for the owner's apartment** (new: it could not walk before), on the floor plane measured earlier from
    floor-labelled sparse points (`runs/investigate/26-ceiling-pixels/lead/floor_plane.json`), cameras 1.66 to 2.01 units above it.
1.13 **Preloading with a closed door:** the first place is usable in about 2 s; while the destination loads the opening is a
    closed constructed panel that is solid; it opens when the destination is in (tested with the destination held back 6 s).
1.14 **Observed and synthetic kept apart.** Nothing is added to either reconstruction. The page constructs only the door frame
    and the closed panel, drawn in one flat teal that nothing else uses, and says so on screen. Where nothing was reconstructed
    the flat grey backdrop shows and the readout names it. Share of the picture that is backdrop: 0.5 % at the start, 23.3 % at
    the threshold, 13.6 % and 19.1 % in the garden (sky was never reconstructed).
1.15 **Provenance on screen and in the world file:** which place you are in, how it was captured (phone video / photo set),
    by whom, the source clips, the camera count; in `world.json` also the model folder, the training list, a hash of the
    bundle's `scene.json`, the floor's source and the scale assumption.
1.16 **The edge of what was filmed:** the walker cannot go further than 2.5 m from the nearest filmed camera position; the
    readout says why it stopped. Without it the walker left the apartment through an unreconstructed wall (8.25 m from any
    filmed camera): reproduced automatically.

## 2. Files changed

New, nothing existing was modified (the main viewer page is untouched):

| File | What it is |
|---|---|
| `viewer/door.html`, `viewer/src/door.ts` | the door page: two bundles, walking, collision, the three drawing modes, test API `window.__door.api` |
| `tools/door_world.py` | bundles → `world.json`: floor, scale, door placement by one written rule, top-down check pictures |
| `tools/shot_door.mjs` | browser driver: `look`, `walk`, `load`, `bench`, `latency`, `compare`; exit 1 on a failed check |
| `tools/door_compare.py` | scores the through-door pictures against the reference and the threshold step against its control |
| `tests/test_door_world.py` | 8 planted-answer tests: the placement rule, the matrix, the walker's column, the floor fit |
| `AFTERFRAME_HANDOFF.md` | this file |

Not in git (ignored paths): `runs/door/door1/` and `runs/door/door2/` (spec, world file, top-down pictures),
`runs/door/bundles/barn` (bundle exported for door2), `viewer/public/worlds/door1|door2` and `viewer/public/door_barn` (links),
`runs/door/check*/` (every picture and `checks_*.json`).

## 3. Commands to run the demo

```bash
cd ~/Projects/Afterframe
ss -ltnp | grep 5391            # the viewer's dev server; if nothing listens: (cd viewer && npm run dev)
# open in a desktop browser:
#   http://localhost:5391/door.html?world=door1                  the default: library two-pass door
#   http://localhost:5391/door.html?world=door1&portal=centre    one-pass alternative (soft, bleeding edges)
#   http://localhost:5391/door.html?world=door1&portal=cut       no view through the door (hard cut)
# rebuild a world file from its spec (1 s, CPU; LOOK at runs/door/door1/topdown_*.png afterwards):
.venv/bin/python -I tools/door_world.py --spec runs/door/door1/spec.json --out runs/door/door1
# a new pair of places: copy runs/door/door1/spec.json, name two bundles that are linked in viewer/public, give a floor plane for
# a bundle without ground_height, run the line above with a new --out, link it: ln -s $PWD/runs/door/<name> viewer/public/worlds/<name>
```

## 4. Test commands and measured results

```bash
.venv/bin/python -m pytest tests/test_door_world.py -q                       # 8 passed
(cd viewer && npx tsc --noEmit)                                              # clean
OUT=runs/door/check node tools/shot_door.mjs all                             # every browser check, all three modes (about 12 min)
.venv/bin/python -I tools/door_compare.py --dir runs/door/check              # picture scores -> compare.json, compare_sheet.jpg
OUT=runs/door/check2 WORLD=door2 node tools/shot_door.mjs walk               # the second world
```

Browser checks, door1, 1600 × 900 (bench 1920 × 1080), RTX 4090, Chromium 1243 in the agent screen:

| Check | spark (library two-pass) | centre (one pass, per splat) | cut (no see-through) |
|---|---|---|---|
| A→B and B→A: one crossing each, back at the start within 3 cm | pass | pass | pass |
| crossing changes position by the layout offset only; yaw, pitch, eye height unchanged | pass | pass | pass |
| oblique crossing (30° off axis, pitch 0.2) keeps heading and pitch | pass | pass | pass |
| door met from behind: solid, panel shown; frame post: solid | pass | pass | pass |
| collision sweep, both places: steps inside a solid cell | 0 | 0 | 0 |
| through the door vs destination alone, interior, 3 poses (dB) | 40.8 / 80.7 / 60.2 | 17.4 / 18.7 / 18.5 | (no view) |
| same, 8 px band on the opening's outline (dB) | 22.6 / 85.0 / 24.8 | 13.6 / 14.2 / 12.7 | — |
| outside the opening vs this place alone (dB) | 82.6 / 83.1 / 81.0 | 54.3 / 50.2 / 51.4 | — |
| threshold step vs the next 10 cm (dB) | 17.85 vs 17.86 | 17.86 vs 17.86 | **7.69** vs 17.86 |
| ms per drawn frame, 1920 × 1080, four poses (fps of the slower of two runs) | 3.8 to 4.8 ms (210 to 263 fps) | 1.4 to 2.7 ms (366 to 489 fps) | 0.7 to 1.7 ms (587 to 1,009 fps) |
| same, earlier run with the machine busy (load 30: test suite + a GPU export) | 7.0 to 9.6 ms (104 to 124 fps) | 3.7 to 6.4 ms (157 to 260 fps) | 1.8 to 3.8 ms (264 to 347 fps) |
| after a crossing: first frame vs the settled picture (dB); time until the picture stops changing, 5 runs | 70.4; 116 to 216 ms | 70.7; 86 to 161 ms | 7.6 (the cut itself); 58 to 167 ms |
| after a 180° turn on the spot: the same | 14.6; 158 to 182 ms | 14.5; 89 to 163 ms | 15.6; 61 to 69 ms |

The frame-time rows time the DRAW (a tight loop of draws, each closed by a one-pixel read, 0 read errors); the splat sort runs
beside it and is what the two "time until the picture stops changing" rows measure. The two-pass door costs 2 to 3 times a
single pass and stays far above the display's rate on this card. 2,377,006 splats are loaded in every mode.

Controls that had to fail and did: grid off → 146 steps inside solid cells; leash off → walker 8.25 m from any filmed camera;
destination held back → no crossing, 35 blocked steps; placement test without the view term → corridor points the other way.

Loading (local dev server, files as found in the browser cache; `scene.ply` 217 MB + 372 MB): first place usable 1.7 to 5.6 s,
both places 3.9 to 13.4 s over six page loads. Not measured: a cold cache, a network.

door2 (apartment ↔ barn), `runs/door/check2/checks_walk.json`, spark mode: 19 of 19 checks pass (both directions, oblique
crossing, door from behind, post, grid reading 516/516 and 506/506, collision sweeps 0 steps inside solid, the three controls).
Pictures looked at (`runs/door/look_door2/`): the apartment's door opens on the barn yard, the player stands on the concrete at a
plausible height, the picture is continuous across the threshold.

**A floor fit that failed its known answer (recorded, not hidden).** The barn bundle, like every owner bundle, has no floor from
the existing finder ("the dominant surface lies below only 42% of the path cameras"). A splat-only plane fit was added to
`door_world.py` (`"floor": "fit"`) and tested first on the apartment, whose floor is known from sparse points:
"largest plane below the cameras" found the table-top layer (mean camera 0.90 units above it, truth 1.82); "lowest substantial
plane" found a slanted plane (1.37 to 1.40 above, 5 to 10° off, three seeds). It does not find the apartment's floor.
On the garden it lands within 0.05 units of the bundle's own ground. door2 uses it for the barn, **checked by eye only**; the
world file says so in the floor's `source`. The apartment keeps the sparse-point plane.

A prediction that failed: handing the two renderers over at the crossing (so each camera keeps "its" splat order) was expected to
remove a stale-order flash. Measured with and without: first frame after the crossing 70.4 dB from the settled picture in both
arms, same settling time. The order is by depth along the view axis, which a sideways jump does not change. The hand-over was
removed (`runs/door/check/checks_latency_with_handover_arm.json` keeps the first, weaker run of both arms).

## 5. Known limitations

- **Only one of door1's two places comes from video.** The garden is a public photo set. The owner has filmed one place.
  What is needed for the brief's sentence to be true of the owner's own footage: one more clip of a DIFFERENT place, filmed like
  IMG_1053 to 1056 (walking, about 30 s to 2 min); nothing else. door2 uses a public video-derived scene in its place; that its
  410 frames come from a video is the benchmark's own description, not something a file on this disk proves.
- **The barn's floor in door2 is a fitted plane checked by eye only**, from a fitter that fails on the apartment (section 4).
- **The view back into the apartment is smeared** (look at `runs/door/check/sheet_look_spark.jpg`, last tile). The door rule could
  put the first view of the door on a filmed direction (0° off) only by leaving the view out of the door 48° off any filmed
  direction. The door shows the apartment model as it is away from its filmed views; nothing was painted over it.
- **Scale is an estimate.** Each place is scaled so its median filmed camera height is 1.6 m. No tape measure exists for either.
  The apartment's ceiling comes out at 2.58 m under this assumption (2.8923 units × 0.8906), which is plausible, not verified.
- **Collision is the occupancy grid only**: cells of 7 cm (apartment) and 17 cm (garden) in door-world metres, no slopes, no stairs,
  no mesh. Unreconstructed walls have no cells; the 2.5 m leash stands in for them and is a rule, not geometry.
- **The door stands free in the room**, where the corridor rule found clear floor. It is not fitted to a real doorway or wall.
- **One renderer setting for two places**: splat padding follows the place the player is in (per pass in spark mode); not scored.
- **The honest / tidy / guess views of the main viewer are not in the door page.** It draws raw splats.
- **The two-pass mode never lets the splat sort go idle** (each renderer re-dirties the other's): the picture is right, the CPU
  keeps sorting. After a 180° turn the first frame is 14.6 dB from the settled one in every mode, settling in 0.07 to 0.3 s:
  the library's asynchronous sort, also true of the main viewer.
- **Not built:** a production build entry for `door.html` (it runs on the dev server), more than one door, moving scenes,
  video upload in the browser, multiplayer.
- **Not tested:** frame rate on anything but this RTX 4090; a person other than the test script walking it.

## 6. Next highest-value experiment

**Make video-built bundles find their own floor**, measured on the one case with a known answer: the apartment, whose floor
plane exists from floor-labelled sparse points. Reason from this sprint's evidence: the door, the crossing and the see-through
passed on the first working build; what had to be supplied by hand both times was the floor. The existing finder fails on all
44 owner bundles and on the barn, and this sprint's two splat-only rules both missed the apartment's floor (section 4). The
route with evidence behind it is the one that produced `floor_plane.json`: labelled sparse points, run inside the bundle export.
Success line, fixed now: the automatic floor within 2° and 0.05 units of `floor_plane.json` on the apartment, the barn's floor
within the same of a hand-checked plane, `walk: true` in both bundles, no `floor` entry needed in a door spec.

Alternatives: (a) fit the door to a real doorway or wall of each place (plane from the existing wall finder) so it stops
standing free in the room — better look, no new capability; (b) a second owner-filmed place — the only way to make the brief's
sentence true of the owner's footage, and it costs the owner one clip.

## 7. PASS / FAIL

| Requirement of the brief | Verdict | Evidence |
|---|---|---|
| Two independently reconstructed environments | PASS | 1.7 |
| Both "reconstructed from ordinary video" | PARTIAL: door2 yes (owner's phone video + a public benchmark's video frames); door1 no (the garden is a photo set); never two places of the OWNER's video, only one exists | 1.4, 1.7 |
| Collision geometry suitable for navigation | PASS with limits | 1.11, 1.12, 1.16; grid only, leash for missing walls |
| Portal / doorway transition | PASS | 1.8, 1.9 |
| Coherent position, orientation, movement across it | PASS | 1.8, 1.10 |
| Stream or preload the destination | PASS (preload; no streaming) | 1.13 |
| Observed geometry separated from synthetic | PASS | 1.14 |
| Source-capture provenance preserved | PASS | 1.15 |
| Runnable browser demonstration | PASS | section 3; pictures looked at |
| Both directions, collision, orientation, missing geometry, loading, frame rate tested | PASS | section 4 |
| An alternative rendering / navigation baseline evaluated | PASS | two: `centre`, `cut` |

**Prototype: PASS as a feasibility result** — the doorway mechanism works and is measured, on the existing stack, with no change
to the main viewer. **Not a pass for "two places from the owner's ordinary video"**: that needs a second filmed place. door2 shows the same code joining the owner's video to another video-derived place.

---

## Addendum (2026-11-27 01:38): the endless room ("horror mode")

The owner asked for the apartment made endless, like a mirror maze built of the place itself, dark, walls removed. Agreed in a
question round first: tiled block, all four walls cut, dim with a fade to black plus a torch, a fixed light per copy, solid furniture.

**Open it:** `http://localhost:5391/maze.html?world=maze1` (drag = look, WASD = walk, shift = fast, F = torch).
Switches: `&reach=M` (metres drawn; default 14), `&mood=0` (no dark), `&tint=0`, `&flip=0` (copies not mirrored), `&nocollide=1`.

**What it is.** `tools/maze_cell.py` cuts one 3.5 x 6.0 m block (246,574 of the room's 877,006 splats) out of the apartment by a
written rule (largest rectangle with a seen floor, within 2.5 m of a filmed camera, no edge along a wall, one walkable region
touching all four edges) and writes `runs/door/maze1/` (`cell.ply`, `collision_cell.bin`, `maze.json`, `topdown.png`).
`viewer/src/maze.ts` draws that block 63 times round the player (every copy shares one copy of the data), every second copy
mirrored, so each block edge is a mirror plane. The page says on screen that this is an altered recording and what it made up.
Nothing in the main viewer, the door page or any bundle changed.

**Measured** (`runs/door/maze_check/checks_*.json`, command `OUT=runs/door/maze_check node tools/shot_maze.mjs all`): 40 of 40.
- A mirrored copy is the mirror image: 9 of 9 views from a mirrored copy match the home view (flipped) at 48.6 to 66.5 dB;
  control with mirroring off: 12 to 17 dB.
- Block edges: in the dark page the step across an edge changes the picture no more than the 10 cm steps beside it (4 of 4).
  Without the dark, a walk along the line of sight dips 1.3 to 1.9 dB at the edge (the last drawn row moves): recorded.
- Walking: 50 m out and back through 14 edges with no collision and an exact return; furniture stops the walker in 7 of 8
  headings and never lets it inside; walks started in mirrored copies are the mirror images (7 of 8 exact to 1e-9 m, the eighth
  starts 1e-9 m off and is amplified at a furniture corner); grid-off control passes through furniture; 3 km out the view is the home view (50 dB).
- Frame rate at 1920 x 1080: 344 fps (15 copies), 150 (35), 90 (63, the default), 73 (77).

**Limits found.** More than about 20 million splats in one frame draws nothing (20.65 M drew, 23.4 M was black): the page cuts the
reach to fit and says so. The cutting rule first accepted a passage half a map cell narrower than the body (found by its
planted-answer test, fixed; the block changed from 7.5 x 2.8 to 3.5 x 6.0 m). A staircase wall stands inside the block and stays.
Light is per splat centre, so a tinted copy ends in a hard line. No sound, no altered furniture, nothing generated.
