"""Bootstrap, seed noise and the verdict table of docs/PREREG.md section 10 — one test per row, exact labels."""
import itertools

import numpy as np
import pytest

from afterframe.eval.bootstrap import BootResult, paired_bootstrap, seed_noise, verdict

SIGMA = 0.1                      # seed noise small enough that row 1 does not fire unless a test wants it
ON_OK = None                     # set below


def B(mean, lo, hi, n=10):
    return BootResult(mean, lo, hi, n, n < 8)


ON_OK = B(0.1, -0.2, 0.3)
GOOD = B(0.8, 0.3, 1.3)


# --- bootstrap ------------------------------------------------------------------------------------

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


def test_bootstrap_rejects_holes_and_shape():
    with pytest.raises(ValueError):
        paired_bootstrap([1, np.nan], [0, 0])
    with pytest.raises(ValueError):
        paired_bootstrap([1, 2], [0])
    with pytest.raises(ValueError):          # an uncapped "identical image" PSNR
        paired_bootstrap([1, np.inf], [0, 0])
    with pytest.raises(ValueError):
        paired_bootstrap([1, 2], [0, -np.inf])
    with pytest.raises(ValueError):
        paired_bootstrap([1, 2], [0, 0], n=0)
    with pytest.raises(ValueError):
        paired_bootstrap([], [])


def test_seed_noise():
    assert abs(seed_noise([1, 2, 3]) - 1.0) < 1e-12
    for bad in ([1], [], [1, np.nan], [1, np.inf], [[1, 2], [3, 4]]):
        with pytest.raises(ValueError):
            seed_noise(bad)


# --- the verdict table, row by row ----------------------------------------------------------------

def test_row1_inside_seed_noise_is_no_difference():
    v = verdict(GOOD, ON_OK, -0.01, 0.5)              # |0.8| <= 2 * 0.5
    assert v["verdict"] == "no difference" and v["row"] == 1
    assert v["checks"]["outside_seed_noise"] is False


def test_row1_boundary_exactly_two_sigma_is_inside():
    assert verdict(GOOD, ON_OK, -0.01, 0.4)["row"] == 1          # 0.8 == 2 * 0.4 -> inside
    assert verdict(GOOD, ON_OK, -0.01, 0.39)["verdict"] == "better"


def test_row1_comes_before_worse():
    v = verdict(B(-0.8, -1.3, -0.3), ON_OK, 0.01, 0.5)
    assert v["verdict"] == "no difference" and v["row"] == 1


def test_row2_better():
    v = verdict(GOOD, ON_OK, -0.01, SIGMA)
    assert v["verdict"] == "better" and v["row"] == 2 and v["failed_guards"] == []
    assert v["underpowered"] is False and v["n_scenes"] == {"primary": 10, "onpath": 10}
    assert all(v["checks"].values())


def test_row2_edges_that_still_pass():
    assert verdict(B(0.5, 0.1, 0.9), ON_OK, -0.01, SIGMA)["verdict"] == "better"            # gain exactly 0.5
    assert verdict(GOOD, B(-0.5, -0.9, -0.1), -0.01, SIGMA)["verdict"] == "better"          # on-path exactly -0.5
    assert verdict(GOOD, ON_OK, 0.0, SIGMA)["verdict"] == "better"                          # LPIPS equal
    assert verdict(GOOD, ON_OK, -0.01, 0.0)["verdict"] == "better"                          # zero seed noise is legal


def test_row3_mixed_names_the_guard():
    onpath_bad = B(-0.6, -1.0, -0.2)
    v = verdict(GOOD, onpath_bad, -0.01, SIGMA)
    assert v["verdict"] == "mixed (on-path guard)" and v["row"] == 3 and v["failed_guards"] == ["on-path guard"]
    v = verdict(GOOD, ON_OK, +0.01, SIGMA)
    assert v["verdict"] == "mixed (LPIPS guard)" and v["row"] == 3 and v["failed_guards"] == ["LPIPS guard"]
    v = verdict(GOOD, onpath_bad, +0.01, SIGMA)
    assert v["verdict"] == "mixed (on-path guard, LPIPS guard)" and v["row"] == 3


def test_row4_worse():
    v = verdict(B(-0.8, -1.3, -0.3), ON_OK, 0.01, SIGMA)
    assert v["verdict"] == "worse" and v["row"] == 4


