"""Step 52g: fetch_partial_zip has no command line; scene folders of an unknown layout are found by name; the 360-extra recipe.
Every archive here is made up under tmp_path. No network: a URL is a string."""
import importlib.util
import json
import random
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
FD_PATH = ROOT / "tools" / "fetch_data.py"
spec = importlib.util.spec_from_file_location("fetch_data_x", FD_PATH)
fd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fd)
pz = fd._load_pz()
M = pz.Member
LINE = ("REFUSED: fetch_partial_zip has no command line: use tools/fetch_data.py DATASET SCENE [SCENE ...], "
        "which checks every scene's role first")


def members(*names):
    return [M(n, 0, 0, 0, 0, n.endswith("/")) for n in names]


def make(path: Path, wrapper="", n_photos=25, zip64=False, with_images=True):
    """`flowers` = the wanted scene, `zzothersecret` = the other one. Returns {member name: bytes}."""
    rnd = random.Random(5)
    files = {}
    w = wrapper
    if with_images:
        for i in range(n_photos):
            files[f"{w}flowers/images/{i}.jpg"] = rnd.randbytes(2000 + 37 * i)
    files[f"{w}flowers/poses_bounds.npy"] = rnd.randbytes(900)
    files[f"{w}flowers/notes.txt"] = b"hello\n" * 500
    for i in range(6):
        files[f"{w}zzothersecret/images/zzo_{i}.jpg"] = rnd.randbytes(3000)
    files[f"{w}zzothersecret/zzo_meta.txt"] = b"zzo\n" * 300
    names = list(files)
    rnd.shuffle(names)
    with zipfile.ZipFile(path, "w") as z:
        for k, n in enumerate(names):
            zi = zipfile.ZipInfo(n)
            zi.compress_type = zipfile.ZIP_STORED if k % 2 else zipfile.ZIP_DEFLATED
            with z.open(zi, "w", force_zip64=zip64) as f:
                f.write(files[n])
    return files


# K1 ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("args", [["http://127.0.0.1:9/x.zip", "--prefix", "a/", "--sparse", "S", "--target", "T"], [], ["--help"]])
def test_k1_no_command_line(tmp_path, args):
    a = list(args)
    if "--sparse" in a:
        a[a.index("--sparse") + 1] = str(tmp_path / "S")
        a[a.index("--target") + 1] = str(tmp_path / "T")
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "fetch_partial_zip.py"), *a], capture_output=True, text=True, cwd=tmp_path)
    assert r.returncode == 2
    assert r.stderr.strip() == LINE and r.stdout == ""
    assert not (tmp_path / "S").exists() and not (tmp_path / "T").exists()


# K2 / K3 -------------------------------------------------------------------------------------------------------
def test_k2_flat_and_wrapper_layouts():
    flat = members("flowers/images/0.jpg", "zzothersecret/images/zzo_0.jpg")
    assert pz.scene_prefixes(flat, ["flowers"]) == {"flowers": "flowers/"}
    wrap = members("pack/flowers/images/0.jpg", "pack/zzothersecret/images/zzo_0.jpg")
    assert pz.scene_prefixes(wrap, ["flowers"]) == {"flowers": "pack/flowers/"}
    assert pz.scene_prefixes(members("pack/", "pack/flowers/", "pack/flowers/a.jpg"), ["flowers"]) == {"flowers": "pack/flowers/"}


OTHER = "zzothersecret/images/zzo_0.jpg"


@pytest.mark.parametrize("names,line", [
    ([OTHER], "BLOCKED: scene flowers: no folder of that name in the archive (depth <= 1)"),
    (["a/flowers/x.jpg", "b/flowers/x.jpg", OTHER], "BLOCKED: scene flowers: 2 folders of that name in the archive"),
    (["a/b/flowers/x.jpg", OTHER], "BLOCKED: scene flowers: no folder of that name in the archive (depth <= 1)"),
    (["flowers", OTHER], "BLOCKED: scene flowers: no folder of that name in the archive (depth <= 1)"),
    (["flowers_old/x.jpg", OTHER], "BLOCKED: scene flowers: no folder of that name in the archive (depth <= 1)"),
    (["xflowers/x.jpg", OTHER], "BLOCKED: scene flowers: no folder of that name in the archive (depth <= 1)"),
    (["flowers.bak/x.jpg", OTHER], "BLOCKED: scene flowers: no folder of that name in the archive (depth <= 1)"),
    (["Flowers/x.jpg", OTHER], "BLOCKED: scene flowers: no folder of that name in the archive (depth <= 1)"),
])
def test_k3_refusals(names, line):
    with pytest.raises(SystemExit) as e:
        pz.scene_prefixes(members(*names), ["flowers"])
    assert str(e.value) == line and "zzo" not in str(e.value)


