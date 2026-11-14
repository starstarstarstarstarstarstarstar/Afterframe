import numpy as np
import pytest
import torch

from afterframe.export.evidence import CODES_PER_OCTAVE, compute_evidence, fan_angle_deg, footprint_sr, pack_evidence, unpack_evidence, unpack_fan

F = 400.0
K1 = np.array([[F, 0, 160.0], [0, F, 120.0], [0, 0, 1.0]])
EYE = np.eye(4)


def test_pack_roundtrip_and_never_drawn():
    looks = np.array([0.0, 1e-9, 3.7e-6, 0.02, 50.0])
    back, mis = unpack_evidence(pack_evidence(looks, np.array([0.0, 3.2, 300.0, 17.6, 9.0])))
    assert back[0] == 0.0                                                    # never drawn stays exactly "never drawn"
    assert np.all(np.abs(np.log2(back[1:] / looks[1:])) <= 0.5 / CODES_PER_OCTAVE + 1e-9)   # within half a code (6 %)
    assert mis.tolist() == [0, 3, 255, 18, 9]
    assert unpack_evidence(pack_evidence(looks))[1].tolist() == [0] * 5      # no photos: misfit 0


def test_footprint_known_answers():
    t32 = lambda v: torch.tensor([v], dtype=torch.float32)
    one = lambda s, q, p: float(footprint_sr(t32(p), t32(q), t32(s), torch.tensor([1.0 + 1 / 255]), torch.zeros(3)))
    # a flat disc facing the eye: 2 pi s1 s2 / d^2;  twice as far: a quarter;  turned edge-on (thin axis across the ray): 2 pi s2 s3 / d^2
    assert one([0.2, 0.1, 1e-4], [1.0, 0, 0, 0], [0.0, 0, 2.0]) == pytest.approx(2 * np.pi * 0.2 * 0.1 / 4, rel=1e-4)
    assert one([0.2, 0.1, 1e-4], [1.0, 0, 0, 0], [0.0, 0, 4.0]) == pytest.approx(2 * np.pi * 0.2 * 0.1 / 16, rel=1e-4)
    assert one([0.2, 0.1, 1e-4], [1.0, 0, 0, 0], [2.0, 0, 0.0]) == pytest.approx(2 * np.pi * 0.1 * 1e-4 / 4, rel=1e-3)
    # a quarter turn about y puts the thin axis across the ray again
    assert one([0.2, 0.1, 1e-4], [np.sqrt(0.5), 0, np.sqrt(0.5), 0], [0.0, 0, 2.0]) == pytest.approx(2 * np.pi * 0.1 * 1e-4 / 4, rel=1e-3)


def _gpu():
    if not torch.cuda.is_available():
        pytest.skip("needs the GPU rasteriser")


def test_one_piece_alone_two_cameras_equals_its_footprint():
    _gpu()
    means, quats, scales, op = np.array([[0.0, 0, 3.0]]), np.array([[1.0, 0, 0, 0]]), np.array([[0.2, 0.1, 0.01]]), np.array([0.7])
    far = EYE.copy(); far[2, 3] = 3.0                                        # second camera: the piece is 6 units away
    looks, misfit, drawn, fan, mdir = compute_evidence(means, quats, scales, op, np.stack([EYE, far]), np.stack([K1, K1]), 320, 240)
    assert fan[0] == pytest.approx(0.0, abs=0.5) and mdir[0] == pytest.approx([0, 0, 1], abs=1e-3)   # both cameras look along +z
    T = lambda a: torch.tensor(a, dtype=torch.float32)
    want = sum(float(footprint_sr(T(means), T(quats), T(scales), T(op), torch.tensor([0.0, 0, -z]))) for z in (0.0, 3.0))
    assert misfit is None and drawn.tolist() == [2]
    assert looks[0] == pytest.approx(want, rel=0.05)                         # rasterised weight / f^2 against the analytic footprint


