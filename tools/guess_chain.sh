#!/usr/bin/env bash
# Guess chain (run pq-20261114-guess, DESIGN.md sections 2, 4 R, 5): for one target, D_i of the faithful parent F, then per round
# k = 1..N: place virtual off-path cameras, render them from the round's parent, repair them with Difix (its own environment),
# collect rounds 1..k into pseudo_all.json, fine-tune with train_a2. Every step leaves a marker in TDIR/done/; a rerun skips done steps.
# Steps have no dependency list, so a step that runs removes the markers of EVERY later step (this round and later rounds): nothing
# downstream of a re-run step is reused. A (re-)render clears the round's render/ and repaired/ folders (render_views.render_round).
#
#   tools/guess_chain.sh [--dry-run] <smoke|leave4_s0|all3>
#
# --dry-run prints every step with its full command ("PLAN <step> [GPU|CPU]: ...") and writes nothing.
# Output: $GUESS_OUT_ROOT/<target>/ (default runs/guess/owner_room4). Generated pictures only: nothing here is a filmed photo, and
# nothing here goes into the faithful bundle, the faithful scores or the Reliable View Volume.
# Overrides (tests): GUESS_OUT_ROOT, GUESS_PY, GUESS_DIFIX_ENV, GUESS_PARENT (F).
# Never reads a held-out photo or pose: cameras and references are F's config train_names only (render_views.py checks it).
set -uo pipefail

cd "$(dirname "$0")/.." || exit 1
REPO=$(pwd)

DRY=0
if [[ ${1:-} == --dry-run ]]; then DRY=1; shift; fi
TARGET=${1:-}
[[ $# -le 1 ]] || { echo "usage: $0 [--dry-run] <smoke|leave4_s0|all3>" >&2; exit 2; }

LEAVE4_F=runs/rvv/owner_room4/models/cur/2063dc2/leave4_s0/model
ALL3_F=runs/make/owner_room4/all3/model
KAPPAS=(0.05 0.10 0.20)
MAXV=""
case "$TARGET" in
  smoke)     F=$LEAVE4_F; ROUNDS=1; STEPS=50;   MAXV=8 ;;
  leave4_s0) F=$LEAVE4_F; ROUNDS=3; STEPS=2000 ;;
  all3)      F=$ALL3_F;   ROUNDS=3; STEPS=2000 ;;
  *) echo "unknown target '$TARGET' (smoke | leave4_s0 | all3)" >&2; exit 2 ;;
esac
F=${GUESS_PARENT:-$F}
F=$(realpath -m "$F")
PY=${GUESS_PY:-/home/star/Projects/Afterframe/.venv/bin/python}
DIFIX_ENV=${GUESS_DIFIX_ENV:-runs/make/owner_tools/difix_env.sh}
OUT_ROOT=$(realpath -m "${GUESS_OUT_ROOT:-runs/guess/owner_room4}")
TD=$OUT_ROOT/$TARGET
PSEUDO_WEIGHT=0.5
PSEUDO_EVERY=3
DIFIX_ARGS="--size 1024x576 --decode-first-view-only --seed 0"
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH

[[ -f $F/config.json ]] || { echo "parent model $F has no config.json" >&2; exit 1; }
# scene + image folder of F (read-only; relative scene paths resolve against the repository root)
INFO=$("$PY" -m afterframe.guess.render_views parent-info --model "$F") || { echo "cannot read $F/config.json" >&2; exit 1; }
SCENE=${INFO%%$'\t'*}
IMAGES=${INFO#*$'\t'}
RV=(nice -n 10 "$PY" -m afterframe.guess.render_views)

if (( ! DRY )); then
  mkdir -p "$TD/done"
  exec 9>"$TD/.lock"
  flock -n 9 || { echo "another chain holds $TD/.lock" >&2; exit 3; }
fi
echo "guess chain: target $TARGET, parent $F, $ROUNDS round(s), $STEPS steps, out $TD$( ((DRY)) && echo ' (dry run: nothing is written)')"

# every step in run order (a step that runs invalidates all steps after it)
ORDER=(prepare cam_depth)
for (( k = 1; k <= ROUNDS; k++ )); do ORDER+=("r${k}_place" "r${k}_render" "r${k}_difix" "r${k}_pseudo" "r${k}_train"); done

invalidate_after() {   # NAME: remove the markers of every step after NAME (and the DONE of their round models)
  local name=$1 seen=0 s
  for s in "${ORDER[@]}"; do
    if (( seen )); then
      if [[ -f $TD/done/$s ]]; then rm -f "$TD/done/$s"; echo "  $s: marker removed (an earlier step runs again)"; fi
      if [[ $s == r*_train ]]; then local j=${s%_train}; rm -f "$TD/round_${j#r}/model/DONE"; fi
    fi
    [[ $s == "$name" ]] && seen=1
  done
  (( seen )) || { echo "internal: step $name not in the step order" >&2; exit 1; }
}

# run NAME KIND SHOW CMD...   SHOW = the full command as printed (empty: CMD itself)
run() {
  local name=$1 kind=$2 show=$3; shift 3
  [[ -n $show ]] || show="$*"
  if (( DRY )); then
    echo "PLAN $name [$kind]: $show"
    return 0
  fi
  if [[ -f $TD/done/$name ]]; then echo "$name: DONE already"; return 0; fi
  invalidate_after "$name"
  echo "RUN $name [$kind]: $show"
  local t0=$EPOCHREALTIME s0 rc=0
  s0=$(date -Iseconds)
  "$@" || rc=$?
  local t1=$EPOCHREALTIME
  printf '%s\t%s\t%s\t%s\t%d\n' "$name" "$(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.2f", b-a}')" "$s0" "$(date -Iseconds)" "$rc" \
    >> "$TD/steps.tsv"
  if (( rc != 0 )); then echo "$name FAILED (exit $rc); no marker written, rerun resumes here" >&2; exit "$rc"; fi
  : > "$TD/done/$name"
}

