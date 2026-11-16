"""afterframe - one command from a phone video to a folder the browser viewer can open.

    tools/afterframe make CLIP --out DIR

Stages (each in its own folder under DIR, each recorded in DIR/make.json):
    frames   afterframe.ingest.video.extract_frames   (PREREG slot S8: at most 150 windows, 1600 px)  -> DIR/frames
    cameras  afterframe.ingest.video.prepare_frames   (undistorted frames + the front half's cameras) -> DIR/prepared
    model    the baseline A1 exactly as afterframe.methods.a1.build makes it from DIR/prepared/images
             (its OWN cameras, stock trainer, 30,000 steps); the training runs through the GPU queue   -> DIR/model
    bundle   afterframe.export.bundle (the folder the viewer opens)                                    -> DIR/bundle
Nothing here is tuned: the front half's cameras are NOT reused for training (that would be a different pipeline from
the one the benchmark measures; it is an unmeasured speed-up).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STAGES = ("frames", "cameras", "model", "bundle")
MIN_FRAMES_KEPT = 30
LONG_SIDE = 1600
FRAME_MAX_SIDE = 1914     # the snap photo at the photos' own size (X23 record 2: +9.3 dB against 1297 px at quality 85); smaller photos are not enlarged
FRAME_QUALITY = 92
QUEUE_DIR = REPO / "runs" / "queue"
GPUQ = REPO / "tools" / "gpuq.py"


class MakeError(Exception):
    """A failure that is reported as one sentence (exit 2)."""


# ----------------------------------------------------------------------------------------------- small helpers
def sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def _key(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()[:16]


def _now() -> float:
    return time.time()


def _iso(t: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(t))


def say(msg: str) -> None:
    print(msg, flush=True)


def stage_keys(opts: dict) -> dict:
    """Chain of input keys: a stage's key covers its own options and the key of the stage before it."""
    k_frames = _key({"clip_sha256": opts["clip_sha256"], "max_frames": opts["max_frames"], "long_side": opts.get("long_side", LONG_SIDE)}
                    | ({"sources": opts["sources"]} if opts.get("sources") else {}))
    k_cam = _key({"prev": k_frames, "seed": opts["seed"], "camera_model": "RADIAL"}
                 | ({"fast": True, "min_points_share": FAST_MIN_POINTS_SHARE} if opts.get("fast") else {}))
    # A1's own cameras do not depend on the step count. --one-search trains on the cameras stage's result instead (a different model).
    k_sfm = _key({"prev": k_cam, "seed": opts["seed"]} | ({"one_search": True} if opts.get("one_search") else {}))
    k_model = _key({"prev": k_sfm, "steps": opts["steps"], "seed": opts["seed"]}
                   | {k: opts[k] for k in ("exposure", "thin") if opts.get(k)}
                   | ({"needle": THIN_NEEDLE} if opts.get("thin") else {}))
    k_bundle = _key({"prev": k_model, "frame_max_side": FRAME_MAX_SIDE, "frame_quality": FRAME_QUALITY})
    return {"frames": k_frames, "cameras": k_cam, "sfm": k_sfm, "model": k_model, "bundle": k_bundle}


# ----------------------------------------------------------------------------------------------- queue (stubbed in tests)
def queue_submit(name: str, cmd: list[str], *, priority: str, timeout: int) -> str:
    sys.path.insert(0, str(REPO / "tools"))
    import gpuq
    return gpuq.Queue().submit(name, cmd, needs_gpu=True, timeout_s=timeout, cwd=str(REPO), priority=priority)


def queue_state(jid: str) -> tuple[str | None, dict | None]:
    sys.path.insert(0, str(REPO / "tools"))
    import gpuq
    return gpuq.Queue().find(jid)


def log_tail(jid: str, n: int = 5) -> str:
    p = QUEUE_DIR / "logs" / f"{jid}.log"
    try:
        return " | ".join(p.read_text(errors="replace").strip().splitlines()[-n:])
    except OSError:
        return f"(no log at {p})"


def wait_for_job(jid: str, poll: float = 5.0) -> tuple[str, dict]:
    while True:
        st, job = queue_state(jid)
        if st in ("done", "failed") or st is None:
            return st or "missing", job or {}
        time.sleep(poll)


# ----------------------------------------------------------------------------------------------- make.json
class Record:
    def __init__(self, out: Path):
        self.path = out / "make.json"
        self.data = {"stages": {}}
        if self.path.exists():
            try:
                self.data = json.loads(self.path.read_text())
            except ValueError:
                self.data = {"stages": {}}
        self.data.setdefault("stages", {})

    def get(self, stage: str) -> dict:
        return self.data["stages"].get(stage, {})

    def set(self, stage: str, **kw) -> None:
        self.data["stages"].setdefault(stage, {}).update(kw)
        self.save()

    def reset(self, stage: str, **kw) -> None:
        self.data["stages"][stage] = dict(kw)
        self.save()

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1, default=str))
        tmp.replace(self.path)


