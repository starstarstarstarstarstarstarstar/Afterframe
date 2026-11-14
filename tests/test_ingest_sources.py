"""Several sources for one scene (2026-11-12): clips and / or photo folders, a camera per source, one common picture size.
CPU only, synthetic pictures, no network. The camera search itself is replaced by a hand-written two-camera model."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from afterframe import cli
from afterframe.ingest import sources as S
from afterframe.poses import sfm

FFMPEG = shutil.which("ffmpeg")
needs_ffmpeg = pytest.mark.skipif(FFMPEG is None, reason="ffmpeg needed")


def _clip(path: Path, seconds=4, fps=10, size="320x240"):
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s={size}:r={fps}:d={seconds}", "-pix_fmt", "yuv420p",
                    str(path)], check=True)
    return path


def _photo(path: Path, w=800, h=600, seed=0, exif_orientation=None):
    from PIL import Image
    rng = np.random.default_rng(seed)
    a = rng.integers(0, 255, (h // 8, w // 8, 3), dtype=np.uint8).repeat(8, 0).repeat(8, 1)
    im = Image.fromarray(a)
    kw = {}
    if exif_orientation:
        ex = Image.Exif()
        ex[0x0112] = exif_orientation
        kw["exif"] = ex.tobytes()
    im.save(path, quality=95, **kw)
    return a


# ---------------------------------------------------------------- the pair net
def test_source_pairs_known_answers():
    pairs, net = sfm.source_pairs([(40, True), (40, True)])
    s = set(pairs)
    assert all(i < j for i, j in pairs) and len(s) == len(pairs)
    assert (0, 20) in s and (0, 21) not in s and (40, 60) in s            # inside a clip: each frame with its next 20
    assert (39, 40) not in s                                               # the last frame of clip 1 is not a neighbour of clip 2
    assert (0, 40) in s and (8, 72) in s and (0, 32) in s                  # key frames (every 8th) tie the clips, and a clip to itself
    assert (1, 41) not in s
    assert net == {"key_every": 8, "photo_key_every": 1, "keys": 10}
    # one clip alone: exactly the video net
    assert sfm.source_pairs([(400, True)])[0] == sfm.video_pairs(400)
    # a photo folder: every pair inside it, and every photo is a key towards the clip's key frames
    pairs, net = sfm.source_pairs([(16, True), (5, False)])
    s = set(pairs)
    assert all((16 + i, 16 + j) in s for i in range(5) for j in range(i + 1, 5))
    assert (0, 18) in s and (8, 20) in s and (1, 18) not in s


def test_source_pairs_thins_the_keys_when_there_are_too_many():
    full, net0 = sfm.source_pairs([(400, True), (400, True), (400, True)])
    assert net0["key_every"] == 8 and len(full) < sfm.MAX_PAIRS
    thin, net = sfm.source_pairs([(400, True), (400, True), (400, True)], max_pairs=26000)
    assert net["key_every"] > 8 and len(thin) <= 26000
    assert {(i, i + 1) for i in range(399)} <= set(thin)                   # the neighbour pairs are never dropped
    with pytest.raises(ValueError, match="too many pictures"):
        sfm.source_pairs([(400, False)], max_pairs=1000)                   # 79,800 pairs inside one folder cannot be thinned


def test_run_sfm_limits(tmp_path):
    with pytest.raises(ValueError, match="needs pairs"):
        sfm.run_sfm(tmp_path, ["a.jpg", "b.jpg"], tmp_path / "w", pairing="list")
    names = [f"{i}.jpg" for i in range(sfm.MAX_LISTED + 1)]
    with pytest.raises(ValueError, match="over the limit"):
        sfm.run_sfm(tmp_path, names, tmp_path / "w", pairing="list", pairs=[(0, 1)])
    with pytest.raises(ValueError, match="exhaustive matching refused"):   # the default is as strict as before
        sfm.run_sfm(tmp_path, names[:401], tmp_path / "w")


# ---------------------------------------------------------------- photos
def test_list_photos_natural_order_and_ignored(tmp_path):
    for n in ("IMG_10.jpg", "IMG_2.JPG", "IMG_1.png", ".hidden.jpg", "notes.txt", "IMG_3.MOV"):
        (tmp_path / n).write_bytes(b"x")
    photos, ignored = S.list_photos(tmp_path)
    assert [p.name for p in photos] == ["IMG_1.png", "IMG_2.JPG", "IMG_10.jpg"] and ignored == ["IMG_3.MOV", "notes.txt"]
    assert S.kind_of(tmp_path) == "photos" and S.kind_of(tmp_path / "notes.txt") == "video"
    with pytest.raises(S.SourceRefused, match="no such file"):
        S.kind_of(tmp_path / "nope")


def test_read_photo_turns_it_upright_once(tmp_path):
    from PIL import Image
    a = np.zeros((600, 800, 3), np.uint8)
    a[:100, :100] = (255, 0, 0)                       # red block in the stored picture's top-left corner
    ex = Image.Exif()
    ex[0x0112] = 6                                    # "turn 90 degrees clockwise to view"
    Image.fromarray(a).save(tmp_path / "p.jpg", quality=95, exif=ex.tobytes())
    rgb, meta = S.read_photo(tmp_path / "p.jpg")
    assert rgb.shape == (800, 600, 3) and meta["orientation"] == 6
    assert rgb[50, 550, 0] > 200 and rgb[50, 50, 0] < 50          # the red block is now top-RIGHT
    plain, meta = S.read_photo(_photo_path(tmp_path))
    assert plain.shape == (600, 800, 3) and meta["orientation"] == 1


def _photo_path(tmp_path):
    _photo(tmp_path / "plain.jpg")
    return tmp_path / "plain.jpg"


def test_extract_photos_and_refusals(tmp_path, monkeypatch):
    d = tmp_path / "ph"
    d.mkdir()
    for i in range(4):
        _photo(d / f"IMG_{i + 9}.jpg", 2000, 1504, seed=i)
    info = S.extract_photos(d, tmp_path / "o", long_side=1600)
    assert info["frames_kept"] == 4 and [r["source_file"] for r in info["frames"]] == ["IMG_9.jpg", "IMG_10.jpg", "IMG_11.jpg", "IMG_12.jpg"]
    assert info["frames"][0]["written_size"] == [1000, 752] and info["frames"][0]["reduction_factor"] == 2
    import cv2
    assert cv2.imread(str(tmp_path / "o" / "frame_00004.jpg")).shape == (752, 1000, 3)
    # refusals are one sentence each
    e = tmp_path / "empty"
    e.mkdir()
    with pytest.raises(S.SourceRefused, match="no photos"):
        S.extract_photos(e, tmp_path / "o2")
    (e / "small.jpg").write_bytes((d / "IMG_9.jpg").read_bytes())
    from PIL import Image
    Image.new("RGB", (200, 100)).save(e / "small.jpg")
    with pytest.raises(S.SourceRefused, match="too small"):
        S.extract_photos(e, tmp_path / "o3")
    (e / "small.jpg").unlink()
    (e / "IMG_1.HEIC").write_bytes(b"not really a heic")
    with pytest.raises(S.SourceRefused, match="not a HEIC photo the helper can read" if S.HEIF_PYTHON.exists() else "Most Compatible"):
        S.extract_photos(e, tmp_path / "o4")
    monkeypatch.setattr(S, "HEIF_PYTHON", tmp_path / "no_such_helper")
    with pytest.raises(S.SourceRefused, match="Most Compatible"):             # no helper installed: say what to do on the phone
        S.extract_photos(e, tmp_path / "o4")
    monkeypatch.undo()
    (e / "IMG_1.HEIC").unlink()
    (e / "broken.jpg").write_bytes(b"hello")
    with pytest.raises(S.SourceRefused, match="not a picture file"):
        S.extract_photos(e, tmp_path / "o5")


@pytest.mark.skipif(not S.HEIF_PYTHON.exists(), reason="the HEIC helper environment (docs/PINS_HEIF.md) is not installed")
def test_heic_photo_comes_out_upright_exactly_once(tmp_path):
    """A HEIC stored turned (as a phone stores an upright shot) and one stored plain, both written by the helper's own encoder."""
    code = ("import sys, pillow_heif; from PIL import Image; pillow_heif.register_heif_opener(); "
            "im = Image.new('RGB', (800, 640), (40, 90, 40)); im.paste((255, 0, 0), (0, 0, 100, 100)); ex = Image.Exif(); ex[0x0112] = 6; "
            "im.save(sys.argv[1] + '/turned.heic', quality=90, exif=ex.tobytes()); im.save(sys.argv[1] + '/plain.heic', quality=90)")
    subprocess.run([str(S.HEIF_PYTHON), "-I", "-c", code, str(tmp_path)], check=True)
    rgb, meta = S.read_photo(tmp_path / "turned.heic")
    assert rgb.shape == (800, 640, 3) and rgb[50, -50, 0] > 200 and rgb[50, 50, 0] < 100      # upright: the red block is top-right
    rgb, meta = S.read_photo(tmp_path / "plain.heic")
    assert rgb.shape == (640, 800, 3) and rgb[50, 50, 0] > 200 and set(meta) == {"orientation", "focal35", "make", "model"}
    d = tmp_path / "ph"
    d.mkdir()
    (tmp_path / "turned.heic").rename(d / "IMG_1.HEIC")
    info = S.extract_photos(d, tmp_path / "o")
    assert info["frames"][0]["written_size"] == [640, 800]


