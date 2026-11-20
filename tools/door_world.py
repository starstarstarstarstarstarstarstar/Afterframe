"""Impossible-door world file: two viewer bundles joined by one doorway (feasibility sprint, 2026-11-19).

    python -I tools/door_world.py --spec runs/door/door1/spec.json --out runs/door/door1

Reads two bundles (scene.json + collision.bin, nothing else), finds in each a straight clear corridor on the walking plane,
stands a door at one end of it and the player's start at the other, and writes `world.json` (read by viewer/door.html) and
`topdown_<id>.png` (one picture per place: blocked cells, filmed path, corridor, door; LOOK at it before trusting the door).

Nothing here touches a splat: the door is placed from the collision grid and the cameras alone. What it assumes is written
into world.json under each place's "assumptions":
  * the floor plane (the bundle's own ground, or a plane given in the spec with its source file);
  * the scale: each place is scaled so that the median filmed camera height above its floor is EYE_M metres. A phone clip
    carries no metric scale, so "metres" in the door world are an ESTIMATE.

World frame of the door page: +Y up, the door's floor point at the origin, door plane z = 0, opening along x.
Place 0 (entry) lives at z > 0 (its corridor runs to +z), place 1 (exit) at z < 0. Both are given in that one frame; the page
may draw the second place somewhere else (its own offset) and move the player there when the door is crossed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

import numpy as np

EYE_M = 1.6            # assumed height of the filming hand above the floor, metres (the scale estimate rests on this)
DOOR_W, DOOR_H = 0.9, 2.0   # the opening, metres
BODY_R = 0.20          # the walker's radius, metres
STEP_FRAC = 0.35       # as the main viewer: things lower than this share of the eye height are stepped over
CORRIDOR_M = 2.2       # door to start
RES = 0.05             # top-down map cell, metres
NEAR_PATH_M = 0.6      # the door and the start must lie this close to a filmed camera position (seen from above)
VIEW_NEAR_M = 1.0      # a camera this close counts as having filmed the view from a point
N_DIRS = 48
LEASH_M = 2.5          # the walker may not go further than this from the nearest filmed camera position (seen from above)
W_START_VIEW, W_DOOR_VIEW = 1.0, 0.25   # the first view of the door weighs most: it is what the player sees on arrival


def load_grid(bundle: Path, scene: dict) -> tuple[np.ndarray, np.ndarray, float]:
    col = scene["collision"]
    shape = tuple(col["shape"])
    bits = np.unpackbits(np.frombuffer((bundle / col["file"]).read_bytes(), np.uint8), bitorder="little")[: int(np.prod(shape))]
    return bits.reshape(shape).astype(bool), np.array(col["origin"], float), float(col["cell"])


def read_ply_points(path: Path):
    """Centres and opacity (0..1) of a 3DGS .ply (binary little-endian, float properties only)."""
    with open(path, "rb") as f:
        head = b""
        while not head.endswith(b"end_header\n"):
            head += f.readline()
        lines = head.decode().splitlines()
        n = int(next(l for l in lines if l.startswith("element vertex")).split()[-1])
        props = [l.split()[-1] for l in lines if l.startswith("property float")]
        a = np.fromfile(f, dtype="<f4", count=n * len(props)).reshape(n, len(props))
    xyz = a[:, [props.index("x"), props.index("y"), props.index("z")]].astype(np.float64)
    return xyz, 1.0 / (1.0 + np.exp(-a[:, props.index("opacity")].astype(np.float64)))


def fit_floor(points: np.ndarray, cams: np.ndarray, up: np.ndarray, seed: int = 0, iters: int = 4000, tol_frac: float = 0.003,
              max_tilt_deg: float = 25.0, substantial: float = 0.3) -> dict:
    """The LOWEST substantial plane below the cameras whose normal is within `max_tilt_deg` of `up`.
    RANSAC over the points lying lower than every camera (inlier distance `tol_frac` of the cameras' extent); of the planes
    holding at least `substantial` of the best plane's inliers, the one furthest below the cameras; then least squares on its
    inliers. "Largest plane" was tried first and failed its known answer: on the owner's apartment it found the layer of table
    tops and worktops 0.9 units above the floor (the best-filmed layer, not the floor).
    Returns normal (pointing up), offset (normal . X = offset), inliers, share (inliers among the points below the cameras)."""
    up = up / np.linalg.norm(up)
    below = points[points @ up < (cams @ up).min()]
    if len(below) < 100:
        raise SystemExit("floor fit: fewer than 100 points lie below the cameras")
    rng = np.random.default_rng(seed)
    if len(below) > 200_000:
        below = below[rng.choice(len(below), 200_000, replace=False)]
    tol = tol_frac * np.linalg.norm(cams.max(0) - cams.min(0))
    cm = cams.mean(0)
    cands = []
    for _ in range(iters):
        a, b, c = below[rng.choice(len(below), 3, replace=False)]
        n = np.cross(b - a, c - a)
        ln = np.linalg.norm(n)
        if ln < 1e-12:
            continue
        n /= ln
        if n @ up < 0:
            n = -n
        if n @ up < np.cos(np.radians(max_tilt_deg)):
            continue
        d = float(a @ n)
        cands.append((int((np.abs(below @ n - d) < tol).sum()), float(cm @ n - d), n, d))
    if not cands:
        raise SystemExit("floor fit: no plane within the tilt limit")
    top = max(c[0] for c in cands)
    _, _, n, d = max((c for c in cands if c[0] >= substantial * top), key=lambda c: c[1])
    inl = below[np.abs(below @ n - d) < tol]
    cen = inl.mean(0)
    w = np.linalg.svd(inl - cen, full_matrices=False)[2][-1]
    w = w if w @ up > 0 else -w
    return {"normal": w, "offset": float(cen @ w), "inliers": int(len(inl)), "share": float(len(inl) / len(below)), "tol": float(tol)}


def floor_of(scene: dict, spec_env: dict, bundle: Path | None = None) -> dict:
    """Floor plane as (unit normal pointing up, offset) with normal . X = offset on the floor.
    spec floor: {normal, offset, source} = given; "fit" = fitted here from the bundle's own well-seen splats (fit_floor)."""
    f = spec_env.get("floor")
    if f == "fit":
        xyz, opa = read_ply_points(bundle / "scene.ply")
        nv = np.frombuffer((bundle / "support.bin").read_bytes(), np.uint8)[: len(xyz)]
        cams = np.array([c["c2w"] for c in scene["cameras"]], float)[:, :3, 3]
        r = fit_floor(xyz[(opa > 0.5) & (nv >= 3)], cams, np.array(scene["up"], float))
        return {"normal": r["normal"], "offset": r["offset"],
                "source": f"fitted here: lowest substantial plane below the cameras through the bundle's well-seen splats ({r['inliers']} inliers, {r['share']:.0%} of the points below the cameras, within {r['tol']:.3f} units)"}
    if f:
        n = np.array(f["normal"], float)
        n /= np.linalg.norm(n)
        return {"normal": n, "offset": float(f["offset"]), "source": f["source"]}
    if scene.get("ground_height") is None:
        raise SystemExit("bundle has no ground_height and the spec gives no floor: no walking plane")
    n = np.array(scene["up"], float)
    n /= np.linalg.norm(n)
    return {"normal": n, "offset": float(scene["ground_height"]), "source": "scene.json ground_height along up"}


def basis(n: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    a = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 0, 1.0])
    e1 = a - n * (a @ n)
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(n, e1)


