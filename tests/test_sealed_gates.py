"""Part B of step 29: six refusals, each with its own exit code, all before any fetch can run; the freeze record; the
rehearsal end to end in a temporary repository (never the real one)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from afterframe.sealed import driver as DR
from afterframe.sealed import gates as G

ROOT = Path(__file__).resolve().parents[1]
POOL = [("eth3d", "courtyard"), ("mipnerf360", "garden"), ("mipnerf360", "bicycle"), ("nerfbusters", "aloe"),
        ("nerfbusters", "art"), ("mipnerf360", "bonsai")]


def git(repo, *a):
    return subprocess.run(["git", "-C", str(repo), *a], capture_output=True, text=True, check=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    return DR.make_made_up_repo(tmp_path / "origin", POOL)


def refusal(repo, seed="1", **kw):
    with pytest.raises(G.Refusal) as e:
        G.check_all(repo, seed, POOL, **kw)
    return e.value


def test_all_gates_pass_on_a_frozen_clean_tree(repo):
    info = G.check_all(repo, "1", POOL)
    assert info["rerun"] == 0 and info["freeze"]["tag"] == "freeze-rehearsal"


def test_g1_status_not_frozen(tmp_path):
    r = DR.make_made_up_repo(tmp_path / "o", POOL, frozen=False)
    e = refusal(r)
    assert (e.gate, e.code) == ("G1", 11) and "\n" not in e.line


def test_g2_prereg_changed_after_the_freeze_record(repo):
    p = repo / "docs" / "PREREG.md"
    p.write_text(p.read_text() + "\nan edit\n")
    assert refusal(repo).code == 12


def test_g2_no_freeze_record(tmp_path):
    r = DR.make_made_up_repo(tmp_path / "o", POOL, frozen=True)
    (r / "runs" / "ledger.jsonl").write_text("")
    assert refusal(r).code == 12


def test_g3_tag_missing_moved_head_moved_or_dirty(repo):
    (repo / "VERSION.txt").write_text("dirty\n")
    e = refusal(repo)
    assert e.code == 13 and "files differ" in e.line
    git(repo, "checkout", "--", "VERSION.txt")
    G.check_all(repo, "1", POOL)
    (repo / "new.txt").write_text("x")                           # untracked files are not changes to tracked files
    G.check_all(repo, "1", POOL)
    git(repo, "add", "new.txt"); git(repo, "commit", "-q", "-m", "later")
    e = refusal(repo)
    assert e.code == 13 and "HEAD" in e.line                     # HEAD moved past the frozen commit
    git(repo, "tag", "-f", "freeze-rehearsal")
    e = refusal(repo)
    assert e.code == 13 and "points at" in e.line                # tag moved to another commit
    git(repo, "tag", "-d", "freeze-rehearsal")
    e = refusal(repo)
    assert e.code == 13 and "does not exist" in e.line


@pytest.mark.parametrize("bad", ["", "abc", "-1", "1.5", "007", " 1", "1 "])
def test_g4_seed_not_a_plain_integer(repo, bad):
    e = refusal(repo, bad)
    assert e.code == 14 and "\n" not in e.line


def test_g5_pool_data_on_disk_names_the_path(repo):
    p = repo / "data" / "nerfbusters" / "aloe"
    p.mkdir(parents=True)
    e = refusal(repo)
    assert e.code == 15 and str(p) in e.line
    (p).rmdir()
    z = repo / "data" / "mipnerf360_extra" / "360_extra_scenes.zip"
    z.parent.mkdir(parents=True)
    z.write_text("x")
    with pytest.raises(G.Refusal) as e2:
        G.check_all(repo, "1", POOL + [("mipnerf360_extra", "flowers")])
    assert e2.value.code == 15


def test_g6_earlier_run_needs_rerun_with_reason(repo):
    G.ledger_append(repo, {"kind": "sealed_start", "seed": 5, "rerun": 0, "folder": "seed5"})
    assert refusal(repo, "9").code == 16
    assert refusal(repo, "9", rerun="  ").code == 16
    assert G.check_all(repo, "9", POOL, rerun="the disk filled")["rerun"] == 1
    G.ledger_append(repo, {"kind": "sealed_start", "seed": 9, "rerun": 1, "folder": "seed9_rerun1"})
    assert G.check_all(repo, "9", POOL, rerun="again")["rerun"] == 2
    assert G.check_all(repo, "9", POOL, resume=True)["rerun"] == 1       # unfinished run of the same seed
    assert refusal(repo, "4", resume=True).code == 16                    # --resume only for the same seed
    with pytest.raises(G.Refusal):                                       # --rerun with no earlier run
        G.check_all(DR.make_made_up_repo(repo.parent / "o2", POOL), "1", POOL, rerun="x")


def test_no_fetch_code_runs_before_a_gate_passes(repo, monkeypatch):
    def boom(*a, **k):
        raise AssertionError("fetch code was called")
    monkeypatch.setattr(DR.Run, "exec", boom)
    monkeypatch.setattr(DR.Run, "start", boom)
    # G1
    (repo / "docs" / "PREREG.md").write_text("**Status: DRAFT**\n")
    assert DR.run_sealed(repo, "1", rehearsal=True) == 11
    assert DR.run_sealed(repo, "x", rehearsal=True) == 11
    git(repo, "checkout", "--", "docs/PREREG.md")
    assert DR.run_sealed(repo, "x", rehearsal=True) == 14
    (repo / "data" / "eth3d" / "courtyard").mkdir(parents=True)
    assert DR.run_sealed(repo, "1", rehearsal=True) == 15
    (repo / "data" / "eth3d" / "courtyard").rmdir()
    G.ledger_append(repo, {"kind": "sealed_start", "seed": 1, "rerun": 0, "folder": "seed1"})
    assert DR.run_sealed(repo, "1", rehearsal=True) == 16
    (repo / "VERSION.txt").write_text("d\n")
    assert DR.run_sealed(repo, "1", rehearsal=True) == 13
    assert not (repo / "runs" / "sealed").exists()                      # nothing was created


def test_freeze_record_in_a_temporary_tree_only(tmp_path):
    r = DR.make_made_up_repo(tmp_path / "o", POOL, frozen=False)
    p = r / "docs" / "PREREG.md"
    with pytest.raises(G.Refusal):                                      # not frozen: no record
        G.write_freeze_record(r, "freeze-rehearsal")
    p.write_text("**Status: FROZEN 2026-02-02.**\n")
    git(r, "commit", "-q", "-am", "freeze")
    with pytest.raises(SystemExit):                                     # tag must sit on HEAD
        G.write_freeze_record(r, "freeze-rehearsal")
    git(r, "tag", "freeze2")
    out = subprocess.run([sys.executable, "-m", "afterframe.sealed.gates", "freeze-record", "--repo", str(r), "--tag", "freeze2"],
                         capture_output=True, text=True, cwd=ROOT, env={"PYTHONPATH": str(ROOT), "PATH": "/usr/bin:/bin"})
    assert out.returncode == 0, out.stderr
    rec = json.loads(out.stdout)
    assert set(rec) == {"kind", "sha256", "commit", "tag", "time"} and rec["kind"] == "freeze"
    assert rec["commit"] == git(r, "rev-parse", "HEAD") and rec["sha256"] == G.sha256_file(p)
    assert G.check_all(r, "1", POOL)["freeze"]["tag"] == "freeze2"


def test_rehearsal_refuses_a_name_that_is_not_a_usable_dev_scene(tmp_path):
    for bad in ("mipnerf360_extra/flowers", "nerfbusters/car", "tanksandtemples/Church", "eth3d/facade", "mipnerf360/nope"):
        f = tmp_path / "p.txt"
        f.write_text(f"mipnerf360/garden\n{bad}\n")
        assert DR.rehearse(f, "1", tmp_path / "r") == 2
        assert not (tmp_path / "r").exists()


def test_rehearsal_end_to_end(tmp_path, capsys):
    f = tmp_path / "p.txt"
    f.write_text("\n".join(f"{s}/{n}" for s, n in POOL) + "\n")
    assert DR.rehearse(f, "5", tmp_path / "r", n=4, cap=2) == 0
    out = capsys.readouterr().out
    for want in ("exit code 137", "exit code 16", "exit code 23", "REPLACED", "rerun number 1", "'v1'"):
        assert want in out, want
    origin = tmp_path / "r" / "origin"
    kinds = [l["kind"] for l in G.read_ledger(origin)]
    assert kinds.count("sealed_start") == 2 and kinds.count("sealed_done") == 2 and "sealed_replace" in kinds
    assert kinds.index("sealed_manifest") < kinds.index("sealed_done")
    assert (origin / "runs" / "sealed" / "seed5" / "docs" / "TEST_REPORT.md").read_text().startswith("REHEARSAL: made-up data, not a result")


# ---------------------------------------------------------------------------------------------- step 52c: the finish (K9-K11)
def _run_dir(origin, seed="5"):
    return origin / "runs" / "sealed" / f"seed{seed}"


def _sealed(origin, resume=False):
    return DR.run_sealed(origin, "5", resume=resume, rehearsal=True, n=4, cap=2)


def _ledger_kinds(origin):
    return [l["kind"] for l in G.read_ledger(origin)]


def _snapshot(run):
    return sorted((p.relative_to(run).as_posix(), p.stat().st_mtime_ns) for d in ("markers", "logs") for p in (run / d).glob("**/*") if p.is_file())


def test_k9_the_finish_runs_the_table_the_report_and_the_checker(repo, capsys):
    assert _sealed(repo) == 0
    run = _run_dir(repo)
    for rel in ("table/test_table.tsv", "table/test_table.md", "table/test_table.json", "docs/TEST_REPORT.md", "docs/RUN_RECORD.md",
                "docs/check_report.txt", "audit/index.txt"):
        assert (run / rel).is_file(), rel
    assert not (run / "score_table.md").exists() and not list(run.glob("**/*.pending"))
    k = _ledger_kinds(repo)
    assert k.index("sealed_manifest") < k.index("sealed_done") and "sealed_finish_failed" not in k
    assert (run / "docs" / "TEST_REPORT.md").read_text().splitlines()[0] == "REHEARSAL: made-up data, not a result."
    assert (run / "docs" / "check_report.txt").read_text().strip().splitlines()[-1] == "OK"
    assert (run / "docs" / "RUN_RECORD.md").read_text().startswith("# REHEARSAL: made-up data, not a result\n")
    sc = json.loads("\n".join(l for l in next(run.glob("scenes/*/score.json")).read_text().splitlines() if not l.startswith("#")))
    assert {"floor", "N0", "N1", "N1x4", "A1", "A2"} <= set(sc) and sc["A1"]["seeds"]["0"]["off_path"]["primary"]["n_images"] == 3
    assert set(sc["A1"]["seeds"]) == {"0", "1", "2"} and set(sc["A2"]["seeds"]) == {"0"}                  # step 59b schema
    blocks = [sc[n] for n in ("floor", "N0", "N1", "N1x4")] + [b for m in ("A1", "A2") for b in sc[m]["seeds"].values()]
    assert all(v["off_path"][m]["psnr"] < 60 for v in blocks for m in v["off_path"])


def test_k10_a_failed_finish_is_exit_32_leaves_nothing_and_resumes_without_a_stage(repo, monkeypatch, capsys):
    from afterframe.sealed import draw as D
    s, sc = D.draw(5, POOL, 2, 4)[0]
    monkeypatch.setenv("STUB_BAD_SCORE", f"{s}/{sc}")
    assert _sealed(repo) == 32
    assert "REFUSED: finish:" in capsys.readouterr().err
    run = _run_dir(repo)
    assert not (run / "table").exists() and not (run / "docs" / "TEST_REPORT.md").exists() and not (run / "score_table.md").exists()
    k = _ledger_kinds(repo)
    assert k.count("sealed_finish_failed") == 1 and "sealed_done" not in k
    fl = [l for l in G.read_ledger(repo) if l["kind"] == "sealed_finish_failed"][0]
    assert fl["run"] == "seed5" and fl["code"] == 3 and "floor" in fl["line"]
    before, kinds_before = _snapshot(run), [x for x in k if x != "sealed_finish_failed"]
    assert _sealed(repo, resume=True) == 32
    assert "REFUSED: finish:" in capsys.readouterr().err
    assert _snapshot(run) == before                              # no stage log written, no marker touched: nothing ran again
    k2 = _ledger_kinds(repo)
    assert [x for x in k2 if x != "sealed_finish_failed"] == kinds_before and "sealed_done" not in k2


def test_k11_the_checker_decides(repo, monkeypatch, capsys):
    import re
    real = DR.RP.render

    def one_figure_changed(t):
        txt = real(t)
        m = re.search(r"(\d+\.\d\d)( dB<!--n test rows)", txt)
        return txt.replace(m.group(0), f"{float(m.group(1)) + 0.01:.2f}{m.group(2)}", 1)

    monkeypatch.setattr(DR.RP, "render", one_figure_changed)
    assert _sealed(repo) == 32
    err = capsys.readouterr().err
    assert "REFUSED: finish:" in err and "check_report" in err
    run = _run_dir(repo)
    assert "REFUSED" in (run / "docs" / "check_report.txt").read_text()
    assert not (run / "docs" / "TEST_REPORT.md").exists()
    assert "sealed_done" not in _ledger_kinds(repo)


def test_k10b_a_table_that_exits_non_zero_stops_the_finish(repo, monkeypatch, capsys):
    monkeypatch.setattr(DR.TB, "main", lambda argv=None: (print("REFUSED: made-up table refusal", file=sys.stderr), 3)[1])
    assert _sealed(repo) == 32
    assert "REFUSED: finish: made-up table refusal" in capsys.readouterr().err
    run = _run_dir(repo)
    assert not (run / "docs" / "TEST_REPORT.md").exists() and not list(run.glob("**/*.pending"))
    k = _ledger_kinds(repo)
    assert k.count("sealed_finish_failed") == 1 and "sealed_done" not in k
