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
    if dset == "tanksandtemples":
        return [f"https://storage.googleapis.com/t2-downloads/image_sets/{scene}.zip"]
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


def _refuse2(line: str):
    """One line on stderr, exit 2. Used only where nothing has been opened or created yet."""
    print(line, file=sys.stderr)
    raise SystemExit(2)


def _sealed_ctx():
    import os
    sys.path.insert(0, str(ROOT))
    from afterframe.sealed import context as C
    if not os.environ.get(C.ENV):
        return None
    return C.SealedContext.from_env()


def _sealed_pass(dset: str, scene: str) -> bool:
    """True only if the TEST door (condition a, b, c) passes for dset/scene. No env var alone opens it."""
    sys.path.insert(0, str(ROOT))
    from afterframe.sealed import context as C
    try:
        ctx = _sealed_ctx()
        if ctx is None:
            return False
        ctx.require(f"{dset}/{scene}")
    except C.SealedRefusal as e:
        print(str(e), file=sys.stderr)
        return False
    return True


def sealed_plan(dset: str, scenes, roles):
    """None when no named scene is in the TEST pool. Otherwise EVERY named scene must be a TEST-pool scene that passes the door
    (else exit 2, one line, nothing opened or created) and the context is returned: its run folder is the only place bytes may land."""
    test = [s for s in scenes if roles.get((dset, s), ("", ""))[0] == "TEST pool"]
    if not test:
        return None
    if len(test) != len(scenes):
        _refuse2(f"REFUSED {dset}: a TEST-pool scene and a non-TEST scene in one call; a TEST fetch names TEST scenes only")
    sys.path.insert(0, str(ROOT))
    from afterframe.sealed import context as C
    try:
        ctx = _sealed_ctx()
        if ctx is None:
            _refuse2(f"REFUSED {dset}/{test[0]}: role is 'TEST pool' and no sealed run is named")
        for s in scenes:
            ctx.require(f"{dset}/{s}")
    except C.SealedRefusal as e:
        _refuse2(str(e))
    return ctx


def data_root(dset: str, scenes) -> Path:
    """data/<dset> for DEV/VAL; <run folder>/data/<dset> for TEST scenes through the door. A TEST scene that does not pass, or a
    mixed call, exits 2: there is no path from a TEST-pool scene to <repo>/data."""
    ctx = sealed_plan(dset, list(scenes), read_roles())
    return ctx.run_dir / "data" / dset if ctx is not None else ROOT / "data" / dset


def check_allowed(dset: str, scene: str, roles) -> None:
    if (dset, scene) not in roles:
        raise SystemExit(f"REFUSED {dset}/{scene}: not listed in {SPLIT_DOC.name}")
    role, status = roles[(dset, scene)]
    if role == "TEST pool" and _sealed_pass(dset, scene):
        return                                   # drawn in THIS sealed run, after the freeze (see afterframe.sealed.context)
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


# Nerfbusters: one 12.6 GB zip of 12 scenes behind a public Drive link. Only the DEV/VAL scenes are fetched, by byte range
# (tools/fetch_partial_zip.py); the zip's single top-level folder is a wrapper around the 12 scene folders.
NERFBUSTERS_URL = "https://drive.usercontent.google.com/download?id=1X6qq46M7FGMR_X0fHt9TBlFzmFwSpodi&export=download&confirm=t"
NERFBUSTERS_WRAPPER = "nerfbusters-dataset"
NERFBUSTERS_ALL = ("aloe", "art", "car", "century", "flowers", "garbage", "picnic", "pikachu", "pipe", "plant", "roses", "table")


_PZ = None


def _load_pz():
    """The byte-range library, loaded once (tests replace its HttpReader on this module)."""
    global _PZ
    if _PZ is None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("fetch_partial_zip", Path(__file__).with_name("fetch_partial_zip.py"))
        pz = importlib.util.module_from_spec(spec)
        sys.modules["fetch_partial_zip"] = pz
        spec.loader.exec_module(pz)
        _PZ = pz
    return _PZ


def fetch_nerfbusters(scenes: list[str], roles, max_gb: float, dry_run: bool = False, out=None, sparse=None) -> dict:
    """Gate every scene through check_allowed, then fetch only those scenes' byte spans."""
    for s in scenes:
        check_allowed("nerfbusters", s, roles)
    pz = _load_pz()
    out = Path(out) if out else ROOT / "data" / "nerfbusters"
    prefixes = [f"{NERFBUSTERS_WRAPPER}/{s}/" for s in scenes]
    reader = pz.HttpReader(NERFBUSTERS_URL)
    sparse = Path(sparse) if sparse else ROOT / "runs" / "fetch" / "nerfbusters.sparse"
    rows, rep = pz.run(reader, prefixes, sparse, out / "_extract", max_gb * 1e9, dry_run=dry_run, expect_folders=[NERFBUSTERS_WRAPPER])
    if dry_run:
        return rep
    import shutil

    manifests = {}
    for s in scenes:
        src = out / "_extract" / NERFBUSTERS_WRAPPER / s
        if (out / s).exists():
            raise SystemExit(f"{out / s} already exists")
        shutil.move(str(src), str(out / s))
        sub = [r for r in rows if r["name"].startswith(f"{NERFBUSTERS_WRAPPER}/{s}/") and not r["name"].endswith("/")]
        manifests[s] = {"files": len(sub), "bytes": sum(r["size"] for r in sub),
                        "manifest_md5": pz.manifest_md5(sub, f"{NERFBUSTERS_WRAPPER}/{s}/")}
    shutil.rmtree(out / "_extract")
    return {**rep, "scenes": manifests}


