"""Question generator. Every question comes from a fixed seeded rule applied to camera positions and
photo names only; nobody picks them. Cameras are camera-to-world matrices in the OpenCV convention
(+z forward, +y down). Truth lives in the question dict under "truth"; `public_view` drops it."""
from __future__ import annotations

import json
import zlib
from pathlib import Path

import numpy as np

# Constants a later app step must not re-type.
MIN_CAMERAS = 12
POINTING_PER_PLACE = 4
POINT_MIN_SPACINGS = 3.0       # B at least this many camera spacings (ground plane) from A
POINT_MIN_OFF_UP_DEG = 20.0    # A's forward direction at least this far from the up axis
MAP_POINTS = 5
MAP_MIN_SPACINGS = 2.0         # map photos pairwise at least this far apart (3-D)
DISTANCE_PER_PLACE = 4
DISTANCE_MIN_RATIO = 1.25
RECOG_PER_LIST = 4
PRIVATE_KEYS = ("truth",)


def _rng(seed: int, place: str, tag: str) -> np.random.Generator:
    return np.random.default_rng([int(seed), zlib.crc32(place.encode()), zlib.crc32(tag.encode())])


def ground_frame(c2w: np.ndarray):
    """up (unit, minus the mean camera +y axis), positions (n,3), forward axes (n,3), spacing."""
    c2w = np.asarray(c2w, float)
    pos, fwd = c2w[:, :3, 3], c2w[:, :3, 2]
    up = -c2w[:, :3, 1].mean(0)
    up /= np.linalg.norm(up)
    d = np.linalg.norm(pos[:, None] - pos[None], axis=-1)
    np.fill_diagonal(d, np.inf)
    return up, pos, fwd, float(np.median(d.min(1)))


def ground_basis(up: np.ndarray):
    """Orthonormal (e1, e2) in the ground plane with e1 x e2 = up (top-down view from above)."""
    t = np.array([1.0, 0, 0]) if abs(up[0]) < 0.9 else np.array([0, 1.0, 0])
    e1 = t - (t @ up) * up
    e1 /= np.linalg.norm(e1)
    return e1, np.cross(up, e1)


def pointing_truth(c2w_a: np.ndarray, pos_b: np.ndarray, up: np.ndarray) -> float:
    """Signed angle in (-180, 180], positive to the right, from A's facing to the direction A -> B, both
    projected onto the ground plane. right = forward x up (camera x = y_down x z_forward)."""
    flat = lambda v: v - (v @ up) * up
    f = flat(c2w_a[:3, 2])
    d = flat(np.asarray(pos_b, float) - c2w_a[:3, 3])
    right = np.cross(f / np.linalg.norm(f), up)
    ang = np.degrees(np.arctan2(d @ right, d @ f / np.linalg.norm(f)))
    return 180.0 if ang == -180.0 else float(ang)


def _q(place, kind, idx, shown, truth, prompt):
    return {"id": f"{place}:{kind}:{idx}", "kind": kind, "place": place, "shown": list(shown),
            "prompt": prompt, "truth": truth}


def _pointing(place, names, pos, c2w, up, sp, rng):
    flat = lambda v: v - (v @ up)[..., None] * up
    gd = np.linalg.norm(flat(pos[:, None] - pos[None]), axis=-1)
    elig = [i for i in range(len(names)) if abs(c2w[i, :3, 2] @ up) <= np.cos(np.radians(POINT_MIN_OFF_UP_DEG))]
    used, out = set(), []
    for a in rng.permutation(elig):
        if len(out) == POINTING_PER_PLACE:
            break
        if a in used:
            continue
        bs = [b for b in range(len(names)) if b not in used and b != a and gd[a, b] >= POINT_MIN_SPACINGS * sp]
        if not bs:
            continue
        b = int(rng.choice(bs))
        used |= {int(a), b}
        out.append(_q(place, "pointing", len(out), [names[a], names[b]],
                      pointing_truth(c2w[a], pos[b], up),
                      "You stand where photo A was taken, facing its way. Point to where photo B was taken."))
    return out


def _map(place, names, pos, sp, rng):
    for _ in range(200):
        pick = []
        for i in rng.permutation(len(names)):
            if all(np.linalg.norm(pos[i] - pos[j]) >= MAP_MIN_SPACINGS * sp for j in pick):
                pick.append(int(i))
            if len(pick) == MAP_POINTS:
                return [_q(place, "map", 0, [names[i] for i in pick], {"xyz": pos[pick].tolist()},
                           "Place these five photo locations on the blank top-down canvas.")]
    return []


def _distance(place, names, pos, rng):
    out, seen = [], set()
    for _ in range(5000):
        if len(out) == DISTANCE_PER_PLACE:
            break
        r, x, y = (int(i) for i in rng.choice(len(names), 3, replace=False))
        dx, dy = np.linalg.norm(pos[x] - pos[r]), np.linalg.norm(pos[y] - pos[r])
        if max(dx, dy) < DISTANCE_MIN_RATIO * min(dx, dy) or (r, x, y) in seen or (r, y, x) in seen:
            continue
        seen.add((r, x, y))
        out.append(_q(place, "distance", len(out), [names[r], names[x], names[y]],
                      names[x] if dx > dy else names[y],
                      "Which is farther from the first photo's location: the second photo's or the third's?"))
    return out


