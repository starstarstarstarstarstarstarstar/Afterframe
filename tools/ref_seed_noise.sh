#!/usr/bin/env bash
# Reference repeatability on garden (DEV), step 58. A MEASUREMENT: no pass / fail word anywhere. PREREG section 3 and its 0.10 dB line are not touched.
#   tools/ref_seed_noise.sh garden SEED          the whole chain (run it as a queue job; ~13 GiB card, about an hour)
#   tools/ref_seed_noise.sh submit garden SEED   submits that chain as ONE low-priority normal-lane queue job (never --small)
#   REFNOISE_DRYRUN=1 ...                        prints every command, runs nothing, needs no card
# 1 train garden's all-images model again, UNCAPPED (stock trainer, same lists / images / 30,000 steps), seed SEED -> runs/dev/garden/ref_all_s$SEED
# 2 masks from it -> runs/refgeom_seed/garden_s$SEED/{sector,every8} (never runs/refgeom/); the scorers read them through
#   runs/refgeom_seed/root_s$SEED/garden -> ../garden_s$SEED (the scorers expect <root>/<scene>/<split>)
# 3 score the SAME renders on seed-0 masks (runs/refgeom/garden) and on the new masks: primary / guard moved by, photo count, share of same class
# 4 score A1 on its own cameras and stock on reference cameras under the new masks (step 14 / step 09 commands, only --refgeom-root and --out change);
#   the seed-0 side is read from the scores those two already have -> how far a COMPARISON (A1 minus stock, refined, >= 15 deg) moves
# Result: runs/ref_noise/garden/result.{txt,json} (seed 1: that name; other seeds: result_s$SEED.*). Last line of a finished chain: REFNOISE DONE garden SEED
# Exit: 2 not garden / bad arguments.
set -uo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python
export CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH OMP_NUM_THREADS=8 MKL_NUM_THREADS=8
export HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1
unset HF_TOKEN
DRY=${REFNOISE_DRYRUN:-0}
run() { if [ "$DRY" = 1 ]; then echo "DRYRUN: $*"; else nice -n 10 "$@"; fi; }
say() { if [ "$DRY" = 1 ]; then echo "DRYRUN: $*"; else eval "$*"; fi; }

