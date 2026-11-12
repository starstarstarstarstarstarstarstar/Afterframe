"""Step 53: "up", ground and eye height on MADE-UP captures with a known answer.
Pass line for "up": 5 degrees (fixed in the brief, not moved). `pytest -s tests/test_export_upright.py` prints the M1-M6 table."""
import numpy as np
import pytest

from afterframe.export import upright as U

PASS_DEG = 5.0
CELL = 0.1
H_CAM = 1.6          # camera height above the floor
RNG_SEED = 7


def world_rotation(seed=3):
    """A rotation that is NOT axis aligned: local z (gravity up) maps to a slanted world vector."""
    rng = np.random.default_rng(seed)
    q, _ = np.linalg.qr(rng.normal(size=(3, 3)))
    if np.linalg.det(q) < 0:
        q[:, 0] *= -1
    return q


def cam_pose(centre_local, heading_local, pitch_deg, roll_deg=0.0):
    """Local frame: x, y horizontal, z up. Looking `pitch_deg` DOWN. Returns c2w (4x4) in local axes, COLMAP convention."""
    h = np.array([heading_local[0], heading_local[1], 0.0]); h /= np.linalg.norm(h)
    g = np.array([0.0, 0.0, 1.0])
    p, r = np.radians(pitch_deg), np.radians(roll_deg)
    f = np.cos(p) * h - np.sin(p) * g
    u = np.sin(p) * h + np.cos(p) * g
    right = np.cross(f, u)
    u = u * np.cos(r) + right * np.sin(r)
    right = np.cross(f, u)
    c2w = np.eye(4)
    c2w[:3, 0], c2w[:3, 1], c2w[:3, 2], c2w[:3, 3] = right, -u, f, centre_local
    return c2w


def capture(kind, seed=RNG_SEED):
    """Returns (c2w [N,4,4] in WORLD axes, true_up (world), floor_normal (world), local->world R, floor plane fn (local pts -> z))."""
    rng = np.random.default_rng(seed)
    R = world_rotation()
    tilt = 0.0
    if kind == "M1":   # level walk along a gentle curve
        t = np.linspace(-4, 4, 120); cen = np.c_[t, 0.6 * np.sin(t / 2.5), np.full_like(t, H_CAM)]
        head = np.gradient(cen[:, :2], axis=0); pitch = np.zeros(len(t)); roll = np.zeros(len(t))
    elif kind in ("M2", "M5", "M3"):
        a = np.linspace(0, 2 * np.pi, 120, endpoint=False) if kind != "M3" else np.linspace(0, 2 * np.pi / 3, 60)
        cen = np.c_[2.5 * np.cos(a), 2.5 * np.sin(a), np.full_like(a, H_CAM)]
        head = -cen[:, :2]; pitch = np.full(len(a), 40.0)
        roll = rng.uniform(-10, 10, len(a)) if kind == "M5" else np.zeros(len(a))
    elif kind == "M4":  # straight walk looking 30 degrees down
        t = np.linspace(-4, 4, 100); cen = np.c_[t, np.zeros_like(t), np.full_like(t, H_CAM)]
        head = np.c_[np.ones_like(t), np.zeros_like(t)]; pitch = np.full(len(t), 30.0); roll = np.zeros(len(t))
    elif kind == "M6":  # walk up a 10 degree ramp, phone held level (cameras' up = gravity), floor = the ramp
        tilt = np.tan(np.radians(10.0))
        t = np.linspace(-4, 4, 120); cen = np.c_[t, 0.4 * np.sin(t), H_CAM + t * tilt]
        head = np.gradient(cen[:, :2], axis=0); pitch = np.zeros(len(t)); roll = np.zeros(len(t))
    else:
        raise ValueError(kind)
    cen = cen + rng.normal(0, 0.01, cen.shape)
    loc = np.array([cam_pose(c, h, p, r) for c, h, p, r in zip(cen, head, pitch, roll)])
    w = np.zeros_like(loc)
    w[:, :3, :3] = R @ loc[:, :3, :3]
    w[:, :3, 3] = cen @ R.T
    w[:, 3, 3] = 1
    g = R @ np.array([0.0, 0.0, 1.0])
    fn = R @ np.array([-tilt, 0.0, 1.0]); fn /= np.linalg.norm(fn)
    return w, g, fn, R, tilt


