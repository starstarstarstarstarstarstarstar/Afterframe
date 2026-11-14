#!/usr/bin/env bash
# Teach saved views into the whole-room guess model (guess layer G6; afterframe/guess/teach.py, run pq-20261114-guess DESIGN_G6.md).
# Everything this makes is GENERATED ("plausible, unverified"): a separate guess bundle, never the faithful bundle, never a score.
#
#   tools/guess_teach.sh [--dry-run] NAME VIEWS_FILE
#
# VIEWS_FILE: one saved view per line, as the viewer writes it with key P (the whole address, or just x,y,z,yaw,pitch[,w|f]);
# blank lines and lines starting with '#' are skipped. Output: $GUESS_OUT_ROOT/NAME/ (plan.json, round_K/, bundle/, check/,
# result.json). Finished steps leave a marker under done/, so a rerun resumes; --dry-run prints every step and writes nothing.
# Run it as ONE job of tools/gpuq.py: each GPU step also waits for free memory itself, because the queue cannot see the desktop's share.
#
# Steps: prepare, plan (the routes), then per round K = 1..3: cams, render (from round K-1's model), difix (no reference),
# pseudo (all repaints so far), train (2,000 steps on the photos + the repaints); then export (lineage checked), check_render +
# check_difix (never-trained poses and the saved views, from the faithful, the start and the taught model), damage (PSNR against the
# photo at the filmed cameras), report. Settings are those of the measured route experiments (G3, G4, G5): nothing is tuned here.
#
# Environment (defaults = the owner's room): GUESS_F faithful model run · GUESS_START start guess model · GUESS_CAM_DEPTH F's
# cam_depth.json · GUESS_F_BUNDLE the faithful viewer bundle the views were saved on · GUESS_F_NAME its name in the viewer ·
# GUESS_OUT_ROOT (must lie under runs/guess/) · GUESS_STEPS (2000) · GUESS_DAMAGE_EVERY (1 = every filmed camera) · GUESS_PY ·
# GUESS_DIFIX_ENV. A NAME belongs to ONE set of views and ONE set of settings: a rerun with other views or settings is refused
# (exit 3), so a finished step is never reused for something else. Tests only: GUESS_ALLOW_ANY_OUT=1, GUESS_NVIDIA_SMI.
set -uo pipefail
cd "$(dirname "$0")/.." || exit 1

