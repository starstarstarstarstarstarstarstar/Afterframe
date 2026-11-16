"""Package PE (run pq-20261114-guess, DESIGN_P section 3): tools/guess_repaint_eval.py, CPU only.

The GPU parts (render, Difix, scoring) run in the jobs of .pq/pq-20261114-guess/bin/submit_repaint.sh; what is tested here is every
rule those jobs rely on: 8-bit saving, the resample null, the Difix job list and its photo guard, the Difix log check, the share of the
shown picture, the merge of two score calls of the frozen evaluator, the G2 readings, and the report end to end on stored scores.

Known answers on stored data (skipped when the files are not on this disk):
  * floor and N0 of separate score calls with the same masks are bit-identical (checked 2026-11-14 over runs/rvv/{rec2,rec4,base3,diag4}
    against runs/guess/owner_room4/eval_leave4: max difference 0): the merge refuses any difference;
  * the J2 root split in two and merged again gives the paired numbers of the unsplit root exactly.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
MAIN = Path("/home/star/Projects/Afterframe")
J2 = MAIN / "runs/guess/owner_room4/eval_leave4"
J3 = MAIN / "runs/guess/owner_room4/jobs/guess_share_leave4/share"
REC4 = MAIN / "runs/rvv/rec4"
HELPER = MAIN / ".pq/pq-20261114-guess/bin/submit_repaint.sh"


def _load(name):
    sys.path.insert(0, str(REPO / "tools"))
    spec = importlib.util.spec_from_file_location(name, REPO / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


RE = _load("guess_repaint_eval")
need_j2 = pytest.mark.skipif(not (J2 / "leave4/score/views.json").is_file(), reason="J2 scores not on this disk")
need_j3 = pytest.mark.skipif(not (J3 / "share.json").is_file(), reason="J3 share.json not on this disk")


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def _png(path, arr):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.asarray(arr, np.uint8)).save(path)
    return path


# ------------------------------------------------------------------------------------------------ pixels
def test_to_u8_rounds_and_clips():
    x = np.array([[[-0.1, 0.0, 0.6 / 255], [0.5, 1.0, 1.7]]])
    assert RE.to_u8(x).dtype == np.uint8
    assert RE.to_u8(x).tolist() == [[[0, 0, 1], [128, 255, 255]]]


def test_resample_null_is_the_lanczos_round_trip():
    rng = np.random.default_rng(0)
    a = rng.integers(0, 256, (54, 96, 3), dtype=np.uint8)
    got = RE.resample_null(a, size=(128, 72))
    im = Image.fromarray(a).resize((128, 72), Image.LANCZOS).resize((96, 54), Image.LANCZOS)
    assert got.shape == a.shape and got.dtype == np.uint8
    assert np.array_equal(got, np.asarray(im))
    assert not np.array_equal(got, a)                  # a resample is not the identity: that is why it is a control


def test_shown_share_follows_the_viewer_rule():
    F = np.zeros((36, 64, 3))
    P = np.full((36, 64, 3), 0.5)
    s1 = RE.shown_share(F, P, 1.0)
    assert s1["share"] == 0.0 and s1["share_64x36"] == 0.0 and s1["mean_d"] == 0.0     # r = 1: shown IS F
    s0 = RE.shown_share(F, P, 0.0)
    assert s0["share"] == 1.0 and abs(s0["mean_d"] - 0.5) < 1e-12
    # d = (1 - r) |P - F|: at r = 0.97 a difference of 0.5 gives 0.015, under the 0.02 threshold; at 0.95 it gives 0.025
    assert RE.shown_share(F, P, 0.97)["share"] == 0.0
    assert RE.shown_share(F, P, 0.95)["share"] == 1.0
    P2 = P.copy()
    P2[:18] = 0.0                                      # half the picture unchanged
    assert abs(RE.shown_share(F, P2, 0.0)["share"] - 0.5) < 1e-12


# ------------------------------------------------------------------------------------------------ Difix job list and checks
def _renders(tmp_path, views=("frame_00001.jpg", "frame_00003.jpg", "frame_00005.jpg")):
    r = tmp_path / "render"
    files = {}
    for i, v in enumerate(views):
        st = Path(v).stem
        for tag in ("G", "F"):
            p = _png(r / tag / f"{st}.png", np.full((6, 8, 3), 10 * i + (tag == "F"), np.uint8))
            files[f"{tag}/{st}.png"] = _sha(p)
    return r, {"files": files, "views": list(views)}, list(views)


def test_difix_lines_all_g_and_the_sheet_f(tmp_path):
    r, man, views = _renders(tmp_path)
    lines = RE.difix_lines(views, r, tmp_path / "difix", ["frame_00003.jpg"], man)
    assert len(lines) == 4
    ins = [l.split("\t")[0] for l in lines]
    outs = [l.split("\t")[1] for l in lines]
    assert ins[:3] == [str((r / "G" / f"{Path(v).stem}.png").resolve()) for v in views]
    assert ins[3] == str((r / "F/frame_00003.png").resolve())
    assert outs[:3] == [str((tmp_path / "difix/repaintG" / f"{Path(v).stem}.png").resolve()) for v in views]
    assert outs[3] == str((tmp_path / "difix/repaintF/frame_00003.png").resolve())
    assert all(l.count("\t") == 1 for l in lines)       # noref: IN<TAB>OUT, no reference picture


def test_difix_lines_refuse_a_photo_a_changed_render_and_a_stray_view(tmp_path):
    r, man, views = _renders(tmp_path)
    with pytest.raises(RE.RepaintError, match="sha256"):
        bad = copy.deepcopy(man)
        bad["files"]["G/frame_00001.png"] = "0" * 64
        RE.difix_lines(views, r, tmp_path / "d", [], bad)
    with pytest.raises(RE.RepaintError, match="photo"):
        RE.difix_lines(views, r, tmp_path / "d", [], man, photo_dirs=[r / "G"])
    with pytest.raises(RE.RepaintError, match="not in the render manifest"):
        RE.difix_lines(views + ["frame_00007.jpg"], r, tmp_path / "d", [], man)
    with pytest.raises(RE.RepaintError, match="sheet view"):
        RE.difix_lines(views, r, tmp_path / "d", ["frame_00009.jpg"], man)


def _log(lines, in_size=(8, 6)):
    jobs = [{"input": l.split("\t")[0], "ref": None, "out": l.split("\t")[1], "input_size": list(in_size), "model_ran_at": [1024, 576],
             "resize_in": "LANCZOS to 1024x576 (this script)", "resize_back": "LANCZOS"} for l in lines]
    return {"seed": 0, "size_arg": "1024x576", "call": "num_inference_steps=1, timesteps=[199], guidance_scale=0.0", "jobs": jobs}


def test_check_difix_log(tmp_path):
    r, man, views = _renders(tmp_path)
    lines = RE.difix_lines(views, r, tmp_path / "difix", ["frame_00001.jpg"], man)
    assert RE.check_difix_log(_log(lines), lines, (8, 6)) == []
    lg = _log(lines)
    lg["jobs"][1]["resize_back"] = "none (same size)"
    lg["jobs"][2]["ref"] = "/x/photo.jpg"
    lg["seed"] = 1
    probs = RE.check_difix_log(lg, lines, (8, 6))
    assert any("resize_back" in p for p in probs) and any("reference" in p for p in probs) and any("seed" in p for p in probs)
    lg = _log(lines[:-1])
    assert any("no log entry" in p for p in RE.check_difix_log(lg, lines, (8, 6)))
    assert any("input_size" in p for p in RE.check_difix_log(_log(lines, (9, 6)), lines, (8, 6)))
    # a resumed run (--skip-existing) writes a second log: the entries of both logs together must cover every line exactly once
    a, b = _log(lines[:2]), _log(lines[2:])
    assert RE.check_difix_log([a, b], lines, (8, 6)) == []
    assert any("twice" in p for p in RE.check_difix_log([a, _log(lines)], lines, (8, 6)))


def test_compare_dirs(tmp_path):
    _png(tmp_path / "a/x.png", np.full((4, 4, 3), 100, np.uint8))
    _png(tmp_path / "b/x.png", np.full((4, 4, 3), 101, np.uint8))
    r = RE.compare_dirs(tmp_path / "a", tmp_path / "b")
    assert r["n"] == 1 and r["max_diff_255"] == 1 and r["within_1_255"] is True
    _png(tmp_path / "b/x.png", np.full((4, 4, 3), 103, np.uint8))
    assert RE.compare_dirs(tmp_path / "a", tmp_path / "b")["within_1_255"] is False
    with pytest.raises(RE.RepaintError, match="missing"):
        RE.compare_dirs(tmp_path / "a", tmp_path / "c")


def test_refuse_out_fences():
    for bad in (MAIN / "runs/make/owner_room4/x", MAIN / "data/x", MAIN / "third_party/x"):
        with pytest.raises(RE.RepaintError, match="never writes"):
            RE.refuse_out(bad)
    assert RE.refuse_out(MAIN / "runs/guess/owner_room4/jobs/x") == (MAIN / "runs/guess/owner_room4/jobs/x").resolve()


# ------------------------------------------------------------------------------------------------ merging two score calls
VIEWS = ("frame_a.jpg", "frame_b.jpg", "frame_c.jpg", "frame_d.jpg", "frame_e.jpg")
KINDS = ("off", "off", "gap", "on", "on")
BLOCKS = ("b0", "b1", "b2", "b3", "b3")
HEAD = {"set": "DEV", "evaluator": {"commit": "bb660df"}, "scene": "/s", "list_sha256": {"train": "t"}, "reference_depth": {"kind": "x"}}


def _F(labels, val=lambda lb, v: 20.0 + len(lb) + VIEWS.index(v)):
    rows = {lb: {v: {"arm": lb, "view": v, "view_type": k, "block": b, "psnr_raw": val(lb, v), "psnr_colour": val(lb, v) + 1,
                     "lpips_raw": 0.3, "lpips_colour": 0.3 - 0.001 * len(lb)} for v, k, b in zip(VIEWS, KINDS, BLOCKS)} for lb in labels}
    recs = {v: {"image": v, "counted": ["primary", "band0"],
                "methods": {lb: {var: {m: {"psnr": val(lb, v), "lpips": 0.3} for m in ("primary", "band0")}
                                 for var in ("raw", "colour", "refined")} for lb in labels},
                "unobserved": {lb: {} for lb in labels}, "whole_psnr": {lb: {} for lb in labels}} for v in VIEWS}
    return {"fold": "leave4", "evaluator": HEAD["evaluator"], "nudge": False, "info": {lb: {} for lb in labels},
            "labels": {(lb, 0): lb for lb in labels}, "seeds": {lb: [0] for lb in labels}, "rows": rows,
            "vtype": dict(zip(VIEWS, KINDS)), "block": dict(zip(VIEWS, BLOCKS)), "recs": recs, "orphans": {},
            "scores_path": Path("/new/scores.json"), "views_path": Path("/new/views.json")}


def test_merge_takes_the_old_arms_and_keeps_the_new():
    Fn, Fo = _F(["floor", "N0", "repaintG"]), _F(["floor", "N0", "cur@s0", "guess", "stock"])
    M, ident = RE.merge_folds(Fn, Fo, ("cur@s0", "guess"), heads=(HEAD, HEAD))
    assert set(M["rows"]) == {"floor", "N0", "repaintG", "cur@s0", "guess"}
    assert M["rows"]["guess"] == Fo["rows"]["guess"] and M["rows"]["repaintG"] == Fn["rows"]["repaintG"]
    assert set(M["recs"]["frame_a.jpg"]["methods"]) == {"floor", "N0", "repaintG", "cur@s0", "guess"}
    assert ident["nulls_max_abs_diff"] == {"floor": 0.0, "N0": 0.0} and ident["pass"] is True
    assert "stock" not in M["rows"]
    assert Fn["rows"].keys() == {"floor", "N0", "repaintG"}         # the inputs are not changed


@pytest.mark.parametrize("what", ["null", "counted", "block", "head", "clash", "views", "absent"])
def test_merge_refusals(what):
    Fn, Fo = _F(["floor", "N0", "repaintG"]), _F(["floor", "N0", "cur@s0", "guess"])
    heads = (HEAD, HEAD)
    take = ("cur@s0", "guess")
    if what == "null":
        Fo["recs"]["frame_c.jpg"]["methods"]["N0"]["raw"]["primary"]["psnr"] += 1e-6
        Fo["rows"]["N0"]["frame_c.jpg"]["psnr_raw"] += 1e-6
    elif what == "counted":
        Fo["recs"]["frame_a.jpg"]["counted"] = ["band0"]
    elif what == "block":
        Fo["block"]["frame_e.jpg"] = "b4"
    elif what == "head":
        heads = (HEAD, dict(HEAD, evaluator={"commit": "other"}))
    elif what == "clash":
        Fn = _F(["floor", "N0", "repaintG", "guess"])
    elif what == "views":
        for d in (Fo["recs"], Fo["vtype"], Fo["block"]):
            d.pop("frame_e.jpg")
        for lb in Fo["rows"]:
            Fo["rows"][lb].pop("frame_e.jpg")
    elif what == "absent":
        take = ("cur@s0", "guess", "stock")
    with pytest.raises(RE.RepaintError):
        RE.merge_folds(Fn, Fo, take, heads=heads)


def test_file_vs_arm_known_answer():
    F = _F(["G1file", "guess"], val=lambda lb, v: 20.0 + VIEWS.index(v) + (0.004 if lb == "G1file" else 0.0))
    k = RE.file_vs_arm(F, "G1file", "guess")
    assert k["pass"] is True and abs(k["psnr_raw"]["max_abs"] - 0.004) < 1e-9 and k["psnr_raw"]["n"] == 5
    F = _F(["G1file", "guess"], val=lambda lb, v: 20.0 + (0.2 if lb == "G1file" and v == "frame_b.jpg" else 0.0))
    assert RE.file_vs_arm(F, "G1file", "guess")["pass"] is False


# ------------------------------------------------------------------------------------------------ readings (LOG_DRAFT G2 flags)
def _rd(lp, col, on_marked=0, service=None):
    return {x["code"]: x for x in RE.g2_readings(off_lpips_vs_base=lp, off_colour_vs_plain=col, on_marked=on_marked, on_n=86,
                                                 service=service)}


def test_g2_readings():
    r = _rd(-0.014, +0.3)
    assert r["a"]["status"] == "holds" and "does not help" in r["a"]["text"]          # not lower by at least 0.015
    r = _rd(-0.016, -0.49)
    assert r["a"]["status"] == "not triggered" and "not verified" in r["a"]["text"]
    assert _rd(-0.05, -0.51)["a"]["status"] == "holds"                                # colour more than 0.5 dB below plain
    assert r["b"]["status"] == "passed" and r["b"]["blocks_merge"] is False
    rb = _rd(-0.05, 0.0, on_marked=2)
    assert rb["b"]["status"] == "failed" and rb["b"]["blocks_merge"] is True
    assert r["c"]["status"] == "not_checked" and r["c"]["blocks_merge"] is True and "NOT CHECKED" in r["c"]["text"]
    assert r["d"]["status"] == "not_checked" and "NOT CHECKED" in r["d"]["text"]
    ok = _rd(-0.05, 0.0, service={"n": 3, "max_diff_255": 1, "within_1_255": True, "path": "x"})
    assert ok["c"]["status"] == "passed" and ok["c"]["blocks_merge"] is False
    bad = _rd(-0.05, 0.0, service={"n": 3, "max_diff_255": 4, "within_1_255": False, "path": "x"})
    assert bad["c"]["status"] == "failed" and bad["c"]["blocks_merge"] is True
    for x in RE.g2_readings(off_lpips_vs_base=-0.05, off_colour_vs_plain=0.5, on_marked=0, on_n=86):
        assert "better" not in x["line"].lower() and "truer" not in x["line"].lower()


def test_prediction_check_ranges():
    p = RE.prediction_check({"lpips_off": -0.03, "colour_off": 0.1, "raw_off": 0.0, "raw_on": -2.0, "share_off": 0.80})
    got = {x["item"]: x["inside"] for x in p}
    assert got == {"lpips_off": True, "colour_off": False, "raw_off": True, "raw_on": True, "share_off": True}


# ------------------------------------------------------------------------------------------------ stored data
@pytest.fixture(scope="module")
def j2():
    from afterframe.eval import holdout_verdict as HV
    return HV.load_fold(J2, "leave4")


def _subset(F, labels, path):
    G = copy.deepcopy(F)
    G["rows"] = {lb: G["rows"][lb] for lb in labels}
    for rec in G["recs"].values():
        for part in ("methods", "unobserved", "whole_psnr", "view"):
            if part in rec:
                rec[part] = {lb: rec[part][lb] for lb in labels if lb in rec[part]}
    G["scores_path"] = path
    return G


@need_j2
def test_merge_on_the_split_j2_root_gives_the_unsplit_numbers(j2):
    GR = _load("guess_report")
    head = {k: json.loads(Path(j2["scores_path"]).read_text())[k] for k in RE.HEAD_KEYS}
    Fn = _subset(j2, ["floor", "N0", "guess"], "/n")
    Fo = _subset(j2, ["floor", "N0", "N1", "cur@s0", "stock"], "/o")
    M, ident = RE.merge_folds(Fn, Fo, ("cur@s0",), heads=(head, head))
    assert ident["pass"] and ident["nulls_max_abs_diff"] == {"floor": 0.0, "N0": 0.0}
    want, got = GR.observed(j2, ["guess"], ["cur@s0"], n=2000), GR.observed(M, ["guess"], ["cur@s0"], n=2000)
    assert got == want
    assert GR.official(M, ["guess"], ["cur@s0"], n=2000) == GR.official(j2, ["guess"], ["cur@s0"], n=2000)


@need_j2
def test_nulls_of_two_stored_score_calls_are_identical(j2):
    from afterframe.eval import holdout_verdict as HV
    if not (REC4 / "leave4/score/views.json").is_file():
        pytest.skip("rec4 not on this disk")
    other = HV.load_fold(REC4, "leave4")
    ha = {k: json.loads(Path(j2["scores_path"]).read_text())[k] for k in RE.HEAD_KEYS}
    hb = {k: json.loads(Path(other["scores_path"]).read_text())[k] for k in RE.HEAD_KEYS}
    _, ident = RE.merge_folds(_subset(j2, ["floor", "N0", "guess"], "/n"), other, ("cur@s0",), heads=(ha, hb))
    assert ident["pass"] and ident["nulls_max_abs_diff"] == {"floor": 0.0, "N0": 0.0}


def _relabel_root(src, dst, mapping):
    """A scoring root holding only the labels of `mapping` (old -> new label), from a stored root: the stand-in for p3's output."""
    s = json.loads((src / "leave4/score/scores.json").read_text())
    v = json.loads((src / "leave4/score/views.json").read_text())
    for rec in s["images"]:
        for part in ("methods", "unobserved", "whole_psnr", "view", "pose_info"):
            if part in rec:
                rec[part] = {new: copy.deepcopy(rec[part][old]) for new, old in mapping.items() if old in rec[part]}
    v["rows"] = [dict(r, arm=new) for r in v["rows"] for new, old in mapping.items() if r["arm"] == old]
    for doc in (s, v):
        m = doc.get("meta") or {}
        if "arms" in m:
            m["arms"] = {new: m["arms"][old] for new, old in mapping.items() if old in m["arms"]}
        if "methods" in m:
            m["methods"] = list(mapping)
    (dst / "leave4/score").mkdir(parents=True)
    (dst / "leave4/score/scores.json").write_text(json.dumps(s))
    (dst / "leave4/score/views.json").write_text(json.dumps(v))
    return dst


