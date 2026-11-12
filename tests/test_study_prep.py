"""Step 55: prepare ONE place by one command (afterframe/study/prep.py). CPU only, made-up data only: no real scene is opened.
K1 clip  K2 refusal  K3 questions before make  K4 failing make  K5 recognition  K6 truth stays private  K7 resume  K8 manifest."""
import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np
import pytest

from afterframe.study import manifest as M
from afterframe.study import prep as P


# ---------------------------------------------------------------------------------------------- made-up data
def frame_img(k, w=64, h=48):
    im = np.zeros((h, w, 3), np.uint8)
    im[:] = ((k * 7) % 200 + 20, (k * 13) % 200 + 20, (k * 29) % 200 + 20)
    im[:, (k * 3) % w:(k * 3) % w + 6] = 255
    return im


def fake_scene(tmp, name="aloe", n_a=40, n_b=16, masks=True, seed=0):
    d = Path(tmp) / f"src_{name}"
    d.mkdir(parents=True, exist_ok=True)
    fa, pb = [], {}
    for k in range(n_a):
        p = d / f"frame_{k + 1:05d}.png"
        cv2.imwrite(str(p), frame_img(k))
        fa.append(p)
    c2w = {}
    for i in range(n_b):
        n = f"frame_1_{i + 1:05d}.png"
        p = d / n
        cv2.imwrite(str(p), frame_img(200 + i))
        pb[n] = p
        a = i * 0.45
        m = np.eye(4)
        m[:3, :3] = [[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]]
        m[:3, 3] = [3 * np.cos(a) + 0.1 * name.__hash__() % 1, 0.05 * i, 3 * np.sin(a)]
        c2w[n] = m
    md, note = None, "no masks"
    if masks:
        md = d / "masks"
        md.mkdir(exist_ok=True)
        for i, n in enumerate(sorted(pb)):
            frac = 0.9 if i < 6 else 0.1 if i < 12 else 0.5
            obs = np.zeros(100, bool)
            obs[:int(frac * 100)] = True
            np.savez(md / f"{Path(n).stem}.npz", observed=obs.reshape(10, 10), novelty_deg=np.zeros((10, 10)),
                     unknown=np.zeros((10, 10), bool))
        note = ""
    return P.Scene(name, fa, pb, c2w, md, note)


def fake_make(clip, mdir, o):
    """Stands in for `afterframe make`: a finished make folder of a made-up model."""
    import torch
    from afterframe.export import budget
    mdir = Path(mdir)
    (mdir / "model" / "model").mkdir(parents=True, exist_ok=True)
    (mdir / "bundle").mkdir(exist_ok=True)
    torch.save({"splats": budget.made_up_model(800)}, mdir / "model" / "model" / "ckpt.pt")
    c2w = np.eye(4).tolist()
    (mdir / "bundle" / "scene.json").write_text(json.dumps(
        {"splats": 500, "cameras": [{"c2w": c2w}], "K": [[50, 0, 32], [0, 50, 24], [0, 0, 1]], "image": {"width": 64, "height": 48}}))
    (mdir / "make.json").write_text(json.dumps({"tool_commit": "fake", "stages": {
        "model": {"outcome": "done", "peak_vram_gib": 1.25, "job_id": "J1"}, "bundle": {"outcome": "done", "splats_in_bundle": 500}}}))
    return 0


def no_make(clip, mdir, o):
    raise AssertionError("make must not run")


