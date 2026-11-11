import json

import numpy as np
import pytest

from afterframe.study import questions as Q


def rot(axis, deg):
    a = np.asarray(axis, float)
    a /= np.linalg.norm(a)
    t = np.radians(deg)
    k = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + np.sin(t) * k + (1 - np.cos(t)) * k @ k


def floor_cameras(n=40, seed=0):
    """World z up... use OpenCV-style: world y DOWN. Cameras on a floor (y=0 plane), looking along +z/+x."""
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        yaw = rng.uniform(0, 2 * np.pi)
        # camera axes: z forward in floor plane, y down (0,1,0), x = y cross z
        z = np.array([np.sin(yaw), 0, np.cos(yaw)])
        y = np.array([0, 1.0, 0])
        x = np.cross(y, z)
        c = np.eye(4)
        c[:3, :3] = np.stack([x, y, z], 1)
        c[:3, 3] = [rng.uniform(-10, 10), 0, rng.uniform(-10, 10)]
        out.append(c)
    return np.array(out)


def one(c2w, pos_b):
    up = -c2w[:3, 1]
    return Q.pointing_truth(c2w, np.asarray(pos_b, float), up)


def test_pointing_known_angles():
    c = np.eye(4)  # at origin, facing +z, y down, x right
    assert one(c, [0, 0, 5]) == pytest.approx(0, abs=1e-9)
    assert one(c, [5, 0, 0]) == pytest.approx(90, abs=1e-9)       # to the right
    assert abs(one(c, [0, 0, -5])) == pytest.approx(180, abs=1e-9)  # behind
    assert one(c, [-5, 0, 0]) == pytest.approx(-90, abs=1e-9)     # left
    assert one(c, [5, 0, 5]) == pytest.approx(45, abs=1e-9)
    assert one(c, [0, -3, 5]) == pytest.approx(0, abs=1e-9)       # height ignored (up is -y)


def test_facing_flip_turns_truth_by_180():  # control
    c2w = floor_cameras()
    up = -c2w[:, :3, 1].mean(0)
    for i in range(5):
        flip = c2w[i].copy()
        flip[:3, :3] = rot([0, 1, 0], 180) @ flip[:3, :3]
        t0 = Q.pointing_truth(c2w[i], c2w[i + 5, :3, 3], up)
        t1 = Q.pointing_truth(flip, c2w[i + 5, :3, 3], up)
        assert abs(((t1 - t0) % 360) - 180) < 1e-6


def test_rigid_motion_invariance():
    c2w = floor_cameras()
    lists = dict(filmed=["f1"], never_filmed=["n1"], other_place=["o1"])
    base = Q.generate("pl", [f"i{k}" for k in range(len(c2w))], c2w, 5, **lists)
    R = rot([1, 2, 3], 77)
    T = np.eye(4)
    T[:3, :3], T[:3, 3] = R, [5, -3, 9]
    moved = Q.generate("pl", [f"i{k}" for k in range(len(c2w))], T @ c2w, 5, **lists)
    a = [q for q in base["questions"] if q["kind"] == "pointing"]
    b = [q for q in moved["questions"] if q["kind"] == "pointing"]
    assert len(a) == 4 and [q["shown"] for q in a] == [q["shown"] for q in b]
    for x, y in zip(a, b):
        d = abs((x["truth"] - y["truth"] + 180) % 360 - 180)
        assert d < 1e-6


def test_seed_controls_questions():  # control
    c2w = floor_cameras()
    n = [f"i{k}" for k in range(len(c2w))]
    g = lambda s: Q.generate("pl", n, c2w, s)
    assert g(1) == g(1)
    assert [q["id"] for q in g(1)["questions"]] == [q["id"] for q in g(2)["questions"]]  # ids are rule-based
    assert [q["shown"] for q in g(1)["questions"]] != [q["shown"] for q in g(2)["questions"]]


def test_rules_independent_recomputation():
    c2w = floor_cameras(60, seed=3)
    names = [f"i{k}" for k in range(60)]
    pos = c2w[:, :3, 3]
    # independent spacing: median nearest-neighbour distance by brute force
    nn = [min(np.linalg.norm(pos[i] - pos[j]) for j in range(60) if j != i) for i in range(60)]
    sp = float(np.median(nn))
    idx = {n: i for i, n in enumerate(names)}
    for seed in range(8):
        res = Q.generate("pl", names, c2w, seed)
        used = set()
        for q in res["questions"]:
            ids = [idx[s] for s in q["shown"]] if q["kind"] != "recognition" else []
            if q["kind"] == "pointing":
                a, b = ids
                assert np.hypot(*(pos[a] - pos[b])[[0, 2]]) >= 3 * sp - 1e-9   # floor is x-z
                assert not used & {a, b}
                used |= {a, b}
            if q["kind"] == "map":
                assert len(ids) == 5
                for i in ids:
                    for j in ids:
                        if i < j:
                            assert np.linalg.norm(pos[i] - pos[j]) >= 2 * sp - 1e-9
            if q["kind"] == "distance":
                r, x, y = ids
                dx, dy = np.linalg.norm(pos[x] - pos[r]), np.linalg.norm(pos[y] - pos[r])
                assert max(dx, dy) / min(dx, dy) >= 1.25 - 1e-12
                assert q["truth"] == names[x if dx > dy else y]
        kinds = [q["kind"] for q in res["questions"]]
        assert kinds.count("pointing") == 4 and kinds.count("map") == 1 and kinds.count("distance") == 4


def test_vertical_facing_cameras_skipped():
    c2w = floor_cameras(40)
    down = set(range(8))
    for i in down:  # pitch these straight down: their facing is undefined on the ground plane
        c2w[i, :3, :3] = rot(c2w[i, :3, 0], 90) @ c2w[i, :3, :3]
    names = [f"i{k}" for k in range(40)]
    for seed in range(10):
        res = Q.generate("pl", names, c2w, seed)
        a_names = {q["shown"][0] for q in res["questions"] if q["kind"] == "pointing"}
        assert a_names and not a_names & {names[i] for i in down}


def test_too_few_cameras_omitted_not_padded():
    c2w = floor_cameras(11)
    res = Q.generate("pl", [f"i{k}" for k in range(11)], c2w, 0, filmed=["a"], other_place=["b"])
    assert {q["kind"] for q in res["questions"]} == {"recognition"}
    assert {o["kind"] for o in res["omissions"]} >= {"pointing", "map", "distance"}


def test_recognition_truth_and_public_view_hides_truth():
    c2w = floor_cameras()
    res = Q.generate("pl", [f"i{k}" for k in range(40)], c2w, 0,
                     filmed=[f"f{i}" for i in range(6)], never_filmed=[f"n{i}" for i in range(6)],
                     other_place=[f"o{i}" for i in range(2)])
    rec = [q for q in res["questions"] if q["kind"] == "recognition"]
    assert len(rec) == 4 + 4 + 2
    for q in rec:
        want = "no" if q["shown"][0].startswith("o") else "yes"
        assert q["truth"]["answer"] == want
    assert any(o["kind"] == "recognition:other" for o in res["omissions"])
    for q in res["questions"]:
        pub = Q.public_view(q)
        assert "truth" not in pub and "category" not in json.dumps(pub)
        assert set(pub) == {"id", "kind", "place", "shown", "prompt"}
