"""Package C of run pq-20261114-guess: the shared reliability proxy and the virtual camera placement.

DESIGN.md sections 1 and 2 (placement) and 4 C. Pure CPU / numpy; depth_fn is a stub everywhere.
"""
import math

import numpy as np
import pytest

from afterframe.guess.proxy import K0, K1, kappa, reliability, smoothstep
from afterframe.guess.virtual_cams import look_at_w2c, place_round


# ---------------------------------------------------------------- section 1 known answers
CENTRES = np.array([[0.0, 0.0, 0.0], [1.0, 0.0, 0.0]])
DEPTHS = np.array([2.0, 4.0])


def test_constants():
    assert K0 == 0.025
    assert K1 == pytest.approx(0.075)


@pytest.mark.parametrize("eye, k_exp, r_exp", [
    ((0.0, 0.06, 0.0), 0.0300, 0.972),
    ((0.5, 0.1, 0.0), 0.12748, 0.0),
    ((0.0, 0.04, 0.0), 0.0200, 1.0),
])
def test_known_answers(eye, k_exp, r_exp):
    k = kappa(np.array(eye), CENTRES, DEPTHS)
    assert isinstance(k, float)
    assert k == pytest.approx(k_exp, abs=5e-6)
    r = reliability(k)
    assert isinstance(r, float)
    assert r == pytest.approx(r_exp, abs=5e-4)


def test_reliability_exactly_one_inside_frontier():
    assert reliability(0.0) == 1.0
    assert reliability(K0) == 1.0
    assert reliability(K1) == 0.0
    assert reliability(10.0) == 0.0
    assert 0.0 < reliability(0.05) < 1.0
    assert reliability(0.05) == pytest.approx(0.5)


def test_smoothstep():
    assert smoothstep(0.0, 1.0, -1.0) == 0.0
    assert smoothstep(0.0, 1.0, 2.0) == 1.0
    assert smoothstep(0.0, 1.0, 0.5) == pytest.approx(0.5)
    assert smoothstep(0.0, 1.0, 0.25) == pytest.approx(0.25 * 0.25 * 2.5)


def test_kappa_ignores_cameras_without_depth():
    c = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]])
    d = np.array([np.nan, 2.0])
    assert kappa(np.array([10.0, 0.2, 0.0]), c, d) == pytest.approx(0.1)
    with pytest.raises(ValueError):
        kappa(np.zeros(3), c, np.array([np.nan, 0.0]))
    with pytest.raises(ValueError):
        kappa(np.zeros(3), c, np.array([1.0]))


# ---------------------------------------------------------------- placement fixtures
W, H = 1024, 576


def _rig(n, spacing=0.5, depth=2.0, identical=False):
    """n cameras on a line along world x, all looking along +z, OpenCV axes (y down), up = (0,-1,0)."""
    c2w = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        c2w[i, 0, 3] = 0.0 if identical else i * spacing
    K = np.tile(np.array([[800.0, 0, W / 2], [0, 800.0, H / 2], [0, 0, 1]]), (n, 1, 1))
    names = [f"img_{i:04d}.jpg" for i in range(n)]
    depths = np.full(n, depth)
    up = -c2w[:, :3, 1].mean(0)
    return names, c2w, K, depths, up


def open_room(K, w2c, w, h):
    """Everything 2 units away, fully opaque: passes every free-space check."""
    return np.full((h, w), 2.0, np.float32), np.ones((h, w), np.float32)


