"""Synthetic 360 clips with known answers, and the V crop.

Frame content (equirectangular, x grows to the RIGHT of forward; the middle column is yaw 0):
  grey ground, blue-grey sky; a big "F" on a dark plate at yaw 0 (tilted up 3 deg); red disc yaw +90 (RIGHT),
  blue disc yaw -90, green disc pitch +60, magenta disc yaw 180; thin yellow vertical lines at yaw +-34.5
  (the edges of a 69 degree field of view); a frame counter burned in as 10 squares (white = 1, MSB left) at
  pitch -16, yaw -11 .. +11.
`read_counter` decodes it from any picture in which the squares were projected with `project`.

CLI:  python -m afterframe.study.players.synth --out DIR [--preflight]
"""
from __future__ import annotations

import argparse
import math
import subprocess
from pathlib import Path

import numpy as np

W, H, FPS = 3840, 1920, 30
H_FOV_V = 69.0                      # the V arm: a 26 mm-equivalent phone lens
LINE_YAW = 34.5                     # = H_FOV_V / 2
PLATE_HALF = 0.24                   # tangent half-size of the F plate
PLATE_UP = 0.05                     # tangent offset of the plate centre (about 3 deg up)
BITS = 10
BIT_LAT = -16.0
BIT_LONS = [-11.0 + 2.4 * i for i in range(BITS)]
BIT_SIZE = 1.8


def f_mask(u, v):
    """Analytic, asymmetric "F" on the unit square (u right, v down): stem, long top bar, short middle bar."""
    stem = (u > .25) & (u < .42) & (v > .15) & (v < .85)
    top = (u > .25) & (u < .75) & (v > .15) & (v < .30)
    mid = (u > .25) & (u < .65) & (v > .45) & (v < .58)
    return stem | top | mid


def project(yaw_deg, pitch_deg, h_fov, width, height):
    """Screen pixel (x, y) of a direction in a rectilinear view looking at yaw 0 / pitch 0."""
    lam, phi = math.radians(yaw_deg), math.radians(pitch_deg)
    f = (width / 2) / math.tan(math.radians(h_fov) / 2)
    x = math.cos(phi) * math.sin(lam)
    y = math.sin(phi)
    z = math.cos(phi) * math.cos(lam)
    return width / 2 + f * x / z, height / 2 - f * y / z


def expected_f_view(h_fov, width, height):
    """What the F plate looks like in a rectilinear view at yaw 0 / pitch 0: float image 0..1 (1 = F stroke),
    NaN outside the plate. Built from the same analytic mask the clip uses."""
    f = (width / 2) / math.tan(math.radians(h_fov) / 2)
    xs = (np.arange(width) + 0.5 - width / 2) / f
    ys = -(np.arange(height) + 0.5 - height / 2) / f
    px, py = np.meshgrid(xs, ys)
    inside = (np.abs(px) < PLATE_HALF) & (np.abs(py - PLATE_UP) < PLATE_HALF)
    u = 0.5 + px / (2 * PLATE_HALF)
    v = 0.5 - (py - PLATE_UP) / (2 * PLATE_HALF)
    out = np.where(f_mask(u, v), 1.0, 0.0)
    out[~inside] = np.nan
    return out


def _grids():
    lon = (np.arange(W, dtype=np.float32) + 0.5) / W * 2 * np.pi - np.pi
    lat = np.pi / 2 - (np.arange(H, dtype=np.float32) + 0.5) / H * np.pi
    lon2, lat2 = np.meshgrid(lon, lat)
    d = np.stack([np.cos(lat2) * np.sin(lon2), np.sin(lat2), np.cos(lat2) * np.cos(lon2)], -1)
    return lon2, lat2, d


def base_frame(mirror=False) -> np.ndarray:
    lon, lat, d = _grids()
    img = np.empty((H, W, 3), np.uint8)
    img[:] = (120, 120, 120)
    img[lat > 0] = (70, 90, 130)

    def disc(yaw, pitch, color, rad=14.0):
        ly, lp = math.radians(yaw), math.radians(pitch)
        c = np.array([math.cos(lp) * math.sin(ly), math.sin(lp), math.cos(lp) * math.cos(ly)], np.float32)
        img[(d @ c) > math.cos(math.radians(rad))] = color

    disc(90, 0, (230, 30, 30))
    disc(-90, 0, (30, 60, 230))
    disc(0, 60, (30, 200, 60))
    disc(180, 0, (220, 40, 220))
    deg = np.degrees
    for s in (1, -1):
        img[(np.abs(deg(lon) - s * LINE_YAW) < 0.35) & (np.abs(deg(lat)) < 40)] = (255, 230, 0)
    z = d[..., 2]
    ok = z > 0.2
    zz = np.where(ok, z, 1.0)
    px, py = d[..., 0] / zz, d[..., 1] / zz - PLATE_UP
    plate = ok & (np.abs(px) < PLATE_HALF) & (np.abs(py) < PLATE_HALF)
    img[plate] = (30, 35, 50)
    img[plate & f_mask(0.5 + px / (2 * PLATE_HALF), 0.5 - py / (2 * PLATE_HALF))] = (255, 255, 255)
    return img


