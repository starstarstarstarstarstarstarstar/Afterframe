"""A3 - cameras from a feed-forward model (Depth Anything 3, PyPI 0.1.1, checkpoint DA3-BASE) instead of COLMAP; then A1's trainer.

    build(input_dir, work_dir, *, steps, seed, chunk=0, overlap=8) -> A1Model    # needs the GPU (inference + trainer)
    cameras(input_dir, work_dir, *, chunk, overlap, seed) -> Path                # the camera folder only (GPU: inference)
    compare_to_a1(w2c_a3, a1_w2c, ...) -> dict                                   # known answer B1, with its two controls
    carry_across(npz_dict, i, j, images_dir, ...) -> dict                        # known answer B2

`input_dir` holds symlinks to TRAINING photos only (`a1.check_input_dir` is applied first, exactly as for A1). The model sees image
files and nothing else. Step 1 runs in `.venv-da3` (afterframe/poses/ff_da3.py), step 2 in this environment
(afterframe/poses/ff_to_sfm.py), step 3 is `a1.build(..., reuse_sfm=...)`: A3 = A1 with a different camera folder.

CLI (each prints the numbers it reports):
    python -m afterframe.methods.a3 cameras --images DIR --list FILE --out WORK [--chunk N --overlap K]
    python -m afterframe.methods.a3 b1 --npz X.npz --a1-sfm DIR [--gate OUT.json]     # exit 0 always; the gate file says pass/fail
    python -m afterframe.methods.a3 b2 --npz X.npz --images DIR --png OUT.png
    python -m afterframe.methods.a3 b3 --npz X.npz --a1-sfm DIR
    python -m afterframe.methods.a3 b4 --arm a3|a1 --scene SFM_DIR --list FILE --out RUN [--steps 2000]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from afterframe.methods import a1
from afterframe.poses.sfm import compare_cameras

REPO = Path(__file__).resolve().parents[2]
DA3_PY = REPO / ".venv-da3" / "bin" / "python"
B1_BAR_DEG = 5.0          # PREREG-free wiring bar fixed in the step-41 brief: median rotation difference under 5 degrees


# ----------------------------------------------------------------------------------------------- the method
def cameras(input_dir, work_dir, *, chunk: int = 0, overlap: int = 8, seed: int = 0) -> Path:
    """Photos -> DA3 -> camera folder `work_dir/sfm` (the run_sfm layout). Training photos only."""
    from afterframe.poses.ff_to_sfm import convert
    names = a1.check_input_dir(input_dir)
    work = Path(work_dir)
    work.mkdir(parents=True, exist_ok=True)
    lst = work / "names.txt"
    lst.write_text("\n".join(names) + "\n")
    npz = work / "ff.npz"
    env = dict(os.environ, HF_HUB_DISABLE_TELEMETRY="1", DO_NOT_TRACK="1", OMP_NUM_THREADS="8")
    env.pop("HF_TOKEN", None)
    subprocess.run([str(DA3_PY), str(REPO / "afterframe" / "poses" / "ff_da3.py"), "--images", str(input_dir), "--list", str(lst),
                    "--out", str(npz), "--chunk", str(chunk), "--overlap", str(overlap)], check=True, env=env)
    convert(npz, input_dir, work / "sfm", seed=seed)
    return work / "sfm"


def build(input_dir, work_dir, *, steps: int, seed: int, chunk: int = 0, overlap: int = 8, device="cuda"):
    """input_dir (training photos only) -> DA3 cameras -> A1's trainer on them. Returns an `A1Model` (same loader as A1)."""
    sfm = cameras(input_dir, work_dir, chunk=chunk, overlap=overlap, seed=seed)
    return a1.build(input_dir, work_dir, steps=steps, seed=seed, reuse_sfm=sfm, device=device)


# ----------------------------------------------------------------------------------------------- B1: against A1's cameras
def invert_reading(w2c: np.ndarray) -> np.ndarray:
    """Control 1: the same numbers read as camera-to-world."""
    return np.linalg.inv(w2c)


def flip_axis(w2c: np.ndarray, axis: int = 1) -> np.ndarray:
    """Control 2: the camera's own `axis` (0 x, 1 y, 2 z) flipped (what an OpenGL/OpenCV mix-up does to one axis)."""
    c2w = np.linalg.inv(w2c)
    d = np.eye(4)
    d[axis, axis] = -1
    return np.linalg.inv(c2w @ d)


