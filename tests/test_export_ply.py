import numpy as np
from afterframe.export.ply import read_gs_ply, write_gs_ply


def test_roundtrip(tmp_path):
    rng = np.random.default_rng(0)
    N = 50
    q = rng.normal(size=(N, 4)).astype(np.float32)
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    d = dict(means=rng.normal(size=(N, 3)), sh0=rng.normal(size=(N, 1, 3)), shN=rng.normal(size=(N, 15, 3)),
             opacity_logit=rng.normal(size=N), scales_log=rng.normal(size=(N, 3)), quats=q)
    d = {k: np.asarray(v, np.float32) for k, v in d.items()}
    p = tmp_path / "a.ply"
    nbytes = write_gs_ply(p, d["means"], d["sh0"], d["shN"], d["opacity_logit"], d["scales_log"], d["quats"])
    assert nbytes == p.stat().st_size
    r = read_gs_ply(p)
    for k in d:
        # quats are re-normalised on write (1 ulp); everything else is bit-identical
        assert (np.allclose(r[k], d[k], atol=1e-6, rtol=0) if k == "quats" else np.array_equal(r[k], d[k])), k


def test_header_layout_and_channel_major(tmp_path):
    N = 2
    shN = np.arange(N * 15 * 3, dtype=np.float32).reshape(N, 15, 3)
    p = tmp_path / "b.ply"
    write_gs_ply(p, np.zeros((N, 3)), np.zeros((N, 1, 3)), shN, np.zeros(N), np.zeros((N, 3)), np.tile([1, 0, 0, 0], (N, 1)))
    head = p.read_bytes().split(b"end_header\n")[0].decode().splitlines()
    props = [l.split()[2] for l in head if l.startswith("property")]
    assert props[:9] == ["x", "y", "z", "nx", "ny", "nz", "f_dc_0", "f_dc_1", "f_dc_2"]
    assert props[9] == "f_rest_0" and props[53] == "f_rest_44" and props[54:] == ["opacity", "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3"]
    raw = np.frombuffer(p.read_bytes().split(b"end_header\n", 1)[1], "<f4").reshape(N, -1)
    # f_rest_1 is coefficient 1 of channel 0 (red), f_rest_15 is coefficient 0 of channel 1 (green)
    assert raw[0, 9 + 1] == shN[0, 1, 0] and raw[0, 9 + 15] == shN[0, 0, 1]
