"""Known-answer calibration of the metric instrument.

`python -m afterframe.eval.calibrate` prints one PASS/FAIL line per check; exit 1 on any FAIL.
Uses a real photo (a crop of Mip-NeRF 360 garden images_8) when present, else a synthetic texture.
"""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
import torch

from . import metrics as M

ROOT = Path(__file__).resolve().parents[2]
LAST = {}        # numbers measured by the checks, for reporting/tests
NOTES = []       # (name, detail) lines that are measured and printed but are not pass/fail checks


def test_image(h=192, w=192) -> torch.Tensor:
    p = ROOT / "data/mipnerf360/garden/images_8"
    files = sorted(p.glob("*.JPG")) + sorted(p.glob("*.jpg")) if p.exists() else []
    if files:
        im = M.load_image(files[len(files) // 2])
        H, W, _ = im.shape
        return im[H // 2 - h // 2:H // 2 + h // 2, W // 2 - w // 2:W // 2 + w // 2].contiguous()
    g = torch.Generator().manual_seed(0)
    x = torch.rand(h // 8, w // 8, 3, generator=g)
    x = torch.nn.functional.interpolate(x.permute(2, 0, 1)[None], size=(h, w), mode="bicubic")[0].permute(1, 2, 0)
    return x.clamp(0, 1)


def blur(img, sigma):
    a = cv2.GaussianBlur(img.numpy(), (0, 0), sigma)
    return torch.from_numpy(a).float().clamp(0, 1)


def np_psnr(a, b):
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    return float("inf") if mse == 0 else 10 * np.log10(1.0 / mse)


def raises(fn):
    try:
        fn()
    except (ValueError, RuntimeError):
        return True
    return False


def run():
    img = test_image()
    full = torch.ones(img.shape[:2], dtype=torch.bool)
    out = []

    def check(name, ok, detail=""):
        out.append((name, bool(ok), detail))

    # identical
    p, _ = M.masked_psnr(img, img, full)
    l, _ = M.masked_lpips(img, img, full)
    check("identical image: PSNR infinite, LPIPS 0", p == float("inf") and abs(l) < 1e-6, f"psnr={p} lpips={l:.2e}")

    # 1-pixel shift vs independent numpy
    a, b = img[:, 1:].contiguous(), img[:, :-1].contiguous()
    pm, _ = M.masked_psnr(a, b, torch.ones(a.shape[:2], dtype=torch.bool))
    pn = np_psnr(a.numpy(), b.numpy())
    check("1-px shift PSNR == plain numpy formula (1e-4)", abs(pm - pn) < 1e-4, f"torchmetrics={pm:.5f} numpy={pn:.5f}")

    # blur monotone
    sig = [0.5, 1, 2, 4, 8]
    ps = [M.masked_psnr(blur(img, s), img, full)[0] for s in sig]
    ls = [M.masked_lpips(blur(img, s), img, full)[0] for s in sig]
    check("blur: PSNR falls monotonically", all(x > y for x, y in zip(ps, ps[1:])), " ".join(f"{x:.2f}" for x in ps))
    check("blur: LPIPS rises monotonically", all(x < y for x, y in zip(ls, ls[1:])), " ".join(f"{x:.3f}" for x in ls))

    # gamma trap
    g = img.clamp(1e-6, 1) ** 2.2
    pg, _ = M.masked_psnr(g, img, full)
    p_ref, _ = M.masked_psnr(blur(img, 1.0), img, full)
    check("gamma mistake (x**2.2) is a large PSNR drop", pg < p_ref - 5, f"gamma={pg:.2f} dB vs 1px-blur={p_ref:.2f} dB")

    # size / crop mismatch
    check("size mismatch raises", raises(lambda: M.masked_psnr(img[:-1], img, full)))
    crop = img[8:-8, 8:-8]
    check("crop mismatch raises", raises(lambda: M.check_same_size(crop, img)))
    check("wrong-size mask raises", raises(lambda: M.masked_psnr(img, img, full[:-1])))
    check("non-bool (uint8) mask raises", raises(lambda: M.masked_psnr(img, img, full.to(torch.uint8))))
    check("out-of-range float image raises", raises(lambda: M.check_image(img * 2, "x")))
    bad = img.clone()
    bad[0, 0, 0] = float("nan")
    check("image with a NaN raises", raises(lambda: M.masked_psnr(bad, img, full)))
    check("uint8 image raises", raises(lambda: M.check_image((img * 255).byte(), "x")))

    # RGBA
    with tempfile.TemporaryDirectory() as d:
        rgba = np.zeros((32, 32, 4), np.uint8)
        rgba[..., :3] = 200
        rgba[:, :16, 3] = 255
        fp = Path(d) / "a.png"
        cv2.imwrite(str(fp), rgba)
        check("RGBA without background raises", raises(lambda: M.load_image(fp)))
        w = M.load_image(fp, (1, 1, 1))
        k = M.load_image(fp, (0, 0, 0))
        fm = torch.ones(32, 32, dtype=torch.bool)
        sw, _ = M.masked_psnr(w, img[:32, :32], fm)
        sk, _ = M.masked_psnr(k, img[:32, :32], fm)
        check("white vs black background give different scores", abs(sw - sk) > 0.5 and not torch.equal(w, k),
              f"white={sw:.2f} black={sk:.2f}")

    # mask == crop
    m = torch.zeros_like(full)
    m[40:120, 30:150] = True
    pred = blur(img, 2.0)
    pm, n = M.masked_psnr(pred, img, m)
    pc, _ = M.masked_psnr(pred[40:120, 30:150].contiguous(), img[40:120, 30:150].contiguous(),
                          torch.ones(80, 120, dtype=torch.bool))
    check("masked PSNR == unmasked PSNR on cropped region", abs(pm - pc) < 1e-4 and n == 80 * 120, f"{pm:.5f} vs {pc:.5f}")

    # outside-mask edits
    noise = torch.rand(pred.shape, generator=torch.Generator().manual_seed(1))
    pred2 = torch.where(m[..., None], pred, noise)
    a1, _ = M.masked_psnr(pred, img, m)
    a2, _ = M.masked_psnr(pred2, img, m)
    check("outside-mask edits: masked PSNR unchanged (exact)", a1 == a2, f"{a1:.6f} vs {a2:.6f}")
    # LPIPS has a receptive field: edits outside the mask DO leak into masked LPIPS. The composite
    # (real photo outside the mask) is the only fill the project uses, so it is the only CHECK. The
    # other two fills are measured and printed as INFO: their size depends on the test picture, so a
    # ceiling on them was a statement about one photo, not about the instrument.
    l1, _ = M.masked_lpips(pred, img, m)
    LAST["lpips_inside_base"] = l1
    edits = {
        "outside := ground truth (benign)": (torch.where(m[..., None], pred, img), 0.01),
        "outside := train-mean fill (refusal)": (M.apply_refusal(pred, ~m, img.mean((0, 1))), None),
        "outside := uniform noise (adversarial)": (torch.where(m[..., None], pred, noise), None),
    }
    for k, (edited, ceil) in edits.items():
        leak = abs(M.masked_lpips(edited, img, m)[0] - l1)
        LAST[k] = leak
        detail = f"leak={leak:.4f} abs = {100*leak/l1:.1f}% of inside value {l1:.4f}"
        if ceil is None:
            NOTES.append((f"masked LPIPS leak, {k} (never used for scoring)", detail))
        else:
            check(f"masked LPIPS leak, {k}, < {ceil}", leak < ceil, detail)

    # SSIM: the masked average over an all-true mask is the library's own whole-image number
    from torchmetrics.functional.image import structural_similarity_index_measure as tm_ssim

    s_lib = float(tm_ssim(pred.permute(2, 0, 1)[None], img.permute(2, 0, 1)[None], data_range=1.0))
    s_all, _ = M.masked_ssim(pred, img, full)
    check("masked SSIM, all-true mask == torchmetrics scalar (1e-5)", abs(s_lib - s_all) < 1e-5,
          f"torchmetrics={s_lib:.6f} masked={s_all:.6f}")

    # refusal
    r = torch.zeros_like(full)
    r[:50] = True
    ref = M.apply_refusal(img, r, (0.3, 0.4, 0.5))
    check("refusal fills with train mean colour",
          torch.allclose(ref[:50], torch.tensor([0.3, 0.4, 0.5]).expand(50, 192, 3)) and torch.equal(ref[50:], img[50:]))
    mean_rgb = img.mean((0, 1))
    floor = mean_rgb.expand_as(img).contiguous()
    refuse_all = M.apply_refusal(pred, full, mean_rgb)
    check("refusing every pixel scores exactly the mean-colour floor",
          M.masked_psnr(refuse_all, img, full)[0] == M.masked_psnr(floor, img, full)[0])

    # bands
    cases = {0: 0, 4.999: 0, 5: 1, 14.9: 1, 15: 2, 30: 3, 59.9: 3, 60: 4, 179: 4}
    check("band_of edges", all(M.band_of(k) == v for k, v in cases.items()))
    grid = torch.cat([torch.linspace(0, 179, 3581), torch.tensor(list(cases), dtype=torch.float32)])
    vec = M.band_index(torch.cat([grid, torch.tensor([float("nan")])]))
    check("band_index (per-pixel map) == band_of on 3590 angles, NaN -> -1",
          vec[:-1].tolist() == [M.band_of(float(a)) for a in grid] and int(vec[-1]) == -1)

    # PSNR cap
    check("PSNR cap: identical image -> 60 dB, 20 dB stays 20 dB, NaN raises",
          M.cap_psnr(p) == M.PSNR_CAP_DB == 60.0 and M.cap_psnr(20.0) == 20.0
          and raises(lambda: M.cap_psnr(float("nan"))))

    return out


def main():
    NOTES.clear()
    out = run()
    bad = 0
    for name, ok, detail in out:
        print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
        bad += not ok
    for name, detail in NOTES:
        print("INFO " + name + f"  [{detail}]")
    print(f"{len(out) - bad}/{len(out)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
