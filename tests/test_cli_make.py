"""afterframe make: stage bookkeeping with stand-in stages, the failure sentences, --no-wait. CPU only, no GPU, no network."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from afterframe import cli

FFMPEG = shutil.which("ffmpeg")
pytestmark = pytest.mark.skipif(FFMPEG is None, reason="ffmpeg needed")


def _clip(path: Path, seconds=3, fps=10, still=False):
    src = "color=c=gray:s=320x240" if still else "testsrc2=s=320x240"
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"{src}:r={fps}:d={seconds}", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


def _args(clip, out, **kw):
    ns = cli.build_parser().parse_args(["make", str(clip), "--out", str(out)] + [x for k, v in kw.items() for x in ([f"--{k.replace('_', '-')}"] if v is True else [f"--{k.replace('_', '-')}", str(v)])])
    return ns


def _fake_stages(calls):
    def frames(a, out, rec, keys):
        calls.append("frames")
        (out / "frames").mkdir(exist_ok=True)
        return {"frames_kept": 40}

    def cameras(a, out, rec, keys):
        calls.append("cameras")
        (out / "prepared").mkdir(exist_ok=True)
        return {"frames_placed": 40}
    return {"frames": frames, "cameras": cameras}


def test_skip_stale_force(tmp_path, capsys):
    clip = _clip(tmp_path / "c.mp4")
    out = tmp_path / "d"
    calls = []
    assert cli.make(_args(clip, out, stage="cameras"), _fake_stages(calls)) == 0
    assert calls == ["frames", "cameras"]
    rec = json.loads((out / "make.json").read_text())
    assert rec["stages"]["frames"]["outcome"] == "done" and rec["stages"]["frames"]["inputs"]
    assert rec["clip_sha256"] and "seconds" in rec["stages"]["cameras"]
    # same inputs: both skipped, and it says so
    calls.clear()
    capsys.readouterr()
    assert cli.make(_args(clip, out, stage="cameras"), _fake_stages(calls)) == 0
    assert calls == [] and capsys.readouterr().out.count("already done") == 2
    # changed --max-frames: frames redone (stop after frames), cameras marked stale and its folder removed
    assert cli.make(_args(clip, out, stage="frames", max_frames=100), _fake_stages(calls)) == 0
    assert calls == ["frames"]
    rec = json.loads((out / "make.json").read_text())
    assert rec["stages"]["cameras"]["outcome"] == "stale" and not (out / "prepared").exists()
    # --force --stage frames redoes frames even though nothing changed
    calls.clear()
    assert cli.make(_args(clip, out, stage="frames", max_frames=100, force=True), _fake_stages(calls)) == 0
    assert calls == ["frames"]


def test_not_a_video(tmp_path, capsys):
    f = tmp_path / "x.mp4"
    f.write_text("hello, this is text")
    out = tmp_path / "d"
    assert cli.make(_args(f, out)) == 2
    err = capsys.readouterr().err.strip().splitlines()
    assert len(err) == 1 and "not a video" in err[0] and "make.log" in err[0]
    assert not (out / "bundle").exists()


def test_fewer_than_30_frames(tmp_path, capsys):
    clip = _clip(tmp_path / "short.mp4", seconds=4, fps=5)     # 20 frames
    out = tmp_path / "d"
    assert cli.make(_args(clip, out)) == 2
    err = capsys.readouterr().err
    assert "fewer than 30 frames kept (20)" in err and err.strip().splitlines()[-1].startswith("afterframe: fewer")
    assert not (out / "frames").exists() and not (out / "bundle").exists()


def test_cameras_not_found(tmp_path, monkeypatch, capsys):
    from afterframe.ingest import video as V
    clip = _clip(tmp_path / "ok.mp4", seconds=6, fps=10)
    out = tmp_path / "d"
    monkeypatch.setattr(V, "prepare_frames", lambda *a, **k: {"registered": 0, "frames_given": 60})
    assert cli.make(_args(clip, out)) == 2
    err = capsys.readouterr().err
    assert "0 of 60 frames placed" in err and "make.log" in err
    assert not (out / "prepared").exists() and not (out / "bundle").exists()
    assert json.loads((out / "make.json").read_text())["stages"]["cameras"]["outcome"] == "failed"


def test_no_wait_prints_id_and_resume(tmp_path, monkeypatch, capsys):
    clip = _clip(tmp_path / "c.mp4")
    out = tmp_path / "d"
    sub = []
    monkeypatch.setattr(cli, "stage_model_cameras", lambda a, o, r, k: {"a1_cameras": "stub", "a1_frames_placed": 40})
    monkeypatch.setattr(cli, "queue_submit", lambda name, cmd, priority, timeout: sub.append((name, cmd, priority, timeout)) or "JOB123")
    monkeypatch.setattr(cli, "queue_state", lambda jid: ("pending", {}))
    (out / "model" / "sfm").mkdir(parents=True)
    (out / "model" / "sfm" / "sfm.json").write_text("{}")
    st = _fake_stages([])
    assert cli.make(_args(clip, out, stage="model", no_wait=True, priority="normal", steps=7000), st) == 0
    text = capsys.readouterr().out
    assert "JOB123" in text and "--out" in text and "--no-wait" in text and len(sub) == 1
    assert "--steps" in sub[0][1] and "7000" in sub[0][1]
    # resume while the job is still pending does not submit a second one
    assert cli.make(_args(clip, out, stage="model", no_wait=True, steps=7000), st) == 0
    assert len(sub) == 1


def test_gpu_job_failure_is_a_sentence(tmp_path, monkeypatch, capsys):
    clip = _clip(tmp_path / "c.mp4")
    out = tmp_path / "d"
    monkeypatch.setattr(cli, "stage_model_cameras", lambda a, o, r, k: {"a1_cameras": "stub"})
    monkeypatch.setattr(cli, "queue_submit", lambda *a, **k: "J9")
    monkeypatch.setattr(cli, "queue_state", lambda jid: ("failed", {"exit_code": 1}))
    monkeypatch.setattr(cli, "log_tail", lambda jid, n=5: "CUDA out of memory")
    (out / "model" / "sfm").mkdir(parents=True)
    (out / "model" / "sfm" / "sfm.json").write_text("{}")
    assert cli.make(_args(clip, out, stage="model"), _fake_stages([])) == 2
    err = capsys.readouterr().err
    assert "J9" in err and "CUDA out of memory" in err and not (out / "bundle").exists()
