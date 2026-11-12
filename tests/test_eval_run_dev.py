"""run_dev, CPU only: refusal of non-DEV scenes before any loader, list / mask contracts, per-image intrinsics, the
reference-frame merge, the output schema accepted by run_scene's own-camera readers, --pose-shift."""
import argparse
from pathlib import Path
import json
from types import SimpleNamespace

import numpy as np
import pytest
import torch

from afterframe.eval import align, run_dev as D, run_scene as R
from afterframe.methods.base import Method

W, H, Z = 64, 48, 5.0


def tex(x, y):
    return 0.5 + 0.25 * torch.sin(1.3 * x + 0.5 * y) + 0.2 * torch.cos(0.7 * x - 1.1 * y)


def plane(K, w2c):
    v, u = torch.meshgrid(torch.arange(H) + 0.5, torch.arange(W) + 0.5, indexing="ij")
    d = torch.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], torch.ones_like(u)], -1).double()
    c2w = torch.from_numpy(np.linalg.inv(w2c))
    dw, o = d @ c2w[:3, :3].T, c2w[:3, 3]
    p = o + dw * ((Z - o[2]) / dw[..., 2])[..., None]
    return tex(p[..., 0], p[..., 1]).float()[..., None].expand(H, W, 3).contiguous()


class PlaneMethod(Method):
    """Renders the plane with the K it is GIVEN (so a wrong intrinsics would show) from the w2c it is given."""
    differentiable = False

    def __init__(self):
        self.train_names, self.train_c2w = [], np.zeros((0, 4, 4))

    def render(self, K, w2c, width, height):
        return {"rgb": plane(np.asarray(K), np.asarray(w2c, dtype=np.float64)), "alpha": torch.ones(H, W)}


def make_scene(n=4):
    names = [f"t{i}.png" for i in range(n)]
    Ks, w2c = [], []
    for i in range(n):                                  # four DIFFERENT intrinsics, four different poses
        Ks.append(np.array([[55.0 + 6 * i, 0, W / 2], [0, 55.0 + 6 * i, H / 2], [0, 0, 1]]))
        c2w = np.eye(4)
        c2w[:3, 3] = [0.5 * i - 0.7, 0.2 * i, 0]
        w2c.append(np.linalg.inv(c2w))
    return SimpleNamespace(names=names, K=np.stack(Ks), w2c=np.stack(w2c), width=W, height=H, index=names.index), names


def geo_for(names):
    return {n: {"observed": np.ones((H, W), bool), "novelty_deg": np.full((H, W), 20.0, np.float32), "unknown": np.zeros((H, W), bool)} for n in names}


def stand_in_run(pose_shift=0, ref=True):
    sc, names = make_scene()
    photos = {n: plane(sc.K[i], sc.w2c[i]) for i, n in enumerate(names)}
    methods = {"floor": PlaneMethod(), "N0": PlaneMethod(), "N1": PlaneMethod(), "N1x4": PlaneMethod(), "a1": PlaneMethod()}
    recs = D.score_arm(names, sc, geo_for(names), lambda n: photos[n], methods, align.Sim3(1.0, np.eye(3), np.zeros(3)),
                       [0.5] * 3, "cpu", {"oracle": PlaneMethod()} if ref else None, pose_shift)
    return sc, names, recs


def test_non_dev_is_refused_before_the_loader_is_reached():
    def boom(*a, **k):
        raise AssertionError("the loader was reached")
    for name in ("car", "delivery_area", "kicker", "Church"):        # VAL, VAL, pool, VAL
        with pytest.raises(SystemExit) as e:
            D.load_arm(name, "off_path", loader=boom, arms_fn=boom)
        assert e.value.code == 2


def _ctx(tmp_path, monkeypatch, mask_train, mask_test, canon_train, canon_test, masks=()):
    from afterframe.ingest import registry
    sc, names = make_scene()
    monkeypatch.setattr(registry, "scene_dir", lambda n, d=None: (tmp_path / "scene", "images_r"))
    d = tmp_path / "garden" / "sector"
    d.mkdir(parents=True)
    (d / "train.txt").write_text("\n".join(mask_train) + "\n")
    (d / "test.txt").write_text("\n".join(mask_test) + "\n")
    for m in masks:
        np.savez(d / f"{m}.npz", **{k: v for k, v in geo_for(["x"])["x"].items()})
    arms = lambda n: {"on_path": (canon_train, canon_test), "off_path": (canon_train, canon_test), "info": {}}
    return D.load_arm("garden", "off_path", str(tmp_path), loader=lambda d, images=None: sc, arms_fn=arms), names


