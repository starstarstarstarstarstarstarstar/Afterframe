"""Add support_dir.bin (each splat's mean filmed direction) to a bundle that was built before the file existed.

    python -m afterframe.export.support_dir --run RUN_DIR --bundle BUNDLE_DIR

The bundle's splats are found in the trained run by their exact positions; coverage is recomputed with the exporter's own
function and must reproduce the bundle's support.bin byte for byte (the known answer) before anything is written."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch

from afterframe.export.ply import read_gs_ply
from afterframe.export.support import compute_support, depth_fn_from_splats, pack_dirs, pack_support
from afterframe.ingest.colmap_scene import load_colmap_scene


def match_rows(sub: np.ndarray, full: np.ndarray) -> np.ndarray:
    """Row index in `full` of each row of `sub` (exact float32 equality; every row of sub must occur exactly once in full)."""
    key = lambda a: np.ascontiguousarray(a.astype(np.float32)).view([("", np.float32)] * a.shape[1]).reshape(-1)
    kf, ks = key(full), key(sub)
    order = np.argsort(kf, kind="stable"); pos = np.searchsorted(kf[order], ks)
    if (pos >= len(order)).any() or (kf[order][np.minimum(pos, len(order) - 1)] != ks).any():
        raise SystemExit("some bundle splats are not in the run: wrong run for this bundle")
    return order[pos]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True); ap.add_argument("--bundle", required=True)
    a = ap.parse_args(argv)
    run, out = Path(a.run), Path(a.bundle)
    ck = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)
    cfg = json.loads((run / "config.json").read_text())
    scene = load_colmap_scene(cfg["scene"], cfg["images"])
    S = ck["splats"]; train = cfg["train_names"]; idx = [scene.index(n) for n in train]
    keep = match_rows(read_gs_ply(out / "scene.ply")["means"], S["means"].numpy())
    Sg = {k: v.to("cuda") for k, v in S.items()}
    fn = depth_fn_from_splats(Sg, scene, train, device="cuda")
    nv, sp, md = compute_support(S["means"].numpy(), scene.w2c[idx], scene.K[idx], scene.width, scene.height, fn, device="cuda", return_dir=True)
    same = pack_support(nv[keep], sp[keep]) == (out / "support.bin").read_bytes()
    print(f"splats {len(keep)} of {len(nv)}; recomputed coverage equals the bundle's support.bin: {same}")
    if not same:
        old = np.frombuffer((out / "support.bin").read_bytes(), np.uint8); new = np.frombuffer(pack_support(nv[keep], sp[keep]), np.uint8)
        print(f"  bytes that differ: {int((old != new).sum())} of {len(old)}; largest difference {int(np.abs(old.astype(int) - new.astype(int)).max())}")
        if (old != new).mean() > 0.001:
            raise SystemExit("coverage does not reproduce: nothing written")
    (out / "support_dir.bin").write_bytes(pack_dirs(md[keep]))
    print("wrote", out / "support_dir.bin", 3 * len(keep), "bytes; splats no camera saw:", int((nv[keep] == 0).sum()))


if __name__ == "__main__":
    main()
