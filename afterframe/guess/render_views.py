"""Guess chain, the steps around the generator (run pq-20261114-guess, DESIGN.md sections 1, 2, 5; package R).

    python -m afterframe.guess.render_views prepare     --model F --out TDIR
    python -m afterframe.guess.render_views parent-info --model F                       (prints scene<TAB>images; writes nothing)
    python -m afterframe.guess.render_views cam-depth   --model F --out TDIR/cam_depth.json                                  [GPU]
    python -m afterframe.guess.render_views place  --round K --target T --model PARENT --anchor-model F
                                                   --cam-depth TDIR/cam_depth.json --out TDIR/round_K/cams.json [--max-views N] [GPU]
    python -m afterframe.guess.render_views render --cams TDIR/round_K/cams.json --model PARENT --anchor-model F --out TDIR/round_K [GPU]
    python -m afterframe.guess.render_views check-repaired --list TDIR/round_K/difix_jobs.tsv   (exit 1 naming each bad file)
    python -m afterframe.guess.render_views pseudo --target-dir TDIR --round K --out TDIR/round_K/pseudo_all.json
    python -m afterframe.guess.render_views chain-json --target-dir TDIR --target NAME ... (settings)

F = the faithful parent model (a train_a2 run folder). PARENT = the model round K is placed in and rendered from: F for round 1,
round K-1's fine-tuned model after that (DESIGN section 2: "round k's views are rendered from round k-1's model").

What is read, and what is never read: the filmed cameras are F's config `train_names` and nothing else. The COLMAP scene file holds
every registered image (held-out ones too, the evaluator needs them); `train_cameras` takes the rows of the training names only, refuses a
training name that is also a held-out name, and no other row is touched afterwards. References for the repair model are TRAINING photos
only, picked by the project's frozen rule `afterframe.eval.nulls.nearest_order` over the training poses. No held-out photo is opened.

Definitions fixed in DESIGN.md before any picture exists:
  * D_i (cam_depth.json): median of the parent's rendered expected depth ("ED", the `depth_fn_from_splats` rasterization settings:
    sh0 colours, packed False, near 0.01, far 1e10) over pixels with alpha >= 0.5, rendered at 256x144 with K scaled to that size.
  * virtual views: `afterframe.guess.virtual_cams.place_round` (package C); this module hands it the training cameras with K scaled per
    axis to the render size (1024x576), the up vector of support.py (-mean y axis of the training cameras) and a depth function of
    the round's parent model.
  * render: the parent model, classic raster mode (`train_gsplat.render`, the stock function), 8-bit PNG.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

DEPTH_SIZE = (256, 144)
ALPHA_MIN = 0.5
RENDER_SIZE = (1024, 576)
DEPTH_RULE = ("median of the model's rendered expected depth (gsplat render_mode ED, sh0 colours, packed False, near 0.01, far 1e10) "
              "over pixels with alpha >= 0.5, rendered at 256x144 with K scaled per axis to that size")


# ---------------------------------------------------------------- small helpers

def write_json(path, doc, indent=None):
    """Atomic: a reader never sees half a file (a rerun after a crash cannot pick up a truncated document)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(doc, indent=indent))
    os.replace(tmp, path)


def write_text(path, text):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text)
    os.replace(tmp, path)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def scale_K(K, sx, sy):
    """K scaled per axis (fx, cx by sx; fy, cy by sy). Works on [3,3] or [N,3,3]."""
    K = np.array(K, dtype=np.float64, copy=True)
    K[..., 0, :] *= sx
    K[..., 1, :] *= sy
    return K


def resolve_scene(scene):
    """A config's scene path; relative paths are relative to the repository root (the chain runs from there)."""
    p = Path(scene)
    return p if p.is_absolute() else (Path.cwd() / p)


def read_config(model):
    return json.loads((Path(model) / "config.json").read_text())


# ---------------------------------------------------------------- filmed cameras only