# ---- the two CPU parts (python bodies kept here: this step owns no module). `check` = steps 3, `result` = step 5.
CHECK_PY=$(cat <<'PYEOF'
import json, sys
from pathlib import Path
from afterframe.eval import capped_ref_check as K       # the step-50 scorer, imported unchanged; its verdict() is NOT called
from afterframe.ingest.colmap_scene import read_list
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
sec = read_list(Path(a["--uncapped"]) / "sector" / "test.txt"); ev = read_list(Path(a["--uncapped"]) / "every8" / "test.txt")
for k in ("sector", "every8"):
    for fn in ("train.txt", "test.txt"):
        assert read_list(Path(a["--uncapped"]) / k / fn) == read_list(Path(a["--other"]) / k / fn), f"{k}/{fn} differ between the two mask sets"
load = lambda n: K._load_photo(a["--scene-dir"], a["--images"], n)
res = K.run_check(a["--uncapped"], a["--other"], load, load, a["--renders"], a["--guard-renders"], sec, ev)
for k in ("ok", "passed", "tripped", "lines"):
    res.pop(k, None)
res["note"] = "measurement between two UNCAPPED models; no line, no verdict"
Path(a["--out"]).parent.mkdir(parents=True, exist_ok=True)
Path(a["--out"]).write_text(json.dumps(res, indent=1))
print(json.dumps({k: res[k]["diff"] for k in ("primary", "guard", "photo_count_ge15")}))
PYEOF
)
RESULT_PY=$(cat <<'PYEOF'
import json, sys
from pathlib import Path
from afterframe.eval import curves as C
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
chk = json.loads(Path(a["--check"]).read_text())
P = C.PRIMARY
def mean(path, method, var):      # the same aggregation as the DEV table / RESULTS_DEV (curves.scene_values, per-photo PSNR capped inside)
    d = json.loads(Path(path).read_text())
    s = C.scene_values(d["images"], method, var)[P]
    return s["psnr"], s["n_images"]
cmp = {}
for var in ("refined", "raw"):
    row = {}
    for tag, pa, ps in (("seed0 masks", a["--a1-old"], a["--stock-old"]), ("seed%s masks" % a["--seed"], a["--a1-new"], a["--stock-new"])):
        (x, nx), (y, ny) = mean(pa, "a1", var), mean(ps, "stock", var)
        row[tag] = {"a1": x, "stock": y, "diff": x - y, "n_a1": nx, "n_stock": ny}
    k = list(row)
    row["comparison_moved_by_db"] = row[k[1]]["diff"] - row[k[0]]["diff"]
    cmp[var] = row
res = {"seed": int(a["--seed"]), "reference_check": chk, "comparison_a1_minus_stock_ge15deg": cmp,
       "note": "measurement, no line, no verdict; the seed-0 side of the comparison is the stored scores of step 14 / step 09 (a same-path re-score of A1 refined moves 0.004-0.012 dB, docs/RUN_DEV.md)"}
p, g, c, s = chk["primary"], chk["guard"], chk["photo_count_ge15"], chk["same_class_share"]
f = lambda x: "none" if x is None else f"{x:.3f}"
L = [f"reference repeatability, garden, uncapped all-images model seed 0 vs seed {a['--seed']} (same renders on both mask sets)",
     f"primary (>=15 deg, sector, raw stock-refposes renders): seed0 masks {f(p['uncapped'])}  other {f(p['capped'])}  moved by {f(p['diff'])} dB",
     f"on-path guard (every8 band 0-5): {f(g['uncapped'])} -> {f(g['capped'])}  moved by {f(g['diff'])} dB",
     f"test photos counting in the >=15 deg mask: {c['uncapped']} -> {c['capped']}  change {c['diff']:+d}",
     f"share of pixels given the same class: sector {s['sector']:.4f}  every8 {s['every8']:.4f}"]
for var, row in cmp.items():
    k = [x for x in row if x.endswith("masks")]
    L.append(f"A1 minus stock-refposes ({var}, >=15 deg): " + "  ".join(f"{t} {row[t]['diff']:+.3f} dB (n {row[t]['n_a1']}/{row[t]['n_stock']})" for t in k)
             + f"  -> comparison moved by {row['comparison_moved_by_db']:+.3f} dB")
L.append("MEASUREMENT ONLY: no pass/fail, no line.")
Path(a["--out"] + ".json").write_text(json.dumps(res, indent=1))
Path(a["--out"] + ".txt").write_text("\n".join(L) + "\n")
print("\n".join(L))
PYEOF
)

if [ "${1:-}" = check ]; then shift; exec $PY -c "$CHECK_PY" "$@"; fi
if [ "${1:-}" = result ]; then shift; exec $PY -c "$RESULT_PY" "$@"; fi
if [ "${1:-}" = submit ]; then
  shift; SC=${1:-}; SEED=${2:-}
  [ "$SC" = garden ] && [[ "$SEED" =~ ^[1-9][0-9]*$ ]] || { echo "usage: $0 submit garden SEED(>=1)" >&2; exit 2; }
  CMD=($PY tools/gpuq.py submit --name "ref_seed_noise_garden_s$SEED" --priority low --timeout 7200 --cwd "$PWD" -- bash tools/ref_seed_noise.sh garden "$SEED")
  if [ "$DRY" = 1 ]; then echo "DRYRUN: ${CMD[*]}"; exit 0; fi
  "${CMD[@]}"; exit $?
fi
SC=${1:-}; SEED=${2:-}
[ "$SC" = garden ] && [[ "$SEED" =~ ^[1-9][0-9]*$ ]] || { echo "usage: $0 garden SEED(>=1)   |   $0 submit garden SEED" >&2; exit 2; }