def blocked_map(solid_xyz: np.ndarray, cell_units: float, floor: dict, eye_units: float, scale: float, e1, e2, pad_m=3.0):
    """Top-down map in metres. A map cell is blocked when a solid grid cell stands in the walker's column above it."""
    n, d = floor["normal"], floor["offset"]
    h = solid_xyz @ n - d
    lo, hi = STEP_FRAC * eye_units, eye_units + BODY_R / scale
    col = solid_xyz[(h >= lo) & (h <= hi)]
    uv = np.stack([col @ e1, col @ e2], 1) * scale
    allu = np.stack([solid_xyz @ e1, solid_xyz @ e2], 1) * scale
    mn, mx = allu.min(0) - pad_m, allu.max(0) + pad_m
    shape = np.ceil((mx - mn) / RES).astype(int) + 1
    blocked = np.zeros(shape, bool)
    half = 0.5 * cell_units * scale * np.sqrt(2)           # a grid cell seen from above, at worst its half diagonal
    r = int(np.ceil(half / RES))
    ij = np.floor((uv - mn) / RES).astype(int)
    for di in range(-r, r + 1):
        for dj in range(-r, r + 1):
            if (di * di + dj * dj) * RES * RES <= (half + RES) ** 2:
                k = ij + [di, dj]
                ok = (k >= 0).all(1) & (k < shape).all(1)
                blocked[k[ok, 0], k[ok, 1]] = True
    return blocked, mn


