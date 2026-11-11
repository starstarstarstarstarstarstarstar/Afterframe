"""Known answers for afterframe/eval/cand_table.py (CPU only; made-up score files in a temporary folder, the scorer's own schema)."""
import json
import re
from pathlib import Path

import pytest

from afterframe.eval import cand_table as CT
from afterframe.eval import dev_table as D

BANDS = ("band0", "band1", "band2", "band3", "band4")
REPO = Path(__file__).resolve().parents[1]


class FakeReg:
    def __init__(self, dev, val=("v_one",), seed=None):
        self._dev, self._val = list(dev), list(val)
        self._seed = list(seed) if seed is not None else list(dev)[:2]

    def dev(self): return list(self._dev)
    def val_names(self): return list(self._val)
    def kind(self, n): return "one-pass"
    def seed_scenes(self): return list(self._seed)


def score(raw, colour, refined, names=("i0.jpg", "i1.jpg"), npx=1000, lp=0.3, failed=False):
    def meth():
        d = {}
        for v, x in (("raw", raw), ("colour", colour), ("refined", refined)):
            d[v] = {b: {"psnr": x, "ssim": 0.5, "lpips": lp, "n_pixels": npx} for b in BANDS}
            d[v]["primary"] = {"psnr": x, "ssim": 0.5, "lpips": lp, "n_pixels": npx}
        return d
    imgs = [{"image": n, "counted": list(BANDS) + ["primary"], "frac": {}, "methods": {"a1": meth()}, "unobserved": {}} for n in names]
    return {"meta": {"split_info": {"rule": "x"}, "a1_failed": failed, "n_test": len(names), "git": "g"}, "images": imgs}


def put(root, out, data):
    d = Path(root) / out
    d.mkdir(parents=True, exist_ok=True)
    (d / "scores.json").write_text(json.dumps(data))


def world(root, scenes, a1=(20.0, 20.0, 20.6), cand=None, seeds=(-0.1, 0.0, 0.1), cand_variants=(("A5", "a5_capped"),),
          pending=(), a1_seed_scenes=None, record=None, names=None, extra_cand_rows=()):
    """A1 files for every scene/arm (+ seeds 1,2 for the seed scenes), candidate files per `cand(scene, arm) -> score dict`."""
    root = Path(root)
    arows, crows = [], []
    sd_sc = FakeReg(scenes)._seed if a1_seed_scenes is None else a1_seed_scenes
    for s in scenes:
        for arm, split in (("on_path", "every8"), ("off_path", "sector")):
            out = f"runs/a1/{s}/{split}/seed0"
            arows.append(f"{s}\t{arm}\t0\t{out}\tA1{s}{arm}\t0")
            put(root, out, score(*a1, **({"names": names} if names else {})))
            if arm == "off_path" and s in sd_sc:
                for k, sd in ((1, seeds[0]), (2, seeds[2])):
                    o2 = f"runs/a1/{s}/{split}/seed{k}"
                    arows.append(f"{s}\t{arm}\t{k}\t{o2}\tA1{s}{k}\t0")
                    put(root, o2, score(a1[0] + sd, a1[1] + sd, a1[2] + sd))
                # seed 0 value must be the middle of the three: shift it to a1 + seeds[1]
            for cand, variant in cand_variants:
                out = f"runs/{cand.lower()}/{s}/{variant}/{split}/seed0"
                role = "entrant" if variant == CT.ENTRANTS[cand] else "ablation"
                crows.append(f"{cand}\t{variant}\t{role}\t{s}\t{arm}\t0\t{out}\tJ{cand}{variant}{s}{arm}")
                if (cand, variant, s, arm) in pending:
                    continue
                d = cand(s, arm, variant) if callable(cand) else None
    return arows, crows


