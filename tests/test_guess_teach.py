"""Teach saved views (guess layer G6), CPU checks: the viewer's pose text -> camera (known answers: two views saved in the real
viewer), the anchor rule and its fallbacks, the route (last station = the saved view, held-back poses never trained), the plan (a
view the viewer already shows faithfully is not taught), the hand-over to the chain (render_views pseudo_union and the trainer's own
pseudo-view loader accept the stations), the check renders, the proxy, the damage table, and the shell script (bash -n; --dry-run
prints every step in order and writes nothing; with stubbed GPU steps: a whole run, a rerun that resumes, reruns with other views or
other settings refused, a failing step that leaves no marker).

The GPU parts (gsplat renders, the repair model, the trainer) are stubbed."""
import json
import math
import os
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from afterframe.guess import render_views as R
from afterframe.guess import teach as T

REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "tools" / "guess_teach.sh"
PY = "/home/star/Projects/Afterframe/.venv/bin/python"
# the up vector of the owner's room bundle (runs/make/owner_room4/all3/bundle/scene.json, six decimals) and two views saved in the
# real viewer on that bundle, with the look vector the page itself reported (view.json, four decimals)
ROOM_UP = [-0.122565, -0.957359, -0.261613]
SAVED = [("-0.1062,0.8852,-4.8479,-4.9059,-0.7182,f", [0.8140, 0.5044, 0.2880]),
         ("0.6003,-0.0573,-0.6852,-0.6881,-0.1083,f", [-0.6133, -0.0243, 0.7894])]
COUCH_URL = "http://localhost:5391/?bundle=owner_room4_all3&tidy=0&pose=-0.1062%2C0.8852%2C-4.8479%2C-4.9059%2C-0.7182%2Cf&fov=photo"
PW, PH = 1920, 1080


# ---------------------------------------------------------------- fixtures

def line_cameras(n=51, step=0.02):
    """n filmed cameras on the x axis, all looking along +z (OpenCV axes = world axes, so the scene's up is -y); D_i = 3."""
    c2w = np.tile(np.eye(4), (n, 1, 1))
    c2w[:, 0, 3] = np.arange(n) * step
    K = np.tile(np.array([[1000.0, 0, PW / 2], [0, 1000.0, PH / 2], [0, 0, 1]]), (n, 1, 1))
    return [f"frame_{i:05d}.jpg" for i in range(n)], c2w, K, np.full(n, 3.0)


def ed_const(depth=3.0, alpha=1.0):
    def fn(K, w2c, w, h):
        return np.full((h, w), depth), np.full((h, w), alpha)
    return fn


def text_at(pos, look, up=(0.0, -1.0, 0.0)):
    y, p = T.yaw_pitch(up, look)
    return T.pose_text(pos, y, p)


def far_plan(extra=()):
    names, c2w, K, D = line_cameras()
    entries = [(1, text_at([0.5, 0.0, -1.5], [0.0, 0.0, 1.0]))] + [(i + 2, t) for i, t in enumerate(extra)]
    return T.plan_doc(entries, names, c2w, K, (PW, PH), D, ed_const()), names, c2w


# ---------------------------------------------------------------- pose text

def test_parse_pose_forms_and_refusals():
    p = T.parse_pose(COUCH_URL)
    assert p["position"] == [-0.1062, 0.8852, -4.8479] and p["yaw"] == -4.9059 and p["pitch"] == -0.7182 and p["mode"] == "f"
    assert p["text"] == SAVED[0][0]
    assert T.parse_pose(" 1,2,3,0.5,-0.25,w ")["mode"] == "w"
    assert T.parse_pose("1,2,3,0.5,-0.25")["text"] == "1.0000,2.0000,3.0000,0.5000,-0.2500,f"
    assert T.parse_pose("?pose=1,2,3,0.5,-0.25,f#x")["position"] == [1.0, 2.0, 3.0]
    for bad in ("snap,12", "http://h/?pose=snap%2C3", "1,2,3,4", "1,2,x,4,5", "1,2,nan,4,5", "1,2,inf,4,5", ""):
        with pytest.raises(ValueError):
            T.parse_pose(bad)


def test_views_file_skips_comments(tmp_path):
    f = tmp_path / "v.txt"
    f.write_text("# the couch\n\n" + COUCH_URL + "\n  # another\n1,2,3,0,0\n")
    assert T.read_views_file(f) == [(3, COUCH_URL, None), (5, "1,2,3,0,0", "another")]     # a blank line cuts the note off
    f.write_text("# header\n# V1 owner-saved\n" + COUCH_URL + "\n1,2,3,0,0\n#\n4,5,6,0,0\n")
    got = T.read_views_file(f)
    assert [g[2] for g in got] == ["V1 owner-saved", None, None] and [g[0] for g in got] == [3, 4, 6]
    assert T.check_views(got) == 3
    with pytest.raises(ValueError, match="line 2"):
        T.check_views([(1, "1,2,3,0,0", None), (2, "snap,4", None)])
    with pytest.raises(ValueError):
        T.check_views([])
    with pytest.raises(ValueError, match="line 5"):                     # straight down is caught by the early check too
        T.check_views([(5, f"0.5,0,-1.5,0,{-math.pi / 2!r}", None)])


def test_look_dir_reproduces_the_views_saved_in_the_real_viewer():
    for text, look in SAVED:
        p = T.parse_pose(text)
        got = T.look_dir(ROOM_UP, p["yaw"], p["pitch"])
        assert np.abs(got - np.array(look)).max() < 1e-4, (text, got)


def test_yaw_pitch_is_the_inverse_of_look_dir():
    rng = np.random.default_rng(0)
    for up in (ROOM_UP, [0, -1, 0], [0.95, 0.2, 0.1]):        # the last one takes the viewer's other basis branch (up close to x)
        for _ in range(20):
            yaw, pitch = rng.uniform(-math.pi, math.pi), rng.uniform(-1.4, 1.4)
            y2, p2 = T.yaw_pitch(up, T.look_dir(up, yaw, pitch))
            assert abs(p2 - pitch) < 1e-9 and abs(math.remainder(y2 - yaw, 2 * math.pi)) < 1e-9
    with pytest.raises(ValueError):
        T.yaw_pitch([0, -1, 0], [0, -1, 0])


