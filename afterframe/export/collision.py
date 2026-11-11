"""Occupancy grid for walking: a bit grid, not a mesh (deviation from the plan's mesh + BVH: it needs no surface
reconstruction, and the floaters are removed by the same support signal the honest layer uses).

A cell is SOLID when the summed opacity of the splats centred in it passes `min_weight` counting only splats that
were really filmed (n_views >= min_views). Cell index = (ix * ny + iy) * nz + iz, bits packed little-endian
(numpy.packbits(bitorder="little")): bit k of byte b is cell 8*b + k.  scene.json carries origin / cell / shape.
All numbers here are PLACEHOLDERS (docs say so): cells ~ bounds/160, min_weight, 0.4 spacing sphere."""
from __future__ import annotations

import numpy as np

CELLS_ALONG_LONGEST = 160
MIN_VIEWS = 3
MIN_WEIGHT = 3.0  # summed opacity inside one cell; placeholder, see report


def bounds_of(points, lo_pct=0.5, hi_pct=99.5):
    lo = np.percentile(points, lo_pct, axis=0)
    hi = np.percentile(points, hi_pct, axis=0)
    return lo, hi


def build_occupancy(means, opacity, n_views, bounds=None, cells=CELLS_ALONG_LONGEST, min_views=MIN_VIEWS,
                    min_weight=MIN_WEIGHT, cell_size=None):
    """means [N,3]; opacity [N] in 0..1; n_views [N]. Returns dict(grid bool[nx,ny,nz], origin, cell, shape, weight)."""
    means = np.asarray(means, np.float64)
    opacity = np.asarray(opacity, np.float64)
    ok = np.asarray(n_views) >= min_views
    if bounds is None:
        bounds = bounds_of(means[ok] if ok.any() else means)
    lo, hi = (np.asarray(b, np.float64) for b in bounds)
    cell = float(cell_size) if cell_size else float((hi - lo).max() / cells)
    shape = tuple(int(x) for x in np.maximum(1, np.ceil((hi - lo) / cell)).astype(int))
    idx = np.floor((means[ok] - lo) / cell).astype(np.int64)
    inside = np.all((idx >= 0) & (idx < np.array(shape)), axis=1)
    idx, w = idx[inside], opacity[ok][inside]
    flat = (idx[:, 0] * shape[1] + idx[:, 1]) * shape[2] + idx[:, 2]
    weight = np.bincount(flat, weights=w, minlength=int(np.prod(shape))).reshape(shape)
    return {"grid": weight >= min_weight, "origin": lo.tolist(), "cell": cell, "shape": list(shape), "weight": weight}


def pack_grid(grid) -> bytes:
    return np.packbits(np.asarray(grid, bool).reshape(-1), bitorder="little").tobytes()


def unpack_grid(blob: bytes, shape):
    n = int(np.prod(shape))
    bits = np.unpackbits(np.frombuffer(blob, np.uint8), bitorder="little")[:n]
    return bits.astype(bool).reshape(tuple(shape))


def is_solid(grid, origin, cell, p):
    """Point query (numpy mirror of the viewer's lookup). Outside the grid = not solid."""
    i = np.floor((np.asarray(p, float) - np.asarray(origin)) / cell).astype(int)
    if np.any(i < 0) or np.any(i >= np.array(grid.shape)):
        return False
    return bool(grid[tuple(i)])


def estimate_ground(grid, origin, cell, up, cam_centres, spacing, radius_spacings=3.0, pct=5.0):
    """Height (along `up`) of the ground under the filmed path: the `pct` percentile of the heights of solid cells
    that lie within `radius_spacings` spacings (horizontally) of a camera and below that camera.
    Returns (ground_height or None, n_cells_used)."""
    up = np.asarray(up, float); up /= np.linalg.norm(up)
    cam = np.asarray(cam_centres, float)
    ii = np.argwhere(grid)
    if len(ii) == 0:
        return None, 0
    pos = np.asarray(origin) + (ii + 0.5) * cell
    h = pos @ up
    hor = pos - np.outer(h, up)
    cam_h = cam @ up
    cam_hor = cam - np.outer(cam_h, up)
    used = []
    for s in range(0, len(pos), 20000):
        d = np.linalg.norm(hor[s:s + 20000, None, :] - cam_hor[None], axis=-1)  # [n,C]
        near = d <= radius_spacings * spacing
        below = h[s:s + 20000, None] < cam_h[None]
        used.append(h[s:s + 20000][(near & below).any(1)])
    used = np.concatenate(used)
    if len(used) == 0:
        return None, 0
    return float(np.percentile(used, pct)), int(len(used))
