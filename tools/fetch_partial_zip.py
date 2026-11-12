#!/usr/bin/env python3
"""Fetch only chosen folders of a remote zip by HTTP Range, never touching the others (step 15; library only since step 52g).

This file is a LIBRARY for tools/fetch_data.py. It has NO command line: `main()` reads no argument, opens no file and no
socket, prints one REFUSED line and exits 2. Reason: one archive (Nerfbusters) mixes DEV / VAL scenes with sealed TEST-pool
scenes, and a command line here checked no role. Use `tools/fetch_data.py DATASET SCENE [SCENE ...]`, which asks the door first.

Why byte ranges: a dataset ships as one archive that mixes scenes we may use with sealed TEST-pool scenes. Downloading the
archive would put the sealed scenes on disk. A zip is addressable member by member, so we read only
  1. the end record / ZIP64 records / central directory (metadata: names, sizes, offsets; no member data),
  2. the byte span of each wanted member.
The seal check runs at the end of every real fetch: no requested range may intersect the byte interval of a
member that is not wanted. Names of non-wanted members are never printed, logged or written to a file; the only
thing reported about them is how many top-level folders there are. Standard library only.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import struct
import sys
import time
import urllib.error
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

CHUNK = 64 << 20
UA = "dataset-fetch/1"
_EOCD = b"PK\x05\x06"
_LOC64 = b"PK\x06\x07"
_EOCD64 = b"PK\x06\x06"


def _load_safe_members():
    p = Path(__file__).resolve().with_name("fetch_data.py")
    spec = importlib.util.spec_from_file_location("fetch_data_for_pz", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.safe_members


# ----------------------------------------------------------------------------------------------- readers
class Reader:
    """size() and read(start, end_inclusive) -> bytes. Every read is appended to `ledger` as (start, end)."""

    def __init__(self):
        self.ledger: list[tuple[int, int]] = []

    def size(self) -> int:
        raise NotImplementedError

    def read(self, start: int, end: int) -> bytes:
        raise NotImplementedError


class LocalReader(Reader):
    def __init__(self, path):
        super().__init__()
        self.path = Path(path)

    def size(self) -> int:
        return self.path.stat().st_size

    def read(self, start: int, end: int) -> bytes:
        if start < 0 or end < start or end >= self.size():
            raise ValueError(f"bad range {start}-{end}")
        self.ledger.append((start, end))
        with open(self.path, "rb") as f:
            f.seek(start)
            return f.read(end - start + 1)


class RangeError(RuntimeError):
    pass


class HttpReader(Reader):
    """Anonymous plain HTTP Range reader: status must be 206 and the body exactly the asked length."""

    def __init__(self, url: str, retries: int = 5, timeout: int = 120, backoff: float = 2.0):
        super().__init__()
        self.url, self.retries, self.timeout, self.backoff = url, retries, timeout, backoff
        self._size: int | None = None
        self._tail22: bytes | None = None

    def _get(self, rng: str) -> tuple[int, dict, bytes]:
        req = urllib.request.Request(self.url, headers={"Range": rng, "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return r.status, dict(r.headers), r.read()

    def _retry(self, rng: str, want: int | None) -> tuple[dict, bytes]:
        last: Exception | None = None
        for i in range(self.retries):
            try:
                status, hdr, body = self._get(rng)
                if status != 206:
                    raise RangeError(f"server answered {status}, not 206, for Range {rng}; first 200 B: {body[:200]!r}")
                if want is not None and len(body) != want:
                    raise RangeError(f"asked {want} B, got {len(body)} B for Range {rng}")
                return hdr, body
            except RangeError:
                raise  # a server that ignores Range will not start honouring it
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    raise RangeError(f"HTTP {e.code}; first 200 B: {e.read(200)!r}") from e
                last = e
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                last = e
            time.sleep(self.backoff * (2**i))
        raise RangeError(f"gave up after {self.retries} tries for Range {rng}: {last!r}")

    def size(self) -> int:
        if self._size is None:
            # a suffix range answers with the total in Content-Range and touches only the metadata at the end
            hdr, body = self._retry("bytes=-22", 22)
            cr = {k.lower(): v for k, v in hdr.items()}.get("content-range", "")
            m = re.match(r"bytes (\d+)-(\d+)/(\d+)$", cr)
            if not m:
                raise RangeError(f"no usable Content-Range: {cr!r}")
            self._size = int(m.group(3))
            if int(m.group(2)) != self._size - 1 or int(m.group(1)) != self._size - 22:
                raise RangeError(f"suffix range answered {cr!r}")
            self.ledger.append((self._size - 22, self._size - 1))
            self._tail22 = body
        return self._size

    def read(self, start: int, end: int) -> bytes:
        total = self.size()
        if start < 0 or end < start or end >= total:
            raise ValueError(f"bad range {start}-{end}")
        _, body = self._retry(f"bytes={start}-{end}", end - start + 1)
        self.ledger.append((start, end))
        return body


# ----------------------------------------------------------------------------------------------- index
@dataclass
class Member:
    name: str
    header_offset: int
    compress_size: int
    file_size: int
    crc: int
    is_dir: bool
    end: int = 0  # exclusive end of this member's interval; set by read_index


@dataclass
class Index:
    members: list[Member]
    cd_start: int
    total: int
    meta: bytes = b""  # the bytes [cd_start, total): end-of-archive metadata, already fetched


def _cd_location(reader: Reader) -> tuple[int, int]:
    """(central directory offset, archive size) from exact tiny reads of the metadata at the end."""
    total = reader.size()
    tail = reader.read(total - 22, total - 1)
    if tail[:4] != _EOCD:
        # an archive comment: widen, only as far as the signature (rare; the seal check still applies)
        span = min(total, 22 + 65535)
        tail = reader.read(total - span, total - 1)
        i = tail.rfind(_EOCD)
        if i < 0:
            raise ValueError("not a zip: no end-of-central-directory record")
        tail = tail[i : i + 22]
        eocd_pos = total - span + i
    else:
        eocd_pos = total - 22
    cd_size, cd_off = struct.unpack("<LL", tail[12:20])
    if cd_off == 0xFFFFFFFF or cd_size == 0xFFFFFFFF:
        loc = reader.read(eocd_pos - 20, eocd_pos - 1)
        if loc[:4] != _LOC64:
            raise ValueError("ZIP64 archive without a ZIP64 locator")
        rec_off = struct.unpack("<L Q L", loc[4:20])[1]
        rec = reader.read(rec_off, rec_off + 55)
        if rec[:4] != _EOCD64:
            raise ValueError("bad ZIP64 end record")
        cd_size, cd_off = struct.unpack("<QQ", rec[40:56])
    return cd_off, total


def read_index(reader: Reader) -> Index:
    """Fetch only the metadata at the end of the archive; let zipfile parse it. Names stay in memory."""
    import tempfile

    cd_off, total = _cd_location(reader)
    meta = reader.read(cd_off, total - 1)
    with tempfile.TemporaryFile() as tmp:  # sparse copy: zeros before the central directory, the real bytes after
        tmp.truncate(total)
        tmp.seek(cd_off)
        tmp.write(meta)
        tmp.flush()
        with zipfile.ZipFile(tmp) as zf:
            infos = zf.infolist()
            start_dir = zf.start_dir
            members = [Member(i.filename, i.header_offset, i.compress_size, i.file_size, i.CRC, i.is_dir()) for i in infos]
    order = sorted(range(len(members)), key=lambda k: members[k].header_offset)
    for pos, k in enumerate(order):
        members[k].end = members[order[pos + 1]].header_offset if pos + 1 < len(order) else start_dir
    return Index(members, start_dir, total, meta)


def top_level_folders(members: list[Member]) -> list[str]:
    return sorted({m.name.split("/", 1)[0] for m in members if "/" in m.name})


def _wanted(name: str, prefixes) -> bool:
    return any(name.startswith(p) for p in prefixes)


def plan(members: list[Member], wanted_prefixes) -> list[tuple[int, int]]:
    """Spans [start, end) covering exactly the wanted members' intervals; raise on contact with a non-wanted one."""
    prefixes = tuple(wanted_prefixes)
    wanted = sorted((m for m in members if _wanted(m.name, prefixes)), key=lambda m: m.header_offset)
    if not wanted:
        raise ValueError("no member matches the wanted prefixes")
    spans: list[list[int]] = []
    for m in wanted:
        if spans and m.header_offset <= spans[-1][1]:
            spans[-1][1] = max(spans[-1][1], m.end)
        else:
            spans.append([m.header_offset, m.end])
    others = [(m.header_offset, m.end) for m in members if not _wanted(m.name, prefixes)]
    for a, b in spans:
        for c, d in others:
            if a < d and c < b:
                raise ValueError("a planned span intersects the interval of a non-wanted member")
    return [(a, b) for a, b in spans]