DRY=0
if [[ ${1:-} == --dry-run ]]; then DRY=1; shift; fi
[[ $# -eq 2 ]] || { echo "usage: $0 [--dry-run] NAME VIEWS_FILE" >&2; exit 2; }
NAME=$1
VIEWS=$2
[[ $NAME =~ ^[A-Za-z0-9_]+$ ]] || { echo "NAME may hold letters, digits and underscores only: '$NAME'" >&2; exit 2; }
[[ -f $VIEWS ]] || { echo "views file $VIEWS is missing" >&2; exit 2; }

F=$(realpath -m "${GUESS_F:-runs/make/owner_room4/all3/model}")
START=$(realpath -m "${GUESS_START:-runs/guess/owner_room4/all3/round_3/model}")
CAM_DEPTH=$(realpath -m "${GUESS_CAM_DEPTH:-runs/guess/owner_room4/all3/cam_depth.json}")
F_BUNDLE=$(realpath -m "${GUESS_F_BUNDLE:-runs/make/owner_room4/all3/bundle}")
F_NAME=${GUESS_F_NAME:-owner_room4_all3}
TD=$(realpath -m "${GUESS_OUT_ROOT:-runs/guess/owner_room4/teach}")/$NAME
STEPS=${GUESS_STEPS:-2000}
EVERY=${GUESS_DAMAGE_EVERY:-1}
PY=${GUESS_PY:-/home/star/Projects/Afterframe/.venv/bin/python}
DIFIX_ENV=${GUESS_DIFIX_ENV:-runs/make/owner_tools/difix_env.sh}
SMI=${GUESS_NVIDIA_SMI:-nvidia-smi}
LABEL="plausible, unverified"
ROUNDS=3
PSEUDO_WEIGHT=0.5
PSEUDO_EVERY=3
DIFIX_ARGS="--mode noref --size 1024x576 --seed 0"
NEED_DIFIX=14848      # MiB free before a repaint step (docs/PINS_DIFIX.md section 8: peaks up to 14.54 GiB reserved)
NEED_TRAIN=10240      # a fine-tune of the whole-room model peaked at 8.50 GiB
NEED_RENDER=4096
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH PYTHONDONTWRITEBYTECODE=1

GUESS_ROOT=$(realpath -m runs/guess)
case "$TD" in
  "$GUESS_ROOT"/*) ;;
  *) [[ ${GUESS_ALLOW_ANY_OUT:-0} == 1 ]] || { echo "refusing: the output folder $TD is not under $GUESS_ROOT" >&2; exit 2; } ;;
esac
for m in "$F" "$START" "$F_BUNDLE"; do   # the output folder may never hold (or be) one of its own inputs
  case "$m/" in "$TD"/*) echo "refusing: $m lies inside the output folder $TD" >&2; exit 2;; esac
done
if [[ -d $TD && -n "$(ls -A "$TD" 2>/dev/null)" && ! -f $TD/settings.txt ]]; then
  # e.g. a folder of tools/guess_chain.sh, whose step markers have the same names: its models would be overwritten
  echo "refusing: $TD exists and was not made by this script (no settings.txt): use a new NAME" >&2; exit 3
fi
for m in "$F" "$START"; do [[ -f $m/config.json ]] || { echo "model $m has no config.json" >&2; exit 1; }; done
env CUDA_VISIBLE_DEVICES= "$PY" -m afterframe.guess.teach check-views --views "$VIEWS" || exit 2
SETTINGS="faithful=$F
start=$START
cam_depth=$CAM_DEPTH
faithful_bundle=$F_BUNDLE
faithful_name=$F_NAME
rounds=$ROUNDS steps=$STEPS pseudo_weight=$PSEUDO_WEIGHT pseudo_every=$PSEUDO_EVERY
difix=$DIFIX_ARGS
difix_env=$(realpath -m "$DIFIX_ENV")
python=$PY
damage_every=$EVERY"
INFO=$("$PY" -m afterframe.guess.render_views parent-info --model "$F") || { echo "cannot read $F/config.json" >&2; exit 1; }
SCENE=${INFO%%$'\t'*}
IMAGES=${INFO#*$'\t'}
RV=(nice -n 10 "$PY" -m afterframe.guess.render_views)
TE=(nice -n 10 "$PY" -m afterframe.guess.teach)
CPU=(env CUDA_VISIBLE_DEVICES= nice -n 10 "$PY" -m)

if (( ! DRY )); then
  mkdir -p "$TD/done"
  exec 9>"$TD/.lock"
  flock -n 9 || { echo "another run holds $TD/.lock" >&2; exit 3; }
  if [[ -f $TD/views.txt ]] && ! cmp -s "$VIEWS" "$TD/views.txt"; then
    echo "$TD was made from other views ($TD/views.txt differs from $VIEWS): use a new NAME" >&2; exit 3
  fi
  if [[ -f $TD/settings.txt ]]; then
    if [[ "$(cat "$TD/settings.txt")" != "$SETTINGS" ]]; then
      echo "$TD was made with other settings (see $TD/settings.txt): use a new NAME" >&2; exit 3
    fi
  else
    printf '%s\n' "$SETTINGS" > "$TD/settings.txt"
  fi
  # every launch is logged with the code it ran (not compared: a rerun after a fix to a late step is allowed, and visible here)
  printf '%s\t%s\n' "$(date -Iseconds)" "$(git rev-parse HEAD 2>/dev/null || echo unknown)$([[ -n "$(git status --porcelain --untracked-files=no -- afterframe tools 2>/dev/null)" ]] && echo -dirty)" >> "$TD/launches.tsv"
fi
echo "guess teach: $NAME, views $VIEWS, faithful $F, start $START, $ROUNDS rounds of $STEPS steps, out $TD$( ((DRY)) && echo ' (dry run: nothing is written)')"

ORDER=(prepare plan)
for (( k = 1; k <= ROUNDS; k++ )); do ORDER+=("r${k}_cams" "r${k}_render" "r${k}_difix" "r${k}_pseudo" "r${k}_train"); done
ORDER+=(export check_render check_difix damage report)

invalidate_after() {   # NAME: remove the markers of every step after NAME (and the DONE of their round models)
  local name=$1 seen=0 s j
  for s in "${ORDER[@]}"; do
    if (( seen )); then
      if [[ -f $TD/done/$s ]]; then rm -f "$TD/done/$s"; echo "  $s: marker removed (an earlier step runs again)"; fi
      if [[ $s == r*_train ]]; then j=${s%_train}; rm -f "$TD/round_${j#r}/model/DONE"; fi
    fi
    [[ $s == "$name" ]] && seen=1
  done
  (( seen )) || { echo "internal: step $name not in the step order" >&2; exit 1; }
}

gpu_wait() {   # NEED_MIB: wait up to 10 minutes for free memory (a read-only nvidia-smi query; nothing is killed or moved)
  local need=$1 free=0 i
  for i in $(seq 1 20); do
    free=$("$SMI" --query-gpu=memory.total,memory.used --format=csv,noheader,nounits | awk -F', *' 'NR==1 {print $1 - $2}')
    if [[ ${free:-0} -ge $need ]]; then return 0; fi
    echo "  waiting for GPU memory: ${free:-?} MiB free, $need needed ($i/20)"; sleep 30
  done
  echo "ENVIRONMENT: ${free:-?} MiB free, $need needed" >&2
  return 75
}

run() {   # NAME KIND NEED_MIB SHOW CMD...
  local name=$1 kind=$2 need=$3 show=$4; shift 4
  [[ -n $show ]] || show="$*"
  if (( DRY )); then echo "PLAN $name [$kind]: $show"; return 0; fi
  if [[ -f $TD/done/$name ]]; then echo "$name: DONE already"; return 0; fi
  invalidate_after "$name"
  if [[ $kind == GPU ]]; then gpu_wait "$need" || exit $?; fi
  echo "RUN $name [$kind]: $show"
  local t0=$EPOCHREALTIME s0 rc=0 t1
  s0=$(date -Iseconds)
  "$@" || rc=$?
  t1=$EPOCHREALTIME
  printf '%s\t%s\t%s\t%s\t%d\n' "$name" "$(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.2f", b-a}')" "$s0" "$(date -Iseconds)" "$rc" \
    >> "$TD/steps.tsv"
  if (( rc != 0 )); then echo "$name FAILED (exit $rc); no marker written, a rerun resumes here" >&2; exit "$rc"; fi
  : > "$TD/done/$name"
}

prepare_step() {   # the chain's own prepare (train_list.txt = F's train_names, none.txt), the views, the start model's check
  "${CPU[@]}" afterframe.guess.render_views prepare --model "$F" --out "$TD" || return $?
  cp "$VIEWS" "$TD/views.txt" || return $?
  "${CPU[@]}" afterframe.guess.teach start --model "$F" --start "$START" --out "$TD/start_model.json"
}

difix_step() {   # TSV(IN<TAB>OUT) LOG CHECK...: no-reference repaint in its own environment, then every repaint must decode in full
  local tsv=$1 log=$2 n=1; shift 2
  if [[ -f $log ]]; then   # an earlier repaint run's log is kept beside the new one, never overwritten
    while [[ -e ${log%.json}.$n.json ]]; do n=$((n + 1)); done
    mv -n "$log" "${log%.json}.$n.json" || return 6
  fi
  ( . "$DIFIX_ENV" && nice -n 10 "$DIFIX_PY" -I runs/make/owner_tools/difix_run.py $DIFIX_ARGS --list "$tsv" --log "$log" ) || return $?
  "$@" || return 4
}

round_difix() {   # ROUND_DIR: render_views wrote render<TAB>reference<TAB>repaired; the no-reference repaint takes columns 1 and 3
  local rd=$1
  cut -f1,3 "$rd/difix_jobs.tsv" > "$rd/difix_noref.tsv" || return $?
  difix_step "$rd/difix_noref.tsv" "$rd/difix_log.json" "${CPU[@]}" afterframe.guess.render_views check-repaired --list "$rd/difix_jobs.tsv"
}

train_step() {   # OUT CMD...: train_a2 writes ckpt.pt, config.json, metrics.json (last); this script writes DONE
  local out=$1; shift
  rm -f "$out/DONE"
  "$@" || return $?
  [[ -f $out/ckpt.pt && -f $out/config.json && -f $out/metrics.json ]] || { echo "train_a2 left no ckpt/config/metrics in $out" >&2; return 5; }
  : > "$out/DONE"
}

export_step() {   # the bundle's provenance counts every guess round of the lineage (the start model's rounds + these)
  local g=$1 n
  n=$("${CPU[@]}" afterframe.guess.teach rounds --run "$g" --parent-run "$F") || return $?
  "${CPU[@]}" afterframe.guess.export_guess --run "$g" --parent-bundle "$F_BUNDLE" --parent-name "$F_NAME" --parent-run "$F" \
      --cam-depth "$CAM_DEPTH" --rounds "$n" --out "$TD/bundle"
}

DIFIX_SHOW=". $DIFIX_ENV && nice -n 10 \$DIFIX_PY -I runs/make/owner_tools/difix_run.py $DIFIX_ARGS"

run prepare CPU 0 "render_views prepare --model $F --out $TD && cp $VIEWS $TD/views.txt && teach start --model $F --start $START --out $TD/start_model.json" prepare_step
run plan GPU $NEED_RENDER "" "${TE[@]}" plan --model "$F" --cam-depth "$CAM_DEPTH" --bundle "$F_BUNDLE" --views "$TD/views.txt" --out "$TD/plan.json"
for (( k = 1; k <= ROUNDS; k++ )); do
  RD=$TD/round_$k
  if (( k == 1 )); then P=$START; else P=$TD/round_$((k - 1))/model; fi
  run "r${k}_cams" CPU 0 "" "${CPU[@]}" afterframe.guess.teach cams --plan "$TD/plan.json" --round "$k" --parent "$P" --out "$RD/cams.json"
  run "r${k}_render" GPU $NEED_RENDER "" "${RV[@]}" render --cams "$RD/cams.json" --model "$P" --anchor-model "$F" --out "$RD"
  run "r${k}_difix" GPU $NEED_DIFIX "cut -f1,3 $RD/difix_jobs.tsv > $RD/difix_noref.tsv && $DIFIX_SHOW --list $RD/difix_noref.tsv --log $RD/difix_log.json && render_views check-repaired --list $RD/difix_jobs.tsv" \
      round_difix "$RD"
  run "r${k}_pseudo" CPU 0 "" "${CPU[@]}" afterframe.guess.render_views pseudo --target-dir "$TD" --round "$k" --out "$RD/pseudo_all.json"
  TRAIN=(nice -n 10 "$PY" -m afterframe.recon.train_a2 --scene "$SCENE" --images "$IMAGES" --train-list "$TD/train_list.txt"
         --test-list "$TD/none.txt" --steps "$STEPS" --seed 0 --out "$RD/model" --init-ckpt "$P"
         --pseudo-cams "$RD/pseudo_all.json" --pseudo-weight "$PSEUDO_WEIGHT" --pseudo-every "$PSEUDO_EVERY")
  run "r${k}_train" GPU $NEED_TRAIN "${TRAIN[*]} && write $RD/model/DONE" train_step "$RD/model" "${TRAIN[@]}"
done
G=$TD/round_$ROUNDS/model
MODELS=(--model "faithful=$F" --model "start=$START" --model "taught=$G")
run export CPU 0 "teach rounds --run $G --parent-run $F  ->  N; export_guess --run $G --parent-bundle $F_BUNDLE --parent-name $F_NAME --parent-run $F --cam-depth $CAM_DEPTH --rounds N --out $TD/bundle" \
    export_step "$G"
run check_render GPU $NEED_RENDER "" "${TE[@]}" check-render --plan "$TD/plan.json" "${MODELS[@]}" --out "$TD/check"
run check_difix GPU $NEED_DIFIX "$DIFIX_SHOW --list $TD/check/difix_noref.tsv --log $TD/check/difix_log.json && teach check-repaired --list $TD/check/difix_noref.tsv" \
    difix_step "$TD/check/difix_noref.tsv" "$TD/check/difix_log.json" "${CPU[@]}" afterframe.guess.teach check-repaired --list "$TD/check/difix_noref.tsv"
run damage GPU $NEED_RENDER "" "${TE[@]}" damage --faithful "$F" "${MODELS[@]}" --base start --every "$EVERY" --out "$TD/check/damage.json"
run report CPU 0 "" "${CPU[@]}" afterframe.guess.teach report --target-dir "$TD" --out "$TD/result.json"
if (( DRY )); then echo "PLAN end: print the bundle folder and the viewer link"; exit 0; fi
echo "guess teach $NAME: done -> $TD/result.json   (everything in it is \"$LABEL\": AI-generated, not filmed)"
echo "show it: ln -sfn $TD/bundle viewer/public/GUESS_NAME   (a name of your choice), then open  ?bundle=$F_NAME&guess=GUESS_NAME"
