"""Own cameras (the baseline A1's cameras) for any DEV scene, by registry name.

    python -m afterframe.poses.sfm_dev --name NAME --arm on_path|off_path --seed S [--out DIR] [--threads 8]
        [--force] [--print-dir] [--report]

Training list = `scene_splits.arms(NAME)[arm][0]`, sorted: the arm's TRAINING photos only. Camera estimation is
`afterframe.poses.sfm.run_sfm` with its defaults on every scene (same camera model, same mapper, exhaustive matching,
nothing tuned per scene). A scene where registration is poor is a result (A1 is scored as the floor there), not a bug.
`own_dir` is the ONE place that decides which folder a run lives in. DEV scenes only: any other name is refused
(exit 2, one line) before a scene file is opened.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SFM_ROOT = "runs/sfm"
ARMS = ("on_path", "off_path")
ONE_PASS_FOLDER = {"on_path": "every8", "off_path": "sector"}
TWO_PASS_FOLDER = "pass_a"
SEED_SCENES = 4


def refuse_unless_dev(name: str) -> dict:
    """The registry row of a usable DEV scene, else ValueError with one line (raised before any scene file is read)."""
    from afterframe.ingest import registry
    row = registry.row(name)                      # a pool / unknown name raises here
    if row["set"] != "DEV" and not (row["set"] == "TEST" and registry.is_sealed_id(name)):   # a TEST row only came through the door
        raise ValueError(f"{name}: registry set is {row['set']}, not DEV - refused")
    if not row["usable"]:
        raise ValueError(f"{name}: DEV scene is not usable ({row['usable_note']}) - refused")
    return row


def own_dir(name: str, arm: str, seed: int = 0, root: str = SFM_ROOT) -> Path:
    """Folder of the own-camera run. One-pass: `<root>/<name>/<every8|sector>` (seed 0, the layout of the ten runs
    that already exist); two-pass: ONE folder `<root>/<name>/pass_a` for both arms (one training list); seed S > 0
    appends `_s<S>`. Uses the registry's capture kind only."""
    from afterframe.ingest import registry
    if arm not in ARMS:
        raise ValueError(f"arm must be one of {ARMS}, got {arm!r}")
    if int(seed) < 0:
        raise ValueError("seed must be >= 0")
    kind = registry.capture_kind(name)
    leaf = ONE_PASS_FOLDER[arm] if kind == "one-pass" else TWO_PASS_FOLDER
    if seed:
        leaf += f"_s{int(seed)}"
    return registry._where(name, "sfm", root) / leaf


A1_ROOT = "runs/a1"


def a1_dir(name: str, arm: str, seed: int = 0, root: str = A1_ROOT) -> Path:
    """Where a finished A1 chain writes its scores: `<root>/<name>/<leaf>/seed<S>` with leaf every8|sector for a
    one-pass scene (garden's existing layout) and on_path|off_path for a two-pass scene."""
    from afterframe.ingest import registry
    if arm not in ARMS:
        raise ValueError(f"arm must be one of {ARMS}, got {arm!r}")
    leaf = ONE_PASS_FOLDER[arm] if registry.capture_kind(name) == "one-pass" else arm
    return registry._where(name, "a1", root) / leaf / f"seed{int(seed)}"


def a1_model_dir(name: str, arm: str, seed: int = 0, root: str = A1_ROOT) -> Path:
    """The trained A1 model. One-pass: `<a1_dir>/model`. Two-pass: both arms share ONE training list, so one model
    `<root>/<name>/pass_a/seed<S>/model` serves both (the second chain finds it finished and only scores)."""
    from afterframe.ingest import registry
    if registry.capture_kind(name) == "one-pass":
        return a1_dir(name, arm, seed, root) / "model"
    return registry._where(name, "a1", root) / TWO_PASS_FOLDER / f"seed{int(seed)}" / "model"


def train_list(name: str, arm: str) -> list[str]:
    from afterframe.eval import scene_splits
    return sorted(scene_splits.arms(name)[arm][0])


def seed_scenes() -> list[str]:
    """PREREG section 11: the first four DEV scenes (usable) in ASCII order of dataset/scene."""
    from afterframe.ingest import registry
    names = registry.scenes(set="DEV", usable_only=True)
    keyed = sorted(names, key=lambda n: f"{registry.row(n)['dataset']}/{n}")
    return keyed[:SEED_SCENES]


def run(name: str, arm: str, seed: int, out=None, threads: int = 8, force: bool = False) -> dict:
    from afterframe.ingest import registry
    from afterframe.poses.sfm import run_sfm
    refuse_unless_dev(name)
    out = Path(out) if out else ROOT / own_dir(name, arm, seed)
    if (out / "sfm.json").exists() and not force:
        print(f"skip: {out}/sfm.json exists")
        return json.loads((out / "sfm.json").read_text())
    train = train_list(name, arm)
    d, folder = registry.scene_dir(name)
    info = run_sfm(Path(d) / folder, train, out, seed=int(seed), num_threads=min(int(threads), 8))
    return info


