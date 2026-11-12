"""Step 52c: `afterframe.sealed.score_file` (scores.json files -> the TEST table's score.json) on MADE-UP scores only.
Known answers K1-K8 of the brief (K9-K11 are in tests/test_sealed_gates.py, the driver rehearsal)."""
from __future__ import annotations

import copy
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from afterframe.eval import curves as C
from afterframe.sealed import score_file as SF
from afterframe.sealed import table as T
from tests.test_sealed_table import make_run

REPO = Path(__file__).resolve().parents[1]
SLOTS = ("floor", "N0", "N1", "N1x4", "a1")
BASE = {"floor": 10.0, "N0": 12.0, "N1": 14.0, "N1x4": 16.0, "a1": 20.0}
MASKS = C.MASK_ORDER


def scores(arm, n=4, name="sceneX", psnr=None, absent=(), lp=None, npix=1000):
    """A made-up scores.json. psnr(slot, mask, i) -> refined PSNR (colour = +5, raw = +10, to show which one is read); `absent` =
    {(i, mask)}: image i does not count in that mask (its record has no entry, as run_scene writes it)."""
    psnr = psnr or (lambda slot, mk, i: BASE[slot] + MASKS.index(mk) * 0.5 + i)
    lp = lp or (lambda slot, mk, i: 0.5 - 0.01 * i)
    imgs = []
    for i in range(n):
        counted = [mk for mk in MASKS if (i, mk) not in absent]
        meth = {}
        for slot in SLOTS:
            meth[slot] = {}
            for var, add in (("refined", 0.0), ("colour", 5.0), ("raw", 10.0)):
                meth[slot][var] = {mk: {"psnr": psnr(slot, mk, i) + add, "ssim": 0.5, "lpips": lp(slot, mk, i), "n_pixels": npix + 10 * i}
                                   for mk in counted}
        imgs.append({"image": f"img{i:02d}.jpg", "counted": counted, "methods": meth})
    return {"meta": {"name": name, "arm": arm}, "images": imgs}


def pair(**kw):
    return scores("off_path", **kw), scores("on_path", **kw)


def conv(nulls, **methods):
    """seed 0 of every method, unwrapped from {"seeds": {"0": block}} so the block assertions below read as before."""
    out = SF.convert(nulls, [(k, "0", v[0], v[1]) for k, v in methods.items()])
    return {k: (v["seeds"]["0"] if "seeds" in v else v) for k, v in out.items()}


def write(tmp, name, d):
    p = Path(tmp) / name
    p.write_text(json.dumps(d))
    return str(p)


def refused(nulls, where=None, **methods):
    with pytest.raises(SF.Refusal) as e:
        conv(nulls, **methods)
    if where:
        assert where in e.value.line, e.value.line
    return e.value


# ------------------------------------------------------------------------------------------------ K1 K2 K3 K4
def test_k1_scene_value_over_counting_images_only():
    fn = lambda slot, mk, i: [20.0, 22.0, 24.0, 99.0][i] if slot == "a1" else BASE[slot]
    lpf = lambda slot, mk, i: [0.1, 0.2, 0.3, 0.9][i]
    kw = dict(psnr=fn, lp=lpf, absent={(3, "primary")})
    out = conv(pair(**kw), A1=pair(**kw))
    p = out["A1"]["off_path"]["primary"]
    assert p == {"psnr": 22.0, "lpips": pytest.approx(0.2), "n_images": 3}
    assert out["A1"]["off_path"]["band0"]["n_images"] == 4              # the fourth image does count elsewhere
    assert out["A1"]["off_path"]["band0"]["psnr"] == pytest.approx((20 + 22 + 24 + 99) / 4 if False else (20 + 22 + 24 + 60) / 4)
    on = scores("on_path", psnr=lambda s, m, i: 30.0 + i, lp=lambda s, m, i: 0.4)
    out = conv((scores("off_path", **kw), on), A1=(scores("off_path", **kw), on))
    assert out["A1"]["on_path"] == {"band0": {"psnr": 31.5, "lpips": pytest.approx(0.4), "n_images": 4}}   # from the ON file only
    assert set(out["A1"]["off_path"]) == set(MASKS)


def test_k2_per_image_cap_before_the_mean():
    fn = lambda slot, mk, i: [75.0, 20.0][i] if slot == "a1" else BASE[slot]
    pr = pair(n=2, psnr=fn)
    assert conv(pr, A1=pr)["A1"]["off_path"]["primary"]["psnr"] == 40.0


