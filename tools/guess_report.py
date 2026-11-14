"""Report of the guess arm on one scored fold (run pq-20261114-guess, DESIGN section 7; package X). Label: "plausible, unverified".

Reads, read-only, the evaluator's files and functions (`afterframe.eval.holdout_verdict`: load_fold, summarize, supplementary,
block_bootstrap; nothing under afterframe/eval is changed or written). Where the functions come from: holdout_verdict.py is NOT in
the frozen scoring commit bb660df (that commit holds holdout.py / rvv.py, which wrote the scores read here); the file was last
changed at 8934928 (main), is byte-identical at f3aac90 (worktree pin-eval2, which ran the verdicts of run pq-20261113-rvv) and at
a051086 (guess-int), and is imported from the worktree on PYTHONPATH:
  * observed mask (views.json rows, the evaluator's `psnr_raw` / `psnr_colour` / `lpips_*`): per arm means and the paired
    difference cand - base per view kind (off 200 / gap 112 / on 86) with the 95 % moving-block bootstrap (10,000 draws, seed 0);
  * beside it the evaluator's own quantities (`summarize`): off-path PSNR on mask `primary`, on-path `band0`, gap `primary`,
    off-path LPIPS on `primary`, variants refined / raw / colour;
  * the viewer proxy from tools/guess_share.py: r over the test views (counts at r = 1 and r = 0), the marked share on the off views;
  * the readings (a) to (d) of section 7, fixed before data; never "better" or "truer". Reading (c) needs BOTH --share (on-path r)
    and --filmed-check (the viewer check JSON of tools/shot_guess.mjs: every checks.onPath entry r = 1, exact = 1, maxDiff = 0);
    without one it is written "(c) NOT CHECKED" with the reason, never skipped. Every reading states the views used (of 200 off /
    112 gap / 86 on); when any is missing no reading is printed (exit 3, files written with "NO READING");
  * a contact sheet of the sheet views guess_share picked: photo | F | G | shown | tint (the photo is read here, for the report only).
G is a control (declared `,leaky` when scored): it never enters a verdict, the faithful table, the seed-noise floor or the RVV.
The frozen table step (`tools/rvv_baseline.sh ROOT --table leave4`) still writes a "Control `guess`" RVV block into ROOT/rvv.json
and ROOT/rvv.md: evaluator bookkeeping, not a result; this report says so and reports no RVV or kappa* for G.

  /home/star/Projects/Afterframe/.venv/bin/python tools/guess_report.py --root runs/guess/owner_room4/eval_leave4 --fold leave4 \
      --cand guess --base cur@s0 --share runs/guess/owner_room4/share_leave4/share.json \
      --filmed-check .pq/pq-20261114-guess/steps/V_shots/result.json --out runs/guess/owner_room4/report_leave4
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

import numpy as np

LABEL = "plausible, unverified"
TAG = "one room, one seed, one fold: descriptive"
KINDS = ("off", "gap", "on")
KEYS = ("psnr_raw", "psnr_colour", "lpips_raw", "lpips_colour")
N_BOOT, BOOT_SEED = 10000, 0
COLOUR_FLOOR = -0.5                 # reading (a): off colour-fitted difference below this -> "does not help"
EXPECTED_VIEWS = {"off": 200, "gap": 112, "on": 86}     # test views of a fold (runs/rvv/owner_room4, DESIGN section 7)
RVV_NOTE = ("The frozen table step (`tools/rvv_baseline.sh ROOT --table leave4`) also writes an RVV block for the control arm "
            "(\"Control `guess`\") into the scoring root's rvv.json and rvv.md. It is the evaluator's bookkeeping, not a result: "
            "no RVV or kappa* is reported for G (DESIGN section 7).")


class ReportError(Exception):
    """Refused input; exit 2, nothing written."""


def _hv():
    from afterframe.eval import holdout_verdict as HV          # last changed 8934928 (not in bb660df); read-only
    return HV


# ------------------------------------------------------------------------------------------------ numbers
def check_labels(F, cand, base):
    have = set(F["rows"])
    for lb in list(cand) + list(base):
        if lb not in have:
            raise ReportError(f"label {lb!r} has no rows in {F['views_path']} (labels: {', '.join(sorted(have))})")
    _hv().check_view_sets(F, list(cand) + list(base))


def paired(F, cl, bl, kind, key, n=N_BOOT, seed=BOOT_SEED) -> dict:
    """Observed-mask paired difference (views.json rows, mean over the labels of each side) on views of `kind` where both sides
    have a finite value; block bootstrap for PSNR keys (the same draw as holdout_verdict.supplementary), none for LPIPS."""
    HV = _hv()
    views, d, cm, bm, blocks = [], [], [], [], []
    for v in sorted(x for x, t in F["vtype"].items() if t == kind):
        rc = [F["rows"].get(lb, {}).get(v) for lb in cl]
        rb = [F["rows"].get(lb, {}).get(v) for lb in bl]
        if any(r is None for r in rc + rb):
            continue
        xc, xb = [r.get(key) for r in rc], [r.get(key) for r in rb]
        if any(x is None for x in xc + xb):
            continue
        c, b = float(np.mean(xc)), float(np.mean(xb))
        if not math.isfinite(c - b):
            continue
        views.append(v); d.append(c - b); cm.append(c); bm.append(b); blocks.append(F["block"].get(v))
    s = {"n_views": len(d), "n_blocks": None, "gain": None, "lo": None, "hi": None, "cand_mean": None, "base_mean": None}
    if not d:
        return s
    s.update(gain=float(np.mean(d)), cand_mean=float(np.mean(cm)), base_mean=float(np.mean(bm)))
    if any(x is None for x in blocks):
        return s
    s["n_blocks"] = len(set(map(str, blocks)))
    if key.startswith("psnr"):
        r = HV.block_bootstrap(d, blocks, n=n, seed=seed)
        s.update(lo=r.lo, hi=r.hi)
    return s


def observed(F, cl, bl, n=N_BOOT, seed=BOOT_SEED) -> dict:
    return {k: {key: paired(F, cl, bl, k, key, n, seed) for key in KEYS} for k in KINDS}


def official(F, cl, bl, n=N_BOOT, seed=BOOT_SEED) -> dict:
    """The evaluator's own quantities (holdout_verdict.summarize, unchanged), descriptive here: no label is formed."""
    HV = _hv()
    out = {}
    for name, kind, mask, metric in (("off", "off", "primary", "psnr"), ("on", "on", HV.GUARD, "psnr"),
                                     ("gap", "gap", "primary", "psnr"), ("lpips", "off", "primary", "lpips")):
        out[name] = {}
        for var in HV.VARIANTS:
            s, _ = HV.summarize(F, cl, bl, kind, mask, metric, var, n=n, seed=seed, decides=False)
            out[name][var] = s
    return out


