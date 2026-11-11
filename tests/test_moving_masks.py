import numpy as np
import pytest

from afterframe.moving import masks as M


def test_pairing_known_answer_and_shift_caught():
    tests = [3, 4, 9]
    hand = list(range(20))
    ids = M.pair_time_ids(tests, hand)
    assert ids == tests
    M.check_pairing(ids, tests)
    with pytest.raises(AssertionError):
        M.check_pairing([t + 5 for t in ids], tests)
    with pytest.raises(KeyError):
        M.pair_time_ids([99], hand)


def test_pairing_on_numbered_clip():
    # frame t shows the number t (a constant image of value t/100): pairing by time id returns t for t
    frames = {t: np.full((2, 2, 3), t / 100, np.float32) for t in range(30)}
    for t in (0, 7, 29):
        got = frames[M.pair_time_ids([t], list(frames))[0]]
        assert abs(got[0, 0, 0] - t / 100) < 1e-9
        assert abs(frames[t + 5 if t + 5 < 30 else 0][0, 0, 0] - t / 100) > 1e-3 or t + 5 >= 30


def test_threshold_on_made_up_clip():
    s = M.clip_scores(M.T_MOVING)
    assert s["precision"] >= 0.95 and s["recall"] >= 0.95
    assert s["drift_control_moving_share"] < 0.01
    T, _ = M.choose_T()
    assert abs(T - M.T_MOVING) < 1e-9  # the constant is what the rule gives
    # a too-small T lets drift and noise in; a too-large one loses the square
    assert M.clip_scores(0.02)["drift_control_moving_share"] > 0.3
    assert M.clip_scores(0.58)["recall"] < 0.5


def test_view_angle():
    a = np.eye(4)
    b = np.eye(4)
    th = np.radians(30)
    b[:3, :3] = [[np.cos(th), 0, np.sin(th)], [0, 1, 0], [-np.sin(th), 0, np.cos(th)]]
    assert abs(M.view_angle_deg(a, b) - 30) < 1e-6
