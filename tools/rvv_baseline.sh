#!/usr/bin/env bash
# One fold of the RVV evaluation chain, end to end, resumable:
#   refdepth -> masks -> score (lean) -> census -> geometry (sampler seeds 0, 1)      [fold mode]
#   limits -> table                                                                    [--table FOLDS]
#
#   tools/rvv_baseline.sh OUT FOLD NAME=RUN[,flags] ... [--every N] [--n1 NAME] [--only STAGES] [--table FOLDS]
#   tools/rvv_baseline.sh OUT --table leave2,leave3,leave4                     (CPU only: limits + table over these folds)
#
# Layout (OUT is the rvv --root):
#   OUT/FOLD/views.txt               scored test views (all of them, or the --every subset)
#   OUT/FOLD/refdepth/               reference z-depth of train + ALL test views (all-photo build, docs/RVV_PREREG.md)
#   OUT/FOLD/masks/  OUT/FOLD/score/ holdout masks / holdout score (score/views.json is what rvv reads)
#   OUT/geometry/FOLD/               census.json, geometry_s0.npz, geometry_s1.npz
#   OUT/limits.json OUT/rvv.json OUT/rvv.md
#   OUT/FOLD/logs/<stage>.log        full stdout of each stage (score's log prints scores: do not read it while the
#                                    evaluator is not frozen);  OUT/FOLD/timing.tsv: stage, seconds, status, time
#
# Idempotent: every stage writes OUT/.../.ok_<stage> holding its input signature after success. Same signature -> the
# stage is skipped; another signature over an existing output -> refused (exit 3), nothing is overwritten.
# This script never submits queue jobs; run one fold per queue job, e.g.
#   .venv/bin/python -I tools/gpuq.py submit --name rvv_base_leave4 --cwd $PWD --timeout 5400 --priority high -- \
#       nice -n 10 tools/rvv_baseline.sh runs/rvv/base leave4 stock=runs/rvv/owner_room4/models/stock/2063dc2/leave4_s0/model
# --every N (smoke only): keeps every Nth `off` and `gap` view but ALL `on` views (limits need >= 20 counted on-path views);
#   census then describes only that subset (census.json views_subset). refdepth always covers train + all test views.
# --only STAGES: comma list out of refdepth,masks,score,census,geometry (e.g. `--only refdepth` on the GPU, then
#   `--only census` on the CPU for a census of all test views). Relative paths are relative to the repository root.
# Environment knobs: REF (reference run, default runs/make/owner_room4/all3/model), FRAMES (frames.json, default
# runs/make/owner_room4/frames/frames.json), SCENES (default runs/rvv/owner_room4/scenes), CENSUS_DEVICE (cpu),
# PY (default .venv/bin/python), GEOM_DEVICE (cuda), PREREG (docs/RVV_PREREG.md), INPUTS (frozen fold-input manifest for `score --inputs-manifest`, default
# runs/rvv/owner_room4/INPUTS_v2.json: an arm trained from a depth / start-point file not listed there for the fold is refused
# unless declared ,oracle or ,leaky).
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH PYTHONPATH=$PWD PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=${OMP_NUM_THREADS:-8}
PY=${PY:-.venv/bin/python}
REF=${REF:-runs/make/owner_room4/all3/model}
FRAMES=${FRAMES:-runs/make/owner_room4/frames/frames.json}
SCENES=${SCENES:-runs/rvv/owner_room4/scenes}
PREREG=${PREREG:-docs/RVV_PREREG.md}
INPUTS=${INPUTS:-runs/rvv/owner_room4/INPUTS_v2.json}
CENSUS_DEVICE=${CENSUS_DEVICE:-cpu}
GEOM_DEVICE=${GEOM_DEVICE:-cuda}
ALL_STAGES="refdepth,masks,score,census,geometry"

