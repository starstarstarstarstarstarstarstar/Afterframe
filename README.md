# Afterframe

**Ordinary footage -> explorable 3D place, with an explicit benchmark of how far off the camera path the reconstruction stays true.**

Afterframe is an end-to-end spatial-media reconstruction, evaluation, and WebGL viewing pipeline built around consumer capture hardware (phone video) and 3D Gaussian Splatting (`gsplat`). Instead of treating a neural scene as a black-box demo, Afterframe separates **filmed evidence** from **unfilmed guesses**, measures off-path geometric and photometric fidelity against preregistered evaluation protocols, and exports collision-enabled bundles you can walk through in a browser.

---

## Core Capabilities

- **One-command video-to-bundle pipeline (`tools/afterframe make`)** — extracts frames, runs camera registration and undistortion, trains a 3D Gaussian Splatting model through a local GPU queue (`tools/gpuq.py`), and exports a self-contained browser bundle (`docs/MAKE.md`).
- **Off-path fidelity & honesty benchmarks (`afterframe/eval/`)** — preregistered holdout protocols (`docs/PREREG.md`, `docs/RVV_PREREG.md`), bootstrap confidence intervals, null controls, reference-geometry checks, failure-cause attribution, and per-splat evidence metrics (`honesty.py`, `honesty2.py`).
- **Multiple pose & reconstruction backends (`afterframe/poses/`, `afterframe/methods/`, `afterframe/recon/`)** — COLMAP SfM plus feed-forward pose adapters (Depth Anything 3, AnySplat, MapAnything), `A1`–`A5` reconstruction methods, depth alignment/fusion, and dynamic/moving-scene separation (`afterframe/moving/`).
- **Evidence-aware bundle export (`afterframe/export/`)** — per-splat view-count and viewing-angle spread metadata (`evidence.py`), RANSAC+SVD upright & ground-plane estimation (`upright.py`), bit-grid collision volumes (`collision.py`), and splat-budget thinning (`budget.py`).
- **Explicit generative guess layer (`afterframe/guess/`)** — keeps model-hallucinated/repainted fill for unfilmed regions separate from filmed splats (`virtual_cams.py`, `proxy.py`, `export_guess.py`, `tools/guess_repaint_server.py`) so viewers can inspect what was actually filmed vs. inferred.
- **Interactive WebGL browser viewer (`viewer/`)** — TypeScript + Three.js + `@sparkjsdev/spark` 2.4 (`Vite`):
  - **Main explorer (`viewer/index.html`, `viewer/src/main.ts`):** W/A/S/D walking with bit-grid collision, fly mode, `F` snap-to-nearest-filmed-photo, `H` honest mode (renders under-observed splats flat grey instead of hiding uncertainty), and optional guess-layer toggle (`viewer/src/guess.ts`).
  - **Portal / Impossible Door (`viewer/door.html`, `viewer/src/door.ts`, `tools/door_world.py`):** joins two separately reconstructed real places across a walkable doorway with collision (`AFTERFRAME_HANDOFF.md`).
  - **Endless mirrored room (`viewer/maze.html`, `viewer/src/maze.ts`, `tools/maze_cell.py`):** repeats a cut block of a reconstructed room indefinitely with mirrored copies and torch lighting.

---

## Repository Layout

```text
afterframe/
  cli.py          # Single-command video -> bundle orchestration (make)
  ingest/         # Video extraction + COLMAP, ETH3D, Tanks & Temples, Nerfstudio, DyCheck loaders
  poses/          # COLMAP SfM + DA3 / AnySplat / MapAnything pose adapters
  methods/        # Reconstruction methods (A1–A5) and splat model wrappers
  recon/          # gsplat training, depth alignment, depth fusion, shape utilities
  moving/         # Dynamic-object masks, static/moving separation, scoring
  eval/           # Off-path holdout benchmarks, geometry checks, honesty metrics, null controls
  export/         # Bundle builder, upright/ground estimator, bit-grid collision, evidence metadata
  guess/          # Unfilmed-region virtual cameras, repaint proxy, and guess-layer export
viewer/           # Three.js + Spark 2.4 WebGL viewer (index.html, door.html, maze.html)
tools/            # CLI entrypoints, GPU job queue (gpuq.py), browser checks, eval runners
tests/            # 108 pytest modules covering ingest, poses, recon, eval, export, guess, and viewer tools
docs/             # Environment pins, preregistered protocols, research logs, and design notes
```

---

## Quick Start

### 1. Python environment
Exact pinned versions and CUDA PyTorch setup are documented in [`docs/PINS.md`](docs/PINS.md) and [`docs/requirements.lock.txt`](docs/requirements.lock.txt) (Python 3.11):

```bash
python3.11 -m venv .venv
# Follow docs/PINS.md for PyTorch CUDA + gsplat + COLMAP dependencies
.venv/bin/python tools/env_check.py
```

### 2. Turn a video clip into an explorable bundle
See [`docs/CAPTURE.md`](docs/CAPTURE.md) for capture guidelines and [`docs/MAKE.md`](docs/MAKE.md) for full options:

```bash
tools/afterframe make MY_CLIP.mp4 --out runs/make/myplace
# Use --steps 7000 for a faster smoke reconstruction (default: 30000)
```

### 3. Run the browser viewer
```bash
cd viewer
npm install
npm run dev
```

Link or place a built bundle under `viewer/public/` and open:
- `http://localhost:5391/?bundle=<name>` — standard walk/fly explorer (`W/A/S/D` walk, mouse look, `F` snap to filmed photo, `H` honest mode)
- `http://localhost:5391/door.html?world=<world>` — multi-place portal doorway
- `http://localhost:5391/maze.html?world=<world>` — endless mirrored room

See [`docs/VIEWER.md`](docs/VIEWER.md) for viewer controls, debug API (`window.__afterframeApi`), and upright/ground-plane diagnostics.

---

## Testing

Unit and integration tests (no GPU required for core suite):

```bash
.venv/bin/pytest
```

Type-check and build the WebGL viewer:

```bash
cd viewer && npm run build
```

---

## Documentation Index

- [`docs/MAKE.md`](docs/MAKE.md) — end-to-end video-to-bundle walkthrough
- [`docs/VIEWER.md`](docs/VIEWER.md) — browser viewer controls, honest mode, and upright/ground estimation
- [`docs/PINS.md`](docs/PINS.md) — pinned software, CUDA, and model versions
- [`docs/PREREG.md`](docs/PREREG.md) & [`docs/RVV_PREREG.md`](docs/RVV_PREREG.md) — preregistered evaluation protocols
- [`docs/research/LOG.md`](docs/research/LOG.md) & [`docs/research/OFFPATH_CAUSES.md`](docs/research/OFFPATH_CAUSES.md) — experiment logs and off-path error analysis
- [`AFTERFRAME_HANDOFF.md`](AFTERFRAME_HANDOFF.md) — multi-place portal ("Impossible Door") sprint notes
