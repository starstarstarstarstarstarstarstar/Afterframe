"""Round 3 of the viewer (step 53): "up", the ground and the eye height from evidence.

A phone clip carries no gravity reading here, so "up" is an ESTIMATE; the scene file says which rule made it
(`up_source`) and how sure it is (`up_strength`). Conventions: COLMAP, c2w, camera x right, y DOWN, z forward, so a
camera's own up axis is -c2w[:3, 1].

Three candidates, each returns (unit vector, strength) or None when it has no answer:
  U1  mean of the cameras' up axes (the old rule). strength = length of that mean (1 = all agree, ~0 = they cancel).
  U2  normal of the plane fitted to the camera centres (a hand carries a phone at a near-constant height), sign from U1.
      strength = 1 - s3/s2 (s = singular values of the centred centres; 1 = perfectly flat). None when the centres lie
      on a line (s2 < LINE_RATIO * s1): a plane through a line is not defined.
  U3  normal of the largest flat patch of SOLID cells below the cameras (the floor), by RANSAC then least squares,
      sign from U1. strength = share of the below-camera solid cells that lie on that patch.

SELECTION RULE (written from the M1-M6 table in tests/test_export_upright.py, BEFORE any real bundle was run; the
table is in docs/VIEWER.md "Round 3: up and ground"):
  1. U3 when its strength >= U3_MIN_STRENGTH and the patch holds >= U3_MIN_CELLS cells;
  2. else U2 when its strength >= U2_MIN_STRENGTH;
  3. else U1, and `up_strength` is U1's own (weak) figure.
  A walk is only offered when the ground is found (Part B below); weak "up" with no ground = fly mode.
All thresholds are PLACEHOLDERS chosen on the made-up captures (listed in the doc), never tuned on garden or aloe.
Known limit (case M6, a ramp): gravity is not recoverable from a clip that is only ever filmed on a tilted floor; the
rule then answers the walking surface's normal (what a walk needs), which misses gravity by the ramp angle."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

LINE_RATIO = 0.05          # U2: s2 < 5% of s1 = the centres are on a line, no plane
U3_MIN_STRENGTH = 0.50     # U3: flat patch share of the below-camera solid cells; table: 0.74-0.95 on M1-M6 (set from it, before any real bundle)
U3_MIN_CELLS = 200         # U3: ... and at least this many cells
U2_MIN_STRENGTH = 0.90     # U2: 1 - s3/s2; table: 0.97-1.00 on the flat captures M2-M6
U3_MAX_ANGLE_DEG = 50.0    # U3: ignore planes whose normal is further than this from U1 (walls)
U3_TOL_CELLS = 1.5         # U3: a cell is on the plane within this many cell sizes
U3_ITERS = 1000
U3_MAX_SAMPLE = 30000      # RANSAC counts inliers on at most this many cells (refit uses all)
COLUMN_RADIUS_CELLS = 2.0  # B: "straight below a camera" = within this many cells horizontally
LAYER_BIN_CELLS = 2.0      # B: heights are binned this wide; a layer = 3 adjacent bins
MIN_CAM_SHARE = 0.5        # B: the ground layer must lie below at least this share of the cameras


def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


def angle_deg(a, b):
    return float(np.degrees(np.arccos(np.clip(np.dot(_unit(a), _unit(b)), -1, 1))))


def cam_ups(c2w):
    return -np.asarray(c2w, float)[:, :3, 1]


def u1(c2w):
    m = cam_ups(c2w).mean(0)
    n = float(np.linalg.norm(m))
    return (m / n if n > 0 else m), n


def u2(c2w, ref):
    cen = np.asarray(c2w, float)[:, :3, 3]
    if len(cen) < 3:
        return None
    s = np.linalg.svd(cen - cen.mean(0), compute_uv=False)
    if s[0] <= 0 or s[1] < LINE_RATIO * s[0]:
        return None
    vt = np.linalg.svd(cen - cen.mean(0))[2]
    n = vt[2]
    if np.dot(n, ref) < 0:
        n = -n
    return n, float(1.0 - s[2] / s[1])


def _below_cells(grid, origin, cell, cam_centres, ref):
    ii = np.argwhere(grid)
    if len(ii) == 0:
        return np.zeros((0, 3))
    pos = np.asarray(origin) + (ii + 0.5) * cell
    cam_h = float((np.asarray(cam_centres) @ ref).mean())
    return pos[pos @ ref < cam_h]


def u3(grid, origin, cell, cam_centres, ref, seed=0):
    """Returns (normal, strength, n_cells) or None."""
    ref = _unit(ref)
    pts = _below_cells(grid, origin, cell, cam_centres, ref)
    if len(pts) < 50:
        return None
    rng = np.random.default_rng(seed)
    sub = pts if len(pts) <= U3_MAX_SAMPLE else pts[rng.choice(len(pts), U3_MAX_SAMPLE, replace=False)]
    tol = U3_TOL_CELLS * cell
    cos_max = np.cos(np.radians(U3_MAX_ANGLE_DEG))
    best, best_n = None, 0
    for _ in range(U3_ITERS):
        t = pts[rng.integers(0, len(pts), 3)]
        n = np.cross(t[1] - t[0], t[2] - t[0])
        ln = np.linalg.norm(n)
        if ln < 1e-9:
            continue
        n /= ln
        if np.dot(n, ref) < 0:
            n = -n
        if np.dot(n, ref) < cos_max:
            continue
        k = int((np.abs((sub - t[0]) @ n) <= tol).sum())
        if k > best_n:
            best, best_n = (n, t[0]), k
    if best is None:
        return None
    n, p0 = best
    for _ in range(3):  # least squares on the inliers
        inl = np.abs((pts - p0) @ n) <= tol
        if inl.sum() < 3:
            return None
        c = pts[inl].mean(0)
        n2 = np.linalg.svd(pts[inl] - c)[2][2]
        n = n2 if np.dot(n2, ref) >= 0 else -n2
        p0 = c
    inl = np.abs((pts - p0) @ n) <= tol
    return n, float(inl.sum() / len(pts)), int(inl.sum())


def candidates(c2w, grid=None, origin=None, cell=None):
    """All three candidates; each is None or dict(up, strength, [cells])."""
    a, s1 = u1(c2w)
    out = {"U1": {"up": a, "strength": s1}}
    r2 = u2(c2w, a)
    out["U2"] = None if r2 is None else {"up": r2[0], "strength": r2[1]}
    r3 = None
    if grid is not None:
        r3 = u3(grid, origin, cell, np.asarray(c2w, float)[:, :3, 3], a)
    out["U3"] = None if r3 is None else {"up": r3[0], "strength": r3[1], "cells": r3[2]}
    return out


def select_up(cands):
    c3, c2, c1 = cands.get("U3"), cands.get("U2"), cands["U1"]
    if c3 and c3["strength"] >= U3_MIN_STRENGTH and c3["cells"] >= U3_MIN_CELLS:
        return "U3", c3
    if c2 and c2["strength"] >= U2_MIN_STRENGTH:
        return "U2", c2
    return "U1", c1


def find_ground(grid, origin, cell, up, cam_centres, spacing):
    """Ground straight below the cameras. Returns dict(ground_found, ground_height, eye_height, cams_over_ground, reason).
    Heights are along `up`. Ground = the dominant layer of solid cells that lie within COLUMN_RADIUS_CELLS (horizontal)
    below some camera: the layer holding the most cells (a floor under the whole path outweighs a table under part of
    it, and a floor is what a person walks on; the table stays an obstacle for the collision test). The layer must lie
    below at least MIN_CAM_SHARE of the cameras. Eye height = median height of the cameras above that layer."""
    up = _unit(up)
    cam = np.asarray(cam_centres, float)
    res = {"ground_found": False, "ground_height": None, "eye_height": None, "cams_over_ground": 0.0, "plane_in_grid": False, "reason": ""}
    ii = np.argwhere(grid)
    if len(ii) == 0 or len(cam) == 0:
        res["reason"] = "no solid cells in the model"
        return res
    pos = np.asarray(origin) + (ii + 0.5) * cell
    h = pos @ up
    hor = pos - np.outer(h, up)
    cam_h = cam @ up
    cam_hor = cam - np.outer(cam_h, up)
    r = COLUMN_RADIUS_CELLS * cell
    used = np.zeros(len(pos), bool)
    per_cell_cams = []
    for s in range(0, len(pos), 20000):
        d = np.linalg.norm(hor[s:s + 20000, None, :] - cam_hor[None], axis=-1)
        m = (d <= r) & (h[s:s + 20000, None] < cam_h[None] - 0.5 * cell)
        used[s:s + 20000] = m.any(1)
        per_cell_cams.append(m)
    m_all = np.concatenate(per_cell_cams, 0)  # [n_cells, n_cams]
    if not used.any():
        res["reason"] = "no solid cells below the cameras"
        return res
    hu = h[used]
    w = LAYER_BIN_CELLS * cell
    bins = np.floor((hu - hu.min()) / w).astype(int)
    cnt = np.bincount(bins)
    win = np.convolve(cnt, np.ones(3), mode="same")
    k = int(np.argmax(win))
    lo = hu.min() + (k - 1) * w
    hi = hu.min() + (k + 2) * w
    sel = used & (h >= lo) & (h < hi)
    ground = float(np.median(h[sel]))
    over = m_all[sel].any(0)                      # cameras with a layer cell straight below
    share = float(over.mean())
    res["cams_over_ground"] = share
    if share < MIN_CAM_SHARE:
        res["reason"] = f"the dominant surface lies below only {100 * share:.0f}% of the path cameras (need {100 * MIN_CAM_SHARE:.0f}%)"
        return res
    eye = float(np.median(cam_h - ground))
    # the eye plane must fall inside the collision grid's own height range
    corners = np.array([[x, y, z] for x in (0, grid.shape[0]) for y in (0, grid.shape[1]) for z in (0, grid.shape[2])], float)
    ch = (np.asarray(origin) + corners * cell) @ up
    if eye <= 0:
        res["reason"] = "the cameras are not above the surface found"
        return res
    res.update(ground_found=True, ground_height=ground, eye_height=eye, plane_in_grid=bool(ch.min() <= ground + eye <= ch.max()))
    if not res["plane_in_grid"]:
        res["reason"] = "the eye plane lies outside the collision grid"
    return res


def derive(c2w, grid, origin, cell, spacing):
    """Every scene-file field this step owns, from the cameras and the occupancy grid."""
    c2w = np.asarray(c2w, float)
    cands = candidates(c2w, grid, origin, cell)
    src, ch = select_up(cands)
    up = ch["up"]
    g = find_ground(grid, origin, cell, up, c2w[:, :3, 3], spacing)
    out = {
        "up": [float(x) for x in up],
        "up_source": src,
        "up_strength": float(ch["strength"]),
        "up_note": {"U1": "mean of the cameras' up axes (-y_cam); level-capture assumption",
                    "U2": "normal of the plane fitted to the camera centres",
                    "U3": "normal of the largest flat patch of solid cells below the cameras (the floor)"}[src]
                   + "; an ESTIMATE, a phone clip carries no gravity reading",
        "up_candidates": {k: (None if v is None else {"up": [float(x) for x in v["up"]], "strength": float(v["strength"]),
                                                      "angle_to_chosen_deg": angle_deg(v["up"], up)})
                          for k, v in cands.items()},
        "ground_found": bool(g["ground_found"]),
        "ground_height": g["ground_height"],
        "eye_height": g["eye_height"],
        "cams_over_ground": g["cams_over_ground"],
        "plane_in_grid": g["plane_in_grid"],
        "walk": bool(g["ground_found"] and g["plane_in_grid"]),
        "walk_reason": "ok" if (g["ground_found"] and g["plane_in_grid"]) else g["reason"],
    }
    return out


def load_bundle(d):
    from afterframe.export import collision as C
    d = Path(d)
    meta = json.loads((d / "scene.json").read_text())
    col = meta["collision"]
    grid = C.unpack_grid((d / col["file"]).read_bytes(), col["shape"])
    c2w = np.array([c["c2w"] for c in meta["cameras"]], float)
    return meta, c2w, grid, np.array(col["origin"], float), float(col["cell"])


def main(argv=None):
    ap = argparse.ArgumentParser(description="Re-derive up / ground / eye height / walk of a bundle from its cameras and collision.bin")
    ap.add_argument("bundle", help="bundle folder (scene.json + collision.bin)")
    ap.add_argument("--write", action="store_true", help="write the new fields into scene.json (first run keeps scene.json.pre53)")
    a = ap.parse_args(argv)
    d = Path(a.bundle)
    meta, c2w, grid, origin, cell = load_bundle(d)
    new = derive(c2w, grid, origin, cell, meta["median_spacing"])
    bak = d / "scene.json.pre53"
    prev = json.loads(bak.read_text()) if bak.exists() else meta   # "old" = the scene file before this step ever wrote it
    old = {k: prev.get(k) for k in ("up", "ground_height", "eye_height")}
    print(json.dumps({"old": old, "new": {k: new[k] for k in ("up", "up_source", "up_strength", "ground_found", "ground_height",
                                                             "eye_height", "cams_over_ground", "plane_in_grid", "walk", "walk_reason")},
                      "angle_old_new_deg": angle_deg(old["up"], new["up"]), "candidates": new["up_candidates"],
                      "median_spacing": meta["median_spacing"]}, indent=1))
    if a.write:
        bak = d / "scene.json.pre53"
        if not bak.exists():
            bak.write_text((d / "scene.json").read_text())
        meta.update(new)
        (d / "scene.json").write_text(json.dumps(meta))
        print("wrote", d / "scene.json")


if __name__ == "__main__":
    main()
