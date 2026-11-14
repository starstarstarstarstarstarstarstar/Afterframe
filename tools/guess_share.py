"""Viewer-proxy reliability and AI-marked share on the leave4 test POSES (run pq-20261114-guess, DESIGN sections 1, 3, 7; package X).

Renders the faithful model F and the guess model G at every test pose of the fold scene with the training renderer (classic mode)
and applies the viewer's own rules (DESIGN section 3) in numpy:
  r     = reliability(kappa(eye)), kappa from `afterframe.guess.proxy` over the FILMED (training) cameras and their D_i (cam_depth.json)
  shown = r*F + (1-r)*G ;  d = max over RGB |shown - F| = (1-r)*|G - F| ;  share = fraction of pixels with d > 0.02
  tint  = mix(shown, MAGENTA, smoothstep(0.02, 0.10, d) * (0.30 + 0.25*stripe)), stripe = fract((x+y)/16) < 0.375
No test PIXEL is read: only test poses (the fold scene's COLMAP model) and the list files. The evaluator's views.json is read only
for the time block of each view, to pick the contact-sheet views by a rule fixed here (one per off-path block, the median view).
Label of everything written: "plausible, unverified".

  CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH /home/star/Projects/Afterframe/.venv/bin/python tools/guess_share.py \
      --f-run runs/rvv/owner_room4/models/cur/2063dc2/leave4_s0/model --g-run runs/guess/owner_room4/leave4_s0/round_3/model \
      --cam-depth runs/guess/owner_room4/leave4_s0/cam_depth.json --views-json runs/guess/owner_room4/eval_leave4/leave4/score/views.json \
      --out runs/guess/owner_room4/share_leave4
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

LABEL = "plausible, unverified"
K0, K1 = 0.025, 0.075               # DESIGN section 1 (r = 1 - smoothstep(K0, K1, kappa))
MARK_T = 0.02                       # d above this counts as marked (share)
TINT_E0, TINT_E1 = 0.02, 0.10
MAGENTA = (1.0, 0.0, 0.784)
STRIPE_PERIOD, STRIPE_ON = 16.0, 0.375
SHARE_SMALL = (64, 36)              # the viewer's readback target (W, H)
KINDS = ("off", "gap", "on")
# DESIGN section 1 known answers: cameras (0,0,0) D 2 and (1,0,0) D 4 -> (eye, kappa, r)
KNOWN = (((0.0, 0.06, 0.0), 0.0300, 0.972), ((0.5, 0.1, 0.0), 0.12748, 0.0), ((0.0, 0.04, 0.0), 0.0200, 1.0))
KNOWN_C = ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0))
KNOWN_D = (2.0, 4.0)


class ShareError(Exception):
    """Refused input; exit 2, nothing written."""


# ------------------------------------------------------------------------------------------------ pure parts (tested on the CPU)
def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, float) - e0) / (e1 - e0), 0.0, 1.0)
    y = t * t * (3.0 - 2.0 * t)
    return float(y) if np.ndim(y) == 0 else y


def composite(F, G, r):
    """-> (shown, d) on display values 0..1; at r = 1 shown IS F (same array values, d = 0)."""
    F = np.asarray(F, float)
    G = np.asarray(G, float)
    r = float(r)
    if r >= 1.0:
        return F.copy(), np.zeros(F.shape[:2])
    shown = r * F + (1.0 - r) * G
    d = np.abs(shown - F).max(axis=-1)
    return shown, d


def marked_share(d, t=MARK_T) -> float:
    d = np.asarray(d)
    return float((d > t).mean()) if d.size else 0.0


def stripe_mask(h, w):
    y, x = np.mgrid[0:h, 0:w]
    return ((x + y) / STRIPE_PERIOD) % 1.0 < STRIPE_ON


def tint(shown, d):
    shown = np.asarray(shown, float)
    m = smoothstep(TINT_E0, TINT_E1, d)
    a = (m * (0.30 + 0.25 * stripe_mask(*shown.shape[:2])))[..., None]
    out = shown * (1.0 - a) + np.asarray(MAGENTA) * a
    return np.where(a > 0, out, shown)


def camera_centre(w2c):
    w2c = np.asarray(w2c, float)
    return -w2c[:3, :3].T @ w2c[:3, 3]


def view_reliability(w2c, centres, depths, kappa_fn, rel_fn):
    k = float(kappa_fn(camera_centre(w2c), np.asarray(centres, float), np.asarray(depths, float)))
    return k, float(rel_fn(k))


def check_proxy(kappa_fn, rel_fn):
    """The section 1 known answers through the proxy actually imported (AssertionError when it disagrees)."""
    for eye, k, r in KNOWN:
        kg = kappa_fn(np.array(eye), np.array(KNOWN_C), np.array(KNOWN_D))
        rg = rel_fn(kg)
        assert abs(kg - k) < 5e-5, f"proxy kappa{eye} = {kg}, expected {k}"
        assert abs(rg - r) < 5e-4, f"proxy r{eye} = {rg}, expected {r}"


def train_centres(cam_depth, names, w2c, train_names, test_names):
    """Filmed-camera centres and D_i in cam_depth order. Refuses a test view, a set differing from F's train names, a bad depth."""
    cn, dep = [str(n) for n in cam_depth["names"]], np.asarray(cam_depth["depth"], float)
    leak = sorted(set(cn) & set(test_names))
    if leak:
        raise ShareError(f"cam_depth.json lists test view(s) {leak[:3]} as filmed cameras")
    if set(cn) != set(train_names) or len(cn) != len(set(cn)):
        raise ShareError(f"cam_depth.json names ({len(cn)}) are not exactly F's train names ({len(set(train_names))})")
    if len(dep) != len(cn) or not np.isfinite(dep).all() or (dep <= 0).any():
        raise ShareError("cam_depth.json depth must be one finite positive value per name")
    idx = {n: i for i, n in enumerate(names)}
    missing = [n for n in cn if n not in idx]
    if missing:
        raise ShareError(f"cam_depth names not in the scene: {missing[:3]}")
    c = np.stack([camera_centre(w2c[idx[n]]) for n in cn])
    return c, dep