FOLDER = {"frames": "frames", "cameras": "prepared", "model": "model", "bundle": "bundle"}


def is_done(rec: Record, stage: str, key: str, out: Path) -> bool:
    s = rec.get(stage)
    return s.get("outcome") == "done" and s.get("key") == key and (out / FOLDER[stage]).exists()


def invalidate_after(rec: Record, out: Path, stage: str, keys: dict) -> list[str]:
    """Mark every stage after `stage` stale (its folder is removed so a stale bundle can never be opened)."""
    marked = []
    for later in STAGES[STAGES.index(stage) + 1:]:
        s = rec.get(later)
        if s and s.get("outcome") != "stale" and s.get("key") != keys.get(later):
            if later == "model" and s.get("outcome") == "done" and s.get("key") == keys["model"]:
                continue
            d = out / FOLDER[later]
            if d.exists():
                shutil.rmtree(d)
            rec.set(later, outcome="stale", note=f"inputs changed at stage {stage}")
            marked.append(later)
    return marked


# ----------------------------------------------------------------------------------------------- stage functions
def stage_frames(a, out: Path, rec: Record, keys: dict) -> dict:
    from afterframe.ingest import video as V
    d = out / "frames"
    if d.exists():
        shutil.rmtree(d)
    try:
        if _multi(a):
            from afterframe.ingest import sources as S
            info = S.extract_sources(a.sources, d, max_frames=a.max_frames, long_side=getattr(a, "long_side", LONG_SIDE))
        else:
            info = V.extract_frames(_clip(a), d, max_frames=a.max_frames, long_side=getattr(a, "long_side", LONG_SIDE))
    except V.VideoRefused as e:
        shutil.rmtree(d, ignore_errors=True)
        msg = str(e)
        if "not a readable video" in msg or "no video stream" in msg:
            raise MakeError(f"{_clip(a)} is not a video file the tools can read." if not _multi(a)
                            else "one of the clips is not a video file the tools can read.") from e
        raise MakeError(msg) from e
    except ValueError as e:
        shutil.rmtree(d, ignore_errors=True)
        if type(e).__name__ != "SourceRefused":
            raise
        raise MakeError(str(e)) from e
    if info["frames_kept"] < MIN_FRAMES_KEPT:
        n = info["frames_kept"]
        shutil.rmtree(d, ignore_errors=True)
        raise MakeError(f"fewer than {MIN_FRAMES_KEPT} frames kept ({n}); film a longer, slower walk (docs/CAPTURE.md).")
    more = {"per_source": [{"kind": s["kind"], "frames": s["frames"]} for s in info["sources"]],
            "camera_groups": len(info["groups"])} if _multi(a) else {}
    return {"frames_kept": info["frames_kept"], "windows": info["windows"], "warnings": info.get("warnings", [])} | more


def placed_rule(registered: int, given: int, who: str) -> None:
    """The SAME rule as the baseline (afterframe.methods.a1.MIN_REGISTERED): fewer registered than that = failed."""
    from afterframe.methods.a1 import MIN_REGISTERED
    if registered < MIN_REGISTERED:
        raise MakeError(f"the cameras could not be found: {registered} of {given} frames placed by {who} "
                        f"(the baseline's rule needs at least {MIN_REGISTERED}). Film with more overlap and texture.")


# --fast: a frame whose camera rests on under 15 % of the median point count is left out. Set on ONE clip (the owner's sideways
# clip, 2026-11-12): the all-at-once solver placed all 400 frames, and against the every-pair result the 18 shared frames under
# 150 points (median 995) were up to 7.85 % of the path / 9.8 degrees off (the frames beside the quick pan, drawn with ghosts),
# while no other frame was over 1.16 %.
FAST_MIN_POINTS_SHARE = 0.15
# --thin also turns on the shape limit (afterframe/recon/shape.py: no long needles, no oversized splats) at this weight. Without
# it the solid-wall rule leaves spikes pointing back at the filmed path: 814 splats longer than a tenth of the scene scale on the
# owner's clip, 10 with it, at no cost on the filmed cameras (median 3.73 -> 3.75 levels of 255 over 392; 2026-11-12).
THIN_NEEDLE = 1.0
FAST_CAMERAS = {"pairing": "video", "mapper": "global", "min_points_share": FAST_MIN_POINTS_SHARE}     # what --fast changes in the cameras stage


