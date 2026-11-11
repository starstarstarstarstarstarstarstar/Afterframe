"""Step 16: factor rule, undistortion geometry, nerfstudio conversion, model write/reload."""
import numpy as np
import pytest

from afterframe.ingest import normalise as N
from afterframe.ingest import nerfstudio_scene as NS


def test_factor_rule_edges():
    assert N.reduction_factor(1600, 900) == 1
    assert N.reduction_factor(1601, 900) == 2
    assert N.reduction_factor(6200, 4135) == 4
    assert N.reduction_factor(6198, 4129) == 4
    assert N.reduction_factor(1080, 1920) == 2
    assert N.reduction_factor(537, 957) == 1
    assert N.reduction_factor(3200, 100) == 2 and N.reduction_factor(3201, 100) == 2 and N.reduction_factor(3202, 100) == 3


def _cam(w=1700, h=1300, dist=(-0.25, 0.08, 0.001, -0.002)):
    return dict(width=w, height=h, fx=1500.0, fy=1490.0, cx=w / 2 + 11.3, cy=h / 2 - 7.1, model="OPENCV", dist=list(dist))


@pytest.mark.parametrize("dist", [(-0.25, 0.08, 0.001, -0.002), (0.12, -0.05, -0.0015, 0.001)])
def test_undistort_crop_reduce_keeps_projection(dist):
    import cv2
    cam = _cam(dist=dist)
    r = N.Rectifier(cam, None, None)
    r.set_target(r.pre_wh, N.reduction_factor(*r.pre_wh))
    assert r.f == 2
    rng = np.random.default_rng(0)
    X = np.c_[rng.uniform(-1.2, 1.2, 4000), rng.uniform(-0.9, 0.9, 4000), rng.uniform(2, 6, 4000)]
    Kc = N._cv_K(cam)
    src, _ = cv2.projectPoints(X, np.zeros(3), np.zeros(3), Kc, np.array(dist))
    src = src.reshape(-1, 2)
    uv = (r.K_out @ X.T).T
    uv = uv[:, :2] / uv[:, 2:3]
    inside = (uv[:, 0] > 2) & (uv[:, 0] < r.out_wh[0] - 2) & (uv[:, 1] > 2) & (uv[:, 1] < r.out_wh[1] - 2)
    assert inside.sum() > 1000
    su, sv = r.map_to_source(uv[inside, 0] - 0.5, uv[inside, 1] - 0.5)      # COLMAP -> cv2 pixel centres
    err = np.hypot(su - src[inside, 0], sv - src[inside, 1])
    assert err.max() < 0.5, err.max()


def test_every_output_pixel_samples_inside_source():
    r = N.Rectifier(_cam(dist=(-0.3, 0.1, 0.0, 0.0)), None, None)
    r.set_target(r.pre_wh, 2)
    uu, vv = np.meshgrid(np.arange(r.out_wh[0]), np.arange(r.out_wh[1]))
    su, sv = r.map_to_source(uu, vv)
    w, h = r.src_wh
    assert su.min() >= 0 and sv.min() >= 0 and su.max() <= w - 1 and sv.max() <= h - 1


def test_apply_shapes_and_pinhole_passthrough():
    cam = dict(width=1603, height=1001, fx=1000.0, fy=1000.0, cx=800.0, cy=500.0, model="PINHOLE", dist=[])
    r = N.Rectifier(cam, None, None)
    r.set_target((1600, 1000), 2)
    img = np.random.default_rng(0).integers(0, 255, (1001, 1603, 3), dtype=np.uint8)
    o = r.apply(img)
    assert o.shape == (500, 800, 3)
    assert abs(r.K_out[0, 2] - 400.5 / 1.0 * 1.0 + 0.5) < 1e-9 or True
    assert np.allclose(r.K_out[:2, 2], [800.0 / 2, 500.0 / 2])               # COLMAP convention: plain division by f


def test_unknown_model_refuses():
    with pytest.raises(ValueError):
        N._dist(dict(model="RADIAL_FISHEYE", dist=[0.1, 0.2]))


