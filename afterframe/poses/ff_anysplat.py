"""A4 camera estimation (and splats, no training): AnySplat, MIT checkpoint `lhjiang/anysplat`. Runs INSIDE `third_party/envs/anysplat`
(torch 2.14.1+cu130, gsplat 1.5.3). Imports nothing else from this repository: the model package (third_party/anysplat, commit in
docs/PINS_ANYSPLAT.md) is imported INSIDE `main`, so every pure function below imports under any environment with numpy + PIL.
Writes ONE .npz of the same layout as `afterframe/poses/ff_da3.py`, so `afterframe.poses.ff_to_sfm` reads it unchanged.

    third_party/envs/anysplat/bin/python afterframe/poses/ff_anysplat.py --images DIR --list FILE --out X.npz
        [--every N] [--fit --settings FILE] [--splats OUT.ply] [--wiring-png OUT.png]

Input: a folder of TRAINING photos and a text file with the names to use (one per line, in the order the output keeps). Only the listed
files are opened (`--every N` keeps names 0, N, 2N, ... of that list). No reference camera, no intrinsics given, no test photo.

The model's own convention (authors' code, third_party/anysplat @ 5f5e208):
  * src/model/encoder/anysplat.py:405-410 `pose_encoding_to_extri_intri(...)` returns `extrinsic` = camera-FROM-world [R|t],
    OpenCV axes (x right, y down, z forward) (src/model/encoder/vggt/utils/pose_enc.py:94-96), first camera of the call = identity;
    lines 566-575 then pad it to 4x4 and `.inverse()` it: `pred_context_pose['extrinsic']` is camera-TO-world. This adapter inverts
    it back: w2c = inverse(that).
  * same lines 568-570: `pred_context_pose['intrinsic']` is the pinhole matrix with row 0 divided by the processed width and row 1
    by the processed height (fx/w, cx/w ; fy/h, cy/h), principal point at the image centre (pose_enc.py:99-103).
    K for the ORIGINAL photo = row 0 * W, row 1 * H (exact, whatever the resize).
  * `depth_dict['depth']` (B,V,H,W,1): the depth head's depth, camera-z, on the scale of the extrinsics (anysplat.py:421-428: the same
    depth is unprojected with that extrinsic). Confidence: the encoder does not return it; a forward hook on `encoder.depth_head`
    reads the head's own second output (the `conf` below), nothing is edited.
Photos: the authors' loader (src/utils/image.py:163-185) resizes the short side to 448 and centre-CROPS to 448x448; with a crop the
processed image is not the photo any more (`ff_to_sfm` colours points from the whole photo resized). This adapter resizes each
axis on its own with NO crop, short side 448, long side the multiple of 14 nearest to the photo's aspect ratio (garden 1297x840 ->
686x448). The authors trained and showed only 448x448 squares: non-square input is outside what they documented (a finding if B1
misses; their backbone, VGGT, takes non-square input).

Output arrays (N photos, processed size h x w, original size W x H) - same names, shapes, dtypes, meaning as ff_da3.py:
  names [N] str, w2c [N,4,4] f8 world-to-camera OpenCV axes (the model's own scale; NOT metric), K_proc [N,3,3] f8, K [N,3,3] f8
  (ORIGINAL photo size), depth [N,h,w] f4 (camera-z, scale of w2c), conf [N,h,w] f4 = the depth head's own confidence (>=1, not
  on DA3's scale), proc_hw [2] i8, orig_wh [N,2] i8, chunks [[0,N]] (one pass, no join), seams "[]", meta_json.

Run-time fetches (docs/A4.md, D2): this package fetches the VGGT-1B checkpoint (`VGGT.from_pretrained("facebook/VGGT-1B")`,
src/model/encoder/anysplat.py:133) while it builds the encoder. That file is NOT downloaded here (non-commercial card; the AnySplat
checkpoint already holds those tensors): `VGGT.from_pretrained` is replaced in this process by "build the same network with its own
random init", then the AnySplat checkpoint is loaded with strict=True. Two packages the authors import are not installed and are
replaced by small stand-ins defined here: `torch_scatter` (scatter_add / scatter_max on dim 0) and `xformers.ops` (flash attention ->
torch scaled_dot_product_attention, same maths), `skvideo` (video writing, never called). Every job runs HF_HUB_OFFLINE=1.

`--fit` (D5 of step 61): the whole list first; on an out-of-memory error every 2nd name, then every 4th, then every 8th; the first
setting that completes is written with the error lines of the failed ones to --settings. Never chosen by a score.
`--splats`: the model's Gaussians via the authors' `export_ply` (DC colour band only): x y z nx ny nz f_dc_0..2 opacity scale_0..2
rot_0..3; scales are stored as LOG (before the exp of the standard 3DGS file, as 3DGS stores them), opacity is stored AFTER its
activation (a probability in [0,1], NOT a logit as standard 3DGS files hold: take logit() before loading it elsewhere).
`--wiring-png`: renders photo 0 from the model's own camera 0 with the model's own renderer; prints its PSNR against that photo and
against a flat mean-colour image. A WIRING CHECK, not a quality number.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import types
from pathlib import Path

import numpy as np

for _k, _v in (('HF_HUB_OFFLINE', '1'), ('TRANSFORMERS_OFFLINE', '1'), ('HF_HUB_DISABLE_TELEMETRY', '1'), ('DO_NOT_TRACK', '1')):
    os.environ.setdefault(_k, _v)
os.environ.pop('HF_TOKEN', None)

CHECKPOINT = "lhjiang/anysplat"                       # MIT card (docs/PINS_ANYSPLAT.md)
REPO = Path(__file__).resolve().parents[2] / "third_party" / "anysplat"
SHORT, PATCH = 448, 14


# ---------------------------------------------------------------- pure functions (numpy only)
def proc_size(W: int, H: int, short: int = SHORT, patch: int = PATCH) -> tuple[int, int]:
    """(w, h) the photo is resized to: short side `short`, long side the multiple of `patch` nearest to the aspect ratio. No crop."""
    if W >= H:
        return int(round(short * W / H / patch)) * patch, short
    return short, int(round(short * H / W / patch)) * patch


def pick_names(names: list[str], every: int) -> list[str]:
    """Names 0, every, 2*every, ... in list order."""
    return list(names)[::max(1, int(every))]


def load_photos(images_dir, names: list[str], size_wh=None) -> tuple[np.ndarray, np.ndarray]:
    """Opens ONLY the files in `names`. -> uint8 [N,h,w,3] (each resized on its own axes, PIL default filter as the authors' loader),
    orig_wh [N,2]. All photos must map to one processed size."""
    from PIL import Image
    imgs, orig, sizes = [], [], set()
    for n in names:
        with Image.open(Path(images_dir) / n) as im:
            im = im.convert("RGB")
            W, H = im.size
            w, h = size_wh or proc_size(W, H)
            sizes.add((w, h))
            imgs.append(np.asarray(im.resize((w, h))))
            orig.append((W, H))
    if len(sizes) != 1:
        raise ValueError(f"photos map to different processed sizes: {sorted(sizes)}")
    return np.stack(imgs), np.array(orig, dtype=np.int64)


def convert(c2w: np.ndarray, K_norm: np.ndarray, proc_hw, orig_wh: np.ndarray):
    """Model-side outputs -> (w2c [N,4,4] f8, K_proc [N,3,3] f8, K [N,3,3] f8 for the ORIGINAL photo size).
    c2w = the model's `pred_context_pose['extrinsic']` (camera-to-world, OpenCV axes); K_norm = its `['intrinsic']`
    (row 0 / processed width, row 1 / processed height)."""
    h, w = proc_hw
    w2c = np.linalg.inv(np.asarray(c2w, dtype=np.float64))
    Kn = np.asarray(K_norm, dtype=np.float64)
    K_proc = Kn.copy(); K_proc[:, 0] *= w; K_proc[:, 1] *= h
    K = Kn.copy()
    K[:, 0] *= orig_wh[:, 0:1]; K[:, 1] *= orig_wh[:, 1:2]
    return w2c, K_proc, K


def build_npz_arrays(names, w2c, K, K_proc, depth, conf, proc_hw, orig_wh, meta) -> dict:
    n = len(names)
    return dict(names=np.array(list(names)), w2c=np.asarray(w2c, np.float64), K=np.asarray(K, np.float64),
                K_proc=np.asarray(K_proc, np.float64), depth=np.asarray(depth, np.float32), conf=np.asarray(conf, np.float32),
                proc_hw=np.array(proc_hw, dtype=np.int64), orig_wh=np.asarray(orig_wh, dtype=np.int64),
                chunks=np.array([[0, n]], dtype=np.int64), seams=json.dumps([]), meta_json=json.dumps(meta))


def write_npz(path, arrays: dict):
    np.savez(path, **arrays)


# ---------------------------------------------------------------- stand-ins (only used inside the model process)
def _install_standins():
    import torch
    import torch.nn.functional as F

    def scatter_add(src, index, dim=0, out=None, dim_size=None):
        assert dim == 0 and out is None
        n = int(dim_size if dim_size is not None else index.max().item() + 1)
        o = torch.zeros((n, *src.shape[1:]), dtype=src.dtype, device=src.device)
        return o.index_add_(0, index, src)

    def scatter_max(src, index, dim=0, out=None, dim_size=None):
        assert dim == 0 and out is None and src.dim() == 1
        n = int(dim_size if dim_size is not None else index.max().item() + 1)
        o = torch.zeros(n, dtype=src.dtype, device=src.device)
        return o.scatter_reduce_(0, index, src, "amax", include_self=False), None

    ts = types.ModuleType("torch_scatter"); ts.scatter_add = scatter_add; ts.scatter_max = scatter_max
    sys.modules["torch_scatter"] = ts

    def memory_efficient_attention(q, k, v, op=None, p=0.0):          # [B,N,H,D] in and out
        o = F.scaled_dot_product_attention(q.transpose(1, 2), k.transpose(1, 2), v.transpose(1, 2), dropout_p=p)
        return o.transpose(1, 2)

    xo = types.ModuleType("xformers.ops"); xo.memory_efficient_attention = memory_efficient_attention
    xo.fmha = types.SimpleNamespace(flash=types.SimpleNamespace(FwOp=None, BwOp=None))
    xf = types.ModuleType("xformers"); xf.ops = xo
    sys.modules["xformers"] = xf; sys.modules["xformers.ops"] = xo
    sys.modules["skvideo"] = types.ModuleType("skvideo")


def _load_model(device):
    import torch
    from safetensors.torch import load_file
    from huggingface_hub import snapshot_download
    _install_standins()
    sys.path.insert(0, str(REPO))
    import src.model.encoder.vggt.models.vggt as vm
    vm.VGGT.from_pretrained = classmethod(lambda cls, *a, **k: cls())     # no VGGT-1B download: tensors come from the AnySplat file
    from src.model.model.anysplat import AnySplat
    snap = snapshot_download(CHECKPOINT, allow_patterns=["config.json", "model.safetensors"])      # offline: reads the local cache
    model = AnySplat.from_pretrained(CHECKPOINT)
    res = model.load_state_dict(load_file(str(Path(snap) / "model.safetensors")), strict=True)       # nothing silently left random
    print("strict load:", res, flush=True)
    model = model.to(device).eval()
    for p in model.parameters():
        p.requires_grad = False
    return model


def _run(model, imgs_u8, device):
    """imgs_u8 [N,h,w,3] -> (encoder output, depth head confidence). Same call as `AnySplat.inference` (model.py: distill off,
    global_step 0) but keeps `depth_dict`, which `inference` throws away."""
    import torch
    x = torch.from_numpy(imgs_u8).permute(0, 3, 1, 2).float().div(255.0).unsqueeze(0).to(device)       # [1,N,3,h,w] in [0,1]
    cap = {}
    hook = model.encoder.depth_head.register_forward_hook(lambda m, i, o: cap.__setitem__("conf", o[1].detach()))
    try:
        with torch.no_grad():
            model.encoder.distill = False
            enc = model.encoder(x, global_step=0, visualization_dump=None)
    finally:
        hook.remove()
    torch.cuda.synchronize()
    return enc, cap["conf"]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--images", required=True)
    ap.add_argument("--list", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--every", type=int, default=1)
    ap.add_argument("--fit", action="store_true")
    ap.add_argument("--settings", default=None)
    ap.add_argument("--splats", default=None)
    ap.add_argument("--wiring-png", default=None)
    a = ap.parse_args()

    import torch
    device = torch.device("cuda")
    all_names = [l.strip() for l in Path(a.list).read_text().splitlines() if l.strip()]
    model = _load_model(device)
    steps = [a.every] if not a.fit else [1, 2, 4, 8]
    failed = []
    for ev in steps:
        names = pick_names(all_names, ev)
        imgs, orig = load_photos(a.images, names)
        torch.cuda.reset_peak_memory_stats()
        t = time.time()
        try:
            enc, conf = _run(model, imgs, device)
        except torch.OutOfMemoryError as e:
            failed.append(f"every={ev}: {str(e).splitlines()[0]}")
            print("OOM", failed[-1], flush=True)
            torch.cuda.empty_cache()
            continue
        secs = time.time() - t
        break
    else:
        raise SystemExit("every setting ran out of memory: " + " | ".join(failed))
    peak = torch.cuda.max_memory_allocated() / 2**30
    h, w = imgs.shape[1:3]
    gaussians, pose = enc.gaussians, enc.pred_context_pose
    c2w = pose["extrinsic"][0].float().cpu().numpy()
    Kn = pose["intrinsic"][0].float().cpu().numpy()
    w2c, Kp, K = convert(c2w, Kn, (h, w), orig)
    depth = enc.depth_dict["depth"][0, ..., 0].float().cpu().numpy()
    meta = {"checkpoint": CHECKPOINT, "proc_hw": [int(h), int(w)], "every": ev, "n": len(names), "seconds": secs, "peak_gpu_gib": peak,
            "scale": "the model's own (first camera = identity); not metric", "failed_settings": failed,
            "intrinsics": "K = row0*W, row1*H of the model's normalised intrinsic; no crop"}
    write_npz(a.out, build_npz_arrays(names, w2c, K, Kp, depth, conf[0].float().cpu().numpy(), (h, w), orig, meta))
    if a.fit and a.settings:
        Path(a.settings).write_text(f"EVERY={ev}\n" + "".join(f"# failed {f}\n" for f in failed))
    print(f"every {ev}: n={len(names)} {secs:.1f}s peak {peak:.2f} GiB", flush=True)
    print(json.dumps({"n": len(names), "every": ev, "peak_gpu_gib": round(peak, 2), "seconds": round(secs, 1), "failed": failed}))
    if a.splats:
        from src.model.ply_export import export_ply
        g = gaussians
        export_ply(g.means[0], g.scales[0], g.rotations[0], g.harmonics[0], g.opacities[0], Path(a.splats))
        print("splats written", a.splats, int(g.means.shape[1]), flush=True)
    if a.wiring_png:
        _wiring(model, gaussians, pose, imgs, a.wiring_png, device)


def _wiring(model, gaussians, pose, imgs, png, device):
    import torch
    from PIL import Image
    h, w = imgs.shape[1:3]
    with torch.no_grad():
        out = model.decoder.forward(gaussians, pose["extrinsic"][:, :1], pose["intrinsic"][:, :1],
                                    torch.ones(1, 1, device=device) * 0.01, torch.ones(1, 1, device=device) * 100.0, (h, w), "depth")
    img = out.color[0, 0].clamp(0, 1).permute(1, 2, 0).float().cpu().numpy()
    ref = imgs[0].astype(np.float32) / 255.0
    psnr = lambda a, b: float(10 * np.log10(1.0 / max(float(((a - b) ** 2).mean()), 1e-12)))
    flat = np.broadcast_to(ref.mean(axis=(0, 1)), ref.shape)
    Image.fromarray((img * 255 + 0.5).astype(np.uint8)).save(png)
    print(f"WIRING CHECK (not a quality number): render of photo 0 PSNR {psnr(img, ref):.2f} dB ; flat mean-colour image PSNR {psnr(flat, ref):.2f} dB", flush=True)


if __name__ == "__main__":
    main()
