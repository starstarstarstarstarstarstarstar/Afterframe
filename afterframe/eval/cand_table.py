"""The candidate table (step 43): each Stage 2 entrant (A2, A3, A5) against the baseline A1, by the written rules of
docs/PREREG.md section 13 (one entrant per candidate) and section 19 slot S2 (colour against colour when a method has
no camera gradient), plus the choice rule of section 13 as a function (`choose`).

    .venv/bin/python -m afterframe.eval.cand_table manifest                 # runs/cand/manifest.tsv from the three jobs.tsv files
    .venv/bin/python -m afterframe.eval.cand_table table [--set DEV]        # runs/cand/table.json + docs/CAND_TABLE.md
    .venv/bin/python -m afterframe.eval.cand_table nudge --modes classic,antialiased   # the camera-step check (GPU: queue only)

Written BEFORE any candidate had a score on a test image, so nothing here can have been bent towards a number.
Exit codes: 0 ok - 2 a manifest row of another set than asked for / a pool name (before any file of that row is opened) -
3 the candidate's file is A1's file (R2) - 5 `--set VAL` while docs/PREREG.md is not `FROZEN <date>` (R7).
Nothing here writes a floor, trains, or submits. Thresholds and labels are imported from `bootstrap` / `dev_table`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import posixpath
import re
import sys
from pathlib import Path

# ONE constant: the entrant of each candidate (docs/PREREG.md section 13, "One entrant per candidate"). A3's text says
# "its one chain": its variant name here is "chain". tests/test_eval_cand_table.py reads the PREREG text and fails on a mismatch.
ENTRANTS = {"A2": "full_prune3", "A3": "chain", "A5": "a5_capped"}
RUN_PREFIX = {"A2": "runs/a2/", "A3": "runs/a3/", "A5": "runs/a5/"}
ARM_OF_SPLIT = {"every8": "on_path", "sector": "off_path"}
# the rasterise mode each variant's SCORING draws with (file:line in docs/CAND_TABLE.md, Part C)
MODE_OF = {("A2", "mcmc"): "classic", ("A2", "aa"): "antialiased", ("A2", "exposure"): "classic", ("A2", "full"): "antialiased",
           ("A2", "full_prune3"): "antialiased", ("A2", "a1_prune3"): "classic", ("A3", "chain"): "classic"}
RULE = "finite, non-zero, cosine >= 0.9, norm ratio in [0.5, 2]"
MANIFEST_COLS = ("candidate", "variant", "role", "scene", "arm", "seed", "out", "job")
REPORTS = {"A5": "runs/a5/nudge.json"}     # A5's own record (its 2D rasteriser); the others: runs/cand/nudge_<mode>.json
# commercial use of code AND weights on the shipped path: (value, where it is written). Not a legal opinion.
COMMERCIAL = {
    "A2": (True, "gsplat Apache-2.0 + pycolmap BSD-3, nothing else on the path: docs/LANDSCAPE.md:16-18, docs/CANDIDATES.md:57-58"),
    "A3": (True, "DA3-BASE Apache-2.0 (the only checkpoint used): docs/A3.md:8,11; docs/CANDIDATES.md:25-26; docs/LANDSCAPE.md:20"),
    "A5": (True, "our code on gsplat's `rasterization_2dgs` (Apache-2.0, docs/CANDIDATES.md:57-58); the 2DGS / PGSR repositories "
                 "(non-commercial, docs/LANDSCAPE.md:24-25) are NOT on the path - question for the orchestrator"),
}
MAX_MIN_PER_SCENE = 60.0
MIN_FPS = 60.0


class CandError(Exception):
    pass


class CandRefusal(CandError):
    """exit 2"""


class CandIsA1(CandError):
    """exit 3 (R2)"""


class NotFrozen(CandError):
    """exit 5 (R7)"""


# ------------------------------------------------------------------------------------------------ Part C
def camera_step_check(mode: str, device="cuda") -> dict:
    """The SAME comparison `afterframe.methods.a5.nudge_check` runs (same made-up scene, eps 0.01, six numbers, two lines), drawn by
    the stock rasteriser `gsplat.rasterization` in `rasterize_mode=mode` through `train_a2.render_mode` (for "classic" that IS
    `train_gsplat.render`). A5's own function is hard-wired to `render2d`, so this is written here instead of imported."""
    import torch
    from afterframe.eval import align
    from afterframe.methods.a5 import made_up_discs          # the recipe of the made-up scene, imported so it cannot drift
    from afterframe.recon.train_a2 import render_mode
    sp = made_up_discs(device=device)
    W = H = 64
    K = torch.tensor([[60.0, 0, 32], [0, 60.0, 32], [0, 0, 1]], device=device)[None]
    W0 = torch.eye(4, device=device)
    w = torch.rand(H, W, 3, generator=torch.Generator().manual_seed(1)).to(device)

    def f(p):
        rgb, _, _ = render_mode(sp, (align.delta_pose(p, 1.0) @ W0)[None], K, W, H, 0, mode)
        return (rgb[0] * w).sum()
    p = torch.zeros(6, device=device, requires_grad=True)
    f(p).backward()
    auto = p.grad.detach().clone() if p.grad is not None else torch.zeros(6, device=device)
    eps, fd = 0.01, []
    with torch.no_grad():
        for i in range(6):
            e = torch.zeros(6, device=device)
            e[i] = eps
            fd.append(float((f(e) - f(-e)) / (2 * eps)))
    fd = torch.tensor(fd, device=device)
    na, nf = float(auto.norm()), float(fd.norm())
    finite = bool(torch.isfinite(auto).all())
    cos = float((auto @ fd) / (na * nf + 1e-30))
    ratio = na / (nf + 1e-30)
    reaches = bool(finite and na > 0 and nf > 0 and cos >= 0.9 and 0.5 <= ratio <= 2.0)
    return {"reaches": reaches, "cosine": cos, "norm_ratio": ratio, "autograd": auto.tolist(), "finite_difference": fd.tolist(),
            "eps": eps, "rule": RULE, "scene": "made-up: 400 gaussians, 64x64, sh0 colours (a5.made_up_discs recipe)",
            "rasterizer": "gsplat.rasterization (stock)", "rasterize_mode": mode}