def _multi(a) -> bool:
    """Several sources, or a folder of photos: the path of afterframe.ingest.sources (one video alone = the old path)."""
    return bool(getattr(a, "multi", False))


def _clip(a):
    c = a.clip
    return c[0] if isinstance(c, (list, tuple)) else c


def _one_search(a) -> bool:
    """Train on the cameras stage's own result (no second, baseline-style camera search)."""
    return bool(getattr(a, "fast", False) or getattr(a, "one_search", False) or _multi(a)
                or getattr(a, "exposure", False) or getattr(a, "thin", 0))


def _resume(a, out) -> str:
    src = " ".join(str(x) for x in (a.clip if isinstance(a.clip, (list, tuple)) else [a.clip]))
    return (f"tools/afterframe make {src} --out {out} --steps {a.steps} --seed {a.seed} --max-frames {a.max_frames}"
            + (f" --long-side {a.long_side}" if getattr(a, "long_side", LONG_SIDE) != LONG_SIDE else "")
            + (" --fast" if getattr(a, "fast", False) else "") + (" --one-search" if getattr(a, "one_search", False) else "")
            + (" --exposure" if getattr(a, "exposure", False) else "") + (f" --thin {a.thin:g}" if getattr(a, "thin", 0) else ""))


def stage_cameras(a, out: Path, rec: Record, keys: dict) -> dict:
    from afterframe.ingest import video as V
    d = out / "prepared"
    if d.exists():
        shutil.rmtree(d)
    try:
        # --fast: neighbouring frames matched, the global mapper, 16 threads; the default is untouched. On the owner's sideways clip
        # (392 frames, runs/make/owner_speed/speed_try.json) neighbour matching with the INCREMENTAL mapper placed 382 frames and 5 %
        # of the cameras ended over 9.9 % of the path away from the every-pair result; with the global mapper 392, 0.26 %.
        fast = bool(getattr(a, "fast", False))
        if _multi(a):
            # several sources: a camera per source, ONE search. Up to 400 pictures every pair is matched (the setting the one-clip
            # default uses); above that, or with --fast, the pair net of sfm.source_pairs. --fast also solves all at once and
            # drops the pictures whose camera rests on too few points (FAST_MIN_POINTS_SHARE).
            from afterframe.ingest import sources as S
            meta = S.prepare_sources(out / "frames", d, seed=a.seed, num_threads=16,
                                     **({"pairing": "net", "mapper": "global", "min_points_share": FAST_MIN_POINTS_SHARE} if fast else {}))
        else:
            meta = V.prepare_frames(out / "frames", d, seed=a.seed, num_threads=16 if fast else 8, **FAST_CAMERAS if fast else {})
    except Exception as e:      # pycolmap raises when no model can be built at all
        shutil.rmtree(d, ignore_errors=True)
        n = len(list((out / "frames").glob("frame_*.jpg")))
        raise MakeError(f"the cameras could not be found: 0 of {n} frames placed ({type(e).__name__}: {str(e)[:120]}).") from e
    try:
        placed_rule(meta["registered"], meta["frames_given"], "the front half")
    except MakeError:
        shutil.rmtree(d, ignore_errors=True)
        raise
    more = {"per_source": meta["sources"], "pairing": meta["pairing"], "warnings": meta["warnings"],
            "share_of_picture_kept": [round(c["share_of_source_picture_kept"], 3) for c in meta["cameras"]]} if _multi(a) else {}
    if "dropped_weak" in meta:
        more["dropped_weak"] = len(meta["dropped_weak"])
    return {"frames_given": meta["frames_given"], "frames_placed": meta["registered"], "focal_px": meta["focal_px"][0],
            "mean_reprojection_error_px": meta["mean_reprojection_error_px"], "sfm_seconds": meta["sfm_seconds"]} | more


def model_cmd(out: Path, steps: int, seed: int, fast: bool = False, exposure: bool = False, thin: float = 0.0) -> list[str]:
    return ([sys.executable, "-m", "afterframe.cli", "_train", "--dir", str(out), "--steps", str(steps), "--seed", str(seed)]
            + (["--fast"] if fast else []) + (["--exposure"] if exposure else []) + (["--thin", f"{thin:g}"] if thin else []))


