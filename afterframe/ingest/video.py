"""Video front half: a phone clip in, a folder of chosen frames out; then cameras + undistortion on those frames.

    python -m afterframe.ingest.video VIDEO --out DIR [--max-frames N] [--prepare WORKDIR]

`extract_frames` (Part A): probe -> refuse if unusable -> cut the clip into equal TIME windows -> keep the sharpest
frame of each window -> write upright frames `frame_NNNNN.jpg` (JPEG q95, area reduction by the smallest whole
factor that brings the longer side to `long_side`; PREREG section 8) -> `frames.json`.
`prepare_frames` (Part B): one shared camera with radial distortion estimated on the chosen frames (pycolmap, CPU),
every registered frame undistorted with the ESTIMATED coefficients through `normalise.Rectifier` (alpha 0, valid
rectangle), written as a pinhole scene: images/ + sparse/0/ (`load_colmap_scene(dir, images="images")`).
Decoding is the system ffmpeg/ffprobe (CPU only; this module never selects a GPU encoder or decoder).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

FFMPEG, FFPROBE = "/usr/bin/ffmpeg", "/usr/bin/ffprobe"
SHARP_LONG_SIDE = 480            # sharpness is measured on the grey frame reduced to this longer side
JPEG_QUALITY = 95
MIN_SECONDS = 2.0
MIN_FRAMES = 20
WARN_FEW_FRAMES = 60
HDR_TRANSFERS = ("arib-std-b67", "smpte2084")
MAX_FRAMES_CAP = 400             # run_sfm refuses more than this many images


class VideoRefused(ValueError):
    """The clip cannot carry a reconstruction (or cannot be read faithfully); the message says why."""


# ------------------------------------------------------------------------------------------------ probe

def _run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, **kw)


def _rotation_of(stream: dict) -> int:
    """Clockwise degrees (0/90/180/270) a player applies to show the clip upright."""
    rot = None
    for sd in stream.get("side_data_list", []) or []:
        if "rotation" in sd:
            rot = float(sd["rotation"])        # ffprobe: counter-clockwise degrees, e.g. -90 = turn 90 clockwise
            rot = -rot
    if rot is None:
        tag = (stream.get("tags") or {}).get("rotate")
        if tag is not None:
            rot = float(tag)                    # old mp4 tag: clockwise degrees
    return int(round((rot or 0.0) % 360 / 90.0)) % 4 * 90


def _frac(s: str | None) -> float:
    try:
        a, b = str(s).split("/")
        return float(a) / float(b) if float(b) else 0.0
    except Exception:
        return 0.0


def probe(video) -> dict:
    video = str(video)
    if not Path(video).is_file():
        raise VideoRefused(f"{video}: no such file")
    r = _run([FFPROBE, "-v", "error", "-print_format", "json", "-show_streams", "-show_format", video])
    try:
        j = json.loads(r.stdout or b"{}")
    except Exception:
        j = {}
    if r.returncode != 0 or not j.get("streams"):
        raise VideoRefused(f"{video}: not a readable video file (ffprobe: {r.stderr.decode(errors='replace').strip()[:200]})")
    vs = [s for s in j["streams"] if s.get("codec_type") == "video" and not (s.get("disposition") or {}).get("attached_pic")]
    if not vs:
        raise VideoRefused(f"{video}: no video stream")
    s = vs[0]
    w, h = int(s["width"]), int(s["height"])
    rot = _rotation_of(s)
    dur = s.get("duration") or (j.get("format") or {}).get("duration")
    return {
        "coded_width": w, "coded_height": h, "rotation_cw": rot,
        "width": h if rot in (90, 270) else w, "height": w if rot in (90, 270) else h,
        "duration_s": float(dur) if dur not in (None, "N/A") else None,
        "nb_frames_header": int(s["nb_frames"]) if str(s.get("nb_frames", "")).isdigit() else None,
        "avg_frame_rate": _frac(s.get("avg_frame_rate")), "r_frame_rate": _frac(s.get("r_frame_rate")),
        "pix_fmt": s.get("pix_fmt"), "color_transfer": s.get("color_transfer"), "color_space": s.get("color_space"),
        "color_primaries": s.get("color_primaries"), "color_range": s.get("color_range"),
        "codec": s.get("codec_name"), "stream_index": int(s["index"]),
    }


def is_hdr(p: dict) -> bool:
    return (p.get("color_transfer") in HDR_TRANSFERS)


def is_10bit(p: dict) -> bool:
    return any(t in str(p.get("pix_fmt") or "") for t in ("10le", "10be", "12le", "12be", "p010", "p210"))


def frame_times(video, stream_index: int = 0) -> np.ndarray:
    """Presentation time of every decoded frame, in presentation order (never derived from the index)."""
    r = _run([FFPROBE, "-v", "error", "-select_streams", f"v:{0}", "-show_entries", "frame=best_effort_timestamp_time",
              "-of", "csv=p=0", str(video)])
    ts = []
    for line in r.stdout.decode().split():
        line = line.strip().strip(",")
        if line and line != "N/A":
            ts.append(float(line))
    return np.array(sorted(ts))


# ------------------------------------------------------------------------------------------------ geometry

def reduction_factor(width: int, height: int, long_side: int) -> int:
    """Smallest whole f >= 1 with max(w // f, h // f) <= long_side (remainder cropped first); same rule as normalise."""
    f = 1
    while max(width // f, height // f) > long_side:
        f += 1
    return f


def _sharp_size(w: int, h: int) -> tuple[int, int]:
    L = max(w, h)
    if L <= SHARP_LONG_SIDE:
        return w, h
    k = SHARP_LONG_SIDE / L
    return max(2, int(round(w * k))), max(2, int(round(h * k)))


def _hdr_chain(trc: str, rng: str = "tv") -> str:
    # tag the stream completely (phones sometimes leave the matrix or primaries blank), then linear light at a
    # 100 nit reference white -> bt709 primaries -> mobius tone map (hable measured 44 levels too dark on mid-grey, see docs) -> bt709 video range
    return (f"setparams=colorspace=bt2020nc:color_primaries=bt2020:color_trc={trc}:range={rng},"
            "zscale=t=linear:npl=100,format=gbrpf32le,"
            "zscale=p=bt709,tonemap=tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=limited,format=yuv420p")


def laplacian_variance(grey: np.ndarray) -> float:
    import cv2
    return float(cv2.Laplacian(grey, cv2.CV_64F).var())


# ------------------------------------------------------------------------------------------------ decoding

def _ffmpeg_frames(video, vf: str, w: int, h: int, channels: int, stream_index: int):
    """Yield decoded frames as uint8 arrays (h, w[, 3]); decode errors raise."""
    cmd = [FFMPEG, "-v", "error", "-nostdin", "-i", str(video), "-map", f"0:{stream_index}", "-an", "-sn",
           "-vf", vf, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray" if channels == 1 else "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    n = w * h * channels
    try:
        while True:
            buf = p.stdout.read(n)
            if len(buf) < n:
                break
            a = np.frombuffer(buf, np.uint8)
            yield a.reshape(h, w) if channels == 1 else a.reshape(h, w, 3)
    finally:
        p.stdout.close()
        err = p.stderr.read().decode(errors="replace")
        rc = p.wait()
    if rc != 0:
        raise VideoRefused(f"ffmpeg failed (exit {rc}): {err.strip()[:400]}")


def _gray_vf(p: dict, sw: int, sh: int) -> str:
    # luma only: for an HDR stream the luma of the coded signal is as good a sharpness probe as any
    return f"scale={sw}:{sh}:flags=area,format=gray"


def _balanced_or(terms: list[str]) -> str:
    """Sum of terms parenthesised as a balanced tree: ffmpeg's expression parser fails on a 150-deep left chain."""
    if len(terms) == 1:
        return terms[0]
    m = len(terms) // 2
    return f"({_balanced_or(terms[:m])}+{_balanced_or(terms[m:])})"


# ------------------------------------------------------------------------------------------------ Part A

def extract_frames(video, out_dir, *, max_frames: int = 200, long_side: int = 1600, _rule: str = "sharpest") -> dict:
    """Choose up to `max_frames` frames, one per equal TIME window, the sharpest of each, write them upright.

    `_rule="first"` (tests only) keeps the first frame of each window instead: the control arm of the blur test."""
    if _rule not in ("sharpest", "first"):
        raise ValueError(_rule)
    if not (1 <= int(max_frames) <= MAX_FRAMES_CAP):
        raise ValueError(f"max_frames must be 1..{MAX_FRAMES_CAP} (the camera-estimation step refuses more)")
    video = Path(video)
    out_dir = Path(out_dir)
    pr = probe(video)
    W, H = pr["width"], pr["height"]
    times = frame_times(video)
    if pr["duration_s"] is None and len(times) > 1:
        pr["duration_s"] = float(times[-1] - times[0])
    dur = pr["duration_s"] or 0.0
    if dur < MIN_SECONDS:
        raise VideoRefused(f"clip is {dur:.2f} s long; at least {MIN_SECONDS:g} s of walking is needed")
    if len(times) < MIN_FRAMES:
        raise VideoRefused(f"only {len(times)} decodable frames; at least {MIN_FRAMES} are needed")

    # --- pass 1: sharpness of every frame
    sw, sh = _sharp_size(W, H)
    sharp = []
    for g in _ffmpeg_frames(video, _gray_vf(pr, sw, sh), sw, sh, 1, pr["stream_index"]):
        sharp.append(laplacian_variance(g))
    sharp = np.array(sharp)
    if len(sharp) != len(times):
        raise VideoRefused(f"decoded {len(sharp)} frames but the container lists {len(times)} timestamps; refusing to guess")
    if len(sharp) < MIN_FRAMES:
        raise VideoRefused(f"only {len(sharp)} decodable frames; at least {MIN_FRAMES} are needed")
    order = np.argsort(times, kind="stable")
    if not np.array_equal(order, np.arange(len(times))):
        raise VideoRefused("frames are not in presentation order (B-frame reordering not undone); refusing")

    # --- windows in TIME
    nfr = len(times)
    n = min(int(max_frames), nfr)
    dts = np.diff(times)
    last_dur = float(np.median(dts)) if len(dts) else 0.0
    t0, span = float(times[0]), float(times[-1] - times[0] + last_dur)
    win = np.minimum(np.floor((times - t0) / span * n + 1e-6).astype(int), n - 1)
    kept, wmed = [], []
    for k in range(n):
        idx = np.where(win == k)[0]
        if len(idx) == 0:
            continue                        # a time window with no frame (a variable-rate gap) keeps nothing
        pick = int(idx[0]) if _rule == "first" else int(idx[np.argmax(sharp[idx])])
        kept.append(pick)
        wmed.append(float(np.median(sharp[idx])))
    kept = np.array(kept)

    # --- pass 2: write the kept frames
    f = reduction_factor(W, H, long_side)
    cw, ch = (W // f) * f, (H // f) * f
    ow, oh = cw // f, ch // f
    hdr = is_hdr(pr)
    ten = is_10bit(pr)
    sel = _balanced_or([f"eq(n,{int(i)})" for i in kept])
    chain = [f"select='{sel}'"]
    if hdr:
        chain.append(_hdr_chain(pr["color_transfer"], "pc" if pr.get("color_range") == "pc" else "tv"))
    chain += [f"crop={cw}:{ch}:0:0"] + ([f"scale={ow}:{oh}:flags=area"] if f > 1 else [])
    with tempfile.NamedTemporaryFile("w", suffix=".vf", delete=False) as tf:
        tf.write(",".join(chain))
        script = tf.name
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("frame_*.jpg"):
        old.unlink()
    import cv2
    cmd = [FFMPEG, "-v", "error", "-nostdin", "-i", str(video), "-map", f"0:{pr['stream_index']}", "-an", "-sn",
           "-filter_script:v", script, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    wrote = 0
    try:
        while wrote < len(kept):
            buf = p.stdout.read(ow * oh * 3)
            if len(buf) < ow * oh * 3:
                break
            rgb = np.frombuffer(buf, np.uint8).reshape(oh, ow, 3)
            cv2.imwrite(str(out_dir / f"frame_{wrote + 1:05d}.jpg"), np.ascontiguousarray(rgb[:, :, ::-1]),
                        [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
            wrote += 1
    finally:
        p.stdout.close()
        err = p.stderr.read().decode(errors="replace")
        rc = p.wait()
        os.unlink(script)
    if wrote != len(kept) or (rc != 0 and wrote == 0):
        for old in out_dir.glob("frame_*.jpg"):
            old.unlink()
        why = ("HDR conversion failed; frames from an unconverted HDR stream are never written. " if hdr else "")
        raise VideoRefused(f"{why}ffmpeg wrote {wrote} of {len(kept)} frames (exit {rc}): {err.strip()[:400]}")

    # --- warnings (never fatal)
    ks = sharp[kept]
    warns = []
    if len(kept) < WARN_FEW_FRAMES:
        warns.append(f"only {len(kept)} frames kept (fewer than {WARN_FEW_FRAMES}): the walk may be too short to reconstruct")
    top = np.sort(ks)[::-1][: max(1, int(math.ceil(len(ks) / 10)))]
    ratio = float(np.median(ks) / np.median(top)) if np.median(top) > 0 else 0.0
    if ratio < 0.5:
        warns.append(f"median sharpness of the kept frames is {ratio:.2f} of the sharpest tenth (under 0.5): the clip looks blurred")
    if H > W:
        warns.append("portrait orientation: CAPTURE.md asks for landscape")
    kt = times[kept]
    gaps = np.diff(kt)
    if len(gaps) and gaps.max() > 3 * np.median(gaps):
        warns.append(f"largest time gap between kept frames {gaps.max():.2f} s is over 3x the median gap {np.median(gaps):.2f} s")
    for w_ in warns:
        print("WARNING:", w_, file=sys.stderr)

    info = {
        "video": str(video), "probe": pr, "hdr_converted": bool(hdr), "ten_bit_source": bool(ten),
        "rotation_applied_cw_deg": pr["rotation_cw"], "frames_decoded": int(nfr), "windows": int(n),
        "windows_empty": int(n - len(kept)), "frames_kept": int(len(kept)), "rule": _rule,
        "sharpness_measure": f"variance of the Laplacian of the grey frame reduced to {SHARP_LONG_SIDE} px longer side",
        "written_size": [ow, oh], "reduction_factor": int(f), "crop_to_multiple_of_f": [cw, ch], "long_side": long_side,
        "jpeg_quality": JPEG_QUALITY, "resampling": "area" if f > 1 else "none",
        "median_over_sharpest_tenth": ratio, "warnings": warns,
        "frames": [{"file": f"frame_{i + 1:05d}.jpg", "source_index": int(k), "timestamp_s": float(times[k]),
                    "sharpness": float(sharp[k]), "window_median_sharpness": wm}
                   for i, (k, wm) in enumerate(zip(kept, wmed))],
    }
    (out_dir / "frames.json").write_text(json.dumps(info, indent=1))
    return info


# ------------------------------------------------------------------------------------------------ Part B

def prepare_frames(frames_dir, work_dir, *, seed: int = 0, num_threads: int = 8, camera_model: str = "RADIAL",
                   pairing: str = "exhaustive", mapper: str = "incremental", min_points_share: float = 0.0) -> dict:
    """Estimate ONE shared radially distorted camera on the chosen frames, undistort every registered frame with the
    estimated coefficients, write `work_dir/{images,sparse/0}` as a pinhole scene. Unregistered frames are listed.
    `min_points_share` (default 0 = off): a placed frame whose camera rests on fewer 3D points than this share of the median
    is left out as well (listed under "dropped_weak"); `make --fast` uses it, because the all-at-once solver places every
    frame, also the ones it can only place badly."""
    import cv2
    import pycolmap
    from afterframe.ingest.normalise import Rectifier, write_colmap_model
    from afterframe.poses.sfm import run_sfm

    frames_dir, work = Path(frames_dir), Path(work_dir)
    names = sorted(p.name for p in frames_dir.glob("frame_*.jpg"))
    if not names:
        raise VideoRefused(f"{frames_dir}: no frame_*.jpg files")
    if camera_model not in ("RADIAL", "SIMPLE_RADIAL", "OPENCV"):
        raise ValueError(camera_model)
    sfm = run_sfm(frames_dir, names, work / "sfm", camera_model=camera_model, num_threads=int(num_threads), seed=seed, pairing=pairing,
                  mapper=mapper)
    rec = pycolmap.Reconstruction(str(work / "sfm" / "sparse" / "0"))
    cam = next(iter(rec.cameras.values()))
    P = [float(x) for x in cam.params]
    mname = cam.model.name
    if mname == "SIMPLE_RADIAL":
        fx = fy = P[0]; cx, cy = P[1], P[2]; dist = [P[3], 0.0, 0.0, 0.0]
    elif mname == "RADIAL":
        fx = fy = P[0]; cx, cy = P[1], P[2]; dist = [P[3], P[4], 0.0, 0.0]
    elif mname == "OPENCV":
        fx, fy, cx, cy = P[:4]; dist = P[4:8]
    else:
        raise ValueError(f"unexpected estimated camera model {mname}")
    cdict = dict(width=int(cam.width), height=int(cam.height), fx=fx, fy=fy, cx=cx, cy=cy, model="OPENCV", dist=dist)
    rect = Rectifier(cdict, None, None)
    rect.set_target(rect.pre_wh, 1)       # frames are already reduced: no further reduction here
    by = {Path(im.name).name: im for im in rec.images.values()}
    weak = []
    if min_points_share > 0:
        from afterframe.ingest.sources import weak_frames
        weak = weak_frames({n: int(by[n].num_points3D) for n in names if n in by}, min_points_share)
    reg = [n for n in names if n in by and n not in set(weak)]
    lost = [n for n in names if n not in by]
    img_out = work / "images"
    if img_out.exists():
        shutil.rmtree(img_out)
    img_out.mkdir(parents=True)
    for n in reg:
        src = cv2.imread(str(frames_dir / n), cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if src is None or src.shape[1] != cdict["width"] or src.shape[0] != cdict["height"]:
            raise ValueError(f"{n}: size does not match the estimated camera")
        cv2.imwrite(str(img_out / n), rect.apply(src), [cv2.IMWRITE_JPEG_QUALITY, JPEG_QUALITY])
    w2c = np.stack([np.vstack([by[n].cam_from_world().matrix(), [0, 0, 0, 1]]) for n in reg])
    pts = list(rec.points3D.values())
    P3 = np.array([p.xyz for p in pts], float).reshape(-1, 3)
    rgb = np.array([p.color for p in pts], np.uint8).reshape(-1, 3)
    K = rect.K_out
    ow, oh = rect.out_wh
    write_colmap_model(work, {0: dict(width=ow, height=oh, fx=float(K[0, 0]), fy=float(K[1, 1]), cx=float(K[0, 2]),
                                      cy=float(K[1, 2]))}, reg, [0] * len(reg), w2c, P3, rgb)
    meta = {
        "frames_given": len(names), "registered": len(reg), "registered_fraction": len(reg) / len(names),
        "not_registered": lost, "estimated_camera_model": mname, "estimated_params_source": [float(x) for x in P],
        "focal_px": [fx, fy], "principal_point": [cx, cy], "distortion_k1_k2_p1_p2": dist,
        "source_size": [cdict["width"], cdict["height"]], "valid_rect_xywh": list(rect.roi), "output_size": [ow, oh],
        "K_out": K.tolist(), "mean_reprojection_error_px": sfm["mean_reprojection_error_px"],
        "num_points3D": sfm["num_points3D"], "seed": seed, "threads": int(num_threads), "sfm_seconds": sfm["seconds"],
        "undistorted_with": "estimated coefficients, normalise.Rectifier, alpha=0, valid rectangle",
    }
    if min_points_share > 0:
        meta |= {"dropped_weak": weak, "min_points_share": min_points_share}
    (work / "scene_meta.json").write_text(json.dumps(meta, indent=1))
    return meta


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-frames", type=int, default=200)
    ap.add_argument("--prepare", metavar="WORKDIR", help="then estimate cameras + undistort into WORKDIR")
    a = ap.parse_args(argv)
    try:
        info = extract_frames(a.video, a.out, max_frames=a.max_frames)
    except VideoRefused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    print(json.dumps({k: v for k, v in info.items() if k not in ("frames", "probe")}, indent=1))
    if a.prepare:
        print(json.dumps(prepare_frames(a.out, a.prepare), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
