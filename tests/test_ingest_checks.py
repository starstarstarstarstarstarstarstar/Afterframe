"""Step 19: forward point map, check 2R known answers, check 5 maths, VAL output redaction, usable flag vs saved records."""
import json
import re

import cv2
import numpy as np
import pytest
from scipy.spatial.transform import Rotation

from afterframe.ingest import checks as C
from afterframe.ingest import normalise as N
from afterframe.ingest import registry


# ------------------------------------------------------------------------------------------ forward_points

@pytest.mark.parametrize("cam", [
    dict(width=1700, height=1300, fx=1500.0, fy=1490.0, cx=861.3, cy=642.9, model="OPENCV", dist=[-0.25, 0.08, 0.001, -0.002]),
    dict(width=1700, height=1300, fx=1500.0, fy=1490.0, cx=861.3, cy=642.9, model="OPENCV", dist=[0.12, -0.05, -0.0015, 0.001]),
    dict(width=1500, height=1100, fx=600.0, fy=600.0, cx=750.0, cy=550.0, model="OPENCV_FISHEYE", dist=[0.02, -0.01, 0.003, -0.001]),
    dict(width=1603, height=1001, fx=1000.0, fy=1000.0, cx=800.0, cy=500.0, model="PINHOLE", dist=[]),
])
def test_forward_points_inverts_map_to_source(cam):
    r = N.Rectifier(cam, None, None)
    r.set_target(r.pre_wh, N.reduction_factor(*r.pre_wh))
    rng = np.random.default_rng(0)
    u = rng.uniform(2, r.out_wh[0] - 3, 3000)
    v = rng.uniform(2, r.out_wh[1] - 3, 3000)
    su, sv = r.map_to_source(u, v)
    back = r.forward_points(np.c_[su, sv])
    assert np.hypot(back[:, 0] - u, back[:, 1] - v).max() < 0.01


# ------------------------------------------------------------------------------------------ 2R known answers

def _scene(R_rel, t_rel, n=600, noise=0.3, seed=0):
    rng = np.random.default_rng(seed)
    K = np.array([[800.0, 0, 400], [0, 800.0, 300], [0, 0, 1]])
    X = np.c_[rng.uniform(-3, 3, n), rng.uniform(-2, 2, n), rng.uniform(4, 10, n)]
    w1 = np.eye(4)
    w2 = np.eye(4)
    w2[:3, :3], w2[:3, 3] = R_rel, t_rel
    pr = lambda w: (lambda q: q[:, :2] / q[:, 2:3])((X @ w[:3, :3].T + w[:3, 3]) @ K.T)
    x1, x2 = pr(w1) + rng.normal(0, noise, (n, 2)), pr(w2) + rng.normal(0, noise, (n, 2))
    return x1, x2, w1, w2, K


def _ratios(x1, x2, w1, w2, K, ctl=None):
    c = ctl or (None, None)
    return C.pair_ratios(x1, x2, w1, w2, K, K, c[0], c[1], K, K)


def test_2r_right_cameras_ratio_one():
    x1, x2, w1, w2, K = _scene(Rotation.from_euler("y", 10, degrees=True).as_matrix(), np.array([-0.8, 0.1, 0.3]))
    r, f, s = _ratios(x1, x2, w1, w2, K)
    assert r > 0.95


def test_2r_flip_left_out_with_rotation_is_small():
    x1, x2, w1, w2, K = _scene(Rotation.from_euler("y", 10, degrees=True).as_matrix(), np.array([-0.8, 0.1, 0.3]))
    r, f, s = _ratios(x1, x2, w1, w2, K)
    assert f < 0.3