def test_fingerprint_changes_with_content_and_name(tmp_path):
    d = tmp_path / "ph"
    d.mkdir()
    _photo(d / "a.jpg", seed=1)
    f1 = S.fingerprint(d)
    assert S.fingerprint(d) == f1
    (d / "a.jpg").rename(d / "b.jpg")
    f2 = S.fingerprint(d)
    _photo(d / "b.jpg", seed=2)
    assert len({f1, f2, S.fingerprint(d)}) == 3


# ---------------------------------------------------------------- the common picture
def _blob(w, h, x, y):
    import cv2
    a = np.zeros((h, w, 3), np.uint8)
    cv2.circle(a, (int(round(x * 16)), int(round(y * 16))), 6 * 16, (255, 255, 255), -1, cv2.LINE_AA, 4)
    return a


def _centroid(img):
    g = img[:, :, 0].astype(float)
    ys, xs = np.mgrid[0:g.shape[0], 0:g.shape[1]]
    return float((g * xs).sum() / g.sum()), float((g * ys).sum() / g.sum())


@pytest.mark.parametrize("dist", [[0.0, 0.0, 0.0, 0.0], [-0.12, 0.03, 0.0, 0.0]])
@pytest.mark.parametrize("canvas", [None, (320, 180), (900, 600)])
def test_canvas_map_puts_a_point_where_its_camera_says(dist, canvas):
    """A point in space seen through the (distorted) source lens must land, in the written picture, where the written picture's
    pinhole camera `.K` projects it. Covers same size, shrinking with a crop (800 x 600 -> 16 : 9) and enlarging."""
    import cv2
    cam = dict(width=800, height=600, fx=700.0, fy=700.0, cx=404.0, cy=296.0, model="OPENCV", dist=dist)
    m = S.CanvasMap(cam, canvas)
    W, H = m.size
    Kc = np.array([[700.0, 0, 404.0 - 0.5], [0, 700.0, 296.0 - 0.5], [0, 0, 1.0]])
    for X in ([0.05, -0.03, 1.0], [-0.2, 0.1, 1.0], [0.25, 0.12, 1.0]):
        uv, _ = cv2.projectPoints(np.array([X]), np.zeros(3), np.zeros(3), Kc, np.array(dist + [0.0]))
        sx, sy = uv[0, 0]                                              # where the lens puts it in the source picture (pixel index)
        out = m.apply(_blob(800, 600, sx, sy))
        assert out.shape == (H, W, 3)
        px = m.K[0, 0] * X[0] + m.K[0, 2] - 0.5                        # COLMAP convention -> pixel index
        py = m.K[1, 1] * X[1] + m.K[1, 2] - 0.5
        assert 12 < px < W - 12 and 12 < py < H - 12                   # the test points stay inside every canvas
        cx, cy = _centroid(out)
        assert abs(cx - px) < 0.35 and abs(cy - py) < 0.35, (canvas, dist, X, (cx, cy), (px, py))
    if canvas == (320, 180):
        assert m.over == 2 or m.scale > 0.75                           # shrinking by a lot is oversampled then area-averaged
        assert m.kept_share < 0.8                                      # 4 : 3 into 16 : 9 loses the top and bottom
    if canvas is None and not any(dist):
        assert m.size == (800, 600) and abs(m.scale - 1) < 1e-12 and abs(m.kept_share - 1) < 1e-12
        assert np.allclose(m.K, [[700, 0, 404], [0, 700, 296], [0, 0, 1]])