# Mip-NeRF 360 extra scenes: ONE 4.49 GB zip holding both pool scenes (flowers, treehill). Its inner layout is unknown until the
# day (the zip may not be listed before the freeze): each scene's folder is found by name, depth <= 1, and refused unless unique.
MIPNERF360_EXTRA_URL = "https://storage.googleapis.com/gresearch/refraw360/360_extra_scenes.zip"


def fetch_mipnerf360_extra(scenes: list[str], roles, max_gb: float, dry_run: bool = False, out=None, sparse=None) -> dict:
    """Role check of EVERY scene first, only then a reader is made and the scenes' byte spans are fetched."""
    for s in scenes:
        check_allowed("mipnerf360_extra", s, roles)
    pz = _load_pz()
    out = Path(out) if out else ROOT / "data" / "mipnerf360_extra"
    sparse = Path(sparse) if sparse else ROOT / "runs" / "fetch" / "mipnerf360_extra.sparse"
    reader = pz.HttpReader(MIPNERF360_EXTRA_URL)
    return pz.run_scenes(reader, scenes, sparse, out, max_gb * 1e9, dry_run=dry_run)


def unpack_zip(archive: Path, target: Path) -> int:
    """Same member checks as unpack_7z: paths stay inside target, no links or special files."""
    import zipfile

    target.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        safe_members([i.filename for i in infos], target)
        for i in infos:
            if ((i.external_attr >> 16) & 0o170000) in (0o120000, 0o020000, 0o060000, 0o010000, 0o140000):
                raise SystemExit(f"REFUSED archive: link or special member {i.filename!r}")
        z.extractall(path=target)  # CRCs are checked while reading
    return len(infos)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dataset")
    ap.add_argument("scenes", nargs="+")
    ap.add_argument("--max-gb", type=float, default=40.0, help="refuse a single archive larger than this")
    ap.add_argument("--dry-run", action="store_true", help="nerfbusters: read the index and print the plan only")
    ap.add_argument("--check-only", action="store_true", help="only check roles, download nothing")
    a = ap.parse_args()
    roles = read_roles()
    ctx = sealed_plan(a.dataset, a.scenes, roles)          # TEST scenes: all of them through the door, or exit 2 before anything else
    for s in a.scenes:  # check every scene before touching the network
        check_allowed(a.dataset, s, roles)
    if a.check_only:
        print("allowed:", *a.scenes)
        return
    if ctx is not None and not ctx.network_allowed:
        _refuse2(f"REFUSED {a.dataset}: this is a rehearsal world (not the project's own history); nothing is downloaded through the TEST door")
    out = ctx.run_dir / "data" / a.dataset if ctx is not None else ROOT / "data" / a.dataset
    if a.dataset == "nerfbusters":
        sparse = ctx.run_dir / "cache" / "nerfbusters.sparse" if ctx is not None else None     # every cache inside the run folder too
        print(json.dumps(fetch_nerfbusters(a.scenes, roles, a.max_gb, dry_run=a.dry_run, out=out, sparse=sparse), indent=1))
        return
    if a.dataset == "mipnerf360_extra":
        sparse = ctx.run_dir / "cache" / "mipnerf360_extra.sparse" if ctx is not None else None
        print(json.dumps(fetch_mipnerf360_extra(a.scenes, roles, a.max_gb, dry_run=a.dry_run, out=out, sparse=sparse), indent=1))
        return
    for s in a.scenes:
        for url in sources(a.dataset, s):
            dest = out / "_dl" / url.rsplit("/", 1)[1]
            t = time.time()
            size, md5 = download(url, dest, a.max_gb * 1e9)
            n = unpack_zip(dest, out / s) if dest.suffix == ".zip" else unpack_7z(dest, out / s)
            print(f"ARCHIVE {url} bytes={size} md5={md5} members={n} secs={time.time() - t:.0f}", flush=True)
            (out / "_dl" / (dest.name + ".json")).write_text(json.dumps({"url": url, "bytes": size, "md5": md5}))


if __name__ == "__main__":
    main()