def run_nudge(modes, out_dir="runs/cand") -> int:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for m in modes:
        rec = camera_step_check(m)
        (out / f"nudge_{m}.json").write_text(json.dumps(rec, indent=1))
        print(f"NUDGE {m}: reaches={rec['reaches']} cosine={rec['cosine']:.4f} norm_ratio={rec['norm_ratio']:.4f}", flush=True)
    return 0


def camera_record(cand: str, variant: str, root=".") -> dict:
    """{'state': 'reaches' | 'does not reach' | 'pending', 'file': path}. No record is never read as 'reaches'."""
    root = Path(root)
    if cand == "A5":
        f = root / REPORTS["A5"]
    else:
        mode = MODE_OF.get((cand, variant))
        if mode is None:
            return {"state": "pending", "file": None}
        f = root / f"runs/cand/nudge_{mode}.json"
    try:
        r = json.loads(f.read_text())["reaches"]
    except (OSError, ValueError, KeyError):
        return {"state": "pending", "file": str(f)}
    return {"state": "reaches" if r is True else "does not reach", "file": str(f)}


def headline_variant(cand: str, entrant_variant: str, root=".") -> tuple:
    """R3 / slot S2. 'refined' on both sides only if the candidate's record says it reaches AND A1's own mode (classic) is not
    on record as failing. Otherwise 'colour' on BOTH sides, labelled. Returns (variant, why)."""
    rec = camera_record(cand, entrant_variant, root)
    a1 = camera_record("A3", "chain", root)        # classic mode = A1's own rasteriser (splat_model.py:47-52)
    if a1["state"] == "does not reach":
        return "colour", "compared without camera steps (the stock rasteriser in A1's own mode failed the camera-step check)"
    if rec["state"] == "reaches":
        return "refined", "camera steps: reaches"
    if rec["state"] == "pending":
        return "colour", "compared without camera steps (camera-step check pending)"
    return "colour", "compared without camera steps (no camera gradient)"


# ------------------------------------------------------------------------------------------------ Part A: manifest
def _clean(cand, out):
    n = posixpath.normpath(out)
    if ".." in n.split("/") or not n.startswith(RUN_PREFIX[cand]):
        raise CandRefusal(f"{cand}: out dir {out!r} is not under {RUN_PREFIX[cand]} - refused")
    return n


def _row(cand, variant, scene, split, out, job):
    out = _clean(cand, out)
    if split not in ARM_OF_SPLIT:
        raise CandError(f"{cand}/{variant}: split {split!r} is not every8 or sector")
    if f"/{split}/" not in f"/{out}/":
        raise CandError(f"{cand}/{variant}: split {split} is not in the out dir {out}")
    role = "entrant" if variant == ENTRANTS[cand] else "ablation"
    return {"candidate": cand, "variant": variant, "role": role, "scene": scene, "arm": ARM_OF_SPLIT[split], "seed": 0, "out": out,
            "job": job}


def parse_jobs(cand, path) -> list[dict]:
    """a2 / a5: no header; tab columns `variant  split  out_dir  job_id`; scene = the folder after runs/<cand>/.
    a3: header `kind split path id`; ONLY kind == 'chain' rows are runs (infer_full161, b1_gate_full, b4_* are not); `path` is
    `<out dir> (<note>)`, so the out dir is its first word; variant = 'chain'; scene = the folder after runs/a3/."""
    lines = [ln for ln in Path(path).read_text().splitlines() if ln.strip()]
    rows = []
    if cand == "A3":
        if lines[0].split("\t")[:4] != ["kind", "split", "path", "id"]:
            raise CandError(f"{path}: expected the header kind/split/path/id")
        for ln in lines[1:]:
            p = ln.split("\t")
            if p[0] != "chain":
                continue
            out = p[2].split()[0]
            rows.append(_row("A3", "chain", out.split("/")[2], p[1], out, p[3]))
        return rows
    for ln in lines:
        p = ln.split("\t")
        if len(p) != 4:
            raise CandError(f"{path}: {len(p)} columns, expected 4: {ln!r}")
        variant, split, out, job = p
        rows.append(_row(cand, variant, out.split("/")[2], split, out, job))
    return rows


