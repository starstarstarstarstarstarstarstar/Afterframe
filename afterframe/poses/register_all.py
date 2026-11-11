"""The evaluator's own registration: a folder of images and nothing else -> a COLMAP model over ALL of them.

For scenes that ship no cameras (Tanks and Temples image sets; PREREG section 8, "A scene that ships no cameras").
    python -I -m afterframe.poses.register_all --images DIR --out OUT [--stage all|features|map]
OUT/sparse/0 (binary model, ONE shared camera with lens distortion terms), OUT/register.json, OUT/log.txt.
`--stage features` = SIFT extraction + exhaustive matching (the GPU queue job); `--stage map` = the mapper (CPU).
The constants below are decided on step (0) (eth3d/courtyard) and Barn and are NOT changed for Church.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
COLMAP = ROOT / "tools" / "colmap_env.sh"
CAMERA_MODEL = "OPENCV"          # fx, fy, cx, cy, k1, k2, p1, p2 : one camera shared by every image
MAPPER = "mapper"                # COLMAP's incremental mapper ("global_mapper" is the other option)
SEED = 0
MAP_THREADS = int(os.environ.get("AFTERFRAME_MAP_THREADS", "6"))   # speed only; never above 6
FEATURE_THREADS = 6
MIN_REGISTERED_SHARE = 0.95     # PREREG section 8: below this a scene that ships no cameras is out
MAX_IMAGES = 600
EXTS = {".jpg", ".jpeg", ".png"}


def gate(registered: int, given: int, share: float = MIN_REGISTERED_SHARE) -> bool:
    """The 95% registration gate. True = PASS."""
    if given <= 0:
        return False
    return registered / given >= share


def _run(cmd: list[str], log, nice: bool = True) -> int:
    full = (["nice", "-n", "10"] if nice else []) + [str(c) for c in cmd]
    log.write("$ " + " ".join(full) + "\n")
    log.flush()
    return subprocess.call(full, stdout=log, stderr=subprocess.STDOUT)


def _load(out: Path) -> dict:
    p = out / "register.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _save(out: Path, d: dict):
    (out / "register.json").write_text(json.dumps(d, indent=1, default=str))


def features(images: Path, out: Path, log) -> dict:
    names = sorted(p.name for p in images.iterdir() if p.suffix.lower() in EXTS)
    if not names:
        raise ValueError(f"no images in {images}")
    if len(names) > MAX_IMAGES:
        raise ValueError(f"{len(names)} images > {MAX_IMAGES}: exhaustive matching refused")
    db = out / "database.db"
    if db.exists():
        db.unlink()
    info = {"images_given": len(names)}
    t = time.time()
    base = [COLMAP, "feature_extractor", "--database_path", db, "--image_path", images,
            "--ImageReader.camera_model", CAMERA_MODEL, "--ImageReader.single_camera", "1",
            "--FeatureExtraction.num_threads", FEATURE_THREADS, "--default_random_seed", SEED]
    gpu_ex = True
    if _run(base + ["--FeatureExtraction.use_gpu", "1"], log) != 0:
        log.write("GPU extraction failed; falling back to CPU\n")
        if db.exists():
            db.unlink()
        gpu_ex = False
        if _run(base + ["--FeatureExtraction.use_gpu", "0"], log) != 0:
            raise RuntimeError("feature extraction failed on GPU and CPU")
    info["extract_seconds"] = round(time.time() - t, 1)
    info["extract_on_gpu"] = gpu_ex
    t = time.time()
    mbase = [COLMAP, "exhaustive_matcher", "--database_path", db, "--FeatureMatching.num_threads", FEATURE_THREADS,
             "--default_random_seed", SEED]
    gpu_m = True
    if _run(mbase + ["--FeatureMatching.use_gpu", "1"], log) != 0:
        log.write("GPU matching failed; falling back to CPU\n")
        gpu_m = False
        if _run(mbase + ["--FeatureMatching.use_gpu", "0"], log) != 0:
            raise RuntimeError("matching failed on GPU and CPU")
    info["match_seconds"] = round(time.time() - t, 1)
    info["match_on_gpu"] = gpu_m
    return info


def map_stage(images: Path, out: Path, log) -> dict:
    import pycolmap
    db = out / "database.db"
    if not db.exists():
        raise FileNotFoundError("run --stage features first")
    models = out / "models"
    models.mkdir(exist_ok=True)
    t = time.time()
    if MAPPER == "mapper":
        cmd = [COLMAP, "mapper", "--image_path", images, "--database_path", db, "--output_path", models,
               "--Mapper.num_threads", MAP_THREADS, "--Mapper.random_seed", SEED, "--Mapper.multiple_models", "1",
               "--default_random_seed", SEED]
    else:
        cmd = [COLMAP, "global_mapper", "--image_path", images, "--database_path", db, "--output_path", models,
               "--default_random_seed", SEED]
    rc = _run(cmd, log)
    secs = round(time.time() - t, 1)
    dirs = sorted(d for d in models.iterdir() if d.is_dir() and (d / "images.bin").exists())
    if rc != 0 or not dirs:
        raise RuntimeError(f"mapper produced no model (exit {rc})")
    sizes = {}
    for d in dirs:
        sizes[d.name] = pycolmap.Reconstruction(str(d)).num_reg_images()
    best = max(sizes, key=sizes.get)
    rec = pycolmap.Reconstruction(str(models / best))
    sp = out / "sparse" / "0"
    sp.mkdir(parents=True, exist_ok=True)
    for f in sp.iterdir():
        f.unlink()
    rec.write_binary(str(sp))
    cam = next(iter(rec.cameras.values()))
    return {"map_seconds": secs, "model_sizes": {k: int(v) for k, v in sizes.items()}, "n_models": len(sizes),
            "images_registered": int(rec.num_reg_images()), "n_cameras": len(rec.cameras), "camera_model": cam.model.name,
            "camera_params": [float(x) for x in cam.params], "camera_size": [int(cam.width), int(cam.height)],
            "num_points3D": int(rec.num_points3D()),
            "mean_reprojection_error_px": float(rec.compute_mean_reprojection_error())}


def register(images, out, stage: str = "all") -> dict:
    images, out = Path(images).resolve(), Path(out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    reg = _load(out)
    with open(out / "log.txt", "a") as log:
        t0 = time.time()
        if stage in ("all", "features"):
            reg.update(features(images, out, log))
        if stage in ("all", "map"):
            reg.update(map_stage(images, out, log))
            reg["registered_share"] = reg["images_registered"] / reg["images_given"]
            reg["gate_95"] = gate(reg["images_registered"], reg["images_given"])
        reg.setdefault("wall_seconds", {})[stage] = round(time.time() - t0, 1)
    reg.update(options=dict(colmap=subprocess.run([str(COLMAP), "-h"], capture_output=True, text=True).stdout.splitlines()[0],
                            camera_model=CAMERA_MODEL, camera_mode="single camera", mapper=MAPPER, matcher="exhaustive",
                            features="SIFT (colmap defaults, 8192 max)", seed=SEED, map_threads=MAP_THREADS,
                            seed_note="default_random_seed + Mapper.random_seed set; multithreaded BA is not bit-reproducible"))
    _save(out, reg)
    return reg


def main(argv=None):
    ap = argparse.ArgumentParser(prog="afterframe.poses.register_all")
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--stage", default="all", choices=["all", "features", "map"])
    a = ap.parse_args(argv)
    r = register(a.images, a.out, a.stage)
    print(json.dumps({k: v for k, v in r.items() if k != "options"}, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
