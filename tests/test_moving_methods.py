import builtins
import re

import numpy as np
import pytest

from afterframe.moving import masks as MK
from afterframe.moving import score as S
from afterframe.moving.scenes import SCENES, EvalReader, MethodReader, TestFrameRefused, folder

@pytest.fixture(autouse=True)
def _cpu_only(monkeypatch):
    # all GPU work goes through the queue: tests score on the CPU
    import torch
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)


HAVE = all(folder(n).exists() for n in SCENES)


def _case():
    rng = np.random.default_rng(0)
    gt = rng.random((40, 40, 3), dtype=np.float32)
    cov = np.ones((40, 40), bool)
    cov[:, :8] = False
    mv = np.zeros((40, 40), bool)
    mv[10:20, 10:20] = True
    return gt, cov, mv, np.array([0.5, 0.4, 0.3], np.float32)


def test_scorer_known_answers():
    gt, cov, mv, mean = _case()
    none = np.zeros(cov.shape, bool)
    real = S.score_pred(gt, gt, cov, mv, none)
    assert real["all"]["psnr"] == 60.0 and real["moving"]["psnr"] == 60.0  # a perfect method scores the cap
    other = np.roll(gt, 7, axis=1)
    assert S.score_pred(other, gt, cov, mv, none)["all"]["psnr"] < 15  # a different picture scores far lower
    floor = np.broadcast_to(mean, gt.shape).copy()
    allholes = floor.copy()
    a = S.score_pred(allholes, gt, cov, mv, np.ones(cov.shape, bool))
    b = S.score_pred(floor, gt, cov, mv, none)
    assert a["hole_share"] == 1.0 and b["hole_share"] == 0.0
    for k in S.MASKS:
        assert a[k]["psnr"] == b[k]["psnr"]  # all holes == the mean-colour floor exactly
    assert a["all"]["n_pixels"] == int(cov.sum()) and a["moving"]["n_pixels"] + a["still"]["n_pixels"] == a["all"]["n_pixels"]


def test_scores_ignore_pixels_outside_counted():
    gt, cov, mv, _ = _case()
    bad = gt.copy()
    bad[:, :8] = 1 - bad[:, :8]  # wrong only where nothing counts
    assert S.score_pred(bad, gt, cov, mv, np.zeros(cov.shape, bool))["all"]["psnr"] == 60.0


def test_registry_does_not_list_moving_scenes():
    from afterframe.ingest import registry
    names = set()
    for kw in ({}, {"set": "DEV"}, {"set": "VAL"}, {"usable_only": True}):
        try:
            names |= {getattr(s, "name", s) for s in registry.scenes(**kw)}
        except TypeError:
            pass
    assert names and not names & set(SCENES)


@pytest.mark.skipif(not HAVE, reason="moving scenes not on disk")
def test_method_reader_refuses_test_frames_and_opens_none():
    rd = MethodReader("paper-windmill")
    ev = EvalReader("paper-windmill")
    tname = ev.scene.test[0]
    for call in (rd.image, rd.depth, rd.covisible, rd.frame):
        with pytest.raises(TestFrameRefused):
            call(tname)
    # run both methods with every file open recorded: nothing named like a fixed camera's file may be touched
    import PIL.Image
    opened = []
    real_open, real_pil, real_np = builtins.open, PIL.Image.open, np.load

    def rec_open(p, *a, **k):
        opened.append(str(p)); return real_open(p, *a, **k)

    def rec_pil(p, *a, **k):
        opened.append(str(p)); return real_pil(p, *a, **k)

    def rec_np(p, *a, **k):
        opened.append(str(p)); return real_np(p, *a, **k)

    from afterframe.moving.d0 import d0
    from afterframe.moving.nulls import n_time
    mean = np.array([0.5, 0.5, 0.5], np.float32)
    builtins.open, PIL.Image.open, np.load = rec_open, rec_pil, rec_np
    try:
        a, ha = n_time(rd, tname)
        b, hb = d0(rd, tname, mean)
        rd.train_mean_rgb(every=100)
    finally:
        builtins.open, PIL.Image.open, np.load = real_open, real_pil, real_np
    assert a.shape == b.shape and a.shape[2] == 3 and not ha.any()
    mine = [p for p in opened if "dycheck" in p]
    assert mine, "the hook saw nothing"
    assert not [p for p in mine if re.search(r"/[12]_\d{5}\.", p)], mine
    assert all(re.search(r"/0_\d{5}\.", p) for p in mine), mine


@pytest.mark.skipif(not HAVE, reason="moving scenes not on disk")
def test_pairing_on_real_scene_and_shift_caught():
    ev = EvalReader("paper-windmill")
    tf = ev.test_frames()[:40]
    ids = [ev.pair(f).time_id for f in tf]
    MK.check_pairing(ids, [f.time_id for f in tf])
    with pytest.raises(AssertionError):
        MK.check_pairing([i + 5 for i in ids], [f.time_id for f in tf])


@pytest.mark.skipif(not HAVE, reason="moving scenes not on disk")
def test_still_scene_uses_only_training_frames():
    from afterframe.moving.train_still import build_scene
    rd = MethodReader("paper-windmill")
    sc, files, info = build_scene(rd, every=50, max_pts=5000)
    assert len(files) == len(rd.train_names) and all(f.startswith("0_") for f in files)
    assert sc.points.shape[1] == 3 and info["n_points_used"] <= 5000 and sc.w2c.shape == (len(files), 4, 4)