# K4 ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("wrapper", ["", "pack/"])
@pytest.mark.parametrize("zip64", [False, True])
def test_k4_run_scenes_both_layouts(tmp_path, wrapper, zip64):
    arc = tmp_path / "a.zip"
    files = make(arc, wrapper=wrapper, zip64=zip64)
    r = pz.LocalReader(arc)
    logs = []
    tgt = tmp_path / "out"
    rep = pz.run_scenes(r, ["flowers"], tmp_path / "cache" / "x.sparse", tgt, 1e9, log=logs.append)
    want = {n[len(wrapper) + len("flowers/"):]: d for n, d in files.items() if n.startswith(f"{wrapper}flowers/")}
    got = {str(p.relative_to(tgt / "flowers")): p.read_bytes() for p in (tgt / "flowers").rglob("*") if p.is_file()}
    assert got == want and len(want) == 27
    assert not any("zzo" in str(p) or (wrapper and "pack" in str(p.relative_to(tgt))) for p in tgt.rglob("*"))
    assert not (tgt / "_extract").exists()
    text = "\n".join(logs)
    assert "SEAL OK" in text and "zzo" not in text and "pack" not in text
    assert not any("zzo" in p.name for p in (tmp_path / "cache").rglob("*"))
    idx = pz.read_index(pz.LocalReader(arc))
    outside = [(m.header_offset, m.end) for m in idx.members if "flowers" not in m.name.split("/")[:-1]]
    assert outside and not [1 for s0, e0 in r.ledger for a0, b0 in outside if s0 < b0 and a0 <= e0]   # 0 ranges touch an outside member
    assert pz.seal_check(r.ledger, pz.read_index(pz.LocalReader(arc)).members, [f"{wrapper}flowers/"])[1] == 0
    assert rep["scenes"]["flowers"]["files"] == 27 and len(rep["scenes"]["flowers"]["manifest_md5"]) == 32


# K5 ------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("kw,n", [({"n_photos": 19}, 19), ({"with_images": False}, 0)])
def test_k5_too_few_photos(tmp_path, kw, n):
    arc = tmp_path / "a.zip"
    make(arc, **kw)
    tgt = tmp_path / "out"
    with pytest.raises(SystemExit) as e:
        pz.run_scenes(pz.LocalReader(arc), ["flowers"], tmp_path / "x.sparse", tgt, 1e9, log=lambda s: None)
    assert str(e.value) == f"BLOCKED: scene flowers: images/ holds {n} photos, fewer than 20"
    assert not (tgt / "flowers").exists() and not (tgt / "_extract").exists()


def test_k5_uppercase_extensions_count(tmp_path):
    arc = tmp_path / "a.zip"
    with zipfile.ZipFile(arc, "w") as z:
        for i in range(20):
            z.writestr(f"flowers/images/{i}.JPG", b"x" * 10)
        z.writestr("other/a.txt", b"y")
    pz.run_scenes(pz.LocalReader(arc), ["flowers"], tmp_path / "x.sparse", tmp_path / "o", 1e9, log=lambda s: None)
    assert len(list((tmp_path / "o" / "flowers" / "images").iterdir())) == 20


# K6 ------------------------------------------------------------------------------------------------------------
def _inside_data(arc, ledger):
    infos = zipfile.ZipFile(arc).infolist()
    return [1 for i in infos for s, e in ledger if s < i.header_offset + 30 + len(i.filename) + i.compress_size and e >= i.header_offset + 30 + len(i.filename) and i.compress_size]


