"""Writes a SELF guess bundle (X43): a folder holding only a scene.json, for the viewer's self mode (viewer/src/guess.ts).

    .venv/bin/python -I tools/guess_self_bundle.py --parent-bundle DIR --parent-name NAME --cam-depth FILE --out DIR [--link PATH]

A self bundle holds no splats: the viewer draws the FAITHFUL model while the camera moves and, at rest (with &repaint=1), posts the
faithful picture to the local repaint service and shows its answer, marked. scene.json: kind "guess", self true, label "plausible,
unverified", splats = the parent's (the viewer loads none), provenance (nothing generated in the folder; the pictures come from the
repaint service at rest, Difix, research-only licence), parent{bundle, splats, camera_names_sha256} and cam_depth{names_sha256, depth[]
in the parent's camera order}, validated the way afterframe/guess/export_guess.py validates a cam-depth file (same camera names, one
finite depth > 0 each). The viewer opens it as ?bundle=NAME&guess=<its served name>&repaint=1.
Writes ONLY --out/scene.json (and, with --link, a symlink at PATH pointing at --out). Refused, before anything is written: an --out inside
the parent bundle or under runs/make/, an --out already holding a bundle that is not a guess bundle, a parent that is itself a guess bundle,
cam-depth names that differ from the parent's cameras, a depth that is not finite and > 0, a --link that exists and is not a symlink.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABEL = "plausible, unverified"
GENERATOR = ("none in this folder: nothing is generated here and no splats are stored; the pictures shown at rest come from the local "
             "repaint service (Difix3D+ difix_ref nvidia/difix_ref d4830559), research / non-commercial licence only (docs/PINS_DIFIX.md)")


def names_sha256(names) -> str:
    """sha256 over "\\n".join(camera names) (DESIGN.md section 5)."""
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def _refuse(msg: str):
    raise SystemExit(f"guess_self_bundle: refusing: {msg}")


def _inside(p: Path, root: Path) -> bool:
    return p == root or root in p.parents


def self_doc(parent: dict, parent_name: str, names: list, depth: list, rule: str) -> dict:
    """The scene.json of a self bundle (all checks are in build)."""
    sha = names_sha256([c["name"] for c in parent["cameras"]])
    return {"kind": "guess", "self": True, "label": LABEL, "splats": int(parent["splats"]),
            "provenance": {"generator": GENERATOR, "licence": "research / non-commercial only (docs/PINS_DIFIX.md)",
                           "stores_splats": False, "pictures_from": "the local repaint service, at rest"},
            "parent": {"bundle": parent_name, "splats": int(parent["splats"]), "camera_names_sha256": sha},
            "cam_depth": {"names_sha256": sha, "depth": [float(d) for d in depth], "rule": rule}}


def build(parent_bundle: Path, parent_name: str, cam_depth: Path, out: Path, link: Path | None = None) -> dict:
    fb, out_r = parent_bundle.resolve(), out.resolve()
    if _inside(out_r, fb):
        _refuse(f"--out {out} lies inside the parent bundle {parent_bundle}")
    if _inside(out_r, (ROOT / "runs/make").resolve()):
        _refuse(f"--out {out} is under runs/make/")
    if (out / "scene.json").exists():
        try:
            prev = json.loads((out / "scene.json").read_text())
        except ValueError:
            prev = {}
        if not (isinstance(prev, dict) and prev.get("kind") == "guess"):
            _refuse(f"--out {out} already holds a bundle that is not a guess bundle")
    if link is not None and os.path.lexists(link) and not link.is_symlink():
        _refuse(f"--link {link} exists and is not a symlink")
    parent = json.loads((parent_bundle / "scene.json").read_text())
    if parent.get("kind") == "guess":
        _refuse(f"parent bundle {parent_bundle} is itself a guess bundle")
    f_names = [c["name"] for c in parent["cameras"]]
    if len(set(f_names)) != len(f_names):
        _refuse("the parent bundle's camera names contain duplicates")
    cd = json.loads(cam_depth.read_text())
    cd_names, cd_depth = list(cd["names"]), list(cd["depth"])
    if len(set(cd_names)) != len(cd_names):
        _refuse("cam_depth names contain duplicates")
    if set(cd_names) != set(f_names):
        missing, extra = sorted(set(f_names) - set(cd_names)), sorted(set(cd_names) - set(f_names))
        _refuse(f"cam_depth names differ from the parent's cameras: missing {missing[:5]} ({len(missing)}), extra {extra[:5]} ({len(extra)})")
    if len(cd_depth) != len(cd_names):
        _refuse(f"cam_depth has {len(cd_depth)} depth values for {len(cd_names)} names")
    bad = [n for n, d in zip(cd_names, cd_depth) if not (isinstance(d, (int, float)) and not isinstance(d, bool) and math.isfinite(d) and d > 0)]
    if bad:
        _refuse(f"cam_depth depth not finite and > 0 for {bad[:5]} ({len(bad)} cameras)")
    by_name = dict(zip(cd_names, cd_depth))
    doc = self_doc(parent, parent_name, f_names, [by_name[n] for n in f_names], f"cam_depth file {cam_depth.name} (model {cd.get('model')})")
    out.mkdir(parents=True, exist_ok=True)
    (out / "scene.json").write_text(json.dumps(doc))
    if link is not None:
        if link.is_symlink():
            link.unlink()
        os.symlink(out_r, link)
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--parent-bundle", type=Path, required=True)
    ap.add_argument("--parent-name", required=True, help="the name the viewer opens the parent under (?bundle=NAME)")
    ap.add_argument("--cam-depth", type=Path, required=True, help="cam_depth.json {names[], depth[]} of the faithful model")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--link", type=Path, default=None, help="also make this symlink point at --out (a name in a viewer's public folder)")
    a = ap.parse_args(argv)
    doc = build(a.parent_bundle, a.parent_name, a.cam_depth, a.out, a.link)
    print(json.dumps({"wrote": str((a.out / "scene.json").resolve()), "splats": doc["splats"], "cameras": len(doc["cam_depth"]["depth"]), "link": str(a.link) if a.link else None}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
