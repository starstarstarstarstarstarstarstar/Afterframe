# PINS_DATA — downloaded dataset archives (step 06, 2026-11-11)

Server size = `Content-Length` of a HEAD request, equal to the bytes on disk; ETH3D publishes no checksum, so md5 is of our own
download (a record, not a verification against the source). Files: `data/eth3d/_dl/` (git-ignored), unpacked to `data/eth3d/<scene>/<scene>/`.
Licence of the ETH3D data: Creative Commons Attribution-NonCommercial-ShareAlike 4.0 (text on https://www.eth3d.net/datasets, read directly).

| archive URL | bytes | md5 |
|---|---|---|
| https://www.eth3d.net/data/courtyard_dslr_undistorted.7z | 500990569 | 294953c8444e0142370bbd6ff98d6961 |
| https://www.eth3d.net/data/courtyard_scan_clean.7z | 304294338 | e914245f006821ac26946ee538be95a4 |
| https://www.eth3d.net/data/courtyard_dslr_scan_eval.7z | 182151847 | 38b7b36160cfc2a4fd44f46da7999dd3 |
| https://www.eth3d.net/data/delivery_area_dslr_undistorted.7z | 478076254 | 32c2a2f65d6aa208207d51bcdff07a36 |
| https://www.eth3d.net/data/delivery_area_scan_clean.7z | 381363091 | 50eab5f2c9bba37d2dbc3bc7be0c39d5 |
| https://www.eth3d.net/data/delivery_area_dslr_scan_eval.7z | 122553428 | 22d2dc3aebabc4f3a9404e726f3f7433 |
| https://www.eth3d.net/data/electro_dslr_undistorted.7z | 514345623 | 3d1be0409418d975a8f27c85c37765ba |
| https://www.eth3d.net/data/electro_scan_clean.7z | 496762607 | e616ea84847e3a17306aa3479b2e7888 |
| https://www.eth3d.net/data/electro_dslr_scan_eval.7z | 250703286 | 1b4c58652a932b2f8640b48471acddea |

Total archives 3,231,241,043 B; data/eth3d = 7.8 GB unpacked. Tool dependency added to the venv: `py7zr` (PyPI).
Not downloaded (roles in docs/DATA_SPLIT.md): Nerfbusters (12,615,372,356 B, Drive id 1X6qq46M7FGMR_X0fHt9TBlFzmFwSpodi),
Tanks and Temples (Barn.zip 527,282,655 B seen by HEAD), Mip-NeRF 360 extra (4,488,140,217 B), DyCheck iPhone (Drive, login).

## 2026-11-11 step 15 — Nerfbusters DEV/VAL by byte range, Tanks and Temples image sets
Nerfbusters archive: 12,615,372,356 B, 17,904 members, one wrapper folder `nerfbusters-dataset/` over 12 scene folders (names equal docs/DATA_SPLIT.md).
Drive id 1X6qq46M7FGMR_X0fHt9TBlFzmFwSpodi, plain anonymous Range requests (206) via `https://drive.usercontent.google.com/download?id=<id>&export=download&confirm=t`, User-Agent `dataset-fetch/1`.
Only the 5 DEV/VAL scenes were requested: 7,063,248,754 B in 112 ranges (index metadata + member spans); `SEAL OK: 0 of 112 requested ranges touch a non-wanted member`.
Manifest md5 = md5 over the sorted lines `name crc32 size` (name relative to the scene folder, crc as 8 hex digits, files only; zipfile verified every CRC on extraction).

| scene | role | files | bytes unpacked | manifest md5 |
|---|---|---|---|---|
| aloe | DEV | 1810 | 3559548009 | a5f64a9be39d966dd7dcd29e02ff83c3 |
| art | DEV | 1506 | 842150929 | ddb32fdfc71a5b67936d0008adccc7ac |
| car | VAL | 1331 | 1883400187 | 16cbf4a1e30f2368961998e049b8d236 |
| century | VAL | 1586 | 969637349 | adca16cb2615ba9efd10de9ec2c2f742 |
| flowers | VAL | 1390 | 760984989 | 8617bb14ece4af4df03bfa95771bc414 |

Tanks and Temples image sets (no checksum published; md5 is of our own download; license text per docs/DATA_SPLIT.md ambiguity 2):

| archive URL | bytes | md5 | files |
|---|---|---|---|
| https://storage.googleapis.com/t2-downloads/image_sets/Barn.zip | 527282655 | 15011cb4d0c1a235c475c8e23165d53e | 410 jpg (1920x1080), 529286314 B unpacked |
| https://storage.googleapis.com/t2-downloads/image_sets/Church.zip | 726161570 | dbfcb733a35ded4047acdd5ace31db74 | 507 jpg (1920x1080), 726237648 B unpacked |
| .../Caterpillar.zip | not fetched | | HTTP 403 AccessDenied for anonymous callers (two tries) |

## Scene ingest (step 16)
- `python -I -m afterframe.ingest.normalise --scene NAME` writes `runs/ingest/NAME/{images_r,sparse/0,scene_meta.json}` (undistorted, longest side <= 1600 by an integer factor, COLMAP binary model, OpenCV axes). Checks: `afterframe.ingest.checks.run_checks(NAME)`.
- ETH3D scenes have several source cameras and sizes a few px apart (courtyard 4, electro 6, delivery_area 1): each image keeps its own K; all are cropped to the common top-left size.
- Nerfbusters: one OPENCV camera per scene; transforms.json is OpenGL c2w, converted with diag(1,-1,-1,1).
- S6 (which Nerfbusters images are the train pass): `frame_NNNNN` = frame index 0 = train; `frame_1_NNNNN` = index 1 = eval. Sources: https://github.com/ethanweber/nerfbusters/blob/main/README_NERF_EXPERIMENTS.md ("--eval-mode eval-frame-index --train-frame-indices 0 --eval-frame-indices 1"); https://github.com/nerfstudio-project/nerfstudio/blob/nerfbusters-changes/nerfstudio/data/dataparsers/nerfstudio_dataparser.py (frame index parsed from the file name); https://github.com/ethanweber/nerfbusters/blob/main/README.md ("two videos where one is for training and the -eval one is for evaluation").
- ETH3D laser: scan_alignment.mlp gives p_global = M p_local (https://www.eth3d.net/documentation); verified against the images by check 4.

## 2026-11-11 (step 19) - ingest acceptance rule
A scene is USABLE when checks 1, 3, 5 and 2R pass. Check 5: source 2-D observations through `Rectifier.forward_points`, projected with the written K and world-to-camera, median < 1.0 px, controls (y/z flip left out; pose of image+10) > 20 px. Check 2R: 10 pose-chosen pairs (rotation >= 5 deg, centre within 10 median spacings), share within 2 px of the pose-built F over the share under a RANSAC-fitted F >= 0.9, controls (flip left out; cameras of the pair 5 places on) <= 0.5. Old check 2 and check 4 are printed but do not gate. The old y/z-flip control is blind under a pure sideways translation (D E D = +-E, D = diag(1,-1,-1)); asserted in tests/test_ingest_checks.py. VAL scenes print and save PASS/FAIL, image count and size only (runs/ingest/NAME/checks.json). Records: runs/ingest/NAME/checks.json.

## 2026-11-11 (step 20) - Tanks and Temples reference cameras = the evaluator's own registration
- Script `afterframe/poses/register_all.py` (COLMAP 4.2.1 CUDA via tools/colmap_env.sh): SIFT (colmap defaults), one shared OPENCV camera, exhaustive matching, incremental `mapper` (seed 0, multiple models on, largest model kept). Extraction + matching = one queue job (`--stage features`, GPU SIFT works headless, no display needed); mapper on the CPU (`--stage map`, nice 10, <= 6 threads).
- Registered share gate: 95% of the images (PREREG section 8). Images that did not register are left out and counted (`afterframe/ingest/tnt_scene.py`). Registry `usable` = gate (`runs/sfm_all/NAME/gate.json`) AND the saved ingest checks. checks.py lists no Tanks and Temples branch, so `tnt_scene.run_checks_tnt` adds check 5 with the registration's own observations (checks.py unchanged).
- The reference is the same kind of pipeline as the baseline's cameras (PREREG disclosure); the world frame and scale are arbitrary.
- Step (0) known-answer run on eth3d/courtyard (photos already undistorted, 38): see steps/20.report.md.
