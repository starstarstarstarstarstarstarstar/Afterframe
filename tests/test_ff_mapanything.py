"""Known answers K1-K4 of step 60 (CPU only; the model itself is not imported)."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ffm = _load("ff_mapanything_t", "afterframe/poses/ff_mapanything.py")
ffd = _load("ff_da3_t", "afterframe/poses/ff_da3.py")


def _rot(axis, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return {"x": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), "y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            "z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


def _cams(n=5, seed=0):
    """Made-up truth: world-to-camera poses (OpenCV axes), built from look-at style rotations, and 3D points in front of all."""
    rng = np.random.default_rng(seed)
    w2c = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        R = _rot("y", 10 * i - 20) @ _rot("x", 5 * i) @ _rot("z", 3 * i)
        c = np.array([0.3 * i - 0.6, 0.5 * np.sin(i), 0.4 * np.cos(1.3 * i)])        # camera centre in world
        w2c[i, :3, :3] = R
        w2c[i, :3, 3] = -R @ c
    pts = rng.uniform([-1, -1, 4], [1, 1, 6], size=(40, 3))
    return w2c, pts


def _project(K, w2c, pts):
    x = pts @ w2c[:3, :3].T + w2c[:3, 3]
    u = x @ K.T
    return u[:, :2] / u[:, 2:3]


def _case(W, H, w, h):
    w2c, pts = _cams()
    K_o = np.array([[900.0, 0, W / 2 + 7], [0, 880.0, H / 2 - 5], [0, 0, 1]])           # truth, ORIGINAL photo
    # the model works on the (w x h) picture: every pixel is the original one divided by (W/w, H/h) per axis
    S = np.diag([w / W, h / H, 1.0])
    K_p = np.tile(S @ K_o, (len(w2c), 1, 1))
    c2w = np.linalg.inv(w2c)                      # the model's `camera_poses`, built by hand: OpenCV cam2world
    got_w2c, got_K = ffm.convert_chunk(c2w, K_p, (h, w), np.tile([W, H], (len(w2c), 1)))
    for i in range(len(w2c)):
        want = _project(K_o, w2c[i], pts)
        have = _project(got_K[i], got_w2c[i], pts)
        assert np.abs(want - have).max() < 1e-4


def test_k1_convention_and_k():
    _case(1297, 840, 518, 336)  # same-ish aspect
    _case(1000, 1000, 518, 518)


def test_k1_second_case_non_square_resize():
    _case(1297, 840, 518, 392)  # aspect 1.544 -> 1.321: the two axes scale differently


def test_k2_join_equals_da3_and_undoes_a_scale():
    w2c, _ = _cams(n=12)
    ranges = ffm.chunk_ranges(12, 8, 4)
    assert ranges == ffd.chunk_ranges(12, 8, 4)
    # chunk 2 sees the same cameras in its own frame: rotated, shifted, and at the WRONG scale (3x)
    R = _rot("y", 30); t = np.array([1.0, -2.0, 0.5])
    parts = []
    for k, (a, b) in enumerate(ranges):
        wk = w2c[a:b]
        if k == 1:
            wk = ffd.apply_sim(wk, 3.0, R, t)
        parts.append({"w2c": wk})
    mine = ffm.join_chunks(parts, ranges, 12)
    ref = ffd.join_chunks(parts, ranges, 12)
    assert np.abs(mine[0] - ref[0]).max() < 1e-9 and np.abs(mine[1] - ref[1]).max() < 1e-9
    assert np.abs(mine[0] - w2c).max() < 1e-6                  # the wrong scale is undone: back to the truth
    assert abs(mine[1][-1] - 1 / 3) < 1e-6                     # the join says so: depths of that chunk are shrunk by 1/3


def _arrays(n=6, h=28, w=42):
    rng = np.random.default_rng(1)
    w2c, _ = _cams(n)
    Kp = np.tile([[30.0, 0, w / 2], [0, 30.0, h / 2], [0, 0, 1]], (n, 1, 1))
    orig = np.tile([84, 56], (n, 1))
    return dict(names=[f"p{i}.jpg" for i in range(n)], w2c=w2c, K=ffm.rescale_K(Kp, (h, w), orig), K_proc=Kp,
                depth=rng.uniform(1, 5, (n, h, w)), conf=rng.uniform(0, 1, (n, h, w)), proc_hw=(h, w), orig_wh=orig,
                ranges=[(0, n)], seams=[], meta={"x": 1})


def test_k3_contract_same_keys_shapes_dtypes_as_da3_and_ff_to_sfm_reads_it(tmp_path):
    a = _arrays()
    p = tmp_path / "m.npz"
    ffm.write_npz(p, **a)
    got = np.load(p)
    # the DA3 writer, called as ff_da3.main calls it (same np.savez line, made-up arrays)
    q = tmp_path / "d.npz"
    np.savez(q, names=np.array(a["names"]), w2c=a["w2c"], K=a["K"], K_proc=a["K_proc"].astype(np.float64),
             depth=a["depth"].astype(np.float32), conf=a["conf"].astype(np.float32), proc_hw=np.array(a["proc_hw"]),
             orig_wh=a["orig_wh"], chunks=np.array(a["ranges"]), seams=json.dumps([]), meta_json=json.dumps({}))
    ref = np.load(q)
    assert sorted(got.files) == sorted(ref.files)
    for k in ref.files:
        assert got[k].shape == ref[k].shape, k
        assert got[k].dtype.kind == ref[k].dtype.kind and (got[k].dtype.kind == "U" or got[k].dtype.itemsize == ref[k].dtype.itemsize), (k, got[k].dtype, ref[k].dtype)
    from afterframe.poses import ff_to_sfm
    imgs = tmp_path / "imgs"
    imgs.mkdir()
    for n in a["names"]:
        Image.fromarray(np.zeros((56, 84, 3), np.uint8)).save(imgs / n)
    out = tmp_path / "sfm"
    ff_to_sfm.main(["--npz", str(p), "--images", str(imgs), "--out", str(out), "--points", "500"]) \
        if _takes_argv(ff_to_sfm) else _run_cli(ff_to_sfm, p, imgs, out)
    assert (out / "sparse" / "0" / "images.bin").exists() and (out / "sfm.json").exists()


def _takes_argv(m):
    import inspect
    return "argv" in inspect.signature(m.main).parameters


def _run_cli(m, p, imgs, out):
    import sys
    old = sys.argv
    sys.argv = ["ff_to_sfm", "--npz", str(p), "--images", str(imgs), "--out", str(out), "--points", "500"]
    try:
        m.main()
    finally:
        sys.argv = old


def test_k4_only_the_list_is_opened(tmp_path):
    for i in range(3):
        Image.fromarray(np.full((20, 30, 3), 40 * i, np.uint8)).save(tmp_path / f"a{i}.png")
    (tmp_path / "not_in_list.png").write_bytes(b"this is not an image \x00\x01")
    (tmp_path / "notes.txt").write_text("x")
    opened = []

    def rec(path):
        opened.append(Path(path).name)
        return Image.open(path)

    imgs, wh = ffm.load_listed(tmp_path, ["a0.png", "a1.png", "a2.png"], open_fn=rec)
    assert opened == ["a0.png", "a1.png", "a2.png"]
    assert wh.tolist() == [[30, 20]] * 3 and len(imgs) == 3