def distance_map(blocked: np.ndarray) -> np.ndarray:
    from scipy.ndimage import distance_transform_edt
    return distance_transform_edt(~blocked) * RES


def filmed_angle(tree, look_uv, pts, d):
    """For each point: the smallest angle (degrees) between direction d and the look direction of a camera filmed within
    VIEW_NEAR_M of it, seen from above. 180 where no camera is that near."""
    out = np.full(len(pts), 180.0)
    for i, idx in enumerate(tree.query_ball_point(pts, VIEW_NEAR_M)):
        if idx:
            out[i] = np.degrees(np.arccos(np.clip(look_uv[idx] @ d, -1, 1))).min()
    return out


def place_door(blocked, mn, path_uv, content_uv, look_uv=None, corridor=CORRIDOR_M, need=None):
    """Door point p and unit direction n (door -> start) in map metres, by one rule:
    among door points within NEAR_PATH_M of the filmed path whose corridor to the start (also near the path) keeps `need` metres
    clear of every blocked cell, take the largest
        (clearance, capped at 1 m) + 0.3 cos(angle between n and the way to the content)
        + W_START_VIEW cos(a_start) + W_DOOR_VIEW cos(a_door)      [only when the cameras' look directions are given]
    a_start = how far the view from the start towards the door is from a direction some camera near the start really looked;
    a_door  = the same for the view on stepping out of the door into the place. Both are returned, in degrees."""
    need = need if need is not None else DOOR_W / 2
    dist = distance_map(blocked)
    from scipy.spatial import cKDTree
    tree = cKDTree(path_uv)
    shape = np.array(blocked.shape)
    ii, jj = np.meshgrid(np.arange(0, shape[0], 2), np.arange(0, shape[1], 2), indexing="ij")
    cand = np.stack([ii.ravel(), jj.ravel()], 1) * RES + mn
    cand = cand[tree.query(cand)[0] <= NEAR_PATH_M]
    ts = np.linspace(0, corridor, int(corridor / RES) + 1)
    best = None
    for a in np.arange(N_DIRS) * 2 * np.pi / N_DIRS:
        n = np.array([np.cos(a), np.sin(a)])
        start = cand + corridor * n
        ok = tree.query(start)[0] <= NEAR_PATH_M
        if not ok.any():
            continue
        c = cand[ok]
        pts = c[:, None, :] + ts[None, :, None] * n[None, None, :]
        k = np.floor((pts - mn) / RES).astype(int)
        inside = (k >= 0).all(2) & (k < shape).all(2)
        kk = np.clip(k, 0, shape - 1)
        clear = np.where(inside, dist[kk[..., 0], kk[..., 1]], 0.0).min(1)
        to_c = content_uv - c
        to_c /= np.maximum(np.linalg.norm(to_c, axis=1, keepdims=True), 1e-9)
        score = np.minimum(clear, 1.0) + 0.3 * (to_c @ n)
        score[clear < need] = -np.inf
        a_s = a_d = None
        if look_uv is not None:
            live = np.isfinite(score)
            a_s, a_d = np.full(len(c), 180.0), np.full(len(c), 180.0)
            if live.any():
                a_s[live] = filmed_angle(tree, look_uv, c[live] + corridor * n, -n)
                a_d[live] = filmed_angle(tree, look_uv, c[live], n)
                score = score + W_START_VIEW * np.cos(np.radians(a_s)) + W_DOOR_VIEW * np.cos(np.radians(a_d))
        i = int(np.argmax(score))
        if np.isfinite(score[i]) and (best is None or score[i] > best[0]):
            best = (float(score[i]), c[i].copy(), n.copy(), float(clear[i]), None if a_s is None else float(a_s[i]), None if a_d is None else float(a_d[i]))
    if best is None:
        raise SystemExit(f"no corridor of {corridor} m with {need} m clearance near the filmed path")
    return {"score": best[0], "door_uv": best[1], "n_uv": best[2], "clearance_m": best[3], "start_view_off_filmed_deg": best[4], "door_view_off_filmed_deg": best[5]}


