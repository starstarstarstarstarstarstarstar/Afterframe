# DATA_SPLIT — DEV / VAL / TEST-pool by rule

Written 2026-11-11 (step 06). The rule was fixed before any scene of these sets was looked at and is applied
mechanically. Facts re-fetched this step (plain HTTP, nothing opened from a TEST-pool scene).

## The rule (verbatim from the step prompt)
- Mip-NeRF 360: its 7 scenes are already on disk -> all 7 are DEV.
- For each other static dataset whose scenes can be downloaded ONE AT A TIME (candidates: Nerfbusters, Tanks and
  Temples training set, ETH3D high-res multi-view training set, Mip-NeRF 360 extra scenes): sort the scene names with
  plain ASCII ordering. Nerfbusters: index 0-1 -> DEV, 2-4 -> VAL, the rest -> TEST pool. Tanks and Temples: index 0 ->
  DEV, 1-2 -> VAL, rest -> TEST pool. ETH3D: index 0 -> DEV, 1-2 -> VAL, rest -> TEST pool. Mip-NeRF 360 extra scenes ->
  TEST pool.
- A dataset that only ships as ONE archive holding all scenes cannot give TEST-pool scenes (downloading it would put them
  on this disk): if it is under 60 GB, download it and use index 0-1 -> DEV, the rest -> VAL; otherwise skip it and say so.
  It contributes nothing to the TEST pool.
- A dataset behind a login or application: listed as "needs owner", not downloaded.
- DyCheck iPhone (moving scenes): separate lane, all DEV; download at most 3 scenes if per-scene.
- TEST-pool scenes are NEVER downloaded, listed, thumbnailed or opened in this step. Only their names and URLs are written down.

Tie-break given by the orchestrator: where a dataset's facts make a clause ambiguous, take the reading that puts FEWER
scenes on this disk, write it down here, carry on.

## Ambiguities and how each was resolved (all toward fewer scenes on disk)
1. **Nerfbusters** is one Google-Drive zip of all 12 scenes (12,615,372,356 B, read from the `Content-Range` of a 3 KB range
   request; no login), so clause 3 (one archive, < 60 GB -> index 0-1 DEV, rest VAL) applies; but the dataset also has an
   explicit index-split clause naming a TEST pool (2-4 VAL, rest TEST). The two clauses disagree. Reading with fewer scenes on
   disk: **do not download it**; roles are assigned by the explicit clause (2 DEV / 3 VAL / 7 TEST pool) and the scenes stay
   off this disk. Only the 12 scene names were read, from the zip's central directory by HTTP range (no image data).
   Cost: DEV/VAL lose 5 Nerfbusters scenes. If the owner prefers clause 3 the 12 scenes (12.6 GB) can be fetched, but then all
   7 TEST-pool candidates are on disk and must be dropped from the pool.
   **Resolved 2026-11-11 (step 15):** the 5 DEV/VAL scenes (aloe, art, car, century, flowers) were fetched by HTTP byte range with
   `tools/fetch_partial_zip.py`; the archive's file index (names, sizes, offsets, no image data) was read in memory; no byte of a
   TEST-pool member was requested (`SEAL OK: 0 of 112 requested ranges touch a non-wanted member`). 7.06 GB requested, 7.5 GB on disk
   unpacked. The 7 pool scenes stay off this disk and the pool stays at 7 Nerfbusters scenes. The 5 rows above are `fetch`; the pool rows
   stay `name only` and `check_allowed` refuses them (tests/test_fetch_data.py).
2. **Tanks and Temples**: the site has "Sign me up"/"Login" links and the licence page carries two texts (CC BY 4.0, and a
   non-commercial research grant). The per-scene image sets (`https://storage.googleapis.com/t2-downloads/image_sets/<Scene>.zip`,
   e.g. Barn.zip 527,282,655 B) answer plain HEAD requests without login, but the ground-truth/laser pack (`training.zip`) and
   the old per-scene Drive ids in the official downloader redirect to a Google sign-in, and no checksum is published for the
   training image sets (`image_sets/training.chk` is AccessDenied). Reading with fewer scenes: **login-gated / needs owner, not
   downloaded**. Roles still follow the sorted list.
   **Refined 2026-11-11 (step 15, orchestrator):** the per-scene image sets answer without a login, so Barn (DEV) and Church (VAL) were
   fetched, images only; the laser ground truth stays login-gated = needs owner. Caterpillar (VAL): `image_sets/Caterpillar.zip` answered
   HTTP 403 `AccessDenied` ("Anonymous caller does not have storage.objects.get access", 392 B) on two tries 80 s apart; nothing else was
   tried (no mirror, no login). Row set to `blocked 403 (anonymous)`. Barn/Church carry no camera poses.
3. **Mip-NeRF 360 extra scenes** (`flowers`, `treehill`): the rule names them TEST pool, but they ship only as one zip of both
   (4,488,140,217 B), so clause 3 would call them DEV/VAL. Reading with fewer scenes: TEST pool, **not downloaded**.