def _rc(lon_deg, lat_deg):
    return int((lon_deg + 180) / 360 * W), int((90 - lat_deg) / 180 * H)


def burn_counter(img: np.ndarray, n: int) -> None:
    x0, y0 = _rc(-14, -12.5)
    x1, y1 = _rc(14, -19.5)
    img[y0:y1, x0:x1] = 0
    for i, lon in enumerate(BIT_LONS):
        bit = (n >> (BITS - 1 - i)) & 1
        a, b = _rc(lon - BIT_SIZE / 2, BIT_LAT + BIT_SIZE / 2)
        c, e = _rc(lon + BIT_SIZE / 2, BIT_LAT - BIT_SIZE / 2)
        img[b:e, a:c] = 255 if bit else 40


def read_counter(rgb: np.ndarray, h_fov=H_FOV_V, view=None) -> int:
    """Decode the burned-in counter from a rectilinear picture at yaw 0 / pitch 0 (width, height from the array)."""
    h, w = rgb.shape[:2]
    v = 0
    for lon in BIT_LONS:
        x, y = project(lon, BIT_LAT, h_fov, w, h)
        r = max(2, int(0.35 * BIT_SIZE * (w / 2) / math.tan(math.radians(h_fov) / 2) * math.pi / 180))
        patch = rgb[int(y) - r:int(y) + r + 1, int(x) - r:int(x) + r + 1].astype(float).mean()
        v = (v << 1) | (1 if patch > 150 else 0)
    return v


def _encoder(out: Path, crf=24, kbps=None, width=W, height=H, speed=4):
    cmd = ["nice", "-n", "10", "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-", "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p",
           "-threads", "4", "-row-mt", "1", "-g", str(FPS), "-an"]
    if kbps:
        cmd += ["-b:v", f"{kbps}k", "-deadline", "realtime", "-cpu-used", "6"]
    else:
        cmd += ["-crf", str(crf), "-b:v", "0", "-cpu-used", str(speed)]
    return subprocess.Popen(cmd + [str(out)], stdin=subprocess.PIPE)


def make_clip(out, seconds=6, mirror=False, noise=False) -> Path:
    """The synthetic 360 clip, VP9 in WebM, W x H, 30 fps. noise=True adds a drifting noise layer (A6 clip)."""
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    base = base_frame()
    nz = None
    if noise:
        rng = np.random.default_rng(1)
        small = rng.integers(-28, 29, (H // 2, W // 2), dtype=np.int16)
        nz = np.repeat(np.repeat(small, 2, 0), 2, 1)
    proc = _encoder(out, kbps=9000 if noise else None)
    try:
        for k in range(int(seconds * FPS)):
            f = base.copy()
            burn_counter(f, k)
            if nz is not None:
                f = np.clip(f.astype(np.int16) + np.roll(nz, (2 * k, 3 * k), (0, 1))[..., None], 0, 255).astype(np.uint8)
            if mirror:
                f = f[:, ::-1]
            proc.stdin.write(np.ascontiguousarray(f).tobytes())
        proc.stdin.close()
        if proc.wait() != 0:
            raise RuntimeError("ffmpeg failed")
    finally:
        if proc.poll() is None:
            proc.kill()
    return out


def v360_filter(h_fov=H_FOV_V, width=1920, height=1080, yaw=0.0, pitch=0.0) -> str:
    v_fov = math.degrees(2 * math.atan(math.tan(math.radians(h_fov) / 2) * height / width))
    return (f"v360=input=equirect:output=flat:h_fov={h_fov}:v_fov={v_fov:.4f}:w={width}:h={height}"
            f":yaw={yaw}:pitch={pitch}:interp=cubic")


def make_v_clip(src, out, h_fov=H_FOV_V, width=1920, height=1080, yaw=0.0, pitch=0.0, t0=None, t1=None) -> Path:
    """V = the forward crop of the prepared 360 clip, as a normal lens would see it."""
    out = Path(out)
    cmd = ["nice", "-n", "10", "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-threads", "4"]
    if t0 is not None:
        cmd += ["-ss", str(t0)]
    if t1 is not None:
        cmd += ["-to", str(t1)]
    cmd += ["-i", str(src), "-vf", v360_filter(h_fov, width, height, yaw, pitch), "-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p",
            "-crf", "24", "-b:v", "0", "-cpu-used", "4", "-threads", "4", "-row-mt", "1", "-g", str(FPS), "-an", str(out)]
    subprocess.run(cmd, check=True)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--preflight", action="store_true", help="write the two clips the pre-flight page plays")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.preflight:
        make_clip(out / "preflight_f.webm", 6)
        make_clip(out / "preflight_noise.webm", 30, noise=True)
        print("wrote", out / "preflight_f.webm", out / "preflight_noise.webm")


if __name__ == "__main__":
    main()
