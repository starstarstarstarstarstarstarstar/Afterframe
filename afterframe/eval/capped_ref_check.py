"""Known-answer check that decides whether a CAPPED all-images model may be used as the depth source of the masks.

    python -m afterframe.eval.capped_ref_check --uncapped runs/refgeom/garden --capped runs/refgeom_capped/garden \
        --renders runs/dev/garden/ref_O_s0 --guard-renders runs/calib_garden_30k --scene-dir data/mipnerf360/garden \
        --out runs/capped_check/garden

PREREG section 3. The SAME renders of the stock pipeline on reference cameras ("stock-refposes": --renders trained on
the sector split's training list, --guard-renders on the every8 list; their own saved test renders, raw: no colour
fit, no pose nudge, PNG-quantised, identical on both sides) are scored on two sets of masks. MASKDIR holds
`sector/` and `every8/` with one <stem>.npz per test photo (the refgeom layout).

Numbers: primary = masked PSNR on observed pixels with novelty >= 15 deg, sector split, mean over the photos that
count (>= 2 % of all pixels; capped per photo at 60 dB); guard = the same on the 0-5 deg band of the every8 split;
photo count = test photos counting in the >= 15 deg mask. The share of pixels given the same class by both sets is
printed with NO line. CPU only. Last line `CAPPED REF CHECK PASS` or `CAPPED REF CHECK FAIL <lines>`.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import torch

# FROZEN by PREREG section 3 (written before any capped model existed). Never moved after a number is seen.
PRIMARY_MAX_DB = 0.10
GUARD_MAX_DB = 0.10
PHOTO_COUNT_MAX = 2

CLASS_NAMES = ("unobserved", "unknown", "0-5", "5-15", "15-30", "30-60", "60+")


def class_map(npz) -> np.ndarray:
    """int8 class per pixel: 0 unobserved, 1 unknown, 2.. = band 0.. of the novelty angle (afterframe.eval.metrics edges)."""
    from afterframe.eval import metrics as M
    obs = np.asarray(npz["observed"]).astype(bool)
    unk = np.asarray(npz["unknown"]).astype(bool)
    band = M.band_index(torch.from_numpy(np.asarray(npz["novelty_deg"], dtype=np.float32))).numpy()
    out = np.where(band >= 0, band + 2, np.where(unk, 1, 0)).astype(np.int8)
    out[obs & (band < 0)] = 0
    return out


def _load_photo(scene_dir, images, name):
    from afterframe.eval import metrics as M
    return M.load_image(Path(scene_dir) / images / name)


def score_set(maskdir, renders, split, mask_key, photos_of, test_names):
    """-> {"scene": mean capped PSNR over counting photos or None, "n_counting": int, "per_photo": {name: psnr},
    "classes": {name: int8 array}} for one mask set."""
    from afterframe.eval import curves as C
    from afterframe.eval import metrics as M
    per, classes, n_count = {}, {}, 0
    for n in test_names:
        stem = Path(n).stem
        g = np.load(Path(maskdir) / split / f"{stem}.npz")
        masks = C.image_masks(g["observed"], g["novelty_deg"], g["unknown"])
        classes[n] = class_map(g)
        if not M.image_counts_in_band(masks[mask_key]):
            continue
        n_count += 1
        pred = M.load_image(Path(renders) / "renders" / "test" / f"{stem}.png")
        v, k = M.masked_psnr(pred, photos_of(n), masks[mask_key])
        per[n] = M.cap_psnr(v)
    return {"scene": float(np.mean(list(per.values()))) if per else None, "n_counting": n_count, "per_photo": per, "classes": classes}


def photo_count(maskdir, split, mask_key, test_names) -> int:
    from afterframe.eval import curves as C
    from afterframe.eval import metrics as M
    c = 0
    for n in test_names:
        g = np.load(Path(maskdir) / split / f"{Path(n).stem}.npz")
        c += int(M.image_counts_in_band(C.image_masks(g["observed"], g["novelty_deg"], g["unknown"])[mask_key]))
    return c


def same_class_share(cls_a: dict, cls_b: dict) -> float:
    same = tot = 0
    for n in cls_a:
        a, b = cls_a[n], cls_b[n]
        if a.shape != b.shape:
            raise ValueError(f"{n}: mask shapes differ {a.shape} vs {b.shape}")
        same += int((a == b).sum())
        tot += a.size
    return same / max(tot, 1)


def verdict(primary_diff, guard_diff, count_diff):
    """-> (passed, [names of the lines that tripped]). None (no counting photo) trips its line: nothing to trust."""
    bad = []
    if primary_diff is None or not math.isfinite(primary_diff) or abs(primary_diff) > PRIMARY_MAX_DB:
        bad.append(f"primary (|diff| {primary_diff} > {PRIMARY_MAX_DB} dB)")
    if guard_diff is None or not math.isfinite(guard_diff) or abs(guard_diff) > GUARD_MAX_DB:
        bad.append(f"guard (|diff| {guard_diff} > {GUARD_MAX_DB} dB)")
    if abs(count_diff) > PHOTO_COUNT_MAX:
        bad.append(f"photo-count (|diff| {count_diff} > {PHOTO_COUNT_MAX} photos)")
    return not bad, bad


def run_check(uncapped, capped, sector_photos_of, guard_photos_of, renders, guard_renders, sector_test, every8_test):
    from afterframe.eval import curves as C
    res = {}
    sec = {k: score_set(d, renders, "sector", C.PRIMARY, sector_photos_of, sector_test) for k, d in (("uncapped", uncapped), ("capped", capped))}
    grd = {k: score_set(d, guard_renders, "every8", "band0", guard_photos_of, every8_test) for k, d in (("uncapped", uncapped), ("capped", capped))}
    cnt = {k: photo_count(d, "sector", C.PRIMARY, sector_test) for k, d in (("uncapped", uncapped), ("capped", capped))}
    both = sorted(set(sec["uncapped"]["per_photo"]) & set(sec["capped"]["per_photo"]))
    d = lambda a, b: None if a is None or b is None else b - a
    res["primary"] = {"uncapped": sec["uncapped"]["scene"], "capped": sec["capped"]["scene"], "diff": d(sec["uncapped"]["scene"], sec["capped"]["scene"]),
                      "n_counting": {k: sec[k]["n_counting"] for k in sec},
                      "paired_diff_on_photos_counting_in_both": (float(np.mean([sec["capped"]["per_photo"][n] - sec["uncapped"]["per_photo"][n] for n in both])) if both else None),
                      "n_paired": len(both)}
    res["guard"] = {"uncapped": grd["uncapped"]["scene"], "capped": grd["capped"]["scene"], "diff": d(grd["uncapped"]["scene"], grd["capped"]["scene"]),
                    "n_counting": {k: grd[k]["n_counting"] for k in grd}}
    res["photo_count_ge15"] = {"uncapped": cnt["uncapped"], "capped": cnt["capped"], "diff": cnt["capped"] - cnt["uncapped"]}
    res["same_class_share"] = {"sector": same_class_share(sec["uncapped"]["classes"], sec["capped"]["classes"]),
                               "every8": same_class_share(grd["uncapped"]["classes"], grd["capped"]["classes"]), "line": None,
                               "classes": list(CLASS_NAMES)}
    ok, bad = verdict(res["primary"]["diff"], res["guard"]["diff"], res["photo_count_ge15"]["diff"])
    res["lines"] = {"primary_db": PRIMARY_MAX_DB, "guard_db": GUARD_MAX_DB, "photo_count": PHOTO_COUNT_MAX}
    res["passed"], res["tripped"] = ok, bad
    return res


def format_result(res) -> str:
    f = lambda x: "none" if x is None else f"{x:.3f}"
    p, g, c, s = res["primary"], res["guard"], res["photo_count_ge15"], res["same_class_share"]
    L = [f"primary (>=15 deg, sector, raw stock-refposes renders): uncapped {f(p['uncapped'])}  capped {f(p['capped'])}  diff {f(p['diff'])} dB  "
         f"(line {PRIMARY_MAX_DB}; photos counting {p['n_counting']['uncapped']}/{p['n_counting']['capped']}; paired diff on {p['n_paired']} common photos {f(p['paired_diff_on_photos_counting_in_both'])}, no line)",
         f"on-path guard (every8 band 0-5): uncapped {f(g['uncapped'])}  capped {f(g['capped'])}  diff {f(g['diff'])} dB  (line {GUARD_MAX_DB}; photos counting {g['n_counting']['uncapped']}/{g['n_counting']['capped']})",
         f"test photos counting in the >=15 deg mask: uncapped {c['uncapped']}  capped {c['capped']}  diff {c['diff']:+d}  (line {PHOTO_COUNT_MAX})",
         f"share of pixels given the same class by both sets (no line): sector {s['sector']:.4f}  every8 {s['every8']:.4f}"]
    L.append("CAPPED REF CHECK PASS" if res["passed"] else "CAPPED REF CHECK FAIL " + "; ".join(res["tripped"]))
    return "\n".join(L)


def main(argv=None):
    from afterframe.ingest.colmap_scene import read_list
    ap = argparse.ArgumentParser()
    ap.add_argument("--uncapped", required=True, help="MASKDIR with sector/ and every8/ (the uncapped masks)")
    ap.add_argument("--capped", required=True, help="MASKDIR with sector/ and every8/ (the masks from the capped model)")
    ap.add_argument("--renders", required=True, help="stock-refposes run trained on the sector split (its renders/test are scored)")
    ap.add_argument("--guard-renders", required=True, help="stock-refposes run trained on the every8 split")
    ap.add_argument("--scene-dir", default="data/mipnerf360/garden")
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    sec_test = read_list(Path(a.uncapped) / "sector" / "test.txt")
    ev_test = read_list(Path(a.uncapped) / "every8" / "test.txt")
    for k in ("sector", "every8"):
        for fn in ("train.txt", "test.txt"):
            assert read_list(Path(a.uncapped) / k / fn) == read_list(Path(a.capped) / k / fn), f"{k}/{fn} differ between the two mask sets"
    load = lambda n: _load_photo(a.scene_dir, a.images, n)
    res = run_check(a.uncapped, a.capped, load, load, a.renders, a.guard_renders, sec_test, ev_test)
    res["inputs"] = {k: getattr(a, k) for k in ("uncapped", "capped", "renders", "guard_renders", "scene_dir", "images")}
    capj = Path(a.capped).parent.parent / "dev" / Path(a.capped).name / "ref_capped_s0" / "capped_reference.json"
    if capj.exists():
        res["capped_reference"] = json.loads(capj.read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    text = format_result(res)
    print(text)
    (out / "result.json").write_text(json.dumps(res, indent=1))
    (out / "result.txt").write_text(text + "\n")
    return 0 if res["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