def test_weak_frames():
    seen = {f"f{i}": 1000 for i in range(20)} | {"a": 5, "b": 44, "c": 60}
    assert S.weak_frames(seen, 0.05) == ["a", "b"]                     # under 5 % of the median (50 points)
    assert S.weak_frames(seen, 0.0) == [] and S.weak_frames({}, 0.05) == []


# ---------------------------------------------------------------- extract + prepare on synthetic sources
@needs_ffmpeg
def test_extract_sources_numbers_the_pictures_across_sources(tmp_path):
    c1, c2 = _clip(tmp_path / "a.mp4"), _clip(tmp_path / "b.mp4", size="480x270")
    ph = tmp_path / "ph"
    ph.mkdir()
    for i in range(3):
        _photo(ph / f"IMG_{i}.jpg", 800, 600, seed=i)
    _photo(ph / "IMG_tall.jpg", 600, 800, seed=9)                      # an upright shot: its own camera group
    rec = S.extract_sources([c1, ph, c2], tmp_path / "frames", max_frames=12, long_side=1600)
    files = sorted(p.name for p in (tmp_path / "frames").glob("frame_*.jpg"))
    assert files == [f"frame_{i + 1:05d}.jpg" for i in range(12 + 4 + 12)] and rec["frames_kept"] == 28
    assert not list((tmp_path / "frames").glob("_s*"))
    assert [s["kind"] for s in rec["sources"]] == ["video", "photos", "video"]
    assert [s["first_frame"] for s in rec["sources"]] == ["frame_00001.jpg", "frame_00013.jpg", "frame_00017.jpg"]
    assert [(g["source"], g["images"], g["size"]) for g in rec["groups"]] == [(0, 12, [320, 240]), (1, 3, [800, 600]),
                                                                              (1, 1, [600, 800]), (2, 12, [480, 270])]
    assert [f["group"] for f in rec["frames"]] == [0] * 12 + [1, 1, 1, 2] + [3] * 12
    assert rec["frames"][12]["source_file"] == "IMG_0.jpg" and "timestamp_s" in rec["frames"][0]
    assert any("too few to know that lens" in w for w in rec["warnings"])
    assert json.loads((tmp_path / "frames" / "frames.json").read_text())["frames_kept"] == 28