4. **ETH3D "training set"** = the 13 scenes that have laser-scan evaluation packs (`<scene>_dslr_scan_eval.7z`); the page's
   `multi_view_training` is a bundle, not a scene, and the 12 "test" scenes have no ground truth and are outside the rule's set.
5. **DyCheck iPhone**: the only distribution is a shared Google Drive folder fetched with `rclone --drive-shared-with-me`
   (script read directly) -> requires the owner's Google account = **needs owner**, nothing downloaded.
6. Which ETH3D archives: per scene `<scene>_dslr_undistorted.7z` (images + COLMAP model), `<scene>_scan_clean.7z` (laser point
   cloud), `<scene>_dslr_scan_eval.7z` (evaluation pack). Not fetched: raw, distorted jpg, depth, occlusion (can be added later).

## Tables
Columns the fetch tool reads: set, scene, role, status. `fetch` = DEV/VAL scene that `tools/fetch_data.py` may download.

| set | scene | role | status | URL | bytes | licence | laser geometry | second pass |
|---|---|---|---|---|---|---|---|---|
| mipnerf360 | bicycle | DEV | on disk | (local; storage.googleapis.com/gresearch/refraw360/360_v2.zip) | in PINS.md | not stated on the project page | no | no (every-8th hold-out) |
| mipnerf360 | bonsai | DEV | on disk | as above | | | no | no |
| mipnerf360 | counter | DEV | on disk | as above | | | no | no |
| mipnerf360 | garden | DEV | on disk | as above | | | no | no |
| mipnerf360 | kitchen | DEV | on disk | as above | | | no | no |
| mipnerf360 | room | DEV | on disk | as above | | | no | no |
| mipnerf360 | stump | DEV | on disk | as above | | | no | no |
| eth3d | courtyard | DEV | fetch | https://www.eth3d.net/data/courtyard_dslr_undistorted.7z (+ scan_clean, scan_eval) | see PINS_DATA.md | CC BY-NC-SA 4.0 (eth3d.net) | yes (scan_clean) | no |
| eth3d | delivery_area | VAL | fetch | https://www.eth3d.net/data/delivery_area_dslr_undistorted.7z (+ ...) | see PINS_DATA.md | CC BY-NC-SA 4.0 | yes | no |
| eth3d | electro | VAL | fetch | https://www.eth3d.net/data/electro_dslr_undistorted.7z (+ ...) | see PINS_DATA.md | CC BY-NC-SA 4.0 | yes | no |
| eth3d | facade | TEST pool | name only | https://www.eth3d.net/data/facade_dslr_undistorted.7z | not recorded | CC BY-NC-SA 4.0 | yes | no |
| eth3d | kicker | TEST pool | name only | https://www.eth3d.net/data/kicker_dslr_undistorted.7z | not recorded | " | yes | no |
| eth3d | meadow | TEST pool | name only | https://www.eth3d.net/data/meadow_dslr_undistorted.7z | not recorded | " | yes | no |
| eth3d | office | TEST pool | name only | https://www.eth3d.net/data/office_dslr_undistorted.7z | not recorded | " | yes | no |
| eth3d | pipes | TEST pool | name only | https://www.eth3d.net/data/pipes_dslr_undistorted.7z | not recorded | " | yes | no |
| eth3d | playground | TEST pool | name only | https://www.eth3d.net/data/playground_dslr_undistorted.7z | not recorded | " | yes | no |
| eth3d | relief | TEST pool | name only | https://www.eth3d.net/data/relief_dslr_undistorted.7z | not recorded | " | yes | no |
| eth3d | relief_2 | TEST pool | name only | https://www.eth3d.net/data/relief_2_dslr_undistorted.7z | not recorded | " | yes | no |
| eth3d | terrace | TEST pool | name only | https://www.eth3d.net/data/terrace_dslr_undistorted.7z | not recorded | " | yes | no |
| eth3d | terrains | TEST pool | name only | https://www.eth3d.net/data/terrains_dslr_undistorted.7z | not recorded | " | yes | no |
| nerfbusters | aloe | DEV | fetch | Drive id 1X6qq46M7FGMR_X0fHt9TBlFzmFwSpodi (one zip, 12,615,372,356 B) | | none stated | no | yes (train/eval trajectories per capture, project page, secondary) |
| nerfbusters | art | DEV | fetch | as above | | | no | yes |
| nerfbusters | car | VAL | fetch | as above | | | no | yes |
| nerfbusters | century | VAL | fetch | as above | | | no | yes |
| nerfbusters | flowers | VAL | fetch | as above | | | no | yes |
| nerfbusters | garbage | TEST pool | name only | as above | | | no | yes |
| nerfbusters | picnic | TEST pool | name only | as above | | | no | yes |
| nerfbusters | pikachu | TEST pool | name only | as above | | | no | yes |
| nerfbusters | pipe | TEST pool | name only | as above | | | no | yes |
| nerfbusters | plant | TEST pool | name only | as above | | | no | yes |
| nerfbusters | roses | TEST pool | name only | as above | | | no | yes |
| nerfbusters | table | TEST pool | name only | as above | | | no | yes |
| tanksandtemples | Barn | DEV | fetch | https://storage.googleapis.com/t2-downloads/image_sets/Barn.zip | 527,282,655 | CC BY 4.0 and a non-commercial grant (tanksandtemples.org/license) | yes (training.zip, login-gated) | no |
| tanksandtemples | Caterpillar | VAL | blocked 403 (anonymous) | .../image_sets/Caterpillar.zip | not recorded | " | yes (login-gated) | no |
| tanksandtemples | Church | VAL | fetch | .../image_sets/Church.zip | not recorded | " | yes (login-gated) | no |
| tanksandtemples | Courthouse | TEST pool | name only | .../image_sets/Courthouse.zip | not recorded | " | yes | no |
| tanksandtemples | Ignatius | TEST pool | name only | .../image_sets/Ignatius.zip | not recorded | " | yes | no |
| tanksandtemples | Meetingroom | TEST pool | name only | .../image_sets/Meetingroom.zip | not recorded | " | yes | no |
| tanksandtemples | Truck | TEST pool | name only | .../image_sets/Truck.zip | not recorded | " | yes | no |
| mipnerf360_extra | flowers | TEST pool | name only | https://storage.googleapis.com/gresearch/refraw360/360_extra_scenes.zip (4,488,140,217 B, both scenes) | | not stated | no | no |
| mipnerf360_extra | treehill | TEST pool | name only | as above | | | no | no |
| dycheck_iphone | (all sequences) | DEV | needs owner (ambiguity 5) | Drive folder linked from github.com/KAIR-BAIR/dycheck; `rclone --drive-shared-with-me` | | Apache-2.0 (README) | LiDAR depth, train frames only | multi-camera validation views |