def train_cameras(scene, cfg):
    """(names, w2c[N,4,4], c2w[N,4,4], K[N,3,3]) of the config's TRAINING names, in train_names order. Nothing else is taken."""
    names = list(cfg["train_names"])
    held = set(cfg.get("test_names") or [])
    both = [n for n in names if n in held]
    if both:
        raise ValueError(f"refusing: {len(both)} training name(s) are also held-out names, e.g. {both[0]}")
    pos = {n: i for i, n in enumerate(scene.names)}
    missing = [n for n in names if n not in pos]
    if missing:
        raise ValueError(f"refusing: {len(missing)} training name(s) not in the scene, e.g. {missing[0]}")
    idx = [pos[n] for n in names]
    w2c = np.asarray(scene.w2c, dtype=np.float64)[idx]
    K = np.asarray(scene.K, dtype=np.float64)[idx]
    if not (np.isfinite(w2c).all() and np.isfinite(K).all()):
        raise ValueError("a training camera has a non-finite pose or K")
    return names, w2c, np.linalg.inv(w2c), K


def scene_up(c2w):
    """support.py's up: mean of -y_cam over the training cameras, normalised (COLMAP world axes)."""
    up = -np.asarray(c2w)[:, :3, 1].mean(0)
    return up / np.linalg.norm(up)


def extent_of(c2w):
    """Largest distance of a training camera centre from their mean (Method.scene_extent, difix_holdout_prep)."""
    c = np.asarray(c2w)[:, :3, 3]
    return float(np.linalg.norm(c - c.mean(0), axis=1).max())


def nearest_training(train_c2w, w2c, extent):
    """Index of the reference photo: the first training frame by the frozen nulls.nearest_order rule (poses only)."""
    from afterframe.eval.nulls import nearest_order
    order, _ = nearest_order(train_c2w, w2c, extent)
    return int(order[0])


# ---------------------------------------------------------------- D_i

def camera_depths(w2c, K, W, H, ed_fn, size=DEPTH_SIZE, alpha_min=ALPHA_MIN, names=None):
    """D_i for each camera: median ED over alpha >= alpha_min at `size`, K scaled per axis from W x H.
    ed_fn(K[3,3], w2c[4,4], w, h) -> (depth[h,w], alpha[h,w]) numpy."""
    w, h = size
    Ks = scale_K(K, w / W, h / H)
    out = np.empty(len(w2c), dtype=np.float64)
    for i in range(len(w2c)):
        d, a = ed_fn(Ks[i], np.asarray(w2c[i]), w, h)
        d, a = np.asarray(d, np.float64), np.asarray(a, np.float64)
        sel = (a >= alpha_min) & np.isfinite(d)
        if not sel.any():
            nm = names[i] if names is not None else i
            raise ValueError(f"camera {nm}: no pixel with alpha >= {alpha_min} at {w}x{h}; D is undefined (refusing, not guessing)")
        out[i] = float(np.median(d[sel]))
    return out


def cam_depth_doc(model, names, depths):
    return {"version": 1, "model": str(model), "size": list(DEPTH_SIZE), "rule": DEPTH_RULE,
            "names": list(names), "depth": [float(x) for x in depths]}


# ---------------------------------------------------------------- placement (package C does the geometry)