def stage_model_cameras(a, out: Path, rec: Record, keys: dict) -> dict:
    """A1's own camera estimation (CPU), the first half of a1.build, with a1.build's defaults.
    With --fast it is skipped: the model is trained on the cameras stage's own result (out/prepared is already a pinhole scene)."""
    if _one_search(a):
        n = len(list((out / "prepared" / "images").iterdir()))
        why = "--fast" if getattr(a, "fast", False) else ("several sources" if _multi(a) else "--one-search / --exposure / --thin")
        return {"a1_frames_given": n, "a1_frames_placed": n, "a1_cameras": f"skipped ({why}: the cameras stage's result is used)",
                "a1_sfm_seconds": 0.0}
    from afterframe.methods import a1
    from afterframe.poses.sfm import run_sfm
    work = out / "model"
    inp = work / "input"
    if inp.exists():
        shutil.rmtree(inp)
    names = sorted(p.name for p in (out / "prepared" / "images").iterdir())
    a1.make_input_dir(out / "prepared" / "images", names, inp)
    sfm = work / "sfm"
    t = _now()
    if a1.sfm_matches(sfm, names, seed=a.seed):
        did = "reused (same names, same defaults)"
    else:
        try:
            run_sfm(inp, names, sfm, seed=a.seed)
        except Exception as e:
            raise MakeError(f"the cameras could not be found: 0 of {len(names)} frames placed by the baseline "
                            f"({type(e).__name__}: {str(e)[:120]}).") from e
        did = "estimated"
    r = json.loads((sfm / "sfm.json").read_text())
    placed_rule(r["images_registered"], len(names), "the baseline")
    return {"a1_frames_given": len(names), "a1_frames_placed": r["images_registered"], "a1_cameras": did,
            "a1_sfm_seconds": _now() - t}


def run_model_stage(a, out: Path, rec: Record, keys: dict) -> str:
    """Returns 'done', 'submitted' (with --no-wait) ; raises MakeError on failure."""
    s = rec.get("model")
    key = keys["model"]
    same = s.get("key") == key
    fast = _one_search(a)
    if not (same and s.get("a1_cameras") and s.get("sfm_key") == keys["sfm"] and (fast or (out / "model" / "sfm" / "sfm.json").exists())):
        rec.reset("model", key=key, sfm_key=keys["sfm"], started=_iso(_now()), outcome="running-cameras",
                  inputs={"steps": a.steps, "seed": a.seed})
        t0 = _now()
        info = stage_model_cameras(a, out, rec, keys)
        rec.set("model", **info, cameras_seconds=_now() - t0)
        s = rec.get("model")
    jid = s.get("job_id")
    st, job = (queue_state(jid) if jid else (None, None))
    if not jid or st is None or (st == "failed" and not (out / "model" / "model" / "ckpt.pt").exists()
                                  and s.get("job_retry_ok")):
        jid = queue_submit(f"make_{out.name}_model",
                           model_cmd(out, a.steps, a.seed, fast, bool(getattr(a, "exposure", False)), float(getattr(a, "thin", 0) or 0)),
                           priority=a.priority, timeout=a.timeout)
        rec.set("model", job_id=jid, outcome="submitted", job_submitted=_iso(_now()), priority=a.priority,
                resume=_resume(a, out))
        say(f"model: training job submitted, id {jid} (priority {a.priority}).")
        st = "pending"
    if st in ("pending", "running"):
        if a.no_wait:
            say(f"model: job {jid} is {st}. Not waiting (--no-wait). To finish later run:\n  {rec.get('model')['resume']}")
            return "submitted"
        say(f"model: waiting for job {jid} ({st}); log runs/queue/logs/{jid}.log")
        st, job = wait_for_job(jid)
    if st != "done" or (job or {}).get("exit_code", 0) != 0:
        rec.set("model", outcome="failed", ended=_iso(_now()), failure=log_tail(jid))
        shutil.rmtree(out / "model" / "model", ignore_errors=True)
        raise MakeError(f"the GPU job {jid} failed; last lines of its log: {log_tail(jid)}")
    mpath = out / "model" / "model" / "metrics.json"
    if not mpath.exists():
        raise MakeError(f"the GPU job {jid} finished but wrote no model (runs/queue/logs/{jid}.log).")
    met = json.loads(mpath.read_text())
    wiring = {}
    wp = out / "model" / "wiring.json"
    if wp.exists():
        wiring = json.loads(wp.read_text())
    started = job.get("started") or s.get("job_submitted")
    rec.set("model", outcome="done", ended=_iso(_now()), peak_vram_gib=met.get("peak_vram_gib"),
            train_wall_seconds=met.get("wall_seconds"), num_gaussians=met.get("num_gaussians"), steps=met.get("steps"),
            peak_vram_note="torch max_memory_allocated inside the training process",
            wiring_pass=wiring.get("pass"), job_started=started, key=key)
    return "done"


