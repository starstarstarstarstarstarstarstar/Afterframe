"""Teach saved views (guess layer, G6; run pq-20261114-guess DESIGN_G6.md). Everything made here is GENERATED: "plausible, unverified".

A view saved in the viewer (key P writes ?pose=x,y,z,yaw,pitch,w|f into the address) becomes a route of virtual cameras from a
filmed camera to that view. tools/guess_teach.sh renders each round's stations from the previous round's guess model, has the repair
model repaint them, and fine-tunes the guess model on the photos plus the repaints, so the saved view shows a cleaner picture in the
labelled guess layer. The filmed cameras are the faithful model F's config `train_names` and nothing else
(afterframe.guess.render_views.train_cameras): no held-out photo or pose is read. No truth exists at a saved view, so what is checked
is a proxy (how much a fresh repaint changes the model's own picture), pictures, and the damage against the photos at the filmed cameras.

    python -m afterframe.guess.teach check-views --views FILE                              (every line parses; no model needed)  [CPU]
    python -m afterframe.guess.teach start   --model F --start START --out TDIR/start_model.json                             [CPU]
    python -m afterframe.guess.teach plan    --model F --cam-depth F_CAM_DEPTH.json --bundle F_BUNDLE --views FILE --out TDIR/plan.json  [GPU]
    python -m afterframe.guess.teach cams    --plan TDIR/plan.json --round K --parent PARENT --out TDIR/round_K/cams.json    [CPU]
    python -m afterframe.guess.teach rounds  --run G --parent-run F              (prints the number of guess rounds in G's lineage)  [CPU]
    python -m afterframe.guess.teach check-render --plan TDIR/plan.json --model LABEL=RUN ... --out TDIR/check                [GPU]
    python -m afterframe.guess.teach check-repaired --list TDIR/check/difix_noref.tsv                                        [CPU]
    python -m afterframe.guess.teach damage  --faithful F --model LABEL=RUN ... --base LABEL --out TDIR/check/damage.json    [GPU]
    python -m afterframe.guess.teach report  --target-dir TDIR --out TDIR/result.json                                        [CPU]

Rule (fixed in DESIGN_G6.md section 2 before any picture existed):
  * pose text -> camera: the viewer's own formula (viewer/src/main.ts `ypr.basis`, `heading`, `apply`; camera.up = the scene's up;
    the viewer's world is the COLMAP world). A view with reliability r >= R_SKIP is not taught: the viewer shows the filmed picture there.
  * subject point T = position + look * D, D = median expected depth of F at the saved view over pixels with alpha >= 0.5 (256 x 144);
    under MIN_SUBJECT_ALPHA of such pixels: D = median D_i of the filmed cameras (flagged).
  * anchor = the filmed camera nearest to the saved position among those that have T inside their picture, in front, as long as it
    is at most ANCHOR_FAR times as far as the nearest filmed camera; otherwise the nearest filmed camera. The rule used is recorded.
    (No test on the anchor's own viewing direction: every station is aimed at T, so that direction enters no station; the distance
    bound keeps a misplaced T from sending the route across the room. DESIGN_G6.md amendment 1.)
  * route = straight segment anchor -> saved position; trained stations at f = j / (ROUNDS m), each aimed at T with no roll, the last
    one IS the saved view; m = clip(ceil(d / (ROUNDS * PER_SPACING * s)), M_LO, M_HI), s = median distance between consecutive
    filmed cameras; station j belongs to round ceil(j / m).
  * never trained, for checking: N_HELD route midpoints, and four "around" poses (AROUND_SIDE * D to each side aimed at T; turned
    AROUND_TURN_DEG in yaw, about the scene's up, left and right at the saved position).
  * a views file: one saved view per line; a comment line directly above a view is kept as that view's note (who saved it, or which
    rule made it) and is printed in the plan and the report.
The tool is meant for a model trained on every filmed camera (config test_names empty): it never reads a held-out pose, but it would
not notice a saved view typed in at one.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import shutil
import sys
import time
from pathlib import Path
from urllib.parse import unquote

import numpy as np

from afterframe.guess import proxy
from afterframe.guess.render_views import (ALPHA_MIN, DEPTH_SIZE, RENDER_SIZE, decode_problem, scale_K, scene_up, write_json,
                                           write_text)
from afterframe.guess.virtual_cams import free_space_ok

LABEL = "plausible, unverified"
ROUNDS = 3
ANCHOR_FAR = 2.0
PER_SPACING = 4.5
M_LO, M_HI = 2, 10
N_HELD = 5
AROUND_SIDE = 0.05
AROUND_TURN_DEG = 15.0
R_SKIP = 0.9
MIN_SUBJECT_ALPHA = 0.20
RULE = {"rounds": ROUNDS, "anchor": "the nearest filmed camera with the subject inside its picture, in front, if it is at most "
                                   "anchor_far times as far as the nearest filmed camera; else the nearest filmed camera",
        "anchor_far": ANCHOR_FAR,
        "per_spacing": PER_SPACING, "m_lo": M_LO, "m_hi": M_HI, "n_held": N_HELD,
        "around_side_of_depth": AROUND_SIDE, "around_turn_yaw_deg": AROUND_TURN_DEG, "r_skip": R_SKIP,
        "min_subject_alpha_share": MIN_SUBJECT_ALPHA, "depth_size": list(DEPTH_SIZE), "alpha_min": ALPHA_MIN}


# ---------------------------------------------------------------- the viewer's pose text

def _unit(v):
    v = np.asarray(v, float)
    n = float(np.linalg.norm(v))
    if not math.isfinite(n) or n < 1e-12:
        raise ValueError("a zero or non-finite direction")
    return v / n


def parse_pose(text):
    """`x,y,z,yaw,pitch[,w|f]`, or a whole viewer address holding pose=... (percent-encoded commas are fine).
    Refused: `snap,I` (standing on a filmed camera: nothing to teach), fewer than five numbers, a non-finite number."""
    t = str(text).strip()
    i = t.find("pose=")
    if i >= 0:
        t = unquote(t[i + 5:].split("&")[0].split("#")[0])
    a = [s.strip() for s in t.split(",")]
    if a and a[0] == "snap":
        raise ValueError("this view stands on a filmed camera (snap): there is nothing to teach")
    if len(a) < 5:
        raise ValueError(f"a saved view needs x,y,z,yaw,pitch; got {t!r}")
    try:
        v = [float(x) for x in a[:5]]
    except ValueError:
        raise ValueError(f"a saved view needs five numbers; got {t!r}") from None
    if not all(math.isfinite(x) for x in v):
        raise ValueError(f"a saved view needs five finite numbers; got {t!r}")
    mode = "w" if len(a) > 5 and a[5] == "w" else "f"
    return {"position": v[:3], "yaw": v[3], "pitch": v[4], "mode": mode, "text": pose_text(v[:3], v[3], v[4], mode)}


def pose_text(pos, yaw, pitch, mode="f"):
    """The text the viewer writes (four decimals)."""
    return ",".join([f"{float(x):.4f}" for x in pos] + [f"{float(yaw):.4f}", f"{float(pitch):.4f}", mode])


def read_views_file(path):
    """[(line number, text, note)] of a views file: one saved view per line; blank lines and lines starting with '#' are skipped.
    note = the comment line directly above the view (None when there is none): who saved it, or which rule made it."""
    out, note = [], None
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        s = line.strip()
        if not s:
            note = None
        elif s.startswith("#"):
            note = s.lstrip("#").strip() or None
        else:
            out.append((n, s, note))
            note = None
    return out


def check_views(entries):
    """Every entry parses as a saved view; raises ValueError naming the views-file line. Returns how many there are."""
    if not entries:
        raise ValueError("the views file holds no saved view")
    for e in entries:
        try:
            p = parse_pose(e[1])
            if abs(math.cos(p["pitch"])) < 1e-6:      # look = +-up whatever the scene's up is: the camera has no defined roll
                raise ValueError("looking straight along up: the camera has no defined roll")
        except ValueError as err:
            raise ValueError(f"views file line {e[0]}: {err}") from None
    return len(entries)


def viewer_basis(up):
    """viewer/src/main.ts ypr.basis(): right = the x axis (the z axis when up is within acos 0.9 of x) made orthogonal to up;
    fwd0 = up x right. Returns (right, fwd0)."""
    up = _unit(up)
    right = np.array([1.0, 0.0, 0.0])
    if abs(float(up @ right)) > 0.9:
        right = np.array([0.0, 0.0, 1.0])
    right = _unit(right - up * float(up @ right))
    return right, _unit(np.cross(up, right))


def look_dir(up, yaw, pitch):
    """The viewer's look direction for (yaw, pitch): heading = fwd0 cos(yaw) + right sin(yaw); f = heading cos(pitch) + up sin(pitch)."""
    up = _unit(up)
    right, fwd0 = viewer_basis(up)
    heading = fwd0 * math.cos(yaw) + right * math.sin(yaw)
    return _unit(heading * math.cos(pitch) + up * math.sin(pitch))


