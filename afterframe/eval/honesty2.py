"""Does ANY signal built from the trained model, the training cameras and the training photos follow real error?
(second attempt at the viewer's "not filmed" layer; docs/PREREG.md section 14; step 56; first attempt: honesty.py)

Step 26 tried numbers that are fixed per splat. These signals depend on WHERE YOU LOOK FROM (the query pose, which
the viewer knows):
  V1 smallest angle between the query ray and the rays of the training cameras that see the point (method's own depth,
     1 % occlusion tolerance); fewer than 2 such cameras = never filmed.   signal = minus the angle
  V2 query surface point re-projected into the 4 nearest seeing training cameras, median relative depth difference
  V3 4 nearest training PHOTOS warped through the query depth; per 16 x 16 block the smallest mean abs difference to the render
  V4 training residual carried by the splats (weighted mean abs training error of the pixels each splat fed), rendered
  V5 relative standard deviation of the depth along the ray
  S3 / S5 from step 26, unchanged.
Controls C1-C5 are printed before any V number.  A signal may read the model, training cameras and training photos and the
query pose; never a test photo or an evaluator mask (C3 proves it by swapping every test photo for noise).
Stages:  --stage maps  (GPU, through the queue: writes per-photo signal maps)   --stage table  (CPU: scores them, halves A / B)
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch

from afterframe.eval import honesty as H1

V_SIGNALS = ("V1", "V2", "V3", "V4", "V5")
ALL_SIGNALS = V_SIGNALS + ("S3", "S5")
BLOCK = H1.BLOCK
NO_ANSWER = {"V1": -180.0, "V2": -1.0, "V3": -1.0, "V4": -1.0, "V5": -1.0}   # the worst value of each signal's range
SIGNAL_TEXT = {"V1": "viewing-angle novelty (method depth)", "V2": "depth disagreement in nearest seeing cameras",
               "V3": "photo re-projection", "V4": "training residual carried by splats", "V5": "depth spread along the ray",
               "S3": "share not weak (step 26)", "S5": "S3 x alpha (step 26, presented as filmed)"}
OCC_TOL = 0.01
HIDE_MAX = 0.05            # the claim threshold hides at most 5 % of observed blocks (fixed in the brief)
INFORMATIVE = -0.5         # PREREG section 14, not moved
HALF_A_PARITY = 0          # off-path test photos sorted by name: positions 0, 2, 4, ... are half A


# ------------------------------------------------------------------ geometry (torch, CPU or GPU)
def cam_center(w2c):
    return -(w2c[:3, :3].T @ w2c[:3, 3])


def pixel_grid(H, W, device, dtype=torch.float32):
    ys, xs = torch.meshgrid(torch.arange(H, device=device, dtype=dtype) + 0.5,
                            torch.arange(W, device=device, dtype=dtype) + 0.5, indexing="ij")
    return xs, ys


def world_points(depth, K, w2c):
    """z-depth (H,W) -> world points (H,W,3). Non-finite depth gives a point at the origin (callers mask it)."""
    H, W = depth.shape
    d = torch.where(torch.isfinite(depth), depth, torch.zeros_like(depth))
    xs, ys = pixel_grid(H, W, depth.device, depth.dtype)
    pc = torch.stack([(xs - K[0, 2]) / K[0, 0] * d, (ys - K[1, 2]) / K[1, 1] * d, d], -1)
    return (pc - w2c[:3, 3]) @ w2c[:3, :3]


def project(X, w2c, K):
    pc = X @ w2c[:3, :3].T + w2c[:3, 3]
    z = pc[..., 2]
    zs = z.clamp(min=1e-9)
    return z, K[0, 0] * pc[..., 0] / zs + K[0, 2], K[1, 1] * pc[..., 1] / zs + K[1, 2]


@dataclass
class TrainCams:
    depth: list            # per camera (H,W) float32 depth of the METHOD's render, inf where it has none
    w2c: torch.Tensor      # (C,4,4)
    K: torch.Tensor        # (C,3,3)
    photo: object = None   # c -> (H,W,3) tensor in [0,1]; the ONLY door through which a signal reads a photo


def _sees(X, w2c, K, depth_c, tol=OCC_TOL):
    """-> (sees, z, u, v): the point is in front of camera c, inside its image, c's own depth render is finite there
    and the point is not hidden (z <= (1 + tol) * depth)."""
    H, W = depth_c.shape
    z, u, v = project(X, w2c, K)
    ui, vi = u.floor().long(), v.floor().long()
    inside = (z > 1e-6) & (ui >= 0) & (ui < W) & (vi >= 0) & (vi < H)
    d = depth_c[vi.clamp(0, H - 1), ui.clamp(0, W - 1)]
    ok = inside & torch.isfinite(d) & (z <= (1.0 + tol) * d)
    return ok, z, u, v, d


def _order(tc, qw2c):
    qc = cam_center(qw2c)
    cen = torch.stack([cam_center(w) for w in tc.w2c]).to(qw2c.device)
    return torch.argsort((cen - qc).norm(dim=-1)), cen, qc


def v1_v2(qdepth, qK, qw2c, tc: TrainCams, tol=OCC_TOL, min_cams=2, k_near=4):
    """-> angle_deg (H,W) NaN where never filmed, n_seeing (H,W) int, v2_rel (H,W) median relative depth difference over the
    first k_near seeing cameras (nearest to the query centre first), NaN where none."""
    dev = qdepth.device
    H, W = qdepth.shape
    X = world_points(qdepth, qK, qw2c).reshape(-1, 3)
    fin = torch.isfinite(qdepth).reshape(-1)
    order, cen, qc = _order(tc, qw2c)
    rq = X - qc
    rq = rq / rq.norm(dim=-1, keepdim=True).clamp(min=1e-12)
    P = X.shape[0]
    best = torch.full((P,), float("inf"), device=dev)
    cnt = torch.zeros(P, dtype=torch.int32, device=dev)
    vals = torch.full((k_near, P), float("nan"), device=dev)
    for c in order.tolist():
        dc = tc.depth[c].to(dev)
        ok, z, _, _, d = _sees(X, tc.w2c[c].to(dev), tc.K[c].to(dev), dc, tol)
        ok = ok & fin
        rc = X - cen[c].to(dev)
        rc = rc / rc.norm(dim=-1, keepdim=True).clamp(min=1e-12)
        ang = torch.rad2deg(torch.acos((rq * rc).sum(-1).clamp(-1, 1)))
        best = torch.where(ok, torch.minimum(best, ang), best)
        take = ok & (cnt < k_near)
        idx = cnt.clamp(max=k_near - 1).long()
        rel = ((z - d).abs() / d.clamp(min=1e-9))
        cur = vals.gather(0, idx[None])[0]
        vals.scatter_(0, idx[None], torch.where(take, rel, cur)[None])
        cnt = cnt + ok.to(torch.int32)
    never = (cnt < min_cams) | ~fin
    angle = torch.where(never, torch.full_like(best, float("nan")), best)
    v2 = torch.nanmedian(vals, dim=0).values
    v2 = torch.where(cnt < 1, torch.full_like(v2, float("nan")), v2)
    return angle.reshape(H, W), cnt.reshape(H, W), v2.reshape(H, W)


def block_grid(m, block=BLOCK):
    m = torch.as_tensor(m).float()
    nh, nw = m.shape[0] // block, m.shape[1] // block
    return m[:nh * block, :nw * block].reshape(nh, block, nw, block).mean(dim=(1, 3))


def expand_grid(g, H, W, block=BLOCK):
    """block grid (nh,nw) -> pixel map (H,W): each pixel takes its block's value; the partial edge strip takes the nearest block's."""
    g = np.asarray(g, np.float32)
    big = np.kron(g, np.ones((block, block), np.float32))
    return np.pad(big, ((0, H - big.shape[0]), (0, W - big.shape[1])), mode="edge")


def v3_block_map(render, qdepth, qK, qw2c, tc: TrainCams, k=4, tol=OCC_TOL, block=BLOCK, min_valid=0.5):
    """render (H,W,3). For each of the k training cameras nearest the query: warp its PHOTO through the query depth, mean abs
    difference per block over valid pixels (block valid when >= min_valid of its pixels are). The block value is the smallest over
    the k. -> block grid (nh,nw), NaN where no warp is valid ("never filmed")."""
    dev = qdepth.device
    H, W = qdepth.shape
    X = world_points(qdepth, qK, qw2c)
    Xf = X.reshape(-1, 3)
    fin = torch.isfinite(qdepth)
    order, _, _ = _order(tc, qw2c)
    nh, nw = H // block, W // block
    best = torch.full((nh, nw), float("inf"), device=dev)
    for c in order.tolist()[:k]:
        dc = tc.depth[c].to(dev)
        w2c, K = tc.w2c[c].to(dev), tc.K[c].to(dev)
        ok, _, u, v, _ = _sees(Xf, w2c, K, dc, tol)
        ok = ok.reshape(H, W) & fin
        grid = torch.stack([u.reshape(H, W) / W * 2 - 1, v.reshape(H, W) / H * 2 - 1], -1)[None]
        ph = tc.photo(c).to(dev).float().permute(2, 0, 1)[None]
        smp = torch.nn.functional.grid_sample(ph, grid, mode="bilinear", padding_mode="border", align_corners=False)[0].permute(1, 2, 0)
        diff = (render.to(dev).float() - smp).abs().mean(-1)
        okf = ok.float()
        num = block_grid(diff * okf, block) * block * block
        den = block_grid(okf, block) * block * block
        val = torch.where(den >= min_valid * block * block, num / den.clamp(min=1.0), torch.full_like(num, float("inf")))
        best = torch.minimum(best, val)
    return torch.where(torch.isfinite(best), best, torch.full_like(best, float("nan")))


def v5_from_moments(m1, m2, z0, alpha, eps=1e-6):
    """m1, m2 = alpha-weighted mean of (z - z0) and (z - z0)^2 along the ray; z0 a shift that keeps float32 honest.
    -> relative standard deviation of the depth, NaN where alpha < eps."""
    var = (m2 - m1 * m1).clamp(min=0)
    z = m1 + z0
    out = var.sqrt() / z.abs().clamp(min=1e-9)
    return torch.where(alpha < eps, torch.full_like(out, float("nan")), out)


def residual_per_splat(render_fn, errs, n, device, eps=1e-6):
    """Per splat: sum_p w_ps e_p / sum_p w_ps over all training pixels, by one back-propagation per camera.
    render_fn(c: (N,2) requires grad, i) -> (H,W,2) premultiplied sum_s w_s c_s (no alpha division);
    errs: iterable of (H,W) error maps of the training images. Linear in c, so grad of
    sum(e * out[...,0]) + sum(out[...,1]) is (sum w e, sum w). -> (resid (N,), weight (N,)); resid = NaN where weight < eps."""
    c = torch.zeros((n, 2), device=device, requires_grad=True)
    for i, e in enumerate(errs):
        out = render_fn(c, i)
        loss = (out[..., 0] * e.detach()).sum() + out[..., 1].sum()
        loss.backward()
    num, den = c.grad[:, 0].detach(), c.grad[:, 1].detach()
    r = num / den.clamp(min=eps)
    return torch.where(den < eps, torch.full_like(r, float("nan")), r), den


def texture_std(rgb, block=BLOCK):
    """C4: standard deviation of the method's own render (mean over channels) inside each block. Knows nothing of cameras."""
    lum = torch.as_tensor(rgb).float().mean(-1)
    return (block_grid(lum * lum, block) - block_grid(lum, block) ** 2).clamp(min=0).sqrt()