def generate(place, names, c2w, seed, filmed=(), never_filmed=(), other_place=()) -> dict:
    """{"questions": [...with truth...], "omissions": [{"kind", "reason"|"asked"/"got"}...]}."""
    names = list(names)
    c2w = np.asarray(c2w, float)
    if len(names) != len(c2w):
        raise ValueError("names and c2w differ in length")
    qs, om = [], []
    if len(names) < MIN_CAMERAS:
        for k in ("pointing", "map", "distance"):
            om.append({"kind": k, "reason": f"{len(names)} cameras, fewer than {MIN_CAMERAS}"})
    else:
        up, pos, _, sp = ground_frame(c2w)
        for kind, fn in (("pointing", lambda r: _pointing(place, names, pos, c2w, up, sp, r)),
                         ("map", lambda r: _map(place, names, pos, sp, r)),
                         ("distance", lambda r: _distance(place, names, pos, r))):
            got = fn(_rng(seed, place, kind))
            want = {"pointing": POINTING_PER_PLACE, "map": 1, "distance": DISTANCE_PER_PLACE}[kind]
            if kind == "map":
                got = [dict(q, truth={**q["truth"], "up": up.tolist()}) for q in got]
            if len(got) < want:
                om.append({"kind": kind, "asked": want, "got": len(got),
                           "reason": "no item satisfying the rule" if not got else "rule allowed fewer"})
            qs += got
    rr = _rng(seed, place, "recognition")
    items = []
    for cat, lst, ans in (("filmed", filmed, "yes"), ("never_filmed", never_filmed, "yes"), ("other", other_place, "no")):
        lst = list(lst)
        pick = [lst[i] for i in rr.permutation(len(lst))[:RECOG_PER_LIST]]
        if len(pick) < RECOG_PER_LIST:
            om.append({"kind": f"recognition:{cat}", "asked": RECOG_PER_LIST, "got": len(pick), "reason": "list too short"})
        items += [(p, cat, ans) for p in pick]
    for k, i in enumerate(rr.permutation(len(items))):
        p, cat, ans = items[i]
        qs.append(_q(place, "recognition", k, [p], {"answer": ans, "category": cat},
                     "Is this photo from the place you just explored?"))
    return {"questions": qs, "omissions": om}


def public_view(q: dict) -> dict:
    """What the participant's page may receive: no truth, no category."""
    return {k: v for k, v in q.items() if k not in PRIVATE_KEYS}


def main(argv=None):
    import argparse
    from afterframe.ingest.colmap_scene import load_colmap_scene
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    sc = load_colmap_scene(a.scene, images=a.images)
    c2w = np.linalg.inv(np.asarray(sc.w2c, float))
    place = Path(a.scene).name
    res = generate(place, list(sc.names), c2w, a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "questions.json").write_text(json.dumps(res, indent=1))
    _plot(out / "pointing_demo.png", c2w, list(sc.names), res["questions"])
    for q in res["questions"]:
        if q["kind"] == "pointing":
            print(q["id"], q["shown"], f"truth {q['truth']:+.1f} deg")
    print("omissions", res["omissions"])


def _plot(path, c2w, names, questions, size=900):
    import cv2
    up, pos, fwd, sp = ground_frame(c2w)
    e1, e2 = ground_basis(up)
    xy = np.stack([pos @ e1, pos @ e2], 1)
    lo, hi = xy.min(0), xy.max(0)
    sc = (size - 120) / max(hi - lo)
    px = lambda p: (int(60 + (p[0] - lo[0]) * sc), int(size - 60 - (p[1] - lo[1]) * sc))  # y up on screen
    img = np.full((size, size, 3), 255, np.uint8)
    for p in xy:
        cv2.circle(img, px(p), 3, (180, 180, 180), -1)
    idx = {n: i for i, n in enumerate(names)}
    cols = [(0, 0, 200), (0, 140, 0), (200, 0, 0), (0, 130, 200)]
    k = 0
    for q in questions:
        if q["kind"] != "pointing":
            continue
        a, b = idx[q["shown"][0]], idx[q["shown"][1]]
        c = cols[k % 4]
        k += 1
        f = fwd[a] - (fwd[a] @ up) * up
        f2 = np.array([f @ e1, f @ e2])
        f2 /= np.linalg.norm(f2)
        pa, pb = px(xy[a]), px(xy[b])
        cv2.arrowedLine(img, pa, (int(pa[0] + 70 * f2[0]), int(pa[1] - 70 * f2[1])), c, 3, tipLength=0.3)
        cv2.line(img, pa, pb, c, 1, cv2.LINE_AA)
        cv2.circle(img, pa, 6, c, -1)
        cv2.circle(img, pb, 6, c, 2)
        cv2.putText(img, f"A{k}", (pa[0] + 8, pa[1] + 18), cv2.FONT_HERSHEY_SIMPLEX, 0.6, c, 2)
        cv2.putText(img, f"B{k}", (pb[0] + 8, pb[1] - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.6, c, 2)
        cv2.putText(img, f"{k}: truth {q['truth']:+.1f} deg", (20, 30 * k), cv2.FONT_HERSHEY_SIMPLEX, 0.7, c, 2)
    cv2.putText(img, "top-down, up toward viewer; arrow = A's facing; + = right of arrow", (20, size - 15),
                cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1)
    cv2.imwrite(str(path), img)


if __name__ == "__main__":
    main()
