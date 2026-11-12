"""The sealed run's TEST table (step 59): score files in a run folder -> one table, the per-band curve, the explorable range
and, per candidate, the verdict against A1. Written and tested on made-up score files BEFORE any TEST number exists.

    python -m afterframe.sealed.table --run RUN_DIR --out OUT_DIR

Reads ONLY inside RUN_DIR: `state.txt` (or `state.json`), `scenes/*/score.json`, `renders.sha256` (and the render files it
lists, hashed, to prove they are unchanged), and `code/docs/PREREG.md` for the one number S4 (the seed noise, fixed at the
freeze). There is no flag and no environment variable that points it anywhere else. Writes `test_table.tsv`, `test_table.md`
and `test_table.json` (the table `tools/check_report.py` reads) into OUT_DIR, all or nothing, byte-identical for the same input.

It defines NO bar of its own. The verdict is `afterframe.eval.dev_table.compare` -> `afterframe.eval.bootstrap.verdict`
(PREREG section 10: 0.5 dB gain, 0.5 dB on-path loss, 95% interval over 10,000 resamples seed 0, 8 scenes, 2 sigma); the
explorable range is `dev_table.explorable_range` (section 12). Step 59b (seeds and absences, PREREG sections 4, 5, 11): a method entry is
{"seeds": {"0": block, ...}}; a scene's value is the mean over the method's seeds; a seed that failed (state `method_failed`,
`<set/scene>:<method>:<seed>`) counts as the floor's own numbers (section 4), labelled so; a scene in which no image counts for the primary
number (or the guard) is absent from that number and listed, while a hole where images do count still stops the table. A scene that failed
and was replaced is in no number.
Exit: 0 ok - 2 bad command line - 3 refused (nothing written).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

from afterframe.eval import bootstrap as B
from afterframe.eval import curves as C
from afterframe.eval import dev_table as D
from afterframe.eval import metrics as M
from afterframe.sealed import manifest as MF
from afterframe.sealed.gates import sha256_file

BASELINE = "A1"
FLOOR = "floor"
NULLS = D.NULLS                     # floor, N0, N1, N1x4
EXIT_OK, EXIT_USAGE, EXIT_REFUSED = 0, 2, 3
FLOOR_LABEL = "floor (method failed)"
SEEDS = tuple(str(x) for x in D.SEEDS)   # the keys of a method's "seeds" block: "0" "1" "2" (PREREG section 11)
ONE_SEED = "one seed: "
BANDS = C.MASK_ORDER                # band0..band4, primary (off-path); the on-path arm is read at GUARD only
UNITS = {"psnr": "dB", "mean_db": "dB", "gain_db": "dB", "guard_diff_db": "dB", "lo": "dB", "hi": "dB"}
TSV_COLS = ("set", "id", "scene", "method", "arm", "band", "mask", "n_images", "psnr", "lpips", "source", "units", "manifest_sha256")


class Refusal(Exception):
    def __init__(self, line):
        self.line = "REFUSED: " + line
        super().__init__(self.line)


def keyof(pair) -> str:
    return f"{pair[0]}__{pair[1]}"


def name_of(pair) -> str:
    return f"{pair[0]}/{pair[1]}"


def read_commented_json(p):
    p = Path(p)
    try:
        return json.loads("\n".join(l for l in p.read_text().splitlines() if not l.startswith("#")))
    except (OSError, ValueError) as e:
        raise Refusal(f"{p}: cannot read as JSON ({e})")


# ---------------------------------------------------------------------------------------------- the run folder
def read_state(run: Path) -> dict:
    p = next((run / n for n in ("state.txt", "state.json") if (run / n).exists()), None)
    if p is None:
        raise Refusal(f"{run}: no state.txt / state.json: not a sealed run folder")
    st = read_commented_json(p)
    for k in ("active", "method_failed"):
        if k not in st:
            raise Refusal(f"{p}: key {k!r} missing")
    st["active"] = [tuple(x) for x in st["active"]]
    st.setdefault("initial", [list(x) for x in st["active"]])
    st.setdefault("replacements", [])
    st.setdefault("failed", {})
    st.setdefault("seed", None)
    if not st["active"] or any(len(x) != 2 or not all(isinstance(y, str) and y for y in x) for x in st["active"]):
        raise Refusal(f"{p}: 'active' must be a non-empty list of [set, scene]")
    if len({keyof(x) for x in st["active"]}) != len(st["active"]):
        raise Refusal(f"{p}: a scene is listed twice in 'active'")
    return st


def check_manifest(run: Path) -> str:
    """renders.sha256 must exist and every render must be exactly as listed (the ledger lives outside the run folder and is
    not opened here). Returns the sha256 of the manifest file."""
    p = run / MF.NAME
    if not p.exists():
        raise Refusal(f"{p} does not exist: nothing is tabled before the renders are hashed")
    want, have = MF.parse(p), MF.render_files(run)
    for rel, h in want.items():
        f = run / rel
        if not f.is_file():
            raise Refusal(f"render {rel} listed in {MF.NAME} is missing")
        if sha256_file(f) != h:
            raise Refusal(f"render {rel} differs from its line in {MF.NAME}")
    for rel in have:
        if rel not in want:
            raise Refusal(f"render {rel} is not in {MF.NAME} (added after the hashing)")
    return sha256_file(p)


def read_sigma(run: Path):
    """S4 from the frozen clone's PREREG (`code/docs/PREREG.md`). `_open_` or no file -> None (no label is given)."""
    p = run / "code" / "docs" / "PREREG.md"
    if not p.exists():
        return None, f"{p} not found"
    m = re.search(r"^\s*-\s*S4\b[^:\n]*:\s*(.*)$", p.read_text(), re.M)
    if not m:
        return None, "no S4 line in PREREG"
    n = re.match(r"\s*([0-9]*\.?[0-9]+)", m.group(1))
    if not n:
        return None, "S4 is still open in PREREG"
    return float(n.group(1)), "PREREG S4"