def compare_to_a1(w2c_a3: np.ndarray, w2c_a1: np.ndarray, bar_deg: float = B1_BAR_DEG) -> dict:
    """Same photos, same order. Best-fit move / rotate / scale of the centres, then the rotation difference per camera."""
    def one(w):
        r = compare_cameras(w, w2c_a1)
        return {"rot_median_deg": r["rot_err_median_deg"], "rot_max_deg": r["rot_err_max_deg"],
                "pos_median_frac_path_extent": r["center_err_median_frac_extent"],
                "pos_max_frac_path_extent": r["center_err_max_frac_extent"], "scale": r["scale"], "n": r["n"]}
    right, inv, flip = one(w2c_a3), one(invert_reading(w2c_a3)), one(flip_axis(w2c_a3, 1))
    return {"right": right, "control_inverse": inv, "control_flip_y": flip, "bar_deg": bar_deg,
            "bar_met": bool(right["rot_median_deg"] < bar_deg),
            "controls_missed_bar": bool(inv["rot_median_deg"] >= bar_deg and flip["rot_median_deg"] >= bar_deg)}


def a1_w2c(sfm_dir, names) -> np.ndarray:
    """A1's cameras (a run_sfm folder) for `names`, in that order. Raises if one is unregistered."""
    import pycolmap
    rec = pycolmap.Reconstruction(str(Path(sfm_dir) / "sparse" / "0"))
    out = []
    for n in names:
        im = rec.find_image_with_name(n)
        if im is None:
            raise ValueError(f"A1 did not register {n}")
        m = np.eye(4)
        m[:3] = im.cam_from_world().matrix()
        out.append(m)
    return np.stack(out)


def load_npz(path) -> dict:
    z = np.load(path, allow_pickle=False)
    return {k: z[k] for k in z.files}


# ----------------------------------------------------------------------------------------------- B2: carry-across
def _psnr(a: np.ndarray, b: np.ndarray) -> float:
    mse = float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))
    return float(10 * np.log10(1.0 / max(mse, 1e-12)))


def _proc_image(path, hw):
    from PIL import Image
    with Image.open(path) as im:
        return np.asarray(im.convert("RGB").resize((int(hw[1]), int(hw[0])), Image.LANCZOS)).astype(np.float64) / 255.0


def lift_and_draw(depth_i, K_i, w2c_i, rgb_i, K_j, w2c_j) -> tuple[np.ndarray, np.ndarray]:
    """Photo i lifted by its depth, drawn into a camera j (nearest point wins). -> (image [h,w,3], landed mask [h,w])."""
    h, w = depth_i.shape
    v, u = np.mgrid[0:h, 0:w]
    z = depth_i.ravel().astype(np.float64)
    ok = np.isfinite(z) & (z > 0)
    x = np.stack([(u.ravel() - K_i[0, 2]) / K_i[0, 0] * z, (v.ravel() - K_i[1, 2]) / K_i[1, 1] * z, z], 1)[ok]
    col = rgb_i.reshape(-1, 3)[ok]
    world = (x - w2c_i[:3, 3]) @ w2c_i[:3, :3]
    cam = world @ w2c_j[:3, :3].T + w2c_j[:3, 3]
    front = cam[:, 2] > 1e-6
    cam, col = cam[front], col[front]
    uj = np.rint(cam[:, 0] / cam[:, 2] * K_j[0, 0] + K_j[0, 2]).astype(int)
    vj = np.rint(cam[:, 1] / cam[:, 2] * K_j[1, 1] + K_j[1, 2]).astype(int)
    inside = (uj >= 0) & (uj < w) & (vj >= 0) & (vj < h)
    uj, vj, col, zc = uj[inside], vj[inside], col[inside], cam[inside, 2]
    order = np.argsort(-zc)                      # far first, so the nearest point is written last
    img = np.zeros((h, w, 3))
    mask = np.zeros((h, w), bool)
    img[vj[order], uj[order]] = col[order]
    mask[vj[order], uj[order]] = True
    return img, mask