def yaw_pitch(up, look):
    """Inverse of look_dir (the viewer's ypr.sync())."""
    up, f = _unit(up), _unit(look)
    right, fwd0 = viewer_basis(up)
    pitch = math.asin(min(1.0, max(-1.0, float(f @ up))))
    h = f - up * float(f @ up)
    if float(np.linalg.norm(h)) < 1e-9:
        raise ValueError("looking straight along up: yaw is undefined")
    h = _unit(h)
    return math.atan2(float(h @ right), float(h @ fwd0)), pitch


def look_w2c(pos, z, up):
    """World-to-camera (OpenCV: x right, y down, z forward) of a camera at pos looking along z with no roll against up:
    x = z x up, y = z x x. This is three.js lookAt with camera.up = up, written in OpenCV axes."""
    z = _unit(z)
    x = np.cross(z, _unit(up))
    if float(np.linalg.norm(x)) < 1e-6:
        raise ValueError("looking straight along up: the camera has no defined roll")
    x = _unit(x)
    y = np.cross(z, x)
    c2w = np.eye(4)
    c2w[:3, 0], c2w[:3, 1], c2w[:3, 2], c2w[:3, 3] = x, y, z, np.asarray(pos, float)
    return np.linalg.inv(c2w)


def _rotate(v, axis, deg):
    """v turned by deg about axis (Rodrigues)."""
    v, k, a = np.asarray(v, float), _unit(axis), math.radians(deg)
    return v * math.cos(a) + np.cross(k, v) * math.sin(a) + k * float(k @ v) * (1 - math.cos(a))


# ---------------------------------------------------------------- anchor, route

def spacing_of(c2w):
    """Median distance between consecutive filmed cameras (list order = time order; clip borders do not move a median)."""
    c = np.asarray(c2w, float)[:, :3, 3]
    if len(c) < 2:
        raise ValueError("fewer than two filmed cameras")
    return float(np.median(np.linalg.norm(np.diff(c, axis=0), axis=1)))


