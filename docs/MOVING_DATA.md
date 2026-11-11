# Moving-scene data (step 33, 2026-11-11) — DEV only, a wiring check and no method result

## 1. Sources and what the file lists showed
The authors' release of DyCheck iPhone sits behind a Google Drive sign-in (docs/DATA_SPLIT.md). Two public copies were
listed WITHOUT downloading a scene: zip files by their central directory (byte ranges, the Nerfbusters method,
`tools/fetch_partial_zip.py`'s reader; about 5-12 MB of metadata per archive), the tar.gz by its first 64 MB.
A third-party copy is a copy: it is not the authors' release and nothing in it was checked against theirs.

**Copy 1: Hugging Face dataset `sibicatleychandar/iphonedataset-shapeofmotion`** (not gated; the page and `README.md` say
`license: apache-2.0`, no other text). Authors' own side: the DyCheck repo `LICENSE` is Apache-2.0 and its
`docs/DATASETS.md` states no separate data licence (no line with "licen" in it); it says the iPhone data has "7
multi-camera captures and 7 single-camera captures" and that depth is "Only available for the training frames".
Lines 1-4 of the usability rule (1 handheld frames, 2 another fixed camera at the same time stamps, 3 per-frame lens +
pose in one frame, 4 a train / test rule):

| scene archive | bytes | members | handheld cam 0 frames | fixed cam 1 / cam 2 frames | camera json | splits | depth (cam 0) | covisible (fixed) | lines 1-4 |
|---|---|---|---|---|---|---|---|---|---|
| paper-windmill | 6,613,218,608 | 83,483 | 277 | 219 / 200 | all 696 | train 277, val 419 | 277 (1x, 2x) | 419 | PASS |
| block | 49,869,291,889 | 210,134 | 447 | 386 / 281 | all 1,114 | yes | 447 | yes | PASS |
| haru-sit | 6,186,525,168 | 42,263 | 200 | none | 200 | yes | 200 | none | FAIL (line 2) |
| mochi-high-five | 6,840,271,848 | 34,446 | 180 | none | 180 | yes | 180 | none | FAIL (line 2) |
| sriracha-tree | 10,227,702,250 | 94,589 | 302 | none | 302 | yes | 302 | none | FAIL (line 2) |
| creeper | 34,963,105,419 | 133,623 | 360 | none | 360 | yes | 360 | none | FAIL (line 2) |
| pillow | 47,131,784,040 | 112,593 | 330 | none | 330 | yes | 330 | none | FAIL (line 2) |
| teddy (`teddy_split.zip` + `.z01`, 38,945,176,744 B for the last part) | - | - | - | - | - | - | - | - | NOT LISTED: a multi-disk zip, the reader cannot open it |

Top level of every archive: one folder named after the scene holding `rgb/{1x,2x}/`, `camera/`, `depth/{1x,2x}/`,
`covisible/2x/`, `splits/{train,val}.json`, `scene.json`, `extra.json`, `dataset.json`, `metadata.json`, `emf.json`,
`keypoint/`, `points*.npy` and a `flow3d_preprocessed/` folder (a third party's tracks / masks / aligned depth: never used
as truth, not fetched). Naming: `<camera>_<frame>`, frames 5 digits. Image size at 2x: 360 x 480 (portrait), camera
jsons state the 1x size 720 x 960. The authors' layout I recalled (`rgb/1x|2x`, `camera/`, `depth/`, `covisible/`,
`splits/`, camera 0 handheld, 1 and 2 fixed) was right; one detail differs: the fixed cameras are the `val` split and
`covisible/2x/val/` is one level deeper than I recalled. Depth values are 0..1.29 (scene-normalised): metres NOT given
(`Scene.scale_m` = None); `scene.json` holds a normalising `scale` whose meaning in metres I did not verify.

**Copy 2: `JiaHWang/dycheck_eval`** (not gated, no licence stated, no card): `dycheck.tar.gz` 3,203,109,972 B (3.2 GB) and
`dycheck-begin_60-stride_1.tar.gz`. First 64 MB of `dycheck.tar.gz` (a partial list, 158 members, all
`dycheck/sriracha-tree/rgb/<frame>.png`): names carry NO camera id (`00301.png`), so handheld and fixed frames cannot be
told apart from the names. Not used.
**Fallback (HyperNeRF `vrig_*`)**: not listed, because Copy 1 passed.

## 2. What was fetched (anonymous Range requests, User-Agent `dataset-fetch/1`; `tools/fetch_partial_zip.py` imported, not edited)
Only `rgb/2x`, `camera`, `depth/2x`, `covisible/2x`, `splits` and the small jsons of two scenes. Skipped: `rgb/1x`, `depth/1x`
(1.0 + 0.77 GB for windmill alone), `flow3d_preprocessed/`, `keypoint/`, `points*.npy`, the five failing scenes, teddy.
| scene | folder | files | bytes on disk | planned range bytes | sha256 of the sorted `sha256sum` list of its files |
|---|---|---|---|---|---|
| paper-windmill | data/dycheck/paper-windmill/paper-windmill | 2,095 | 468,978,754 | 374,760,231 | a43ab56fbd867483285eda7371710f3d2549ec35d9cf2994959e8b1f3fcb7083 |
| block | data/dycheck/block/block | 3,349 | 712,932,515 | 565,264,079 | 74a4d53edd58834288a035998e3acdaf65f5281df0c783b68af291687ebfe9f4 |
Total about 0.94 GB of range requests; `SEAL OK` on both. The host serves no archive checksum.

