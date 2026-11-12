"""Manifest of one sitting series: who, which seed, which arms, and per place the photos, cameras,
recognition lists and the page the explore phase shows for each arm. Plain JSON; `load` validates and
raises ValueError naming the field."""
from __future__ import annotations

import json
from pathlib import Path

from .log import ARMS

EXPLORE_SECONDS = 180


def _need(cond, field, why):
    if not cond:
        raise ValueError(f"manifest field {field}: {why}")


def _names(v, field, min_len=0):
    _need(isinstance(v, list) and all(isinstance(x, str) and x for x in v), field, "needs a list of file names")
    _need(len(v) >= min_len, field, f"needs at least {min_len} names")
    _need(len(set(v)) == len(v), field, "duplicate names")
    return v


def _sittings(v, ids, n_arms):
    """None (the design's own three sittings), an int = places per sitting (a multiple of the number of arms, so no
    block is split), or a list of lists of place ids that together hold every place once."""
    if v is None:
        return None
    if isinstance(v, int) and not isinstance(v, bool):
        _need(v >= n_arms and v % n_arms == 0, "sittings", f"a size must be a multiple of the {n_arms} arms")
        return v
    _need(isinstance(v, list) and v and all(isinstance(g, list) and g for g in v), "sittings",
          "needs a size or a list of non-empty lists of place ids")
    flat = [x for g in v for x in g]
    _need(sorted(flat) == sorted(ids), "sittings", "must hold every place id exactly once")
    return [list(g) for g in v]


def validate(m: dict, base: Path) -> dict:
    """Returns a normalised copy: relative paths resolved against `base`, cameras loaded from their file."""
    _need(isinstance(m, dict), "(root)", "needs an object")
    for f in ("participant", "seed", "arms", "places"):
        _need(f in m, f, "missing")
    _need(isinstance(m["participant"], str) and m["participant"], "participant", "needs a non-empty string")
    _need(isinstance(m["seed"], int) and not isinstance(m["seed"], bool), "seed", "needs an integer")
    arms = m["arms"]
    _need(isinstance(arms, list) and len(arms) >= 2 and len(set(arms)) == len(arms)
          and all(a in ARMS for a in arms), "arms", f"needs at least two distinct names from {ARMS}")
    places = m["places"]
    _need(isinstance(places, list) and places, "places", "needs a non-empty list")
    out, seen = [], set()
    for i, p in enumerate(places):
        k = f"places[{i}]"
        _need(isinstance(p, dict), k, "needs an object")
        for f in ("id", "photos_dir", "cameras", "recognition", "explore"):
            _need(f in p, f"{k}.{f}", "missing")
        _need(isinstance(p["id"], str) and p["id"] and "/" not in p["id"] and ":" not in p["id"], f"{k}.id",
              "needs a non-empty string without / or :")
        _need(p["id"] not in seen, f"{k}.id", "duplicate place id")
        seen.add(p["id"])
        pd = (base / p["photos_dir"]).resolve()
        _need(pd.is_dir(), f"{k}.photos_dir", f"{pd} is not a folder")
        cam = (base / p["cameras"]).resolve()
        _need(cam.is_file(), f"{k}.cameras", f"{cam} is not a file")
        cj = json.loads(cam.read_text())
        _need(isinstance(cj, dict) and "names" in cj and "c2w" in cj, f"{k}.cameras", "needs names and c2w")
        _names(cj["names"], f"{k}.cameras.names")
        _need(len(cj["names"]) == len(cj["c2w"]), f"{k}.cameras", "names and c2w differ in length")
        for n in cj["names"]:
            _need((pd / n).is_file(), f"{k}.cameras.names", f"{n} not in photos_dir")
        r = p["recognition"]
        _need(isinstance(r, dict), f"{k}.recognition", "needs an object")
        for f in ("filmed", "never_filmed", "other_place"):
            _need(f in r, f"{k}.recognition.{f}", "missing")
            _names(r[f], f"{k}.recognition.{f}")
        for f in ("filmed", "never_filmed"):
            for n in r[f]:
                _need((pd / n).is_file(), f"{k}.recognition.{f}", f"{n} not in photos_dir")
        _need(not set(r["filmed"]) & set(r["never_filmed"]), f"{k}.recognition", "a photo is in both filmed and never_filmed")
        od = None
        if r["other_place"]:
            _need("other_photos_dir" in p, f"{k}.other_photos_dir", "missing but other_place is not empty")
            od = (base / p["other_photos_dir"]).resolve()
            _need(od.is_dir(), f"{k}.other_photos_dir", f"{od} is not a folder")
            for n in r["other_place"]:
                _need((od / n).is_file(), f"{k}.recognition.other_place", f"{n} not in other_photos_dir")
        ex = p["explore"]
        nts = p.get("nothing_to_show", [])          # arms for which the frozen pipeline produced nothing (PREREG section 16)
        _need(isinstance(nts, list) and all(a in arms for a in nts) and len(set(nts)) == len(nts), f"{k}.nothing_to_show",
              f"needs a list of distinct arms from {arms}")
        _need(isinstance(ex, dict) and set(ex) >= set(arms) - set(nts), f"{k}.explore", f"needs a URL for every arm {arms}")
        for a in arms:
            if a in nts:
                continue
            _need(isinstance(ex.get(a), str) and ex[a], f"{k}.explore.{a}", "needs a URL string")
        ab = None                                    # arm A's bundle folder (relative to the manifest); the study server serves it at /bundles/<id>/
        if p.get("a_bundle") is not None:
            _need(isinstance(p["a_bundle"], str) and p["a_bundle"], f"{k}.a_bundle", "needs a folder path string")
            ab = (base / p["a_bundle"]).resolve()
            _need(ab.is_dir(), f"{k}.a_bundle", f"{ab} is not a folder")
        out.append({"id": p["id"], "a_bundle": ab, "photos_dir": pd, "other_photos_dir": od, "names": cj["names"],
                    "c2w": cj["c2w"], "recognition": r, "explore": {a: ex[a] for a in arms if a not in nts},
                    "nothing_to_show": list(nts),
                    "explore_photos": _names(p.get("explore_photos", r["filmed"]), f"{k}.explore_photos")})
        for n in out[-1]["explore_photos"]:
            _need((pd / n).is_file(), f"{k}.explore_photos", f"{n} not in photos_dir")
    blind = []
    for i, t in enumerate(m.get("blind", [])):
        k = f"blind[{i}]"
        _need(isinstance(t, dict) and isinstance(t.get("id"), str) and t["id"], f"{k}.id", "needs a non-empty string")
        _need(isinstance(t.get("renders"), dict) and set(t["renders"]) == {"base", "cand"}, f"{k}.renders", "needs base and cand")
        paths = {"real": (base / str(t.get("real", ""))).resolve(),
                 **{r: (base / str(t["renders"][r])).resolve() for r in ("base", "cand")}}
        for r, pth in paths.items():
            _need(pth.is_file(), f"{k}.{r}", f"{pth} is not a file")
        _need(t["id"] not in {b["id"] for b in blind}, f"{k}.id", "duplicate trial id")
        blind.append({"id": t["id"], **paths})
    return {"participant": m["participant"], "seed": m["seed"], "arms": list(arms), "places": out, "blind": blind,
            "sittings": _sittings(m.get("sittings"), [p["id"] for p in out], len(arms))}


def load(path) -> dict:
    path = Path(path)
    try:
        m = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise ValueError(f"manifest field (root): not valid JSON ({e})") from None
    return validate(m, path.parent)
