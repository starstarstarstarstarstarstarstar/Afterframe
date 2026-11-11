"""A2 - the stock pipeline plus cheap fixes, each behind a switch (afterframe/recon/train_a2.py; docs/A2.md).

    build(input_dir, work_dir, *, steps, seed, switches, cap=None, reuse_sfm=None) -> A2Model     # mirrors a1.build
    A2Model.load(run_dir, given_names)                                                            # a finished run
    python -m afterframe.methods.a2 score <run_scene arguments>                                   # scores an A2 run

Cameras are A1's (same `run_sfm` defaults, same reuse rule); only the trainer differs. A2 sees training photos only.
HOW THE SCORER LEARNS OF `--aa`: `afterframe/eval` is not edited. `run_scene` loads the model with `A1.A1Model.load(...)`; the `score`
entry point below wraps that one call so a model whose config.json says rasterize_mode == "antialiased" gets an INSTANCE-level
`render` that uses that mode (the stock-reference model and every null keep the classic one). Run `run_scene` directly on an
`--aa` model and it is scored in the classic mode - a mismatch; use `score`.
"""
from __future__ import annotations

import json
import subprocess
import sys
import types
from pathlib import Path

from afterframe.methods import a1
from afterframe.methods.a1 import MIN_REGISTERED, check_input_dir, sfm_matches

SWITCHES = ("mcmc", "aa", "exposure", "prune_support")


class A2Model(a1.A1Model):
    pass


def _attach_mode_from(model, run_dir):
    """Give `model` a render() in the rasterize mode its config.json records (no-op for classic)."""
    cfg = json.loads((Path(run_dir) / "config.json").read_text())
    mode = cfg.get("rasterize_mode", "classic")
    model.rasterize_mode = mode
    if mode != "classic":
        from afterframe.methods.splat_model import _t
        from afterframe.recon.train_a2 import render_mode

        def render(self, K, w2c, width, height):
            w, k = _t(w2c, self.device, (1, 4, 4)), _t(K, self.device, (1, 3, 3))
            rgb, alpha, _ = render_mode(self.splats, w, k, int(width), int(height), self.sh_degree, mode)
            return {"rgb": rgb[0], "alpha": alpha[0, ..., 0]}
        model.render = types.MethodType(render, model)
    return model


def load(run_dir, given_names, device="cuda") -> A2Model:
    m = A2Model.load(run_dir, given_names, device)
    m.run_dir = str(run_dir)
    return _attach_mode_from(m, run_dir)


def build(input_dir, work_dir, *, steps: int, seed: int, switches: dict | None = None, cap: int | None = None,
          reuse_sfm=None, device="cuda") -> A2Model:
    """input_dir (training photos only) -> cameras (A1's: run_sfm defaults, reused if `sfm_matches`) -> train_a2."""
    from afterframe.poses.sfm import run_sfm
    sw = {k: False for k in SWITCHES} | {"prune_support": 0} | dict(switches or {})
    bad = set(sw) - set(SWITCHES)
    if bad:
        raise ValueError(f"unknown switches {sorted(bad)}; the list is fixed: {SWITCHES}")
    if sw["mcmc"] and not cap:
        raise ValueError("mcmc needs cap = the splat count A1 ended with on this scene and arm")
    names = check_input_dir(input_dir)
    work = Path(work_dir)
    sfm = work / "sfm"
    if reuse_sfm is not None and sfm_matches(reuse_sfm, names, seed=seed):
        sfm = Path(reuse_sfm)
    else:
        run_sfm(Path(input_dir), names, sfm, seed=seed)
    rec = json.loads((sfm / "sfm.json").read_text())
    if rec["images_registered"] < MIN_REGISTERED:
        raise RuntimeError(f"A2 failed: {rec['images_registered']}/{len(names)} photos registered (< {MIN_REGISTERED})")
    from afterframe.ingest.colmap_scene import load_colmap_scene
    scene = load_colmap_scene(sfm, "images")
    lists = work / "lists"
    lists.mkdir(parents=True, exist_ok=True)
    (lists / "train.txt").write_text("\n".join(scene.names) + "\n")
    (lists / "none.txt").write_text("")
    out = work / "model"
    cmd = [sys.executable, "-m", "afterframe.recon.train_a2", "--scene", str(sfm), "--images", "images", "--steps", str(steps),
           "--seed", str(seed), "--out", str(out), "--train-list", str(lists / "train.txt"), "--test-list", str(lists / "none.txt")]
    if sw["mcmc"]:
        cmd += ["--mcmc", "--cap", str(int(cap))]
    if sw["aa"]:
        cmd += ["--aa"]
    if sw["exposure"]:
        cmd += ["--exposure"]
    if sw["prune_support"]:
        cmd += ["--prune-support", str(int(sw["prune_support"]))]
    subprocess.run(cmd, check=True)
    return load(out, names, device)


def score(argv):
    """run_scene, with A2 runs loaded through `load` (so the recorded rasterize mode is used)."""
    from afterframe.eval import run_scene
    orig = a1.A1Model.load.__func__

    def patched(cls, run_dir, given_names, device="cuda"):
        return _attach_mode_from(orig(cls, run_dir, given_names, device), run_dir)
    a1.A1Model.load = classmethod(patched)
    try:
        run_scene.main(argv)
    finally:
        a1.A1Model.load = classmethod(orig)


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] != "score":
        raise SystemExit(__doc__)
    score(sys.argv[2:])
