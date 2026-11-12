# A3m - cameras from MapAnything, Apache checkpoint (step 60)

**What was built.** `afterframe/poses/ff_mapanything.py` (runs in `third_party/envs/mapanything`) writes the SAME .npz layout as the DA3 adapter
(`names w2c K_proc K depth conf proc_hw orig_wh chunks seams meta_json`, same dtypes and meanings), so `afterframe.poses.ff_to_sfm` reads it unchanged.
Image-only mode (no intrinsics, no poses given to the model). The model's pose is OpenCV camera-to-world (model.py:1555-1556 in the clone), inverted
to w2c; `K` rescaled per axis from the processed image to the original photo; the chunk join is `ff_da3.py`'s, copied verbatim. Pins: `docs/PINS_MAPANYTHING.md`.
NOT added to any chain, table or rule document.

**D3 licence (quoted).** Code: `third_party/map-anything/README.md:804` "This code is licensed under an open-source Apache 2.0 license (LICENSE)"; LICENSE is
Apache 2.0. Checkpoint: model card https://huggingface.co/facebook/map-anything-apache/raw/main/README.md front matter `license: apache-2.0`, text "This is the
Apache 2.0 variant of the model"; README:813 "facebook/map-anything-apache (Apache 2.0 License)". The card names no training data.
**Training data of the Apache variant** (not on the card; from the authors' scripts: `bash_scripts/train/main/mapa_v1_1_apache.sh:42` and
`mapa_curri_*_6d_*_apache.sh:42` select `dataset=megatrain_6d_518_many_ar_36ipg_64g`, whose train list `configs/dataset/megatrain_6d_518_many_ar_36ipg_64g.yaml:23-29`
is BlendedMVS, MPSD, ScanNet++ v2, Spring, TartanAirV2-WB, UnrealStereo4K). Overlap with our sets, a fact only: Mip-NeRF 360 no; Nerfbusters no; DyCheck no (no hit
anywhere in the clone); Tanks and Temples no (it sits inside MegaDepth, which only the non-Apache 13-set list has, `train.md:125`); ETH3D no in training (its
configs are `benchmark_*_eth3d_snpp_tav2.yaml`, evaluation). Whether the released Apache checkpoint was trained on exactly this list is the authors' statement, not checked.

**Known answers (garden, DEV, the 161 sector-train photos, TRAINING photos only).**
- K1-K4: tests/test_ff_mapanything.py, 5 passed; M1-M4 each made a test fail (M1, M2: K1 both cases; M3: K4; M4: K2).
- K5 first 8 photos: 1.8 s inference, 7.47 GiB torch peak, queue-sampled peak 5,398 MiB, wall 39.4 s (job 20261112-031550-4b83f2).
- K6 all 161 in ONE pass (no chunking, no out-of-memory, nothing failed first): 19.1 s, 16.65 GiB torch peak, queue-sampled 18,368 MiB, wall 74.6 s (20261112-031745-ef5f87); `runs/a3m/garden/settings.env` CHUNK=0.
- K7 B1 (A3's script, bar 5 deg median, controls must miss): rotation median **1.516 deg**, max **3.65 deg**, position median 0.0346 of path extent, scale 1.46;
  inverse-reading control 175.87 deg, flip-y 90.00 deg -> **MET, gate PASS** (`runs/a3m/garden/b1_full.json`). For comparison DA3 on the same set: median 0.963, max 172.35.
- B2 (same script): gains over the wrong-pose control 8.36, 7.29, 4.69, 7.48, 6.05, 7.80 dB, bar 3 dB on 5 of 6 -> **MET 6 of 6** (DA3: 4 of 6). B3: fx 892.7 / fy 893.3 at 1297x840, A1 f = 961.83, ratio 0.9285.
  Picture `runs/a3m/garden/b2_pair0.png` (looked at: carried view lands table, centrepiece and ground at the right place and upright; wrong-pose panel is displaced).

**NOT known.** Whether these cameras train a splat as well as COLMAP's (B4-style wiring check and the 30,000-step chain were not run); behaviour on any scene but garden; any
OFF-path number. The median bar hides a bad photo: here the max is 3.65 deg, so none is backwards. One scene, one run: descriptive.
**Deviation.** The model's constructor fetched DINOv2 source from GitHub `main` through torch.hub (code only, unpinned; see PINS_MAPANYTHING.md). Not blocked, recorded.