def run_bundle_stage(a, out: Path, rec: Record, keys: dict) -> str:
    s = rec.get("bundle")
    key = keys["bundle"]
    jid = s.get("job_id") if s.get("key") == key else None
    if s.get("outcome") == "failed":   # a rerun after a failed bundle job submits a NEW job: the old id can only report the old failure
        jid = None
    st, job = (queue_state(jid) if jid else (None, None))
    if st is None:
        shutil.rmtree(out / "bundle", ignore_errors=True)
        cmd = [sys.executable, "-m", "afterframe.export.bundle", "--run", str(out / "model" / "model"), "--out", str(out / "bundle"),
               "--rebuild-splats", "--frame-max-side", str(FRAME_MAX_SIDE), "--frame-quality", str(FRAME_QUALITY)]
        jid = queue_submit(f"make_{out.name}_bundle", cmd, priority=a.priority, timeout=a.timeout)
        rec.reset("bundle", key=key, job_id=jid, outcome="submitted", started=_iso(_now()), priority=a.priority)
        say(f"bundle: job submitted, id {jid} (priority {a.priority}).")
        st = "pending"
    if st in ("pending", "running"):
        if a.no_wait:
            say(f"bundle: job {jid} is {st}. Not waiting (--no-wait). To finish later run:\n  {_resume(a, out)}")
            return "submitted"
        say(f"bundle: waiting for job {jid} ({st}).")
        st, job = wait_for_job(jid)
    if st != "done" or (job or {}).get("exit_code", 0) != 0 or not (out / "bundle" / "scene.json").exists():
        rec.set("bundle", outcome="failed", ended=_iso(_now()), failure=log_tail(jid))
        shutil.rmtree(out / "bundle", ignore_errors=True)
        raise MakeError(f"the bundle job {jid} failed; last lines of its log: {log_tail(jid)}")
    sj = json.loads((out / "bundle" / "scene.json").read_text())
    rec.set("bundle", outcome="done", ended=_iso(_now()), key=key,
            splats_in_bundle=sj.get("splats"), splats_trained=sj.get("splats_trained"))
    return "done"


# ----------------------------------------------------------------------------------------------- make
def _timed(rec: Record, stage: str, fn, a, out, keys) -> None:
    rec.reset(stage, key=keys[stage], started=_iso(_now()), outcome="running",
              inputs={k: v for k, v in rec.data.get("options", {}).items()})
    t0 = _now()
    try:
        info = fn(a, out, rec, keys)
    except MakeError as e:
        rec.set(stage, outcome="failed", ended=_iso(_now()), seconds=_now() - t0, failure=str(e))
        raise
    except BaseException as e:
        rec.set(stage, outcome="failed", ended=_iso(_now()), seconds=_now() - t0, failure=f"{type(e).__name__}: {e}")
        raise
    rec.set(stage, outcome="done", ended=_iso(_now()), seconds=_now() - t0, **info)


def _clip_minutes(rec: Record) -> float | None:
    d = rec.data.get("clip_duration_s")
    return d / 60.0 if d else None