# A simpler, explicit builder for the tests below ---------------------------------------------------------------------------
def make(root, scenes, a1, cand_fn, cand_variants=(("A5", "a5_capped"),), pending=(), seed_sd=0.1, records=None, names=None,
         a1_names=None):
    root = Path(root)
    arows, crows = [], []
    seed_scenes = FakeReg(scenes)._seed
    for s in scenes:
        for arm, split in (("on_path", "every8"), ("off_path", "sector")):
            out = f"runs/a1/{s}/{split}/seed0"
            arows.append(f"{s}\t{arm}\t0\t{out}\tA1{s}{arm}\t0")
            put(root, out, score(*a1, names=a1_names or names or ("i0.jpg", "i1.jpg")))
            if arm == "off_path" and s in seed_scenes:
                for k, sd in ((1, -seed_sd), (2, seed_sd)):
                    o2 = f"runs/a1/{s}/{split}/seed{k}"
                    arows.append(f"{s}\t{arm}\t{k}\t{o2}\tA1{s}{k}\t0")
                    put(root, o2, score(*(x + sd for x in a1)))
            for cand, variant in cand_variants:
                out = f"runs/{cand.lower()}/{s}/{variant}/{split}/seed0"
                role = "entrant" if variant == CT.ENTRANTS[cand] else "ablation"
                crows.append(f"{cand}\t{variant}\t{role}\t{s}\t{arm}\t0\t{out}\tJ{cand}{variant}{s}{arm}")
                if (cand, variant, s, arm) in pending:
                    continue
                d = cand_fn(cand, variant, s, arm)
                if d is not None:
                    put(root, out, d)
    (root / "a1.tsv").write_text("\n".join(arows) + "\n")
    (root / "cand.tsv").write_text("\n".join(crows) + "\n")
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs/PREREG.md").write_text("# x\n\n**Status: DRAFT — not frozen.** x\n")
    for name, reaches in (records or {}).items():
        p = root / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps({"reaches": reaches}))
    return root


def run(root, scenes, which="DEV", reg=None):
    return CT.build("cand.tsv", "a1.tsv", root, reg or FakeReg(scenes), which)


def row(t, cand, variant):
    return next(r for r in t["rows"] if r["candidate"] == cand and r["variant"] == variant)


SC8 = [f"s{i}" for i in range(8)]
A1 = (20.0, 20.0, 20.6)          # raw, colour, refined
A5REC = {"runs/a5/nudge.json": False}


# ------------------------------------------------------------------------------------------------ the entrant constant
def test_entrant_constant_matches_prereg_text():
    text = (REPO / "docs/PREREG.md").read_text()
    sec = text.split("## 13.")[1].split("## 14.")[0]
    found = {}
    for m in re.finditer(r"^- (A\d) = (`([a-z0-9_]+)`|its one chain)", sec, re.M):
        found[m.group(1)] = m.group(3) if m.group(3) else "chain"
    assert found == CT.ENTRANTS
    # the variants the text names as ablations are not entrants
    for ab in ("mcmc", "aa", "exposure", "full", "a1_prune3", "a5"):
        assert ab not in CT.ENTRANTS.values()


# ------------------------------------------------------------------------------------------------ Part A
def test_parse_three_layouts(tmp_path):
    (tmp_path / "a2.tsv").write_text("mcmc\tsector\truns/a2/garden/mcmc/sector/seed0\tID1\nfull_prune3\tevery8\truns/a2/garden/full_prune3/every8/seed0\tID2\n")
    (tmp_path / "a3.tsv").write_text("kind\tsplit\tpath\tid\ninfer_full161\tsector\truns/a3/garden/full/ff_all.npz\tX\n"
                                     "b1_gate_full\tsector\truns/a3/garden/b1_full.json (by hand)\t-\n"
                                     "chain\tsector\truns/a3/garden/sector/seed0 (last line: A3 DONE sector)\tID3\n")
    (tmp_path / "a5.tsv").write_text("a5\tsector\truns/a5/garden/a5/sector/seed0\tID4\na5_capped\tevery8\truns/a5/garden/a5_capped/every8/seed0\tID5\n")
    a2, a3, a5 = (CT.parse_jobs(c, tmp_path / f"{c.lower()}.tsv") for c in ("A2", "A3", "A5"))
    assert [(r["variant"], r["role"], r["arm"]) for r in a2] == [("mcmc", "ablation", "off_path"), ("full_prune3", "entrant", "on_path")]
    assert len(a3) == 1 and a3[0]["variant"] == "chain" and a3[0]["role"] == "entrant" and a3[0]["scene"] == "garden"
    assert [(r["variant"], r["role"]) for r in a5] == [("a5", "ablation"), ("a5_capped", "entrant")]


def test_out_dir_outside_candidate_tree_refused(tmp_path):
    (tmp_path / "a2.tsv").write_text("mcmc\tsector\truns/a1/garden/sector/seed0\tID1\n")
    with pytest.raises(CT.CandRefusal):
        CT.parse_jobs("A2", tmp_path / "a2.tsv")
    (tmp_path / "a5.tsv").write_text("a5\tsector\truns/a5/../a1/garden/sector/seed0\tID1\n")
    with pytest.raises(CT.CandRefusal):
        CT.parse_jobs("A5", tmp_path / "a5.tsv")