def split_chunks(spans, chunk: int = CHUNK) -> list[tuple[int, int]]:
    out = []
    for a, b in spans:
        while a < b:
            out.append((a, min(a + chunk, b)))
            a = min(a + chunk, b)
    return out


# ----------------------------------------------------------------------------------------------- fetch
def fetch(reader: Reader, spans, sparse_path, chunk: int = CHUNK, log=None, meta: tuple[int, bytes] | None = None) -> None:
    """Write each span at its own offset into a sparse file; resumable through <sparse>.done.json."""
    sparse_path = Path(sparse_path)
    sparse_path.parent.mkdir(parents=True, exist_ok=True)
    done_path = sparse_path.with_name(sparse_path.name + ".done.json")
    total = reader.size()
    done = {tuple(x) for x in json.loads(done_path.read_text())} if done_path.exists() and sparse_path.exists() else set()
    if not sparse_path.exists():
        with open(sparse_path, "wb") as f:
            f.truncate(total)
        done = set()
    with open(sparse_path, "r+b") as f:
        if os.fstat(f.fileno()).st_size != total:
            raise RuntimeError("sparse file size differs from the archive size")
        if meta:  # the central directory, so the sparse file opens as a zip
            f.seek(meta[0])
            f.write(meta[1])
        for a, b in split_chunks(spans, chunk):
            if (a, b) in done:
                continue
            data = reader.read(a, b - 1)
            f.seek(a)
            f.write(data)
            f.flush()
            done.add((a, b))
            done_path.write_text(json.dumps(sorted(done)))
            if log:
                log(f"chunk {a}-{b - 1} ok ({len(done)} done)")


