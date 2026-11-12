"""Second, independent depth source: COLMAP multi-view-stereo depth maps -> one .npy per image.

Evaluator-side only (methods never see these). Output convention (same as step 07's refgeom.py): depth is
Z-DEPTH (camera-space z, not ray length), float32 (H, W) on the pixel grid of the photo it belongs to, NaN =
no depth, file `<image stem>.npy`. COLMAP stores depth as z-depth in the units of the sparse model, which for
the Mip-NeRF 360 scenes is the reference frame, so it is directly comparable with the oracle depth.

COLMAP binary layout (https://colmap.github.io/format.html, "Depth and Normal Maps"): an ASCII header
`width&height&channels&` followed by row-major float32 data (channels=1 for depth). 0 = no depth.

CLI:  .venv/bin/python -I -c "import sys; sys.path.insert(0,'.'); from afterframe.eval.depth_mvs import main; main()" \
          --dense runs/mvs/garden/dense --out runs/refgeom/garden/depth_mvs [--kind geometric]
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path

import numpy as np


def read_colmap_array(path) -> np.ndarray:
    """Read a COLMAP depth/normal map -> float32 (H, W) for 1 channel, (H, W, C) otherwise."""
    with open(path, "rb") as f:
        raw = f.read()
    pos, seps, i = [], 0, 0
    while seps < 3:
        j = raw.index(b"&", i)
        pos.append(j)
        seps += 1
        i = j + 1
    w, h, c = (int(raw[a:b]) for a, b in zip([0, pos[0] + 1, pos[1] + 1], pos))
    data = np.frombuffer(raw, dtype="<f4", offset=pos[2] + 1)
    if data.size != w * h * c:
        raise ValueError(f"{path}: header says {w}x{h}x{c} but {data.size} floats follow")
    arr = data.reshape(h, w, c)
    return (arr[..., 0] if c == 1 else arr).astype(np.float32, copy=True)


def write_colmap_array(path, arr: np.ndarray) -> None:
    """Inverse of read_colmap_array (used by tests)."""
    a = np.asarray(arr, dtype="<f4")
    if a.ndim == 2:
        a = a[..., None]
    h, w, c = a.shape
    with open(path, "wb") as f:
        f.write(f"{w}&{h}&{c}&".encode())
        f.write(a.tobytes())


def to_reference_depth(raw: np.ndarray) -> np.ndarray:
    """COLMAP 0 / negative / non-finite = no depth -> NaN."""
    d = raw.astype(np.float32, copy=True)
    d[~np.isfinite(d) | (d <= 0)] = np.nan
    return d


def convert(dense_dir, out_dir, kind: str = "geometric", expect_size=None) -> dict:
    """Convert every stereo/depth_maps/<image>.<kind>.bin to out_dir/<stem>.npy; return coverage stats."""
    dense, out = Path(dense_dir), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = sorted((dense / "stereo" / "depth_maps").glob(f"*.{kind}.bin"))
    if not files:
        raise FileNotFoundError(f"no *.{kind}.bin in {dense}/stereo/depth_maps")
    cov = {}
    for f in files:
        name = f.name[: -len(f".{kind}.bin")]  # e.g. DSC07956.JPG
        d = to_reference_depth(read_colmap_array(f))
        if expect_size is not None and d.shape != tuple(expect_size):
            raise ValueError(f"{name}: depth shape {d.shape} != expected (H,W) {tuple(expect_size)}")
        np.save(out / f"{Path(name).stem}.npy", d)
        cov[name] = float(np.isfinite(d).mean())
    v = np.array(list(cov.values()))
    stats = {"kind": kind, "n_images": len(v), "coverage_min": float(v.min()), "coverage_median": float(np.median(v)),
             "coverage_max": float(v.max()), "per_image": cov}
    (out / "coverage.json").write_text(json.dumps(stats, indent=1))
    return stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dense", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--kind", default="geometric", choices=["geometric", "photometric"])
    ap.add_argument("--height", type=int)
    ap.add_argument("--width", type=int)
    a = ap.parse_args()
    size = (a.height, a.width) if a.height and a.width else None
    s = convert(a.dense, a.out, a.kind, size)
    print({k: v for k, v in s.items() if k != "per_image"})



# ---------------------------------------------------------------------------------------------------------
# Part 3: do the oracle-depth masks and the stereo-depth masks agree?  (run through the GPU queue)
#   .venv/bin/python -m afterframe.eval.depth_mvs compare --scene garden --split every8 [--tol 0.01]
# Reads step 07's oracle outputs (runs/refgeom/<scene>/<split>/<stem>.npz, tol 0.01), recomputes observed + novelty
# from the stereo depth with the SAME function, writes runs/refgeom/<scene>/mvs_compare/<split>.json + pictures.
# ---------------------------------------------------------------------------------------------------------
def compare(scene="garden", split="every8", tol=0.01, root="runs/refgeom", data="data/mipnerf360", images="images_4",
            n_pics=2):
    from afterframe.ingest import registry
    registry.dev_only(scene, "afterframe.eval.depth_mvs.compare")        # first: before any path is built or file opened
    import torch
    from afterframe.eval import metrics as M
    from afterframe.eval.refgeom import observed_and_novelty
    from afterframe.eval.refgeom_run import bands
    from afterframe.ingest.colmap_scene import load_colmap_scene, read_list
    dev = torch.device("cuda")
    rt = Path(root) / scene
    sc = load_colmap_scene(Path(data) / scene, images)
    sdir = rt / split
    train, test = read_list(sdir / "train.txt"), read_list(sdir / "test.txt")
    ld = lambda d, n: torch.from_numpy(np.load(rt / d / f"{Path(n).stem}.npy")).to(dev)
    tr_d = [ld("depth_mvs", n) for n in train]
    tr_K = [torch.from_numpy(sc.K[sc.index(n)]) for n in train]
    tr_T = [torch.from_numpy(sc.w2c[sc.index(n)]) for n in train]
    nb = len(M.BAND_NAMES)
    cnt = {"oracle": np.zeros(nb), "stereo": np.zeros(nb)}
    photos = {"oracle": np.zeros(nb, int), "stereo": np.zeros(nb, int)}
    ious, ious_valid, changed, common, per_image, pics = [], [], 0, 0, [], []
    for k, n in enumerate(test):
        i = sc.index(n)
        o = np.load(sdir / f"{Path(n).stem}.npz")
        o_obs = torch.from_numpy(o["observed"]).to(dev)
        o_nov = torch.from_numpy(o["novelty_deg"]).to(dev)
        r = observed_and_novelty(torch.from_numpy(sc.K[i]), torch.from_numpy(sc.w2c[i]), ld("depth_mvs", n), tr_K, tr_T,
                                 tr_d, tol=tol, device=dev)
        s_obs, s_nov = r.observed, r.novelty_deg
        inter, uni = (o_obs & s_obs).sum().item(), (o_obs | s_obs).sum().item()
        # IoU restricted to pixels where BOTH depths exist (separates "no stereo depth" from "different masks")
        both = ~r.unknown & ~torch.from_numpy(o["unknown"]).to(dev)
        iv = ((o_obs & s_obs & both).sum().item()) / max(((o_obs | s_obs) & both).sum().item(), 1)
        ious.append(inter / max(uni, 1)); ious_valid.append(iv)
        ob, sb = bands(o_nov), bands(s_nov)
        c = o_obs & s_obs
        common += int(c.sum()); changed += int((c & (ob != sb)).sum())
        tot = o_obs.numel()
        for name, b in (("oracle", ob), ("stereo", sb)):
            for j in range(nb):
                m = int((b == j).sum()); cnt[name][j] += m
                if m >= M.MIN_BAND_FRAC * tot:
                    photos[name][j] += 1
        per_image.append({"name": n, "iou": ious[-1], "iou_both_valid": iv, "oracle_obs": float(o_obs.float().mean()),
                          "stereo_obs": float(s_obs.float().mean()), "stereo_unknown": float(r.unknown.float().mean())})
        if k in (0, len(test) // 2)[:n_pics]:
            pics.append((n, o_obs.cpu().numpy(), s_obs.cpu().numpy(), r.unknown.cpu().numpy()))
    out = {"scene": scene, "split": split, "tol": tol, "n_test": len(test),
           "mean_iou_observed": float(np.mean(ious)), "mean_iou_observed_both_depths_valid": float(np.mean(ious_valid)),
           "share_common_observed_band_changed": changed / max(common, 1),
           "band_names": list(M.BAND_NAMES),
           "band_share_oracle": (cnt["oracle"] / cnt["oracle"].sum()).round(4).tolist(),
           "band_share_stereo": (cnt["stereo"] / cnt["stereo"].sum()).round(4).tolist(),
           "photos_counting_oracle": photos["oracle"].tolist(), "photos_counting_stereo": photos["stereo"].tolist(),
           "per_image": per_image}
    od = rt / "mvs_compare"
    od.mkdir(exist_ok=True)
    (od / f"{split}.json").write_text(json.dumps(out, indent=1))
    from PIL import Image
    for n, oo, ss, unk in pics:
        photo = np.asarray(Image.open(Path(data) / scene / images / n).convert("RGB"))
        dis = np.zeros(photo.shape, np.uint8) + 40
        dis[oo & ss] = (60, 160, 60); dis[oo & ~ss] = (230, 60, 60); dis[~oo & ss] = (60, 90, 230)  # red=oracle only, blue=stereo only
        dis[unk & ~oo] = (110, 110, 110)
        mk = lambda m: (np.stack([m] * 3, -1) * 255).astype(np.uint8)
        Image.fromarray(np.concatenate([photo, mk(oo), mk(ss), dis], 1)).save(od / f"{split}_{Path(n).stem}.png")
    return out


def cli():
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "compare":
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd"); ap.add_argument("--scene", default="garden"); ap.add_argument("--split", required=True)
        ap.add_argument("--tol", type=float, default=0.01)
        a = ap.parse_args()
        from afterframe.ingest import registry
        try:
            registry.dev_only(a.scene, "afterframe.eval.depth_mvs")
        except (KeyError, ValueError) as e:
            print(f"REFUSED: {e.args[0] if e.args else e}", file=sys.stderr)
            raise SystemExit(2)
        o = compare(a.scene, a.split, a.tol)
        print({k: v for k, v in o.items() if k != "per_image"})
    else:
        main()


if __name__ == "__main__":
    cli()