def test_look_w2c_is_the_viewers_camera():
    up = T._unit(ROOM_UP)
    pos, look = np.array([0.3, -1.2, 2.0]), T.look_dir(ROOM_UP, 0.7, -0.4)
    m = T.look_w2c(pos, look, up)
    Rm = m[:3, :3]
    assert np.allclose(Rm @ Rm.T, np.eye(3), atol=1e-12) and np.linalg.det(Rm) > 0.999
    c2w = np.linalg.inv(m)
    assert np.allclose(c2w[:3, 3], pos) and np.allclose(c2w[:3, 2], look)
    assert abs(c2w[:3, 0] @ up) < 1e-12            # no roll: the camera's x axis is level
    assert c2w[:3, 1] @ up < 0                     # OpenCV y points down
    assert np.allclose(c2w[:3, 0], np.cross(look, up) / np.linalg.norm(np.cross(look, up)))   # three.js lookAt: right = forward x up
    with pytest.raises(ValueError):
        T.look_w2c(pos, up, up)


# ---------------------------------------------------------------- anchor, route

def test_pick_anchor_rules_and_fallbacks():
    names, c2w, K, D = line_cameras()
    pos, look = np.array([0.5, 0.0, -1.5]), np.array([0.0, 0.0, 1.0])
    a = T.pick_anchor(pos, look, pos + 3 * look, c2w, K, (PW, PH))
    assert a["rule"] == "subject" and a["index"] == 25 and abs(a["distance"] - 1.5) < 1e-12 and a["n_subject"] == 51
    assert a["nearest_distance"] == a["distance"] == a["subject_camera_distance"]
    # the nearest camera has its back to the subject: the nearest one that has the subject in its picture is taken instead ...
    turned = c2w.copy()
    turned[20:31, :3, 0] *= -1
    turned[20:31, :3, 2] *= -1
    b = T.pick_anchor(pos, look, pos + 3 * look, turned, K, (PW, PH))
    assert b["rule"] == "subject" and b["index"] in (19, 31) and b["n_subject"] == 40 and b["view_angle_deg"] < 1e-6
    assert b["distance"] > b["nearest_distance"] == 1.5
    # ... and the anchor's own viewing direction is NOT part of the rule: cameras looking 90 degrees off, subject still in their picture
    side = c2w.copy()
    side[:, :3, 0], side[:, :3, 2] = np.array([0.0, 0.0, -1.0]), np.array([1.0, 0.0, 0.0])      # every camera looks along +x
    c = T.pick_anchor(np.array([0.5, 0.0, -0.4]), look, np.array([3.0, 0.0, 0.0]), side, K, (PW, PH))
    assert c["rule"] == "subject" and c["index"] == 25 and abs(c["view_angle_deg"] - 90.0) < 1e-6
    # only far cameras have the subject (more than ANCHOR_FAR times the nearest distance): the nearest camera, and the reason
    far = c2w.copy()
    far[5:, :3, 0] *= -1
    far[5:, :3, 2] *= -1                                               # only cameras 0..4 (x <= 0.08) still look at the subject
    near_pos = np.array([0.9, 0.0, -0.1])
    d = T.pick_anchor(near_pos, look, near_pos + 3 * look, far, K, (PW, PH))
    assert d["rule"] == "nearest-subject-far" and d["index"] == 45 and abs(d["distance"] - 0.1) < 1e-9
    assert d["subject_camera_distance"] > T.ANCHOR_FAR * d["distance"] and d["n_subject"] == 5
    # exactly at the bound the subject camera is still taken
    e = T.pick_anchor(np.array([0.08, 0.0, -0.1]), look, np.array([0.08, 0.0, 2.9]), far, K, (PW, PH))
    assert e["rule"] == "subject" and e["index"] == 4
    # nobody has the subject in the picture: the nearest camera
    g = T.pick_anchor(pos, look, np.array([500.0, 0.0, 1.0]), c2w, K, (PW, PH))
    assert g["rule"] == "nearest-no-subject" and g["index"] == 25 and g["n_subject"] == 0 and g["subject_camera_distance"] is None
    with pytest.raises(ValueError):
        T.pick_anchor(pos, look, pos + look, c2w, K[0], (PW, PH))      # one K for many cameras is refused, not mis-indexed


def test_pick_anchor_uses_each_cameras_own_K():
    names, c2w, K, D = line_cameras()
    pos, look = np.array([0.5, 0.0, -1.5]), np.array([0.0, 0.0, 1.0])
    subject = np.array([2.3, 0.0, 1.5])                                 # 1.8 to the side of camera 25, 1.5 in front: u = 960 + f * 1.2
    assert T.pick_anchor(pos, look, subject, c2w, K, (PW, PH))["index"] != 25      # f = 1000: u = 2160, outside for camera 25
    wide = K.copy()
    wide[25, 0, 0] = 700.0                                              # camera 25 alone has a wider lens: u = 1800, inside
    a = T.pick_anchor(pos, look, subject, c2w, wide, (PW, PH))
    assert a["index"] == 25 and a["rule"] == "subject"


def test_stations_per_round_follows_the_route_length():
    assert T.stations_per_round(0.0, 0.02) == T.M_LO and T.stations_per_round(0.1, 0.02) == T.M_LO
    assert T.stations_per_round(1.5, 0.02) == 6                     # ceil(1.5 / (3 * 4.5 * 0.02)) = ceil(5.56)
    assert T.stations_per_round(0.81, 0.02) == 3 and T.stations_per_round(0.82, 0.02) == 4      # the step at 3 * 0.27
    assert T.stations_per_round(1.0, 0.0146) == 6                   # ceil(1.0 / 0.1971) = ceil(5.07)
    assert T.stations_per_round(1.97, 0.0146) == 10                 # ceil(9.995): the last value before the cap matters
    assert T.stations_per_round(100.0, 0.02) == T.M_HI              # capped: such a route's stations are further apart
    with pytest.raises(ValueError):
        T.stations_per_round(1.0, 0.0)


