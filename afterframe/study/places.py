"""Vet a 360 video as a candidate "place" for the user test (docs/STUDY_PLACES.md). CPU only.

    python -m afterframe.study.places probe FILE --out DIR [--meta k=v ...]
    python -m afterframe.study.places eye DIR --line4 ok|fail --line5 ok|fail [--note TEXT]

The five lines (fixed before any clip was opened):
 1 full sphere, one eye, equirectangular 2:1   2 at least 3840 x 1920
 3 one take of >= 45 s that TRAVELS            4 a place, not a crowd/stage (BY EYE)
 5 no burned-in overlay beyond a corner (BY EYE)
Lines 1-3 are measured; 4 and 5 stay "by eye" until `eye` records a human reading of the contact sheet.

Travel measure. One frame per second is cut as four 90 degree crops (v360, 320 px, yaw 0/90/180/-90; the walking
direction relative to the file's yaw 0 is arbitrary). ORB features are matched between consecutive samples and the
best-fitting rigid rotation of the viewing rays (any axis) is removed (trimmed Kabsch). What remains, `par` (median
residual, px of the crop), is parallax: about 0 for a camera that only turns, positive when it moves through a scene
with depth. A second is "travelling" if, in the crop with the largest parallax, par >= MIN_PAR_PX. `travel` =
par / total displacement is recorded for reading. Thresholds were fixed on the synthetic known answers
(tests/test_study_places.py) after a first version (median-vector split) failed on a real clip with a swinging
camera, and were not tuned on real clips afterwards.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

MIN_W, MIN_H = 3840, 1920
MIN_TAKE_S = 45.0
CUT_THRESHOLD = 0.3          # ffmpeg scene score
CUT_FPS = 5                  # cut search sampled at 5 fps -> cut time known to 0.2 s
MIN_PAR_PX = 2.0             # rotation-compensated parallax, px of the 320 px crop, per second
CROP = 320
MAX_ANALYSE_S = 300.0
NICE = ["nice", "-n", "10"]


def _run(cmd, **kw):
    return subprocess.run(NICE + cmd, capture_output=True, **kw)


def ffprobe(path) -> dict:
    r = _run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(path)])
    j = json.loads(r.stdout or b"{}")
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), None)
    if v is None:
        raise ValueError("no video stream")
    num, den = (v.get("avg_frame_rate") or "0/1").split("/")
    fps = float(num) / float(den) if float(den) else 0.0
    dur = float(v.get("duration") or j.get("format", {}).get("duration") or 0)
    tags = dict(v.get("tags", {}))
    side = [dict(d) for d in v.get("side_data_list", [])]
    return {"codec": v.get("codec_name"), "width": int(v["width"]), "height": int(v["height"]), "fps": fps,
            "duration_s": dur, "tags": tags, "side_data": side}


def line1_sphere(f: dict) -> tuple[bool, str]:
    """Full sphere, one eye. Tags first; an untagged file is judged by aspect and flagged."""
    blob = json.dumps({"t": f["tags"], "s": f["side_data"]}).lower()
    for key in ("stereo3d", "stereo_mode", "top_bottom", "side_by_side", "left_right", "top-bottom", "side-by-side"):
        if key in blob and "mono" not in blob.split(key)[-1][:20]:
            return False, f"tagged stereo ({key})"
    if "180" in json.dumps(f["tags"]).lower() and "projection" in blob:
        return False, "tagged 180 degree"
    if "projection" in blob and "equirect" not in blob and "spherical" not in blob:
        return False, "tagged projection is not equirectangular"
    a = f["width"] / f["height"]
    if abs(a - 2.0) <= 0.16:  # 3840x2048 (1.875) is a common padded 360 size; v360 maps by normalised coordinates
        return True, f"aspect {a:.3f} (2:1 within 8%)" + ("" if "equirect" in blob or "spherical" in blob else ", untagged")
    if abs(a - 1.0) <= 0.04:
        return False, "aspect 1:1: probably stereo top-bottom (flagged by aspect)"
    if abs(a - 4.0) <= 0.08:
        return False, "aspect 4:1: probably stereo side-by-side (flagged by aspect)"
    return False, f"aspect {a:.2f}: not equirectangular 2:1 (180 degree, fisheye or flat)"


def line2_resolution(f: dict) -> tuple[bool, str]:
    ok = f["width"] >= MIN_W and f["height"] >= MIN_H
    return ok, f'{f["width"]}x{f["height"]} against {MIN_W}x{MIN_H}'


def detect_cuts(path, limit_s=MAX_ANALYSE_S) -> list[float]:
    """Scene-change times. Filter: fps=5,scale=480:-2,select='gt(scene,0.3)',showinfo."""
    vf = f"fps={CUT_FPS},scale=480:-2,select='gt(scene,{CUT_THRESHOLD})',showinfo"
    r = _run(["ffmpeg", "-hide_banner", "-threads", "4", "-t", str(limit_s), "-i", str(path), "-an", "-vf", vf,
              "-f", "null", "-"])
    out = []
    for ln in r.stderr.decode(errors="replace").splitlines():
        if "pts_time:" in ln and "Parsed_showinfo" in ln:
            out.append(round(float(ln.split("pts_time:")[1].split()[0]), 2))
    return out


def _crop_frames(path, limit_s, yaw_list=(0, 90, 180, -90)):
    """Gray CROP x CROP frames, one per second, for each yaw. Returns dict yaw -> array (n, CROP, CROP)."""
    parts = len(yaw_list)
    split = f"split={parts}" + "".join(f"[s{i}]" for i in range(parts))
    legs = ";".join(f"[s{i}]v360=e:flat:h_fov=90:v_fov=90:w={CROP}:h={CROP}:yaw={y}[c{i}]" for i, y in enumerate(yaw_list))
    stack = "".join(f"[c{i}]" for i in range(parts)) + f"hstack={parts},format=gray"
    vf = f"fps=1,scale=1920:-2,{split};{legs};{stack}"
    r = _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "4", "-t", str(limit_s), "-i", str(path),
              "-an", "-filter_complex", vf, "-f", "rawvideo", "-pix_fmt", "gray", "-"])
    raw = np.frombuffer(r.stdout, np.uint8)
    w = CROP * parts
    n = raw.size // (w * CROP)
    arr = raw[: n * w * CROP].reshape(n, CROP, w)
    return {y: arr[:, :, i * CROP:(i + 1) * CROP] for i, y in enumerate(yaw_list)}


def _rays(pts):
    c = CROP / 2.0
    r = np.column_stack([(pts[:, 0] - c) / c, (pts[:, 1] - c) / c, np.ones(len(pts))])  # 90 deg fov: f = c
    return r / np.linalg.norm(r, axis=1, keepdims=True)


def _fit_rotation(ra, rb, iters=6):
    """Trimmed Kabsch: best rotation taking rays ra to rb, refit on the better half each round, so features
    with parallax (near things) do not pull the rotation. Returns residual angle per match, in crop pixels."""
    keep = np.ones(len(ra), bool)
    for _ in range(iters):
        h = ra[keep].T @ rb[keep]
        u, _, vt = np.linalg.svd(h)
        d = np.sign(np.linalg.det(vt.T @ u.T))
        r = vt.T @ np.diag([1, 1, d]) @ u.T
        ang = np.arccos(np.clip(np.einsum("ij,ij->i", ra @ r.T, rb), -1, 1))
        keep = ang <= np.median(ang)
    return ang * (CROP / 2.0)


def flow_stats(a: np.ndarray, b: np.ndarray, orb) -> dict | None:
    """ORB matches between two crops -> displacement and ROTATION-COMPENSATED parallax. A rotation of the camera
    (any axis) moves every feature as one rigid turn of the viewing rays; a trimmed Kabsch fit removes it. What is
    left (`par`, px of the crop, median over matches) is parallax: zero for a camera that only turns, positive when
    it moves through a scene with depth. `mag` = median total displacement; `travel` = par / mag."""
    ka, da = orb.detectAndCompute(a, None)
    kb, db = orb.detectAndCompute(b, None)
    if da is None or db is None or len(ka) < 12 or len(kb) < 12:
        return None
    m = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(da, db, k=2)
    good = [x[0] for x in m if len(x) == 2 and x[0].distance < 0.75 * x[1].distance]
    if len(good) < 12:
        return None
    pa = np.array([ka[g.queryIdx].pt for g in good], np.float64)
    pb = np.array([kb[g.trainIdx].pt for g in good], np.float64)
    v = pb - pa
    mag = float(np.median(np.hypot(v[:, 0], v[:, 1])))
    par = float(np.median(_fit_rotation(_rays(pa), _rays(pb))))
    return {"par": par, "mag": mag, "travel": par / (mag + 1e-9), "n": len(good)}


def travel_series(path, limit_s=MAX_ANALYSE_S) -> list[dict]:
    """One row per second boundary i -> i+1. Four 90 degree crops (yaw 0/90/180/-90, since the walking direction
    relative to the file's yaw 0 is arbitrary); the row keeps the crop with the highest parallax."""
    yaws = (0, 90, 180, -90)
    fr = _crop_frames(path, limit_s, yaws)
    orb = cv2.ORB_create(1500)
    rows = []
    for i in range(len(fr[0]) - 1):
        best = None
        for y in yaws:
            s = flow_stats(fr[y][i], fr[y][i + 1], orb)
            if s and (best is None or s["par"] > best["par"]):
                best = dict(s, yaw=y)
        row = {"t": float(i), "ok": best is not None}
        if best:
            row.update(best)
            row["moving"] = bool(best["par"] >= MIN_PAR_PX)
        else:
            row["moving"] = False
        rows.append(row)
    return rows


def longest_segment(rows: list[dict], cuts: list[float], duration: float, tol_s: int = 1) -> dict:
    """Longest run of travelling seconds with no cut inside. A single non-travelling second (tol_s) is bridged."""
    best = (0.0, 0.0)
    bounds = [0.0] + sorted(cuts) + [duration]
    for lo, hi in zip(bounds[:-1], bounds[1:]):
        idx = [r for r in rows if lo <= r["t"] and r["t"] + 1 <= hi + 1e-6]
        start, gap = None, 0
        last_good = None
        for r in idx:
            if r["moving"]:
                if start is None:
                    start = r["t"]
                last_good, gap = r["t"] + 1, 0
            elif start is not None:
                gap += 1
                if gap > tol_s:
                    if last_good - start > best[1] - best[0]:
                        best = (start, last_good)
                    start, gap = None, 0
        if start is not None and last_good - start > best[1] - best[0]:
            best = (start, last_good)
    return {"start_s": best[0], "end_s": best[1], "length_s": round(best[1] - best[0], 1)}


def contact_sheet(path, out_jpg, t0, t1, n=8):
    """8 frames over [t0, t1]: forward crop (240 px) with the full equirectangular frame (240 x 120) under it."""
    ts = np.linspace(t0, max(t0, t1 - 0.5), n) if t1 > t0 else np.linspace(0, 1, n)
    tiles = []
    for t in ts:
        r = _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-threads", "2", "-ss", f"{t:.2f}", "-i", str(path),
                  "-frames:v", "1", "-an", "-filter_complex",
                  "split[a][b];[a]v360=e:flat:h_fov=90:v_fov=90:w=240:h=240[c];[b]scale=240:120[e];[c][e]vstack",
                  "-f", "image2pipe", "-vcodec", "png", "-"])
        im = cv2.imdecode(np.frombuffer(r.stdout, np.uint8), cv2.IMREAD_COLOR)
        if im is None:
            im = np.zeros((360, 240, 3), np.uint8)
        cv2.putText(im, f"{t:.0f}s", (4, 16), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 255), 1)
        tiles.append(im)
    rows = [np.hstack(tiles[i:i + 4]) for i in range(0, n, 4)]
    cv2.imwrite(str(out_jpg), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for ch in iter(lambda: fh.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def verdict_from(lines: dict) -> tuple[str, str | None]:
    """lines: {1..5: 'pass'|'fail'|'by eye'}. First failing line -> OUT; any 'by eye' left -> UNSURE; else USABLE."""
    for k in (1, 2, 3, 4, 5):
        if lines[k]["status"] == "fail":
            return "OUT", f"line {k}"
    if any(lines[k]["status"] == "by eye" for k in (1, 2, 3, 4, 5)):
        return "UNSURE", None
    return "USABLE", None


def _only_on_resolution(lines: dict) -> bool:
    """Line 2 fails and no other line fails (lines 4 and 5 still by eye do not count as failing)."""
    return lines[2]["status"] == "fail" and all(lines[k]["status"] != "fail" for k in (1, 3, 4, 5))


def probe(path, out, meta: dict | None = None, limit_s: float = MAX_ANALYSE_S) -> dict:
    path, out = Path(path), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    f = ffprobe(path)
    ok1, why1 = line1_sphere(f)
    ok2, why2 = line2_resolution(f)
    lim = min(limit_s, f["duration_s"] or limit_s)
    cuts = detect_cuts(path, lim)
    rows = travel_series(path, lim)
    seg = longest_segment(rows, cuts, lim)
    ok3 = seg["length_s"] >= MIN_TAKE_S
    mv = [r for r in rows if r["ok"]]
    stats = {"analysed_s": lim, "seconds_with_flow": len(mv), "seconds_moving": sum(r["moving"] for r in rows),
             "median_par_px": float(np.median([r["par"] for r in mv])) if mv else None,
             "median_mag_px": float(np.median([r["mag"] for r in mv])) if mv else None}
    contact_sheet(path, out / "sheet.jpg", seg["start_s"], seg["end_s"]) if f["duration_s"] else None
    lines = {1: {"status": "pass" if ok1 else "fail", "why": why1},
             2: {"status": "pass" if ok2 else "fail", "why": why2},
             3: {"status": "pass" if ok3 else "fail",
                 "why": f"longest travelling take {seg['length_s']} s against {MIN_TAKE_S:.0f} s; "
                        f"{len(cuts)} cut(s); the travel number cannot see everything, confirm on the sheet"},
             4: {"status": "by eye", "why": "place or crowd/stage: needs the contact sheet"},
             5: {"status": "by eye", "why": "overlays: needs the contact sheet"}}
    ver, first = verdict_from(lines)
    only_res = _only_on_resolution(lines)
    m = {"file": path.name, "bytes": path.stat().st_size, "sha256": sha256(path), **(meta or {}),
         "ffprobe": f, "cut_filter": f"fps={CUT_FPS},scale=480:-2,select='gt(scene,{CUT_THRESHOLD})',showinfo",
         "cuts_s": cuts, "travel_stats": stats, "segment": seg, "per_second": rows,
         "thresholds": {"min_par_px": MIN_PAR_PX, "min_take_s": MIN_TAKE_S},
         "lines": {str(k): v for k, v in lines.items()}, "verdict": ver, "first_failing_line": first,
         "fails_only_on_resolution": only_res}
    (out / "meta.json").write_text(json.dumps(m, indent=1, default=float))
    return m


# ---- windows (step 42): added coverage, the five lines and every threshold above are unchanged -----------------
WINDOW_FRACS = (0.10, 0.45, 0.80)
WINDOW_S = 90.0
SHORT_FILE_S = 300.0


def window_starts(duration: float, win_s: float = WINDOW_S, short_s: float = SHORT_FILE_S) -> list[tuple[float, float]]:
    """[(start, length)] fixed by the rule: three windows of win_s at 10 / 45 / 80 % of the duration; a file shorter
    than short_s gets one window, the whole file (up to MAX_ANALYSE_S). Windows are clipped to the file's end."""
    if duration < short_s:
        return [(0.0, round(min(duration, MAX_ANALYSE_S), 2))]
    return [(round(f * duration, 2), round(min(win_s, duration - f * duration), 2)) for f in WINDOW_FRACS]


def extract_window(src, dst, start: float, length: float) -> dict:
    """Stream-copy [start, start+length] of a file or an http(s) URL (ffmpeg seeks by byte range) into dst."""
    r = _run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-threads", "4", "-ss", f"{start:.2f}", "-t",
              f"{length:.2f}", "-i", str(src), "-c", "copy", "-an", str(dst)])
    ok = Path(dst).exists() and Path(dst).stat().st_size > 2000 and r.returncode == 0  # a stream-less file is ~500 bytes
    return {"ok": ok, "bytes": Path(dst).stat().st_size if Path(dst).exists() else 0,
            "stderr": r.stderr.decode(errors="replace")[-300:]}


