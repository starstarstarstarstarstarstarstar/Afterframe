#!/usr/bin/env python3
"""Fetch DEV / VAL scenes of the external datasets (step 06).

    tools/fetch_data.py eth3d courtyard delivery_area electro

Reads the role of every scene from docs/DATA_SPLIT.md and REFUSES anything that is not a DEV or VAL scene
marked `fetch` there (TEST-pool scenes, scenes that need the owner, scenes skipped for an ambiguity).
Archives are untrusted: downloaded into data/<set>/_dl/, size-checked against the server's Content-Length,
md5 recorded, unpacked only into data/<set>/<scene>/ after every member path is checked to stay inside it
(no absolute paths, no `..`, no links, no devices). Nothing from an archive is ever executed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPLIT_DOC = ROOT / "docs" / "DATA_SPLIT.md"
ALLOWED_ROLES = {"DEV", "VAL"}

# Archive list per (set, scene). Only the sets we can fetch one scene at a time without a login.
ETH3D_KINDS = ("undistorted", "scan_clean", "scan_eval")  # images+COLMAP poses, laser cloud, evaluation pack


def sources(dset: str, scene: str) -> list[str]:
    if dset == "eth3d":
        out = []
        for k in ETH3D_KINDS:
            name = f"{scene}_scan_clean.7z" if k == "scan_clean" else f"{scene}_dslr_{k}.7z"
            out.append(f"https://www.eth3d.net/data/{name}")
        return out
    raise SystemExit(f"no fetch recipe for set '{dset}' (see docs/DATA_SPLIT.md)")


def read_roles(doc: Path = SPLIT_DOC) -> dict[tuple[str, str], tuple[str, str]]:
    """(set, scene) -> (role, status) from the table rows `| set | scene | role | status | ...`."""
    roles: dict[tuple[str, str], tuple[str, str]] = {}
    for line in doc.read_text().splitlines():
        if not line.startswith("|"):
            continue
        c = [x.strip().strip("`") for x in line.strip().strip("|").split("|")]
        if len(c) >= 4 and c[2] in {"DEV", "VAL", "TEST pool"}:
            roles[(c[0], c[1])] = (c[2], c[3])
    return roles


def check_allowed(dset: str, scene: str, roles) -> None:
    if (dset, scene) not in roles:
        raise SystemExit(f"REFUSED {dset}/{scene}: not listed in {SPLIT_DOC.name}")
    role, status = roles[(dset, scene)]
    if role not in ALLOWED_ROLES:
        raise SystemExit(f"REFUSED {dset}/{scene}: role is '{role}' (never downloaded in a builder step)")
    if status != "fetch":
        raise SystemExit(f"REFUSED {dset}/{scene}: status is '{status}', not 'fetch'")


def download(url: str, dest: Path, max_bytes: float) -> tuple[int, str]:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "dataset-fetch/1"})
    with urllib.request.urlopen(req) as r:
        size = int(r.headers["Content-Length"])
    if size > max_bytes:
        raise SystemExit(f"{url} is {size} B, over the cap of {max_bytes:.0f} B")
    dest.parent.mkdir(parents=True, exist_ok=True)
    have = dest.stat().st_size if dest.exists() else 0
    while have < size:
        req = urllib.request.Request(url, headers={"Range": f"bytes={have}-", "User-Agent": "dataset-fetch/1"})
        with urllib.request.urlopen(req, timeout=60) as r, open(dest, "ab") as f:
            if r.status == 200 and have:  # server ignored Range: restart
                f.truncate(0)
                have = 0
            while chunk := r.read(1 << 20):
                f.write(chunk)
                have += len(chunk)
    if dest.stat().st_size != size:
        raise SystemExit(f"size mismatch for {dest.name}: {dest.stat().st_size} != {size}")
    h = hashlib.md5()
    with open(dest, "rb") as f:
        while chunk := f.read(1 << 22):
            h.update(chunk)
    return size, h.hexdigest()


def safe_members(names: list[str], target: Path) -> None:
    base = target.resolve()
    for n in names:
        p = Path(n)
        r = (base / n).resolve()
        if p.is_absolute() or ".." in p.parts or not (r == base or base in r.parents):
            raise SystemExit(f"REFUSED archive: member path escapes target: {n!r}")


def unpack_7z(archive: Path, target: Path) -> int:
    import py7zr

    target.mkdir(parents=True, exist_ok=True)
    with py7zr.SevenZipFile(archive) as z:
        infos = z.list()
        safe_members([i.filename for i in infos], target)
        for i in infos:
            if getattr(i, "is_symlink", False) or getattr(i, "is_junction", False):
                raise SystemExit(f"REFUSED archive: link member {i.filename!r}")
        z.extractall(path=target)
    return len(infos)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dataset")
    ap.add_argument("scenes", nargs="+")
    ap.add_argument("--max-gb", type=float, default=40.0, help="refuse a single archive larger than this")
    ap.add_argument("--check-only", action="store_true", help="only check roles, download nothing")
    a = ap.parse_args()
    roles = read_roles()
    for s in a.scenes:  # check every scene before touching the network
        check_allowed(a.dataset, s, roles)
    if a.check_only:
        print("allowed:", *a.scenes)
        return
    out = ROOT / "data" / a.dataset
    for s in a.scenes:
        for url in sources(a.dataset, s):
            dest = out / "_dl" / url.rsplit("/", 1)[1]
            t = time.time()
            size, md5 = download(url, dest, a.max_gb * 1e9)
            n = unpack_7z(dest, out / s)
            print(f"ARCHIVE {url} bytes={size} md5={md5} members={n} secs={time.time() - t:.0f}", flush=True)
            (out / "_dl" / (dest.name + ".json")).write_text(json.dumps({"url": url, "bytes": size, "md5": md5}))


if __name__ == "__main__":
    main()
