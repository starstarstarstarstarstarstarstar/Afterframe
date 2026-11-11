"""A3 converters on a made-up scene with known cameras (no GPU, no DA3 package, no downloads)."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from afterframe.poses import ff_da3, ff_to_sfm  # noqa: E402  (numpy-only helpers; torch is imported inside ff_da3.main)


def _rot(axis, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return {0: np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), 1: np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            2: np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


def make_cameras(n=14, seed=3):
    """n cameras on a wobbling arc, looking roughly at the origin; returns w2c [n,4,4]."""
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        th = np.radians(-50 + 100 * i / (n - 1))
        c = np.array([4 * np.sin(th), 0.4 * np.sin(3 * th) + 0.2 * rng.normal(), -4 * np.cos(th) + 0.1 * rng.normal()])
        z = -c / np.linalg.norm(c)
        x = np.cross([0, 1.0, 0], z); x /= np.linalg.norm(x)
        y = np.cross(z, x)
        Rc = np.stack([x, y, z], 1) @ _rot(2, 6 * rng.normal()) @ _rot(0, 4 * rng.normal())
        w = np.eye(4)
        w[:3, :3] = Rc.T
        w[:3, 3] = -Rc.T @ c
        out.append(w)
    return np.stack(out)


def angle(Ra, Rb):
    return np.degrees(np.arccos(np.clip((np.trace(Ra.T @ Rb) - 1) / 2, -1, 1)))


def make_npz(tmp, w2c, W=64, H=48, h=24, w=32):
    names = [f"IMG_{i:03d}.JPG" for i in range(len(w2c))]
    imgs = tmp / "images"
    imgs.mkdir()
    rng = np.random.default_rng(0)
    for n in names:
        Image.fromarray(rng.integers(0, 255, (H, W, 3), dtype=np.uint8)).save(imgs / n)
    Kp = np.tile(np.array([[28.0, 0, w / 2], [0, 30.0, h / 2], [0, 0, 1]]), (len(names), 1, 1))
    K = Kp.copy()
    K[:, 0] *= W / w
    K[:, 1] *= H / h
    depth = np.full((len(names), h, w), 4.0, np.float32)
    conf = np.random.default_rng(1).random((len(names), h, w)).astype(np.float32)
    seams = json.dumps([])
    np.savez(tmp / "ff.npz", names=np.array(names), w2c=w2c, K=K, K_proc=Kp, depth=depth, conf=conf, proc_hw=np.array([h, w]),
             orig_wh=np.array([[W, H]] * len(names)), chunks=np.array([[0, len(names)]]), seams=seams,
             meta_json=json.dumps({"checkpoint": "test"}))
    return tmp / "ff.npz", imgs, names


def test_round_trip_poses_and_intrinsics(tmp_path):
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.methods import a1
    w2c = make_cameras()
    npz, imgs, names = make_npz(tmp_path, w2c)
    info = ff_to_sfm.convert(npz, imgs, tmp_path / "sfm", n_points=500, seed=0)
    for f in ("cameras.bin", "images.bin", "points3D.bin"):
        assert (tmp_path / "sfm" / "sparse" / "0" / f).exists()
    assert info["images_registered"] == len(names) and info["num_points3D"] > 0
    sc = load_colmap_scene(tmp_path / "sfm", "images")
    assert sc.names == sorted(names)
    worst = max(angle(sc.w2c[i][:3, :3], w2c[i][:3, :3]) for i in range(len(names)))
    assert worst < 0.01, worst
    assert np.abs(sc.w2c[:, :3, 3] - w2c[:, :3, 3]).max() < 1e-6
    assert np.allclose(sc.K[0], [[56, 0, 32], [0, 60, 24], [0, 0, 1]])        # intrinsics for the ORIGINAL 64x48 photo
    assert a1.sfm_matches(tmp_path / "sfm", names, seed=0)                    # what a1.build(reuse_sfm=...) checks
    rec = json.loads((tmp_path / "sfm" / "sfm.json").read_text())
    for k in ("mapper", "camera_model", "seed", "images_given", "images_registered", "source"):
        assert k in rec


def test_starting_points_lie_on_the_known_plane(tmp_path):
    w2c = make_cameras(2)[:1]
    npz, imgs, names = make_npz(tmp_path, w2c)
    z = np.load(npz)
    xyz, rgb = ff_to_sfm.sample_points({k: z[k] for k in z.files}, imgs, 300, 0)
    assert len(xyz) == len(rgb) and 100 < len(xyz) <= 300
    # one camera, planar depth 4: every point is at least 4 from the centre and within 4/cos(half-fov) of it
    c = -np.einsum("nji,nj->ni", w2c[:, :3, :3], w2c[:, :3, 3])
    dmin = np.min(np.linalg.norm(xyz[:, None] - c[None], axis=2), axis=1)
    assert dmin.min() >= 4.0 - 1e-6 and dmin.max() < 8


def test_join_recovers_a_moved_chunk():
    w2c = make_cameras(16)
    s, R, t = 0.37, _rot(1, 33) @ _rot(0, -12), np.array([1.0, -2.0, 0.5])
    moved = ff_da3.apply_sim(w2c, s, R, t)                                    # the same cameras seen in another frame / scale
    ranges = ff_da3.chunk_ranges(16, 10, 4)
    assert ranges == [(0, 10), (6, 16)]
    parts = [{"w2c": w2c[0:10]}, {"w2c": moved[6:16]}]
    joined, dscale, seams = ff_da3.join_chunks(parts, ranges, 16)
    assert seams[0]["rot_max_deg"] < 0.01 and seams[0]["pos_max_frac"] < 1e-6
    for i in range(16):
        assert angle(joined[i][:3, :3], w2c[i][:3, :3]) < 0.01
    assert np.abs(ff_da3.centres(joined) - ff_da3.centres(w2c)).max() < 1e-6
    assert abs(dscale[12] - 1 / s) < 1e-6                                     # depth of a joined photo is scaled by the seam scale


def test_b1_catches_the_two_controls():
    from afterframe.methods import a3
    ref = make_cameras(20)
    s, R, t = 2.5, _rot(2, 20), np.array([0.3, 0.2, -1.0])
    est = ff_da3.apply_sim(ref, s, R, t)                                      # estimator got it right up to a similarity
    rep = a3.compare_to_a1(est, ref)
    assert rep["right"]["rot_median_deg"] < 0.01 and rep["bar_met"]
    assert rep["control_inverse"]["rot_median_deg"] > a3.B1_BAR_DEG
    assert rep["control_flip_y"]["rot_median_deg"] > a3.B1_BAR_DEG
    assert rep["controls_missed_bar"]
    # a convention slip is caught: the estimator output read as the inverse
    wrong = a3.compare_to_a1(a3.invert_reading(est), ref)
    assert not wrong["bar_met"]


def test_carry_across_right_pose_beats_far_pose():
    from afterframe.methods import a3
    h, w = 40, 56
    rng = np.random.default_rng(5)
    K = np.array([[50.0, 0, w / 2], [0, 50.0, h / 2], [0, 0, 1]])
    # a textured fronto-parallel wall at z=5 seen by two near cameras (second one moved sideways)
    wall = rng.random((120, 160, 3))
    def cam(x):
        w2c = np.eye(4); w2c[0, 3] = -x
        return w2c
    def render(w2c):
        v, u = np.mgrid[0:h, 0:w]
        X = (u - K[0, 2]) / K[0, 0] * 5.0 + (-w2c[0, 3])
        Y = (v - K[1, 2]) / K[1, 1] * 5.0
        return wall[np.clip((Y * 20 + 60).astype(int), 0, 119), np.clip((X * 20 + 80).astype(int), 0, 159)]
    ci, cj, cf = cam(0.0), cam(0.3), cam(3.0)
    img_i = render(ci)
    out, mask = a3.lift_and_draw(np.full((h, w), 5.0), K, ci, img_i, K, cj)
    assert mask.mean() > 0.6
    right = a3._psnr(out[mask], render(cj)[mask])
    outc, maskc = a3.lift_and_draw(np.full((h, w), 5.0), K, ci, img_i, K, cf)
    ctrl = a3._psnr(outc[maskc], render(cj)[maskc]) if maskc.sum() else -99
    assert right - ctrl > 3.0, (right, ctrl)
