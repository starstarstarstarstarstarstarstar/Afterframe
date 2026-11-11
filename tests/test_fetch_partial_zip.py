import http.server
import importlib.util
import os
import random
import sys
import threading
import zipfile
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "fetch_partial_zip", Path(__file__).resolve().parents[1] / "tools" / "fetch_partial_zip.py")
pz = importlib.util.module_from_spec(spec)
sys.modules["fetch_partial_zip"] = pz
spec.loader.exec_module(pz)

FOLDERS = ["aloe", "bravo", "car", "delta"]


def _blob(n: int, seed: int) -> bytes:
    return random.Random(seed).randbytes(n)


def make_zip(path: Path, force_zip64=False, order=None) -> dict[str, bytes]:
    """4 top-level folders, stored + deflated members, one member > 64 KB; written interleaved."""
    files: dict[str, bytes] = {}
    entries = []
    for fi, f in enumerate(FOLDERS):
        for k in range(3):
            name = f"{f}/img_{k}.bin"
            data = _blob(3000 + 700 * k + 40000 * (fi == 1 and k == 0), fi * 10 + k)  # bravo/img_0 ~ 43 KB random
            files[name] = data
            entries.append((name, data, zipfile.ZIP_STORED if k % 2 == 0 else zipfile.ZIP_DEFLATED))
        files[f"{f}/big.txt"] = (f"line {f}\n" * 20000).encode()  # > 64 KB, compresses
        entries.append((f"{f}/big.txt", files[f"{f}/big.txt"], zipfile.ZIP_DEFLATED))
        files[f"{f}/huge.bin"] = _blob(70000, 99 + fi)  # > 64 KB incompressible
        entries.append((f"{f}/huge.bin", files[f"{f}/huge.bin"], zipfile.ZIP_STORED))
    random.Random(7).shuffle(entries)  # wanted and non-wanted folders interleaved
    with zipfile.ZipFile(path, "w") as z:
        for name, data, comp in entries:
            with z.open(zipfile.ZipInfo(name), "w", force_zip64=force_zip64) as w:
                w.write(data)
            z.filelist[-1].compress_type = comp
    # rewrite honestly with the requested compression (ZipInfo default is stored)
    path.unlink()
    with zipfile.ZipFile(path, "w") as z:
        for name, data, comp in entries:
            zi = zipfile.ZipInfo(name)
            zi.compress_type = comp
            with z.open(zi, "w", force_zip64=force_zip64) as w:
                w.write(data)
    return files


@pytest.mark.parametrize("zip64", [False, True])
def test_wanted_members_byte_identical_and_seal(tmp_path, zip64):
    arc = tmp_path / "a.zip"
    files = make_zip(arc, force_zip64=zip64)
    r = pz.LocalReader(arc)
    rows, rep = pz.run(r, ["aloe/", "car/"], tmp_path / "s.sparse", tmp_path / "out", log=lambda *_: None,
                       expect_folders=FOLDERS, chunk=20000)
    assert rep["ranges"] == len(r.ledger)
    got = {p.relative_to(tmp_path / "out").as_posix(): p.read_bytes() for p in (tmp_path / "out").rglob("*") if p.is_file()}
    want = {k: v for k, v in files.items() if k.startswith(("aloe/", "car/"))}
    assert got == want
    assert [x["name"] for x in rows] == sorted(want)
    assert not (tmp_path / "s.sparse").exists()
    # no non-wanted folder on disk
    assert {p.name for p in (tmp_path / "out").iterdir()} == {"aloe", "car"}


def test_ledger_never_touches_non_wanted_interval(tmp_path):
    arc = tmp_path / "a.zip"
    make_zip(arc)
    r = pz.LocalReader(arc)
    idx = pz.read_index(r)
    assert pz.top_level_folders(idx.members) == FOLDERS
    pz.fetch(r, pz.plan(idx.members, ["bravo/"]), tmp_path / "s.sparse", chunk=10000)
    n, bad = pz.seal_check(r.ledger, idx.members, ["bravo/"])
    assert n > 3 and bad == 0
    # index reads alone lie entirely at or after the central directory
    assert all(s >= idx.cd_start for s, _ in r.ledger[: n - len(pz.split_chunks(pz.plan(idx.members, ["bravo/"]), 10000))])


def test_seal_check_detects_a_touch(tmp_path):
    arc = tmp_path / "a.zip"
    make_zip(arc)
    idx = pz.read_index(pz.LocalReader(arc))
    other = next(m for m in idx.members if m.name.startswith("delta/"))
    n, bad = pz.seal_check([(other.header_offset + 5, other.header_offset + 9)], idx.members, ["aloe/"])
    assert (n, bad) == (1, 1)


def test_interleaved_plan_is_clean_spans(tmp_path):
    arc = tmp_path / "a.zip"
    make_zip(arc)
    idx = pz.read_index(pz.LocalReader(arc))
    spans = pz.plan(idx.members, ["aloe/", "car/"])
    others = [(m.header_offset, m.end) for m in idx.members if not m.name.startswith(("aloe/", "car/"))]
    for a, b in spans:
        assert all(not (a < d and c < b) for c, d in others)
    assert sum(b - a for a, b in spans) == sum(m.end - m.header_offset for m in idx.members
                                                if m.name.startswith(("aloe/", "car/")))
    assert len(spans) > 1  # interleaving really split them


