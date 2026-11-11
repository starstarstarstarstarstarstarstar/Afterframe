"""One command from a trained run to a viewer bundle:
   python -m afterframe.export.bundle --run runs/g0_garden --out runs/bundle_garden
support -> selection -> spz  (afterframe.export.support.main; GPU: submit through tools/gpuq.py --small)
        -> collision -> frames -> scene.json additions (this module, CPU).
If scene.ply/scene.spz/support.bin/scene.json already exist in --out they are reused (no GPU); --rebuild-splats forces them."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np


def path_stats(c2w, up):
    cen = c2w[:, :3, 3]
    steps = np.linalg.norm(np.diff(cen, axis=0), axis=1)
    return {"path_length": float(steps.sum()), "median_spacing": float(np.median(steps))}


def add_collision_and_meta(out: Path, meta: dict, min_views=None, min_weight=None):
    from afterframe.export import collision as C
    from afterframe.export.ply import read_gs_ply
    from afterframe.export.support import unpack_support
    ply = read_gs_ply(out / "scene.ply")
    nv, _ = unpack_support((out / "support.bin").read_bytes())
    opa = 1.0 / (1.0 + np.exp(-ply["opacity_logit"].astype(np.float64)))
    occ = C.build_occupancy(ply["means"], opa, nv, min_views=min_views or C.MIN_VIEWS, min_weight=min_weight or C.MIN_WEIGHT)
    (out / "collision.bin").write_bytes(C.pack_grid(occ["grid"]))
    c2w = np.array([c["c2w"] for c in meta["cameras"]])
    up = np.array(meta["up"], float)
    stats = path_stats(c2w, up)
    cen = c2w[:, :3, 3]
    ground, n_used = C.estimate_ground(occ["grid"], occ["origin"], occ["cell"], up, cen, stats["median_spacing"])
    cam_h = cen @ up
    eye = float(np.median(cam_h - ground)) if ground is not None else None
    meta.update(stats)
    meta["collision"] = {"file": "collision.bin", "origin": occ["origin"], "cell": occ["cell"], "shape": occ["shape"],
                         "min_views": min_views or C.MIN_VIEWS, "min_weight": min_weight or C.MIN_WEIGHT,
                         "n_solid": int(occ["grid"].sum()), "bytes": (out / "collision.bin").stat().st_size,
                         "bit_order": "little; index=(ix*ny+iy)*nz+iz"}
    meta["ground_height"] = ground  # along `up`, placeholder estimate (5th percentile of solid cells under the path)
    meta["ground_cells_used"] = n_used
    meta["eye_height"] = eye
    return meta


def main(argv=None):
    import argparse
    from afterframe.export import support as S
    from afterframe.export.frames import export_frames
    from afterframe.ingest.colmap_scene import load_colmap_scene
    ap = argparse.ArgumentParser(description="Trained run -> viewer bundle")
    ap.add_argument("--run", default="runs/g0_garden")
    ap.add_argument("--out", default="runs/bundle_garden")
    ap.add_argument("--max-splats", type=int, default=1_500_000)
    ap.add_argument("--rebuild-splats", action="store_true")
    ap.add_argument("--min-weight", type=float, default=None)
    a = ap.parse_args(argv)
    run, out = Path(a.run), Path(a.out)
    have = all((out / f).exists() for f in ("scene.ply", "scene.spz", "support.bin", "scene.json"))
    if a.rebuild_splats or not have:
        S.main(["--run", str(run), "--out", str(out), "--max-splats", str(a.max_splats)])
    meta = json.loads((out / "scene.json").read_text())
    cfg = json.loads((run / "config.json").read_text())
    meta = add_collision_and_meta(out, meta, min_weight=a.min_weight)
    scene = load_colmap_scene(cfg["scene"], cfg["images"])
    names = [c["name"] for c in meta["cameras"]]
    n, total = export_frames(Path(cfg["scene"]) / cfg["images"], names, cfg["train_names"], out / "frames")
    meta["frames"] = {"dir": "frames/", "n": n, "bytes": total, "max_side": 960, "quality": 85, "pattern": "NNNN.jpg, order of cameras"}
    (out / "scene.json").write_text(json.dumps(meta))
    print(json.dumps({k: v for k, v in meta.items() if k != "cameras"}, indent=1))
    print("bundle bytes:", {p.name: p.stat().st_size for p in out.iterdir() if p.is_file()}, "frames_total", total)


if __name__ == "__main__":
    main()