def _fake_model(sparse: Path, rows, cams):
    """rows = [(name with folder, camera id, x position)], cams = {id: "RADIAL w h f cx cy k1 k2"}; written as a binary model."""
    import pycolmap
    txt = sparse.parent / "txt"
    txt.mkdir(parents=True, exist_ok=True)
    (txt / "cameras.txt").write_text("".join(f"{cid} {c}\n" for cid, c in cams.items()))
    (txt / "images.txt").write_text("".join(f"{i + 1} 1 0 0 0 {-x} 0 0 {cid} {n}\n\n" for i, (n, cid, x) in enumerate(rows)))
    (txt / "points3D.txt").write_text("")
    sparse.mkdir(parents=True, exist_ok=True)
    pycolmap.Reconstruction(str(txt)).write_binary(str(sparse))


@needs_ffmpeg
def test_prepare_sources_writes_one_size_and_a_camera_per_group(tmp_path, monkeypatch):
    from afterframe.ingest.colmap_scene import load_colmap_scene
    c1 = _clip(tmp_path / "a.mp4", size="640x360")
    ph = tmp_path / "ph"
    ph.mkdir()
    for i in range(4):
        _photo(ph / f"IMG_{i}.jpg", 800, 600, seed=i)
    S.extract_sources([c1, ph], tmp_path / "frames", max_frames=6)
    seen = {}

    def fake_sfm(image_dir, names, work, **kw):
        seen.update(kw, names=list(names))
        rows = [(f"c{g:02d}/{n}", g + 1, 0.1 * i) for i, (n, g) in enumerate(zip(names, kw["groups"])) if n != "frame_00003.jpg"]
        _fake_model(Path(work) / "sparse" / "0", rows, {1: "RADIAL 640 360 500 320 180 -0.05 0.01", 2: "RADIAL 800 600 650 400 300 0.02 0"})
        return {"mean_reprojection_error_px": 0.5, "num_points3D": 0, "seconds": {"map": 1.0}, "other_model_sizes": {}}
    monkeypatch.setattr(sfm, "run_sfm", fake_sfm)
    meta = S.prepare_sources(tmp_path / "frames", tmp_path / "prep", seed=3)
    assert seen["groups"] == [0] * 6 + [1] * 4 and seen["camera_model"] == "RADIAL" and seen["seed"] == 3
    assert "pairing" not in seen and meta["pairing"] == "every pair" and meta["pairs_matched"] == 45     # 10 pictures: every pair
    assert meta["frames_given"] == 10 and meta["registered"] == 9 and meta["not_registered"] == ["frame_00003.jpg"]
    assert [(s["given"], s["placed"]) for s in meta["sources"]] == [(6, 5), (4, 4)]
    W, H = meta["output_size"]
    assert W <= 640 and H <= 360 and W / H > 1.7                                  # the first source's (undistorted) size
    scene = load_colmap_scene(tmp_path / "prep", "images")
    assert len(scene) == 9 and (scene.width, scene.height) == (W, H) and "frame_00003.jpg" not in scene.names
    import cv2
    assert all(cv2.imread(str(tmp_path / "prep" / "images" / n)).shape == (H, W, 3) for n in scene.names)
    f_clip, f_photo = scene.K[scene.index("frame_00001.jpg")][0, 0], scene.K[scene.index("frame_00008.jpg")][0, 0]
    assert abs(f_clip - meta["cameras"][0]["focal_px"][0]) < 1e-6 and abs(f_photo - meta["cameras"][1]["focal_px"][0]) < 1e-6
    c = meta["cameras"][1]                                                        # the photos: 4 : 3 fitted into 16 : 9
    assert abs(f_photo / (650 * c["scale_to_common_size"]) - 1) < 0.03          # the lens focal x the fit (undistorting zooms a little)
    assert 0.6 < c["share_of_source_picture_kept"] < 0.8 and c["images_placed"] == 4
    assert abs(scene.w2c[scene.index("frame_00002.jpg")][0, 3] + 0.1) < 1e-9      # each picture kept its own pose
    # over 400 pictures, or pairing="net": the pair net is used
    monkeypatch.setattr(S, "weak_frames", lambda seen_, share: ["frame_00010.jpg"] if share else [])
    meta = S.prepare_sources(tmp_path / "frames", tmp_path / "prep2", pairing="net", mapper="global", min_points_share=0.05)
    # 15 pairs inside the 6-frame clip + 6 inside the 4 photos + 4 from the clip's one key frame to each photo
    assert seen["pairing"] == "list" and seen["mapper"] == "global" and len(seen["pairs"]) == meta["pairs_matched"] == 25
    assert meta["dropped_weak"] == ["frame_00010.jpg"] and meta["registered"] == 8


