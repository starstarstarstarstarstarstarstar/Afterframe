"""Score the bundle FILE the viewer loads (scene.spz, viewer/src/main.ts:88) through the same scoring path as the model,
for a grid of splat budgets and orders, and apply the written rule of docs/PREREG.md section 19 slot S9 (`pick`).

  build : CPU. run -> for each (budget, order) a scene.spz (selection -> write_gs_ply -> splat-transform)     [taskset/nice]
  score : GPU (queue). known answers K1-K5, then the grid -> runs/bundle_budget/NAME/grid.json
  pick  : CPU. grid.json (+ optional fps.json) -> the S9 pick

SPZ v4 layout (read from the installed splat-transform, dist/index.mjs ~l.24265-24540): 32-byte header (magic NGSP, version,
numPoints, shDegree, fractionalBits, flags, numStreams, tocOffset), a table of (compressed, uncompressed) sizes, then zstd
streams: positions int24 x3 / 2^fractionalBits, alpha u8 (opacity), colour u8 ((b/255-0.5)/0.15 = f_dc), scale u8 (b/16-10 = log),
rotation u32 smallest-three, SH u8 ((b-128)/128). Quantisation is therefore part of what is scored."""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

BUDGETS = (1_500_000, 3_000_000, 5_000_000, "all")
ORDERS = ("volume", "opacity", "random")
FAITHFUL_DB = 0.5          # PREREG section 19 S9 line 2 (not moved)
DRAWABLE_FPS = 60.0        # PREREG section 19 S9 line 3 (not moved)
ROOT = Path(__file__).resolve().parents[2]
ST = ROOT / "viewer/node_modules/.bin/splat-transform"
SPZ_COLOR_SCALE = 0.15


class BundleRefused(ValueError):
    pass


# ------------------------------------------------------------------ reader
def _unzstd(b: bytes) -> bytes:
    p = subprocess.run(["zstd", "-dc"], input=b, capture_output=True)
    if p.returncode != 0:
        raise BundleRefused("zstd stream does not decode: " + p.stderr.decode()[:120])
    return p.stdout