difix_step() {   # TSV LOG: Difix in its own environment, then every repaired picture must exist and decode in full
  local tsv=$1 log=$2 n=1
  if [[ -f $log ]]; then   # an earlier Difix run's log is kept beside the new one, never overwritten
    while [[ -e ${log%.json}.$n.json ]]; do n=$((n + 1)); done
    mv -n "$log" "${log%.json}.$n.json" || return 6
  fi
  ( . "$DIFIX_ENV" && nice -n 10 "$DIFIX_PY" -I runs/make/owner_tools/difix_run.py --mode ref --list "$tsv" --skip-existing \
      $DIFIX_ARGS --log "$log" ) || return $?
  # missing or undecodable (a killed, half-written save) -> named, undecodable ones deleted so a rerun repairs them again
  "$PY" -m afterframe.guess.render_views check-repaired --list "$tsv" || return 4
}

train_step() {   # OUT CMD...: train_a2 writes ckpt.pt, config.json, metrics.json (last); the chain writes DONE
  local out=$1; shift
  rm -f "$out/DONE"
  "$@" || return $?
  [[ -f $out/ckpt.pt && -f $out/config.json && -f $out/metrics.json ]] || { echo "train_a2 left no ckpt/config/metrics in $out" >&2; return 5; }
  : > "$out/DONE"
}

run prepare CPU "" "$PY" -m afterframe.guess.render_views prepare --model "$F" --out "$TD"
run cam_depth GPU "" "${RV[@]}" cam-depth --model "$F" --out "$TD/cam_depth.json"

for (( k = 1; k <= ROUNDS; k++ )); do
  RD=$TD/round_$k
  if (( k == 1 )); then P=$F; else P=$TD/round_$((k - 1))/model; fi
  cap=(); [[ -n $MAXV ]] && cap=(--max-views "$MAXV")
  run "r${k}_place" GPU "" "${RV[@]}" place --round "$k" --target "${KAPPAS[k-1]}" --model "$P" --anchor-model "$F" \
      --cam-depth "$TD/cam_depth.json" --out "$RD/cams.json" "${cap[@]}"
  run "r${k}_render" GPU "" "${RV[@]}" render --cams "$RD/cams.json" --model "$P" --anchor-model "$F" --out "$RD"
  run "r${k}_difix" GPU ". $DIFIX_ENV && nice -n 10 \$DIFIX_PY -I runs/make/owner_tools/difix_run.py --mode ref --list $RD/difix_jobs.tsv --skip-existing $DIFIX_ARGS --log $RD/difix_log.json && check every repaired file (decoded in full; an earlier difix_log.json is kept as difix_log.<n>.json)" \
      difix_step "$RD/difix_jobs.tsv" "$RD/difix_log.json"
  run "r${k}_pseudo" CPU "" "$PY" -m afterframe.guess.render_views pseudo --target-dir "$TD" --round "$k" --out "$RD/pseudo_all.json"
  TRAIN=(nice -n 10 "$PY" -m afterframe.recon.train_a2 --scene "$SCENE" --images "$IMAGES" --train-list "$TD/train_list.txt"
         --test-list "$TD/none.txt" --steps "$STEPS" --seed 0 --out "$RD/model" --init-ckpt "$P"
         --pseudo-cams "$RD/pseudo_all.json" --pseudo-weight "$PSEUDO_WEIGHT" --pseudo-every "$PSEUDO_EVERY")
  run "r${k}_train" GPU "${TRAIN[*]} && write $RD/model/DONE" train_step "$RD/model" "${TRAIN[@]}"
done

CJ=("$PY" -m afterframe.guess.render_views chain-json --target-dir "$TD" --target "$TARGET" --parent "$F" --rounds "$ROUNDS"
    --kappa-targets "$(IFS=,; echo "${KAPPAS[*]}")" --steps "$STEPS" --max-views "$MAXV" --pseudo-weight "$PSEUDO_WEIGHT"
    --pseudo-every "$PSEUDO_EVERY" --difix "difix_ref (nvidia/difix_ref) $DIFIX_ARGS, reference = nearest training photo")
if (( DRY )); then
  echo "PLAN chain_json [CPU]: ${CJ[*]}   (every run, no marker)"
  exit 0
fi
"${CJ[@]}" || exit $?
echo "guess chain $TARGET: done -> $TD/chain.json"