def pick_anchor(pos, look, subject, c2w, K, wh):
    """The route's start camera. Rule "subject": the filmed camera nearest to pos among those that have the subject inside their
    picture, in front, when it is at most ANCHOR_FAR times as far as the nearest filmed camera. Otherwise the nearest filmed camera:
    rule "nearest-subject-far" (a camera has the subject, but too far away) or "nearest-no-subject" (none has it).
    c2w [N,4,4], K [N,3,3] for pictures of size wh. Returns {index, rule, distance, nearest_distance, subject_camera_distance,
    view_angle_deg, n_subject}; view_angle_deg (the anchor's viewing direction against `look`) is recorded only."""
    c2w, K = np.asarray(c2w, float), np.asarray(K, float)
    if c2w.ndim != 3 or len(c2w) == 0 or K.shape != (len(c2w), 3, 3):
        raise ValueError(f"pick_anchor needs c2w [N,4,4] and K [N,3,3]; got {c2w.shape} and {K.shape}")
    pos, look, subject = np.asarray(pos, float), _unit(look), np.asarray(subject, float)
    cen, dirs = c2w[:, :3, 3], c2w[:, :3, 2]
    ang = np.degrees(np.arccos(np.clip(dirs @ look, -1.0, 1.0)))
    dist = np.linalg.norm(cen - pos, axis=1)
    pc = np.einsum("nij,nj->ni", c2w[:, :3, :3].transpose(0, 2, 1), subject[None, :] - cen)   # the subject in each camera's axes
    z = pc[:, 2]
    with np.errstate(divide="ignore", invalid="ignore"):
        u = K[:, 0, 0] * pc[:, 0] / z + K[:, 0, 2]
        v = K[:, 1, 1] * pc[:, 1] / z + K[:, 1, 2]
    sees = (z > 0) & (u >= 0) & (u < wh[0]) & (v >= 0) & (v < wh[1])
    i = i_near = int(np.argmin(dist))
    idx = np.flatnonzero(sees)
    rule, d_subject = "nearest-no-subject", None
    if idx.size:
        j = int(idx[np.argmin(dist[idx])])
        d_subject = float(dist[j])
        if dist[j] <= ANCHOR_FAR * dist[i_near] + 1e-12:
            rule, i = "subject", j
        else:
            rule = "nearest-subject-far"
    return {"index": i, "rule": rule, "distance": float(dist[i]), "nearest_distance": float(dist[i_near]),
            "subject_camera_distance": d_subject, "view_angle_deg": float(ang[i]), "n_subject": int(sees.sum())}


def stations_per_round(distance, spacing):
    """m: trained stations per round for a route of this length."""
    if not (distance >= 0 and spacing > 0):
        raise ValueError(f"route length {distance}, camera spacing {spacing}")
    return int(min(M_HI, max(M_LO, math.ceil(distance / (ROUNDS * PER_SPACING * spacing)))))


def route_cameras(vid, pos, look, subject, depth, anchor_centre, up, m):
    """The cameras of one saved view: ROUNDS * m trained stations (the last = the saved view, is_view True), the held-back route
    midpoints and the four "around" poses. Each: {name, kind, view, frac, round, position, w2c, is_view}."""
    pos, p0, T, look = np.asarray(pos, float), np.asarray(anchor_centre, float), np.asarray(subject, float), _unit(look)
    n = ROUNDS * m
    cams = []

    def add(name, kind, frac, rnd, p, z, is_view=False):
        cams.append({"name": name, "kind": kind, "view": vid, "frac": float(frac), "round": rnd, "position": [float(x) for x in p],
                     "w2c": look_w2c(p, z, up).tolist(), "is_view": bool(is_view)})

    for j in range(1, n + 1):
        last = j == n
        p = pos.copy() if last else (1 - j / n) * p0 + (j / n) * pos
        add(f"{vid}_t{j:02d}", "trained", j / n, int(math.ceil(j / m)), p, look if last else T - p, is_view=last)
    held = sorted({min(n, max(1, int(math.floor((k + 0.5) * n / N_HELD + 0.5)))) for k in range(N_HELD)})
    for k, j in enumerate(held):        # midway between trained stations j-1 and j: never a trained position
        f = (j - 0.5) / n
        p = (1 - f) * p0 + f * pos
        add(f"{vid}_h{k}", "held", f, None, p, T - p)
    x = _unit(np.cross(look, _unit(up)))
    for tag, sgn in (("m", -1.0), ("p", 1.0)):
        p = pos + sgn * AROUND_SIDE * float(depth) * x
        add(f"{vid}_side_{tag}", "around", 1.0, None, p, T - p)
    for tag, sgn in (("m", -1.0), ("p", 1.0)):
        add(f"{vid}_turn_{tag}", "around", 1.0, None, pos, _rotate(look, up, sgn * AROUND_TURN_DEG))
    return cams


# ---------------------------------------------------------------- the plan

