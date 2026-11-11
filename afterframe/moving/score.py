"""Score the moving-scene methods on counted pixels: all / still only / moving only.

    .venv/bin/python -m afterframe.moving.score --scene paper-windmill --methods ntime,d0 --known [--every 1] [--limit N] [--cpu]
    .venv/bin/python -m afterframe.moving.score --tables            # merges runs/moving/lane/*/scores_*.json into docs/MOVING_DEV.md
Metrics are imported from the static lane (afterframe.eval.curves.masked_scores = composite LPIPS / SSIM, masked PSNR) and
PSNR is capped per image (metrics.cap_psnr). Every number is "DEV, descriptive, 2 scenes".
Still-reconstruction rows come from renders in runs/moving/lane/<scene>/still/render/<test frame>.png (method `still`).
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np
import torch

from afterframe.eval import curves
from afterframe.eval import metrics as EM
from afterframe.moving import masks as MK
from afterframe.moving.scenes import LABEL, ROOT, EvalReader, MethodReader

LANE = ROOT / "runs" / "moving" / "lane"
MASKS = ("all", "still", "moving")
METHODS = ("ntime", "d0", "still")


def score_pred(pred: np.ndarray, gt: np.ndarray, counted: np.ndarray, moving: np.ndarray, holes: np.ndarray) -> dict:
    """pred/gt (H,W,3) float arrays, counted/moving/holes (H,W) bool. -> {"all"|"still"|"moving": {psnr (capped), ssim, lpips, n},
    "hole_share": share of counted pixels the method left as holes (already filled with the mean colour in `pred`)}"""
    p = torch.from_numpy(np.ascontiguousarray(pred)).float()
    g = torch.from_numpy(np.ascontiguousarray(gt)).float()
    out = {}
    for k, m in MK.split_counted(counted, moving).items():
        s = curves.masked_scores(p, g, torch.from_numpy(m))
        if s["n_pixels"]:
            s["psnr"] = EM.cap_psnr(s["psnr"])
        out[k] = s
    out["hole_share"] = float((holes & counted).sum() / max(1, counted.sum()))
    return out


def counts(entry: dict, k: str, n_all_pixels: int) -> bool:
    """An image counts for a mask when it holds >= 2% of all the image's pixels (the static lane's rule)."""
    return entry[k]["n_pixels"] >= EM.MIN_BAND_FRAC * n_all_pixels


def _arr(x):
    return np.asarray(x, np.float32)


def predictions(method: str, scene: str, rd: MethodReader, name: str, mean_rgb):
    from PIL import Image
    if method == "ntime":
        from afterframe.moving.nulls import n_time
        return n_time(rd, name)
    if method == "d0":
        from afterframe.moving.d0 import d0
        return d0(rd, name, mean_rgb)
    if method == "still":
        p = LANE / scene / "still" / "render" / f"{name}.png"
        img = np.asarray(Image.open(p).convert("RGB"), np.float32) / 255.0
        return img, np.zeros(img.shape[:2], bool)
    raise ValueError(method)


def run(scene: str, methods: list[str], every: int = 1, limit: int | None = None, known: bool = False, out_suffix: str | None = None) -> dict:
    ev = EvalReader(scene)
    rd = MethodReader(scene)
    bgs = {c: np.load(LANE / scene / f"bg_cam{c}.npy", allow_pickle=False) for c in (1, 2)}
    mean_rgb = rd.train_mean_rgb()
    tests = ev.test_frames()
    sel = [f for i, f in enumerate(tests) if i % every == 0][:limit]
    MK.check_pairing([ev.pair(f).time_id for f in sel], [f.time_id for f in sel])
    res = {"scene": scene, "label": LABEL, "T": MK.T_MOVING, "every": every, "n_scored": len(sel), "mean_rgb": mean_rgb.tolist(), "methods": {}}
    t0 = time.time()
    for m in methods:
        rows = {}
        for f in sel:
            gt = ev.image(f.name)
            cov = ev.covisible(f.name)
            mv = MK.moving_mask(gt, bgs[f.cam])
            pred, holes = predictions(m, scene, rd, f.name, mean_rgb)
            sc = score_pred(_arr(pred), gt, cov, mv, holes)
            sc["cam"], sc["time_id"], sc["n_pixels"] = f.cam, f.time_id, int(cov.size)
            rows[f.name] = sc
        res["methods"][m] = rows
        if out_suffix is not None:  # written as soon as a method finishes (a timed-out job keeps what it finished)
            part = {k: v for k, v in res.items() if k != "methods"} | {"methods": {m: rows}}
            (LANE / scene / f"scores_{m}{out_suffix}.json").write_text(json.dumps(part))
        print(f"[{LABEL}] {scene} {m}: {len(rows)} frames in {time.time() - t0:.0f}s", flush=True)
    if known:
        res["known"] = known_answers(ev, bgs, mean_rgb, sel[::10])
    return res


def known_answers(ev: EvalReader, bgs, mean_rgb, sel) -> dict:
    """Real test frame -> the cap; the OTHER fixed camera's frame at the same instant -> far lower; all holes (the mean colour
    everywhere) -> exactly the mean-colour floor. Mean PSNR (all counted pixels) over the frames that have both cameras (the caller passes every 10th scored frame)."""
    tests = {(f.cam, f.time_id): f for f in ev.test_frames()}
    out = {"real_frame": [], "other_camera": [], "all_holes": [], "floor_constant_image": []}
    for f in sel:
        o = tests.get((3 - f.cam, f.time_id))
        if o is None:
            continue
        gt = ev.image(f.name)
        cov, mv = ev.covisible(f.name), MK.moving_mask(gt, bgs[f.cam])
        none = np.zeros(cov.shape, bool)
        out["real_frame"].append(score_pred(gt, gt, cov, mv, none)["all"]["psnr"])
        out["other_camera"].append(score_pred(ev.image(o.name), gt, cov, mv, none)["all"]["psnr"])
        allholes = np.empty_like(gt)
        allholes[:] = mean_rgb
        out["all_holes"].append(score_pred(allholes, gt, cov, mv, np.ones(cov.shape, bool))["all"]["psnr"])
        const = np.broadcast_to(mean_rgb, gt.shape).copy()
        out["floor_constant_image"].append(score_pred(const, gt, cov, mv, none)["all"]["psnr"])
    return {k: {"mean_psnr": float(np.mean(v)), "n": len(v)} for k, v in out.items()}


# ----------------------------------------------------------------------------------------------------- tables
def mean_of(rows: dict, cam: int, k: str, metric: str, n_pix_key="n_pixels") -> tuple[float, int]:
    vals = [r[k][metric] for r in rows.values() if r["cam"] == cam and counts(r, k, r[n_pix_key]) and not math.isnan(r[k][metric])]
    return (float(np.mean(vals)) if vals else float("nan")), len(vals)


def fmt(x):
    return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.2f}"


def scene_table(scene: str) -> str:
    prep = json.loads((LANE / scene / "prep.json").read_text())
    names = {"ntime": "N-time (nearest moment, as is)", "d0": "D0 (carry depth across; uses the phone's depth sensor: a phone without one cannot do this)",
             "still": "N-still (still reconstruction, ignores motion)"}
    lines = [f"#### {scene}  ({LABEL}; T = {MK.T_MOVING}; counted = covisible)", ""]
    have = {}
    for m in METHODS:
        for suf in ("", "_every8"):  # the full-resolution file wins over the CPU subsample
            p = LANE / scene / f"scores_{m}{suf}.json"
            if p.exists():
                have[m] = json.loads(p.read_text())
                break
    for m, d in have.items():
        lines.append(f"- {names[m]}: {d['n_scored']} of the scene's test frames scored (every {d['every']}).")
    lines.append("")
    for cam in (1, 2):
        c = prep["cams"][str(cam)]
        lines += [f"Fixed camera {cam}: {c['n_frames']} frames, counted share {c['counted_share_mean']:.3f}, moving share of counted {c['moving_share_of_counted_mean']:.3f}, "
                  f"viewing-angle gap median {c['gap_deg_median']:.1f} deg (range {c['gap_deg_min']:.1f}-{c['gap_deg_max']:.1f}).", "",
                  "| method | PSNR all | PSNR still | PSNR moving | LPIPS all | SSIM all | holes (share of counted) | frames |", "|---|---|---|---|---|---|---|---|"]
        for m, d in have.items():
            rows = d["methods"][m]
            ps = [mean_of(rows, cam, k, "psnr") for k in MASKS]
            lp, _ = mean_of(rows, cam, "all", "lpips")
            ss, _ = mean_of(rows, cam, "all", "ssim")
            hs = float(np.mean([r["hole_share"] for r in rows.values() if r["cam"] == cam]))
            lines.append(f"| {names[m]} | {fmt(ps[0][0])} | {fmt(ps[1][0])} | {fmt(ps[2][0])} | {fmt(lp)} | {fmt(ss)} | {hs:.3f} | {ps[0][1]} |")
        lines.append("")
    lines += ["One line per fixed camera: viewing-angle gap (median, deg) -> PSNR on all counted pixels:", ""]
    for cam in (1, 2):
        g = prep["cams"][str(cam)]["gap_deg_median"]
        lines.append(f"- camera {cam}, {g:.1f} deg -> " + "; ".join(f"{m} {fmt(mean_of(d['methods'][m], cam, 'all', 'psnr')[0])} dB" for m, d in have.items()))
    for m, d in have.items():
        if "known" in d:
            kn = d["known"]
            lines += ["", f"Scorer known answers ({scene}, {kn['real_frame']['n']} frames, PSNR all counted): real frame {kn['real_frame']['mean_psnr']:.2f} (cap {EM.PSNR_CAP_DB:.0f}); "
                      f"the OTHER fixed camera's frame {kn['other_camera']['mean_psnr']:.2f}; all holes {kn['all_holes']['mean_psnr']:.4f} = constant mean-colour image {kn['floor_constant_image']['mean_psnr']:.4f}."]
            break
    return "\n".join(lines) + "\n"


def write_tables() -> str:
    text = "\n".join(scene_table(s) for s in ("paper-windmill", "block"))
    (LANE / "tables.md").write_text(text)
    doc = ROOT / "docs" / "MOVING_DEV.md"
    if doc.exists():
        s = doc.read_text()
        a, b = "<!-- TABLES BEGIN -->", "<!-- TABLES END -->"
        if a in s and b in s:
            doc.write_text(s[:s.index(a) + len(a)] + "\n" + text + "\n" + s[s.index(b):])
    return text


def _cap_threads():
    torch.set_num_threads(8)


def main():
    _cap_threads()
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene")
    ap.add_argument("--methods", default="ntime,d0")
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--known", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--suffix", default="", help="file-name suffix for the scores json (e.g. _every8)")
    a = ap.parse_args()
    if a.tables:
        print(write_tables())
        return
    methods = a.methods.split(",")
    res = run(a.scene, methods, a.every, a.limit, a.known, a.suffix)
    for m in methods:
        part = {k: v for k, v in res.items() if k != "methods"} | {"methods": {m: res["methods"][m]}}
        (LANE / a.scene / f"scores_{m}{a.suffix}.json").write_text(json.dumps(part))
    print("wrote", [f"scores_{m}{a.suffix}.json" for m in methods])


if __name__ == "__main__":
    main()
