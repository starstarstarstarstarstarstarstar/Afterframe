"""ONE scoring path for every usable DEV scene (step 28; docs/RUN_DEV.md).

  python -m afterframe.eval.run_dev --name NAME --arm on_path|off_path --seed S --a1-run RUN --out DIR
      [--oracle-run RUN] [--stock-run RUN] [--refgeom-root runs/refgeom] [--steps 30000]
      [--identity-null --ref-scores FILE] [--only-first N] [--score-only] [--pose-check RUN] [--pose-shift K]
  python -m afterframe.eval.run_dev --ready          # the readiness table of every usable DEV scene

Same scoring as `run_scene --cameras own` (it IMPORTS `score_own_core`, `own_values`, `checks_own`, `print_tables_own`,
`identity_compare` from there), but driven by the scene registry: scene folder = `registry.scene_dir(name)`, lists =
`scene_splits.arms(name)[arm]` (they must equal train.txt / test.txt of the mask folder, `refgeom_scene.arm_dirs`),
every test photo with ITS OWN intrinsics, one common image size. A scene outside the registry's DEV set is refused
before a single scene file is opened. Nothing here trains; no number about any method is decided here.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ARMS = ("on_path", "off_path")
READY_COLS = ("name", "kind", "arm", "train", "test", "size", "intrinsics", "masks", "depth_source", "own_cameras", "oracle_model")
POSE_CHECK_N = 6
POSE_CHECK_OFFSET = 10
POSE_CHECK_BAR_DB = 5.0     # FIXED before the first run: right pose must beat the wrong pose by this on every image


class DevRefusal(SystemExit):
    def __init__(self, msg):
        super().__init__(2)
        self.msg = msg


def refuse_unless_dev(name: str) -> dict:
    """Registry row of `name`; exit code 2 with one line unless it is a usable DEV scene. Opens no scene file."""
    from afterframe.ingest import registry
    try:
        r = registry.row(name)
    except (ValueError, KeyError) as e:       # pool names and unknown names raise inside the registry
        print(f"REFUSED: {e}", file=sys.stderr)
        raise DevRefusal(str(e))
    if r["set"] != "DEV" and not (r["set"] == "TEST" and registry.is_sealed_id(name)):   # a TEST row only came through the door
        msg = f"{name!r} is in the {r['set']} set: run_dev scores DEV scenes only"
        print(f"REFUSED: {msg}", file=sys.stderr)
        raise DevRefusal(msg)
    if not r["usable"]:
        msg = f"{name!r} is not usable: {r['usable_note']}"
        print(f"REFUSED: {msg}", file=sys.stderr)
        raise DevRefusal(msg)
    return r


def load_arm(name: str, arm: str, refgeom_root="runs/refgeom", loader=None, arms_fn=None):
    """-> dict(scene, train, test, info, mask_dir, folder). Raises when the canonical lists differ from the mask folder's."""
    from afterframe.eval import refgeom_scene, scene_splits
    from afterframe.ingest import registry
    from afterframe.ingest.colmap_scene import load_colmap_scene, read_list
    refuse_unless_dev(name)
    assert arm in ARMS, f"--arm must be one of {ARMS}"
    d, folder = registry.scene_dir(name)
    scene = (loader or load_colmap_scene)(d, images=folder)
    a = (arms_fn or scene_splits.arms)(name)
    train, test = list(a[arm][0]), list(a[arm][1])
    md = refgeom_scene.arm_dirs(name, refgeom_root)[arm]
    for fn, want in (("train.txt", train), ("test.txt", test)):
        p = Path(md) / fn
        if not p.exists():
            raise FileNotFoundError(f"{name}/{arm}: mask folder list {p} is missing")
        got = read_list(p)
        if got != want:
            raise ValueError(f"{name}/{arm}: scene_splits.arms gives {len(want)} names in {fn}, the mask folder {p} has {len(got)} "
                             f"({len(set(want) ^ set(got))} differ): never a silent choice")
    return {"scene": scene, "train": train, "test": test, "info": a.get("info", {}),
            "mask_dir": Path(md), "folder": folder}


