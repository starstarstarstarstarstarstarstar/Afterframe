"""Several sources for ONE scene: video clips and/or folders of photos (2026-11-12). NOT a benchmark path: the one-clip
`video.extract_frames` + `video.prepare_frames` pair is untouched and stays what a single video uses.

  extract_sources   each clip through `video.extract_frames`, each photo folder through `extract_photos`; everything lands in ONE
                    folder as frame_00001.jpg ... in the order the sources were given, with frames.json saying which picture came
                    from where and which camera GROUP it belongs to (a clip = one group; a photo folder = one group per picture
                    size / lens, because a phone's lenses and its upright / sideways shots are different cameras to the solver).
  prepare_sources   ONE camera search over all of it with a camera PER GROUP, then every placed picture is undistorted with its
                    own group's lens and written at ONE common size (the first source's), so the trainers, which want one picture
                    size, need no change. A source of another shape is scaled to cover that size and cropped around its centre;
                    how much of each source's picture that keeps is recorded.

Pictures of the sealed TEST footage (docs/CAPTURE.md pass B) must never be given here: a scene built from extra clips or photos
is a labelled showcase, not the one-clip benchmark entry.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

from afterframe.ingest import video as V

PHOTO_EXT = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".heic", ".heif")
HEIC_EXT = (".heic", ".heif")
MAX_PHOTOS = 400                  # per folder
MIN_DECODED_SIDE = 640            # a "photo" smaller than this is refused (a thumbnail, or one tile of a HEIC decoded by mistake)
WARN_SMALL_GROUP = 5              # a camera group with fewer pictures than this has a poorly known lens
WARN_KEPT_SHARE = 0.6             # warn when fitting a source to the common size keeps less than this share of its picture
REPO = Path(__file__).resolve().parent.parent.parent
HEIF_PYTHON = REPO / "third_party" / "envs" / "heif" / "bin" / "python"      # optional helper environment (docs/PINS_HEIF.md)
HEIC_HELP = ("this machine cannot read HEIC photos (the helper of docs/PINS_HEIF.md is not installed). On the iPhone choose "
             "Settings > Camera > Formats > Most Compatible (JPEG), or export the photos as JPEG, and give that folder")


class SourceRefused(ValueError):
    """One sentence for the person who gave the source."""


def _natural(name: str):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", name)]


def kind_of(path) -> str:
    p = Path(path)
    if p.is_dir():
        return "photos"
    if p.is_file():
        return "video"
    raise SourceRefused(f"{p}: no such file or folder.")


def list_photos(folder) -> tuple[list[Path], list[str]]:
    """(photo files in natural name order, names of the other files that were ignored). Hidden files are skipped silently."""
    photos, ignored = [], []
    for p in Path(folder).iterdir():
        if p.name.startswith(".") or p.is_dir():
            continue
        (photos if p.suffix.lower() in PHOTO_EXT else ignored).append(p)
    return sorted(photos, key=lambda p: _natural(p.name)), sorted(q.name for q in ignored)


def _sha(path, h=None):
    h = h or hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h


def fingerprint(path) -> str:
    """sha256 of a clip; for a photo folder, sha256 over every photo's name and content."""
    p = Path(path)
    if p.is_file():
        return _sha(p).hexdigest()
    h = hashlib.sha256()
    for q in list_photos(p)[0]:
        h.update(q.name.encode() + b"\0")
        _sha(q, h)
    return h.hexdigest()


_HEIF_HELPER = """
import json, sys, pillow_heif
from PIL import Image, ImageOps
pillow_heif.register_heif_opener()
im = Image.open(sys.argv[1])
ex = im.getexif()
sub = ex.get_ifd(0x8769)
meta = {"focal35": float(sub[0xA405]) if sub.get(0xA405) else None, "make": str(ex.get(0x010F) or "").strip() or None,
        "model": str(ex.get(0x0110) or "").strip() or None}
im = ImageOps.exif_transpose(im).convert("RGB")     # pillow-heif has already applied the file's own turn and reset the tag
sys.stdout.buffer.write((json.dumps(meta) + "\\n" + f"{im.size[0]} {im.size[1]}\\n").encode())
sys.stdout.buffer.write(im.tobytes())
"""


