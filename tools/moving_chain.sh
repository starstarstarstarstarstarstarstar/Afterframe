#!/usr/bin/env bash
# Moving-scene lane (step 39). Run from anywhere; all GPU work goes through tools/gpuq.py.
#   tools/moving_chain.sh quick          one short HIGH job: 1,000-step camera check (paper-windmill) + N-time / D0 scores on both scenes
#   tools/moving_chain.sh still SCENE    queue the 30,000-step still reconstruction + its fixed-camera renders + its scores (LOW, 5400 s)
#   tools/moving_chain.sh tables         CPU: merge every scores_*.json into docs/MOVING_DEV.md (between the TABLES markers)
# The job's cwd is the repo root (our code); the dataset folders are only ever read, never used as cwd.
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8
PY=.venv/bin/python
case "${1:-}" in
  quick)
    $PY tools/gpuq.py submit --name moving_quick --priority high --timeout 900 -- bash -c "set -e; export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:\$PATH OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8; \
 nice -n 10 $PY -m afterframe.moving.train_still --scene paper-windmill --steps 1000 --check; \
 for s in paper-windmill block; do nice -n 10 $PY -m afterframe.moving.score --scene \$s --methods ntime,d0 --known; done" ;;
  still)
    S="${2:?scene}"
    $PY tools/gpuq.py submit --name "moving_still_$S" --priority low --timeout 5400 -- bash -c "set -e; export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:\$PATH OMP_NUM_THREADS=8 OPENBLAS_NUM_THREADS=8 MKL_NUM_THREADS=8; \
 nice -n 10 $PY -m afterframe.moving.train_still --scene $S --steps 30000 --score" ;;
  tables) nice -n 10 $PY -m afterframe.moving.score --tables ;;
  *) echo "usage: $0 quick|still SCENE|tables"; exit 2 ;;
esac
