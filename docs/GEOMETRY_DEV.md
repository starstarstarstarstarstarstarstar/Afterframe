# Geometry against the laser scan (PREREG section 15) — instrument, known answers, wiring run

Code `afterframe/eval/geometry.py`, tests `tests/test_geometry.py` (10 pass). Descriptive only: no section 10 label, nothing here
trains, nothing fits geometry to the scan. Every number below is in `runs/geometry/courtyard/{d1_laser,d2_oracle}/geometry.json`.

## What is measured (section 15, word for word)
- Method points: per training camera the method's expected depth and opacity at the scoring size; a pixel counts at opacity >= 0.5
  AND where the evaluator's laser depth map of that camera has a point (see-through rule ON, the section 3 setting; stride 1, no
  dilation); back-projected with the method's own camera, moved by the section 7 Sim3, nothing else.
- Laser points for completeness: scan points seen by >= 2 training cameras (own depth within 1 %). Accuracy is taken against the
  whole thinned scan ("the nearest laser point"); completeness against the thinned seen-by-2 set.
- `thin()`: one point per occupied 5 mm cell = the mean of the points in it, cell = floor(coord / 0.005) in the reference frame.
- Arm: `off_path` training cameras (33 of courtyard). `--arm on_path` for the other.

## Known answers (expected values fixed in the brief; K2 / K3 / K6 derivations written before the run)
| id | what | expected | came out |
|---|---|---|---|
| K1 | cloud against itself | 1.000 at 1/2/5 cm | 1.000 |
| K2 | sheet moved 1.5 cm along its normal | F 0 / 1 / 1 | 0.000 / 1.000 / 1.000 |
| K2 | moved 1.5 cm in its plane | edge costs one column of 200: 0.995 / 1 / 1 | 0.995 / 1.000 / 1.000 |
| K3 | half sheet | accuracy 1; completeness 0.5 + tau (the half reaches tau past its edge): 0.51 / 0.52 / 0.55; 0.500 and F 0.667 at tau = 2 mm | 0.51 / 0.52 / 0.55; 0.500, 0.6667 |
| K4 | one half repeated 10x in the laser | thinned = unthinned-free value; unthinned differs | 0.51 thinned = 0.51 plain; 0.911 unthinned |
| K5 | 12 cameras, frame scaled 1.7 + rotated + shifted | F at 1 cm > 0.999 after alignment; geometry moved 2 cm: F at 1 cm 0 | passes both |
| K6 | path residual | identical: 0.00 cm; one camera 10 cm: largest 10.00, RMS 10/sqrt(12) = 2.89 | 0.00; 10.000, 2.887 |
| K7 | opacity 0.49 / 0.50 / 0.51 | no / yes / yes | no / yes / yes |
| K8 | VAL and TEST-pool names; Barn | exit 2, no file opened; "geometry: no laser on this disk", exit 0 | as expected |

K3 note: the brief's "completeness 0.500 +- one row" holds only for tau below one cell; at 1 / 2 / 5 cm it is 0.5 + tau by construction.

## D1 — the laser as its own method (instrument floor, courtyard, off_path, 33 cameras)
Counts: pixels 52,752,744 -> opaque 35,558,541 -> with laser 35,558,541 -> thinned 22,075,695 | scan 34,454,474 -> seen by >= 2
25,685,428 -> thinned 17,606,339 (whole scan thinned 21,177,191) | median pixel footprint 7.7 mm | peak RSS 4,239 MiB.

| tau | accuracy | completeness | F |
|---|---|---|---|
| 1 cm | 0.9826 | 0.9624 | **0.9724** |
| 2 cm | 1.0000 | 0.9994 | **0.9997** |
| 5 cm | 1.0000 | 1.0000 | **1.0000** |

Bar fixed before the run: F at 5 cm >= 0.99: PASS. Below 1 at 1 cm because a pixel's depth sample sits up to about one footprint
(7.7 mm median) from the nearest scan point it was drawn from, so a perfect method cannot score 1.000 at 1 cm here: the floor at
1 cm is 0.972, at 2 cm 0.9997. Picture `d1_laser/geometry_view.png` (looked at): blue everywhere the laser has an answer, grey on
windows and sky; agrees with the numbers.

## D2 — all-images model of courtyard, wiring only (NOT a method, NOT a table row)
Model `runs/dev/courtyard/ref_oracle_s0` (6,746,890 splats, trained on the reference cameras: alignment scale 1.0, residual 0 cm,
path 44.42 m). Depth render job `20261112-004623-5ed3da` (queue, high). Counts: pixels 52,752,744 -> opaque 52,733,160 -> with laser
35,558,234 -> thinned 33,739,089 | same scan counts as D1 | peak RSS 5,382 MiB.

| tau | accuracy | completeness | F |
|---|---|---|---|
| 1 cm | 0.0140 | 0.0581 | 0.0226 |
| 2 cm | 0.0301 | 0.1609 | 0.0508 |
| 5 cm | 0.0805 | 0.3800 | 0.1328 |

Reading: nearly everything is off by more than 5 cm. One camera (DSC_0302, looked at): the model's depth over laser depth has median
0.82 (5th-95th percentile 0.53-0.99) with opacity ~1.0, a smooth field, shortest on the large flat walls and ~1.0 on textured edges,
i.e. the model puts the wall surface in front of the real one. The picture (`d2_oracle/geometry_view.png`) agrees: dark red (more than
5 cm; same colour family as "laser, no method point") over all wall pixels, a few coloured specks on the upper left. D1 and the
synthetic K5 run the same code and pass, so this reads as the model's geometry, not the instrument, but that was not separated by a
second, independent check. A finding about how far an all-images splat model's depth can sit from the laser on courtyard; no method
is scored here.

## Run it
```
CUDA_VISIBLE_DEVICES= taskset -c 0-7 nice -n 10 .venv/bin/python -m afterframe.eval.geometry --scene courtyard --laser-as-method --out DIR
.venv/bin/python tools/gpuq.py submit --name geom_courtyard_A1 --priority high --timeout 900 -- nice -n 10 .venv/bin/python -m afterframe.eval.geometry --scene courtyard --method-run runs/a1/courtyard/<split>/seed0 --out OUT --render-only
CUDA_VISIBLE_DEVICES= taskset -c 0-7 nice -n 10 .venv/bin/python -m afterframe.eval.geometry --scene courtyard --method-run runs/a1/courtyard/<split>/seed0 --out OUT
```
`<split>` is `sector` for off_path (`--arm off_path`) and `every8` for on_path. The method run holds `ckpt.pt` whose config names its
own scene (own cameras). No `depth/` next to `--out` -> "geometry: no depth render", no number. About 6 to 10 minutes on 8 cores.
