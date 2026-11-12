"""Step 58 known answers: PREREG section 3 'not scoreable: no reference geometry' from recorded evidence (made-up folders)."""
import pytest

from afterframe.eval import failure_cause as FC

OOM_OWN = ("Traceback\ntorch.OutOfMemoryError: CUDA out of memory. Tried to allocate 1.33 GiB. GPU 0 has a total capacity of 23.51 GiB "
           "of which 222 MiB is free. Process 7015 has 386.00 MiB memory in use. Process 11941 has 63.09 MiB memory in use. "
           "Including non-PyTorch memory, this process has 20.00 GiB memory in use.\n")
OOM_BUSY = OOM_OWN.replace("Process 7015 has 386.00 MiB", "Process 7015 has 7301.00 MiB")
OOM_NOLIST = "torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 1.33 GiB.\n"


def make(tmp, scene="s1", log=OOM_OWN, check=None, ckpt=False, job="j1"):
    (tmp / "runs/dev").mkdir(parents=True, exist_ok=True)
    (tmp / "runs/queue/logs").mkdir(parents=True, exist_ok=True)
    (tmp / "runs/dev/manifest.tsv").write_text(f"{scene}\toracle\truns/dev/{scene}/ref\t{job}\tt\n")
    if log is not None:
        (tmp / f"runs/queue/logs/{job}.log").write_text(log)
    if ckpt:
        (tmp / f"runs/dev/{scene}/ref").mkdir(parents=True)
        (tmp / f"runs/dev/{scene}/ref/ckpt.pt").write_text("x")
    if check is not None:
        (tmp / "runs/capped_check/garden").mkdir(parents=True, exist_ok=True)
        (tmp / "runs/capped_check/garden/result.txt").write_text(check)
    return tmp


def st(tmp, scene="s1"):
    return FC.reference_state(scene, tmp)["state"]


def test_k1_complete_evidence_gives_the_word(tmp_path):
    make(tmp_path, check="x\nCAPPED REF CHECK FAIL primary (|diff| 0.23 > 0.1 dB)\n")
    r = FC.reference_state("s1", tmp_path)
    assert r["state"] == "not_scoreable" and len(r["evidence"]) == 2
    assert FC.NOT_SCOREABLE == "not scoreable: no reference geometry"


def test_k2_check_passed_is_not_the_word(tmp_path):
    make(tmp_path, check="CAPPED REF CHECK PASS\n")
    assert st(tmp_path) == "capped_trusted"


def test_k3_check_missing_is_pending(tmp_path):
    make(tmp_path)
    assert st(tmp_path) == "pending"
    make(tmp_path, check="")
    assert st(tmp_path) == "pending"


def test_k4_company_above_line_is_environment_failure(tmp_path):
    make(tmp_path, log=OOM_BUSY, check="CAPPED REF CHECK FAIL x\n")
    assert st(tmp_path) == "environment_failure"


def test_k5_good_reference_untouched_by_a_fail(tmp_path):
    make(tmp_path, check="CAPPED REF CHECK FAIL x\n", ckpt=True)
    assert st(tmp_path) == "ok"
    make(tmp_path, scene="s2", log="all fine\n", check="CAPPED REF CHECK FAIL x\n", job="j2")
    assert st(tmp_path, "s2") == "ok"
    assert st(tmp_path, "never_trained") == "ok"


def test_k6_company_not_recorded_is_not_inferred(tmp_path):
    make(tmp_path, log=OOM_NOLIST, check="CAPPED REF CHECK FAIL x\n")
    assert st(tmp_path) == "incomplete"


def test_k7_dev_table_prints_the_word_and_only_for_that_scene(tmp_path):
    from afterframe.eval import dev_table as D
    assert D.STATUS_TEXT["not_scoreable"] == FC.NOT_SCOREABLE
    make(tmp_path, check="CAPPED REF CHECK FAIL x\n")

    class Reg:
        def dev(self): return ["s1", "s2"]
        def seed_scenes(self): return []
    arms = D.collect([], Reg(), tmp_path)
    assert arms[("s1", "off_path", 0)]["state"] == FC.NOT_SCOREABLE
    assert arms[("s1", "on_path", 0)]["status"] == "not_scoreable"
    assert arms[("s2", "off_path", 0)]["state"] == "not submitted"