def load_masks(mask_dir, test, size):
    """name -> {observed, novelty_deg, unknown}; a missing file raises naming it; masks must have the common image size."""
    geo = {}
    for n in test:
        p = Path(mask_dir) / f"{Path(n).stem}.npz"
        if not p.exists():
            raise FileNotFoundError(f"mask file missing for test image {n}: {p}")
        z = np.load(p)
        g = {k: z[k] for k in ("observed", "novelty_deg", "unknown")}
        if g["observed"].shape != tuple(size):
            raise ValueError(f"{p}: mask is {g['observed'].shape}, the scene's common image size is {tuple(size)}")
        geo[n] = g
    return geo


def depth_source(mask_dir) -> str:
    """READ from the mask folder's summary.json, never typed."""
    p = Path(mask_dir) / "summary.json"
    if not p.exists():
        raise FileNotFoundError(f"{p} missing: the masks' depth source is unknown")
    return json.loads(p.read_text())["depth_source"]


def merge_ref_records(records, ref_records):
    """Put the reference-frame methods ('oracle', 'stock_refposes') beside the A1-frame ones in every record."""
    assert [r["image"] for r in records] == [r["image"] for r in ref_records], "reference-frame pass scored other images"
    for r, q in zip(records, ref_records):
        for m in q["methods"]:
            if m.startswith("check_"):
                continue
            for key in ("methods", "unobserved", "whole_psnr", "pose_info"):
                if m in q[key]:
                    r[key][m] = q[key][m]
    return records


def score_arm(test, scene, geo, load_photo, methods, sim, mean_rgb, dev, ref_methods=None, pose_shift=0, pick=(), strip_cb=None, sink=None):
    """The scoring: A1-frame methods under `sim`, reference-frame methods under the identity similarity, merged.
    Every test photo uses ITS OWN intrinsics (`scene.K[i]`); every loaded photo must have the scene's one image size.
    `pose_shift` (debug): each image is scored at the pose of the test image `pose_shift` places on."""
    from afterframe.eval import align
    from afterframe.eval.run_scene import score_own_core
    size = (scene.height, scene.width)
    full = list(test)
    shifted = {n: full[(i + pose_shift) % len(full)] for i, n in enumerate(full)}

    def photo(n):
        p = load_photo(n)
        assert tuple(p.shape[:2]) == tuple(size), f"{n}: photo is {tuple(p.shape[:2])}, the scene's common size is {size}"
        return p

    K_of = lambda n: scene.K[scene.index(n)]
    w2c_of = lambda n: scene.w2c[scene.index(shifted[n])]
    records = score_own_core(full, K_of, w2c_of, photo, lambda n: geo[n], methods, sim, mean_rgb, dev, size, list(pick), strip_cb, sink)
    if ref_methods:
        ident = align.Sim3(1.0, np.eye(3), np.zeros(3))
        ref_records = score_own_core(full, K_of, w2c_of, photo, lambda n: geo[n], ref_methods, ident, mean_rgb, dev, size, [], None, sink)
        merge_ref_records(records, ref_records)
    return records


def render_arm(test, scene, load_photo, methods, sim, dev, ref_methods, sink):
    """Render stage: the files of `render_files` for A1-frame methods (under `sim`) and reference-frame methods (identity); no score."""
    from afterframe.eval import align
    from afterframe.eval.run_scene import render_own_core
    size = (scene.height, scene.width)
    K_of = lambda n: scene.K[scene.index(n)]
    w2c_of = lambda n: scene.w2c[scene.index(n)]

    def photo(n):
        p = load_photo(n)
        assert tuple(p.shape[:2]) == tuple(size), f"{n}: photo is {tuple(p.shape[:2])}, the scene's common size is {size}"
        return p

    render_own_core(list(test), K_of, w2c_of, photo, methods, sim, dev, size, sink)
    if ref_methods:
        render_own_core(list(test), K_of, w2c_of, photo, ref_methods, align.Sim3(1.0, np.eye(3), np.zeros(3)), dev, size, sink)


