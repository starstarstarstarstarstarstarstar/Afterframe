"""Step 20: the Tanks and Temples reader on a tiny synthetic COLMAP model (2 of 10 images unregistered), the 95% gate,
the registry rows, and the VAL result writer."""
import json

import cv2
import numpy as np
import pycolmap
import pytest

from afterframe.ingest import registry, tnt_scene


def _make(tmp_path, n=10, n_reg=8):
    src = tmp_path / "src" / "Toy"
    (src / "Toy").mkdir(parents=True)
    for i in range(n):
        cv2.imwrite(str(src / "Toy" / f"{i + 1:06d}.jpg"), np.full((60, 80, 3), 90, np.uint8))
    reg = tmp_path / "reg"
    td = tmp_path / "txt"
    td.mkdir()
    (td / "cameras.txt").write_text("1 OPENCV 80 60 70.0 71.0 40.0 30.0 -0.01 0.002 0.0003 -0.0004\n")
    rows = []
    for i in range(n_reg):
        rows.append(f"{i + 1} 1 0 0 0 {0.1 * i} 0 0 1 {i + 1:06d}.jpg\n\n")
    (td / "images.txt").write_text("".join(rows))
    (td / "points3D.txt").write_text("1 0 0 5 10 20 30 0\n")
    rec = pycolmap.Reconstruction(str(td))
    (reg / "sparse" / "0").mkdir(parents=True)
    rec.write_binary(str(reg / "sparse" / "0"))
    return src, reg


def test_reader_leaves_out_unregistered_and_counts(tmp_path):
    src, reg = _make(tmp_path)
    raw = tnt_scene.load_tnt("Toy", src, reg)
    assert len(raw.names) == 8 and raw.names[0] == "000001.jpg"
    r = raw.notes["registration"]
    assert (r["images_given"], r["images_registered"], r["unregistered_left_out"]) == (10, 8, 2)
    assert r["gate_95"] is False                      # 80%
    c = raw.cameras[0]
    assert c["model"] == "OPENCV" and c["dist"] == pytest.approx([-0.01, 0.002, 0.0003, -0.0004]) and c["fx"] == 70.0
    assert raw.w2c.shape == (8, 4, 4) and len(raw.points) == 1
    assert tnt_scene.registration_observations("Toy", raw, reg)  # the call works on the model


def test_gate_passes_at_full_registration(tmp_path):
    src, reg = _make(tmp_path, n=10, n_reg=10)
    raw = tnt_scene.load_tnt("Toy", src, reg)
    assert raw.notes["registration"]["gate_95"] is True and len(raw.names) == 10


def test_registry_rows_and_usable_from_records(tmp_path, monkeypatch):
    for n in ("Barn", "Church"):
        assert registry.row(n)["poses"] == "evaluator registration"
    assert registry.row("Caterpillar")["poses"] is None and registry.row("Caterpillar")["usable"] is False
    monkeypatch.setattr(registry, "SFM_ALL", tmp_path / "sfm")
    monkeypatch.setattr(registry, "INGEST", tmp_path / "ing")
    assert registry.row("Barn")["usable"] is False                       # nothing run
    (tmp_path / "sfm" / "Barn").mkdir(parents=True)
    (tmp_path / "ing" / "Barn").mkdir(parents=True)
    (tmp_path / "sfm" / "Barn" / "gate.json").write_text(json.dumps({"gate_95": False}))
    (tmp_path / "ing" / "Barn" / "checks.json").write_text(json.dumps({"usable": True}))
    r = registry.row("Barn")
    assert r["usable"] is False and "gate" in r["usable_note"]           # checks pass but the 95% gate fails: out
    (tmp_path / "sfm" / "Barn" / "gate.json").write_text(json.dumps({"gate_95": True}))
    assert registry.row("Barn")["usable"] is True and "Barn" in registry.scenes(usable_only=True)
    (tmp_path / "ing" / "Barn" / "checks.json").write_text(json.dumps({"usable": False}))
    assert registry.row("Barn")["usable"] is False


def test_pool_name_still_refused():
    with pytest.raises(ValueError, match="TEST pool"):
        registry.row("Ignatius")


def test_result_writer_accepts_only_pass_fail_lines(tmp_path):
    p = tmp_path / "result.txt"
    tnt_scene.write_result(p, ["registration_gate PASS", "check_reload FAIL", "USABLE no"])
    assert p.read_text().splitlines()[-1] == "USABLE no"
    q = tmp_path / "bad.txt"
    for bad in (["registration_gate PASS 412", "USABLE yes"], ["registration_gate 97.3%", "USABLE yes"],
                ["check_reload PASS", "USABLE yes 3"], ["check1 PASS", "USABLE yes"], ["registration_gate PASS (412/507)", "USABLE yes"],
                ["registration_gate PASS"]):
        with pytest.raises(ValueError, match="refused"):
            tnt_scene.write_result(q, bad)
        assert not q.exists()
