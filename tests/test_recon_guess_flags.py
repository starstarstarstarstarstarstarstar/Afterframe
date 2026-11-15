"""train_a2 guess flags (run pq-20261114-guess, package T), CPU only.

--init-ckpt RUN / --pseudo-cams FILE / --pseudo-weight W / --pseudo-every N. The central claim is "with no new flag set nothing
changes": proved here against the trainer as it was at commit 79bbd31 (read with `git show`), by the parser defaults, the
config key set and order, and by running BOTH trainers' main() end to end on CPU on a toy scene (fake differentiable renderer,
recording fake strategy, fake image loader) and comparing config.json, ckpt.pt (splats bitwise) and the per-step trace.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import types
from pathlib import Path

import numpy as np
import pytest
import torch
from PIL import Image

from afterframe.ingest.colmap_scene import ColmapScene
from afterframe.recon import train_a2 as T
from afterframe.recon import train_gsplat as stock

REPO = Path(__file__).resolve().parents[1]
BASE_COMMIT = "79bbd31"          # main before package T: the trainer every earlier build used
W, H = 16, 12                    # toy training picture (SSIM's 11-pixel window fits)
PW, PH = 20, 14                  # toy pseudo-view picture: deliberately another size


# ---------------------------------------------------------------- the trainer before this package
@pytest.fixture(scope="module")
def old():
    try:
        src = subprocess.check_output(["git", "-C", str(REPO), "show", f"{BASE_COMMIT}:afterframe/recon/train_a2.py"], text=True)
    except Exception as e:  # pragma: no cover
        pytest.skip(f"git show {BASE_COMMIT} failed: {e}")
    mod = types.ModuleType("train_a2_at_" + BASE_COMMIT)
    exec(compile(src, f"train_a2.py@{BASE_COMMIT}", "exec"), mod.__dict__)
    return mod


# ---------------------------------------------------------------- toy world
def _rot(seed):
    q = np.random.default_rng(seed).normal(size=4)
    q /= np.linalg.norm(q)
    a, b, c, d = q
    return np.array([[a * a + b * b - c * c - d * d, 2 * (b * c - a * d), 2 * (b * d + a * c)],
                     [2 * (b * c + a * d), a * a - b * b + c * c - d * d, 2 * (c * d - a * b)],
                     [2 * (b * d - a * c), 2 * (c * d + a * b), a * a - b * b - c * c + d * d]])


def _w2c(seed):
    m = np.eye(4)
    m[:3, :3] = _rot(seed)
    m[:3, 3] = np.random.default_rng(seed + 100).normal(size=3)
    return m


def _K(w, h, f=14.0):
    return np.array([[f, 0, w / 2], [0, f, h / 2], [0, 0, 1.0]])


def toy_scene(root: Path) -> ColmapScene:
    names = [f"f{i:02d}.png" for i in range(6)]
    rng = np.random.default_rng(7)
    return ColmapScene(root=root, image_dir=root / "images", names=names, w2c=np.stack([_w2c(i) for i in range(6)]),
                       K=np.stack([_K(W, H)] * 6), width=W, height=H, points=rng.normal(size=(30, 3)),
                       points_rgb=rng.integers(0, 256, (30, 3)).astype(np.uint8))


def fake_images(scene, names, device):
    out = []
    for n in names:
        s = int(hashlib.sha256(n.encode()).hexdigest()[:8], 16)
        out.append(torch.from_numpy(np.random.default_rng(s).integers(0, 256, (scene.height, scene.width, 3)).astype(np.uint8)))
    return torch.stack(out)


TRACE: list = []


def fake_render(splats, w2c, K, Wd, Hd, sh_degree):
    """Differentiable in every splat parameter, and different per camera, per picture size and per SH degree, so a change in
    photo order, learning rate, loss or degree changes the final parameters."""
    base = splats["sh0"][:, 0, :].mean(0) + 0.5 * splats["shN"].mean() * (1 + sh_degree)
    g = (0.1 * splats["means"].mean(0).sum() + 0.1 * splats["scales"].mean() + 0.1 * splats["quats"].mean()
         + 0.1 * torch.sigmoid(splats["opacities"]).mean())
    t = 0.05 * w2c[0, :3, 3].sum() + 1e-3 * K[0, 0, 0]
    yy, xx = torch.meshgrid(torch.linspace(0, 1, Hd), torch.linspace(0, 1, Wd), indexing="ij")
    rgb = torch.sigmoid(base[None, None, :] + g + t + xx[..., None] * splats["means"][:, 0].mean() + yy[..., None] * 0.3)[None]
    TRACE.append(("render", int(Wd), int(Hd), int(sh_degree), round(float(w2c[0, 0, 3]), 6)))
    return rgb, torch.ones(1, Hd, Wd, 1), {"width": Wd, "height": Hd}


class FakeStrategy:
    def check_sanity(self, splats, opts):
        assert set(splats.keys()) == set(opts.keys())

    def initialize_state(self, scene_scale=None):
        TRACE.append(("init_state", scene_scale))
        return {}

    def step_pre_backward(self, splats, opts, state, step, info):
        TRACE.append(("pre", step, info["width"], info["height"], opts["means"].param_groups[0]["lr"]))

    def step_post_backward(self, splats, opts, state, step, info, packed=False, lr=None):
        TRACE.append(("post", step))


@pytest.fixture
def cpu_world(monkeypatch, old, tmp_path):
    """Both trainers (today's and 79bbd31's) run on CPU on the same toy scene, with the same fakes."""
    scene = toy_scene(tmp_path / "scene")
    (tmp_path / "scene").mkdir()
    monkeypatch.setattr(stock, "render", fake_render)
    monkeypatch.setattr(stock, "load_images", fake_images)
    monkeypatch.setattr(stock, "_git_commit", lambda: "testcommit")
    monkeypatch.setattr(torch.cuda, "reset_peak_memory_stats", lambda *a, **k: None)
    monkeypatch.setattr(torch.cuda, "max_memory_allocated", lambda *a, **k: 0)
    for mod in (T, old):
        real = mod.train
        monkeypatch.setattr(mod, "train", lambda args, sc, names, out, device, _r=real, **kw: _r(args, sc, names, out, "cpu", **kw))
        monkeypatch.setattr(mod, "make_strategy", lambda args, steps: FakeStrategy())
        monkeypatch.setattr(mod, "load_colmap_scene", lambda d, images="images_4", **k: scene)
    lists = tmp_path / "lists"
    lists.mkdir()
    (lists / "train.txt").write_text("\n".join(scene.names[:5]) + "\n")
    (lists / "sub.txt").write_text("\n".join(scene.names[:3]) + "\n")
    (lists / "none.txt").write_text("")
    return types.SimpleNamespace(scene=scene, root=tmp_path, lists=lists)


def base_argv(w, out, steps=12, extra=()):
    return ["--scene", str(w.root / "scene"), "--images", "images", "--steps", str(steps), "--seed", "3", "--out", str(out),
            "--train-list", str(w.lists / "train.txt"), "--test-list", str(w.lists / "none.txt"), *extra]


def run_main(mod, argv):
    TRACE.clear()
    mod.main(argv)
    return list(TRACE)


def read_run(out: Path):
    ck = torch.load(out / "ckpt.pt", map_location="cpu", weights_only=False)
    return json.loads((out / "config.json").read_text()), ck, json.loads((out / "metrics.json").read_text())


# ---------------------------------------------------------------- 1. nothing changes with no new flag
ARGV_SETS = [[], ["--steps", "30000", "--thin", "1.0", "--needle", "1.0", "--depth-inv", "a.npz"], ["--mcmc", "--cap", "9", "--aa"],
             ["--from-run", "R", "--prune-support", "2", "--out", "o"], ["--exposure", "--sh-max", "1", "--init-points", "f.npz"]]


def test_new_flag_defaults():
    a = T.build_parser().parse_args([])
    assert a.init_ckpt is None and a.pseudo_cams is None and a.pseudo_weight == 0.0 and a.pseudo_every == 3
    assert not T.guess_on(a)
    b = T.build_parser().parse_args(["--init-ckpt", "R", "--pseudo-cams", "p.json", "--pseudo-weight", "0.5", "--pseudo-every", "4"])
    assert (b.init_ckpt, b.pseudo_cams, b.pseudo_weight, b.pseudo_every) == ("R", "p.json", 0.5, 4) and T.guess_on(b)
    for one in (["--init-ckpt", "R"], ["--pseudo-cams", "p"], ["--pseudo-weight", "0.1"], ["--pseudo-every", "5"]):
        assert T.guess_on(T.build_parser().parse_args(one)), one


@pytest.mark.parametrize("argv", ARGV_SETS)
def test_config_keys_and_every_default_equal_the_old_trainer(old, argv):
    """config_args(args) (what goes into config.json and ckpt['config']) is EXACTLY vars(args) of the 79bbd31 parser: same keys,
    same order, same values; and the old parser's defaults are unchanged."""
    new_cfg = T.config_args(T.build_parser().parse_args(argv))
    old_cfg = vars(old.build_parser().parse_args(argv))
    assert list(new_cfg.keys()) == list(old_cfg.keys())
    assert new_cfg == old_cfg
    old_defaults = {a.dest: a.default for a in old.build_parser()._actions if a.dest != "help"}
    new_defaults = {a.dest: a.default for a in T.build_parser()._actions if a.dest != "help"}
    assert {k: new_defaults[k] for k in old_defaults} == old_defaults
    assert set(new_defaults) - set(old_defaults) == set(T.GUESS_KEYS)


