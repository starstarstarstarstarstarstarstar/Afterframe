"""One cloud of points from many photos' depth maps, keeping only what several photos agree on (added 2026-11-12; opt-in, NOT a
preregistered switch; plan "one solid, coherent scene from all angles", step 3).

Why. The splat model fits each photo; nothing in it forces the pieces onto ONE surface that still looks right from a side nobody
filmed. Each photo's fitted depth map (afterframe/recon/depth_align.py) says where every pixel of that photo is, in the camera
solve's units. Here those per-photo answers are combined: a pixel becomes a point of the cloud only when photos taken from other
places put a surface at the same spot. Nothing is invented: every point is a filmed pixel, placed where several photos agree it is.

Method (the multi-view consistency check and fusion step of multi-view stereo pipelines, written here from scratch):
 1. Every `stride`-th pixel of every reliable photo is placed in space with its own photo's depth.
 2. The point is projected into every other reliable photo. That photo AGREES when its own depth at that pixel is within `tol`
    (relative) of the point's depth as seen from it AND it stands at a different place: the two lines of sight meet at the point
    at `min_parallax_deg` or more (neighbouring frames of a clip are almost the same picture, so their agreement proves little).
    It SEES PAST the point when its own depth there is more than `free` (relative) deeper: it looked through the spot the point
    claims. Both are counted only for photos standing at a different place.
 3. Kept: at least `min_agree` agreeing photos, and more agreeing photos than photos that see past it (`free` = 0 turns the
    second half off). The see-past rule is what removes the smear a depth map draws between an edge and the wall behind it:
    a few near-identical frames repeat it, every photo from the side looks straight through it.
 4. A kept point moves to the mean of the positions the agreeing photos give it (their own depth along their own line of sight)
    and takes the mean of their pixel colours. Its normal comes from its own photo's depth map (neighbouring pixels).
 5. Points are merged on a grid of `cell` (default a quarter of the median camera spacing): weighted means, weight = 1 + agreeing
    photos; `counts` keeps the largest number of agreeing photos in the cell.

    python -m afterframe.recon.depth_fuse --scene SFM_DIR --images images --aligned ALIGNED.npz --out fused.npz
        [--list NAMES.txt] [--control RAW.npz] [--stride 2 --tol 0.03 --free 0.10 --min-agree 2 --min-parallax 5 --cell-spacings 0.25]

ALIGNED.npz: depth_align's output (names, inv [N,h,w], reliable). `--list` restricts the photos (a hold-out split's TRAINING
frames). `--control RAW.npz` also writes the cloud with NO agreement rule (every pixel, same grid): the do-nothing arm.
fused.npz: points [M,3] f4, colors [M,3] u1, normals [M,3] f4 (unit, facing the photo; 0 = none), counts [M] u2 (agreeing photos),
pixels [M] u4 (pixels merged into the point), meta_json (settings, share of pixels kept, and the check below).
Printed check: the camera solve's own sparse points are the known answer; how far each lies from the cloud is reported (plain
distance and distance along the cloud's normal, in scene units, camera spacings and as a share of the point's distance from the
cameras that saw it). The depth maps were fitted to those points with two numbers per photo, so the check is not fully
independent: it catches a cloud that is in the wrong place, it does not prove every point."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

STRIDE = 2
TOL = 0.03               # agreeing: the other photo's depth within 3 % of the point's (fitted maps miss held-back points by 3.7 %, median)
FREE = 0.10              # seeing past: the other photo's depth more than 10 % deeper (depth_align's own "not reliable" bar)
MIN_AGREE = 2
MIN_PARALLAX_DEG = 5.0
CELL_SPACINGS = 0.25
# all five set on 2026-11-12 before any cloud was drawn or measured
REGION_CELLS = 16        # colour by region: a region is a cube of 16 cloud cells a side (16 x 0.25 = 4 camera spacings)
REGION_TOP = 4           # a point its region's first photo does not see takes the region's 2nd, 3rd or 4th photo
REGION_SHARE = 0.5       # weight of each of the 6 neighbouring regions' scores in a region's choice (neighbours tend to share a photo)
# these three set on 2026-11-13 before any picture


def map_K(fx: float, fy: float, cx: float, cy: float, W: int, H: int, w: int, h: int) -> np.ndarray:
    """Pinhole matrix of a W x H photo, for its w x h depth map (each axis rescaled on its own; pixel centres at +0.5)."""
    return np.array([[fx * w / W, 0, cx * w / W], [0, fy * h / H, cy * h / H], [0, 0, 1]], float)


def pixel_points(inv: torch.Tensor, K: torch.Tensor, w2c: torch.Tensor):
    """One photo's map as points: (world [h,w,3], normal [h,w,3], valid [h,w]). inv = inverse camera-z depth, 0 = no value.
    The normal is the unit normal of the surface through the pixel's left / right and upper / lower neighbours, facing the
    camera; it is 0 where the pixel or one of those neighbours has no value."""
    h, w = inv.shape
    v, u = torch.meshgrid(torch.arange(h, device=inv.device, dtype=torch.float32) + 0.5,
                          torch.arange(w, device=inv.device, dtype=torch.float32) + 0.5, indexing="ij")
    valid = inv > 0
    z = 1.0 / inv.clamp(min=1e-12)
    pc = torch.stack([(u - K[0, 2]) / K[0, 0] * z, (v - K[1, 2]) / K[1, 1] * z, z], -1)
    p = F.pad(pc.permute(2, 0, 1)[None], (1, 1, 1, 1), mode="replicate")[0].permute(1, 2, 0)
    m = F.pad(valid[None, None].float(), (1, 1, 1, 1), mode="replicate")[0, 0] > 0
    n = F.normalize(torch.cross(p[2:, 1:-1] - p[:-2, 1:-1], p[1:-1, 2:] - p[1:-1, :-2], dim=-1), dim=-1)   # down x right = towards the camera
    n = n * (valid & m[1:-1, 2:] & m[1:-1, :-2] & m[2:, 1:-1] & m[:-2, 1:-1])[..., None]
    R, t = w2c[:3, :3], w2c[:3, 3]
    return (pc - t) @ R, n @ R, valid


def merge_grid(points, colors, normals, counts, cell: float, weights=None, quality=None) -> dict:
    """Merge the points that fall in the same cube of side `cell`. Position, colour (0..1 in, uint8 out) and normal are means
    weighted by `weights` (default 1 + counts); counts = the largest count in the cube; pixels = how many points it merged.
    With `quality` [n] (higher = a sharper look at the surface) the cube's COLOUR is not a mean: it is the colour of its one
    best member (averaging the colours of many photos, each a little misplaced, is what blurs the cloud), and "quality" = that
    member's value is returned too."""
    points = np.asarray(points, np.float64).reshape(-1, 3)
    if len(points) == 0:
        return {"points": np.zeros((0, 3), np.float32), "colors": np.zeros((0, 3), np.uint8), "normals": np.zeros((0, 3), np.float32),
                "counts": np.zeros(0, np.uint16), "pixels": np.zeros(0, np.uint32)}
    colors, normals, counts = np.asarray(colors, np.float64), np.asarray(normals, np.float64), np.asarray(counts)
    wgt = 1.0 + counts.astype(np.float64) if weights is None else np.asarray(weights, np.float64)
    ijk = np.floor(points / cell).astype(np.int64); ijk -= ijk.min(0)
    n = ijk.max(0) + 1
    if float(n[0]) * float(n[1]) * float(n[2]) < 2.0 ** 62:
        _, inv = np.unique((ijk[:, 0] * n[1] + ijk[:, 1]) * n[2] + ijk[:, 2], return_inverse=True)
    else:                                       # a few absurdly far points: slower, but no overflow
        _, inv = np.unique(ijk, axis=0, return_inverse=True)
    inv = inv.reshape(-1); M = int(inv.max()) + 1
    sw = np.bincount(inv, wgt, M)
    mean = lambda a: np.stack([np.bincount(inv, a[:, k] * wgt, M) for k in range(3)], 1) / sw[:, None]
    nrm = mean(normals); ln = np.linalg.norm(nrm, axis=1, keepdims=True)
    top = np.zeros(M, np.int64); np.maximum.at(top, inv, counts.astype(np.int64))
    col, extra = mean(colors), {}
    if quality is not None:
        qv = np.asarray(quality, np.float64).reshape(-1)
        order = np.lexsort((qv, inv))                                   # by cube, then quality rising: the last of each cube is its best
        best = order[np.r_[np.flatnonzero(np.diff(inv[order])), len(order) - 1]]
        col, extra = colors[best], {"quality": qv[best].astype(np.float32)}
    return {"points": mean(points).astype(np.float32), "colors": np.clip(np.round(col * 255), 0, 255).astype(np.uint8),
            "normals": np.where(ln > 1e-9, nrm / np.maximum(ln, 1e-9), 0.0).astype(np.float32),
            "counts": np.minimum(top, 65535).astype(np.uint16), "pixels": np.bincount(inv, minlength=M).astype(np.uint32)} | extra


