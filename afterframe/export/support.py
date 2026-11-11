"""Per-Gaussian SUPPORT computed from the TRAINING cameras only.

n_views    = number of training cameras in which the Gaussian centre (a) is in front of the camera,
             (b) projects inside the image, and (c) is not hidden: its depth is no more than 5% behind the
             model's rendered depth at that pixel (depth <= 1.05 * rendered_depth). Pixels where the model
             has no opinion (rendered depth not finite) never hide anything.
spread_deg = how widely those viewing directions are spread. Defined as 2 * max_c angle(d_c, mean(d)),
             d_c = unit vector camera-centre -> Gaussian, mean(d) = normalised mean of the visible d_c
             (180 when the mean vanishes). Approximation: the true quantity is the largest pairwise angle
             (the angular diameter); that is <= this value by the triangle inequality and equal for two
             views or any symmetric fan. 0 when n_views < 2.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import torch

OCC_TOL = 1.05


def _project(means, w2c, K):
    """means [N,3] -> (z [N], u [N], v [N]) pixel coords for one camera."""
    pc = means @ w2c[:3, :3].T + w2c[:3, 3]
    z = pc[:, 2]
    zs = z.clamp(min=1e-9)
    u = K[0, 0] * pc[:, 0] / zs + K[0, 2]
    v = K[1, 1] * pc[:, 1] / zs + K[1, 2]
    return z, u, v


def compute_support(means, w2c, K, width, height, depth_fn, device=None, chunk=1_000_000):
    """means [N,3] float; w2c [C,4,4]; K [C,3,3] (for the image size width x height);
    depth_fn(c) -> [H,W] rendered depth of training camera c (inf / nan where unknown).
    Returns (n_views int32 [N], spread_deg float32 [N]) as numpy."""
    device = device or ("cuda" if torch.cuda.is_available() else "cpu")
    means = torch.as_tensor(np.asarray(means), dtype=torch.float32, device=device)
    w2c = torch.as_tensor(np.asarray(w2c), dtype=torch.float32, device=device)
    K = torch.as_tensor(np.asarray(K), dtype=torch.float32, device=device)
    C, N = len(w2c), len(means)
    vis = torch.zeros((C, N), dtype=torch.bool, device="cpu")
    for c in range(C):
        depth = torch.as_tensor(depth_fn(c), dtype=torch.float32, device=device)
        for s in range(0, N, chunk):
            m = means[s:s + chunk]
            z, u, v = _project(m, w2c[c], K[c])
            ui, vi = u.floor().long(), v.floor().long()
            ok = (z > 1e-6) & (ui >= 0) & (ui < width) & (vi >= 0) & (vi < height)
            d = depth[vi.clamp(0, height - 1), ui.clamp(0, width - 1)]
            known = torch.isfinite(d) & (d > 0)
            ok &= ~known | (z <= OCC_TOL * d)
            vis[c, s:s + chunk] = ok.cpu()
    n_views = vis.sum(0).to(torch.int32)
    # pass 2: spread. camera centres = -R^T t
    cen = -(w2c[:, :3, :3].transpose(1, 2) @ w2c[:, :3, 3:4]).squeeze(-1)  # [C,3]
    spread = torch.zeros(N, dtype=torch.float32)
    for s in range(0, N, chunk):
        m = means[s:s + chunk]
        vs = vis[:, s:s + chunk].to(device)                       # [C,n]
        d = m[None] - cen[:, None]                                # [C,n,3]
        d = d / d.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        d = d * vs[..., None]
        mean = d.sum(0)                                           # [n,3]
        mn = mean.norm(dim=-1, keepdim=True)
        mean_u = mean / mn.clamp(min=1e-12)
        cosang = (d * mean_u[None]).sum(-1).clamp(-1, 1)          # [C,n]
        ang = torch.rad2deg(torch.acos(cosang))
        ang = torch.where(vs, ang, torch.zeros_like(ang))
        sp = 2.0 * ang.max(0).values
        sp = torch.where(mn.squeeze(-1) < 1e-6, torch.full_like(sp, 180.0), sp)
        nv = vs.sum(0)
        sp = torch.where(nv < 2, torch.zeros_like(sp), sp).clamp(max=180.0)
        spread[s:s + chunk] = sp.cpu()
    return n_views.numpy(), spread.numpy()


def pack_support(n_views, spread_deg) -> bytes:
    """support.bin: uint8 n_views (cap 255) for all N splats, then uint8 spread degrees (cap 180) for all N."""
    a = np.minimum(np.asarray(n_views), 255).astype(np.uint8)
    b = np.rint(np.minimum(np.asarray(spread_deg), 180)).astype(np.uint8)
    return a.tobytes() + b.tobytes()


def unpack_support(blob: bytes):
    n = len(blob) // 2
    a = np.frombuffer(blob, np.uint8)
    return a[:n], a[n:]


def depth_fn_from_splats(splats, scene, names, sh_degree=3, device="cuda"):
    """Rendered expected depth ('ED') of the trained model for each named camera; inf where alpha < 0.05."""
    from gsplat import rasterization
    def fn(c):
        i = scene.index(names[c]) if names is not None else c
        w2c = torch.from_numpy(scene.w2c[i]).float().to(device)[None]
        K = torch.from_numpy(scene.K[i]).float().to(device)[None]
        with torch.no_grad():
            out, alphas, _ = rasterization(
                means=splats["means"], quats=splats["quats"], scales=torch.exp(splats["scales"]),
                opacities=torch.sigmoid(splats["opacities"]), colors=splats["sh0"][:, 0],
                viewmats=w2c, Ks=K, width=scene.width, height=scene.height, packed=False,
                render_mode="ED", near_plane=0.01, far_plane=1e10)
        d = out[0, ..., 0]
        d = torch.where(alphas[0, ..., 0] < 0.05, torch.full_like(d, float("inf")), d)
        return d
    return fn


ORDERS = ("volume", "opacity", "random")


def select_splats(opacity_logit, scales_log, k, order="volume", order_seed=0):
    """Keep the k most important Gaussians. order "volume" (the default, the exporter's own): score =
    sigmoid(opacity) * prod(exp(scale)) (visible volume). "opacity": sigmoid(opacity) alone. "random": a seeded random
    subset (the do-nothing order). Returns the kept indices, ascending."""
    o = torch.sigmoid(torch.as_tensor(opacity_logit))
    if order == "volume":
        vol = torch.exp(torch.as_tensor(scales_log).sum(-1))
        score = o * vol
    elif order == "opacity":
        score = o
    elif order == "random":
        n = len(o)
        return np.sort(np.random.default_rng(order_seed).permutation(n)[:min(k, n)]).astype(np.int64)
    else:
        raise ValueError(f"unknown order {order!r}; one of {ORDERS}")
    return torch.topk(score, min(k, len(score))).indices.sort().values.numpy()


def main(argv=None):
    import argparse
    from afterframe.export.ply import write_gs_ply
    from afterframe.ingest.colmap_scene import load_colmap_scene
    ap = argparse.ArgumentParser(description="Build the viewer bundle from a trained run")
    ap.add_argument("--run", default="runs/g0_garden")
    ap.add_argument("--out", default="runs/bundle_garden")
    ap.add_argument("--max-splats", type=int, default=1_500_000)
    ap.add_argument("--order", choices=ORDERS, default="volume", help="which splats to keep (default: the exporter's own, volume)")
    ap.add_argument("--order-seed", type=int, default=0, help="seed of --order random")
    a = ap.parse_args(argv)
    run, out = Path(a.run), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    ck = torch.load(run / "ckpt.pt", map_location="cpu", weights_only=False)
    cfg = json.loads((run / "config.json").read_text())
    scene = load_colmap_scene(cfg["scene"], cfg["images"])
    S = ck["splats"]
    N = len(S["means"])
    dev = "cuda"
    Sg = {k: v.to(dev) for k, v in S.items()}
    train = cfg["train_names"]
    idx = [scene.index(n) for n in train]
    fn = depth_fn_from_splats(Sg, scene, train, device=dev)
    nv, sp = compute_support(S["means"].numpy(), scene.w2c[idx], scene.K[idx], scene.width, scene.height, fn, device=dev)
    del Sg
    keep = select_splats(S["opacities"], S["scales"], a.max_splats, a.order, a.order_seed)
    kt = torch.from_numpy(keep)
    ply_bytes = write_gs_ply(out / "scene.ply", S["means"][kt].numpy(), S["sh0"][kt].numpy(), S["shN"][kt].numpy(),
                             S["opacities"][kt].numpy(), S["scales"][kt].numpy(), S["quats"][kt].numpy())
    # SPZ keeps splat order (measured: all 1.5M within 0.01 of their PLY position); SOG reorders -> not used.
    import subprocess
    st = Path(__file__).resolve().parents[2] / "viewer/node_modules/.bin/splat-transform"
    spz_bytes = None
    if st.exists():
        subprocess.run([str(st), "-w", str(out / "scene.ply"), str(out / "scene.spz")], check=True, capture_output=True)
        spz_bytes = (out / "scene.spz").stat().st_size
    sup = pack_support(nv[keep], sp[keep])
    (out / "support.bin").write_bytes(sup)
    # scene.json: poses are camera-to-world in COLMAP convention (x right, y down, z forward)
    c2w = np.linalg.inv(scene.w2c[idx])
    up = -c2w[:, :3, 1].mean(0)  # camera 'up' = -y_cam
    up /= np.linalg.norm(up)
    cen = c2w[:, :3, 3]
    ext = float(np.linalg.norm(S["means"][kt].numpy() - cen.mean(0), axis=1).mean())
    meta = {
        "splats": int(len(keep)), "splats_trained": int(N), "selection": (f"top-k by sigmoid(opacity)*prod(exp(scale)), k={a.max_splats}" if a.order == "volume" else
                      f"order {a.order} (seed {a.order_seed}), k={a.max_splats}"),
        "ply_bytes": ply_bytes, "spz_bytes": spz_bytes, "support_bytes": len(sup), "support_layout": "uint8 n_views[N] then uint8 spread_deg[N], same order as scene.ply",
        "up": up.tolist(), "up_note": "mean of -y_cam over training cameras, COLMAP world axes", "convention": "colmap: c2w, camera x right, y down, z forward",
        "image": {"width": scene.width, "height": scene.height}, "K": scene.K[idx[0]].tolist(),
        "cameras": [{"name": n, "c2w": m.tolist(), "K": k.tolist()} for n, m, k in zip(train, c2w, scene.K[idx])],
        "mean_dist_splat_to_path_centroid": ext, "train_cameras": len(train),
        "n_views_hist": {"lt3": float((nv[keep] < 3).mean()), "spread_lt5": float((sp[keep] < 5).mean())},
    }
    (out / "scene.json").write_text(json.dumps(meta))
    print(json.dumps({k: v for k, v in meta.items() if k != "cameras"}, indent=1))


if __name__ == "__main__":
    main()