# ---------------------------------------------------------------- the make command
def _args(srcs, out, **kw):
    argv = ["make"] + [str(s) for s in srcs] + ["--out", str(out)]
    for k, v in kw.items():
        argv += [f"--{k.replace('_', '-')}"] if v is True else [f"--{k.replace('_', '-')}", str(v)]
    return cli.build_parser().parse_args(argv)


def _fake_stages(calls):
    def frames(a, out, rec, keys):
        calls.append(("frames", cli._multi(a), [p.name for p in a.sources]))
        (out / "frames").mkdir(exist_ok=True)
        return {"frames_kept": 40}

    def cameras(a, out, rec, keys):
        calls.append(("cameras", cli._multi(a)))
        (out / "prepared").mkdir(exist_ok=True)
        return {"frames_placed": 40}
    return {"frames": frames, "cameras": cameras}


@needs_ffmpeg
def test_make_takes_several_sources(tmp_path, capsys):
    c1, c2 = _clip(tmp_path / "a.mp4"), _clip(tmp_path / "b.mp4", seconds=3)
    ph = tmp_path / "ph"
    ph.mkdir()
    _photo(ph / "IMG_1.jpg")
    out, calls = tmp_path / "d", []
    assert cli.make(_args([c1, ph, c2], out, stage="cameras"), _fake_stages(calls)) == 0
    assert calls == [("frames", True, ["a.mp4", "ph", "b.mp4"]), ("cameras", True)]
    rec = json.loads((out / "make.json").read_text())
    assert [s["kind"] for s in rec["options"]["sources"]] == ["video", "photos", "video"] and abs(rec["clip_duration_s"] - 7.0) < 0.2
    # the same sources again: skipped; another photo in the folder: frames redone
    calls.clear()
    assert cli.make(_args([c1, ph, c2], out, stage="cameras"), _fake_stages(calls)) == 0 and calls == []
    _photo(ph / "IMG_2.jpg", seed=5)
    assert cli.make(_args([c1, ph, c2], out, stage="frames"), _fake_stages(calls)) == 0 and calls == [("frames", True, ["a.mp4", "ph", "b.mp4"])]
    # one video alone is still the old path, with the old keys
    calls.clear()
    out1 = tmp_path / "d1"
    assert cli.make(_args([c1], out1, stage="frames"), _fake_stages(calls)) == 0 and calls == [("frames", False, ["a.mp4"])]
    rec1 = json.loads((out1 / "make.json").read_text())
    assert "sources" not in rec1["options"] and rec1["clip"] == str(c1)
    assert rec1["stages"]["frames"]["key"] == cli.stage_keys(rec1["options"])["frames"]
    # a photo folder alone is a source too
    calls.clear()
    assert cli.make(_args([ph], tmp_path / "d2", stage="frames"), _fake_stages(calls)) == 0 and calls == [("frames", True, ["ph"])]
    capsys.readouterr()
    # one sentence when something is wrong
    assert cli.make(_args([c1, c1], tmp_path / "d3"), _fake_stages([])) == 2
    assert "given twice" in capsys.readouterr().err
    e = tmp_path / "empty"
    e.mkdir()
    assert cli.make(_args([c1, e], tmp_path / "d4"), _fake_stages([])) == 2
    assert "no photos" in capsys.readouterr().err
    assert cli.make(_args([c1, tmp_path / "nope.mov"], tmp_path / "d5"), _fake_stages([])) == 2
    assert "no such file" in capsys.readouterr().err


