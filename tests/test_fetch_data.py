import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("fetch_data", Path(__file__).resolve().parents[1] / "tools" / "fetch_data.py")
fd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fd)


def test_refuses_test_pool_and_unlisted_and_not_fetch():
    roles = fd.read_roles()
    for dset, scene in [("eth3d", "facade"), ("eth3d", "nope"), ("tanksandtemples", "Barn"), ("nerfbusters", "aloe")]:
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