def test_route_ends_at_the_saved_view_and_check_poses_are_never_trained():
    up = np.array([0.0, -1.0, 0.0])
    pos, look = np.array([0.5, 0.2, -1.5]), T._unit([0.1, 0.05, 1.0])
    subject, p0 = pos + 3.0 * look, np.array([0.5, 0.0, 0.0])
    for m in (2, 3, 6, 10):
        cams = T.route_cameras("v1", pos, look, subject, 3.0, p0, up, m)
        tr = [c for c in cams if c["kind"] == "trained"]
        assert len(tr) == 3 * m and [c["round"] for c in tr] == [r for r in (1, 2, 3) for _ in range(m)]
        assert len({c["name"] for c in cams}) == len(cams)
        last = tr[-1]
        assert last["is_view"] and sum(c["is_view"] for c in cams) == 1
        assert np.allclose(np.asarray(last["w2c"]), T.look_w2c(pos, look, up), atol=1e-12)     # the saved view itself, exactly
        for c in cams:
            Rm = np.asarray(c["w2c"])[:3, :3]
            assert np.allclose(Rm @ Rm.T, np.eye(3), atol=1e-9) and np.linalg.det(Rm) > 0
            assert np.allclose(np.linalg.inv(np.asarray(c["w2c"]))[:3, 3], c["position"], atol=1e-9)
        for c in tr[:-1]:                                              # every station looks at the subject, from the segment
            z = np.linalg.inv(np.asarray(c["w2c"]))[:3, 2]
            assert np.allclose(z, T._unit(subject - np.array(c["position"])), atol=1e-9)
            assert np.allclose(c["position"], (1 - c["frac"]) * p0 + c["frac"] * pos, atol=1e-12)
        trained_pos = np.array([c["position"] for c in tr])
        held = [c for c in cams if c["kind"] == "held"]
        around = [c for c in cams if c["kind"] == "around"]
        assert 1 <= len(held) <= T.N_HELD and len(around) == 4 and all(c["round"] is None for c in held + around)
        gap = np.linalg.norm(pos - p0) / (3 * m)
        for c in held:                                                 # half a station gap from the nearest trained position
            dmin = np.linalg.norm(trained_pos - np.array(c["position"]), axis=1).min()
            assert abs(dmin - gap / 2) < 1e-9, (m, c["name"], dmin)
        side = [c for c in around if "_side_" in c["name"]]
        turn = [c for c in around if "_turn_" in c["name"]]
        for c in side:
            assert abs(np.linalg.norm(np.array(c["position"]) - pos) - T.AROUND_SIDE * 3.0) < 1e-12
        y0, p0_ = T.yaw_pitch(up, look)
        for c in turn:                                                 # a turn in YAW (about the scene's up): same pitch, yaw +-15 deg
            z = np.linalg.inv(np.asarray(c["w2c"]))[:3, 2]
            y1, p1_ = T.yaw_pitch(up, z)
            assert np.allclose(c["position"], pos) and abs(p1_ - p0_) < 1e-9
            assert abs(abs(math.degrees(math.remainder(y1 - y0, 2 * math.pi))) - T.AROUND_TURN_DEG) < 1e-6


def test_turn_poses_keep_the_pitch_of_a_steep_view():
    up = T._unit(ROOM_UP)
    p = T.parse_pose(SAVED[0][0])                                      # the couch view looks 41 degrees down
    look = T.look_dir(up, p["yaw"], p["pitch"])
    cams = T.route_cameras("v1", np.array(p["position"]), look, np.array(p["position"]) + 2.0 * look, 2.0, np.zeros(3), up, 2)
    for c in [c for c in cams if "_turn_" in c["name"]]:
        y1, p1_ = T.yaw_pitch(up, np.linalg.inv(np.asarray(c["w2c"]))[:3, 2])
        assert abs(p1_ - p["pitch"]) < 1e-9 and abs(abs(math.degrees(math.remainder(y1 - p["yaw"], 2 * math.pi))) - 15.0) < 1e-6
        ang = math.degrees(math.acos(np.clip(np.linalg.inv(np.asarray(c["w2c"]))[:3, 2] @ look, -1, 1)))
        assert 11.0 < ang < 11.6                                       # 15 deg of yaw is only 11.3 deg of view change at this pitch


# ---------------------------------------------------------------- the plan

def test_plan_teaches_far_views_and_skips_views_the_viewer_shows_faithfully():
    near = text_at([0.5, 0.0, -0.03], [0.0, 0.0, 1.0])                 # kappa 0.01 <= K0: r = 1
    plan, names, c2w = far_plan(extra=[near])
    v1, v2 = plan["views"]
    assert v1["taught"] and v1["r"] == 0.0 and v1["anchor"] == names[25] and v1["anchor_rule"] == "subject" and v1["note"] is None
    assert abs(v1["station_gap"] - 1.5 / 18) < 1e-12 and abs(v1["station_gap_spacings"] - 1.5 / 18 / 0.02) < 1e-9
    assert abs(v1["subject_depth"] - 3.0) < 1e-12 and not v1["subject_fallback"]
    assert np.allclose(v1["subject"], [0.5, 0.0, 1.5], atol=1e-6)
    assert v1["stations_per_round"] == 6 and v1["n_trained"] == 18 and v1["n_free_space_ok"] == 18
    assert abs(v1["nearest_spacings"] - 75.0) < 1e-6 and abs(plan["spacing"] - 0.02) < 1e-12
    assert not v2["taught"] and v2["r"] == 1.0 and "filmed picture" in v2["reason"]
    assert {c["view"] for c in plan["cameras"]} == {"v1"}              # a skipped view gets no camera at all
    Kr = R.scale_K(np.array([[1000.0, 0, PW / 2], [0, 1000.0, PH / 2], [0, 0, 1]]), 1024 / PW, 576 / PH)
    assert all(np.allclose(c["K"], Kr) and c["anchor"] == names[25] for c in plan["cameras"])
    assert plan["label"] == T.LABEL and plan["n_train"] == 51 and (plan["W"], plan["H"]) == (1024, 576)
    assert np.allclose(plan["up"], [0, -1, 0])