def finish_arm(a, ctx, row, src, geo, images, methods, sim, mean_rgb, ref_methods, meta, dev, pick=(), strip_cb=None, test=None):
    """The three live modes, after the models exist. default: score in memory. `--renders-out` alone: score in memory AND write the
    files. `--render-only --renders-out`: write the files, score nothing, write no scores.json (-> None)."""
    from afterframe.eval import render_files as RF
    from afterframe.eval import run_scene as R
    scene = ctx["scene"]
    test = list(test if test is not None else ctx["test"])
    sink = None
    if getattr(a, "renders_out", None):
        if a.pose_shift:
            raise SystemExit("--pose-shift is a scoring debug option: renders of record are made at the reference poses")
        sink = RF.RenderWriter(a.renders_out, (scene.height, scene.width), mean_rgb, run_meta=meta)
    if getattr(a, "render_only", False):
        render_arm(test, scene, images, methods, sim, dev, ref_methods, sink)
        sink.finish()
        return None
    records = score_arm(test, scene, geo, images, methods, sim, mean_rgb, dev, ref_methods, a.pose_shift, pick, strip_cb, sink)
    if sink is not None:
        sink.finish()
        meta = meta | {"renders_dir": str(a.renders_out), "scored_from": "memory"}
    (Path(a.out) / "scores.json").write_text(json.dumps({"meta": meta, "images": records}, indent=1, allow_nan=True, default=R._js))
    return json.loads((Path(a.out) / "scores.json").read_text())


def score_from_files(a, ctx=None, dev=None):
    """Scoring stage: opens the test photos, the masks and the render files; loads no model, never renders, never nudges, opens no
    training image. A file that is missing / unreadable / of another size, or an image without files: REFUSED, no scores.json."""
    import torch
    from afterframe.eval import metrics as M
    from afterframe.eval import render_files as RF
    from afterframe.eval import run_scene as R
    row = refuse_unless_dev(a.name)
    ctx = ctx or load_arm(a.name, a.arm, a.refgeom_root)
    scene = ctx["scene"]
    test_full = ctx["test"]
    test = test_full[:a.only_first] if a.only_first else test_full
    size = (scene.height, scene.width)
    src = depth_source(ctx["mask_dir"])
    geo = load_masks(ctx["mask_dir"], test, size)
    rd = RF.RenderReader(a.from_renders, size, test)
    run = dict(rd.run)
    if run.get("name") != a.name or run.get("arm") != a.arm:
        RF.refuse(f"{a.from_renders}: the files were rendered for {run.get('name')}/{run.get('arm')}, not {a.name}/{a.arm}")
    dev = dev or torch.device("cpu")
    photo = lambda n: M.load_image(scene.image_dir / n)

    def checked(n):
        p = photo(n)
        assert tuple(p.shape[:2]) == tuple(size), f"{n}: photo is {tuple(p.shape[:2])}, the scene's common size is {size}"
        return p

    records = R.score_own_core(test, None, None, checked, lambda n: geo[n], None, None, rd.mean_rgb, dev, size, [], None, files=rd)
    meta = run | {"renders_dir": str(a.from_renders), "scored_from": "files", "render_commit": rd.commit}
    (Path(a.out) / "scores.json").write_text(json.dumps({"meta": meta, "images": records}, indent=1, allow_nan=True, default=R._js))
    return json.loads((Path(a.out) / "scores.json").read_text())


def meta_core(a, row, ctx, src, n_test, n_test_full):
    """The meta keys run_dev adds to run_scene's own-camera schema (`scene` / `split` kept so print_tables_own works)."""
    return {"scene": a.name, "name": a.name, "seed": int(a.seed), "dataset": row["dataset"], "set": row["set"], "capture_kind": row["kind"],
            "split": a.arm, "arm": a.arm, "cameras": "own", "identity_null": bool(a.identity_null), "pose_shift": a.pose_shift,
            "mask_dir": str(ctx["mask_dir"]), "depth_source_masks": src, "n_test": n_test, "n_test_full_arm": n_test_full}


