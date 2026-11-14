"""Base layer of a bundle: the fused depth cloud (afterframe/recon/depth_fuse.py) as plain round splats, for the viewer to draw
UNDER the scene where the scene's own pieces are faded out (added 2026-11-12; opt-in; plan "one solid, coherent scene", step 5).

Why. Off the filmed path the viewer fades the scene's pieces whose position was never pinned down, and leaves haze. But the
photos' depth maps, combined, do say where the surfaces are there: every cloud point is a filmed pixel placed where two or more
photos taken from different places agree it is. Drawing that cloud in flat colour shows the measured surface instead of nothing.
Nothing is invented; where no photos agreed there is still haze.

    python -m afterframe.export.base_layer --cloud FUSED.npz --bundle BUNDLE_DIR [--max-points 500000]

Steps: thin the cloud on a grid (first twice the cloud's own cell, then 1.25x coarser until at most --max-points are left) ->
one round splat per point (radius 0.6 x the mean distance to its 3 nearest neighbours, kept between half a cell and 4 cells:
the rule runs/make/owner_tools/cloud_view.py drew the cloud with; plain colour, opacity OPACITY) -> BUNDLE/base.ply ->
BUNDLE/base.spz (the bundle step's own `splat-transform` call) -> BUNDLE/base_normal.bin (3 bytes per splat, the surface normal
facing the photos that saw it, packed like support_dir.bin, same order as base.ply; the viewer uses it to skip a surface seen
from behind) -> scene.json gains `base` {file, ply, normals, n, cell, ...}. Everything else in scene.json is left as it is."""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np

from afterframe.export.ply import write_gs_ply
from afterframe.export.support import pack_dirs
from afterframe.recon.depth_fuse import merge_grid

MAX_POINTS = 500_000     # set 2026-11-12 before any picture: about half the pieces of the owner clip's packed scene (1,051,204)
OPACITY = 0.95
SH_C0 = 0.28209479177387814


def thin_cloud(points, colors, normals, counts, cell: float, max_points: int = MAX_POINTS, quality=None) -> dict:
    """The cloud merged on a coarser grid: twice `cell` first, then 1.25x coarser until at most max_points are left.
    colors uint8 in and out. With `quality` (a cloud built with depth_fuse --color best) a merged point takes the colour of
    its one best member instead of the mean. Returns merge_grid's dict plus "cell" (the grid used)."""
    c = 2.0 * float(cell)
    col = np.asarray(colors, np.float64) / 255.0
    while True:
        out = merge_grid(points, col, normals, counts, c, quality=quality)
        if len(out["points"]) <= max_points:
            return out | {"cell": c}
        c *= 1.25


def base_splats(points, colors, cell: float) -> dict:
    """One plain round splat per point, in write_gs_ply's fields."""
    from scipy.spatial import cKDTree
    p = np.asarray(points, np.float32); n = len(p)
    nn = cKDTree(p).query(p, k=min(4, n), workers=8)[0][:, 1:].mean(1) if n > 1 else np.full(n, cell)
    r = np.clip(0.6 * nn, 0.5 * cell, 4.0 * cell).astype(np.float32)
    q = np.zeros((n, 4), np.float32); q[:, 0] = 1
    return {"means": p, "sh0": ((np.asarray(colors, np.float32) / 255.0 - 0.5) / SH_C0).reshape(n, 1, 3), "shN": np.zeros((n, 0, 3), np.float32),
            "opacity_logit": np.full(n, np.log(OPACITY / (1 - OPACITY)), np.float32), "scales_log": np.log(r)[:, None].repeat(3, 1), "quats": q}


def write_base_layer(cloud_path, bundle, max_points: int = MAX_POINTS, convert: bool = True, name: str = "base") -> dict:
    """name: the scene.json key and file stem ("base" = the layer the viewer draws; another name, e.g. "base_mean", sits beside it
    for comparison: the viewer's ?basev=mean)."""
    bundle = Path(bundle)
    if not (bundle / "scene.json").exists():
        raise SystemExit(f"{bundle}: no scene.json (not a bundle)")
    d = np.load(cloud_path); cm = json.loads(str(d["meta_json"])) if "meta_json" in d.files else {}
    cell0 = float(cm.get("settings", {}).get("cell", 0)) or 0.01
    t = thin_cloud(d["points"], d["colors"], d["normals"], d["counts"], cell0, max_points, quality=d["quality"] if "quality" in d.files else None)
    S = base_splats(t["points"], t["colors"], t["cell"])
    write_gs_ply(bundle / f"{name}.ply", S["means"], S["sh0"], S["shN"], S["opacity_logit"], S["scales_log"], S["quats"])
    (bundle / f"{name}_normal.bin").write_bytes(pack_dirs(t["normals"]))
    spz = None
    st = Path(__file__).resolve().parents[2] / "viewer/node_modules/.bin/splat-transform"
    if convert and st.exists():
        subprocess.run([str(st), "-w", str(bundle / f"{name}.ply"), str(bundle / f"{name}.spz")], check=True, capture_output=True)
        spz = f"{name}.spz"
    rec = {"file": spz, "ply": f"{name}.ply", "normals": f"{name}_normal.bin", "n": int(len(S["means"])), "cell": float(t["cell"]),
           "cloud": str(cloud_path), "cloud_points": int(len(d["points"])), "photos": len(cm.get("photos", [])) or None,
           "max_points": int(max_points), "opacity": OPACITY, "color": {"region": "one best photo per region", "best": "best single look"}.get(cm.get("settings", {}).get("color"), "best single look" if "quality" in d.files else "mean of the agreeing photos"),
           "note": "fused depth cloud: every point is a filmed pixel placed where 2 or more photos from different places agree; flat colour"}
    meta = json.loads((bundle / "scene.json").read_text())
    meta[name] = rec
    (bundle / "scene.json").write_text(json.dumps(meta))
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--cloud", required=True); ap.add_argument("--bundle", required=True)
    ap.add_argument("--max-points", type=int, default=MAX_POINTS); ap.add_argument("--name", default="base")
    a = ap.parse_args(argv)
    rec = write_base_layer(a.cloud, a.bundle, a.max_points, name=a.name)
    print(json.dumps(rec | {"bytes": {f: (Path(a.bundle) / f).stat().st_size for f in (f"{a.name}.ply", f"{a.name}.spz", f"{a.name}_normal.bin") if (Path(a.bundle) / f).exists()}}, indent=1))


if __name__ == "__main__":
    main()