def _j2_manifest(render):
    """A render manifest naming the checkpoints the stored J2 scores were made from (what a matching p1 would write)."""
    arms = json.loads((J2 / "leave4/score/scores.json").read_text())["meta"]["arms"]
    render.mkdir(parents=True, exist_ok=True)
    runs = {t: {"run": arms[a]["run"], "ckpt_sha256": arms[a]["ckpt_sha256"]} for t, a in (("F", "cur@s0"), ("G", "guess"))}
    (render / "manifest.json").write_text(json.dumps({"runs": runs, "files": {}, "views": []}))
    return runs


@need_j2
@pytest.mark.parametrize("tag,key,val", [("G", "ckpt_sha256", "0" * 64), ("F", "ckpt_sha256", "1" * 64), ("G", "run", "/elsewhere/model"),
                                         (None, None, None)])
def test_report_refuses_renders_of_other_checkpoints_than_the_stored_scores(tmp_path, capsys, tag, key, val):
    """B1: the report is only valid when the rendered F and G are the models the stored J2 rows were scored from."""
    new = _relabel_root(J2, tmp_path / "new", {"floor": "floor", "N0": "N0", "repaintG": "guess"})
    render = tmp_path / "render"
    runs = _j2_manifest(render)
    if tag:
        runs[tag][key] = val
        (render / "manifest.json").write_text(json.dumps({"runs": runs, "files": {}, "views": []}))
    else:
        (render / "manifest.json").unlink()                                   # no manifest at all is a refusal too
    sp = tmp_path / "s.json"
    sp.write_text(json.dumps({"views": [], "sheet_views": []}))
    rc = RE.main(["report", "--new-root", str(new), "--old-root", str(J2), "--fold", "leave4", "--share-repaint", str(sp),
                  "--render", str(render), "--difix", str(tmp_path), "--out", str(tmp_path / "o"), "--no-sheet"])
    assert rc == 2 and not (tmp_path / "o").exists()
    assert "render manifest" in capsys.readouterr().out                       # refused for THIS reason, not a later one


