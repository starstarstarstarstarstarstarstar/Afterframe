"""Tanks and Temples scenes: image sets with no cameras. The cameras are the evaluator's own registration over ALL
images (afterframe/poses/register_all.py, `runs/sfm_all/NAME/sparse/0`); PREREG section 8, "A scene that ships no
cameras". Images that did not register are left out of the scene and counted (`notes["registration"]`).

    load_tnt(name, src, reg=None) -> RawScene          what `normalise` takes (estimated lens terms go where the
                                                       Nerfbusters reader puts the dataset's)
    registration_observations(name, raw) -> {name: (uv_src, xyz)}   check 5's input: the registration's own 2-D observations
    run_checks_tnt(name) -> Record                     checks 1, 3, 2R as they are + check 5 on those observations
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SFM_ALL = ROOT / "runs" / "sfm_all"
EXTS = {".jpg", ".jpeg", ".png"}


def _sfm_all(name: str, reg=None) -> Path:
    """Folder of the registration of `name`: a drawn TEST id lives in its run folder (the ONE folder rule, always: an explicit
    `reg` does not move it); a bare name takes `reg` when given, else registry's kind sfm_all."""
    from afterframe.ingest import registry
    if isinstance(name, str) and "/" in name:
        return registry._where(name, "sfm_all")
    return Path(reg) if reg else registry._where(name, "sfm_all")


def _ingest(name: str, root=None) -> Path:
    """Ingest folder of `name`: same rule, kind ingest (a bare name keeps `root` / checks.INGEST_DIR)."""
    from afterframe.ingest import registry
    if isinstance(name, str) and "/" in name:
        return registry._where(name, "ingest")
    if root is None:
        from afterframe.ingest import checks
        root = checks.INGEST_DIR
    return Path(root) / name


def image_dir(src: Path, name: str) -> Path:
    """The folder holding the images: data/tanksandtemples/NAME/NAME (the archive's own folder) or the source itself."""
    return src / name if (src / name).is_dir() else src


def count_registered(registered: int, given: int) -> dict:
    from afterframe.poses.register_all import MIN_REGISTERED_SHARE, gate
    return dict(images_given=int(given), images_registered=int(registered), unregistered_left_out=int(given - registered),
                registered_share=(registered / given if given else 0.0), min_share=MIN_REGISTERED_SHARE,
                gate_95=bool(gate(registered, given)))


def load_tnt(name: str, src: Path, reg: Path | None = None):
    import pycolmap
    from afterframe.ingest.normalise import RawScene

    reg = _sfm_all(name, reg)
    sp = reg / "sparse" / "0"
    if not (sp / "images.bin").exists():
        raise FileNotFoundError(f"{name}: no registration at {sp} (run afterframe.poses.register_all first)")
    imgs = image_dir(Path(src), name)
    given = sorted(p.name for p in imgs.iterdir() if p.suffix.lower() in EXTS)
    rec = pycolmap.Reconstruction(str(sp))
    if len(rec.cameras) != 1:
        raise ValueError(f"{name}: {len(rec.cameras)} cameras in the registration; one shared camera expected")
    cam = next(iter(rec.cameras.values()))
    if cam.model.name != "OPENCV":
        raise ValueError(f"{name}: camera model {cam.model.name}; the reader takes OPENCV")
    fx, fy, cx, cy, k1, k2, p1, p2 = (float(x) for x in cam.params)
    cams = {0: dict(width=int(cam.width), height=int(cam.height), fx=fx, fy=fy, cx=cx, cy=cy, model="OPENCV",
                    dist=[k1, k2, p1, p2])}
    by = {Path(im.name).name: im for im in rec.images.values() if im.has_pose}
    stray = sorted(set(by) - set(given))
    if stray:
        raise ValueError(f"{name}: registered images not in the image folder: {stray[:3]}")
    names = [n for n in given if n in by]
    w2c = np.stack([np.vstack([by[n].cam_from_world().matrix(), [0, 0, 0, 1]]) for n in names])
    pl = list(rec.points3D.values())
    pts = np.array([p.xyz for p in pl], float).reshape(-1, 3)
    rgb = np.array([p.color for p in pl], np.uint8).reshape(-1, 3)
    notes = {"points": dict(source="evaluator registration (COLMAP sparse model over all images), no similarity fit"),
             "registration": count_registered(len(names), len(given)),
             "poses": "evaluator registration: arbitrary world frame and scale (no ground truth cameras exist for this scene)"}
    return RawScene(name=name, dataset="tanksandtemples", names=names, paths=[imgs / n for n in names], cam_of=[0] * len(names),
                    cameras=cams, w2c=w2c, points=pts, points_rgb=rgb, passes=None, notes=notes)


def registration_observations(name: str, raw, reg: Path | None = None) -> dict:
    """check 5 input: per image (uv in the SOURCE image, xyz in the written cameras' frame). Here that frame is the
    registration's own, so no fit is needed."""
    import pycolmap
    rec = pycolmap.Reconstruction(str(_sfm_all(name, reg) / "sparse" / "0"))
    out = {}
    for im in rec.images.values():
        n = Path(im.name).name
        if n not in raw.names:
            continue
        uv, xyz = [], []
        for p in im.points2D:
            if p.has_point3D():
                uv.append(np.asarray(p.xy))
                xyz.append(rec.points3D[p.point3D_id].xyz)
        out[n] = (np.array(uv).reshape(-1, 2), np.array(xyz).reshape(-1, 3))
    return out