# ------------------------------------------------------------------------------------------------ Part E known answers
def test_K1_same_numbers_other_folder_no_difference(tmp_path):
    cf = lambda c, v, s, a: score(*A1, names=("i0.jpg", "i1.jpg"))
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: {**score(*A1), "meta": {**score(*A1)["meta"], "git": "OTHER", "steps": 5}}, records=A5REC)
    t = run(d, SC8)
    r = row(t, "A5", "a5_capped")
    assert r["gain_db"] == pytest.approx(0.0, abs=1e-12)
    assert r["label"] == "no difference"
    assert CT.printed_label(t, r["label"]) == "DEV rehearsal: no difference"


def test_K2_eight_scenes_better_seven_underpowered(tmp_path):
    for n, want in ((8, "better"), (7, "underpowered: candidate ahead")):
        sc = SC8[:n]
        d = make(tmp_path / f"n{n}", sc, A1, lambda c, v, s, a: score(A1[0] + 1, A1[1] + 1, A1[2] + 1), records=A5REC)
        t = run(d, sc)
        r = row(t, "A5", "a5_capped")
        assert t["sigma"] == pytest.approx(0.1)
        assert r["gain_db"] == pytest.approx(1.0) and r["label"] == want
        assert CT.printed_label(t, r["label"]) == f"DEV rehearsal: {want}"


def test_K3_colour_against_colour_prints_zero_not_minus_point_six(tmp_path):
    # candidate without camera steps: its colour equals A1's colour; A1's refined = colour + 0.6
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: score(19.0, 20.0, 20.0), records=A5REC)
    r = row(run(d, SC8), "A5", "a5_capped")
    assert r["variant_used"] == "colour" and r["why_variant"].startswith("compared without camera steps")
    assert r["gain_db"] == pytest.approx(0.0, abs=1e-12)
    # the wrong way round (refined against refined for the same files) would be -0.60: assert it is what we did NOT print
    wrong = 20.0 - 20.6
    assert wrong == pytest.approx(-0.6) and r["gain_db"] != pytest.approx(wrong)
    assert r["shows"]["raw"]["cand_primary"] == pytest.approx(19.0) and r["shows"]["raw"]["a1_primary"] == pytest.approx(20.0)
    assert r["shows"]["colour"]["cand_primary"] == pytest.approx(20.0)


def test_K3b_no_record_is_never_read_as_reaches(tmp_path):
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: score(19.0, 20.0, 20.0), records={})           # no nudge.json at all
    r = row(run(d, SC8), "A5", "a5_capped")
    assert r["variant_used"] == "colour" and "pending" in r["why_variant"]
    d2 = make(tmp_path / "b", SC8, A1, lambda c, v, s, a: score(19.0, 20.0, 20.0), records={"runs/a5/nudge.json": True})
    r2 = row(run(d2, SC8), "A5", "a5_capped")
    assert r2["variant_used"] == "refined" and r2["gain_db"] == pytest.approx(-0.6)
    d3 = make(tmp_path / "c", SC8, A1, lambda c, v, s, a: score(19.0, 20.0, 20.0), records={"runs/a5/nudge.json": True, "runs/cand/nudge_classic.json": False})
    r3 = row(run(d3, SC8), "A5", "a5_capped")
    assert r3["variant_used"] == "colour"          # A1's own mode failed the check: every row is without camera steps


def test_K4_one_scene_pending_is_incomplete_no_label(tmp_path):
    d = make(tmp_path, SC8[:7], A1, lambda c, v, s, a: score(A1[0] + 2, A1[1] + 2, A1[2] + 2), records=A5REC,
             pending={("A5", "a5_capped", "s6", "off_path")})
    r = row(run(d, SC8[:7]), "A5", "a5_capped")
    assert r["status"] == "incomplete: 6 of 7 scenes" and r["label"] is None
    assert r["gain_db"] == pytest.approx(2.0)          # the six scenes' number is shown as a number, never as a label


