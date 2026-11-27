"""Endless-room ("maze") cell: cut one rectangular block out of a reconstructed room so a page can repeat it for ever.

    python -I tools/maze_cell.py --world runs/door/door1/world.json --env 0 --out runs/door/maze1

The block is repeated by the viewer page (viewer/maze.html) with every second copy mirrored, so each block edge is a mirror
plane and the picture is continuous across it. This is an ALTERED view of a recording: the page says so on screen.

The rule that picks the block (no hand-placed numbers besides the constants below), in the door-world frame (+Y up, metres):
  a map cell is "known"   when a floor splat lies in it (gaps closed, enclosed holes filled), or the walker is blocked there;
  a map cell is "inside"  when it is known AND within LEASH_M of a filmed camera position (seen from above);
  the block is the largest-area rectangle, over orientations, that is at least FILL inside, whose four edges are each at
  least EDGE_FREE walkable (so no edge runs along a wall or through furniture), whose sides are at least MIN_SIDE_M, and in
  which ONE connected walkable region (for a body of radius BODY_R) touches all four edges: a way through to every neighbour.
Writes cell.ply (the room's splats whose centre is in the block: rows copied, nothing recomputed), collision_cell.bin (the
room's own occupancy grid with every cell outside the block cleared), maze.json and topdown.png.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from door_world import BODY_R, EYE_M, LEASH_M, STEP_FRAC, load_grid  # noqa: E402

RES = 0.10             # search map cell, metres
FLOOR_BAND_M = 0.12    # a splat this close to the floor plane counts as floor
FLOOR_OPACITY = 0.3
FLOOR_GAP_M = 0.3      # gaps in the seen floor up to this radius are closed
FILL = 0.97            # share of the block that must be "inside"
EDGE_FREE = 0.85       # share of each edge that must be walkable
MIN_SIDE_M = 2.5
Y_KEEP = (-0.4, 3.0)   # splats kept, metres above the floor (drops stray pieces far above and below the room)
THETAS = range(0, 90, 5)


def read_ply(path: Path):
    with open(path, "rb") as f:
        head = b""
        while not head.endswith(b"end_header\n"):
            head += f.readline()
        lines = head.decode().splitlines()
        n = int(next(l for l in lines if l.startswith("element vertex")).split()[-1])
        props = [l.split()[-1] for l in lines if l.startswith("property float")]
        if len(props) != sum(l.startswith("property") for l in lines):
            raise SystemExit("ply: a non-float property; this reader copies float rows only")
        a = np.fromfile(f, dtype="<f4", count=n * len(props)).reshape(n, len(props))
    return head, props, a


def rot_y(theta: float) -> np.ndarray:
    c, s = np.cos(theta), np.sin(theta)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def raster(uw: np.ndarray, mn: np.ndarray, shape) -> np.ndarray:
    m = np.zeros(shape, bool)
    ij = np.floor((uw - mn) / RES).astype(int)
    ok = (ij >= 0).all(1) & (ij < shape).all(1)
    m[ij[ok, 0], ij[ok, 1]] = True
    return m


def maps_at(theta: float, floor_xz, block_xz, path_xz, block_half: float):
    """The three maps in the frame turned by theta: known floor, blocked for the walker, within the leash of the path."""
    from scipy.ndimage import binary_closing, binary_dilation, binary_fill_holes, distance_transform_edt
    R2 = rot_y(theta)[np.ix_([0, 2], [0, 2])]
    f, b, p = floor_xz @ R2.T, block_xz @ R2.T, path_xz @ R2.T
    mn = np.minimum(f.min(0), b.min(0)) - 1.0
    shape = tuple(np.ceil((np.maximum(f.max(0), b.max(0)) + 1.0 - mn) / RES).astype(int) + 1)
    disk = lambda r: (lambda k: (np.add.outer(np.arange(-k, k + 1) ** 2, np.arange(-k, k + 1) ** 2) <= (r / RES) ** 2 + 1e-9))(int(np.ceil(r / RES)))
    blocked = binary_dilation(raster(b, mn, shape), disk(block_half))
    # the floor is seen in patches (plain floor gets few splats): close gaps up to FLOOR_GAP_M and fill what the seen floor
    # and the furniture enclose. Beyond a wall there is no seen floor to enclose anything, so this does not leak outside.
    floor = binary_fill_holes(binary_closing(raster(f, mn, shape) | blocked, disk(FLOOR_GAP_M))) & ~blocked
    near = distance_transform_edt(~raster(p, mn, shape)) * RES <= LEASH_M
    return floor, blocked, near, mn


def through_region(blocked: np.ndarray):
    """The walkable region (body radius respected) of a block that touches all four edges, or None. Largest such region."""
    from scipy.ndimage import distance_transform_edt, label
    free = distance_transform_edt(np.pad(~blocked, 1, constant_values=True))[1:-1, 1:-1] * RES - RES / 2 >= BODY_R   # distance to the blocked cell's FACE; the edges are mirrors, not walls
    lab, n = label(free)
    best = None
    for k in range(1, n + 1):
        m = lab == k
        if m[0].any() and m[-1].any() and m[:, 0].any() and m[:, -1].any() and (best is None or m.sum() > best.sum()):
            best = m
    return best


def best_block(floor, blocked, near):
    """Largest rectangle (index ranges, half open) meeting FILL, EDGE_FREE, MIN_SIDE_M and the way-through rule. Candidates by area."""
    inside = (floor | blocked) & near
    walk = inside & ~blocked
    n0, n1 = inside.shape
    S = np.zeros((n0 + 1, n1 + 1)); S[1:, 1:] = inside.cumsum(0).cumsum(1)
    rowc = np.zeros((n0, n1 + 1)); rowc[:, 1:] = walk.cumsum(1)          # along j, per row i
    colc = np.zeros((n0 + 1, n1)); colc[1:, :] = walk.cumsum(0)          # along i, per column j
    step, ms = 2, int(np.ceil(MIN_SIDE_M / RES))
    js = np.arange(0, n1 + 1, step)
    J0, J1 = np.meshgrid(js, js, indexing="ij")
    okj = (J1 - J0) >= ms
    cands = []
    for i0 in range(0, n0 - ms + 1, step):
        for i1 in range(i0 + ms, n0 + 1, step):
            wj = (J1 - J0).clip(1)
            area = (i1 - i0) * wj
            fill = (S[i1][J1] - S[i0][J1] - S[i1][J0] + S[i0][J0]) / area
            e_lo = (rowc[i0][J1] - rowc[i0][J0]) / wj                     # edge row i0
            e_hi = (rowc[i1 - 1][J1] - rowc[i1 - 1][J0]) / wj             # edge row i1-1
            e_l = (colc[i1][J0.clip(max=n1 - 1)] - colc[i0][J0.clip(max=n1 - 1)]) / (i1 - i0)
            e_r = (colc[i1][(J1 - 1).clip(0)] - colc[i0][(J1 - 1).clip(0)]) / (i1 - i0)
            ok = okj & (fill >= FILL) & (np.minimum(np.minimum(e_lo, e_hi), np.minimum(e_l, e_r)) >= EDGE_FREE)
            for a, b in zip(*np.nonzero(ok)):
                cands.append((int(area[a, b]), i0, i1, int(js[a]), int(js[b])))
    cands.sort(reverse=True)
    for tried, (area, i0, i1, j0, j1) in enumerate(cands[:400]):
        reg = through_region(blocked[i0:i1, j0:j1])
        if reg is not None:
            return {"area_cells": area, "i": (i0, i1), "j": (j0, j1), "region": reg, "candidates": len(cands), "rank": tried}
    return None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--world", required=True)
    ap.add_argument("--env", type=int, default=0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--public", default="viewer/public")
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    world = json.loads(Path(a.world).read_text())
    env = world["envs"][a.env]
    bundle = Path(a.public) / env["bundle"]
    scene = json.loads((bundle / "scene.json").read_text())
    M = np.array(env["matrix"], float)

    head, props, rows = read_ply(bundle / "scene.ply")
    xyz = rows[:, [props.index("x"), props.index("y"), props.index("z")]].astype(np.float64)
    opac = 1.0 / (1.0 + np.exp(-rows[:, props.index("opacity")].astype(np.float64)))
    Wp = xyz @ M[:3, :3].T + M[:3, 3]                                    # splat centres, door-world metres
    floor_xz = Wp[(np.abs(Wp[:, 1]) <= FLOOR_BAND_M) & (opac >= FLOOR_OPACITY)][:, [0, 2]]

    solid, org, cell = load_grid(bundle, scene)
    idx = np.argwhere(solid)
    Wc = (org + (idx + 0.5) * cell) @ M[:3, :3].T + M[:3, 3]             # solid cell centres, door-world metres
    col = (Wc[:, 1] >= STEP_FRAC * EYE_M) & (Wc[:, 1] <= EYE_M + BODY_R)
    block_xz = Wc[col][:, [0, 2]]
    block_half = 0.5 * cell * env["metres_per_unit"] * np.sqrt(2)
    path_xz = np.array(env["filmed_path_xz"], float)

    best = None
    for deg in THETAS:
        th = np.radians(deg)
        floor, blocked, near, mn = maps_at(th, floor_xz, block_xz, path_xz, block_half)
        b = best_block(floor, blocked, near)
        print(f"theta {deg:2d}: " + ("none" if b is None else f"area {b['area_cells'] * RES * RES:.1f} m2 ({b['candidates']} candidates, rank {b['rank']})"), flush=True)
        if b is not None and (best is None or b["area_cells"] > best[0]["area_cells"]):
            best = (b, th, floor, blocked, near, mn)
    if best is None:
        raise SystemExit("REFUSED: no block meets the rule (fill, free edges, a way through)")
    b, th, floor, blocked, near, mn = best
    (i0, i1), (j0, j1) = b["i"], b["j"]
    corner = mn + np.array([i0, j0]) * RES
    Lx, Lz = (i1 - i0) * RES, (j1 - j0) * RES

    # bundle -> block frame: turn by theta about +Y, then move the block's corner to the origin. A rotation: nothing is mirrored here.
    C = np.eye(4); C[:3, :3] = rot_y(th); C[:3, 3] = [-corner[0], 0, -corner[1]]
    C = C @ M
    P = xyz @ C[:3, :3].T + C[:3, 3]
    keep = (P[:, 0] >= 0) & (P[:, 0] <= Lx) & (P[:, 2] >= 0) & (P[:, 2] <= Lz) & (P[:, 1] >= Y_KEEP[0]) & (P[:, 1] <= Y_KEEP[1])
    new_head = head.decode().replace(f"element vertex {len(rows)}", f"element vertex {int(keep.sum())}").encode()
    with open(out / "cell.ply", "wb") as f:
        f.write(new_head); rows[keep].astype("<f4").tofile(f)

    Pc = (org + (idx + 0.5) * cell) @ C[:3, :3].T + C[:3, 3]
    inb = (Pc[:, 0] >= 0) & (Pc[:, 0] <= Lx) & (Pc[:, 2] >= 0) & (Pc[:, 2] <= Lz)
    g2 = np.zeros(solid.shape, bool); g2[tuple(idx[inb].T)] = True
    (out / "collision_cell.bin").write_bytes(np.packbits(g2.reshape(-1), bitorder="little").tobytes())

    # start: the point of the way-through region furthest from anything solid, among points within 1 m of a filmed camera
    from scipy.ndimage import distance_transform_edt
    reg = b["region"]
    clear = distance_transform_edt(~blocked[i0:i1, j0:j1]) * RES
    ei, ej = np.meshgrid(np.arange(i1 - i0), np.arange(j1 - j0), indexing="ij")
    edge = np.minimum(np.minimum(ei, i1 - i0 - 1 - ei), np.minimum(ej, j1 - j0 - 1 - ej)) * RES     # not in a corner: start well inside the block
    score = np.where(reg & near[i0:i1, j0:j1], np.minimum(clear, edge), -1.0)
    pc = (path_xz @ rot_y(th)[np.ix_([0, 2], [0, 2])].T - corner)
    pin = pc[(pc[:, 0] > 0) & (pc[:, 0] < Lx) & (pc[:, 1] > 0) & (pc[:, 1] < Lz)]
    if len(pin):
        ii, jj = np.meshgrid(np.arange(i1 - i0), np.arange(j1 - j0), indexing="ij")
        cen = np.stack([(ii + 0.5) * RES, (jj + 0.5) * RES], -1)
        d = np.min(np.linalg.norm(cen[:, :, None, :] - pin[None, None, ::4, :], axis=-1), axis=-1)
        score = np.where(d <= 1.0, score, -1.0)
    si, sj = np.unravel_index(np.argmax(score), score.shape)
    start = [float((si + 0.5) * RES), float((sj + 0.5) * RES)]
    # first look: the direction in which the walker can go furthest in a straight line through the mirrored copies
    tri = lambda t, L: L - np.abs(np.mod(t, 2 * L) - L)                    # fold a coordinate into [0, L]
    best_dir = (0.0, 0.0)
    for k in range(32):
        ang = 2 * np.pi * k / 32; dx, dz = np.cos(ang), np.sin(ang); free = 0.0
        while free < 40.0:
            u, w = tri(start[0] + dx * free, Lx), tri(start[1] + dz * free, Lz)
            if clear[min(int(u / RES), i1 - i0 - 1), min(int(w / RES), j1 - j0 - 1)] < BODY_R:
                break
            free += RES
        if free > best_dir[0]:
            best_dir = (free, float(np.arctan2(-dx, -dz)))

    # for the page's own checks: where the way through meets each edge, and a straight line free from edge to edge (if one exists)
    def mid_run(mask):
        runs, k0 = [], None
        for k, m in enumerate(list(mask) + [False]):
            if m and k0 is None: k0 = k
            if not m and k0 is not None: runs.append((k - k0, k0, k)); k0 = None
        n, a0, a1 = max(runs)
        return float((a0 + a1) / 2 * RES), float(n * RES)
    edge_mid = {"x0": mid_run(reg[0])[0], "x1": mid_run(reg[-1])[0], "z0": mid_run(reg[:, 0])[0], "z1": mid_run(reg[:, -1])[0]}
    free_line = None
    for axis, full in (("x", reg.all(0)), ("z", reg.all(1))):                 # "x": a line along x at constant z, free for the whole block
        if full.any():
            at, width = mid_run(full)
            if free_line is None or width > free_line["width_m"]:
                free_line = {"axis": axis, "at": at, "width_m": width}
    meta = {
        "kind": "maze-world", "name": out.name, "made_by": "tools/maze_cell.py", "units": "metres (an estimate, as the door world)",
        "altered": "one block of a recording, repeated with every second copy mirrored; the walls at the block's edges are cut away",
        "source_world": str(a.world), "bundle": env["bundle"], "label": env["label"], "provenance": env["provenance"],
        "raster": env["raster"], "focal_train_px": env["focal_train_px"], "floor": env["floor"],
        "eye_height_units": env["eye_height_units"], "metres_per_unit": env["metres_per_unit"],
        "eye_m": world["eye_m"], "body_radius_m": world["body_radius_m"], "step_frac": world["step_frac"],
        "size_m": [Lx, Lz], "theta_deg": float(np.degrees(th)), "matrix": C.tolist(), "start": start, "start_yaw": best_dir[1], "start_free_run_m": best_dir[0], "edge_mid": edge_mid, "free_line": free_line,
        "ply": "cell.ply", "splats_room": int(len(rows)), "splats_block": int(keep.sum()),
        "collision": {**env["collision"], "file": "collision_cell.bin", "n_solid_room": int(len(idx)), "n_solid": int(inb.sum())},
        "rule": {"fill": FILL, "edge_free": EDGE_FREE, "min_side_m": MIN_SIDE_M, "leash_m": LEASH_M, "res_m": RES, "y_keep_m": Y_KEEP,
                 "fill_got": float(((floor | blocked) & near)[i0:i1, j0:j1].mean()), "candidates": b["candidates"], "rank": b["rank"],
                 "way_through_share": float(reg.mean()), "blocked_share": float(blocked[i0:i1, j0:j1].mean())},
    }
    (out / "maze.json").write_text(json.dumps(meta, indent=1))

    # picture: the whole room in the turned frame, the block drawn on it, the way through in green
    from PIL import Image, ImageDraw
    Z = 6
    img = np.full(floor.shape + (3,), 235, np.uint8)
    img[floor] = (205, 205, 205); img[~near & floor] = (225, 215, 215); img[blocked] = (60, 60, 60)
    sub = img[i0:i1, j0:j1]; sub[reg] = (150, 215, 150)
    im = Image.fromarray(img.transpose(1, 0, 2)).resize((floor.shape[0] * Z, floor.shape[1] * Z), Image.NEAREST)
    dr = ImageDraw.Draw(im)
    for x, z in (path_xz @ rot_y(th)[np.ix_([0, 2], [0, 2])].T - mn) / RES * Z:
        dr.ellipse([x - 1.5, z - 1.5, x + 1.5, z + 1.5], fill=(235, 170, 0))
    dr.rectangle([i0 * Z, j0 * Z, i1 * Z, j1 * Z], outline=(220, 0, 60), width=3)
    sx, sz = (i0 + si + 0.5) * Z, (j0 + sj + 0.5) * Z
    dr.ellipse([sx - 6, sz - 6, sx + 6, sz + 6], outline=(0, 90, 220), width=3)
    dr.text((6, 4), f"{out.name}: red = the block ({Lx:.1f} x {Lz:.1f} m), green = walkable way through, dark = blocked, grey = floor seen, yellow = filmed cameras, blue = start", fill=(200, 0, 0))
    im.save(out / "topdown.png")
    print(json.dumps({k: meta[k] for k in ("size_m", "theta_deg", "start", "start_yaw", "start_free_run_m", "splats_room", "splats_block", "rule")}, indent=1))


if __name__ == "__main__":
    main()
