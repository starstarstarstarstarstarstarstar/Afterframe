"""Known answers for afterframe.study.places: synthetic equirectangular clips, a few seconds each, tiny."""
import json
import shutil
import subprocess

import cv2
import numpy as np
import pytest

from afterframe.study import places

HAVE = shutil.which("ffmpeg") and "v360" in subprocess.run(["ffmpeg", "-filters"], capture_output=True, text=True).stdout
pytestmark = pytest.mark.skipif(not HAVE, reason="ffmpeg with the v360 filter is required")

W, H = 960, 480


def _room_frame(cx, yaw, tabs, cz=0.0):
    """Equirectangular view from (cx,0,0) inside a textured box, camera yawed by `yaw` radians."""
    lon = (np.arange(W) + 0.5) / W * 2 * np.pi - np.pi + yaw
    lat = np.pi / 2 - (np.arange(H) + 0.5) / H * np.pi
    lo, la = np.meshgrid(lon, lat)
    d = np.stack([np.cos(la) * np.sin(lo), np.sin(la), np.cos(la) * np.cos(lo)], -1)
    half = np.array([6.0, 2.5, 8.0])
    c = np.array([cx, 0.0, cz])
    with np.errstate(divide="ignore", invalid="ignore"):
        t = np.where(d > 0, (half - c) / d, (-half - c) / d)
    ax = np.argmin(t, -1)
    tt = np.take_along_axis(t, ax[..., None], -1)[..., 0]
    p = c + d * tt[..., None]
    img = np.zeros((H, W), np.uint8)
    for k in range(3):
        o = [j for j in range(3) if j != k]
        m = ax == k
        a = (p[..., o[0]] * 6).astype(int) % 64
        b = (p[..., o[1]] * 6).astype(int) % 64
        img[m] = tabs[k][a[m], b[m]]
    return img


def _clip(tmp_path, name, fn, n=8, fps=2):
    rng = np.random.default_rng(1)
    tabs = [cv2.resize(rng.integers(30, 230, (16, 16), np.uint8), (64, 64), interpolation=cv2.INTER_CUBIC) for _ in range(3)]
    d = tmp_path / name
    d.mkdir()
    for i in range(n):
        cv2.imwrite(str(d / f"{i:03d}.png"), fn(i, tabs))
    out = tmp_path / f"{name}.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps), "-i", str(d / "%03d.png"),
                    "-pix_fmt", "yuv420p", "-c:v", "libx264", "-crf", "12", str(out)], check=True)
    return out


def _series(path, dur):
    return places.travel_series(path, dur)


def test_walk_is_travel_yaw_is_not_and_still_is_not(tmp_path):
    walk = _clip(tmp_path, "walk", lambda i, t: _room_frame(0.0, 0.0, t, cz=-4 + 0.4 * i), n=14, fps=1)
    yaw = _clip(tmp_path, "yaw", lambda i, t: _room_frame(0.0, 0.18 * i, t), n=14, fps=1)
    still = _clip(tmp_path, "still", lambda i, t: _room_frame(0.0, 0.0, t), n=14, fps=1)
    rw, ry, rs = _series(walk, 14), _series(yaw, 14), _series(still, 14)
    mw = [r for r in rw if r["ok"]]
    my = [r for r in ry if r["ok"]]
    assert mw and my
    pw, py = min(r["par"] for r in mw), max(r["par"] for r in my)
    assert pw > places.MIN_PAR_PX > py, (pw, py)  # every walking second above the line, every turning second below
    assert sum(r["moving"] for r in rw) >= len(rw) - 2
    assert sum(r["moving"] for r in ry) == 0
    assert sum(r["moving"] for r in rs) == 0


def test_flat_pan_by_scroll_is_turning(tmp_path):
    src = _room_frame(0.0, 0.0, [np.random.default_rng(1).integers(30, 230, (64, 64), np.uint8)] * 3)
    cv2.imwrite(str(tmp_path / "s.png"), src)
    out = tmp_path / "pan.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "10", "-t", "8", "-i",
                    str(tmp_path / "s.png"), "-vf", "scroll=horizontal=0.003", "-pix_fmt", "yuv420p", str(out)], check=True)
    rows = _series(out, 8)
    assert sum(r["moving"] for r in rows) == 0


def test_one_hard_cut_gives_two_segments(tmp_path):
    def fn(i, tabs):
        return _room_frame(0.0, 0.0, tabs, cz=-4 + 0.12 * i) if i < 6 else 255 - _room_frame(0.0, 2.0, tabs, cz=0.1 * (i - 6))
    c = _clip(tmp_path, "cut", fn, n=12, fps=2)  # frame 6 -> t = 3.0 s
    cuts = places.detect_cuts(c, 6)
    assert len(cuts) == 1 and abs(cuts[0] - 3.0) <= 0.2, cuts
    rows = [{"t": float(i), "moving": True} for i in range(6)]
    seg = places.longest_segment(rows, cuts, 6.0)
    assert seg["length_s"] <= 3.0