# ---------------------------------------------------------------------------------------------------- GPU orchestration
def run_dev(a):
    import torch
    from afterframe.eval import align
    from afterframe.eval import curves as C
    from afterframe.eval import metrics as M
    from afterframe.eval import run_scene as R
    from afterframe.eval.nulls import FloorNull, NearestFrame, Reprojected, SplatDepth
    from afterframe.ingest import registry
    from afterframe.methods import a1 as A1
    from afterframe.methods.splat_model import SplatModel
    row = refuse_unless_dev(a.name)
    dev = torch.device("cuda")
    out = Path(a.out)
    if not getattr(a, "render_only", False):
        (out / "strips").mkdir(parents=True, exist_ok=True)
        (out / "result.txt").unlink(missing_ok=True)
    ctx = load_arm(a.name, a.arm, a.refgeom_root)
    scene, train, test_full = ctx["scene"], ctx["train"], ctx["test"]
    test = test_full[:a.only_first] if a.only_first else test_full
    src = depth_source(ctx["mask_dir"])
    geo = load_masks(ctx["mask_dir"], test, (scene.height, scene.width))
    cfg = json.loads((Path(a.a1_run) / "config.json").read_text())
    assert cfg["steps"] == a.steps and cfg["seed"] == a.seed, "A1 run config != --steps/--seed"
    assert set(cfg["train_names"]) <= set(train), "A1 run trained on a photo outside this arm's training list"
    images = lambda n: M.load_image(scene.image_dir / n)
    mean_rgb = torch.stack([images(n).reshape(-1, 3).mean(0) for n in train]).mean(0).tolist()
    ref_c2w_of = lambda names: np.linalg.inv(scene.w2c[[scene.index(n) for n in names]])
    a1m = A1.A1Model.load(a.a1_run, train, "cuda")
    ref_c2w = ref_c2w_of(a1m.train_names)
    rep = A1.fit_report(a1m.train_c2w, ref_c2w)
    print("A1 fit (reference -> A1 frame):", A1.printable(rep))
    print(f"registered {len(a1m.train_names)} / given {len(train)}; failed to register: {a1m.failed_names[:10]}")
    failed = rep["failed"]
    if failed:                                    # as run_own: a failed scene is scored as the floor
        print("A1 FAILED for this scene -> scored as the floor:", rep["reason"])
        sim = align.Sim3(1.0, np.eye(3), np.zeros(3))
        methods = {"floor": FloorNull(list(train), ref_c2w_of(train), mean_rgb, "cuda")}
        methods["a1"] = methods["floor"]
    else:
        sim, tr_c2w, tr_K = rep["sim"], a1m.train_c2w, a1m.train_K
        depth = SplatDepth(a1m)
        ext = a1m.scene_extent()
        methods = {"floor": FloorNull(a1m.train_names, tr_c2w, mean_rgb, "cuda"),
                   "N0": NearestFrame(a1m.train_names, tr_c2w, tr_K, images, ext, "cuda"),
                   "N1": Reprojected(a1m.train_names, tr_c2w, tr_K, images, depth, mean_rgb, 1, extent=ext, device="cuda"),
                   "N1x4": Reprojected(a1m.train_names, tr_c2w, tr_K, images, depth, mean_rgb, 4, extent=ext, device="cuda"),
                   "a1": a1m}
    ref_methods = {}
    if a.oracle_run:
        ocfg = json.loads((Path(a.oracle_run) / "config.json").read_text())
        assert set(ocfg["train_names"]) == set(scene.names), "--oracle-run was not trained on ALL images of the scene"
        ref_methods["oracle"] = SplatModel.from_run(a.oracle_run, "cuda")
    if a.stock_run:
        scfg = json.loads((Path(a.stock_run) / "config.json").read_text())
        assert list(scfg["train_names"]) == train or set(scfg["train_names"]) == set(train), \
            "--stock-run was not trained on exactly this arm's training list"
        ref_methods["stock_refposes"] = SplatModel.from_run(a.stock_run, "cuda")
    stock = ref_methods.get("stock_refposes") or (a1m if a.identity_null else None)
    stock_sim = None
    if stock is not None:
        stock_sim = align.align_cameras(stock.train_c2w, ref_c2w_of(stock.train_names))
    prim_px = {n: int((M.band_index(torch.from_numpy(g["novelty_deg"])) >= C.FIRST_PRIMARY_BAND).sum()) for n, g in geo.items()}
    pick = sorted(test, key=lambda n: -prim_px[n])[:2]

    def strip_cb(name, photo, imgs, g, K, w2c):        # repeated from run_own: photo | A1 raw | A1 refined | stock | novelty
        panels = [imgs["raw"], imgs["refined"]]
        if stock is not None:
            if stock is a1m and not failed:
                panels.append(imgs["refined"])
            else:
                w2c_ref = align.ref_pose_in_method_frame(stock_sim, scene.w2c[scene.index(name)])
                w2c_r, _ = align.refine_test_pose(stock, K, w2c_ref, photo, align.MAX_REFINE_STEPS, align.DEFAULT_LR)
                pr = stock.render(K, w2c_r, scene.width, scene.height)["rgb"].detach().float().clamp(0, 1)
                Mx, bx = align.fit_colour(pr, photo)
                panels.append(align.apply_colour(pr, Mx, bx))
        R._strip(photo, panels, torch.from_numpy(g["novelty_deg"]), torch.from_numpy(g["observed"]),
                 out / "strips" / f"{Path(name).stem}_photo_A1raw_A1refined_stockrefposesrefined_novelty.png")

    spacing = None if failed else A1.median_neighbour_spacing(a1m.train_c2w)
    meta = meta_core(a, row, ctx, src, len(test), len(test_full))
    meta |= {"depth_source_N1": "A1 model depth (A1 frame)",
            "split_info": {k: (float(v) if isinstance(v, np.floating) else v) for k, v in dict(ctx["info"]).items()},
            "steps": a.steps, "seed": a.seed, "images": ctx["folder"], "a1_run": a.a1_run, "stock_run": a.stock_run,
            "oracle_run": a.oracle_run, "a1_label": "A1: cameras estimated from the training photos alone, then the stock trainer",
            "pose_nudge_lr": align.DEFAULT_LR, "pose_nudge_steps": align.MAX_REFINE_STEPS,
            "registered": len(a1m.train_names), "given": len(train), "failed_names": a1m.failed_names,
            "fit": A1.printable(rep), "a1_failed": failed, "a1_extent": None if failed else a1m.scene_extent(),
            "a1_median_neighbour_spacing": spacing, "focal_a1": float(a1m.train_K[0][0, 0]), "focal_ref": float(scene.K[0][0, 0]),
            "train_mean_rgb": mean_rgb, "n_train": len(train),
            "pictures": pick, "git": R._git(), "image_size": [scene.height, scene.width],
            "n_distinct_intrinsics": len({tuple(np.round(k.ravel(), 4)) for k in scene.K[[scene.index(n) for n in test]]})}
    return finish_arm(a, ctx, row, src, geo, images, methods, sim, mean_rgb, ref_methods, meta, dev, pick, strip_cb, test)


