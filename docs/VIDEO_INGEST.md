# VIDEO_INGEST — what happens to a phone clip before anything else sees it

Code: `afterframe/ingest/video.py` (CPU only, system ffmpeg/ffprobe). CLI:
`nice -n 10 .venv/bin/python -m afterframe.ingest.video CLIP --out DIR [--max-frames N] [--prepare WORKDIR]`.
Tests: `tests/test_ingest_video.py` (synthetic clips with a bar code of the frame index in every frame; each test has a control arm).

## Part A: `extract_frames(video, out_dir, max_frames=200, long_side=1600)`
1. Probe (size, rotation, duration, frame rate, pixel format, colour transfer, codec). Time of every frame = its presentation
   timestamp, never its index (phones record variable frame rate).
2. Cut the clip into `n = min(max_frames, frames)` equal TIME windows; keep the sharpest frame of each window (variance of the
   Laplacian of the grey frame reduced to 480 px). One frame per window: even coverage, no instant taken twice. A window with no
   frame (a gap in a variable-rate clip) keeps nothing.
3. Frames are written upright (the display rotation is applied and recorded), as `frame_NNNNN.jpg` quality 95, reduced by the
   smallest whole factor that brings the longer side to 1600 px or less (area averaging, remainder cropped first = PREREG section 8).
   No colour change of any kind. `frames.json` lists, per kept frame: source index, timestamp, sharpness, window median sharpness.
4. HLG / PQ (or a clip tagged so) is converted to 8-bit BT.709 with zscale + mobius tone map and `hdr_converted: true` is recorded.
   If the conversion fails the run refuses and leaves no frames. Tone map choice: hable measured 44 grey levels too dark on a
   mid-grey HLG test clip (84 against 128), mobius 126; mobius kept mid-tones. 10-bit SDR is only reduced to 8 bit.
- Refusals: no such file / not a readable video; no video stream; under 2 s; under 20 decodable frames; frames not in presentation
  order; failed HDR conversion; `max_frames` over 400 (the camera step refuses more).
- Warnings (written to frames.json and stderr, never fatal): fewer than 60 frames kept; median sharpness of the kept frames under
  half that of the sharpest tenth of the kept frames (blurred clip); portrait orientation; a gap between neighbouring kept frames
  above 3x the median gap.

## Part B: `prepare_frames(frames_dir, work_dir, seed=0, num_threads=8, camera_model="RADIAL")`
One shared camera with radial terms, estimated on the chosen frames by pycolmap 4.2.1 (CPU, exhaustive matching, incremental
mapper). Model RADIAL (f, cx, cy, k1, k2): the lens of a phone's main camera is well described by two radial terms; OPENCV adds
tangential terms and a second focal length that 150 frames of one walk cannot pin down, and SIMPLE_RADIAL (one term) is the
fallback. pycolmap holds the principal point at the image centre. Every registered frame is undistorted with the ESTIMATED
coefficients through `normalise.Rectifier` (alpha 0, valid rectangle; no change to normalise.py was needed) and written as
`images/` + `sparse/0/` (PINHOLE), readable by `load_colmap_scene(dir, images="images")`. Frames that did not register are
listed in `scene_meta.json` (`not_registered`).

## Part C: a clip with a known answer (aloe pass A, DEV scene)
Clip: 265 pass-A photos of `nerfbusters/aloe` (images_2, 540x960, name order, no `frame_1_` file) as 30 fps mjpeg q2,
`runs/video/aloe_passA.mkv` (8.83 s). Script: `runs/video/partc.py` (stages clip, extract, prepare, compare).
| What | Number | Source |
|---|---|---|
| frames kept | 150 of 265 decoded (150 windows, none empty) | `runs/video/aloe/frames/frames.json` |
| kept frame vs its dataset photo | PSNR min 37.7, median 38.6 dB; control (photo 5 places on) max 17.5 dB | partc.py extract |
| registered | 150 / 150, reprojection error 0.389 px, 54,317 points, 543 s on 8 threads | `runs/video/aloe/scene/scene_meta.json` |
| estimated lens (540x960) | f 871.2 px, k1 0.1071, k2 -0.1781, no tangential | same |
| dataset lens (540x960) | fx 842.4, fy 839.8, k1 0.0681, k2 -0.1261, p1 -0.0008, p2 -0.0011 | transforms.json |
| camera centres after one best-fit move/rotate/scale (`align_cameras`) | residual median 0.159 %, max 0.316 % of the 16.2-unit path | partc.py compare |
| same, dataset cameras shifted by 10 places (control) | median 2.37 %, max 6.93 % | same |
| rotation difference | median 1.355 deg, max 1.619 deg (control: median 7.64, max 19.06) | same |
Rotation median is ABOVE the 1 degree line named in the brief. Diagnostic (not the stated comparison): the rotation that
`align_cameras` fits from camera centres alone is 1.348 deg away from the best single rotation fitted from the camera
orientations; with that one, the per-frame difference is median 0.350, max 0.623 deg (centre residual then 0.369 % median).
So the gap is a near-constant tilt of the whole fit, consistent with a nearly flat, hand-held path (centres barely constrain
the tilt), not frames drifting. This is an explanation from numbers, not proof.
Looked at (`runs/video/aloe/check/`): `centres.png` the two paths lie on top of each other along the whole loop;
`frame_vs_photo.png` the kept frame and its dataset photo are the same picture; `distorted_vs_undistorted.png` the pavement
joints are straight in both, but this lens is mild: the undistortion moves pixels by median 1.7, at most 3.6 px of 960, so
this picture cannot confirm the coefficients by eye. Registration is 100 %; the only flag is the rotation line above.

## NOT tested
No real phone clip; no HEVC (the test clips are mjpeg/ffv1); no stabilised clip; no rolling-shutter case; no clip with a
moving person; no audio-only / multi-stream container; HLG tested on a synthetic clip made from SDR frames (tone map not checked
on real highlights); `prepare_frames` is exercised only by the aloe run (9 min), not by a unit test; one scene, one seed;
a 4K clip (reduction factor 3) is covered by arithmetic only.

## Proposed wording for PREREG slot S8 (the orchestrator decides; this file does not edit PREREG)
"S8 owner footage: frames are chosen by `afterframe/ingest/video.py`: the clip is cut into at most 150 equal time windows by
presentation timestamp and the sharpest frame (variance of the Laplacian) of each window is kept, upright, reduced once by the
smallest whole factor that brings the longer side to 1600 px or less. HLG/PQ video is tone-mapped to 8-bit BT.709 first. Camera
estimation on those frames uses one shared camera with two radial terms (COLMAP RADIAL); every registered frame is undistorted
with the estimated coefficients (alpha 0, valid rectangle) before any method or the evaluator sees it. Frames that do not
register are listed and dropped. The pipeline was checked once on a clip built from Nerfbusters aloe pass A (150/150 registered,
camera centres within 0.32 % of the path, rotation median 1.36 deg against the dataset cameras)."