def test_plan_fallback_depth_duplicates_and_refusals():
    names, c2w, K, D = line_cameras()
    far = text_at([0.5, 0.0, -1.5], [0.0, 0.0, 1.0])
    y, pt = T.yaw_pitch([0.0, -1.0, 0.0], [0.0, 0.0, 1.0])
    alias = T.pose_text([0.5, 0.0, -1.5], y + 2 * math.pi, pt, "w")     # the same camera: walk mode, yaw one turn on
    assert alias != far
    plan = T.plan_doc([(1, far, "V1 owner-saved"), (2, far), (3, alias, "RULE-MADE")], names, c2w, K, (PW, PH), D,
                      ed_const(depth=9.0, alpha=0.0))
    v1, v2, v3 = plan["views"]
    assert v1["subject_fallback"] and v1["subject_alpha_share"] == 0.0 and abs(v1["subject_depth"] - 3.0) < 1e-12   # median D_i
    assert v1["n_free_space_ok"] == 0                                  # the free-space reading is recorded, never enforced
    assert v1["note"] == "V1 owner-saved" and v3["note"] == "RULE-MADE"
    assert not v2["taught"] and v2["reason"] == "the same view as v1"
    assert not v3["taught"] and v3["reason"] == "the same view as v1"   # found by the camera, not by the text
    with pytest.raises(ValueError, match="line 9"):                     # straight down: no defined roll; the line is named
        T.plan_doc([(9, f"0.5,0,-1.5,0,{-math.pi / 2!r}")], names, c2w, K, (PW, PH), D, ed_const())
    down = T.plan_doc([(1, T.pose_text([0.5, 0.0, -1.5], 0.0, -math.pi / 2))], names, c2w, K, (PW, PH), D, ed_const())
    assert down["views"][0]["taught"]                                   # the viewer's own four decimals never reach that case
    near = text_at([0.5, 0.0, -0.03], [0.0, 0.0, 1.0])
    with pytest.raises(ValueError, match="no view to teach"):
        T.plan_doc([(1, near)], names, c2w, K, (PW, PH), D, ed_const())
    with pytest.raises(ValueError, match="line 7"):
        T.plan_doc([(7, "snap,3")], names, c2w, K, (PW, PH), D, ed_const())
    with pytest.raises(ValueError):
        T.plan_doc([], names, c2w, K, (PW, PH), D, ed_const())
    with pytest.raises(ValueError):
        T.plan_doc([(1, far)], names, c2w, K, (PW, PH), D[:-1], ed_const())


def test_plan_uses_the_anchors_K_for_the_route_and_the_nearest_cameras_K_for_the_depth_read():
    names, c2w, K, D = line_cameras()
    K = K.copy()
    K[:, 0, 0] = 1000.0 + np.arange(len(K))                             # every camera its own focal length
    turned = c2w.copy()
    turned[20:31, :3, 0] *= -1
    turned[20:31, :3, 2] *= -1                                          # the nearest camera (25) has its back to the subject
    seen_K = []

    def ed(Kd, w2c, w, h):
        seen_K.append(float(Kd[0, 0]))
        return np.full((h, w), 3.0), np.full((h, w), 1.0)

    plan = T.plan_doc([(1, text_at([0.5, 0.0, -1.5], [0.0, 0.0, 1.0]))], names, turned, K, (PW, PH), D, ed)
    v = plan["views"][0]
    i_a = names.index(v["anchor"])
    assert v["nearest_camera"] == names[25] and i_a in (19, 31) and v["anchor_rule"] == "subject"
    want = (1000.0 + i_a) * 1024 / PW
    assert all(abs(c["K"][0][0] - want) < 1e-9 for c in plan["cameras"])           # the route: the anchor's lens at 1024 x 576
    assert abs(seen_K[0] - 1025.0 * 256 / PW) < 1e-9                                # the subject depth: the nearest camera's lens at 256 x 144
    assert all(abs(k - (1000.0 + i_a) * 256 / PW) < 1e-9 for k in seen_K[1:])       # the free-space readings: the anchor's


def test_start_doc_needs_the_same_photos_and_a_guess_model(tmp_path):
    f = {"train_names": ["a.jpg", "b.jpg"]}
    ok = T.start_doc(f, {"train_names": ["a.jpg", "b.jpg"], "guess": {"init_ckpt": "x"}}, tmp_path / "s", tmp_path / "f", "ab" * 32)
    assert ok["n_train"] == 2 and ok["start_ckpt_sha256"] == "ab" * 32 and ok["label"] == T.LABEL
    assert T.start_doc(f, f, tmp_path / "f", tmp_path / "f", "0")["start_model"] == str((tmp_path / "f").resolve())   # F itself is allowed
    with pytest.raises(ValueError, match="differ"):
        T.start_doc(f, {"train_names": ["a.jpg"], "guess": {}}, tmp_path / "s", tmp_path / "f", "0")
    with pytest.raises(ValueError, match="neither"):
        T.start_doc(f, {"train_names": ["a.jpg", "b.jpg"]}, tmp_path / "s", tmp_path / "f", "0")


# ---------------------------------------------------------------- hand-over to the chain

def test_stations_go_through_the_chain_render_pseudo_union_and_the_trainers_loader(tmp_path):
    from afterframe.recon.train_a2 import load_pseudo_cams
    plan, names, c2w = far_plan()
    images = tmp_path / "images"
    images.mkdir()
    for n in names:
        Image.new("RGB", (16, 9), (10, 20, 30)).save(images / n)
    td = tmp_path / "teach"
    calls = []

    def rgb(K, w2c, W, H):
        calls.append((W, H))
        return np.full((H, W, 3), 7, np.uint8)

    seen = set()
    for k in (1, 2, 3):
        rd = td / f"round_{k}"
        doc = T.cams_doc(plan, k, tmp_path / "parent")
        assert doc["round"] == k and len(doc["views"]) == 6 and doc["version"] == 1 and doc["parent_model"] == str(tmp_path / "parent")
        assert not ({v["name"] for v in doc["views"]} & seen)          # each round's stations are new
        seen |= {v["name"] for v in doc["views"]}
        rd.mkdir(parents=True)
        (rd / "cams.json").write_text(json.dumps(doc))
        jobs = R.render_round(doc, rd, rgb, names, c2w, images)
        assert len(jobs) == 6 and all(Path(j[1]).parent == images.resolve() for j in jobs)     # references = training photos only
        for _, _, out in jobs:                                         # stand-in for the repair model
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Image.new("RGB", (1024, 576), (9, 9, 9)).save(out)
    assert set(calls) == {(1024, 576)} and len(seen) == 18
    with pytest.raises(ValueError):
        T.cams_doc(plan, 4, tmp_path / "parent")
    union = R.pseudo_union(td, 3)
    assert union["n_views"] == 18 and union["rounds"] == [1, 2, 3]
    pf = td / "round_3" / "pseudo_all.json"
    pf.write_text(json.dumps(union))
    views, sha = load_pseudo_cams(pf, names)                            # the trainer's own validation (rigid pose, K, file, size)
    assert len(views) == 18 and len(sha) == 64