# ------------------------------------------------------------------ statistics
def partial_spearman(x, y, z):
    """Rank correlation of x and y once the ranks of z are taken out (first-order partial of the three Spearman values)."""
    rxy, rxz, ryz = H1.spearman(x, y), H1.spearman(x, z), H1.spearman(y, z)
    d = np.sqrt(max((1 - rxz ** 2) * (1 - ryz ** 2), 0.0))
    return float("nan") if not np.isfinite(d) or d == 0 else float((rxy - rxz * ryz) / d)


def rank_ref(ref, x):
    """Share of reference values below x (the rank scale used by the combined signal; no fitted weights)."""
    r = np.sort(np.asarray(ref, float).ravel())
    return np.searchsorted(r, np.asarray(x, float), side="left") / max(len(r), 1)


def claim_threshold(sig_observed, hide_max=HIDE_MAX):
    """The brief's rule: the largest value that hides at most hide_max of the observed blocks. Ties never hide more than the cap."""
    s = np.sort(np.asarray(sig_observed, float))
    k = int(np.floor(hide_max * len(s)))
    return float(s[min(k, len(s) - 1)])


def leak_compare(a: dict, b: dict) -> dict:
    """C3: largest absolute difference between two runs of the same maps (NaN equal to NaN)."""
    worst, which = 0.0, None
    for k in a:
        x, y = np.asarray(a[k], np.float64), np.asarray(b[k], np.float64)
        same_nan = np.isnan(x) == np.isnan(y)
        d = np.where(np.isnan(x) & np.isnan(y), 0.0, np.abs(np.nan_to_num(x, nan=1e30) - np.nan_to_num(y, nan=1e30)))
        d = float(d.max()) if d.size else 0.0
        if not same_nan.all():
            d = max(d, 1e30)
        if d > worst:
            worst, which = d, k
    return {"max_abs_diff": worst, "worst_map": which}


