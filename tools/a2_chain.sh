#!/usr/bin/env bash
# A2 garden ablation, one job per (variant, split):   tools/a2_chain.sh VARIANT SPLIT      (cwd = repo root)
#   VARIANT mcmc | aa | exposure | full      -> train (30,000 steps, seed 0) then score with the SAME command step 14 uses for A1
#   VARIANT full_prune3 | a1_prune3          -> prune the finished `full` / A1 model at N = 3 (no training), then score
#   SPLIT   sector | every8
# mcmc and full need A1's finished run on the same split (its splat count is the --cap); without it: exit 3.
# Env overrides (tests): A2_A1_ROOT (default runs/a1/garden), A2_ROOT (default runs/a2/garden), A2_DRY=1 (print, run nothing).
# Last line on success:  A2 DONE VARIANT SPLIT
set -euo pipefail
cd "$(dirname "$0")/.."
VARIANT=${1:?variant}; SPLIT=${2:?split}
A1ROOT=${A2_A1_ROOT:-runs/a1/garden}; A2ROOT=${A2_ROOT:-runs/a2/garden}
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
PY=.venv/bin/python
run() { if [ "${A2_DRY:-0}" = 1 ]; then echo "DRY: $*"; else nice -n 10 "$@"; fi; }
case $SPLIT in sector) STOCK=runs/dev/garden/ref_O_s0;; every8) STOCK=runs/calib_garden_30k;; *) echo "bad split $SPLIT" >&2; exit 2;; esac
A1RUN=$A1ROOT/$SPLIT/seed0/model
OUT=$A2ROOT/$VARIANT/$SPLIT/seed0
LISTS=runs/dev/garden/lists
cap() {  # splat count of A1's finished run on this split
  [ -f "$A1RUN/metrics.json" ] || { echo "A2 chain: A1's run $A1RUN is missing (no metrics.json): the cap for --mcmc does not exist yet" >&2; exit 3; }
  $PY -c "import json,sys; print(json.load(open(sys.argv[1]))['num_gaussians'])" "$A1RUN/metrics.json"
}
score() {  # $1 = run folder to score
  run $PY -m afterframe.methods.a2 score --cameras own --scene garden --images images_4 --split "$SPLIT" --steps 30000 --seed 0 \
      --a1-run "$1" --stock-run "$STOCK" --out "$OUT"
}
train() {  # extra switches in "$@"
  run $PY -m afterframe.recon.train_a2 --scene runs/sfm/garden/$SPLIT --images images --steps 30000 --seed 0 --out "$OUT/model" \
      --train-list $LISTS/${SPLIT}_train.txt --test-list $LISTS/none.txt "$@"
}
mkdir -p "$OUT"
case $VARIANT in
  mcmc)     C=$(cap); train --mcmc --cap "$C"; score "$OUT/model";;
  aa)       train --aa; score "$OUT/model";;
  exposure) train --exposure; score "$OUT/model";;
  full)     C=$(cap); train --mcmc --cap "$C" --aa --exposure; score "$OUT/model";;
  full_prune3) SRC=$A2ROOT/full/$SPLIT/seed0/model
       [ -f "$SRC/ckpt.pt" ] || { echo "A2 chain: $SRC missing (the full variant has not finished)" >&2; exit 4; }
       run $PY -m afterframe.recon.train_a2 --from-run "$SRC" --prune-support 3 --out "$OUT/model"; score "$OUT/model";;
  a1_prune3) [ -f "$A1RUN/ckpt.pt" ] || { echo "A2 chain: A1's run $A1RUN is missing" >&2; exit 3; }
       run $PY -m afterframe.recon.train_a2 --from-run "$A1RUN" --prune-support 3 --out "$OUT/model"; score "$OUT/model";;
  *) echo "unknown variant $VARIANT" >&2; exit 2;;
esac
echo "A2 DONE $VARIANT $SPLIT"
