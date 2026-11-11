#!/usr/bin/env bash
# One scene outside Mip-NeRF 360: oracle depth for every image from the all-images model, then the masks.
# Usage: refgeom_scene_chain.sh NAME [ROOT]   (ROOT defaults to runs/refgeom; courtyard's oracle is the SECOND source: runs/refgeom_alt)
set -e
cd /home/star/Projects/Afterframe
case "$1" in */*) echo "REFUSED $1: a TEST id is not run by this DEV chain; the sealed recipe does it (step 52, not wired)"; exit 3;; esac
S=$1; R=${2:-runs/refgeom}; O=runs/dev/$S/ref_oracle_s0
[ -f "$O/ckpt.pt" ] || { echo "no all-images model at $O"; exit 3; }
.venv/bin/python -m afterframe.recon.render_depth --run $O --out $R/$S/depth_oracle
.venv/bin/python -m afterframe.eval.refgeom_scene --name $S --depth oracle --root $R
echo "REFGEOM DONE $S"
