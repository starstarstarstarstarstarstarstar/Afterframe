"""Review fixtures for the checks of the viewer's guess layer (tools/shot_guess.mjs): a public folder for a TEST viewer, never the owner's.

    .venv/bin/python -I tools/guess_fixtures_self.py --out DIR [--public viewer/public]

Writes only inside --out: links to the bundles the checks open (owner_room4_all3, owner_room4_couch, owner_land1_thin4) and the guess
folders below. Every one is labelled TEST FIXTURE; nothing in them is generated.
  guess_fixture_couch  the couch-only build drawn as G (the layout of tools/guess_fixture.py: no `file` key, both files linked)
  g_self               G = owner_room4_all3's own splats, NO `file` key, scene.ply and scene.spz linked: the viewer has to read G the way
                       it read F, and then "G = F gives share 0" (check selfRaw; X41 step 3)
  g_self_spz           the same splats with "file": "scene.spz" named outright and only that file linked (check fileKinds)
  g_nospz              a valid scene.json whose named file is missing (check brokenSpz)
  g_wrongbundle        the couch fixture with parent.bundle renamed (check wrongBundle)
  g_land_self          G = owner_land1_thin4's own splats, a bundle with a base layer (check modesEq)
  g_selfmode           a SELF bundle for owner_room4_all3 (X43): scene.json only, `self` true, no splat files, constant depth like the others
Refuses an --out that is the public folder itself, lies inside it, or lies under runs/make/.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUNDLES = ("owner_room4_all3", "owner_room4_couch", "owner_land1_thin4")
SPLAT_FILES = ("scene.ply", "scene.spz")


def names_sha256(names: list[str]) -> str:
    """sha256 over "\\n".join(camera names): the viewer computes the same with crypto.subtle."""
    return hashlib.sha256("\n".join(names).encode("utf-8")).hexdigest()


def guess_doc(parent: dict, parent_name: str, label: str, depth: float = 0.5, **over) -> dict:
    """A guess scene.json for `parent` (a faithful bundle's scene.json). No `file` key unless `over` gives one."""
    names = [c["name"] for c in parent["cameras"]]
    sha = names_sha256(names)
    doc = {"kind": "guess", "label": label, "splats": int(parent["splats"]),
           "provenance": {"generator": "TEST FIXTURE: none (nothing generated)"},
           "parent": {"bundle": parent_name, "splats": int(parent["splats"]), "camera_names_sha256": sha},
           "cam_depth": {"names_sha256": sha, "depth": [float(depth)] * len(names), "rule": f"TEST FIXTURE: every D_i = {depth}"}}
    doc.update(over)
    return doc


def _link(src: Path, dst: Path) -> None:
    if dst.is_symlink():
        dst.unlink()
    elif dst.exists():
        raise SystemExit(f"refused: {dst} exists and is not a symlink")
    os.symlink(src.resolve(), dst)


def splat_files(bundle: Path) -> dict:
    """The splat files a bundle has, by name (scene.ply is absent from older bundles)."""
    return {f: bundle / f for f in SPLAT_FILES if (bundle / f).exists()}


def write(out: Path, name: str, doc: dict, files: dict) -> None:
    d = out / name
    d.mkdir(parents=True, exist_ok=True)
    (d / "scene.json").write_text(json.dumps(doc))
    for f in SPLAT_FILES:   # a rerun leaves no stale link behind
        if (d / f).is_symlink():
            (d / f).unlink()
    for f, src in files.items():
        _link(src, d / f)


def build(public: Path, out: Path) -> list[str]:
    public, out = public.resolve(), out.resolve()
    if out == public or public in out.parents:
        raise SystemExit(f"refused: --out {out} is the public folder or lies inside it")
    if (ROOT / "runs/make") in out.parents:
        raise SystemExit(f"refused: --out {out} is under runs/make/")
    missing = [n for n in BUNDLES if not (public / n / "scene.json").exists()]
    if missing:
        raise SystemExit(f"refused: {public} has no {missing}")
    out.mkdir(parents=True, exist_ok=True)
    real = {n: (public / n).resolve() for n in BUNDLES}
    meta = {n: json.loads((real[n] / "scene.json").read_text()) for n in BUNDLES}
    for n in BUNDLES:
        _link(real[n], out / n)
    all3, couch, land = BUNDLES
    fix = "TEST FIXTURE"
    couch_doc = guess_doc(meta[all3], all3, f"{fix} (not a guess model: the couch-only build drawn as G)", splats=int(meta[couch]["splats"]))
    write(out, "guess_fixture_couch", couch_doc, splat_files(real[couch]))
    write(out, "g_self", guess_doc(meta[all3], all3, f"{fix} (G = the parent's own splats)"), splat_files(real[all3]))
    write(out, "g_self_spz", guess_doc(meta[all3], all3, f"{fix} (G = the parent's own splats, scene.spz named)", file="scene.spz"),
          {"scene.spz": real[all3] / "scene.spz"})
    write(out, "g_nospz", guess_doc(meta[all3], all3, f"{fix} (the named file is missing)", file="missing.spz"), {})
    wrong = json.loads(json.dumps(couch_doc))
    wrong["parent"]["bundle"] = "some_other_bundle"
    wrong["label"] = f"{fix} (wrong parent.bundle)"
    write(out, "g_wrongbundle", wrong, splat_files(real[couch]))
    write(out, "g_land_self", guess_doc(meta[land], land, f"{fix} (G = the parent's own splats)"), splat_files(real[land]))
    write(out, "g_selfmode", guess_doc(meta[all3], all3, f"{fix} (self mode: no splats, the filmed model is repainted)", self=True,
                                       provenance={"generator": "TEST FIXTURE: none (nothing generated, no splats stored)", "stores_splats": False}), {})
    return sorted(p.name for p in out.iterdir())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="the test viewer's public folder (created)")
    ap.add_argument("--public", type=Path, default=ROOT / "viewer/public", help="where the real bundles are served from")
    a = ap.parse_args(argv)
    print(json.dumps({"out": str(a.out.resolve()), "wrote": build(a.public, a.out)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