def read_spz(path, expect_count=None) -> dict:
    """Decode scene.spz (v4, or gzip v2/v3 not supported) -> means, sh0 [N,1,3], shN [N,K-1,3], opacity_logit, scales_log,
    quats (w,x,y,z), plus 'opacity' (the stored u8/255), 'meta'."""
    raw = Path(path).read_bytes()
    if len(raw) < 32 or raw[:4] != b"NGSP":
        raise BundleRefused("not an SPZ v4 file (magic)")
    version = int.from_bytes(raw[4:8], "little")
    n = int.from_bytes(raw[8:12], "little")
    sh_deg, frac, flags, nstreams = raw[12], raw[13], raw[14], raw[15]
    toc = int.from_bytes(raw[16:20], "little")
    if version != 4:
        raise BundleRefused(f"SPZ version {version} not supported by this reader")
    if expect_count is not None and n != expect_count:
        raise BundleRefused(f"file holds {n} splats, scene.json says {expect_count}")
    k = {0: 0, 1: 9, 2: 24, 3: 45}[sh_deg]
    sizes = [n * 9, n, n * 3, n * 3, n * 4] + ([n * k] if sh_deg else [])
    if nstreams != len(sizes):
        raise BundleRefused("stream count")
    off = toc + nstreams * 16
    st = []
    for i in range(nstreams):
        cs = int.from_bytes(raw[toc + 16 * i:toc + 16 * i + 8], "little")
        us = int.from_bytes(raw[toc + 16 * i + 8:toc + 16 * i + 16], "little")
        if us != sizes[i] or off + cs > len(raw):
            raise BundleRefused(f"stream {i}: size table does not match")
        d = _unzstd(raw[off:off + cs])
        if len(d) != us:
            raise BundleRefused(f"stream {i}: decoded size differs")
        st.append(np.frombuffer(d, np.uint8))
        off += cs
    pos = st[0].reshape(n, 3, 3).astype(np.int32)
    v = pos[..., 0] | (pos[..., 1] << 8) | (pos[..., 2] << 16)
    v = np.where(v & 0x800000, v | ~0xFFFFFF, v)
    means = (v.astype(np.float64) / (1 << frac)).astype(np.float32)
    a = st[1].astype(np.float64) / 255.0
    ac = np.clip(a, 0.5 / 255, 1 - 0.5 / 255)
    opa_logit = np.log(ac / (1 - ac)).astype(np.float32)
    col = ((st[2].reshape(n, 3).astype(np.float64) / 255 - 0.5) / SPZ_COLOR_SCALE).astype(np.float32)
    scales = (st[3].reshape(n, 3).astype(np.float32) / 16.0 - 10.0)
    packed = st[4].view("<u4")
    largest = (packed >> 30).astype(np.int64)
    q = np.zeros((n, 4), np.float64)
    rem = packed.copy()
    sumsq = np.zeros(n)
    for j in (3, 2, 1, 0):
        mag = (rem & 511).astype(np.float64)
        neg = ((rem >> 9) & 1).astype(bool)
        use = largest != j
        rem = np.where(use, rem >> 10, rem)
        val = np.sqrt(0.5) * mag / 511
        val = np.where(neg, -val, val)
        use = largest != j
        q[:, j] = np.where(use, val, 0.0)
        sumsq += np.where(use, val * val, 0.0)
    q[np.arange(n), largest] = np.sqrt(np.maximum(0.0, 1 - sumsq))
    quats = np.stack([q[:, 3], q[:, 0], q[:, 1], q[:, 2]], 1).astype(np.float32)   # w,x,y,z
    if sh_deg:
        rest = ((st[5].reshape(n, k // 3, 3).astype(np.float32) - 128.0) / 128.0)   # [N,coeff,channel]
    else:
        rest = np.zeros((n, 0, 3), np.float32)
    return {"means": means, "sh0": col.reshape(n, 1, 3), "shN": rest, "opacity_logit": opa_logit, "scales_log": scales,
            "quats": quats, "opacity": a.astype(np.float32),
            "meta": {"version": version, "n": n, "sh_degree": sh_deg, "fractional_bits": frac,
                     "bits": {"position": 24, "opacity": 8, "colour_dc": 8, "scale": 8, "rotation": "10x3+2",
                              "sh_rest": 8}, "colour_terms_per_splat": 3 + k}}


def decoded_hash(d: dict) -> str:
    h = hashlib.sha256()
    for key in ("means", "sh0", "shN", "opacity_logit", "scales_log", "quats"):
        h.update(np.ascontiguousarray(d[key]).tobytes())
    return h.hexdigest()


def to_model_splats(d: dict, device="cuda") -> dict:
    import torch
    t = lambda x: torch.as_tensor(np.ascontiguousarray(x), dtype=torch.float32, device=device)
    return {"means": t(d["means"]), "quats": t(d["quats"]), "scales": t(d["scales_log"]), "opacities": t(d["opacity_logit"]),
            "sh0": t(d["sh0"]), "shN": t(d["shN"])}


# ------------------------------------------------------------------ build (CPU)
def bundle_name(budget, order):
    return f"{budget if budget == 'all' else str(budget // 1000) + 'k'}_{order}"


def build_one(S: dict, budget, order, out: Path, keep_ply=False, seed=0) -> dict:
    """S = checkpoint splats (CPU tensors). Writes out/scene.spz (and scene.ply when keep_ply). Returns facts."""
    import torch
    from afterframe.export.ply import write_gs_ply
    from afterframe.export.support import select_splats
    N = len(S["means"])
    k = N if budget == "all" else int(budget)
    keep = np.arange(N) if k >= N else select_splats(S["opacities"], S["scales"], k, order, seed)
    out.mkdir(parents=True, exist_ok=True)
    kt = torch.from_numpy(keep)
    g = lambda key: S[key][kt].numpy()
    write_gs_ply(out / "scene.ply", g("means"), g("sh0"), g("shN"), g("opacities"), g("scales"), g("quats"))
    subprocess.run([str(ST), "-w", str(out / "scene.ply"), str(out / "scene.spz")], check=True, capture_output=True)
    np.save(out / "keep.npy", keep.astype(np.int32))
    if not keep_ply:
        (out / "scene.ply").unlink()
    return {"n": int(len(keep)), "spz_bytes": (out / "scene.spz").stat().st_size}


def build(a):
    import torch
    S = torch.load(Path(a.run) / "ckpt.pt", map_location="cpu", weights_only=False)["splats"]
    root = Path(a.out)
    facts = {}
    for b in BUDGETS:
        for o in (ORDERS if b != "all" else ("volume",)):
            nm = bundle_name(b, o)
            if (root / nm / "scene.spz").exists() and (root / nm / "keep.npy").exists():
                continue
            t = time.time()
            facts[nm] = build_one(S, b, o, root / nm, keep_ply=(o == "volume" and b != "all"))
            print(nm, facts[nm], f"{time.time() - t:.0f}s", flush=True)
    (root / "build.json").write_text(json.dumps(facts, indent=1))


# ------------------------------------------------------------------ scoring (GPU)
def score_splats(splats, sh_degree, scene, test, geo, load_photo, dev="cuda"):
    """-> {variant: {"primary": psnr scene mean (capped per image), "band0": ..., "lpips": primary masked LPIPS mean,
    "n_primary": images counted}} for variants raw, colour. Same masks, cap, colour fit and masked scores as run_scene."""
    import torch
    from afterframe.eval import align, curves as C, metrics as M
    from afterframe.methods.splat_model import SplatModel
    sub = SplatModel.__new__(SplatModel)
    sub.device, sub.splats, sub.sh_degree = torch.device(dev), splats, sh_degree
    acc = {v: {"primary": [], "band0": [], "lpips": []} for v in ("raw", "colour")}
    for name in test:
        i = scene.index(name)
        photo = load_photo(name).to(dev)
        g = geo[name]
        masks = {k: v.to(dev) for k, v in C.image_masks(g["observed"], g["novelty_deg"], g["unknown"]).items()}
        counted = C.counting_masks(masks)
        raw = sub.render(scene.K[i], scene.w2c[i], scene.width, scene.height)["rgb"].detach().float().clamp(0, 1)
        Mx, bx = align.fit_colour(raw, photo)
        imgs = {"raw": raw, "colour": align.apply_colour(raw, Mx, bx)}
        for v, im in imgs.items():
            for key, mk in (("primary", "primary"), ("band0", "band0")):
                if mk in counted:
                    s = C.masked_scores(im, photo, masks[mk])
                    acc[v][key].append(M.cap_psnr(s["psnr"]))
                    if key == "primary":
                        acc[v]["lpips"].append(s["lpips"])
    return {v: {"primary": float(np.mean(a["primary"])), "band0": float(np.mean(a["band0"])) if a["band0"] else None,
                "lpips": float(np.mean(a["lpips"])), "n_primary": len(a["primary"]), "n_band0": len(a["band0"])}
            for v, a in acc.items()}


def made_up_model(n=1000, seed=0):
    import torch
    r = np.random.default_rng(seed)
    P = lambda *s: torch.tensor(r.standard_normal(s), dtype=torch.float32)
    q = P(n, 4)
    q = q / q.norm(dim=1, keepdim=True)
    return {"means": torch.cat([P(n, 2) * 0.6, torch.tensor(r.uniform(2, 4, (n, 1)), dtype=torch.float32)], 1), "quats": q,
            "scales": torch.tensor(r.uniform(-3.4, -2.2, (n, 3)), dtype=torch.float32), "opacities": torch.tensor(r.uniform(0.5, 3, n), dtype=torch.float32),
            "sh0": torch.tensor(r.uniform(-0.8, 1.2, (n, 1, 3)), dtype=torch.float32), "shN": P(n, 15, 3) * 0.05}


def _psnr(a, b):
    import torch
    mse = float(((a - b) ** 2).mean())
    return 10 * np.log10(1 / max(mse, 1e-12))


def known_answers_k5(work: Path, dev="cuda"):
    """K5: a 1,000-splat made-up model, bundled by the same writer, rendered on a made-up camera: PSNR of the bundle against the model."""
    import torch
    from afterframe.methods.splat_model import SplatModel
    S = made_up_model()
    b = build_one(S, "all", "volume", work / "k5")
    d = read_spz(work / "k5" / "scene.spz", expect_count=1000)
    sub = SplatModel.__new__(SplatModel)
    sub.device, sub.sh_degree = torch.device(dev), 3
    K = np.array([[300.0, 0, 160], [0, 300.0, 120], [0, 0, 1]])
    w2c = np.eye(4)
    sub.splats = {k: v.to(dev) for k, v in S.items()}
    a = sub.render(K, w2c, 320, 240)["rgb"].detach().float().clamp(0, 1)
    sub.splats = to_model_splats(d, dev)
    c = sub.render(K, w2c, 320, 240)["rgb"].detach().float().clamp(0, 1)
    return {"psnr_bundle_vs_model_db": _psnr(a, c), "n": b["n"], "spz_bytes": b["spz_bytes"], "mean_abs_diff": float((a - c).abs().mean())}


def k4(spz: Path, expect_count: int, work: Path):
    d = read_spz(spz, expect_count)
    raw = bytearray(spz.read_bytes())
    pos = len(raw) // 2
    raw[pos] ^= 0x01
    bad = work / "bad.spz"
    bad.write_bytes(bytes(raw))
    try:
        e = read_spz(bad, expect_count)
        res = {"outcome": "decodes", "hash_differs": decoded_hash(e) != decoded_hash(d)}
    except BundleRefused as ex:
        res = {"outcome": "refused", "why": str(ex)}
    bad.unlink()
    return {"count_in_file": d["meta"]["n"], "count_expected": expect_count, "one_byte_changed": res, "decoded_sha256": decoded_hash(d)[:16]}


def score_job(a):
    import torch
    from afterframe.eval import curves as C, metrics as M
    from afterframe.eval.refgeom_scene import arm_dirs
    from afterframe.ingest.colmap_scene import load_colmap_scene
    from afterframe.methods.splat_model import SplatModel
    from afterframe.eval.run_dev import refuse_unless_dev
    from afterframe.export.support import select_splats
    refuse_unless_dev(a.name)
    t0 = time.time()
    root = Path(a.out)
    dev = "cuda"
    cfg = json.loads((Path(a.run) / "config.json").read_text())
    scene = load_colmap_scene(Path("data/mipnerf360") / a.name, a.images)
    mdir = arm_dirs(a.name)["off_path"]
    test = [l.strip() for l in (mdir / "test.txt").read_text().split() if l.strip()]
    train = [l.strip() for l in (mdir / "train.txt").read_text().split() if l.strip()]
    assert train == cfg["train_names"] and not set(train) & set(test)
    geo = {n: np.load(mdir / f"{Path(n).stem}.npz") for n in test}
    load = lambda n: M.load_image(scene.image_dir / n)
    ck = torch.load(Path(a.run) / "ckpt.pt", map_location="cpu", weights_only=False)
    S, shd = ck["splats"], ck["sh_degree"]
    N = len(S["means"])
    res = {"run": a.run, "n_trained": N, "n_test": len(test), "rows": [], "known": {}}
    model = score_splats({k: v.to(dev) for k, v in S.items()}, shd, scene, test, geo, load)
    res["model"] = model
    out_json = root / "grid.json"
    def save():
        out_json.write_text(json.dumps(res, indent=1))
    save()
    print("model", model, f"{time.time() - t0:.0f}s", flush=True)
    # K5 + K3 (selection only, no file) first: cheap
    res["known"]["K5"] = known_answers_k5(root / "work")
    res["known"]["K1_inputs"] = {"model_primary_raw": model["raw"]["primary"], "model_primary_colour": model["colour"]["primary"]}
    save()
    sel_cache = {}
    for b in BUDGETS:
        for o in (ORDERS if b != "all" else ("volume",)):
            nm = bundle_name(b, o)
            spz = root / "bundles" / nm / "scene.spz"
            if not spz.exists():
                print("missing bundle", nm, flush=True)
                continue
            k = N if b == "all" else b
            keep = np.arange(N) if k >= N else select_splats(S["opacities"], S["scales"], k, o, 0)
            kt = torch.from_numpy(keep)
            sel = score_splats({kk: v[kt].to(dev) for kk, v in S.items()}, shd, scene, test, geo, load)
            d = read_spz(spz, expect_count=len(keep))
            fil = score_splats(to_model_splats(d, dev), shd, scene, test, geo, load)
            row = {"budget": "all" if b == "all" else b, "order": o, "n": int(len(keep)), "spz_bytes": spz.stat().st_size,
                   "colour_terms_per_splat": d["meta"]["colour_terms_per_splat"], "selection_only": sel, "file": fil,
                   "decoded_sha256": decoded_hash(d)[:16]}
            res["rows"].append(row)
            if nm == "1500k_volume":
                res["known"]["K4"] = k4(spz, len(keep), root / "work")
            if b == "all":
                for oo in ORDERS:   # K3: any order at budget = all keeps every splat -> identical subset
                    kk = select_splats(S["opacities"], S["scales"], N, oo, 0)
                    res["known"].setdefault("K3_all_subset_equal", {})[oo] = bool(len(kk) == N and (kk == np.arange(N)).all())
            save()
            print(nm, f"colour primary sel {sel['colour']['primary']:.3f} file {fil['colour']['primary']:.3f}", f"{time.time() - t0:.0f}s", flush=True)
            del d
    res["wall_s"] = time.time() - t0
    save()


# ------------------------------------------------------------------ default-output proof (needs the card: support is computed on it)
def proof(out: Path):
    """Run the DEFAULT bundle command of git HEAD (before this step's edit) and of the working tree on one small made-up model;
    print sha256 of every output file of both; exit 1 unless every pair is identical."""
    import importlib
    import torch
    out = Path(out)
    old = out / "old_pkg" / "afterframe_export_old"
    old.mkdir(parents=True, exist_ok=True)
    (old / "__init__.py").write_text("")
    for f in ("support", "bundle"):
        t = subprocess.run(["git", "show", f"HEAD:afterframe/export/{f}.py"], capture_output=True, text=True, check=True, cwd=ROOT).stdout
        (old / f"{f}.py").write_text(t.replace("from afterframe.export import support as S", "from afterframe_export_old import support as S")
                                      .replace("import support as S", "import support as S"))
    from afterframe.ingest.colmap_scene import load_colmap_scene
    scene = load_colmap_scene(ROOT / "data/mipnerf360/garden", "images_8")
    names = scene.names[:6]
    run = out / "run"
    run.mkdir(parents=True, exist_ok=True)
    S = made_up_model(2000, 3)
    c = np.linalg.inv(scene.w2c[0])[:3, 3]
    S["means"] = S["means"] * 0.5 + torch.tensor(c, dtype=torch.float32) + torch.tensor([0, 0, 1.0])
    torch.save({"splats": S, "sh_degree": 3, "config": {}}, run / "ckpt.pt")
    (run / "config.json").write_text(json.dumps({"scene": "data/mipnerf360/garden", "images": "images_8", "train_names": names}))
    import sys as _s
    _s.path.insert(0, str(out / "old_pkg"))
    old_b = importlib.import_module("afterframe_export_old.bundle")
    from afterframe.export import bundle as new_b
    res = {}
    for tag, mod in (("old", old_b), ("new", new_b)):
        d = out / tag
        if d.exists():
            import shutil
            shutil.rmtree(d)
        mod.main(["--run", str(run), "--out", str(d), "--max-splats", "1000"])
        res[tag] = {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(d.rglob("*")) if p.is_file()}
    ok = res["old"] == res["new"]
    for k in res["old"]:
        print(("SAME " if res["old"][k] == res["new"].get(k) else "DIFF ") + res["old"][k] + "  " + k)
    print("DEFAULT OUTPUT IDENTICAL" if ok else "DEFAULT OUTPUT DIFFERS", len(res["old"]), "files")
    (out / "proof.json").write_text(json.dumps(res, indent=1))
    if not ok:
        raise SystemExit(1)


# ------------------------------------------------------------------ viewable bundles for the frame-rate job (CPU)
def make_viewable(a):
    """runs/bundle_budget/NAME/view/<bundle>/ = a bundle the viewer can open (scene.ply/spz linked, support.bin cut from the saved
    support of the trained model, scene.json, then afterframe.export.bundle adds collision + frames). Volume order, every budget."""
    import torch
    from afterframe.export import bundle as BU
    from afterframe.export.ply import write_gs_ply
    from afterframe.ingest.colmap_scene import load_colmap_scene
    root = Path(a.out)
    cfg = json.loads((Path(a.run) / "config.json").read_text())
    S = torch.load(Path(a.run) / "ckpt.pt", map_location="cpu", weights_only=False)["splats"]
    z = np.load(Path(a.support))
    assert list(z["train_names"]) == cfg["train_names"] and int(z["N"]) == len(S["means"])
    scene = load_colmap_scene(cfg["scene"], cfg["images"])
    idx = [scene.index(n) for n in cfg["train_names"]]
    for b in BUDGETS:
        nm = bundle_name(b, "volume")
        src, dst = (root / "bundles" / nm).resolve(), root / "view" / nm
        dst.mkdir(parents=True, exist_ok=True)
        keep = np.load(src / "keep.npy").astype(np.int64)
        kt = torch.from_numpy(keep)
        if not (src / "scene.ply").exists():
            write_gs_ply(src / "scene.ply", S["means"][kt].numpy(), S["sh0"][kt].numpy(), S["shN"][kt].numpy(), S["opacities"][kt].numpy(),
                         S["scales"][kt].numpy(), S["quats"][kt].numpy())
        for f in ("scene.ply", "scene.spz"):
            if not (dst / f).exists():
                (dst / f).symlink_to(src / f)
        from afterframe.export.support import pack_support
        (dst / "support.bin").write_bytes(pack_support(z["n_views"][keep], z["spread_deg"][keep]))
        c2w = np.linalg.inv(scene.w2c[idx])
        up = -c2w[:, :3, 1].mean(0)
        up /= np.linalg.norm(up)
        cen = c2w[:, :3, 3]
        meta = {"splats": int(len(keep)), "splats_trained": int(len(S["means"])), "selection": f"budget {b}, order volume (viewable copy, support cut from the saved support)",
                "ply_bytes": (src / "scene.ply").stat().st_size, "spz_bytes": (src / "scene.spz").stat().st_size, "support_bytes": 2 * len(keep),
                "support_layout": "uint8 n_views[N] then uint8 spread_deg[N], same order as scene.ply", "up": up.tolist(), "up_note": "mean of -y_cam",
                "convention": "colmap: c2w, camera x right, y down, z forward", "image": {"width": scene.width, "height": scene.height},
                "K": scene.K[idx[0]].tolist(), "cameras": [{"name": n, "c2w": m.tolist(), "K": k.tolist()} for n, m, k in zip(cfg["train_names"], c2w, scene.K[idx])],
                "mean_dist_splat_to_path_centroid": float(np.linalg.norm(S["means"][kt].numpy() - cen.mean(0), axis=1).mean()), "train_cameras": len(idx)}
        (dst / "scene.json").write_text(json.dumps(meta))
        BU.main(["--run", str(a.run), "--out", str(dst)])
        print("viewable", nm, flush=True)


# ------------------------------------------------------------------ the S9 rule
def pick(rows, fps_by_budget=None, n_trained=None, scenes_covered=("garden",), scenes_required=None):
    """PREREG section 19 S9 lines 2-5. rows: dicts with budget, order, n, loss_db (model - file, colour primary, >0 = worse)
    (one scene, or `loss_db` = the WORST loss over every DEV scene with a trained model). fps_by_budget: {budget: median fps
    or None when not validly measured}. Returns {budget, order, label, sentence}."""
    fps_by_budget = fps_by_budget or {}
    def faithful(r): return r["loss_db"] <= FAITHFUL_DB
    def drawable(r):
        f = fps_by_budget.get(r["budget"])
        return f is not None and f >= DRAWABLE_FPS
    key = lambda r: (r["n"], r["loss_db"])
    # a model smaller than the budget ships whole: the rows of budgets >= n_trained are the same bundle
    rows = list(rows)
    measured = [b for b in {r["budget"] for r in rows} if fps_by_budget.get(b) is not None]
    scope = "" if (scenes_required is None or set(scenes_required) <= set(scenes_covered)) else \
        "garden only - not yet the slot. " if list(scenes_covered) == ["garden"] else f"{'+'.join(scenes_covered)} only - not yet the slot. "
    def best_at(budget_rows):
        return min(budget_rows, key=lambda r: r["loss_db"])
    def at(bn):
        return best_at([r for r in rows if r["n"] == bn])
    by_n = sorted({r["n"] for r in rows})
    if measured:
        both = [n for n in by_n if faithful(at(n)) and drawable(at(n))]
        if both:
            r = at(both[0])
            return _out(r, None, scope, f"smallest budget that is faithful and drawable: {r['n']} splats, order {r['order']}, loss {r['loss_db']:.2f} dB")
        dr = [n for n in by_n if drawable(at(n))]
        if dr:
            r = at(dr[-1])
            return _out(r, "lossy", scope, f"no budget is both faithful and drawable: the largest drawable ships, {r['n']} splats, order {r['order']}, loss {r['loss_db']:.2f} dB, called lossy")
        # nothing drawable among measured: fall through as 'no valid rate'
    fa = [n for n in by_n if faithful(at(n))]
    if fa:
        r = at(fa[0])
        return _out(r, "frame rate not measured", scope, f"frame rate not measured; smallest faithful budget: {r['n']} splats, order {r['order']}, loss {r['loss_db']:.2f} dB")
    r = at(1_500_000) if any(x["n"] == 1_500_000 for x in rows) else best_at(rows)
    return _out(r, "lossy", scope, f"frame rate not measured and nothing is faithful: 1.5 million stays, order {r['order']}, loss {r['loss_db']:.2f} dB, called lossy")


def _out(r, label, scope, sentence):
    return {"budget": r["budget"], "order": r["order"], "n": r["n"], "label": label, "sentence": scope + sentence}


def rows_with_loss(grid) -> list[dict]:
    m = grid["model"]["colour"]["primary"]
    out = []
    for r in grid["rows"]:
        out.append({"budget": r["budget"], "order": r["order"], "n": r["n"], "loss_db": m - r["file"]["colour"]["primary"]})
    # a budget >= the trained count is the whole model: same bundle, same row
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sp = ap.add_subparsers(dest="cmd", required=True)
    for c in ("build", "score"):
        p = sp.add_parser(c)
        p.add_argument("--run", required=True)
        p.add_argument("--name", required=True, help="DEV scene name; anything else exits 2 before a scene file is opened")
        p.add_argument("--images", default="images_4")
        p.add_argument("--out", required=True)
    p = sp.add_parser("view")
    p.add_argument("--run", required=True)
    p.add_argument("--name", required=True)
    p.add_argument("--support", required=True)
    p.add_argument("--out", required=True)
    p = sp.add_parser("proof")
    p.add_argument("--out", required=True)
    p = sp.add_parser("pick")
    p.add_argument("--grid", required=True)
    p.add_argument("--fps", default=None, help="JSON {budget: median fps | null}")
    a = ap.parse_args(argv)
    if a.cmd in ("build", "score", "view"):
        from afterframe.eval.run_dev import refuse_unless_dev
        refuse_unless_dev(a.name)
    if a.cmd == "view":
        make_viewable(a)
    elif a.cmd == "proof":
        proof(a.out)
    elif a.cmd == "build":
        build(a)
    elif a.cmd == "score":
        score_job(a)
    else:
        g = json.loads(Path(a.grid).read_text())
        fps = {int(k) if k != "all" else k: v for k, v in json.loads(Path(a.fps).read_text()).items()} if a.fps else {}
        print(json.dumps(pick(rows_with_loss(g), fps, g["n_trained"], ("garden",), ("garden", "*")), indent=1))


if __name__ == "__main__":
    main()
