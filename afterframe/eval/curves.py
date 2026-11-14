"""Per-mask scores, band curves, unobserved-pixel numbers, explorable range (docs/PREREG.md sections 3, 4, 5, 12).

`masked_scores` is the ONLY public way to get a per-mask score. PSNR is computed on the mask directly; SSIM and
LPIPS on a COMPOSITE (the method's pixels inside the mask, the real photo outside), because a perceptual score
computed on a fill leaks from outside the mask (measured 30-58%). Where a method does not claim an observed pixel
inside the mask that pixel is scored as the training images' mean colour (a refused pixel scores what the floor
scores there; refusing can never help).

Masks come from one place: `image_masks(observed, novelty_deg, unknown)`. Band edges, the 2% rule and the PSNR cap
come from afterframe.eval.metrics; nothing here re-types them.
"""
from __future__ import annotations

import math

import numpy as np
import torch

from afterframe.eval import metrics as M

PRIMARY = "primary"      # observed and novelty >= 15 deg (bands 15-30, 30-60, 60+)
BAND_KEYS = tuple(f"band{k}" for k in range(len(M.BAND_NAMES)))
MASK_ORDER = BAND_KEYS + (PRIMARY,)
LABEL = {**{f"band{k}": n for k, n in enumerate(M.BAND_NAMES)}, PRIMARY: ">=15"}
FIRST_PRIMARY_BAND = 2   # index of the 15-30 band in BAND_NAMES (edges are in metrics.BAND_EDGES)
assert M.BAND_EDGES[FIRST_PRIMARY_BAND] == 15.0


# ------------------------------------------------------------------ masks
def image_masks(observed, novelty_deg, unknown) -> dict:
    """-> {band0..band4, primary: bool (H,W); 'unobserved', 'unknown', 'observed'}.

    observed / unknown: bool (H,W); novelty_deg float (H,W), NaN where unobserved. Every pixel is in exactly one of
    observed / unobserved / unknown (asserted); band masks partition `observed`."""
    obs = torch.as_tensor(observed).bool()
    unk = torch.as_tensor(unknown).bool()
    nov = torch.as_tensor(novelty_deg).float()
    if bool((obs & unk).any()):
        raise ValueError("a pixel is both observed and unknown")
    band = M.band_index(nov)
    if bool(((band >= 0) != obs).any()):
        raise ValueError("novelty map is not NaN exactly where the pixel is unobserved")
    out = {f"band{k}": band == k for k in range(len(M.BAND_NAMES))}
    out[PRIMARY] = band >= FIRST_PRIMARY_BAND
    out["observed"] = obs
    out["unknown"] = unk
    out["unobserved"] = ~obs & ~unk
    tot = sum(int(out[k].sum()) for k in BAND_KEYS) + int(out["unobserved"].sum()) + int(unk.sum())
    assert tot == obs.numel(), "band bookkeeping: pixels in bands + unobserved + unknown != all pixels"
    return out


def counting_masks(masks: dict) -> list[str]:
    """Names (of MASK_ORDER) this image counts for: >= 2% of ALL its pixels (metrics.image_counts_in_band)."""
    return [k for k in MASK_ORDER if M.image_counts_in_band(masks[k])]


# ------------------------------------------------------------------ scores
def composite(pred, gt, mask, claimed=None, train_mean_rgb=None):
    """Method pixels inside `mask`, the photo outside; refused pixels (claimed False) inside the mask become the
    training mean colour first."""
    if claimed is not None:
        if train_mean_rgb is None:
            raise ValueError("claimed was given without train_mean_rgb")
        c = torch.as_tensor(claimed).bool().to(mask.device)
        pred = M.apply_refusal(pred, mask & ~c, train_mean_rgb)
    return torch.where(mask[..., None].to(pred.device), pred, gt.to(pred.device))


SCORE_NAMES = ("psnr", "ssim", "lpips")


def masked_scores(pred, gt, mask, claimed=None, train_mean_rgb=None, want=SCORE_NAMES) -> dict:
    """{"psnr","ssim","lpips","n_pixels"} on `mask`. Empty mask -> NaNs and n_pixels 0. PSNR may be inf (identical
    pixels); cap it (metrics.cap_psnr) per image before any scene mean.
    `want`: which of SSIM / LPIPS to compute (the costly two); one left out comes back NaN = "not computed" (the keys stay).
    PSNR is always computed. The default computes all three, as before."""
    bad = [w for w in want if w not in SCORE_NAMES]
    if bad:
        raise ValueError(f"masked_scores: unknown score name(s) {bad}; known: {SCORE_NAMES}")
    pred = pred.detach().float()
    mask = torch.as_tensor(mask).bool()
    comp = composite(pred, gt, mask, claimed, train_mean_rgb)
    psnr, n = M.masked_psnr(comp, gt, mask)
    if n == 0:
        return {"psnr": float("nan"), "ssim": float("nan"), "lpips": float("nan"), "n_pixels": 0}
    ssim = M.masked_ssim(comp, gt, mask)[0] if "ssim" in want else float("nan")
    lp = M.masked_lpips(comp, gt, mask)[0] if "lpips" in want else float("nan")
    return {"psnr": psnr, "ssim": ssim, "lpips": lp, "n_pixels": n}


