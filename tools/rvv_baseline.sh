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
# PY is spelled ONE way from every worktree: its directory is resolved (pwd -P) and its name kept (.venv/bin/python is itself a
#   link to /usr/bin/python3.11; resolving that would drop the venv), so a worktree's .venv link loads the same gsplat build.
# --share DIR (or env RVV_SHARE; default off = as before): a cache of the method-independent stages refdepth, masks, census and
#   geometry across OUT roots. Each entry DIR/<stage>/<key>/ holds xsig (the full input signature: the stage's own signature
#   plus content hashes of the fold scene, the reference run, frames.json, the code under afterframe/, the device, and the
#   interpreter: py_env = its resolved binary, the venv's pyvenv.cfg, every installed package's RECORD (the venv's lib/) and
#   gsplat's JIT build (gsplat*.so under ${TORCH_EXTENSIONS_DIR:-~/.cache/torch_extensions}); never OUT), files/ and MANIFEST.sha256. A hit: refdepth / masks become a link to files/, census / geometry files are
#   copied in, after the manifest checks out (a bad manifest is refused, exit 6). A miss runs the stage and publishes it.
#   masks / census / geometry are shared only when OUT/FOLD/refdepth is itself a share entry (their key names that entry).
# score: SCORE_JOBS=N (default 1) -> holdout score --jobs N; REUSE_NULLS=DIR (default off) -> --reuse-nulls DIR (both lossless,
#   see afterframe/eval/holdout.py; either one is added to the score signature only when set).
set -euo pipefail
cd "$(dirname "$0")/.."
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH PYTHONPATH=$PWD PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=${OMP_NUM_THREADS:-8}
PY=${PY:-.venv/bin/python}
if [[ $PY == */* ]]; then PY="$(cd "$(dirname "$PY")" && pwd -P)/$(basename "$PY")"; else PY=$(command -v "$PY"); fi
SHARE=${RVV_SHARE:-}
SCORE_JOBS=${SCORE_JOBS:-1}
REUSE_NULLS=${REUSE_NULLS:-}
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
    --share) SHARE=$2; shift 2 ;;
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
tree_sha() { (cd "$1" && find -L . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum) | sha256sum | cut -c1-16; }
# py_env: content hash of the interpreter the stages run (see --share above); a missing part hashes as absent, never an error.
py_env() {
  local venv ext; venv=$(dirname "$(dirname "$PY")"); ext=${TORCH_EXTENSIONS_DIR:-$HOME/.cache/torch_extensions}
  { sha256sum "$(readlink -f "$PY")"
    if [ -f "$venv/pyvenv.cfg" ]; then sha256sum "$venv/pyvenv.cfg"; fi
    if [ -d "$venv/lib" ]; then find -L "$venv/lib" -path '*.dist-info/RECORD' -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum; fi
    if [ -d "$ext" ]; then find -L "$ext" -name 'gsplat*.so' -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum; fi
  } | sha256sum | cut -c1-16
}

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

# ---- the shared cache (--share): never consulted when SHARE is empty
publish() {   # publish ENTRY XSIG SRC FILE... : copy FILEs of SRC into the share entry ENTRY, atomically (tmp dir + mv)
  local entry=$1 xsig=$2 src=$3; shift 3
  local tmp; tmp="$(dirname "$entry")/.tmp.$(basename "$entry").$$"
  rm -rf "$tmp"; mkdir -p "$tmp/files"
  (cd "$src" && cp -a --reflink=auto --parents "$@" "$tmp/files/")
  (cd "$tmp/files" && find . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum) > "$tmp/MANIFEST.sha256"
  printf '%s\n' "$xsig" > "$tmp/xsig"
  mv -T "$tmp" "$entry" 2>/dev/null || { rm -rf "$tmp"; [ -f "$entry/xsig" ] || die "share: could not publish $entry" 6; }
}
hit() {       # hit ENTRY XSIG : 0 when ENTRY holds XSIG and its files match the manifest; 1 when absent; refuse anything else
  local entry=$1 xsig=$2
  [ -f "$entry/xsig" ] || return 1
  [ "$(cat "$entry/xsig")" = "$xsig" ] || die "share: $entry holds another signature (key collision?); refused" 6
  (cd "$entry/files" && sha256sum --quiet -c ../MANIFEST.sha256 >/dev/null 2>&1) || die "share: $entry does not match its MANIFEST; refused" 6
  [ "$(cd "$entry/files" && find . -type f | wc -l)" = "$(wc -l < "$entry/MANIFEST.sha256")" ] || die "share: $entry holds files outside its MANIFEST; refused" 6
}
key_of() { printf '%s' "$1" | sha256sum | cut -c1-24; }
logshared() { echo "shared $1 ($2)"; printf '%s\t0\tshared\t%s\n' "$1" "$(date -Is)" >> "$TIMING"; }
# shared_dir NAME DIR SIG XSIG CMD... : the stage owns all of DIR -> DIR becomes a link into the share
shared_dir() {
  local name=$1 dir=$2 sig=$3 xsig=$4; shift 4
  if [ -z "$SHARE" ] || [ -z "$xsig" ] || [ -e "$dir" ] || [ -L "$dir" ]; then stage "$name" "$dir" "$sig" "$@"; return; fi
  local entry; entry="$SHARE/$name/$(key_of "$xsig")"
  if hit "$entry" "$xsig"; then ln -s "$entry/files" "$dir"; logshared "$name" "$entry"; return; fi
  stage "$name" "$dir" "$sig" "$@"
  mkdir -p "$SHARE/$name"
  publish "$entry" "$xsig" "$dir" $(cd "$dir" && find . -mindepth 1 -maxdepth 1 -printf '%P\n' | LC_ALL=C sort)
  rm -rf "$dir"; ln -s "$entry/files" "$dir"
}
# shared_files NAME DIR SIG XSIG "FILES" CMD... : the stage writes FILES (and .ok_NAME) into a DIR it shares with other stages
shared_files() {
  local name=$1 dir=$2 sig=$3 xsig=$4 files=$5; shift 5
  if [ -z "$SHARE" ] || [ -z "$xsig" ] || [ -f "$dir/.ok_$name" ]; then stage "$name" "$dir" "$sig" "$@"; return; fi
  local entry f; entry="$SHARE/$name/$(key_of "$xsig")"
  if hit "$entry" "$xsig"; then
    for f in $files; do [ ! -e "$dir/$f" ] || die "refused: $dir/$f exists without .ok_$name; use another OUT" 3; done
    mkdir -p "$dir"
    for f in $files; do cp --reflink=auto "$entry/files/$f" "$dir/$f"; done
    echo "$sig" > "$dir/.ok_$name"; logshared "$name" "$entry"; return
  fi
  stage "$name" "$dir" "$sig" "$@"
  mkdir -p "$SHARE/$name"
  publish "$entry" "$xsig" "$dir" $files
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
  SHARED_DEP=""
  if [ -n "$SHARE" ]; then
    mkdir -p "$SHARE"; SHARE=$(cd "$SHARE" && pwd -P)
    CODE=$(cd afterframe && find . -name '*.py' -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum | sha256sum | cut -c1-16)
    XB="code=$CODE py=$PY py_env=$(py_env) scene_dir=$(cd "$F" && pwd -P) scene_tree=$(tree_sha "$F")"
    XREF="ref_dir=$(cd "$REF" && pwd -P) ref_tree=$(tree_sha "$REF")"
    XFR="frames_path=$(readlink -f "$FRAMES") frames_sha=$(sha "$FRAMES")"
  fi
  if want refdepth; then
    shared_dir refdepth "$D/refdepth" "$BASE" "$BASE | ${XB:-} ${XREF:-} device=cuda" \
      nice -n 10 $PY -m afterframe.eval.holdout refdepth --scene "$F" --list "$F/lists/train.txt,$F/lists/test.txt" --out "$D/refdepth" --run "$REF"
  fi
  if [ -n "$SHARE" ] && [ -L "$D/refdepth" ] && [[ $(readlink -f "$D/refdepth") == "$SHARE"/refdepth/*/files ]]; then
    SHARED_DEP="dep=$(readlink -f "$D/refdepth")"
  fi
  if want masks; then
    MSIG="$BASE views=$(sha "$V")"
    shared_dir masks "$D/masks" "$MSIG" "$([ -n "$SHARED_DEP" ] && echo "$MSIG | $XB $SHARED_DEP device=cuda")" \
      nice -n 10 $PY -m afterframe.eval.holdout masks --scene "$F" --depth "$D/refdepth" --train "$F/lists/train.txt" --test "$V" --out "$D/masks"
  fi
  if want score; then
    [ ${#ARMS[@]} -gt 0 ] || die "score needs at least one NAME=RUN arm"
    AA=(); for x in "${ARMS[@]}"; do AA+=(--arm "$x"); done
    NN=(); [ -n "$N1" ] && NN=(--n1-depth "$N1")
    FF=(); FSIG=""
    [ "$SCORE_JOBS" != 1 ] && { FF+=(--jobs "$SCORE_JOBS"); FSIG+=" jobs=$SCORE_JOBS"; }
    [ -n "$REUSE_NULLS" ] && { FF+=(--reuse-nulls "$REUSE_NULLS"); FSIG+=" reuse_nulls=$REUSE_NULLS"; }
    stage score "$D/score" "$BASE views=$(sha "$V") arms=${ARMS[*]} n1=$N1 frames=$FRAMES inputs=$(sha "$INPUTS")$FSIG" \
      nice -n 10 $PY -m afterframe.eval.holdout score --scene "$F" --fold "$FOLD" --masks "$D/masks" --out "$D/score" "${AA[@]}" "${NN[@]}" \
        --views "$V" --frames-json "$FRAMES" --inputs-manifest "$INPUTS" "${FF[@]}"
  fi
  CV=(); [ "$SUBSET" = 1 ] && CV=(--views "$V")
  CSIG="$BASE frames=$FRAMES views=$([ "$SUBSET" = 1 ] && sha "$V" || echo all)"
  CENV=(); [ "$CENSUS_DEVICE" = cpu ] && CENV=(CUDA_VISIBLE_DEVICES=)   # hide the card only for a CPU census
  if want census; then
    shared_files census "$G" "$CSIG" "$([ -n "$SHARED_DEP" ] && echo "$CSIG | $XB $SHARED_DEP $XFR device=$CENSUS_DEVICE")" \
      "census.json descriptors.json" \
      env "${CENV[@]}" nice -n 10 $PY -m afterframe.eval.rvv census --scene "$F" --depth "$D/refdepth" --frames "$FRAMES" --fold "$FOLD" \
        --out "$G" --device "$CENSUS_DEVICE" "${CV[@]}"
  fi
  if want geometry; then
    for s in 0 1; do
      shared_files "geometry_s$s" "$G" "$CSIG ckpt=$REF seed=$s" \
        "$([ -n "$SHARED_DEP" ] && echo "$CSIG ckpt=$REF seed=$s | $XB $XREF $SHARED_DEP $XFR device=$GEOM_DEVICE")" \
        "geometry_s$s.npz geometry_s$s.json" \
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