def test_K4b_job_failed_in_queue_is_incomplete_floor_not_scored(tmp_path):
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: score(A1[0] + 2, A1[1] + 2, A1[2] + 2), records=A5REC,
             pending={("A5", "a5_capped", "s3", "off_path")})
    (d / "runs/queue/failed").mkdir(parents=True)
    (d / "runs/queue/failed/JA5a5_cappeds3off_path.json").write_text("{}")
    t = run(d, SC8)
    r = row(t, "A5", "a5_capped")
    assert r["status"] == "incomplete: 7 of 8 scenes" and r["label"] is None
    assert "job_failed" in r["scenes"]["s3"]["why"]


def test_R4_failed_candidate_file_counts_as_floor_scene(tmp_path):
    def cf(c, v, s, a):
        return score(10.0, 10.0, 10.0, failed=True) if s == "s2" else score(A1[0] + 1, A1[1] + 1, A1[2] + 1)
    d = make(tmp_path, SC8, A1, cf, records=A5REC)
    t = run(d, SC8)
    r = row(t, "A5", "a5_capped")
    assert r["scenes"]["s2"]["state"] == "failed -> floor" and r["n_ok"] == 8 and r["failed_floor"] == ["s2"]
    assert t["eligibility"]["A5"]["finished"] is False


def test_K5_ablation_ahead_of_entrant_entrant_label_stands(tmp_path):
    def cf(c, v, s, a):
        g = 2.0 if v == "a5" else 0.0
        d = score(A1[0] + g, A1[1] + g, A1[2] + g)
        d["meta"]["git"] = "other"
        return d
    d = make(tmp_path, SC8, A1, cf, cand_variants=(("A5", "a5_capped"), ("A5", "a5")), records=A5REC)
    t = run(d, SC8)
    e, ab = row(t, "A5", "a5_capped"), row(t, "A5", "a5")
    assert e["label"] == "no difference" and ab["label"] is None and ab["status"] == "ablation - no label"
    assert ab["gain_db"] == pytest.approx(2.0)
    assert ab["ahead_note"] == "ablation `a5` is ahead of the entrant by 2.00 dB; the entrant's label stands"
    page = CT.render_page(t)
    assert "the entrant's label stands" in page and "ablation - no label" in page


def test_ablation_with_one_arm_shows_primary_only_never_a_label(tmp_path):
    def cf(c, v, s, a):
        if v == "mcmc" and a == "on_path":
            return None
        return score(A1[0] + 1, A1[1] + 1, A1[2] + 1)
    d = make(tmp_path, SC8, A1, cf, cand_variants=(("A2", "full_prune3"), ("A2", "mcmc")),
             records={"runs/cand/nudge_antialiased.json": True, "runs/cand/nudge_classic.json": True})
    ab = row(run(d, SC8), "A2", "mcmc")
    assert ab["label"] is None and ab["gain_db"] == pytest.approx(1.0) and ab["n_ok"] == 0


def test_K6_non_dev_row_exit_2_and_never_opened(tmp_path, monkeypatch):
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: score(*A1), records=A5REC)
    with open(d / "cand.tsv", "a") as f:
        f.write("A5\ta5_capped\tentrant\tv_one\toff_path\t0\truns/a5/v_one/a5_capped/sector/seed0\tJX\n")
    touched = []
    real_e, real_r = D._exists, D._read

    def guard(real):
        def f(p):
            if "v_one" in str(p):
                touched.append(str(p))
                raise AssertionError(f"opened {p}")
            return real(p)
        return f
    monkeypatch.setattr(D, "_exists", guard(real_e))
    monkeypatch.setattr(D, "_read", guard(real_r))
    with pytest.raises(D.DevTableRefusal, match="v_one"):
        run(d, SC8)
    assert touched == []
    rc = CT.main(["table", "--root", str(d), "--manifest", "cand.tsv", "--a1-manifest", "a1.tsv", "--out", "o", "--page", "p.md"], FakeReg(SC8))
    assert rc == 2 and touched == []
    # a pool name is refused in the same way
    with open(d / "cand.tsv", "a") as f:
        f.write("A5\ta5_capped\tentrant\tflowers\toff_path\t0\truns/a5/flowers/a5_capped/sector/seed0\tJY\n")
    assert CT.main(["table", "--root", str(d), "--manifest", "cand.tsv", "--a1-manifest", "a1.tsv", "--out", "o", "--page", "p.md"], FakeReg(SC8)) == 2