def write_gate(name: str, reg: Path | None = None) -> bool:
    """runs/sfm_all/NAME/gate.json = {"gate_95": bool}: the only thing the registry reads from the registration."""
    reg = _sfm_all(name, reg)
    r = json.loads((reg / "register.json").read_text())
    ok = bool(r.get("gate_95", False))
    (reg / "gate.json").write_text(json.dumps({"gate_95": ok}))
    return ok


def run_checks_tnt(name: str, root: Path | None = None):
    """`run_checks` (checks 1, 2, 2R, 3 as they are; checks.py's dataset gate does not list Tanks and Temples, so it does
    not run check 5) plus check 5 fed with the registration's own observations; USABLE = checks 1, 3, 5, 2R."""
    from afterframe.ingest import checks, registry
    from afterframe.ingest.colmap_scene import load_colmap_scene
    d = _ingest(name, root)
    # checks.run_checks builds `root / name`; for a drawn id `<run>/ingest/<dataset>/<scene>` that is `<run>/ingest` + the id
    rec = checks.run_checks(name, d.parents[1] if "/" in name else (root or checks.INGEST_DIR))
    val = registry.row(name)["set"] == "VAL"
    meta = json.loads((d / "scene_meta.json").read_text())
    scene = load_colmap_scene(d, images=checks.IMAGES_R)
    old = checks.source_observations
    checks.source_observations = lambda n, raw: registration_observations(n, raw)
    try:
        ok, msg, stats = checks.check5(name, meta, scene)
        ok = bool(ok)
    except Exception as e:
        ok, msg, stats = False, (f"error {type(e).__name__}" if val else f"error {type(e).__name__}: {e}"), {}
    finally:
        checks.source_observations = old
    entry = dict(result="PASS" if ok else "FAIL", gating=True)
    line = f"[{entry['result']}] check 5 reprojection"
    if not val:
        entry["detail"], entry["stats"] = msg, stats
        line += f": {msg}"
    print(line)
    rec["checks"]["5"] = entry
    rec["usable"] = bool(all(v["result"] == "PASS" for v in rec["checks"].values() if v["gating"]))
    print(f"{name} ({registry.row(name)['set']}): {'USABLE' if rec['usable'] else 'NOT USABLE'} (ingest checks)")
    (d / "checks.json").write_text(json.dumps(dict(rec), indent=1))
    return rec


# ------------------------------------------------------------------------------------------------ VAL result file
import re

_LINE = re.compile(r"^(?:[a-z_]+ (?:PASS|FAIL)|USABLE (?:yes|no))$")
RESULT_NAMES = ("registration_gate", "check_counts_poses", "check_reload", "check_reprojection", "check_content",
                "arms_run")


def write_result(path: Path, lines: list[str]) -> None:
    """The ONE file a VAL scene's driver writes: `<name> PASS|FAIL` lines and a last `USABLE yes|no`. A line with a
    digit, a number or anything else is refused (nothing is written)."""
    for ln in lines:
        if not _LINE.match(ln) or re.search(r"\d", ln):
            raise ValueError("refused: only '<gate or check name> PASS|FAIL' and 'USABLE yes|no' lines may be written")
    if not lines or not lines[-1].startswith("USABLE "):
        raise ValueError("refused: the last line must be USABLE yes|no")
    Path(path).write_text("\n".join(lines) + "\n")


def val_finish(name: str, out_root: Path | None = None) -> list[str]:
    """After the mapper: gate, normalise, checks, arms; write runs/sfm_all/NAME/result.txt with PASS/FAIL only. Every
    number goes to stdout, which the driver redirects to a log file nobody opens."""
    from afterframe.ingest import checks, registry
    out = _sfm_all(name, (Path(out_root) / name) if out_root else None)
    res = {k: "FAIL" for k in RESULT_NAMES}
    usable = False
    try:
        res["registration_gate"] = "PASS" if write_gate(name, out) else "FAIL"
        if res["registration_gate"] == "PASS":
            from afterframe.ingest.normalise import main as nmain
            nmain(["--scene", name])
            rec = run_checks_tnt(name)
            for key, label in (("1", "check_counts_poses"), ("3", "check_reload"), ("5", "check_reprojection"),
                               ("2R", "check_content")):
                res[label] = rec["checks"][key]["result"]
            from afterframe.eval.scene_splits import arms
            a = arms(name)
            res["arms_run"] = "PASS" if a else "FAIL"
            usable = all(res[k] == "PASS" for k in RESULT_NAMES) and bool(rec["usable"])
    except Exception as e:  # noqa: BLE001 - only recorded in the log
        print(f"ERROR {type(e).__name__}: {e}")
    write_result(out / "result.txt", [f"{k} {res[k]}" for k in RESULT_NAMES] + [f"USABLE {'yes' if usable else 'no'}"])
    return [f"{k} {res[k]}" for k in RESULT_NAMES]
