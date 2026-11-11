"""refgeom_scene: lists, arm directories, laser depth file convention and the see-through test (synthetic)."""
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from afterframe.eval import refgeom_scene as R
from afterframe.eval import scene_splits


def test_write_lists_two_pass(tmp_path):
    A = [f"frame_{i:05d}.jpg" for i in range(1, 41)]
    B = [f"frame_1_{i:05d}.jpg" for i in range(1, 21)]
    arms = scene_splits.arms_two_pass("toy", A, B)
    info = R.write_lists("toy", out_root=tmp_path, arms_dict=arms, all_names=A + B)
    d = tmp_path / "toy" / "lists"
    rd = lambda k: (d / f"{k}.txt").read_text().split()
    assert rd("none") == [] and set(rd("all")) == set(A + B)
    for arm in ("on_path", "off_path"):
        assert not set(rd(arm + "_train")) & set(rd(arm + "_test"))
    assert rd("on_path_train") == rd("off_path_train")                  # shared training list
    assert set(rd("on_path_test")) | set(rd("on_path_train")) == set(A)  # pass A = train + held-out
    assert set(rd("off_path_test")) == set(B)
    assert info["kind"] == "two-pass" and (tmp_path / "toy" / "arms_info.json").exists()


def test_write_lists_one_pass_and_rejects_bad(tmp_path):
    names = [f"i{k}.jpg" for k in range(16)]
    a = {"on_path": (names[:12], names[12:14]), "off_path": (names[:10], names[10:12]), "info": {"kind": "one-pass"}}
    R.write_lists("toy1", out_root=tmp_path, arms_dict=a, all_names=names)
    assert (tmp_path / "toy1" / "lists" / "off_path_test.txt").read_text().split() == names[10:12]
    bad = {"on_path": (names[:12], names[11:14]), "off_path": a["off_path"], "info": {}}
    with pytest.raises(AssertionError):
        R.write_lists("toy1", out_root=tmp_path, arms_dict=bad, all_names=names)
    unk = {"on_path": a["on_path"], "off_path": (names[:10], ["zzz.jpg"]), "info": {}}
    with pytest.raises(AssertionError):
        R.write_lists("toy1", out_root=tmp_path, arms_dict=unk, all_names=names)


def test_arm_dirs():
    root = "runs/refgeom"
    assert R.arm_dirs("garden") == {"on_path": Path(root, "garden", "every8"), "off_path": Path(root, "garden", "sector")}
    assert R.arm_dirs("courtyard")["off_path"] == Path(root, "courtyard", "sector")
    assert R.arm_dirs("aloe") == {"on_path": Path(root, "aloe", "on_path"), "off_path": Path(root, "aloe", "off_path")}
    assert R.arm_dirs("art", "x/y")["off_path"] == Path("x/y", "art", "off_path")
    assert not Path("runs/refgeom/aloe/on_path_zzz").exists()


def test_inf_to_nan_convention():
    D = R.inf_to_nan(np.array([[1.0, np.inf], [np.nan, 3.0]], np.float32))
    assert D.dtype == np.float32 and np.isnan(D[0, 1]) and np.isnan(D[1, 0]) and D[0, 0] == 1.0 and not np.isinf(D).any()


# ---- see-through: a dense far wall behind a sparse near wall (check-4 setting: stride 1, no dilation)
W = H = 200
F = 150.0


def _wall(z, spacing_px, rng, jitter):
    pitch = z / F
    g = np.arange(-100, 100, spacing_px) * pitch
    X, Y = np.meshgrid(g, g)
    P = np.stack([X.ravel(), Y.ravel(), np.full(X.size, z)], 1)
    if jitter:
        P[:, :2] += rng.uniform(-0.5, 0.5, (len(P), 2)) * spacing_px * pitch
    return P


def _scene(monkeypatch, near_spacing):
    rng = np.random.default_rng(0)
    far = _wall(4.0, 0.5, rng, True)               # dense: every pixel has a far point
    parts = [far] + ([_wall(2.0, near_spacing, rng, True)] if near_spacing else [])
    pts = np.concatenate(parts)
    monkeypatch.setattr("afterframe.ingest.eth3d_scene.load_laser", lambda name, stride=1, folder="x": pts)
    K = np.array([[F, 0, W / 2], [0, F, H / 2], [0, 0, 1]])
    return SimpleNamespace(width=W, height=H, K=[K], w2c=[np.eye(4)])


def test_see_through_known_answer_and_control(monkeypatch):
    sc = _scene(monkeypatch, near_spacing=0.8)     # ~1.6 near points per pixel: the near wall hides the far one in ~80 % of pixels
    D = R.laser_depth("syn", sc, [0])[0]
    inner = (slice(20, 180), slice(20, 180))
    far_returned = float(np.mean(np.isclose(D[inner], 4.0, atol=0.05)))
    assert 0.05 < far_returned < 0.5, far_returned     # the leak exists (the pass-through the test is about)
    D2 = R.laser_depth("syn", sc, [0], drop_see_through=True)[0]
    far_after = float(np.mean(np.isclose(D2[inner], 4.0, atol=0.05)))
    assert far_after < far_returned / 4, (far_returned, far_after)
    assert np.isfinite(D2).sum() <= np.isfinite(D).sum()                      # the rule only removes
    assert not (np.isfinite(D2) & ~np.isfinite(D)).any()                      # never fills a pixel
    assert np.array_equal(D2[np.isfinite(D2)], D[np.isfinite(D2)])             # kept pixels unchanged
    # control: near wall removed -> the far wall IS returned everywhere, and the rule drops (almost) nothing
    sc0 = _scene(monkeypatch, near_spacing=None)
    C = R.laser_depth("syn", sc0, [0])[0]
    assert np.mean(np.isclose(C[inner], 4.0, atol=0.05)) > 0.99
    assert R.see_through_share(C) < 0.01


def test_see_through_mask_flags_only_far_among_near():
    D = np.full((21, 21), 2.0, np.float32)
    D[10, 10] = 4.0
    D[0, 0] = np.nan
    m = R.see_through_mask(D)
    assert m[10, 10] and m.sum() == 1