def test_check_args_off_is_the_old_check(old):
    for argv in ARGV_SETS:
        T.check_args(T.build_parser().parse_args(argv))
        old.check_args(old.build_parser().parse_args(argv))


@pytest.mark.parametrize("extra,steps", [((), 1003), (("--exposure", "--needle", "1.0", "--sh-max", "2"), 40)])
def test_main_without_new_flags_reproduces_the_old_trainer_exactly(old, cpu_world, extra, steps):
    """Code path: the same main() end to end on CPU, today's trainer against 79bbd31's. Same trace (photo per step through the
    camera translation, picture size, SH degree, means LR at every step), same config.json, bitwise-equal splats."""
    o_old, o_new = cpu_world.root / "old", cpu_world.root / "new"
    tr_old = run_main(old, base_argv(cpu_world, o_old, steps, extra))
    tr_new = run_main(T, base_argv(cpu_world, o_new, steps, extra))
    assert len(tr_new) == len(tr_old) and tr_new == tr_old
    c_old, k_old, m_old = read_run(o_old)
    c_new, k_new, m_new = read_run(o_new)
    assert list(c_new.keys()) == list(c_old.keys()) and "guess" not in c_new
    assert c_new | {"out": None} == c_old | {"out": None}
    assert c_new["from_run"] is None
    assert k_new["config"] | {"out": None} == k_old["config"] | {"out": None} and "guess" not in k_new["config"]
    assert k_new["sh_degree"] == k_old["sh_degree"] and set(k_new) == set(k_old)
    for k in k_old["splats"]:
        assert torch.equal(k_new["splats"][k], k_old["splats"][k]), k
    drop = {"wall_seconds"}
    assert {k: v for k, v in m_new.items() if k not in drop} == {k: v for k, v in m_old.items() if k not in drop}
    if steps > 1000:   # the SH warm-up is the stock one: degree 0 up to step 999, 1 from step 1000
        degs = [t[3] for t in tr_new if t[0] == "render"]
        assert degs[999] == 0 and degs[1000] == 1