def make(a, steps_fns=None) -> int:
    out = Path(a.out).resolve()
    given = [Path(c) for c in (a.clip if isinstance(a.clip, (list, tuple)) else [a.clip])]
    clip = given[0]
    a.sources = given
    a.multi = len(given) > 1 or clip.is_dir()
    log = out / "make.log"
    out.mkdir(parents=True, exist_ok=True)
    rec = Record(out)
    t_start = _now()
    fns = steps_fns or {"frames": stage_frames, "cameras": stage_cameras}
    try:
        from afterframe.ingest import video as V
        if a.multi:
            from afterframe.ingest import sources as S
            if len({p.resolve() for p in given}) != len(given):
                raise MakeError("the same source was given twice.")
            rows, dur = [], 0.0
            for p in given:
                try:
                    kind = S.kind_of(p)
                    if kind == "video":
                        dur += float(V.probe(p).get("duration_s") or 0.0)
                    elif not S.list_photos(p)[0]:
                        raise MakeError(f"{p}: no photos in this folder.")
                except V.VideoRefused as e:
                    raise MakeError(f"{p} is not a video file the tools can read.") from e
                except S.SourceRefused as e:
                    raise MakeError(str(e)) from e
                rows.append({"kind": kind, "sha256": S.fingerprint(p)})
            sha = _key(rows)
            pr = {"duration_s": dur or None}
        else:
            if not clip.is_file():
                raise MakeError(f"{clip}: no such file.")
            try:
                pr = V.probe(clip)
            except V.VideoRefused as e:
                raise MakeError(f"{clip} is not a video file the tools can read.") from e
            sha = sha256_file(clip)
        opts = {"clip_sha256": sha, "max_frames": a.max_frames, "seed": a.seed, "steps": a.steps, "priority": a.priority}
        if a.multi:
            opts["sources"] = rows
        if _one_search(a) and not getattr(a, "fast", False) and not a.multi:
            opts["one_search"] = True
        if getattr(a, "exposure", False):
            opts["exposure"] = True
        if getattr(a, "thin", 0):
            opts["thin"] = float(a.thin)
        if getattr(a, "long_side", LONG_SIDE) != LONG_SIDE:      # recorded only when it is not the PREREG section 8 value
            opts["long_side"] = a.long_side
        if getattr(a, "fast", False):
            opts["fast"] = True
        keys = stage_keys(opts)
        rec.data.update({"clip": " ".join(str(p) for p in given), "clip_sha256": sha, "clip_duration_s": pr.get("duration_s"), "options": opts,
                         "tool_commit": _git_commit()})
        rec.save()
        last = a.stage or "bundle"
        for stage in STAGES[:STAGES.index(last) + 1]:
            forced = a.force and (stage == last if a.stage else True)
            if not forced and stage in ("frames", "cameras") and is_done(rec, stage, keys[stage], out):
                say(f"{stage}: already done (same inputs), skipped.")
                continue
            if not forced and stage == "model" and rec.get("model").get("outcome") == "done" \
                    and rec.get("model").get("key") == keys["model"] and (out / "model" / "model" / "ckpt.pt").exists():
                say("model: already done (same inputs), skipped.")
                continue
            if not forced and stage == "bundle" and rec.get("bundle").get("outcome") == "done" \
                    and rec.get("bundle").get("key") == keys["bundle"] and (out / "bundle" / "scene.json").exists():
                say("bundle: already done (same inputs), skipped.")
                continue
            # this stage must run: everything after it is stale
            if forced or rec.get(stage).get("key") != keys[stage] or rec.get(stage).get("outcome") != "submitted":
                marked = invalidate_after(rec, out, stage, {k: ("force" if forced else v) for k, v in keys.items()})
                if marked:
                    say(f"stale after {stage}: {', '.join(marked)} (marked stale in make.json).")
            if stage in ("frames", "cameras"):
                say(f"{stage}: running ...")
                t0 = _now()
                _timed(rec, stage, fns[stage], a, out, keys)
                say(f"{stage}: done in {_now() - t0:.0f} s. {_summary(rec.get(stage))}")
            elif stage == "model":
                if forced and rec.get("model"):
                    rec.reset("model")
                    shutil.rmtree(out / "model", ignore_errors=True)
                t0 = _now()
                res = run_model_stage(a, out, rec, keys)
                if res == "submitted":
                    return 0
                rec.set("model", seconds=(rec.get("model").get("seconds") or 0) + _now() - t0)
                say(f"model: done. peak GPU memory {rec.get('model').get('peak_vram_gib')} GiB; wiring check "
                    f"{'passed' if rec.get('model').get('wiring_pass') else 'NOT passed'}.")
            else:
                t0 = _now()
                res = run_bundle_stage(a, out, rec, keys)
                if res == "submitted":
                    return 0
                rec.set("bundle", seconds=_now() - t0)
                say("bundle: done.")
        if last == "bundle":
            say("Open it in the viewer:")
            say(f"  ln -s {out / 'bundle'} {REPO / 'viewer' / 'public' / out.name} && ~/.local/bin/dev-server.sh afterframe start")
            say(f"  then open http://localhost:5391/?bundle={out.name}  (stop the server later with: ~/.local/bin/dev-server.sh afterframe stop)")
        total = sum((rec.get(s).get("seconds") or 0) for s in STAGES if rec.get(s).get("outcome") == "done")
        mins = _clip_minutes(rec)
        rec.data["total_stage_seconds"] = total
        rec.data["minutes_per_minute_of_footage"] = (total / 60.0) / mins if mins else None
        rec.save()
        if mins:
            say(f"total {total / 60:.1f} min of work for {mins:.2f} min of footage = {total / 60 / mins:.1f} minutes per minute of footage "
                f"(sum of recorded stage times, skipped stages included).")
        else:
            say(f"total {total / 60:.1f} min of work (clip duration unknown).")
        return 0
    except MakeError as e:
        with open(log, "a") as f:
            f.write(f"{_iso(_now())} {e}\n")
        print(f"afterframe: {e} (log: {log})", file=sys.stderr)
        return 2
    except Exception:
        import traceback
        with open(log, "a") as f:
            f.write(f"{_iso(_now())}\n{traceback.format_exc()}\n")
        print(f"afterframe: unexpected failure: {sys.exc_info()[1]!r} (log: {log})", file=sys.stderr)
        return 2


def _summary(s: dict) -> str:
    keep = {k: v for k, v in s.items() if k in ("frames_kept", "frames_given", "frames_placed", "focal_px")}
    return json.dumps(keep) if keep else ""


