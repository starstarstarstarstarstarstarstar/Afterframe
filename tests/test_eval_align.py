import numpy as np
import pytest
import torch
from scipy.spatial.transform import Rotation

from afterframe.eval import align as A


def rand_sim(rng, scale):
    R = Rotation.random(random_state=int(rng.integers(1 << 30))).as_matrix()
    return scale, R, rng.normal(size=3) * 5


def test_umeyama_known_answer():
    rng = np.random.default_rng(0)
    worst = 0.0
    for scale in [0.1, 0.5, 1.0, 3.7, 10.0]:
        s, R, t = rand_sim(rng, scale)
        src = rng.normal(size=(60, 3)) * 3
        dst = s * src @ R.T + t
        s2, R2, t2 = A.umeyama_sim3(src, dst)
        worst = max(worst, abs(s2 / s - 1), np.abs(R2 - R).max(), np.abs(t2 - t).max() / max(1, abs(t).max()))
    assert worst < 1e-6, worst


def test_umeyama_mirror_is_proper_rotation():
    rng = np.random.default_rng(1)
    src = rng.normal(size=(40, 3))
    dst = src * np.array([1, 1, -1.0])  # mirror
    s, R, t = A.umeyama_sim3(src, dst)
    assert np.linalg.det(R) == pytest.approx(1.0, abs=1e-9)
    assert np.allclose(R @ R.T, np.eye(3), atol=1e-9)


def random_c2w(rng, n):
    out = np.tile(np.eye(4), (n, 1, 1))
    out[:, :3, :3] = Rotation.random(n, random_state=3).as_matrix()
    out[:, :3, 3] = rng.normal(size=(n, 3)) * 4
    return out


def test_align_cameras_and_pose_mapping():
    rng = np.random.default_rng(2)
    ref = random_c2w(rng, 50)
    s, R, t = rand_sim(rng, 3.7)
    meth = ref.copy()
    meth[:, :3, :3] = R @ ref[:, :3, :3]
    meth[:, :3, 3] = s * ref[:, :3, 3] @ R.T + t
    meth[:3, :3, 3] += 5.0  # three gross outliers... below the 10% trim
    sim = A.align_cameras(meth, ref)
    assert sim.s == pytest.approx(s, rel=1e-6) and sim.rms_ref < 1e-6 and sim.n_used == 45
    # an un-corrupted camera maps exactly onto its method pose
    w2c = A.ref_pose_in_method_frame(sim, np.linalg.inv(ref[10]))
    assert np.allclose(np.linalg.inv(w2c), meth[10], atol=1e-6)


def test_colour_fit_known_and_identity():
    g = torch.Generator().manual_seed(0)
    img = torch.rand(40, 50, 3, generator=g, dtype=torch.float64)
    M0 = torch.tensor([[0.9, 0.05, 0.0], [0.02, 0.8, 0.1], [0.0, 0.03, 1.0]], dtype=torch.float64)
    b0 = torch.tensor([0.02, -0.01, 0.03], dtype=torch.float64)
    M, b = A.fit_colour(img, img @ M0.T + b0)
    assert (M - M0).abs().max() < 1e-3 and (b - b0).abs().max() < 1e-3
    M, b = A.fit_colour(img, img)
    assert (M - torch.eye(3, dtype=torch.float64)).abs().max() < 1e-6 and b.abs().max() < 1e-6
    mask = torch.zeros(40, 50, dtype=torch.bool)
    mask[:20] = True
    M, b = A.fit_colour(img, img @ M0.T + b0, mask)
    assert (M - M0).abs().max() < 1e-3


def test_rodrigues_matches_scipy():
    rv = np.array([0.3, -0.2, 0.5])
    R = A._rodrigues(torch.tensor(rv)).numpy()
    assert np.allclose(R, Rotation.from_rotvec(rv).as_matrix(), atol=1e-12)
    assert np.allclose(A._rodrigues(torch.zeros(3, dtype=torch.float64)).numpy(), np.eye(3), atol=1e-9)


class FakeModel:
    differentiable = False
    train_c2w = np.tile(np.eye(4), (3, 1, 1))

    def scene_extent(self):
        return 1.0

    def tensors(self):
        return {}

    def render(self, K, w2c, width, height):
        return {"rgb": torch.full((height, width, 3), 0.4), "alpha": torch.ones(height, width)}


def test_guard_non_differentiable():
    m = FakeModel()
    photo = torch.rand(16, 20, 3)
    with pytest.raises(RuntimeError, match="differentiable"):
        A.refine_test_pose(m, np.eye(3), np.eye(4), photo)
    r = A.score_variants(m, np.eye(3), np.eye(4), photo)
    assert r["pose_refinement"] == "not available"
    assert r["pose"] == r["raw"] and r["pose_colour"] == r["colour"]


def test_steps_cap():
    class D(FakeModel):
        differentiable = True
    with pytest.raises(ValueError, match="cap"):
        A.refine_test_pose(D(), np.eye(3), np.eye(4), torch.rand(8, 8, 3), steps=101)
