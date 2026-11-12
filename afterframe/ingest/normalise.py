"""Scene normalisation: one reference-camera scene from ETH3D / Nerfbusters -> the Mip-NeRF 360 layout.

    python -I -m afterframe.ingest.normalise --scene courtyard      # writes runs/ingest/courtyard/
    python -I -m afterframe.ingest.normalise --check courtyard      # checks 1-4, PASS/FAIL each

Output (exactly what `load_colmap_scene(dir, "images_r")` and `train_gsplat --images images_r` read):
    runs/ingest/NAME/images_r/<name>          evaluation-size images (PNG for PNG sources, JPEG q95 for JPEG)
    runs/ingest/NAME/sparse/0/{cameras,images,points3D}.bin   PINHOLE, world-to-camera, OpenCV axes
    runs/ingest/NAME/scene_meta.json          factor, crop, undistortion, intrinsics, source hash, passes

PREREG section 8: reduce once by the smallest whole factor f that brings the longer side to <= 1600 px
(cv2.INTER_AREA); a remainder on the right/bottom is cropped first. A lens-distorted source is undistorted
first (alpha=0, cropped to the valid rectangle) so every output pixel comes from inside the source image.
Pixel convention everywhere in the written model = COLMAP's (top-left corner of the image is (0,0), the centre of
the first pixel is (0.5,0.5)); cv2 calls are made in cv2's convention (centre of first pixel = (0,0)) and converted.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
INGEST_DIR = ROOT / "runs" / "ingest"
LONG_SIDE = 1600
IMAGES_R = "images_r"
JPEG_QUALITY = 95


# ---------------------------------------------------------------------------------------------------- data

@dataclass
class RawScene:
    """What a source loader hands to `normalise`. Cameras are the SOURCE cameras (before undistortion)."""
    name: str
    dataset: str
    names: list[str]                    # output file names, sorted
    paths: list[Path]                   # source image per name
    cam_of: list[int]                   # camera id per name
    cameras: dict[int, dict]            # id -> {width, height, fx, fy, cx, cy (COLMAP convention), model, dist}
    w2c: np.ndarray                     # (N,4,4) world-to-camera, OpenCV axes
    points: np.ndarray                  # (P,3)
    points_rgb: np.ndarray              # (P,3) uint8
    passes: dict | None = None          # {"A": [...], "B": [...]} only if documented
    notes: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------------------------------- rules

def reduction_factor(width: int, height: int, long_side: int = LONG_SIDE) -> int:
    """Smallest whole f >= 1 with max(w // f, h // f) <= long_side (the remainder is cropped first)."""
    f = 1
    while max(width // f, height // f) > long_side:
        f += 1
    return f


def _cv_K(c):
    return np.array([[c["fx"], 0, c["cx"] - 0.5], [0, c["fy"], c["cy"] - 0.5], [0, 0, 1.0]])


def _dist(c):
    m, d = c.get("model", "PINHOLE"), list(c.get("dist", []))
    if m == "PINHOLE" or not any(d):
        return m, None
    if m == "OPENCV":
        d = (d + [0.0] * 5)[:5] if len(d) in (4, 5) else None
        if d is None:
            raise ValueError("OPENCV distortion needs k1,k2,p1,p2[,k3]")
        return m, np.array(d, dtype=np.float64)
    if m == "OPENCV_FISHEYE":
        if len(d) != 4:
            raise ValueError("OPENCV_FISHEYE needs k1..k4")
        return m, np.array(d, dtype=np.float64)
    raise ValueError(f"camera model {m!r} cannot be undistorted exactly here; refusing to approximate")


class Rectifier:
    """Source image -> undistorted, valid-rectangle crop, common-size crop, area reduction by f.

    `.map_to_source(u, v)` gives, for pixel-centre coordinates in the OUTPUT image (cv2 convention), the source
    location each output pixel is sampled from (the reduction is the exact box average of f x f blocks centred on
    that location). `.K_out` is the COLMAP-convention intrinsics of the output."""

    def __init__(self, cam: dict, out_wh_pre: tuple[int, int] | None, f: int | None):
        self.cam = cam
        w, h = int(cam["width"]), int(cam["height"])
        self.src_wh = (w, h)
        model, dist = _dist(cam)
        Kc = _cv_K(cam)
        self.model = model
        self.Kc, self.dist = Kc, dist
        self.undistorted = dist is not None
        if dist is None:
            self.newK, self.roi = Kc.copy(), (0, 0, w, h)
            self.map = None
        else:
            if model == "OPENCV":
                newK, roi = cv2.getOptimalNewCameraMatrix(Kc, dist, (w, h), 0, (w, h))
                m1, m2 = cv2.initUndistortRectifyMap(Kc, dist, None, newK, (w, h), cv2.CV_32FC1)
            else:
                newK = cv2.fisheye.estimateNewCameraMatrixForUndistortRectify(Kc, dist, (w, h), np.eye(3), balance=0.0)
                m1, m2 = cv2.fisheye.initUndistortRectifyMap(Kc, dist, np.eye(3), newK, (w, h), cv2.CV_32FC1)
                ok = (m1 >= 0) & (m1 <= w - 1) & (m2 >= 0) & (m2 <= h - 1)
                ys, xs = np.where(ok)
                roi = _largest_valid_rect(ok)
            x, y, rw, rh = roi
            # every output pixel must sample inside the source image: shrink until true
            while rw > 0 and rh > 0:
                a, b = m1[y:y + rh, x:x + rw], m2[y:y + rh, x:x + rw]
                if a.min() >= 0 and a.max() <= w - 1 and b.min() >= 0 and b.max() <= h - 1:
                    break
                x, y, rw, rh = x + 1, y + 1, rw - 2, rh - 2
            if rw <= 0 or rh <= 0:
                raise ValueError("no valid rectangle after undistortion")
            self.newK, self.roi, self.map = newK, (x, y, rw, rh), (m1, m2)
        x, y, rw, rh = self.roi
        self.pre_wh = (rw, rh)             # size after undistort + valid-rect crop
        self._cx0, self._cy0 = x, y
        self.f = f
        self.out_pre = None
        if out_wh_pre is not None:
            self.set_target(out_wh_pre, f)

    def set_target(self, pre_wh, f):
        """pre_wh = common size (<= self.pre_wh) kept from the top-left; f = reduction factor."""
        pw, ph = pre_wh
        if pw > self.pre_wh[0] or ph > self.pre_wh[1]:
            raise ValueError("target larger than this camera's valid rectangle")
        self.f = f
        self.crop_wh = ((pw // f) * f, (ph // f) * f)
        self.out_wh = (pw // f, ph // f)
        K = self.newK.copy()
        K[0, 2] += 0.5 - self._cx0
        K[1, 2] += 0.5 - self._cy0          # COLMAP convention, relative to the cropped image
        K[0, :] /= f
        K[1, :] /= f
        self.K_out = K

    def map_to_source(self, u, v):
        """Output pixel-centre coords (cv2 convention) -> source coords (cv2 convention)."""
        f = self.f
        ux = (np.asarray(u, float) + 0.5) * f - 0.5 + self._cx0
        vy = (np.asarray(v, float) + 0.5) * f - 0.5 + self._cy0
        if self.map is None:
            return ux, vy
        m1, m2 = self.map
        x0 = np.clip(np.floor(ux).astype(int), 0, m1.shape[1] - 2)
        y0 = np.clip(np.floor(vy).astype(int), 0, m1.shape[0] - 2)
        ax, ay = ux - x0, vy - y0

        def bil(m):
            return ((1 - ay) * ((1 - ax) * m[y0, x0] + ax * m[y0, x0 + 1])
                    + ay * ((1 - ax) * m[y0 + 1, x0] + ax * m[y0 + 1, x0 + 1]))
        return bil(m1), bil(m2)

    def forward_points(self, uv):
        """Inverse of `map_to_source`: source coords (cv2 convention, one (N,2) array) -> output pixel-centre coords (cv2 convention, N x 2). Undistort (to the new camera matrix),
        subtract the valid-rectangle origin, then the reduction: out = (x_undist - x0 + 0.5) / f - 0.5."""
        uv = np.asarray(uv, float).reshape(-1, 2)
        if self.map is None:
            ux = uv
        else:
            pts = uv.reshape(-1, 1, 2)
            if self.model == "OPENCV":
                ux = cv2.undistortPoints(pts, self.Kc, self.dist, None, None, self.newK,
                                      (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 100, 1e-12))
            else:
                ux = cv2.fisheye.undistortPoints(pts, self.Kc, self.dist, None, np.eye(3), self.newK,
                                                 (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, 100, 1e-12))
            ux = ux.reshape(-1, 2)
        f = self.f
        return np.c_[(ux[:, 0] - self._cx0 + 0.5) / f - 0.5, (ux[:, 1] - self._cy0 + 0.5) / f - 0.5]

    def apply(self, img: np.ndarray) -> np.ndarray:
        if self.map is not None:
            img = cv2.remap(img, self.map[0], self.map[1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        x, y = self._cx0, self._cy0
        cw, ch = self.crop_wh
        img = img[y:y + ch, x:x + cw]
        if self.f > 1:
            img = cv2.resize(img, self.out_wh, interpolation=cv2.INTER_AREA)
        if img.dtype == np.uint8:
            return img
        return np.clip(np.rint(img), 0, 255).astype(np.uint8)


def _largest_valid_rect(ok: np.ndarray):
    """A large axis-aligned all-True rectangle (greedy shrink from the full frame, centred) for fisheye maps."""
    h, w = ok.shape
    x0, y0, x1, y1 = 0, 0, w, h
    while x1 > x0 and y1 > y0 and not ok[y0:y1, x0:x1].all():
        # trim the side with the most bad pixels
        sub = ~ok[y0:y1, x0:x1]
        cand = {"l": sub[:, 0].sum(), "r": sub[:, -1].sum(), "t": sub[0].sum(), "b": sub[-1].sum()}
        k = max(cand, key=cand.get)
        if k == "l": x0 += 1
        elif k == "r": x1 -= 1
        elif k == "t": y0 += 1
        else: y1 -= 1
    return (x0, y0, x1 - x0, y1 - y0)


# ---------------------------------------------------------------------------------------------------- model io

def _quat_wxyz(R: np.ndarray):
    from scipy.spatial.transform import Rotation
    x, y, z, w = Rotation.from_matrix(R).as_quat()
    return np.array([w, x, y, z])


def write_colmap_model(out_dir: Path, cameras: dict[int, dict], names, cam_of, w2c, points, points_rgb):
    """Write sparse/0/{cameras,images,points3D}.bin via a temporary text model + pycolmap."""
    import pycolmap
    sparse = out_dir / "sparse" / "0"
    sparse.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        with open(td / "cameras.txt", "w") as f:
            for cid, c in sorted(cameras.items()):
                f.write(f"{cid} PINHOLE {c['width']} {c['height']} {c['fx']:.17g} {c['fy']:.17g} {c['cx']:.17g} {c['cy']:.17g}\n")
        with open(td / "images.txt", "w") as f:
            for i, n in enumerate(names):
                q, t = _quat_wxyz(w2c[i][:3, :3]), w2c[i][:3, 3]
                f.write(f"{i + 1} " + " ".join(f"{float(x):.17g}" for x in (*q, *t)) + f" {cam_of[i]} {n}\n\n")
        with open(td / "points3D.txt", "w") as f:
            for j, (p, c) in enumerate(zip(points, points_rgb)):
                f.write(f"{j + 1} {float(p[0]):.17g} {float(p[1]):.17g} {float(p[2]):.17g} {int(c[0])} {int(c[1])} {int(c[2])} 0\n")
        rec = pycolmap.Reconstruction(str(td))
        rec.write_binary(str(sparse))


def source_hash(paths: list[Path]) -> str:
    rows = sorted((p.name, p.stat().st_size) for p in paths)
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- normalise

def load_raw(name: str) -> RawScene:
    from afterframe.ingest import registry
    row = registry.row(name)
    if row["dataset"] == "tanksandtemples":
        if row["poses"] is None:
            raise ValueError(f"{name}: no reference cameras yet (Tanks and Temples ships no poses; a later step registers them)")
        from afterframe.ingest.tnt_scene import load_tnt
        return load_tnt(name, registry.source_dir(name))
    if row["dataset"] == "mipnerf360":
        raise ValueError(f"{name}: Mip-NeRF 360 scenes are not copied; use registry.scene_dir()")
    if row["dataset"] == "eth3d":
        from afterframe.ingest.eth3d_scene import load_eth3d
        return load_eth3d(name, registry.source_dir(name))
    if row["dataset"] == "nerfbusters":
        from afterframe.ingest.nerfstudio_scene import load_nerfbusters
        return load_nerfbusters(name, registry.source_dir(name))
    if row["dataset"] == "mipnerf360_extra":
        raise ValueError(f"{name}: the 360-extra layout was never read; not wired (sealed recipe, step 52)")
    raise ValueError(f"unknown dataset {row['dataset']}")


def plan(raw: RawScene):
    """Rectifiers per camera with a common target size and one factor. Raises for what cannot be done exactly."""
    rects = {cid: Rectifier(c, None, None) for cid, c in raw.cameras.items()}
    used = sorted(set(raw.cam_of))
    pw = min(rects[c].pre_wh[0] for c in used)
    ph = min(rects[c].pre_wh[1] for c in used)
    f = reduction_factor(pw, ph)
    for c in used:
        rects[c].set_target((pw, ph), f)
    return rects, used, (pw, ph), f


def normalise(name: str, out_root: Path = INGEST_DIR, threads: int = 8, verbose: bool = True) -> dict:
    from afterframe.ingest import registry
    raw = load_raw(name)
    rects, used, pre, f = plan(raw)
    # a TEST id ('dataset/scene', through the door) is written under its run folder, keyed by dataset AND scene
    out = registry._where(name, "ingest", None) if registry.is_sealed_id(name) else out_root / name
    img_dir = out / IMAGES_R
    img_dir.mkdir(parents=True, exist_ok=True)
    out_wh = rects[used[0]].out_wh
    suffixes = {p.suffix.lower() for p in raw.paths}
    if not suffixes <= {".png", ".jpg", ".jpeg"}:
        raise ValueError(f"unsupported image types {suffixes}")

    def work(i):
        p = raw.paths[i]
        img = cv2.imread(str(p), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if img is None:
            raise IOError(f"cannot read {p}")
        c = raw.cameras[raw.cam_of[i]]
        if img.shape[1] != c["width"] or img.shape[0] != c["height"]:
            raise ValueError(f"{p.name}: image is {img.shape[1]}x{img.shape[0]}, camera says {c['width']}x{c['height']}")
        o = rects[raw.cam_of[i]].apply(img)
        dst = img_dir / raw.names[i]
        if p.suffix.lower() == ".png":
            cv2.imwrite(str(dst), o)
        else:
            cv2.imwrite(str(dst), o, [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
        return o.shape[1], o.shape[0]

    with ThreadPoolExecutor(threads) as ex:
        sizes = list(ex.map(work, range(len(raw.names))))
    assert set(sizes) == {out_wh}, f"unexpected sizes {set(sizes)}"

    cams_out = {}
    for cid in used:
        K = rects[cid].K_out
        cams_out[cid] = dict(width=out_wh[0], height=out_wh[1], fx=float(K[0, 0]), fy=float(K[1, 1]),
                             cx=float(K[0, 2]), cy=float(K[1, 2]))
    write_colmap_model(out, cams_out, raw.names, raw.cam_of, raw.w2c, raw.points, raw.points_rgb)
    meta = dict(
        scene=name, dataset=raw.dataset, images_folder=IMAGES_R, n_images=len(raw.names),
        source=dict(n_files=len(raw.paths), sha256_name_size=source_hash(raw.paths),
                    sizes=sorted({(c["width"], c["height"]) for c in raw.cameras.values()}),
                    n_cameras=len({c for c in raw.cam_of})),
        factor=f, resampling="cv2.INTER_AREA" if f > 1 else "none",
        undistorted=any(r.undistorted for r in rects.values()),
        undistort=[dict(camera=cid, model=rects[cid].model, valid_rect_xywh=list(rects[cid].roi),
                        undistorted=rects[cid].undistorted) for cid in used],
        common_size_before_reduction=list(pre),
        crop_to_multiple_of_f=list(rects[used[0]].crop_wh), output_size=list(out_wh),
        intrinsics_colmap_convention={str(c): [v["fx"], v["fy"], v["cx"], v["cy"]] for c, v in cams_out.items()},
        camera_of_image=dict(zip(raw.names, [int(c) for c in raw.cam_of])),
        jpeg_quality=JPEG_QUALITY if ".jpg" in suffixes or ".jpeg" in suffixes else None,
        points3D=dict(n=int(len(raw.points)), **raw.notes.get("points", {})),
        passes=raw.passes, notes={k: v for k, v in raw.notes.items() if k != "points"},
    )
    (out / "scene_meta.json").write_text(json.dumps(meta, indent=1))
    if verbose:
        print(f"{name}: {len(raw.names)} images -> {out_wh[0]}x{out_wh[1]} (f={f}, undistorted={meta['undistorted']}, "
              f"cameras={meta['source']['n_cameras']}, points={len(raw.points)})")
    return meta


# ---------------------------------------------------------------------------------------------------- CLI

def main(argv=None):
    ap = argparse.ArgumentParser(prog="afterframe.ingest.normalise")
    ap.add_argument("--scene")
    ap.add_argument("--check")
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args(argv)
    if a.scene:
        try:
            from afterframe.ingest import registry
            registry.refuse_bare_in_sealed(a.scene)
            normalise(a.scene, threads=a.threads)
        except ValueError as e:
            print(f"REFUSED {a.scene}: {e}")
            return 2
    if a.check:
        from afterframe.ingest.checks import run_checks
        return 0 if run_checks(a.check) else 1
    if not (a.scene or a.check):
        ap.error("give --scene NAME or --check NAME")
    return 0


if __name__ == "__main__":
    sys.exit(main())
