"""Part C of step 29: hash before score. The scoring stage refuses on a missing manifest, an unrecorded hash, a changed,
missing or added render."""
from pathlib import Path

import pytest

from afterframe.sealed import gates as G
from afterframe.sealed import manifest as M


@pytest.fixture
def run(tmp_path):
    r = tmp_path / "runs" / "sealed" / "seed1"
    for s in ("a__x", "b__y"):
        for k in range(2):
            p = r / "scenes" / s / "renders" / "A1" / f"{k}.render"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(f"render {s} {k}\n".encode())
    return r


def repo_of(run):
    return run.parents[2]


def test_absent_manifest_refuses_21(run):
    with pytest.raises(M.ManifestRefusal) as e:
        M.verify(run, repo_of(run))
    assert e.value.code == 21


def test_hash_not_in_ledger_refuses_22(run):
    (run / M.NAME).write_text(M.build(run))
    with pytest.raises(M.ManifestRefusal) as e:
        M.verify(run, repo_of(run))
    assert e.value.code == 22


def test_clean_run_verifies_and_the_ledger_line_is_written(run):
    sha = M.write(run, repo_of(run))
    assert M.verify(run, repo_of(run)) == sha
    last = G.read_ledger(repo_of(run))[-1]
    assert last["kind"] == "sealed_manifest" and last["sha256"] == sha and last["n"] == 4
    lines = [l for l in (run / M.NAME).read_text().splitlines() if not l.startswith("#")]
    assert lines == sorted(lines, key=lambda l: l.split("  ", 1)[1]) and len(lines) == 4
    with pytest.raises(M.ManifestRefusal):                     # a manifest is written once
        M.write(run, repo_of(run))


def test_one_changed_byte_names_the_file(run):
    M.write(run, repo_of(run))
    f = run / "scenes" / "b__y" / "renders" / "A1" / "1.render"
    f.write_bytes(f.read_bytes()[:-2] + b"X\n")
    with pytest.raises(M.ManifestRefusal) as e:
        M.verify(run, repo_of(run))
    assert e.value.code == 23 and "scenes/b__y/renders/A1/1.render" in e.value.line


def test_added_and_missing_render_refuse(run):
    M.write(run, repo_of(run))
    extra = run / "scenes" / "a__x" / "renders" / "A1" / "9.render"
    extra.write_bytes(b"late")
    with pytest.raises(M.ManifestRefusal) as e:
        M.verify(run, repo_of(run))
    assert e.value.code == 23 and "9.render" in e.value.line and "added" in e.value.line
    extra.unlink()
    (run / "scenes" / "a__x" / "renders" / "A1" / "0.render").unlink()
    with pytest.raises(M.ManifestRefusal) as e:
        M.verify(run, repo_of(run))
    assert "0.render is missing" in e.value.line


def test_manifest_replaced_after_the_ledger_refuses_22(run):
    M.write(run, repo_of(run))
    (run / "scenes" / "a__x" / "renders" / "A1" / "0.render").write_bytes(b"new")
    (run / M.NAME).write_text(M.build(run))                    # a forged manifest that matches the new render
    with pytest.raises(M.ManifestRefusal) as e:
        M.verify(run, repo_of(run))
    assert e.value.code == 22