@need_j2
@need_j3
def test_report_end_to_end_on_a_stand_in_root(tmp_path):
    """p3's output stood in by J2's own guess scores under the three file-arm labels; the report must run, merge, label, and read."""
    new = _relabel_root(J2, tmp_path / "new", {"floor": "floor", "N0": "N0", "repaintG": "guess", "G1file": "guess", "G1rt": "guess"})
    j3 = json.loads((J3 / "share.json").read_text())
    sheet = j3["sheet_views"]
    share = {"version": 1, "label": RE.LABEL, "views": [{"name": x["name"], "kind": x["kind"], "r": x["r"], "kappa": x["kappa"],
                                                        "share": x["share"], "share_64x36": x["share_64x36"], "g1_share": x["share"]}
                                                       for x in j3["views"]], "sheet_views": sheet, "known": {}}
    sp = tmp_path / "share/share_repaint.json"
    sp.parent.mkdir(parents=True)
    sp.write_text(json.dumps(share))
    render, difix = tmp_path / "render", tmp_path / "difix"
    _j2_manifest(render)
    for v in sheet:
        st = Path(v).stem
        for d, k in ((render / "F", "F"), (render / "G", "G"), (difix / "repaintG", "G"), (difix / "repaintF", "F"), (sp.parent / "sheet", "tint")):
            d.mkdir(parents=True, exist_ok=True)
            (d / (f"{st}_marked.png" if k == "tint" else f"{st}.png")).write_bytes((J3 / "sheet" / f"{st}_{k}.png").read_bytes())
    out = tmp_path / "report"
    rc = RE.main(["report", "--new-root", str(new), "--old-root", str(J2), "--fold", "leave4", "--share-repaint", str(sp),
                  "--render", str(render), "--difix", str(difix), "--out", str(out)])
    assert rc == 0
    doc = json.loads((out / "report.json").read_text())
    md = (out / "report.md").read_text()
    assert doc["label"] == RE.LABEL and RE.LABEL in md and "AI-generated" in md
    assert doc["merge"]["pass"] and doc["merge"]["nulls_max_abs_diff"] == {"floor": 0.0, "N0": 0.0}
    main = doc["comparisons"]["repaintG - cur@s0"]["observed"]["off"]["psnr_colour"]
    assert main["n_views"] == 200 and abs(main["gain"] - 0.362) < 0.01            # the stand-in IS G1: report_leave4's +0.362
    assert doc["comparisons"]["repaintG - guess"]["observed"]["off"]["psnr_raw"]["gain"] == 0.0
    assert doc["known_answers"]["G1file"]["pass"] is True
    codes = {x["code"]: x["status"] for x in doc["readings"]}
    assert codes["a"] == "holds" and codes["b"] == "passed" and codes["c"] == "not_checked" and codes["d"] == "not_checked"
    assert (out / "sheet.jpg").is_file() and Image.open(out / "sheet.jpg").width == 6 * 320
    assert "better" not in md.lower().replace("never \"better\"", "")
    assert not (J2 / "leave4/score/report.json").exists()


