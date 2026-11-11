"""Training photos for the cross-fade in the viewer. TRAINING images only: a name that is not in the train list
is refused, so a held-out test photo can never enter a bundle."""
from __future__ import annotations

from pathlib import Path

MAX_SIDE = 960
QUALITY = 85


def export_frames(image_dir, names, train_names, out_dir, max_side=MAX_SIDE, quality=QUALITY):
    """Write out_dir/NNNN.jpg for names[i] (i = index in `names`). Returns (n, total_bytes)."""
    import cv2
    train = set(train_names)
    bad = [n for n in names if n not in train]
    if bad:
        raise ValueError(f"refusing non-training image(s) for the bundle: {bad[:3]}")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    total = 0
    for i, n in enumerate(names):
        im = cv2.imread(str(Path(image_dir) / n), cv2.IMREAD_COLOR)
        if im is None:
            raise FileNotFoundError(Path(image_dir) / n)
        h, w = im.shape[:2]
        s = max_side / max(h, w)
        if s < 1:
            im = cv2.resize(im, (round(w * s), round(h * s)), interpolation=cv2.INTER_AREA)
        p = out / f"{i:04d}.jpg"
        cv2.imwrite(str(p), im, [cv2.IMWRITE_JPEG_QUALITY, quality])
        total += p.stat().st_size
    return len(names), total