def place(k, target, names, c2w, K_photo, photo_wh, depths, depth_fn, parent_model, W=RENDER_SIZE[0], H=RENDER_SIZE[1],
          max_views=None, place_round=None):
    """Call virtual_cams.place_round with the training cameras (K scaled per axis from the photo size to W x H), check the
    document it returns, cap it (smoke only) and mark it with the parent model and each view's render file."""
    if place_round is None:
        from afterframe.guess.virtual_cams import place_round  # package C; imported only when the step runs
    pw, ph = photo_wh
    K = scale_K(K_photo, W / pw, H / ph)
    doc = place_round(k, float(target), list(names), np.asarray(c2w), K, np.asarray(depths, np.float64), scene_up(c2w), depth_fn,
                      W=W, H=H)
    if doc.get("version") != 1 or int(doc.get("round", -1)) != int(k):
        raise ValueError(f"place_round returned round {doc.get('round')!r} version {doc.get('version')!r}, expected round {k} version 1")
    if (doc.get("W"), doc.get("H")) != (W, H):
        raise ValueError(f"place_round returned size {doc.get('W')}x{doc.get('H')}, expected {W}x{H}")
    views = doc.get("views") or []
    if not views:
        raise ValueError(f"round {k}: no view placed ({doc.get('anchors_skipped')} of {doc.get('anchors_tried')} anchors skipped)")
    ok_names = set(names)
    seen = set()
    for v in views:
        if v["anchor"] not in ok_names:
            raise ValueError(f"view {v.get('name')}: anchor {v['anchor']!r} is not a training name")
        if v["name"] in seen:
            raise ValueError(f"duplicate view name {v['name']}")
        seen.add(v["name"])
        m, kk = np.asarray(v["w2c"], float), np.asarray(v["K"], float)
        if m.shape != (4, 4) or kk.shape != (3, 3) or not (np.isfinite(m).all() and np.isfinite(kk).all()):
            raise ValueError(f"view {v['name']}: w2c must be a finite 4x4 and K a finite 3x3")
        f = v.get("file") or f"render/{v['name']}.png"
        if os.path.isabs(f) or ".." in Path(f).parts:
            raise ValueError(f"view {v['name']}: file {f!r} must be relative to the round folder")
        v["file"] = f
    if max_views is not None and len(views) > max_views:
        doc["views_placed"] = len(views)
        doc["max_views"] = int(max_views)
        doc["views"] = views[:max_views]
    elif max_views is not None:
        doc["views_placed"] = len(views)
        doc["max_views"] = int(max_views)
    doc["parent_model"] = str(parent_model)
    return doc


# ---------------------------------------------------------------- render + Difix jobs

def render_round(doc, round_dir, rgb_fn, train_names, train_c2w, image_dir):
    """Render every view of a cams.json document to round_dir/<file> and write round_dir/difix_jobs.tsv:
    render TAB reference TAB repaired, absolute paths; reference = the nearest TRAINING photo (frozen rule).
    rgb_fn(K[3,3], w2c[4,4], W, H) -> uint8 [H,W,3]."""
    from PIL import Image
    round_dir = Path(round_dir).resolve()
    image_dir = Path(image_dir).resolve()
    W, H = int(doc["W"]), int(doc["H"])
    extent = extent_of(train_c2w)
    # A (re-)render starts clean: pictures of an earlier placement in render/ and their repairs in repaired/ are removed, so
    # Difix (--skip-existing) can never reuse a repair of an old render (REVIEW_1). Nothing else in the round folder is touched.
    import shutil
    for sub in ("render", "repaired"):
        shutil.rmtree(round_dir / sub, ignore_errors=True)
    (round_dir / "difix_jobs.tsv").unlink(missing_ok=True)
    jobs = []
    for v in doc["views"]:
        K, w2c = np.asarray(v["K"], float), np.asarray(v["w2c"], float)
        j = nearest_training(train_c2w, w2c, extent)
        ref = image_dir / train_names[j]
        if not ref.is_file():
            raise FileNotFoundError(f"reference training photo missing: {ref}")
        img = np.asarray(rgb_fn(K, w2c, W, H))
        if img.shape != (H, W, 3) or img.dtype != np.uint8:
            raise ValueError(f"render of {v['name']}: got {img.shape} {img.dtype}, expected ({H}, {W}, 3) uint8")
        out = round_dir / v["file"]
        out.parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray(img).save(out)
        jobs.append((str(out), str(ref), str(round_dir / "repaired" / f"{v['name']}.png")))
    write_text(round_dir / "difix_jobs.tsv", "".join("\t".join(j) + "\n" for j in jobs))
    return jobs


# ---------------------------------------------------------------- repaired pictures must decode

def decode_problem(path):
    """None when the picture decodes in full; else the reason (a truncated save opens and reports its size, so load() is needed)."""
    from PIL import Image
    try:
        with Image.open(path) as im:
            im.load()
    except Exception as e:  # noqa: BLE001 - any decode failure counts
        return f"{type(e).__name__}: {e}"
    return None


def check_repaired(tsv):
    """Every repaired file (third column of difix_jobs.tsv) must exist and decode in full. An undecodable one is deleted
    (difix_run.py --skip-existing then repairs it again). Returns one line per problem, each naming the file."""
    problems = []
    for line in Path(tsv).read_text().splitlines():
        cols = line.split("\t")
        if not cols or not cols[0]:
            continue
        f = Path(cols[2])
        if not f.is_file():
            problems.append(f"missing repaired picture: {f}")
            continue
        err = decode_problem(f)
        if err is not None:
            f.unlink(missing_ok=True)
            problems.append(f"undecodable repaired picture deleted: {f} ({err})")
    return problems