def unobserved_numbers(pred, gt, unobserved, claimed, alpha) -> dict:
    """Counts for the unobserved pixels (reported separately, never mixed into the masked scores):
    n_unobserved, n_abstained (claimed False), n_claimed, n_false_claim (claimed and alpha >= 0.5) and the summed
    squared error against the photo over claimed pixels (the invention error pools as 10*log10(1/mse))."""
    un = torch.as_tensor(unobserved).bool()
    cl = torch.as_tensor(claimed).bool().to(un.device)
    al = torch.as_tensor(alpha).to(un.device)
    shown = un & cl
    err = ((pred.detach().float().to(un.device) - gt.to(un.device)) ** 2)[shown]
    return {"n_unobserved": int(un.sum()), "n_abstained": int((un & ~cl).sum()), "n_claimed": int(shown.sum()),
            "n_false_claim": int((shown & (al >= 0.5)).sum()), "sse_claimed": float(err.double().sum()),
            "n_values_claimed": int(err.numel())}


# ------------------------------------------------------------------ aggregation (CPU only; no images)
def scene_values(records: list, method: str, variant: str) -> dict:
    """records = scores.json['images']; each has ['methods'][method][variant][mask] = masked_scores dict for the masks
    the image COUNTS in (absent = does not count). Scene value per mask = mean over counting images of the capped
    per-image PSNR (and of SSIM, LPIPS). No counting image -> {"psnr": None, "n_images": 0} ("no data")."""
    out = {}
    for mk in MASK_ORDER:
        rows = [r["methods"][method][variant][mk] for r in records if mk in r["methods"][method][variant]]
        if not rows:
            out[mk] = {"psnr": None, "ssim": None, "lpips": None, "n_images": 0, "n_pixels": 0}
            continue
        out[mk] = {"psnr": float(np.mean([M.cap_psnr(x["psnr"]) for x in rows])),
                   "ssim": float(np.mean([x["ssim"] for x in rows])),
                   "lpips": float(np.mean([x["lpips"] for x in rows])),
                   "n_images": len(rows), "n_pixels": int(sum(x["n_pixels"] for x in rows))}
    return out


def pooled_unobserved(records: list, method: str, variant: str) -> dict:
    keys = ("n_unobserved", "n_abstained", "n_claimed", "n_false_claim", "sse_claimed", "n_values_claimed")
    s = {k: sum(r["unobserved"][method][variant][k] for r in records) for k in keys}
    n = s["n_unobserved"]
    inv = None
    if s["n_values_claimed"] > 0:
        mse = s["sse_claimed"] / s["n_values_claimed"]
        inv = 10 * math.log10(1.0 / mse) if mse > 0 else float("inf")
    return {"n_unobserved_pixels": n,
            "abstain_rate": s["n_abstained"] / n if n else None,
            "false_claim_rate": s["n_false_claim"] / n if n else None,
            "invention_psnr": inv, "n_claimed_pixels": s["n_claimed"]}


def explorable_range(values: dict, method: str, nulls: tuple[str, ...], variant: str = "refined") -> dict:
    """values[method][variant][mask] -> scene_values dict. Counting outward from the first band: the widest band such
    that, in every band so far, the method's scene PSNR is above the best null's (best of `nulls`). A band with no
    counting image ends the walk (it cannot be said to be won). DESCRIPTIVE for one scene, never a tested claim."""
    reached, rows = None, []
    for k, bk in enumerate(BAND_KEYS):
        m = values[method][variant][bk]
        best = [(values[n][variant][bk]["psnr"], n) for n in nulls if values[n][variant][bk]["psnr"] is not None]
        if m["psnr"] is None or not best:
            rows.append({"band": M.BAND_NAMES[k], "status": "no data", "n_images": m["n_images"]})
            break
        b, bn = max(best)
        ok = m["psnr"] > b
        rows.append({"band": M.BAND_NAMES[k], "method_db": m["psnr"], "best_null_db": b, "best_null": bn,
                     "above": ok, "n_images": m["n_images"]})
        if not ok:
            break
        reached = M.BAND_NAMES[k]
    return {"widest_band": reached, "rows": rows, "label": "descriptive, one scene - not a tested claim"}


def fmt(v, nd=2):
    return "no data" if v is None else ("inf" if v == float("inf") else f"{v:.{nd}f}")