def seal_check(ledger, members: list[Member], wanted_prefixes) -> tuple[int, int]:
    """Return (n_ranges, n_touching_non_wanted). Raises nothing; the caller decides."""
    prefixes = tuple(wanted_prefixes)
    others = [(m.header_offset, m.end) for m in members if not _wanted(m.name, prefixes)]
    bad = 0
    for s, e in ledger:  # ledger ranges are inclusive
        if any(s < d and c <= e for c, d in others):
            bad += 1
    return len(ledger), bad


def extract(sparse_path, wanted_prefixes, target, safe_members=None) -> list[dict]:
    """Extract members matching the prefixes from the sparse file into target; refuse links and unsafe paths.

    Returns [{name, crc, size}] sorted by name. zipfile verifies every CRC while reading. Deletes the sparse file."""
    safe_members = safe_members or _load_safe_members()
    sparse_path, target = Path(sparse_path), Path(target)
    prefixes = tuple(wanted_prefixes)
    target.mkdir(parents=True, exist_ok=True)
    out = []
    with zipfile.ZipFile(sparse_path) as zf:
        infos = [i for i in zf.infolist() if _wanted(i.filename, prefixes)]
        if not infos:
            raise SystemExit("REFUSED: nothing to extract")
        safe_members([i.filename for i in infos], target)
        for i in infos:
            mode = (i.external_attr >> 16) & 0o170000
            if mode in (0o120000, 0o020000, 0o060000, 0o010000, 0o140000):  # symlink / device / fifo / socket
                raise SystemExit(f"REFUSED archive: link or special member {i.filename!r}")
        for i in infos:
            dest = target / i.filename
            if i.is_dir():
                dest.mkdir(parents=True, exist_ok=True)
                continue
            dest.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(i) as src, open(dest, "wb") as dst:  # raises BadZipFile on a CRC mismatch
                while chunk := src.read(1 << 20):
                    dst.write(chunk)
            out.append({"name": i.filename, "crc": i.CRC, "size": i.file_size})
    for p in (sparse_path, sparse_path.with_name(sparse_path.name + ".done.json")):
        if p.exists():
            p.unlink()
    return sorted(out, key=lambda d: d["name"])


