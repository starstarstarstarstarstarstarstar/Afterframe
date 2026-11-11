"""curves.py known-answer tests on synthetic images (CPU)."""
import numpy as np
import pytest
import torch

from afterframe.eval import curves as C
from afterframe.eval import metrics as M

H, W = 64, 96
g = torch.Generator().manual_seed(0)
GT = torch.rand(H, W, 3, generator=g) * 0.6 + 0.2
MEAN = [0.5, 0.5, 0.5]


def maps():
    nov = torch.full((H, W), float("nan"))
    unk = torch.zeros(H, W, dtype=torch.bool)
    nov[:, :20] = 2.0      # band0
    nov[:, 20:40] = 10.0   # band1
    nov[:, 40:50] = 20.0   # band2
    nov[:, 50:60] = 45.0   # band3
    nov[:, 60:62] = 80.0   # band4 (2 columns = 2.1% of pixels)
    unk[:, 90:] = True
    return ~torch.isnan(nov), nov, unk


def test_bookkeeping_and_two_percent_rule():
    obs, nov, unk = maps()
    m = C.image_masks(obs, nov, unk)
    assert sum(int(m[k].sum()) for k in C.BAND_KEYS) + int(m["unobserved"].sum()) + int(unk.sum()) == H * W
    assert (m[C.PRIMARY] == (m["band2"] | m["band3"] | m["band4"])).all()
    assert C.counting_masks(m) == list(C.MASK_ORDER)             # band4 = 2.08% counts
    nov2 = nov.clone(); nov2[:, 61:62] = float("nan")             # 1 column = 1.04% -> does not count
    m2 = C.image_masks(~torch.isnan(nov2), nov2, unk)
    assert "band4" not in C.counting_masks(m2) and C.PRIMARY in C.counting_masks(m2)


def test_inconsistent_masks_raise():
    obs, nov, unk = maps()
    with pytest.raises(ValueError):
        C.image_masks(~obs, nov, unk)


def test_pred_outside_mask_changes_nothing():
    obs, nov, unk = maps()
    mask = C.image_masks(obs, nov, unk)[C.PRIMARY]
    pred = (GT + 0.03 * torch.randn(H, W, 3, generator=g)).clamp(0, 1)
    a = C.masked_scores(pred, GT, mask)
    pred2 = pred.clone()
    pred2[~mask] = torch.rand_like(pred2[~mask])
    b = C.masked_scores(pred2, GT, mask)
    assert a == b


def test_perfect_inside_garbage_outside():
    obs, nov, unk = maps()
    mask = C.image_masks(obs, nov, unk)[C.PRIMARY]
    pred = torch.rand(H, W, 3, generator=g)
    pred[mask] = GT[mask]
    s = C.masked_scores(pred, GT, mask)
    assert s["psnr"] == float("inf") and abs(s["ssim"] - 1) < 1e-4 and s["lpips"] < 1e-4
    assert M.cap_psnr(s["psnr"]) == 60.0


def test_refusal_scores_as_mean_colour_and_cannot_help():
    obs, nov, unk = maps()
    mask = C.image_masks(obs, nov, unk)[C.PRIMARY]
    perfect = GT.clone()
    claimed = torch.ones(H, W, dtype=torch.bool)
    claimed[:, 40:45] = False
    s_ref = C.masked_scores(perfect, GT, mask, claimed, MEAN)
    flat = torch.full_like(GT, 0.5)
    expect = M.masked_psnr(torch.where((mask & ~claimed)[..., None], flat, GT), GT, mask)[0]
    assert abs(s_ref["psnr"] - expect) < 1e-6
    # refusing a pixel that is worse than the floor lifts it to the floor and no further
    bad = torch.zeros_like(GT)
    s_bad = C.masked_scores(bad, GT, mask)
    s_floor = C.masked_scores(flat, GT, mask)
    s_bad_refused = C.masked_scores(bad, GT, mask, torch.zeros(H, W, dtype=torch.bool), MEAN)
    assert s_bad["psnr"] < s_floor["psnr"] and abs(s_bad_refused["psnr"] - s_floor["psnr"]) < 1e-9
    with pytest.raises(ValueError):
        C.masked_scores(bad, GT, mask, claimed)


def test_unobserved_numbers_and_empty():
    obs, nov, unk = maps()
    m = C.image_masks(obs, nov, unk)
    claimed = torch.zeros(H, W, dtype=torch.bool); claimed[:, 62:70] = True
    alpha = torch.where(claimed, torch.ones(H, W), torch.zeros(H, W))
    u = C.unobserved_numbers(GT, GT, m["unobserved"], claimed, alpha)
    assert u["n_unobserved"] == H * 28 and u["n_claimed"] == H * 8 and u["n_false_claim"] == H * 8
    assert u["n_abstained"] == H * 20 and u["sse_claimed"] == 0
    e = C.masked_scores(GT, GT, torch.zeros(H, W, dtype=torch.bool))
    assert e["n_pixels"] == 0 and np.isnan(e["psnr"])


def _rec(vals):
    """vals: {method: {mask: psnr or None}} -> a one-image scores.json-like record."""
    meths = {}
    for mth, d in vals.items():
        meths[mth] = {"refined": {k: {"psnr": p, "ssim": 0.5, "lpips": 0.5, "n_pixels": 10} for k, p in d.items() if p is not None}}
    return {"methods": meths}