def probe_windows(src, out, meta: dict | None = None, line12_from=None, win_s: float = WINDOW_S,
                  short_s: float = SHORT_FILE_S, min_take_s: float = MIN_TAKE_S) -> dict:
    """Line 3 over fixed windows. Lines 1 and 2 are read from `line12_from` (default: src itself, i.e. its header).
    Stops at the first window that passes lines 1-3; every window's numbers are kept in meta['windows']."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    f = ffprobe(line12_from or src)
    ok1, why1 = line1_sphere(f)
    ok2, why2 = line2_resolution(f)
    lines = {1: {"status": "pass" if ok1 else "fail", "why": why1}, 2: {"status": "pass" if ok2 else "fail", "why": why2},
             3: {"status": "fail", "why": "not measured"},
             4: {"status": "by eye", "why": "place or crowd/stage: needs the contact sheet"},
             5: {"status": "by eye", "why": "overlays: needs the contact sheet"}}
    wins, seg_best, passing = [], {"start_s": 0.0, "end_s": 0.0, "length_s": 0.0}, None
    dur = f["duration_s"]
    if ok1 and ok2 and dur:
        for i, (st, ln) in enumerate(window_starts(dur, win_s, short_s)):
            wf = out / f"win{i}.mkv"
            ex = extract_window(src, wf, st, ln)
            w = {"i": i, "start_s": st, "length_s": ln, "extract": ex}
            if not ex["ok"]:
                w["error"] = "window could not be fetched"
                wins.append(w)
                continue
            fw = ffprobe(wf)
            lim = min(ln, fw["duration_s"] or ln)
            cuts = detect_cuts(wf, lim)
            rows = travel_series(wf, lim)
            seg = longest_segment(rows, cuts, lim)
            w.update({"analysed_s": lim, "cuts_s": [round(c + st, 2) for c in cuts], "segment": seg,
                      "seconds_moving": sum(r["moving"] for r in rows), "per_second": rows,
                      "passes_line3": seg["length_s"] >= min_take_s})
            wins.append(w)
            if seg["length_s"] > seg_best["length_s"]:
                seg_best = dict(seg, window=i)
            if w["passes_line3"]:
                passing = i
                seg_best = dict(seg, window=i)
                break
        measured = [w for w in wins if "segment" in w]
        lines[3] = {"status": "pass" if passing is not None else "fail",
                    "why": f"longest travelling take {seg_best['length_s']} s against {min_take_s:.0f} s over "
                           f"{len(measured)} of {len(wins)} window(s); a 45 s take lying between windows is not seen"}
        if passing is not None:
            wf = out / f"win{passing}.mkv"
            contact_sheet(wf, out / "sheet.jpg", seg_best["start_s"], seg_best["end_s"])
    ver, first = verdict_from(lines)
    m = {"file": Path(str(src).split("?")[0]).name, **(meta or {}), "ffprobe": f, "windows": wins,
         "window_rule": {"fracs": WINDOW_FRACS, "win_s": win_s, "short_s": short_s},
         "segment": seg_best, "thresholds": {"min_par_px": MIN_PAR_PX, "min_take_s": min_take_s},
         "lines": {str(k): v for k, v in lines.items()}, "verdict": ver, "first_failing_line": first,
         "fails_only_on_resolution": _only_on_resolution(lines)}
    (out / "meta.json").write_text(json.dumps(m, indent=1, default=float))
    return m


def record_eye(out, line4: str, line5: str, note: str = "") -> dict:
    p = Path(out) / "meta.json"
    m = json.loads(p.read_text())
    for k, v in (("4", line4), ("5", line5)):
        m["lines"][k] = {"status": "pass" if v == "ok" else "fail", "why": "by eye: " + (note or "sheet read")}
    ver, first = verdict_from({int(k): v for k, v in m["lines"].items()})
    m["verdict"], m["first_failing_line"] = ver, first
    m["fails_only_on_resolution"] = _only_on_resolution({int(k): v for k, v in m["lines"].items()})
    p.write_text(json.dumps(m, indent=1, default=float))
    return m


def main(argv=None):
    ap = argparse.ArgumentParser(prog="afterframe.study.places")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("probe")
    p.add_argument("file")
    p.add_argument("--out", required=True)
    p.add_argument("--meta", nargs="*", default=[], help="k=v pairs (source_url, page_url, licence, author)")
    p.add_argument("--limit-s", type=float, default=MAX_ANALYSE_S)
    p.add_argument("--windows", action="store_true", help="line 3 over 3 fixed windows (10/45/80 %%) instead of a prefix")
    p.add_argument("--line12-from", default=None, help="file or URL whose header gives lines 1-2 (default: FILE)")
    e = sub.add_parser("eye")
    e.add_argument("out")
    e.add_argument("--line4", required=True, choices=["ok", "fail"])
    e.add_argument("--line5", required=True, choices=["ok", "fail"])
    e.add_argument("--note", default="")
    a = ap.parse_args(argv)
    if a.cmd == "probe" and a.windows:
        m = probe_windows(a.file, a.out, dict(kv.split("=", 1) for kv in a.meta), a.line12_from)
    elif a.cmd == "probe":
        m = probe(a.file, a.out, dict(kv.split("=", 1) for kv in a.meta), a.limit_s)
    else:
        m = record_eye(a.out, a.line4, a.line5, a.note)
    print(json.dumps({k: m.get(k) for k in ("verdict", "first_failing_line", "segment", "cuts_s")}, default=float))


if __name__ == "__main__":
    sys.exit(main())
