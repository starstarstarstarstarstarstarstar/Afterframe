#!/usr/bin/env bash
# Capped all-images model (PREREG section 3, "When the evaluator's all-images model does not fit the card").
#   ref_capped_chain.sh garden-check   capped garden model -> masks into runs/refgeom_capped/garden -> known-answer check
#   ref_capped_chain.sh scene NAME     DEV scene NAME: capped model; masks ONLY if runs/capped_check/garden/result.txt ends in PASS
# Env: REFCAP_DRYRUN=1 prints the training command instead of running it (no GPU); REFCAP_MAX (default 6000000).
# Exit codes: 2 not a usable DEV scene (nothing opened); 3 capped reference not trusted (no mask built).
set -u
cd /home/star/Projects/Afterframe
PY=.venv/bin/python
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
MAXS=${REFCAP_MAX:-6000000}
CHECK=runs/capped_check/garden/result.txt
mode=${1:-}; name=${2:-}

train_capped() {   # scene_dir images out all_list none_list
  local cmd=($PY -m afterframe.recon.train_ref_capped --scene "$1" --images "$2" --steps 30000 --seed 0 --out "$3"
             --train-list "$4" --test-list "$5" --max-splats "$MAXS")
  if [ "${REFCAP_DRYRUN:-0}" = 1 ]; then echo "DRYRUN would run: nice -n 10 ${cmd[*]}"; return 0; fi
  mkdir -p "$3"
  nice -n 10 "${cmd[@]}"
}

case "$mode" in
garden-check)
  S=garden; O=runs/dev/garden/ref_capped_s0; R=runs/refgeom_capped/garden; U=runs/refgeom/garden
  mkdir -p "$O" runs/capped_check/garden
  # same lists / images / steps / seed as the uncapped all-images model runs/oracle_garden
  train_capped data/mipnerf360/garden images_4 "$O" runs/dev/garden/lists/all.txt runs/dev/garden/lists/none.txt || exit $?
  [ -f "$O/ckpt.pt" ] || { echo "no capped model at $O"; exit 3; }
  for sp in every8 sector; do
    mkdir -p "$R/$sp"
    cp "$U/$sp/train.txt" "$R/$sp/train.txt"; cp "$U/$sp/test.txt" "$R/$sp/test.txt"
  done
  cp "$O/capped_reference.json" "$R/capped_reference.json"
  $PY -m afterframe.recon.render_depth --run "$O" --out "$R/depth_oracle" || exit $?
  $PY -m afterframe.eval.refgeom_run --scene garden --split every8 --root runs/refgeom_capped --images images_4 || exit $?
  $PY -m afterframe.eval.refgeom_run --scene garden --split sector --root runs/refgeom_capped --images images_4 || exit $?
  $PY -m afterframe.eval.capped_ref_check --uncapped "$U" --capped "$R" --renders runs/dev/garden/ref_O_s0 \
      --guard-renders runs/calib_garden_30k --scene-dir data/mipnerf360/garden --images images_4 --out runs/capped_check/garden
  rc=$?; echo "CAPPED CHECK DONE garden (check exit $rc)"; exit 0 ;;
scene)
  [ -n "$name" ] || { echo "usage: $0 scene NAME"; exit 2; }
  # registry first: a non-DEV or unusable name exits 2 before any scene file is opened
  $PY - "$name" <<'PYEOF' || exit 2
import sys
from afterframe.ingest import registry
n = sys.argv[1]
try:
    r = registry.row(n)
except (ValueError, KeyError) as e:
    print(f"REFUSED: {e}", file=sys.stderr); sys.exit(2)
if r["set"] != "DEV" or not r["usable"]:
    print(f"REFUSED: {n!r} is in the {r['set']} set (usable={r['usable']}): capped references are built for usable DEV scenes only", file=sys.stderr); sys.exit(2)
PYEOF
  D=$($PY -c "
import sys
from afterframe.ingest import registry
d, f = registry.scene_dir(sys.argv[1]); print(d, f)" "$name") || exit 2
  SDIR=${D% *}; IMG=${D#* }
  O=runs/dev/$name/ref_capped_s0; R=runs/refgeom_capped
  train_capped "$SDIR" "$IMG" "$O" runs/dev/$name/lists/all.txt runs/dev/$name/lists/none.txt || exit $?
  if ! tail -1 "$CHECK" 2>/dev/null | grep -q "CAPPED REF CHECK PASS"; then
    echo "REFUSED: capped reference not trusted"; exit 3
  fi
  [ -f "$O/ckpt.pt" ] || { echo "no capped model at $O"; exit 3; }
  $PY -m afterframe.recon.render_depth --run "$O" --out "$R/$name/depth_oracle" || exit $?
  $PY -m afterframe.eval.refgeom_scene --name "$name" --depth oracle --root "$R" || exit $?
  for d in "$R/$name"/*/; do [ -f "$d/summary.json" ] && cp "$O/capped_reference.json" "$d/capped_reference.json"; done
  cp "$O/capped_reference.json" "$R/$name/capped_reference.json"
  echo "REFGEOM CAPPED DONE $name"; exit 0 ;;
*) echo "usage: $0 garden-check | scene NAME"; exit 2 ;;
esac
