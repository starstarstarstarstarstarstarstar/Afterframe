"""Teach saved views (guess layer G6), CPU checks: the viewer's pose text -> camera (known answers: two views saved in the real
viewer), the anchor rule and its fallbacks, the route (last station = the saved view, held-back poses never trained), the plan (a
view the viewer already shows faithfully is not taught), the hand-over to the chain (render_views pseudo_union and the trainer's own
pseudo-view loader accept the stations), the check renders, the proxy, the damage table, and the shell script (bash -n; --dry-run
prints every step in order and writes nothing).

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
    assert T.read_views_file(f) == [(3, COUCH_URL), (5, "1,2,3,0,0")]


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
    assert a["rule"] == "direction+subject" and a["index"] == 25 and abs(a["distance"] - 1.5) < 1e-12 and a["n_direction"] == 51
    # the nearest camera looks the other way: it is passed over for the nearest one that looks the same way
    turned = c2w.copy()
    turned[20:31, :3, 0] *= -1
    turned[20:31, :3, 2] *= -1
    b = T.pick_anchor(pos, look, pos + 3 * look, turned, K, (PW, PH))
    assert b["rule"] == "direction+subject" and b["index"] in (19, 31) and b["n_direction"] == 40
    # the subject is in nobody's picture (far to the side): the direction test alone
    c = T.pick_anchor(pos, look, np.array([500.0, 0.0, 1.0]), c2w, K, (PW, PH))
    assert c["rule"] == "direction" and c["index"] == 25 and c["n_direction_subject"] == 0
    # nobody looks within 60 degrees: the nearest camera
    d = T.pick_anchor(pos, np.array([0.0, 0.0, -1.0]), pos + np.array([0.0, 0.0, -3.0]), c2w, K, (PW, PH))
    assert d["rule"] == "nearest" and d["index"] == 25 and d["n_direction"] == 0


def test_stations_per_round_follows_the_route_length():
    assert T.stations_per_round(0.0, 0.02) == T.M_LO and T.stations_per_round(0.1, 0.02) == T.M_LO
    assert T.stations_per_round(1.5, 0.02) == 6                     # ceil(1.5 / (3 * 4.5 * 0.02)) = ceil(5.56)
    assert T.stations_per_round(100.0, 0.02) == T.M_HI
    assert T.stations_per_round(1.98, 0.0146) == 10                 # the couch walk: G3's 30 stations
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
        for c in turn:
            z = np.linalg.inv(np.asarray(c["w2c"]))[:3, 2]
            assert np.allclose(c["position"], pos) and abs(math.degrees(math.acos(np.clip(z @ look, -1, 1))) - T.AROUND_TURN_DEG) < 0.2


# ---------------------------------------------------------------- the plan

def test_plan_teaches_far_views_and_skips_views_the_viewer_shows_faithfully():
    near = text_at([0.5, 0.0, -0.03], [0.0, 0.0, 1.0])                 # kappa 0.01 <= K0: r = 1
    plan, names, c2w = far_plan(extra=[near])
    v1, v2 = plan["views"]
    assert v1["taught"] and v1["r"] == 0.0 and v1["anchor"] == names[25] and v1["anchor_rule"] == "direction+subject"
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
    plan = T.plan_doc([(1, far), (2, far)], names, c2w, K, (PW, PH), D, ed_const(depth=9.0, alpha=0.0))
    v1, v2 = plan["views"]
    assert v1["subject_fallback"] and v1["subject_alpha_share"] == 0.0 and abs(v1["subject_depth"] - 3.0) < 1e-12   # median D_i
    assert v1["n_free_space_ok"] == 0                                  # the free-space reading is recorded, never enforced
    assert not v2["taught"] and v2["reason"] == "the same view as v1"
    near = text_at([0.5, 0.0, -0.03], [0.0, 0.0, 1.0])
    with pytest.raises(ValueError, match="no view to teach"):
        T.plan_doc([(1, near)], names, c2w, K, (PW, PH), D, ed_const())
    with pytest.raises(ValueError, match="line 7"):
        T.plan_doc([(7, "snap,3")], names, c2w, K, (PW, PH), D, ed_const())
    with pytest.raises(ValueError):
        T.plan_doc([], names, c2w, K, (PW, PH), D, ed_const())
    with pytest.raises(ValueError):
        T.plan_doc([(1, far)], names, c2w, K, (PW, PH), D[:-1], ed_const())


def test_start_doc_needs_the_same_photos_and_a_guess_model(tmp_path):
    f = {"train_names": ["a.jpg", "b.jpg"]}
    ok = T.start_doc(f, {"train_names": ["a.jpg", "b.jpg"], "guess": {"init_ckpt": "x"}}, tmp_path / "s", tmp_path / "f", "ab" * 32)
    assert ok["n_train"] == 2 and ok["start_ckpt_sha256"] == "ab" * 32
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
               GUESS_PY=PY, CUDA_VISIBLE_DEVICES="")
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
    run = lambda *a: subprocess.run(["bash", str(SCRIPT), *a], capture_output=True, text=True, env=env, cwd=REPO).returncode
    assert run("--dry-run", "bad name", str(views)) == 2
    assert run("--dry-run", "demo", str(tmp_path / "missing.txt")) == 2
    assert run("--dry-run", "demo") == 2
    env["GUESS_START"] = str(tmp_path / "nowhere")
    assert run("--dry-run", "demo", str(views)) == 1