def ffmpeg_frame(clip, n, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-vf", f"select=eq(n\\,{n})", "-vframes", "1", str(out)], check=True)
    return cv2.imread(str(out))


def prepare(tmp, name="aloe", out=None, seed=3, **kw):
    sc = fake_scene(tmp, name, **{k: kw.pop(k) for k in ("n_a", "n_b", "masks") if k in kw})
    out = out or Path(tmp) / f"out_{name}"
    kw.setdefault("make_runner", fake_make)
    kw.setdefault("viewer_public", Path(tmp) / "vp")
    return P.prepare(sc, seed, out, **kw), Path(out)


# ---------------------------------------------------------------------------------------------- K1
def test_k1_clip_ten_per_second_in_file_order(tmp_path):
    frames = []
    for k in range(100):
        p = tmp_path / f"f{k:03d}.png"
        cv2.imwrite(str(p), frame_img(k))
        frames.append(p)
    out = tmp_path / "clip.webm"
    facts = P.make_clip(frames, out)
    assert facts["frames_in"] == 100 and facts["frames_out"] == 100
    assert abs(facts["duration_s"] - 10.0) <= 0.1
    for k in (5, 95):
        got = ffmpeg_frame(out, k, tmp_path / f"d{k}.png")
        assert np.abs(got.astype(float) - cv2.imread(str(frames[k])).astype(float)).mean() < 6


# ---------------------------------------------------------------------------------------------- K2
@pytest.mark.parametrize("name", ["eth3d/kicker", "nonexistent_scene", "Garden", "../aloe"])
def test_k2_refused_before_any_file_is_opened(tmp_path, monkeypatch, name):
    from afterframe.ingest import colmap_scene, registry
    out = tmp_path / "o"
    monkeypatch.setattr(colmap_scene, "load_colmap_scene", lambda *a, **k: pytest.fail("a scene file was opened"))
    if "/" in name or ".." in name:
        monkeypatch.setattr(registry, "row", lambda *a, **k: pytest.fail("a qualified name reached the registry"))
    with pytest.raises(SystemExit) as e:
        P.main(["place", "--scene", name, "--seed", "1", "--out", str(out)])
    assert e.value.code == 2
    assert not out.exists()


def test_k2_test_pool_name_refused(tmp_path):
    from afterframe.ingest import registry
    pool = sorted(n for n in registry.POOL if "/" not in n)
    if not pool:
        pytest.skip("no bare pool name")
    with pytest.raises(SystemExit) as e:
        P.main(["place", "--scene", pool[0], "--seed", "1", "--out", str(tmp_path / "o")])
    assert e.value.code == 2 and not (tmp_path / "o").exists()


# ---------------------------------------------------------------------------------------------- K3
def test_k3_questions_before_make(tmp_path, monkeypatch):
    from afterframe.study import questions
    monkeypatch.setattr(questions, "generate", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("no questions")))
    with pytest.raises(RuntimeError):
        prepare(tmp_path, make_runner=no_make)          # make never starts when the questions failed
    assert not (tmp_path / "out_aloe" / "make").exists()
    with pytest.raises(SystemExit) as e:
        P._require_questions(tmp_path / "nowhere")
    assert e.value.code == 2


def test_k3_times_recorded_questions_first(tmp_path):
    d, out = prepare(tmp_path)
    s = d["stages"]
    assert s["questions"]["ended"] <= s["make"]["started"]
    assert (out / "private" / "questions.json").exists()


# ---------------------------------------------------------------------------------------------- K4
def test_k4_failing_make_keeps_the_place(tmp_path):
    sc = fake_scene(tmp_path, "aloe", n_a=3)
    out = tmp_path / "out"
    d = P.prepare(sc, 3, out, steps=7000, viewer_public=tmp_path / "vp")       # the REAL make, on a 3-frame clip
    assert d["stages"]["make"]["outcome"] == "nothing_to_show" and d["stages"]["make"]["make_exit"] != 0
    e = json.loads((out / "private" / "place_entry.json").read_text())
    assert e["nothing_to_show"] == ["A", "X"]
    q = json.loads((out / "private" / "questions.json").read_text())
    assert len(q["questions"]) >= 8
    assert d["stages"]["x"]["outcome"] == "nothing_to_show"
    assert d["outcome"].startswith("nothing_to_show")


# ---------------------------------------------------------------------------------------------- K5
def masks_for(tmp, fr_list, unknown_half=False):
    md = Path(tmp) / "m"
    md.mkdir(parents=True, exist_ok=True)
    for n, frac in fr_list:
        valid = np.ones(100, bool)
        if unknown_half:
            valid[50:] = False
        obs = np.zeros(100, bool)
        nv = int(valid.sum())
        obs[:int(frac * nv)] = True
        np.savez(md / f"{Path(n).stem}.npz", observed=obs.reshape(10, 10), novelty_deg=np.zeros((10, 10)), unknown=~valid.reshape(10, 10))
    return md