# ---------------------------------------------------------------- check renders, proxy, damage, report

def fake_check(tmp_path, change=None):
    """A finished target folder with stub pictures: the 'start' model's repaints differ from its renders by 9, the 'taught'
    model's by 4 (so taught is below start at every check pose), the faithful model's by 12."""
    change = change or {"faithful": 12, "start": 9, "taught": 4}
    plan, names, c2w = far_plan(extra=[text_at([0.5, 0.0, -0.03], [0.0, 0.0, 1.0])])
    td = tmp_path / "teach"
    td.mkdir(parents=True)
    (td / "plan.json").write_text(json.dumps(plan))
    level = {"faithful": 40, "start": 80, "taught": 120}
    jobs = T.check_render(plan, [(lab, lab) for lab in level], td / "check",
                          lambda run: (lambda K, w2c, W, H: np.full((H, W, 3), level[run], np.uint8)))
    for src, dst in jobs:
        lab = Path(src).parent.name
        Path(dst).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(np.full((576, 1024, 3), level[lab] + change[lab], np.uint8)).save(dst)
    return td, plan, jobs


def test_check_render_job_list_and_proxy(tmp_path):
    td, plan, jobs = fake_check(tmp_path)
    cams = T.check_cameras(plan)
    assert len(cams) == 1 + 5 + 4 and sum(c.get("is_view", False) for c in cams) == 1 and all(c["view"] == "v1" for c in cams)
    assert len(jobs) == 3 * len(cams)
    lines = (td / "check" / "difix_noref.tsv").read_text().splitlines()
    assert len(lines) == len(jobs) and all(len(ln.split("\t")) == 2 for ln in lines)
    src, dst = lines[0].split("\t")
    assert Path(src).is_file() and Path(dst).parts[-3:-1] == ("repaint", "faithful") and Path(src).name == Path(dst).name
    assert T.check_repaired(td / "check" / "difix_noref.tsv") == []
    assert T.repaint_change(src, dst) == 12.0
    Path(dst).unlink()
    bad = Path(lines[1].split("\t")[1])
    bad.write_bytes(b"not a picture")
    probs = T.check_repaired(td / "check" / "difix_noref.tsv")
    assert len(probs) == 2 and not bad.exists()                         # the undecodable one is deleted, both are named
    with pytest.raises(ValueError):
        T.check_render(plan, [("repaint", "x")], td / "c2", lambda run: None)
    with pytest.raises(ValueError):
        T.check_render(plan, [("a", "x"), ("a", "y")], td / "c2", lambda run: None)
    a, b = tmp_path / "a.png", tmp_path / "b.png"
    Image.new("RGB", (8, 8)).save(a)
    Image.new("RGB", (9, 8)).save(b)
    with pytest.raises(ValueError):
        T.repaint_change(a, b)


def test_check_render_starts_clean(tmp_path):
    td, plan, jobs = fake_check(tmp_path)
    stale = td / "check" / "repaint" / "taught" / "old.png"
    assert stale.parent.is_dir()
    stale.write_bytes(b"x")
    T.check_render(plan, [("taught", "taught")], td / "check", lambda run: (lambda K, w2c, W, H: np.zeros((H, W, 3), np.uint8)))
    assert not (td / "check" / "repaint").exists()                      # no repaint of an older render can be reused


def test_damage_table_known_answer_and_summary():
    names = [f"f{i}.jpg" for i in range(4)]
    photo = np.full((6, 8, 3), 100, np.uint8)
    off = {"start": [10, 10, 10, 10], "taught": [10, 20, 10, 40], "faithful": [5, 5, 5, 5]}
    psnr = T.damage_table(names, lambda i: photo,
                          [(lab, (lambda i, lab=lab: np.full((6, 8, 3), 100 + off[lab][i], np.uint8))) for lab in off])
    want = lambda d: 20 * math.log10(255.0 / d)                         # a constant offset d of 255: PSNR = 20 log10(255 / d)
    assert np.allclose(psnr["start"], [want(10)] * 4, atol=1e-3) and abs(psnr["taught"][3] - want(40)) < 1e-3
    s = T.damage_summary(names, psnr, "start")
    t = s["vs_base"]["taught"]
    assert s["n"] == 4 and "start" not in s["vs_base"]
    assert abs(t["min"] - (want(40) - want(10))) < 1e-3 and t["worst"][0]["name"] == "f3.jpg" and t["worst"][1]["name"] == "f1.jpg"
    assert t["n_loss_over_0.5"] == 2 and t["n_loss_over_1"] == 2 and t["n_loss_over_2"] == 2 and t["share_loss_over_1"] == 0.5
    assert s["vs_base"]["faithful"]["mean"] > 0 and abs(s["models"]["start"]["mean"] - want(10)) < 1e-3
    with pytest.raises(ValueError):
        T.damage_summary(names, psnr, "nobody")
    with pytest.raises(ValueError):
        T.damage_table(names, lambda i: photo, [("x", lambda i: np.zeros((6, 9, 3), np.uint8))])