def surfaces(tilt, rng, floor_dropout=0.15, table=True, wall=True, floor=True):
    """Local-frame surface points: floor z = x*tilt over [-6,6]^2, a wall at x=-5.5 (3 high), a 1x1 table 0.7 high at (1,1)."""
    pts = []
    step = 0.05
    if floor:
        xs = np.arange(-6, 6, step); X, Y = np.meshgrid(xs, xs); P = np.c_[X.ravel(), Y.ravel(), X.ravel() * tilt]
        pts.append(P[rng.random(len(P)) > floor_dropout])
    if wall:
        ys = np.arange(-6, 6, step); zs = np.arange(0, 3, step); Y, Z = np.meshgrid(ys, zs)
        pts.append(np.c_[np.full(Y.size, -5.5), Y.ravel(), Z.ravel()])
    if table:
        xs = np.arange(0.5, 1.5, step); X, Y = np.meshgrid(xs, xs)
        pts.append(np.c_[X.ravel(), Y.ravel(), np.full(X.size, 0.7)])
    return np.vstack(pts)


def voxelise(pts_world, cell=CELL):
    lo = pts_world.min(0) - 2 * cell
    hi = pts_world.max(0) + 2 * cell
    shape = tuple(int(x) for x in np.ceil((hi - lo) / cell))
    grid = np.zeros(shape, bool)
    idx = np.floor((pts_world - lo) / cell).astype(int)
    grid[idx[:, 0], idx[:, 1], idx[:, 2]] = True
    return grid, lo


def make_grid(kind, tilt, R, rng, **kw):
    pts = surfaces(tilt, rng, **kw) @ R.T
    return voxelise(pts)


def run_case(kind):
    c2w, g, fn, R, tilt = capture(kind)
    grid, org = make_grid(kind, tilt, R, np.random.default_rng(RNG_SEED + 1))
    cands = U.candidates(c2w, grid, org, CELL)
    errs = {k: (None if v is None else U.angle_deg(v["up"], g)) for k, v in cands.items()}
    errs_floor = {k: (None if v is None else U.angle_deg(v["up"], fn)) for k, v in cands.items()}
    src, ch = U.select_up(cands)
    return {"kind": kind, "cands": cands, "err": errs, "err_floor": errs_floor, "src": src, "err_sel": U.angle_deg(ch["up"], g)}


CASES = ["M1", "M2", "M3", "M4", "M5", "M6"]


def table():
    rows = [run_case(k) for k in CASES]
    f = lambda e: "none" if e is None else f"{e:5.1f}"
    s = lambda v: "  -  " if v is None else f"{v['strength']:.2f}"
    out = ["case | U1 err  str | U2 err  str | U3 err  str | (err vs FLOOR normal U1 U2 U3) | selected  err"]
    for r in rows:
        c, e, ef = r["cands"], r["err"], r["err_floor"]
        out.append(f"{r['kind']}   | {f(e['U1'])} {s(c['U1'])} | {f(e['U2'])} {s(c['U2'])} | {f(e['U3'])} {s(c['U3'])} | "
                   f"{f(ef['U1'])} {f(ef['U2'])} {f(ef['U3'])} | {r['src']}  {r['err_sel']:5.1f}")
    return rows, "\n".join(out)


def test_print_table():
    rows, txt = table()
    print("\n" + txt)
    assert len(rows) == 6


def test_selected_rule_within_line_except_known_limit():
    rows, _ = table()
    miss = {r["kind"]: r["err_sel"] for r in rows if r["err_sel"] > PASS_DEG}
    # M6 (ramp) is the one case the rule is allowed to miss: its floor IS tilted, see the module docstring
    assert set(miss) <= {"M6"}, miss


def test_m4_u2_has_no_answer():
    r = run_case("M4")
    assert r["cands"]["U2"] is None