# ---------------------------------------------------------------- pseudo_all.json

def pseudo_union(target_dir, k):
    """Every repaired view of rounds 1..k, `file` = the absolute path of its repaired PNG (checked: present, W x H)."""
    from PIL import Image
    target_dir = Path(target_dir).resolve()
    views, sources, WH = [], [], None
    names = set()
    for j in range(1, int(k) + 1):
        rd = target_dir / f"round_{j}"
        cj = rd / "cams.json"
        doc = json.loads(cj.read_text())
        if int(doc["round"]) != j:
            raise ValueError(f"{cj}: round {doc['round']} in round_{j}")
        wh = (int(doc["W"]), int(doc["H"]))
        if WH is None:
            WH = wh
        elif wh != WH:
            raise ValueError(f"round {j} size {wh} differs from round 1 size {WH}")
        for v in doc["views"]:
            f = rd / "repaired" / f"{v['name']}.png"
            if not f.is_file():
                raise FileNotFoundError(f"repaired view missing: {f}")
            err = decode_problem(f)
            if err is not None:   # deleted, and the round's Difix marker with it, so a rerun repairs it again
                f.unlink(missing_ok=True)
                (target_dir / "done" / f"r{j}_difix").unlink(missing_ok=True)
                raise ValueError(f"repaired view {f} cannot be decoded ({err}); deleted, rerun the chain to repair it again")
            with Image.open(f) as im:
                if im.size != WH:
                    raise ValueError(f"repaired view {f} has size {im.size}, expected {WH}")
            if v["name"] in names:
                raise ValueError(f"view name {v['name']} appears twice")
            names.add(v["name"])
            views.append({"name": v["name"], "round": j, "anchor": v["anchor"], "w2c": v["w2c"], "K": v["K"],
                          "kappa_proxy": v.get("kappa_proxy"), "file": str(f)})
        sources.append({"round": j, "cams_json": str(cj), "cams_sha256": sha256_file(cj)})
    return {"version": 1, "W": WH[0], "H": WH[1], "rounds": list(range(1, int(k) + 1)), "n_views": len(views),
            "note": "Difix-repaired renders at virtual off-path cameras: generated, NOT filmed; w2c world-to-camera (OpenCV), K for W x H",
            "views": views, "sources": sources}


# ---------------------------------------------------------------- chain.json

def chain_doc(target_dir, settings, git_commit=None):
    target_dir = Path(target_dir)
    rounds = []
    for j in range(1, 100):
        cj = target_dir / f"round_{j}" / "cams.json"
        if not cj.is_file():
            break
        d = json.loads(cj.read_text())
        rep = sum((target_dir / f"round_{j}" / "repaired" / f"{v['name']}.png").is_file() for v in d["views"])
        rounds.append({"round": j, "kappa_target": d.get("kappa_target"), "anchors_tried": d.get("anchors_tried"),
                       "anchors_skipped": d.get("anchors_skipped"), "views": len(d["views"]), "repaired": int(rep),
                       "model_done": (target_dir / f"round_{j}" / "model" / "DONE").is_file()})
    secs = []
    st = target_dir / "steps.tsv"
    if st.is_file():
        for line in st.read_text().splitlines():
            f = line.split("\t")
            if len(f) >= 4:
                secs.append({"step": f[0], "seconds": float(f[1]), "start": f[2], "end": f[3]})
    counts = {"rounds": rounds}
    if rounds:
        pa = target_dir / f"round_{rounds[-1]['round']}" / "pseudo_all.json"
        if pa.is_file():
            counts["pseudo_views"] = json.loads(pa.read_text())["n_views"]
    if git_commit is None:
        git_commit = _git_commit()
    return {"version": 1, "target": settings.get("target"), "settings": settings, "git_commit": git_commit, "counts": counts,
            "seconds": secs, "total_seconds": float(sum(s["seconds"] for s in secs))}


def _git_commit():
    try:
        c = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True).stdout.strip()
        return c + ("-dirty" if dirty else "")
    except Exception:
        return "unknown"


