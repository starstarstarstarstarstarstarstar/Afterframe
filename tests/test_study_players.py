"""Step 34: server-side branches of the explore screen, the player URL contract, the synthetic clip maker.
CPU only; the browser half (A1-A6, B1-B3, C1, C3-C5) is tools/shot_players.mjs, see docs/STUDY_PLAYERS.md."""
import json
import re
import subprocess
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from afterframe.study import manifest, server
from afterframe.study.players import synth
from tests.test_study_server import make_manifest

ROOT = Path(__file__).resolve().parents[1]
PLAYERS = ROOT / "afterframe/study/players"


def _study(tmp_path, demo, clips=True):
    mp, _ = make_manifest(tmp_path, n_places=16, arms=("V", "P", "X", "A"))
    cd = tmp_path / "clips"
    cd.mkdir()
    (cd / "a.webm").write_bytes(bytes(range(256)) * 4)
    (cd / "notes.txt").write_text("not a clip")
    return server.Study(manifest.load(mp), tmp_path / "answers.jsonl", tmp_path / "private", demo=demo, key="k",
                        clip_dirs=[cd] if clips else (), preflight_path=tmp_path / "pre.jsonl")


@pytest.fixture
def http(tmp_path):
    st = _study(tmp_path, demo=False)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(st))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield st, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def get(url, headers=None):
    return urllib.request.urlopen(urllib.request.Request(url, headers=headers or {}))


def post(url, obj):
    return urllib.request.urlopen(urllib.request.Request(url, json.dumps(obj).encode(), {"Content-Type": "application/json"}))


# ---- C1 server side ------------------------------------------------------------------------------------------------
def test_explore_info_only_for_the_due_place(tmp_path):
    st = _study(tmp_path, demo=False)
    due = st.state()["place"]
    other = next(p for p in st.places if p != due)
    assert st.explore_info(due)["player"].startswith("/explore/")
    with pytest.raises(server.Refused) as e:
        st.explore_info(other)
    assert e.value.status == 400
    with pytest.raises(server.Refused) as e:
        st.explore_info("nowhere")
    assert e.value.status == 404


def test_demo_server_answers_for_every_place_with_the_arm_of_the_design(tmp_path):
    st = _study(tmp_path, demo=True)
    for d in st.design:
        assert st.explore_info(d["place"])["player"] == st.places[d["place"]]["explore"][d["arm"]]


def test_explore_answer_names_no_arm_and_no_truth(tmp_path):
    st = _study(tmp_path, demo=False)
    info = json.dumps(st.explore_info(st.state()["place"])).lower()
    assert "truth" not in info and '"arm"' not in info


def test_problem_is_logged_with_place_arm_reason_and_the_place_stays_due(tmp_path):
    st = _study(tmp_path, demo=False)
    before = st.state()
    place = before["place"]
    st.explore_event({"event": "problem", "place": place, "reason": "no ready within 30 s"})
    rows = [json.loads(x) for x in (tmp_path / "answers.session.jsonl").read_text().splitlines()]
    row = [r for r in rows if r["event"] == "explore_problem"]
    arm = next(d["arm"] for d in st.design if d["place"] == place)
    assert len(row) == 1 and row[0]["place"] == place and row[0]["arm"] == arm and row[0]["reason"] == "no ready within 30 s"
    after = st.state()
    assert after["place"] == place and after["phase"] == "explore"       # not marked seen
    assert "answer" not in (tmp_path / "answers.jsonl").read_text()


def test_explore_event_refusals(tmp_path):
    st = _study(tmp_path, demo=False)
    for bad in ({"event": "boom", "place": "pl0"}, {"event": "problem", "place": "nowhere"}, "x", None):
        with pytest.raises(server.Refused):
            st.explore_event(bad)


# ---- C4 server side ------------------------------------------------------------------------------------------------
def test_preflight_line_written_and_unknown_field_refused(tmp_path):
    st = _study(tmp_path, demo=True)
    st.preflight_write({"browser": "X 1", "dropped_pct": 0.4, "pointer_lock": True})
    st.preflight_write({"browser": "X 1", "dropped_pct": 0.5})
    lines = (tmp_path / "pre.jsonl").read_text().splitlines()
    assert len(lines) == 2 and "wall_time" in json.loads(lines[0])
    for bad in ({"place": "pl0"}, {}, [1]):
        with pytest.raises(server.Refused):
            st.preflight_write(bad)
    assert len((tmp_path / "pre.jsonl").read_text().splitlines()) == 2