def pseudo_ref(data):
    """scores.json-shaped 'reference' for checks_own when the run carried a stock-refposes model: stock = stock_refposes."""
    if not data["images"] or "stock_refposes" not in data["images"][0]["methods"]:
        return None
    return {"images": [{"image": r["image"], "counted": r["counted"],
                        "methods": {"stock": r["methods"]["stock_refposes"], "N1": r["methods"]["N1"]}} for r in data["images"]]}


def checks_dev(data, ref_data=None):
    """`checks_own`, with the A1-against-stock-refposes check dropped when no reference model was in the run."""
    from afterframe.eval import run_scene as R
    res = R.checks_own(data, ref_data or pseudo_ref(data) or {"images": [{"image": r["image"], "methods": {"stock": r["methods"]["a1"], "N1": r["methods"]["N1"]}}
                                                                          for r in data["images"]]})
    if ref_data is None and pseudo_ref(data) is None:
        res = [c for c in res if not c["check"].startswith("A1 refined is not more than")]
    return res


def print_dev(data, ref_data=None):
    from afterframe.eval import curves as C
    from afterframe.eval import run_scene as R
    meta = data["meta"]
    R.print_tables_own(data, None)
    print(f"[run_dev] {meta.get('name', meta['scene'])} arm={meta.get('arm', meta['split'])} dataset={meta.get('dataset')} kind={meta.get('capture_kind')} "
          f"masks={meta.get('mask_dir')} depth source={meta.get('depth_source_masks')} pose_shift={meta.get('pose_shift', 0)}")
    cols = list(C.BAND_KEYS) + [C.PRIMARY]
    for m in ("oracle", "stock_refposes"):
        if data["images"] and m in data["images"][0]["methods"]:
            print(f"\nPSNR dB refined, reference frame: {m}")
            for c in cols:
                v = C.scene_values(data["images"], m, "refined")[c]
                print(f"  {C.LABEL[c]:>8} {C.fmt(v['psnr']):>8} n={v['n_images']}")
    print("\nchecks:")
    for c in checks_dev(data, ref_data):
        print(f"  [{'PASS' if c['passed'] else ('n/a' if c['passed'] is None else 'FAIL')}] {c['check']}: {c['detail']}")