def test_K7_different_test_lists_refused_by_R1(tmp_path):
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: score(*A1, names=("i0.jpg", "OTHER.jpg")), records=A5REC)
    r = row(run(d, SC8), "A5", "a5_capped")
    assert all(x["state"] == "not the same test set" for x in r["scenes"].values())
    assert r["label"] is None and r["gain_db"] is None and r["status"] == "incomplete: 0 of 8 scenes"
    d2 = make(tmp_path / "o", SC8, A1, lambda c, v, s, a: score(*A1, names=("i1.jpg", "i0.jpg")), records=A5REC)      # same photos, other order
    assert row(run(d2, SC8), "A5", "a5_capped")["scenes"]["s0"]["state"] == "not the same test set"
    d3 = make(tmp_path / "p", SC8, A1, lambda c, v, s, a: score(*A1, npx=999), records=A5REC)                        # other pixel counts
    assert "pixel counts" in row(run(d3, SC8), "A5", "a5_capped")["scenes"]["s0"]["why"]


def test_R2_candidate_file_is_A1s_file_exit_3(tmp_path):
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: score(*A1), records=A5REC)
    # (a) the candidate row points at A1's own folder
    rows = []
    for ln in (d / "cand.tsv").read_text().splitlines():
        p = ln.split("\t")
        p[6] = f"runs/a5/../a5/{p[3]}/x"           # stays under runs/a5 ...
        rows.append("\t".join(p))
    # a byte-identical copy in the candidate folder
    for s in SC8:
        for arm, split in (("on_path", "every8"), ("off_path", "sector")):
            src = d / f"runs/a1/{s}/{split}/seed0/scores.json"
            dst = d / f"runs/a5/{s}/a5_capped/{split}/seed0/scores.json"
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
    with pytest.raises(CT.CandIsA1):
        run(d, SC8)
    assert CT.main(["table", "--root", str(d), "--manifest", "cand.tsv", "--a1-manifest", "a1.tsv", "--out", "o", "--page", "p.md"], FakeReg(SC8)) == 3


def test_R3_candidate_slot_not_baselines_slot(tmp_path):
    # the candidate's model sits under "a1" in ITS file: reading A1 from the candidate's file would print 0.00. The table must not.
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: score(A1[0] + 1, A1[1] + 1, A1[2] + 1), records=A5REC)
    r = row(run(d, SC8), "A5", "a5_capped")
    assert r["gain_db"] == pytest.approx(1.0)


def test_R6_without_seed_block_no_label(tmp_path):
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: score(A1[0] + 1, A1[1] + 1, A1[2] + 1), records=A5REC)
    t = CT.build("cand.tsv", "a1.tsv", d, FakeReg(SC8, seed=[]), "DEV")        # no seed scenes -> no sigma... seed_block of 0 scenes
    assert t["sigma"] is None or t["seed_block"]["total"] == 0
    # remove one seed file: partial seeds -> sigma None -> 'needs S4'
    (d / "runs/a1/s0/sector/seed2/scores.json").unlink()
    t = run(d, SC8)
    assert t["sigma"] is None and row(t, "A5", "a5_capped")["status"] == "needs S4" and row(t, "A5", "a5_capped")["label"] is None


def test_R7_val_refused_unless_frozen_tested_in_temp_tree(tmp_path):
    d = make(tmp_path, SC8, A1, lambda c, v, s, a: score(*A1), records=A5REC)
    assert CT.main(["table", "--set", "VAL", "--root", str(d), "--manifest", "cand.tsv", "--a1-manifest", "a1.tsv", "--out", "o", "--page", "p.md"],
                   FakeReg(SC8)) == 5
    # DRAFT does not pass, FROZEN does (then DEV rows are 'another set' -> exit 2 before any open)
    (d / "docs/PREREG.md").write_text("# x\n\n**Status: FROZEN 2026-12-01.** x\n")
    assert CT.prereg_frozen(d)
    assert CT.main(["table", "--set", "VAL", "--root", str(d), "--manifest", "cand.tsv", "--a1-manifest", "a1.tsv", "--out", "o", "--page", "p.md"],
                   FakeReg(SC8)) == 2
    assert CT.main(["table", "--set", "TEST", "--root", str(d), "--manifest", "cand.tsv", "--a1-manifest", "a1.tsv"], FakeReg(SC8)) == 2


# ------------------------------------------------------------------------------------------------ Part D: choose
def E(c, label, lower): return {"candidate": c, "label": label, "lower": lower}
OK = {"finished": True, "minutes": 30.0, "fps": 90.0, "commercial": True}
BETTER, UP = "better", "underpowered: candidate ahead"