def manifest_md5(rows: list[dict], strip: str = "") -> str:
    """md5 over the sorted lines `name crc32 size` (crc as 8 hex digits)."""
    lines = sorted(f"{r['name'][len(strip):] if strip and r['name'].startswith(strip) else r['name']} {r['crc']:08x} {r['size']}"
                   for r in rows)
    return hashlib.md5(("\n".join(lines) + "\n").encode()).hexdigest()


def run(reader: Reader, prefixes, sparse, target, max_bytes: float = 9e9, log=print, expect_folders=None,
        dry_run: bool = False, chunk: int = CHUNK):
    """Whole pipeline. Returns (rows, report dict)."""
    idx = read_index(reader)
    tops = top_level_folders(idx.members)
    log(f"archive {idx.total} B, {len(idx.members)} members, {len(tops)} top-level folders")
    if expect_folders is not None and set(tops) != set(expect_folders):
        raise SystemExit("BLOCKED: the archive's top-level folders differ from the expected set "
                         f"({len(tops)} found, {len(expect_folders)} expected)")
    missing = [p for p in prefixes if not any(m.name.startswith(p) for m in idx.members)]
    if missing:
        raise SystemExit(f"BLOCKED: wanted prefixes absent from the archive: {missing}")
    spans = plan(idx.members, prefixes)
    per = {}
    for p in prefixes:
        per[p] = sum(m.end - m.header_offset for m in idx.members if m.name.startswith(p))
        log(f"plan {p}: {per[p]} B")
    planned = sum(b - a for a, b in spans)
    log(f"planned total {planned} B in {len(spans)} span(s)")
    if planned > max_bytes:
        raise SystemExit(f"STOP: planned {planned} B exceeds the cap of {max_bytes:.0f} B")
    if dry_run:
        return [], {"planned": planned, "per": per}
    fetch(reader, spans, sparse, chunk=chunk, log=None, meta=(idx.cd_start, idx.meta))
    n, bad = seal_check(reader.ledger, idx.members, prefixes)
    if bad:
        raise SystemExit(f"SEAL BROKEN: {bad} of {n} requested ranges touch a non-wanted member")
    log(f"SEAL OK: 0 of {n} requested ranges touch a non-wanted member")
    rows = extract(sparse, prefixes, target)
    return rows, {"planned": planned, "per": per, "ranges": n}


def scene_prefixes(members: list[Member], scenes, max_depth: int = 1) -> dict[str, str]:
    """scene -> its folder prefix (ends with `/`), found WITHOUT knowing the archive's layout. Pure.

    A candidate is a folder path whose LAST component is exactly the scene name and which has at most `max_depth`
    components before it. A plain file, `S_old/`, `xS/`, `S.bak/` or another letter case is no candidate. Exactly one
    candidate is needed; none or several is a SystemExit. No text here ever holds the name of an unwanted member."""
    folders: set[tuple[str, ...]] = set()
    for m in members:
        parts = m.name.split("/")[:-1]          # a member's folders; the last part is the file (or empty for a folder entry)
        for k in range(1, len(parts) + 1):
            folders.add(tuple(parts[:k]))
    out: dict[str, str] = {}
    for s in scenes:
        found = sorted(f for f in folders if f[-1] == s and len(f) - 1 <= max_depth)
        if not found:
            raise SystemExit(f"BLOCKED: scene {s}: no folder of that name in the archive (depth <= {max_depth})")
        if len(found) > 1:
            raise SystemExit(f"BLOCKED: scene {s}: {len(found)} folders of that name in the archive")
        out[s] = "/".join(found[0]) + "/"
    return out


