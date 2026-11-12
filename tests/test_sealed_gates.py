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
    assert (origin / "runs" / "sealed" / "seed5" / "docs" / "TEST_REPORT.md").read_text().startswith("# REHEARSAL")