def job_lists(root=".") -> list[tuple[str, str, Path]]:
    """Every candidate job list that exists, as (candidate, scene, path): `runs/a2|a3|a5/<scene>/jobs.tsv`, nothing else (the chain
    scripts write `$A?ROOT/jobs.tsv`-style lists by hand-recorded submit lines; `runs/a2/smoke` etc. have none). Order: candidate,
    then scene name. A scene with no list contributes no row."""
    out = []
    for cand in ("A2", "A3", "A5"):
        base = Path(root) / RUN_PREFIX[cand]
        if not base.is_dir():
            continue
        for d in sorted(base.iterdir()):
            f = d / "jobs.tsv"
            if d.is_dir() and f.is_file():
                out.append((cand, d.name, f))
    return out


def build_manifest(root=".") -> list[dict]:
    """Rows from each candidate's own job list, for ANY scene that has one. A row's scene (read from its out dir) must be the folder
    the list sits in, else CandError. This never opens a score file and never names a set: `table` refuses a non-DEV row (exit 2)."""
    rows = []
    for cand, scene, f in job_lists(root):
        got = parse_jobs(cand, f)
        wrong = [r["out"] for r in got if r["scene"] != scene]
        if wrong:
            raise CandError(f"{f}: out dir {wrong[0]!r} is not under runs/{cand.lower()}/{scene}/")
        rows += got
    return rows


def write_manifest(rows, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join("\t".join(str(r[c]) for c in MANIFEST_COLS) for r in rows) + "\n")


def read_cand_manifest(path) -> list[dict]:
    from afterframe.eval import dev_table as D
    rows = []
    for ln in D._read(path).splitlines():
        if not ln.strip():
            continue
        p = ln.split("\t")
        if len(p) != len(MANIFEST_COLS):
            raise CandError(f"candidate manifest line has {len(p)} columns, expected {len(MANIFEST_COLS)}: {ln!r}")
        r = dict(zip(MANIFEST_COLS, p))
        r["seed"] = int(r["seed"])
        _clean(r["candidate"], r["out"])
        rows.append(r)
    return rows


# ------------------------------------------------------------------------------------------------ sets and the frozen check
def prereg_frozen(root=".") -> bool:
    p = Path(root) / "docs/PREREG.md"
    for ln in p.read_text().splitlines()[:12]:
        if re.search(r"\*?\*?Status:\s*\**\s*FROZEN \d{4}-\d{2}-\d{2}", ln):
            return True
    return False


class SetView:
    """The registry seen as one set: .dev() returns the scene names of the set that was asked for (the name is what
    `dev_table.refuse_non_dev` and `dev_table.seed_block` call). A pool name is in no set."""

    def __init__(self, reg, which):
        self._reg, self.which = reg, which

    def dev(self):
        return list(self._reg.dev()) if self.which == "DEV" else list(self._reg.val_names())

    def seed_scenes(self):
        return self._reg.seed_scenes()


# ------------------------------------------------------------------------------------------------ one score file
def _sig(data):
    """R1: what the file says about its test set - photo names in order, the masks each counts in, and the pixel counts behind the
    primary mask and the on-path guard (band0), read from slot 'a1' (mask pixel counts do not depend on the method)."""
    from afterframe.eval import dev_table as D
    out = []
    for r in data["images"]:
        s = r["methods"]["a1"].get("refined", {})
        out.append((r["image"], tuple(r.get("counted", ())), s.get(D.PRIMARY, {}).get("n_pixels"), s.get(D.GUARD, {}).get("n_pixels")))
    return out


def load_arm(row, root, label):
    """-> {'status': 'scored', 'summary', 'sig', 'sha', 'path'} or a missing-state dict. Reads `<out>/scores.json` only."""
    from afterframe.eval import dev_table as D
    root = Path(root)
    sp = root / row["out"] / "scores.json"
    if D._exists(sp):
        txt = D._read(sp)
        data = json.loads(txt)
        return {"status": "scored", "summary": D.summarise_arm(data, label), "sig": _sig(data),
                "sha": hashlib.sha256(txt.encode()).hexdigest(), "path": str(sp.resolve()), "out": row["out"], "job": row["job"]}
    d = D.classify_missing({"job": row["job"], "name": row["scene"], "arm": row["arm"], "seed": row["seed"]}, str(root))
    if d["status"] == "pending" and (root / "runs/queue/failed" / f"{row['job']}.json").exists():
        d = {"status": "job_failed", "note": f"queue job {row['job']} is in runs/queue/failed"}
    return {**d, "out": row["out"], "job": row["job"]}


def same_test_set(a, b) -> str | None:
    """R1. None if the two files list the same photos in the same order with the same pixel counts; else the reason."""
    if [s[0] for s in a["sig"]] != [s[0] for s in b["sig"]]:
        return "not the same test set: the photo lists differ (names or order)"
    if a["sig"] != b["sig"]:
        return "not the same test set: pixel counts behind the primary mask / on-path guard (or the masks a photo counts in) differ"
    return None


def refuse_same_file(a, b, where):
    """R2: the candidate's file is A1's file."""
    if Path(a["path"]) == Path(b["path"]) or a["sha"] == b["sha"]:
        raise CandIsA1(f"{where}: the candidate's file is A1's file (same folder or byte-identical): {a['path']} / {b['path']}")