# ---------------------------------------------------------------------------------------------------- pose check
def pose_check(a):
    """Whole-image PSNR of model RUN (all-images, reference frame) drawn through THIS module's loader at the right pose
    and at the pose of the image POSE_CHECK_OFFSET places on in the full list. Needs no masks. -> list of per-image dicts."""
    import torch
    from afterframe.eval import metrics as M
    from afterframe.methods.splat_model import SplatModel
    ctx = _arm_lists_only(a.name, a.arm)
    scene, test = ctx["scene"], ctx["test"][:POSE_CHECK_N]
    model = SplatModel.from_run(a.pose_check, "cuda")
    missing = [n for n in test if n not in set(model.train_names)]
    assert not missing, f"model {a.pose_check} was not trained on {missing[:3]}: pose check needs an all-images model"
    rows = []
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    pics = []
    for n in test:
        i = scene.index(n)
        j = (i + POSE_CHECK_OFFSET) % len(scene.names)
        photo = M.load_image(scene.image_dir / n).to("cuda")
        assert tuple(photo.shape[:2]) == (scene.height, scene.width), f"{n}: photo size differs from the scene's"
        K = scene.K[i]
        ones = torch.ones(photo.shape[:2], dtype=torch.bool, device="cuda")
        r = {"image": n, "wrong_pose_image": scene.names[j]}
        imgs = {}
        for tag, w2c in (("right", scene.w2c[i]), ("wrong", scene.w2c[j])):
            img = model.render(K, w2c, scene.width, scene.height)["rgb"].detach().float().clamp(0, 1)
            imgs[tag] = img
            r[f"psnr_{tag}"] = float(M.masked_psnr(img, photo, ones)[0])
        r["gap_db"] = r["psnr_right"] - r["psnr_wrong"]
        rows.append(r)
        if len(pics) < 1:
            pics.append((photo, imgs))
    res = {"name": a.name, "arm": a.arm, "model": a.pose_check, "offset": POSE_CHECK_OFFSET, "bar_db": POSE_CHECK_BAR_DB,
           "images": rows, "min_gap_db": min(r["gap_db"] for r in rows), "passed": all(r["gap_db"] >= POSE_CHECK_BAR_DB for r in rows)}
    (out / "pose_check.json").write_text(json.dumps(res, indent=1))
    import cv2
    photo, imgs = pics[0]
    u8 = lambda t: (t.clamp(0, 1).cpu().numpy() * 255 + 0.5).astype(np.uint8)[..., ::-1]
    row = np.concatenate([u8(photo), u8(imgs["right"]), u8(imgs["wrong"])], 1)
    s = min(1.0, 1500 / row.shape[1])
    cv2.imwrite(str(out / f"pose_check_{a.name}.png"), cv2.resize(row, None, fx=s, fy=s, interpolation=cv2.INTER_AREA))
    for r in rows:
        print(f"  {a.name} {r['image']}: right {r['psnr_right']:.2f} dB, wrong ({r['wrong_pose_image']}) {r['psnr_wrong']:.2f} dB, gap {r['gap_db']:.2f}")
    print(f"POSE CHECK {a.name} {'PASS' if res['passed'] else 'FAIL'} min_gap_db={res['min_gap_db']:.2f} (bar {POSE_CHECK_BAR_DB})")
    return res


