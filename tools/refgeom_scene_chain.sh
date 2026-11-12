#!/usr/bin/env bash
# One scene outside Mip-NeRF 360: oracle depth for every image from the all-images model, then the masks.
# Usage: refgeom_scene_chain.sh NAME [ROOT]   (ROOT defaults to runs/refgeom; courtyard's oracle is the SECOND source: runs/refgeom_alt)
# The repository is the one this script lives in; every folder comes from the folder rule (`sfm_dev --print-*`), which lets a TEST
# id (dataset/scene) in only through the sealed door and refuses a bare name inside a sealed run.
set -e
REPO=$(cd "$(dirname "$0")/.." && pwd)
cd "$REPO"
PY=${REFGEOM_PY:-.venv/bin/python}
S=$1; R=${2:-runs/refgeom}
dev() { PYTHONPATH=$REPO $PY -m afterframe.poses.sfm_dev --name "$S" --arm off_path --refgeom-root "$R" "$@"; }
OUT=$(dev --print-dev-dir 2>&1) || { echo "REFUSED $S: $(echo "$OUT" | tail -1)"; exit 3; }
O=$OUT/ref_oracle_s0
D=$(dev --print-refgeom-dir)
[ -f "$O/ckpt.pt" ] || { echo "no all-images model at $O"; exit 3; }
$PY -m afterframe.recon.render_depth --run $O --out $D/depth_oracle
$PY -m afterframe.eval.refgeom_scene --name $S --depth oracle --root $R
echo "REFGEOM DONE $S"
