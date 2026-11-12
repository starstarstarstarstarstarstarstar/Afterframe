"""Prepare ONE place of the user test by one command (step 55; docs/STUDY_PREP.md).

  python -m afterframe.study.prep place --scene NAME --seed S --out runs/study/prep/NAME [--video FILE] [--steps N]
        [--priority P] [--no-wait]
  python -m afterframe.study.prep manifest --places DIR... --seed S --out M

Stages, resumable, recorded in OUT/prep.json (inputs, hashes, outcome, seconds):
  clip -> recognition -> questions -> make -> x -> entry
The questions are written BEFORE `make` may start (PREREG section 16): stage `make` refuses while private/questions.json is
missing. The truth (question answers, recognition categories, camera positions) lives only in OUT/private/.
A `make` that fails leaves the place in the test with nothing_to_show for A and X (section 16); exit 0, said loudly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CLIP_FPS = 10                                    # PREREG section 16: pass A frames in file order at 10 frames per second
CLIP_ENCODER = ["-c:v", "libvpx-vp9", "-pix_fmt", "yuv420p", "-crf", "24", "-b:v", "0", "-cpu-used", "4", "-row-mt", "1",
                "-g", str(CLIP_FPS), "-an"]      # ONE setting for every place (this machine has no libx264)
CLIP_NAME = "clip.webm"
RECOG_FILMED_MIN = 0.80                          # section 16: >= 80 % of the pixels with reference depth observed
RECOG_NEVER_MAX = 0.20                           # section 16: <= 20 %
RECOG_MIN_PHOTOS = 3
OTHER_PHOTOS = 12
VIEWER_URL = "http://127.0.0.1:5391/"
NAME_OK = re.compile(r"^[a-z0-9_]+$")
STAGES = ("clip", "recognition", "questions", "make", "x", "entry")


class Refused(SystemExit):
    def __init__(self, msg):
        super().__init__(2)
        self.msg = msg
        print(f"REFUSED: {msg}", file=sys.stderr)


@dataclass
class Scene:
    """What a place is built from. Only `resolve_scene` makes one from a name; tests build one from made-up files."""
    name: str
    frames_a: list                               # pass A frame files in file order
    photos_b: dict                               # pass B name -> file
    c2w_b: dict                                  # pass B name -> 4x4 camera-to-world (reference cameras)
    mask_dir: Path | None = None
    mask_note: str = ""


def resolve_scene(name: str) -> Scene:
    """THE one place where a scene name becomes files. Refuses (exit 2, before any file is opened) anything that is not a
    usable DEV scene. After the freeze the sealed door is connected HERE and nowhere else."""
    if not isinstance(name, str) or not NAME_OK.match(name):
        raise Refused(f"{name!r} is not a bare scene name: prep prepares registered DEV scenes only")
    from afterframe.eval.run_dev import refuse_unless_dev
    refuse_unless_dev(name)
    from afterframe.ingest import registry
    from afterframe.ingest.colmap_scene import load_colmap_scene
    d, folder = registry.scene_dir(name)
    meta = json.loads((Path(d) / "scene_meta.json").read_text())
    passes = meta.get("passes")
    if not passes or not passes.get("A") or not passes.get("B"):
        raise Refused(f"{name!r} has no two documented passes: not a two-pass capture")
    sc = load_colmap_scene(d, images=folder)
    c2w = np.linalg.inv(np.asarray(sc.w2c, float))
    idx = {n: i for i, n in enumerate(sc.names)}
    img = Path(d) / folder
    a = sorted(passes["A"])
    b = sorted(n for n in passes["B"] if n in idx)
    md = registry.place(name, "refgeom") / "off_path"
    have = md.is_dir() and any(md.glob("*.npz"))
    return Scene(name, [img / n for n in a], {n: img / n for n in b}, {n: c2w[idx[n]] for n in b},
                 md if have else None, "" if have else f"no masks folder {md} (no reference geometry or not built yet)")


# ---------------------------------------------------------------------------------------------- small helpers
def _now():
    return time.time()


def _iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))


def _sha(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def _key(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()[:16]


def place_id(seed: int, scene: str) -> str:
    return "pl" + hashlib.sha256(f"{seed}:{scene}".encode()).hexdigest()[:8]


def opaque(seed: int, pid: str, name: str) -> str:
    return hashlib.sha256(f"{seed}:{pid}:{name}".encode()).hexdigest()[:16] + Path(name).suffix.lower()


def _commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "unknown"


def _probe_frames(path) -> dict:
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                        "stream=nb_read_frames,width,height", "-show_entries", "format=duration,size", "-of", "json", str(path)],
                       capture_output=True, text=True)
    j = json.loads(r.stdout or "{}")
    s = (j.get("streams") or [{}])[0]
    return {"frames": int(s.get("nb_read_frames", 0)), "width": int(s.get("width", 0)), "height": int(s.get("height", 0)),
            "duration_s": float(j.get("format", {}).get("duration", 0)), "bytes": int(j.get("format", {}).get("size", 0))}


class Prep:
    def __init__(self, out, scene_name, seed):
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.path = self.out / "prep.json"
        self.d = json.loads(self.path.read_text()) if self.path.exists() else \
            {"schema": 1, "scene": scene_name, "seed": seed, "stages": {}, "outcome": "started"}
        if self.d["scene"] != scene_name or self.d["seed"] != seed:
            raise Refused(f"{self.out} holds a place made for scene {self.d['scene']!r} seed {self.d['seed']}; use a fresh folder")

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.d, indent=1, sort_keys=True))
        tmp.replace(self.path)

    def done(self, stage, key, outputs) -> bool:
        s = self.d["stages"].get(stage, {})
        return s.get("outcome") in ("done", "nothing_to_show") and s.get("key") == key and all(Path(o).exists() for o in outputs)

    def run(self, stage, key, outputs, fn):
        if self.done(stage, key, outputs):
            print(f"{stage}: already done")
            self.d["stages"][stage]["rerun"] = "already done"
            return self.d["stages"][stage]
        t = _now()
        rec = {"key": key, "started": _iso(t), "outcome": "running"}
        self.d["stages"][stage] = rec
        self.save()
        try:
            extra = fn() or {}
        except BaseException:
            rec["outcome"] = "failed"
            rec["seconds"] = round(_now() - t, 2)
            self.save()
            raise
        rec.update(extra)
        rec.setdefault("outcome", "done")
        if rec["outcome"] == "running":
            rec["outcome"] = "done"
        rec["ended"] = _iso(_now())
        rec["seconds"] = round(_now() - t, 2)
        self.save()
        print(f"{stage}: {rec['outcome']} ({rec['seconds']} s)")
        return rec


# ---------------------------------------------------------------------------------------------- stage 1: clip
def make_clip(frames, out: Path) -> dict:
    """Frames in the order given -> one clip at CLIP_FPS with CLIP_ENCODER."""
    import cv2
    frames = list(frames)
    first = cv2.imread(str(frames[0]))
    if first is None:
        raise RuntimeError(f"cannot read {frames[0]}")
    h, w = first.shape[:2]
    w2, h2 = w - w % 2, h - h % 2
    cmd = ["nice", "-n", "10", "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{w2}x{h2}", "-framerate", str(CLIP_FPS), "-i", "-", *CLIP_ENCODER, "-threads", "4", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for f in frames:
            im = first if f is frames[0] else cv2.imread(str(f))
            if im is None or im.shape[:2] != (h, w):
                raise RuntimeError(f"{f}: not readable or not the size of the first frame ({w}x{h})")
            p.stdin.write(np.ascontiguousarray(im[:h2, :w2]).tobytes())
        p.stdin.close()
        if p.wait() != 0:
            raise RuntimeError("ffmpeg failed")
    finally:
        if p.poll() is None:
            p.kill()
    return _clip_facts(out, len(frames))


def transcode_video(src: Path, out: Path) -> dict:
    subprocess.run(["nice", "-n", "10", "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src), *CLIP_ENCODER,
                    "-threads", "4", str(out)], check=True)
    return _clip_facts(out, None)


def _clip_facts(out: Path, frames_in) -> dict:
    f = _probe_frames(out)
    print(f"clip: frames in {frames_in}, frames out {f['frames']}, duration {f['duration_s']:.2f} s, {f['bytes']} bytes, "
          f"{f['width']}x{f['height']}")
    return {"frames_in": frames_in, "frames_out": f["frames"], "duration_s": f["duration_s"], "bytes": f["bytes"],
            "width": f["width"], "height": f["height"], "clip_sha256": _sha(out), "fps": CLIP_FPS,
            "encoder": " ".join(CLIP_ENCODER)}


# ---------------------------------------------------------------------------------------------- stage: recognition
def recognition_sets(photos_b, mask_dir, mask_note=""):
    """-> (filmed, never_filmed, note). By the 80 % / 20 % rule over pixels with reference depth (not `unknown`)."""
    if mask_dir is None or not Path(mask_dir).is_dir():
        return [], [], f"no recognition item: {mask_note or 'no masks folder'}"
    film, never, unused, nomask = [], [], 0, 0
    for n in sorted(photos_b):
        p = Path(mask_dir) / f"{Path(n).stem}.npz"
        if not p.exists():
            nomask += 1
            continue
        z = np.load(p)
        valid = ~np.asarray(z["unknown"], bool)
        if not valid.any():
            unused += 1
            continue
        frac = float(np.asarray(z["observed"], bool)[valid].mean())
        if frac >= RECOG_FILMED_MIN:
            film.append(n)
        elif frac <= RECOG_NEVER_MAX:
            never.append(n)
        else:
            unused += 1
    note = f"filmed {len(film)}, never filmed {len(never)}, in between {unused}, no mask {nomask}"
    if len(film) < RECOG_MIN_PHOTOS or len(never) < RECOG_MIN_PHOTOS:
        return [], [], f"no recognition item: fewer than {RECOG_MIN_PHOTOS} photos of a kind ({note})"
    return film, never, note


# ---------------------------------------------------------------------------------------------- the place
def prepare(scene: Scene, seed: int, out, video=None, steps=30000, priority="normal", no_wait=False, max_frames=150,
            make_runner=None, viewer_public=None, stop_after=None) -> dict:
    """Runs every stage that is not already done. Returns prep.json's dict. `make_runner(clip, make_dir, opts)` -> exit code
    (default: the real `afterframe make`)."""
    out = Path(out)
    P = Prep(out, scene.name, seed)
    pid = place_id(seed, scene.name)
    priv = out / "private"
    P.d.update({"place_id": pid, "commit": _commit(), "inputs": {"clip_source": str(video) if video else "pass A frames in file order",
                                                                   "n_frames_a": len(scene.frames_a), "steps": steps, "max_frames": max_frames}})
    clip = out / CLIP_NAME

    # 1 clip
    def f_clip():
        if video:
            return transcode_video(Path(video), clip)
        return make_clip(scene.frames_a, clip)
    ckey = _key({"frames": [str(f) for f in scene.frames_a] if not video else None,
                 "video": _sha(video) if video else None, "fps": CLIP_FPS, "enc": CLIP_ENCODER})
    P.run("clip", ckey, [clip], f_clip)
    if stop_after == "clip":
        return P.d

    # 5 recognition (before the questions: `questions.generate` takes the lists)
    rec = {}

    def f_recog():
        film, never, note = recognition_sets(scene.photos_b, scene.mask_dir, scene.mask_note)
        (priv).mkdir(parents=True, exist_ok=True)
        (priv / "recognition.json").write_text(json.dumps({"filmed": film, "never_filmed": never, "note": note}, indent=1))
        print(f"recognition: {note}")
        return {"note": note, "n_filmed": len(film), "n_never_filmed": len(never)}
    P.run("recognition", _key({"b": sorted(scene.photos_b), "md": str(scene.mask_dir)}), [priv / "recognition.json"], f_recog)
    rec.update(json.loads((priv / "recognition.json").read_text()))

    # photos under opaque names + private cameras
    photos = out / "photos"
    names_b = sorted(scene.photos_b)
    on = {n: opaque(seed, pid, n) for n in names_b}
    if not all((photos / on[n]).exists() for n in names_b):
        photos.mkdir(parents=True, exist_ok=True)
        import shutil
        for n in names_b:
            shutil.copyfile(scene.photos_b[n], photos / on[n])
    priv.mkdir(parents=True, exist_ok=True)
    cams = {"names": [on[n] for n in names_b], "c2w": [np.asarray(scene.c2w_b[n]).tolist() for n in names_b]}
    (priv / "cameras.json").write_text(json.dumps(cams))

    # 4 questions
    def f_q():
        from afterframe.study import questions
        res = questions.generate(pid, cams["names"], np.asarray(cams["c2w"], float), seed,
                                 filmed=[on[n] for n in rec["filmed"]], never_filmed=[on[n] for n in rec["never_filmed"]])
        (priv / "questions.json").write_text(json.dumps(res, indent=1, sort_keys=True))
        print(f"questions: {len(res['questions'])} written, omissions {res['omissions']}")
        return {"n_questions": len(res["questions"]), "omissions": res["omissions"], "written_at": _iso(_now())}
    P.run("questions", _key({"seed": seed, "names": cams["names"], "f": rec["filmed"], "n": rec["never_filmed"]}),
          [priv / "questions.json"], f_q)
    if stop_after == "questions":
        return P.d

    # 2 make (refused while the questions are missing)
    mdir = out / "make"

    def f_make():
        _require_questions(priv)
        opts = {"steps": steps, "priority": priority, "no_wait": no_wait, "max_frames": max_frames}
        code = (make_runner or _real_make)(clip, mdir, opts)
        mj = json.loads((mdir / "make.json").read_text()) if (mdir / "make.json").exists() else {}
        st = {k: v.get("outcome") for k, v in mj.get("stages", {}).items()}
        extra = {"make_exit": code, "make_stages": st, "make_commit": mj.get("tool_commit"), "steps": steps}
        jobs = {k: v.get("job_id") for k, v in mj.get("stages", {}).items() if v.get("job_id")}
        if jobs:
            extra["job_ids"] = jobs
        extra["peak_vram_gib"] = mj.get("stages", {}).get("model", {}).get("peak_vram_gib")
        if code == 0 and st.get("bundle") == "done":
            extra["outcome"] = "done"
        elif code == 0:
            extra["outcome"] = "waiting"
            extra["resume"] = f"{_make_cmd_text(clip, mdir, opts)}"
            print(f"make: waiting for job {list(jobs.values())[-1] if jobs else '?'}; resume with the same command:\n  {extra['resume']}")
        else:
            extra["outcome"] = "nothing_to_show"
            extra["arms"] = ["A", "X"]
            print("make: FAILED. This place STAYS in the test with nothing_to_show for A and X (PREREG section 16). "
                  f"Log: {mdir / 'make.log'}", file=sys.stderr)
        return extra
    mkey = _key({"clip": P.d["stages"]["clip"]["clip_sha256"], "steps": steps, "max_frames": max_frames})
    s = P.d["stages"].get("make", {})
    if s.get("outcome") == "waiting" and s.get("key") == mkey:       # resume: run make again, it skips what is done
        s["outcome"] = "resuming"
    P.run("make", mkey, [mdir / "make.json"], f_make)
    mk = P.d["stages"]["make"]
    if mk["outcome"] == "waiting":
        P.d["outcome"] = "waiting"
        P.save()
        return P.d
    if stop_after == "make":
        return P.d

    # 3 X
    xdir = out / "x"

    def f_x():
        if mk["outcome"] != "done":
            return {"outcome": "nothing_to_show", "reason": "make produced no bundle"}
        from afterframe.export import budget
        from afterframe.study.players.demo import x_settings
        import torch
        bj = json.loads((mdir / "bundle" / "scene.json").read_text())
        k = int(bj["splats"])
        S = torch.load(mdir / "model" / "model" / "ckpt.pt", map_location="cpu", weights_only=False)["splats"]
        facts = budget.build_one(S, k, "volume", xdir, keep_ply=True)
        (xdir / "settings.json").write_text(json.dumps(x_settings(mdir / "bundle" / "scene.json"), indent=1))
        return {"n_splats": facts["n"], "budget_rule": f"top-k by sigmoid(opacity)*prod(exp(scale)), k = splats in A's bundle = {k}",
                "start_camera": "bundle/scene.json cameras[0] (the clip's first kept frame)"}
    xkey = _key({"mk": mkey, "outcome": mk["outcome"]})
    P.run("x", xkey, [xdir / "settings.json"] if mk["outcome"] == "done" else [], f_x)

    # 6 entry
    nts = sorted({"A", "X"}) if mk["outcome"] == "nothing_to_show" else []
    entry = {"id": pid, "photos_dir": "photos", "cameras": "private/cameras.json", "nothing_to_show": nts,
             "recognition": {"filmed": [on[n] for n in rec["filmed"]], "never_filmed": [on[n] for n in rec["never_filmed"]],
                             "other_place": []},
             "clip": CLIP_NAME, "clip_duration_s": P.d["stages"]["clip"]["duration_s"], "x_files": ["x/scene.ply", "x/settings.json"],
             "bundle_dir": "make/bundle", "pass_b_photos": len(names_b)}

    def f_entry():
        (priv / "place_entry.json").write_text(json.dumps(entry, indent=1, sort_keys=True))
        vp = Path(viewer_public) if viewer_public else ROOT / "viewer" / "public"
        link = ""
        if mk["outcome"] == "done" and vp.is_dir():
            ln = vp / pid
            if ln.is_symlink() or ln.exists():
                ln.unlink() if ln.is_symlink() else None
            if not ln.exists():
                ln.symlink_to((mdir / "bundle").resolve())
            link = str(ln)
        return {"entry_sha256": hashlib.sha256((priv / "place_entry.json").read_bytes()).hexdigest(), "viewer_link": link}
    P.run("entry", _key(entry), [priv / "place_entry.json"], f_entry)
    P.d["outcome"] = "nothing_to_show for A and X" if nts else "ready"
    P.d["total_seconds"] = round(sum(s.get("seconds", 0) for s in P.d["stages"].values() if not s.get("rerun")), 1)
    P.save()
    return P.d


def _require_questions(priv):
    if not (Path(priv) / "questions.json").exists():
        raise Refused("stage make: private/questions.json does not exist; questions come before any bundle of a place")


def _make_cmd(clip, mdir, o):
    c = [sys.executable, "-m", "afterframe", "make", str(clip), "--out", str(mdir), "--steps", str(o["steps"]), "--seed", "0",
         "--max-frames", str(o["max_frames"]), "--priority", o["priority"]]
    if o.get("no_wait"):
        c.append("--no-wait")
    return c


def _make_cmd_text(clip, mdir, o):
    return "tools/afterframe " + " ".join(["make", str(clip), "--out", str(mdir), "--steps", str(o["steps"]),
                                           "--max-frames", str(o["max_frames"]), "--priority", o["priority"]]) + \
        " --no-wait" * bool(o.get("no_wait"))


def _real_make(clip, mdir, o) -> int:
    return subprocess.run(["nice", "-n", "10", *_make_cmd(clip, mdir, o)], cwd=ROOT).returncode


# ---------------------------------------------------------------------------------------------- manifest
def build_manifest(place_dirs, seed: int, out, participant="owner", arms=("V", "X", "A")) -> dict:
    from afterframe.study import design, manifest as M
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    pd = {}
    for d in place_dirs:
        d = Path(d)
        e = json.loads((d / "private" / "place_entry.json").read_text())
        pd[e["id"]] = (d.resolve(), e)
    ids = sorted(pd, key=lambda i: hashlib.sha256(f"{seed}:{i}".encode()).hexdigest())     # section 16: the order for "next place"
    clips = out.parent / "clips"
    clips.mkdir(exist_ok=True)
    rel = lambda p: os.path.relpath(p, out.parent.resolve())
    places = []
    for k, i in enumerate(ids):
        d, e = pd[i]
        nxt_id = ids[(k + 1) % len(ids)]
        nd, ne = pd[nxt_id]
        other = []
        if len(ids) > 1:
            other = sorted((p.name for p in (nd / "photos").iterdir()),
                           key=lambda n: hashlib.sha256(f"{seed}:{n}".encode()).hexdigest())[:OTHER_PHOTOS]
        rc = dict(e["recognition"])
        if not (rc["filmed"] and rc["never_filmed"]):
            other = []                                    # no recognition item for this place: nothing to ask
        rc["other_place"] = other
        nts = e["nothing_to_show"]
        ex = {"V": f"/players/v.html?src=/clips/{i}.webm&t0=0&t1={e['clip_duration_s']:.3f}"}
        _link(clips / f"{i}.webm", d / e["clip"])
        if "X" not in nts:
            _link(clips / f"{i}_x.ply", d / "x" / "scene.ply")
            _link(clips / f"{i}_x_settings.json", d / "x" / "settings.json")
            ex["X"] = f"/players/x.html?content=/clips/{i}_x.ply&settings=/clips/{i}_x_settings.json&noanim=1"
        if "A" not in nts:
            ex["A"] = f"{VIEWER_URL}?bundle={i}"
        pl = {"id": i, "photos_dir": rel(d / e["photos_dir"]), "cameras": rel(d / e["cameras"]), "recognition": rc,
              "explore": {a: u for a, u in ex.items() if a in arms}, "nothing_to_show": nts}
        if other:
            pl["other_photos_dir"] = rel(nd / "photos")
        places.append(pl)
    man = {"participant": participant, "seed": seed, "arms": list(arms), "places": places}
    out.write_text(json.dumps(man, indent=1))
    norm = M.validate(man, out.parent)                         # refuses with the field named
    priv = out.parent / "private"
    priv.mkdir(exist_ok=True)
    try:
        rows = design.assign(sorted(ids), tuple(arms), seed)
        asg = {"assignment": rows}
    except ValueError as e:
        asg = {"assignment": None, "not_computed": str(e)}
    (priv / "assignment_preview.json").write_text(json.dumps(asg, indent=1, sort_keys=True))
    print(f"manifest: {len(norm['places'])} places, arms {list(arms)}, " +
          ("assignment ok" if asg["assignment"] else f"assignment not computed: {asg['not_computed']}"))
    return {"manifest": man, **asg}


def _link(dst: Path, src: Path):
    if dst.is_symlink() or dst.exists():
        dst.unlink()
    dst.symlink_to(Path(src).resolve())


# ---------------------------------------------------------------------------------------------- CLI
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("place")
    p.add_argument("--scene", required=True)
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--video", help="the capture's own pass A video (second input path of PREREG section 16)")
    p.add_argument("--steps", type=int, default=30000)
    p.add_argument("--priority", default="normal", choices=("high", "normal", "low"))
    p.add_argument("--max-frames", type=int, default=150)
    p.add_argument("--no-wait", action="store_true")
    m = sub.add_parser("manifest")
    m.add_argument("--places", nargs="+", required=True)
    m.add_argument("--seed", type=int, required=True)
    m.add_argument("--out", required=True)
    m.add_argument("--participant", default="owner")
    a = ap.parse_args(argv)
    if a.cmd == "place":
        scene = resolve_scene(a.scene)                 # refusal happens here, before anything is written
        d = prepare(scene, a.seed, a.out, video=a.video, steps=a.steps, priority=a.priority, no_wait=a.no_wait,
                    max_frames=a.max_frames)
        print(f"place {d['scene']} ({d.get('place_id')}): {d['outcome']}")
        return 0
    build_manifest(a.places, a.seed, a.out, a.participant)
    return 0


if __name__ == "__main__":
    sys.exit(main())