def carry_across(d: dict, i: int, j: int, images_dir, far: int | None = None) -> dict:
    """Photo i into photo j with the DA3 cameras, against the control that uses the pose of a FAR photo in place of j's."""
    hw = d["proc_hw"]
    names = [str(n) for n in d["names"]]
    rgb_i, rgb_j = (_proc_image(Path(images_dir) / names[k], hw) for k in (i, j))
    w2c = d["w2c"]
    c = -np.einsum("nji,nj->ni", w2c[:, :3, :3], w2c[:, :3, 3])
    if far is None:
        far = int(np.argmax(np.linalg.norm(c - c[j], axis=1)))
    res = {"i": names[i], "j": names[j], "far": names[far]}
    for tag, pose in (("right", w2c[j]), ("control", w2c[far])):
        img, m = lift_and_draw(d["depth"][i], d["K_proc"][i], w2c[i], rgb_i, d["K_proc"][j], pose)
        res[tag] = {"psnr_db": _psnr(img[m], rgb_j[m]) if m.sum() else float("nan"), "landed_frac": float(m.mean()), "_img": img, "_mask": m}
    res["gain_db"] = res["right"]["psnr_db"] - res["control"]["psnr_db"]
    res["_rgb_i"], res["_rgb_j"] = rgb_i, rgb_j
    return res


def pairs_for(n: int, k: int = 6) -> list[tuple[int, int]]:
    step = max(2, n // k)
    return [(a, a + 1) for a in range(0, step * k, step) if a + 1 < n][:k]


# ----------------------------------------------------------------------------------------------- CLI
def _subset(names: list[str]) -> list[str]:
    """24 training photos: every 7th of the list, plus the last one (161 = 23 x 7 gives 23 by itself)."""
    s = names[::7]
    return s if names[-1] in s else s + [names[-1]]


def _b1(a):
    d = load_npz(a.npz)
    names = [str(n) for n in d["names"]]
    w = a1_w2c(a.a1_sfm, names)
    rep = {"overall": compare_to_a1(d["w2c"], w)}
    chunks = d["chunks"]
    if len(chunks) > 1:
        rep["per_chunk"] = [dict(chunk=[int(lo), int(hi)], **compare_to_a1(d["w2c"][lo:hi], w[lo:hi])["right"]) for lo, hi in chunks]
        rep["seams"] = json.loads(str(d["seams"]))
    ov = rep["overall"]
    print(f"B1 n={ov['right']['n']} rot_median_deg={ov['right']['rot_median_deg']:.3f} rot_max_deg={ov['right']['rot_max_deg']:.2f} "
          f"pos_median_frac_path_extent={ov['right']['pos_median_frac_path_extent']:.4f} scale={ov['right']['scale']:.4f}")
    for k in ("control_inverse", "control_flip_y"):
        print(f"B1 {k} rot_median_deg={ov[k]['rot_median_deg']:.2f} pos_median_frac={ov[k]['pos_median_frac_path_extent']:.4f}")
    print(f"B1 bar (rotation median < {ov['bar_deg']} deg): {'MET' if ov['bar_met'] else 'MISSED'}; controls both miss it: {ov['controls_missed_bar']}")
    for pc in rep.get("per_chunk", []):
        print(f"B1 chunk {pc['chunk']} rot_median_deg={pc['rot_median_deg']:.3f} pos_median_frac={pc['pos_median_frac_path_extent']:.4f}")
    for s in rep.get("seams", []):
        print("B1 seam", json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}))
    rep["gate"] = "PASS" if (ov["bar_met"] and ov["controls_missed_bar"]) else "FAIL"
    print("B1 GATE", rep["gate"])
    if a.gate:
        Path(a.gate).parent.mkdir(parents=True, exist_ok=True)
        Path(a.gate).write_text(json.dumps(rep, indent=1))


def _b2(a):
    from PIL import Image
    d = load_npz(a.npz)
    n = len(d["names"])
    rows, first = [], None
    for (i, j) in pairs_for(n):
        r = carry_across(d, i, j, a.images)
        first = first or r
        rows.append(r)
        print(f"B2 {r['i']} -> {r['j']}  right {r['right']['psnr_db']:.2f} dB (landed {r['right']['landed_frac']:.2f})  "
              f"control(pose of {r['far']}) {r['control']['psnr_db']:.2f} dB (landed {r['control']['landed_frac']:.2f})  gain {r['gain_db']:.2f}")
    wins = sum(1 for r in rows if r["gain_db"] >= 3.0)
    print(f"B2 bar (right beats control by 3 dB on at least 5 of 6): {wins}/{len(rows)} -> {'MET' if wins >= 5 and len(rows) == 6 else 'MISSED'}")
    if a.png:
        panels = [first["_rgb_i"], first["right"]["_img"], first["_rgb_j"], first["control"]["_img"]]
        Image.fromarray((np.concatenate(panels, 1) * 255 + 0.5).astype(np.uint8)).save(a.png)
        print("B2 picture:", a.png, "(photo i | carried with DA3 pose of j | real photo j | carried with a far photo's pose)")