def _git_commit() -> str | None:
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:
        return None


# ----------------------------------------------------------------------------------------------- the GPU job (hidden command)
def wiring_check(run_dir: Path, scene_dir: Path, images: Path, out_json: Path, n: int = 5, offset: int = 10, bar_db: float = 5.0) -> dict:
    """Draw n of the training frames at their own cameras and at the camera `offset` frames further on; whole-image PSNR
    against the frame. A WIRING check on images the model was trained on: not a quality number."""
    import cv2
    import numpy as np
    import torch
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.methods.a1 import A1Model
    scene = load_colmap_scene(scene_dir, "images")
    m = A1Model.load(run_dir, scene.names)
    names = m.train_names
    N = len(names)
    idx = sorted({int(round(x)) for x in np.linspace(0, N - 1 - offset, n)}) if N > offset else [0]
    rows = []
    for i in idx:
        j = i + offset if i + offset < N else i - offset
        img = cv2.imread(str(images / names[i]), cv2.IMREAD_COLOR)[:, :, ::-1].astype(np.float32) / 255.0
        si = scene.index(names[i])

        def draw(k):
            sk = scene.index(names[k])
            with torch.no_grad():
                r = m.render(scene.K[si], scene.w2c[sk], scene.width, scene.height)["rgb"].clamp(0, 1).cpu().numpy()
            return r

        def psnr(x):
            return float(10 * np.log10(1.0 / max(float(np.mean((x - img) ** 2)), 1e-12)))
        right, wrong = psnr(draw(i)), psnr(draw(j))
        rows.append({"frame": names[i], "wrong_camera_frame": names[j], "psnr_right_db": right, "psnr_wrong_db": wrong,
                     "margin_db": right - wrong})
    res = {"rows": rows, "bar_db": bar_db, "pass": all(r["margin_db"] >= bar_db for r in rows) and len(rows) == n,
           "note": "wiring check on images the model was trained on; NOT a quality number"}
    out_json.write_text(json.dumps(res, indent=1))
    return res


def cmd_train(a) -> int:
    from afterframe.methods import a1
    out = Path(a.dir)
    work = out / "model"
    if getattr(a, "fast", False):       # one camera search: train on out/prepared (the cameras stage's pinhole scene), the stock trainer
        from afterframe.ingest.colmap_scene import load_colmap_scene
        prep = out / "prepared"
        names = load_colmap_scene(prep, "images").names
        lists = work / "lists"
        lists.mkdir(parents=True, exist_ok=True)
        (lists / "train.txt").write_text("\n".join(names) + "\n")
        (lists / "none.txt").write_text("")
        # the stock trainer; with --exposure / --thin the A2 trainer, which is the stock one plus those (opt-in) terms
        extra = (["--exposure"] if getattr(a, "exposure", False) else []) \
            + (["--thin", f"{a.thin:g}", "--needle", f"{THIN_NEEDLE:g}"] if getattr(a, "thin", 0) else [])
        subprocess.run([sys.executable, "-m", "afterframe.recon.train_a2" if extra else "afterframe.recon.train_gsplat",
                        "--scene", str(prep), "--images", "images",
                        "--steps", str(a.steps), "--seed", str(a.seed), "--out", str(work / "model"),
                        "--train-list", str(lists / "train.txt"), "--test-list", str(lists / "none.txt")] + extra, check=True)
        res = wiring_check(work / "model", prep, prep / "images", work / "wiring.json")
        print(json.dumps({"wiring_pass": res["pass"], "margins_db": [round(r["margin_db"], 2) for r in res["rows"]], "fast": True}))
        return 0
    model = a1.build(work / "input", work, steps=a.steps, seed=a.seed, reuse_sfm=work / "sfm")
    del model
    res = wiring_check(work / "model", work / "sfm", out / "prepared" / "images", work / "wiring.json")
    print(json.dumps({"wiring_pass": res["pass"], "margins_db": [round(r["margin_db"], 2) for r in res["rows"]]}))
    return 0


