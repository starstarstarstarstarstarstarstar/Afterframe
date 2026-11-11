"""DyCheck-iPhone scenes (a third-party copy of the release) -> cameras in OUR convention, plus a wiring check.

Layout read from the file list of the copy (step 33; nothing here is recalled from memory):
    rgb/2x/<cam>_<frame>.png  camera/<cam>_<frame>.json  depth/2x/<cam>_<frame>.npy (camera 0 only)
    covisible/2x/val/<cam>_<frame>.png (fixed cameras)  splits/{train,val}.json  scene.json  extra.json
camera 0 = the handheld camera, cameras 1 and 2 = fixed cameras at the same time stamps (they are the `val` split).

Camera files hold, per frame: focal_length, principal_point (pixels of the FULL-size image, `image_size` = [w, h]),
pixel_aspect_ratio, skew, radial / tangential distortion, orientation (3x3 = world-to-camera rotation, rows are the
camera's x, y, z axes written in world coordinates) and position (camera centre in world). Our convention is x right,
y down, z forward, camera-to-world: R_c2w = orientation.T, t = position. The files are used at the 2x folder size
(image_size / 2); intrinsics are divided by `factor` = 2.

`python -m afterframe.ingest.dycheck_scene --scene DIR --summary` prints one table.
`python -m afterframe.ingest.dycheck_scene --scene DIR --camcheck [--out runs/moving/camcheck_<scene>.jpg]` runs the
wiring check (a known-answer test of the cameras, never a result about a method).
Never unpickles (`allow_pickle=False`); refuses archive members with an absolute path or `..`.
"""
from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

FACTOR = 2
FIXED_CAMERAS = (1, 2)
MOVING_CAMERA = 0


def check_member_name(name: str) -> str:
    """Refuse an archive member name with an absolute path or a `..` part (returns the name)."""
    p = Path(name)
    if p.is_absolute() or name.startswith(("/", "\\")) or ".." in p.parts or ".." in name.replace("\\", "/").split("/"):
        raise ValueError(f"refused archive member: {name!r}")
    return name


@dataclass
class Frame:
    name: str
    cam: int
    time_id: int
    K: np.ndarray  # 3x3 at the 2x image size
    c2w: np.ndarray  # 4x4, OUR convention (x right, y down, z forward)
    size: tuple[int, int]  # (w, h) at the 2x folder size
    distortion: tuple[float, ...]
    skew: float
    pixel_aspect: float


@dataclass
class Scene:
    root: Path
    frames: dict[str, Frame] = field(default_factory=dict)
    train: list[str] = field(default_factory=list)
    test: list[str] = field(default_factory=list)
    fps: float | None = None
    scale_m: float | None = None  # the data does not give metres
    has_depth: bool = False
    has_covisible: bool = False

    def cameras(self) -> dict[int, list[Frame]]:
        out: dict[int, list[Frame]] = {}
        for f in self.frames.values():
            out.setdefault(f.cam, []).append(f)
        for v in out.values():
            v.sort(key=lambda f: f.time_id)
        return out


def orientation_position_to_c2w(orientation, position, convert: bool = True) -> np.ndarray:
    """Camera file -> camera-to-world 4x4 in OUR axes. convert=False reads the orientation as if it were already
    camera-to-world (the control of the wiring check: the classic silent error)."""
    R = np.asarray(orientation, float).reshape(3, 3)
    c2w = np.eye(4)
    c2w[:3, :3] = R.T if convert else R
    c2w[:3, 3] = np.asarray(position, float)
    return c2w


def intrinsics(cam_json: dict, factor: int = FACTOR) -> np.ndarray:
    f = float(cam_json["focal_length"])
    ar = float(cam_json.get("pixel_aspect_ratio", 1.0))
    cx, cy = (float(v) for v in cam_json["principal_point"])
    K = np.array([[f, float(cam_json.get("skew", 0.0)), cx], [0.0, f * ar, cy], [0.0, 0.0, 1.0]])
    K[:2] /= factor
    return K


def resolve_root(scene_dir) -> Path:
    """The folder that holds camera/ and splits/ (the extraction nests one folder named after the scene)."""
    d = Path(scene_dir)
    for c in (d, *sorted(p for p in d.iterdir() if p.is_dir())):
        if (c / "camera").is_dir():
            return c
    raise FileNotFoundError(f"no camera/ folder under {d}")