# ---------------------------------------------------------------- 2. refusals
def _ns(argv):
    return T.build_parser().parse_args(argv)


@pytest.mark.parametrize("argv", [
    ["--init-ckpt", "R", "--from-run", "X", "--prune-support", "2"],
    ["--init-ckpt", "R", "--mcmc", "--cap", "10"],
    ["--init-ckpt", "R", "--init-points", "f.npz"],
    ["--pseudo-cams", "p.json", "--pseudo-weight", "0.5"],                     # pseudo views only on a fine-tune
    ["--init-ckpt", "R", "--pseudo-cams", "p.json"],                           # weight 0 with views
    ["--init-ckpt", "R", "--pseudo-weight", "0.5"],                            # weight without views
    ["--init-ckpt", "R", "--pseudo-cams", "p.json", "--pseudo-weight", "-1"],
    ["--init-ckpt", "R", "--pseudo-cams", "p.json", "--pseudo-weight", "0.5", "--pseudo-every", "1"],
    ["--init-ckpt", "R", "--pseudo-every", "4"],                               # schedule without views
])
def test_flag_combinations_refused(argv):
    a = _ns(argv)                                   # parses (an argparse exit 2 would be a vacuous pass)
    with pytest.raises(SystemExit) as e:
        T.check_args(a)
    assert isinstance(e.value.code, str) and e.value.code, "a refusal says why"


def test_flag_combinations_accepted():
    T.check_args(_ns(["--init-ckpt", "R"]))
    T.check_args(_ns(["--init-ckpt", "R", "--pseudo-cams", "p.json", "--pseudo-weight", "0.5", "--pseudo-every", "3"]))