def test_report_counts_and_sheets(tmp_path):
    td, plan, jobs = fake_check(tmp_path)
    (td / "check" / "damage.json").write_text(json.dumps({"n": 4, "base": "start", "every": 1, "models": {}, "vs_base": {}, "psnr": {}}))
    (td / "steps.tsv").write_text("plan\t2.50\ta\tb\t0\nr1_train\t60.25\ta\tb\t0\n")
    doc = T.report(td)
    v1, v2 = doc["views"]
    assert v1["taught"] and v1["proxy_view"] == {"faithful": 12.0, "start": 9.0, "taught": 4.0}
    assert v1["held_taught_below_start"] == v1["n_held"] == 5 and v1["around_taught_below_start"] == v1["n_around"] == 4
    assert not v2["taught"] and "filmed picture" in v2["reason"]
    assert doc["totals"] == {"taught_views": 1, "skipped_views": 1, "held_taught_below_start": 5, "n_held": 5,
                             "around_taught_below_start": 4, "n_around": 4}
    assert doc["label"] == T.LABEL and doc["damage"]["base"] == "start" and "psnr" not in doc["damage"]
    assert doc["seconds"]["total"] == 62.75
    assert len(doc["sheets"]) == 2 and all(Path(s).is_file() and Image.open(s).size[0] > 500 for s in doc["sheets"])
    # taught NOT below start: the counts follow the pictures
    td2, _, _ = fake_check(tmp_path / "b", change={"faithful": 12, "start": 3, "taught": 4})
    d2 = T.report(td2)
    assert d2["views"][0]["held_taught_below_start"] == 0 and d2["totals"]["around_taught_below_start"] == 0


# ---------------------------------------------------------------- the shell script

def _dry_env(tmp_path):
    for m in ("f", "start"):
        (tmp_path / m).mkdir()
        (tmp_path / m / "config.json").write_text(json.dumps({"scene": str(tmp_path / "scene"), "images": "images_2",
                                                              "train_names": ["a.jpg"]}))
    views = tmp_path / "views.txt"
    views.write_text(COUCH_URL + "\n")
    env = dict(os.environ, GUESS_F=str(tmp_path / "f"), GUESS_START=str(tmp_path / "start"), GUESS_OUT_ROOT=str(tmp_path / "out"),
               GUESS_PY=PY, CUDA_VISIBLE_DEVICES="", GUESS_ALLOW_ANY_OUT="1")
    return views, env


def test_script_syntax():
    assert subprocess.run(["bash", "-n", str(SCRIPT)]).returncode == 0


def test_script_dry_run_prints_every_step_in_order_and_writes_nothing(tmp_path):
    views, env = _dry_env(tmp_path)
    before = sorted(p.name for p in tmp_path.iterdir())
    r = subprocess.run(["bash", str(SCRIPT), "--dry-run", "demo", str(views)], capture_output=True, text=True, env=env, cwd=REPO)
    assert r.returncode == 0, r.stderr
    plans = [ln.split()[1] for ln in r.stdout.splitlines() if ln.startswith("PLAN ")]
    want = ["prepare", "plan"] + [f"r{k}_{s}" for k in (1, 2, 3) for s in ("cams", "render", "difix", "pseudo", "train")] \
        + ["export", "check_render", "check_difix", "damage", "report", "end:"]
    assert plans == want
    assert sorted(p.name for p in tmp_path.iterdir()) == before          # nothing written, not even the output folder
    out = r.stdout
    assert "--mode noref --size 1024x576 --seed 0" in out and "--pseudo-weight 0.5 --pseudo-every 3" in out
    assert f"--init-ckpt {tmp_path / 'start'}" in out                   # round 1 starts from the start guess model ...
    assert f"--init-ckpt {tmp_path / 'out' / 'demo' / 'round_1' / 'model'}" in out and "--steps 2000 --seed 0" in out   # ... round 2 from round 1
    r1 = [ln for ln in out.splitlines() if ln.startswith("PLAN r1_render")][0]
    assert f"--model {tmp_path / 'start'}" in r1 and f"--anchor-model {tmp_path / 'f'}" in r1
    assert "images_2" in out and str(tmp_path / "scene") in out


def test_script_refuses_bad_arguments(tmp_path):
    views, env = _dry_env(tmp_path)
    run = lambda *a, **e: subprocess.run(["bash", str(SCRIPT), *a], capture_output=True, text=True, env=dict(env, **e), cwd=REPO)
    assert run("--dry-run", "bad name", str(views)).returncode == 2
    assert run("--dry-run", "demo", str(tmp_path / "missing.txt")).returncode == 2
    assert run("--dry-run", "demo").returncode == 2
    assert run("--dry-run", "demo", str(views), GUESS_START=str(tmp_path / "nowhere")).returncode == 1
    r = run("--dry-run", "demo", str(views), GUESS_ALLOW_ANY_OUT="0")    # an output folder outside runs/guess is refused
    assert r.returncode == 2 and "not under" in r.stderr
    r = run("--dry-run", "demo", str(views), GUESS_ALLOW_ANY_OUT="0", GUESS_OUT_ROOT=str(REPO / "runs" / "make" / "owner_room4"))
    assert r.returncode == 2 and "not under" in r.stderr
    # a folder that this script did not make (a guess_chain folder has the same marker names) is refused, and so is an output
    # folder that would hold one of its own inputs
    chain = tmp_path / "out" / "oldchain"
    (chain / "done").mkdir(parents=True)
    (chain / "done" / "prepare").write_text("")
    r = run("--dry-run", "oldchain", str(views))
    assert r.returncode == 3 and "not made by this script" in r.stderr
    r = run("--dry-run", "demo", str(views), GUESS_START=str(tmp_path / "out" / "demo" / "round_3" / "model"))
    assert r.returncode == 2 and "inside the output folder" in r.stderr
    bad = tmp_path / "bad.txt"
    bad.write_text(COUCH_URL + "\nsnap,3\n")                             # a line that cannot be taught is caught before anything runs
    r = run("--dry-run", "demo", str(bad))
    assert r.returncode == 2 and "line 2" in r.stderr


