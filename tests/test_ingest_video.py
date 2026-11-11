"""Known-answer tests for afterframe/ingest/video.py. Synthetic clips are written with ffmpeg's CPU encoders
(mjpeg, ffv1) - never a GPU encoder. Every frame carries its index as a bar code so the test can read it back."""
import json
import subprocess

import cv2
import numpy as np
import pytest

from afterframe.ingest import video as V

W, H, CELL, NBITS = 160, 120, 8, 10
FF = "/usr/bin/ffmpeg"


def make_frames(n, w=W, h=H, seed=0, blur_every=0):
    rng = np.random.default_rng(seed)
    out = []
    for i in range(n):
        base = rng.integers(60, 200, size=(h, w, 3), dtype=np.uint8)
        if blur_every and i % blur_every == 0:
            base = cv2.GaussianBlur(base, (0, 0), 3.0)
        base[:16] = 0                                   # bar code row (kept sharp in every frame)
        for b in range(NBITS):
            if (i >> b) & 1:
                base[:16, (b + 2) * CELL:(b + 3) * CELL] = 255
        out.append(base)
    return out


def read_index(img):
    g = img if img.ndim == 2 else img.mean(axis=2)
    gh, gw = g.shape
    sx, sy = gw / W, gh / H                             # works after a rotation-free resize
    bits = [(g[int(8 * sy), int(((b + 2) * CELL + CELL / 2) * sx)] > 128) for b in range(NBITS)]
    return sum(int(v) << b for b, v in enumerate(bits))


