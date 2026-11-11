import numpy as np
import pytest

from afterframe.eval.bootstrap import BootResult, paired_bootstrap, seed_noise, verdict


def B(mean, lo, hi, n=10):
    return BootResult(mean, lo, hi, n, n < 8)


def test_bootstrap_known_answer():
    base = np.zeros(10)
    cand = np.full(10, 1.0)  # constant diff 1 -> interval degenerate at 1
    r = paired_bootstrap(cand, base)
    assert r.mean_diff == 1.0 and r.lo == 1.0 and r.hi == 1.0 and not r.underpowered


def test_bootstrap_deterministic_and_covers_zero_for_noise():
    d = np.array([1, -1, 2, -2, 0.5, -0.5, 1, -1, 0.2, -0.2])
    a = paired_bootstrap(d, np.zeros(10), seed=3)
    assert a == paired_bootstrap(d, np.zeros(10), seed=3)
    assert a.lo < 0 < a.hi


def test_underpowered_under_8():
    assert paired_bootstrap(np.ones(7), np.zeros(7)).underpowered
    assert not paired_bootstrap(np.ones(8), np.zeros(8)).underpowered


def test_bootstrap_rejects_nan_and_shape():
    with pytest.raises(ValueError):
        paired_bootstrap([1, np.nan], [0, 0])
    with pytest.raises(ValueError):
        paired_bootstrap([1, 2], [0])


def test_seed_noise():
    assert abs(seed_noise([1, 2, 3]) - 1.0) < 1e-12
    with pytest.raises(ValueError):
        seed_noise([1])


def test_verdict_better():
    assert verdict(B(0.8, 0.3, 1.3), B(0.1, -0.2, 0.3), -0.01)["verdict"] == "better"


def test_verdict_mixed_when_lpips_worse():
    assert verdict(B(0.8, 0.3, 1.3), B(0.1, -0.2, 0.3), +0.01)["verdict"] == "mixed"


def test_verdict_each_clause_blocks_better():
    ok_on = B(0.0, -0.1, 0.1)
    assert verdict(B(0.8, -0.1, 1.3), ok_on, -0.01)["verdict"] == "no difference"  # lower bound <= 0
    assert verdict(B(0.4, 0.1, 0.7), ok_on, -0.01)["verdict"] == "no difference"   # gain < 0.5
    assert verdict(B(0.8, 0.3, 1.3), B(-0.6, -1, -0.2), -0.01)["verdict"] != "better"  # on-path loss
    assert verdict(B(0.5, 0.1, 0.9), ok_on, -0.01)["verdict"] == "better"           # gain exactly 0.5 passes


def test_verdict_worse_and_noise():
    assert verdict(B(-0.8, -1.3, -0.3), B(0, -.1, .1), 0.01)["verdict"] == "worse"
    assert verdict(B(0.8, 0.3, 1.3), B(0, -.1, .1), -0.01, noise_sigma=0.5)["verdict"] == "no difference"


def test_verdict_carries_underpowered():
    assert verdict(B(0.8, 0.3, 1.3, n=5), B(0, -.1, .1, n=5), -0.01)["underpowered"] is True
