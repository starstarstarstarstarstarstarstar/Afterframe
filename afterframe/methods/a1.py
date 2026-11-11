"""A1 - the baseline of PREREG section 6: cameras estimated from the TRAINING photos alone, then the stock trainer.

    build(input_dir, work_dir, *, steps, seed) -> A1Model        # the step-08 interface; needs the GPU (trainer)
    A1Model.load(run_dir, given_names) -> A1Model                # a finished run (what the evaluator uses)
    fit_report(a1_c2w, ref_c2w) -> dict                          # the evaluator's side: reference -> A1 frame

`input_dir` holds symlinks to the training photos ONLY (the evaluator side makes it and calls `check_input_dir`).
The adapter is never handed a test name, a reference pose, a reference intrinsic or the scene's `sparse/` folder: it
sees image files, nothing else. Camera estimation is `afterframe.poses.sfm.run_sfm` with its defaults (nothing tuned);
the trainer is `afterframe.recon.train_gsplat` run on the resulting folder with an EMPTY test list.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from afterframe.eval import align
from afterframe.methods.splat_model import SplatModel

IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".JPG", ".JPEG", ".PNG")
MIN_REGISTERED = 3      # fewer registered photos than this -> A1 fails the scene and is scored as the floor (PREREG 4)
SFM_DEFAULTS = {"seed": 0, "mapper": "incremental", "camera_model": "PINHOLE"}


def check_input_dir(input_dir, expected_names=None) -> list[str]:
    """Sorted listing of `input_dir`. Raises on a stray file, a sub-folder, a non-image, or (when `expected_names` is
    given) any difference from it. This is the guard against a test photo or a reference file reaching the adapter."""
    d = Path(input_dir)
    names = sorted(p.name for p in d.iterdir())
    for p in sorted(d.iterdir()):
        if p.is_dir() or p.suffix not in IMAGE_SUFFIXES:
            raise ValueError(f"input_dir may hold training photos only; found {p.name!r}")
    if expected_names is not None and names != sorted(expected_names):
        extra, missing = sorted(set(names) - set(expected_names)), sorted(set(expected_names) - set(names))
        raise ValueError(f"input_dir listing != the split's train list; stray={extra[:5]} missing={missing[:5]}")
    return names


def make_input_dir(image_dir, train_names, input_dir) -> Path:
    """Evaluator side: symlink the training photos (and nothing else) into `input_dir`."""
    d = Path(input_dir)
    d.mkdir(parents=True, exist_ok=True)
    for n in train_names:
        dst = d / n
        if not dst.exists():
            os.symlink((Path(image_dir) / n).resolve(), dst)
    check_input_dir(d, train_names)
    return d


def sfm_matches(sfm_dir, names, *, seed=0) -> bool:
    """True when an existing step-13 output folder was made from exactly `names` with the defaults (so it may be reused)."""
    d = Path(sfm_dir)
    try:
        rec = json.loads((d / "sfm.json").read_text())
        have = sorted(p.name for p in (d / "images").iterdir())
    except (OSError, ValueError):
        return False
    return (have == sorted(names) and rec.get("images_given") == len(names) and rec.get("seed") == seed
            and all(rec.get(k) == v for k, v in SFM_DEFAULTS.items() if k != "seed"))


class A1Model(SplatModel):
    """A SplatModel trained on A1's own cameras. `train_c2w` is in A1's frame; `failed_names` = training photos the
    camera estimation did not register (they are still 'filmed': A1 answers for them)."""
    failed_names: list[str]
    given_names: list[str]
    train_K: np.ndarray

    @classmethod
    def load(cls, run_dir, given_names, device="cuda") -> "A1Model":
        from afterframe.ingest.colmap_scene import load_colmap_scene
        m = cls.from_run(run_dir, device)
        cfg = json.loads((Path(run_dir) / "config.json").read_text())
        scene = load_colmap_scene(cfg["scene"], cfg["images"])
        m.train_K = scene.K[[scene.index(n) for n in m.train_names]]
        m.given_names = list(given_names)
        m.failed_names = sorted(set(given_names) - set(m.train_names))
        stray = sorted(set(m.train_names) - set(given_names))
        if stray:
            raise ValueError(f"A1 model trained on photos outside the given list: {stray[:5]}")
        return m


def build(input_dir, work_dir, *, steps: int, seed: int, reuse_sfm=None, device="cuda") -> A1Model:
    """input_dir (training photos only) -> cameras (run_sfm defaults) -> stock trainer on every registered photo.
    `reuse_sfm`: an existing run_sfm folder; used only if `sfm_matches` (same names, same defaults, same seed)."""
    from afterframe.poses.sfm import run_sfm
    names = check_input_dir(input_dir)
    work = Path(work_dir)
    sfm = work / "sfm"
    if reuse_sfm is not None and sfm_matches(reuse_sfm, names, seed=seed):
        sfm = Path(reuse_sfm)
    else:
        run_sfm(Path(input_dir), names, sfm, seed=seed)
    rec = json.loads((sfm / "sfm.json").read_text())
    if rec["images_registered"] < MIN_REGISTERED:
        raise RuntimeError(f"A1 failed: {rec['images_registered']}/{len(names)} photos registered "
                           f"(< {MIN_REGISTERED}); the scene is scored as the floor")
    from afterframe.ingest.colmap_scene import load_colmap_scene
    scene = load_colmap_scene(sfm, "images")
    lists = work / "lists"
    lists.mkdir(parents=True, exist_ok=True)
    (lists / "train.txt").write_text("\n".join(scene.names) + "\n")
    (lists / "none.txt").write_text("")
    out = work / "model"
    subprocess.run([sys.executable, "-m", "afterframe.recon.train_gsplat", "--scene", str(sfm), "--images", "images",
                    "--steps", str(steps), "--seed", str(seed), "--out", str(out),
                    "--train-list", str(lists / "train.txt"), "--test-list", str(lists / "none.txt")], check=True)
    return A1Model.load(out, names, device)


# ----------------------------------------------------------------------------------- the evaluator's fit report
def fit_report(a1_c2w, ref_c2w) -> dict:
    """Best-fit reference -> A1 similarity from the REGISTERED photos' camera centres (same order), and what to print.

    Residuals are over ALL registered photos after the (robust) fit, in reference units as a fraction of the
    reference scene extent. `det_unforced` is the sign of the least-squares rotation BEFORE any reflection is
    forbidden: -1 means the two camera sets are mirror images of each other (a failure); the rotation actually
    used (`det`) is always +1."""
    a1_c2w, ref_c2w = np.asarray(a1_c2w, dtype=np.float64), np.asarray(ref_c2w, dtype=np.float64)
    n = len(a1_c2w)
    out = {"photos_used": n, "failed": False, "reason": None}
    if n < MIN_REGISTERED:
        out.update(failed=True, reason=f"only {n} registered photos (< {MIN_REGISTERED})")
        return out
    sim = align.align_cameras(a1_c2w, ref_c2w)
    r, m = ref_c2w[:, :3, 3], a1_c2w[:, :3, 3]
    extent = float(np.linalg.norm(r - r.mean(0), axis=1).max())
    res = np.linalg.norm(sim.apply(r) - m, axis=1) / sim.s / extent
    cov = (m - m.mean(0)).T @ (r - r.mean(0)) / n
    U, _, Vt = np.linalg.svd(cov)
    det_unforced = float(np.sign(np.linalg.det(U) * np.linalg.det(Vt)))
    out.update(sim=sim, scale=float(sim.s), det=float(np.linalg.det(sim.R)), det_unforced=det_unforced,
               centre_resid_median_frac=float(np.median(res)), centre_resid_max_frac=float(res.max()),
               rms_frac_kept=float(sim.rms_frac), n_kept=int(sim.n_used), ref_extent=extent)
    if det_unforced < 0:
        out.update(failed=True, reason="mirror-image fit (determinant of the unforced rotation is -1)")
    return out


def printable(rep: dict) -> dict:
    return {k: v for k, v in rep.items() if k != "sim"}


def median_neighbour_spacing(c2w) -> float:
    """Median over cameras of the distance to the nearest other camera (method units)."""
    c = np.asarray(c2w, dtype=np.float64)[:, :3, 3]
    d = np.linalg.norm(c[:, None] - c[None], axis=-1)
    np.fill_diagonal(d, np.inf)
    return float(np.median(d.min(1)))