def _parent_run(d: Path, scene_dir, images="images", names=("a.png", "b.png", "c.png"), scene_scale=2.5, n=5):
    d.mkdir(parents=True)
    g = torch.Generator().manual_seed(0)
    sp = {"means": torch.randn(n, 3, generator=g), "scales": torch.randn(n, 3, generator=g), "quats": torch.randn(n, 4, generator=g),
          "opacities": torch.randn(n, generator=g), "sh0": torch.randn(n, 1, 3, generator=g), "shN": torch.randn(n, 15, 3, generator=g)}
    torch.save({"splats": sp, "sh_degree": 3, "config": {"scene": str(scene_dir), "images": images, "scene_scale": scene_scale}}, d / "ckpt.pt")
    (d / "config.json").write_text(json.dumps({"scene": str(scene_dir), "images": images, "train_names": list(names), "from_run": None}))
    return d, sp


def test_init_ckpt_refusals(tmp_path):
    sc = tmp_path / "scene"
    sc.mkdir()
    (tmp_path / "other").mkdir()
    run, _ = _parent_run(tmp_path / "run", sc)
    ck, info = T.load_init_ckpt(run, sc, "images", ["a.png", "c.png"])
    assert info["scene_scale"] == 2.5 and info["init_ckpt_sha256"] == hashlib.sha256((run / "ckpt.pt").read_bytes()).hexdigest()
    with pytest.raises(SystemExit, match="scene"):
        T.load_init_ckpt(run, tmp_path / "other", "images", ["a.png"])
    with pytest.raises(SystemExit, match="images"):
        T.load_init_ckpt(run, sc, "images_2", ["a.png"])
    with pytest.raises(SystemExit, match="not .*training photos"):
        T.load_init_ckpt(run, sc, "images", ["a.png", "z.png"])
    with pytest.raises(SystemExit, match="ckpt.pt"):
        T.load_init_ckpt(tmp_path / "nothing", sc, "images", ["a.png"])
    # a link to the same folder is the same scene
    (tmp_path / "link").symlink_to(sc)
    T.load_init_ckpt(run, tmp_path / "link", "images", ["a.png"])
    # a parent without scene_scale cannot set the fine-tune's scale
    run2, sp = _parent_run(tmp_path / "run2", sc)
    torch.save({"splats": sp, "sh_degree": 3, "config": {"scene": str(sc), "images": "images"}}, run2 / "ckpt.pt")
    with pytest.raises(SystemExit, match="scene_scale"):
        T.load_init_ckpt(run2, sc, "images", ["a.png"])


def test_splats_from_ckpt_copies_parameters_and_sets_lrs():
    g = torch.Generator().manual_seed(1)
    sd = {k: torch.randn(*s, generator=g) for k, s in
          {"means": (4, 3), "scales": (4, 3), "quats": (4, 4), "opacities": (4,), "sh0": (4, 1, 3), "shN": (4, 15, 3)}.items()}
    P, opts = T.splats_from_ckpt(sd, 2.0, "cpu")
    for k in sd:
        assert torch.equal(P[k].detach(), sd[k]) and P[k].requires_grad
    with torch.no_grad():
        P["means"].add_(1.0)
    assert not torch.equal(P["means"].detach(), sd["means"])          # a copy: the parent's tensors stay as they were
    lr = {k: o.param_groups[0]["lr"] for k, o in opts.items()}
    assert lr == {"means": 1.6e-5 * 2.0, "scales": 5e-3, "quats": 1e-3, "opacities": 5e-2, "sh0": 2.5e-3, "shN": 2.5e-3 / 20}


# ---------------------------------------------------------------- 3. pseudo views: schedule and validator
def test_pseudo_step_schedule():
    assert [s for s in range(12) if T.is_pseudo_step(s, 3)] == [2, 5, 8, 11]
    assert [s for s in range(9) if T.is_pseudo_step(s, 2)] == [1, 3, 5, 7]
    assert sum(T.is_pseudo_step(s, 3) for s in range(2000)) == 666          # one in three of the 2000 steps


def _png(path: Path, w=PW, h=PH, seed=0):
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.random.default_rng(seed).integers(0, 256, (h, w, 3)).astype(np.uint8)).save(path)
    return path


def _view(tmp_path, i, w=PW, h=PH):
    return {"name": f"r1_{i:05d}", "anchor": "a.png", "w2c": _w2c(50 + i).tolist(), "K": _K(w, h).tolist(),
            "kappa_proxy": 0.05, "dir_deg": 30.0 * i, "file": str(_png(tmp_path / "rep" / f"r1_{i:05d}.png", w, h, seed=i))}