# ---------------------------------------------------------------- GPU side (not run by the CPU tests)

def load_model(run, device="cuda"):
    import torch
    ck = torch.load(Path(run) / "ckpt.pt", map_location="cpu", weights_only=False)
    S = {k: v.to(device) for k, v in ck["splats"].items()}
    return S, int(ck.get("sh_degree", 3))


def load_train_cameras(model):
    """(cfg, scene, names, w2c, c2w, K) of F's training cameras."""
    from afterframe.ingest.colmap_scene import load_colmap_scene
    cfg = read_config(model)
    scene = load_colmap_scene(resolve_scene(cfg["scene"]), cfg["images"])
    names, w2c, c2w, K = train_cameras(scene, cfg)
    return cfg, scene, names, w2c, c2w, K


def make_ed_fn(S, device="cuda"):
    import torch

    def fn(K, w2c, W, H):
        from gsplat import rasterization
        with torch.no_grad():
            out, al, _ = rasterization(
                means=S["means"], quats=S["quats"], scales=torch.exp(S["scales"]), opacities=torch.sigmoid(S["opacities"]),
                colors=S["sh0"][:, 0], viewmats=torch.as_tensor(np.asarray(w2c), dtype=torch.float32, device=device)[None],
                Ks=torch.as_tensor(np.asarray(K), dtype=torch.float32, device=device)[None], width=int(W), height=int(H),
                packed=False, render_mode="ED", near_plane=0.01, far_plane=1e10)
        return out[0, ..., 0].float().cpu().numpy(), al[0, ..., 0].float().cpu().numpy()
    return fn


def make_rgb_fn(S, sh_degree, device="cuda"):
    import torch
    from afterframe.recon.train_gsplat import render

    def fn(K, w2c, W, H):
        with torch.no_grad():
            rgb, _, _ = render(S, torch.as_tensor(np.asarray(w2c), dtype=torch.float32, device=device)[None],
                               torch.as_tensor(np.asarray(K), dtype=torch.float32, device=device)[None], int(W), int(H), sh_degree)
        return (rgb[0].clamp(0, 1) * 255).round().byte().cpu().numpy()
    return fn


def _same_names(a, b, what):
    if list(a) != list(b):
        raise ValueError(f"refusing: {what} camera names differ from F's train_names ({len(a)} vs {len(b)})")


