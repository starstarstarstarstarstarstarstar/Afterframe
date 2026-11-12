"""Sealed run, part 3: turn the scorer's `scores.json` files (one per arm) into the `score.json` the TEST table reads.

    python -m afterframe.sealed.score_file --nulls OFF.json ON.json --method NAME SEED OFF.json ON.json [--method ...] --out SCENE/score.json

Every input is a `scores.json` of today's schema ({"meta", "images"}); OFF = the off_path arm, ON = the on_path arm. The nulls
(floor, N0, N1, N1x4) are read from the `--nulls` files (they have no seed); each `--method NAME SEED` is read from slot `a1` of ITS two files,
SEED exactly 0, 1 or 2 (PREREG sections 5 and 11): the same NAME with another SEED is the same method, written as
{"seeds": {"0": block, ...}}; the same (NAME, SEED) twice is refused; a meta seed that differs from SEED is refused (step 59b).
Every entry is `curves.scene_values(images, slot, dev_table.HEADLINE)[mask]` cut to psnr / lpips / n_images, and nothing else: there
is no option for a variant, a mask, a band edge, a cap or a subset of images, and no setting outside the command line is read.
A mask no image counts in is written as {"psnr": null, "lpips": null, "n_images": 0}; it is never filled. Exit 0 ok, 2 usage,
3 refused (`REFUSED: <file>: <reason>` on stderr, nothing written). Schema of the output: docs/SEALED_TABLE.md; this tool: docs/SEALED_SCORE.md.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

from afterframe.eval import curves as C
from afterframe.eval import dev_table as D

EXIT_OK, EXIT_USAGE, EXIT_REFUSED = 0, 2, 3
NULLS = D.NULLS                       # floor, N0, N1, N1x4: slot names in the scorer's files
SLOT = "a1"                           # where a method's own numbers sit in its own files
VARIANT = D.HEADLINE
OFF_MASKS = C.MASK_ORDER              # band0..band4, primary
ON_MASKS = (D.GUARD,)


class Refusal(Exception):
    def __init__(self, where: str, reason: str):
        self.where, self.reason = where, reason
        self.line = f"REFUSED: {where}: {reason}"
        super().__init__(self.line)


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _check_file(d, where: str, arm: str, slots) -> None:
    """Structure, arm, and finiteness of every field the aggregation reads, for the given slots."""
    if not isinstance(d, dict) or not isinstance(d.get("meta"), dict) or not isinstance(d.get("images"), list):
        raise Refusal(where, "not a scores.json (needs 'meta' and 'images')")
    if not d["images"]:
        raise Refusal(where, "no images")
    if d["meta"].get("arm") != arm:
        raise Refusal(where, f"meta.arm is {d['meta'].get('arm')!r}, this position needs {arm!r}")
    if not isinstance(d["meta"].get("name"), str) or not d["meta"]["name"]:
        raise Refusal(where, "meta.name is missing")
    for r in d["images"]:
        if not isinstance(r, dict) or not isinstance(r.get("image"), str) or not isinstance(r.get("counted"), list) \
                or not isinstance(r.get("methods"), dict):
            raise Refusal(where, "an image record lacks image / counted / methods")
        for slot in slots:
            v = r["methods"].get(slot, {})
            v = v.get(VARIANT) if isinstance(v, dict) else None
            if not isinstance(v, dict):
                raise Refusal(where, f"image {r['image']}: no {slot}/{VARIANT} numbers")
            for mk, e in v.items():
                if mk not in C.MASK_ORDER:
                    continue
                if not isinstance(e, dict):
                    raise Refusal(where, f"image {r['image']}: {slot}/{VARIANT}/{mk} is not a record")
                for k in ("psnr", "ssim", "lpips", "n_pixels"):
                    if not _num(e.get(k)) or not math.isfinite(e[k]):
                        raise Refusal(where, f"image {r['image']}: {slot}/{VARIANT}/{mk}/{k} is missing, NaN or infinite")


def _sig(d) -> list:
    """The test set a file describes: photo names in order, what each counts in, and the pixel counts of slot floor."""
    out = []
    for r in d["images"]:
        fl = r["methods"]["floor"][VARIANT]
        out.append((r["image"], tuple(r["counted"]), tuple((mk, fl[mk]["n_pixels"]) for mk in C.MASK_ORDER if mk in fl)))
    return out


def _reduce(images, slot, masks) -> dict:
    v = C.scene_values(images, slot, VARIANT)
    out = {}
    for mk in masks:
        e = v[mk]
        out[mk] = {"psnr": e["psnr"], "lpips": e["lpips"], "n_images": e["n_images"]}
    return out


def _block(off_images, on_images, slot) -> dict:
    return {"off_path": _reduce(off_images, slot, OFF_MASKS), "on_path": _reduce(on_images, slot, ON_MASKS)}


def _canon(d) -> str:
    return json.dumps(d, sort_keys=True)


def _seed_key(x) -> str:
    """0, 1, 2 or their one-character strings only ("00", " 1", True, 3 are not seeds)."""
    if isinstance(x, bool) or str(x) not in {str(v) for v in D.SEEDS}:
        raise Refusal("--method", f"seed {x!r} is not one of {list(D.SEEDS)}")
    return str(x)


def convert(nulls, methods, labels=None, notes=None) -> dict:
    """nulls = (OFF dict, ON dict); methods = [(NAME, SEED, OFF dict, ON dict), ...] (dicts of scores.json). Pure. Raises Refusal.
    -> {NULL: block, ..., METHOD: {"seeds": {"0": block, ...}}}. `notes` (a list) receives one line per method whose seeds share a file."""
    lab = dict(labels or {})
    meths = [(n, _seed_key(sd), off, on) for n, sd, off, on in methods]
    names = list(dict.fromkeys(m[0] for m in meths))
    if not names:
        raise Refusal("--method", "at least one method is needed")
    for n in names:
        if not isinstance(n, str) or not n or re.search(r"[/:\s]", n):
            raise Refusal(f"--method {n!r}", "a name is not empty and has no '/', ':' or whitespace")
        if n in NULLS:
            raise Refusal(f"--method {n}", "that is the name of a null")
    pairs = [(n, sd) for n, sd, _, _ in meths]
    for pr in pairs:
        if pairs.count(pr) > 1:
            raise Refusal("--method", f"(method {pr[0]}, seed {pr[1]}) is used twice")
    n_off, n_on = nulls
    lo, ln = lab.get((None, None, "off_path"), "nulls off_path"), lab.get((None, None, "on_path"), "nulls on_path")
    _check_file(n_off, lo, "off_path", NULLS)
    _check_file(n_on, ln, "on_path", NULLS)
    ref = {"off_path": (n_off, lo), "on_path": (n_on, ln)}
    files = [(n_off, lo, "off_path"), (n_on, ln, "on_path")]

    def where(name, sd, arm):
        return lab.get((name, sd, arm), f"{name} {arm} seed {sd}")
    for name, sd, off, on in meths:
        files += [(off, where(name, sd, "off_path"), "off_path"), (on, where(name, sd, "on_path"), "on_path")]
    for name, sd, off, on in meths:
        for d, arm in ((off, "off_path"), (on, "on_path")):
            w = where(name, sd, arm)
            _check_file(d, w, arm, (SLOT, "floor"))
            ms = d["meta"].get("seed")
            if ms is not None and (isinstance(ms, bool) or not isinstance(ms, int) or str(ms) != sd):
                raise Refusal(w, f"meta.seed is {ms!r}, this position says seed {sd}")
            rd, rw = ref[arm]
            if _sig(d) != _sig(rd):
                raise Refusal(w, f"not the same test set as {rw} (photo names or order, what each photo counts in, or the pixel counts of slot floor differ)")
    scene = {d["meta"]["name"] for d, _, _ in files}
    if len(scene) != 1:
        bad = next(w for d, w, _ in files if d["meta"]["name"] != n_off["meta"]["name"])
        raise Refusal(bad, f"meta.name {next(d['meta']['name'] for d, w, _ in files if w == bad)!r} is not {n_off['meta']['name']!r}, the name in {lo}")
    for arm in ("off_path", "on_path"):
        seen = []
        for name, sd, off, on in meths:
            d = off if arm == "off_path" else on
            for oname, osd, od in seen:
                if _canon(d) == _canon(od):
                    if oname == name:                      # a method without randomness gives the same file for every seed: allowed, noted
                        if notes is not None:
                            notes.append(f"note: {name}: seeds {osd} and {sd} are identical on {arm}")
                        continue
                    raise Refusal(where(name, sd, arm), f"identical to the {arm} file of method {oname}")
            seen.append((name, sd, d))
    out = {}
    for nl in NULLS:
        out[nl] = _block(n_off["images"], n_on["images"], nl)
    for name in names:
        out[name] = {"seeds": {sd: _block(off["images"], on["images"], SLOT) for n2, sd, off, on in sorted(meths, key=lambda t: t[1]) if n2 == name}}
    return out


def write_once(out: Path, data: dict) -> None:
    """Atomic and never over an existing file: temp name in the same folder, hard link to the final name (fails if it exists), drop the temp."""
    tmp = out.with_name(out.name + f".tmp{os.getpid()}")
    try:
        tmp.write_text(json.dumps(data, indent=1, sort_keys=True, allow_nan=False) + "\n")
        try:
            os.link(tmp, out)
        except FileExistsError:
            raise Refusal(str(out), "already exists (a score file is written once)") from None
    finally:
        if tmp.exists():
            tmp.unlink()


def _load(p: str):
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError) as e:
        raise Refusal(p, f"cannot read as JSON ({type(e).__name__})") from None


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise _Usage(message)


class _Usage(Exception):
    pass


def main(argv=None) -> int:
    ap = _Parser(prog="python -m afterframe.sealed.score_file", description=__doc__.split("\n")[0], allow_abbrev=False)
    ap.add_argument("--nulls", nargs=2, required=True, metavar=("OFF", "ON"))
    ap.add_argument("--method", nargs=4, action="append", default=[], metavar=("NAME", "SEED", "OFF", "ON"))
    ap.add_argument("--out", required=True)
    try:
        a = ap.parse_args(argv)
        if not a.method:
            raise _Usage("at least one --method NAME SEED OFF ON is needed")
        for _, sd, _, _ in a.method:
            if sd not in {str(v) for v in D.SEEDS}:
                raise _Usage(f"the seed {sd!r} must be exactly one of {list(D.SEEDS)}")
    except _Usage as e:
        print(f"usage error: {e}", file=sys.stderr)
        return EXIT_USAGE
    except SystemExit:
        return EXIT_USAGE
    out = Path(a.out)
    try:
        if not out.parent.is_dir():
            raise Refusal(a.out, "the output folder does not exist")
        if out.exists():
            raise Refusal(a.out, "already exists (a score file is written once)")
        labels = {(None, None, "off_path"): a.nulls[0], (None, None, "on_path"): a.nulls[1]}
        meths = []
        for name, sd, off, on in a.method:
            labels[(name, sd, "off_path")], labels[(name, sd, "on_path")] = off, on
            meths.append((name, sd, _load(off), _load(on)))
        notes = []
        res = convert((_load(a.nulls[0]), _load(a.nulls[1])), meths, labels, notes)
        write_once(out, res)
        for n in notes:
            print(n)
    except Refusal as e:
        print(e.line, file=sys.stderr)
        return EXIT_REFUSED
    print(f"wrote {out}: {len(res)} entries ({', '.join(res)})")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
