"""`make --fast` (2026-11-12): neighbour pairing for a video and one camera search. The defaults must not move."""
from afterframe import cli
from afterframe.poses.sfm import video_pairs


def test_video_pairs_known_answers():
    p = video_pairs(400)
    assert len(p) == 8918                                      # 7,790 neighbour pairs + 1,225 pairs among the 50 key frames - 97 that are both
    assert len(set(p)) == len(p) and all(i < j for i, j in p)
    s = set(p)
    assert (0, 1) in s and (0, 20) in s and (0, 21) not in s   # each frame with its next 20
    assert (0, 392) in s and (8, 16) in s                      # every pair among each 8th frame, however far apart
    assert (1, 393) not in s
    assert video_pairs(5) == [(i, j) for i in range(5) for j in range(i + 1, 5)]   # a short clip: every pair
    assert len(video_pairs(400)) < 400 * 399 // 2 / 8


def test_fast_changes_the_keys_and_the_default_keys_stay():
    base = {"clip_sha256": "x", "max_frames": 400, "seed": 0, "steps": 30000, "priority": "normal"}
    k0, k1 = cli.stage_keys(base), cli.stage_keys(base | {"fast": True})
    assert k0["frames"] == k1["frames"]                        # the same frames are picked
    assert all(k0[s] != k1[s] for s in ("cameras", "sfm", "model", "bundle"))
    assert cli.stage_keys(base | {"fast": False}) == k0        # off = exactly the old keys


def test_fast_reaches_the_training_job_and_skips_the_second_camera_search(tmp_path):
    assert "--fast" in cli.model_cmd(tmp_path, 100, 0, True) and "--fast" not in cli.model_cmd(tmp_path, 100, 0)
    (tmp_path / "prepared" / "images").mkdir(parents=True)
    for i in range(3):
        (tmp_path / "prepared" / "images" / f"frame_{i:05d}.jpg").write_bytes(b"")
    class A: fast = True; seed = 0
    info = cli.stage_model_cameras(A, tmp_path, None, {})
    assert info["a1_frames_placed"] == 3 and info["a1_sfm_seconds"] == 0.0 and "skipped" in info["a1_cameras"]
    assert not (tmp_path / "model").exists()                   # nothing was run or written


def test_fast_cameras_stage_asks_for_neighbour_pairs_and_the_global_mapper(tmp_path, monkeypatch):
    from afterframe.ingest import video as V
    seen = []
    def fake(frames, work, **kw):
        seen.append(kw)
        raise RuntimeError("stop here")                        # the stage reports a failed camera search; only the call matters
    monkeypatch.setattr(V, "prepare_frames", fake)
    (tmp_path / "frames").mkdir()
    for fast in (True, False):
        class A: seed = 0
        A.fast = fast
        try:
            cli.stage_cameras(A, tmp_path, None, {})
        except BaseException:
            pass
    assert seen[0]["pairing"] == "video" and seen[0]["mapper"] == "global" and seen[0]["num_threads"] == 16
    assert "pairing" not in seen[1] and "mapper" not in seen[1] and seen[1]["num_threads"] == 8   # default call unchanged


def test_thin_changes_the_model_key_and_trains_with_the_shape_limit(tmp_path, monkeypatch):
    base = {"clip_sha256": "x", "max_frames": 400, "seed": 0, "steps": 30000, "priority": "normal"}
    k0, k1 = cli.stage_keys(base), cli.stage_keys(base | {"thin": 1.0})
    assert k0["cameras"] == k1["cameras"] and k0["model"] != k1["model"]
    assert cli.stage_keys(base | {"thin": 0.0}) == k0          # off = exactly the old keys
    ran = []
    import afterframe.ingest.colmap_scene as cs
    class Scene: names = ["frame_00001.jpg", "frame_00002.jpg"]
    monkeypatch.setattr(cs, "load_colmap_scene", lambda *a, **k: Scene)
    monkeypatch.setattr(cli.subprocess, "run", lambda cmd, **k: ran.append(cmd))
    monkeypatch.setattr(cli, "wiring_check", lambda *a, **k: {"pass": True, "rows": []})
    class A: dir = str(tmp_path); fast = True; exposure = False; thin = 1.0; steps = 10; seed = 0
    assert cli.cmd_train(A) == 0
    cmd = ran[0]
    assert "afterframe.recon.train_a2" in cmd and cmd[cmd.index("--thin") + 1] == "1"
    assert cmd[cmd.index("--needle") + 1] == f"{cli.THIN_NEEDLE:g}"
    A.thin = 0.0; ran.clear()
    assert cli.cmd_train(A) == 0
    assert "afterframe.recon.train_gsplat" in ran[0] and "--needle" not in ran[0] and "--thin" not in ran[0]


def test_a_rerun_after_a_failed_bundle_job_submits_a_new_job(tmp_path, monkeypatch):
    import pytest
    class Rec:
        def __init__(self): self.d = {"bundle": {"key": "k", "job_id": "old", "outcome": "failed"}}
        def get(self, s): return self.d.get(s, {})
        def set(self, s, **kw): self.d.setdefault(s, {}).update(kw)
        def reset(self, s, **kw): self.d[s] = dict(kw)
    asked, sent = [], []
    monkeypatch.setattr(cli, "queue_state", lambda j: (asked.append(j), ("failed", {"exit_code": 1}))[1])
    monkeypatch.setattr(cli, "queue_submit", lambda name, cmd, **k: (sent.append(name), "new")[1])
    monkeypatch.setattr(cli, "wait_for_job", lambda j: ("failed", {"exit_code": 1}))
    monkeypatch.setattr(cli, "log_tail", lambda j: "x")
    class A: priority = "normal"; timeout = 60; no_wait = False
    rec = Rec()
    with pytest.raises(cli.MakeError) as e:
        cli.run_bundle_stage(A, tmp_path, rec, {"bundle": "k"})
    assert sent == [f"make_{tmp_path.name}_bundle"] and asked == []   # the old job was not asked again; a new one went out
    assert "new" in str(e.value) and rec.get("bundle")["job_id"] == "new"
