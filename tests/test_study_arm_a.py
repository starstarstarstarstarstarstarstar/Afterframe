"""Step 55c: arm A is served by the study server itself (same origin): the built viewer at /players/a/app/, the place's bundle at
/bundles/<id>/ from the folder the MANIFEST names. Made-up folders only; the browser half is tools/shot_players.mjs + docs/STUDY_APP.md."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from afterframe.study import manifest, prep, server
from tests.test_study_server import make_manifest

ROOT = Path(__file__).resolve().parents[1]


def _get(url):
    try:
        with urllib.request.urlopen(url) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


@pytest.fixture
def http(tmp_path, monkeypatch):
    app = tmp_path / "dist-study"
    (app / "assets").mkdir(parents=True)
    (app / "index.html").write_text("<html>viewer</html>")
    (app / "assets" / "main.js").write_text("//js")
    monkeypatch.setattr(server, "A_APP", app)
    mp, m = make_manifest(tmp_path, n_places=8, arms=("V", "A"))
    for i, p in enumerate(m["places"]):
        b = tmp_path / f"bundle_{i}"
        b.mkdir()
        (b / "scene.json").write_text(json.dumps({"id": p["id"]}))
        (b / "support.bin").write_bytes(bytes([i]) * 8)
        (b / "notes.txt").write_text("not a bundle file")
        (b / "frames").mkdir()
        (b / "frames" / "0000.jpg").write_bytes(b"jpg")
        p["a_bundle"] = f"bundle_{i}"
    (tmp_path / "secret.json").write_text('{"secret": 1}')
    mp.write_text(json.dumps(m))
    st = server.Study(manifest.load(mp), tmp_path / "a.jsonl", tmp_path / "private", demo=False, key="k", preflight_path=tmp_path / "p.jsonl")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(st))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield tmp_path, [p["id"] for p in m["places"]], f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


# ---- K2
def test_k2_app_files(http):
    _, _, u = http
    assert _get(u + "/players/a/app/index.html") == (200, b"<html>viewer</html>")
    assert _get(u + "/players/a/app/assets/main.js")[0] == 200
    assert _get(u + "/players/a/app/../../server.py")[0] == 404
    assert _get(u + "/players/a/app/%2e%2e/%2e%2e/server.py")[0] == 404
    assert _get(u + "/players/a/app/nothing.html")[0] == 404
    assert _get(u + "/players/a/app/assets")[0] == 404            # a folder


def test_k2_bundle_files(http):
    tmp, ids, u = http
    assert _get(f"{u}/bundles/{ids[0]}/scene.json") == (200, json.dumps({"id": ids[0]}).encode())
    assert _get(f"{u}/bundles/{ids[1]}/support.bin") == (200, bytes([1]) * 8)         # each id its OWN folder
    assert _get(f"{u}/bundles/{ids[0]}/frames/0000.jpg") == (200, b"jpg")
    assert _get(f"{u}/bundles/{ids[0]}/../{ids[1]}/scene.json")[0] == 404
    assert _get(f"{u}/bundles/{ids[0]}/%2e%2e/{ids[1]}/scene.json")[0] == 404
    assert _get(f"{u}/bundles/{ids[0]}/../secret.json")[0] == 404
    assert _get(f"{u}/bundles/nosuchid/scene.json")[0] == 404
    assert _get(f"{u}/bundles/{ids[0]}/")[0] == 404                # a folder
    assert _get(f"{u}/bundles/{ids[0]}/frames")[0] == 404
    assert _get(f"{u}/bundles/{ids[0]}/notes.txt")[0] == 404       # a type a bundle does not hold
    assert _get(f"{u}/bundles/{ids[0]}")[0] == 404


def test_bundle_symlink_out_of_the_folder_is_refused(http):
    tmp, ids, u = http
    (tmp / "bundle_0" / "leak.json").symlink_to(tmp / "secret.json")
    assert _get(f"{u}/bundles/{ids[0]}/leak.json")[0] == 404


def test_place_without_a_bundle_field_serves_nothing(tmp_path):
    mp, m = make_manifest(tmp_path, n_places=8, arms=("V", "A"))
    st = server.Study(manifest.load(mp), tmp_path / "a.jsonl", tmp_path / "private", demo=False, key="k", preflight_path=tmp_path / "p.jsonl")
    assert st.bundle_file(f"{m['places'][0]['id']}/scene.json") is None


def test_manifest_a_bundle_must_be_a_folder(tmp_path):
    mp, m = make_manifest(tmp_path, n_places=8, arms=("V", "A"))
    m["places"][0]["a_bundle"] = "no_such_folder"
    mp.write_text(json.dumps(m))
    with pytest.raises(ValueError, match="a_bundle"):
        manifest.load(mp)


# ---- K1 : the manifest prep writes
def test_k1_prep_writes_a_same_origin_url(tmp_path):
    from tests.test_study_prep import prepare
    dirs = [prepare(tmp_path, n, seed=5)[1] for n in ("aloe", "art")]
    out = tmp_path / "man" / "manifest.json"
    prep.build_manifest(dirs, 5, out)
    raw = json.loads(out.read_text())
    for p in raw["places"]:
        a = p["explore"]["A"]
        assert a == f"/players/a/app/index.html?bundle=bundles/{p['id']}&study=1"
        assert "://" not in a and ":5391" not in a
        assert (out.parent / p["a_bundle"]).resolve() == (next(d for d in dirs if json.loads((d / "private" / "place_entry.json").read_text())["id"] == p["id"]) / "make" / "bundle").resolve()
    assert not hasattr(prep, "VIEWER_URL")
    assert "5391" not in (ROOT / "afterframe/study/prep.py").read_text()


def test_prep_makes_no_link_under_viewer_public(tmp_path):
    from tests.test_study_prep import prepare
    prepare(tmp_path, "aloe", seed=5)
    assert not (tmp_path / "vp").exists() or not any((tmp_path / "vp").iterdir())


def test_no_5391_in_study_code():
    for root in ("afterframe/study", "study/web"):
        for f in (ROOT / root).rglob("*"):
            if f.is_file() and f.suffix in {".py", ".js", ".html", ".css"} and "node_modules" not in f.parts:
                assert "5391" not in f.read_text(), f


def test_x_html_forwards_the_stop_key_from_the_inner_frame():
    t = (ROOT / "afterframe/study/players/x.html").read_text()
    assert 'f.contentWindow.addEventListener("keydown", forwardStop' in t and 'type: "stop_key"' in t and "location.origin" in t