def test_place_round_open_room_document():
    names, c2w, K, D, up = _rig(16)
    calls = []

    def fn(Ks, w2c, w, h):
        calls.append((np.array(Ks), np.array(w2c), w, h))
        return open_room(Ks, w2c, w, h)

    doc = place_round(1, 0.10, names, c2w, K, D, up, fn, parent_model="PARENT")
    assert doc["version"] == 1 and doc["round"] == 1 and doc["kappa_target"] == 0.10
    assert doc["W"] == W and doc["H"] == H and doc["parent_model"] == "PARENT"
    assert doc["anchors_tried"] == 4 and doc["anchors_skipped"] == 0
    assert [v["anchor"] for v in doc["views"]] == names[0::4]
    for i, v in enumerate(doc["views"]):
        assert v["name"] == f"r1_{i:05d}"
        assert v["file"] == f"render/r1_{i:05d}.png"
        w2c = np.array(v["w2c"])
        assert w2c.shape == (4, 4) and np.array(v["K"]).shape == (3, 3)
        a = names.index(v["anchor"])
        pos = np.linalg.inv(w2c)[:3, 3]
        off = pos - c2w[a, :3, 3]
        # offset length target * D_a, perpendicular to the anchor's forward axis
        assert np.linalg.norm(off) == pytest.approx(0.10 * 2.0)
        assert abs(off @ c2w[a, :3, 2]) < 1e-9
        # aimed at p = c_a + D_a * forward_a, no roll (camera x axis horizontal w.r.t. up)
        c2w_v = np.linalg.inv(w2c)
        p = c2w[a, :3, 3] + 2.0 * c2w[a, :3, 2]
        z = c2w_v[:3, 2]
        assert np.allclose(z, (p - pos) / np.linalg.norm(p - pos), atol=1e-9)
        assert abs(c2w_v[:3, 0] @ up) < 1e-9
        assert c2w_v[:3, 1] @ up < 0  # y_cam points down
        assert np.allclose(c2w_v[:3, :3].T @ c2w_v[:3, :3], np.eye(3), atol=1e-9)
        # kappa_proxy recorded against ALL training cameras
        assert v["kappa_proxy"] == pytest.approx(kappa(pos, c2w[:, :3, 3], D))
        assert 0.0 <= v["dir_deg"] < 360.0
    # depth_fn sees 256x144 and K scaled per axis
    Ks, w2c, w, h = calls[0]
    assert (w, h) == (256, 144)
    assert Ks[0, 0] == pytest.approx(800.0 * 256 / W) and Ks[1, 1] == pytest.approx(800.0 * 144 / H)
    assert Ks[0, 2] == pytest.approx(W / 2 * 256 / W) and Ks[1, 2] == pytest.approx(H / 2 * 144 / H)


def test_k_size_scales_native_intrinsics():
    names, c2w, K, D, up = _rig(4)
    K = K.copy()
    K[:, 0, :] *= 2.0  # native 2048 x 1152
    K[:, 1, :] *= 2.0
    seen = []
    doc = place_round(1, 0.10, names, c2w, K, D, up,
                      lambda Ks, w2c, w, h: (seen.append(np.array(Ks)), open_room(Ks, w2c, w, h))[1], K_size=(2048, 1152))
    assert np.allclose(doc["views"][0]["K"], _rig(4)[2][0])
    assert seen[0][0, 0] == pytest.approx(800.0 * 256 / W)


def test_rounds_use_different_anchor_offsets():
    names, c2w, K, D, up = _rig(16)
    for k, start in [(1, 0), (2, 1), (3, 2)]:
        doc = place_round(k, 0.05 * 2 ** (k - 1), names, c2w, K, D, up, open_room)
        assert [v["anchor"] for v in doc["views"]] == names[start::4]
        assert all(v["name"].startswith(f"r{k}_") for v in doc["views"])


def test_no_anchor_outside_names():
    names, c2w, K, D, up = _rig(13)
    for k in (1, 2, 3):
        doc = place_round(k, 0.1, names, c2w, K, D, up, open_room)
        assert set(v["anchor"] for v in doc["views"]) <= set(names)
        assert doc["anchors_tried"] == len(names[k - 1::4])


def test_deterministic_under_seed():
    names, c2w, K, D, up = _rig(16)
    a = place_round(2, 0.1, names, c2w, K, D, up, open_room)
    b = place_round(2, 0.1, names, c2w, K, D, up, open_room)
    assert a == b
    c = place_round(3, 0.1, names, c2w, K, D, up, open_room)
    assert [v["dir_deg"] for v in a["views"]] != [v["dir_deg"] for v in c["views"]]
    # the starting angle depends on the anchor index (seed 1000*k + a): same pose, different angle
    names2, c2w2, K2, D2, up2 = _rig(16, identical=True)
    d = place_round(1, 0.1, names2, c2w2, K2, D2, up2, open_room)
    assert len(set(round(v["dir_deg"], 6) for v in d["views"])) > 1


def test_bad_inputs_refused():
    names, c2w, K, D, up = _rig(8)
    with pytest.raises(ValueError):
        place_round(0, 0.1, names, c2w, K, D, up, open_room)
    with pytest.raises(ValueError):
        place_round(1, 0.1, names[:-1], c2w, K, D, up, open_room)
    with pytest.raises(ValueError):
        place_round(1, 0.0, names, c2w, K, D, up, open_room)
    with pytest.raises(ValueError):
        place_round(1, 0.1, names + names[:1], np.concatenate([c2w, c2w[:1]]), np.concatenate([K, K[:1]]),
                    np.concatenate([D, D[:1]]), up, open_room)  # duplicate names


# ---------------------------------------------------------------- each check rejects a stub wall
def _all_skipped(doc, n):
    assert doc["views"] == []
    assert doc["anchors_tried"] == n and doc["anchors_skipped"] == n


