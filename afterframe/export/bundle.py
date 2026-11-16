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
    from afterframe.export import upright
    new = upright.derive(c2w, occ["grid"], occ["origin"], occ["cell"], stats["median_spacing"])  # round 3: up, ground, eye, walk from evidence
    meta.update(stats)
    meta["collision"] = {"file": "collision.bin", "origin": occ["origin"], "cell": occ["cell"], "shape": occ["shape"],
                         "min_views": min_views or C.MIN_VIEWS, "min_weight": min_weight or C.MIN_WEIGHT,
                         "n_solid": int(occ["grid"].sum()), "bytes": (out / "collision.bin").stat().st_size,
                         "bit_order": "little; index=(ix*ny+iy)*nz+iz"}
    meta.update(new)  # up, up_source, up_strength, up_note, up_candidates, ground_found, ground_height, eye_height, walk, walk_reason
    return meta


def honest_block(min_views=3, min_spread_deg=5.0):
    return {"min_views": int(min_views), "min_spread_deg": float(min_spread_deg)}


def read_range(path):
    """None -> null in scene.json. A file must hold an object with band_deg, source, note (nothing is invented here)."""
    if not path:
        return None
    r = json.loads(Path(path).read_text())
    miss = [k for k in ("band_deg", "source", "note") if k not in r]
    if miss:
        raise ValueError(f"range file lacks {miss}")
    return {k: r[k] for k in ("band_deg", "source", "note")}


def constructed_labels(cfg: dict) -> list[str]:
    """Labels of the surfaces of this run that were CONSTRUCTED on an assumption (not reconstructed by training on the photos alone), for the
    viewer to show on screen.  A run written by the ceiling-sheet tools records its label under config['ceil']['label']; a run written by the
    wall-sheet tools records config['constructed'], a list with one label per constructed surface (the base's labels first); an ordinary run has
    neither.  The result keeps the order (the ceiling label first), drops empty items and repeats."""
    out: list[str] = []
    lab = (cfg.get("ceil") or {}).get("label")
    listed = cfg.get("constructed")
    if isinstance(listed, str):
        listed = [listed]
    for item in ([lab] if lab else []) + list(listed or []):
        if item and str(item) not in out:
            out.append(str(item))
    return out


def raster_mode(cfg: dict) -> str:
    """How the run's splats were drawn in training, which is how a viewer must draw them: "classic" (0.3 px^2 added to every
    footprint, opacity untouched: the stock trainer and train_a2 without --aa) or "antialiased" (train_a2 --aa: the same blur
    with the opacity cut that keeps a splat's total light). A viewer that assumes the other one draws the scene too dim or too fat."""
    return cfg.get("rasterize_mode") or ("antialiased" if cfg.get("aa") else "classic")


def main(argv=None):
    import argparse
    from afterframe.export import support as S
    from afterframe.export.frames import export_frames
    from afterframe.ingest.colmap_scene import load_colmap_scene
    ap = argparse.ArgumentParser(description="Trained run -> viewer bundle")
    ap.add_argument("--run", default="runs/g0_garden")
    ap.add_argument("--out", default="runs/bundle_garden")
    ap.add_argument("--max-splats", type=int, default=1_500_000)
    ap.add_argument("--order", choices=("volume", "opacity", "random", "contribution"), default="volume",
                    help="which splats to keep (default volume; contribution = what the training photos actually drew, see export.support)")
    ap.add_argument("--min-contribution", type=float, default=None, help="--order contribution only: floor in pixels (default: export.support's)")
    ap.add_argument("--order-seed", type=int, default=0, help="seed of --order random")
    ap.add_argument("--rebuild-splats", action="store_true")
    ap.add_argument("--min-weight", type=float, default=None)
    ap.add_argument("--frame-max-side", type=int, default=960, help="longest side of the written photos (default 960)")
    ap.add_argument("--frame-quality", type=int, default=85, help="JPEG quality of the written photos (default 85; the pipeline passes 92, X23 record 2)")
    ap.add_argument("--range", dest="range_file", default=None, help="JSON {band_deg, source, note} copied into scene.json 'range'")
    ap.add_argument("--min-views", type=int, default=3, help="honest rule: fewest views that count a splat as filmed")
    ap.add_argument("--min-spread-deg", type=float, default=5.0, help="honest rule: least angular spread of those views")
    ap.add_argument("--no-evidence", action="store_true", help="skip evidence.bin (export.evidence: how much the training cameras drew each splat)")
    a = ap.parse_args(argv)
    run, out = Path(a.run), Path(a.out)
    have = all((out / f).exists() for f in ("scene.ply", "scene.spz", "support.bin", "scene.json"))
    if a.rebuild_splats or not have:
        extra = [] if a.order == "volume" else ["--order", a.order, "--order-seed", str(a.order_seed)]
        if a.order == "contribution" and a.min_contribution is not None:
            extra += ["--min-contribution", str(a.min_contribution)]
        S.main(["--run", str(run), "--out", str(out), "--max-splats", str(a.max_splats)] + extra)
    meta = json.loads((out / "scene.json").read_text())
    cfg = json.loads((run / "config.json").read_text())
    meta = add_collision_and_meta(out, meta, min_weight=a.min_weight)
    scene = load_colmap_scene(cfg["scene"], cfg["images"])
    names = [c["name"] for c in meta["cameras"]]
    n, total = export_frames(Path(cfg["scene"]) / cfg["images"], names, cfg["train_names"], out / "frames", max_side=a.frame_max_side,
                             quality=a.frame_quality)
    meta["honest"] = honest_block(a.min_views, a.min_spread_deg)
    meta["raster"] = raster_mode(cfg)
    meta["range"] = read_range(a.range_file)
    meta["constructed"] = constructed_labels(cfg)   # shown by the viewer: never present a constructed surface as a filmed one
    meta["frames"] = {"dir": "frames/", "n": n, "bytes": total, "max_side": a.frame_max_side, "quality": a.frame_quality, "pattern": "NNNN.jpg, order of cameras"}
    (out / "scene.json").write_text(json.dumps(meta))
    if not a.no_evidence:   # last: it reads the bundle's own splats and cameras back, and adds `evidence` to scene.json
        from afterframe.export.evidence import add_to_bundle
        meta["evidence"] = add_to_bundle(out, scene.image_dir)
    print(json.dumps({k: v for k, v in meta.items() if k != "cameras"}, indent=1))
    print("bundle bytes:", {p.name: p.stat().st_size for p in out.iterdir() if p.is_file()}, "frames_total", total)


if __name__ == "__main__":
    main()