## 3. The reader — `afterframe/ingest/dycheck_scene.py`
`load(scene_dir) -> Scene`: per frame name, camera, time id, K (3x3, 2x size), `c2w` (4x4, OUR axes x right / y down /
z forward), size, distortion (all zeros in both scenes); `Scene.train` / `Scene.test` from `splits/{train,val}.json`
(raises if either is missing); `fps` 30. The file's `orientation` is a world-to-camera rotation, so `c2w = [orientation.T | position]`;
intrinsics are divided by 2 (the camera files describe the 1x image). `python -m afterframe.ingest.dycheck_scene
--scene DIR --summary [--motion] [--camcheck --out PNG]`. Tests: `tests/test_ingest_dycheck.py` (5).
The orientation reading was fixed from the repository's own description before the check was run; the check is its proof.

## 4. Camera check (a wiring check, not a result)
Depth route: handheld pixels lifted with its depth, carried (z-buffer, nearest pixel) into a fixed camera at the same time
stamp, colours compared with the fixed camera's real photo over the pixels that land (PSNR, cap 60). Five stamps spread
over the common time ids. Controls: the other fixed camera's pose; the orientation read as camera-to-world. Bar: right
beats BOTH controls by >= 3 dB on >= 4 of 5 stamps (mean of the two fixed cameras).
| scene | stamps (time ids) | right dB | swapped dB | not converted dB | bar |
|---|---|---|---|---|---|
| paper-windmill | 77, 112, 205, 241, 276 | 16.05, 16.32, 17.21, 16.47, 16.00 | 11.95, 12.22, 12.16, 12.07, 12.03 | 11.86, 13.93, 12.83, 12.14, 11.94 | MET (not-converted gap 2.4 dB at t=112: misses 3 dB there; 4 of 5) |
| block | 0, 55, 262, 316, 446 | 19.79, 18.55, 18.30, 18.24, 17.32 | 10.05, 10.44, 9.76, 10.21, 10.10 | 13.87, 12.90, 10.36, 10.28, 11.58 | MET (5 of 5) |
Share of handheld pixels that land in the frame: windmill 83-100%, block 66-85%. PSNR of 16-20 dB is low because the
carried image has holes and wrong colours where the handheld camera could not see (the black areas) and the subject moves;
only the comparison with the controls means anything. Pictures (looked at; handheld | carried | real fixed photo; row 1 camera 1,
row 2 camera 2): `runs/moving/camcheck_paper-windmill.jpg` (t=205), `runs/moving/camcheck_block.jpg` (t=262). In both, pot / windmill /
bricks land at the right place and size in the carried image; the black wedges are what the handheld camera never saw.
Motion numbers (units of the scene, no metres): windmill 277 frames, 9.2 s, path 1.09, mean distance to the scene's middle 0.59,
swing 98.5 deg in total = 10.7 deg/s, first-to-last net angle 21.7 deg; block 447 frames, 14.9 s, path 1.53, distance 0.49,
swing 171.0 deg = 11.5 deg/s, net 13.3 deg. ("Middle" = point nearest all optical axes in least squares.) The plan decides later from these which scene circles a frozen subject.

## 5. Not verified
Whether the copy equals the authors' release; the data licence beyond the host's tag; metres; `scene.json` `scale`; the depth
being the iPhone lidar (the authors' README says so for the original); distortion is zero in these two scenes but other
scenes were not read; occlusion in the check is a nearest-depth buffer only; `rgb/1x` / `depth/1x` not fetched; teddy; five scenes have no fixed cameras in the copy (the authors say 7 of 14 captures are multi-camera; the copy lists 2 of the 7 listed here, teddy unknown).

## 6. Proposed registry row (the orchestrator edits the registry; this step did not)
`_add("paper-windmill", "dycheck", "DEV", "moving", "dycheck/paper-windmill/paper-windmill", False)` and
`_add("block", "dycheck", "DEV", "moving", "dycheck/block/block", False)` with `poses=None`-style flags NOT needed: cameras
come from `dycheck_scene.load`, not from COLMAP. Neither is an off-path static scene; keep them out of `scenes(set="DEV")` used by the static
lane (a separate dataset name "dycheck" and kind "moving" does that if the static lane filters on kind).

## 7. Proposed text for PREREG section 21 (for the orchestrator to place; this step did not edit that file)
> Source: a third-party copy (Hugging Face `sibicatleychandar/iphonedataset-shapeofmotion`, tagged Apache-2.0; the authors'
> release needs a Google sign-in), not the authors' release. Its file lists show the handheld camera and two fixed cameras
> at the same time stamps with per-frame lens + pose, depth for the handheld camera and co-visibility masks for the fixed
> cameras in 2 of 7 listed scenes (paper-windmill, block); the other five listed scenes have no fixed camera and are not used.
> Scene list: paper-windmill, block (both DEV; 2 scenes: nothing here can be called more than descriptive).
> Train = camera 0 frames (`splits/train.json`); test = camera 1 and 2 frames (`splits/val.json`), each scored against
> the training clip's camera path. Pixels that count: those with `covisible` = true in the fixed camera's mask (what the
> handheld camera could have seen). A scene whose handheld camera swings less than a to-be-fixed angle around a frozen
> subject is listed, not counted. The camera conversion (orientation is world-to-camera; K halved at 2x) was proven by a
> depth-reprojection check with two controls (docs/MOVING_DATA.md section 4).