die() { echo "rvv_baseline: $*" >&2; exit "${2:-1}"; }
[ $# -ge 2 ] || die "usage: $0 OUT FOLD NAME=RUN ... [--every N] [--n1 NAME] [--only STAGES] [--table FOLDS] | $0 OUT --table FOLDS"
OUT=$1; shift
FOLD=""; ARMS=(); EVERY=0; N1=""; ONLY=""; TABLE=""
if [[ $1 != --* ]]; then FOLD=$1; shift; fi
while [ $# -gt 0 ]; do
  case $1 in
    --every) EVERY=$2; shift 2 ;;
    --n1) N1=$2; shift 2 ;;
    --only) ONLY=$2; shift 2 ;;
    --table) TABLE=$2; shift 2 ;;
    --*) die "unknown option $1" ;;
    *=*) ARMS+=("$1"); shift ;;
    *) die "not NAME=RUN: $1" ;;
  esac
done
[ -n "$FOLD" ] || [ -n "$TABLE" ] || die "nothing to do: give a FOLD or --table FOLDS"
[[ $EVERY =~ ^[0-9]+$ ]] || die "--every needs a whole number"
ONLY=${ONLY:-$ALL_STAGES}
for s in ${ONLY//,/ }; do [[ ,$ALL_STAGES, == *,$s,* ]] || die "unknown stage $s"; done
want() { [[ ,$ONLY, == *,$1,* ]]; }
sha() { cat "$@" | sha256sum | cut -c1-16; }
now() { date +%s.%N; }

# stage NAME DIR SIGNATURE CMD... : run CMD unless DIR/.ok_NAME holds SIGNATURE; refuse a different one.
stage() {
  local name=$1 dir=$2 sig=$3; shift 3
  local ok="$dir/.ok_$name" t0 t1 st
  if [ -f "$ok" ]; then
    if [ "$(cat "$ok")" = "$sig" ]; then echo "skip   $name ($dir)"; printf '%s\t0\tskipped\t%s\n' "$name" "$(date -Is)" >> "$TIMING"; return 0; fi
    die "refused: $dir already holds $name from other inputs ($(cat "$ok") != $sig); use another OUT" 3
  fi
  mkdir -p "$dir" "$LOGS"
  echo "run    $name"
  t0=$(now); st=0
  "$@" > "$LOGS/$name.log" 2>&1 || st=$?
  t1=$(now)
  printf '%s\t%s\t%s\t%s\n' "$name" "$(awk -v a="$t0" -v b="$t1" 'BEGIN{printf "%.1f", b-a}')" "$([ $st -eq 0 ] && echo ok || echo "exit=$st")" "$(date -Is)" >> "$TIMING"
  if [ $st -ne 0 ]; then tail -n 5 "$LOGS/$name.log" | grep -iv "psnr\|lpips" >&2 || true; die "$name failed (exit $st), log $LOGS/$name.log" 4; fi
  echo "$sig" > "$ok"
}

if [ -n "$FOLD" ]; then
  F=$SCENES/$FOLD
  [ -f "$F/lists/train.txt" ] && [ -f "$F/lists/test.txt" ] || die "no fold scene at $F"
  D=$OUT/$FOLD; G=$OUT/geometry/$FOLD; LOGS=$D/logs; TIMING=$D/timing.tsv
  mkdir -p "$D" "$LOGS"
  # the scored views: all test views, or (--every N) every Nth off and gap view plus every on view
  VT=$(mktemp); trap 'rm -f "$VT"' EXIT
  if [ "$EVERY" -gt 0 ]; then
    for t in off gap; do awk -v n="$EVERY" 'NF && (c++ % n == 0)' "$F/lists/$t.txt"; done > "$VT"
    awk 'NF' "$F/lists/on.txt" >> "$VT"
  else
    awk 'NF' "$F/lists/test.txt" > "$VT"
  fi
  if [ -f "$D/views.txt" ]; then cmp -s "$VT" "$D/views.txt" || die "refused: $D/views.txt holds another view list; use another OUT" 3
  else cp "$VT" "$D/views.txt"; fi
  V=$D/views.txt; NV=$(grep -c . "$V")
  SUBSET=$([ "$EVERY" -gt 0 ] && echo 1 || echo 0)
  echo "fold $FOLD: $NV views ($([ "$SUBSET" = 1 ] && echo "--every $EVERY subset" || echo all)); out $D"
  BASE="fold=$FOLD scene=$(sha "$F/lists/train.txt" "$F/lists/test.txt") ref=$REF"
  if want refdepth; then
    stage refdepth "$D/refdepth" "$BASE" \
      nice -n 10 $PY -m afterframe.eval.holdout refdepth --scene "$F" --list "$F/lists/train.txt,$F/lists/test.txt" --out "$D/refdepth" --run "$REF"
  fi
  if want masks; then
    stage masks "$D/masks" "$BASE views=$(sha "$V")" \
      nice -n 10 $PY -m afterframe.eval.holdout masks --scene "$F" --depth "$D/refdepth" --train "$F/lists/train.txt" --test "$V" --out "$D/masks"
  fi
  if want score; then
    [ ${#ARMS[@]} -gt 0 ] || die "score needs at least one NAME=RUN arm"
    AA=(); for x in "${ARMS[@]}"; do AA+=(--arm "$x"); done
    NN=(); [ -n "$N1" ] && NN=(--n1-depth "$N1")
    stage score "$D/score" "$BASE views=$(sha "$V") arms=${ARMS[*]} n1=$N1 frames=$FRAMES inputs=$(sha "$INPUTS")" \
      nice -n 10 $PY -m afterframe.eval.holdout score --scene "$F" --fold "$FOLD" --masks "$D/masks" --out "$D/score" "${AA[@]}" "${NN[@]}" \
        --views "$V" --frames-json "$FRAMES" --inputs-manifest "$INPUTS"
  fi
  CV=(); [ "$SUBSET" = 1 ] && CV=(--views "$V")
  CSIG="$BASE frames=$FRAMES views=$([ "$SUBSET" = 1 ] && sha "$V" || echo all)"
  CENV=(); [ "$CENSUS_DEVICE" = cpu ] && CENV=(CUDA_VISIBLE_DEVICES=)   # hide the card only for a CPU census
  if want census; then
    stage census "$G" "$CSIG" \
      env "${CENV[@]}" nice -n 10 $PY -m afterframe.eval.rvv census --scene "$F" --depth "$D/refdepth" --frames "$FRAMES" --fold "$FOLD" \
        --out "$G" --device "$CENSUS_DEVICE" "${CV[@]}"
  fi
  if want geometry; then
    for s in 0 1; do
      stage "geometry_s$s" "$G" "$CSIG ckpt=$REF seed=$s" \
        nice -n 10 $PY -m afterframe.eval.rvv geometry --scene "$F" --depth "$D/refdepth" --frames "$FRAMES" --fold "$FOLD" --out "$G" \
          --ckpt "$REF" --seed "$s" --device "$GEOM_DEVICE"
    done
  fi
fi

if [ -n "$TABLE" ]; then
  LOGS=$OUT/logs; TIMING=$OUT/timing.tsv; mkdir -p "$LOGS"
  VJ=(); for f in ${TABLE//,/ }; do
    [ -f "$OUT/$f/score/views.json" ] || die "--table: $OUT/$f/score/views.json missing (score fold $f first)"
    [ -f "$OUT/geometry/$f/census.json" ] || die "--table: $OUT/geometry/$f/census.json missing"
    VJ+=("$OUT/$f/score/views.json")
  done
  have=$(cd "$OUT/geometry" && ls -d */ 2>/dev/null | tr -d / | sort | paste -sd,)
  [ "$have" = "$(echo "${TABLE//,/ }" | tr ' ' '\n' | sort | paste -sd,)" ] \
    || die "--table $TABLE but $OUT/geometry holds folds [$have]: limits and the table pool every fold with descriptors"
  VIEWS=$(IFS=,; echo "${VJ[*]}")
  TSIG="folds=$TABLE views=$(sha "${VJ[@]}") geom=$(sha "$OUT"/geometry/*/census.json) prereg=$(sha "$PREREG")"
  # limits.json is frozen by rvv itself (rewritten never; a different result is refused)
  stage limits "$OUT" "$TSIG" env CUDA_VISIBLE_DEVICES= nice -n 10 $PY -m afterframe.eval.rvv limits --root "$OUT" --views "$VIEWS"
  stage table "$OUT" "$TSIG" env CUDA_VISIBLE_DEVICES= nice -n 10 $PY -m afterframe.eval.rvv table --root "$OUT" --views "$VIEWS" \
    --prereg "$PREREG" --frames "$FRAMES"
fi
echo "rvv_baseline: done"