def test_wall_low_alpha_rejected():
    names, c2w, K, D, up = _rig(8)

    def fn(Ks, w2c, w, h):
        alpha = np.zeros((h, w), np.float32)
        alpha[: int(0.59 * h)] = 1.0  # 59 % opaque < 60 %
        return np.full((h, w), 2.0, np.float32), alpha

    doc = place_round(1, 0.1, names, c2w, K, D, up, fn)
    _all_skipped(doc, 2)
    assert doc["rejects"]["depth"] == 24


def test_wall_at_the_lens_rejected():
    names, c2w, K, D, up = _rig(8)

    def fn(Ks, w2c, w, h):
        d = np.full((h, w), 2.0, np.float32)
        d[: int(0.10 * h)] = 0.5  # 10 % of pixels at 0.25 * D_a: 5th percentile < 0.3 * D_a
        return d, np.ones((h, w), np.float32)

    _all_skipped(place_round(1, 0.1, names, c2w, K, D, up, fn), 2)


def test_wall_near_median_rejected():
    names, c2w, K, D, up = _rig(8)

    def fn(Ks, w2c, w, h):
        return np.full((h, w), 0.9, np.float32), np.ones((h, w), np.float32)  # median 0.45 * D_a < 0.5 * D_a

    _all_skipped(place_round(1, 0.1, names, c2w, K, D, up, fn), 2)


def test_free_space_thresholds_pass_just_inside():
    names, c2w, K, D, up = _rig(8)

    def fn(Ks, w2c, w, h):
        d = np.full((h, w), 1.01, np.float32)  # median 0.505 * D_a
        alpha = np.zeros((h, w), np.float32)
        alpha[: int(math.ceil(0.61 * h))] = 1.0
        d[0, :] = 0.61  # under 5 % of the opaque pixels: 5th percentile stays 1.01 >= 0.6
        d[alpha < 0.5] = 0.01  # transparent pixels never count
        return d, alpha

    doc = place_round(1, 0.1, names, c2w, K, D, up, fn)
    assert doc["anchors_skipped"] == 0 and len(doc["views"]) == 2


def test_wall_kappa_rejected():
    """A training camera with a huge depth sits next to every candidate: kappa < 0.75 * target everywhere."""
    names, c2w, K, D, up = _rig(8)
    D = D.copy()
    D[1] = 1e6
    doc = place_round(1, 0.1, names, c2w, K, D, up, open_room)
    _all_skipped(doc, 2)
    assert doc["rejects"]["kappa"] == 24


def test_wall_kappa_upper_bound():
    """The window is 0.75x..1.5x the target, both ends inclusive. Against the anchor itself kappa = target, so the upper end
    cannot bite through place_round; the helper is checked directly."""
    from afterframe.guess.virtual_cams import kappa_ok
    assert kappa_ok(0.1, 0.1) and kappa_ok(0.075, 0.1) and kappa_ok(0.15, 0.1)
    assert not kappa_ok(0.0749, 0.1) and not kappa_ok(0.1501, 0.1)


def test_wall_near_accepted_view_rejected():
    """Ten identical anchors; a stub admits only positions within +-15 deg of world +x around the anchor, so all
    candidates crowd one 30-deg arc (length about 0.52 * offset): at most 3 can be 0.25 * offset apart."""
    names, c2w, K, D, up = _rig(40, identical=True)
    target = 0.1

    def fn(Ks, w2c, w, h):
        pos = np.linalg.inv(w2c)[:3, 3]
        ang = math.degrees(math.atan2(pos[1], pos[0]))
        if abs(ang) <= 15.0 + 1e-9:
            return open_room(Ks, w2c, w, h)
        return np.zeros((h, w), np.float32), np.zeros((h, w), np.float32)

    doc = place_round(1, target, names, c2w, K, D, up, fn)
    assert doc["anchors_tried"] == 10
    assert 1 <= len(doc["views"]) <= 3
    assert doc["anchors_skipped"] == 10 - len(doc["views"])
    assert doc["rejects"]["near"] > 0
    pos = [np.linalg.inv(np.array(v["w2c"]))[:3, 3] for v in doc["views"]]
    for i in range(len(pos)):
        for j in range(i):
            assert np.linalg.norm(pos[i] - pos[j]) >= 0.25 * target * 2.0 - 1e-12


def test_max_views_cap():
    names, c2w, K, D, up = _rig(64)
    doc = place_round(1, 0.1, names, c2w, K, D, up, open_room, max_views=8)
    assert len(doc["views"]) == 8
    assert doc["anchors_tried"] == 8


def test_look_at_w2c_axes():
    up = np.array([0.0, -1.0, 0.0])
    w2c = look_at_w2c(np.array([1.0, 2.0, 3.0]), np.array([1.0, 2.0, 5.0]), up)
    assert np.allclose(w2c, np.array([[1, 0, 0, -1], [0, 1, 0, -2], [0, 0, 1, -3], [0, 0, 0, 1]], float))
