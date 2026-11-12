"""Demo manifest for the four arms on made-up / garden content (never a real test place).

python -m afterframe.study.players.demo --out runs/study/players_demo [--a-url URL]
Writes manifest.json (16 places, four per arm by the seeded design - the design refuses fewer), photos, cameras, and the X start-camera settings.
Clips come from `synth` (see runs/study/players_demo/make_clips.py) and are served at /clips/ by `server --clips`."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image

ARMS = ("V", "P", "X", "A")
A_URL = "/players/a/app/index.html?bundle=bundles/garden&study=1"      # same origin as the explore page (step 55c)
ENGINE_FLIP = (-1.0, -1.0, 1.0)      # splat viewer world = (-x, -y, z) of COLMAP world: a 180 degree turn about z (checked by eye)


def x_settings(scene_json: Path, flip=ENGINE_FLIP) -> dict:
    """settings.json (the viewer's own format) whose first camera is the first TRAINING camera of the bundle."""
    sc = json.loads(Path(scene_json).read_text())
    c2w = np.array(sc["cameras"][0]["c2w"], float)
    pos, fwd = c2w[:3, 3], c2w[:3, 2]
    f = np.array(flip)
    k = np.array(sc["K"])
    vfov = math.degrees(2 * math.atan(sc["image"]["height"] / 2 / k[1][1]))
    cam = {"initial": {"position": (pos * f).tolist(), "target": ((pos + fwd) * f).tolist(), "fov": round(vfov, 2)}}
    return {"version": 2, "tonemapping": "none", "highPrecisionRendering": False, "background": {"color": [0, 0, 0]},
            "postEffectSettings": {"sharpness": {"enabled": False, "amount": 0}, "bloom": {"enabled": False, "intensity": 0.1, "blurLevel": 2},
                                   "grading": {"enabled": False, "brightness": 1, "contrast": 1, "saturation": 1, "tint": [1, 1, 1]},
                                   "vignette": {"enabled": False, "intensity": 0.5, "inner": 0.3, "outer": 0.75, "curvature": 1},
                                   "fringing": {"enabled": False, "intensity": 0.5}},
            "animTracks": [], "cameras": [cam], "annotations": [], "startMode": "default"}


def make(out: Path, a_url: str = A_URL, seconds: float = 6.0) -> Path:
    out = Path(out)
    (out / "photos").mkdir(parents=True, exist_ok=True)
    names = [f"IMG_{k:04d}.JPG" for k in range(14)]
    for k, n in enumerate(names):
        Image.new("RGB", (8, 6), (k * 10, 0, 0)).save(out / "photos" / n)
    c2w = []
    for i in range(14):
        a = i * 0.35
        m = np.eye(4)
        m[:3, :3] = [[math.cos(a), 0, math.sin(a)], [0, 1, 0], [-math.sin(a), 0, math.cos(a)]]
        m[:3, 3] = [3 * math.cos(a), 0, 3 * math.sin(a)]
        c2w.append(m.tolist())
    (out / "cameras.json").write_text(json.dumps({"names": names, "c2w": c2w}))
    t = f"t0=0&t1={seconds:g}"
    explore = {"V": f"/players/v.html?src=/clips/v_f.webm&{t}", "P": f"/players/p.html?src=/clips/p_f.webm&{t}",
               "X": "/players/x.html?content=/clips/garden.ply&settings=/clips/garden_x_settings.json&noanim=1", "A": a_url}
    places = [{"id": f"demo{i}", "photos_dir": "photos", "cameras": "cameras.json", "explore": explore,
               "recognition": {"filmed": names[:8], "never_filmed": names[8:], "other_place": []}} for i in range(1, 17)]
    (out / "manifest.json").write_text(json.dumps({"participant": "demo", "seed": 5, "arms": list(ARMS), "places": places}, indent=1))
    return out / "manifest.json"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--a-url", default=A_URL)
    ap.add_argument("--scene-json", default="runs/bundle_garden_30k/scene.json")
    a = ap.parse_args(argv)
    p = make(Path(a.out), a.a_url)
    clips = Path(a.out) / "clips"
    clips.mkdir(exist_ok=True)
    (clips / "garden_x_settings.json").write_text(json.dumps(x_settings(a.scene_json), indent=1))
    print("wrote", p)


if __name__ == "__main__":
    main()