def test_u1_wrong_on_partial_orbit():
    r = run_case("M3")
    assert r["err"]["U1"] > PASS_DEG   # the old rule really does fail here


# ---------------- Part B: ground on made-up occupancy grids ----------------
def level_path(n=60, height=1.5):
    t = np.linspace(-3, 3, n)
    return np.c_[t, 0.5 * np.sin(t), np.full_like(t, height)]


def to_world(pts, R):
    return pts @ R.T


def ground_case(floor=True, table=False, table_half=False, height=1.5, floor_z=0.0):
    R = world_rotation(5)
    rng = np.random.default_rng(1)
    cen = level_path(height=height)
    parts = []
    if floor:
        xs = np.arange(-6, 6, 0.05); X, Y = np.meshgrid(xs, xs)
        parts.append(np.c_[X.ravel(), Y.ravel(), np.full(X.size, floor_z)])
    if table:   # 1.2 x 1.2, 0.7 above the floor, under the first half of the path only (x < 0)
        xs = np.arange(-3, -1.8, 0.05); X, Y = np.meshgrid(xs, xs - 0.6)
        parts.append(np.c_[X.ravel(), Y.ravel(), np.full(X.size, floor_z + 0.7)])
    if not parts:
        parts.append(np.array([[5.0, 5.0, 5.0 + height]]))  # something solid, but ABOVE the cameras
        parts.append(np.array([[5.0, 5.2, 5.0 + height]]))
    pts = np.vstack(parts) @ R.T
    grid, org = voxelise(pts)
    up = R @ np.array([0, 0, 1.0])
    return U.find_ground(grid, org, CELL, up, cen @ R.T, 0.1), floor_z, height


def test_floor_below_level_path():
    g, fz, h = ground_case(floor=True, height=1.5)
    assert g["ground_found"]
    # world height along up = local z (R is a rotation): floor at 0, cameras at 1.5 -> eye height 1.5
    assert abs(g["eye_height"] - 1.5) <= CELL, g
    assert abs(g["ground_height"] - 0.0) <= CELL, g


def test_no_solid_below_is_not_found():
    g, *_ = ground_case(floor=False)
    assert not g["ground_found"] and g["reason"]


def test_table_under_half_floor_under_all_picks_floor():
    g, *_ = ground_case(floor=True, table=True)
    # floor (z=0) under every camera outweighs a table (z=0.7) under half: ground stays the floor, eye 1.5
    assert g["ground_found"]
    assert abs(g["ground_height"] - 0.0) <= CELL, g
    assert abs(g["eye_height"] - 1.5) <= CELL, g


def test_table_only_under_half_is_not_found():
    g, *_ = ground_case(floor=False, table=True)
    assert not g["ground_found"], g   # the table lies under ~20% of the cameras, below the 50% line


def test_eye_plane_outside_grid_is_refused():
    R = np.eye(3)   # axis-aligned up, so the grid's own height range is the floor's thickness
    cen = level_path(height=1.5)
    xs = np.arange(-6, 6, 0.05); X, Y = np.meshgrid(xs, xs)
    floor = np.c_[X.ravel(), Y.ravel(), np.zeros(X.size)] @ R.T
    grid, org = voxelise(floor)   # a flat grid: it has no height above the floor at all
    up = R @ np.array([0, 0, 1.0])
    g = U.find_ground(grid, org, CELL, up, cen @ R.T, 0.1)
    assert g["ground_found"] and not g["plane_in_grid"] and "outside" in g["reason"], g   # floor found, but no walk


@pytest.mark.parametrize("kind", CASES)
def test_derive_has_fields(kind):
    c2w, g, fn, R, tilt = capture(kind)
    grid, org = make_grid(kind, tilt, R, np.random.default_rng(2))
    d = U.derive(c2w, grid, org, CELL, 0.07)
    for k in ("up", "up_source", "up_strength", "ground_found", "ground_height", "eye_height", "walk", "walk_reason"):
        assert k in d
    assert d["up_source"] in ("U1", "U2", "U3")