# ------------------------------------------------------------------------------------------------ series and gains
def vseries(arm_pair, variant) -> dict | None:
    """arm_pair = (off_path arm, on_path arm) of ONE method on one scene (slot 'a1'). -> primary, guard, lpips at `variant`."""
    from afterframe.eval import dev_table as D
    off, on = arm_pair
    if off.get("status") != "scored" or on.get("status") != "scored":
        return None
    vo, vn = off["summary"]["vals"]["a1"][variant], on["summary"]["vals"]["a1"][variant]
    return {"primary": vo[D.PRIMARY]["psnr"], "lpips": vo[D.PRIMARY]["lpips"], "guard": vn[D.GUARD]["psnr"]}


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def primary_gain(cs, bs):
    d = [cs[s]["primary"] - bs[s]["primary"] for s in cs if s in bs and cs[s] and bs[s] and cs[s]["primary"] is not None
         and bs[s]["primary"] is not None]
    return _mean(d)


# ------------------------------------------------------------------------------------------------ Part B: one candidate-variant
def compare_variant(cand, variant, role, rows, a1_arms, scenes, sigma, variant_used, why, root, entrant_gain=None):
    """rows = this (candidate, variant)'s manifest rows. a1_arms[(scene, arm, 0)] from `dev_table.collect` on A1's manifest only.
    Returns a dict: scenes (per-scene status), n_ok, m, label (None unless entrant and complete), shows."""
    from afterframe.eval import dev_table as D
    by = {(r["scene"], r["arm"]): r for r in rows}
    per, cser, bser, failed, notes = {}, {}, {}, [], {}
    for s in scenes:
        carms = {a: (load_arm(by[(s, a)], root, f"{cand}/{variant}/{s}/{a}") if (s, a) in by else {"status": "not_submitted"})
                 for a in D.ARMS}
        barms = {a: a1_arms.get((s, a, 0), {"status": "not_submitted"}) for a in D.ARMS}
        miss = [f"{who} {a}: {x['status']}" for who, d in (("candidate", carms), ("A1", barms)) for a, x in d.items()
                if x.get("status") != "scored"]
        if miss:
            per[s] = {"state": "pending/failed", "why": "; ".join(miss)}
            if role == "ablation" and carms["off_path"].get("status") == "scored" and barms["off_path"].get("status") == "scored":
                # an ablation that ran one arm only (a2 mcmc / aa / exposure): its primary number alone, same refusals, never a label
                refuse_same_file(carms["off_path"], {"path": str(Path(root, barms["off_path"]["out"], "scores.json").resolve()),
                                                     "sha": _a1_sha(barms["off_path"], root)}, f"{cand}/{variant}/{s}/off_path")
                if same_test_set(carms["off_path"], _a1_sig(barms["off_path"], root)) is None:
                    vo, bo = (carms["off_path"]["summary"]["vals"]["a1"][variant_used][D.PRIMARY]["psnr"],
                              barms["off_path"]["summary"]["vals"]["a1"][variant_used][D.PRIMARY]["psnr"])
                    cser[s], bser[s] = {"primary": vo, "guard": None, "lpips": None}, {"primary": bo, "guard": None, "lpips": None}
            continue
        for a in D.ARMS:
            # R2 first: a candidate that is A1 must be refused loudly, not labelled a test-set mismatch
            refuse_same_file(carms[a], {"path": str(Path(root, barms[a]["out"], "scores.json").resolve()),
                                        "sha": _a1_sha(barms[a], root)}, f"{cand}/{variant}/{s}/{a}")
        bad = [r for r in (same_test_set(carms[a], _a1_sig(barms[a], root)) for a in D.ARMS) if r]
        if bad:
            per[s] = {"state": "not the same test set", "why": bad[0]}
            continue
        fl = [a for a in D.ARMS if carms[a]["summary"]["a1_failed"]]
        bfl = [a for a in D.ARMS if barms[a]["summary"]["a1_failed"]]
        if fl or bfl:
            failed.append(s)
        per[s] = {"state": "failed -> floor" if (fl or bfl) else "scored",
                  "why": ("candidate failed -> its slot holds the floor" if fl else "") + ("; A1 failed -> floor" if bfl else "")}
        cser[s] = vseries((carms["off_path"], carms["on_path"]), variant_used)
        bser[s] = vseries((barms["off_path"], barms["on_path"]), variant_used)
        notes[s] = {v: (vseries((carms["off_path"], carms["on_path"]), v), vseries((barms["off_path"], barms["on_path"]), v))
                    for v in ("raw", "colour")}
    ok = [s for s in scenes if per[s]["state"] in ("scored", "failed -> floor")]
    res = {"candidate": cand, "variant": variant, "role": role, "variant_used": variant_used, "why_variant": why,
           "n_ok": len(ok), "m": len(scenes), "scenes": per, "failed_floor": failed, "label": None, "status": None,
           "gain_db": primary_gain(cser, bser) if cser else None, "lower": None, "interval": None, "guard_diff_db": None,
           "lpips_diff": None}
    if why.startswith("compared without"):
        res["shows"] = {v: {"cand_primary": _mean([x[0]["primary"] for x in d.values() if x[0] and x[1]]),
                            "a1_primary": _mean([x[1]["primary"] for x in d.values() if x[0] and x[1]])}
                        for v, d in (("raw", {s: notes[s]["raw"] for s in ok}), ("colour", {s: notes[s]["colour"] for s in ok}))}
    if role == "ablation":
        res["status"] = "ablation - no label"
        return res
    if len(ok) < len(scenes):
        res["status"] = f"incomplete: {len(ok)} of {len(scenes)} scenes"      # R4: whatever the n scenes say, no label
        return res
    if sigma is None:
        res["status"] = "needs S4"                                            # R6
        return res
    cmp_ = D.compare({s: cser[s] for s in ok}, {s: bser[s] for s in ok}, sigma)
    res["gain_db"], res["interval"] = cmp_["gain_db"], cmp_["interval"]
    res["lower"], res["guard_diff_db"], res["lpips_diff"] = cmp_["interval"][0], cmp_["guard_diff_db"], cmp_["lpips_diff"]
    res["label"] = cmp_["verdict"]["verdict"]
    res["status"] = "labelled"
    return res