def plan_doc(entries, names, c2w, K_photo, photo_wh, cam_depths, ed_fn, up=None, W=RENDER_SIZE[0], H=RENDER_SIZE[1], model=None):
    """entries [(line, text[, note])] -> the plan: every saved view (taught or not, with the reason) and every camera of the taught ones.
    names / c2w / K_photo: F's training cameras (K for pictures of photo_wh); cam_depths: their D_i;
    ed_fn(K[3,3], w2c[4,4], w, h) -> (depth[h,w], alpha[h,w]) of F."""
    names, c2w, K_photo = list(names), np.asarray(c2w, float), np.asarray(K_photo, float)
    D_i = np.asarray(cam_depths, float)
    if not (len(names) == len(c2w) == len(K_photo) == len(D_i)):
        raise ValueError(f"{len(names)} names, {len(c2w)} poses, {len(K_photo)} K, {len(D_i)} depths")
    if not entries:
        raise ValueError("the views file holds no saved view")
    up = scene_up(c2w) if up is None else _unit(up)
    cen = c2w[:, :3, 3]
    s = spacing_of(c2w)
    pw, ph = photo_wh
    K_r = scale_K(K_photo, W / pw, H / ph)          # every filmed camera's K at the render size
    dw, dh = DEPTH_SIZE
    usable = np.isfinite(D_i) & (D_i > 0)
    views, cams, seen = [], [], {}
    for n_view, entry in enumerate(entries, 1):
        line, text, note = entry[0], entry[1], (entry[2] if len(entry) > 2 else None)
        vid = f"v{n_view}"
        try:
            p = parse_pose(text)
            pos = np.array(p["position"], float)
            look = look_dir(up, p["yaw"], p["pitch"])
            w2c = look_w2c(pos, look, up)
            dist = np.linalg.norm(cen - pos, axis=1)
            i_n = int(np.argmin(dist))
            kap = proxy.kappa(pos, cen, D_i)
            r = proxy.reliability(kap)
            v = {"id": vid, "line": int(line), "note": note, "text": p["text"], "position": pos.tolist(), "yaw": p["yaw"],
                 "pitch": p["pitch"], "look": look.tolist(), "w2c": w2c.tolist(), "nearest_camera": names[i_n],
                 "nearest_distance": float(dist[i_n]), "nearest_spacings": float(dist[i_n] / s), "kappa": kap, "r": r}
            key = (tuple(np.round(pos, 4).tolist()), tuple(np.round(look, 4).tolist()))    # the camera itself: not the mode letter, not yaw + 2 pi
            if key in seen:
                v.update(taught=False, reason=f"the same view as {seen[key]}")
            elif r >= R_SKIP:
                v.update(taught=False, reason=f"r = {r:.2f} >= {R_SKIP}: the viewer shows the filmed picture here, nothing to teach")
            else:
                seen[key] = vid
                d, a = ed_fn(scale_K(K_r[i_n], dw / W, dh / H), w2c, dw, dh)
                d, a = np.asarray(d, float), np.asarray(a, float)
                sel = (a >= ALPHA_MIN) & np.isfinite(d) & (d > 0)
                share = float(sel.mean())
                fallback = share < MIN_SUBJECT_ALPHA
                D = float(np.median(D_i[usable])) if fallback else float(np.median(d[sel]))
                T = pos + look * D
                an = pick_anchor(pos, look, T, c2w, K_photo, photo_wh)
                i_a = an["index"]
                m = stations_per_round(an["distance"], s)
                rc = route_cameras(vid, pos, look, T, D, cen[i_a], up, m)
                Kd = scale_K(K_r[i_a], dw / W, dh / H)
                n_ok = 0
                for c in rc:
                    c["K"] = K_r[i_a].tolist()
                    c["anchor"] = names[i_a]
                    if c["kind"] == "trained":   # a rough free-space reading against the ANCHOR's depth: recorded, never enforced, not a wall test
                        dd, aa = ed_fn(Kd, np.asarray(c["w2c"], float), dw, dh)
                        c["free_space_ok"] = bool(usable[i_a] and free_space_ok(dd, aa, D_i[i_a]))
                        c["opaque_share"] = float((np.asarray(aa, float) >= ALPHA_MIN).mean())
                        n_ok += c["free_space_ok"]
                gap = an["distance"] / (ROUNDS * m)
                v.update(taught=True, subject_depth=D, subject_alpha_share=share, subject_fallback=bool(fallback), subject=T.tolist(),
                         anchor=names[i_a], anchor_rule=an["rule"], anchor_distance=an["distance"],
                         anchor_view_angle_deg=an["view_angle_deg"], n_subject=an["n_subject"],
                         subject_camera_distance=an["subject_camera_distance"], stations_per_round=m,
                         n_trained=ROUNDS * m, station_gap=gap, station_gap_spacings=gap / s,
                         n_free_space_ok=int(n_ok), n_check=sum(c["kind"] != "trained" for c in rc))
                cams += rc
        except ValueError as e:
            raise ValueError(f"views file line {line}: {e}") from None
        views.append(v)
    if not any(v["taught"] for v in views):
        raise ValueError("no view to teach: " + "; ".join(f"{v['id']} ({v['reason']})" for v in views))
    return {"version": 1, "kind": "teach-plan", "label": LABEL, "model": None if model is None else str(model),
            "note": "cameras of GENERATED views (no photo exists at any of them); w2c world-to-camera (OpenCV), K for W x H",
            "W": int(W), "H": int(H), "rounds": ROUNDS, "rule": RULE, "up": [float(x) for x in up], "spacing": s,
            "n_train": len(names), "train_names_sha256": hashlib.sha256("\n".join(names).encode()).hexdigest(),
            "views": views, "cameras": cams}


def cams_doc(plan, k, parent_model):
    """Round k's new stations as a chain cams.json (the schema `render_views render` and `render_views pseudo` read)."""
    new = [c for c in plan["cameras"] if c["kind"] == "trained" and c["round"] == int(k)]
    if not new:
        raise ValueError(f"round {k}: the plan holds no station")
    return {"version": 1, "round": int(k), "W": plan["W"], "H": plan["H"], "kappa_target": None, "teach": True, "label": LABEL,
            "note": "teach route stations: GENERATED views, not filmed",
            "views": [{"name": c["name"], "anchor": c["anchor"], "w2c": c["w2c"], "K": c["K"], "file": f"render/{c['name']}.png",
                       "kappa_proxy": None, "view": c["view"], "frac": c["frac"]} for c in new],
            "parent_model": str(parent_model)}


