"""A failed baseline is scored as the floor (step 40; docs/A1_FLOOR.md; PREREG section 4 "Failing cannot help").

  python -m afterframe.eval.floor_dev --name N --arm on_path|off_path --seed S --out DIR
      [--job-log A --job-log B] [--oracle-run R] [--refgeom-root runs/refgeom] [--sfm-root runs/sfm] [--only-first K] [--device cpu]

Writes DIR/scores.json in the schema `run_dev` writes: method `a1` IS the floor (the same object, as run_dev's failed
branch does), `a1_failed` true. Nulls that need A1's cameras (N0, N1, N1x4) do not exist for a failed scene: absent.
It acts on RECORDED evidence only (exactly these two, no flag):
  E1  the scene's own-camera record `<sfm-root>/.../sfm.json` (folder = `sfm_dev.own_dir`) says images_registered < a1.MIN_REGISTERED;
  E2  two DIFFERENT queue job logs (two files) that each hold the chain's line `FAILED N ARM S: training` (exit 5 of tools/a1_dev_chain.sh).
Exit codes: 0 written . 2 not a usable DEV scene (before any scene file is opened) . 3 refused (one line): no accepted evidence, a
real (a1_failed false) score file is already at DIR/scores.json, the arm's masks are absent. Scoring runs on the CPU (the floor
is a flat image: no model, no card).
"""
from __future__ import annotations

import argparse
import contextlib
import os
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np

ARMS = ("on_path", "off_path")


class Refused(Exception):
    """Exit 3, one line."""


@contextlib.contextmanager
def _no_cuda(on: bool):
    """metrics.lpips_map picks the card whenever torch.cuda.is_available(), whatever device the tensors are on and
    without a parameter (a file this step may not edit). The floor is a flat image: hide the card for the scoring."""
    import torch
    old = torch.cuda.is_available
    if on:
        torch.cuda.is_available = lambda: False
    try:
        yield
    finally:
        torch.cuda.is_available = old


def evidence(name, arm, seed, job_logs=(), sfm_root="runs/sfm"):
    """-> list of dicts {kind, file, field/line, ...}; [] when nothing qualifies. Reads only the files named."""
    from afterframe.methods import a1 as A1
    from afterframe.poses import sfm_dev
    found = []
    rec_path = Path(sfm_dev.own_dir(name, arm, seed, root=sfm_root)) / "sfm.json"
    if rec_path.exists():
        try:
            rec = json.loads(rec_path.read_text())
            n = int(rec["images_registered"])
        except (ValueError, KeyError, TypeError):
            n = None
        if n is not None and n < A1.MIN_REGISTERED:
            found.append({"kind": "E1", "file": str(rec_path), "field": "images_registered", "value": n,
                          "given": rec.get("images_given"), "bar": f"< {A1.MIN_REGISTERED}"})
    want = f"FAILED {name} {arm} {seed}: training"
    seen = {}
    for lg in job_logs:
        p = Path(lg)
        if not p.is_file():
            continue
        try:
            lines = p.read_text(errors="replace").splitlines()
        except OSError:
            continue
        for i, ln in enumerate(lines, 1):
            if ln.strip() == want:
                seen.setdefault(p.resolve(), {"file": str(p), "line": i, "text": want})
                break
    ids = {}
    for rp, e in seen.items():
        ids.setdefault(rp.name, e)                      # two copies of ONE job log are one failure
    if len(ids) >= 2:
        found.append({"kind": "E2", "logs": list(ids.values())})
    return found


