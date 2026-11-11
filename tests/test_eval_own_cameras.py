"""`--cameras own`, CPU only: a method living in a SCALED, ROTATED frame is scored at the reference test poses moved into
that frame; the identity-null comparison; the report section is absent until the A1 scores exist."""
import json
from pathlib import Path

import numpy as np
import pytest
import torch

from afterframe.eval import align, run_scene as R
from afterframe.methods.base import Method

W, H, PLANE_Z = 64, 48, 5.0
K = np.array([[60.0, 0, W / 2], [0, 60.0, H / 2], [0, 0, 1]])


def tex(x, y):
    return 0.5 + 0.25 * torch.sin(1.3 * x + 0.5 * y) + 0.2 * torch.cos(0.7 * x - 1.1 * y)


def render_plane(w2c_ref):
    """Photo of the plane z=PLANE_Z (reference frame) from a reference world-to-camera."""
    v, u = torch.meshgrid(torch.arange(H) + 0.5, torch.arange(W) + 0.5, indexing="ij")
    d = torch.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], torch.ones_like(u)], -1).double()
    c2w = torch.from_numpy(np.linalg.inv(w2c_ref))
    dw, o = d @ c2w[:3, :3].T, c2w[:3, 3]
    t = (PLANE_Z - o[2]) / dw[..., 2]
    p = o + dw * t[..., None]
    return tex(p[..., 0], p[..., 1]).float()[..., None].expand(H, W, 3).contiguous()


class ScaledFrameMethod(Method):
    """Renders the plane, but is asked for poses in ITS frame: x_method = s R x_ref + t."""
    differentiable = False

    def __init__(self, s, Rm, t):
        self.s, self.Rm, self.t = s, Rm, t
        self.train_names, self.train_c2w = [], np.zeros((0, 4, 4))

    def render(self, K_, w2c, width, height):
        c2w = np.linalg.inv(np.asarray(w2c, dtype=np.float64))       # method frame -> reference frame
        ref_c2w = np.eye(4)
        ref_c2w[:3, :3] = self.Rm.T @ c2w[:3, :3]
        ref_c2w[:3, 3] = self.Rm.T @ (c2w[:3, 3] - self.t) / self.s
        rgb = render_plane(np.linalg.inv(ref_c2w))
        one = torch.ones(H, W)
        return {"rgb": rgb, "alpha": one}


def _ref_w2c(x, y=0.0):
    c2w = np.eye(4)
    c2w[:3, 3] = [x, y, 0]
    return np.linalg.inv(c2w)


def test_known_similarity_scores_like_a_perfect_method_and_a_wrong_scale_does_not():
    from scipy.spatial.transform import Rotation
    Rm = Rotation.from_euler("xyz", (10, -25, 40), degrees=True).as_matrix()
    s, t = 3.1, np.array([1.0, -2.0, 0.7])
    names = ["t0.png", "t1.png"]
    w2c = {"t0.png": _ref_w2c(0.4), "t1.png": _ref_w2c(-0.3, 0.2)}
    photos = {n: render_plane(w2c[n]) for n in names}
    geo = {n: {"observed": np.ones((H, W), bool), "novelty_deg": np.full((H, W), 20.0, np.float32), "unknown": np.zeros((H, W), bool)} for n in names}
    common = dict(test=names, K_of=lambda n: K, w2c_of=lambda n: w2c[n], load_photo=lambda n: photos[n], geo_of=lambda n: geo[n],
                  methods={"a1": ScaledFrameMethod(s, Rm, t)}, mean_rgb=[0.5, 0.5, 0.5], dev="cpu", size=(H, W), pick=[])
    good = R.score_own_core(sim=align.Sim3(s, Rm, t), **common)
    for r in good:
        assert r["methods"]["a1"]["raw"]["primary"]["psnr"] > 55, r["methods"]["a1"]["raw"]["primary"]
    bad = R.score_own_core(sim=align.Sim3(1.0, Rm, t), **common)            # scale not applied
    for r in bad:
        assert r["methods"]["a1"]["raw"]["primary"]["psnr"] < 30
    wrongR = R.score_own_core(sim=align.Sim3(s, Rm.T, t), **common)         # transposed rotation
    for r in wrongR:
        assert r["methods"]["a1"]["raw"]["primary"]["psnr"] < 30


def _data(vals):
    """scores.json-shaped data: one image, methods -> variant -> primary psnr."""
    ms = {m: {v: {"primary": {"psnr": p, "ssim": 0.9, "lpips": 0.1, "n_pixels": 10}} for v in R.VARIANTS} for m, p in vals.items()}
    return {"meta": {}, "images": [{"image": "x.jpg", "methods": ms}]}


def test_identity_compare_passes_and_fails():
    ref = _data({"stock": 21.77, "floor": 12.0, "N0": 13.0, "N1": 15.3, "N1x4": 16.0})
    same = _data({"a1": 21.77, "floor": 12.0, "N0": 13.0, "N1": 15.3, "N1x4": 16.0})
    ok, worst, _ = R.identity_compare(same, ref)
    assert ok and worst[0] == 0
    off = _data({"a1": 21.77, "floor": 12.0, "N0": 13.0, "N1": 15.3, "N1x4": 16.0})
    off["images"][0]["methods"]["a1"]["refined"]["primary"]["psnr"] = 21.80
    ok, worst, _ = R.identity_compare(off, ref)
    assert not ok and worst[1] == "a1:refined:primary" and abs(worst[0] - 0.03) < 1e-9
    within = _data({"a1": 21.77, "floor": 12.0, "N0": 13.0, "N1": 15.3, "N1x4": 16.0})
    within["images"][0]["methods"]["a1"]["raw"]["primary"]["psnr"] = 21.775
    assert R.identity_compare(within, ref)[0]


def test_report_section_absent_without_a1_scores(tmp_path):
    assert R.a1_section(tmp_path / "none", tmp_path / "none", 0) == []


def test_checks_own_flags_a1_above_reference():
    ref = _data({"stock": 20.0, "N1": 15.0})
    d = _data({"a1": 20.5, "floor": 10.0, "N1": 15.0})
    d["meta"] = {"registered": 5, "given": 5, "failed_names": [], "a1_failed": False, "a1_extent": 4.0, "a1_median_neighbour_spacing": 0.5}
    for r in d["images"]:
        r["methods"]["check_photo"] = {"raw": {}}
        r["methods"]["check_shift2"] = {"raw": {}}
        r["pose_info"] = {"a1": {"rot_deg": 0.1, "trans_frac_extent": 0.01}}
    res = {c["check"]: c for c in R.checks_own(d, ref)}
    key = [k for k in res if k.startswith("A1 refined is not more than")][0]
    assert res[key]["passed"] is False and "+0.50" in res[key]["detail"]
