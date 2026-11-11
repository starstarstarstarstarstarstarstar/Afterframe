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
    assert len(out) >= 19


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
    assert M.masked_ssim(img, img, ~m)[1] == 0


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