_A1_CACHE: dict = {}


def _a1_file(arm, root):
    p = Path(root) / arm["out"] / "scores.json"
    k = str(p.resolve())
    if k not in _A1_CACHE:
        txt = p.read_text()
        _A1_CACHE[k] = (hashlib.sha256(txt.encode()).hexdigest(), _sig(json.loads(txt)))
    return _A1_CACHE[k]


def _a1_sha(arm, root):
    return _a1_file(arm, root)[0]


def _a1_sig(arm, root):
    return {"sig": _a1_file(arm, root)[1]}


# ------------------------------------------------------------------------------------------------ Part D: the choice
def choose(entrants, eligibility) -> dict:
    """PREREG section 13, word for word. entrants = [{'candidate', 'label', 'lower'}] (label = the raw section-10 label);
    eligibility[candidate] = {'finished': bool|None, 'minutes': float|None (worst scene), 'fps': float|None, 'commercial': bool|None}.
    Among entrants labelled `better` or `underpowered: candidate ahead` that pass all four conditions: the highest lower interval
    bound. An unknown condition is neither pass nor fail: 'undecided: <c> needs <what>', nobody past it is picked (entrants are
    taken in descending order of lower bound). Lower bounds equal to two decimals of a dB: the fewer GPU minutes on the worst scene
    (minutes to two decimals), then the lower number in the name; a tied entrant with an unknown condition makes it 'undecided'.
    None ahead -> 'A1 plus the honesty layer ships'. Returns {chosen, label, sentence, rows}."""
    rows = []
    ahead = []
    for e in entrants:
        c, lab = e["candidate"], e.get("label")
        q = lab in ("better", "underpowered: candidate ahead")
        row = {"candidate": c, "label": lab, "lower": e.get("lower"), "qualifies": q, "conditions": {}, "outcome": None}
        if not q:
            row["outcome"] = "not chosen: label is not 'better' / 'underpowered: candidate ahead'" + (" (a guard failed)" if lab and lab.startswith(("mixed", "underpowered: mixed")) else "")
            rows.append(row)
            continue
        el = eligibility.get(c, {})
        conds = {"finished on every scene": el.get("finished"),
                 f"at most {MAX_MIN_PER_SCENE:g} minutes of GPU per scene": None if el.get("minutes") is None else el["minutes"] <= MAX_MIN_PER_SCENE,
                 f"at least {MIN_FPS:g} frames per second at 1920 x 1080": None if el.get("fps") is None else el["fps"] >= MIN_FPS,
                 "commercially usable code and weights": el.get("commercial")}
        row["conditions"] = conds
        fails = [k for k, v in conds.items() if v is False]
        unk = [k for k, v in conds.items() if v is None]
        row["outcome"] = ("out: fails " + "; ".join(fails)) if fails else ("unknown: needs " + "; ".join(unk)) if unk else "passes all four"
        row["state"] = "fail" if fails else "unknown" if unk else "pass"
        rows.append(row)
        if not fails:
            ahead.append(row)
    ahead.sort(key=lambda r: -r["lower"])
    if ahead:
        top = [r for r in ahead if f"{r['lower']:.2f}" == f"{ahead[0]['lower']:.2f}"]      # equal to two decimals of a dB (section 13)
        unk = [r for r in top if r["state"] == "unknown"]
        if unk:      # the best entrant is undecided: nobody below it is chosen, and a tie cannot be broken on an unknown
            need = unk[0]["outcome"][len("unknown: needs "):]
            return {"chosen": None, "label": "undecided", "sentence": f"undecided: {unk[0]['candidate']} needs {need}", "rows": rows}
        if len(top) > 1:
            def key(r):          # fewer GPU minutes on the worst scene, then the lower number in the name
                m = eligibility.get(r["candidate"], {}).get("minutes")
                return (round(m, 2), int(r["candidate"][1:]))
            top.sort(key=key)
            how = ("fewer GPU minutes on the worst scene" if key(top[0])[0] != key(top[1])[0] else "equal minutes, the lower candidate number")
            r = top[0]
            names = ", ".join(x["candidate"] for x in top)
            return {"chosen": r["candidate"], "label": r["label"],
                    "sentence": f"{r['candidate']} is chosen on the label '{r['label']}' (lower bound {r['lower']:.4f} dB); {names} tie to two decimals, "
                                f"broken by {how}; choosing is not claiming", "rows": rows, "tie": [x["candidate"] for x in top]}
        r = top[0]
        return {"chosen": r["candidate"], "label": r["label"],
                "sentence": f"{r['candidate']} is chosen on the label '{r['label']}' (lower bound {r['lower']:.4f} dB); choosing is not claiming",
                "rows": rows}
    return {"chosen": "A1", "label": "none ahead", "sentence": "A1 plus the honesty layer ships", "rows": rows}