def _doc(tmp_path, n=3, **top):
    return {"version": 1, "rounds": [1], **top, "views": [_view(tmp_path, i) for i in range(n)]}


def _write(tmp_path, doc, name="pseudo_all.json"):
    p = tmp_path / name
    p.write_text(json.dumps(doc))
    return p


def test_pseudo_validator_accepts_a_good_file(tmp_path):
    p = _write(tmp_path, _doc(tmp_path, 3, W=PW, H=PH))
    views, sha = T.load_pseudo_cams(p, train_names=["a.png", "b.png"])
    assert len(views) == 3 and sha == hashlib.sha256(p.read_bytes()).hexdigest()
    assert views[0]["size"] == (PW, PH) and views[0]["w2c"].shape == (4, 4) and views[0]["K"].shape == (3, 3)
    # a bare list of views is read the same way
    assert len(T.load_pseudo_cams(_write(tmp_path, _doc(tmp_path, 2)["views"], "list.json"))[0]) == 2


def _bad(tmp_path, mutate):
    d = _doc(tmp_path, 2)
    mutate(d)
    return _write(tmp_path, d, "bad.json")


@pytest.mark.parametrize("label,mutate,match", [
    ("no views", lambda d: d.update(views=[]), "no view"),
    ("dup name", lambda d: d["views"][1].update(name=d["views"][0]["name"]), "twice"),
    ("train name", lambda d: d["views"][0].update(name="a.png"), "training photo"),
    ("not rigid", lambda d: d["views"][0]["w2c"][0].__setitem__(0, 3.0), "rigid"),
    ("mirror", lambda d: d["views"][0].update(w2c=(np.diag([1.0, 1.0, -1.0, 1.0]) @ np.array(d["views"][0]["w2c"])).tolist()), "rigid"),
    ("last row", lambda d: d["views"][0]["w2c"][3].__setitem__(0, 0.5), "rigid"),
    ("nan", lambda d: d["views"][0]["w2c"][0].__setitem__(3, float("nan")), "finite"),
    ("w2c shape", lambda d: d["views"][0].update(w2c=[[1, 0, 0], [0, 1, 0], [0, 0, 1]]), "4x4"),
    ("K shape", lambda d: d["views"][0].update(K=[[1, 0], [0, 1]]), "3x3"),
    ("K focal", lambda d: d["views"][0]["K"][0].__setitem__(0, -5.0), "intrinsics"),
    ("K skew", lambda d: d["views"][0]["K"][0].__setitem__(1, 0.3), "intrinsics"),
    ("K centre", lambda d: d["views"][0]["K"][0].__setitem__(2, 500.0), "intrinsics"),
    ("relative file", lambda d: d["views"][0].update(file="rep/x.png"), "absolute"),
    ("missing file", lambda d: d["views"][0].update(file="/nonexistent/x.png"), "missing"),
    ("size", lambda d: d.update(W=999), "size"),
    ("view size", lambda d: d["views"][0].update(H=1), "size"),
    ("no file key", lambda d: d["views"][0].pop("file"), "file"),
])
def test_pseudo_validator_refusals(tmp_path, label, mutate, match):
    with pytest.raises(SystemExit, match=match):
        T.load_pseudo_cams(_bad(tmp_path, mutate), train_names=["a.png"])


def test_pseudo_views_load_to_cpu_uint8(tmp_path):
    p = _write(tmp_path, _doc(tmp_path, 3))
    pv = T.PseudoViews(p, train_names=["a.png"])
    assert pv.n == 3 and all(t.dtype == torch.uint8 and t.device.type == "cpu" for t in pv.imgs)
    w2c, K, w, h, gt = pv.get(1, "cpu")
    assert (w, h) == (PW, PH) and w2c.shape == (1, 4, 4) and K.shape == (1, 3, 3) and gt.shape == (1, PH, PW, 3)
    assert float(gt.max()) <= 1.0 and torch.equal((gt[0] * 255).round().to(torch.uint8), pv.imgs[1])


# ---------------------------------------------------------------- 4. the fine-tune end to end (CPU fakes)
def _parent_from_main(w):
    parent = w.root / "parent"
    run_main(T, base_argv(w, parent, 6))
    ck = torch.load(parent / "ckpt.pt", map_location="cpu", weights_only=False)
    ck["config"]["scene_scale"] = 7.0          # a value no toy computation gives: the fine-tune must take THIS one
    torch.save(ck, parent / "ckpt.pt")
    return parent, ck