@need_j2
def test_report_refuses_a_root_scored_with_other_masks(tmp_path):
    new = _relabel_root(J2, tmp_path / "new", {"floor": "floor", "N0": "N0", "repaintG": "guess"})
    s = json.loads((new / "leave4/score/scores.json").read_text())
    s["images"][0]["methods"]["floor"]["raw"][s["images"][0]["counted"][0]]["psnr"] += 0.01
    (new / "leave4/score/scores.json").write_text(json.dumps(s))
    sp = tmp_path / "s.json"
    sp.write_text(json.dumps({"views": [], "sheet_views": []}))
    rc = RE.main(["report", "--new-root", str(new), "--old-root", str(J2), "--fold", "leave4", "--share-repaint", str(sp),
                  "--render", str(tmp_path), "--difix", str(tmp_path), "--out", str(tmp_path / "o"), "--no-sheet"])
    assert rc == 2 and not (tmp_path / "o").exists()


def test_helper_script_parses_and_dry_runs():
    if not HELPER.is_file():
        pytest.skip("helper not on this disk")
    assert subprocess.run(["bash", "-n", str(HELPER)]).returncode == 0
    r = subprocess.run(["bash", str(HELPER), "plan"], capture_output=True, text=True, env={"DRY": "1", "PATH": "/usr/bin:/bin"})
    assert r.returncode == 0, r.stdout + r.stderr
    for part in ("p1", "p2", "p3i", "p3", "p4"):
        assert part in r.stdout


