"""Step 52e: the preflight before the draw (K1-K4), the stage environment (K6-K7), the untracked-code refusal (K8).
All in made-up repositories under tmp_path; the made-up repository helpers come from the existing gate tests."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from afterframe.sealed import driver as DR
from afterframe.sealed import gates as G
from tests.test_sealed_gates import POOL, git

STAGES = DR.STAGES


def recipe_repo(tmp_path, text, name="o"):
    """A frozen made-up repository whose freeze commit holds `text` as sealed_recipe.json (None: no such file)."""
    r = DR.make_made_up_repo(tmp_path / name, POOL)
    f = r / "sealed_recipe.json"
    if text is None:
        git(r, "rm", "-q", "sealed_recipe.json")
    else:
        f.write_text(text)
        git(r, "add", "sealed_recipe.json")
    git(r, "commit", "-q", "-m", "recipe")
    git(r, "tag", "-f", "freeze-rehearsal")
    G.write_freeze_record(r, "freeze-rehearsal")
    return r


def good():
    return dict(DR.STUB_RECIPE)


def snap(r):
    led = G.ledger_path(r).read_bytes()
    folders = sorted(p.name for p in (r / "runs" / "sealed").glob("*")) if (r / "runs" / "sealed").exists() else []
    clones = [p for p in r.rglob("*") if p.name == "code" and p.is_dir() and "sealed" in p.parts]
    return led, folders, clones


def launch(r, capsys):
    before = snap(r)
    rc = DR.run_sealed(r, "5", rehearsal=True, n=4, cap=2)
    err = capsys.readouterr().err
    assert snap(r) == before, "the refused launch left something behind"
    assert before[1] == [] and before[2] == []
    return rc, err


def refused_twice(r, capsys, *words):
    rc, err = launch(r, capsys)
    assert rc == DR.EXIT_NOT_WIRED == 31, err
    assert err.startswith("REFUSED: preflight: ") and err.strip().endswith("nothing was drawn, nothing was written") and len(err.strip().splitlines()) == 1
    for w in words:
        assert w in err, (w, err)
    rc2, err2 = launch(r, capsys)                              # the same launch again: the same refusal, no folder, no rerun consumed
    assert (rc2, err2) == (rc, err)
    return err


def test_k1_no_recipe_at_the_freeze_commit(tmp_path, capsys):
    r = recipe_repo(tmp_path, None)
    refused_twice(r, capsys, "recipe stage 'fetch' is not wired", "docs/SEALED_RUN.md part D")


@pytest.mark.parametrize("stage", STAGES)
def test_k2_one_stage_not_wired(tmp_path, capsys, stage):
    rec = good(); rec[stage] = DR.NOT_WIRED
    r = recipe_repo(tmp_path, json.dumps(rec))
    refused_twice(r, capsys, f"stage '{stage}'", "part D")


def _bad_cases():
    g = good()
    miss = {k: v for k, v in g.items() if k != "methods"}
    empty = dict(g, methods=[])
    nostage = {k: v for k, v in g.items() if k != "chain"}
    asstr = dict(g, score="echo hi")
    return {"notjson": "{nope", "nomethods": json.dumps(miss), "emptymethods": json.dumps(empty),
            "nostage": json.dumps(nostage), "strstage": json.dumps(asstr)}


@pytest.mark.parametrize("case", list(_bad_cases()))
def test_k3_recipe_is_not_a_recipe(tmp_path, capsys, case):
    r = recipe_repo(tmp_path, _bad_cases()[case])
    refused_twice(r, capsys, "preflight")


def test_k4_stage_names_a_file_not_at_the_freeze_commit(tmp_path, capsys):
    rec = good(); rec["chain"] = ["{py}", "{code}/tools/nosuch.py", "{scene_dir}"]
    r = recipe_repo(tmp_path, json.dumps(rec))
    refused_twice(r, capsys, "tools/nosuch.py", "does not exist at the freeze commit")
    # the file exists in the origin's working tree, untracked, not at the freeze commit (.sh: K8 must not be what refuses)
    rec["chain"] = ["{py}", "{code}/tools/late.sh", "{scene_dir}"]
    r2 = recipe_repo(tmp_path, json.dumps(rec), name="o2")
    (r2 / "tools").mkdir(); (r2 / "tools" / "late.sh").write_text("echo hi\n")
    refused_twice(r2, capsys, "tools/late.sh")


def test_k4_a_file_that_is_at_the_freeze_commit_passes(tmp_path, capsys):
    rec = good(); rec["chain"] = ["{py}", "{code}/stub.py", "chain", "{scene_dir}", "{scene}", "{method}", "{seed}", "{render_dir}"]   # step 52f: a chain needs {seed}
    r = recipe_repo(tmp_path, json.dumps(rec))
    assert DR.preflight(r, G.check_all(r, "5", POOL), True)["methods"] == ["A1", "A2"]


def test_k5_the_rehearsals_own_recipe_passes(tmp_path):
    r = DR.make_made_up_repo(tmp_path / "o", POOL)
    assert DR.preflight(r, G.check_all(r, "5", POOL), True) == DR.STUB_RECIPE
    assert DR.run_sealed(r, "5", rehearsal=True, n=4, cap=2) == 0


def test_resume_does_not_run_the_preflight(tmp_path, monkeypatch):
    r = DR.make_made_up_repo(tmp_path / "o", POOL)
    monkeypatch.setenv("SEALED_STOP_AFTER", "manifest")
    DR.run_sealed(r, "5", rehearsal=True, n=4, cap=2)
    monkeypatch.delenv("SEALED_STOP_AFTER")
    monkeypatch.setattr(DR, "preflight", lambda *a: (_ for _ in ()).throw(AssertionError("preflight on --resume")))
    assert DR.run_sealed(r, "5", resume=True, rehearsal=True, n=4, cap=2) == 0


# ------------------------------------------------------------------------------------------------------ D2
BASE = {"PATH": "/p", "HOME": "/h", "LANG": "C", "CUDA_HOME": "/c", "A1DEV_DRY": "1", "A1DEV_REPO": "/x", "A1DEV_PY": "/y",
        "STUB_FAIL_FETCH": "a/b", "PYTHONSTARTUP": "/s", "PYTHONPATH": "/evil", "LD_PRELOAD": "/l",
        "AFTERFRAME_SEALED_RUN": "/other", "SEALED_RUN": "0", "FOO": "bar"}


def test_k6_stage_env(tmp_path):
    code, run = tmp_path / "code", tmp_path / "run"
    env, dropped = DR.stage_env(BASE, code, run, False)
    assert set(env) == {"PATH", "HOME", "LANG", "CUDA_HOME", "PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "SEALED_RUN", "AFTERFRAME_SEALED_RUN"}
    assert env["PYTHONPATH"] == str(code) and env["AFTERFRAME_SEALED_RUN"] == str(run.resolve()) and env["SEALED_RUN"] == "1"
    assert dropped == sorted(["A1DEV_DRY", "A1DEV_PY", "A1DEV_REPO", "FOO", "LD_PRELOAD", "PYTHONSTARTUP", "STUB_FAIL_FETCH"])
    env2, dropped2 = DR.stage_env(BASE, code, run, True)
    assert set(env2) == set(env) | {"STUB_FAIL_FETCH"} and env2["STUB_FAIL_FETCH"] == "a/b"
    assert dropped2 == sorted(set(dropped) - {"STUB_FAIL_FETCH"})
    assert BASE["PYTHONPATH"] == "/evil"                       # pure: the input is untouched


def test_k7_end_to_end_a_leftover_variable_reaches_no_stage_and_no_file(tmp_path, monkeypatch):
    r = DR.make_made_up_repo(tmp_path / "o", POOL)
    # a made-up cameras stage that writes its own environment into the scene folder (committed at the freeze commit)
    (r / "envdump.py").write_text("import os, sys\nfrom pathlib import Path\nd = Path(sys.argv[1]); d.mkdir(parents=True, exist_ok=True)\n"
                                  "(d / 'envdump.txt').write_text('\\n'.join(f'{k}={v}' for k, v in os.environ.items()))\n")
    rec = good(); rec["cameras"] = ["{py}", "{code}/envdump.py", "{scene_dir}"]
    (r / "sealed_recipe.json").write_text(json.dumps(rec))
    git(r, "add", "envdump.py", "sealed_recipe.json"); git(r, "commit", "-q", "-m", "r"); git(r, "tag", "-f", "freeze-rehearsal")
    G.write_freeze_record(r, "freeze-rehearsal")
    secret = "zz9-secret-value"
    p = DR.sub(r, 5, ("--n", "4", "--cap", "2"), {"A1DEV_DRY": "1", "FOO_LEFTOVER": secret})
    run = r / "runs" / "sealed" / "seed5"
    assert p.returncode in (0, 30, 31, 32) and (run / "env.json").is_file(), p.stdout + p.stderr
    dumps = list(run.glob("scenes/*/envdump.txt"))
    assert dumps
    for d in dumps:
        t = d.read_text()
        assert "A1DEV_DRY" not in t and "FOO_LEFTOVER" not in t and secret not in t and "SEALED_RUN=1" in t
    ej = json.loads((run / "env.json").read_text())
    assert {"A1DEV_DRY", "FOO_LEFTOVER"} <= set(ej["dropped"]) and set(ej) == {"kept", "set", "dropped"}
    for f in run.rglob("*"):
        if f.is_file():
            assert secret.encode() not in f.read_bytes(), f
    assert secret.encode() not in G.ledger_path(r).read_bytes()
    assert p.returncode == 0, p.stdout + p.stderr


# ------------------------------------------------------------------------------------------------------ D3
def test_k8_untracked_code_in_the_launching_checkout(tmp_path):
    r = DR.make_made_up_repo(tmp_path / "o", POOL)
    (r / "notes.txt").write_text("x")                              # not code: fine
    (r / "data").mkdir(); (r / "data" / "x.py").write_text("x")    # ignored folder: fine
    G.check_all(r, "5", POOL)
    (r / "tools").mkdir(); (r / "tools" / "extra.py").write_text("x = 1\n")
    before = snap(r)
    with pytest.raises(G.Refusal) as e:
        G.check_all(r, "5", POOL)
    assert e.value.code == 13 and "tools/extra.py" in e.value.line and "1 .py/.pth" in e.value.line
    assert DR.run_sealed(r, "5", rehearsal=True, n=4, cap=2) == 13 and snap(r) == before
    (r / "tools" / "extra.py").unlink(); (r / "evil.pth").write_text("import os\n")
    with pytest.raises(G.Refusal) as e:
        G.check_all(r, "5", POOL)
    assert "evil.pth" in e.value.line