def test_k3_the_variant_is_refined_and_there_is_no_option():
    pr = pair()
    out = conv(pr, A1=pr)
    assert out["A1"]["off_path"]["primary"]["psnr"] == pytest.approx(sum(20.0 + 2.5 + i for i in range(4)) / 4)   # not +5, not +10
    r = subprocess.run([sys.executable, "-m", "afterframe.sealed.score_file", "--variant", "colour"], capture_output=True, text=True, cwd=REPO,
                       env={"PYTHONPATH": str(REPO), "PATH": "/usr/bin:/bin"})
    assert r.returncode == 2


def test_k4_nulls_come_from_the_nulls_files_and_a_method_reads_slot_a1():
    nulls = pair()
    other = pair(psnr=lambda slot, mk, i: BASE[slot] + (1.0 if slot == "floor" else 3.0) + MASKS.index(mk) * 0.5 + i)    # its own floor: +1 dB
    out = conv(nulls, A1=nulls, A2=other)
    assert out["floor"]["off_path"]["primary"]["psnr"] == pytest.approx(10.0 + 2.5 + 1.5)
    assert out["A2"]["off_path"]["primary"]["psnr"] == pytest.approx(23.0 + 2.5 + 1.5)       # a1 + 3, not its floor
    assert set(out) == {"floor", "N0", "N1", "N1x4", "A1", "A2"}
    assert out["N0"]["on_path"]["band0"]["psnr"] == pytest.approx(12.0 + 1.5)


# ------------------------------------------------------------------------------------------------ K5 the hole
def test_k5_a_hole_is_passed_through_and_the_table_refuses_it():
    allabs = {(i, "primary") for i in range(4)}
    pr = (scores("off_path", absent=allabs), scores("on_path", absent=allabs))
    out = conv(pr, A1=pr)
    hole = {"psnr": None, "lpips": None, "n_images": 0}
    for name in ("floor", "N0", "N1", "N1x4", "A1"):
        assert out[name]["off_path"]["primary"] == hole
        assert out[name]["off_path"]["band0"]["n_images"] == 4
    onabs = {(i, "band0") for i in range(4)}
    on = scores("on_path", absent=onabs)
    out = conv((pr[0], on), A1=(pr[0], on))
    assert out["A1"]["on_path"]["band0"] == hole
    out = SF.convert((pr[0], on), [("A1", "0", pr[0], on)])
    T.check_scene_score(out, "x")                              # step 59b, by design: an all-n_images-0 entry is a wholly absent number, not a refusal
    bad = copy.deepcopy(out)
    bad["A1"]["seeds"]["0"]["off_path"]["primary"] = {"psnr": None, "lpips": None, "n_images": 4}    # a hole with counting images behind it
    with pytest.raises(T.Refusal) as e:
        T.check_scene_score(bad, "x")
    assert "hole" in e.value.line or "null" in e.value.line, e.value.line


def test_k5b_a_hole_in_one_slot_is_not_filled_from_the_floor_or_from_zero():
    off = scores("off_path")
    for r in off["images"]:
        del r["methods"]["a1"]["refined"]["primary"]          # a1 has no primary number although the photo counts in it
    on = scores("on_path")
    out = conv((off, on), A1=(off, on))
    assert out["A1"]["off_path"]["primary"] == {"psnr": None, "lpips": None, "n_images": 0}
    assert out["floor"]["off_path"]["primary"]["n_images"] == 4 and out["floor"]["off_path"]["primary"]["psnr"] is not None


