#!/usr/bin/env bash
# One GPU queue job: train the baseline A1 on its OWN cameras for one DEV scene and arm, then score it through
# afterframe.eval.run_dev. Usage: a1_dev_chain.sh NAME ARM SEED     (ARM = on_path | off_path)
# Refuses with exit 3 and ONE line naming the missing thing, before any GPU work, in this order:
#   scene not DEV . run_dev.py absent . own cameras absent . training list file absent . masks / test.txt absent .
#   all-images model absent.   Last line on success: A1DEV DONE NAME ARM SEED
# The repository is the one this script lives in (a frozen clone runs its own code). Every folder is asked of the folder rule
# (`sfm_dev --print-*`); a TEST id (dataset/scene) is let in by the rule only through the sealed door, a bare name never inside a
# sealed run. Test hook: A1DEV_REPO overrides the repo root (the tests run it in a temporary tree), A1DEV_DRY=1 stops before the GPU.
set -u
REPO=${A1DEV_REPO:-$(cd "$(dirname "$0")/.." && pwd)}
cd "$REPO" || exit 3
NAME=${1:?name}; ARM=${2:?arm}; SEED=${3:?seed}
PY=${A1DEV_PY:-.venv/bin/python}
STEPS=30000
refuse() { echo "REFUSED $NAME $ARM $SEED: $1"; exit 3; }
dev() { PYTHONPATH=${A1DEV_PYPATH:-$REPO} $PY -m afterframe.poses.sfm_dev --name "$NAME" --arm "$ARM" --seed "$SEED" "$@"; }

case "$ARM" in on_path|off_path) ;; *) refuse "arm must be on_path or off_path";; esac
case "$SEED" in ''|*[!0-9]*) refuse "seed must be a non-negative integer";; esac
# 1 scene must be DEV (refused by the registry before any scene file is opened)
PD=$(dev --print-dir 2>&1) || refuse "scene is not a usable DEV scene: $(echo "$PD" | tail -1)"
DEVD=$(dev --print-dev-dir)
# 2 the scorer
[ -f afterframe/eval/run_dev.py ] || refuse "afterframe/eval/run_dev.py is absent"
# 3 own cameras
OWN=$(dev --print-dir) ; [ -f "$OWN/sfm.json" ] || refuse "own cameras absent: $OWN/sfm.json"
# 4 the arm's training list file (refgeom_scene.write_lists names; Mip-NeRF 360 scenes use every8_/sector_)
L=$DEVD/lists
if [ "$ARM" = on_path ]; then ALT=every8; else ALT=sector; fi
LIST=
for f in "$L/${ARM}_train.txt" "$L/${ALT}_train.txt"; do [ -f "$f" ] && { LIST=$f; break; }; done
[ -n "$LIST" ] || refuse "training list absent: $L/${ARM}_train.txt"
# 5 the arm's masks and test list
MASKS=$(dev --print-mask-dir) || refuse "cannot name the mask folder"
[ -d "$MASKS" ] || refuse "mask folder absent: $MASKS"
[ -f "$MASKS/test.txt" ] || refuse "mask folder has no test.txt: $MASKS/test.txt"
# 6 the all-images (oracle) model
ORACLE=$DEVD/ref_oracle_s0
[ -f "$ORACLE/ckpt.pt" ] || refuse "all-images model absent: $ORACLE/ckpt.pt"
# the list on disk must be exactly the rule's list (a wrong list is the quiet failure)
D=$(dev --check-list "$LIST") || refuse "training list $LIST differs from scene_splits ($D)"

OUT=$(dev --print-a1-dir); MODEL=$(dev --print-model-dir)
[ "${A1DEV_DRY:-0}" = 1 ] && { echo "DRY $NAME $ARM $SEED own=$OWN list=$LIST masks=$MASKS out=$OUT model=$MODEL"; exit 0; }
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH
mkdir -p "$OUT" "$(dirname "$MODEL")/lists"
LD=$(dirname "$MODEL")/lists
REG=$LD/train_registered.txt
dev --write-registered-list "$REG" || { echo "FAILED $NAME $ARM $SEED: cannot read own cameras"; exit 4; }
: > "$LD/none.txt"
NREG=$(grep -c . "$REG")
[ "$NREG" -ge 3 ] || { echo "FAILED $NAME $ARM $SEED: only $NREG photos registered (< 3): A1 fails this scene; the scorer needs a model"; exit 4; }
# train (skipped when a finished model with the same steps, seed and list is there)
DONE=$($PY - "$MODEL" "$REG" $STEPS $SEED <<'P'
import json, sys
from pathlib import Path
m, lst, steps, seed = Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
try:
    c = json.loads((m / "config.json").read_text()); k = json.loads((m / "metrics.json").read_text())
    ok = (m / "ckpt.pt").exists() and c["steps"] == steps and c["seed"] == seed and k["steps"] == steps \
        and sorted(c["train_names"]) == sorted(x for x in lst.read_text().split("\n") if x)
except Exception:
    ok = False
print("yes" if ok else "no")
P
)
if [ "$DONE" = yes ]; then echo "model already finished: $MODEL"; else
  $PY -m afterframe.recon.train_gsplat --scene "$OWN" --images images --steps $STEPS --seed "$SEED" --out "$MODEL" \
      --train-list "$REG" --test-list "$LD/none.txt" || { echo "FAILED $NAME $ARM $SEED: training"; exit 5; }
fi
# score
STOCK=
LET=I; [ "$ARM" = off_path ] && LET=O
if [ -f runs/dev/manifest.tsv ]; then
  R=$(awk -F'\t' -v n="$NAME" -v l="$LET" '$1==n && $2==l {print $3}' runs/dev/manifest.tsv | head -1)
  [ -n "$R" ] && [ -f "$R/ckpt.pt" ] && STOCK="--stock-run $R"
fi
$PY -m afterframe.eval.run_dev --name "$NAME" --arm "$ARM" --seed "$SEED" --a1-run "$MODEL" \
    --oracle-run "$ORACLE" --out "$OUT" $STOCK || { echo "FAILED $NAME $ARM $SEED: scoring"; exit 6; }
echo "A1DEV DONE $NAME $ARM $SEED"
