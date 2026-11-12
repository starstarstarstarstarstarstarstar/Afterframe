#!/usr/bin/env bash
# Score a FAILED baseline A1 as the mean-colour floor (step 40; docs/A1_FLOOR.md). CPU only, no GPU queue needed.
#   a1_floor.sh NAME ARM SEED     read the row's out dir from runs/a1/manifest.tsv, run afterframe.eval.floor_dev,
#                                 last line on success: A1FLOOR DONE NAME ARM SEED   (exit 3 = the tool refused, one line)
#   a1_floor.sh --list            PRINT (never run) the command for every manifest row whose queue log carries the
#                                 chain's exit-4 line `FAILED NAME ARM SEED: only N photos registered ...`
# The tool decides from recorded evidence only (own-camera record, or two different queue logs with the training failure);
# every log in runs/queue/logs with that training line, and every runs/sfm/fleet*/<scene>_*_s<seed>*.log, is passed to it. Test hooks: A1FLOOR_REPO, A1FLOOR_PY, A1FLOOR_PYPATH.
set -u
# DEV-only tool (step 52d): a TEST id (dataset/scene) is refused, and so is every name while a sealed run is named. Nothing is written.
case "${1:-}" in */*) echo "REFUSED: a TEST id (dataset/scene) is not run by this DEV tool" >&2; exit 2;; esac
[ -z "${AFTERFRAME_SEALED_RUN:-}" ] || { echo "REFUSED: a sealed run is named (AFTERFRAME_SEALED_RUN): this DEV tool refuses every name" >&2; exit 2; }
REPO=${A1FLOOR_REPO:-/home/star/Projects/Afterframe}
cd "$REPO" || exit 3
PY=${A1FLOOR_PY:-.venv/bin/python}
MAN=runs/a1/manifest.tsv
LOGS=runs/queue/logs
FLEET=runs/sfm         # camera-estimation logs: $FLEET/fleet*/<scene>_<arm>_s<seed>.log (E3; floor_dev checks the names itself)
if [ "${1:-}" = "--list" ]; then
  [ -f "$MAN" ] || { echo "no manifest: $MAN"; exit 3; }
  while IFS=$'\t' read -r n a s out job rest; do
    [ -f "$LOGS/$job.log" ] || continue
    grep -q "^FAILED $n $a $s: only" "$LOGS/$job.log" && echo "tools/a1_floor.sh $n $a $s"
  done < "$MAN"
  exit 0
fi
NAME=${1:?name}; ARM=${2:?arm}; SEED=${3:?seed}
OUT=$(awk -F'\t' -v n="$NAME" -v a="$ARM" -v s="$SEED" '$1==n && $2==a && $3==s {print $4}' "$MAN" 2>/dev/null | head -1)
[ -n "$OUT" ] || { echo "REFUSED $NAME $ARM $SEED: no row in $MAN"; exit 3; }
JL=()
for f in $(grep -lxF "FAILED $NAME $ARM $SEED: training" "$LOGS"/*.log 2>/dev/null); do JL+=(--job-log "$f"); done
CL=()
for f in "$FLEET"/fleet*/"${NAME}"_*_s"${SEED}"*.log; do [ -f "$f" ] && CL+=(--camera-log "$f"); done
PYTHONPATH=${A1FLOOR_PYPATH:-$REPO} taskset -c 0-3 nice -n 10 $PY -m afterframe.eval.floor_dev --name "$NAME" --arm "$ARM" \
    --seed "$SEED" --out "$OUT" "${JL[@]}" "${CL[@]}" || exit $?
echo "A1FLOOR DONE $NAME $ARM $SEED"