# ------------------------------------------------------------------------------------------------ K6 refusals
def test_k6_each_refusal(tmp_path):
    pr = pair()

    def bad_off(**kw):
        return scores("off_path", **kw)

    refused(pr, "A2 off_path", A2=(scores("on_path"), pr[1]))                                # a method's OFF file is an on_path file
    refused(pr, "A2 on_path", A2=(pr[0], scores("off_path")))
    refused((scores("on_path"), pr[1]), "nulls off_path", A1=pr)
    refused((pr[0], scores("off_path")), "nulls on_path", A1=pr)
    refused(pr, "A2 off_path", A2=(scores("off_path", name="other"), pr[1]))                 # meta.name differs
    d = copy.deepcopy(pr[0]); d["images"] = []
    refused(pr, "A2 off_path", A2=(d, pr[1]))
    d = copy.deepcopy(pr[0]); d["images"][1]["methods"]["a1"]["refined"]["primary"]["psnr"] = float("nan")
    refused(pr, "A2 off_path", A2=(d, pr[1]))
    d = copy.deepcopy(pr[1]); d["images"][2]["methods"]["a1"]["refined"]["band0"]["lpips"] = float("inf")
    refused(pr, "A2 on_path", A2=(pr[0], d))
    d = copy.deepcopy(pr[0]); d["images"][0]["image"] = "other.jpg"                      # test set: a name
    refused(pr, "A2 off_path", A2=(d, pr[1]))
    d = copy.deepcopy(pr[0]); d["images"][0], d["images"][1] = d["images"][1], d["images"][0]    # an order
    refused(pr, "not the same test set", A2=(d, pr[1]))
    d = copy.deepcopy(pr[0]); d["images"][0]["counted"] = ["band0"]                      # what a photo counts in
    refused(pr, "not the same test set", A2=(d, pr[1]))
    d = copy.deepcopy(pr[0])
    for s in ("floor",):
        d["images"][2]["methods"][s]["refined"]["primary"]["n_pixels"] += 1             # a pixel count in slot floor
    refused(pr, "not the same test set", A2=(d, pr[1]))
    a2 = pair(psnr=lambda s, m, i: BASE[s] + 3 + i)
    refused(pr, "identical", A1=a2, A2=copy.deepcopy(a2))                               # a copy of another method's file
    refused(pr, "A1 off_path", A1=(scores("off_path", n=3), pr[1]))
    for bad in ("floor", "N0", "N1", "N1x4", "A 2", "A/2", "A:2", "", "A\t2"):
        with pytest.raises(SF.Refusal):
            SF.convert(pr, [(bad, "0", pr[0], pr[1])])
    with pytest.raises(SF.Refusal):
        SF.convert(pr, [("A1", "0", pr[0], pr[1]), ("A1", "0", a2[0], a2[1])])
    with pytest.raises(SF.Refusal):
        SF.convert(pr, [])


def cli(tmp, *args):
    return subprocess.run([sys.executable, "-m", "afterframe.sealed.score_file", *args], capture_output=True, text=True, cwd=REPO,
                          env={"PYTHONPATH": str(REPO), "PATH": "/usr/bin:/bin"})


def test_k6_files_refusals_exit_3_name_the_file_and_leave_nothing(tmp_path):
    pr = pair()
    f_off, f_on = write(tmp_path, "off.json", pr[0]), write(tmp_path, "on.json", pr[1])
    bad = tmp_path / "notjson.json"; bad.write_text("{nope")
    out = tmp_path / "score.json"
    cases = [(["--nulls", f_off, f_on, "--method", "A1", "0", str(bad), f_on], str(bad)),
             (["--nulls", f_off, f_on, "--method", "A1", "0", str(tmp_path / "missing.json"), f_on], "missing.json"),
             (["--nulls", f_on, f_off, "--method", "A1", "0", f_off, f_on], f_on),           # the arms are the wrong way round
             (["--nulls", f_off, f_on, "--method", "floor", "0", f_off, f_on], "--method floor"),
             (["--nulls", f_off, f_on, "--method", "A1", "0", f_off, f_on, "--method", "A1", "0", f_off, f_on], "--method")]
    for args, name in cases:
        r = cli(tmp_path, *args, "--out", str(out))
        assert r.returncode == 3 and r.stderr.startswith("REFUSED: ") and name in r.stderr, (args, r.stderr)
        assert sorted(p.name for p in tmp_path.iterdir()) == sorted(["off.json", "on.json", "notjson.json"]), "a file was left behind"
    r = cli(tmp_path, "--nulls", f_off, f_on, "--method", "A1", "0", f_off, f_on, "--out", str(tmp_path / "nodir" / "score.json"))
    assert r.returncode == 3 and "nodir" in r.stderr
    for usage in (["--nulls", f_off], ["--method", "A1", "0", f_off, f_on, "--out", str(out)], ["--nulls", f_off, f_on, "--out", str(out)],
                  ["--nulls", f_off, f_on, "--method", "A1", f_off, f_on, "--out", str(out)],            # the old three-value form
                  ["--nulls", f_off, f_on, "--method", "A1", "3", f_off, f_on, "--out", str(out)],       # a seed outside 0 1 2
                  ["--nulls", f_off, f_on, "--method", "A1", "00", f_off, f_on, "--out", str(out)]):
        assert cli(tmp_path, *usage).returncode == 2
    assert not out.exists()


