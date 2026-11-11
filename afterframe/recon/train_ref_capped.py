"""The stock trainer with ONE change: a growth step that starts with N or more splats adds nothing.

    python -m afterframe.recon.train_ref_capped --scene S --images I --steps 30000 --seed 0 --out DIR \
        --train-list L --test-list T --max-splats 6000000

PREREG section 3 ("When the evaluator's all-images model does not fit the card"): pruning, opacity reset, learning
rates, loss, image order are the stock ones, because the stock `train()` and `evaluate()` of `train_gsplat` are
called as they are; only the strategy class they build is swapped for `CappedStrategy`, whose `_grow_gs` returns
(0, 0) without calling the parent when the count is already >= max_splats. A growth step that starts below the cap
may still end above it (a step can add up to roughly the current count); `peak_splats` says by how much.

Output: the stock layout (ckpt.pt, config.json, metrics.json, renders/) plus capped_reference.json
{max_splats, peak_splats, final_splats, first_step_at_cap}.
Run with CUDA_HOME=/usr/local/cuda PATH=/usr/local/cuda/bin:$PATH.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def gate_open(n_splats: int, max_splats: int) -> bool:
    """True if a growth step may run: it starts with fewer than max_splats splats."""
    return int(n_splats) < int(max_splats)


def make_capped_strategy(max_splats: int, base=None):
    """-> (class, log). The class is `base` (gsplat DefaultStrategy) with `_grow_gs` gated. `log` collects
    peak_splats / first_step_at_cap / growth_calls / blocked_calls (a dict shared by every instance)."""
    if max_splats <= 0:
        raise ValueError("max_splats must be > 0")
    if base is None:
        from gsplat import DefaultStrategy as base
    log = {"max_splats": int(max_splats), "peak_splats": 0, "first_step_at_cap": None, "growth_calls": 0, "blocked_calls": 0}

    class CappedStrategy(base):
        def _grow_gs(self, params, optimizers, state, step):
            n = len(params["means"])
            log["peak_splats"] = max(log["peak_splats"], n)
            if not gate_open(n, max_splats):
                log["blocked_calls"] += 1
                if log["first_step_at_cap"] is None:
                    log["first_step_at_cap"] = int(step)
                    print(f"cap reached at step {step}: n={n} >= {max_splats}; no splat is added from here", flush=True)
                return 0, 0
            log["growth_calls"] += 1
            out = super()._grow_gs(params, optimizers, state, step)
            log["peak_splats"] = max(log["peak_splats"], len(params["means"]))
            return out

    return CappedStrategy, log


def main(argv=None):
    import torch

    from afterframe.ingest.colmap_scene import load_colmap_scene, read_list, split_every8
    from afterframe.recon import train_gsplat as T
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene")
    ap.add_argument("--images", default="images_4")
    ap.add_argument("--steps", type=int, default=7000)
    ap.add_argument("--out", required=True)
    ap.add_argument("--holdout", default="every8", choices=["every8"])
    ap.add_argument("--train-list")
    ap.add_argument("--test-list")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--max-splats", type=int, required=True)
    args = ap.parse_args(argv)
    if args.max_splats <= 0:
        ap.error("--max-splats must be > 0")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    device = torch.device("cuda")
    scene = load_colmap_scene(args.scene, args.images)
    if args.train_list or args.test_list:
        assert args.train_list and args.test_list, "need both lists"
        train_names, test_names = read_list(args.train_list), read_list(args.test_list)
        assert not set(train_names) & set(test_names), "train/test overlap"
    else:
        train_names, test_names = split_every8(scene.names)
    cfgd = vars(args) | {"render_only": False, "train_names": train_names, "test_names": test_names, "git_commit": T._git_commit()}
    (out / "config.json").write_text(json.dumps(cfgd, indent=1))
    cls, log = make_capped_strategy(args.max_splats)
    import gsplat
    orig = gsplat.DefaultStrategy
    gsplat.DefaultStrategy = cls        # stock train() does `from gsplat import DefaultStrategy` at call time
    try:
        splats, secs, peak = T.train(args, scene, train_names, test_names, out, device)
    finally:
        gsplat.DefaultStrategy = orig
    final = int(len(splats["means"]))
    cap = {"max_splats": args.max_splats, "peak_splats": int(max(log["peak_splats"], final)), "final_splats": final,
           "first_step_at_cap": log["first_step_at_cap"], "growth_calls": log["growth_calls"], "blocked_calls": log["blocked_calls"]}
    (out / "capped_reference.json").write_text(json.dumps(cap, indent=1))
    print(f"peak splats {cap['peak_splats']} final {final} cap {args.max_splats} first_step_at_cap {cap['first_step_at_cap']}")
    per, mean = T.evaluate(splats, scene, test_names, 3, out, device)
    metrics = {"mean": mean, "per_image": per, "num_gaussians": final, "wall_seconds": secs, "peak_vram_gib": peak,
               "steps": args.steps, "seed": args.seed, "git_commit": T._git_commit(), "n_train": len(train_names),
               "n_test": len(test_names), "capped_reference": cap}
    (out / "metrics.json").write_text(json.dumps(metrics, indent=1))
    print(json.dumps({k: v for k, v in metrics.items() if k != "per_image"}, indent=1))


if __name__ == "__main__":
    main()