# ---- routes over real HTTP -----------------------------------------------------------------------------------------
def test_player_pages_clips_and_ranges(http):
    st, base = http
    for page in ("v.html", "p.html", "x.html", "fake.html", "common.js"):
        assert get(f"{base}/players/{page}").status == 200
    assert get(base + "/preflight").status == 200
    full = get(base + "/clips/a.webm")
    assert full.headers["Content-Type"] == "video/webm" and len(full.read()) == 1024
    r = get(base + "/clips/a.webm", {"Range": "bytes=10-19"})
    assert r.status == 206 and r.headers["Content-Range"] == "bytes 10-19/1024" and r.read() == bytes(range(10, 20))
    with pytest.raises(urllib.error.HTTPError) as e:
        get(base + "/clips/a.webm", {"Range": "bytes=5000-6000"})
    assert e.value.code == 416
    for bad in ("/clips/notes.txt", "/clips/..%2fanswers.jsonl", "/clips/nothing.webm", "/players/..%2fserver.py",
                "/players/%2e%2e/%2e%2e/study/server.py", "/players/x/app/..%2f..%2fpackage.json", "/players/x/node_modules/x"):
        with pytest.raises(urllib.error.HTTPError) as e:
            get(base + bad)
        assert e.value.code in (400, 404), bad


def test_explore_routes_http(http):
    st, base = http
    due = st.state()["place"]
    assert "player" in json.loads(get(f"{base}/api/explore_info/{due}").read())
    other = next(p for p in st.places if p != due)
    with pytest.raises(urllib.error.HTTPError) as e:
        get(f"{base}/api/explore_info/{other}")
    assert e.value.status == 400
    assert post(base + "/api/explore_event", {"event": "problem", "place": due, "reason": "x"}).status == 200
    assert post(base + "/api/preflight", {"browser": "b"}).status == 200
    with pytest.raises(urllib.error.HTTPError) as e:
        post(base + "/api/preflight", {"secret": 1})
    assert e.value.status == 400
    assert get(base + "/api/state").status == 200


# ---- the leak test of step 24, widened to the new web files ----------------------------------------------------------
def test_new_web_sources_carry_no_answer_words():
    for f in ("index.html", "app.js", "convert.js", "style.css", "explore.html", "preflight.html"):
        assert "truth" not in (ROOT / "study/web" / f).read_text().lower(), f


# ---- URL contract ----------------------------------------------------------------------------------------------------
def test_player_url_contract_in_the_sources():
    common = (PLAYERS / "common.js").read_text()
    for key in ("src", "t0", "t1"):
        assert re.search(rf'["\']{key}["\']', common), key
    assert '"ready"' in common and '"error"' in common and "postMessage" in common
    for page in ("v.html", "p.html"):
        assert "boot(" in (PLAYERS / page).read_text()
    assert "loop" not in (PLAYERS / "v.html").read_text().lower().replace("loop()", "")   # loop off
    for f in PLAYERS.glob("*.html"):
        assert not re.search(r'(src|href)=["\']https?://', f.read_text()), f.name        # nothing from outside


# ---- the synthetic clip maker ----------------------------------------------------------------------------------------
def test_v360_line_is_the_69_degree_crop():
    f = synth.v360_filter()
    assert "h_fov=69" in f and "w=1920:h=1080" in f and "yaw=0.0:pitch=0.0" in f
    assert "h_fov=60" in synth.v360_filter(60)
    assert synth.LINE_YAW == synth.H_FOV_V / 2


def test_edge_lines_sit_at_the_crop_edge_and_not_in_a_60_crop():
    x69, _ = synth.project(synth.LINE_YAW, 0, 69, 1920, 1080)
    assert abs(x69 - 1920) < 0.01 * 1920
    x60, _ = synth.project(synth.LINE_YAW, 0, 60, 1920, 1080)
    assert x60 > 1920 + 100


def test_counter_survives_a_real_crop_and_mirroring_is_detectable(tmp_path):
    img = synth.base_frame()
    synth.burn_counter(img, 90)
    src = tmp_path / "f.png"
    Image.fromarray(img).save(src)
    out = tmp_path / "v.png"
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-threads", "4", "-i", str(src),
                    "-vf", synth.v360_filter(), str(out)], check=True)
    view = np.asarray(Image.open(out).convert("RGB"))
    assert view.shape[:2] == (1080, 1920)
    assert synth.read_counter(view) == 90
    gray = view.mean(-1)
    exp = synth.expected_f_view(69, 1920, 1080)
    ok = ~np.isnan(exp)
    a, m = gray[ok], exp[ok]

    def corr(e):
        return float(np.corrcoef(gray[~np.isnan(e)], e[~np.isnan(e)])[0, 1])
    assert corr(exp) > 0.9
    assert corr(exp[:, ::-1]) < corr(exp) - 0.3            # a mirrored F is a different picture