def test_choose_two_ahead_higher_lower_bound_wins_not_higher_mean():
    r = CT.choose([E("A2", BETTER, 0.6), E("A5", BETTER, 0.9)], {"A2": OK, "A5": OK})     # A2 may have the higher mean; the rule looks at lower
    assert r["chosen"] == "A5" and r["label"] == BETTER


def test_choose_61_minutes_out():
    r = CT.choose([E("A2", BETTER, 0.9), E("A5", UP, 0.6)], {"A2": {**OK, "minutes": 61.0}, "A5": OK})
    assert r["chosen"] == "A5"
    assert "out" in next(x for x in r["rows"] if x["candidate"] == "A2")["outcome"]
    assert CT.choose([E("A2", BETTER, 0.9)], {"A2": {**OK, "minutes": 61.0}})["chosen"] == "A1"


def test_choose_one_floor_scene_out():
    r = CT.choose([E("A2", BETTER, 0.9)], {"A2": {**OK, "finished": False}})
    assert r["chosen"] == "A1" and r["sentence"] == "A1 plus the honesty layer ships"


def test_choose_no_frame_rate_is_undecided_and_picks_nobody_past_it():
    r = CT.choose([E("A2", BETTER, 0.9), E("A5", BETTER, 0.6)], {"A2": {**OK, "fps": None}, "A5": OK})
    assert r["chosen"] is None and r["sentence"].startswith("undecided: A2 needs") and "60" in r["sentence"]
    # a failure elsewhere beats unknown: A2 is out for 61 minutes, so its missing frame rate no longer matters
    r2 = CT.choose([E("A2", BETTER, 0.9), E("A5", BETTER, 0.6)], {"A2": {**OK, "fps": None, "minutes": 61.0}, "A5": OK})
    assert r2["chosen"] == "A5"


def test_choose_mixed_not_chosen():
    r = CT.choose([E("A2", "mixed (on-path guard)", 0.9), E("A5", "underpowered: mixed (LPIPS guard)", 0.9)], {"A2": OK, "A5": OK})
    assert r["chosen"] == "A1"


def test_choose_none_ahead_a1_ships():
    r = CT.choose([E("A2", "no difference", None), E("A3", "worse", None), E("A5", None, None)], {})
    assert r["chosen"] == "A1" and r["sentence"] == "A1 plus the honesty layer ships"


def test_choose_tie_equal_minutes_goes_to_the_lower_candidate_number():
    # PREREG section 13 tie rule (step 51). Before that rule existed this case was "undecided"; both entrants have 30.0 minutes.
    r = CT.choose([E("A2", BETTER, 0.75), E("A3", UP, 0.75), E("A5", BETTER, 0.1)], {"A2": OK, "A3": OK, "A5": OK})
    assert r["chosen"] == "A2" and "tie" in r


def test_gpu_minutes_from_ledger_and_unknown(tmp_path):
    led = tmp_path / "l.jsonl"
    led.write_text("\n".join(json.dumps(x) for x in [
        {"event": "end", "id": "F1", "exit_code": 0, "wall_s": 1800.0}, {"event": "end", "id": "P1", "exit_code": 0, "wall_s": 600.0},
        {"event": "end", "id": "F2", "exit_code": 0, "wall_s": 3000.0}, {"event": "end", "id": "P2", "exit_code": 0, "wall_s": 900.0}]))
    rows = [{"candidate": "A2", "variant": v, "scene": "g", "arm": a, "job": j} for v, a, j in
            (("full", "on_path", "F1"), ("full_prune3", "on_path", "P1"), ("full", "off_path", "F2"), ("full_prune3", "off_path", "P2"))]
    assert CT.gpu_minutes("A2", "full_prune3", "g", rows, led) == pytest.approx(65.0)       # max(40, 65)
    assert CT.gpu_minutes("A2", "full_prune3", "g", rows, tmp_path / "none.jsonl") is None


def test_camera_record_states(tmp_path):
    assert CT.camera_record("A2", "full_prune3", tmp_path)["state"] == "pending"
    (tmp_path / "runs/cand").mkdir(parents=True)
    (tmp_path / "runs/cand/nudge_antialiased.json").write_text(json.dumps({"reaches": True}))
    assert CT.camera_record("A2", "full_prune3", tmp_path)["state"] == "reaches"
    assert CT.camera_record("A2", "mcmc", tmp_path)["state"] == "pending"          # classic: no record
