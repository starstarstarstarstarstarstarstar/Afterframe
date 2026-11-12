"""A failed baseline is scored as the floor (step 40; docs/A1_FLOOR.md; PREREG section 4 "Failing cannot help").

  python -m afterframe.eval.floor_dev --name N --arm on_path|off_path --seed S --out DIR
      [--job-log A --job-log B] [--oracle-run R] [--refgeom-root runs/refgeom] [--sfm-root runs/sfm] [--only-first K] [--device cpu]

Writes DIR/scores.json in the schema `run_dev` writes: method `a1` IS the floor (the same object, as run_dev's failed
branch does), `a1_failed` true. Nulls that need A1's cameras (N0, N1, N1x4) do not exist for a failed scene: absent.
It acts on RECORDED evidence only (exactly these three, no flag; PREREG section 4 "Produces no model" (a), (c), (b)):
  E1  the scene's own-camera record `<sfm-root>/.../sfm.json` (folder = `sfm_dev.own_dir`) says images_registered < a1.MIN_REGISTERED;
  E2  two DIFFERENT queue job logs (two files) that each hold the chain's line `FAILED N ARM S: training` (exit 5 of tools/a1_dev_chain.sh)
      AND that `failure_cause.classify` calls "oom_method" or "training_failed". An "oom_environment" log (a CUDA out-of-memory
      error whose own message lists the OTHER processes on the card at more than 3,072 MiB) is listed as "environment failure - re-run"
      and never counts;
  E3  two separate camera-estimation logs (`--camera-log`, one file per run: `runs/sfm/fleet*/<scene>_<arm>_s<seed>.log`; two-pass scenes
      also accept the other arm's name, the folder is shared) that each end in the traceback `RuntimeError: no reconstruction` out of
      `afterframe/poses/sfm.py` (the mapper ran to its end and returned nothing; run_sfm then writes no sfm.json), with different
      content, and no sfm.json that registers >= a1.MIN_REGISTERED photos.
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


def _camera_log_names(name, arm, seed):
    """File-name prefixes a camera log of this scene+arm+seed may carry (`<name>_<arm>_s<seed>`); a two-pass scene shares ONE
    camera folder between its arms, so either arm's name is that scene's log."""
    arms = [arm]
    try:
        from afterframe.ingest import registry
        if registry.capture_kind(name) != "one-pass":
            arms = list(ARMS)
    except Exception:
        pass
    return [f"{name}_{a}_s{int(seed)}" for a in arms]


def evidence_detail(name, arm, seed, job_logs=(), sfm_root="runs/sfm", camera_logs=()):
    """-> {found: [E1/E2/E3 dicts], counted: n of E2 logs that count, environment: [dicts], camera_runs: n E3 logs}."""
    from afterframe.eval import failure_cause as FC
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
    seen, env = {}, {}
    for lg in job_logs:
        p = Path(lg)
        if not p.is_file():
            continue
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        lines = text.splitlines()
        for i, ln in enumerate(lines, 1):
            if ln.strip() == want:
                c = FC.classify(text)
                row = {"file": str(p), "line": i, "text": want, "cause": c["kind"], "others_mib": c["others_mib"]}
                if c["kind"] in FC.COUNTED:
                    seen.setdefault(p.resolve(), row)
                elif c["kind"] == "oom_environment":
                    env.setdefault(p.resolve(), row | {"note": "environment failure - re-run"})
                break
    ids = {}
    for rp, e in seen.items():
        ids.setdefault(rp.name, e)                      # two copies of ONE job log are one failure
    if len(ids) >= 2:
        found.append({"kind": "E2", "logs": list(ids.values())})
    # E3: camera estimation ran to its end and found nothing, in two separate runs
    prefixes = _camera_log_names(name, arm, seed)
    runs = {}
    for lg in camera_logs:
        p = Path(lg)
        if not p.is_file() or not any(p.name.startswith(x) for x in prefixes):
            continue
        try:
            text = p.read_text(errors="replace")
        except OSError:
            continue
        i = text.rfind("RuntimeError: no reconstruction")
        if i >= 0 and "poses/sfm.py" in text[:i] and text[i:].strip().splitlines()[0].strip() == "RuntimeError: no reconstruction":
            import hashlib
            runs.setdefault(hashlib.sha256(text.encode()).hexdigest(), {"file": str(p), "text": "RuntimeError: no reconstruction"})
    good = False
    if rec_path.exists():
        try:
            good = int(json.loads(rec_path.read_text())["images_registered"]) >= A1.MIN_REGISTERED
        except (ValueError, KeyError, TypeError):
            good = False
    if len(runs) >= 2 and not good:
        found.append({"kind": "E3", "logs": list(runs.values()), "registered": 0})
    return {"found": found, "counted": len(ids), "environment": list(env.values()), "camera_runs": len(runs)}


def evidence(name, arm, seed, job_logs=(), sfm_root="runs/sfm", camera_logs=()):
    """-> list of dicts {kind, file, field/line, ...}; [] when nothing qualifies. Reads only the files named."""
    return evidence_detail(name, arm, seed, job_logs, sfm_root, camera_logs)["found"]


def floor_scores(name, arm, seed, out, job_logs=(), oracle_run=None, refgeom_root="runs/refgeom", sfm_root="runs/sfm",
                 only_first=0, device="cpu", loader=None, arms_fn=None, load_photo=None, camera_logs=()):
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
    det = evidence_detail(name, arm, seed, job_logs, sfm_root, camera_logs)
    ev = det["found"]
    if not ev:
        envs = "".join(f"; environment failure - re-run: {e['file']} (others held {e['others_mib']:.0f} MiB)" for e in det["environment"])
        raise Refused(f"no accepted evidence that A1 failed {name} {arm} seed{seed}: need {sfm_root}/.. sfm.json with "
                      f"images_registered < {A1.MIN_REGISTERED} (E1), two different queue logs with "
                      f"'FAILED {name} {arm} {seed}: training' that are not environment failures (E2), or two camera logs "
                      f"ending 'RuntimeError: no reconstruction' (E3) - no evidence ({det['counted']} counted, "
                      f"{len(det['environment'])} environment){envs}")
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
    e3 = next((e for e in ev if e["kind"] == "E3"), None)
    registered = e1["value"] if e1 else (0 if e3 else None)
    reason = (f"only {registered} photos registered (< {A1.MIN_REGISTERED})" if e1
              else "camera estimation returned no reconstruction in two separate runs" if e3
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
    a = SimpleNamespace(name=name, arm=arm, identity_null=False, pose_shift=0, seed=seed)
    meta = RD.meta_core(a, row, ctx, src, len(test), len(test_full))
    meta |= {"depth_source_N1": None,
             "split_info": {k: (float(v) if isinstance(v, np.floating) else v) for k, v in dict(ctx["info"]).items()},
             "steps": None, "seed": int(seed), "images": ctx["folder"], "a1_run": None, "stock_run": None, "oracle_run": oracle_run,
             "a1_label": "A1 failed this scene: scored as the mean-colour floor (PREREG section 4), by afterframe.eval.floor_dev",
             "pose_nudge_lr": align.DEFAULT_LR, "pose_nudge_steps": align.MAX_REFINE_STEPS,
             "registered": registered, "given": e1.get("given") if e1 and e1.get("given") is not None else len(train),
             "failed_names": [], "fit": {"photos_used": registered, "failed": True, "reason": reason},
             "a1_failed": True, "a1_failed_reason": reason, "floor_evidence": ev, "floor_environment_failures": det["environment"], "floor_tool": "afterframe.eval.floor_dev",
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
    ap.add_argument("--camera-log", action="append", default=[], help="a camera-estimation log (one file per run): E3")
    ap.add_argument("--oracle-run", default=None)
    ap.add_argument("--refgeom-root", default="runs/refgeom")
    ap.add_argument("--sfm-root", default="runs/sfm")
    ap.add_argument("--only-first", type=int, default=0, help="debug / known answers only: score the first K test photos")
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args(argv)
    from afterframe.ingest import registry
    try:
        registry.refuse_bare_in_sealed(a.name)           # R3: a sealed run does not read DEV / VAL scenes
    except ValueError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    if a.device == "cpu":
        os.environ["CUDA_VISIBLE_DEVICES"] = ""          # no CUDA context at all (the card belongs to the queue)
    try:
        d = floor_scores(a.name, a.arm, a.seed, a.out, a.job_log, a.oracle_run, a.refgeom_root, a.sfm_root, a.only_first, a.device,
                         camera_logs=a.camera_log)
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
