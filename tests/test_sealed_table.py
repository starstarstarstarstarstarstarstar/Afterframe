"""Step 59: the sealed TEST table and report skeleton, on MADE-UP score files only (every file starts with a line saying so).
Known answers K1-K11 of the brief; the mutations M1-M6 are run by hand against this file (docs/SEALED_TABLE.md)."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from afterframe.eval import bootstrap as B
from afterframe.sealed import report as R
from afterframe.sealed import table as T

REPO = Path(__file__).resolve().parents[1]
MADE_UP = "# MADE-UP test data, not a result\n"
NAMES = "abcdefghijkl"
SIGMA = 0.05                      # a made-up S4


def pairs(n):
    return [("fakeset", f"scene_{NAMES[i]}") for i in range(n)]


def entry(psnr, lpips, n=5):
    return {"psnr": psnr, "lpips": lpips, "n_images": n}


def method_block(off_primary, on_band0, lpips, offsets=(8.0, 6.0, 3.0, 0.5, -1.0)):
    """off-path: primary + five bands; on-path: band0 only. Band values: primary + a fixed offset per band."""
    off = {"primary": entry(off_primary, lpips)}
    for k, d in enumerate(offsets):
        off[f"band{k}"] = entry(off_primary + d, lpips)
    return {"off_path": off, "on_path": {"band0": entry(on_band0, lpips)}}


def base_value(i):
    return 20.0 + 0.5 * i


def make_run(tmp, n=10, gain=1.0, on_delta=0.0, lpips_delta=-0.02, cand_failed=(), replaced=None, sigma_line="0.05", cand="A2",
             manifest=True, extra_scene=None, order=None, cand_seeds=("0", "1", "2")):
    run = Path(tmp) / "run"
    ps = pairs(n)
    st = {"seed": 7, "rehearsal": True, "initial": [list(p) for p in ps], "active": [list(p) for p in ps], "failed": {},
          "replacements": [], "method_failed": {}}
    if replaced is not None:                         # the last drawn scene failed its download and was replaced by one more scene
        failed, repl = ps[-1], ("fakeset", "scene_z")
        st["active"] = [list(p) for p in ps[:-1]] + [list(repl)]
        st["failed"] = {f"{failed[0]}/{failed[1]}": replaced}
        st["replacements"] = [{"failed": list(failed), "reason": replaced, "replacement": list(repl)}]
        ps = ps[:-1] + [repl]
    for i in cand_failed:
        for sd in cand_seeds:
            st["method_failed"][f"{ps[i][0]}/{ps[i][1]}:{cand}:{sd}"] = "stub: no renders"
    run.mkdir(parents=True)
    (run / "state.txt").write_text(MADE_UP + json.dumps(st, indent=1) + "\n")
    (run / "code" / "docs").mkdir(parents=True)
    (run / "code" / "docs" / "PREREG.md").write_text(MADE_UP + f"- S4 seed noise σ (dB): {sigma_line}\n")
    idx = list(range(len(ps)))
    for i in (order if order is not None else idx):
        p = ps[i]
        d = run / "scenes" / T.keyof(p)
        (d / "renders" / "A1").mkdir(parents=True)
        (d / "renders" / "A1" / "000.render").write_text(f"made-up render {i}\n")
        b = base_value(i)
        sc = {"floor": method_block(b - 3.0, b + 4.5, 0.60, (8.0, 6.0, 3.0, 6.0, 6.0)),
              "N0": method_block(b - 5.0, b + 4.0, 0.55),
              "A1": {"seeds": {sd: method_block(b, b + 5.0, 0.30) for sd in ("0", "1", "2")}}}
        ok = {sd: method_block(b + gain, b + 5.0 + on_delta, 0.30 + lpips_delta) for sd in cand_seeds
              if f"{p[0]}/{p[1]}:{cand}:{sd}" not in st["method_failed"]}
        if ok:
            sc[cand] = {"seeds": ok}
        (d / "score.json").write_text(MADE_UP + json.dumps(sc, indent=1) + "\n")
    if extra_scene:
        d = run / "scenes" / "fakeset__scene_stray"
        d.mkdir(parents=True)
        (d / "score.json").write_text(MADE_UP + json.dumps({"floor": method_block(1, 1, 1)}) + "\n")
    if manifest:
        lines = []
        import hashlib
        for f in sorted((run / "scenes").glob("*/renders/**/*")):
            if f.is_file():
                lines.append(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(run).as_posix()}")
        (run / "renders.sha256").write_text(MADE_UP.replace("MADE-UP", "MADE-UP renders.sha256") + "\n".join(lines) + "\n")
    return run


def table_of(run, out):
    rc = T.main(["--run", str(run), "--out", str(out)])
    assert rc == 0
    return json.loads((Path(out) / "test_table.json").read_text())


def cmp_of(t, cand="A2"):
    return next(c for c in t["comparisons"] if c["candidate"] == cand)


def mean_curve(t, method, mask="primary", arm="off_path"):
    return next(c for c in t["curve"] if c["method"] == method and c["mask"] == mask and c["arm"] == arm)


# ------------------------------------------------------------------------------------------------ K1-K5
def test_k1_better(tmp_path):
    t = table_of(make_run(tmp_path), tmp_path / "out")
    c = cmp_of(t)
    assert c["verdict"]["verdict"] == "better"
    assert abs(c["verdict"]["gain_db"] - 1.00) < 0.005
    assert c["verdict"]["interval"][0] > 0
    assert c["failed_parts"] == [] and t["n_scored_scenes"] == 10 and not t["underpowered"]


def test_k2_gain_part_fails(tmp_path):
    t = table_of(make_run(tmp_path, gain=0.30), tmp_path / "out")
    c = cmp_of(t)
    assert c["verdict"]["verdict"] != "better"
    assert c["failed_parts"] == ["gain at least the gain bar"]
    assert "FAILS" in (tmp_path / "out" / "test_table.md").read_text()


def test_k3_onpath_part_fails(tmp_path):
    t = table_of(make_run(tmp_path, gain=1.0, on_delta=-0.80), tmp_path / "out")
    c = cmp_of(t)
    assert c["verdict"]["verdict"].startswith("mixed") and "on-path guard" in c["verdict"]["verdict"]
    assert c["failed_parts"] == ["on-path guard"]


def test_k4_lpips_part_fails(tmp_path):
    t = table_of(make_run(tmp_path, gain=1.0, lpips_delta=+0.02), tmp_path / "out")
    c = cmp_of(t)
    assert c["verdict"]["verdict"] == "mixed (LPIPS guard)"
    assert c["failed_parts"] == ["LPIPS guard"]


def test_k5_seven_scenes_underpowered_and_no_better_anywhere(tmp_path):
    run = make_run(tmp_path, n=7)
    out = tmp_path / "out"
    t = table_of(run, out)
    assert t["underpowered"] and cmp_of(t)["verdict"]["verdict"].startswith("underpowered")
    assert R.main(["--run", str(run), "--out", str(out / "TEST_REPORT.md")]) == 0
    for f in ("test_table.md", "test_table.tsv", "TEST_REPORT.md"):
        txt = (out / f).read_text()
        assert "better" not in txt.lower(), f
    assert "UNDERPOWERED" in (out / "test_table.md").read_text()
    # the same input with the 8th scene present is no longer underpowered
    t8 = table_of(make_run(tmp_path / "eight", n=8), tmp_path / "out8")
    assert not t8["underpowered"] and cmp_of(t8)["verdict"]["verdict"] == "better"


# ------------------------------------------------------------------------------------------------ K6, K7
def test_k6_failed_method_holds_the_floor_and_is_in_the_mean(tmp_path):
    t = table_of(make_run(tmp_path, cand_failed=(2, 5)), tmp_path / "out")
    floor = lambda i: base_value(i) - 3.0
    hand = sum((floor(i) if i in (2, 5) else base_value(i) + 1.0) for i in range(10)) / 10
    assert abs(mean_curve(t, "A2")["mean_db"] - hand) < 0.005
    assert mean_curve(t, "A2")["n_scenes"] == 10
    rows = [r for r in t["rows"] if r["method"] == "A2" and r["mask"] == "primary" and r["arm"] == "off_path"]
    flagged = sorted(r["scene"] for r in rows if r["source"] == T.FLOOR_LABEL)
    assert flagged == ["fakeset/scene_c", "fakeset/scene_f"]
    for r in rows:
        if r["source"] == T.FLOOR_LABEL:
            assert abs(r["psnr"] - floor(NAMES.index(r["scene"][-1]))) < 1e-9
    assert sorted(cmp_of(t)["floor_scenes"]) == flagged


def test_k7_replaced_scene_named_and_in_no_mean(tmp_path):
    run = make_run(tmp_path, replaced="download failed: simulated")
    out = tmp_path / "out"
    t = table_of(run, out)
    assert t["n_scored_scenes"] == 10 and "fakeset/scene_j" not in t["scenes"] and "fakeset/scene_z" in t["scenes"]
    assert not any(r["scene"] == "fakeset/scene_j" for r in t["rows"])
    assert R.main(["--run", str(run), "--out", str(out / "TEST_REPORT.md")]) == 0
    rep = (out / "TEST_REPORT.md").read_text()
    assert "fakeset/scene_j" in rep and "download failed: simulated" in rep and "replaced by" in rep
    hand = sum(base_value(i) for i in list(range(9)) + [9]) / 10      # scene_z takes the 10th place (same made-up numbers as slot 9)
    assert abs(mean_curve(t, "A1")["mean_db"] - hand) < 0.005


# ------------------------------------------------------------------------------------------------ K8
def run_checker(report, table, run, prereg=None):
    cmd = [sys.executable, str(REPO / "tools" / "check_report.py"), str(report), "--table", f"test={table}",
           "--sealed-manifest", str(run / "renders.sha256"), "--prereg", str(prereg or REPO / "docs" / "PREREG.md")]
    return subprocess.run(cmd, capture_output=True, text=True, cwd=REPO)


def test_k8_checker_passes_then_refuses_a_changed_number(tmp_path):
    run = make_run(tmp_path, cand_failed=(1,))
    out = tmp_path / "out"
    table_of(run, out)
    rep = out / "TEST_REPORT.md"
    assert R.main(["--run", str(run), "--out", str(rep)]) == 0
    r = run_checker(rep, out / "test_table.json", run)
    print(r.stdout[-600:], r.stderr[-300:])
    assert r.returncode == 0 and r.stdout.strip().splitlines()[-1] == "OK"
    lines = rep.read_text().split("\n")
    i = next(k for k, l in enumerate(lines) if "dB<!--n test rows[id=" in l and "scene_c" in l)
    import re
    m = re.search(r"(\d+\.\d\d) dB<!--n test rows", lines[i])
    bad = f"{float(m.group(1)) + 0.01:.2f}"
    lines[i] = lines[i].replace(m.group(0), m.group(0).replace(m.group(1), bad, 1), 1)
    bad_rep = out / "bad.md"
    bad_rep.write_text("\n".join(lines))
    r2 = run_checker(bad_rep, out / "test_table.json", run)
    assert r2.returncode == 1 and f"bad.md:{i + 1}:" in r2.stdout and "REFUSED" in r2.stdout.strip().splitlines()[-1]


def test_k8b_checker_passes_on_underpowered_and_incomplete_cases(tmp_path):
    for k, kw in enumerate((dict(n=7), dict(n=10, gain=0.3), dict(n=10, gain=1.0, on_delta=-0.8), dict(n=10, sigma_line="_open_"))):
        run = make_run(tmp_path / f"c{k}", **kw)
        out = tmp_path / f"out{k}"
        table_of(run, out)
        rep = out / "TEST_REPORT.md"
        assert R.main(["--run", str(run), "--out", str(rep)]) == 0
        r = run_checker(rep, out / "test_table.json", run)
        assert r.returncode == 0, r.stdout[-800:]


# ------------------------------------------------------------------------------------------------ K9
def test_k9_byte_identical_and_order_free(tmp_path):
    a, b = make_run(tmp_path / "a"), make_run(tmp_path / "b", order=list(reversed(range(10))))
    outs = []
    for k, run in enumerate((a, a, b)):
        out = tmp_path / f"o{k}"
        table_of(run, out)
        R.main(["--run", str(run), "--out", str(out / "TEST_REPORT.md")])
        outs.append({f.name: f.read_bytes() for f in sorted(out.iterdir())})
    assert outs[0] == outs[1]
    for name in ("test_table.tsv", "test_table.md", "test_table.json"):
        assert outs[0][name] == outs[2][name], name


# ------------------------------------------------------------------------------------------------ K10
def test_k10_missing_manifest_refused_nothing_written(tmp_path, capsys):
    run, out = make_run(tmp_path, manifest=False), tmp_path / "out"
    assert T.main(["--run", str(run), "--out", str(out)]) != 0
    assert not out.exists() and "renders.sha256" in capsys.readouterr().err


def test_k10_score_of_a_scene_not_active_refused(tmp_path, capsys):
    run, out = make_run(tmp_path, extra_scene=True), tmp_path / "out"
    assert T.main(["--run", str(run), "--out", str(out)]) != 0
    assert not out.exists() and "not in the active list" in capsys.readouterr().err


def test_k10_changed_render_refused(tmp_path):
    run, out = make_run(tmp_path), tmp_path / "out"
    (run / "scenes" / "fakeset__scene_a" / "renders" / "A1" / "000.render").write_text("changed after hashing\n")
    assert T.main(["--run", str(run), "--out", str(out)]) != 0 and not out.exists()


# ------------------------------------------------------------------------------------------------ the rest
def test_no_s4_means_no_label(tmp_path):
    t = table_of(make_run(tmp_path, sigma_line="_open_"), tmp_path / "out")
    c = cmp_of(t)
    assert c["verdict"] is None and c["status"].startswith("needs S4")


def test_bars_come_from_the_verdict_code_and_agree_with_prereg_section_10():
    """No bar is defined in table.py / report.py; the imported constants are the numbers PREREG section 10 prints."""
    src = (REPO / "afterframe/sealed/table.py").read_text() + (REPO / "afterframe/sealed/report.py").read_text()
    assert "MIN_GAIN_DB = " not in src and "MIN_SCENES = " not in src and "ONPATH_MAX_LOSS_DB = " not in src
    txt = (REPO / "docs/PREREG.md").read_text()
    sec = txt.split("## 10. Verdict")[1].split("## 11.")[0]
    assert f"{B.MIN_GAIN_DB} dB" in sec and f"{B.ONPATH_MAX_LOSS_DB} dB" in sec and f"{B.MIN_SCENES} scenes" in sec
    assert "10,000 resamples, seed 0, 95%" in sec and f"{B.SEED_SIGMAS:g} ×" in sec


def test_rows_carry_set_units_and_manifest(tmp_path):
    out = tmp_path / "out"
    t = table_of(make_run(tmp_path), out)
    assert t["set"] == "TEST" and t["manifest_sha256"] and t["units"]["psnr"] == "dB"
    assert all(r["set"] == "TEST" and r["units"] == "dB" and r["manifest_sha256"] == t["manifest_sha256"] for r in t["rows"])
    lines = (out / "test_table.tsv").read_text().splitlines()
    assert lines[0].startswith("# REHEARSAL") and len(lines) == 2 + len(t["rows"])
    # one row per scene x method x band: 10 scenes x (3 nulls/methods A1,A2 + floor,N0 = 4) x (6 off bands + 1 on band)
    assert len(t["rows"]) == 10 * 4 * 7


def test_range_is_by_the_dev_code(tmp_path):
    t = table_of(make_run(tmp_path), tmp_path / "out")
    r = next(x for x in t["ranges"] if x["method"] == "A1")
    # made-up bands: A1 is 3 dB above the best null (the floor) in bands 0-2, below it from band 3 on: the walk ends after 15-30
    assert r["range"]["widest"] == "15-30" and r["range"]["tested"] and r["n_scored_scenes"] == 10
    assert [b["n_scenes"] for b in r["bands"]] == [10] * 5


def test_no_path_option_reads_another_folder():
    import inspect
    src = inspect.getsource(T) + inspect.getsource(R)
    assert "os.environ" not in src and "getenv" not in src and "runs/ledger" not in src and "study/places" not in src