def test_row5_no_difference():
    v = verdict(B(0.8, -0.1, 1.3), ON_OK, -0.01, SIGMA)      # interval contains 0
    assert v["verdict"] == "no difference" and v["row"] == 5
    v = verdict(B(0.4, 0.1, 0.7), ON_OK, -0.01, SIGMA)       # real but under 0.5 dB
    assert v["verdict"] == "no difference" and v["row"] == 5
    # a failed guard does not turn "no difference" into "mixed": row 3 needs the gain first
    assert verdict(B(0.4, 0.1, 0.7), B(-0.6, -1, -0.2), 0.01, SIGMA)["verdict"] == "no difference"


def test_zero_gain_zero_noise_is_row1():
    assert verdict(B(0.0, 0.0, 0.0), ON_OK, 0.0, 0.0)["row"] == 1


# --- underpowered ---------------------------------------------------------------------------------

def test_underpowered_labels():
    on5 = B(0.1, -0.2, 0.3, n=5)
    assert verdict(B(0.8, 0.3, 1.3, n=5), on5, -0.01, SIGMA)["verdict"] == "underpowered: candidate ahead"
    assert verdict(B(-0.8, -1.3, -0.3, n=5), on5, 0.01, SIGMA)["verdict"] == "underpowered: worse"
    assert verdict(B(0.8, -0.1, 1.3, n=5), on5, -0.01, SIGMA)["verdict"] == "underpowered: no difference"
    assert verdict(B(0.8, 0.3, 1.3, n=5), on5, 0.01, SIGMA)["verdict"] == "underpowered: mixed (LPIPS guard)"
    v = verdict(B(0.8, 0.3, 1.3, n=7), B(0.1, -0.2, 0.3, n=7), -0.01, SIGMA)
    assert v["underpowered"] is True and v["row"] == 2


def test_underpowered_if_only_the_guard_is_short():
    v = verdict(GOOD, B(0.1, -0.2, 0.3, n=5), -0.01, SIGMA)
    assert v["verdict"] == "underpowered: candidate ahead" and v["n_scenes"] == {"primary": 10, "onpath": 5}


def test_underpowered_from_the_count_even_if_the_flag_lies():
    lying = BootResult(0.8, 0.3, 1.3, 3, False)
    assert verdict(lying, ON_OK, -0.01, SIGMA)["verdict"] == "underpowered: candidate ahead"


def test_better_is_never_returned_under_8_scenes():
    grid = itertools.product([-1.0, 0.0, 0.5, 2.0], [-0.6, 0.0], [-0.01, 0.01], [0.0, 0.1, 1.0], range(1, 8))
    for gain, on, ld, sigma, n in grid:
        v = verdict(B(gain, gain - 0.4, gain + 0.4, n=n), B(on, on - 0.1, on + 0.1, n=n), ld, sigma)
        assert v["verdict"].startswith("underpowered: ") and "better" not in v["verdict"]


# --- a verdict is never computed around a hole ----------------------------------------------------

@pytest.mark.parametrize("sigma", [None, float("nan"), float("inf"), -0.1, True])
def test_bad_seed_noise_raises(sigma):
    with pytest.raises(ValueError):
        verdict(GOOD, ON_OK, -0.01, sigma)


def test_seed_noise_cannot_be_left_out():
    with pytest.raises(TypeError):
        verdict(GOOD, ON_OK, -0.01)  # noqa: the missing argument is the point


@pytest.mark.parametrize("ld", [float("nan"), float("inf"), None])
def test_bad_lpips_difference_raises(ld):
    with pytest.raises(ValueError):
        verdict(GOOD, ON_OK, ld, SIGMA)


def test_non_finite_bootstrap_numbers_raise():
    nan, inf = float("nan"), float("inf")
    for primary in (B(nan, 0.3, 1.3), B(0.8, nan, 1.3), B(0.8, 0.3, inf), B(inf, 0.3, 1.3)):
        with pytest.raises(ValueError):
            verdict(primary, ON_OK, -0.01, SIGMA)
    with pytest.raises(ValueError):
        verdict(GOOD, B(nan, -0.2, 0.3), -0.01, SIGMA)
    with pytest.raises(ValueError):
        verdict(BootResult(0.8, 0.3, 1.3, 0, True), ON_OK, -0.01, SIGMA)
