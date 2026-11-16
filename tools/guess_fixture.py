"""Test fixture for the viewer's guess layer (package V, run pq-20261114-guess; DESIGN.md sections 4 V and 5).

Writes a guess bundle folder whose scene.json follows the section 5 layout, but whose splats are NOT a guess model: scene.spz is
a symlink to another real build in the same COLMAP frame (default: the couch-only build), and scene.ply likewise when that build
has one (scene.json names no file: the viewer reads G from the kind of file it read F from). It exists only so the viewer's
two-picture path, cross-fade, marking and refusals can be checked before any real guess model exists. Labelled TEST FIXTURE
everywhere; every per-camera depth D_i is one constant (--depth).

    .venv/bin/python -I tools/guess_fixture.py [--depth 0.5] [--link viewer/public/guess_fixture_couch]

Reads the parent bundle's scene.json (camera names, splat count) and the source bundle's scene.json (splat count). Writes only
inside --out (and the optional --link symlink). Refuses an --out under runs/make/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEF_PARENT = ROOT / "runs/make/owner_room4/all3/bundle"
DEF_SOURCE = ROOT / "runs/make/owner_room4/couch/bundle"
DEF_OUT = ROOT / "runs/guess/owner_room4/fixture_couch/bundle"


def names_sha256(names: list[str]) -> str:
    """sha256 over "\\n".join(camera names) (DESIGN section 5); the viewer computes the same with crypto.subtle."""
    return hashlib.sha256("\n".join(names).encode("utf-8")).hexdigest()


def git_commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "unknown"


def build(parent: Path, source: Path, out: Path, parent_name: str, depth: float) -> dict:
    ps = json.loads((parent / "scene.json").read_text())
    ss = json.loads((source / "scene.json").read_text())
    names = [c["name"] for c in ps["cameras"]]
    sha = names_sha256(names)
    return {
        "kind": "guess",
        "label": "TEST FIXTURE (not a guess model: the couch-only build drawn as G)",
        "splats": int(ss["splats"]),
        "provenance": {
            "generator": "TEST FIXTURE: none (a real build, nothing generated)",
            "licence": "n/a (test fixture)",
            "model_run": str(source.resolve()),
            "parent_run": str(parent.resolve()),
            "rounds": 0,
            "pseudo_views": 0,
            "git_commit": git_commit(),
        },
        "parent": {"bundle": parent_name, "splats": int(ps["splats"]), "camera_names_sha256": sha},
        "cam_depth": {"names_sha256": sha, "depth": [float(depth)] * len(names),
                      "rule": f"TEST FIXTURE: every D_i = {depth}"},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--parent", type=Path, default=DEF_PARENT, help="faithful bundle F (its scene.json)")
    ap.add_argument("--parent-name", default="owner_room4_all3", help="F's name under viewer/public")
    ap.add_argument("--source", type=Path, default=DEF_SOURCE, help="bundle whose scene.spz is drawn as G")
    ap.add_argument("--out", type=Path, default=DEF_OUT)
    ap.add_argument("--depth", type=float, default=0.5, help="D_i for every filmed camera")
    ap.add_argument("--link", type=Path, default=None, help="optional symlink (e.g. viewer/public/guess_fixture_couch) -> --out")
    a = ap.parse_args()
    out = a.out.resolve()
    if (ROOT / "runs/make") in out.parents:
        raise SystemExit(f"refused: --out {out} is under runs/make/")
    if not a.depth > 0:
        raise SystemExit("refused: --depth must be > 0")
    doc = build(a.parent, a.source, out, a.parent_name, a.depth)
    out.mkdir(parents=True, exist_ok=True)
    spz = out / "scene.spz"
    if spz.is_symlink() or spz.exists():
        spz.unlink()
    spz.symlink_to((a.source / "scene.spz").resolve())
    ply = out / "scene.ply"   # no `file` key: the viewer reads G from the kind of file it read F from (X41 step 3), so both are linked
    if ply.is_symlink() or ply.exists():
        ply.unlink()
    if (a.source / "scene.ply").exists():
        ply.symlink_to((a.source / "scene.ply").resolve())
    (out / "scene.json").write_text(json.dumps(doc, indent=1))
    if a.link is not None:
        link = a.link if a.link.is_absolute() else Path.cwd() / a.link
        if link.is_symlink():
            link.unlink()
        elif link.exists():
            raise SystemExit(f"refused: {link} exists and is not a symlink")
        os.symlink(out, link)
    print(json.dumps({"out": str(out), "splats": doc["splats"], "parent_splats": doc["parent"]["splats"],
                      "cameras": len(doc["cam_depth"]["depth"]), "names_sha256": doc["parent"]["camera_names_sha256"],
                      "link": str(a.link) if a.link else None}))


if __name__ == "__main__":
    main()