MODEL=runs/dev/garden/ref_all_s$SEED
R=runs/refgeom_seed/garden_s$SEED          # the new masks (real folder)
ROOT=runs/refgeom_seed/root_s$SEED         # <root>/garden -> ../garden_s$SEED
U=runs/refgeom/garden                       # the seed-0 uncapped masks (read only)
OUT=runs/ref_noise/garden; SUF=""; [ "$SEED" != 1 ] && SUF=_s$SEED
[ "$DRY" = 1 ] || { mkdir -p "$R" "$OUT" "$ROOT"; ln -sfn "../garden_s$SEED" "$ROOT/garden"; }
[ "$DRY" = 1 ] && echo "DRYRUN: mkdir -p $R $ROOT ; ln -sfn ../garden_s$SEED $ROOT/garden"

# 1 train (skipped when a finished model is already there)
if [ "$DRY" != 1 ] && [ -f "$MODEL/ckpt.pt" ]; then echo "model exists: $MODEL (training skipped)"; else
  [ "$DRY" = 1 ] || mkdir -p "$MODEL"
  run $PY -m afterframe.recon.train_gsplat --scene data/mipnerf360/garden --images images_4 --steps 30000 --seed "$SEED" --out "$MODEL" \
      --train-list runs/dev/garden/lists/all.txt --test-list runs/dev/garden/lists/none.txt || { echo "FAILED REFNOISE garden $SEED: training"; exit 5; }
fi
# 2 masks (the refgeom layout; lists copied from the seed-0 masks so the photos are the same)
for sp in every8 sector; do
  say "mkdir -p $R/$sp; cp $U/$sp/train.txt $R/$sp/train.txt; cp $U/$sp/test.txt $R/$sp/test.txt"
done
run $PY -m afterframe.recon.render_depth --run "$MODEL" --out "$R/depth_oracle" || { echo "FAILED REFNOISE garden $SEED: depth"; exit 6; }
run $PY -m afterframe.eval.refgeom_run --scene garden --split every8 --root "$ROOT" --images images_4 || { echo "FAILED REFNOISE garden $SEED: masks every8"; exit 6; }
run $PY -m afterframe.eval.refgeom_run --scene garden --split sector --root "$ROOT" --images images_4 || { echo "FAILED REFNOISE garden $SEED: masks sector"; exit 6; }
# 3 the stock-on-reference-cameras renders scored on both mask sets (CPU) -> $OUT/ref_check.json (own formatting: NO pass/fail word)
run bash tools/ref_seed_noise.sh check --uncapped "$U" --other "$R" --renders runs/dev/garden/ref_O_s0 --guard-renders runs/calib_garden_30k \
    --scene-dir data/mipnerf360/garden --images images_4 --out "$OUT/ref_check$SUF.json" || { echo "FAILED REFNOISE garden $SEED: check"; exit 7; }
# 4 methods under the new masks (the card)
run $PY -m afterframe.eval.run_scene --cameras own --scene garden --images images_4 --split sector --steps 30000 --seed 0 \
    --a1-run runs/a1/garden/sector/seed0/model --stock-run runs/dev/garden/ref_O_s0 --refgeom-root "$ROOT" --out "$OUT/a1_s$SEED" || { echo "FAILED REFNOISE garden $SEED: scoring a1"; exit 8; }
run $PY -m afterframe.eval.run_scene --scene garden --images images_4 --split sector --steps 30000 --seed 0 \
    --stock-run runs/dev/garden/ref_O_s0 --oracle-run "$MODEL" --refgeom-root "$ROOT" --out "$OUT/stock_s$SEED" || { echo "FAILED REFNOISE garden $SEED: scoring stock"; exit 8; }
# 5 one result
run bash tools/ref_seed_noise.sh result --check "$OUT/ref_check$SUF.json" --a1-new "$OUT/a1_s$SEED/scores.json" --stock-new "$OUT/stock_s$SEED/scores.json" \
    --a1-old runs/a1/garden/sector/seed0/scores.json --stock-old runs/offpath/garden/sector/seed0/scores.json --seed "$SEED" --out "$OUT/result$SUF" || { echo "FAILED REFNOISE garden $SEED: result"; exit 9; }
[ "$DRY" = 1 ] && echo "DRYRUN: end of chain" || echo "REFNOISE DONE garden $SEED"