def test_hidden_piece_has_no_looks_and_a_see_through_cover_leaves_some():
    _gpu()
    quats = np.array([[1.0, 0, 0, 0]] * 2); scales = np.array([[5.0, 5.0, 0.01], [0.2, 0.2, 0.01]]); means = np.array([[0.0, 0, 2.0], [0.0, 0, 3.0]])
    solid = compute_evidence(means, quats, scales, np.array([0.999, 0.9]), EYE[None], K1[None], 320, 240)[0]
    half = compute_evidence(means, quats, scales, np.array([0.5, 0.9]), EYE[None], K1[None], 320, 240)[0]
    alone = compute_evidence(means[1:], quats[1:], scales[1:], np.array([0.9]), EYE[None], K1[None], 320, 240)[0]
    assert solid[1] < 0.01 * alone[0]                                        # behind an opaque wall: under 1 % of its own footprint
    assert half[1] == pytest.approx(0.5 * alone[0], rel=0.05)                # behind a half see-through one: half


def test_misfit_is_the_photo_error_where_the_piece_is_drawn():
    _gpu()
    from gsplat import rasterization
    means, quats, scales, op = np.array([[0.0, 0, 3.0]]), np.array([[1.0, 0, 0, 0]]), np.array([[0.3, 0.3, 0.01]]), np.array([0.9])
    sh = np.full((1, 1, 3), 0.5)                                             # degree 0: colour = 0.5 + 0.2820948 * 0.5
    T = lambda a: torch.tensor(a, dtype=torch.float32, device="cuda")
    img, _, _ = rasterization(means=T(means), quats=T(quats), scales=T(scales), opacities=T(op), colors=T(sh), viewmats=T(EYE)[None], Ks=T(K1)[None],
                              width=320, height=240, sh_degree=0, packed=False, near_plane=0.01, far_plane=1e10)
    own = (img[0].clamp(0, 1) * 255).cpu().numpy()
    same = compute_evidence(means, quats, scales, op, EYE[None], K1[None], 320, 240, sh=sh, photo_fn=lambda c: own)[1]
    off = compute_evidence(means, quats, scales, op, EYE[None], K1[None], 320, 240, sh=sh, photo_fn=lambda c: own + 10.0)[1]
    assert same[0] == pytest.approx(0.0, abs=0.01) and off[0] == pytest.approx(10.0, abs=0.01)


def test_fan_angle_known_answers_and_packing():
    assert fan_angle_deg(1.0) == pytest.approx(0.0, abs=0.1)                 # one direction
    a = np.radians(np.linspace(-30, 30, 601)); mean = np.stack([np.sin(a), np.cos(a)], 1).mean(0)
    assert fan_angle_deg(np.linalg.norm(mean)) == pytest.approx(60.0, abs=0.5)   # an evenly filled 60 degree fan reads 60
    assert fan_angle_deg(0.0) == 180.0                                       # directions cancelling out: capped
    blob = pack_evidence(np.array([1e-4, 0.0]), np.array([3.0, 0.0]), np.array([60.2, 0.0]), np.array([[0.0, 0.6, 0.8], [0.0, 0.0, 0.0]]))
    assert len(blob) == 12
    fan, md = unpack_fan(blob, 2)
    assert fan.tolist() == [60.0, 0.0] and md[0] == pytest.approx([0, 0.6, 0.8], abs=0.005) and md[1].tolist() == [0, 0, 0]
    looks, mis = unpack_evidence(blob, 2)
    assert looks[1] == 0.0 and mis.tolist() == [3, 0] and unpack_fan(pack_evidence(np.array([1e-4])), 1) is None


def test_fan_of_a_piece_filmed_from_an_arc():
    _gpu()
    means, quats, scales, op = np.array([[0.0, 0, 0.0]]), np.array([[1.0, 0, 0, 0]]), np.array([[0.1, 0.1, 0.1]]), np.array([0.8])
    cams = []
    for deg in np.linspace(-40, 40, 41):                                     # 41 cameras on an 80 degree arc, 3 units away, looking at it
        a = np.radians(deg); c = np.array([3 * np.sin(a), 0, -3 * np.cos(a)]); z = -c / 3; x = np.cross([0, 1.0, 0], z); x /= np.linalg.norm(x); y = np.cross(z, x)
        c2w = np.eye(4); c2w[:3, 0], c2w[:3, 1], c2w[:3, 2], c2w[:3, 3] = x, y, z, c; cams.append(np.linalg.inv(c2w))
    fan, md = compute_evidence(means, quats, scales, op, np.stack(cams), np.stack([K1] * 41), 320, 240)[3:]
    assert fan[0] == pytest.approx(80.0, abs=3.0) and md[0] == pytest.approx([0, 0, 1], abs=0.01)