def fit_summary(name: str, arm: str, seed: int = 0, out=None) -> dict:
    """Evaluator side: the own cameras against the reference cameras, plus the control (reference rolled by one image)."""
    from afterframe.ingest import registry
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.methods import a1 as A1
    refuse_unless_dev(name)
    out = Path(out) if out else ROOT / own_dir(name, arm, seed)
    est = load_colmap_scene(out, "images")
    d, folder = registry.scene_dir(name)
    ref = load_colmap_scene(d, images=folder)
    given = train_list(name, arm)
    ref_c2w = np.linalg.inv(ref.w2c[[ref.index(n) for n in est.names]])
    est_c2w = np.linalg.inv(est.w2c)
    rep = A1.printable(A1.fit_report(est_c2w, ref_c2w))
    ctl = A1.printable(A1.fit_report(est_c2w, np.roll(ref_c2w, 1, axis=0)))
    return {"name": name, "arm": arm, "seed": seed, "registered": len(est.names), "given": len(given),
            "fit": rep, "control_rolled_by_one": ctl}


def main(argv=None) -> int:
    from afterframe.ingest import registry
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--arm", required=True, choices=ARMS)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--out", default=None)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--print-dir", action="store_true", help="print the folder rule's answer and stop")
    ap.add_argument("--print-a1-dir", action="store_true")
    ap.add_argument("--print-model-dir", action="store_true")
    ap.add_argument("--print-mask-dir", action="store_true")
    ap.add_argument("--print-dev-dir", action="store_true", help="the scene's `dev` folder (lists, all-images model)")
    ap.add_argument("--print-refgeom-dir", action="store_true", help="the scene's `refgeom` folder (depth, masks)")
    ap.add_argument("--refgeom-root", default="runs/refgeom")
    ap.add_argument("--check-list", default=None, help="exit 0 only if FILE holds exactly the arm's training list")
    ap.add_argument("--write-registered-list", default=None,
                    help="write the arm's training photos that the own cameras registered to FILE (one per line)")
    ap.add_argument("--report", action="store_true", help="after the run, print the fit against the reference cameras")
    a = ap.parse_args(argv)
    try:
        registry.refuse_bare_in_sealed(a.name)
        if a.print_dev_dir or a.print_refgeom_dir:
            registry.row(a.name)                  # folders only: registered (or drawn) is enough, usability is not asked
        else:
            refuse_unless_dev(a.name)
    except (ValueError, KeyError) as e:
        print(f"REFUSED {a.name}: {e}")
        return 2
    if a.print_dir:
        print(own_dir(a.name, a.arm, a.seed))
        return 0
    if a.print_dev_dir:
        print(registry._where(a.name, "dev"))
        return 0
    if a.print_refgeom_dir:
        print(registry._where(a.name, "refgeom", a.refgeom_root))
        return 0
    if a.print_a1_dir:
        print(a1_dir(a.name, a.arm, a.seed))
        return 0
    if a.print_model_dir:
        print(a1_model_dir(a.name, a.arm, a.seed))
        return 0
    if a.print_mask_dir:
        from afterframe.eval import refgeom_scene
        print(refgeom_scene.arm_dirs(a.name, a.refgeom_root)[a.arm])
        return 0
    if a.check_list:
        have = sorted(x for x in Path(a.check_list).read_text().split("\n") if x)
        want = train_list(a.name, a.arm)
        if have != want:
            print(f"LIST MISMATCH {a.check_list}: file {len(have)} names, rule {len(want)}; "
                  f"only in file {sorted(set(have) - set(want))[:3]}, only in rule {sorted(set(want) - set(have))[:3]}")
            return 1
        return 0
    if a.write_registered_list:
        from afterframe.ingest.colmap_scene import load_colmap_scene
        own = ROOT / own_dir(a.name, a.arm, a.seed)
        got = set(load_colmap_scene(own, "images").names)
        reg = [n for n in train_list(a.name, a.arm) if n in got]
        Path(a.write_registered_list).write_text("".join(n + "\n" for n in reg))
        print(f"{len(reg)} registered of {len(train_list(a.name, a.arm))}")
        return 0
    info = run(a.name, a.arm, a.seed, a.out, a.threads, a.force)
    print(json.dumps({k: info[k] for k in ("images_given", "images_registered", "seconds", "focal_estimated_px")}))
    if a.report:
        print(json.dumps(fit_summary(a.name, a.arm, a.seed, a.out), indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