def _b3(a):
    d = load_npz(a.npz)
    import pycolmap
    rec = pycolmap.Reconstruction(str(Path(a.a1_sfm) / "sparse" / "0"))
    cam = next(iter(rec.cameras.values()))
    fa = float(np.mean(cam.params[:2]))
    W, H = cam.width, cam.height
    ok = (int(d["orig_wh"][0][0]), int(d["orig_wh"][0][1])) == (W, H)
    fx, fy = float(np.median(d["K"][:, 0, 0])), float(np.median(d["K"][:, 1, 1]))
    print(f"B3 DA3 fx={fx:.2f} fy={fy:.2f} (median over photos, photo size {d['orig_wh'][0].tolist()}); A1 f={fa:.2f} (size {[W, H]}, same size: {ok}); "
          f"ratio DA3/A1 = {np.mean([fx, fy]) / fa:.4f}; DA3 fx range {d['K'][:, 0, 0].min():.1f}-{d['K'][:, 0, 0].max():.1f}")


def _b4(a):
    names = [l.strip() for l in Path(a.list).read_text().splitlines() if l.strip()]
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "none.txt").write_text("")
    env = dict(os.environ, CUDA_HOME="/usr/local/cuda", PATH="/usr/local/cuda/bin:" + os.environ["PATH"])
    py = sys.executable
    subprocess.run([py, "-m", "afterframe.recon.train_gsplat", "--scene", a.scene, "--images", "images", "--steps", str(a.steps), "--seed", "0",
                    "--out", str(out / "model"), "--train-list", a.list, "--test-list", str(out / "none.txt")], check=True, env=env)
    six = names[::4][:6]
    cfgp = out / "model" / "config.json"
    cfg = json.loads(cfgp.read_text())
    cfg["test_names"] = six                      # render-only scores THESE photos, which were trained on (wiring check, not a result)
    cfgp.write_text(json.dumps(cfg, indent=1))
    subprocess.run([py, "-m", "afterframe.recon.train_gsplat", "--out", str(out / "model"), "--render-only"], check=True, env=env)
    m = json.loads((out / "model" / "metrics.json").read_text())
    per = {k: v["psnr"] for k, v in m["per_image"].items()}
    print(f"B4 arm={a.arm} steps={a.steps} train={len(names)} training-photo PSNR on {len(six)} of them: mean {np.mean(list(per.values())):.2f} dB; "
          f"per photo {json.dumps({k: round(v, 2) for k, v in per.items()})}; peak_vram_gib={m.get('peak_vram_gib')} wall_seconds={m.get('wall_seconds')}")
    (out / "b4.json").write_text(json.dumps({"arm": a.arm, "mean_psnr": float(np.mean(list(per.values()))), "per": per}, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("cameras")
    c.add_argument("--images", required=True); c.add_argument("--list", required=True); c.add_argument("--out", required=True)
    c.add_argument("--chunk", type=int, default=0); c.add_argument("--overlap", type=int, default=8); c.add_argument("--seed", type=int, default=0)
    b1 = sub.add_parser("b1"); b1.add_argument("--npz", required=True); b1.add_argument("--a1-sfm", required=True); b1.add_argument("--gate")
    b2 = sub.add_parser("b2"); b2.add_argument("--npz", required=True); b2.add_argument("--images", required=True); b2.add_argument("--png")
    b3 = sub.add_parser("b3"); b3.add_argument("--npz", required=True); b3.add_argument("--a1-sfm", required=True)
    b4 = sub.add_parser("b4")
    b4.add_argument("--arm", required=True); b4.add_argument("--scene", required=True); b4.add_argument("--list", required=True)
    b4.add_argument("--out", required=True); b4.add_argument("--steps", type=int, default=2000)
    a = ap.parse_args(argv)
    if a.cmd == "cameras":
        names = [l.strip() for l in Path(a.list).read_text().splitlines() if l.strip()]
        d = Path(a.out) / "input"
        a1.make_input_dir(a.images, names, d)
        print(cameras(d, a.out, chunk=a.chunk, overlap=a.overlap, seed=a.seed))
    else:
        {"b1": _b1, "b2": _b2, "b3": _b3, "b4": _b4}[a.cmd](a)


if __name__ == "__main__":
    main()