def start_doc(f_cfg, start_cfg, start_run, f_run, ckpt_sha256):
    """The start guess model must have been trained on exactly F's photos."""
    a, b = list(f_cfg["train_names"]), list(start_cfg["train_names"])
    if a != b:
        raise ValueError(f"refusing: the start model's train_names ({len(b)}) differ from F's ({len(a)})")
    if "guess" not in start_cfg and str(Path(start_run).resolve()) != str(Path(f_run).resolve()):
        raise ValueError("refusing: the start model is neither F nor a guess model (its config has no `guess` key)")
    return {"label": LABEL, "start_model": str(Path(start_run).resolve()), "start_ckpt_sha256": ckpt_sha256,
            "faithful": str(Path(f_run).resolve()), "n_train": len(a)}


def lineage_rounds(run, parent_run):
    """How many guess fine-tunes lie between the faithful model and `run` (the exporter's own lineage walk, sha256 checked)."""
    from afterframe.guess.export_guess import _same_run, check_lineage
    chain = check_lineage(Path(run), Path(parent_run))
    return sum(1 for c in chain if not _same_run(Path(c), Path(parent_run)))


# ---------------------------------------------------------------- check renders (never-trained poses + the saved views)

def check_cameras(plan):
    return [c for c in plan["cameras"] if c["kind"] in ("held", "around") or c.get("is_view")]


def check_render(plan, models, out, load):
    """Every check camera from every model -> out/<label>/<name>.png, and out/difix_noref.tsv (IN<TAB>OUT, OUT under
    out/repaint/<label>/). models: [(label, run)]; load(run) -> rgb_fn(K, w2c, W, H) -> uint8 [H,W,3]. A (re-)render starts clean."""
    from PIL import Image
    out = Path(out).resolve()
    W, H = int(plan["W"]), int(plan["H"])
    cams = check_cameras(plan)
    if not cams:
        raise ValueError("the plan holds no check camera")
    labels = [lab for lab, _ in models]
    if len(set(labels)) != len(labels) or any(lab in ("repaint", "") or "/" in lab for lab in labels):
        raise ValueError(f"model labels must be distinct plain names, not 'repaint': {labels}")
    for sub in labels + ["repaint"]:
        shutil.rmtree(out / sub, ignore_errors=True)
    (out / "difix_noref.tsv").unlink(missing_ok=True)
    jobs, info = [], {"label": LABEL, "W": W, "H": H, "cameras": [c["name"] for c in cams], "models": {}}
    for lab, run in models:
        t0 = time.time()
        rgb = load(run)
        for c in cams:
            img = np.asarray(rgb(np.asarray(c["K"], float), np.asarray(c["w2c"], float), W, H))
            if img.shape != (H, W, 3) or img.dtype != np.uint8:
                raise ValueError(f"render of {c['name']} from {lab}: got {img.shape} {img.dtype}, expected ({H}, {W}, 3) uint8")
            f = out / lab / f"{c['name']}.png"
            f.parent.mkdir(parents=True, exist_ok=True)
            Image.fromarray(img).save(f)
            jobs.append((str(f), str(out / "repaint" / lab / f"{c['name']}.png")))
        info["models"][lab] = {"run": str(Path(run).resolve()), "seconds": round(time.time() - t0, 2)}
        del rgb
        if "torch" in sys.modules:
            sys.modules["torch"].cuda.empty_cache()
    write_text(out / "difix_noref.tsv", "".join("\t".join(j) + "\n" for j in jobs))
    write_json(out / "check_info.json", info, indent=1)
    return jobs


def check_repaired(tsv):
    """Every OUT (last column) of a job list exists and decodes in full; an undecodable one is deleted. Returns the problems."""
    problems = []
    for line in Path(tsv).read_text().splitlines():
        if not line.strip():
            continue
        f = Path(line.split("\t")[-1])
        if not f.is_file():
            problems.append(f"missing repaint: {f}")
            continue
        err = decode_problem(f)
        if err is not None:
            f.unlink(missing_ok=True)
            problems.append(f"undecodable repaint deleted: {f} ({err})")
    return problems


def repaint_change(render_png, repaint_png):
    """The proxy: mean absolute change (of 255) the repaint makes to the render, over all pixels and channels."""
    from PIL import Image
    a = np.asarray(Image.open(render_png).convert("RGB"), np.int16)
    b = np.asarray(Image.open(repaint_png).convert("RGB"), np.int16)
    if a.shape != b.shape:
        raise ValueError(f"{render_png} is {a.shape[1]}x{a.shape[0]}, {repaint_png} is {b.shape[1]}x{b.shape[0]}")
    return float(np.abs(a - b).mean())


# ---------------------------------------------------------------- damage at the filmed cameras

def damage_table(names, photo_fn, renders):
    """PSNR (torchmetrics, whole picture, 8-bit pictures as 0..1) of each model's render against the photo at every filmed camera.
    photo_fn(i) -> uint8 [H,W,3]; renders: [(label, fn(i) -> uint8 [H,W,3])]. Returns {label: [psnr per camera]}."""
    import torch
    from torchmetrics.functional.image import peak_signal_noise_ratio
    out = {lab: [] for lab, _ in renders}
    for i in range(len(names)):
        ph = np.asarray(photo_fn(i))
        t = torch.from_numpy(ph.astype(np.float32) / 255.0).permute(2, 0, 1)[None]
        for lab, fn in renders:
            im = np.asarray(fn(i))
            if im.shape != ph.shape:
                raise ValueError(f"{names[i]}: render of {lab} is {im.shape}, the photo is {ph.shape}")
            x = torch.from_numpy(im.astype(np.float32) / 255.0).permute(2, 0, 1)[None]
            out[lab].append(float(peak_signal_noise_ratio(x, t, data_range=1.0)))
    return out


