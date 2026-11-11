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
    check("non-bool mask / wrong-size mask raises", raises(lambda: M.masked_psnr(img, img, full[:-1])))
    check("out-of-range float image raises", raises(lambda: M.check_image(img * 2, "x")))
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
    # LPIPS has a receptive field: edits outside the mask DO leak into masked LPIPS. Measured, with
    # a stated ceiling per kind of edit (ceilings are measured values rounded up, not targets).
    l1, _ = M.masked_lpips(pred, img, m)
    LAST["lpips_inside_base"] = l1
    edits = {
        "outside := ground truth (benign)": (torch.where(m[..., None], pred, img), 0.01),
        "outside := train-mean fill (refusal)": (M.apply_refusal(pred, ~m, img.mean((0, 1))), 0.15),
        "outside := uniform noise (adversarial)": (torch.where(m[..., None], pred, noise), 0.30),
    }
    for k, (edited, ceil) in edits.items():
        leak = abs(M.masked_lpips(edited, img, m)[0] - l1)
        LAST[k] = leak
        check(f"masked LPIPS leak, {k}, < {ceil}", leak < ceil,
              f"leak={leak:.4f} abs = {100*leak/l1:.1f}% of inside value {l1:.4f}")

    # refusal
    r = torch.zeros_like(full)
    r[:50] = True
    ref = M.apply_refusal(img, r, (0.3, 0.4, 0.5))
    check("refusal fills with train mean colour",
          torch.allclose(ref[:50], torch.tensor([0.3, 0.4, 0.5]).expand(50, 192, 3)) and torch.equal(ref[50:], img[50:]))

    # bands
    cases = {0: 0, 4.999: 0, 5: 1, 14.9: 1, 15: 2, 30: 3, 59.9: 3, 60: 4, 179: 4}
    check("band_of edges", all(M.band_of(k) == v for k, v in cases.items()))

    return out


def main():
    out = run()
    bad = 0
    for name, ok, detail in out:
        print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""))
        bad += not ok
    print(f"{len(out) - bad}/{len(out)} passed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
