import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("fetch_data", Path(__file__).resolve().parents[1] / "tools" / "fetch_data.py")
fd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fd)


def test_refuses_test_pool_and_unlisted_and_not_fetch():
    roles = fd.read_roles()
    for dset, scene in [("eth3d", "facade"), ("eth3d", "nope"), ("nerfbusters", "garbage")]:
        with pytest.raises(SystemExit):
            fd.check_allowed(dset, scene, roles)
    fd.check_allowed("eth3d", "courtyard", roles)


def test_no_test_pool_scene_is_fetchable():
    for (_, _), (role, status) in fd.read_roles().items():
        if role == "TEST pool":
            assert status != "fetch"


def test_archive_member_escape_refused(tmp_path):
    for bad in ["../x", "/etc/passwd", "a/../../x"]:
        with pytest.raises(SystemExit):
            fd.safe_members([bad], tmp_path)
    fd.safe_members(["a/b.txt"], tmp_path)


NB_FETCH = ["aloe", "art", "car", "century", "flowers"]
NB_POOL = ["garbage", "picnic", "pikachu", "pipe", "plant", "roses", "table"]


def test_nerfbusters_dev_val_allowed_pool_refused():
    roles = fd.read_roles()
    for s in NB_FETCH:
        fd.check_allowed("nerfbusters", s, roles)
        assert roles[("nerfbusters", s)][0] in {"DEV", "VAL"}
    for s in NB_POOL:
        assert roles[("nerfbusters", s)][0] == "TEST pool"
        with pytest.raises(SystemExit):
            fd.check_allowed("nerfbusters", s, roles)
    assert set(NB_FETCH + NB_POOL) == set(fd.NERFBUSTERS_ALL)


def test_nerfbusters_pool_refused_before_any_network(monkeypatch):
    import urllib.request

    def boom(*a, **k):
        raise AssertionError("network touched")

    monkeypatch.setattr(urllib.request, "urlopen", boom)
    with pytest.raises(SystemExit):
        fd.fetch_nerfbusters(["aloe", "garbage"], fd.read_roles(), 9.0)


def test_unpack_zip_refuses_escape_and_links(tmp_path):
    import zipfile

    a = tmp_path / "bad.zip"
    with zipfile.ZipFile(a, "w") as z:
        z.writestr("../x", b"1")
    with pytest.raises(SystemExit):
        fd.unpack_zip(a, tmp_path / "o")
    b = tmp_path / "link.zip"
    with zipfile.ZipFile(b, "w") as z:
        zi = zipfile.ZipInfo("l")
        zi.external_attr = 0o120777 << 16
        z.writestr(zi, b"/etc")
    with pytest.raises(SystemExit):
        fd.unpack_zip(b, tmp_path / "o2")


def test_tanksandtemples_pool_never_fetchable():
    roles = fd.read_roles()
    for s in ["Courthouse", "Ignatius", "Meetingroom", "Truck"]:
        assert roles[("tanksandtemples", s)][0] == "TEST pool"
        with pytest.raises(SystemExit):
            fd.check_allowed("tanksandtemples", s, roles)