def test_several_sources_train_on_the_one_camera_result(tmp_path, monkeypatch):
    class A:
        seed = 0
        fast = False
        multi = True
    assert cli._one_search(A) and "--fast" in cli.model_cmd(tmp_path, 100, 0, cli._one_search(A))
    (tmp_path / "prepared" / "images").mkdir(parents=True)
    (tmp_path / "prepared" / "images" / "frame_00001.jpg").write_bytes(b"")
    info = cli.stage_model_cameras(A, tmp_path, None, {})
    assert "several sources" in info["a1_cameras"] and not (tmp_path / "model").exists()
    seen = []

    def fake(frames, work, **kw):
        seen.append(kw)
        raise RuntimeError("stop here")
    monkeypatch.setattr(S, "prepare_sources", fake)
    (tmp_path / "frames").mkdir()
    for fast in (False, True):
        A.fast = fast
        with pytest.raises(cli.MakeError):
            cli.stage_cameras(A, tmp_path, None, {})
    assert "pairing" not in seen[0] and "mapper" not in seen[0]                 # default: the function's own rule (every pair up to 400)
    assert seen[1]["pairing"] == "net" and seen[1]["mapper"] == "global" and seen[1]["min_points_share"] == cli.FAST_MIN_POINTS_SHARE


def test_one_search_keys_and_default_keys():
    base = {"clip_sha256": "x", "max_frames": 400, "seed": 0, "steps": 30000, "priority": "normal"}
    k0, k1 = cli.stage_keys(base), cli.stage_keys(base | {"one_search": True})
    assert k0["frames"] == k1["frames"] and k0["cameras"] == k1["cameras"]      # the cameras stage of a default run is reused
    assert all(k0[s] != k1[s] for s in ("sfm", "model", "bundle"))
    k2 = cli.stage_keys(base | {"sources": [{"kind": "video", "sha256": "x"}]})
    assert all(k0[s] != k2[s] for s in k0)
    # --exposure / --thin change the model only, and reach the training job
    k3 = cli.stage_keys(base | {"one_search": True, "thin": 1.0})
    assert k3["sfm"] == k1["sfm"] and k3["model"] != k1["model"] and cli.stage_keys(base | {"thin": 0.0}) == k0
    cmd = cli.model_cmd(Path("d"), 100, 0, True, True, 1.0)
    assert cmd[-4:] == ["--fast", "--exposure", "--thin", "1"] and cli.model_cmd(Path("d"), 100, 0, True)[-1] == "--fast"
    a = cli.build_parser().parse_args(["make", "c.mov", "--out", "d", "--thin", "1.0"])
    assert cli._one_search(a) and not cli._one_search(cli.build_parser().parse_args(["make", "c.mov", "--out", "d"]))
