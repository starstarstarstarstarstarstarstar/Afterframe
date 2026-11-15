"""tools/rvv_baseline.sh: one interpreter spelling (PY resolved by directory) and the --share cache of the method-independent
stages. CPU only: PY is a stub that writes deterministic outputs from its inputs and logs every call."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "rvv_baseline.sh"

STUB = r'''
import hashlib, json, os, sys
from pathlib import Path
argv0, mod, cmd, rest = sys.argv[1], sys.argv[3], sys.argv[4], sys.argv[5:]
with open(os.environ["STUB_LOG"], "a") as f:
    f.write(json.dumps([argv0, mod, cmd] + rest) + "\n")
a = {rest[i][2:]: rest[i + 1] for i in range(0, len(rest) - 1) if rest[i].startswith("--") and not rest[i + 1].startswith("--")}
h = lambda *x: hashlib.sha256("|".join(x).encode()).hexdigest()
fh = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
tree = lambda d: h(*[fh(p) for p in sorted(Path(d).rglob("*")) if p.is_file()])
out = Path(a["out"])
out.mkdir(parents=True, exist_ok=True)
if cmd == "refdepth":
    (out / "frame_a.npy").write_text(h(tree(a["scene"]), tree(a["run"])))
    (out / "meta.json").write_text(json.dumps({"scene": str(Path(a["scene"]).resolve()), "run": a["run"]}))
elif cmd == "masks":
    dep = (Path(a["depth"]) / "frame_a.npy").read_text()
    for v in Path(a["test"]).read_text().split():
        (out / (Path(v).stem + ".npz")).write_text(h(dep, v))
    (out / "summary.json").write_text(json.dumps({"views": Path(a["test"]).read_text().split()}))
elif cmd == "score":
    (out / "views.json").write_text(h(tree(a["masks"]), *[x for x in rest if x.startswith("stock")]))
elif cmd == "census":
    (out / "census.json").write_text(json.dumps({"depth": str(Path(a["depth"]).resolve()), "frames": fh(a["frames"])}))
    (out / "descriptors.json").write_text(json.dumps({"dep": (Path(a["depth"]) / "frame_a.npy").read_text()}))
elif cmd == "geometry":
    (out / f"geometry_s{a['seed']}.npz").write_text(h(tree(a["ckpt"]), a["seed"], (Path(a["depth"]) / "frame_a.npy").read_text()))
    (out / f"geometry_s{a['seed']}.json").write_text(json.dumps({"depth": str(Path(a["depth"]).resolve()), "ckpt": str(Path(a["ckpt"]).resolve())}))
'''


@pytest.fixture
def rig(tmp_path):
    (tmp_path / "bin").mkdir()
    (tmp_path / "stub.py").write_text(STUB)
    py = tmp_path / "bin" / "python"
    py.write_text(f'#!/bin/bash\nexec /usr/bin/python3 -I {tmp_path / "stub.py"} "$0" "$@"\n')
    py.chmod(0o755)
    F = tmp_path / "scenes" / "leaveX"
    (F / "lists").mkdir(parents=True)
    (F / "sparse" / "0").mkdir(parents=True)
    (F / "sparse" / "0" / "images.bin").write_bytes(b"cams")
    for k, v in {"train": "frame_00001.png\n", "on": "frame_00002.png\n", "gap": "frame_00004.png\nframe_00006.png\n",
                 "off": "frame_00021.png\nframe_00023.png\nframe_00025.png\n"}.items():
        (F / "lists" / f"{k}.txt").write_text(v)
    (F / "lists" / "test.txt").write_text("".join((F / "lists" / f"{k}.txt").read_text() for k in ("on", "gap", "off")))
    ref = tmp_path / "ref"
    ref.mkdir()
    (ref / "ckpt.pt").write_bytes(b"weights")
    (ref / "config.json").write_text("{}")
    (tmp_path / "frames.json").write_text("{}")
    (tmp_path / "inputs.json").write_text("{}")
    env = dict(os.environ, PY=str(py), REF=str(ref), FRAMES=str(tmp_path / "frames.json"), SCENES=str(tmp_path / "scenes"),
               INPUTS=str(tmp_path / "inputs.json"), STUB_LOG=str(tmp_path / "calls.log"))
    env.pop("RVV_SHARE", None)
    return tmp_path, env


def run(script, rig, out, *extra, env=None, ok=True):
    tmp, base = rig
    p = subprocess.run(["bash", str(script), str(out), "leaveX", "stock=runs/x", "--n1", "stock", *extra], env=dict(base, **(env or {})),
                       capture_output=True, text=True)
    if ok:
        assert p.returncode == 0, p.stderr
    return p


def calls(rig):
    p = rig[0] / "calls.log"
    rows = [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []
    p.unlink(missing_ok=True)
    return rows


def snapshot(root):
    """relative path -> bytes (the OUT path itself written as OUT), links followed; timing.tsv (wall-clock times) and logs/ left out."""
    root, snap = Path(root), {}
    for d, _, fs in os.walk(root, followlinks=True):
        for f in fs:
            p = Path(d) / f
            rel = p.relative_to(root)
            if f != "timing.tsv" and "logs" not in rel.parts:
                snap[str(rel)] = p.read_bytes().replace(str(root).encode(), b"OUT")
    return snap


BASE_COMMIT = "ff58e0b"            # the script before --share / SCORE_JOBS / REUSE_NULLS (never HEAD: HEAD is the script under test)


def test_share_off_gives_the_outputs_and_calls_of_the_script_before(rig):
    """Flags off: the same files, .ok signatures and stage commands as the script at ff58e0b (red if a default changed)."""
    tmp, _ = rig
    head = tmp / "head" / "tools"
    head.mkdir(parents=True)
    before = subprocess.check_output(["git", "-C", str(ROOT), "show", f"{BASE_COMMIT}:tools/rvv_baseline.sh"], text=True)
    assert before != SCRIPT.read_text(), "the reference is the script under test"
    (head / "rvv_baseline.sh").write_text(before)
    run(head / "rvv_baseline.sh", rig, tmp / "o_head")
    c_head = calls(rig)
    run(SCRIPT, rig, tmp / "o_new")
    c_new = calls(rig)
    assert snapshot(tmp / "o_head") == snapshot(tmp / "o_new") and len(snapshot(tmp / "o_new")) > 10
    norm = lambda cs, o: [[x.replace(str(tmp / o), "OUT") for x in c] for c in cs]
    assert norm(c_head, "o_head") == norm(c_new, "o_new") and len(c_new) == 6
    assert not any(p.is_symlink() for p in (tmp / "o_new").rglob("*"))


def test_py_is_resolved_by_directory_keeping_its_name(rig):
    tmp, env = rig
    (tmp / "real").mkdir()
    shutil.move(str(tmp / "bin" / "python"), tmp / "real" / "python3.11")
    (tmp / "bin" / "python").symlink_to(tmp / "real" / "python3.11")           # like .venv/bin/python -> /usr/bin/python3.11
    (tmp / "wt").mkdir()
    (tmp / "wt" / "venvlink").symlink_to(tmp / "bin")                           # like a worktree's .venv link
    run(SCRIPT, rig, tmp / "o", "--only", "refdepth", env={"PY": str(tmp / "wt" / "venvlink" / "python")})
    assert [c[0] for c in calls(rig)] == [str(tmp / "bin" / "python")]


def test_share_hit_links_or_copies_byte_identical_outputs_and_skips_the_stages(rig):
    tmp, _ = rig
    run(SCRIPT, rig, tmp / "o1", "--share", str(tmp / "share"))
    assert [c[2] for c in calls(rig)] == ["refdepth", "masks", "score", "census", "geometry", "geometry"]
    run(SCRIPT, rig, tmp / "o2", env={"RVV_SHARE": str(tmp / "share")})
    assert [c[2] for c in calls(rig)] == ["score"]                              # every method-independent stage came from the share
    s1, s2 = snapshot(tmp / "o1"), snapshot(tmp / "o2")
    assert s1 == s2 and any(k.startswith("geometry/leaveX/census.json") for k in s2)
    for o in ("o1", "o2"):
        assert (tmp / o / "leaveX" / "refdepth").is_symlink() and (tmp / o / "leaveX" / "masks").is_symlink()
        assert str(tmp / "share") in json.loads((tmp / o / "geometry" / "leaveX" / "census.json").read_text())["depth"]
    timing = (tmp / "o2" / "leaveX" / "timing.tsv").read_text()
    assert sum(r.split("\t")[2] == "shared" for r in timing.splitlines()) == 5
    for e in (tmp / "share").glob("*/*"):
        assert str(tmp / "o1") not in (e / "xsig").read_text()                  # a signature never names OUT
    run(SCRIPT, rig, tmp / "o2", env={"RVV_SHARE": str(tmp / "share")})         # rerun in place: skipped as before
    assert calls(rig) == []


def test_share_never_reuses_on_a_content_change(rig):
    tmp, _ = rig
    run(SCRIPT, rig, tmp / "o1", "--share", str(tmp / "share"))
    calls(rig)
    (tmp / "frames.json").write_text('{"t": 1}')                               # same path, other content: census + geometry miss
    run(SCRIPT, rig, tmp / "o2", "--share", str(tmp / "share"))
    assert [c[2] for c in calls(rig)] == ["score", "census", "geometry", "geometry"]
    (tmp / "ref" / "ckpt.pt").write_bytes(b"other weights")                    # same path, other weights: everything downstream misses
    run(SCRIPT, rig, tmp / "o3", "--share", str(tmp / "share"))
    assert [c[2] for c in calls(rig)] == ["refdepth", "masks", "score", "census", "geometry", "geometry"]
    assert (tmp / "o3" / "leaveX" / "masks" / "frame_00002.npz").read_text() != (tmp / "o1" / "leaveX" / "masks" / "frame_00002.npz").read_text()
    (tmp / "scenes" / "leaveX" / "sparse" / "0" / "images.bin").write_bytes(b"other cams")
    run(SCRIPT, rig, tmp / "o4", "--share", str(tmp / "share"), "--every", "2")  # other scene content and other views
    assert [c[2] for c in calls(rig)] == ["refdepth", "masks", "score", "census", "geometry", "geometry"]


def test_share_refuses_a_tampered_entry(rig):
    tmp, _ = rig
    run(SCRIPT, rig, tmp / "o1", "--share", str(tmp / "share"))
    calls(rig)
    (next((tmp / "share" / "refdepth").glob("*")) / "files" / "frame_a.npy").write_text("tampered")
    p = run(SCRIPT, rig, tmp / "o2", "--share", str(tmp / "share"), ok=False)
    assert p.returncode == 6 and "MANIFEST" in p.stderr and calls(rig) == []


def test_score_flags_are_off_by_default_and_signed_when_set(rig):
    tmp, _ = rig
    run(SCRIPT, rig, tmp / "o1", "--only", "refdepth,masks,score")
    sc = [c for c in calls(rig) if c[2] == "score"][0]
    assert "--jobs" not in sc and "--reuse-nulls" not in sc
    assert "jobs=" not in (tmp / "o1" / "leaveX" / "score" / ".ok_score").read_text()
    run(SCRIPT, rig, tmp / "o2", "--only", "refdepth,masks,score", env={"SCORE_JOBS": "2", "REUSE_NULLS": str(tmp / "o1" / "leaveX" / "score")})
    sc = [c for c in calls(rig) if c[2] == "score"][0]
    assert sc[sc.index("--jobs") + 1] == "2" and sc[sc.index("--reuse-nulls") + 1] == str(tmp / "o1" / "leaveX" / "score")
    assert "jobs=2 reuse_nulls=" in (tmp / "o2" / "leaveX" / "score" / ".ok_score").read_text()



def test_share_misses_when_the_interpreter_or_its_packages_change(rig):
    """The xsig holds the interpreter's content (fix 6 of the review): the resolved binary, every installed package's RECORD and
    gsplat's JIT build. Before, it held only the path py=$PY, and a rebuilt gsplat or another package version hit the share."""
    tmp, env = rig
    rec = tmp / "lib" / "python3.11" / "site-packages" / "pkg-1.0.dist-info" / "RECORD"
    rec.parent.mkdir(parents=True)
    rec.write_text("pkg/__init__.py,sha256=aaa,1\n")
    so = tmp / "ext" / "py311_cu130" / "gsplat_cuda" / "gsplat_cuda.so"
    so.parent.mkdir(parents=True)
    so.write_bytes(b"kernels v1")
    e = {"TORCH_EXTENSIONS_DIR": str(tmp / "ext")}
    run(SCRIPT, rig, tmp / "o1", "--share", str(tmp / "share"), env=e)
    calls(rig)
    run(SCRIPT, rig, tmp / "o2", "--share", str(tmp / "share"), env=e)
    assert [c[2] for c in calls(rig)] == ["score"]                              # nothing changed: a hit
    for i, change in enumerate((lambda: rec.write_text("pkg/__init__.py,sha256=bbb,1\n"),     # another package version
                                lambda: so.write_bytes(b"kernels v2"),                         # gsplat rebuilt
                                lambda: (tmp / "bin" / "python").write_text((tmp / "bin" / "python").read_text() + "# other build\n"))):
        change()
        run(SCRIPT, rig, tmp / f"m{i}", "--share", str(tmp / "share"), env=e)
        assert [c[2] for c in calls(rig)] == ["refdepth", "masks", "score", "census", "geometry", "geometry"], i