def _decode_heic(path: Path) -> tuple[np.ndarray, dict]:
    """A HEIC photo as upright RGB + its lens data, through the optional helper environment (pillow-heif, docs/PINS_HEIF.md).
    Without the helper it is refused: ffmpeg 7.1 decodes such a file but does NOT apply its stored turn (checked 2026-11-12 on a
    synthetic file), so upright shots would come out sideways."""
    if HEIF_PYTHON.exists():
        try:
            r = subprocess.run([str(HEIF_PYTHON), "-I", "-c", _HEIF_HELPER, str(path)], capture_output=True, timeout=180)
        except (OSError, subprocess.TimeoutExpired):
            r = None
        if r is not None and r.returncode == 0:
            head, _, rest = r.stdout.partition(b"\n")
            size, _, raw = rest.partition(b"\n")
            try:
                w, h = (int(x) for x in size.split())
                meta = json.loads(head)
            except ValueError:
                w = h = 0
            if w and h and len(raw) == w * h * 3:
                return np.frombuffer(raw, np.uint8).reshape(h, w, 3).copy(), {"orientation": None, **meta}
        raise SourceRefused(f"{path.name} is not a HEIC photo the helper can read.")
    raise SourceRefused(f"{path.name}: {HEIC_HELP}.")


def read_photo(path) -> tuple[np.ndarray, dict]:
    """(upright RGB uint8, {"orientation", "focal35", "make", "model"}). The EXIF turn is applied here, once."""
    from PIL import Image, ImageOps
    path = Path(path)
    if path.suffix.lower() in HEIC_EXT:
        return _decode_heic(path)
    try:
        with Image.open(path) as im:
            ex = im.getexif()
            sub = ex.get_ifd(0x8769)
            f35 = sub.get(0xA405)
            meta = {"orientation": int(ex.get(0x0112, 1) or 1), "focal35": float(f35) if f35 else None,
                    "make": (str(ex.get(0x010F)).strip() if ex.get(0x010F) else None),
                    "model": (str(ex.get(0x0110)).strip() if ex.get(0x0110) else None)}
            rgb = np.asarray(ImageOps.exif_transpose(im).convert("RGB"))
    except SourceRefused:
        raise
    except Exception as e:
        raise SourceRefused(f"{path.name} is not a picture file the tools can read ({type(e).__name__}).") from e
    return np.ascontiguousarray(rgb), meta