@torch.no_grad()
def fuse(inv, K, w2c, rgb, *, cell: float, stride: int = STRIDE, tol: float = TOL, free: float = FREE, min_agree: int = MIN_AGREE,
         min_parallax_deg: float = MIN_PARALLAX_DEG, use=None, control: bool = False, device: str = "cpu", batch: int = 48, log=None,
         color: str = "mean") -> dict:
    """inv [N,h,w] inverse depth (0 = none), K [3,3] of the MAP grid, w2c [N,4,4], rgb [N,h,w,3] uint8, use [N] bool (default all).
    Returns the merged cloud (see merge_grid) plus "stats"; with control=True also "control" = the cloud with no agreement rule.
    color: "mean" = a point's colour is the mean of the agreeing photos' pixels (the first form); "best" (added 2026-11-12 after
    the owner's "still blurry") = each kept point keeps its OWN photo's pixel, and a grid cube takes the colour of the one member
    that looked at the surface best: quality = cosine between the surface normal and the line to its camera / its depth squared
    (large when close and square-on). Positions and the keep rule are the same in both."""
    if color not in ("mean", "best"):
        raise ValueError("color must be 'mean' or 'best'")
    N, h, w = inv.shape
    K = np.asarray(K, np.float32); K = np.broadcast_to(K, (N, 3, 3)) if K.ndim == 2 else K      # one lens for all, or one per photo
    use = np.ones(N, bool) if use is None else np.asarray(use, bool)
    half = device != "cpu"                       # the stack of maps + photos: half floats on the card, cast per batch
    maps = torch.empty((N, 5, h, w), dtype=torch.float16 if half else torch.float32, device=device)
    for k in range(N):
        d = torch.from_numpy(np.ascontiguousarray(inv[k]).astype(np.float32)).to(device)
        maps[k, 0] = d; maps[k, 1] = (d > 0).to(maps.dtype)
        maps[k, 2:5] = (torch.from_numpy(np.ascontiguousarray(rgb[k])).to(device).float() / 255.0).permute(2, 0, 1)
    Kt = torch.from_numpy(np.ascontiguousarray(K)).to(device); Wt = torch.from_numpy(np.asarray(w2c, np.float32)).to(device)
    centre = -torch.einsum("nji,nj->ni", Wt[:, :3, :3], Wt[:, :3, 3])
    idx = torch.from_numpy(np.flatnonzero(use)).to(device); cos_min = float(np.cos(np.radians(min_parallax_deg)))
    sl = (slice(stride // 2, None, stride), slice(stride // 2, None, stride))
    kept = {"p": [], "c": [], "n": [], "a": [], "q": []}; raw = {"p": [], "c": [], "n": []}
    st = {"photos": int(use.sum()), "pixels": 0, "kept": 0, "too_few_agree": 0, "seen_past": 0}
    for step, i in enumerate(idx.tolist()):
        world, nw, valid = pixel_points(maps[i, 0].float(), Kt[i], Wt[i])
        ok = valid[sl].reshape(-1)
        X, nrm, c0 = world[sl].reshape(-1, 3)[ok], nw[sl].reshape(-1, 3)[ok], maps[i, 2:5][(slice(None),) + sl].float().reshape(3, -1).T[ok]
        a = F.normalize(centre[i] - X, dim=-1)
        sumP, sumC = X.clone(), c0.clone()
        A = torch.zeros(len(X), device=device); T = torch.zeros(len(X), device=device)
        for ch in idx[idx != i].split(batch):
            C = centre[ch][:, None]
            pj = torch.einsum("bij,pj->bpi", Wt[ch, :3, :3], X) + Wt[ch, :3, 3][:, None]
            zj = pj[..., 2]; zs = zj.clamp(min=1e-6)
            Kc = Kt[ch]
            grid = torch.stack([2 * (Kc[:, 0, 0, None] * pj[..., 0] / zs + Kc[:, 0, 2, None]) / w - 1,
                                2 * (Kc[:, 1, 1, None] * pj[..., 1] / zs + Kc[:, 1, 2, None]) / h - 1], -1)
            s = F.grid_sample(maps[ch].float(), grid[:, :, None].clamp(-4, 4), mode="bilinear", padding_mode="zeros", align_corners=False)[..., 0]
            seen = (zj > 1e-6) & (s[:, 1] > 0.999) & (s[:, 0] > 0)           # in front, inside the picture, all four neighbours have a value
            r = 1.0 / (zs * s[:, 0]).clamp(min=1e-12)                        # that photo's depth there / the point's depth from it
            apart = (F.normalize(C - X[None], dim=-1) * a[None]).sum(-1) <= cos_min if min_parallax_deg > 0 else torch.ones_like(seen)
            agree = seen & apart & ((r - 1).abs() <= tol)
            A += agree.sum(0)
            if free > 0:
                T += (seen & apart & (r > 1 + free)).sum(0)
            sumP += ((C + (X[None] - C) * r[..., None]) * agree[..., None]).sum(0)
            sumC += (s[:, 2:5].permute(0, 2, 1) * agree[..., None]).sum(0)
        enough = A >= min_agree
        keep = enough & (A > T) if free > 0 else enough
        st["pixels"] += len(X); st["kept"] += int(keep.sum()); st["too_few_agree"] += int((~enough).sum()); st["seen_past"] += int((enough & ~keep).sum())
        kept["p"].append((sumP / (1 + A)[:, None])[keep].cpu().numpy())
        kept["c"].append((c0 if color == "best" else sumC / (1 + A)[:, None])[keep].cpu().numpy())
        kept["n"].append(nrm[keep].cpu().numpy()); kept["a"].append(A[keep].cpu().numpy().astype(np.int32))
        if color == "best":
            inv_own = maps[i, 0][sl].float().reshape(-1)[ok]
            kept["q"].append(((nrm * a).sum(-1).clamp(min=0.05) * inv_own * inv_own)[keep].cpu().numpy())
        if control:
            raw["p"].append(X.cpu().numpy()); raw["c"].append(c0.cpu().numpy()); raw["n"].append(nrm.cpu().numpy())
        if log and (step % 50 == 0 or step == len(idx) - 1):
            log(f"photo {step + 1} of {len(idx)}: kept {st['kept']} of {st['pixels']} pixels so far")
    cat = lambda v, tail: np.concatenate(v) if v else np.zeros((0,) + tail, np.float32)
    out = merge_grid(cat(kept["p"], (3,)), cat(kept["c"], (3,)), cat(kept["n"], (3,)), cat(kept["a"], ()), cell,
                     quality=cat(kept["q"], ()) if color == "best" else None)
    st["share_kept"] = st["kept"] / max(1, st["pixels"]); st["points"] = len(out["points"])
    out["stats"] = st
    if control:
        p = cat(raw["p"], (3,))
        out["control"] = merge_grid(p, cat(raw["c"], (3,)), cat(raw["n"], (3,)), np.zeros(len(p), np.int32), cell)
    return out


def _look(m, Kj, Wj, cj, X, nrm, tol: float):
    """One photo's look at the points X [P,3]: (sees [P], quality [P], colour [P,3]). m [5,h,w] = its inverse depth, has-a-value,
    r, g, b. It SEES a point that is in front of it, inside its picture, and where its own depth is within `tol` of the point's
    (so the point is not hidden behind something from there). quality = cosine between the point's normal and the line to the
    camera (at least 0.05) / depth squared: large when close and square-on, the measure fuse(color="best") uses."""
    h, w = m.shape[1:]
    pj = X @ Wj[:3, :3].T + Wj[:3, 3]
    zj = pj[:, 2]; zs = zj.clamp(min=1e-6)
    grid = torch.stack([2 * (Kj[0, 0] * pj[:, 0] / zs + Kj[0, 2]) / w - 1, 2 * (Kj[1, 1] * pj[:, 1] / zs + Kj[1, 2]) / h - 1], -1)
    s = F.grid_sample(m[None], grid[None, :, None].clamp(-4, 4), mode="bilinear", padding_mode="zeros", align_corners=False)[0, :, :, 0]
    r = 1.0 / (zs * s[0]).clamp(min=1e-12)
    sees = (zj > 1e-6) & (s[1] > 0.999) & (s[0] > 0) & ((r - 1).abs() <= tol)
    q = (F.normalize(cj - X, dim=-1) * nrm).sum(-1).clamp(min=0.05) / (zs * zs)
    return sees, q, s[2:5].T


@torch.no_grad()
def color_by_region(points, normals, colors, inv, K, w2c, rgb, *, cell: float, region_cells: int = REGION_CELLS, top: int = REGION_TOP,
                    share: float = REGION_SHARE, tol: float = TOL, use=None, quality=None, device: str = "cpu", log=None) -> dict:
    """Colour a finished cloud from ONE photo per REGION (added 2026-11-13: the owner preferred the grain of fuse(color="best")
    to the blur of the mean, and asked for the best photo per region instead of per dot, so neighbouring dots share a photo).

    points [M,3], normals [M,3], colors [M,3] uint8 (kept where no chosen photo sees the point), quality [M] or None (the old
    colour's quality, kept for those points); inv / K / w2c / rgb / use as in fuse (K one [3,3] or one per photo).
    1. Space is cut into cubes of region_cells x cell a side. Every photo scores every region: the sum of _look's quality over the
       region's points that the photo sees.
    2. A region's choice also counts `share` x the scores of its 6 neighbouring regions, so neighbours tend to pick the same
       photo; a photo that sees nothing of the region itself is never chosen. The best `top` photos are kept in order.
    3. Each point takes the pixel (read between pixels) of the first photo on its region's list that sees it.
    Positions are not touched. Returns colors uint8 [M,3], rank uint8 [M] (0 = the region's first photo ... `top` = none of them
    saw it, old colour kept), photo int32 [M] (index of the photo used, -1 = old colour), quality float32 [M] (higher rank first,
    then the look's quality: for thinning), stats."""
    N, h, w = inv.shape
    use = np.ones(N, bool) if use is None else np.asarray(use, bool)
    K = np.asarray(K, np.float32); K = np.broadcast_to(K, (N, 3, 3)) if K.ndim == 2 else K
    Kt = torch.from_numpy(np.ascontiguousarray(K)).to(device); Wt = torch.from_numpy(np.asarray(w2c, np.float32)).to(device)
    centre = -torch.einsum("nji,nj->ni", Wt[:, :3, :3], Wt[:, :3, 3])
    pts = np.asarray(points, np.float64).reshape(-1, 3); M = len(pts)
    X = torch.from_numpy(pts.astype(np.float32)).to(device); nrm = torch.from_numpy(np.asarray(normals, np.float32)).to(device)
    side = float(region_cells) * float(cell)
    ijk = np.floor(pts / side).astype(np.int64); ijk -= ijk.min(0) - 1; dims = ijk.max(0) + 2          # one empty cube all round
    keys, rid = np.unique((ijk[:, 0] * dims[1] + ijk[:, 1]) * dims[2] + ijk[:, 2], return_inverse=True)
    R = len(keys); rid_t = torch.from_numpy(rid.reshape(-1)).to(device)
    photos = np.flatnonzero(use).tolist()

    def photo_map(j):
        d = torch.from_numpy(np.ascontiguousarray(inv[j]).astype(np.float32)).to(device)
        return torch.cat([d[None], (d > 0).float()[None], (torch.from_numpy(np.ascontiguousarray(rgb[j])).to(device).float() / 255.0).permute(2, 0, 1)])

    S = torch.zeros((R, N), device=device)
    for n, j in enumerate(photos):
        sees, q, _ = _look(photo_map(j), Kt[j], Wt[j], centre[j], X, nrm, tol)
        S[:, j] = torch.zeros(R, device=device).index_add_(0, rid_t, q * sees)
        if log and (n % 100 == 0 or n == len(photos) - 1):
            log(f"region scores: photo {n + 1} of {len(photos)}")
    Sn = S.clone()
    for off in (int(dims[1] * dims[2]), int(dims[2]), 1):
        for sgn in (1, -1):
            nk = keys + sgn * off; pos = np.minimum(np.searchsorted(keys, nk), R - 1); has = keys[pos] == nk
            a, b = torch.from_numpy(np.flatnonzero(has)).to(device), torch.from_numpy(pos[has]).to(device)
            Sn[a] += share * S[b]
    Sn = torch.where(S > 0, Sn, torch.zeros_like(Sn))
    top = min(int(top), N)
    top_v, top_i = Sn.topk(top, dim=1)
    rank = torch.full((M,), top, dtype=torch.int64, device=device); used = torch.full((M,), -1, dtype=torch.int64, device=device)
    col = torch.from_numpy(np.asarray(colors, np.float32) / 255.0).to(device)
    ql = torch.zeros(M, device=device) if quality is None else torch.from_numpy(np.asarray(quality, np.float32)).to(device).clone()
    for n, j in enumerate(photos):
        rj = torch.full((R,), top, dtype=torch.int64, device=device)
        for k in range(top - 1, -1, -1):
            rj[(top_i[:, k] == j) & (top_v[:, k] > 0)] = k
        pr = rj[rid_t]; idx = torch.nonzero(pr < rank)[:, 0]
        if len(idx) == 0:
            continue
        sees, q, c = _look(photo_map(j), Kt[j], Wt[j], centre[j], X[idx], nrm[idx], tol)
        t = idx[sees]
        rank[t] = pr[t]; used[t] = j; col[t] = c[sees]; ql[t] = q[sees]
    rk = rank.cpu().numpy()
    first = top_i[:, 0].cpu().numpy(); nb = []
    for off in (int(dims[1] * dims[2]), int(dims[2]), 1):                 # how often two touching regions chose the same first photo
        nk = keys + off; pos = np.minimum(np.searchsorted(keys, nk), R - 1); has = keys[pos] == nk
        nb.append(first[has] == first[pos[has]])
    nb = np.concatenate(nb) if nb else np.zeros(0, bool)
    stats = {"regions": int(R), "region_side": side, "points": int(M), "photos_chosen_first": int(len(np.unique(first))),
             "share_by_rank": [float(np.mean(rk == k)) for k in range(top)], "share_old_colour_kept": float(np.mean(rk == top)) if M else 0.0,
             "touching_regions_with_the_same_first_photo": float(nb.mean()) if len(nb) else None}
    return {"colors": np.clip(np.round(col.cpu().numpy() * 255), 0, 255).astype(np.uint8), "rank": rk.astype(np.uint8),
            "photo": used.cpu().numpy().astype(np.int32),
            "quality": ((top - rank).float() + ql / (1 + ql)).cpu().numpy().astype(np.float32), "stats": stats}


def cloud_check(points, normals, ref_xyz, ref_depth, spacing: float) -> dict:
    """How far the known points `ref_xyz` lie from the cloud: distance to the nearest cloud point, and the part of that distance
    along that point's normal (how far off its SURFACE; sideways gaps between points do not count). ref_depth = each known point's
    distance from the cameras that saw it, for the relative numbers."""
    from scipy.spatial import cKDTree
    if len(points) == 0 or len(ref_xyz) == 0:
        return {"known_points": int(len(ref_xyz)), "cloud_points": int(len(points))}
    d, k = cKDTree(points).query(ref_xyz, k=1)
    nrm = normals[k]; has = np.linalg.norm(nrm, axis=1) > 0.5
    plane = np.abs(((ref_xyz - points[k]) * nrm).sum(1))[has]
    q = lambda a, p: float(np.percentile(a, p)) if len(a) else None
    return {"known_points": int(len(ref_xyz)), "cloud_points": int(len(points)),
            "distance_median": q(d, 50), "distance_p90": q(d, 90), "distance_median_spacings": q(d, 50) / spacing,
            "distance_median_share_of_depth": q(d / ref_depth, 50), "share_within_1_spacing": float(np.mean(d <= spacing)),
            "along_normal_median": q(plane, 50), "along_normal_p90": q(plane, 90),
            "along_normal_median_share_of_depth": q(plane / ref_depth[has], 50), "along_normal_p90_share_of_depth": q(plane / ref_depth[has], 90)}


def save_cloud(path, cloud: dict, meta: dict):
    np.savez_compressed(path, points=cloud["points"], colors=cloud["colors"], normals=cloud["normals"], counts=cloud["counts"],
                        pixels=cloud["pixels"], meta_json=json.dumps(meta), **{k: cloud[k] for k in ("quality", "rank", "photo") if k in cloud})


def main(argv=None):
    import pycolmap
    from PIL import Image
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True); ap.add_argument("--images", default="images")
    ap.add_argument("--aligned", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--list"); ap.add_argument("--control")
    ap.add_argument("--stride", type=int, default=STRIDE); ap.add_argument("--tol", type=float, default=TOL)
    ap.add_argument("--free", type=float, default=FREE); ap.add_argument("--min-agree", type=int, default=MIN_AGREE)
    ap.add_argument("--min-parallax", type=float, default=MIN_PARALLAX_DEG); ap.add_argument("--cell-spacings", type=float, default=CELL_SPACINGS)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu"); ap.add_argument("--batch", type=int, default=48)
    ap.add_argument("--color", default="mean", choices=["mean", "best", "region"],
                    help="mean of the agreeing photos (default), the one best look per grid cube, or one best photo per region (color_by_region)")
    ap.add_argument("--region-cells", type=int, default=REGION_CELLS); ap.add_argument("--region-top", type=int, default=REGION_TOP)
    ap.add_argument("--region-share", type=float, default=REGION_SHARE)
    ap.add_argument("--check-points", default="all", choices=["all", "even", "odd"],
                    help="the known-answer check uses only the camera solve's points with an even / odd id (the half depth_align --fit-points left out)")
    a = ap.parse_args(argv)
    rec = pycolmap.Reconstruction(str(Path(a.scene) / "sparse/0"))
    by_name = {im.name: im for im in rec.images.values()}
    d = np.load(a.aligned)
    names = [str(n) for n in d["names"]]; use = np.asarray(d["reliable"], bool).copy()
    if a.list:
        want = set(Path(a.list).read_text().split()); use &= np.array([n in want for n in names])
    use &= np.array([n in by_name for n in names])
    inv = d["inv"]; h, w = inv.shape[1:]
    w2c = np.tile(np.eye(4), (len(names), 1, 1)); rgb = np.zeros((len(names), h, w, 3), np.uint8); K = np.tile(np.eye(3), (len(names), 1, 1))
    for k, n in enumerate(names):
        if not use[k]:
            continue
        im = by_name[n]; cam = rec.cameras[im.camera_id]; w2c[k, :3] = im.cam_from_world().matrix()
        K[k] = map_K(*cam.params[:4], cam.width, cam.height, w, h)        # one lens per photo (several clips = several lenses)
        with Image.open(Path(a.scene) / a.images / n) as f:
            rgb[k] = np.asarray(f.convert("RGB").resize((w, h), Image.BILINEAR))
    order = sorted(by_name)                        # the clip's own order: spacing = median step between neighbouring photos
    cen = np.array([-by_name[n].cam_from_world().matrix()[:, :3].T @ by_name[n].cam_from_world().matrix()[:, 3] for n in order])
    spacing = float(np.median(np.linalg.norm(np.diff(cen, axis=0), axis=1))); cell = a.cell_spacings * spacing
    print(f"{int(use.sum())} photos, maps {w} x {h}, camera spacing {spacing:.5f}, cell {cell:.5f}, device {a.device}", flush=True)
    out = fuse(inv, K, w2c, rgb, cell=cell, stride=a.stride, tol=a.tol, free=a.free, min_agree=a.min_agree, min_parallax_deg=a.min_parallax,
               use=use, control=bool(a.control), device=a.device, batch=a.batch, log=lambda s: print(s, flush=True),
               color="best" if a.color == "region" else a.color)
    region = None
    if a.color == "region":
        rc = color_by_region(out["points"], out["normals"], out["colors"], inv, K, w2c, rgb, cell=cell, region_cells=a.region_cells,
                             top=a.region_top, share=a.region_share, tol=a.tol, use=use, quality=out["quality"], device=a.device,
                             log=lambda s: print(s, flush=True))
        out["colors"], out["quality"] = rc["colors"], rc["quality"]; out["rank"], out["photo"] = rc["rank"], rc["photo"]
        region = rc["stats"] | {"region_cells": a.region_cells, "top": a.region_top, "share": a.region_share}
    from afterframe.recon.depth_align import tracks_of
    rec_t, tracks_note = tracks_of(a.scene, rec)   # a several-source scene keeps its photo-to-point records in its own sfm/sparse/0
    cen_id = {im.image_id: -im.cam_from_world().matrix()[:, :3].T @ im.cam_from_world().matrix()[:, 3] for im in rec_t.images.values()}
    ref, ref_depth = [], []
    for pid, p in rec_t.points3D.items():          # the known answer: points the camera solve saw in 3 photos or more
        ids = [e.image_id for e in p.track.elements]
        if len(ids) >= 3 and (a.check_points == "all" or (pid % 2 == 0) == (a.check_points == "even")):
            ref.append(p.xyz); ref_depth.append(float(np.median([np.linalg.norm(p.xyz - cen_id[i]) for i in ids])))
    ref, ref_depth = np.array(ref), np.array(ref_depth)
    meta = {"settings": {"stride": a.stride, "tol": a.tol, "free": a.free, "min_agree": a.min_agree, "min_parallax_deg": a.min_parallax,
                         "cell": cell, "cell_spacings": a.cell_spacings, "spacing": spacing, "aligned": str(a.aligned), "list": a.list, "map_wh": [w, h],
                         "color": a.color, "check_points": a.check_points, "photo_to_point_records": tracks_note},
            "photos": [n for n, u in zip(names, use) if u], "stats": out["stats"],
            "agreeing_photos_per_point": {"median": float(np.median(out["counts"])) if len(out["counts"]) else None,
                                          "share_5_or_more": float(np.mean(out["counts"] >= 5)) if len(out["counts"]) else None},
            "known_points_check": cloud_check(out["points"], out["normals"], ref, ref_depth, spacing)}
    if region:
        meta["colour_by_region"] = region
    if a.control:
        c = out["control"]
        meta["control_no_agreement_rule"] = {"points": len(c["points"]), "known_points_check": cloud_check(c["points"], c["normals"], ref, ref_depth, spacing)}
        save_cloud(a.control, c, {"settings": dict(meta["settings"], min_agree=0, free=0.0, note="no agreement rule: every pixel"), "photos": meta["photos"]})
    save_cloud(a.out, out, meta)
    print(json.dumps({k: v for k, v in meta.items() if k != "photos"}, indent=1))


if __name__ == "__main__":
    main()