def test_list_mismatch_raises_and_a_match_loads(tmp_path, monkeypatch):
    ctx, names = _ctx(tmp_path, monkeypatch, names_ := ["t0.png", "t1.png"], ["t2.png", "t3.png"], names_, ["t2.png", "t3.png"])
    assert ctx["test"] == ["t2.png", "t3.png"]
    with pytest.raises(ValueError, match="never a silent choice"):
        _ctx(tmp_path / "b", monkeypatch, ["t0.png", "t1.png"], ["t2.png"], ["t0.png", "t1.png"], ["t2.png", "t3.png"])


def test_a_missing_mask_file_raises_and_names_it(tmp_path):
    np.savez(tmp_path / "t0.npz", **geo_for(["x"])["x"])
    with pytest.raises(FileNotFoundError, match="t1"):
        D.load_masks(tmp_path, ["t0.png", "t1.png"], (H, W))
    with pytest.raises(ValueError, match="common image size"):
        D.load_masks(tmp_path, ["t0.png"], (H + 1, W))


def test_depth_source_is_read_from_summary(tmp_path):
    (tmp_path / "summary.json").write_text(json.dumps({"depth_source": "laser"}))
    assert D.depth_source(tmp_path) == "laser"
    with pytest.raises(FileNotFoundError):
        D.depth_source(tmp_path / "nope")


def test_reference_merge_puts_oracle_beside_a1_in_every_record():
    sc, names, recs = stand_in_run()
    assert len(recs) == len(names)
    for r in recs:
        assert {"oracle", "a1", "floor", "N1"} <= set(r["methods"]) and "oracle" in r["whole_psnr"] and "oracle" in r["unobserved"]
        assert r["methods"]["oracle"]["refined"]["primary"]["psnr"] > 55          # per-image K and w2c were used: a perfect method
        assert r["methods"]["a1"]["raw"]["primary"]["psnr"] > 55


def test_a_wrong_intrinsics_would_be_caught_by_the_stand_in():
    sc, names = make_scene()
    photos = {n: plane(sc.K[0], sc.w2c[i]) for i, n in enumerate(names)}       # photos all drawn with image 0's K
    recs = D.score_arm(names, sc, geo_for(names), lambda n: photos[n], {"floor": PlaneMethod(), "a1": PlaneMethod()},
                       align.Sim3(1.0, np.eye(3), np.zeros(3)), [0.5] * 3, "cpu")
    assert min(r["methods"]["a1"]["raw"]["primary"]["psnr"] for r in recs) < 40       # image 0 fine, the others are not


def test_a_photo_of_another_size_is_an_error():
    sc, names = make_scene()
    with pytest.raises(AssertionError, match="common size"):
        D.score_arm(names, sc, geo_for(names), lambda n: torch.zeros(H, W + 1, 3), {"floor": PlaneMethod(), "a1": PlaneMethod()},
                    align.Sim3(1.0, np.eye(3), np.zeros(3)), [0.5] * 3, "cpu")


def test_output_is_accepted_by_run_scene_readers(capsys):
    sc, names, recs = stand_in_run()
    meta = {"scene": "x", "split": "off_path", "seed": 0, "steps": 1, "fit": "-", "registered": 4, "given": 4, "failed_names": [],
            "a1_failed": False, "pose_nudge_lr": 0.001, "pose_nudge_steps": 100, "git": "t", "a1_extent": 1.0, "a1_median_neighbour_spacing": 0.5}
    data = json.loads(json.dumps({"meta": meta, "images": recs}, allow_nan=True, default=R._js))     # as written to disk
    vals = R.own_values(data)
    assert set(vals) == set(R.OWN_TABLE)
    D.print_dev(data)
    out = capsys.readouterr().out
    assert "reference frame: oracle" in out and "floor is the lowest" in out
    assert not any(c["check"].startswith("A1 refined is not more") for c in D.checks_dev(data))      # no stock model -> no such check


def test_pose_shift_scores_the_wrong_pose_and_is_recorded():
    _, _, good = stand_in_run(0, ref=False)
    _, _, shifted = stand_in_run(1, ref=False)
    g = np.mean([r["methods"]["a1"]["raw"]["primary"]["psnr"] for r in good])
    s = np.mean([r["methods"]["a1"]["raw"]["primary"]["psnr"] for r in shifted])
    assert g - s > 1.0, (g, s)
    a = argparse.Namespace(name="garden", arm="off_path", identity_null=False, pose_shift=1, seed=2)
    m = D.meta_core(a, {"dataset": "mipnerf360", "set": "DEV", "kind": "one-pass"}, {"mask_dir": "m"}, "oracle", 6, 24)
    assert m["pose_shift"] == 1 and m["depth_source_masks"] == "oracle" and m["arm"] == "off_path" and m["scene"] == "garden"
    assert m["seed"] == 2 and isinstance(m["seed"], int)                   # step 52f D6: the seed the run was started with