def _finite(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _check_block(m: dict, where: str) -> None:
    """One block = {"off_path": {band0..band4, primary: ENTRY}, "on_path": {"band0": ENTRY}}, ENTRY = {"psnr", "lpips", "n_images"}.
    A counting entry (n_images >= 1) has finite psnr and lpips; an entry no image counts in (n_images 0) has both null; anything else
    (NaN, infinite, null beside images, a number beside no image) is a hole and is refused here."""
    if not isinstance(m, dict) or not isinstance(m.get("off_path"), dict) or not isinstance(m.get("on_path"), dict):
        raise Refusal(f"{where}: needs 'off_path' and 'on_path'")
    for arm, masks in (("off_path", BANDS), ("on_path", (D.GUARD,))):
        for mk in masks:
            e = m[arm].get(mk)
            if not isinstance(e, dict) or "psnr" not in e or "lpips" not in e or "n_images" not in e:
                raise Refusal(f"{where}/{arm}/{mk}: entry needs psnr, lpips, n_images")
            n = e["n_images"]
            if not isinstance(n, int) or isinstance(n, bool) or n < 0:
                raise Refusal(f"{where}/{arm}/{mk}: n_images {n!r} is not a count (no number is computed around a hole)")
            if n == 0:
                if e["psnr"] is not None or e["lpips"] is not None:
                    raise Refusal(f"{where}/{arm}/{mk}: a number sits beside n_images 0 (no number is computed around a hole)")
                continue
            if not _finite(e["psnr"]) or not _finite(e["lpips"]):
                raise Refusal(f"{where}/{arm}/{mk}: psnr / lpips is missing, NaN or infinite although {n} images count "
                              f"(no number is computed around a hole)")
            if e["psnr"] > M.PSNR_CAP_DB + 1e-9:
                raise Refusal(f"{where}/{arm}/{mk}: psnr {e['psnr']} is above the {M.PSNR_CAP_DB} dB cap (PREREG section 4)")


def check_scene_score(sc: dict, scene: str) -> dict:
    """Keys read (docs/SEALED_TABLE.md): score.json = {NULL: BLOCK for floor, N0, N1, N1x4 (those present), METHOD: {"seeds": {"0"|"1"|"2": BLOCK}}}.
    `floor` is required. An entry no image counts in is legal here (it is an absence when every entry of the scene agrees: `scene_values`)."""
    if not isinstance(sc, dict) or FLOOR not in sc:
        raise Refusal(f"{scene}: score.json has no '{FLOOR}' entry (the floor is needed for any method that failed)")
    for m, ent in sc.items():
        if m in NULLS:
            _check_block(ent, f"{scene}/{m}")
            continue
        if not isinstance(ent, dict) or not isinstance(ent.get("seeds"), dict) or not ent["seeds"]:
            raise Refusal(f"{scene}/{m}: a method entry is {{\"seeds\": {{\"0\": block, ...}}}} with at least one seed")
        for sd, blk in ent["seeds"].items():
            if sd not in SEEDS:
                raise Refusal(f"{scene}/{m}: seed key {sd!r} is not one of {list(SEEDS)}")
            _check_block(blk, f"{scene}/{m}/seed {sd}")
    return sc


def parse_failures(st: dict) -> dict:
    """state `method_failed` = {"<set/scene>:<method>:<seed>": reason} -> {(<set/scene>, method): {seed: reason}}. A marker with no seed is refused."""
    out = {}
    for k, why in st["method_failed"].items():
        parts = k.split(":")
        if len(parts) == 2:
            raise Refusal(f"state file: failure marker {k!r} names no seed (a failure names no seed: the marker is <set/scene>:<method>:<seed>)")
        if len(parts) != 3 or parts[2] not in SEEDS or not parts[0] or not parts[1]:
            raise Refusal(f"state file: failure marker {k!r} is not <set/scene>:<method>:<seed> with the seed one of {list(SEEDS)}")
        out.setdefault((parts[0], parts[1]), {})[parts[2]] = why
    return out


def load(run) -> dict:
    run = Path(run)
    st = read_state(run)
    manifest_sha = check_manifest(run)
    active = {keyof(p): p for p in st["active"]}
    sd = run / "scenes"
    if sd.is_dir():
        for d in sorted(sd.iterdir()):
            if (d / "score.json").exists() and d.name not in active:
                raise Refusal(f"scenes/{d.name}/score.json belongs to a scene that is not in the active list of the state file")
    scores = {}
    for p in st["active"]:
        f = sd / keyof(p) / "score.json"
        if f.exists():
            scores[keyof(p)] = check_scene_score(read_commented_json(f), name_of(p))
    if not scores:
        raise Refusal("no active scene has a score.json")
    sigma, sigma_src = read_sigma(run)
    return {"state": st, "manifest_sha256": manifest_sha, "scores": scores, "sigma": sigma, "sigma_source": sigma_src, "run": run}


# ---------------------------------------------------------------------------------------------- the table
def _mean(xs):
    return math.fsum(xs) / len(xs) if xs else None


def methods_of(run_data) -> list[str]:
    found = {m for sc in run_data["scores"].values() for m in sc} | {m for (_, m) in run_data["failures"]}
    found -= set(NULLS)
    found.add(BASELINE)
    return [BASELINE] + sorted(found - {BASELINE})


def seed_sets(rd, methods) -> dict:
    """S(m): every seed that appears for the method in any scene's score.json or in a failure marker; the baseline must have all three,
    any other method {0} or {0, 1, 2} (PREREG section 11). Then, per scored scene and per seed of S(m), exactly one of: the block is in the
    scene's score.json, or the run's state lists the failure."""
    S = {}
    for m in methods:
        got = {sd for sc in rd["scores"].values() for sd in sc.get(m, {}).get("seeds", {})} | \
              {sd for (_, mm), v in rd["failures"].items() if mm == m for sd in v}
        S[m] = sorted(got)
        ok = [list(SEEDS)] if m == BASELINE else [["0"], list(SEEDS)]
        if S[m] not in ok:
            raise Refusal(f"method {m}: its seeds are {{{', '.join(S[m])}}}; " + ("the baseline needs exactly {0, 1, 2}" if m == BASELINE
                          else "a candidate runs {0} or {0, 1, 2} (PREREG section 11)"))
    for pair in rd["state"]["active"]:
        sc = rd["scores"].get(keyof(pair))
        if sc is None:
            continue
        for m in methods:
            for sd in S[m]:
                has, fail = sd in sc.get(m, {}).get("seeds", {}), sd in rd["failures"].get((name_of(pair), m), {})
                if has and fail:
                    raise Refusal(f"{name_of(pair)}: method {m} seed {sd} has a block in score.json and is also listed failed in the state file")
                if not has and not fail:
                    raise Refusal(f"{name_of(pair)}: method {m} seed {sd} is neither in score.json nor listed failed in the state file")
    return S


def scene_entries(sc) -> list:
    """Every (label, block) a scene's score.json holds: each null, each seed of each method."""
    out = [(n, sc[n]) for n in NULLS if n in sc]
    out += [(f"{m} seed {sd}", blk) for m, ent in sorted(sc.items()) if m not in NULLS for sd, blk in sorted(ent["seeds"].items())]
    return out


def scene_absences(sc, scene) -> dict:
    """{"primary": bool, "guard": bool}: True = no image counts, for every entry alike (an absence, PREREG section 4). Entries that disagree
    (a number missing where images count elsewhere) are a hole and refuse. `n_images` must also agree everywhere for every mask (the masks
    are the evaluator's: the same for every method, seed and null)."""
    ents = scene_entries(sc)
    for arm, masks in (("off_path", BANDS), ("on_path", (D.GUARD,))):
        for mk in masks:
            ns = {lab: blk[arm][mk]["n_images"] for lab, blk in ents}
            vals = sorted(set(ns.values()))
            if len(vals) > 1:
                x = next(l for l, v in ns.items() if v == vals[0])
                y = next(l for l, v in ns.items() if v != vals[0])
                what = ("images count in some entries and in none in others; no number is computed around a hole"
                        if vals[0] == 0 and mk in (D.PRIMARY, D.GUARD) else "n_images differs between entries")
                raise Refusal(f"{scene}/{arm}/{mk}: {what} ({x}: {ns[x]}, {y}: {ns[y]})")
    return {"primary": all(blk["off_path"][D.PRIMARY]["n_images"] == 0 for _, blk in ents),
            "guard": all(blk["on_path"][D.GUARD]["n_images"] == 0 for _, blk in ents)}


def _seed_mean(blocks) -> dict:
    out = {}
    for arm, masks in (("off_path", BANDS), ("on_path", (D.GUARD,))):
        out[arm] = {}
        for mk in masks:
            es = [b[arm][mk] for b in blocks]
            n = es[0]["n_images"]
            out[arm][mk] = {"psnr": None if n == 0 else _mean([e["psnr"] for e in es]), "lpips": None if n == 0 else _mean([e["lpips"] for e in es]),
                            "n_images": n}
    return out


def method_value(rd, pair, method, seeds):
    """(arms: the scene value = mean over `seeds`, source label, {seed: (block, source)}) of a method on a scene; a failed seed holds the
    floor's own block (PREREG section 4: failing cannot help). (None, 'not scored', {}) when the scene has no score.json."""
    sc = rd["scores"].get(keyof(pair))
    if sc is None:
        return None, "not scored", {}
    fails = rd["failures"].get((name_of(pair), method), {})
    per = {sd: ((sc[FLOOR], FLOOR_LABEL) if sd in fails else (sc[method]["seeds"][sd], "scored")) for sd in seeds}
    bad = [sd for sd in seeds if sd in fails]
    src = "scored" if not bad else FLOOR_LABEL if len(bad) == len(seeds) else f"{FLOOR_LABEL} on seed {', '.join(bad)}"
    return _seed_mean([b for b, _ in per.values()]), src, per


def build(run) -> dict:
    rd = load(run)
    rd["failures"] = parse_failures(rd["state"])
    st, active = rd["state"], rd["state"]["active"]
    methods = methods_of(rd)
    S = seed_sets(rd, methods)
    absent = {"primary": [], "guard": []}
    for pair in active:
        sc = rd["scores"].get(keyof(pair))
        if sc is None:
            continue
        ab = scene_absences(sc, name_of(pair))
        for k in ("primary", "guard"):
            if ab[k]:
                absent[k].append(name_of(pair))
    nulls = [n for n in NULLS if any(n in sc for sc in rd["scores"].values())]
    msha = rd["manifest_sha256"]
    rows, per_method = [], {}
    for m in nulls + methods:
        per_method[m] = {}
        for pair in active:
            if m in NULLS:
                sc = rd["scores"].get(keyof(pair))
                arms, src, per = (None, "not scored", {}) if (sc is None or m not in sc) else (_seed_mean([sc[m]]), "scored", {})
            else:
                arms, src, per = method_value(rd, pair, m, S[m])
            per_method[m][keyof(pair)] = (arms, src)
            if arms is None:
                continue
            for arm, masks in (("off_path", BANDS), ("on_path", (D.GUARD,))):
                for mk in masks:
                    e = arms[arm][mk]
                    row = {"set": "TEST", "id": f"{name_of(pair)}:{m}:{arm}:{mk}", "scene": name_of(pair), "method": m, "arm": arm,
                           "band": C.LABEL[mk], "mask": mk, "n_images": e["n_images"], "psnr": e["psnr"], "lpips": e["lpips"],
                           "source": src, "units": "dB", "manifest_sha256": msha}
                    if per:
                        row["per_seed"] = {sd: {"psnr": b[arm][mk]["psnr"], "lpips": b[arm][mk]["lpips"], "n_images": b[arm][mk]["n_images"],
                                                "source": bs} for sd, (b, bs) in per.items()}
                    rows.append(row)
    n_active, n_scored = len(active), len(rd["scores"])
    n_behind = {"primary": n_scored - len(absent["primary"]), "guard": n_scored - len(absent["guard"])}
    # per-band curve: mean over the scenes that have a counting image, floor-substituted rows included
    curve = []
    for m in nulls + methods:
        for arm, masks in (("off_path", BANDS), ("on_path", (D.GUARD,))):
            for mk in masks:
                xs = [r["psnr"] for r in rows if r["method"] == m and r["arm"] == arm and r["mask"] == mk and r["psnr"] is not None]
                curve.append({"id": f"{m}:{arm}:{mk}", "method": m, "arm": arm, "band": C.LABEL[mk], "mask": mk,
                              "mean_db": _mean(xs), "n_scenes": len(xs), "set": "TEST", "units": "dB"})
    # explorable range per method (PREREG section 12, by the code that computes it for DEV)
    ranges = []
    for m in methods:
        bands, scored = [], [p for p in active if per_method[m][keyof(p)][0] is not None]
        for k, bk in enumerate(C.BAND_KEYS):
            a, n, used = [], [], []
            for p in scored:
                x = per_method[m][keyof(p)][0]["off_path"][bk]
                nb = [per_method[nn][keyof(p)][0]["off_path"][bk]["psnr"] for nn in nulls
                      if per_method[nn][keyof(p)][0] is not None and per_method[nn][keyof(p)][0]["off_path"][bk]["psnr"] is not None]
                if x["n_images"] >= 1 and x["psnr"] is not None and nb:
                    a.append(x["psnr"]); n.append(max(nb)); used.append(name_of(p))
            row = {"band": M.BAND_NAMES[k], "mask": bk, "n_scenes": len(used), "too_few": len(used) < D.MIN_SCENES_BAND, "scenes": used}
            if used:
                row |= {"mean_db": _mean(a), "null_mean_db": _mean(n), "diff": D._boot(a, n)}
            bands.append(row)
        ranges.append({"method": m, "n_scored_scenes": len(scored), "bands": bands, "range": D.explorable_range(bands, len(scored))})
    # verdicts against A1 (the same functions as the candidate table)
    def series(m):
        out = {}
        for p in active:
            arms, _ = per_method[m][keyof(p)]
            out[name_of(p)] = None if arms is None else {"primary": arms["off_path"][D.PRIMARY]["psnr"], "guard": arms["on_path"][D.GUARD]["psnr"],
                                                         "lpips": arms["off_path"][D.PRIMARY]["lpips"]}
        return out
    comparisons = []
    base = series(BASELINE)
    for m in methods[1:]:
        cs = series(m)
        floor_scenes = sorted(name_of(p) for p in active if per_method[m][keyof(p)][1].startswith(FLOOR_LABEL))
        row = {"candidate": m, "baseline": BASELINE, "set": "TEST", "floor_scenes": floor_scenes, "seeds": [int(x) for x in S[m]],
               "one_seed": S[m] == ["0"],
               "a1_floor_scenes": sorted(name_of(p) for p in active if per_method[BASELINE][keyof(p)][1].startswith(FLOOR_LABEL))}
        ok = [s for s in cs if cs[s] is not None and base[s] is not None]
        npr = [s for s in ok if cs[s]["primary"] is not None and base[s]["primary"] is not None]
        ngd = [s for s in ok if cs[s]["guard"] is not None and base[s]["guard"] is not None]
        if len(ok) < n_active:
            row |= {"status": f"incomplete: {len(ok)} of {n_active} scenes", "verdict": None}
        elif rd["sigma"] is None:
            row |= {"status": f"needs S4: {rd['sigma_source']}", "verdict": None}
        elif not npr or not ngd:
            row |= {"status": f"no scene behind the {'primary number' if not npr else 'guard'}: 0 scenes (every scene is absent from it)", "verdict": None}
        else:
            c = D.compare({s: cs[s] for s in ok}, {s: base[s] for s in ok}, rd["sigma"])
            v = c["verdict"]
            checks = v["checks"]
            parts = [("interval lower bound above zero", checks["lower_bound_gt_0"]), ("gain at least the gain bar", checks["gain_ge_0.5"]),
                     ("on-path guard", checks["onpath_not_worse_than_0.5"]), ("LPIPS guard", checks["lpips_not_other_way"])]
            row |= {"status": "labelled", "verdict": v, "n_primary": c["n_primary"], "n_guard": c["n_guard"], "guard_diff_db": c["guard_diff_db"],
                    "lpips_diff": c["lpips_diff"], "sigma": c["sigma"], "parts": [{"part": a, "holds": b} for a, b in parts],
                    "failed_parts": [a for a, b in parts if not b]}
            # D6: a candidate with one seed carries the prefix in every label; `better` reads `candidate ahead` (PREREG section 10's wording).
            # `verdict.verdict` stays the computed label (tools/check_report.py reads it); `label` is the one printed.
            lab = v["verdict"]
            row["label"] = (ONE_SEED + ("candidate ahead" if lab == "better" else lab)) if row["one_seed"] else lab
        comparisons.append(row)
    under = n_scored < B.MIN_SCENES or n_behind["primary"] < B.MIN_SCENES or n_behind["guard"] < B.MIN_SCENES
    return {"set": "TEST", "units": UNITS, "manifest_sha256": msha, "seed": st.get("seed"), "rehearsal": bool(st.get("rehearsal")),
            "n_initial": len(st["initial"]), "n_active": n_active, "n_scored_scenes": n_scored, "min_scenes": B.MIN_SCENES,
            "underpowered": under, "absent": absent, "n_behind": n_behind, "seeds": {m: [int(x) for x in S[m]] for m in methods},
            "run": {"seed": st.get("seed"), "n_initial": len(st["initial"]), "n_active": n_active, "n_scored_scenes": n_scored,
                    "n_behind_primary": n_behind["primary"], "n_behind_guard": n_behind["guard"]},
            "sigma": rd["sigma"], "sigma_source": rd["sigma_source"], "scenes": [name_of(p) for p in active],
            "replacements": st["replacements"], "method_failed": st["method_failed"], "methods": methods, "nulls": nulls,
            "rows": rows, "curve": curve, "ranges": ranges, "comparisons": comparisons}


# ---------------------------------------------------------------------------------------------- rendering
def f2(x, nd=2):
    return "n/a" if x is None else f"{x:.{nd}f}"


def range_sentence(method, rg, q=str) -> str:
    """Words for the walk outward (the numbers are `dev_table.explorable_range`'s: widest, tested, stopped). `q` quotes a value."""
    widest = rg.get("widest")
    where = f"up to the band {q(widest)}" if widest else "in no band"
    kind = "tested over scenes, lower bound of the interval" if rg.get("tested") else "a description of one scene, not a tested claim"
    return (f"{method}: walking outward it stayed above the best do-nothing baseline {where} ({kind}); "
            f"stop reason: {q(rg.get('stopped') or 'none')}.")


def seeds_sentence(t) -> str:
    """`seeds: <method> <list>; ...` built from S(m) (the same data as the table's `seeds`)."""
    return "seeds: " + "; ".join(f"{m} {', '.join(str(x) for x in t['seeds'][m])}" for m in t["methods"])


def absent_sentence(number, ids) -> str:
    return f"absent from {number} (no counting image): " + ", ".join(ids)


def header(t) -> str:
    return "# REHEARSAL: made-up data, not a result" if t["rehearsal"] else f"# SEALED RUN seed {t['seed']}"


def render_tsv(t) -> str:
    lines = [header(t), "\t".join(TSV_COLS)]
    for r in t["rows"]:
        lines.append("\t".join("" if r[c] is None else repr(r[c]) if isinstance(r[c], float) else str(r[c]) for c in TSV_COLS))
    return "\n".join(lines) + "\n"


def render_md(t) -> str:
    L = [header(t), "", "# TEST table", "", f"Set: TEST. Manifest sha256: `{t['manifest_sha256']}`. Units: dB (PSNR), LPIPS unitless.", ""]
    if t["underpowered"]:
        L += [f"**UNDERPOWERED: {t['n_scored_scenes']} scored scenes, {t['n_behind']['primary']} behind the primary number, {t['n_behind']['guard']} behind "
              f"the guard; fewer than {t['min_scenes']} somewhere (PREREG section 10): no candidate is labelled "
              f"with the top word, every label reads `underpowered: ...`.**", ""]
    L += [f"Scenes scored {t['n_scored_scenes']} of {t['n_active']} active ({t['n_initial']} drawn). Scenes behind the primary number: "
          f"{t['n_behind']['primary']}; behind the guard: {t['n_behind']['guard']}.", ""]
    L += [seeds_sentence(t), ""]
    for k in ("primary", "guard"):
        if t["absent"][k]:
            L += [absent_sentence(k, t["absent"][k]), ""]
    if t["replacements"]:
        L += ["## Replaced scenes", ""] + [f"- {r['failed'][0]}/{r['failed'][1]} -> " + (f"{r['replacement'][0]}/{r['replacement'][1]}" if r["replacement"] else "none") +
                                         f": {r['reason']}" for r in t["replacements"]] + [""]
    if t["method_failed"]:
        L += ["## Methods that failed a scene (scored as that scene's floor, PREREG section 4)", ""] + [f"- {k}: {v}" for k, v in sorted(t["method_failed"].items())] + [""]
    L += ["## Off-path primary number per scene (observed, novelty 15 degrees or more), dB", "",
          "| scene | " + " | ".join(t["nulls"] + t["methods"]) + " |", "|---|" + "---|" * len(t["nulls"] + t["methods"])]
    for s in t["scenes"]:
        cells = []
        for m in t["nulls"] + t["methods"]:
            r = next((x for x in t["rows"] if x["scene"] == s and x["method"] == m and x["mask"] == D.PRIMARY), None)
            cells.append("not scored" if r is None else "absent" if r["psnr"] is None else f2(r["psnr"]) + ("" if r["source"] == "scored" else f" ({r['source']})"))
        L.append(f"| {s} | " + " | ".join(cells) + " |")
    L += ["", "## Curve: scene mean per band, off-path, dB", "", "| method | band | scene mean | scenes |", "|---|---|---|---|"]
    L += [f"| {c['method']} | {c['band']} | {f2(c['mean_db'])} | {c['n_scenes']} |" for c in t["curve"] if c["arm"] == "off_path"]
    L += ["", "## Explorable range (PREREG section 12)", ""]
    for r in t["ranges"]:
        L.append(f"- {range_sentence(r['method'], r['range'])} Scenes behind each band: " + ", ".join(f"{b['band']}={b['n_scenes']}" for b in r["bands"]) + ".")
    L += ["", "## Verdict against A1 (PREREG section 10)", ""]
    for c in t["comparisons"]:
        if c["verdict"] is None:
            L.append(f"- {c['candidate']}: no label ({c['status']}).")
            continue
        v = c["verdict"]
        L.append(f"- {c['candidate']}: **{c['label']}**; gain {f2(v['gain_db'])} dB, interval {f2(v['interval'][0])} to {f2(v['interval'][1])} dB, "
                 f"on-path change {f2(c['guard_diff_db'])} dB, LPIPS change {f2(c['lpips_diff'], 3)}. Parts: " +
                 "; ".join(f"{p['part']} {'holds' if p['holds'] else 'FAILS'}" for p in c["parts"]) + "." +
                 (f" Scored as the floor on: {', '.join(c['floor_scenes'])}." if c["floor_scenes"] else ""))
    return "\n".join(L) + "\n"


def write_atomic(p: Path, text: str):
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, p)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m afterframe.sealed.table", description=__doc__.split("\n")[0])
    ap.add_argument("--run", required=True, help="a sealed run folder")
    ap.add_argument("--out", required=True, help="where test_table.{tsv,md,json} are written")
    a = ap.parse_args(argv)
    try:
        t = build(a.run)
    except Refusal as e:
        print(e.line, file=sys.stderr)
        return EXIT_REFUSED
    except ValueError as e:                  # bootstrap / verdict refuse holes
        print(f"REFUSED: {e}", file=sys.stderr)
        return EXIT_REFUSED
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    write_atomic(out / "test_table.json", json.dumps(t, indent=1, sort_keys=True) + "\n")
    write_atomic(out / "test_table.tsv", render_tsv(t))
    write_atomic(out / "test_table.md", render_md(t))
    print(f"wrote {out}/test_table.{{tsv,md,json}}: {t['n_scored_scenes']} of {t['n_active']} scenes"
          + (" UNDERPOWERED" if t["underpowered"] else ""))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