def floor_scores(name, arm, seed, out, job_logs=(), oracle_run=None, refgeom_root="runs/refgeom", sfm_root="runs/sfm",
                 only_first=0, device="cpu", loader=None, arms_fn=None, load_photo=None):
    """The whole job. `loader` / `arms_fn` / `load_photo` are test hooks (a made-up scene); real runs leave them None."""
    import torch
    from afterframe.eval import align
    from afterframe.eval import metrics as M
    from afterframe.eval import run_dev as RD
    from afterframe.eval import run_scene as R
    from afterframe.eval.nulls import FloorNull
    from afterframe.methods import a1 as A1
    row = RD.refuse_unless_dev(name)                  # SystemExit(2) here, before any scene file
    if arm not in ARMS:
        raise Refused(f"arm must be one of {ARMS}")
    out = Path(out)
    ev = evidence(name, arm, seed, job_logs, sfm_root)
    if not ev:
        raise Refused(f"no accepted evidence that A1 failed {name} {arm} seed{seed}: need {sfm_root}/.. sfm.json with "
                      f"images_registered < {A1.MIN_REGISTERED} (E1) or two different queue logs with "
                      f"'FAILED {name} {arm} {seed}: training' (E2)")
    sp = out / "scores.json"
    if sp.exists():
        try:
            old = json.loads(sp.read_text())
            real = not bool(old["meta"].get("a1_failed"))
        except (ValueError, KeyError, TypeError):
            real = True                                 # unreadable = not ours to overwrite
        if real:
            raise Refused(f"{sp} already holds a real score (a1_failed is not true): never overwritten by a floor")
    try:
        ctx = RD.load_arm(name, arm, refgeom_root, loader=loader, arms_fn=arms_fn)
        scene, train, test_full = ctx["scene"], ctx["train"], ctx["test"]
        test = test_full[:only_first] if only_first else test_full
        src = RD.depth_source(ctx["mask_dir"])
        geo = RD.load_masks(ctx["mask_dir"], test, (scene.height, scene.width))
    except FileNotFoundError as e:
        raise Refused(f"the arm's masks are absent: {e}")
    dev = torch.device(device)
    images = load_photo or (lambda n: M.load_image(scene.image_dir / n))
    mean_rgb = torch.stack([images(n).reshape(-1, 3).mean(0) for n in train]).mean(0).tolist()
    ref_c2w = np.linalg.inv(scene.w2c[[scene.index(n) for n in train]])
    e1 = next((e for e in ev if e["kind"] == "E1"), None)
    registered = e1["value"] if e1 else None
    reason = (f"only {registered} photos registered (< {A1.MIN_REGISTERED})" if e1
              else "baseline training failed in two different queue jobs")
    sim = align.Sim3(1.0, np.eye(3), np.zeros(3))
    floor = FloorNull(list(train), ref_c2w, mean_rgb, device)
    methods = {"floor": floor}                       # a1 IS the floor (run_dev's failed branch: the same object); scored once, copied below
    ref_methods = {}
    if oracle_run:
        from afterframe.methods.splat_model import SplatModel
        ref_methods["oracle"] = SplatModel.from_run(oracle_run, device)
    with _no_cuda(device == "cpu"):
        records = RD.score_arm(test, scene, geo, images, methods, sim, mean_rgb, dev, ref_methods, 0, [], None)
    import copy
    for r in records:                                # CPU LPIPS is the whole cost: one scoring, `a1` = the identical numbers
        for k in ("methods", "unobserved", "whole_psnr"):
            r[k]["a1"] = copy.deepcopy(r[k]["floor"])
    a = SimpleNamespace(name=name, arm=arm, identity_null=False, pose_shift=0)
    meta = RD.meta_core(a, row, ctx, src, len(test), len(test_full))
    meta |= {"depth_source_N1": None,
             "split_info": {k: (float(v) if isinstance(v, np.floating) else v) for k, v in dict(ctx["info"]).items()},
             "steps": None, "seed": int(seed), "images": ctx["folder"], "a1_run": None, "stock_run": None, "oracle_run": oracle_run,
             "a1_label": "A1 failed this scene: scored as the mean-colour floor (PREREG section 4), by afterframe.eval.floor_dev",
             "pose_nudge_lr": align.DEFAULT_LR, "pose_nudge_steps": align.MAX_REFINE_STEPS,
             "registered": registered, "given": e1.get("given") if e1 and e1.get("given") is not None else len(train),
             "failed_names": [], "fit": {"photos_used": registered, "failed": True, "reason": reason},
             "a1_failed": True, "a1_failed_reason": reason, "floor_evidence": ev, "floor_tool": "afterframe.eval.floor_dev",
             "a1_extent": None, "a1_median_neighbour_spacing": None, "focal_a1": None, "focal_ref": float(scene.K[0][0, 0]),
             "train_mean_rgb": mean_rgb, "n_train": len(train), "pictures": [], "git": R._git(),
             "image_size": [scene.height, scene.width],
             "n_distinct_intrinsics": len({tuple(np.round(k.ravel(), 4)) for k in scene.K[[scene.index(n) for n in test]]})}
    out.mkdir(parents=True, exist_ok=True)
    sp.write_text(json.dumps({"meta": meta, "images": records}, indent=1, allow_nan=True, default=R._js))
    return json.loads(sp.read_text())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--arm", required=True, choices=ARMS)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--job-log", action="append", default=[])
    ap.add_argument("--oracle-run", default=None)
    ap.add_argument("--refgeom-root", default="runs/refgeom")
    ap.add_argument("--sfm-root", default="runs/sfm")
    ap.add_argument("--only-first", type=int, default=0, help="debug / known answers only: score the first K test photos")
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args(argv)
    if a.device == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = ""          # no CUDA context at all (the card belongs to the queue)
    try:
        d = floor_scores(a.name, a.arm, a.seed, a.out, a.job_log, a.oracle_run, a.refgeom_root, a.sfm_root, a.only_first, a.device)
    except Refused as e:
        print(f"REFUSED {a.name} {a.arm} {a.seed}: {e}")
        return 3
    f = d["images"][0]["methods"]["a1"]["refined"]
    print(f"floor scored for {a.name} {a.arm} seed{a.seed}: {len(d['images'])} photos, a1_failed true, "
          f"evidence {[e['kind'] for e in d['meta']['floor_evidence']]}, first photo primary psnr "
          f"{f.get('primary', {}).get('psnr')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