def _arm_lists_only(name, arm):
    """Scene + the arm's lists from scene_splits (no masks needed)."""
    from afterframe.eval import scene_splits
    from afterframe.ingest import registry
    from afterframe.ingest.colmap_scene import load_colmap_scene
    refuse_unless_dev(name)
    d, folder = registry.scene_dir(name)
    a = scene_splits.arms(name)
    return {"scene": load_colmap_scene(d, images=folder), "train": list(a[arm][0]), "test": list(a[arm][1]), "folder": folder}


# ---------------------------------------------------------------------------------------------------- readiness (B1)
def readiness_row(name, refgeom_root="runs/refgeom"):
    """One row. A list that does not match a mask folder's lists is a FINDING: the row says so and carries no mask claim."""
    from afterframe.eval import refgeom_scene, scene_splits
    from afterframe.ingest import registry
    from afterframe.ingest.colmap_scene import load_colmap_scene, read_list
    refuse_unless_dev(name)
    d, folder = registry.scene_dir(name)
    sc = load_colmap_scene(d, images=folder)
    a = scene_splits.arms(name)
    dirs = refgeom_scene.arm_dirs(name, refgeom_root)
    sfm = registry._where(name, "sfm")
    own = sorted(p.parent.name for p in sfm.glob("*/sfm.json")) if sfm.exists() else []
    oracle = registry._where(name, "dev") / "ref_oracle_s0" / "ckpt.pt"
    if name == "garden" and not oracle.exists():
        oracle = Path("runs/oracle_garden/ckpt.pt")
    rows, findings = [], []
    for arm in ARMS:
        tr, te = a[arm]
        md = dirs[arm]
        have = sum(1 for n in te if (md / f"{Path(n).stem}.npz").exists()) if md.exists() else 0
        src, status = "-", f"none ({have}/{len(te)} files)" if have == 0 else f"{have}/{len(te)}"
        if md.exists() and (md / "train.txt").exists():
            ok = read_list(md / "train.txt") == list(tr) and read_list(md / "test.txt") == list(te)
            if not ok:
                findings.append(f"FINDING {name}/{arm}: the lists of scene_splits.arms differ from {md}/train.txt, test.txt")
                status = "LIST MISMATCH"
            elif (md / "summary.json").exists():
                src = depth_source(md)
        rows.append({"name": name, "kind": registry.capture_kind(name), "arm": arm, "train": len(tr), "test": len(te),
                     "size": f"{sc.width}x{sc.height}", "intrinsics": len({tuple(np.round(k.ravel(), 4)) for k in sc.K}),
                     "masks": status, "depth_source": src, "own_cameras": ",".join(own) or "no",
                     "oracle_model": "yes" if oracle.exists() else "no"})
    return rows, findings


def readiness(refgeom_root="runs/refgeom", out_tsv="runs/rundev_check/ready.tsv"):
    from afterframe.ingest import registry
    names = registry.scenes(set="DEV", usable_only=True)
    print(f"usable DEV scenes ({len(names)}): {', '.join(names)}")
    table, findings = [], []
    for n in names:
        try:
            r, f = readiness_row(n, refgeom_root)
            table += r
            findings += f
        except Exception as e:      # one scene's trouble never stops the table
            findings.append(f"FINDING {n}: {type(e).__name__}: {e}")
    lines = ["\t".join(READY_COLS)] + ["\t".join(str(r[c]) for c in READY_COLS) for r in table]
    Path(out_tsv).parent.mkdir(parents=True, exist_ok=True)
    Path(out_tsv).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    for f in findings:
        print(f)
    return names, table, findings


