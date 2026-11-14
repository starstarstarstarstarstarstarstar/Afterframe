"""Per-Gaussian EVIDENCE from the training cameras (added 2026-11-13; beside support.bin, which is unchanged).

Why: support.bin counts a camera for a Gaussian when its CENTRE passes a depth test. On the owner's four-clip room that called a
solid second layer of the floor "seen by 0 cameras" (the viewer's fade removed 26 to 55 % of the floor), and on real held-out
photos the fade built on it removed good and bad pixels alike (catch - damage = +0.00 to +0.08). Scored the same way, ratings
built on how much the cameras really DREW a Gaussian did better (runs/make/owner_tools/rating_eval.py).

looks_sr[i] = sum over the training cameras c of W_ic / f_c^2
              W_ic = the Gaussian's summed blending weight in camera c's picture, in pixels (alpha x transmittance, read off
              exactly as d(picture)/d(colour_i)); f_c = that camera's focal length in pixels. Dividing by f^2 turns pixels into
              steradians, so the number does not depend on the picture size or the lens. 0 = no training camera drew it.
misfit[i]   = sum_c sum_p w_ic(p) e_c(p) / sum_c W_ic, e_c(p) = mean absolute error (0..255) of the model against the real
              photo at pixel p: how badly the training photos are matched where this Gaussian is drawn.

fan_deg[i]  = how wide a fan of directions the cameras that drew it cover, weighted by how much each drew it: the angle of the
              evenly filled fan whose mean direction vector is as long as the weighted mean of the unit vectors camera -> Gaussian
              (R = |sum w d| / sum w = sin(a/2) / (a/2)); 0 for one direction, capped at 180. mean_dir[i] = that mean direction.
              Unlike support.bin's range (2 x the LARGEST angle to the mean among cameras passing a centre test) one stray camera
              cannot stretch it. Scored on held-out photos the direction rule on this fan beat the one on the old range.

A viewer compares looks_sr with the footprint the Gaussian asks for NOW (footprint_sr, same unit): looks = looks_sr / footprint
is "how many pictures' worth of this showing did the cameras film". Few looks = this view leans on something barely filmed.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch

LOOKS_MIN_SR = 1e-9          # code 1; code = round(CODES_PER_OCTAVE * log2(looks_sr / LOOKS_MIN_SR)) + 1, clipped to 1..255
CODES_PER_OCTAVE = 6         # 254 codes cover 42 octaves (1e-9 .. 5e3 sr) in steps of 12 %
ALPHA_MIN = 1.0 / 255.0      # the rasteriser skips a sample whose alpha is under this
_FAN_T = np.linspace(1e-6, 2 * np.pi, 4000)
_FAN_R = np.sin(_FAN_T / 2) / (_FAN_T / 2)


def fan_angle_deg(resultant):
    """Angle (degrees, at most 180) of the evenly filled fan of unit vectors whose mean has this length (1 -> 0 deg)."""
    return np.minimum(np.degrees(np.interp(np.clip(np.asarray(resultant, np.float64), 0, 1), _FAN_R[::-1], _FAN_T[::-1])), 180.0)


def footprint_sr(means, quats, scales, opacities, eye):
    """Unoccluded summed blending weight of each Gaussian seen from `eye`, in steradians (pixels / f^2 of a pinhole looking
    straight at it): 2 pi (o - 1/255)+ s1 s2 s3 sqrt(sum_k (r_k / s_k)^2) / d^2, r = unit ray eye -> centre in the Gaussian's own
    axes, d = distance. The 0.3 px^2 a rasteriser adds to every footprint is NOT included (it depends on the picture size).
    quats are w x y z; scales are the three sigmas (not logs). Torch tensors in, tensor out."""
    q = quats / quats.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    w, x, y, z = q.unbind(-1)
    R = torch.stack([1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y),
                     2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x),
                     2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)], -1).reshape(-1, 3, 3)
    v = means - eye
    d = v.norm(dim=-1).clamp(min=1e-9)
    r = torch.einsum("nji,nj->ni", R, v / d[:, None])                    # ray in the Gaussian's own axes
    s = scales.clamp(min=1e-12)
    return 2 * np.pi * (opacities - ALPHA_MIN).clamp(min=0) * s.prod(-1) * ((r / s) ** 2).sum(-1).sqrt() / d ** 2


def compute_evidence(means, quats, scales, opacities, w2c, K, width, height, sh=None, photo_fn=None, device="cuda", rasterize_mode="classic"):
    """means [N,3], quats [N,4] (wxyz), scales [N,3] (sigmas), opacities [N] (0..1); w2c [C,4,4], K [C,3,3].
    photo_fn(c) -> uint8 [H,W,3] real picture of camera c (needs sh [N,S,3], degree from S); None = no misfit.
    Returns (looks_sr float32 [N], misfit float32 [N] or None, cameras_drawn int32 [N]: cameras giving it any weight at all,
    fan_deg float32 [N], mean_dir float32 [N,3] (zero where never drawn))."""
    from gsplat import rasterization
    T = lambda a: torch.as_tensor(np.asarray(a) if not torch.is_tensor(a) else a, dtype=torch.float32, device=device)
    means, quats, scales, opacities = T(means), T(quats), T(scales), T(opacities).reshape(-1)
    w2c, K = T(w2c), T(K)
    N = len(means)
    looks = torch.zeros(N, dtype=torch.float64, device=device)
    wsum = torch.zeros(N, dtype=torch.float64, device=device)
    esum = torch.zeros(N, dtype=torch.float64, device=device)
    drawn = torch.zeros(N, dtype=torch.int32, device=device)
    dsum = torch.zeros((N, 3), dtype=torch.float64, device=device)
    deg = None
    if photo_fn is not None:
        sh = T(sh)
        deg = int(round(sh.shape[1] ** 0.5)) - 1
    kw = dict(means=means, quats=quats, scales=scales, opacities=opacities, width=width, height=height, packed=False, near_plane=0.01, far_plane=1e10,
              rasterize_mode=rasterize_mode)   # as the run was trained (scene.json "raster")
    for c in range(len(w2c)):
        err = None
        if photo_fn is not None:
            with torch.no_grad():
                img, _, _ = rasterization(colors=sh, viewmats=w2c[c][None], Ks=K[c][None], sh_degree=deg, **kw)
            gt = torch.as_tensor(np.asarray(photo_fn(c)), device=device).float()
            err = (img[0].clamp(0, 1) * 255 - gt).abs().mean(-1)
        ones = torch.ones((N, 2), device=device, requires_grad=True)
        img, _, _ = rasterization(colors=ones, viewmats=w2c[c][None], Ks=K[c][None], **kw)
        loss = img[0, ..., 0].sum() + ((img[0, ..., 1] * err).sum() if err is not None else 0.0)
        (g,) = torch.autograd.grad(loss, ones)
        w = g[:, 0].detach().double()
        f2 = float(K[c, 0, 0] * K[c, 1, 1])
        looks += w / f2
        d = means - (-(w2c[c, :3, :3].T @ w2c[c, :3, 3]))
        dsum += (w / f2)[:, None] * (d / d.norm(dim=1, keepdim=True).clamp(min=1e-12)).double()
        wsum += w
        esum += g[:, 1].detach().double()
        drawn += (w > 0).int()
    misfit = (esum / wsum.clamp(min=1e-12)).float().cpu().numpy() if photo_fn is not None else None
    dn = dsum.norm(dim=1)
    fan = fan_angle_deg((dn / looks.clamp(min=1e-300)).cpu().numpy()) * (looks > 0).cpu().numpy()
    mdir = torch.where(dn[:, None] > 0, dsum / dn[:, None].clamp(min=1e-300), torch.zeros_like(dsum)).float().cpu().numpy()
    return looks.float().cpu().numpy(), misfit, drawn.cpu().numpy(), fan.astype(np.float32), mdir


def pack_evidence(looks_sr, misfit=None, fan_deg=None, mean_dir=None) -> bytes:
    """evidence.bin: uint8 looks code [N] (0 = never drawn, else 1 + round(6 log2(looks_sr / 1e-9)) clipped to 1..255), then
    uint8 misfit [N] (0..255, 0 when not measured); with fan_deg and mean_dir also uint8 fan degrees [N] (0..180) and 3 bytes per
    Gaussian of the mean direction (round(127 v) + 128, as support_dir.bin): 6 bytes per Gaussian in all. Same order as scene.ply."""
    looks = np.asarray(looks_sr, np.float64)
    code = np.where(looks > 0, np.clip(np.rint(CODES_PER_OCTAVE * np.log2(np.maximum(looks, 1e-300) / LOOKS_MIN_SR)) + 1, 1, 255), 0).astype(np.uint8)
    mis = np.zeros(len(looks), np.uint8) if misfit is None else np.rint(np.clip(np.asarray(misfit, np.float64), 0, 255)).astype(np.uint8)
    if fan_deg is None:
        return code.tobytes() + mis.tobytes()
    fan = np.rint(np.clip(np.asarray(fan_deg, np.float64), 0, 180)).astype(np.uint8)
    dirs = (np.rint(127.0 * np.clip(np.asarray(mean_dir, np.float32), -1, 1)) + 128).astype(np.uint8)
    return code.tobytes() + mis.tobytes() + fan.tobytes() + dirs.tobytes()


def unpack_fan(blob: bytes, n: int):
    """-> (fan_deg float32 [N], mean_dir float32 [N,3]) of a 6-bytes-per-Gaussian evidence.bin, or None for the 2-byte form."""
    if len(blob) != 6 * n:
        return None
    a = np.frombuffer(blob, np.uint8)
    return a[2 * n:3 * n].astype(np.float32), (a[3 * n:].reshape(n, 3).astype(np.float32) - 128.0) / 127.0


def unpack_evidence(blob: bytes, n_gaussians: int = 0):
    """-> (looks_sr float64 [N] (0 where never drawn), misfit uint8 [N]); for N Gaussians (the file holds 2 or 6 bytes each)"""
    n = len(blob) // (6 if n_gaussians and len(blob) == 6 * n_gaussians else 2)
    a = np.frombuffer(blob, np.uint8)
    code = a[:n].astype(np.float64)
    return np.where(code > 0, LOOKS_MIN_SR * 2.0 ** ((code - 1) / CODES_PER_OCTAVE), 0.0), a[n:2 * n]


def add_to_bundle(bundle: Path, images: Path | None, device="cuda") -> dict:
    """Compute the evidence of a bundle's own Gaussians from the bundle's own cameras and write evidence.bin + scene.json
    `evidence`. `images`: folder with the training pictures under the cameras' names, at scene.json's picture size (None = no misfit)."""
    from PIL import Image
    from afterframe.export.ply import read_gs_ply
    bundle = Path(bundle)
    sj = json.loads((bundle / "scene.json").read_text())
    g = read_gs_ply(bundle / "scene.ply")
    cams = sj["cameras"]
    W, H = sj["image"]["width"], sj["image"]["height"]
    w2c = np.stack([np.linalg.inv(np.array(c["c2w"], float)) for c in cams])
    K = np.stack([np.array(c["K"], float) for c in cams])

    def photo(c):
        with Image.open(Path(images) / cams[c]["name"]) as im:
            im = im.convert("RGB")
            return np.asarray(im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)).copy()

    sh = np.concatenate([g["sh0"], g["shN"]], 1)
    looks, misfit, drawn, fan, mdir = compute_evidence(g["means"], g["quats"], np.exp(g["scales_log"]), 1 / (1 + np.exp(-g["opacity_logit"].reshape(-1))),
                                            w2c, K, W, H, sh=sh, photo_fn=photo if images else None, device=device,
                                            rasterize_mode="antialiased" if sj.get("raster") == "antialiased" else "classic")
    (bundle / "evidence.bin").write_bytes(pack_evidence(looks, misfit, fan, mdir))
    pos = looks[looks > 0]
    rec = {"file": "evidence.bin", "layout": "uint8 looks code[N], uint8 misfit[N], uint8 fan degrees[N], uint8 mean direction[N,3] (127 v + 128); same order as scene.ply",
           "fan_deg_median": float(np.median(fan[looks > 0])) if len(pos) else 0.0,
           "looks": "looks_sr = 1e-9 * 2^((code - 1) / 6) steradians; code 0 = no training camera drew it",
           "looks_min_sr": LOOKS_MIN_SR, "codes_per_octave": CODES_PER_OCTAVE, "cameras": len(cams), "misfit": bool(images),
           "never_drawn": float((looks <= 0).mean()), "looks_sr_median": float(np.median(pos)) if len(pos) else 0.0,
           "misfit_median": float(np.median(misfit)) if misfit is not None else None, "bytes": 6 * len(looks)}
    sj["evidence"] = rec
    (bundle / "scene.json").write_text(json.dumps(sj))
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser(description="write evidence.bin into a bundle (afterframe/export/evidence.py)")
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--images", default=None, help="folder of the training pictures (cameras' names); omit for looks only")
    a = ap.parse_args(argv)
    print(json.dumps(add_to_bundle(Path(a.bundle), Path(a.images) if a.images else None), indent=1))


if __name__ == "__main__":
    main()
