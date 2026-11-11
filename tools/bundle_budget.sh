#!/usr/bin/env bash
# Score the bundle the viewer ships against its trained model, for a grid of splat budgets and orders (docs/BUNDLE_BUDGET.md).
#   bash tools/bundle_budget.sh NAME           (cwd = repo root; NAME = a usable DEV scene; anything else exits 2, no scene file opened)
# 1. CPU (nice, 8 cores): builds the nine selections + "all" as scene.spz under runs/bundle_budget/NAME/bundles
# 2. submits ONE high-priority GPU-queue job (timeout 900 s): known answers + grid -> runs/bundle_budget/NAME/grid.json
# Then:  .venv/bin/python -m afterframe.export.budget pick --grid runs/bundle_budget/NAME/grid.json [--fps fps.json]
# Env: BB_PROOF=1 (also run the default-output sha256 proof in the same job), BB_RUN (model run dir; default garden = runs/dev/garden/ref_O_s0, else runs/a1/NAME/sector/seed0/model), BB_DRY=1 (print only).
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=${1:?scene name}
PY=.venv/bin/python
$PY -c "import sys; from afterframe.eval.run_dev import refuse_unless_dev; refuse_unless_dev(sys.argv[1])" "$NAME" || exit 2
if [ "$NAME" = garden ]; then DEFRUN=runs/dev/garden/ref_O_s0; else DEFRUN=runs/a1/$NAME/sector/seed0/model; fi
RUN=${BB_RUN:-$DEFRUN}
OUT=runs/bundle_budget/$NAME
[ -f "$RUN/ckpt.pt" ] || { echo "no trained model at $RUN" >&2; exit 3; }
mkdir -p "$OUT"
if [ "${BB_DRY:-0}" = 1 ]; then echo "DRY: build + submit for $NAME run=$RUN out=$OUT"; exit 0; fi
export OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
taskset -c 0-7 nice -n 10 $PY -m afterframe.export.budget build --run "$RUN" --name "$NAME" --out "$OUT/bundles"
CMD="$PY -m afterframe.export.budget score --run $RUN --name $NAME --out $OUT"
[ "${BB_PROOF:-0}" = 1 ] && CMD="$CMD && $PY -m afterframe.export.budget proof --out $OUT/proof"   # default-output proof (once, on the card)
$PY tools/gpuq.py submit --name "bundle_budget_$NAME" --priority high --timeout 900 -- bash -c "$CMD"
