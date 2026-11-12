"""Known answers for afterframe/eval/failure_cause.py (made-up logs, plus the two real ones when they are on this disk)."""
import importlib.util
from pathlib import Path

import pytest

from afterframe.eval import failure_cause as FC

REPO = Path(__file__).resolve().parents[1]


def oom(*holders, unit="MiB", own="14.45 GiB"):
    """A torch OOM message: `holders` are sizes in `unit`; the failing process is the lower-case 'this process'."""
    h = " ".join(f"Process {1000 + i} has {x} {unit} memory in use." for i, x in enumerate(holders))
    return ("step 9000 loss 0.1\nTraceback (most recent call last):\n  File \"x.py\", line 1, in <module>\n"
            "torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 1.20 GiB. GPU 0 has a total capacity of 23.51 GiB "
            f"of which 1.07 GiB is free. {h} Including non-PyTorch memory, this process has {own} memory in use. "
            "Of the allocated memory 9.00 GiB is allocated by PyTorch\n")


def test_the_limit_equals_the_queues_small_limit():
    spec = importlib.util.spec_from_file_location("gpuq_for_test", REPO / "tools/gpuq.py")
    g = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(g)
    assert FC.SMALL_LIMIT_MIB == g.SMALL_LIMIT_MIB == 3072


def test_k2_exactly_3072_is_the_methods_3073_is_the_environments():
    a = FC.classify(oom("1000.00", "2072.00"))
    assert a["kind"] == "oom_method" and a["others_mib"] == 3072.0
    b = FC.classify(oom("1000.00", "2073.00"))
    assert b["kind"] == "oom_environment" and b["others_mib"] == 3073.0


def test_k2_no_holder_list_counts_against_the_method():
    c = FC.classify(oom())
    assert c["kind"] == "oom_method" and c["holders"] == [] and c["others_mib"] == 0.0


def test_gib_holders_are_converted_and_the_failing_process_is_not_summed():
    c = FC.classify(oom("2.50", "0.60", unit="GiB", own="20.00 GiB"))
    assert c["others_mib"] == pytest.approx(3174.4) and c["kind"] == "oom_environment"
    assert len(c["holders"]) == 2                      # the 20 GiB of "this process" is not among them


def test_a_warning_line_is_not_the_error():
    text = "[W1111 CUDACachingAllocator.cpp:3934] memory allocation failed with OOM on device 0\nstep 5\n"
    assert FC.classify(text)["kind"] == "unknown"


def test_the_last_error_decides():
    text = oom("5000.00") + "retry\n" + oom("100.00")
    assert FC.classify(text)["kind"] == "oom_method"


@pytest.mark.parametrize("text,kind", [
    ("blah\nFAILED garden off_path 0: training\n", "training_failed"),
    ("FAILED garden off_path 0: only 2 photos registered (< 3): A1 fails\n", "cameras_failed"),
    ("FAILED garden off_path 0: cannot read own cameras\n", "cameras_failed"),
    ("File \"afterframe/poses/sfm.py\", line 97, in run_sfm\nRuntimeError: no reconstruction\n", "cameras_failed"),
    ("FAILED garden off_path 0: scoring\n", "scorer_failed"),
    ("Traceback (most recent call last):\n  File \"afterframe/eval/run_dev.py\", line 5\nKeyError: 'x'\n", "scorer_failed"),
    ("Traceback (most recent call last):\n  File \"afterframe/recon/train_gsplat.py\", line 5\nValueError: x\n", "training_failed"),
    ("job timed out after 86400 s\n", "timeout"),
    ("nothing wrong here\n", "unknown"),
])
def test_other_kinds(text, kind):
    assert FC.classify(text)["kind"] == kind


def test_timeout_from_the_ledger_reason():
    assert FC.classify("step 5\n", reason="timeout")["kind"] == "timeout"


def test_oom_text_beats_the_chains_training_line():
    assert FC.classify(oom("4000.00") + "FAILED garden off_path 0: training\n")["kind"] == "oom_environment"


REAL1, REAL2 = (REPO / f"runs/queue/logs/{j}.log" for j in ("20261111-194024-2bb215", "20261111-195606-86b792"))


@pytest.mark.skipif(not (REAL1.exists() and REAL2.exists()), reason="the two real logs are not on this disk")
def test_k1_the_two_real_logs():
    a, b = FC.classify_file(REAL1), FC.classify_file(REAL2)
    assert a["kind"] == "oom_environment" and a["others_mib"] == pytest.approx(3694.39, abs=0.01) and len(a["holders"]) == 8
    assert b["kind"] == "oom_method" and b["others_mib"] == pytest.approx(1992.39, abs=0.01) and len(b["holders"]) == 5