def fill_signal(name, m):
    """Map -> signal (higher = trust more); no-answer pixels (NaN) get the worst value of the range."""
    m = np.asarray(m, np.float32)
    if name == "V1":
        s = -m
    else:
        s = -np.clip(m, 0, 1)
    return np.where(np.isnan(m), np.float32(NO_ANSWER[name]), s).astype(np.float32)


# ------------------------------------------------------------------ the GPU stage
def _read_list(p):
    return [l.strip() for l in Path(p).read_text().split() if l.strip()]


class _TestPhotoNoise:
    """C3 helper: while active, load_image of any file that is not a training photo returns noise (and is counted)."""

    def __init__(self, train_names, seed=123):
        self.train, self.n, self.rng = set(train_names), 0, np.random.default_rng(seed)

    def __enter__(self):
        from afterframe.eval import metrics as M
        self.M, self.orig = M, M.load_image

        def patched(path, *a, **k):
            if Path(path).name in self.train:
                return self.orig(path, *a, **k)
            self.n += 1
            im = self.orig(path, *a, **k)
            return torch.from_numpy(self.rng.random(tuple(im.shape)).astype(np.float32))
        M.load_image = patched
        return self

    def __exit__(self, *e):
        self.M.load_image = self.orig


def _maps_stage(a):
    from afterframe.eval import metrics as M
    from afterframe.export.support import depth_fn_from_splats
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.methods.splat_model import SplatModel
    from gsplat import rasterization

    t0 = time.time()
    dev = "cuda"
    out = Path(a.out)
    (out / "maps").mkdir(parents=True, exist_ok=True)
    cfg = json.loads((Path(a.run) / "config.json").read_text())
    scene = load_colmap_scene(cfg["scene"], a.images)
    mdir = Path(a.masks)
    train, test = _read_list(mdir / "train.txt"), sorted(_read_list(mdir / "test.txt"))
    assert train == cfg["train_names"], "the run was not trained on the mask directory's training list"
    assert not set(train) & set(test), "a test photo is in the training list"
    model = SplatModel.from_run(a.run, dev)
    assert model.train_names == train
    S = model.splats
    N = len(S["means"])
    W_, H_ = scene.width, scene.height
    tri = [scene.index(n) for n in train]
    const = H1.read_constants(a.constants, None)
    sup = np.load(a.support)
    assert list(sup["train_names"]) == train and int(sup["N"]) == N, "support.npz is not for this run"
    from afterframe.export.support import pack_support, unpack_support
    nvq, spq = [x.astype(np.float32) for x in unpack_support(pack_support(sup["n_views"], sup["spread_deg"]))]
    notweak = torch.from_numpy(((nvq >= const["min_views"]) & (spq >= const["min_spread_deg"])).astype(np.float32)).to(dev)

    photo_cache = {}

    def train_photo(c):
        if c not in photo_cache:
            photo_cache[c] = M.load_image(scene.image_dir / train[c])
        return photo_cache[c]

    def cam(i):
        return (torch.from_numpy(scene.w2c[i]).float().to(dev), torch.from_numpy(scene.K[i]).float().to(dev))

    # ---- training depth renders of the METHOD (training cameras only)
    fn = depth_fn_from_splats(S, scene, train, sh_degree=model.sh_degree, device=dev)
    depths = [fn(c).float().cpu() for c in range(len(train))]
    tc = TrainCams(depth=depths, w2c=torch.from_numpy(scene.w2c[tri]).float(), K=torch.from_numpy(scene.K[tri]).float(),
                   photo=lambda c: train_photo(c))
    print(f"training depths done ({time.time() - t0:.0f} s)", flush=True)
    cen = np.stack([cam_center(w).numpy() for w in tc.w2c])
    dm = np.linalg.norm(cen[:, None] - cen[None], axis=-1) + np.eye(len(cen)) * 1e9
    spacing = float(np.median(dm.min(1)))
    mean_rgb = torch.stack([M.load_image(scene.image_dir / n).reshape(-1, 3).mean(0) for n in train]).mean(0).tolist()

    # ---- V4: residual carried by splats (training cameras and photos only), cached
    rfile = out / "residual.npy"
    if not rfile.exists():
        def errs():
            for c in range(len(train)):
                w, K = cam(tri[c])
                with torch.no_grad():
                    r = SplatModel.render(model, scene.K[tri[c]], scene.w2c[tri[c]], W_, H_)["rgb"].float().clamp(0, 1)
                yield (r - train_photo(c).to(dev)).abs().mean(-1)

        def rfn(col, i):
            w, K = cam(tri[i])
            o, _, _ = rasterization(means=S["means"].detach(), quats=S["quats"].detach(), scales=torch.exp(S["scales"]).detach(),
                                    opacities=torch.sigmoid(S["opacities"]).detach(), colors=col, viewmats=w[None], Ks=K[None],
                                    width=W_, height=H_, packed=False, near_plane=0.01, far_plane=1e10)
            return o[0]
        with torch.enable_grad():
            res, den = residual_per_splat(rfn, errs(), N, dev)
        np.save(str(rfile) + ".tmp.npy", res.cpu().numpy())
        Path(str(rfile) + ".tmp.npy").rename(rfile)
        print(f"residual per splat done ({time.time() - t0:.0f} s); undefined (never seen) share {float(torch.isnan(res).float().mean()):.4f}", flush=True)
    res = torch.from_numpy(np.load(rfile)).to(dev)
    hi = float(torch.nanquantile(res[:: max(1, N // 1_000_000)], 0.99))
    res = torch.where(torch.isnan(res), torch.full_like(res, hi), res).clamp(max=1.0)   # no evidence = as bad as the worst 1 %
    sig1 = torch.stack([notweak, res, torch.zeros_like(res)], 1)

    def query(name):
        i = scene.index(name)
        assert name not in train
        w, K = cam(i)
        r = SplatModel.render(model, scene.K[i], scene.w2c[i], W_, H_)
        rgb, alpha = r["rgb"].detach().float().clamp(0, 1), r["alpha"].detach()
        qd = depth_fn_from_splats(S, scene, [name], sh_degree=model.sh_degree, device=dev)(0).float()
        sa, g = H1._render_signals(S, sig1, w[None], K[None], W_, H_, dev)
        assert torch.allclose(sa, alpha, atol=1e-4)
        z = (S["means"] @ w[:3, :3].T + w[:3, 3])[:, 2]
        z0 = float(z[:: max(1, N // 100_000)].median())
        sig2 = torch.stack([z - z0, (z - z0) ** 2, torch.zeros_like(z)], 1)
        _, g2 = H1._render_signals(S, sig2, w[None], K[None], W_, H_, dev)
        v5 = v5_from_moments(g2[..., 0], g2[..., 1], z0, alpha)
        ang, cnt, v2 = v1_v2(qd, K, w, tc)
        v3 = v3_block_map(rgb, qd, K, w, tc)
        return {"rgb": rgb.cpu().numpy(), "alpha": alpha.cpu().numpy(), "S3": g[..., 0].cpu().numpy(),
                "S5": (g[..., 0] * alpha).cpu().numpy(), "V1": ang.cpu().numpy(), "V1cnt": cnt.cpu().numpy(),
                "V2": v2.cpu().numpy(), "V3": v3.cpu().numpy(), "V4": g[..., 1].cpu().numpy(), "V5": v5.cpu().numpy()}

    sel = [n for j, n in enumerate(test) if a.half == "all" or (j % 2 == HALF_A_PARITY) == (a.half == "A")]
    meta = {"spacing": spacing, "mean_rgb": mean_rgb, "n_splats": N, "n_train": len(train), "test_sorted": test,
            "min_views": const["min_views"], "min_spread_deg": const["min_spread_deg"], "dist_spacings": {}}
    mf = out / "meta.json"
    if mf.exists():
        old = json.loads(mf.read_text())
        meta["dist_spacings"] = old.get("dist_spacings", {})
        meta["leak"] = old.get("leak", {})
    meta.setdefault("leak", {})
    leak_left = a.leak_n
    for ti, name in enumerate(sel):
        f = out / "maps" / f"{Path(name).stem}.npz"
        qc = cam_center(torch.from_numpy(scene.w2c[scene.index(name)]).float()).numpy()
        meta["dist_spacings"][name] = float(np.linalg.norm(cen - qc, axis=1).min() / spacing)
        need_leak = leak_left > 0 and name not in meta["leak"]
        if f.exists() and not need_leak:
            continue
        m1 = query(name)
        if need_leak:
            with _TestPhotoNoise(train) as nz:
                m2 = query(name)
            lc = leak_compare(m1, m2)
            lc["noise_served_loads"] = nz.n
            meta["leak"][name] = lc
            leak_left -= 1
            print("C3 leak", name, lc, flush=True)
        if f.exists():
            continue
        np.savez(f, **{k: (v.astype(np.float16) if v.dtype == np.float32 else v) for k, v in m1.items()})
        print(f"[{ti + 1}/{len(sel)}] {name} ({time.time() - t0:.0f} s)", flush=True)
    mf.write_text(json.dumps(meta))
    print("maps stage done", time.time() - t0)


# ------------------------------------------------------------------ the CPU stage (halves, controls, verdict)
def _per_image(a, scene, mdir, name, meta):
    from afterframe.eval import metrics as M
    z = np.load(Path(a.out) / "maps" / f"{Path(name).stem}.npz")
    g = np.load(mdir / f"{Path(name).stem}.npz")
    rgb = z["rgb"].astype(np.float32)
    photo = M.load_image(scene.image_dir / name).numpy()           # the evaluator side: reads a test photo only to score
    err = np.abs(rgb - photo).mean(-1)
    zero = np.zeros(err.shape, np.float32)
    maps = {"V1": fill_signal("V1", z["V1"]), "V2": fill_signal("V2", z["V2"]), "V4": fill_signal("V4", z["V4"]),
            "V5": fill_signal("V5", z["V5"]), "S3": z["S3"].astype(np.float32), "S5": z["S5"].astype(np.float32)}
    grids = {k: block_grid(v).numpy() for k, v in maps.items()}
    v3 = z["V3"].astype(np.float32)[: err.shape[0] // BLOCK, : err.shape[1] // BLOCK]
    grids["V3"] = fill_signal("V3", v3)
    grids["TEX"] = -texture_std(rgb).numpy()
    bs = H1.block_stats(err, {k: zero for k in H1.SIGNALS}, g["observed"], ~g["observed"] & ~g["unknown"], g["unknown"],
                        g["n_views"].astype(np.float32))
    by, bx = bs["by"], bs["bx"]
    out = {"err": bs["err"], "label": bs["label"], "obs_frac": bs["obs_frac"], "by": by, "bx": bx,
           "C5": np.full(len(by), -meta["dist_spacings"][name])}
    for k, gr in grids.items():
        out[k] = gr[by, bx]
    return out, grids, z["S5"].astype(np.float32), z["alpha"].astype(np.float32), g, rgb


def _cat(parts):
    return {k: np.concatenate([p[k] for p in parts]) for k in parts[0]}


def _row(B, sig, tex="TEX"):
    sel = B["label"] != H1.LAB_MIXED
    return {"spearman": H1.spearman(B[sig], B["err"]), "partial": partial_spearman(B[sig], B["err"], B[tex]),
            "auc": H1.auc(B[sig][sel], B["label"][sel] == H1.LAB_OBS)}


def _picture2(path, photo, rgb, err, sig, claimed, observed, unknown, title):
    import cv2
    gray = lambda m: np.repeat(np.clip(m, 0, 1)[..., None], 3, 2)
    emask = np.zeros(err.shape + (3,), np.float32)
    ob, unk = np.asarray(observed, bool), np.asarray(unknown, bool)
    emask[ob] = (0.2, 0.8, 0.2); emask[~ob & ~unk] = (0.85, 0.15, 0.15); emask[unk] = (0.3, 0.3, 0.3)
    panels = [photo, rgb, gray(err * 4), gray(sig), gray(claimed.astype(np.float32)), emask]
    names = ["photo", "render", "abs error x4", title, "claimed as filmed (white)", "evaluator: green obs, red unobs"]
    tiles = []
    for p, n in zip(panels, names):
        im = (np.clip(p, 0, 1) * 255).astype(np.uint8)[..., ::-1].copy()
        cv2.putText(im, n, (6, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 255), 2)
        tiles.append(im)
    cv2.imwrite(str(path), np.concatenate([np.concatenate(tiles[:3], 1), np.concatenate(tiles[3:], 1)], 0))


def _pixel_eval(a, scene, mdir, names, claim_fn, meta):
    """False-claim rate (pixels of the evaluator's unobserved mask shown as filmed with alpha >= 0.5), with the stock (nothing
    hidden) rate beside it, the share of observed pixels hidden and the primary PSNR with and without the hiding."""
    from afterframe.eval import curves as C, metrics as M
    mean_rgb = torch.tensor(meta["mean_rgb"])
    tot = {"un": 0, "fc": 0, "fc0": 0, "obs": 0, "hid": 0}
    p0, p1 = [], []
    for name in names:
        z = np.load(Path(a.out) / "maps" / f"{Path(name).stem}.npz")
        g = np.load(mdir / f"{Path(name).stem}.npz")
        m = C.image_masks(g["observed"], g["novelty_deg"], g["unknown"])
        rgb = torch.from_numpy(z["rgb"].astype(np.float32))
        photo = M.load_image(scene.image_dir / name)
        alpha = torch.from_numpy(z["alpha"].astype(np.float32))
        cl = torch.from_numpy(claim_fn(name)).bool()
        lay = C.unobserved_numbers(rgb, photo, m["unobserved"], cl, alpha)
        stk = C.unobserved_numbers(rgb, photo, m["unobserved"], torch.ones_like(cl), alpha)
        tot["un"] += lay["n_unobserved"]; tot["fc"] += lay["n_false_claim"]; tot["fc0"] += stk["n_false_claim"]
        tot["obs"] += int(m["observed"].sum()); tot["hid"] += int((m["observed"] & ~cl).sum())
        if "primary" in C.counting_masks(m):
            pm = m["primary"]
            p0.append(M.cap_psnr(M.masked_psnr(rgb, photo, pm)[0]))
            p1.append(M.cap_psnr(M.masked_psnr(M.apply_refusal(rgb, pm & ~cl, mean_rgb), photo, pm)[0]))
    return {"false_claim_stock": tot["fc0"] / max(tot["un"], 1), "false_claim_rule": tot["fc"] / max(tot["un"], 1),
            "observed_hidden": tot["hid"] / max(tot["obs"], 1), "n_unobserved_px": tot["un"],
            "primary_psnr_plain": float(np.mean(p0)) if p0 else None, "primary_psnr_rule": float(np.mean(p1)) if p1 else None,
            "n_primary_images": len(p0)}


def _table_stage(a):
    from afterframe.ingest.colmap_scene import load_colmap_scene
    out = Path(a.out)
    meta = json.loads((out / "meta.json").read_text())
    cfg = json.loads((Path(a.run) / "config.json").read_text())
    scene = load_colmap_scene(cfg["scene"], a.images)
    mdir = Path(a.masks)
    test = meta["test_sorted"]
    halfA = [n for j, n in enumerate(test) if j % 2 == HALF_A_PARITY]
    halfB = [n for j, n in enumerate(test) if j % 2 != HALF_A_PARITY]
    per, grids, s5px = {}, {}, {}
    loaded = halfA if a.half_a_only else test
    for n in loaded:
        per[n], grids[n], s5px[n], _, _, _ = _per_image(a, scene, mdir, n, meta)
    A = _cat([per[n] for n in halfA])
    ALL = _cat([per[n] for n in loaded])
    res = {"halves": {"A": halfA, "B": halfB}, "n_blocks": {"A": int(len(A["err"]))}}
    lines = []
    P = lambda s="": (lines.append(s), print(s, flush=True))

    # ---------------- controls, before any V number
    P("== CONTROLS (printed before any V number; blocks pooled over %d photos) ==" % len(loaded))
    rng = np.random.default_rng(0)
    c1 = {k: H1.spearman(ALL[k][rng.permutation(len(ALL[k]))], ALL["err"]) for k in ALL_SIGNALS + ("TEX", "C5")}
    c2 = H1.spearman(-ALL["err"], ALL["err"])
    leak = meta.get("leak", {})
    c3_max = max([v["max_abs_diff"] for v in leak.values()], default=float("nan"))
    c3_loads = sum(v.get("noise_served_loads", 0) for v in leak.values())
    c4 = H1.spearman(ALL["TEX"], ALL["err"])
    c5 = H1.spearman(ALL["C5"], ALL["err"])
    ctl_ok = {"C1": all(abs(v) < 0.02 for v in c1.values()), "C2": abs(c2 + 1) < 5e-4,
              "C3": bool(leak) and c3_max == 0.0}
    P(f"C1 shuffled: max |Spearman| over signals = {max(abs(v) for v in c1.values()):.4f} (need < 0.02): {'PASS' if ctl_ok['C1'] else 'FAIL'}")
    P(f"C2 minus the error itself: {c2:.4f} (need -1.000): {'PASS' if ctl_ok['C2'] else 'FAIL'}")
    P(f"C3 leak (every test photo -> noise, maps recomputed): {len(leak)} poses, largest abs difference {c3_max!r}, "
      f"test photos actually read {c3_loads}: {'PASS' if ctl_ok['C3'] else 'FAIL'}")
    P(f"C4 texture alone (std of the render in the block, sign = smooth trusted): Spearman {c4:+.3f}")
    P(f"C5 distance to the nearest training camera, in path spacings (spacing {meta['spacing']:.4f}), one number per photo: Spearman {c5:+.3f}")
    res["controls"] = {"C1": c1, "C2": c2, "C3": {"max_abs_diff": c3_max, "poses": sorted(leak), "test_photo_loads": c3_loads},
                       "C4": c4, "C5": c5, "ok": ctl_ok}
    res["controls_all_pass"] = bool(all(ctl_ok.values()))
    if not res["controls_all_pass"]:
        P("*** A CONTROL FAILED: the signals below are not trustworthy until it is explained. ***")

    # ---------------- half A
    rowsA = {k: _row(A, k) for k in ALL_SIGNALS + ("TEX", "C5")}
    P("\n== HALF A (%d photos, %d blocks): Spearman / partial given texture / AUC observed vs never-filmed ==" % (len(halfA), len(A["err"])))
    for k, r in rowsA.items():
        P(f"{k:4s} {r['spearman']:+.3f} / {r['partial']:+.3f} / {r['auc']:.3f}   {SIGNAL_TEXT.get(k, 'texture control' if k == 'TEX' else 'distance control')}")
    cand = sorted(ALL_SIGNALS, key=lambda k: (rowsA[k]["partial"] if np.isfinite(rowsA[k]["partial"]) else 9))
    best1, best2 = cand[0], cand[1]
    P(f"strongest partial on half A: {best1} ({rowsA[best1]['partial']:+.3f}), {best2} ({rowsA[best2]['partial']:+.3f}) -> combined = rank average of {best1} and {best2}")
    res["half_A"] = rowsA
    res["combined_of"] = [best1, best2]

    def combo(ref, vals1, vals2):
        return (rank_ref(ref[best1], vals1) + rank_ref(ref[best2], vals2)) / 2

    refA = {k: A[k] for k in (best1, best2)}
    A["COMB"] = combo(refA, A[best1], A[best2])
    rowsA["COMB"] = _row(A, "COMB")
    P(f"COMB {rowsA['COMB']['spearman']:+.3f} / {rowsA['COMB']['partial']:+.3f} / {rowsA['COMB']['auc']:.3f}")
    obsA = A["label"] == H1.LAB_OBS
    thr = {k: claim_threshold(A[k][obsA]) for k in ALL_SIGNALS + ("COMB",)}
    res["threshold_half_A"] = thr
    P("claim thresholds chosen on half A (hide <= 5 % of observed blocks): " + ", ".join(f"{k} {v:.4g}" for k, v in thr.items()))

    if a.half_a_only:
        print("half-A-only dry run: stopping before half B")
        return
    B = _cat([per[n] for n in halfB])
    res["n_blocks"]["B"] = int(len(B["err"]))
    # ---------------- half B, once
    rowsB = {k: _row(B, k) for k in ALL_SIGNALS + ("TEX", "C5")}
    refB = {k: B[k] for k in (best1, best2)}
    B["COMB"] = combo(refB, B[best1], B[best2])
    rowsB["COMB"] = _row(B, "COMB")
    obsB, unobB = B["label"] == H1.LAB_OBS, B["label"] == H1.LAB_UNOBS
    P("\n== HALF B (%d photos, %d blocks; %d observed, %d never-filmed): Spearman / partial / AUC | block-level at half A's threshold: observed hidden, never-filmed claimed ==" %
      (len(halfB), len(B["err"]), obsB.sum(), unobB.sum()))
    for k in ALL_SIGNALS + ("COMB", "TEX", "C5"):
        r = rowsB[k]
        extra = ""
        if k in thr:
            cl = B[k] >= thr[k]
            r["block_observed_hidden"] = float((~cl[obsB]).mean())
            r["block_unobserved_claimed"] = float(cl[unobB].mean()) if unobB.any() else float("nan")
            extra = f" | {r['block_observed_hidden'] * 100:5.1f}% / {r['block_unobserved_claimed'] * 100:5.1f}%"
        P(f"{k:4s} {r['spearman']:+.3f} / {r['partial']:+.3f} / {r['auc']:.3f}{extra}")
    res["half_B"] = rowsB

    # pixel-level price (best single, combined, S5 at half A's threshold and at the viewer's own 0.5)
    singles_best = best1
    gridrefB = {k: np.concatenate([grids[n][k][per[n]["by"], per[n]["bx"]] for n in halfB]) for k in (best1, best2)}

    def claim_single(k):
        return lambda name: expand_grid(grids[name][k], *s5px[name].shape) >= thr[k]

    def claim_comb(name):
        g = (rank_ref(gridrefB[best1], grids[name][best1]) + rank_ref(gridrefB[best2], grids[name][best2])) / 2
        return expand_grid(g, *s5px[name].shape) >= thr["COMB"]
    res["pixel"] = {
        f"{best1}_at_A_threshold": _pixel_eval(a, scene, mdir, halfB, claim_single(best1), meta),
        "COMB_at_A_threshold": _pixel_eval(a, scene, mdir, halfB, claim_comb, meta),
        "S5_at_A_threshold": _pixel_eval(a, scene, mdir, halfB, claim_single("S5"), meta),
        "S5_viewer_rule_0.5": _pixel_eval(a, scene, mdir, halfB, lambda n: s5px[n] >= H1.PRESENT_THRESHOLD, meta)}
    P("\n== HALF B pixel level: false-claim (stock -> rule) | observed pixels hidden | primary PSNR plain -> with hiding ==")
    for k, v in res["pixel"].items():
        P(f"{k:26s} {v['false_claim_stock']:.4f} -> {v['false_claim_rule']:.4f} | {v['observed_hidden'] * 100:.1f}% | "
          f"{v['primary_psnr_plain']:.3f} -> {v['primary_psnr_rule']:.3f} (n={v['n_primary_images']})")

    # ---------------- verdict words (PREREG section 14 line applied to half B; combined signal is the one fixed by the rule)
    def word(r):
        return "informative on garden" if r["spearman"] <= INFORMATIVE else "decorative on garden"
    v = {"combined": {"signal": f"{best1}+{best2}", "spearman": rowsB["COMB"]["spearman"], "partial": rowsB["COMB"]["partial"],
                      "word": word(rowsB["COMB"]), "partial_beyond_line": bool(rowsB["COMB"]["partial"] <= INFORMATIVE)},
         "best_single_by_half_A": {"signal": best1, "spearman": rowsB[best1]["spearman"], "partial": rowsB[best1]["partial"],
                                   "word": word(rowsB[best1]), "partial_beyond_line": bool(rowsB[best1]["partial"] <= INFORMATIVE)},
         "S5": {"spearman": rowsB["S5"]["spearman"], "partial": rowsB["S5"]["partial"], "word": word(rowsB["S5"])}}
    res["verdict"] = v
    P("\nVERDICT WORDS (half B, line -0.5, not moved):")
    for k, x in v.items():
        extra = ""
        if x.get("word", "").startswith("informative") and "partial_beyond_line" in x and not x["partial_beyond_line"]:
            extra = "  -> the plain value is beyond the line but the texture-free value is not: the signal follows texture, not filming."
        P(f"  {k}: {x.get('signal', 'S5')} plain {x['spearman']:+.3f}, texture taken out {x['partial']:+.3f} -> {x['word']}{extra}")
    P("One DEV scene is not a verdict on the layer.")

    # ---------------- pictures: two half-B photos (the most never-filmed blocks)
    nun = {n: int((per[n]["label"] == H1.LAB_UNOBS).sum()) for n in halfB}
    picks = sorted(halfB, key=lambda n: -nun[n])[:2]
    (out / "check").mkdir(exist_ok=True)
    from afterframe.eval import metrics as M
    for n in picks:
        z = np.load(out / "maps" / f"{Path(n).stem}.npz")
        g = np.load(mdir / f"{Path(n).stem}.npz")
        rgb = z["rgb"].astype(np.float32)
        photo = M.load_image(scene.image_dir / n).numpy()
        err = np.abs(rgb - photo).mean(-1)
        gc = (rank_ref(gridrefB[best1], grids[n][best1]) + rank_ref(gridrefB[best2], grids[n][best2])) / 2
        sig = expand_grid(gc, *err.shape)
        _picture2(out / "check" / f"{Path(n).stem}.png", photo, rgb, err, sig, claim_comb(n), g["observed"], g["unknown"],
                  f"combined {best1}+{best2} (rank)")
        print("picture", out / "check" / f"{Path(n).stem}.png")
    res["pictures"] = [str(out / "check" / f"{Path(n).stem}.png") for n in picks]
    (out / "honesty2.json").write_text(json.dumps(H1._js(res), indent=1))
    (out / "table.txt").write_text("\n".join(lines) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--masks", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--stage", choices=("maps", "table"), default="table")
    ap.add_argument("--half", choices=("A", "B", "all"), default="all", help="maps stage: which test photos (by position in the sorted list)")
    ap.add_argument("--leak-n", type=int, default=0, help="maps stage: C3 on this many poses of this call")
    ap.add_argument("--half-a-only", action="store_true", help="table stage: dry run that never loads half B (debugging)")
    ap.add_argument("--support", default=None)
    ap.add_argument("--constants", default=None)
    a = ap.parse_args(argv)
    from afterframe.eval.run_dev import DevRefusal, refuse_unless_dev
    try:
        refuse_unless_dev(a.name)               # exit 2 before any scene file is opened
    except DevRefusal:
        sys.exit(2)
    a.support = a.support or f"runs/honesty/{a.name}/support.npz"
    (_maps_stage if a.stage == "maps" else _table_stage)(a)


if __name__ == "__main__":
    main()