# ================================================================================================ X42: the repaint of F (arm repaintF)
# Step 1 of runs/investigate/32-repaint-faithful/BRIEF.md: `difix-list --f-all --skip-g`, and `report-f` (known answers, then R1 to R4).
def _man_file(tmp_path, man, size=(8, 6)):
    r = tmp_path / "render"
    doc = dict(man, size=list(size), sheet_views=["frame_00003.jpg"])
    (r / "manifest.json").write_text(json.dumps(doc))
    return r


def test_difix_lines_default_is_byte_identical_with_the_flags_off(tmp_path):
    r, man, views = _renders(tmp_path)
    a = RE.difix_lines(views, r, tmp_path / "difix", ["frame_00003.jpg"], man)
    b = RE.difix_lines(views, r, tmp_path / "difix", ["frame_00003.jpg"], man, f_all=False, skip_g=False)
    assert a == b and len(a) == 4


def test_difix_lines_f_all_and_skip_g(tmp_path):
    r, man, views = _renders(tmp_path)
    lines = RE.difix_lines(views, r, tmp_path / "difix", ["frame_00003.jpg"], man, f_all=True, skip_g=True)
    assert len(lines) == 3 and all(l.count("\t") == 1 for l in lines)
    for l, v in zip(lines, views):
        st = Path(v).stem
        assert l == f"{(r / 'F' / (st + '.png')).resolve()}\t{(tmp_path / 'difix/repaintF' / (st + '.png')).resolve()}"
    both = RE.difix_lines(views, r, tmp_path / "difix", ["frame_00003.jpg"], man, f_all=True, skip_g=False)
    assert len(both) == 6 and both[:3] == RE.difix_lines(views, r, tmp_path / "difix", [], man)       # every G line first, as before
    assert not any("/G/" in l.split("\t")[0] for l in lines)


def test_difix_lines_f_all_refusals_hold_for_every_f_line(tmp_path):
    r, man, views = _renders(tmp_path)
    bad = copy.deepcopy(man)
    bad["files"]["F/frame_00005.png"] = "0" * 64                  # the LAST F line, not a sheet view
    with pytest.raises(RE.RepaintError, match="sha256"):
        RE.difix_lines(views, r, tmp_path / "d", [], bad, f_all=True, skip_g=True)
    with pytest.raises(RE.RepaintError, match="photo"):
        RE.difix_lines(views, r, tmp_path / "d", [], man, photo_dirs=[r / "F"], f_all=True, skip_g=True)
    nom = copy.deepcopy(man)
    nom["files"].pop("F/frame_00001.png")
    with pytest.raises(RE.RepaintError, match="not in the render manifest"):
        RE.difix_lines(views, r, tmp_path / "d", [], nom, f_all=True, skip_g=True)
    (r / "F/frame_00003.png").unlink()
    with pytest.raises(RE.RepaintError, match="missing render"):
        RE.difix_lines(views, r, tmp_path / "d", [], man, f_all=True, skip_g=True)
    with pytest.raises(RE.RepaintError, match="not in the render manifest"):
        RE.difix_lines(views + ["frame_00007.jpg"], r, tmp_path / "d", [], man, f_all=True, skip_g=True)


