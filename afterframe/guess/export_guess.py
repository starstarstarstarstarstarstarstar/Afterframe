"""Guess bundle exporter (run pq-20261114-guess, DESIGN.md sections 4 E and 5 "Guess bundle").

Turns a guess model G (a train_a2 run whose config.json carries the `guess` key) into a viewer bundle that is drawn BESIDE the
faithful bundle F, never instead of it:
  scene.ply   every splat of G up to --max-splats, kept by `support.select_splats` order "volume" (the faithful exporter's rule)
  scene.spz   made from scene.ply by splat-transform (keeps splat order)
  scene.json  {kind:"guess", label:"plausible, unverified", splats, provenance{...}, parent{bundle, splats, camera_names_sha256},
               cam_depth{names_sha256, depth[] in F's scene.json camera order}}
F's scene.json gives the parent fields and the camera order; cam_depth.json (package R) gives one depth per filmed camera.
Refused, before anything is written: a model whose guess.init_ckpt lineage (walked back through the rounds, recorded sha256
checked at every hop) does not end at --parent-run, a cam_depth.json made from another model than --parent-run, camera names (cam_depth.json names or G's train_names) that differ from F's cameras, a depth
that is not finite and > 0, a model without the `guess` key, a parent that is itself a guess bundle, an --out inside F's bundle or
holding a bundle that is not a guess bundle, a missing splat-transform. Nothing is written outside --out. No GPU is used.

  python -m afterframe.guess.export_guess --run RUN --parent-bundle F_BUNDLE --parent-name owner_room4_all3 \
      --parent-run runs/make/owner_room4/all3/model --cam-depth CAM_DEPTH_JSON --out runs/guess/owner_room4/all3/bundle
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import shutil
import subprocess
from pathlib import Path

GENERATOR = "Difix3D+ difix_ref nvidia/difix_ref d4830559, code nv-tlabs/Difix3D c76edc59"
LICENCE = "research / non-commercial only (docs/PINS_DIFIX.md)"
LABEL = "plausible, unverified"
REPO = Path(__file__).resolve().parents[2]


def names_sha256(names) -> str:
    """sha256 over "\\n".join(camera names) (DESIGN.md section 5)."""
    return hashlib.sha256("\n".join(names).encode()).hexdigest()


def _refuse(msg: str):
    raise SystemExit(f"export_guess: refusing: {msg}")


def _same_names(what: str, names, f_names):
    if len(set(names)) != len(names):
        _refuse(f"{what} camera names contain duplicates")
    if set(names) != set(f_names):
        missing, extra = sorted(set(f_names) - set(names)), sorted(set(names) - set(f_names))
        _refuse(f"{what} camera names differ from the faithful bundle's: missing {missing[:5]} ({len(missing)}), "
                f"extra {extra[:5]} ({len(extra)})")


def _rounds_from_pseudo(path):
    """Largest k in pseudo view names r<k>_<i>; None when the file cannot be read."""
    try:
        d = json.loads(Path(path).read_text())
    except (OSError, ValueError, TypeError):
        return None
    views = d.get("views") if isinstance(d, dict) else d
    ks = [int(m.group(1)) for v in (views or []) if isinstance(v, dict)
          for m in [re.match(r"r(\d+)_", str(v.get("name", "")))] if m]
    return max(ks) if ks else None


def _default_spz_tool():
    """viewer/node_modules/.bin/splat-transform of this checkout, else of the main checkout (worktrees have no node_modules)."""
    cands = [REPO / "viewer/node_modules/.bin/splat-transform"]
    try:
        common = subprocess.run(["git", "-C", str(REPO), "rev-parse", "--path-format=absolute", "--git-common-dir"],
                                capture_output=True, text=True, check=True).stdout.strip()
        cands.append(Path(common).parent / "viewer/node_modules/.bin/splat-transform")
    except (OSError, subprocess.CalledProcessError):
        pass
    return next((c for c in cands if c.exists()), cands[0])


def _git_commit():
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip() or None
    except (OSError, subprocess.CalledProcessError):
        return None


def _sha256_file(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    return h.hexdigest()


def _same_run(a: Path, b: Path) -> bool:
    """Same run folder: equal resolved paths, or the same ckpt.pt file on disk."""
    if a.resolve() == b.resolve():
        return True
    try:
        return (a / "ckpt.pt").samefile(b / "ckpt.pt")
    except OSError:
        return False


def check_lineage(run: Path, parent_run: Path, max_hops: int = 32):
    """Walk guess.init_ckpt from `run` back through the rounds; it must end at `parent_run`. At every hop the recorded
    init_ckpt_sha256 (where present) must equal the sha256 of that checkpoint as it is on disk now. Returns the chain of runs
    (model first, parent last). Refuses a missing link, a cycle, or a lineage ending at any other run."""
    chain, cur, seen = [run], run, {run.resolve()}
    for _ in range(max_hops):
        cfg = json.loads((cur / "config.json").read_text())
        g = cfg.get("guess")
        if not isinstance(g, dict) or not g.get("init_ckpt"):
            _refuse(f"lineage: {cur} is not a guess run and not --parent-run {parent_run}; the model does not start from it")
        nxt = Path(g["init_ckpt"])
        if not (nxt / "ckpt.pt").is_file():
            _refuse(f"lineage: {cur} starts from {nxt}, which has no ckpt.pt")
        sha = g.get("init_ckpt_sha256")
        if sha and _sha256_file(nxt / "ckpt.pt") != sha:
            _refuse(f"lineage: {nxt}/ckpt.pt sha256 differs from the one {cur} recorded (the checkpoint changed after training)")
        chain.append(nxt)
        if _same_run(nxt, parent_run):
            return chain
        if nxt.resolve() in seen:
            _refuse(f"lineage: cycle at {nxt}")
        seen.add(nxt.resolve())
        if not (nxt / "config.json").is_file():
            _refuse(f"lineage: {nxt} has no config.json and is not --parent-run {parent_run}")
        cur = nxt
    _refuse(f"lineage: more than {max_hops} rounds without reaching --parent-run {parent_run}")


def _inside(p: Path, root: Path) -> bool:
    return p == root or root in p.parents


def main(argv=None):
    ap = argparse.ArgumentParser(description="Export a guess model as a labelled guess bundle beside the faithful one")
    ap.add_argument("--run", required=True, help="guess model run (ckpt.pt + config.json with the `guess` key)")
    ap.add_argument("--parent-bundle", required=True, help="faithful bundle folder (its scene.json)")
    ap.add_argument("--parent-name", required=True, help="viewer name of the faithful bundle, e.g. owner_room4_all3")
    ap.add_argument("--parent-run", required=True, help="faithful model run the guess chain started from (checked: the model's init_ckpt lineage must end here)")
    ap.add_argument("--cam-depth", required=True, help="cam_depth.json {names[], depth[]} of the faithful model")
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-splats", type=int, default=1_500_000)
    ap.add_argument("--rounds", type=int, default=None, help="default: largest round in the model's pseudo_cams file")
    ap.add_argument("--spz-tool", default=None, help="splat-transform binary (default: the viewer's node_modules)")
    a = ap.parse_args(argv)

    run, fb, out = Path(a.run), Path(a.parent_bundle), Path(a.out)
    # ---- every check before anything is written ----
    fb_r, out_r = fb.resolve(), out.resolve()
    if _inside(out_r, fb_r):
        _refuse(f"--out {out} lies inside the faithful bundle {fb}")
    if _inside(out_r, run.resolve()):
        _refuse(f"--out {out} lies inside the model run {run}")
    if (out / "scene.json").exists():
        try:
            prev = json.loads((out / "scene.json").read_text())
        except ValueError:
            prev = {}
        if not (isinstance(prev, dict) and prev.get("kind") == "guess"):
            _refuse(f"--out {out} already holds a bundle that is not a guess bundle")
    fscene = json.loads((fb / "scene.json").read_text())
    if fscene.get("kind") == "guess":
        _refuse(f"parent bundle {fb} is itself a guess bundle")
    f_names = [c["name"] for c in fscene["cameras"]]
    if len(set(f_names)) != len(f_names):
        _refuse("the faithful bundle's camera names contain duplicates")
    cfg = json.loads((run / "config.json").read_text())
    g = cfg.get("guess")
    if not isinstance(g, dict):
        _refuse(f"model {run} has no `guess` key in config.json: not a guess model")
    _same_names("model train_names", list(cfg["train_names"]), f_names)
    parent_run = Path(a.parent_run)
    if not (parent_run / "ckpt.pt").is_file():
        _refuse(f"--parent-run {parent_run} has no ckpt.pt")
    check_lineage(run, parent_run)
    cd = json.loads(Path(a.cam_depth).read_text())
    if not cd.get("model") or not _same_run(Path(cd["model"]), parent_run):
        _refuse(f"cam_depth.json was made from model {cd.get('model')!r}, not from --parent-run {parent_run}")
    cd_names, cd_depth = list(cd["names"]), list(cd["depth"])
    _same_names("cam_depth.json", cd_names, f_names)
    if len(cd_depth) != len(cd_names):
        _refuse(f"cam_depth.json has {len(cd_depth)} depth values for {len(cd_names)} names")
    bad = [n for n, d in zip(cd_names, cd_depth) if not (isinstance(d, (int, float)) and math.isfinite(d) and d > 0)]
    if bad:
        _refuse(f"cam_depth.json depth not finite and > 0 for {bad[:5]} ({len(bad)} cameras)")
    by_name = dict(zip(cd_names, cd_depth))
    depth = [float(by_name[n]) for n in f_names]
    rounds = a.rounds if a.rounds is not None else _rounds_from_pseudo(g.get("pseudo_cams"))
    if rounds is None:
        _refuse("round count unknown: the pseudo_cams file gives none, pass --rounds")
    tool = Path(a.spz_tool) if a.spz_tool else _default_spz_tool()
    if not tool.exists():
        _refuse(f"splat-transform not found at {tool} (pass --spz-tool)")

    import torch
    from afterframe.export.ply import write_gs_ply
    from afterframe.export.support import select_splats
    S = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)["splats"]
    keep = select_splats(S["opacities"], S["scales"], a.max_splats, "volume")
    kt = torch.from_numpy(keep)

    # ---- write: stage inside --out, move into place, scene.json last ----
    out.mkdir(parents=True, exist_ok=True)
    stage = out / ".partial"
    shutil.rmtree(stage, ignore_errors=True)
    stage.mkdir()
    try:
        write_gs_ply(stage / "scene.ply", S["means"][kt].numpy(), S["sh0"][kt].numpy(), S["shN"][kt].numpy(),
                     S["opacities"][kt].numpy(), S["scales"][kt].numpy(), S["quats"][kt].numpy())
        r = subprocess.run([str(tool), "-w", str(stage / "scene.ply"), str(stage / "scene.spz")], capture_output=True, text=True)
        if r.returncode != 0 or not (stage / "scene.spz").exists():
            raise SystemExit(f"export_guess: splat-transform failed ({r.returncode}): {r.stderr[-500:]}")
        sha = names_sha256(f_names)
        meta = {
            "kind": "guess", "label": LABEL, "splats": int(len(keep)),
            "provenance": {"generator": GENERATOR, "licence": LICENCE, "model_run": str(run), "parent_run": str(a.parent_run),
                           "rounds": int(rounds), "pseudo_views": g.get("pseudo_n"), "git_commit": _git_commit()},
            "parent": {"bundle": a.parent_name, "splats": int(fscene["splats"]), "camera_names_sha256": sha},
            "cam_depth": {"names_sha256": sha, "depth": depth},
        }
        (stage / "scene.json").write_text(json.dumps(meta))
        for f in ("scene.ply", "scene.spz", "scene.json"):
            (stage / f).replace(out / f)
    finally:
        shutil.rmtree(stage, ignore_errors=True)
    print(json.dumps({k: v for k, v in meta.items() if k != "cam_depth"} | {"cameras": len(depth)}, indent=1))
    return meta


if __name__ == "__main__":
    main()
