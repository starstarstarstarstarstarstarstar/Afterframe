"""Stock-pipeline cameras: structure-from-motion (pycolmap 4.2.1, CPU) on a given list of TRAINING images only.

The function never sees a scene's sparse/ folder or other image folder: it symlinks only `names` into
work_dir/images and asserts the listing. `compare_cameras` is the evaluator's side (uses reference poses).
CLI:  python -m afterframe.poses.sfm --scene data/mipnerf360/garden --images images_4 --split every8 --out runs/sfm/garden/every8
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import numpy as np

MAX_EXHAUSTIVE = 400


def _guard_images(img_dir: Path, names: list[str]):
    if len(names) > MAX_EXHAUSTIVE:
        raise ValueError(f"{len(names)} images > {MAX_EXHAUSTIVE}: exhaustive matching refused; "
                         "use a sequential matcher (later step) for long sets")
    if len(set(names)) != len(names):
        raise ValueError("duplicate names")
    have = sorted(p.name for p in img_dir.iterdir())
    if have != sorted(names):
        extra = sorted(set(have) - set(names))
        missing = sorted(set(names) - set(have))
        raise ValueError(f"images folder != names list; stray={extra[:5]} missing={missing[:5]}")


def _link_images(image_dir, names, work_dir: Path) -> Path:
    img = work_dir / "images"
    img.mkdir(parents=True, exist_ok=True)
    for n in names:
        dst = img / n
        if not dst.exists():
            os.symlink(Path(image_dir).resolve() / n, dst)
    return img


VIDEO_OVERLAP = 20       # pairing "video": every frame with its next 20 frames ...
VIDEO_KEY_EVERY = 8      # ... plus every pair among each 8th frame, so a place seen twice far apart in time is still tied together


def video_pairs(n: int, overlap: int = VIDEO_OVERLAP, key_every: int = VIDEO_KEY_EVERY) -> list:
    """Index pairs (i < j) to match for n frames given IN FILMING ORDER. For 400 frames: 8,918 pairs instead of 79,800."""
    pairs = {(i, j) for i in range(n) for j in range(i + 1, min(i + 1 + overlap, n))}
    key = list(range(0, n, key_every))
    pairs |= {(key[a], key[b]) for a in range(len(key)) for b in range(a + 1, len(key))}
    return sorted(pairs)


MAX_LISTED = 1600        # images, when the pairs to match are LISTED (pairing "list") instead of every pair
MAX_PAIRS = 120000       # listed pairs at most; every pair of 400 images is 79,800


def source_pairs(sources, overlap: int = VIDEO_OVERLAP, key_every: int = VIDEO_KEY_EVERY, max_pairs: int = MAX_PAIRS):
    """Index pairs (i < j) to match for several sources laid end to end. `sources` = [(n, ordered), ...]: n images each;
    ordered = True for a video (frames in filming order), False for a folder of photos (no order assumed).
    Inside a video: every frame with its next `overlap` frames. Inside a photo folder: every pair. Across everything: every pair
    among the KEY images (each `key_every`-th frame of a video, every photo), which is what ties the sources to each other and a
    place seen twice to itself. When that is over `max_pairs`, the key spacing is doubled (videos first, then photos) until it fits.
    Returns (pairs, {"key_every": ..., "photo_key_every": ..., "keys": ...})."""
    sources = [(int(n), bool(o)) for n, o in sources]
    starts = np.cumsum([0] + [n for n, _ in sources])[:-1]
    inside = set()
    for (n, ordered), s0 in zip(sources, starts):
        s0 = int(s0)
        reach = overlap if ordered else n
        inside |= {(s0 + i, s0 + j) for i in range(n) for j in range(i + 1, min(i + 1 + reach, n))}
    ke, pe = int(key_every), 1
    while True:
        key = []
        for (n, ordered), s0 in zip(sources, starts):
            key += [int(s0) + i for i in range(0, n, ke if ordered else pe)]
        pairs = inside | {(key[a], key[b]) for a in range(len(key)) for b in range(a + 1, len(key))}
        if len(pairs) <= max_pairs:
            return sorted(pairs), {"key_every": ke, "photo_key_every": pe, "keys": len(key)}
        if len(inside) > max_pairs or (ke > 256 and pe > 256):
            raise ValueError(f"{len(pairs)} pairs to match is over {max_pairs}: too many pictures for one scene; give fewer")
        if ke <= pe * key_every:
            ke *= 2
        else:
            pe *= 2


def _link_grouped(image_dir, names, groups, work_dir: Path):
    """One sub-folder per camera group (c00, c01, ...): pycolmap gives the images of one folder one shared camera."""
    img = work_dir / "images"
    if img.exists():
        import shutil
        shutil.rmtree(img)
    rel = []
    for n, g in zip(names, groups):
        d = img / f"c{int(g):02d}"
        d.mkdir(parents=True, exist_ok=True)
        os.symlink(Path(image_dir).resolve() / n, d / n)
        rel.append(f"c{int(g):02d}/{n}")
    have = sorted(str(p.relative_to(img)) for p in img.rglob("*") if not p.is_dir())
    if have != sorted(rel):
        raise ValueError("grouped images folder != names list")
    return img, rel


def run_sfm(image_dir, names, work_dir, *, camera_model="PINHOLE", mapper="incremental",
            num_threads=16, seed=0, pairing="exhaustive", groups=None, pairs=None) -> dict:
    """`groups` (default None = ONE camera for every image, the benchmark's setting): one integer per name; the images of a group
    share a camera and each group gets its own (for several clips / photo folders in one scene). The model then names its images
    "cNN/<name>". `pairs`: with pairing="list", the index pairs (i < j, into `names`) to match."""
    import pycolmap
    names = list(names)
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    if pairing == "list":
        if pairs is None:
            raise ValueError('pairing "list" needs pairs')
        if len(names) > MAX_LISTED or len(pairs) > MAX_PAIRS:
            raise ValueError(f"{len(names)} images / {len(pairs)} pairs: over the limit of {MAX_LISTED} / {MAX_PAIRS}")
    elif len(names) > MAX_EXHAUSTIVE:
        raise ValueError(f"{len(names)} images > {MAX_EXHAUSTIVE}: exhaustive matching refused")
    if mapper not in ("incremental", "global"):
        raise ValueError(mapper)
    num_threads = min(int(num_threads), 16)
    if groups is None:
        img = _link_images(image_dir, names, work)
        _guard_images(img, names)
        db_names = names
    else:
        if len(groups) != len(names) or len(set(names)) != len(names):
            raise ValueError("groups must give one camera group per (distinct) name")
        img, db_names = _link_grouped(image_dir, names, groups, work)

    db = work / "database.db"
    if db.exists():
        db.unlink()
    secs = {}
    reader = pycolmap.ImageReaderOptions()
    reader.camera_model = camera_model
    ext = pycolmap.FeatureExtractionOptions()
    ext.num_threads = num_threads
    ext.use_gpu = False
    t = time.time()
    pycolmap.extract_features(db, img, image_names=db_names,
                              camera_mode=pycolmap.CameraMode.SINGLE if groups is None else pycolmap.CameraMode.PER_FOLDER,
                              reader_options=reader, extraction_options=ext, device=pycolmap.Device.cpu)
    secs["extract"] = time.time() - t

    with pycolmap.Database.open(str(db)) as d:
        cams = d.read_all_cameras()
        prior = bool(any(c.has_prior_focal_length for c in cams))
        ncam = len(cams)
    mopt = pycolmap.FeatureMatchingOptions()
    mopt.num_threads = num_threads
    mopt.use_gpu = False
    t = time.time()
    if pairing == "exhaustive":      # the default, and the only pairing the benchmark's baseline uses
        pycolmap.match_exhaustive(db, matching_options=mopt, device=pycolmap.Device.cpu)
    elif pairing in ("video", "list"):         # "video": `names` must be in filming order; "list": the caller's own pairs
        lst = work / "pairs.txt"
        use = video_pairs(len(names)) if pairing == "video" else pairs
        lst.write_text("".join(f"{db_names[i]} {db_names[j]}\n" for i, j in use))
        po = pycolmap.ImportedPairingOptions()
        po.match_list_path = str(lst)
        pycolmap.match_image_pairs(db, matching_options=mopt, pairing_options=po, device=pycolmap.Device.cpu)
    else:
        raise ValueError(f"unknown pairing {pairing!r}")
    secs["match"] = time.time() - t

    out = work / "models"
    out.mkdir(exist_ok=True)
    t = time.time()
    if mapper == "incremental":
        o = pycolmap.IncrementalPipelineOptions()
        o.num_threads = num_threads
        o.random_seed = seed
        o.multiple_models = True
        recs = pycolmap.incremental_mapping(db, img, out, o)
    else:
        o = pycolmap.GlobalPipelineOptions()
        o.num_threads = num_threads
        o.random_seed = seed
        recs = pycolmap.global_mapping(db, img, out, o)
    secs["map"] = time.time() - t
    if not recs:
        raise RuntimeError("no reconstruction")
    sizes = {int(k): int(r.num_reg_images()) for k, r in recs.items()}
    best = max(recs, key=lambda k: recs[k].num_reg_images())
    rec = recs[best]
    sp = work / "sparse" / "0"
    if sp.exists():
        for f in sp.iterdir():
            f.unlink()
    sp.mkdir(parents=True, exist_ok=True)
    rec.write_binary(str(sp))
    cam = next(iter(rec.cameras.values()))
    info = {
        "mapper": mapper, "images_given": len(names), "images_registered": int(rec.num_reg_images()),
        "model_sizes": sizes, "other_model_sizes": {k: v for k, v in sizes.items() if k != best},
        "mean_reprojection_error_px": float(rec.compute_mean_reprojection_error()),
        "num_points3D": int(rec.num_points3D()), "mean_track_length": float(rec.compute_mean_track_length()),
        "camera_model": cam.model.name, "camera_params": [float(x) for x in cam.params],
        "camera_size": [int(cam.width), int(cam.height)], "num_cameras_in_db": ncam,
        "focal_estimated_px": float(np.mean(cam.params[:2])) if cam.model.name == "PINHOLE" else float(cam.params[0]),
        "focal_prior_from_metadata": prior, "seconds": secs, "threads": num_threads,
        "pycolmap": pycolmap.__version__, "seed": seed,
        "options": {"reader": reader.todict(), "extraction": ext.todict(), "matching": mopt.todict(),
                    "mapper": o.todict(), "camera_mode": "SINGLE", "matcher": pairing},
    }
    if groups is not None:           # several cameras: say so, and list each (the fields above describe the first one only)
        info["options"]["camera_mode"] = "PER_FOLDER"
        info["cameras"] = {int(cid): {"model": c.model.name, "params": [float(x) for x in c.params], "size": [int(c.width), int(c.height)]}
                           for cid, c in rec.cameras.items()}
        info["image_camera"] = {im.name: int(im.camera_id) for im in rec.images.values()}
        if pairing == "list":
            info["pairs_listed"] = len(pairs)
    (work / "sfm.json").write_text(json.dumps(info, indent=1, default=str))
    return info


# ---------------------------------------------------------------- evaluator side
def umeyama(src: np.ndarray, dst: np.ndarray):
    """Closed form dst ~ s R src + t. Returns s, R, t."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    cov = xd.T @ xs / len(src)
    U, D, Vt = np.linalg.svd(cov)
    S = np.eye(3)
    if np.linalg.det(U) * np.linalg.det(Vt) < 0:
        S[2, 2] = -1
    R = U @ S @ Vt
    var = (xs ** 2).sum() / len(src)
    s = float((D * np.diag(S)).sum() / var)
    t = mu_d - s * R @ mu_s
    return s, R, t


def compare_cameras(w2c_est: np.ndarray, w2c_ref: np.ndarray, ref_train_w2c: np.ndarray | None = None) -> dict:
    """Both [N,4,4] world-to-camera for the SAME images in the same order. Fit similarity on centres."""
    def centres(w):
        R, t = w[:, :3, :3], w[:, :3, 3]
        return -np.einsum("nji,nj->ni", R, t)  # -R^T t
    ce, cr = centres(w2c_est), centres(w2c_ref)
    s, R, t = umeyama(ce, cr)
    fit = (s * (R @ ce.T)).T + t
    err = np.linalg.norm(fit - cr, axis=1)
    ref_set = cr if ref_train_w2c is None else centres(ref_train_w2c)
    extent = float(np.linalg.norm(ref_set - ref_set.mean(0), axis=1).max())
    d = np.linalg.norm(ref_set[:, None] - ref_set[None], axis=2)
    np.fill_diagonal(d, np.inf)
    nn = float(np.median(d.min(1)))
    # rotations: c2w_est mapped into the reference world, vs c2w_ref
    rot = []
    for we, wr in zip(w2c_est, w2c_ref):
        Re = R @ we[:3, :3].T
        Rr = wr[:3, :3].T
        c = (np.trace(Re.T @ Rr) - 1) / 2
        rot.append(np.degrees(np.arccos(np.clip(c, -1, 1))))
    rot = np.array(rot)
    return {"n": len(ce), "scale": s, "det_R": float(np.linalg.det(R)),
            "center_err_median_frac_extent": float(np.median(err) / extent),
            "center_err_max_frac_extent": float(err.max() / extent),
            "center_err_median_nn": float(np.median(err) / nn), "center_err_max_nn": float(err.max() / nn),
            "extent": extent, "median_nn_dist": nn,
            "rot_err_median_deg": float(np.median(rot)), "rot_err_max_deg": float(rot.max())}


def _ref_w2c(rec, name):
    m = np.eye(4)
    m[:3] = rec.find_image_with_name(name).cam_from_world().matrix()
    return m


def compare_with_reference(sfm_dir, ref_sparse, train_names, ref_image_size, est_image_size) -> dict:
    """Evaluator side: reference reconstruction path + per-image comparison + focal + pycolmap's own compare."""
    import pycolmap
    est = pycolmap.Reconstruction(str(Path(sfm_dir) / "sparse" / "0"))
    ref = pycolmap.Reconstruction(str(ref_sparse))
    reg = sorted(im.name for im in est.images.values())
    we = np.stack([_ref_w2c(est, n) for n in reg])
    wr = np.stack([_ref_w2c(ref, n) for n in reg])
    wtrain = np.stack([_ref_w2c(ref, n) for n in train_names])
    res = compare_cameras(we, wr, wtrain)
    res["registered"], res["given"] = len(reg), len(train_names)
    ec = next(iter(est.cameras.values()))
    rc = next(iter(ref.cameras.values()))
    sc = est_image_size[0] / rc.width  # reference intrinsics scaled to the estimated size
    f_est = float(np.mean(ec.params[:2]))
    f_ref = float(np.mean(rc.params[:2]) * sc)
    res.update(focal_est=f_est, focal_ref_at_est_size=f_ref, focal_rel_err=(f_est - f_ref) / f_ref)
    try:
        cmp = pycolmap.compare_reconstructions(est, ref, alignment_error="proj_center")
        res["pycolmap_compare"] = None if cmp is None else {
            k: (v if not hasattr(v, "__len__") or isinstance(v, (str, dict)) else _summ(v)) for k, v in cmp.items()}
    except Exception as e:  # noqa
        res["pycolmap_compare"] = f"error: {e}"
    return res


def _summ(v):
    try:
        rot = np.array([float(e.rotation_error_deg) for e in v])
        pc = np.array([float(e.proj_center_error) for e in v])
        return {"n": len(v), "rot_deg_median": float(np.median(rot)), "rot_deg_max": float(rot.max()),
                "proj_center_median": float(np.median(pc)), "proj_center_max": float(pc.max())}
    except Exception:
        return str(v)[:200]


def main():
    import argparse
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.eval.splits import canonical_split
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--split", default="every8", choices=["every8", "sector"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--mapper", default="incremental")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--limit", type=int, default=0, help="timing probe: first N training images only")
    ap.add_argument("--camera-model", default="PINHOLE")
    a = ap.parse_args()
    scene = Path(a.scene)
    sc = load_colmap_scene(scene, a.images)  # evaluator side: reference poses build the list only
    train, _test = canonical_split(a.split, scene.name, sc.names, sc.w2c, seed=0)
    train = sorted(train)
    if a.limit:
        train = train[:a.limit]
    info = run_sfm(scene / a.images, train, a.out, camera_model=a.camera_model, mapper=a.mapper, seed=a.seed)
    print(json.dumps({k: info[k] for k in ("images_given", "images_registered", "seconds", "focal_estimated_px")}))


if __name__ == "__main__":
    main()