def test_2r_old_flip_control_is_blind_under_pure_sideways_translation():
    # Documents why the old check-2 flip control was dropped. With no rotation and a baseline along the camera x axis,
    # D E D = +-E for D = diag(1,-1,-1): leaving the flip out gives the SAME fundamental matrix, so a perfectly right
    # conversion and a wrong one score identically (share ~ 1) and the control cannot tell them apart.
    x1, x2, w1, w2, K = _scene(np.eye(3), np.array([-1.0, 0.0, 0.0]))
    F_true = C.fundamental(w1, w2, K, K)
    F_flip = C.fundamental(C.FLIP4 @ w1, C.FLIP4 @ w2, K, K)
    assert np.allclose(F_true / np.linalg.norm(F_true), F_flip / np.linalg.norm(F_flip), atol=1e-9) or \
        np.allclose(F_true / np.linalg.norm(F_true), -F_flip / np.linalg.norm(F_flip), atol=1e-9)
    share_true = float((C.sampson(F_true, x1, x2) < C.SAMPSON_PX).mean())
    share_flip = float((C.sampson(F_flip, x1, x2) < C.SAMPSON_PX).mean())
    assert share_true > 0.95 and share_flip > 0.95


def test_2r_swapped_cameras_small():
    x1, x2, w1, w2, K = _scene(Rotation.from_euler("y", 10, degrees=True).as_matrix(), np.array([-0.8, 0.1, 0.3]))
    other = np.eye(4)
    other[:3, :3] = Rotation.from_euler("xyz", [8, -12, 5], degrees=True).as_matrix()
    other[:3, 3] = [0.2, 0.9, -0.4]
    r, f, s = _ratios(x1, x2, w1, w2, K, ctl=(w1, other))
    assert s < 0.3


def test_pick_pairs_2r_uses_poses_and_demands_rotation():
    n = 60
    w2c = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        w2c[i, :3, :3] = Rotation.from_euler("y", 2.0 * i, degrees=True).as_matrix()
        w2c[i, :3, 3] = [0.1 * i, 0, 0]
    pairs = C.pick_pairs_2r(w2c)
    assert len(pairs) == 10
    for i, j in pairs:
        ang = np.degrees(np.arccos(np.clip((np.trace(w2c[i, :3, :3] @ w2c[j, :3, :3].T) - 1) / 2, -1, 1)))
        assert ang >= 5 - 1e-9 and abs(i - j) <= 3
    # no camera rotates: no partner at all -> fewer than 6 pairs -> a FAIL "not enough pairs", never a pass
    still = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        still[i, :3, 3] = [0.1 * i, 0, 0]
    assert len(C.pick_pairs_2r(still)) < C.MIN_PAIRS


# ------------------------------------------------------------------------------------------ check 5 maths

def test_reproj_errors_zero_for_right_pose_large_for_flip_and_swap():
    rng = np.random.default_rng(3)
    K = np.array([[900.0, 0, 500.5], [0, 900.0, 350.5], [0, 0, 1]])
    w2c = np.eye(4)
    w2c[:3, :3] = Rotation.from_euler("xyz", [3, 20, -5], degrees=True).as_matrix()
    w2c[:3, 3] = [0.2, -0.1, 1.0]
    X = np.c_[rng.uniform(-2, 2, 500), rng.uniform(-1, 1, 500), rng.uniform(4, 9, 500)]
    Q = X @ w2c[:3, :3].T + w2c[:3, 3]
    uv = (Q @ K.T)[:, :2] / Q[:, 2:3]
    assert np.median(C.reproj_errors(uv, X, w2c, K)) < 1e-9
    assert np.median(C.reproj_errors(uv, X, C.FLIP4 @ w2c, K)) > C.REPROJ_CONTROL_MIN_PX
    other = w2c.copy()
    other[:3, 3] += [0.5, 0.0, 0.0]
    assert np.median(C.reproj_errors(uv, X, other, K)) > C.REPROJ_CONTROL_MIN_PX


# ------------------------------------------------------------------------------------------ VAL redaction

