"""Known answers K1-K4 of step 61 (CPU only; the model itself is never imported)."""
import importlib.util
import json
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


ffa = _load("ff_anysplat_t", "afterframe/poses/ff_anysplat.py")


def _rot(axis, deg):
    a = np.radians(deg)
    c, s = np.cos(a), np.sin(a)
    return {"x": np.array([[1, 0, 0], [0, c, -s], [0, s, c]]), "y": np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]),
            "z": np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])}[axis]


def _cams(n=5, seed=0):
    rng = np.random.default_rng(seed)
    w2c = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        R = _rot("y", 10 * i - 20) @ _rot("x", 5 * i) @ _rot("z", 3 * i)
        c = np.array([0.3 * i - 0.6, 0.5 * np.sin(i), 0.4 * np.cos(1.3 * i)])
        w2c[i, :3, :3] = R
        w2c[i, :3, 3] = -R @ c
    return w2c, rng.uniform([-1, -1, 4], [1, 1, 6], size=(40, 3))


def _project(K, w2c, pts):
    x = pts @ w2c[:3, :3].T + w2c[:3, 3]
    u = x @ K.T
    return u[:, :2] / u[:, 2:3]


def _case(W, H, w, h):
    w2c, pts = _cams()
    K_o = np.array([[900.0, 0, W / 2 + 7], [0, 880.0, H / 2 - 5], [0, 0, 1]])             # truth, ORIGINAL photo
    K_p = np.diag([w / W, h / H, 1.0]) @ K_o                                                # the (w x h) picture's own matrix
    K_norm = np.tile(np.diag([1 / w, 1 / h, 1.0]) @ K_p, (len(w2c), 1, 1))                  # model output: row 0 / w, row 1 / h
    c2w = np.linalg.inv(w2c)                                                                # model output: camera-to-world, by hand
    got_w2c, got_Kp, got_K = ffa.convert(c2w, K_norm, (h, w), np.tile([W, H], (len(w2c), 1)))
    for i in range(len(w2c)):
        assert np.abs(_project(K_o, w2c[i], pts) - _project(got_K[i], got_w2c[i], pts)).max() < 1e-4
        # and the processed-size matrix projects to the pixel of the resized picture
        assert np.abs(_project(K_p, w2c[i], pts) - _project(got_Kp[i], got_w2c[i], pts)).max() < 1e-4


def test_k1_convention_and_k():
    _case(1000, 1000, 448, 448)
    _case(1297, 840, 686, 448)                  # the garden case, no crop


def test_k1_second_case_non_square_resize():
    _case(1297, 840, 448, 448)                  # aspect 1.544 -> 1: the two axes scale differently


def test_proc_size_no_crop_multiple_of_14():
    assert ffa.proc_size(1297, 840) == (686, 448)
    assert ffa.proc_size(840, 1297) == (448, 686)
    assert ffa.proc_size(1000, 1000) == (448, 448)


def _arrays(n=6, h=28, w=42):
    rng = np.random.default_rng(1)
    w2c, _ = _cams(n)
    orig = np.tile([84, 56], (n, 1))
    Kn = np.tile([[30.0 / w, 0, 0.5], [0, 30.0 / h, 0.5], [0, 0, 1]], (n, 1, 1))
    _, Kp, K = ffa.convert(np.linalg.inv(w2c), Kn, (h, w), orig)
    return dict(names=[f"p{i}.jpg" for i in range(n)], w2c=w2c, K=K, K_proc=Kp, depth=rng.uniform(1, 5, (n, h, w)),
                conf=rng.uniform(1, 3, (n, h, w)), proc_hw=(h, w), orig_wh=orig, meta={"x": 1})


def test_k2_contract_same_keys_shapes_dtypes_as_da3_and_ff_to_sfm_reads_it(tmp_path):
    a = _arrays()
    p = tmp_path / "a.npz"
    ffa.write_npz(p, ffa.build_npz_arrays(**a))
    got = np.load(p)
    q = tmp_path / "d.npz"                      # the DA3 writer's np.savez line (ff_da3.py), made-up arrays
    n = len(a["names"])
    np.savez(q, names=np.array(a["names"]), w2c=a["w2c"], K=a["K"], K_proc=a["K_proc"].astype(np.float64),
             depth=a["depth"].astype(np.float32), conf=a["conf"].astype(np.float32), proc_hw=np.array(a["proc_hw"]),
             orig_wh=a["orig_wh"], chunks=np.array([[0, n]]), seams=json.dumps([]), meta_json=json.dumps({}))
    ref = np.load(q)
    assert sorted(got.files) == sorted(ref.files)
    for k in ref.files:
        assert got[k].shape == ref[k].shape, k
        assert got[k].dtype.kind == ref[k].dtype.kind and (got[k].dtype.kind == "U" or got[k].dtype.itemsize == ref[k].dtype.itemsize), k
    from afterframe.poses import ff_to_sfm
    imgs = tmp_path / "imgs"
    imgs.mkdir()
    for nm in a["names"]:
        Image.fromarray(np.zeros((56, 84, 3), np.uint8)).save(imgs / nm)
    out = tmp_path / "sfm"
    import sys
    old = sys.argv
    sys.argv = ["ff_to_sfm", "--npz", str(p), "--images", str(imgs), "--out", str(out), "--points", "500"]
    try:
        ff_to_sfm.main()
    finally:
        sys.argv = old
    assert (out / "sparse" / "0" / "images.bin").exists() and (out / "sfm.json").exists()


def test_k3_only_the_list_is_opened(tmp_path, monkeypatch):
    for n in ("a.jpg", "b.jpg"):
        Image.fromarray(np.zeros((20, 30, 3), np.uint8)).save(tmp_path / n)
    (tmp_path / "secret.jpg").write_bytes(b"not an image at all")
    opened = []
    real = Image.open

    def rec(fp, *a, **k):
        opened.append(Path(fp).name)
        return real(fp, *a, **k)
    monkeypatch.setattr(Image, "open", rec)
    imgs, orig = ffa.load_photos(tmp_path, ["a.jpg", "b.jpg"])
    assert sorted(opened) == ["a.jpg", "b.jpg"] and imgs.shape[0] == 2 and orig.tolist() == [[30, 20], [30, 20]]


def test_k4_every_2_of_9_names():
    names = [f"n{i}" for i in range(9)]
    assert ffa.pick_names(names, 2) == ["n0", "n2", "n4", "n6", "n8"]
    arrays = ffa.build_npz_arrays(ffa.pick_names(names, 2), np.tile(np.eye(4), (5, 1, 1)), np.zeros((5, 3, 3)), np.zeros((5, 3, 3)),
                                  np.zeros((5, 2, 2)), np.zeros((5, 2, 2)), (2, 2), np.zeros((5, 2)), {})
    assert arrays["names"].tolist() == ["n0", "n2", "n4", "n6", "n8"]