# ------------------------------------------------------------------------------------------------ GPU minutes from the ledger
UPSTREAM = {("A2", "full_prune3"): ("A2", "full"), ("A5", "a5_capped"): None}


def gpu_minutes(cand, variant, scene, rows, ledger_path) -> float | None:
    """Minutes of GPU for ONE scene = the larger of its two arms; an arm = the sum of `wall_s` of the `end` lines of (its job) plus
    (the job it depends on: A2 full_prune3 prunes the finished `full` model of the same arm). Scoring runs inside the same job, so
    this is an upper bound on the pipeline. Any needed job without an `end` line, or whose `wall_s` is missing or not above 0 -> None
    (unknown, never 0: the 60-minute condition then reads undecided). A3: `tools/a3_chain.sh` runs the camera inference (step 1,
    `methods.a3 cameras`, on the card) INSIDE the chain job, so the ledger `end` line's `wall_s` of that one job already holds the camera stage;
    the field is `wall_s` of the `end` line of the manifest row's `job`. `infer_full161` (the full-set gate run) is a separate gate job,
    not added (docs/CAND_TABLE.md)."""
    ends = {}
    p = Path(ledger_path)
    if p.exists():
        for ln in p.read_text().splitlines():
            try:
                e = json.loads(ln)
            except ValueError:
                continue
            if e.get("event") == "end" and e.get("exit_code") == 0:
                w = e.get("wall_s")
                ends[e["id"]] = w if isinstance(w, (int, float)) and not isinstance(w, bool) and w > 0 else None
    per = []
    for arm in ("on_path", "off_path"):
        ids = [r["job"] for r in rows if (r["candidate"], r["variant"], r["scene"], r["arm"]) == (cand, variant, scene, arm)]
        up = UPSTREAM.get((cand, variant))
        if up:
            ids += [r["job"] for r in rows if (r["candidate"], r["variant"], r["scene"], r["arm"]) == (up[0], up[1], scene, arm)]
        if not ids or any(i not in ends or ends[i] is None for i in ids):
            return None
        per.append(sum(ends[i] for i in ids) / 60.0)
    return max(per)


# ------------------------------------------------------------------------------------------------ frames per second
def read_fps(root=".") -> dict:
    """`runs/cand/fps.json`: {entrant: {"fps_1080p": number, "measured_at": text, "gpu_idle": true|false}}. Returns {entrant: fps or None}
    for A2, A3, A5. None (the 60 fps condition is 'undecided': no entrant chosen on it, none rejected) when the file is absent or
    unreadable, the entrant is absent, `gpu_idle` is not exactly true (a measurement taken beside another process is void, section 13),
    or `fps_1080p` is not a finite number above 0. Nothing here measures anything."""
    import math
    try:
        d = json.loads((Path(root) / "runs/cand/fps.json").read_text())
    except (OSError, ValueError):
        return {c: None for c in ENTRANTS}
    if not isinstance(d, dict):
        return {c: None for c in ENTRANTS}
    out = {}
    for c in ENTRANTS:
        e = d.get(c)
        v = e.get("fps_1080p") if isinstance(e, dict) else None
        ok = (isinstance(e, dict) and e.get("gpu_idle") is True and isinstance(v, (int, float)) and not isinstance(v, bool)
              and math.isfinite(v) and v > 0)
        out[c] = float(v) if ok else None
    return out