def test_difix_list_cli_flags_and_check_difix_accepts_the_list(tmp_path, capsys):
    r, man, views = _renders(tmp_path)
    _man_file(tmp_path, man)
    lp = tmp_path / "jobs.txt"
    rc = RE.main(["difix-list", "--render", str(r), "--difix-out", str(tmp_path / "difix"), "--list-out", str(lp), "--f-all", "--skip-g"])
    assert rc == 0 and len(lp.read_text().splitlines()) == 3 and "3 F" in capsys.readouterr().out
    lines = lp.read_text().splitlines()
    assert all("/difix/repaintF/" in l.split("\t")[1] for l in lines)
    lg = tmp_path / "log.json"
    lg.write_text(json.dumps(_log(lines)))
    for l in lines:
        _png(l.split("\t")[1], np.zeros((6, 8, 3), np.uint8))
    rc = RE.main(["check-difix", "--render", str(r), "--list", str(lp), "--log", str(lg), "--out", str(tmp_path / "chk.json")])
    assert rc == 0 and json.loads((tmp_path / "chk.json").read_text())["pass"] is True
    lp2 = tmp_path / "jobs_default.txt"                                   # no flags: today's list (4 lines: 3 G + 1 sheet F)
    assert RE.main(["difix-list", "--render", str(r), "--difix-out", str(tmp_path / "difix2"), "--list-out", str(lp2)]) == 0
    assert len(lp2.read_text().splitlines()) == 4
    rc = RE.main(["difix-list", "--render", str(r), "--difix-out", str(tmp_path / "difix3"), "--list-out", str(tmp_path / "j3.txt"),
                  "--f-all", "--skip-g", "--photo-dir", str(r / "F")])
    assert rc == 2 and "photo" in capsys.readouterr().out


# -- report-f on toy data -------------------------------------------------------------------------------------------------------
CUR = dict(zip(VIEWS, (22.0, 25.5, 28.0, 30.0, 32.0)))


def _fv(lb, v):
    c = CUR[v]
    return {"floor": 5.0, "N0": 6.0, "cur@s0": c, "guess": c + 0.5, "repaintF": c + 1.0, "repaintG": c + 0.3, "F1file": c + 0.004,
            "F1rs": c - 0.2}[lb]


def _toy(fn=("floor", "N0", "repaintF", "F1file", "F1rs"), fo=("floor", "N0", "cur@s0", "guess"), fr=("floor", "N0", "repaintG"), val=_fv):
    return _F(list(fn), val), _F(list(fo), val), _F(list(fr), val)


PIX = {v: {"dF": 4.0 + i, "dG": 5.0 + i, "r": 0.0} for i, v in enumerate(VIEWS)}
TOY_N = {"off": 2, "gap": 1, "on": 2}


def _rf(Fn, Fo, Fr, **kw):
    return RE.readings_f(Fn, Fo, Fr, PIX, heads=(HEAD, HEAD, HEAD), expected=TOY_N, n_boot=200, **kw)


def test_report_f_readings_on_toy_data():
    doc = _rf(*_toy())
    assert doc["known_answers"]["nulls"]["pass"] is True and doc["known_answers"]["F1file"]["pass"] is True
    assert doc["no_reading"] is None and doc["readings"] is not None
    rd = doc["readings"]
    assert abs(rd["R1"]["psnr_raw"]["gain"] - 1.0) < 1e-9 and abs(rd["R1"]["psnr_colour"]["gain"] - 1.0) < 1e-9 and rd["R1"]["psnr_raw"]["n_views"] == 2
    assert abs(rd["R2"]["psnr_raw"]["gain"] - 0.7) < 1e-9 and rd["R2"]["psnr_raw"]["n_views"] == 2
    assert abs(rd["R3"]["psnr_raw"]["gain"] - 1.0) < 1e-9 and rd["R3"]["psnr_raw"]["n_views"] == 1
    assert abs(doc["comparisons"]["F1rs - cur@s0"]["off"]["psnr_raw"]["gain"] + 0.2) < 1e-9
    assert doc["bands"]["definition"].startswith("raw")
    b = doc["bands"]["raw"]["off"]
    assert [x["name"] for x in b] == ["under 24", "24 to 27", "27 to 29", "29 to 31", "over 31"]
    assert [x["n"] for x in b] == [1, 1, 0, 0, 0]
    assert abs(b[0]["repaintF - cur@s0"]["psnr_raw"]["gain"] - 1.0) < 1e-9 and abs(b[1]["F1rs - cur@s0"]["psnr_raw"]["gain"] + 0.2) < 1e-9
    assert b[2]["repaintF - cur@s0"]["psnr_raw"]["gain"] is None
    assert [x["n"] for x in doc["bands"]["raw"]["gap"]] == [0, 0, 1, 0, 0]                  # 28.0 lies in 27 to 29
    assert "colour" in doc["bands"] and [x["n"] for x in doc["bands"]["colour"]["off"]] == [1, 1, 0, 0, 0]     # colour = raw + 1: 23 and 26.5


def test_band_edges():
    assert [RE.band_of(x) for x in (23.99, 24.0, 26.99, 27.0, 28.99, 29.0, 30.99, 31.0, 40.0)] == \
        ["under 24", "24 to 27", "24 to 27", "27 to 29", "27 to 29", "29 to 31", "29 to 31", "over 31", "over 31"]