def load(scene_dir) -> Scene:
    root = resolve_root(scene_dir)
    sp = root / "splits"
    for need in ("train.json", "val.json"):
        if not (sp / need).is_file():
            raise FileNotFoundError(f"scene {root} has no splits/{need}: no rule says which frames train and which test")
    train_j = json.loads((sp / "train.json").read_text())
    val_j = json.loads((sp / "val.json").read_text())
    s = Scene(root=root)
    for split_j, lst in ((train_j, s.train), (val_j, s.test)):
        for name, cam, tid in zip(split_j["frame_names"], split_j["camera_ids"], split_j["time_ids"]):
            check_member_name(name)
            cj = json.loads((root / "camera" / f"{name}.json").read_text())
            w, h = (int(v) // FACTOR for v in cj["image_size"])
            dist = tuple(float(v) for v in (*cj.get("radial_distortion", []), *cj.get("tangential_distortion", [])))
            s.frames[name] = Frame(name, int(cam), int(tid), intrinsics(cj), orientation_position_to_c2w(cj["orientation"], cj["position"]),
                                   (w, h), dist, float(cj.get("skew", 0.0)), float(cj.get("pixel_aspect_ratio", 1.0)))
            lst.append(name)
    ex = root / "extra.json"
    if ex.is_file():
        s.fps = json.loads(ex.read_text()).get("fps")
    s.has_depth = (root / "depth" / "2x").is_dir()
    s.has_covisible = (root / "covisible" / "2x").is_dir()
    return s


def load_image(scene: Scene, name: str) -> np.ndarray:
    from PIL import Image

    im = Image.open(scene.root / "rgb" / "2x" / f"{check_member_name(name)}.png").convert("RGB")
    return np.asarray(im, np.float32) / 255.0


def load_depth(scene: Scene, name: str) -> np.ndarray:
    d = np.load(scene.root / "depth" / "2x" / f"{check_member_name(name)}.npy", allow_pickle=False)
    return d[..., 0] if d.ndim == 3 else d


def load_covisible(scene: Scene, name: str) -> np.ndarray:
    from PIL import Image

    p = scene.root / "covisible" / "2x" / "val" / f"{check_member_name(name)}.png"
    return np.asarray(Image.open(p)) > 127


# ------------------------------------------------------------------------------------------------ geometry
def project(K: np.ndarray, c2w: np.ndarray, pts_w: np.ndarray):
    """World points (N,3) -> pixels (N,2) and camera depth z (N,) in a camera with intrinsics K, camera-to-world c2w."""
    w2c = np.linalg.inv(c2w)
    pc = pts_w @ w2c[:3, :3].T + w2c[:3, 3]
    z = pc[:, 2]
    uv = (pc @ K.T)[:, :2] / np.where(np.abs(z) < 1e-9, 1e-9, z)[:, None]
    return uv, z


def lift(K: np.ndarray, c2w: np.ndarray, depth: np.ndarray):
    """Every pixel of a z-depth map -> world points (H*W,3); validity mask (depth > 0, finite)."""
    h, w = depth.shape
    v, u = np.mgrid[0:h, 0:w].astype(np.float64)
    rays = np.stack([(u - K[0, 2]) / K[0, 0], (v - K[1, 2]) / K[1, 1], np.ones_like(u)], -1).reshape(-1, 3)
    pc = rays * depth.reshape(-1, 1)
    pw = pc @ c2w[:3, :3].T + c2w[:3, 3]
    ok = np.isfinite(depth.reshape(-1)) & (depth.reshape(-1) > 0)
    return pw, ok


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = float(np.mean((a - b) ** 2))
    return 99.0 if mse <= 1e-12 else min(60.0, -10.0 * math.log10(mse))


def carry(scene: Scene, moving: Frame, fixed_K, fixed_c2w, fixed_size, c2w_moving=None, depth=None, rgb=None):
    """Carry the moving camera's pixels into a fixed camera. Returns (image (H,W,3) with a z-buffer, hit mask, list of
    (colour carried, colour the fixed photo has) is made by the caller)."""
    depth = load_depth(scene, moving.name) if depth is None else depth
    rgb = load_image(scene, moving.name) if rgb is None else rgb
    pw, ok = lift(moving.K, moving.c2w if c2w_moving is None else c2w_moving, depth)
    uv, z = project(fixed_K, fixed_c2w, pw)
    W, H = fixed_size
    ui, vi = np.round(uv[:, 0]).astype(int), np.round(uv[:, 1]).astype(int)
    inside = ok & (z > 1e-6) & (ui >= 0) & (ui < W) & (vi >= 0) & (vi < H)
    idx = np.nonzero(inside)[0]
    order = idx[np.argsort(-z[idx])]  # far first, so near points overwrite far ones (z-buffer)
    img = np.zeros((H, W, 3), np.float32)
    hit = np.zeros((H, W), bool)
    img[vi[order], ui[order]] = rgb.reshape(-1, 3)[order]
    hit[vi[order], ui[order]] = True
    return img, hit, float(inside.sum() / max(1, ok.sum()))


def camcheck_stamp(scene: Scene, t: int, fixed_cam: int, pose_cam: int | None = None, convert: bool = True):
    """PSNR between the moving camera's pixels carried into `fixed_cam` (using the pose of `pose_cam`, default the same
    camera; convert=False = pose read without the convention change) and the fixed camera's real photo, over the pixels
    that land. Returns (psnr, share of the moving camera's pixels that land inside the frame, carried image, photo, hit)."""
    pose_cam = fixed_cam if pose_cam is None else pose_cam
    mov = scene.frames[f"0_{t:05d}"]
    fix = scene.frames[f"{fixed_cam}_{t:05d}"]
    posef = scene.frames[f"{pose_cam}_{t:05d}"]
    root = scene.root
    if convert:
        c2w_f, c2w_m = posef.c2w, mov.c2w
    else:
        cj_f = json.loads((root / "camera" / f"{posef.name}.json").read_text())
        cj_m = json.loads((root / "camera" / f"{mov.name}.json").read_text())
        c2w_f = orientation_position_to_c2w(cj_f["orientation"], cj_f["position"], convert=False)
        c2w_m = orientation_position_to_c2w(cj_m["orientation"], cj_m["position"], convert=False)
    img, hit, share = carry(scene, mov, fix.K, c2w_f, fix.size, c2w_moving=c2w_m)
    photo = load_image(scene, fix.name)
    if hit.sum() < 50:
        return 0.0, share, img, photo, hit
    return psnr(img[hit], photo[hit]), share, img, photo, hit


def common_times(scene: Scene) -> list[int]:
    cams = scene.cameras()
    sets = [{f.time_id for f in cams[c]} for c in (MOVING_CAMERA, *FIXED_CAMERAS) if c in cams]
    return sorted(set.intersection(*sets)) if sets else []


def motion_numbers(scene: Scene) -> dict:
    """Numbers only: path length of the moving camera (scene units; no metres in the data) and the angle it swings
    around the scene's middle per second (middle = least-squares point nearest to every optical axis)."""
    fr = scene.cameras()[MOVING_CAMERA]
    P = np.array([f.c2w[:3, 3] for f in fr])
    D = np.array([f.c2w[:3, 2] for f in fr])
    A = np.zeros((3, 3))
    b = np.zeros(3)
    for p, d in zip(P, D):
        M = np.eye(3) - np.outer(d, d)
        A += M
        b += M @ p
    mid = np.linalg.solve(A, b)
    V = P - mid
    V /= np.linalg.norm(V, axis=1, keepdims=True)
    ang = np.degrees(np.arccos(np.clip(np.sum(V[1:] * V[:-1], 1), -1, 1)))
    dt = np.diff([f.time_id for f in fr]).astype(float)
    dur = (fr[-1].time_id - fr[0].time_id) / (scene.fps or 30.0)
    path = float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())
    dist = float(np.linalg.norm(P - mid, axis=1).mean())
    return {"frames": len(fr), "duration_s": dur, "path_length_units": path, "mean_dist_to_middle_units": dist,
            "path_over_dist": path / dist, "swing_total_deg": float(ang.sum()),
            "swing_deg_per_s": float(ang.sum() / dur) if dur else float("nan"),
            "net_angle_first_to_last_deg": float(np.degrees(np.arccos(np.clip(V[0] @ V[-1], -1, 1))))}