def proxy_summary(views) -> dict:
    out = {}
    for k in KINDS + ("all",):
        vs = [x for x in views if k == "all" or x["kind"] == k]
        sh = [float(x["share"]) for x in vs if x.get("share") is not None]
        out[k] = {"n": len(vs), "n_r1": sum(1 for x in vs if x["r"] >= 1.0), "n_r0": sum(1 for x in vs if x["r"] <= 0.0),
                  "n_r_lt1": sum(1 for x in vs if x["r"] < 1.0),
                  "r_mean": float(np.mean([x["r"] for x in vs])) if vs else None,
                  "share_mean": float(np.mean(sh)) if sh else None, "share_median": float(np.median(sh)) if sh else None,
                  "r_lt1_views": sorted(x["name"] for x in vs if x["r"] < 1.0) if k == "on" else None}
    return out


def read_filmed_check(path) -> dict:
    """The viewer check of tools/shot_guess.mjs: at every filmed camera in checks.onPath the viewer must give r = 1 and a shown
    picture identical to F (exact = 1, maxDiff = 0). Malformed or empty -> ReportError (never read as a pass)."""
    try:
        d = json.loads(Path(path).read_text())
        on = d["checks"]["onPath"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ReportError(f"--filmed-check {path}: no checks.onPath ({type(e).__name__}: {e})") from None
    if not isinstance(on, list) or not on:
        raise ReportError(f"--filmed-check {path}: checks.onPath is empty")
    bad = []
    for e in on:
        if not isinstance(e, dict) or any(k not in e for k in ("cam", "r", "exact", "maxDiff")):
            raise ReportError(f"--filmed-check {path}: an onPath entry lacks cam / r / exact / maxDiff: {e!r}")
        if not (e["r"] == 1 and e["exact"] == 1 and e["maxDiff"] == 0):
            bad.append(e["cam"])
    return {"path": str(path), "url": d.get("url"), "n": len(on), "cams": [e["cam"] for e in on], "identical": not bad,
            "bad_cams": bad, "shot_pass": d.get("pass")}


def coverage(obs) -> dict:
    """Views used per kind for the readings: the smallest paired count over the keys, against the fold's 200 / 112 / 86."""
    return {k: {"used": min(obs[k][key]["n_views"] for key in KEYS), "of": EXPECTED_VIEWS[k]} for k in KINDS}


def missing_views(cov) -> list:
    return [f"{k} {c['used']} of {c['of']}" for k, c in cov.items() if c["used"] != c["of"]]


def _used(cov):
    return ", ".join(f"{k} {c['used']} of {c['of']}" for k, c in cov.items())


def readings(*, off_colour_gain, off_raw_lo, off_raw_hi, off_lpips_diff, on_r_lt1=None, filmed_differs=None) -> list:
    """Section 7 readings, fixed before data. (c) first and blocking; then exactly one of (a) / (d); (b) added when it holds.
    on_r_lt1 None = no --share, filmed_differs None = no --filmed-check: (c) is then written NOT CHECKED (blocks the merge)."""
    if off_colour_gain is None or off_lpips_diff is None:
        raise ReportError("off-path colour-fitted PSNR and LPIPS differences are needed for a reading")
    out = []
    why = []
    if on_r_lt1 is None:
        why.append("no --share: the on-path r of the test views was not computed")
    if filmed_differs is None:
        why.append("no --filmed-check: the viewer's shown picture at filmed cameras was not compared with F")
    nc = f"; (c) NOT CHECKED: {'; '.join(why)}" if why else ""
    if on_r_lt1 or filmed_differs:
        out.append({"code": "c", "status": "failed", "blocks_merge": True,
                    "text": f"damages filmed positions ({on_r_lt1 or 0} on-path test view(s) with r < 1"
                            f"{', shown picture differs from F at a filmed camera' if filmed_differs else ''}): "
                            f"a cross-fade bug, not a result; nothing merges until fixed{nc}"})
    elif why:
        out.append({"code": "c", "status": "not_checked", "blocks_merge": True,
                    "text": f"NOT CHECKED: {'; '.join(why)}; nothing merges until (c) is checked"})
    if off_raw_hi is not None and off_raw_lo is not None and off_raw_hi < 0:
        out.append({"code": "b", "blocks_merge": False,
                    "text": "less true than the faithful model where it is shown (off-path raw interval entirely below 0); "
                            "the marking stays"})
    if off_colour_gain < COLOUR_FLOOR or not off_lpips_diff < 0:
        out.append({"code": "a", "blocks_merge": False,
                    "text": "does not help (off-path colour-fitted difference below -0.5 dB, or LPIPS not lower); "
                            "the guess link is offered as an experiment only"})
    else:
        out.append({"code": "d", "blocks_merge": False,
                    "text": "looks closer, not verified (LPIPS lower, colour-fitted difference >= -0.5 dB); one seed, one fold, "
                            "6 off-path time blocks: a difference under 0.5 dB reads as none"})
    order = {"c": 0, "b": 1, "a": 2, "d": 2}
    out = sorted(out, key=lambda x: order[x["code"]])
    for x in out:
        x.setdefault("status", "holds")
        x["line"] = f"({x['code']}) {x['text']}"
    return out


def c_status(rd) -> dict:
    c = [x for x in rd or [] if x["code"] == "c"]
    return {"status": c[0]["status"] if c else ("passed" if rd is not None else "no reading"), "line": c[0]["line"] if c else None}


# ------------------------------------------------------------------------------------------------ outputs
def _f(x, fmt="{:+.3f}"):
    return "n/a" if x is None else fmt.format(x)


def _iv(s):
    return f"{_f(s['gain'])} [{_f(s['lo'])}, {_f(s['hi'])}]" if s.get("lo") is not None else _f(s.get("gain"), "{:+.4f}")


def markdown(doc) -> str:
    c, b = doc["cand"], doc["base"]
    L = [f"# Guess arm `{c}` against `{b}`, fold {doc['fold']}: {LABEL}", "",
         f"{TAG}. Frozen evaluator files under `{doc['root']}`; G is a control (never in a verdict, the faithful table or the RVV).", "",
         "## Observed pixels (views.json), paired difference cand - base, 95 % block interval", "",
         "| views | n | blocks | PSNR raw: cand / base | raw diff | PSNR colour-fitted: cand / base | colour diff | LPIPS colour diff |",
         "|---|---|---|---|---|---|---|---|"]
    for k in KINDS:
        o = doc["observed"][k]
        r, cl, lp = o["psnr_raw"], o["psnr_colour"], o["lpips_colour"]
        L.append(f"| {k} | {cl['n_views']} | {cl['n_blocks']} | {_f(r['cand_mean'], '{:.2f}')} / {_f(r['base_mean'], '{:.2f}')} | "
                 f"{_iv(r)} | {_f(cl['cand_mean'], '{:.2f}')} / {_f(cl['base_mean'], '{:.2f}')} | {_iv(cl)} | {_f(lp['gain'], '{:+.4f}')} |")
    L += ["", "## The evaluator's own quantities (holdout_verdict.summarize; descriptive, no label)", "",
          "| quantity | refined | raw | colour |", "|---|---|---|---|"]
    for name, title in (("off", "off-path primary PSNR"), ("on", "on-path band0 PSNR"), ("gap", "gap primary PSNR"),
                        ("lpips", "off-path primary LPIPS")):
        o = doc["official"][name]
        L.append(f"| {title} | " + " | ".join(_iv(o[v]) for v in ("refined", "raw", "colour")) + " |")
    p = doc["viewer_proxy"]
    if p:
        L += ["", "## Viewer proxy (tools/guess_share.py)", "", "| views | n | r = 1 | r = 0 | r < 1 | mean r | marked share mean / median |",
              "|---|---|---|---|---|---|---|"]
        for k in KINDS + ("all",):
            s = p[k]
            L.append(f"| {k} | {s['n']} | {s['n_r1']} | {s['n_r0']} | {s['n_r_lt1']} | {_f(s['r_mean'], '{:.3f}')} | "
                     f"{_f(s['share_mean'], '{:.3f}')} / {_f(s['share_median'], '{:.3f}')} |")
        L += ["", "G's on-path number is reported, but the viewer never shows G where r = 1."]
    L += ["", "## Readings (section 7, fixed before data)", "", f"Views used: {_used(doc['views_used'])}.", ""]
    if doc["readings"] is None:
        L += [f"NO READING: views missing ({doc['no_reading']}); a reading needs every test view."]
    else:
        L += [f"- {x['line']}" for x in doc["readings"]]
        if doc["c"]["status"] == "passed":
            fc = doc["filmed_check"]
            L += [f"- (c) checked: 0 on-path test views with r < 1; viewer check `{fc['path']}` ({fc['url']}): "
                  f"{fc['n']} filmed cameras, r = 1 and identical picture at each"]
    L += ["", "## RVV of the control arm", "", RVV_NOTE]
    if doc.get("sheet"):
        L += ["", f"Contact sheet: `{doc['sheet']}` (rows: {', '.join(doc['sheet_views'])}; columns photo | F | G | shown | tint). "
              "Look at it before any sentence about the picture."]
    L += ["", f"Label: {LABEL}. Never \"better\" or \"truer\".", ""]
    return "\n".join(L)


def contact_sheet(share_dir, scene_dir, images, names, out_path, width=320):
    """photo | F | G | shown | tint per row; the photo is the held-out test photo (read here for the report, never by a method)."""
    from PIL import Image, ImageDraw
    rows = []
    for v in names:
        st = Path(v).stem
        tiles = [Path(scene_dir) / images / v] + [Path(share_dir) / "sheet" / f"{st}_{k}.png" for k in ("F", "G", "shown", "tint")]
        if not all(t.is_file() for t in tiles):
            raise ReportError(f"contact sheet: missing {[str(t) for t in tiles if not t.is_file()][:2]}")
        ims = []
        for t in tiles:
            with Image.open(t) as im:
                im = im.convert("RGB")
                h = round(im.height * width / im.width)
                ims.append(im.resize((width, h), Image.BOX))
        rows.append(ims)
    h = rows[0][0].height
    head = 18
    sheet = Image.new("RGB", (5 * width, head + len(rows) * (h + head)), (24, 24, 24))
    dr = ImageDraw.Draw(sheet)
    for j, t in enumerate(("photo (held out)", "F faithful", "G guess", "shown", "tint = AI-changed")):
        dr.text((j * width + 4, 3), t, fill=(240, 240, 240))
    for i, (v, ims) in enumerate(zip(names, rows)):
        y = head + i * (h + head)
        dr.text((4, y + 2), f"{v}   ({LABEL})", fill=(255, 120, 220))
        for j, im in enumerate(ims):
            sheet.paste(im, (j * width, y + head))
    sheet.save(out_path, quality=92)
    return out_path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", required=True, help="scored rvv root (ROOT/<fold>/score/{scores,views}.json)")
    ap.add_argument("--fold", default="leave4")
    ap.add_argument("--cand", default="guess")
    ap.add_argument("--base", default="cur@s0")
    ap.add_argument("--share", default=None, help="share.json of tools/guess_share.py")
    ap.add_argument("--filmed-check", default=None,
                    help="result.json of tools/shot_guess.mjs: every checks.onPath entry must have r = 1, exact = 1, maxDiff = 0; "
                         "absent = reading (c) NOT CHECKED")
    ap.add_argument("--scene", default="runs/rvv/owner_room4/scenes/leave4")
    ap.add_argument("--images", default="images")
    ap.add_argument("--no-sheet", action="store_true")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    HV = _hv()
    cl, bl = [a.cand], [a.base]
    try:
        F = HV.load_fold(a.root, a.fold)
        if F is None:
            raise ReportError(f"no scores.json + views.json under {a.root}/{a.fold}/score")
        check_labels(F, cl, bl)
        obs, off = observed(F, cl, bl), official(F, cl, bl)
        sh = json.loads(Path(a.share).read_text()) if a.share else None
        if sh is not None:
            names = {x["name"] for x in sh["views"]}
            if names != set(F["vtype"]):
                raise ReportError(f"share.json views ({len(names)}) are not the fold's test views ({len(F['vtype'])})")
            for x in sh["views"]:
                if x["kind"] != F["vtype"][x["name"]]:
                    raise ReportError(f"share.json kind of {x['name']} is {x['kind']}, views.json says {F['vtype'][x['name']]}")
        prox = proxy_summary(sh["views"]) if sh else None
        filmed = read_filmed_check(a.filmed_check) if a.filmed_check else None
        cov = coverage(obs)
        miss = missing_views(cov)
        o = obs["off"]
        rd, no_reading = None, ("; ".join(miss) if miss else None)
        if not miss:
            rd = readings(off_colour_gain=o["psnr_colour"]["gain"], off_raw_lo=o["psnr_raw"]["lo"], off_raw_hi=o["psnr_raw"]["hi"],
                          off_lpips_diff=o["lpips_colour"]["gain"], on_r_lt1=prox["on"]["n_r_lt1"] if prox else None,
                          filmed_differs=(not filmed["identical"]) if filmed else None)
    except (ReportError, HV.Refused, HV.NoVerdict) as e:
        print(f"REFUSED: {e}")
        return 2
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sheet = None
    sv = (sh or {}).get("sheet_views") or []
    if sv and not a.no_sheet:
        try:
            sheet = str(contact_sheet(Path(a.share).parent, a.scene, a.images, sv, out / "sheet.jpg"))
        except ReportError as e:
            print(f"REFUSED: {e}")
            return 2
    doc = {"version": 1, "tool": "tools/guess_report.py", "label": LABEL, "tag": TAG, "root": str(a.root), "fold": a.fold,
           "cand": a.cand, "base": a.base, "n_boot": N_BOOT, "boot_seed": BOOT_SEED,
           "inputs": [{"path": str(p), "sha256": HV.sha256_file(p)} for p in (F["scores_path"], F["views_path"])]
                     + ([{"path": str(a.share), "sha256": HV.sha256_file(a.share)}] if a.share else [])
                     + ([{"path": str(a.filmed_check), "sha256": HV.sha256_file(a.filmed_check)}] if a.filmed_check else []),
           "evaluator": F["evaluator"], "cand_info": F["info"].get(a.cand.rsplit("@s", 1)[0]),
           "observed": obs, "official": off, "viewer_proxy": prox, "filmed_check": filmed, "views_used": cov,
           "readings": rd, "no_reading": no_reading, "c": c_status(rd),
           "sheet": sheet, "sheet_views": sv, "rvv_control_note": RVV_NOTE,
           "not_reported": "no RVV or kappa* for G; no number for all3 (no held-out photos)"}
    (out / "report.json").write_text(json.dumps(doc, indent=1, default=str))
    (out / "readings.json").write_text(json.dumps({k: doc[k] for k in ("label", "tag", "cand", "base", "fold", "views_used",
                                                                       "readings", "no_reading", "c", "filmed_check")}, indent=1))
    (out / "report.md").write_text(markdown(doc))
    if rd is None:
        print(f"NO READING ({LABEL}): views missing: {no_reading} -> {out}")
        return 3
    oc = obs["off"]["psnr_colour"]
    print(f"guess_report ({LABEL}): {a.cand} - {a.base} off colour {_iv(oc)} raw {_iv(obs['off']['psnr_raw'])} "
          f"LPIPS {_f(obs['off']['lpips_colour']['gain'], '{:+.4f}')}; views {_used(cov)}; readings "
          f"{','.join(x['code'] + ('?' if x['status'] == 'not_checked' else '') for x in rd)} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