def test_resolution_and_stereo_lines(tmp_path):
    f = {"width": 1920, "height": 960, "tags": {}, "side_data": []}
    assert places.line1_sphere(f)[0] and not places.line2_resolution(f)[0]
    ok, why = places.line1_sphere({"width": 3840, "height": 960, "tags": {}, "side_data": []})
    assert not ok and "side-by-side" in why
    ok, why = places.line1_sphere({"width": 2880, "height": 2880, "tags": {}, "side_data": []})
    assert not ok and "top-bottom" in why
    ok, why = places.line1_sphere({"width": 7680, "height": 3840, "tags": {"stereo_mode": "left_right"}, "side_data": []})
    assert not ok and "tagged stereo" in why
    assert places.line2_resolution({"width": 3840, "height": 1920})[0]


def test_probe_end_to_end_small(tmp_path):
    walk = _clip(tmp_path, "w2", lambda i, t: _room_frame(0.0, 0.0, t, cz=-4 + 0.4 * i), n=10, fps=1)
    m = places.probe(walk, tmp_path / "out", {"licence": "x"}, 10)
    assert (tmp_path / "out" / "sheet.jpg").stat().st_size > 1000
    j = json.loads((tmp_path / "out" / "meta.json").read_text())
    assert j["lines"]["2"]["status"] == "fail" and j["verdict"] == "OUT"
    # the tiny clip is also shorter than 45 s, so it must NOT count as failing only on resolution
    assert j["lines"]["3"]["status"] == "fail" and not j["fails_only_on_resolution"]
    assert j["sha256"] and j["bytes"] > 0 and j["lines"]["4"]["status"] == "by eye"


def test_verdict_rules():
    L = lambda *s: {i + 1: {"status": x} for i, x in enumerate(s)}
    assert places.verdict_from(L("pass", "pass", "pass", "by eye", "by eye"))[0] == "UNSURE"
    assert places.verdict_from(L("pass", "pass", "pass", "pass", "pass"))[0] == "USABLE"
    assert places.verdict_from(L("pass", "fail", "fail", "by eye", "by eye")) == ("OUT", "line 2")


def test_only_on_resolution_needs_every_other_line_clear():
    ok = {"status": "pass"}
    eye = {"status": "by eye"}
    bad = {"status": "fail"}
    assert places._only_on_resolution({1: ok, 2: bad, 3: ok, 4: eye, 5: eye})
    assert not places._only_on_resolution({1: ok, 2: bad, 3: bad, 4: eye, 5: eye})
    assert not places._only_on_resolution({1: bad, 2: bad, 3: ok, 4: eye, 5: eye})
    assert not places._only_on_resolution({1: ok, 2: ok, 3: ok, 4: eye, 5: eye})


def test_window_starts_fixed_by_rule():
    w = places.window_starts(1000.0)
    assert [round(s / 1000 * 100) for s, _ in w] == [10, 45, 80] and all(abs(s - f * 1000) < 1 for (s, _), f in zip(w, (.1, .45, .8)))
    assert all(ln == 90.0 for _, ln in w)
    assert places.window_starts(120.0) == [(0.0, 120.0)]  # shorter than 5 min: one window, the whole file
    assert places.window_starts(299.0) == [(0.0, 299.0)]
    assert places.window_starts(900.0)[2] == (720.0, 90.0)


def test_still_first_third_is_out_on_window_one_and_passes_a_later_window(tmp_path, monkeypatch):
    monkeypatch.setattr(places, "MIN_W", 800)
    monkeypatch.setattr(places, "MIN_H", 400)
    # 30 s clip: still for 10 s, then travelling; windows of 8 s at 10 / 45 / 80 % (3.0 s, 13.5 s, 24.0 s)
    fn = lambda i, t: _room_frame(0.0, 0.0, t, cz=-4 + 0.2 * max(0, i - 20))
    rng = np.random.default_rng(1)
    tabs = [cv2.resize(rng.integers(30, 230, (16, 16), np.uint8), (64, 64), interpolation=cv2.INTER_CUBIC) for _ in range(3)]
    d = tmp_path / "frames"
    d.mkdir()
    for i in range(60):
        cv2.imwrite(str(d / f"{i:03d}.png"), fn(i, tabs))
    clip = tmp_path / "late.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", "2", "-i", str(d / "%03d.png"), "-pix_fmt",
                    "yuv420p", "-c:v", "libx264", "-g", "1", "-crf", "12", str(clip)], check=True)
    ws = places.window_starts(30.0, win_s=8.0, short_s=10.0)
    assert [round(s, 1) for s, _ in ws] == [3.0, 13.5, 24.0] and abs(ws[1][0] - 0.45 * 30) < 1
    m = places.probe_windows(clip, tmp_path / "o", {}, win_s=8.0, short_s=10.0, min_take_s=5.0)
    w = m["windows"]
    assert w[0]["passes_line3"] is False and w[0]["segment"]["length_s"] < 5.0  # the still part: first window fails
    assert w[1]["passes_line3"] is True and len(w) == 2                         # a later window passes; the search stops
    assert m["lines"]["3"]["status"] == "pass" and m["verdict"] == "UNSURE"      # lines 4 and 5 still by eye
    assert (tmp_path / "o" / "sheet.jpg").stat().st_size > 1000