def extract_photos(folder, out_dir, *, long_side: int = 1600) -> dict:
    """Every photo of `folder`, upright, reduced by the smallest whole factor that fits `long_side` (area average, as for video
    frames), written as out_dir/frame_00001.jpg ... in natural name order."""
    import cv2
    folder, out_dir = Path(folder), Path(out_dir)
    photos, ignored = list_photos(folder)
    if not photos:
        raise SourceRefused(f"{folder}: no photos in this folder (looked for {', '.join(PHOTO_EXT)}).")
    if len(photos) > MAX_PHOTOS:
        raise SourceRefused(f"{folder}: {len(photos)} photos; at most {MAX_PHOTOS} per folder (split it, or drop near-duplicates).")
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for i, p in enumerate(photos):
        rgb, meta = read_photo(p)
        H, W = rgb.shape[:2]
        if max(W, H) < MIN_DECODED_SIDE:
            raise SourceRefused(f"{p.name} is {W} x {H}: too small to be a photo of a place (under {MIN_DECODED_SIDE} px).")
        f = V.reduction_factor(W, H, long_side)
        cw, ch = (W // f) * f, (H // f) * f
        small = rgb[:ch, :cw] if f == 1 else cv2.resize(rgb[:ch, :cw], (cw // f, ch // f), interpolation=cv2.INTER_AREA)
        sw, sh = V._sharp_size(W, H)
        grey = cv2.cvtColor(cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA), cv2.COLOR_RGB2GRAY)
        fname = f"frame_{i + 1:05d}.jpg"
        cv2.imwrite(str(out_dir / fname), np.ascontiguousarray(small[:, :, ::-1]), [cv2.IMWRITE_JPEG_QUALITY, V.JPEG_QUALITY])
        lens = round(meta["focal35"]) if meta["focal35"] else None
        rows.append({"file": fname, "source_file": p.name, "source_size": [W, H], "written_size": [cw // f, ch // f],
                     "reduction_factor": int(f), "sharpness": V.laplacian_variance(grey), **meta,
                     "camera_key": f"{cw // f}x{ch // f}" + (f" lens {lens} mm" if lens else "")})
    sharp = np.array([r["sharpness"] for r in rows])
    blurred = [r["source_file"] for r in rows if r["sharpness"] < 0.25 * float(np.median(sharp))]
    warns = []
    if blurred:
        warns.append(f"{len(blurred)} of {len(rows)} photos are much less sharp than the rest (under a quarter of the median): "
                     + ", ".join(blurred[:6]) + (" ..." if len(blurred) > 6 else ""))
    if ignored:
        warns.append(f"{len(ignored)} other files in the folder were ignored (e.g. {ignored[0]})")
    return {"folder": str(folder), "frames_kept": len(rows), "frames": rows, "ignored": ignored, "warnings": warns,
            "long_side": long_side, "jpeg_quality": V.JPEG_QUALITY}


def extract_sources(sources, out_dir, *, max_frames: int = 150, long_side: int = 1600) -> dict:
    """`sources`: clips and/or photo folders, in the order given (the FIRST one sets the common picture size later).
    `max_frames` is per clip. Writes out_dir/frame_*.jpg and out_dir/frames.json; returns that record."""
    from afterframe.poses.sfm import MAX_LISTED
    out_dir = Path(out_dir)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True)
    srcs, frames, groups, warns = [], [], [], []
    gid_of = {}
    k = 0
    for si, src in enumerate(sources):
        src = Path(src)
        kind = kind_of(src)
        tmp = out_dir / f"_s{si:02d}"
        label = f"source {si + 1} ({src.name})"
        if kind == "video":
            info = V.extract_frames(src, tmp, max_frames=max_frames, long_side=long_side)
            rows = [{"file": r["file"], "source_index": r["source_index"], "timestamp_s": r["timestamp_s"], "sharpness": r["sharpness"],
                     "camera_key": "clip"} for r in info["frames"]]
            size = info["written_size"]
            extra = {"duration_s": info["probe"].get("duration_s"), "frames_decoded": info["frames_decoded"],
                     "hdr_converted": info["hdr_converted"], "rotation_applied_cw_deg": info["rotation_applied_cw_deg"]}
        else:
            info = extract_photos(src, tmp, long_side=long_side)
            rows, size, extra = info["frames"], None, {"ignored": info["ignored"]}
        first = k + 1
        for r in rows:
            k += 1
            new = f"frame_{k:05d}.jpg"
            (tmp / r["file"]).rename(out_dir / new)
            key = (si, r["camera_key"])
            if key not in gid_of:
                gid_of[key] = len(groups)
                groups.append({"group": len(groups), "source": si, "camera_key": r["camera_key"], "images": 0,
                               "size": list(r.get("written_size") or size)})
            g = gid_of[key]
            groups[g]["images"] += 1
            frames.append({**{a: b for a, b in r.items() if a != "file"}, "file": new, "source": si, "group": g})
        shutil.rmtree(tmp)
        srcs.append({"index": si, "kind": kind, "path": str(src), "frames": len(rows), "first_frame": f"frame_{first:05d}.jpg",
                     "ordered": kind == "video", "warnings": info.get("warnings", []), **extra})
        warns += [f"{label}: {w}" for w in info.get("warnings", [])]
    for g in groups:
        if g["images"] < WARN_SMALL_GROUP:
            warns.append(f"source {g['source'] + 1}: only {g['images']} picture(s) of the kind '{g['camera_key']}': too few to know that lens well")
    if k > MAX_LISTED:
        shutil.rmtree(out_dir)
        raise SourceRefused(f"{k} pictures in all; at most {MAX_LISTED} for one scene (lower --max-frames or give fewer sources).")
    rec = {"sources": srcs, "groups": groups, "frames": frames, "frames_kept": k, "windows": k, "warnings": warns,
           "long_side": long_side, "max_frames_per_clip": max_frames}
    (out_dir / "frames.json").write_text(json.dumps(rec, indent=1))
    for w in warns:
        print("WARNING:", w, file=sys.stderr)
    return rec


# ------------------------------------------------------------------------------------------------ cameras
def _cam_dict(cam) -> dict:
    """A pycolmap camera (SIMPLE_RADIAL / RADIAL / OPENCV / PINHOLE) as the dict `normalise.Rectifier` takes."""
    P = [float(x) for x in cam.params]
    m = cam.model.name
    if m == "SIMPLE_RADIAL":
        fx = fy = P[0]; cx, cy = P[1], P[2]; dist = [P[3], 0.0, 0.0, 0.0]
    elif m == "RADIAL":
        fx = fy = P[0]; cx, cy = P[1], P[2]; dist = [P[3], P[4], 0.0, 0.0]
    elif m == "OPENCV":
        fx, fy, cx, cy = P[:4]; dist = P[4:8]
    elif m == "PINHOLE":
        fx, fy, cx, cy = P[:4]; dist = [0.0, 0.0, 0.0, 0.0]
    else:
        raise ValueError(f"unexpected estimated camera model {m}")
    return dict(width=int(cam.width), height=int(cam.height), fx=fx, fy=fy, cx=cx, cy=cy, model="OPENCV", dist=dist)


class CanvasMap:
    """One camera group -> the common picture. The lens is undistorted and the result scaled to COVER `canvas` (W, H) and cropped
    around the centre of its valid rectangle, in ONE resampling (a whole-number oversampling + area average when it shrinks).
    `.K` is the pinhole camera of the written picture, COLMAP convention."""

    def __init__(self, cdict: dict, canvas: tuple[int, int] | None):
        import cv2
        from afterframe.ingest.normalise import Rectifier
        rect = Rectifier(cdict, None, None)
        x, y, rw, rh = rect.roi
        W, H = canvas if canvas is not None else (rw, rh)
        s = max(W / rw, H / rh)
        x0, y0 = x + (rw - W / s) / 2.0, y + (rh - H / s) / 2.0
        nk = rect.newK
        fx, fy = s * nk[0, 0], s * nk[1, 1]
        cx, cy = s * (nk[0, 2] + 0.5 - x0), s * (nk[1, 2] + 0.5 - y0)          # COLMAP convention (pixel centre at +0.5)
        self.size, self.scale, self.valid_rect = (int(W), int(H)), float(s), [int(x), int(y), int(rw), int(rh)]
        self.K = np.array([[fx, 0, cx], [0, fy, cy], [0, 0, 1.0]])
        self.kept_share = float((W / s) * (H / s) / (cdict["width"] * cdict["height"]))
        self.over = k = max(1, int(round(1.0 / s)))
        Kcv = np.array([[fx * k, 0, cx * k - 0.5], [0, fy * k, cy * k - 0.5], [0, 0, 1.0]])
        dist = rect.dist if rect.dist is not None else np.zeros(5)
        self._map = cv2.initUndistortRectifyMap(rect.Kc, dist, None, Kcv, (W * k, H * k), cv2.CV_32FC1)
        self._src_wh = (int(cdict["width"]), int(cdict["height"]))

    def apply(self, img: np.ndarray) -> np.ndarray:
        import cv2
        if (img.shape[1], img.shape[0]) != self._src_wh:
            raise ValueError("picture size does not match the estimated camera")
        out = cv2.remap(img, self._map[0], self._map[1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        if self.over > 1:
            out = cv2.resize(out, self.size, interpolation=cv2.INTER_AREA)
        return out


def weak_frames(points_seen: dict, share: float) -> list[str]:
    """Names whose camera rests on fewer 3D points than `share` x the median over all placed pictures (0 = none)."""
    if not points_seen or share <= 0:
        return []
    bar = share * float(np.median(list(points_seen.values())))
    return sorted(n for n, c in points_seen.items() if c < bar)


def prepare_sources(frames_dir, work_dir, *, seed: int = 0, num_threads: int = 8, camera_model: str = "RADIAL",
                    pairing: str = "auto", mapper: str = "incremental", min_points_share: float = 0.0) -> dict:
    """ONE camera search over every picture of frames_dir (as `extract_sources` wrote it) with a camera per group, then
    work_dir/{images,sparse/0}: a pinhole scene whose pictures all have the first source's size, one pinhole camera per group.
    pairing "auto" = every pair when there are at most 400 pictures, else the net of `sfm.source_pairs`; "net" forces the net."""
    import cv2
    import pycolmap
    from afterframe.ingest.normalise import write_colmap_model
    from afterframe.poses.sfm import MAX_EXHAUSTIVE, run_sfm, source_pairs

    frames_dir, work = Path(frames_dir), Path(work_dir)
    rec_f = json.loads((frames_dir / "frames.json").read_text())
    names = [f["file"] for f in rec_f["frames"]]
    group = {f["file"]: int(f["group"]) for f in rec_f["frames"]}
    source = {f["file"]: int(f["source"]) for f in rec_f["frames"]}
    if not names:
        raise SourceRefused(f"{frames_dir}: no pictures")
    if pairing not in ("auto", "net", "exhaustive"):
        raise ValueError(pairing)
    use_net = pairing == "net" or (pairing == "auto" and len(names) > MAX_EXHAUSTIVE)
    kw, net = {}, None
    if use_net:
        pairs, net = source_pairs([(s["frames"], s["ordered"]) for s in rec_f["sources"]])
        kw = {"pairing": "list", "pairs": pairs}
    sfm = run_sfm(frames_dir, names, work / "sfm", camera_model=camera_model, num_threads=int(num_threads), seed=seed, mapper=mapper,
                  groups=[group[n] for n in names], **kw)
    rec = pycolmap.Reconstruction(str(work / "sfm" / "sparse" / "0"))
    by = {Path(im.name).name: im for im in rec.images.values()}
    seen = {n: int(by[n].num_points3D) for n in names if n in by}
    weak = weak_frames(seen, min_points_share)
    reg = [n for n in names if n in by and n not in set(weak)]
    lost = [n for n in names if n not in by]
    if not reg:
        raise RuntimeError("no picture placed")
    cam_of_group = {}
    for n in names:
        if n in by:
            cam_of_group.setdefault(group[n], rec.cameras[by[n].camera_id])
    first = group[reg[0]]                                  # the first placed picture's group sets the common size
    order = [first] + sorted(g for g in cam_of_group if g != first)
    maps, canvas = {}, None
    for g in order:
        maps[g] = CanvasMap(_cam_dict(cam_of_group[g]), canvas)
        canvas = canvas or maps[g].size
    img_out = work / "images"
    if img_out.exists():
        shutil.rmtree(img_out)
    img_out.mkdir(parents=True)
    for n in reg:
        src = cv2.imread(str(frames_dir / n), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if src is None:
            raise ValueError(f"{n}: unreadable")
        cv2.imwrite(str(img_out / n), maps[group[n]].apply(src), [cv2.IMWRITE_JPEG_QUALITY, V.JPEG_QUALITY])
    w2c = np.stack([np.vstack([by[n].cam_from_world().matrix(), [0, 0, 0, 1]]) for n in reg])
    pts = list(rec.points3D.values())
    P3 = np.array([p.xyz for p in pts], float).reshape(-1, 3)
    rgb = np.array([p.color for p in pts], np.uint8).reshape(-1, 3)
    W, H = canvas
    used = sorted({group[n] for n in reg})
    cams = {g: dict(width=W, height=H, fx=float(maps[g].K[0, 0]), fy=float(maps[g].K[1, 1]), cx=float(maps[g].K[0, 2]),
                    cy=float(maps[g].K[1, 2])) for g in used}
    write_colmap_model(work, cams, reg, [group[n] for n in reg], w2c, P3, rgb)
    warns = []
    per_group = []
    for g in order:
        c, m = _cam_dict(cam_of_group[g]), maps[g]
        gi = rec_f["groups"][g]
        row = {"group": g, "source": gi["source"], "camera_key": gi["camera_key"], "images_given": gi["images"],
               "images_placed": sum(1 for n in reg if group[n] == g), "source_size": [c["width"], c["height"]],
               "focal_px_source": [c["fx"], c["fy"]], "principal_point_source": [c["cx"], c["cy"]], "distortion_k1_k2_p1_p2": c["dist"],
               "valid_rect_xywh": m.valid_rect, "scale_to_common_size": m.scale, "share_of_source_picture_kept": m.kept_share,
               "focal_px": [float(m.K[0, 0]), float(m.K[1, 1])], "K_out": m.K.tolist()}
        per_group.append(row)
        if m.kept_share < WARN_KEPT_SHARE:
            warns.append(f"source {gi['source'] + 1} ({gi['camera_key']}): only {100 * m.kept_share:.0f} % of each picture fits the common "
                         f"size {W} x {H} (another shape or way round than the first source); film every source the same way round")
    per_source = [{"source": s["index"], "kind": s["kind"], "given": s["frames"],
                   "placed": sum(1 for n in reg if source[n] == s["index"])} for s in rec_f["sources"]]
    for ps in per_source:
        if ps["placed"] == 0:
            warns.append(f"source {ps['source'] + 1}: none of its {ps['given']} pictures could be tied to the rest (no shared view found)")
    meta = {
        "frames_given": len(names), "registered": len(reg), "registered_fraction": len(reg) / len(names), "not_registered": lost,
        "dropped_weak": weak, "min_points_share": min_points_share, "points_seen_median": float(np.median(list(seen.values()))),
        "estimated_camera_model": camera_model, "cameras": per_group, "sources": per_source, "output_size": [W, H],
        "focal_px": per_group[0]["focal_px"], "K_out": per_group[0]["K_out"], "pairing": "net" if use_net else "every pair",
        "net": net, "pairs_matched": len(kw["pairs"]) if use_net else len(names) * (len(names) - 1) // 2, "mapper": mapper,
        "other_model_sizes": sfm.get("other_model_sizes"), "mean_reprojection_error_px": sfm["mean_reprojection_error_px"],
        "num_points3D": sfm["num_points3D"], "seed": seed, "threads": int(num_threads), "sfm_seconds": sfm["seconds"], "warnings": warns,
        "undistorted_with": "each group's own estimated coefficients; scaled to cover the first group's valid rectangle, centre crop",
    }
    (work / "scene_meta.json").write_text(json.dumps(meta, indent=1))
    for w in warns:
        print("WARNING:", w, file=sys.stderr)
    return meta