def test_report_f_nulls_that_differ_are_reported_as_a_failure_not_passed():
    Fn, Fo, Fr = _toy()
    Fr["recs"]["frame_c.jpg"]["methods"]["N0"]["raw"]["primary"]["psnr"] += 1e-6          # the stored repaintG root's null is off
    Fr["rows"]["N0"]["frame_c.jpg"]["psnr_raw"] += 1e-6
    doc = _rf(Fn, Fo, Fr)
    assert doc["known_answers"]["nulls"]["pass"] is False and "N0" in doc["known_answers"]["nulls"]["problem"]
    assert doc["readings"] is None and "known answer" in doc["no_reading"] and doc["failed"] == ["nulls"]
    Fn, Fo, Fr = _toy()
    Fo["rows"]["floor"]["frame_a.jpg"]["psnr_raw"] += 1e-6                                   # and the J2 root's
    Fo["recs"]["frame_a.jpg"]["methods"]["floor"]["raw"]["primary"]["psnr"] += 1e-6
    assert _rf(Fn, Fo, Fr)["known_answers"]["nulls"]["pass"] is False


def test_report_f_F1file_that_is_off_is_reported_as_a_failure_not_passed():
    off = lambda lb, v: _fv(lb, v) + (0.2 if lb == "F1file" and v == "frame_b.jpg" else 0.0)
    doc = _rf(*_toy(val=off))
    assert doc["known_answers"]["nulls"]["pass"] is True and doc["known_answers"]["F1file"]["pass"] is False
    assert doc["readings"] is None and doc["failed"] == ["F1file"]
    Fn, Fo, Fr = _toy(fn=("floor", "N0", "repaintF", "F1rs"))                                 # F1file absent altogether
    doc = _rf(Fn, Fo, Fr)
    assert doc["known_answers"]["F1file"]["pass"] is False and doc["readings"] is None


def test_report_f_refuses_a_missing_view_and_a_clash():
    Fn, Fo, Fr = _toy()
    doc = RE.readings_f(Fn, Fo, Fr, PIX, heads=(HEAD, HEAD, HEAD), expected={"off": 3, "gap": 1, "on": 2}, n_boot=200)
    assert doc["readings"] is None and doc["known_answers"]["coverage"]["pass"] is False
    Fn = _F(["floor", "N0", "repaintF", "F1file", "F1rs", "repaintG"], _fv)
    doc = _rf(Fn, _toy()[1], _toy()[2])
    assert doc["known_answers"]["nulls"]["pass"] is False and doc["readings"] is None      # both calls hold repaintG: refused by the merge


def test_pixel_changes_and_per_view_table(tmp_path):
    views = list(VIEWS)
    for d, val in (("render/F", 10), ("render/G", 20), ("dF/repaintF", 14), ("dG/repaintG", 25)):
        for v in views:
            _png(tmp_path / d / f"{Path(v).stem}.png", np.full((3, 4, 3), val, np.uint8))
    pc = RE.pixel_changes(views, tmp_path / "render", tmp_path / "dF" / "repaintF", tmp_path / "dG" / "repaintG")
    assert pc["frame_a.jpg"] == {"dF": 4.0, "dG": 5.0}
    doc = _rf(*_toy())
    tsv = RE.per_view_tsv(doc["_M"], {v: dict(pc[v], r=0.0) for v in views}, doc["_bands_of"])
    lines = tsv.splitlines()
    head = lines[0].split("\t")
    assert head[:5] == ["view", "kind", "block", "band_raw", "r"] and "dF_255" in head and "dG_255" in head
    assert len(lines) == 6 and all(len(l.split("\t")) == len(head) for l in lines)
    row = dict(zip(head, lines[1].split("\t")))
    assert row["view"] == "frame_a.jpg" and row["band_raw"] == "under 24" and abs(float(row["repaintF_psnr_raw"]) - 23.0) < 1e-9


@need_j2
def test_report_f_cli_end_to_end_on_stand_in_roots(tmp_path):
    """The stored J2 root stands in for all three roots (F1file = cur@s0's own rows: the known answer passes exactly)."""
    new = _relabel_root(J2, tmp_path / "new", {"floor": "floor", "N0": "N0", "repaintF": "guess", "F1file": "cur@s0", "F1rs": "cur@s0"})
    rep = _relabel_root(J2, tmp_path / "rep", {"floor": "floor", "N0": "N0", "repaintG": "guess"})
    render, dF, dG = tmp_path / "render", tmp_path / "dF", tmp_path / "dG"
    _j2_manifest(render)
    names = [r["view"] for r in json.loads((J2 / "leave4/score/views.json").read_text())["rows"] if r["arm"] == "cur@s0"]
    assert len(names) == 398
    for v in names:
        st = Path(v).stem
        for d, val in ((render / "F", 10), (render / "G", 20), (dF / "repaintF", 13), (dG / "repaintG", 30)):
            _png(d / f"{st}.png", np.full((2, 2, 3), val, np.uint8))
    out = tmp_path / "out"
    rc = RE.main(["report-f", "--new-root", str(new), "--old-root", str(J2), "--repaintg-root", str(rep), "--fold", "leave4",
                  "--render", str(render), "--difix-f", str(dF), "--difix-g", str(dG), "--out", str(out), "--n-boot", "300"])
    assert rc == 0
    doc = json.loads((out / "readings_f.json").read_text())
    assert doc["known_answers"]["nulls"]["pass"] and doc["known_answers"]["F1file"]["pass"]
    assert doc["readings"]["R1"]["psnr_raw"]["n_views"] == 200 and doc["readings"]["R3"]["psnr_raw"]["n_views"] == 112
    assert abs(doc["readings"]["R1"]["psnr_raw"]["gain"]) < 1e-9 or doc["readings"]["R1"]["psnr_raw"]["gain"] is not None
    assert (out / "RESULT.md").is_file() and len((out / "per_view.tsv").read_text().splitlines()) == 399
    assert "AI-generated" in (out / "RESULT.md").read_text()
    rc = RE.main(["report-f", "--new-root", str(new), "--old-root", str(J2), "--repaintg-root", str(rep), "--fold", "leave4",
                  "--render", str(render), "--difix-f", str(dF), "--difix-g", str(dG), "--out", str(out), "--n-boot", "300"])
    assert rc == 2                                                      # an existing output folder is refused


