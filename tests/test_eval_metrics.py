from pathlib import Path

import cv2
import numpy as np
import pytest
import torch

from afterframe.eval import calibrate as C
from afterframe.eval import metrics as M


def test_calibration_all_pass():
    out = C.run()
    bad = [(n, d) for n, ok, d in out if not ok]
    assert not bad, bad
    assert len(out) >= 23


def test_calibration_passes_without_the_dataset(monkeypatch):
    """A clean checkout has no data/: the checks then run on a synthetic picture and must still pass."""
    monkeypatch.setattr(C, "ROOT", Path("/nonexistent"))
    C.NOTES.clear()
    out = C.run()
    assert not [(n, d) for n, ok, d in out if not ok]
    assert len(C.NOTES) == 2  # the two leak measurements are printed, not judged


def test_known_answer_psnr():
    a = torch.zeros(4, 4, 3)
    b = torch.full((4, 4, 3), 0.1)
    v, n = M.masked_psnr(a, b, torch.ones(4, 4, dtype=torch.bool))
    assert n == 16 and abs(v - 20.0) < 1e-4  # mse 0.01 -> 20 dB


def test_masked_psnr_ignores_outside_and_empty_is_nan():
    a = torch.zeros(4, 4, 3)
    b = torch.zeros(4, 4, 3)
    b[2:] = 0.5
    m = torch.zeros(4, 4, dtype=torch.bool)
    m[:2] = True
    assert M.masked_psnr(a, b, m)[0] == float("inf")
    v, n = M.masked_psnr(a, b, torch.zeros(4, 4, dtype=torch.bool))
    assert n == 0 and np.isnan(v)


def test_ssim_identical_is_one_and_empty_nan():
    img = C.test_image(64, 64)
    m = torch.ones(64, 64, dtype=torch.bool)
    assert abs(M.masked_ssim(img, img, m)[0] - 1.0) < 1e-4
    v, n = M.masked_ssim(img, img, ~m)
    assert n == 0 and np.isnan(v)


def test_nan_or_inf_pixels_raise():
    img = C.test_image(32, 32)
    m = torch.ones(32, 32, dtype=torch.bool)
    for hole in (float("nan"), float("inf")):
        bad = img.clone()
        bad[3, 4, 1] = hole
        with pytest.raises(ValueError):
            M.check_image(bad, "x")
        for fn in (M.masked_psnr, M.masked_ssim, M.masked_lpips):
            with pytest.raises(ValueError):
                fn(bad, img, m)
            with pytest.raises(ValueError):
                fn(img, bad, m)


def test_cap_psnr():
    assert M.PSNR_CAP_DB == 60.0
    assert M.cap_psnr(float("inf")) == 60.0 and M.cap_psnr(61.0) == 60.0
    assert M.cap_psnr(60.0) == 60.0 and M.cap_psnr(20.0) == 20.0
    with pytest.raises(ValueError):
        M.cap_psnr(float("nan"))
    img = C.test_image(32, 32)
    full = torch.ones(32, 32, dtype=torch.bool)
    assert M.cap_psnr(M.masked_psnr(img, img, full)[0]) == 60.0  # a duplicated frame cannot blow up a mean


def test_masked_psnr_is_float64_exact_on_a_big_image():
    a = torch.zeros(2000, 2000, 3)
    b = torch.full((2000, 2000, 3), 0.1)
    v, n = M.masked_psnr(a, b, torch.ones(2000, 2000, dtype=torch.bool))
    assert n == 4_000_000 and abs(v - 20.0) < 1e-5


def test_lpips_empty_mask_nan():
    img = C.test_image(64, 64)
    v, n = M.masked_lpips(img, img, torch.zeros(64, 64, dtype=torch.bool))
    assert n == 0 and np.isnan(v)


def test_refuse_ambiguity(tmp_path):
    rgba = np.full((8, 8, 4), 128, np.uint8)
    cv2.imwrite(str(tmp_path / "a.png"), rgba)
    with pytest.raises(ValueError):
        M.load_image(tmp_path / "a.png")
    x = M.load_image(tmp_path / "a.png", (1, 1, 1))
    assert x.shape == (8, 8, 3) and x.dtype == torch.float32
    with pytest.raises(ValueError):
        M.check_image(torch.rand(4, 4, 3).double() * 3, "x")
    with pytest.raises(ValueError):
        M.check_same_size(torch.rand(4, 4, 3), torch.rand(4, 5, 3))


def test_apply_refusal_cannot_gain():
    gt = torch.rand(16, 16, 3)
    mean = gt.mean((0, 1))
    r = torch.zeros(16, 16, dtype=torch.bool)
    r[:8] = True
    out = M.apply_refusal(gt, r, mean)  # a perfect render, refused on half
    full = torch.ones(16, 16, dtype=torch.bool)
    assert M.masked_psnr(out, gt, full)[0] < M.masked_psnr(gt, gt, full)[0]


@pytest.mark.parametrize("deg,band", [(0, 0), (4.99, 0), (5, 1), (14.99, 1), (15, 2), (29.9, 2), (30, 3), (60, 4), (120, 4)])
def test_band_of(deg, band):
    assert M.band_of(deg) == band


def test_refused_pixel_scores_exactly_the_floor():
    """PREREG section 4: a refused pixel scores what the mean-colour floor scores — no more, no less."""
    gt = C.test_image(64, 64)
    mean = gt.mean((0, 1))
    full = torch.ones(64, 64, dtype=torch.bool)
    floor = M.masked_psnr(mean.expand_as(gt).contiguous(), gt, full)[0]
    for render in (gt, 1.0 - gt, torch.rand(64, 64, 3, generator=torch.Generator().manual_seed(0))):
        assert M.masked_psnr(M.apply_refusal(render, full, mean), gt, full)[0] == floor
    # so a render WORSE than the floor does gain by refusing, but only up to the floor
    assert M.masked_psnr(1.0 - gt, gt, full)[0] < floor


def test_band_index_matches_band_of():
    deg = [0, 4.99, 5, 14.99, 15, 29.9, 30, 59.9, 60, 120]
    x = torch.tensor(deg + [float("nan")], dtype=torch.float32)
    got = M.band_index(x)
    assert got.tolist() == [M.band_of(d) for d in deg] + [-1]
    assert got.dtype == torch.int64
    grid = torch.tensor([[0.0, 5.0, float("nan")], [15.0, 30.0, 60.0]])
    assert M.band_index(grid).tolist() == [[0, 1, -1], [2, 3, 4]]
    assert M.band_index(grid.double()).tolist() == [[0, 1, -1], [2, 3, 4]]
    for bad in (torch.tensor([-0.1, 3.0]), torch.tensor([float("inf")]), torch.tensor([1, 2])):
        with pytest.raises(ValueError):
            M.band_index(bad)


def test_band_of_rejects_bad():
    for bad in (-1, float("nan")):
        with pytest.raises(ValueError):
            M.band_of(bad)


def test_image_counts_in_band():
    m = torch.zeros(100, 100, dtype=torch.bool)
    m.view(-1)[:199] = True  # 1.99%
    assert not M.image_counts_in_band(m)
    m.view(-1)[:200] = True  # exactly 2%
    assert M.image_counts_in_band(m)