def _write_scene(root, name):
    from afterframe.ingest.normalise import write_colmap_model
    n = 12
    w2c = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        w2c[i, :3, :3] = Rotation.from_euler("y", 3.0 * i, degrees=True).as_matrix()
        w2c[i, :3, 3] = [0.2 * i, 0, 0]
    names = [f"f_{i:03d}.png" for i in range(n)]
    d = root / name
    (d / "images_r").mkdir(parents=True)
    for nm in names:
        cv2.imwrite(str(d / "images_r" / nm), np.random.default_rng(1).integers(0, 255, (48, 64, 3), dtype=np.uint8))
    cams = {1: dict(width=64, height=48, fx=80.0, fy=80.0, cx=32.0, cy=24.0)}
    write_colmap_model(d, cams, names, [1] * n, w2c, np.array([[0, 0, 5.0]]), np.array([[1, 2, 3]], np.uint8))
    (d / "scene_meta.json").write_text(json.dumps(dict(n_images=n, output_size=[64, 48])))


def test_val_path_prints_and_saves_no_statistic(tmp_path, monkeypatch, capsys):
    name = "synthval"
    monkeypatch.setitem(registry._T, name, dict(name=name, dataset="nerfbusters", set="VAL", kind="two-pass", src="x", has_laser=False,
                                                folder=None, poses=True))
    monkeypatch.setattr(C, "INGEST_DIR", tmp_path)
    _write_scene(tmp_path, name)
    # every check would print statistics in its message; on VAL none may leave run_checks
    secret = "0.8371 and 17.25 px and 3 coverage 0.581"
    monkeypatch.setattr(C, "check1", lambda *a, **k: (True, "counts " + secret))
    monkeypatch.setattr(C, "check2", lambda *a, **k: (False, "share " + secret))
    monkeypatch.setattr(C, "check2r", lambda *a, **k: (True, "ratio " + secret, {"ratio": 0.8371}))
    monkeypatch.setattr(C, "check3", lambda *a, **k: (True, "dpose 1e-15 " + secret))
    monkeypatch.setattr(C, "check5", lambda *a, **k: (_ for _ in ()).throw(ValueError("median 17.25 px")))
    rec = C.run_checks(name)
    out = capsys.readouterr().out
    saved = (tmp_path / name / "checks.json").read_text()
    for blob in (out, saved, json.dumps(dict(rec))):
        assert "0.8371" not in blob and "17.25" not in blob and "0.581" not in blob and "1e-15" not in blob
        assert "ratio" not in blob.replace("2R epipolar ratio", "") and "share" not in blob
    # the only digits that may appear: check labels, the image count and the size
    stripped = re.sub(r"check (1|2R|2|3|4|5)\b", "check", out)
    stripped = stripped.replace("12 images, 64x48", "").replace("synthval", "")
    assert not re.findall(r"\d", re.sub(r"\(VAL\)", "", stripped)), stripped
    assert "PASS" in out and "FAIL" in out and "error" not in out
    assert set(rec["checks"]) == {"1", "2", "2R", "3", "5"} and all(set(v) == {"result", "gating"} for v in rec["checks"].values())
    assert rec["usable"] is False


# ------------------------------------------------------------------------------------------ usable vs evidence

def test_usable_table_matches_saved_records():
    seen = 0
    for n in registry.scenes():
        p = registry.INGEST / n / "checks.json"
        if registry.row(n)["dataset"] in ("mipnerf360", "tanksandtemples") or not p.exists():
            continue
        rec = json.loads(p.read_text())
        assert registry.row(n)["usable"] == rec["usable"], n
        assert rec["usable"] == all(v["result"] == "PASS" for v in rec["checks"].values() if v["gating"]), n
        seen += 1
    if not seen:
        pytest.skip("no saved check records (run --check on the ingested scenes)")


def test_usable_only_filter_and_fixed_rows():
    assert "Caterpillar" not in registry.scenes(usable_only=True) and registry.row("Caterpillar")["usable"] is False
    assert set(registry.scenes(usable_only=True)) <= set(registry.scenes())
    assert registry.row("garden")["usable"] is True
    assert "usable_note" in registry.row("electro")