def test_k6_cap_and_existing_target_before_any_member_data(tmp_path):
    arc = tmp_path / "a.zip"
    make(arc)
    r = pz.LocalReader(arc)
    with pytest.raises(SystemExit) as e:
        pz.run_scenes(r, ["flowers"], tmp_path / "x.sparse", tmp_path / "o", 100, log=lambda s: None)
    assert str(e.value).startswith("STOP: planned") and not _inside_data(arc, r.ledger) and not (tmp_path / "x.sparse").exists()
    (tmp_path / "o2" / "flowers").mkdir(parents=True)
    r2 = pz.LocalReader(arc)
    with pytest.raises(SystemExit) as e:
        pz.run_scenes(r2, ["flowers"], tmp_path / "x.sparse", tmp_path / "o2", 1e9, log=lambda s: None)
    assert "already exists" in str(e.value) and not _inside_data(arc, r2.ledger) and not (tmp_path / "x.sparse").exists()


# K7 ------------------------------------------------------------------------------------------------------------
class Boom:
    made = 0

    def __init__(self, *a, **k):
        Boom.made += 1
        raise AssertionError("a reader was constructed")


@pytest.mark.parametrize("extra", [[], ["--check-only"]])
def test_k7_no_sealed_run_refuses_before_any_reader(monkeypatch, capsys, extra):
    from afterframe.sealed import context as C
    monkeypatch.delenv(C.ENV, raising=False)
    monkeypatch.setattr(pz, "HttpReader", Boom)
    Boom.made = 0
    monkeypatch.setattr(sys, "argv", ["fetch_data.py", "mipnerf360_extra", "flowers", *extra])
    with pytest.raises(SystemExit) as e:
        fd.main()
    assert e.value.code == 2 and Boom.made == 0
    assert capsys.readouterr().err.strip() == "REFUSED mipnerf360_extra/flowers: role is 'TEST pool' and no sealed run is named"


# K8 ------------------------------------------------------------------------------------------------------------
def test_k8_role_check_before_reader(tmp_path, monkeypatch):
    arc = tmp_path / "a.zip"
    make(arc, wrapper="pack/")
    order = []
    monkeypatch.setattr(fd, "check_allowed", lambda d, s, roles: order.append(("role", d, s)))

    def factory(url):
        order.append(("reader", url))
        return pz.LocalReader(arc)
    monkeypatch.setattr(pz, "HttpReader", factory)
    out = tmp_path / "out"
    rep = fd.fetch_mipnerf360_extra(["flowers"], {}, 9.0, out=out, sparse=tmp_path / "c" / "x.sparse")
    assert order == [("role", "mipnerf360_extra", "flowers"), ("reader", fd.MIPNERF360_EXTRA_URL)]
    assert len(list((out / "flowers" / "images").iterdir())) == 25 and rep["scenes"]["flowers"]["files"] == 27
    assert fd.MIPNERF360_EXTRA_URL == "https://storage.googleapis.com/gresearch/refraw360/360_extra_scenes.zip"


# K9 ------------------------------------------------------------------------------------------------------------
def test_k9_rehearsal_world_refuses_and_builds_no_reader(tmp_path, monkeypatch, capsys):
    sys.path.insert(0, str(ROOT / "tests"))
    import test_sealed_door as T
    from afterframe.sealed import context as C
    from afterframe.sealed import driver as DR
    origin = DR.make_made_up_repo(tmp_path / "origin", T.POOL)
    run = T.start(origin)                                            # drawn: facade + flowers (mipnerf360_extra)
    monkeypatch.setattr(C, "CODE_REPO", run / "code")
    monkeypatch.setenv(C.ENV, str(run))
    roles = {(d, s): ("TEST pool", "name only") for d, s in T.POOL}
    monkeypatch.setattr(fd, "read_roles", lambda *a, **k: roles)
    monkeypatch.setattr(pz, "HttpReader", Boom)
    Boom.made = 0
    monkeypatch.setattr(sys, "argv", ["fetch_data.py", "mipnerf360_extra", "flowers"])
    before = sorted(str(p) for p in tmp_path.rglob("*"))
    with pytest.raises(SystemExit) as e:
        fd.main()
    assert e.value.code == 2 and Boom.made == 0 and sorted(str(p) for p in tmp_path.rglob("*")) == before
    assert "rehearsal world" in capsys.readouterr().err