def test_k5_recognition_rule(tmp_path):
    spec = [(f"a{i}.png", 0.85) for i in range(3)] + [(f"b{i}.png", 0.50) for i in range(3)] + [(f"c{i}.png", 0.15) for i in range(3)]
    md = masks_for(tmp_path, spec)
    film, never, note = P.recognition_sets({n: None for n, _ in spec}, md)
    assert film == ["a0.png", "a1.png", "a2.png"] and never == ["c0.png", "c1.png", "c2.png"]      # 50 % photos unused
    md2 = masks_for(tmp_path / "x", spec[:2] + spec[3:])                                              # only 2 filmed
    (tmp_path / "x").mkdir(exist_ok=True)
    film, never, note = P.recognition_sets({n: None for n, _ in spec[:2] + spec[3:]}, md2)
    assert film == [] and never == [] and "fewer than 3 photos of a kind" in note
    film, never, note2 = P.recognition_sets({"a.png": None}, None, "no masks folder here")
    assert film == [] and "no masks folder here" in note2 and note2 != note
    md3 = masks_for(tmp_path / "y", spec, unknown_half=True)                    # the share is over pixels WITH reference depth
    film, never, _ = P.recognition_sets({n: None for n, _ in spec}, md3)
    assert len(film) == 3 and len(never) == 3


# ---------------------------------------------------------------------------------------------- K6
def truth_strings(q):
    out = set()
    for x in q["questions"]:
        t = x["truth"]
        if isinstance(t, float):
            out.add(repr(t))
            out.add(f"{t:.4f}"[:7])
        elif isinstance(t, dict) and "xyz" in t:
            out.add(repr(t["xyz"][0][0]))
    return {s for s in out if len(s) >= 5}


def test_k6_truth_only_in_private(tmp_path):
    d, out = prepare(tmp_path)
    q = json.loads((out / "private" / "questions.json").read_text())
    truths = truth_strings(q)
    assert len(truths) >= 3
    cams = json.loads((out / "private" / "cameras.json").read_text())
    truths.add(repr(cams["c2w"][1][0][3]))
    seen = 0
    for f in out.rglob("*"):
        if f.is_file() and "private" not in f.relative_to(out).parts:
            seen += 1
            blob = f.read_bytes().decode("latin-1")
            for t in truths:
                assert t not in blob, f"truth value {t} found in {f.relative_to(out)}"
    assert seen >= 5


# ---------------------------------------------------------------------------------------------- K7
def test_k7_same_command_twice(tmp_path, capsys):
    d1, out = prepare(tmp_path)
    e1 = (out / "private" / "place_entry.json").read_bytes()
    capsys.readouterr()
    sc = fake_scene(tmp_path, "aloe")
    d2 = P.prepare(sc, 3, out, make_runner=no_make, viewer_public=tmp_path / "vp")
    said = capsys.readouterr().out
    for st in P.STAGES:
        assert f"{st}: already done" in said, st
    assert (out / "private" / "place_entry.json").read_bytes() == e1
    assert d2["stages"]["clip"]["clip_sha256"] == d1["stages"]["clip"]["clip_sha256"]


# ---------------------------------------------------------------------------------------------- K8
def test_k8_manifest_two_places_and_seed(tmp_path):
    dirs = [prepare(tmp_path, n, seed=5)[1] for n in ("aloe", "art")]
    m5 = tmp_path / "man5" / "manifest.json"
    r = P.build_manifest(dirs, 5, m5)
    man = M.load(m5)
    assert len(man["places"]) == 2 and man["arms"] == ["V", "X", "A"]
    assert r["assignment"] is None                       # 2 places: design.assign refuses; recorded, not hidden
    ids = [p["id"] for p in man["places"]]
    byid = {p["id"]: p for p in man["places"]}
    assert byid[ids[0]]["other_photos_dir"] != byid[ids[1]]["other_photos_dir"]      # the next place's photos, the last wraps
    assert all(len(p["recognition"]["other_place"]) > 0 for p in man["places"])
    assert byid[ids[0]]["explore"]["V"].startswith("/players/v.html?src=/clips/")


def test_k8_assignment_changes_with_seed(tmp_path):
    dirs = [prepare(tmp_path, f"s{i}", seed=5, n_a=12, n_b=14)[1] for i in range(12)]
    a = P.build_manifest(dirs, 5, tmp_path / "m5" / "manifest.json")["assignment"]
    b = P.build_manifest(dirs, 6, tmp_path / "m6" / "manifest.json")["assignment"]
    assert a and b and {r["arm"] for r in a} == {"V", "X", "A"}
    assert [(r["place"], r["arm"]) for r in a] != [(r["place"], r["arm"]) for r in b]
    assert [r["place"] for r in a] and len({r["place"] for r in a}) == 12