def camcheck(scene: Scene, stamps: list[int] | None = None, out: Path | None = None) -> dict:
    ts = common_times(scene)
    if stamps is None:
        stamps = [ts[int(round(i * (len(ts) - 1) / 4))] for i in range(5)]
    rows = []
    for t in stamps:
        r = {"t": t}
        for fc in FIXED_CAMERAS:
            other = [c for c in FIXED_CAMERAS if c != fc][0]
            right, share, img, photo, hit = camcheck_stamp(scene, t, fc)
            swapped = camcheck_stamp(scene, t, fc, pose_cam=other)[0]
            noconv = camcheck_stamp(scene, t, fc, convert=False)[0]
            r[fc] = {"right": right, "swapped": swapped, "noconv": noconv, "share": share}
        r["right"] = float(np.mean([r[c]["right"] for c in FIXED_CAMERAS]))
        r["swapped"] = float(np.mean([r[c]["swapped"] for c in FIXED_CAMERAS]))
        r["noconv"] = float(np.mean([r[c]["noconv"] for c in FIXED_CAMERAS]))
        r["pass_swapped"] = r["right"] - r["swapped"] >= 3.0
        r["pass_noconv"] = r["right"] - r["noconv"] >= 3.0
        rows.append(r)
    res = {"stamps": rows, "bar_met": sum(r["pass_swapped"] and r["pass_noconv"] for r in rows) >= 4}
    if out is not None:
        from PIL import Image

        t = stamps[len(stamps) // 2]
        panels = []
        for fc in FIXED_CAMERAS:
            _, _, img, photo, _ = camcheck_stamp(scene, t, fc)
            mov = load_image(scene, f"0_{t:05d}")
            panels.append(np.concatenate([mov, img, photo], 1))
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Image.fromarray((np.concatenate(panels, 0) * 255).astype(np.uint8)).save(out, quality=90)
        res["picture"] = str(out)
        res["picture_stamp"] = t
    return res


def summary(scene: Scene) -> str:
    lines = [f"scene {scene.root}", f"{'camera':>6} {'frames':>6} {'train':>5} {'test':>5} {'time ids':>12} {'size':>9} {'dist':>5}"]
    tr, te = set(scene.train), set(scene.test)
    for c, fr in sorted(scene.cameras().items()):
        t = [f.time_id for f in fr]
        lines.append(f"{c:>6} {len(fr):>6} {sum(f.name in tr for f in fr):>5} {sum(f.name in te for f in fr):>5} "
                     f"{min(t):>5}-{max(t):<6} {fr[0].size[0]}x{fr[0].size[1]:<4} {'yes' if any(any(f.distortion) for f in fr) else 'none':>5}")
    lines.append(f"fps {scene.fps}  metres: {scene.scale_m}  depth(moving): {scene.has_depth}  covisible(fixed): {scene.has_covisible}")
    return "\n".join(lines)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--scene", required=True)
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--camcheck", action="store_true")
    ap.add_argument("--motion", action="store_true")
    ap.add_argument("--out")
    a = ap.parse_args()
    sc = load(a.scene)
    if a.summary:
        print(summary(sc))
    if a.motion:
        print(json.dumps(motion_numbers(sc), indent=1))
    if a.camcheck:
        res = camcheck(sc, out=Path(a.out) if a.out else None)
        for r in res["stamps"]:
            print(f"t={r['t']:>4} right {r['right']:6.2f} swapped {r['swapped']:6.2f} noconv {r['noconv']:6.2f} | "
                  + " ".join(f"cam{c}: {r[c]['right']:.2f}/{r[c]['swapped']:.2f}/{r[c]['noconv']:.2f} land {100*r[c]['share']:.0f}%" for c in FIXED_CAMERAS))
        print("BAR (right beats both controls by >= 3 dB on >= 4 of 5 stamps):", "MET" if res["bar_met"] else "MISSED")
        if "picture" in res:
            print("picture", res["picture"], "stamp", res["picture_stamp"])


if __name__ == "__main__":
    main()