# ------------------------------------------------------------------------------------------------ the whole table
def build(cand_manifest, a1_manifest, root=".", reg=None, which="DEV") -> dict:
    from afterframe.eval import dev_table as D
    root = str(root)
    if which not in ("DEV", "VAL"):
        raise CandRefusal(f"--set {which}: only DEV or VAL")
    if which == "VAL" and not prereg_frozen(root):
        raise NotFrozen("docs/PREREG.md is not FROZEN <date>: --set VAL is refused")
    view = SetView(reg, which)
    crows = read_cand_manifest(Path(root) / cand_manifest) if not Path(cand_manifest).is_absolute() else read_cand_manifest(cand_manifest)
    # every row of another set than the one asked for is refused BEFORE any file of it is opened (A1's rows and the candidates')
    D.refuse_non_dev([{"name": r["scene"], "arm": r["arm"], "seed": r["seed"]} for r in crows], view)
    arows = D.read_manifest(Path(root) / a1_manifest if not Path(a1_manifest).is_absolute() else a1_manifest)
    D.refuse_non_dev(arows, view)
    a1_arms = D.collect(arows, view, root)
    sb = D.seed_block(a1_arms, view)
    sigma = sb["sigma"]
    if sigma is not None and sigma != sigma:
        sigma = None
    scenes = sorted(view.dev())
    groups = {}
    for r in crows:
        groups.setdefault((r["candidate"], r["variant"]), []).append(r)
    ledger = Path(root) / "runs/ledger.jsonl"
    out_rows, entrants = [], []
    for (cand, variant), rs in sorted(groups.items()):
        ent_var = ENTRANTS[cand]
        vused, why = headline_variant(cand, ent_var, root)
        res = compare_variant(cand, variant, rs[0]["role"], rs, a1_arms, scenes, sigma, vused, why, root)
        out_rows.append(res)
    ent_res = {r["candidate"]: r for r in out_rows if r["role"] == "entrant"}
    for r in out_rows:
        r["ahead_note"] = None
        if r["role"] == "ablation" and r["gain_db"] is not None:
            e = ent_res.get(r["candidate"])
            if e and e["gain_db"] is not None and r["gain_db"] > e["gain_db"]:
                r["ahead_note"] = (f"ablation `{r['variant']}` is ahead of the entrant by {r['gain_db'] - e['gain_db']:.2f} dB; "
                                   f"the entrant's label stands")
    elig = {}
    fps_all = read_fps(root)
    for cand, e in ent_res.items():
        mins = [gpu_minutes(cand, ENTRANTS[cand], s, crows, ledger) for s in scenes]
        fps = fps_all[cand]
        elig[cand] = {"finished": (len(e["failed_floor"]) == 0) if e["n_ok"] == e["m"] else None,
                      "minutes": None if any(m is None for m in mins) else max(mins), "fps": fps, "commercial": COMMERCIAL[cand][0]}
    choice = choose([{"candidate": c, "label": e["label"], "lower": e["lower"]} for c, e in sorted(ent_res.items())], elig)
    return {"set": which, "scenes": scenes, "sigma": sigma, "seed_block": {"present": sb["present"], "total": sb["total"]},
            "rows": out_rows, "eligibility": elig, "choice": choice, "rehearsal": which == "DEV",
            "n_labels": sum(1 for r in out_rows if r["label"])}


def printed_label(t, label):
    return f"DEV rehearsal: {label}" if t["set"] == "DEV" else label


def status_counts(t) -> list[dict]:
    """per (candidate, variant): arms scored / pending / failed, over the set's scenes x two arms."""
    out = []
    for r in t["rows"]:
        sc = pend = fail = 0
        for s, d in r["scenes"].items():
            if d["state"] in ("scored", "failed -> floor"):
                sc += 2
            elif "job_failed" in d["why"] or "a1_failed_floor_unscored" in d["why"]:
                fail += 1
                pend += d["why"].count("pending") + d["why"].count("not_submitted")
            else:
                pend += 2 - d["why"].count("scored")
        out.append({"candidate": r["candidate"], "variant": r["variant"], "role": r["role"], "scored": sc, "pending": pend,
                    "failed": fail, "total": 2 * r["m"]})
    return out