## TEST pool and the 8-scene requirement
TEST pool = ETH3D 10 + Nerfbusters 7 + Tanks and Temples 4 + Mip-NeRF 360 extra 2 = **23 candidate scenes** by name.
Counting only those a sealed run can fetch without a login or an owner-run step: ETH3D 10 + Nerfbusters 7 (public Drive link; one
12.6 GB zip, so the sealed run downloads the whole archive) + 360-extra 2 (one 4.5 GB zip) = 19. The plan's floor is 8: **reached**
on either count. Caveats that are about licence, not count: every ETH3D scene is CC BY-NC-SA, Tanks and Temples is ambiguous
(above); ETH3D has no scene a sealed run can take one by one without also taking others only for the single-archive sets.
The sealed run can use the same tool (`tools/fetch_data.py` / `tools/fetch_partial_zip.py`) to fetch only the drawn Nerfbusters
scenes from the one archive by byte range, so the other pool scenes never touch the disk; the 12 scene folders sit under one wrapper
folder `nerfbusters-dataset/` (prefix `nerfbusters-dataset/<scene>/`).
VAL has only 2 scenes on disk (ETH3D delivery_area, electro); the DEV set has 7 + 1 = 8 on disk.

## Addendum 2026-11-11 15:25 — DyCheck iPhone without a sign-in (page and header checks only; nothing downloaded)
A read-only web check (no account, no token, no archive fetched) looked for a copy that needs no Google sign-in.
- **Found, ungated, contents NOT verified:** Hugging Face dataset `sibicatleychandar/iphonedataset-shapeofmotion`
  (tagged Apache-2.0; one zip per scene: block 49.9 GB, creeper 35.0, haru-sit 6.2, mochi-high-five 6.8, paper-windmill 6.6,
  pillow 47.1, sriracha-tree 10.2, teddy about 86; 248 GB in all; an anonymous HEAD on `paper-windmill.zip` answered
  with a redirect to a public file of 6,613,218,608 bytes) and `JiaHWang/dycheck_eval` (no licence stated, no dataset
  card; `dycheck.tar.gz` 3.2 GB). Neither page says what is inside: whether the two fixed test cameras' frames, their
  poses, depth and co-visibility masks are there is UNKNOWN. A third-party re-upload is not the authors' release.
- **Gated or empty (not usable):** `SRPLB1/benchmarks-dycheck` (manual gate), `liyzzz/SoM_DyCheck_2x` (empty), the
  Shape of Motion and official DyCheck folders (Google Drive).
- **Fallback with a verified anonymous file:** HyperNeRF `vrig_*` on its GitHub release (`vrig_broom.zip`
  1,501,159,623 bytes; 3dprinter 0.88 GB, chicken 0.87, peel-banana 1.17). Its data licence and whether its held-out
  camera really sits off the moving camera's path were NOT verified.
- **Before any download:** read ONE zip's file list by byte range (the method used for Nerfbusters) and check that the
  test-camera frames, poses and masks exist. No test cameras = not usable for the moving-scene lane.
The line "needs owner" above still stands for the authors' own release.
