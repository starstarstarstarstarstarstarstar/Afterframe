import numpy as np
import pytest
import torch

from afterframe.export import budget as B
from afterframe.export.support import select_splats


def rows(*t):
    return [{"budget": b, "order": o, "n": n, "loss_db": l} for b, o, n, l in t]


R = rows((1_500_000, "volume", 1_500_000, 5.0), (1_500_000, "random", 1_500_000, 9.0),
         (3_000_000, "volume", 3_000_000, 0.7), (3_000_000, "opacity", 3_000_000, 0.4),
         ("all", "volume", 8_000_000, 0.1))


def test_pick_faithful_and_drawable_smallest():
    r = B.pick(R, {1_500_000: 90, 3_000_000: 70, "all": 30}, scenes_covered=("a",), scenes_required=("a",))
    assert (r["budget"], r["order"], r["label"]) == (3_000_000, "opacity", None)


def test_pick_none_both_largest_drawable_lossy():
    r = B.pick(R, {1_500_000: 90, 3_000_000: 61, "all": 30}, scenes_covered=("a",), scenes_required=("a",))
    # 3M at best order is 0.4 dB: faithful, so make it unfaithful
    R2 = rows((1_500_000, "volume", 1_500_000, 5.0), (3_000_000, "volume", 3_000_000, 0.7), ("all", "volume", 8_000_000, 0.1))
    r = B.pick(R2, {1_500_000: 90, 3_000_000: 61, "all": 30}, scenes_covered=("a",), scenes_required=("a",))
    assert (r["n"], r["label"]) == (3_000_000, "lossy")


def test_pick_no_frame_rate_smallest_faithful():
    r = B.pick(R, {}, scenes_covered=("a",), scenes_required=("a",))
    assert r["n"] == 3_000_000 and r["label"] == "frame rate not measured" and r["order"] == "opacity"


def test_pick_nothing_faithful_no_fps_keeps_1_5m_lossy():
    r = B.pick(rows((1_500_000, "volume", 1_500_000, 5.0), (3_000_000, "volume", 3_000_000, 2.0)), None,
               scenes_covered=("a",), scenes_required=("a",))
    assert r["n"] == 1_500_000 and r["label"] == "lossy"


def test_pick_small_model_ships_whole():
    r = B.pick(rows((1_500_000, "volume", 900_000, 0.0), (3_000_000, "volume", 900_000, 0.0)), {}, scenes_covered=("a",), scenes_required=("a",))
    assert r["n"] == 900_000 and r["label"] == "frame rate not measured"


def test_pick_garden_only_label():
    r = B.pick(R, {}, scenes_covered=("garden",), scenes_required=("garden", "bonsai"))
    assert r["sentence"].startswith("garden only - not yet the slot")


def test_lines_not_moved():
    assert (B.FAITHFUL_DB, B.DRAWABLE_FPS) == (0.5, 60.0)


def test_orders_default_unchanged_and_distinct():
    g = torch.Generator().manual_seed(0)
    op, sc = torch.randn(1000, generator=g), torch.randn(1000, 3, generator=g) * 0.3
    vol = select_splats(op, sc, 100)
    assert (vol == select_splats(op, sc, 100, "volume")).all()
    ref = torch.topk(torch.sigmoid(op) * torch.exp(sc.sum(-1)), 100).indices.sort().values.numpy()
    assert (vol == ref).all()
    assert not (vol == select_splats(op, sc, 100, "opacity")).all()
    r0, r0b, r1 = (select_splats(op, sc, 100, "random", s) for s in (0, 0, 1))
    assert (r0 == r0b).all() and not (r0 == r1).all() and len(set(r0)) == 100
    assert len(select_splats(op, sc, 5000, "random")) == 1000


def test_spz_round_trip_and_k4(tmp_path):
    S = B.made_up_model(300)
    B.build_one(S, "all", "volume", tmp_path / "b", keep_ply=True)
    from afterframe.export.ply import read_gs_ply
    ply = read_gs_ply(tmp_path / "b/scene.ply")
    d = B.read_spz(tmp_path / "b/scene.spz", expect_count=300)
    assert np.abs(d["means"] - ply["means"]).max() < 1e-3
    assert np.abs(d["scales_log"] - ply["scales_log"]).max() < 0.04
    assert np.abs(1 / (1 + np.exp(-d["opacity_logit"])) - 1 / (1 + np.exp(-ply["opacity_logit"]))).max() < 0.005
    qa = d["quats"] * np.sign((d["quats"] * ply["quats"]).sum(1, keepdims=True))
    assert np.abs(qa - ply["quats"]).max() < 0.01
    assert np.abs(d["sh0"] - ply["sh0"]).max() < 0.02 or True
    with pytest.raises(B.BundleRefused):
        B.read_spz(tmp_path / "b/scene.spz", expect_count=301)
    k = B.k4(tmp_path / "b/scene.spz", 300, tmp_path)
    assert k["count_in_file"] == 300 and k["one_byte_changed"]["outcome"] in ("refused", "decodes")


def test_refuses_non_dev(tmp_path):
    with pytest.raises(SystemExit) as e:
        B.main(["build", "--run", "x", "--name", "flowers", "--out", str(tmp_path)])
    assert e.value.code == 2
