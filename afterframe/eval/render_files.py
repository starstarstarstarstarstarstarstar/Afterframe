"""Renders of record as FILES (step 52b; docs/SEALED_RUN.md, docs/RUN_DEV.md).

The seal on a scored number is "hash the renders, then score the hashed files" - never "render again and compare":
on the GPU two renders of one model are NOT bit-identical (the repeat noise measured on garden is in docs/RUN_DEV.md).
So the render stage writes the files below and no score; the scoring stage opens photos, masks and these files and has
no model to render with.

Per method, under DIR/<method>/ (the caller gives DIR; nothing here builds a runs/ path):
  <stem>.raw.png      render at the aligned reference pose, clamped to [0, 1], RGB, 16-bit PNG, value = round(x * 65535)
  <stem>.refined.png  ONLY for a differentiable method: the render at the nudged pose, BEFORE any colour fit
  <stem>.alpha.png    16-bit, one channel, same rule
  <stem>.claimed.png  8-bit, 0 / 255
  meta.json           images, differentiable, image size, mean_rgb of the training images, the nudge's movement and losses
                      (`pose_info`), the commit of the code's own repository, and "run" (run-level facts for scores.json)
The colour fit is NOT stored: the scorer computes it from (file, photo). The writer never clamps: a value outside [0, 1]
or a NaN raises (`to_u16`); the callers clamp explicitly where the rule says so.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np
import torch

SCALE = 65535
FILE_KINDS_ALWAYS = ("raw", "alpha", "claimed")
ROUNDING = "round(x * 65535)"


class RenderRefusal(SystemExit):
    """A render file the scorer cannot use. Exit code 2, one line on stderr naming the file."""

    def __init__(self, msg):
        super().__init__(2)
        self.msg = msg


def refuse(msg):
    import sys
    print(f"REFUSED: {msg}", file=sys.stderr)
    raise RenderRefusal(msg)


# ------------------------------------------------------------------------------------------------ the 16-bit rule
def to_u16(x) -> np.ndarray:
    """float in [0, 1] -> uint16, round(x * 65535). Raises on NaN / inf / anything outside [0, 1] (no silent clamp)."""
    a = np.asarray(x.detach().cpu().numpy() if isinstance(x, torch.Tensor) else x, dtype=np.float64)
    if not np.isfinite(a).all():
        raise ValueError("render value is NaN or infinite: refused, not clamped")
    if a.min(initial=0.0) < 0.0 or a.max(initial=1.0) > 1.0:
        raise ValueError(f"render value outside [0, 1] ({a.min():.6g} .. {a.max():.6g}): refused, not clamped")
    return np.rint(a * SCALE).astype(np.uint16)


def from_u16(a) -> np.ndarray:
    """The inverse of `to_u16`: uint16 -> float64 in [0, 1]."""
    a = np.asarray(a)
    if a.dtype != np.uint16:
        raise ValueError(f"expected uint16, got {a.dtype}")
    return a.astype(np.float64) / SCALE


def _cv2():
    import cv2
    return cv2


def write_png(path, arr: np.ndarray):
    """uint16 (H,W) or (H,W,3 RGB), or uint8 (H,W): lossless PNG. Fixed encoder settings -> same input, same bytes."""
    cv2 = _cv2()
    arr = np.ascontiguousarray(arr[..., ::-1] if arr.ndim == 3 else arr)        # cv2 stores BGR
    ok = cv2.imwrite(str(path), arr, [cv2.IMWRITE_PNG_COMPRESSION, 6])
    if not ok:
        raise OSError(f"could not write {path}")


def read_png(path, shape, dtype, channels):
    """-> array (H,W) or (H,W,3) RGB of `dtype`; REFUSED naming the file when missing, unreadable, truncated, or of another size."""
    p = Path(path)
    if not p.is_file():
        refuse(f"render file missing: {p}")
    cv2 = _cv2()
    try:
        a = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
    except Exception as e:                                      # noqa: BLE001
        refuse(f"render file unreadable: {p} ({type(e).__name__})")
    if a is None:
        refuse(f"render file unreadable or truncated: {p}")
    if a.dtype != dtype:
        refuse(f"render file {p} has dtype {a.dtype}, expected {np.dtype(dtype)}")
    if channels == 3:
        if a.ndim != 3 or a.shape[2] != 3:
            refuse(f"render file {p} is not a 3-channel image (shape {a.shape})")
        a = a[..., ::-1]
    elif a.ndim != 2:
        refuse(f"render file {p} is not a single-channel image (shape {a.shape})")
    if tuple(a.shape[:2]) != tuple(shape):
        refuse(f"render file {p} is {a.shape[0]}x{a.shape[1]} (H x W), the scene's size is {shape[0]}x{shape[1]}")
    return np.ascontiguousarray(a)


def _commit() -> str:
    """git rev-parse HEAD of the repository this code lives in (not of the caller's working directory)."""
    try:
        return subprocess.check_output(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
                                       text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:                                           # noqa: BLE001
        return "unknown"


# ------------------------------------------------------------------------------------------------ writer
class RenderWriter:
    """Collects the files of every (method, image); `finish()` writes each method's meta.json."""

    def __init__(self, out_dir, size, mean_rgb, run_meta=None, commit=None, method_meta=None):
        self.dir, self.size = Path(out_dir), (int(size[0]), int(size[1]))
        self.mean_rgb = [float(x) for x in mean_rgb]
        self.run = run_meta or {}                               # shared by every method of the folder (RenderReader checks)
        self.method_meta = method_meta                          # this writer's methods only (e.g. where imported files came from)
        self.commit = commit or _commit()
        self._m = {}                                            # method -> {"differentiable", "images": [], "pose_info": {}}

    def add(self, method, image, raw, claimed, alpha, refined=None, pose_info=None, differentiable=False):
        stem = Path(image).stem
        d = self.dir / method
        d.mkdir(parents=True, exist_ok=True)
        H, W = self.size
        for name, t in (("raw", raw), ("refined", refined)):
            if t is None:
                continue
            if tuple(t.shape) != (H, W, 3):
                raise ValueError(f"{method}/{image}: {name} render is {tuple(t.shape)}, expected {(H, W, 3)}")
            write_png(d / f"{stem}.{name}.png", to_u16(t))
        al = alpha.detach().float().clamp(0, 1) if isinstance(alpha, torch.Tensor) else np.clip(np.asarray(alpha, np.float32), 0, 1)
        write_png(d / f"{stem}.alpha.png", to_u16(al))
        cl = (claimed.detach().cpu().numpy() if isinstance(claimed, torch.Tensor) else np.asarray(claimed)).astype(bool)
        write_png(d / f"{stem}.claimed.png", (cl * 255).astype(np.uint8))
        if differentiable != (refined is not None):
            raise ValueError(f"{method}/{image}: a differentiable method carries refined.png, a non-differentiable one does not")
        rec = self._m.setdefault(method, {"differentiable": bool(differentiable), "images": [], "pose_info": {}})
        if rec["differentiable"] != bool(differentiable):
            raise ValueError(f"{method}: differentiable flag changed between images")
        rec["images"].append(image)
        if pose_info is not None:
            rec["pose_info"][image] = {k: float(v) for k, v in pose_info.items()}

    def finish(self):
        for method, rec in self._m.items():
            meta = {"method": method, "differentiable": rec["differentiable"], "image_size": list(self.size),
                    "images": rec["images"], "mean_rgb": self.mean_rgb, "pose_info": rec["pose_info"],
                    "rounding": ROUNDING, "commit": self.commit, "run": self.run}
            if self.method_meta is not None:
                meta["method_meta"] = self.method_meta
            (self.dir / method / "meta.json").write_text(json.dumps(meta, indent=1, sort_keys=True, allow_nan=False, default=_js))
        return sorted(self._m)


def _js(o):
    return o.item() if hasattr(o, "item") else str(o)


# ------------------------------------------------------------------------------------------------ the file-backed method
class FileMethod:
    """One method's folder, read back. It has no model and no `render`: only `load(image)` of files already written."""
    ORDER = ("floor", "N0", "N1", "N1x4", "a1", "oracle", "stock_refposes")

    def __init__(self, root, name, meta, size):
        self.root, self.name, self.size = Path(root), name, tuple(size)
        self.differentiable, self.images, self.pose_info = bool(meta["differentiable"]), list(meta["images"]), meta.get("pose_info", {})
        self.mean_rgb, self.commit, self.run = meta["mean_rgb"], meta["commit"], meta.get("run", {})
        self.method_meta = meta.get("method_meta")

    def expected_files(self, image):
        stem = Path(image).stem
        kinds = FILE_KINDS_ALWAYS + (("refined",) if self.differentiable else ())
        return [self.root / self.name / f"{stem}.{k}.png" for k in kinds]

    def load(self, image, dev="cpu"):
        """-> dict(raw, refined|None, alpha, claimed, pose_info|None) as torch tensors (float32 / bool) on `dev`."""
        stem, d = Path(image).stem, self.root / self.name
        t = lambda a: torch.from_numpy(a).to(dev)
        raw = t(from_u16(read_png(d / f"{stem}.raw.png", self.size, np.uint16, 3)).astype(np.float32))
        refined = None
        if self.differentiable:
            refined = t(from_u16(read_png(d / f"{stem}.refined.png", self.size, np.uint16, 3)).astype(np.float32))
        alpha = t(from_u16(read_png(d / f"{stem}.alpha.png", self.size, np.uint16, 1)).astype(np.float32))
        claimed = t(read_png(d / f"{stem}.claimed.png", self.size, np.uint8, 1) > 127)
        if self.differentiable and image not in self.pose_info:
            refuse(f"{d / 'meta.json'}: no pose_info for {image}")
        return {"raw": raw, "refined": refined, "alpha": alpha, "claimed": claimed,
                "pose_info": self.pose_info.get(image) if self.differentiable else None}


class RenderReader:
    """Every method folder under DIR. Refuses (naming the file) before anything is scored: a missing file, a missing
    meta.json, another image size, an image list that differs from the scene's test list, methods that disagree on mean_rgb."""

    def __init__(self, root, size, test):
        self.root = Path(root)
        if not self.root.is_dir():
            refuse(f"renders folder missing: {self.root}")
        found = sorted(p.parent.name for p in self.root.glob("*/meta.json"))
        stray = sorted(p.name for p in self.root.iterdir() if p.is_dir() and not (p / "meta.json").exists())
        if stray:
            refuse(f"{self.root / stray[0]}: method folder without meta.json")
        if not found:
            refuse(f"{self.root}: no method folder with a meta.json")
        order = [m for m in FileMethod.ORDER if m in found] + [m for m in found if m not in FileMethod.ORDER]
        self.size, self.methods = (int(size[0]), int(size[1])), {}
        for m in order:
            mp = self.root / m / "meta.json"
            try:
                meta = json.loads(mp.read_text())
                if list(meta["image_size"]) != list(self.size):
                    refuse(f"{mp}: image_size {meta['image_size']} differs from the scene's {list(self.size)}")
                fm = FileMethod(self.root, m, meta, self.size)
            except (KeyError, ValueError, TypeError) as e:
                refuse(f"{mp}: unreadable meta.json ({type(e).__name__}: {e})")
            if sorted(fm.images) != sorted(test):
                missing, extra = sorted(set(test) - set(fm.images)), sorted(set(fm.images) - set(test))
                refuse(f"{mp}: image list differs from the scene's test list (not in meta: {missing[:3]}, not in the test list: {extra[:3]})")
            for img in fm.images:
                for f in fm.expected_files(img):
                    if not f.is_file():
                        refuse(f"render file missing: {f}")
            self.methods[m] = fm
        means = {tuple(fm.mean_rgb) for fm in self.methods.values()}
        if len(means) != 1:
            refuse(f"{self.root}: methods disagree on mean_rgb")
        self.mean_rgb = list(next(iter(means)))
        runs = {json.dumps(fm.run, sort_keys=True) for fm in self.methods.values()}
        if len(runs) != 1:
            refuse(f"{self.root}: methods disagree on the run-level meta")
        self.run = next(iter(self.methods.values())).run
        self.commit = next(iter(self.methods.values())).commit

    def load(self, method, image, dev="cpu"):
        return self.methods[method].load(image, dev)