# the GPU steps stubbed; every CPU step (check-views, prepare, start, cams, pseudo, check-repaired, report) runs for real
FAKE_GPU = r"""
import json, os, sys
from pathlib import Path
import numpy as np
from PIL import Image
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write(" ".join(a) + "\n")
def opt(k):
    return a[a.index(k) + 1]
mod = a[1]
if mod == "afterframe.recon.train_a2":
    if os.environ.get("FAKE_TRAIN_FAIL"):
        sys.exit(9)
    o = Path(opt("--out")); o.mkdir(parents=True, exist_ok=True)
    assert Path(opt("--pseudo-cams")).is_file() and Path(opt("--init-ckpt"), "ckpt.pt").is_file()
    for f in ("ckpt.pt", "config.json", "metrics.json"):
        (o / f).write_text("{}")
    sys.exit(0)
if mod == "afterframe.guess.export_guess":
    o = Path(opt("--out")); o.mkdir(parents=True, exist_ok=True)
    (o / "scene.json").write_text(json.dumps({"kind": "guess", "rounds": int(opt("--rounds"))}))
    sys.exit(0)
sub = a[2]
sys.path.insert(0, os.getcwd())
from afterframe.guess import teach as T
if mod == "afterframe.guess.teach" and sub == "plan":
    names = [f"frame_{i:05d}.jpg" for i in range(51)]
    c2w = np.tile(np.eye(4), (51, 1, 1)); c2w[:, 0, 3] = np.arange(51) * 0.02
    K = np.tile(np.array([[1000.0, 0, 960], [0, 1000.0, 540], [0, 0, 1]]), (51, 1, 1))
    ed = lambda K_, w2c, w, h: (np.full((h, w), 3.0), np.full((h, w), 1.0))
    Path(opt("--out")).write_text(json.dumps(T.plan_doc(T.read_views_file(opt("--views")), names, c2w, K, (1920, 1080), np.full(51, 3.0), ed)))
elif mod == "afterframe.guess.teach" and sub == "rounds":
    print(6)
elif mod == "afterframe.guess.teach" and sub == "check-render":
    plan = json.loads(Path(opt("--plan")).read_text())
    labels = [a[i + 1].split("=", 1)[0] for i, x in enumerate(a) if x == "--model"]
    lvl = {"faithful": 40, "start": 80, "taught": 120}
    T.check_render(plan, [(l, l) for l in labels], opt("--out"), lambda run: (lambda K_, w2c, W, H: np.full((H, W, 3), lvl[run], np.uint8)))
elif mod == "afterframe.guess.teach" and sub == "damage":
    Path(opt("--out")).write_text(json.dumps({"label": T.LABEL, "n": 2, "base": opt("--base"), "every": int(opt("--every")), "models": {}, "vs_base": {}}))
elif mod == "afterframe.guess.render_views" and sub == "render":
    rd = Path(opt("--out")).resolve(); (rd / "render").mkdir(parents=True, exist_ok=True)
    doc = json.loads(Path(opt("--cams")).read_text())
    assert doc["parent_model"] == str(Path(opt("--model")).resolve())
    lines = []
    for v in doc["views"]:
        Image.new("RGB", (1024, 576)).save(rd / v["file"])
        lines.append(f"{rd / v['file']}\t/reference/{v['anchor']}\t{rd / 'repaired' / (v['name'] + '.png')}")
    (rd / "difix_jobs.tsv").write_text("\n".join(lines) + "\n")
else:
    sys.exit(f"fake: unexpected {mod} {sub}")
"""

FAKE_DIFIX = r"""
import os, sys
from PIL import Image
a = sys.argv[1:]
open(os.environ["FAKE_LOG"], "a").write("difix " + " ".join(a) + "\n")
assert "-I" in a and a[a.index("--mode") + 1] == "noref" and a[a.index("--size") + 1] == "1024x576" and a[a.index("--seed") + 1] == "0"
lines = [l for l in open(a[a.index("--list") + 1]).read().splitlines() if l.strip()]
assert all(len(l.split("\t")) == 2 for l in lines), "a no-reference list has two columns"
if os.environ.get("FAKE_DIFIX_DROP"):
    lines = lines[:-1]
for line in lines:
    src, dst = line.split("\t")
    assert os.path.isfile(src) and "/reference/" not in dst
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    Image.new("RGB", (1024, 576)).save(dst)
open(a[a.index("--log") + 1], "w").write("{}")
"""


def fake_tools(tmp_path):
    (tmp_path / "fake_gpu.py").write_text(FAKE_GPU)
    (tmp_path / "fake_difix.py").write_text(FAKE_DIFIX)
    py = tmp_path / "py"
    py.write_text(f"""#!/bin/bash
fake=0
if [ "$1" = -m ]; then
  case "$2 $3" in
    "afterframe.recon.train_a2 "*|"afterframe.guess.export_guess "*) fake=1;;
    "afterframe.guess.teach plan"|"afterframe.guess.teach rounds"|"afterframe.guess.teach check-render"|"afterframe.guess.teach damage") fake=1;;
    "afterframe.guess.render_views render") fake=1;;
  esac
fi
if [ $fake = 1 ]; then exec {PY} {tmp_path}/fake_gpu.py "$@"; fi
exec {PY} "$@"
""")
    py.chmod(0o755)
    dpy = tmp_path / "difix_py"
    dpy.write_text(f'#!/bin/bash\nexec {PY} {tmp_path}/fake_difix.py "$@"\n')
    dpy.chmod(0o755)
    (tmp_path / "difix_env.sh").write_text(f"DIFIX_PY={dpy}\n")
    smi = tmp_path / "smi"
    smi.write_text("#!/bin/bash\necho '24564, 100'\n")
    smi.chmod(0o755)
    for m, extra in (("f", {}), ("start", {"guess": {"init_ckpt": str(tmp_path / "f")}})):
        (tmp_path / m).mkdir()
        (tmp_path / m / "ckpt.pt").write_text("x")
        (tmp_path / m / "config.json").write_text(json.dumps({"scene": str(tmp_path / "scene"), "images": "images",
                                                              "train_names": ["a.jpg", "b.jpg"], **extra}))
    views = tmp_path / "views.txt"
    views.write_text("# V1 a far view\n" + text_at([0.5, 0.0, -1.5], [0.0, 0.0, 1.0]) + "\n# on the path\n"
                     + text_at([0.5, 0.0, -0.03], [0.0, 0.0, 1.0]) + "\n")
    env = dict(os.environ, GUESS_F=str(tmp_path / "f"), GUESS_START=str(tmp_path / "start"), GUESS_OUT_ROOT=str(tmp_path / "out"),
               GUESS_PY=str(py), GUESS_DIFIX_ENV=str(tmp_path / "difix_env.sh"), GUESS_NVIDIA_SMI=str(smi), GUESS_ALLOW_ANY_OUT="1",
               GUESS_CAM_DEPTH=str(tmp_path / "cam_depth.json"), GUESS_F_BUNDLE=str(tmp_path / "bundle"),
               FAKE_LOG=str(tmp_path / "calls.log"), CUDA_VISIBLE_DEVICES="")
    return views, env