def test_meta_core_carries_the_seed_it_was_given():
    for sd in (0, 1, 2):
        a = argparse.Namespace(name="garden", arm="on_path", identity_null=False, pose_shift=0, seed=sd)
        assert D.meta_core(a, {"dataset": "mipnerf360", "set": "DEV", "kind": "one-pass"}, {"mask_dir": "m"}, "oracle", 6, 24)["seed"] == sd


# ---------------------------------------------------------------------------------------- step 52b: richer CPU stand-ins
def plane_t(K, w2c):
    """`plane` again, but in torch ops so that gradients flow back to `w2c` (the camera nudge needs that)."""
    K = torch.as_tensor(np.asarray(K), dtype=torch.float64)
    w = torch.as_tensor(w2c).double()
    v, u = torch.meshgrid(torch.arange(H) + 0.5, torch.arange(W) + 0.5, indexing="ij")
    d = torch.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], torch.ones_like(u)], -1).double()
    c2w = torch.linalg.inv(w)
    dw, o = d @ c2w[:3, :3].T, c2w[:3, 3]
    p = o + dw * ((Z - o[2]) / dw[..., 2])[..., None]
    return tex(p[..., 0], p[..., 1]).float()[..., None].expand(H, W, 3)


class ImperfectPlane(Method):
    """A stand-in with an error of 20 to 35 dB against the photo, a patch it does NOT claim and a patch with alpha < 1."""

    def __init__(self, differentiable=False, amp=0.05):
        self.differentiable, self.amp = differentiable, amp
        self.train_names, self.train_c2w = [], np.zeros((0, 4, 4))

    def tensors(self):
        return {"x": torch.zeros(3)}

    def scene_extent(self):
        return 1.0

    def render(self, K, w2c, width, height):
        v, u = torch.meshgrid(torch.arange(H) + 0.5, torch.arange(W) + 0.5, indexing="ij")
        err = (self.amp * torch.sin(0.9 * u) * torch.cos(0.6 * v)).float()[..., None]
        rgb = plane_t(K, w2c if self.differentiable else np.asarray(w2c, dtype=np.float64)) + err
        alpha, claimed = torch.ones(H, W), torch.ones(H, W, dtype=torch.bool)
        alpha[34:42, 36:50] = 0.3
        claimed[28:34, 40:60] = False
        return {"rgb": rgb, "alpha": alpha, "claimed": claimed}


def geo_rich(names):
    """Observed except two patches (one unobserved, one unknown); novelty in five column strips so every band counts."""
    out = {}
    for n in names:
        obs, unk = np.ones((H, W), bool), np.zeros((H, W), bool)
        obs[26:42, 36:62] = False
        obs[2:8, 2:14], unk[2:8, 2:14] = False, True
        nov = np.zeros((H, W), np.float32)
        for k, (a, b) in enumerate(((0, 12), (12, 24), (24, 36), (36, 48), (48, 64))):
            nov[:, a:b] = (2.0, 10.0, 20.0, 40.0, 70.0)[k]
        nov[~obs] = np.nan
        out[n] = {"observed": obs, "novelty_deg": nov, "unknown": unk}
    return out


def rich_methods():
    return ({"floor": ImperfectPlane(False, 0.08), "N0": ImperfectPlane(False, 0.06), "N1": ImperfectPlane(False, 0.05),
             "N1x4": ImperfectPlane(False, 0.04), "a1": ImperfectPlane(True, 0.05)}, {"oracle": ImperfectPlane(True, 0.045)})


def rich_scene():
    sc, names = make_scene()
    photos = {n: plane(sc.K[i], sc.w2c[i]) for i, n in enumerate(names)}
    return sc, names, photos


def rich_run():
    sc, names, photos = rich_scene()
    methods, ref = rich_methods()
    return D.score_arm(names, sc, geo_rich(names), lambda n: photos[n], methods, align.Sim3(1.0, np.eye(3), np.zeros(3)), [0.5] * 3, "cpu", ref)


def test_k1_default_path_matches_the_snapshot():
    """Step 52b K1: the default path reproduces the records written BEFORE the step 52b edits (tests/data/run_dev_snapshot.json)."""
    snap = json.loads((Path(__file__).parent / "data" / "run_dev_snapshot.json").read_text())
    now = json.loads(json.dumps({"stand_in_run": stand_in_run()[2], "rich_run": rich_run()}, allow_nan=True, default=R._js))

    def same(a, b, path="$"):
        if isinstance(a, dict):
            assert isinstance(b, dict) and list(a) == list(b), path
            for k in a:
                same(a[k], b[k], f"{path}.{k}")
        elif isinstance(a, list):
            assert isinstance(b, list) and len(a) == len(b), path
            for i, (x, y) in enumerate(zip(a, b)):
                same(x, y, f"{path}[{i}]")
        elif isinstance(a, float) and isinstance(b, float):
            assert a == b or (a != a and b != b) or abs(a - b) <= 1e-9, (path, a, b)
        else:
            assert a == b, (path, a, b)
    same(snap, now)