PHOTO_EXT = (".jpg", ".jpeg", ".png")


def run_scenes(reader: Reader, scenes, sparse, target, max_bytes: float, log=print, min_photos: int = 20,
               dry_run: bool = False, chunk: int = CHUNK) -> dict:
    """Fetch whole scene folders whose layout is not known: find each folder, the same plan / cap / fetch / seal check /
    extract as `run`, then move each scene to target/<scene> with the wrapper stripped. Returns {scene: {files, bytes,
    manifest_md5}} (plus planned / ranges)."""
    import shutil

    scenes = list(scenes)
    target = Path(target)
    idx = read_index(reader)
    log(f"archive {idx.total} B, {len(idx.members)} members")
    pref = scene_prefixes(idx.members, scenes)
    for s in scenes:                                            # every refusal below comes before any member data is asked for
        if (target / s).exists():
            raise SystemExit(f"REFUSED: {target / s} already exists")
    prefixes = [pref[s] for s in scenes]
    spans = plan(idx.members, prefixes)
    for s in scenes:
        log(f"plan {s}: {sum(m.end - m.header_offset for m in idx.members if m.name.startswith(pref[s]))} B")
    planned = sum(b - a for a, b in spans)
    log(f"planned total {planned} B in {len(spans)} span(s)")
    if planned > max_bytes:
        raise SystemExit(f"STOP: planned {planned} B exceeds the cap of {max_bytes:.0f} B")
    if dry_run:
        return {"planned": planned, "scenes": {}}
    tmp = target / "_extract"
    try:
        fetch(reader, spans, sparse, chunk=chunk, log=None, meta=(idx.cd_start, idx.meta))
        n, bad = seal_check(reader.ledger, idx.members, prefixes)
        if bad:
            raise SystemExit(f"SEAL BROKEN: {bad} of {n} requested ranges touch a non-wanted member")
        log(f"SEAL OK: 0 of {n} requested ranges touch a non-wanted member")
        rows = extract(sparse, prefixes, tmp)
        for s in scenes:                                        # all checks first: nothing is moved if one scene fails
            img = tmp / pref[s] / "images"
            have = sum(1 for f in img.iterdir() if f.is_file() and f.name.lower().endswith(PHOTO_EXT)) if img.is_dir() else 0
            if have < min_photos:
                raise SystemExit(f"BLOCKED: scene {s}: images/ holds {have} photos, fewer than {min_photos}")
        scene_rep = {}
        for s in scenes:
            shutil.move(str(tmp / pref[s]), str(target / s))
            sub = [r for r in rows if r["name"].startswith(pref[s]) and not r["name"].endswith("/")]
            scene_rep[s] = {"files": len(sub), "bytes": sum(r["size"] for r in sub), "manifest_md5": manifest_md5(sub, pref[s])}
            log(f"scene {s}: {scene_rep[s]['files']} files, {scene_rep[s]['bytes']} B")
        return {"planned": planned, "ranges": n, "scenes": scene_rep}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main() -> None:
    """No command line. Reads nothing, opens nothing; whatever the arguments are (also none, also --help)."""
    print("REFUSED: fetch_partial_zip has no command line: use tools/fetch_data.py DATASET SCENE [SCENE ...], "
          "which checks every scene's role first", file=sys.stderr)
    raise SystemExit(2)


if __name__ == "__main__":
    main()