def render_page(t, today_note="") -> str:
    L = ["# Candidate table (A2, A3, A5 against A1)", "", "Written by `python -m afterframe.eval.cand_table table`; do not edit by hand.", ""]
    L += ["## What is compared with what", "",
          "Each candidate enters as exactly one variant (docs/PREREG.md section 13, written before any candidate had a score): "
          + ", ".join(f"{c} = `{v}`" for c, v in ENTRANTS.items()) + ". Every other variant is an **ablation**: its numbers are shown, it gets no "
          "label, and it is never swapped in. A candidate's primary number (masked PSNR on observed pixels at novelty >= 15 degrees, off-path "
          "arm) is set against A1's on the same scene, arm and seed, scene by scene, through the same paired bootstrap and verdict table as "
          "everything else (`bootstrap.verdict`). A1's numbers come only from the file A1's own manifest names.", ""]
    L += ["## What the words mean", "",
          "- **incomplete: n of m scenes** - some scene has no score for the candidate or for A1 (or a job failed with no floor scored). "
          "No label is printed, whatever the n scenes say: a label over the scenes a candidate happened to finish would drop scenes per method.",
          "- **compared without camera steps** - the method cannot nudge the test camera (no camera gradient, or the check has not run). "
          "It is then compared on the `colour` variant on BOTH sides, and raw and colour of both are shown. A colour score is never set against A1's refined one.",
          "- **ablation - no label** - an ablation can only be ahead by luck of being one of several tries; the entrant's label stands even when an ablation beats it, and the page says so.",
          "- **failed -> floor** - the candidate's model failed on that scene; its slot in the file already holds the floor and it counts as a scene. "
          "**job failed - floor not scored** - a queue job failed with no score file: the scene is incomplete (this tool never writes a floor).",
          "- **needs S4** - no seed noise yet (A1's twelve seed runs), so no label.",
          "- **DEV rehearsal** - on DEV a label is a rehearsal, not a choice. `--set VAL` is refused until docs/PREREG.md says `FROZEN <date>`.", ""]
    L += [f"## Today's state (set {t['set']}, {len(t['scenes'])} scenes: {', '.join(t['scenes'])})", ""]
    L += ["| candidate | variant | role | arms scored | pending | failed | headline variant | status | label |", "|---|---|---|---|---|---|---|---|---|"]
    sc = {(s["candidate"], s["variant"]): s for s in status_counts(t)}
    for r in t["rows"]:
        s = sc[(r["candidate"], r["variant"])]
        L.append(f"| {r['candidate']} | {r['variant']} | {r['role']} | {s['scored']} of {s['total']} | {s['pending']} | {s['failed']} | "
                 f"{r['variant_used']} ({r['why_variant']}) | {r['status']} | {printed_label(t, r['label']) if r['label'] else 'none'} |")
    L += ["", f"Labels printed: {t['n_labels']}. Seed noise: {t['seed_block']['present']} of {t['seed_block']['total']} A1 seed runs present "
          f"({'sigma ' + format(t['sigma'], '.3f') if t['sigma'] is not None else 'needs S4'}).", ""]
    for r in t["rows"]:
        if r.get("ahead_note"):
            L.append(f"- {r['ahead_note']}")
    ch = t["choice"]
    L += ["", "## The choice of section 13 (a rehearsal on DEV, not a choice)" if t["rehearsal"] else "## The choice of section 13", "",
          f"{ch['sentence']}", ""]
    L += ["## fps.json (the frame-rate file, written by whoever measures; this tool measures nothing)", "",
          "`runs/cand/fps.json`:", "", "```", '{"A2": {"fps_1080p": 71.4, "measured_at": "2026-11-12T09:30", "gpu_idle": true}, "A3": {...}, "A5": {...}}', "```", "",
          "`fps_1080p` = frames per second at 1920 x 1080 of the viewer on the entrant's bundle at the budget slot S9 picks. `gpu_idle` = true only if "
          "nothing else used the card during the measurement. Absent file, absent entrant, `gpu_idle` anything but true, or a `fps_1080p` that is not a "
          "number above 0: the 60 fps condition is `undecided` - no entrant is chosen on it and none is rejected (section 13).", ""]
    L += ["## Limits", "",
          "- Candidate job lists exist for one DEV scene today (garden); no seed runs of any candidate; A1's own seed runs are what sets the noise.",
          "- Ties (section 13): lower bounds equal to two decimals of a dB -> fewer GPU minutes on the worst scene, then the lower candidate number; a tied entrant with an unknown condition makes the choice `undecided`.",
          "- GPU minutes per scene are read from runs/ledger.jsonl `end` lines, field `wall_s` (an upper bound: scoring runs inside the same job). A3's camera stage (Depth Anything 3 on the card) is step 1 of `tools/a3_chain.sh`, so it is inside the chain job's `wall_s`; `infer_full161` (the full-set gate run) is not added. A job with no `end` line or no positive `wall_s` makes the minutes unknown and the 60-minute condition `undecided`, never 0.",
          "- Frames per second come from runs/cand/fps.json (format in this page's source, docs/CAND_TABLE.md section 'fps.json'); absent file, absent entrant or `gpu_idle` not true reads `undecided` for any entrant that would qualify.",
          "- Candidate rows come from each candidate's own `runs/a2|a3|a5/<scene>/jobs.tsv`; a scene with no list has no row (pending everywhere).",
          "- Commercial-use rows: " + " | ".join(f"{c}: {v} ({w})" for c, (v, w) in COMMERCIAL.items()), "",
          "## Refresh", "", "```", "cd ~/Projects/Afterframe", "taskset -c 0-3 nice -n 10 .venv/bin/python -m afterframe.eval.cand_table manifest",
          "taskset -c 0-3 nice -n 10 .venv/bin/python -m afterframe.eval.cand_table table", "```", ""]
    return "\n".join(L)


# ------------------------------------------------------------------------------------------------ CLI
def main(argv=None, reg=None) -> int:
    ap = argparse.ArgumentParser(prog="cand_table")
    ap.add_argument("cmd", choices=("manifest", "table", "nudge"))
    ap.add_argument("--root", default=".")
    ap.add_argument("--set", dest="which", default="DEV")
    ap.add_argument("--manifest", default="runs/cand/manifest.tsv")
    ap.add_argument("--a1-manifest", default="runs/a1/manifest.tsv")
    ap.add_argument("--out", default="runs/cand")
    ap.add_argument("--page", default="docs/CAND_TABLE.md")
    ap.add_argument("--modes", default="classic,antialiased")
    a = ap.parse_args(argv)
    root = Path(a.root)
    try:
        if a.cmd == "nudge":
            return run_nudge(a.modes.split(","), a.out)
        if a.cmd == "manifest":
            rows = build_manifest(root)
            write_manifest(rows, root / a.manifest)
            print(f"manifest: {len(rows)} rows -> {root / a.manifest}")
            return 0
        if reg is None:
            from afterframe.eval import dev_table as D
            reg = D.Registry()
        t = build(a.manifest, a.a1_manifest, root, reg, a.which)
        (root / a.out).mkdir(parents=True, exist_ok=True)
        (root / a.out / "table.json").write_text(json.dumps(t, indent=1, default=str))
        (root / a.page).write_text(render_page(t))
        print(f"table: {len(t['rows'])} rows, {t['n_labels']} labels, choice: {t['choice']['sentence']}")
        return 0
    except CandRefusal as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 2
    except CandIsA1 as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 3
    except NotFrozen as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return 5
    except Exception as e:      # DevTableRefusal is a DevTableError
        from afterframe.eval import dev_table as D
        if isinstance(e, D.DevTableRefusal):
            print(f"REFUSED: {e}", file=sys.stderr)
            return 2
        raise


if __name__ == "__main__":
    sys.exit(main())
