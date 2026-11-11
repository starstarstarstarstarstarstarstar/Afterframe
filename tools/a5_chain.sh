#!/usr/bin/env bash
# A5 garden run, one job per (variant, split):   tools/a5_chain.sh VARIANT SPLIT      (cwd = repo root)
#   VARIANT a5         -> train flat-disc splats (30,000 steps, seed 0, example settings), then score with the A5 wrapper
#   VARIANT a5_capped  -> same, but never more discs than A1 ended with on this split (--cap); needs A1's finished run: else exit 3
#   SPLIT   sector | every8
# Env overrides (tests): A5_A1_ROOT (default runs/a1/garden), A5_ROOT (default runs/a5/garden), A5_DRY=1 (print, run nothing).
# Last line on success:  A5 DONE VARIANT SPLIT
set -euo pipefail
cd "$(dirname "$0")/.."
VARIANT=${1:?variant}; SPLIT=${2:?split}
A1ROOT=${A5_A1_ROOT:-runs/a1/garden}; A5ROOT=${A5_ROOT:-runs/a5/garden}
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
PY=.venv/bin/python
run() { if [ "${A5_DRY:-0}" = 1 ]; then echo "DRY: $*"; else nice -n 10 "$@"; fi; }
case $SPLIT in sector) STOCK=runs/dev/garden/ref_O_s0;; every8) STOCK=runs/calib_garden_30k;; *) echo "bad split $SPLIT" >&2; exit 2;; esac
case $VARIANT in a5|a5_capped) ;; *) echo "unknown variant $VARIANT" >&2; exit 2;; esac
A1RUN=$A1ROOT/$SPLIT/seed0/model
OUT=$A5ROOT/$VARIANT/$SPLIT/seed0
LISTS=runs/dev/garden/lists
EXTRA=()
if [ "$VARIANT" = a5_capped ]; then
  [ -f "$A1RUN/metrics.json" ] || { echo "A5 chain: A1's run $A1RUN is missing (no metrics.json): the cap does not exist yet" >&2; exit 3; }
  C=$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['num_gaussians'])" "$A1RUN/metrics.json")
  EXTRA=(--cap "$C")
fi
mkdir -p "$OUT"
run $PY -m afterframe.recon.train_a5 --scene runs/sfm/garden/$SPLIT --images images --steps 30000 --seed 0 --out "$OUT/model" \
    --train-list $LISTS/${SPLIT}_train.txt --test-list $LISTS/none.txt "${EXTRA[@]}"
run $PY -m afterframe.methods.a5 score --cameras own --scene garden --images images_4 --split "$SPLIT" --steps 30000 --seed 0 \
    --a1-run "$OUT/model" --stock-run "$STOCK" --out "$OUT"
echo "A5 DONE $VARIANT $SPLIT"