def run_teach(views, env, name="demo", **extra):
    return subprocess.run(["bash", str(SCRIPT), name, str(views)], capture_output=True, text=True, env=dict(env, **extra), cwd=REPO)


STEPS_ALL = ["prepare", "plan"] + [f"r{k}_{s}" for k in (1, 2, 3) for s in ("cams", "render", "difix", "pseudo", "train")] \
    + ["export", "check_render", "check_difix", "damage", "report"]


def test_script_runs_end_to_end_with_stubs_resumes_and_refuses_other_views_or_settings(tmp_path):
    views, env = fake_tools(tmp_path)
    log = tmp_path / "calls.log"
    r = run_teach(views, env)
    assert r.returncode == 0, r.stdout + r.stderr
    td = tmp_path / "out" / "demo"
    assert all((td / "done" / s).is_file() for s in STEPS_ALL)
    calls = log.read_text().splitlines()
    trains = [c for c in calls if "afterframe.recon.train_a2" in c]
    assert len(trains) == 3 and f"--init-ckpt {tmp_path / 'start'}" in trains[0]
    assert f"--init-ckpt {td / 'round_1' / 'model'}" in trains[1] and f"--init-ckpt {td / 'round_2' / 'model'}" in trains[2]
    assert all("--steps 2000 --seed 0" in c and "--pseudo-weight 0.5 --pseudo-every 3" in c for c in trains)
    assert sum(c.startswith("difix ") for c in calls) == 4               # three rounds + the check repaints, all no-reference
    jobs = (td / "round_1" / "difix_jobs.tsv").read_text().splitlines()
    noref = (td / "round_1" / "difix_noref.tsv").read_text().splitlines()
    assert [(j.split("\t")[0], j.split("\t")[2]) for j in jobs] == [tuple(n.split("\t")) for n in noref] and len(noref) == 6
    assert json.loads((td / "round_3" / "pseudo_all.json").read_text())["n_views"] == 18
    assert json.loads((td / "bundle" / "scene.json").read_text())["rounds"] == 6        # the lineage count reached the exporter
    res = json.loads((td / "result.json").read_text())
    assert res["label"] == T.LABEL and res["totals"]["taught_views"] == 1 and res["totals"]["skipped_views"] == 1
    assert res["views"][0]["note"] == "V1 a far view" and res["views"][1]["note"] == "on the path" and all(Path(s).is_file() for s in res["sheets"])
    assert (td / "views.txt").read_text() == views.read_text() and "steps=2000" in (td / "settings.txt").read_text()
    assert "difix_env=" in (td / "settings.txt").read_text() and len((td / "launches.tsv").read_text().splitlines()) == 1
    assert json.loads((td / "start_model.json").read_text())["label"] == T.LABEL
    assert "plausible, unverified" in r.stdout.splitlines()[-2]
    # a rerun: everything is done, nothing runs again
    n0 = len(calls)
    r2 = run_teach(views, env)
    assert r2.returncode == 0 and len(log.read_text().splitlines()) == n0 and r2.stdout.count("DONE already") == len(STEPS_ALL)
    # the same NAME with other views or other settings is refused; nothing runs
    other = tmp_path / "other.txt"
    other.write_text(text_at([0.3, 0.0, -1.5], [0.0, 0.0, 1.0]) + "\n")
    r3 = run_teach(other, env)
    assert r3.returncode == 3 and "other views" in r3.stderr
    r4 = run_teach(views, env, GUESS_STEPS="50")
    assert r4.returncode == 3 and "other settings" in r4.stderr
    assert len(log.read_text().splitlines()) == n0
    # a lost step: it and everything after it run again, nothing before it
    os.remove(td / "done" / "r2_render")
    r5 = run_teach(views, env)
    assert r5.returncode == 0, r5.stdout + r5.stderr
    new = log.read_text().splitlines()[n0:]
    assert sum("afterframe.recon.train_a2" in c for c in new) == 2 and sum(c.startswith("difix ") for c in new) == 3
    assert not any(" plan " in f" {c} " and "afterframe.guess.teach" in c for c in new)


def test_script_a_failing_step_leaves_no_marker_and_a_rerun_resumes_there(tmp_path):
    views, env = fake_tools(tmp_path)
    r = run_teach(views, env, FAKE_TRAIN_FAIL="1")
    td = tmp_path / "out" / "demo"
    assert r.returncode == 9 and (td / "done" / "r1_pseudo").is_file() and not (td / "done" / "r1_train").exists()
    assert not (td / "round_1" / "model" / "DONE").exists()
    n0 = len((tmp_path / "calls.log").read_text().splitlines())
    r2 = run_teach(views, env)
    assert r2.returncode == 0, r2.stdout + r2.stderr
    new = (tmp_path / "calls.log").read_text().splitlines()[n0:]
    assert "afterframe.recon.train_a2" in new[0] and (td / "done" / "report").is_file()


def test_script_stops_when_the_repaint_leaves_a_picture_out(tmp_path):
    views, env = fake_tools(tmp_path)
    r = run_teach(views, env, FAKE_DIFIX_DROP="1")
    td = tmp_path / "out" / "demo"
    assert r.returncode != 0 and (td / "done" / "r1_render").is_file() and not (td / "done" / "r1_difix").exists()
    assert "missing" in (r.stdout + r.stderr)