def damage_summary(names, psnr, base):
    """Per model: mean / median PSNR; against `base`: mean, median and worst change, how many cameras lose more than 0.5 / 1 / 2 dB,
    the five worst cameras by name."""
    if base not in psnr:
        raise ValueError(f"base {base!r} is not one of {sorted(psnr)}")
    b = np.asarray(psnr[base], float)
    doc = {"n": len(names), "base": base, "models": {}, "vs_base": {}}
    for lab, vals in psnr.items():
        x = np.asarray(vals, float)
        doc["models"][lab] = {"mean": float(x.mean()), "median": float(np.median(x)), "min": float(x.min())}
        if lab == base:
            continue
        d = x - b
        order = np.argsort(d)[:5]
        doc["vs_base"][lab] = {"mean": float(d.mean()), "median": float(np.median(d)), "min": float(d.min()), "max": float(d.max()),
                               "n_loss_over_0.5": int((d < -0.5).sum()), "n_loss_over_1": int((d < -1.0).sum()),
                               "n_loss_over_2": int((d < -2.0).sum()), "share_loss_over_1": float((d < -1.0).mean()),
                               "worst": [{"name": names[int(i)], "change": float(d[int(i)])} for i in order]}
    return doc


# ---------------------------------------------------------------- report

def _thumb(path, tw, th):
    from PIL import Image
    if not Path(path).is_file():
        return Image.new("RGB", (tw, th), (40, 0, 40))
    return Image.open(path).convert("RGB").resize((tw, th), Image.LANCZOS)


def _sheet(rows, tw, th, head, out):
    """rows: [(row title, [(caption, path)])] -> one JPEG, a caption line above each row and under the head line."""
    from PIL import Image, ImageDraw
    ncol = max(len(cells) for _, cells in rows)
    pad, cap = 6, 16
    Wd = pad + ncol * (tw + pad)
    Hd = 22 + len(rows) * (th + 2 * cap + pad)
    img = Image.new("RGB", (Wd, Hd), (18, 18, 18))
    dr = ImageDraw.Draw(img)
    dr.text((pad, 4), head, fill=(255, 120, 255))
    y = 22
    for title, cells in rows:
        dr.text((pad, y), title, fill=(230, 230, 230))
        for i, (c, path) in enumerate(cells):
            x = pad + i * (tw + pad)
            img.paste(_thumb(path, tw, th), (x, y + cap))
            dr.text((x, y + cap + th + 1), c, fill=(170, 170, 170))
        y += th + 2 * cap + pad
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=88)
    return str(out)


def report(target_dir, faithful="faithful", start="start", taught="taught"):
    """Collect the plan, the proxy at every check camera, the damage summary and the step seconds; write the contact sheets."""
    td = Path(target_dir).resolve()
    plan = json.loads((td / "plan.json").read_text())
    chk = td / "check"
    labels = [lab for lab in (faithful, start, taught) if (chk / lab).is_dir()]
    if taught not in labels or start not in labels:
        raise ValueError(f"check renders of '{start}' and '{taught}' are needed under {chk}")
    cams = check_cameras(plan)
    prox = {lab: {c["name"]: repaint_change(chk / lab / f"{c['name']}.png", chk / "repaint" / lab / f"{c['name']}.png") for c in cams}
            for lab in labels}
    views, sheets = [], []
    head = f"{LABEL}: every picture here is AI-generated or a model render at a spot nobody filmed"
    rows = []
    for v in plan["views"]:
        if not v["taught"]:
            views.append({"id": v["id"], "note": v.get("note"), "text": v["text"], "taught": False, "reason": v["reason"], "r": v["r"]})
            continue
        mine = [c for c in cams if c["view"] == v["id"]]
        sv = next(c for c in mine if c.get("is_view"))
        held = [c for c in mine if c["kind"] == "held"]
        around = [c for c in mine if c["kind"] == "around"]

        def below(cs):
            return int(sum(prox[taught][c["name"]] < prox[start][c["name"]] for c in cs))

        views.append({"id": v["id"], "note": v.get("note"), "text": v["text"], "taught": True, "r": v["r"],
                      "nearest_spacings": v["nearest_spacings"], "anchor": v["anchor"], "anchor_rule": v["anchor_rule"],
                      "anchor_distance": v["anchor_distance"], "stations": v["n_trained"],
                      "station_gap_spacings": v.get("station_gap_spacings"),
                      "n_free_space_ok": v["n_free_space_ok"],
                      "proxy_view": {lab: prox[lab][sv["name"]] for lab in labels},
                      "proxy_held_mean": {lab: float(np.mean([prox[lab][c["name"]] for c in held])) for lab in labels},
                      "proxy_around_mean": {lab: float(np.mean([prox[lab][c["name"]] for c in around])) for lab in labels},
                      "held_taught_below_start": below(held), "n_held": len(held),
                      "around_taught_below_start": below(around), "n_around": len(around)})
        cells = [(f"{lab}  proxy {prox[lab][sv['name']]:.2f}", chk / lab / f"{sv['name']}.png") for lab in labels]
        cells.append((f"{taught}, repainted again", chk / "repaint" / taught / f"{sv['name']}.png"))
        rows.append((f"{v['id']}  {v['text']}  (r {v['r']:.2f}, {v['nearest_spacings']:.0f} camera spacings off the path)  {(v.get('note') or '')[:90]}", cells))
        crow = [(f"{lab}: never-trained poses of {v['id']}",
                 [(f"{c['name'][len(v['id']) + 1:]} {prox[lab][c['name']]:.2f}", chk / lab / f"{c['name']}.png") for c in held + around])
                for lab in (start, taught)]
        sheets.append(_sheet(crow, 256, 144, head, chk / f"sheet_{v['id']}_checks.jpg"))
    if rows:
        sheets.insert(0, _sheet(rows, 512, 288, head, chk / "sheet_views.jpg"))
    doc = {"version": 1, "label": LABEL, "target_dir": str(td), "labels": labels,
           "proxy_note": "mean absolute change (of 255) a fresh no-reference repaint makes to the model's own picture; NOT closeness to the room",
           "views": views, "proxy": prox, "sheets": sheets}
    tv = [v for v in views if v["taught"]]
    doc["totals"] = {"taught_views": len(tv), "skipped_views": len(views) - len(tv),
                     "held_taught_below_start": int(sum(v["held_taught_below_start"] for v in tv)), "n_held": int(sum(v["n_held"] for v in tv)),
                     "around_taught_below_start": int(sum(v["around_taught_below_start"] for v in tv)),
                     "n_around": int(sum(v["n_around"] for v in tv))}
    dj = chk / "damage.json"
    if dj.is_file():
        d = json.loads(dj.read_text())
        doc["damage"] = {k: d[k] for k in ("label", "n", "base", "every", "models", "vs_base", "note") if k in d}
    st = td / "steps.tsv"
    if st.is_file():
        secs = [(f[0], float(f[1])) for f in (ln.split("\t") for ln in st.read_text().splitlines()) if len(f) >= 4]
        doc["seconds"] = {"steps": secs, "total": float(sum(s for _, s in secs))}
    return doc


