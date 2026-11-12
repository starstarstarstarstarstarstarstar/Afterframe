#!/usr/bin/env bash
# Submit one A1 chain (tools/a1_dev_chain.sh) to the GPU queue and record it in runs/a1/manifest.tsv.
# Usage: a1_dev_submit.sh NAME ARM SEED [PRIORITY=low]      (never --small; timeout 7200 s)
# Manifest columns (tab separated, no header): name arm seed out_dir job_id submitted_time.
# Refuses (exit 3) a second row for the same name / arm / seed unless that job is in runs/queue/failed.
# Test hooks: A1DEV_REPO (repo root), A1DEV_GPUQ (command used instead of `.venv/bin/python tools/gpuq.py`).
set -u
# DEV-only tool (step 52d): a TEST id (dataset/scene) is refused, and so is every name while a sealed run is named. Nothing is written.
case "${1:-}" in */*) echo "REFUSED: a TEST id (dataset/scene) is not run by this DEV tool" >&2; exit 2;; esac
[ -z "${AFTERFRAME_SEALED_RUN:-}" ] || { echo "REFUSED: a sealed run is named (AFTERFRAME_SEALED_RUN): this DEV tool refuses every name" >&2; exit 2; }
REPO=${A1DEV_REPO:-/home/star/Projects/Afterframe}
cd "$REPO" || exit 3
NAME=${1:?name}; ARM=${2:?arm}; SEED=${3:?seed}; PRIO=${4:-low}
PY=${A1DEV_PY:-.venv/bin/python}
GPUQ=${A1DEV_GPUQ:-"$PY tools/gpuq.py"}
M=runs/a1/manifest.tsv
case "$PRIO" in low|normal) ;; *) echo "REFUSED: priority must be low or normal (never high)"; exit 3;; esac
OUT=$(PYTHONPATH=${A1DEV_PYPATH:-$REPO} $PY -m afterframe.poses.sfm_dev --name "$NAME" --arm "$ARM" --seed "$SEED" --print-a1-dir 2>&1) \
  || { echo "REFUSED $NAME $ARM $SEED: $OUT"; exit 3; }
if [ -f "$M" ]; then
  while IFS=$'\t' read -r n a s o j t; do
    [ "$n" = "$NAME" ] && [ "$a" = "$ARM" ] && [ "$s" = "$SEED" ] || continue
    [ -f "runs/queue/failed/$j.json" ] && continue
    echo "REFUSED $NAME $ARM $SEED: already in $M as job $j (submitted $t); only a failed job may be re-submitted"; exit 3
  done < "$M"
fi
ID=$($GPUQ submit --name "a1dev_${NAME}_${ARM}_s${SEED}" --timeout 7200 --priority "$PRIO" -- \
      bash tools/a1_dev_chain.sh "$NAME" "$ARM" "$SEED" | tail -1)
[ -n "$ID" ] || { echo "FAILED: no job id from the queue"; exit 4; }
mkdir -p runs/a1
printf '%s\t%s\t%s\t%s\t%s\t%s\n' "$NAME" "$ARM" "$SEED" "$OUT" "$ID" "$(date +%Y%m%d-%H%M%S)" >> "$M"
echo "submitted $NAME $ARM seed$SEED $ID ($PRIO) -> $OUT"
