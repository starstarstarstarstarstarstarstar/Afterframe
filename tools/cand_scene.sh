#!/usr/bin/env bash
# The three candidate ENTRANTS (PREREG section 13) on any DEV scene, by ONE command.
#   tools/cand_scene.sh CAND SCENE ARM     CAND = a2 | a3 | a5     ARM = on_path | off_path     (seed 0, 30,000 steps)
#   tools/cand_scene.sh pick               the second scene, by the written rule (prints the walk)
#   tools/cand_scene.sh submit SCENE       one GPU job per (entrant, arm), --priority low, rows appended to runs/aN/SCENE/jobs.tsv
# Entrants (no other variant can be asked for):  a2 = train `full`, then `full_prune3` from it . a3 = its one chain (cameras from
# Depth Anything 3, its own gate B1) . a5 = `a5_capped`.  The recipe is the garden chain's, token for token (tools/a2_chain.sh,
# a3_chain.sh, a5_chain.sh are READ, never edited): nothing is chosen per scene. Only paths are derived, the way
# tools/a1_dev_chain.sh and afterframe.poses.sfm_dev derive them. Proof: docs/CAND_SCENES.md (dry-run diff against each garden chain).
# Scoring = the path A1 used on that scene: afterframe.eval.run_scene when runs/a1/SCENE/jobs.tsv exists (garden), else run_dev.
# Exit: 2 = refused (non-DEV scene, unknown entrant / arm / variant word) . 3 = pending ("waiting for A1", "no second scene yet",
#   an input that has not been made) . 4/5/6 = a stage failed (the chains' own `FAILED ...` lines) . 0 = done.
# Last line on success:  CAND DONE a2|a3|a5 SCENE ARM
# Env (tests): CAND_REPO (repo root) . CAND_PY . CAND_DRY=1 (print the commands, run nothing; a missing input is "awaited: <job>")
#   CAND_A1_ROOT (default runs/a1) . CAND_OUT (default runs: A2/A3/A5 outputs go to $CAND_OUT/aN/SCENE/...)
#   CAND_READY_TABLE (a made-up ready table for `pick`) . CAND_ORDER (a made-up scene order for `pick`)
set -uo pipefail
# DEV-only tool (step 52d): a TEST id (dataset/scene) is refused, and so is every name while a sealed run is named. Nothing is written.
case "${2:-}" in */*) echo "REFUSED: a TEST id (dataset/scene) is not run by this DEV tool" >&2; exit 2;; esac
[ -z "${AFTERFRAME_SEALED_RUN:-}" ] || { echo "REFUSED: a sealed run is named (AFTERFRAME_SEALED_RUN): this DEV tool refuses every name" >&2; exit 2; }
REPO=${CAND_REPO:-/home/star/Projects/Afterframe}
cd "$REPO" || exit 3
PY=${CAND_PY:-.venv/bin/python}
export PYTHONPATH=$REPO${PYTHONPATH:+:$PYTHONPATH}
STEPS=30000
A1ROOT=${CAND_A1_ROOT:-runs/a1}
OUTROOT=${CAND_OUT:-runs}
DRY=${CAND_DRY:-0}
refuse() { echo "REFUSED: $*"; exit 2; }
pending() { echo "$*"; exit 3; }

# ------------------------------------------------------------------------------------------------ pick
if [ "${1:-}" = pick ]; then
  [ $# -eq 1 ] || refuse "pick takes no argument"
  READY=${CAND_READY_TABLE:-}
  if [ -z "$READY" ]; then
    READY=$(mktemp); trap 'rm -f "$READY"' EXIT
    CUDA_VISIBLE_DEVICES= taskset -c 0-3 nice -n 10 $PY -m afterframe.eval.run_dev --ready >"$READY" 2>/dev/null || pending "no second scene yet: run_dev --ready failed"
  fi
  $PY - "$READY" <<'P'
import os, re, sys
rows = {}
for ln in open(sys.argv[1]).read().splitlines():
    p = ln.split("\t")
    if len(p) >= 10 and p[0] != "name":
        rows[(p[0], p[2])] = p
if os.environ.get("CAND_ORDER"):
    order = os.environ["CAND_ORDER"].split()
else:        # PREREG section 11 order, from the function itself (it keeps the first four; the cut is lifted here, nothing re-typed)
    from afterframe.poses import sfm_dev
    sfm_dev.SEED_SCENES = 10 ** 6
    order = sfm_dev.seed_scenes()
picked = None
for name in order:
    if name == "garden":
        print(f"  {name}: skipped (the scene every entrant was wired on)")
        continue
    why = []
    for arm in ("on_path", "off_path"):
        r = rows.get((name, arm))
        if r is None:
            why.append(f"{arm}: no row in the ready table")
            continue
        m = re.fullmatch(r"(\d+)/(\d+)", r[7].strip())
        if not (m and m.group(1) == m.group(2) and int(m.group(1)) > 0):
            why.append(f"{arm}: masks not complete ({r[7].strip()})")
        have = {x for x in r[9].replace(" ", "").split(",") if x}
        need = {"every8", "sector"} if r[1] == "one-pass" else {"pass_a"}
        if not need <= have:
            why.append(f"{arm}: own cameras missing {sorted(need - have)}")
    if why:
        print(f"  {name}: skipped - " + "; ".join(why))
    else:
        print(f"  {name}: TAKEN (masks complete for both arms, own cameras for both splits)")
        picked = name
        break
if picked is None:
    print("no second scene yet")
    sys.exit(3)
print(f"PICKED {picked}")
P
  exit $?
fi

# ------------------------------------------------------------------------------------------------ submit
if [ "${1:-}" = submit ]; then
  SCENE=${2:?scene}
  $PY -m afterframe.poses.sfm_dev --name "$SCENE" --arm on_path --print-dir >/dev/null || exit 2
  LEAF_ON=$($PY -m afterframe.poses.sfm_dev --name "$SCENE" --arm on_path --print-a1-dir | awk -F/ '{print $(NF-1)}')
  LEAF_OFF=$($PY -m afterframe.poses.sfm_dev --name "$SCENE" --arm off_path --print-a1-dir | awk -F/ '{print $(NF-1)}')
  for C in a2 a3 a5; do
    D=runs/$C/$SCENE; mkdir -p "$D"
    if [ "$C" = a3 ] && [ ! -s "$D/jobs.tsv" ]; then printf 'kind\tsplit\tpath\tid\n' >"$D/jobs.tsv"; fi
    for ARM in on_path off_path; do
      LEAF=$LEAF_ON; [ "$ARM" = off_path ] && LEAF=$LEAF_OFF
      case $C in a2) TO=10800; VAR=full_prune3;; a3) TO=7200; VAR=chain;; a5) TO=7200; VAR=a5_capped;; esac
      if [ "$C" = a3 ]; then OUT=runs/a3/$SCENE/$LEAF/seed0; else OUT=runs/$C/$SCENE/$VAR/$LEAF/seed0; fi
      SUB=$($PY tools/gpuq.py submit --name "${C}_${SCENE}_${ARM}" --priority low --timeout $TO --cwd "$REPO" -- \
            bash tools/cand_scene.sh "$C" "$SCENE" "$ARM") || { echo "submit failed: $SUB"; exit 1; }
      ID=$(echo "$SUB" | grep -o '[0-9]\{8\}-[0-9]\{6\}-[0-9a-f]\{6\}' | tail -1)
      echo "submitted $C $SCENE $ARM -> $ID"
      if [ "$C" = a3 ]; then
        printf 'chain\t%s\t%s (CAND DONE a3 %s %s)\t%s\n' "$LEAF" "$OUT" "$SCENE" "$ARM" "$ID" >>"$D/jobs.tsv"
      else
        printf '%s\t%s\t%s\t%s\n' "$VAR" "$LEAF" "$OUT" "$ID" >>"$D/jobs.tsv"
      fi
    done
  done
  exit 0
fi

# ------------------------------------------------------------------------------------------------ one entrant, one scene, one arm
[ $# -eq 3 ] || refuse "exactly three words: CAND SCENE ARM (no variant word can be passed)"
CAND=$1; SCENE=$2; ARM=$3
case "$CAND" in a2|a3|a5) ;; *) refuse "entrant must be a2, a3 or a5 (got '$CAND'): no other variant can be asked for";; esac
case "$ARM" in on_path|off_path) ;; *) refuse "arm must be on_path or off_path (got '$ARM')";; esac
case "$SCENE" in *[!A-Za-z0-9_-]*|'') refuse "bad scene name";; esac

# 1 the scene must be a usable DEV scene: the registry decides, before any scene file is opened
R=$($PY - "$SCENE" <<'P'
import sys
from afterframe.ingest import registry
try:
    r = registry.row(sys.argv[1])
except (ValueError, KeyError) as e:
    print(f"registry: {e}"); sys.exit(2)
print(f"registry: {r}")
sys.exit(0 if r["set"] == "DEV" and r["usable"] else 2)
P
) || { echo "REFUSED $SCENE: not a usable DEV scene"; echo "$R"; exit 2; }

# 2 every scene-dependent path, derived (never typed per scene)
eval "$($PY - "$SCENE" "$ARM" "$A1ROOT" <<'P'
import shlex, sys
from pathlib import Path
from afterframe.poses import sfm_dev
from afterframe.ingest import registry
name, arm, a1root = sys.argv[1:4]
own = sfm_dev.own_dir(name, arm, 0)
a1d = sfm_dev.a1_dir(name, arm, 0, a1root)
a1m = sfm_dev.a1_model_dir(name, arm, 0, a1root)
d, folder = registry.scene_dir(name)
try:
    imgdir = str(Path(d).relative_to(Path.cwd()) / folder)
except ValueError:
    imgdir = str(Path(d) / folder)
alt = "every8" if arm == "on_path" else "sector"
L = Path("runs/dev") / name / "lists"
lst = next((str(L / f"{x}_train.txt") for x in (arm, alt) if (L / f"{x}_train.txt").exists()), str(L / f"{arm}_train.txt"))
let = "I" if arm == "on_path" else "O"
stock = ""
m = Path("runs/dev/manifest.tsv")
if m.exists():
    for ln in m.read_text().splitlines():
        p = ln.split("\t")
        if len(p) >= 3 and p[0] == name and p[1] == let:
            stock = p[2]
            break
v = {"LEAF": a1d.parent.name, "OWN": str(own), "LIST": lst, "NONE": str(L / "none.txt"), "FOLDER": folder, "IMGDIR": imgdir,
     "A1MODEL": str(a1m), "STOCK": stock, "ORACLE": f"runs/dev/{name}/ref_oracle_s0",
     "MASKS": str(Path("runs/refgeom") / name / ("every8" if arm == "on_path" else "sector"))}
for k, x in v.items():
    print(f"{k}={shlex.quote(x)}")
P
)" || refuse "cannot derive the paths for $SCENE $ARM"
LEGACY=0; [ -f "runs/a1/$SCENE/jobs.tsv" ] && LEGACY=1

# 3 A1's finished run on the same scene and arm: the cap and the comparison both need it
jobof() { awk -F'\t' -v n="$1" -v a="$2" '$1==n && $2==a {print $5; exit}' runs/a1/manifest.tsv 2>/dev/null; }
A1JOB=$(jobof "$SCENE" "$ARM"); A1JOB=${A1JOB:-no job recorded in runs/a1/manifest.tsv}
if [ ! -f "$A1MODEL/metrics.json" ] && [ "$DRY" != 1 ]; then
  pending "waiting for A1: $A1MODEL/metrics.json is missing (A1 $SCENE $ARM, job $A1JOB)"
fi
OUTBASE=$OUTROOT/$CAND/$SCENE
# the training list: the arm's list file, unless the own cameras registered fewer photos than it names (as a1_dev_chain trains on the
# registered ones only); then the registered list, written next to the candidate's output
if [ -f "$OWN/sfm.json" ] && [ -f "$LIST" ]; then
  RL=$(mktemp)
  if $PY -m afterframe.poses.sfm_dev --name "$SCENE" --arm "$ARM" --write-registered-list "$RL" >/dev/null 2>&1 \
     && [ "$(sort "$RL")" != "$(grep . "$LIST" | sort)" ]; then
    LIST=$OUTBASE/lists_$ARM/train_registered.txt
    if [ "$DRY" = 1 ]; then echo "INPUT note: own cameras registered fewer photos than the arm's list; the run writes $LIST"
    else mkdir -p "$OUTBASE/lists_$ARM" && cp "$RL" "$LIST"; fi
  fi
  rm -f "$RL"
fi

# 4 inputs: each exists, or is awaited (dry) / makes the job pending (real)
need() {   # $1 = path, $2 = what awaits it
  if [ -e "$1" ]; then [ "$DRY" = 1 ] && echo "INPUT ok: $1"; return 0; fi
  if [ "$DRY" = 1 ]; then echo "INPUT awaited: $1 <- $2"; return 0; fi
  pending "waiting for $2: $1 is missing"
}
if [ "$DRY" = 1 ]; then
  if [ -f "$A1MODEL/metrics.json" ]; then echo "INPUT ok: $A1MODEL/metrics.json"
  else echo "INPUT awaited: $A1MODEL/metrics.json <- A1 job $A1JOB"; fi
fi
need "$OWN/sfm.json" "own cameras (runs/sfm, unit afterframe-sfm-fleet*)"
need "$LIST" "the training-list files (tools/write_split_lists.py)"
need "$NONE" "the empty list"
if [ -n "$STOCK" ]; then need "$STOCK/ckpt.pt" "the stock reference training (runs/dev/manifest.tsv)"
elif [ "$LEGACY" = 1 ]; then need "runs/dev/manifest.tsv:no-row-for-$SCENE-$ARM" "a stock reference training"
elif [ "$DRY" = 1 ]; then echo "INPUT note: no stock reference run in runs/dev/manifest.tsv for $SCENE $ARM (optional for run_dev, as in a1_dev_chain: --stock-run is left out)"; fi
if [ "$LEGACY" = 0 ]; then
  need "$ORACLE/ckpt.pt" "the all-images training (dev_${SCENE}_oracle)"
  need "$MASKS/test.txt" "the mask job (refgeom_$SCENE)"
fi
[ "$CAND" = a3 ] && need runs/a3/garden/b1_full.json "A3's full-set gate (fixed once, on garden)"

# 5 the commands
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
run() { if [ "$DRY" = 1 ]; then echo "DRY: $*"; else nice -n 10 "$@"; fi; }
mk() { [ "$DRY" = 1 ] || mkdir -p "$@"; }
cap() {
  if [ -f "$A1MODEL/metrics.json" ]; then $PY -c "import json,sys; print(json.load(open(sys.argv[1]))['num_gaussians'])" "$A1MODEL/metrics.json"
  else echo "AWAITED-A1-SPLAT-COUNT"; fi
}
# scoring: the path A1 used on this scene. For run_dev the candidate's own loader patch (methods.a2 / a5 `score`) is kept and only
# run_scene.main is swapped for run_dev.main, so the candidate's renderer is used by the same scorer A1 went through.
score() {  # $1 = run folder, $2 = output folder, $3 = methods module (a2 | a5 | -)
  local MODEL=$1 OUT=$2 MOD=$3
  if [ "$LEGACY" = 1 ]; then
    if [ "$MOD" = - ]; then
      run $PY -m afterframe.eval.run_scene --cameras own --scene "$SCENE" --images "$FOLDER" --split "$LEAF" --steps $STEPS --seed 0 \
          --a1-run "$MODEL" --stock-run "$STOCK" --out "$OUT"
    else
      run $PY -m afterframe.methods.$MOD score --cameras own --scene "$SCENE" --images "$FOLDER" --split "$LEAF" --steps $STEPS --seed 0 \
          --a1-run "$MODEL" --stock-run "$STOCK" --out "$OUT"
    fi
  else
    local SR=(); [ -n "$STOCK" ] && SR=(--stock-run "$STOCK")
    local ARGS=(--name "$SCENE" --arm "$ARM" --seed 0 --a1-run "$MODEL" --oracle-run "$ORACLE" --out "$OUT" "${SR[@]}")
    mk "$OUT"
    if [ "$MOD" = - ]; then
      run $PY -m afterframe.eval.run_dev "${ARGS[@]}"
    else
      run $PY -c "import sys; from afterframe.eval import run_scene, run_dev; run_scene.main = run_dev.main; from afterframe.methods import $MOD; $MOD.score(sys.argv[1:])" "${ARGS[@]}"
    fi
  fi
}

case $CAND in
a2)
  OUTF=$OUTBASE/full/$LEAF/seed0; OUTP=$OUTBASE/full_prune3/$LEAF/seed0
  C=$(cap)
  mk "$OUTF"
  run $PY -m afterframe.recon.train_a2 --scene "$OWN" --images images --steps $STEPS --seed 0 --out "$OUTF/model" \
      --train-list "$LIST" --test-list "$NONE" --mcmc --cap "$C" --aa --exposure || { echo "FAILED A2 full $LEAF: training"; exit 5; }
  score "$OUTF/model" "$OUTF" a2 || { echo "FAILED A2 full $LEAF: scoring"; exit 6; }
  if [ "$DRY" != 1 ] && [ ! -f "$OUTF/model/ckpt.pt" ]; then echo "FAILED A2 full $LEAF: no finished full model"; exit 4; fi
  mk "$OUTP"
  run $PY -m afterframe.recon.train_a2 --from-run "$OUTF/model" --prune-support 3 --out "$OUTP/model" || { echo "FAILED A2 full_prune3 $LEAF: pruning"; exit 5; }
  score "$OUTP/model" "$OUTP" a2 || { echo "FAILED A2 full_prune3 $LEAF: scoring"; exit 6; }
  ;;
a3)
  OUT=$OUTBASE/$LEAF/seed0; WORK=$OUT/work; MODEL=$OUT/model
  GATE=runs/a3/garden/b1_full.json
  if [ -f "$GATE" ]; then
    G=$($PY -c "import json,sys; print(json.load(open(sys.argv[1])).get('gate'))" "$GATE")
    [ "$G" = PASS ] || pending "A3 chain: full-set B1 gate is '$G' (not PASS): A3's cameras are not trusted; nothing queued runs"
  fi
  [ -f runs/a3/garden/settings.env ] && . runs/a3/garden/settings.env
  CHUNK=${A3_CHUNK:-${CHUNK:-0}}; OVERLAP=${A3_OVERLAP:-${OVERLAP:-8}}
  mk "$OUT"
  run $PY -m afterframe.methods.a3 cameras --images "$IMGDIR" --list "$LIST" --out "$WORK" --chunk "$CHUNK" --overlap "$OVERLAP" \
      || { echo "FAILED A3 $LEAF: cameras"; exit 4; }
  run $PY -m afterframe.methods.a3 b1 --npz "$WORK/ff.npz" --a1-sfm "$OWN" --gate "$OUT/b1.json" || { echo "FAILED A3 $LEAF: b1"; exit 4; }
  if [ "$DRY" != 1 ]; then
    [ "$($PY -c "import json,sys; print(json.load(open(sys.argv[1]))['gate'])" "$OUT/b1.json")" = PASS ] \
      || { echo "A3 chain: B1 on $LEAF missed its bar: not training on these cameras"; exit 3; }
  fi
  run $PY -m afterframe.recon.train_gsplat --scene "$WORK/sfm" --images images --steps $STEPS --seed 0 --out "$MODEL" \
      --train-list "$LIST" --test-list "$NONE" || { echo "FAILED A3 $LEAF: training"; exit 5; }
  score "$MODEL" "$OUT" - || { echo "FAILED A3 $LEAF: scoring"; exit 6; }
  ;;
a5)
  OUT=$OUTBASE/a5_capped/$LEAF/seed0
  C=$(cap)
  mk "$OUT"
  run $PY -m afterframe.recon.train_a5 --scene "$OWN" --images images --steps $STEPS --seed 0 --out "$OUT/model" \
      --train-list "$LIST" --test-list "$NONE" --cap "$C" || { echo "FAILED A5 a5_capped $LEAF: training"; exit 5; }
  score "$OUT/model" "$OUT" a5 || { echo "FAILED A5 a5_capped $LEAF: scoring"; exit 6; }
  ;;
esac
echo "CAND DONE $CAND $SCENE $ARM"