# ---------------------------------------------------------------- GPU side (not run by the CPU tests)

def _load_rgb(run):
    from afterframe.guess.render_views import load_model, make_rgb_fn
    S, sh = load_model(run)
    return make_rgb_fn(S, sh)


def _models(pairs):
    out = []
    for s in pairs:
        if "=" not in s:
            raise SystemExit(f"--model needs LABEL=RUN, got {s!r}")
        lab, run = s.split("=", 1)
        if not (Path(run) / "ckpt.pt").is_file():
            raise SystemExit(f"model {lab}: {run}/ckpt.pt missing")
        out.append((lab, run))
    return out


def _bundle_up(bundle, names, c2w):
    """The viewer's up vector and the proof that the bundle's world is the model's world (same camera names, same centres)."""
    sj = json.loads((Path(bundle) / "scene.json").read_text())
    if sj.get("kind") == "guess":
        raise SystemExit(f"refusing: {bundle} is a guess bundle; --bundle is the FAITHFUL bundle the views were saved on")
    bn = [c["name"] for c in sj["cameras"]]
    if bn != list(names):
        raise SystemExit(f"refusing: the bundle's cameras ({len(bn)}) are not F's training cameras ({len(names)})")
    bc = np.array([np.asarray(c["c2w"], float)[:3, 3] for c in sj["cameras"]])
    worst = float(np.abs(bc - np.asarray(c2w)[:, :3, 3]).max())
    if worst > 1e-4:
        raise SystemExit(f"refusing: the bundle's camera centres differ from the model's by up to {worst:.3g}: another world")
    return _unit(sj["up"]), worst


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("check-views"); p.add_argument("--views", required=True)
    p = sp.add_parser("start")
    for a in ("--model", "--start", "--out"):
        p.add_argument(a, required=True)
    p = sp.add_parser("plan")
    for a in ("--model", "--cam-depth", "--views", "--out"):
        p.add_argument(a, required=True)
    p.add_argument("--bundle", default=None, help="the faithful viewer bundle the views were saved on (its up vector is used)")
    p = sp.add_parser("cams")
    for a in ("--plan", "--parent", "--out"):
        p.add_argument(a, required=True)
    p.add_argument("--round", type=int, required=True)
    p = sp.add_parser("rounds"); p.add_argument("--run", required=True); p.add_argument("--parent-run", required=True)
    p = sp.add_parser("check-render")
    p.add_argument("--plan", required=True); p.add_argument("--out", required=True)
    p.add_argument("--model", action="append", required=True, help="LABEL=RUN")
    p = sp.add_parser("check-repaired"); p.add_argument("--list", required=True)
    p = sp.add_parser("damage")
    p.add_argument("--faithful", required=True); p.add_argument("--out", required=True); p.add_argument("--base", required=True)
    p.add_argument("--model", action="append", required=True, help="LABEL=RUN"); p.add_argument("--every", type=int, default=1)
    p = sp.add_parser("report"); p.add_argument("--target-dir", required=True); p.add_argument("--out", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "check-views":
        try:
            n = check_views(read_views_file(a.views))
        except (ValueError, OSError) as e:
            raise SystemExit(f"{a.views}: {e}")
        print(f"views file {a.views}: {n} saved view(s), every line parses")
    elif a.cmd == "start":
        from afterframe.guess.render_views import read_config, sha256_file
        try:
            doc = start_doc(read_config(a.model), read_config(a.start), a.start, a.model, sha256_file(Path(a.start) / "ckpt.pt"))
        except ValueError as e:
            raise SystemExit(str(e))
        write_json(a.out, doc, indent=1)
        print(f"start model {doc['start_model']} (ckpt {doc['start_ckpt_sha256'][:12]}), {doc['n_train']} training names = F's")
    elif a.cmd == "plan":
        from afterframe.guess.render_views import _same_names, load_model, load_train_cameras, make_ed_fn
        cfg, scene, names, w2c, c2w, K = load_train_cameras(a.model)
        cd = json.loads(Path(a.cam_depth).read_text())
        _same_names(cd["names"], names, "cam_depth.json")
        up, note = None, "up = the training cameras' mean -y axis (no bundle given)"
        if a.bundle:
            up, worst = _bundle_up(a.bundle, names, c2w)
            note = f"up = {a.bundle}/scene.json; bundle camera centres equal the model's to {worst:.2g}"
        S, _ = load_model(a.model)
        try:
            doc = plan_doc(read_views_file(a.views), names, c2w, K, (scene.width, scene.height), np.asarray(cd["depth"], float),
                           make_ed_fn(S), up=up, model=str(Path(a.model).resolve()))
        except ValueError as e:
            raise SystemExit(str(e))
        doc["up_note"] = note
        write_json(a.out, doc, indent=1)
        print(f"plan: {len(doc['views'])} saved view(s), camera spacing {doc['spacing']:.4f}; {note}")
        for v in doc["views"]:
            if v["taught"]:
                print(f"  {v['id']} {v['text']}: r {v['r']:.2f}, {v['nearest_spacings']:.1f} spacings off the path; subject at {v['subject_depth']:.2f}"
                      f"{' (FALLBACK depth)' if v['subject_fallback'] else ''} ({v['subject_alpha_share']:.0%} opaque); anchor {v['anchor']} "
                      f"[{v['anchor_rule']}, {v['n_subject']} cameras have the subject in their picture] {v['anchor_distance']:.3f} away; "
                      f"{v['n_trained']} stations ({v['stations_per_round']} per round, {v['station_gap_spacings']:.1f} camera spacings apart, "
                      f"{v['n_free_space_ok']} pass the rough free-space reading), {v['n_check']} check poses"
                      + (f"  [{v['note']}]" if v.get("note") else ""))
            else:
                print(f"  {v['id']} {v['text']}: NOT taught ({v['reason']})" + (f"  [{v['note']}]" if v.get("note") else ""))
    elif a.cmd == "cams":
        plan = json.loads(Path(a.plan).read_text())
        try:
            doc = cams_doc(plan, a.round, Path(a.parent).resolve())
        except ValueError as e:
            raise SystemExit(str(e))
        write_json(a.out, doc, indent=1)
        print(f"round {a.round}: {len(doc['views'])} stations -> {a.out}")
    elif a.cmd == "rounds":
        print(lineage_rounds(a.run, a.parent_run))
    elif a.cmd == "check-render":
        plan = json.loads(Path(a.plan).read_text())
        jobs = check_render(plan, _models(a.model), a.out, _load_rgb)
        print(f"check renders: {len(jobs)} pictures -> {Path(a.out) / 'difix_noref.tsv'}")
    elif a.cmd == "check-repaired":
        problems = check_repaired(a.list)
        for m in problems:
            print(m, file=sys.stderr)
        if problems:
            raise SystemExit(f"{len(problems)} repaint(s) missing or undecodable")
    elif a.cmd == "damage":
        from PIL import Image
        from afterframe.guess.render_views import load_train_cameras
        if a.every < 1:
            raise SystemExit("--every must be 1 or more")
        cfg, scene, names, w2c, c2w, K = load_train_cameras(a.faithful)
        idx = list(range(0, len(names), a.every))
        Wp, Hp = scene.width, scene.height
        image_dir = Path(scene.image_dir)

        def photo(j):
            with Image.open(image_dir / names[idx[j]]) as im:
                ph = np.asarray(im.convert("RGB"))
            if ph.shape != (Hp, Wp, 3):
                raise SystemExit(f"{names[idx[j]]}: the photo is {ph.shape[1]}x{ph.shape[0]}, the scene says {Wp}x{Hp}")
            return ph

        fns = [(lab, _load_rgb(run)) for lab, run in _models(a.model)]
        t0 = time.time()
        sub = [names[i] for i in idx]
        psnr = damage_table(sub, photo, [(lab, (lambda j, fn=fn: fn(K[idx[j]], w2c[idx[j]], Wp, Hp))) for lab, fn in fns])
        try:
            doc = damage_summary(sub, psnr, a.base)
        except ValueError as e:
            raise SystemExit(str(e))
        doc.update(label=LABEL, every=a.every, names=sub, psnr=psnr, seconds=round(time.time() - t0, 1),
                   note="PSNR against the photo at the FILMED (training) cameras, whole picture, the photo's own size: a damage check, "
                        "not a held-out score")
        write_json(a.out, doc, indent=1)
        for lab, m in doc["models"].items():
            print(f"damage: {lab} mean {m['mean']:.3f} dB over {doc['n']} filmed cameras")
        for lab, m in doc["vs_base"].items():
            print(f"damage: {lab} - {a.base}: mean {m['mean']:+.3f} dB, worst {m['min']:+.2f} ({m['worst'][0]['name']}), "
                  f"{m['n_loss_over_1']} of {doc['n']} lose more than 1 dB")
    elif a.cmd == "report":
        try:
            doc = report(a.target_dir)
        except (ValueError, OSError) as e:
            raise SystemExit(f"report: {e}")
        write_json(a.out, doc, indent=1)
        for v in doc["views"]:
            if v["taught"]:
                pv = v["proxy_view"]
                print(f"{v['id']}: proxy at the saved view " + ", ".join(f"{k} {x:.2f}" for k, x in pv.items())
                      + f"; held-back taught below start {v['held_taught_below_start']}/{v['n_held']}, around {v['around_taught_below_start']}/{v['n_around']}")
            else:
                print(f"{v['id']}: not taught ({v['reason']})")
        print(f"report -> {a.out}; sheets: " + " ".join(doc["sheets"]))


if __name__ == "__main__":
    main()