def world_matrix(c: np.ndarray, up: np.ndarray, n: np.ndarray, scale: float, entry: bool) -> np.ndarray:
    """bundle -> door world: X_world = scale * R (X - c); up -> +Y; the corridor direction n -> +Z (entry) or -Z (exit)."""
    ez = n if entry else -n
    ex = np.cross(up, ez)
    R = np.stack([ex, up, ez])
    M = np.eye(4)
    M[:3, :3] = scale * R
    M[:3, 3] = -scale * R @ c
    return M


def filmed_path_xz(M: np.ndarray, cams: np.ndarray, step_m: float = 0.15) -> list:
    """The filmed camera positions in the door world, seen from above ([x, z], metres), thinned to one per `step_m`."""
    w = (M[:3, :3] @ cams.T).T + M[:3, 3]
    keep = [0]
    for i in range(1, len(w)):
        if np.hypot(*(w[i, [0, 2]] - w[keep[-1], [0, 2]])) >= step_m:
            keep.append(i)
    return np.round(w[keep][:, [0, 2]], 3).tolist()


def topdown_png(path: Path, blocked, mn, path_uv, door_uv, n_uv, start_uv, title: str):
    from PIL import Image, ImageDraw
    k = 4
    im = Image.fromarray(np.where(blocked.T[::-1], 60, 235).astype(np.uint8)).convert("RGB").resize((blocked.shape[0] * k, blocked.shape[1] * k), Image.NEAREST)
    dr = ImageDraw.Draw(im)
    H = im.size[1]
    px = lambda uv: ((uv[0] - mn[0]) / RES * k, H - (uv[1] - mn[1]) / RES * k)
    for q in path_uv[:: max(1, len(path_uv) // 400)]:
        x, y = px(q)
        dr.ellipse([x - 1.5, y - 1.5, x + 1.5, y + 1.5], fill=(230, 170, 0))
    t = np.array([-n_uv[1], n_uv[0]])
    a, b = px(door_uv - t * DOOR_W / 2), px(door_uv + t * DOOR_W / 2)
    dr.line([px(door_uv), px(start_uv)], fill=(0, 140, 255), width=2)
    dr.line([a, b], fill=(220, 0, 160), width=5)
    x, y = px(start_uv)
    dr.ellipse([x - 5, y - 5, x + 5, y + 5], outline=(0, 140, 255), width=2)
    dr.text((6, 4), title + "   dark = blocked for the walker, yellow = filmed cameras, magenta = door, blue = corridor to the start", fill=(200, 0, 0))
    im.save(path)


def build_env(spec_env: dict, public: Path, entry: bool, out: Path) -> dict:
    bundle = public / spec_env["bundle"]
    scene_bytes = (bundle / "scene.json").read_bytes()
    scene = json.loads(scene_bytes)
    grid, origin, cell = load_grid(bundle, scene)
    floor = floor_of(scene, spec_env, bundle)
    n = floor["normal"]
    c2w = np.array([c["c2w"] for c in scene["cameras"]], float)
    cams, fwd = c2w[:, :3, 3], c2w[:, :3, 2]            # colmap convention: the camera looks along its +z
    cam_h = cams @ n - floor["offset"]
    eye_units = float(np.median(cam_h))
    scale = EYE_M / eye_units
    e1, e2 = basis(n)
    solid = origin + (np.argwhere(grid) + 0.5) * cell
    blocked, mn = blocked_map(solid, cell, floor, eye_units, scale, e1, e2)
    path_uv = np.stack([cams @ e1, cams @ e2], 1) * scale
    content_uv = np.stack([solid @ e1, solid @ e2], 1).mean(0) * scale
    look_uv = np.stack([fwd @ e1, fwd @ e2], 1)
    look_uv /= np.maximum(np.linalg.norm(look_uv, axis=1, keepdims=True), 1e-9)
    pd = place_door(blocked, mn, path_uv, content_uv, look_uv)
    door_uv, n_uv = pd["door_uv"], pd["n_uv"]
    start_uv = door_uv + CORRIDOR_M * n_uv
    to3 = lambda uv: (uv[0] * e1 + uv[1] * e2) / scale + n * floor["offset"]
    door_floor = to3(door_uv)
    n3 = n_uv[0] * e1 + n_uv[1] * e2
    M = world_matrix(door_floor, n, n3, scale, entry)
    topdown_png(out / f"topdown_{spec_env['id']}.png", blocked, mn, path_uv, door_uv, n_uv, start_uv, f"{spec_env['id']}: {spec_env['bundle']}")
    return {
        "id": spec_env["id"], "bundle": spec_env["bundle"], "label": spec_env["label"],
        "provenance": {**spec_env["provenance"], "bundle_scene_json_sha256": hashlib.sha256(scene_bytes).hexdigest()[:16],
                       "cameras": len(cams), "splats": scene["splats"], "constructed_surfaces": scene.get("constructed") or []},
        "raster": scene.get("raster") or "classic", "focal_train_px": float(scene["K"][1][1]),
        "floor": {"normal": n.tolist(), "offset": floor["offset"], "source": floor["source"]},
        "eye_height_units": eye_units, "metres_per_unit": scale,
        "camera_height_units_min_max": [float(cam_h.min()), float(cam_h.max())],
        "door": {"floor_point": door_floor.tolist(), "into_place": n3.tolist(), "clearance_m": pd["clearance_m"], "score": pd["score"],
                 "start_view_off_filmed_deg": pd["start_view_off_filmed_deg"], "door_view_off_filmed_deg": pd["door_view_off_filmed_deg"]},
        "start_world": (M @ np.append(to3(start_uv), 1.0))[:3].tolist(),
        "filmed_path_xz": filmed_path_xz(M, cams),
        "matrix": M.tolist(),
        "collision": scene["collision"],
        "assumptions": [f"floor: {floor['source']}",
                        f"scale: median filmed camera height {eye_units:.3f} units taken as {EYE_M} m ({scale:.4f} m per unit); an estimate"],
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--public", default=str(Path(__file__).resolve().parents[1] / "viewer" / "public"))
    a = ap.parse_args(argv)
    spec = json.loads(Path(a.spec).read_text())
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if len(spec["envs"]) != 2:
        raise SystemExit("exactly two places")
    envs = [build_env(e, Path(a.public), i == 0, out) for i, e in enumerate(spec["envs"])]
    world = {"kind": "door-world", "name": spec["name"], "made": time.strftime("%F %T %Z"),
             "units": f"metres, ESTIMATED: each place is scaled so its filmed eye height is {EYE_M} m",
             "eye_m": EYE_M, "body_radius_m": BODY_R, "leash_m": LEASH_M, "step_frac": STEP_FRAC, "corridor_m": CORRIDOR_M,
             "door": {"width_m": DOOR_W, "height_m": DOOR_H,
                      "synthetic": "the door frame and the closed-door panel are drawn by the page; they are not part of either recording"},
             "envs": envs}
    (out / "world.json").write_text(json.dumps(world, indent=1))
    for e in envs:
        print(f"{e['id']}: {e['bundle']}  eye {e['eye_height_units']:.3f} units -> {e['metres_per_unit']:.4f} m/unit  corridor clearance {e['door']['clearance_m']:.2f} m  views off a filmed direction: from the start {e['door']['start_view_off_filmed_deg']:.0f} deg, out of the door {e['door']['door_view_off_filmed_deg']:.0f} deg  start {np.round(e['start_world'], 3).tolist()}")
    print("wrote", out / "world.json")


if __name__ == "__main__":
    main()