# ---------------------------------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--name")
    ap.add_argument("--arm", choices=ARMS, default="off_path")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--a1-run")
    ap.add_argument("--out")
    ap.add_argument("--oracle-run")
    ap.add_argument("--stock-run")
    ap.add_argument("--refgeom-root", default="runs/refgeom")
    ap.add_argument("--steps", type=int, default=30000)
    ap.add_argument("--identity-null", action="store_true")
    ap.add_argument("--ref-scores")
    ap.add_argument("--only-first", type=int, default=0)
    ap.add_argument("--score-only", action="store_true")
    ap.add_argument("--pose-check")
    ap.add_argument("--pose-shift", type=int, default=0)
    ap.add_argument("--ready", action="store_true")
    ap.add_argument("--render-only", action="store_true", help="render stage: write the render files (needs --renders-out), score nothing")
    ap.add_argument("--renders-out", help="DIR for the render files; without --render-only the run also scores in memory")
    ap.add_argument("--from-renders", help="scoring stage: score the files of DIR (no model, no --a1-run)")
    a = ap.parse_args(argv)
    if a.ready:
        readiness(a.refgeom_root)
        return 0
    assert a.name and a.out, "--name and --out are required"
    if a.render_only and not a.renders_out:
        ap.error("--render-only needs --renders-out DIR")
    if a.from_renders and (a.render_only or a.renders_out or a.score_only or a.pose_check or a.pose_shift):
        ap.error("--from-renders cannot be combined with --render-only, --renders-out, --score-only, --pose-check or --pose-shift")
    if a.render_only and (a.score_only or a.pose_check or a.pose_shift):
        ap.error("--render-only cannot be combined with --score-only, --pose-check or --pose-shift")
    from afterframe.ingest import registry
    try:
        registry.refuse_bare_in_sealed(a.name)
    except ValueError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        raise DevRefusal(str(e))
    refuse_unless_dev(a.name)
    if a.pose_check:
        res = pose_check(a)
        return 0 if res["passed"] else 1
    out = Path(a.out)
    ref_data = json.loads(Path(a.ref_scores).read_text()) if a.ref_scores else None
    if a.from_renders:
        out.mkdir(parents=True, exist_ok=True)
        data = score_from_files(a)
        print(f"(--from-renders: scored the files of {a.from_renders}; no model was loaded and nothing was rendered)")
    elif a.score_only:
        data = json.loads((out / "scores.json").read_text())
        print("(--score-only: tables re-computed from the saved per-image scores; nothing was re-rendered)")
    else:
        assert a.a1_run, "--a1-run is required"
        data = run_dev(a)
        if data is None:                  # --render-only: files written, nothing scored
            print(f"(--render-only: render files written to {a.renders_out}; nothing was scored)")
            return 0
    data["checks"] = checks_dev(data, ref_data if a.identity_null else None)
    (out / "scores.json").write_text(json.dumps(data, indent=1, allow_nan=True, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    print_dev(data, ref_data if a.identity_null else None)
    if data["meta"].get("identity_null"):
        from afterframe.eval import run_scene as R
        assert ref_data is not None, "--identity-null needs --ref-scores"
        got = {r["image"] for r in data["images"]}
        ok, worst, lines = R.identity_compare(data, ref_data)
        dmax = max([float(l.split("worst image diff ")[1].split(" dB")[0]) for l in lines] or [0.0])
        text = "\n".join(lines) + "\n" + f"RUNDEV IDENTITY {'PASS' if ok and dmax <= R.IDENTITY_TOL_DB else 'FAIL'} max_abs_diff_db={dmax:.5f} n_images={len(got)}\n"
        (out / "result.txt").write_text(text)
        print(text)
        return 0 if ok and dmax <= R.IDENTITY_TOL_DB else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
