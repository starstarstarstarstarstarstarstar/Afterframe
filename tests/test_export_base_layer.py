"""Base layer (afterframe/export/base_layer.py): the fused depth cloud thinned to a budget and written as plain round splats."""
import json

import numpy as np
import pytest

from afterframe.export import base_layer as B
from afterframe.export.ply import read_gs_ply
from afterframe.export.support import unpack_dirs


def _wall(n=60, step=0.01):
    """A flat wall z = 2 of n x n points `step` apart, colour = a ramp along x, normals facing -z, 7 agreeing photos each."""
    g = np.arange(n) * step
    x, y = np.meshgrid(g, g, indexing="ij")
    p = np.stack([x.ravel(), y.ravel(), np.full(n * n, 2.0)], 1).astype(np.float32)
    c = np.stack([np.clip(x.ravel() / g.max() * 255, 0, 255), np.full(n * n, 40), np.full(n * n, 200)], 1).astype(np.uint8)
    nr = np.tile(np.array([0, 0, -1], np.float32), (n * n, 1))
    return p, c, nr, np.full(n * n, 7, np.uint16)


def test_thin_cloud_meets_the_budget_and_keeps_the_surface():
    p, c, nr, k = _wall()
    out = B.thin_cloud(p, c, nr, k, cell=0.01, max_points=500)
    assert 0 < len(out["points"]) <= 500 and out["cell"] > 0.01          # coarser grid until under the budget
    assert np.allclose(out["points"][:, 2], 2.0, atol=1e-5)              # still on the wall
    assert np.allclose(out["normals"], [0, 0, -1], atol=1e-5) and int(out["counts"].min()) == 7
    lo, hi = out["points"][:, 0].argmin(), out["points"][:, 0].argmax()
    assert out["colors"][lo, 0] < 40 and out["colors"][hi, 0] > 215      # colours follow the ramp, not one average
    same = B.thin_cloud(p, c, nr, k, cell=0.01, max_points=10 ** 9)
    assert len(same["points"]) < len(p) and same["cell"] == pytest.approx(0.02)   # the first step is always twice the cloud's cell


def test_base_splats_are_round_plain_and_sized_by_spacing():
    p, c, nr, k = _wall(n=20, step=0.05)
    S = B.base_splats(p, c, cell=0.05)
    assert S["shN"].shape == (400, 0, 3) and np.allclose(S["quats"], [1, 0, 0, 0])
    r = np.exp(S["scales_log"])
    assert np.allclose(r[:, 0], r[:, 1]) and np.allclose(r[:, 1], r[:, 2])            # round
    assert 0.5 * 0.05 - 1e-6 <= r.min() and r.max() <= 4 * 0.05 + 1e-6 and abs(float(np.median(r)) - 0.6 * 0.05) < 0.02
    assert np.allclose(1 / (1 + np.exp(-S["opacity_logit"])), B.OPACITY, atol=1e-6)
    rgb = S["sh0"].reshape(-1, 3) * B.SH_C0 + 0.5
    assert np.allclose(rgb, c / 255.0, atol=1e-6)                                     # the colour drawn is the cloud's colour


def test_write_base_layer_files_and_scene_json(tmp_path):
    p, c, nr, k = _wall()
    np.savez(tmp_path / "fused.npz", points=p, colors=c, normals=nr, counts=k,
             meta_json=json.dumps({"settings": {"cell": 0.01, "spacing": 0.04}, "photos": ["a.jpg", "b.jpg", "c.jpg"]}))
    bundle = tmp_path / "bundle"; bundle.mkdir()
    (bundle / "scene.json").write_text(json.dumps({"up": [0, -1, 0], "cameras": [], "keep": "me"}))
    rec = B.write_base_layer(tmp_path / "fused.npz", bundle, max_points=800, convert=False)
    meta = json.loads((bundle / "scene.json").read_text())
    assert meta["keep"] == "me" and meta["base"] == rec and rec["n"] <= 800 and rec["photos"] == 3 and rec["file"] is None
    g = read_gs_ply(bundle / "base.ply")
    nb = unpack_dirs((bundle / "base_normal.bin").read_bytes())
    assert len(g["means"]) == rec["n"] == len(nb) and np.allclose(nb, [0, 0, -1], atol=0.01)   # one normal per splat, same order
    assert np.allclose(g["means"][:, 2], 2.0, atol=1e-5)
    with pytest.raises(SystemExit):
        B.write_base_layer(tmp_path / "fused.npz", tmp_path / "nowhere", max_points=800, convert=False)


def test_thin_cloud_with_quality_takes_one_members_colour():
    p, c, nr, k = _wall(n=40)
    rng = np.random.default_rng(1); c = rng.integers(0, 2, c.shape).astype(np.uint8) * 255   # black / white speckle
    q = rng.random(len(p))
    best = B.thin_cloud(p, c, nr, k, cell=0.01, max_points=10 ** 9, quality=q)
    mean = B.thin_cloud(p, c, nr, k, cell=0.01, max_points=10 ** 9)
    assert set(np.unique(best["colors"]).tolist()) <= {0, 255} and len(set(np.unique(mean["colors"]).tolist()) - {0, 255}) > 0
    assert np.allclose(best["points"], mean["points"])
