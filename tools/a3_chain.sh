#!/usr/bin/env bash
# A3 garden chain, one GPU queue job per split:   tools/a3_chain.sh SPLIT      (SPLIT = sector | every8; cwd = repo root)
#   cameras from Depth Anything 3 (training photos only) -> known-answer B1 on THIS split's photos against A1's cameras
#   -> train 30,000 steps (seed 0, the stock trainer, no test photos) -> score with the SAME command step 14 uses for A1.
# Refuses (exit 3) when: the full-set B1 gate file runs/a3/garden/b1_full.json is absent or not PASS, or B1 on this split misses its bar.
# Env overrides (tests): A3_ROOT (default runs/a3/garden), A3_A1_SFM_ROOT (default runs/sfm/garden), A3_DRY=1 (print, run nothing),
#   A3_CHUNK / A3_OVERLAP (default: the values in $A3_ROOT/settings.env written after Part C).
# Last line on success:  A3 DONE SPLIT
set -euo pipefail
cd "$(dirname "$0")/.."
SPLIT=${1:?split}
A3ROOT=${A3_ROOT:-runs/a3/garden}; A1SFM=${A3_A1_SFM_ROOT:-runs/sfm/garden}/$SPLIT
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
unset HF_TOKEN
PY=.venv/bin/python
run() { if [ "${A3_DRY:-0}" = 1 ]; then echo "DRY: $*"; else nice -n 10 "$@"; fi; }
case $SPLIT in sector) STOCK=runs/dev/garden/ref_O_s0;; every8) STOCK=runs/calib_garden_30k;; *) echo "bad split $SPLIT" >&2; exit 2;; esac
GATE=$A3ROOT/b1_full.json
[ -f "$GATE" ] || { echo "A3 chain: $GATE is absent: the full-set known answer B1 has not been run" >&2; exit 3; }
G=$($PY -c "import json,sys; print(json.load(open(sys.argv[1])).get('gate'))" "$GATE")
[ "$G" = PASS ] || { echo "A3 chain: full-set B1 gate is '$G' (not PASS): A3's cameras are not trusted; nothing queued runs" >&2; exit 3; }
[ -f "$A3ROOT/settings.env" ] && . "$A3ROOT/settings.env"
CHUNK=${A3_CHUNK:-${CHUNK:-0}}; OVERLAP=${A3_OVERLAP:-${OVERLAP:-8}}
LIST=runs/dev/garden/lists/${SPLIT}_train.txt; NONE=runs/dev/garden/lists/none.txt
[ -f "$LIST" ] || { echo "A3 chain: $LIST missing" >&2; exit 3; }
OUT=$A3ROOT/$SPLIT/seed0; WORK=$OUT/work; MODEL=$OUT/model
mkdir -p "$OUT"
# 1 cameras (GPU: inference in .venv-da3)
run $PY -m afterframe.methods.a3 cameras --images data/mipnerf360/garden/images_4 --list "$LIST" --out "$WORK" --chunk "$CHUNK" --overlap "$OVERLAP" \
    || { echo "FAILED A3 $SPLIT: cameras"; exit 4; }
# 2 B1 on this split's photos against A1's cameras on the same photos
run $PY -m afterframe.methods.a3 b1 --npz "$WORK/ff.npz" --a1-sfm "$A1SFM" --gate "$OUT/b1.json" || { echo "FAILED A3 $SPLIT: b1"; exit 4; }
if [ "${A3_DRY:-0}" != 1 ]; then
  [ "$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['gate'])" "$OUT/b1.json")" = PASS ] \
    || { echo "A3 chain: B1 on $SPLIT missed its bar: not training on these cameras" >&2; exit 3; }
fi
# 3 train (the stock trainer, 30,000 steps, no test photos)
run $PY -m afterframe.recon.train_gsplat --scene "$WORK/sfm" --images images --steps 30000 --seed 0 --out "$MODEL" \
    --train-list "$LIST" --test-list "$NONE" || { echo "FAILED A3 $SPLIT: training"; exit 5; }
# 4 score, the SAME command as A1's (runs/a1/garden/jobs.tsv); only the model folder and the output folder change
run $PY -m afterframe.eval.run_scene --cameras own --scene garden --images images_4 --split "$SPLIT" --steps 30000 --seed 0 \
    --a1-run "$MODEL" --stock-run "$STOCK" --out "$OUT" || { echo "FAILED A3 $SPLIT: scoring"; exit 6; }
echo "A3 DONE $SPLIT"
