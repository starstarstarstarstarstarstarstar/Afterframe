import json

import numpy as np
import pytest

from afterframe.eval import honesty as H


def test_synthetic_error_high_where_support_low():
    b = H.concat_blocks([H.smoke_support_blocks(np.random.default_rng(i)) for i in range(3)])
    t = H.separation_table(b)
    for k in H.SIGNALS:
        assert t["signals"][k]["spearman"] < -0.9
        assert t["signals"][k]["auc"] > 0.95


def test_flipped_support_flips_signs():
    b = H.concat_blocks([H.smoke_support_blocks(np.random.default_rng(i), flip=True) for i in range(3)])
    t = H.separation_table(b)
    for k in H.SIGNALS:
        assert t["signals"][k]["spearman"] > 0.9
        assert t["signals"][k]["auc"] > 0.95  # AUC is about observed-vs-unobserved labels, not error: unchanged


def test_controls_on_synthetic_blocks():
    rng = np.random.default_rng(1)
    h, w = 640, 1280
    unobs = np.zeros((h, w)); unobs[:, 640:] = 1
    err = rng.random((h, w))
    maps = {k: rng.random((h, w)) for k in H.SIGNALS}
    b = H.block_stats(err, maps, 1 - unobs, unobs, np.zeros((h, w)), (1 - unobs) * 4)
    c = H.controls(b)
    ok = H.control_verdicts(c)
    assert all(ok.values()), (c, ok)
    assert c["sign_minus_error"]["spearman"] == pytest.approx(-1.0)
    assert c["separation_ceiling_observed_share"]["auc"] == pytest.approx(1.0)
    assert c["evaluator_count_n_views"]["auc"] == pytest.approx(1.0)


def test_block_labelling_at_the_90_percent_edges():
    h = w = 16
    for n_obs, want in ((230, H.LAB_OBS), (231, H.LAB_OBS), (229, H.LAB_MIXED), (25, H.LAB_UNOBS), (26, H.LAB_MIXED)):
        obs = np.zeros(h * w); obs[:n_obs] = 1
        obs = obs.reshape(h, w)
        # 256 * 0.9 = 230.4 -> 231 observed pixels needed to be observed; unobserved needs 231 too -> n_obs <= 25
        b = H.block_stats(np.zeros((h, w)), {k: np.zeros((h, w)) for k in H.SIGNALS}, obs, 1 - obs, np.zeros((h, w)))
        exp = {230: H.LAB_MIXED, 231: H.LAB_OBS, 229: H.LAB_MIXED, 25: H.LAB_UNOBS, 26: H.LAB_MIXED}[n_obs]
        assert b["label"][0] == exp, (n_obs, b["label"])


def test_blocks_with_an_unknown_pixel_are_left_out_and_counted():
    h, w = 32, 32
    unk = np.zeros((h, w)); unk[3, 3] = 1
    obs = np.ones((h, w)) - unk
    b = H.block_stats(np.zeros((h, w)), {k: np.zeros((h, w)) for k in H.SIGNALS}, obs, np.zeros((h, w)), unk)
    assert len(b["err"]) == 3 and b["n_unknown_blocks"] == 1 and b["n_blocks_total"] == 4


def test_partial_edge_blocks_dropped():
    b = H.block_stats(np.zeros((20, 40)), {k: np.zeros((20, 40)) for k in H.SIGNALS}, np.ones((20, 40)), np.zeros((20, 40)), np.zeros((20, 40)))
    assert b["n_blocks_total"] == 2


def test_auc_and_spearman_basics():
    assert H.auc([1, 2, 3, 4], [False, False, True, True]) == 1.0
    assert H.auc([1, 1, 1, 1], [False, False, True, True]) == 0.5
    assert np.isnan(H.auc([1, 2], [True, True]))
    assert H.spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)


def test_main_ts_parser_fails_loudly():
    good = "const MIN_VIEWS = 3;      // x\nconst MIN_SPREAD_DEG = 5; // y\n"
    assert H.parse_main_ts(good) == {"min_views": 3.0, "min_spread_deg": 5.0}
    with pytest.raises(ValueError, match="MIN_SPREAD_DEG"):
        H.parse_main_ts("const MIN_VIEWS = 3;")
    with pytest.raises(ValueError, match="MIN_VIEWS"):
        H.parse_main_ts("// nothing")


def test_read_constants_sources(tmp_path):
    f = tmp_path / "c.json"
    f.write_text(json.dumps({"min_views": 3, "min_spread_deg": 5, "source": "x", "git_head": "abcdef012"}))
    assert H.read_constants(str(f))["min_views"] == 3.0
    f.write_text(json.dumps({"min_views": 3}))
    with pytest.raises(ValueError):
        H.read_constants(str(f))
    with pytest.raises(ValueError):
        H.read_constants(str(tmp_path / "missing.json"))
    (tmp_path / "scene.json").write_text(json.dumps({"honest": {"min_views": 4, "min_spread_deg": 6}}))
    assert H.read_constants(None, str(tmp_path))["min_spread_deg"] == 6.0
    (tmp_path / "scene.json").write_text(json.dumps({}))
    with pytest.raises(ValueError):
        H.read_constants(None, str(tmp_path))


def test_false_claim_count_matches_curves():
    un = np.zeros((4, 4), bool); un[:2] = True
    alpha = np.full((4, 4), 0.9, np.float32); alpha[0] = 0.1
    r = H.false_claim_counts(un, np.ones((4, 4), bool), alpha)
    assert r["n_unobserved"] == 8 and r["n_false_claim"] == 4
    r = H.false_claim_counts(un, H.present_mask(np.zeros((4, 4))), alpha)
    assert r["n_false_claim"] == 0