# ----------------------------------------------------------------------------------------------- argument parsing
MAIN_HELP = """\
afterframe - turn a walk-through video of a place into a folder you can open in a desktop browser.

  tools/afterframe make CLIP.mp4 --out DIR      the whole pipeline, one command
  tools/afterframe make CLIP1.mov CLIP2.mov PHOTOS/ --out DIR
                                                several clips and / or folders of photos of the SAME place, one scene
  tools/afterframe make --help                  every option

How long to expect: about 20 minutes of camera estimation on 8 CPU cores, then a GPU training job (about 20-30
minutes for the full 30,000 steps once it starts; the shared GPU queue may make it wait first).
"""


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="afterframe", description=MAIN_HELP, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd")
    m = sub.add_parser("make", help="video in, viewer folder out",
                       formatter_class=argparse.RawDescriptionHelpFormatter,
                       description="""\
Turn a phone video of a place into DIR/bundle, a folder the browser viewer opens.

It runs four stages, each in its own folder under DIR, and records them in DIR/make.json:
  frames   pick sharp frames from the video                       -> DIR/frames
  cameras  find where the camera was for every frame              -> DIR/prepared
  model    train the 3D model (on the GPU queue; can wait a while) -> DIR/model
  bundle   pack the model for the viewer                          -> DIR/bundle
Run the same command again and every finished stage is skipped. Change the clip or --max-frames and that stage and
the ones after it are redone. If something fails you get one sentence and the path of DIR/make.log.""")
    m.add_argument("clip", nargs="+", metavar="SOURCE",
                   help="the video file (phone footage of walking through a place). Several sources of the SAME place may be given: "
                        "more clips and / or folders of photos (JPEG, PNG; HEIC only with the helper of docs/PINS_HEIF.md). Each source "
                        "gets its own camera, all are solved together, and every picture is written at the FIRST source's size "
                        "(put the main clip first; film every source the same way round). Several sources are a showcase scene, "
                        "not a benchmark entry")
    m.add_argument("--out", required=True, metavar="DIR", help="folder for everything this command writes")
    m.add_argument("--seed", type=int, default=0, help="random seed (default 0)")
    m.add_argument("--steps", type=int, default=30000, help="training steps (default 30000, the stock count; fewer = a quick smoke model)")
    m.add_argument("--max-frames", type=int, default=150, help="at most this many frames are kept (default 150); per clip when several sources are given")
    m.add_argument("--one-search", action="store_true",
                   help="train on the cameras the cameras stage found instead of searching for them a second time the baseline's "
                        "way (saves the second search; always so with several sources or --fast). Not the benchmark baseline's settings")
    m.add_argument("--long-side", type=int, default=LONG_SIDE,
                   help=f"longest side of the written frames in pixels (default {LONG_SIDE}, the PREREG section 8 value: frames are "
                        "reduced by the smallest whole factor that fits, so a 1920 px clip is halved; 1920 keeps it whole). "
                        "Not for benchmark runs")
    m.add_argument("--fast", action="store_true",
                   help="quicker, for a video: neighbouring frames are matched instead of every pair, the cameras are solved all at "
                        "once (the global mapper) and searched once instead of twice (the model is trained on that one result). "
                        "Not the benchmark baseline's settings")
    m.add_argument("--exposure", action="store_true",
                   help="learn a brightness and colour correction per picture while training (for sources whose brightness differs: "
                        "clips filmed at different times, photos beside video). Trains on the cameras stage's result, as --one-search. "
                        "Not a benchmark setting")
    m.add_argument("--thin", type=float, default=0.0, metavar="WEIGHT",
                   help="weight of the rule that makes surfaces solid instead of foggy (0 = off, the default; 1.0 was tried on one "
                        "clip: clearer walls away from the filmed path, a little worse on it). Also limits how long and how large a single splat "
                        "may be, which removes the long spikes. Trains as --one-search. Not a benchmark setting")
    m.add_argument("--priority", choices=("high", "normal", "low"), default="normal",
                   help="GPU queue lane (default normal; high only for a job under 15 minutes)")
    m.add_argument("--timeout", type=int, default=86400, help="GPU job time limit in seconds (high lane: capped at 900)")
    m.add_argument("--stage", choices=STAGES, help="stop after this stage (default bundle)")
    m.add_argument("--force", action="store_true", help="redo --stage (or everything when no --stage) even if it is already done")
    m.add_argument("--no-wait", action="store_true", help="submit the GPU job, print its id and the command that resumes, exit 0")
    t = sub.add_parser("_train", help=argparse.SUPPRESS)       # the job the GPU queue runs
    t.add_argument("--dir", required=True)
    t.add_argument("--steps", type=int, required=True)
    t.add_argument("--seed", type=int, default=0)
    t.add_argument("--fast", action="store_true")
    t.add_argument("--exposure", action="store_true")
    t.add_argument("--thin", type=float, default=0.0)
    return ap


def main(argv=None) -> int:
    ap = build_parser()
    a = ap.parse_args(argv)
    if a.cmd == "make":
        return make(a)
    if a.cmd == "_train":
        return cmd_train(a)
    ap.print_help()
    return 0 if a.cmd is None and not argv else 2


if __name__ == "__main__":
    sys.exit(main())