def test_plan_raises_on_overlap():
    M = pz.Member
    members = [M("a/x", 0, 10, 10, 0, False, 100), M("b/y", 50, 10, 10, 0, False, 120)]  # b starts inside a's interval
    with pytest.raises(ValueError):
        pz.plan(members, ["a/"])


def test_missing_prefix_blocks(tmp_path):
    arc = tmp_path / "a.zip"
    make_zip(arc)
    with pytest.raises(SystemExit):
        pz.run(pz.LocalReader(arc), ["zzz/"], tmp_path / "s", tmp_path / "o", log=lambda *_: None)
    with pytest.raises(SystemExit):  # folder set differs from expectation
        pz.run(pz.LocalReader(arc), ["aloe/"], tmp_path / "s", tmp_path / "o", log=lambda *_: None,
               expect_folders=FOLDERS[:3])


def test_dry_run_requests_no_member_data(tmp_path):
    arc = tmp_path / "a.zip"
    make_zip(arc)
    r = pz.LocalReader(arc)
    pz.run(r, ["aloe/"], tmp_path / "s", tmp_path / "o", log=lambda *_: None, dry_run=True)
    idx = pz.read_index(pz.LocalReader(arc))
    assert all(s >= idx.cd_start for s, _ in r.ledger)


def test_over_cap_stops(tmp_path):
    arc = tmp_path / "a.zip"
    make_zip(arc)
    with pytest.raises(SystemExit):
        pz.run(pz.LocalReader(arc), ["aloe/"], tmp_path / "s", tmp_path / "o", max_bytes=1000, log=lambda *_: None)


def _evil_zip(path: Path, name: str):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("good/a.txt", b"hello")
        z.writestr(name, b"evil")


def test_escaping_member_refused(tmp_path):
    arc = tmp_path / "e.zip"
    _evil_zip(arc, "../x")
    with pytest.raises(SystemExit):
        pz.extract(arc, ["../x", "good/"], tmp_path / "out")
    assert not (tmp_path / "x").exists()


def test_symlink_member_refused(tmp_path):
    arc = tmp_path / "l.zip"
    with zipfile.ZipFile(arc, "w") as z:
        zi = zipfile.ZipInfo("good/link")
        zi.external_attr = (0o120777 << 16)
        z.writestr(zi, b"/etc/passwd")
    with pytest.raises(SystemExit):
        pz.extract(arc, ["good/"], tmp_path / "out")


def test_unwanted_member_not_extracted(tmp_path):
    arc = tmp_path / "e.zip"
    _evil_zip(arc, "other/b.txt")
    pz.extract(arc, ["good/"], tmp_path / "out")
    assert [p.name for p in (tmp_path / "out").iterdir()] == ["good"]


def test_manifest_md5_stable():
    rows = [{"name": "s/b", "crc": 255, "size": 3}, {"name": "s/a", "crc": 1, "size": 2}]
    assert pz.manifest_md5(rows, "s/") == pz.manifest_md5(list(reversed(rows)), "s/")


# ---------------------------------------------------------------- HTTP reader against a local server
def _serve(handler_cls):
    srv = http.server.HTTPServer(("127.0.0.1", 0), handler_cls)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def make_handler(data: bytes, honour_range: bool, seen: list):
    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            rng = self.headers.get("Range")
            seen.append((rng, self.headers.get("User-Agent"), self.headers.get("Cookie")))
            if not honour_range or not rng:
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            spec_ = rng.split("=")[1]
            if spec_.startswith("-"):
                n = int(spec_[1:])
                a, b = len(data) - n, len(data) - 1
            else:
                a, b = (int(x) for x in spec_.split("-"))
            body = data[a : b + 1]
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {a}-{b}/{len(data)}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    return H


def test_http_reader_end_to_end_and_headers(tmp_path):
    arc = tmp_path / "a.zip"
    files = make_zip(arc)
    seen: list = []
    srv = _serve(make_handler(arc.read_bytes(), True, seen))
    try:
        url = f"http://127.0.0.1:{srv.server_port}/a.zip"
        r = pz.HttpReader(url, retries=1)
        rows, _ = pz.run(r, ["car/"], tmp_path / "s", tmp_path / "o", log=lambda *_: None, chunk=30000)
    finally:
        srv.shutdown()
    assert {x["name"] for x in rows} == {k for k in files if k.startswith("car/")}
    assert all(ua == "dataset-fetch/1" and cookie is None for _, ua, cookie in seen)
    assert all(rng.startswith("bytes=") for rng, _, _ in seen)


def test_http_reader_raises_on_status_200(tmp_path):
    seen: list = []
    srv = _serve(make_handler(b"x" * 5000, False, seen))
    try:
        r = pz.HttpReader(f"http://127.0.0.1:{srv.server_port}/a", retries=3, backoff=0.01)
        with pytest.raises(pz.RangeError):
            r.size()
        with pytest.raises(pz.RangeError):
            r.read(0, 99)
    finally:
        srv.shutdown()
    assert len(seen) == 2  # a server that ignores Range is not retried