def test_scene_values_cap_no_data_and_explorable_range():
    full = lambda a, b, c, d, e: {"band0": a, "band1": b, "band2": c, "band3": d, "band4": e, "primary": c}
    recs = [_rec({"m": full(30, 25, 20, None, None), "n": full(28, 24, 21, None, None)}),
            _rec({"m": full(float("inf"), 25, 20, None, None), "n": full(28, 24, 21, None, None)})]
    v = {mm: {"refined": C.scene_values(recs, mm, "refined")} for mm in ("m", "n")}
    assert v["m"]["refined"]["band0"]["psnr"] == (30 + 60) / 2           # inf is capped before the mean
    assert v["m"]["refined"]["band3"]["psnr"] is None and v["m"]["refined"]["band3"]["n_images"] == 0
    r = C.explorable_range(v, "m", ("n",))
    assert r["widest_band"] == "5-15"                                    # wins 0-5 and 5-15, loses 15-30
    assert r["rows"][-1]["above"] is False
    v2 = {mm: {"refined": C.scene_values(recs, mm, "refined")} for mm in ("m", "n")}
    assert C.fmt(v2["m"]["refined"]["band4"]["psnr"]) == "no data"


# ---------------------------------------------------------------- run_scene tables, checks, report on hand-made scores
def _fake_data(split, shift=0.0):
    from afterframe.eval import run_scene as R
    base = {"floor": 10, "N0": 14, "N1": 16, "N1x4": 17, "stock": 24, "oracle": 30}
    recs = []
    for k in range(3):
        r = {"image": f"i{k}.jpg", "counted": list(C.MASK_ORDER), "frac": {"unobserved": 0.05, "unknown": 0.0}, "methods": {}, "unobserved": {}, "whole_psnr": {}, "pose_info": {}}
        for m in R.TABLE_METHODS + R.CHECK_METHODS:
            vs = ("raw",) if m in R.CHECK_METHODS else R.VARIANTS
            r["methods"][m], r["unobserved"][m], r["whole_psnr"][m] = {}, {}, {}
            for v in vs:
                b = base.get(m, 0) + {"raw": 0, "colour": 0.5, "refined": 1.0}[v] - shift
                row = {"psnr": b, "ssim": 0.5, "lpips": 0.4, "n_pixels": 100}
                if m == "check_photo":
                    row = {"psnr": float("inf"), "ssim": 1.0, "lpips": 0.0, "n_pixels": 100}
                if m == "check_shift2":
                    row = {"psnr": 30.0, "ssim": 0.9, "lpips": 0.1, "n_pixels": 100}
                r["methods"][m][v] = {c: dict(row) for c in C.MASK_ORDER}
                r["unobserved"][m][v] = {"n_unobserved": 100, "n_abstained": 25, "n_claimed": 75, "n_false_claim": 50, "sse_claimed": 7.5, "n_values_claimed": 225}
                r["whole_psnr"][m][v] = b
        recs.append(r)
    meta = {"scene": "garden", "split": split, "split_info": {"rule": "sector", "ratio_sector": 1.68}, "steps": 30000, "seed": 0, "git": "x", "n_train": 3, "n_test": 3,
            "stock_label": "stock-refposes", "depth_source_masks": "oracle", "depth_source_N1": "stock", "pose_nudge_lr": 0.001, "pose_nudge_steps": 100,
            "alignment": {"stock": {}}, "stock_step02_mean_psnr": 25.0}
    return {"meta": meta, "images": recs}


def test_run_scene_checks_tables_and_report(tmp_path, capsys):
    import json
    from afterframe.eval import run_scene as R
    d = _fake_data("every8")
    cs = {c["check"]: c for c in R.checks(d)}
    assert all(c["passed"] for k, c in cs.items() if "step 02" not in k), cs   # 24.0 vs "step 02" 25.0 fails, as it must
    d["meta"]["stock_step02_mean_psnr"] = 24.0
    assert [c for c in R.checks(d) if "step 02" in c["check"]][0]["passed"]
    d["meta"]["stock_step02_mean_psnr"] = 24.5
    assert not [c for c in R.checks(d) if "step 02" in c["check"]][0]["passed"]
    bad = _fake_data("every8")
    for r in bad["images"]:
        r["methods"]["oracle"]["raw"]["band1"]["psnr"] = 5.0           # oracle below stock and below floor in one band
    cc = {c["check"]: c for c in R.checks(bad)}
    assert not cc["oracle >= stock in every band (raw)"]["passed"] and not cc["floor is the lowest PSNR in every band (raw)"]["passed"]
    for sp in ("every8", "sector"):
        out = tmp_path / sp / "seed0"
        out.mkdir(parents=True)
        dd = _fake_data(sp)
        dd["checks"] = R.checks(dd)
        (out / "scores.json").write_text(json.dumps(dd))
    R.print_tables(json.loads((tmp_path / "sector" / "seed0" / "scores.json").read_text()))
    R.write_results("garden", str(tmp_path), 0, out_path=str(tmp_path / "r.md"))
    txt = (tmp_path / "r.md").read_text()
    assert "PRIMARY" in txt and "gap every8 - sector" in txt and "descriptive" in txt.lower() and "no verdict" in txt
