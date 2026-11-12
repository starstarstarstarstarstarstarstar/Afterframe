"""Run reference geometry for one scene/split from saved depth maps; write per-image npz + print band tables.

  .venv/bin/python -m afterframe.eval.refgeom_run --scene garden --split every8 [--tols 0.01 0.005 0.02 0.05]
Depth source is named in every output ("oracle" = splat trained on all images, weakest rung).
Splits come from runs/refgeom/<scene>/<split>/{train,test}.txt (written from afterframe.eval.splits.canonical_split).
Bands: afterframe.eval.metrics.BAND_EDGES / BAND_NAMES / MIN_BAND_FRAC only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from afterframe.eval import metrics as M
from afterframe.eval.refgeom import observed_and_novelty
from afterframe.ingest.colmap_scene import load_colmap_scene, read_list


def bands(nov):
    """band index per pixel (NaN -> -1), from the frozen edges."""
    if hasattr(M, "band_index"):
        return M.band_index(nov)
    edges = torch.tensor(M.BAND_EDGES[1:-1], device=nov.device)
    b = torch.bucketize(torch.nan_to_num(nov, nan=-1.0), edges, right=True)
    return torch.where(torch.isnan(nov), torch.full_like(b, -1), b)


def table(results, label):
    """results: list of RefGeom. Prints and returns the summary dict."""
    n_img = len(results)
    tot = sum(r.observed.numel() for r in results)
    obs = sum(int(r.observed.sum()) for r in results)
    unk = sum(int(r.unknown.sum()) for r in results)
    unobs = tot - obs - unk
    nb = len(M.BAND_NAMES)
    cnt = np.zeros(nb)
    photos = np.zeros(nb, int)
    for r in results:
        b = bands(r.novelty_deg)
        for k in range(nb):
            c = int((b == k).sum())
            cnt[k] += c
            if c >= M.MIN_BAND_FRAC * r.observed.numel():
                photos[k] += 1
    share = cnt / max(cnt.sum(), 1)
    out = {"label": label, "n_images": n_img, "observed": obs / tot, "unobserved": unobs / tot, "unknown": unk / tot,
           "band_share_of_observed": dict(zip(M.BAND_NAMES, share.round(4).tolist())),
           "photos_counting": dict(zip(M.BAND_NAMES, photos.tolist()))}
    print(f"[{label}] images={n_img} observed={obs/tot:.3f} unobserved(depth, <2 views)={unobs/tot:.3f} unknown(no depth)={unk/tot:.3f}")
    print("   band      " + "  ".join(f"{n:>6}" for n in M.BAND_NAMES))
    print("   share obs " + "  ".join(f"{s:6.3f}" for s in share))
    print("   photos    " + "  ".join(f"{p:6d}" for p in photos) + f"   (>= {M.MIN_BAND_FRAC:.0%} of all pixels, of {n_img})")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", default="garden")
    ap.add_argument("--split", required=True, choices=["every8", "sector"])
    ap.add_argument("--tols", type=float, nargs="+", default=[0.01, 0.005, 0.02, 0.05])
    ap.add_argument("--root", default="runs/refgeom")
    ap.add_argument("--depth-dir", default=None)
    ap.add_argument("--data", default="data/mipnerf360")
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--only-first", type=int, default=0, help="debug: first N test images")
    a = ap.parse_args(argv)
    from afterframe.ingest import registry
    try:
        registry.dev_only(a.scene, "afterframe.eval.refgeom_run")
    except (KeyError, ValueError) as e:
        import sys
        print(f"REFUSED: {e.args[0] if e.args else e}", file=sys.stderr)
        raise SystemExit(2)
    root = Path(a.root) / a.scene
    ddir = Path(a.depth_dir) if a.depth_dir else root / "depth_oracle"
    sdir = root / a.split
    dev = torch.device("cuda")
    scene = load_colmap_scene(Path(a.data) / a.scene, a.images)
    train, test = read_list(sdir / "train.txt"), read_list(sdir / "test.txt")
    if a.only_first:
        test = test[:a.only_first]
    ld = lambda n: torch.from_numpy(np.load(ddir / f"{Path(n).stem}.npy")).to(dev)
    tr_d = [ld(n) for n in train]
    tr_K = [torch.from_numpy(scene.K[scene.index(n)]) for n in train]
    tr_T = [torch.from_numpy(scene.w2c[scene.index(n)]) for n in train]
    summaries = []
    for tol in a.tols:
        res = []
        for n in test:
            i = scene.index(n)
            r = observed_and_novelty(torch.from_numpy(scene.K[i]), torch.from_numpy(scene.w2c[i]), ld(n),
                                     tr_K, tr_T, tr_d, tol=tol, device=dev)
            res.append(r)
            if tol == 0.01:
                np.savez_compressed(sdir / f"{Path(n).stem}.npz", observed=r.observed.cpu().numpy(),
                                    n_views=r.n_views.cpu().numpy(), novelty_deg=r.novelty_deg.cpu().numpy(),
                                    unknown=r.unknown.cpu().numpy())
        summaries.append(table(res, f"{a.scene}/{a.split} tol={tol:g} depth=oracle(all-image splat)"))
        if tol == 0.01:
            torch.save([{k: v.cpu() for k, v in r._asdict().items()} for r in res], sdir / "_res_tol0.01.pt")
    (sdir / "summary.json").write_text(json.dumps({"depth_source": "oracle", "tables": summaries}, indent=1))


if __name__ == "__main__":
    main()