# -- X42 lead ruling on F1file (only its LPIPS line missed) ---------------------------------------------------------------------
RULING = {"path": "/lane/known/lead_ruling_x42_f1file.json", "sha256": "ab" * 32}


def _lpips_miss():
    Fn, Fo, Fr = _toy()
    for v in VIEWS:
        Fn["rows"]["F1file"][v]["lpips_raw"] += 0.01                                      # the file route's LPIPS shifts; PSNR holds
    return Fn, Fo, Fr


def test_lead_ruling_absent_leaves_an_lpips_only_miss_as_no_reading():
    doc = _rf(*_lpips_miss())
    assert doc["failed"] == ["F1file"] and doc["readings"] is None and "F1file" in doc["no_reading"] and "lead_ruling" not in doc


def test_lead_ruling_with_only_the_lpips_line_missed_gives_descriptive_tables():
    doc = _rf(*_lpips_miss(), ruling=RULING)
    assert doc["failed"] == ["F1file"] and doc["known_answers"]["F1file"]["pass"] is False          # the gate stays failed
    assert "F1file" in doc["no_reading"]                                                              # and keeps saying so
    assert doc["lead_ruling"] == {"file": RULING["path"], "sha256": RULING["sha256"], "honoured": True}
    assert doc["descriptive"].startswith("DESCRIPTIVE (NO READING by the tool's rule: F1file missed its LPIPS line; lead ruling ")
    assert RULING["path"] in doc["descriptive"] and doc["readings"] is not None
    c = doc["comparisons"]
    assert abs(c["repaintF - F1file"]["off"]["psnr_raw"]["gain"] - 0.996) < 1e-9               # file against file
    assert abs(c["F1file - cur@s0"]["off"]["psnr_raw"]["gain"] - 0.004) < 1e-9 and abs(c["F1file - cur@s0"]["gap"]["lpips_raw"]["gain"] - 0.01) < 1e-9
    b = doc["bands"]["raw"]["off"][0]
    assert abs(b["repaintF - F1file"]["psnr_raw"]["gain"] - 0.996) < 1e-9 and abs(b["repaintF - cur@s0"]["psnr_raw"]["gain"] - 1.0) < 1e-9


def test_lead_ruling_is_refused_when_the_nulls_differ():
    Fn, Fo, Fr = _lpips_miss()
    Fr["recs"]["frame_c.jpg"]["methods"]["N0"]["raw"]["primary"]["psnr"] += 1e-6
    Fr["rows"]["N0"]["frame_c.jpg"]["psnr_raw"] += 1e-6
    doc = _rf(Fn, Fo, Fr, ruling=RULING)
    assert doc["readings"] is None and doc["lead_ruling"]["honoured"] is False and "nulls" in doc["failed"]


def test_lead_ruling_is_refused_when_a_psnr_line_is_missed():
    off = lambda lb, v: _fv(lb, v) + (0.2 if lb == "F1file" and v == "frame_b.jpg" else 0.0)
    doc = _rf(*_toy(val=off), ruling=RULING)
    assert doc["failed"] == ["F1file"] and doc["readings"] is None and doc["lead_ruling"]["honoured"] is False
    assert "PSNR" in doc["lead_ruling"]["reason"]


def test_lead_ruling_does_nothing_when_all_known_answers_hold():
    doc = _rf(*_toy(), ruling=RULING)
    assert doc["no_reading"] is None and doc["readings"] is not None and "descriptive" not in doc


def test_per_view_tsv_carries_F1file_columns():
    doc = _rf(*_lpips_miss(), ruling=RULING)
    head = RE.per_view_tsv(doc["_M"], PIX, doc["_bands_of"]).splitlines()[0].split("\t")
    assert all(f"F1file_{k}" in head for k in ("psnr_raw", "psnr_colour", "lpips_raw", "lpips_colour"))


@need_j2
def test_report_f_cli_lead_ruling_option(tmp_path):
    new = _relabel_root(J2, tmp_path / "new", {"floor": "floor", "N0": "N0", "repaintF": "guess", "F1file": "cur@s0", "F1rs": "cur@s0"})
    rep = _relabel_root(J2, tmp_path / "rep", {"floor": "floor", "N0": "N0", "repaintG": "guess"})
    render, dF, dG = tmp_path / "render", tmp_path / "dF", tmp_path / "dG"
    _j2_manifest(render)
    names = [r["view"] for r in json.loads((J2 / "leave4/score/views.json").read_text())["rows"] if r["arm"] == "cur@s0"]
    for dd, val in ((render / "F", 10), (render / "G", 20), (dF / "repaintF", 13), (dG / "repaintG", 30)):
        for v in names:
            _png(dd / f"{Path(v).stem}.png", np.full((3, 4, 3), val, np.uint8))
    ruling = tmp_path / "ruling.json"
    ruling.write_text(json.dumps({"x": 1}))
    args = ["report-f", "--new-root", str(new), "--old-root", str(J2), "--repaintg-root", str(rep), "--fold", "leave4",
            "--render", str(render), "--difix-f", str(dF), "--difix-g", str(dG), "--n-boot", "300"]
    out = tmp_path / "out"
    assert RE.main(args + ["--out", str(out), "--lead-ruling", str(tmp_path / "missing.json")]) == 2     # a ruling file that is not there
    out2 = tmp_path / "out2"
    assert RE.main(args + ["--out", str(out2), "--lead-ruling", str(ruling)]) == 0                       # all known answers hold: unchanged
    assert "DESCRIPTIVE" not in (out2 / "RESULT.md").read_text()