def test_finetune_with_pseudo_views(cpu_world):
    w = cpu_world
    parent, pck = _parent_from_main(w)
    pj = _write(w.root, _doc(w.root, 4))
    steps = 2000
    out = w.root / "guess"
    tr = run_main(T, base_argv(w, out, steps, ["--train-list", str(w.lists / "sub.txt"), "--init-ckpt", str(parent), "--pseudo-cams",
                                               str(pj), "--pseudo-weight", "0.5", "--pseudo-every", "3"]))
    pre = [t for t in tr if t[0] == "pre"]
    renders = [t for t in tr if t[0] == "render"]
    assert len(pre) == steps and len(renders) == steps
    # schedule: steps with step % 3 == 2 render a pseudo view at ITS size, the others a real photo at the training size
    for t in pre:
        assert (t[2], t[3]) == ((PW, PH) if t[1] % 3 == 2 else (W, H)), t
    # every pseudo view is drawn once per cycle of four pseudo steps
    pseudo_tx = [r[4] for r, p in zip(renders, pre) if p[1] % 3 == 2]
    assert len(set(pseudo_tx[:4])) == 4 and set(pseudo_tx[:4]) == set(pseudo_tx[4:8])
    # only the three listed training photos are used on real steps
    real_tx = {r[4] for r, p in zip(renders, pre) if p[1] % 3 != 2}
    assert real_tx == {round(float(_w2c(i)[0, 3]), 6) for i in range(3)}
    # SH degree 3 from step 0; scene_scale from the parent's checkpoint; means LR 1.6e-5 -> 1.6e-6 x scene_scale
    assert {r[3] for r in renders} == {3}
    assert ("init_state", 7.0) in tr
    assert pre[0][4] == pytest.approx(1.6e-5 * 7.0, rel=1e-12)
    assert pre[1999][4] == pytest.approx(1.6e-5 * 7.0 * 0.1 ** (1999 / 2000), rel=1e-9)
    assert pre[1999][4] == pytest.approx(1.6e-6 * 7.0, rel=2e-3)
    cfg, ck, met = read_run(out)
    assert cfg["train_names"] == (w.lists / "sub.txt").read_text().split() and cfg["from_run"] is None
    for k in T.GUESS_KEYS:
        assert k not in cfg and k not in ck["config"]
    g = cfg["guess"]
    assert g == {"init_ckpt": str(parent.resolve()), "init_ckpt_sha256": hashlib.sha256((parent / "ckpt.pt").read_bytes()).hexdigest(),
                 "pseudo_cams": str(pj.resolve()), "pseudo_cams_sha256": hashlib.sha256(pj.read_bytes()).hexdigest(), "pseudo_n": 4,
                 "pseudo_weight": 0.5, "pseudo_every": 3, "means_lr": [1.6e-5, 1.6e-6]}
    assert ck["config"]["guess"] == g and ck["config"]["scene_scale"] == 7.0 and met["guess"] == g
    # the fine-tune started from the parent: same splat count (the fake strategy never densifies), parameters moved
    assert ck["splats"]["means"].shape == pck["splats"]["means"].shape
    assert not torch.equal(ck["splats"]["sh0"], pck["splats"]["sh0"])


def test_finetune_without_pseudo_views_uses_only_real_photos(cpu_world):
    w = cpu_world
    parent, _ = _parent_from_main(w)
    out = w.root / "ft"
    tr = run_main(T, base_argv(w, out, 9, ["--init-ckpt", str(parent)]))
    assert all((t[2], t[3]) == (W, H) for t in tr if t[0] == "pre")
    cfg, _, _ = read_run(out)
    assert cfg["guess"]["pseudo_n"] == 0 and cfg["guess"]["pseudo_cams"] is None and cfg["guess"]["pseudo_weight"] == 0.0


def test_finetune_refuses_a_parent_on_another_scene(cpu_world):
    w = cpu_world
    other = w.root / "elsewhere"
    other.mkdir()
    run, _ = _parent_run(w.root / "p2", other, names=w.scene.names)
    with pytest.raises(SystemExit, match="scene"):
        run_main(T, base_argv(w, w.root / "x", 3, ["--init-ckpt", str(run)]))
    assert not (w.root / "x" / "ckpt.pt").exists()