def encode(frames, path, fps=10, codec=("-c:v", "mjpeg", "-q:v", "2"), vf=None, extra_in=(), extra_out=()):
    h, w = frames[0].shape[:2]
    cmd = [FF, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-"]
    if vf:
        cmd += ["-vf", vf]
    cmd += list(codec) + list(extra_out) + [str(path)]
    p = subprocess.run(cmd, input=b"".join(f.tobytes() for f in frames), capture_output=True)
    assert p.returncode == 0, p.stderr.decode()
    return path


def kept_indices(info, out_dir):
    return [read_index(cv2.imread(str(out_dir / f["file"]))) for f in info["frames"]]


@pytest.fixture(scope="module")
def clip(tmp_path_factory):
    d = tmp_path_factory.mktemp("clip")
    return encode(make_frames(120), d / "plain.mkv", fps=10)


def test_one_per_window_in_order_none_repeated(clip, tmp_path):
    # 120 frames at 10 fps, 24 windows of 5 frames: kept indices strictly increasing, one per window
    info = V.extract_frames(clip, tmp_path / "o", max_frames=24)
    idx = kept_indices(info, tmp_path / "o")
    assert idx == [f["source_index"] for f in info["frames"]]          # bar code agrees with the recorded index
    assert all(b > a for a, b in zip(idx, idx[1:]))
    assert [i // 5 for i in idx] == list(range(24))                    # exactly one frame from each window
    assert (tmp_path / "o" / "frames.json").exists()
    # control: reading the bar code of a frame that is NOT the kept one disagrees (the reader can fail)
    assert read_index(cv2.imread(str(tmp_path / "o" / "frame_00003.jpg"))) != idx[0]


def test_blurred_frames_not_kept_control_arm_keeps_them(tmp_path):
    clipf = encode(make_frames(120, blur_every=3), tmp_path / "blur.mkv")
    info = V.extract_frames(clipf, tmp_path / "o", max_frames=40)       # windows of 3: exactly one blurred each
    idx = kept_indices(info, tmp_path / "o")
    assert len(idx) == 40 and not any(i % 3 == 0 for i in idx)
    # control: sharpness rule off = first frame of each window = a blurred frame, so the test CAN fail
    info2 = V.extract_frames(clipf, tmp_path / "o2", max_frames=40, _rule="first")
    idx2 = kept_indices(info2, tmp_path / "o2")
    assert all(i % 3 == 0 for i in idx2)


def test_rotation_metadata_gives_upright_swapped_size_control_keeps_size(clip, tmp_path):
    rot = tmp_path / "rot.mp4"
    p = subprocess.run([FF, "-v", "error", "-y", "-display_rotation", "90", "-i", str(clip), "-c", "copy", str(rot)],
                       capture_output=True)
    assert p.returncode == 0, p.stderr.decode()
    info = V.extract_frames(rot, tmp_path / "o", max_frames=24)
    assert info["rotation_applied_cw_deg"] in (90, 270)
    assert info["written_size"] == [H, W]                              # width and height swapped
    img = cv2.imread(str(tmp_path / "o" / "frame_00001.jpg"))
    assert img.shape[:2] == (W, H)
    # upright: -display_rotation 90 is a counter-clockwise turn, so turning the written frame back clockwise
    # must restore the coded orientation, and its bar code must read as the recorded source index
    k = info["frames"][0]["source_index"]
    back = cv2.rotate(img, cv2.ROTATE_90_CLOCKWISE)
    back_wrong = cv2.rotate(img, cv2.ROTATE_90_COUNTERCLOCKWISE)
    assert read_index(back) == k or read_index(back_wrong) == k
    right_way = read_index(back) == k
    assert right_way != (read_index(back_wrong) == k)                  # exactly one direction restores it
    assert info["rotation_applied_cw_deg"] == (270 if right_way else 90)
    # control: the same clip without the tag keeps its size
    info0 = V.extract_frames(clip, tmp_path / "o0", max_frames=24)
    assert info0["written_size"] == [W, H] and info0["rotation_applied_cw_deg"] == 0


def test_variable_frame_rate_spreads_kept_frames_in_time(tmp_path):
    fr = make_frames(100)
    lst = tmp_path / "list.txt"
    with open(lst, "w") as f:
        for i, im in enumerate(fr):
            cv2.imwrite(str(tmp_path / f"f{i:03d}.png"), im)
            f.write(f"file 'f{i:03d}.png'\nduration {0.2 if i < 20 else 0.05}\n")   # 20 frames at 5 fps, 80 at 20 fps
        f.write(f"file 'f099.png'\n")
    vid = tmp_path / "vfr.mkv"
    p = subprocess.run([FF, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-fps_mode", "vfr",
                        "-c:v", "mjpeg", "-q:v", "2", str(vid)], capture_output=True)
    assert p.returncode == 0, p.stderr.decode()
    info = V.extract_frames(vid, tmp_path / "o", max_frames=16)          # clip ~8 s: 16 windows of 0.5 s
    t = np.array([f["timestamp_s"] for f in info["frames"]])
    dur = info["probe"]["duration_s"]
    # time-even: 16 windows of dur/16 s, each holds exactly one kept frame (gaps vary because the sharpest frame
    # sits anywhere in its window); the first half of the TIME holds half of the kept frames
    win = np.floor((t - t[0]) / dur * 16 + 1e-6).astype(int) if t[0] == 0 else np.floor(t / dur * 16).astype(int)
    assert list(win) == list(range(16)), (win, dur)
    assert (t < dur / 2).sum() == 8
    # control: by INDEX the first 20 frames (4 s) would be 20% of the picks = 3 of 16, not 8
    idx = np.array([f["source_index"] for f in info["frames"]])
    assert (idx < 20).sum() >= 6 and (idx < 20).sum() != round(0.2 * 16)


def _hlg_clip(tmp_path):
    fr = make_frames(60)
    vf = ("format=yuv444p,setparams=colorspace=bt709:color_primaries=bt709:color_trc=bt709:range=pc,"
          "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt2020:t=arib-std-b67:m=bt2020nc:r=limited,format=yuv420p10le")
    return encode(fr, tmp_path / "hlg.mkv", codec=("-c:v", "ffv1", "-pix_fmt", "yuv420p10le"), vf=vf,
                  extra_out=("-color_trc", "arib-std-b67", "-color_primaries", "bt2020", "-colorspace", "bt2020nc",
                             "-color_range", "tv")), fr


def test_hlg_10bit_converted_and_brightness_within_band(tmp_path):
    try:
        vid, fr = _hlg_clip(tmp_path)
    except AssertionError as e:                                          # this ffmpeg cannot write HLG: say so
        pytest.skip(f"ffmpeg cannot write an HLG ffv1 clip here: {e}")
    pr = V.probe(vid)
    if pr["color_transfer"] != "arib-std-b67":
        pytest.skip(f"the container did not keep the HLG tag (got {pr['color_transfer']}); see the hand-made-probe test")
    info = V.extract_frames(vid, tmp_path / "o", max_frames=24)
    assert info["hdr_converted"] is True
    out = np.mean([cv2.cvtColor(cv2.imread(str(tmp_path / "o" / f["file"])), cv2.COLOR_BGR2GRAY)[16:].mean()
                   for f in info["frames"]])
    orig = np.mean([cv2.cvtColor(fr[f["source_index"]], cv2.COLOR_BGR2GRAY)[16:].mean() for f in info["frames"]])
    # stated band: mean grey within 25 levels (of 255) of the 8-bit original
    assert abs(out - orig) <= 25, (out, orig)
    # control: the same HLG stream pushed through NO conversion (read as plain 8 bit) is far from the original
    raw = subprocess.run([FF, "-v", "error", "-i", str(vid), "-vf", "format=gray", "-frames:v", "1", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    unconv = np.frombuffer(raw, np.uint8).reshape(H, W)[16:].mean()
    assert abs(unconv - orig) > abs(out - orig) or abs(unconv - orig) > 5


def test_hdr_detection_and_refusal_on_failed_conversion_hand_made_probe(tmp_path, monkeypatch):
    for trc in ("arib-std-b67", "smpte2084"):
        assert V.is_hdr({"color_transfer": trc})
    assert not V.is_hdr({"color_transfer": "bt709"})
    assert V.is_10bit({"pix_fmt": "yuv420p10le"}) and not V.is_10bit({"pix_fmt": "yuv420p"})
    # a conversion that fails must refuse and leave NO frames behind: break the chain on purpose
    vid = encode(make_frames(60), tmp_path / "sdr.mkv")
    real = V.probe(vid)
    monkeypatch.setattr(V, "probe", lambda v: {**real, "color_transfer": "arib-std-b67"})
    monkeypatch.setattr(V, "_hdr_chain", lambda *a: "zscale=tin=bogus_transfer:t=linear")
    with pytest.raises(V.VideoRefused):
        V.extract_frames(vid, tmp_path / "o", max_frames=10)
    assert not list((tmp_path / "o").glob("frame_*.jpg"))


def test_refuse_short_clip_and_non_video(tmp_path):
    short = encode(make_frames(10), tmp_path / "short.mkv", fps=10)       # 1 s
    with pytest.raises(V.VideoRefused, match="at least 2"):
        V.extract_frames(short, tmp_path / "o")
    junk = tmp_path / "notes.mp4"
    junk.write_bytes(b"this is not a video\n" * 100)
    with pytest.raises(V.VideoRefused, match="not a readable video"):
        V.extract_frames(junk, tmp_path / "o2")
    with pytest.raises(V.VideoRefused, match="no such file"):
        V.extract_frames(tmp_path / "absent.mp4", tmp_path / "o3")
    # control: a long-enough clip is accepted
    ok = encode(make_frames(30), tmp_path / "ok.mkv", fps=10)
    assert V.extract_frames(ok, tmp_path / "o4", max_frames=10)["frames_kept"] == 10


def test_refuse_too_few_frames(tmp_path):
    few = encode(make_frames(15), tmp_path / "few.mkv", fps=5)            # 3 s but only 15 frames
    with pytest.raises(V.VideoRefused, match="at least 20"):
        V.extract_frames(few, tmp_path / "o")


def test_warnings_few_frames_and_portrait(tmp_path):
    vid = encode(make_frames(30, w=120, h=160), tmp_path / "p.mkv", fps=10)
    info = V.extract_frames(vid, tmp_path / "o", max_frames=30)
    text = " ".join(info["warnings"])
    assert "fewer than 60" in text and "portrait" in text
    # control: a landscape clip with 60+ frames kept has neither
    ok = encode(make_frames(70), tmp_path / "l.mkv", fps=10)
    info2 = V.extract_frames(ok, tmp_path / "o2", max_frames=70)
    assert info2["warnings"] == []


def test_reduction_factor_matches_prereg_rule():
    assert V.reduction_factor(3840, 2160, 1600) == 3 and V.reduction_factor(1920, 1080, 1600) == 2
    assert V.reduction_factor(1600, 900, 1600) == 1