# ------------------------------------------------------------------------------------------------ K7 bytes
def test_k7_same_bytes_twice_and_never_over_an_existing_file(tmp_path):
    pr = pair()
    a2 = pair(psnr=lambda s, m, i: BASE[s] + 3 + i)
    args = ["--nulls", write(tmp_path, "n_off.json", pr[0]), write(tmp_path, "n_on.json", pr[1]),
            "--method", "A1", "0", str(tmp_path / "n_off.json"), str(tmp_path / "n_on.json"),
            "--method", "A2", "0", write(tmp_path, "a2_off.json", a2[0]), write(tmp_path, "a2_on.json", a2[1])]
    for d in ("x", "y"):
        (tmp_path / d).mkdir()
        r = cli(tmp_path, *args, "--out", str(tmp_path / d / "score.json"))
        assert r.returncode == 0, r.stderr
    bx, by = (tmp_path / "x" / "score.json").read_bytes(), (tmp_path / "y" / "score.json").read_bytes()
    assert bx == by and bx.endswith(b"\n") and b"NaN" not in bx
    assert json.loads(bx)["A2"]["seeds"]["0"]["off_path"]["primary"]["n_images"] == 4
    before = bx
    r = cli(tmp_path, *args, "--out", str(tmp_path / "x" / "score.json"))
    assert r.returncode == 3 and "already exists" in r.stderr
    assert (tmp_path / "x" / "score.json").read_bytes() == before
    assert sorted(p.name for p in (tmp_path / "x").iterdir()) == ["score.json"]


def test_the_source_reads_no_environment_and_has_no_variant_option():
    src = (REPO / "afterframe" / "sealed" / "score_file.py").read_text()
    assert "os.environ" not in src and "getenv" not in src
    assert not re.search(r"add_argument\(\"--(variant|mask|band|cap|only|subset)", src)
    assert src.count("add_argument(") == 3


# ------------------------------------------------------------------------------------------------ K8 converter -> table -> checker
def test_k8_ten_scenes_converted_gain_one_db_and_the_checker_passes(tmp_path):
    run = make_run(tmp_path, n=10, cand_failed=())
    st = json.loads("\n".join(l for l in (run / "state.txt").read_text().splitlines() if not l.startswith("#")))
    for i, p in enumerate(st["active"]):
        k = T.keyof(p)
        base = lambda slot, mk, j, i=i: BASE[slot] + 0.4 * i + MASKS.index(mk) * 0.5 + j
        a2 = lambda slot, mk, j, i=i: base(slot, mk, j) + (1.0 if slot == "a1" else 0.0)
        lpa1 = lambda slot, mk, j: 0.30
        lpa2 = lambda slot, mk, j: 0.28 if slot == "a1" else 0.30
        n1 = pair(name=k, psnr=base, lp=lpa1)
        n2 = pair(name=k, psnr=a2, lp=lpa2)
        out = run / "scenes" / k / "score.json"
        data = SF.convert(n1, [("A1", sd, *n1) for sd in "012"] + [("A2", sd, *n2) for sd in "012"])
        out.write_text(json.dumps(data, indent=1, sort_keys=True, allow_nan=False) + "\n")
    tdir = tmp_path / "table"
    assert T.main(["--run", str(run), "--out", str(tdir)]) == 0
    t = json.loads((tdir / "test_table.json").read_text())
    c = next(x for x in t["comparisons"] if x["candidate"] == "A2")
    assert t["n_scored_scenes"] == 10 and abs(c["verdict"]["gain_db"] - 1.00) < 1e-9, c["verdict"]
    from afterframe.sealed import report as R
    rep = tmp_path / "TEST_REPORT.md.pending"
    assert R.main(["--run", str(run), "--out", str(rep)]) == 0
    r = subprocess.run([sys.executable, str(REPO / "tools" / "check_report.py"), str(rep), "--table", f"test={tdir / 'test_table.json'}",
                        "--sealed-manifest", str(run / "renders.sha256"), "--prereg", str(REPO / "docs" / "PREREG.md")],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0 and r.stdout.strip().splitlines()[-1] == "OK", r.stdout[-400:]