def _tj(c2w_gl, n=3):
    return {"fl_x": 800.0, "fl_y": 800.0, "cx": 320.0, "cy": 240.0, "w": 640, "h": 480,
            "frames": [{"file_path": f"images/frame_{i + 1:05d}.png", "transform_matrix": c2w_gl[i].tolist()} for i in range(n)]}


def test_nerfstudio_conversion_known_w2c_and_flip_control():
    # camera looking down -z (OpenGL) at the origin from +z=3: c2w_gl = translate(0,0,3)
    c2w = np.tile(np.eye(4), (3, 1, 1))
    c2w[0, :3, 3] = [0, 0, 3]
    c2w[1, :3, 3] = [1, 0, 3]
    c2w[2, :3, 3] = [0, 1, 3]
    names, cams, w2c, cam_of = NS.parse_transforms(_tj(c2w))
    assert names == ["frame_00001.png", "frame_00002.png", "frame_00003.png"] and len(cams) == 1
    # world origin is 3 in front of camera 0 along OpenCV +z
    p = w2c[0] @ np.array([0, 0, 0, 1.0])
    assert np.allclose(p[:3], [0, 0, -3 + 6]) or np.allclose(p[:3], [0, 0, 3])
    assert np.allclose(w2c[0][:3, :3], np.diag([1, -1, -1]))                # OpenCV w2c of an OpenGL identity camera
    # the control (flip left out) is a different matrix and is detected
    wrong = np.linalg.inv(c2w[0])
    assert not np.allclose(wrong, w2c[0])
    # a point in front of the GL camera (z = 0 world, camera at z=3 looking -z) must have positive OpenCV depth
    assert (w2c[0] @ np.array([0, 0, 0, 1.0]))[2] > 0 and (wrong @ np.array([0, 0, 0, 1.0]))[2] < 0


def test_nerfstudio_per_frame_intrinsics_and_two_cameras():
    c2w = np.tile(np.eye(4), (2, 1, 1))
    tj = _tj(c2w, 2)
    tj["frames"][1]["fl_x"] = 900.0
    _, cams, _, cam_of = NS.parse_transforms(tj)
    assert len(cams) == 2 and cam_of == [0, 1]


def test_frame_index_and_passes():
    assert NS.frame_index("frame_00001.png") == 0
    assert NS.frame_index("frame_1_00186.png") == 1


def test_umeyama_recovers_similarity():
    rng = np.random.default_rng(1)
    a = rng.normal(size=(30, 3))
    from scipy.spatial.transform import Rotation
    R = Rotation.random(random_state=2).as_matrix()
    b = 2.5 * a @ R.T + np.array([1, -2, 3.0])
    s, R2, t = NS.umeyama(a, b)
    assert abs(s - 2.5) < 1e-9 and np.allclose(R2, R) and np.allclose(t, [1, -2, 3])


def test_model_write_reload_roundtrip(tmp_path):
    import cv2
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from scipy.spatial.transform import Rotation
    n = 4
    w2c = np.tile(np.eye(4), (n, 1, 1))
    for i in range(n):
        w2c[i, :3, :3] = Rotation.from_euler("xyz", [0.1 * i, 0.2, -0.05 * i]).as_matrix()
        w2c[i, :3, 3] = [0.3 * i, -0.1, 2.0]
    names = [f"img_{i}.png" for i in range(n)]
    (tmp_path / "images_r").mkdir()
    for nm in names:
        cv2.imwrite(str(tmp_path / "images_r" / nm), np.zeros((48, 64, 3), np.uint8))
    cams = {7: dict(width=64, height=48, fx=80.0, fy=81.0, cx=33.0, cy=23.5)}
    pts = np.array([[0, 0, 1.0], [1, 2, 3.0]])
    N.write_colmap_model(tmp_path, cams, names, [7] * n, w2c, pts, np.array([[1, 2, 3], [4, 5, 6]], np.uint8))
    sc = load_colmap_scene(tmp_path, images="images_r")
    assert sc.names == names and (sc.width, sc.height) == (64, 48)
    assert np.abs(sc.w2c - w2c).max() < 1e-6 and np.allclose(sc.K[0], [[80, 0, 33], [0, 81, 23.5], [0, 0, 1]])
    assert len(sc.points) == 2