# ---------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    p = sp.add_parser("prepare"); p.add_argument("--model", required=True); p.add_argument("--out", required=True)
    p = sp.add_parser("parent-info"); p.add_argument("--model", required=True)
    p = sp.add_parser("cam-depth"); p.add_argument("--model", required=True); p.add_argument("--out", required=True)
    p = sp.add_parser("place")
    for a in ("--model", "--anchor-model", "--cam-depth", "--out"):
        p.add_argument(a, required=True)
    p.add_argument("--round", type=int, required=True); p.add_argument("--target", type=float, required=True)
    p.add_argument("--max-views", type=int, default=None)
    p = sp.add_parser("render")
    for a in ("--cams", "--model", "--anchor-model", "--out"):
        p.add_argument(a, required=True)
    p = sp.add_parser("check-repaired"); p.add_argument("--list", required=True)
    p = sp.add_parser("pseudo"); p.add_argument("--target-dir", required=True); p.add_argument("--round", type=int, required=True)
    p.add_argument("--out", required=True)
    p = sp.add_parser("chain-json")
    p.add_argument("--target-dir", required=True); p.add_argument("--target", required=True); p.add_argument("--parent", required=True)
    p.add_argument("--rounds", type=int, required=True); p.add_argument("--kappa-targets", required=True)
    p.add_argument("--steps", type=int, required=True); p.add_argument("--max-views", default="")
    p.add_argument("--pseudo-weight", type=float, required=True); p.add_argument("--pseudo-every", type=int, required=True)
    p.add_argument("--difix", required=True)
    a = ap.parse_args(argv)

    if a.cmd == "prepare":
        cfg = read_config(a.model)
        held = set(cfg.get("test_names") or [])
        if held & set(cfg["train_names"]):
            raise SystemExit("refusing: the parent's train_names and test_names overlap")
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        write_text(out / "train_list.txt", "".join(n + "\n" for n in cfg["train_names"]))
        write_text(out / "none.txt", "")
        write_json(out / "parent.json", {"model": str(Path(a.model).resolve()), "scene": str(resolve_scene(cfg["scene"]).resolve()),
                                         "images": cfg["images"], "n_train": len(cfg["train_names"]),
                                         "train_names_sha256": hashlib.sha256("\n".join(cfg["train_names"]).encode()).hexdigest(),
                                         "rasterize_mode": cfg.get("rasterize_mode", "classic")}, indent=1)
        print(f"prepared {out}: {len(cfg['train_names'])} training names")
    elif a.cmd == "parent-info":
        cfg = read_config(a.model)
        print(f"{resolve_scene(cfg['scene']).resolve()}\t{cfg['images']}")
    elif a.cmd == "cam-depth":
        cfg, scene, names, w2c, c2w, K = load_train_cameras(a.model)
        S, _ = load_model(a.model)
        D = camera_depths(w2c, K, scene.width, scene.height, make_ed_fn(S), names=names)
        write_json(a.out, cam_depth_doc(str(Path(a.model).resolve()), names, D), indent=1)
        print(f"cam_depth: {len(D)} cameras, D median {np.median(D):.3f} [{D.min():.3f}, {D.max():.3f}] -> {a.out}")
    elif a.cmd == "place":
        cfg, scene, names, w2c, c2w, K = load_train_cameras(a.anchor_model)
        cd = json.loads(Path(a.cam_depth).read_text())
        _same_names(cd["names"], names, "cam_depth.json")
        if a.model != a.anchor_model:
            pc = read_config(a.model)
            _same_names(pc["train_names"], names, f"parent {a.model}")
        S, _ = load_model(a.model)
        doc = place(a.round, a.target, names, c2w, K, (scene.width, scene.height), np.asarray(cd["depth"]), make_ed_fn(S),
                    parent_model=str(Path(a.model).resolve()), max_views=a.max_views)
        write_json(a.out, doc, indent=1)
        print(f"round {a.round}: {len(doc['views'])} views placed ({doc.get('anchors_skipped')} of {doc.get('anchors_tried')} anchors skipped) -> {a.out}")
    elif a.cmd == "render":
        cfg, scene, names, w2c, c2w, K = load_train_cameras(a.anchor_model)
        doc = json.loads(Path(a.cams).read_text())
        if str(Path(a.model).resolve()) != doc.get("parent_model"):
            raise SystemExit(f"refusing: cams.json was placed in {doc.get('parent_model')}, not in {Path(a.model).resolve()}")
        S, sh = load_model(a.model)
        jobs = render_round(doc, a.out, make_rgb_fn(S, sh), names, c2w, scene.image_dir)
        print(f"rendered {len(jobs)} views -> {Path(a.out) / 'difix_jobs.tsv'}")
    elif a.cmd == "check-repaired":
        problems = check_repaired(a.list)
        for m in problems:
            print(m, file=sys.stderr)
        if problems:
            raise SystemExit(f"{len(problems)} repaired picture(s) missing or undecodable (undecodable ones deleted; a rerun repairs them)")
    elif a.cmd == "pseudo":
        doc = pseudo_union(a.target_dir, a.round)
        write_json(a.out, doc, indent=1)
        print(f"pseudo_all: rounds 1..{a.round}, {doc['n_views']} views -> {a.out}")
    elif a.cmd == "chain-json":
        settings = {"target": a.target, "parent": a.parent, "rounds": a.rounds,
                    "kappa_targets": [float(x) for x in a.kappa_targets.split(",")][: a.rounds], "steps": a.steps,
                    "max_views": int(a.max_views) if a.max_views else None, "pseudo_weight": a.pseudo_weight,
                    "pseudo_every": a.pseudo_every, "difix": a.difix, "render_size": list(RENDER_SIZE),
                    "depth_size": list(DEPTH_SIZE), "depth_rule": DEPTH_RULE,
                    "round_parent": "round 1 is placed in and rendered from the parent; round k > 1 from round k-1's model"}
        write_json(Path(a.target_dir) / "chain.json", chain_doc(a.target_dir, settings), indent=1)


if __name__ == "__main__":
    main()
