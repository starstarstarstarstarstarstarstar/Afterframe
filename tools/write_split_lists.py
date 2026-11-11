"""Write the benchmark's train/test lists for one-pass scenes, from the one frozen rule.

    python -I tools/write_split_lists.py --scene data/mipnerf360/garden --images images_4 --out runs/dev/garden/lists

Writes all.txt, none.txt, every8_{train,test}.txt, sector_{train,test}.txt and split_info.json (which off-path
rule fired and its ratio). Every list comes from afterframe.eval.splits; nothing is chosen here.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from afterframe.eval.splits import canonical_split, offpath_split  # noqa: E402
from afterframe.ingest.colmap_scene import load_colmap_scene  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scene", required=True)
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    scene = Path(a.scene)
    sc = load_colmap_scene(scene, a.images)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    def w(name, items):
        (out / name).write_text("".join(f"{x}\n" for x in items))

    i_train, i_test = canonical_split("every8", scene.name, sc.names)
    o_train, o_test, info = offpath_split(scene.name, sc.names, sc.w2c, seed=0)
    assert (o_train, o_test) == canonical_split("sector", scene.name, sc.names, sc.w2c, seed=0)
    assert len(i_test) == len(o_test) and len(i_train) == len(o_train)
    assert not set(o_train) & set(o_test) and not set(i_train) & set(i_test)
    w("all.txt", sorted(sc.names))
    w("none.txt", [])
    w("every8_train.txt", i_train)
    w("every8_test.txt", i_test)
    w("sector_train.txt", o_train)
    w("sector_test.txt", o_test)
    info = dict(info, scene=scene.name, images=a.images, n_images=len(sc.names), n_train=len(o_train))
    (out / "split_info.json").write_text(json.dumps(info, indent=1))
    print(json.dumps({k: info[k] for k in ("scene", "n_images", "n_train", "n_test", "rule", "offpath")}
                     | {"ratio": round(info["ratio_sector"] if info["rule"] == "sector" else info["ratio_ball"], 2)}))


if __name__ == "__main__":
    main()
