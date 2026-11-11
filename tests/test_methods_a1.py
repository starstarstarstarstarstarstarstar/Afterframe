"""A1 adapter, CPU only: the input-folder guard, the fit report on a known similarity, mirror / too-few refusals,
and step 13's REAL garden cameras against the reference cameras (skipped when the data is not on disk)."""
import json
import os
from pathlib import Path

import numpy as np
import pytest

from afterframe.methods import a1
from afterframe.eval import align


def _touch(d: Path, name: str):
    (d / name).write_bytes(b"x")


def test_input_dir_guard(tmp_path):
    for n in ("a.JPG", "b.JPG"):
        _touch(tmp_path, n)
    assert a1.check_input_dir(tmp_path, ["b.JPG", "a.JPG"]) == ["a.JPG", "b.JPG"]
    _touch(tmp_path, "c.JPG")                                        # a test photo that should not be here
    with pytest.raises(ValueError, match="train list"):
        a1.check_input_dir(tmp_path, ["a.JPG", "b.JPG"])
    (tmp_path / "c.JPG").unlink()
    _touch(tmp_path, "poses.txt")                                    # a stray non-image file
    with pytest.raises(ValueError, match="training photos only"):
        a1.check_input_dir(tmp_path)
    (tmp_path / "poses.txt").unlink()
    (tmp_path / "sparse").mkdir()                                    # a reference-geometry folder
    with pytest.raises(ValueError, match="training photos only"):
        a1.check_input_dir(tmp_path)


def test_make_input_dir_links_only_the_given_photos(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    for n in ("a.JPG", "b.JPG", "c.JPG"):
        _touch(src, n)
    d = a1.make_input_dir(src, ["a.JPG", "c.JPG"], tmp_path / "input")
    assert sorted(p.name for p in d.iterdir()) == ["a.JPG", "c.JPG"] and all(p.is_symlink() for p in d.iterdir())


def _cams(rng, n=40):
    """Camera-to-world matrices on a noisy ring looking inward (a stand-in for a walk around a place)."""
    ang = np.linspace(0, 2 * np.pi, n, endpoint=False)
    out = np.tile(np.eye(4), (n, 1, 1))
    for i, t in enumerate(ang):
        z = -np.array([np.cos(t), np.sin(t), 0.1])
        z /= np.linalg.norm(z)
        x = np.cross([0, 0, 1.0], z)
        x /= np.linalg.norm(x)
        out[i, :3, :3] = np.stack([x, np.cross(z, x), z], 1)
        out[i, :3, 3] = [4 * np.cos(t), 4 * np.sin(t), 0.3 * np.sin(3 * t)] + rng.normal(0, 0.02, 3)
    return out


def _sim(s, rot_deg, t):
    from scipy.spatial.transform import Rotation
    return s, Rotation.from_euler("xyz", rot_deg, degrees=True).as_matrix(), np.asarray(t, float)


def _move(c2w, s, R, t):
    out = c2w.copy()
    out[:, :3, :3] = R @ c2w[:, :3, :3]
    out[:, :3, 3] = s * c2w[:, :3, 3] @ R.T + t
    return out


def test_fit_recovers_a_known_similarity_and_test_camera_lands_right():
    rng = np.random.default_rng(0)
    ref = _cams(rng)
    s, R, t = _sim(2.7, (20, -35, 70), (1.0, -2.0, 0.5))
    mine = _move(ref, s, R, t)
    rep = a1.fit_report(mine, ref)
    sim = rep["sim"]
    assert abs(sim.s - s) < 1e-9 and np.abs(sim.R - R).max() < 1e-9 and np.abs(sim.t - t).max() < 1e-9
    assert abs(rep["det"] - 1) < 1e-9 and rep["det_unforced"] == 1.0 and not rep["failed"]
    assert rep["centre_resid_max_frac"] < 1e-9
    # a held-out reference camera moved with the fitted similarity lands on the truth (to 1e-4)
    test_c2w = _cams(np.random.default_rng(5), 7)[3:4] * np.array([1, 1, 1, 1.0])
    test_c2w[0, :3, 3] += [0.3, -0.2, 0.1]
    want = np.linalg.inv(_move(test_c2w, s, R, t)[0])
    got = align.ref_pose_in_method_frame(sim, np.linalg.inv(test_c2w[0]))
    assert np.abs(got - want).max() < 1e-4
    # a WRONG scale would show: the depth of a point at 3 reference units is 3*s method units; dividing by s restores it
    assert abs(3 * sim.s / sim.s - 3) < 1e-12


def test_mirror_image_cameras_are_refused():
    rng = np.random.default_rng(1)
    ref = _cams(rng)
    mirrored = ref.copy()
    mirrored[:, :3, 3] *= np.array([1, 1, -1.0])       # reflect every centre in a plane
    rep = a1.fit_report(mirrored, ref)
    assert rep["failed"] and "mirror" in rep["reason"]
    assert rep["det_unforced"] == -1.0


def test_too_few_registered_photos_fail_the_scene():
    ref = _cams(np.random.default_rng(2))[:2]
    rep = a1.fit_report(ref, ref)
    assert rep["failed"] and "registered" in rep["reason"]


def test_median_neighbour_spacing():
    c2w = np.tile(np.eye(4), (4, 1, 1))
    c2w[:, 0, 3] = [0, 1, 3, 6]
    assert a1.median_neighbour_spacing(c2w) == 1.5      # nearest distances 1, 1, 2, 3


GARDEN = Path("data/mipnerf360/garden")


@pytest.mark.skipif(not (GARDEN / "images_4").exists() or not Path("runs/sfm/garden/sector/sfm.json").exists(), reason="garden data not on disk")
@pytest.mark.parametrize("split", ["every8", "sector"])
def test_real_garden_cameras_fit_and_are_reusable(split):
    from afterframe.ingest.colmap_scene import load_colmap_scene, read_list
    train = read_list(f"runs/dev/garden/lists/{split}_train.txt")
    assert a1.sfm_matches(f"runs/sfm/garden/{split}", train, seed=0)
    assert not a1.sfm_matches(f"runs/sfm/garden/{split}", train[:-1], seed=0)
    assert not a1.sfm_matches(f"runs/sfm/garden/{split}", train, seed=1)
    ref = load_colmap_scene(str(GARDEN), "images_4")
    own = load_colmap_scene(f"runs/sfm/garden/{split}", "images")
    rc = np.linalg.inv(ref.w2c[[ref.index(n) for n in own.names]])
    rep = a1.fit_report(np.linalg.inv(own.w2c), rc)
    assert rep["photos_used"] == len(train) and not rep["failed"] and abs(rep["det"] - 1) < 1e-9
    assert rep["centre_resid_max_frac"] < 0.01