def pick_sheet_views(names, blocks, n=6):
    """Fixed before any picture: off-path views grouped by time block (block ids sorted); when there are more blocks than n,
    n blocks evenly spread (np.linspace over the sorted ids, rounded); per chosen block its median view by name. Sorted result."""
    by = {}
    for v in sorted(names):
        by.setdefault(str(blocks[v]), []).append(v)
    ids = sorted(by)
    if len(ids) > n:
        ids = [ids[i] for i in sorted(set(np.round(np.linspace(0, len(ids) - 1, n)).astype(int).tolist()))]
    return sorted(by[b][(len(by[b]) - 1) // 2] for b in ids)


def area_small(img, size=SHARE_SMALL):
    """Area-average resize to (W, H) = size (the viewer draws the share target at 64x36; this is its CPU stand-in)."""
    from PIL import Image
    a = np.clip(np.asarray(img, float), 0, 1)
    out =np.stack([np.asarray(Image.fromarray(a[..., c].astype(np.float32), mode="F").resize(size, Image.BOX)) for c in range(3)], -1)
    return out.astype(float)


# ------------------------------------------------------------------------------------------------ the GPU part
def _read_list(p):
    return [l.strip() for l in Path(p).read_text().splitlines() if l.strip()]


def _save_png(path, img):
    from PIL import Image
    Image.fromarray((np.clip(img, 0, 1) * 255).round().astype(np.uint8)).save(path)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--f-run", required=True, help="faithful model run dir (ckpt.pt, config.json)")
    ap.add_argument("--g-run", required=True, help="guess model run dir (round_3/model)")
    ap.add_argument("--cam-depth", required=True, help="cam_depth.json of the guess target (filmed cameras, D_i)")
    ap.add_argument("--scene", default=None, help="fold scene (default: F's config scene)")
    ap.add_argument("--images", default=None, help="image folder of the scene (default: F's config images); header only")
    ap.add_argument("--lists", default=None, help="folder with test/off/gap/on.txt (default: SCENE/lists)")
    ap.add_argument("--views-json", default=None, help="evaluator views.json: time blocks for the sheet views (no pixels)")
    ap.add_argument("--sheet-n", type=int, default=6)
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="cuda")
    a = ap.parse_args(argv)

    from afterframe.guess.proxy import kappa as kappa_fn, reliability as rel_fn   # package C (section 1)
    check_proxy(kappa_fn, rel_fn)
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.methods.splat_model import SplatModel

    t0 = time.time()
    fcfg = json.loads((Path(a.f_run) / "config.json").read_text())
    gcfg = json.loads((Path(a.g_run) / "config.json").read_text())
    scene_dir = a.scene or fcfg["scene"]
    lists = Path(a.lists or Path(scene_dir) / "lists")
    test = _read_list(lists / "test.txt")
    kind = {}
    for k in KINDS:
        for v in _read_list(lists / f"{k}.txt"):
            kind[v] = k
    try:
        if set(kind) != set(test):
            raise ShareError("off/gap/on lists do not partition test.txt")
        ftr, gtr = list(fcfg["train_names"]), list(gcfg["train_names"])
        for nm, tr in (("F", ftr), ("G", gtr)):
            if set(tr) & set(test):
                raise ShareError(f"{nm} was trained on test view(s) {sorted(set(tr) & set(test))[:3]}")
        if set(gtr) != set(ftr):
            raise ShareError(f"G's train names ({len(gtr)}) differ from F's ({len(ftr)}): not this F's guess model")
        if Path(gcfg.get("scene", "")).resolve() != Path(fcfg["scene"]).resolve():
            raise ShareError(f"G's scene {gcfg.get('scene')} differs from F's {fcfg['scene']}")
        sc = load_colmap_scene(scene_dir, a.images or fcfg["images"])
        cd = json.loads(Path(a.cam_depth).read_text())
        centres, depths = train_centres(cd, sc.names, sc.w2c, ftr, test)
        blocks = None
        if a.views_json:
            rows = json.loads(Path(a.views_json).read_text())["rows"]
            blocks = {str(r["view"]): r.get("block") for r in rows}
            if any(blocks.get(v) is None for v in test):
                raise ShareError("views.json carries no time block for some test view")
    except ShareError as e:
        print(f"REFUSED: {e}")
        return 2

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    sheet = pick_sheet_views([v for v in test if kind[v] == "off"], blocks, a.sheet_n) if blocks else []
    if sheet:
        (out / "sheet").mkdir(exist_ok=True)
    Fm, Gm = SplatModel.from_run(a.f_run, a.device), SplatModel.from_run(a.g_run, a.device)
    W, H = sc.width, sc.height
    views = []
    for v in test:
        i = sc.index(v)
        k, r = view_reliability(sc.w2c[i], centres, depths, kappa_fn, rel_fn)
        F = Fm.render(sc.K[i], sc.w2c[i], W, H)["rgb"].float().cpu().numpy()
        G = Gm.render(sc.K[i], sc.w2c[i], W, H)["rgb"].float().cpu().numpy()
        shown, d = composite(F, G, r)
        _, ds = composite(area_small(F), area_small(G), r)
        g_f = np.abs(G - F).max(-1)
        views.append({"name": v, "kind": kind[v], "block": blocks.get(v) if blocks else None, "kappa": k, "r": r,
                      "share": marked_share(d), "share_64x36": marked_share(ds), "mean_d": float(d.mean()),
                      "g_differs_share": marked_share(g_f)})
        if v in sheet:
            st = Path(v).stem
            _save_png(out / "sheet" / f"{st}_F.png", F)
            _save_png(out / "sheet" / f"{st}_G.png", G)
            _save_png(out / "sheet" / f"{st}_shown.png", shown)
            _save_png(out / "sheet" / f"{st}_tint.png", tint(shown, d))
    doc = {"version": 1, "tool": "tools/guess_share.py", "label": LABEL, "K0": K0, "K1": K1, "mark_threshold": MARK_T,
           "f_run": str(a.f_run), "g_run": str(a.g_run), "cam_depth": str(a.cam_depth), "scene": str(scene_dir),
           "size": [W, H], "share_small": list(SHARE_SMALL), "renderer": "afterframe.methods.splat_model (classic)",
           "sheet_views": sheet, "sheet_rule": "one off-path view per time block (median by name), at most 6 blocks spread",
           "seconds": round(time.time() - t0, 1), "views": views}
    (out / "share.json").write_text(json.dumps(doc, indent=1))
    n_on_lt1 = sum(1 for x in views if x["kind"] == "on" and x["r"] < 1)
    off = [x["share"] for x in views if x["kind"] == "off"]
    print(f"guess_share: {len(views)} views, on-path r<1: {n_on_lt1}, off-path marked share mean "
          f"{np.mean(off) if off else float('nan'):.3f} ({LABEL}) -> {out / 'share.json'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
