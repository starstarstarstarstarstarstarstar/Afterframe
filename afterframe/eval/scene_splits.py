"""Both benchmark arms of a registered scene, built only from `afterframe.eval.splits` (nothing new is decided here).

    arms(name) -> {"on_path": (train, test), "off_path": (train, test), "info": {...}}

One-pass scene (PREREG section 2): on_path = canonical_split("every8"), off_path = offpath_split(...) (info kept).
Two-pass scene: ONE train list = pass A minus every 8th pass-A image; on_path test = those held-out pass-A images;
off_path test = pass B (every k-th by sorted name, k = ceil(n/200), when pass B has more than 200 images).
Both arms share the train list. `two_pass` is called so an overlap between train and test raises.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from afterframe.eval import splits

MAX_OFFPATH_TEST = 200


def arms_one_pass(name: str, names, w2c, seed: int = 0) -> dict:
    on = splits.canonical_split("every8", name, names, w2c, seed)
    tr, te, info = splits.offpath_split(name, names, w2c, seed)
    return {"on_path": on, "off_path": (tr, te), "info": dict(info, kind="one-pass", shared_train=False)}


def arms_two_pass(name: str, pass_a, pass_b) -> dict:
    if not pass_a or not pass_b:
        raise ValueError(f"{name}: two-pass scene without documented passes (passes is null)")
    splits.two_pass(pass_a, pass_b)                       # A and B must not overlap
    train, test_a = splits.holdout_every(pass_a, 8)
    b = sorted(pass_b)
    k = max(1, math.ceil(len(b) / MAX_OFFPATH_TEST)) if len(b) > MAX_OFFPATH_TEST else 1
    test_b = b[::k]
    splits.two_pass(train, test_b)                        # raises on any leak
    splits.two_pass(train, test_a)
    info = dict(kind="two-pass", shared_train=True, n_pass_a=len(pass_a), n_pass_b=len(pass_b), n_train=len(train),
                n_on_path_test=len(test_a), n_off_path_test=len(test_b), offpath_thinning_k=k, offpath=True,
                rule="pass B", ratio_sector=None, ratio_ball=None)
    return {"on_path": (train, test_a), "off_path": (train, test_b), "info": info}


def arms(name: str, seed: int = 0) -> dict:
    """Load the scene's cameras (registry.scene_dir) and build both arms. For two-pass scenes the passes come from
    scene_meta.json; null passes raise."""
    from afterframe.ingest import registry
    from afterframe.ingest.colmap_scene import load_colmap_scene
    kind = registry.capture_kind(name)
    d, folder = registry.scene_dir(name)
    sc = load_colmap_scene(d, images=folder)
    if kind == "one-pass":
        return arms_one_pass(name, sc.names, sc.w2c, seed)
    meta = json.loads((Path(d) / "scene_meta.json").read_text())
    p = meta.get("passes")
    if not p:
        raise ValueError(f"{name}: two-pass scene whose passes are null in scene_meta.json")
    return arms_two_pass(name, p["A"], p["B"])
