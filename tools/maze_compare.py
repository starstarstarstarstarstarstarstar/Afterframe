"""PSNR between two screenshots (dB, 8-bit), for tools/shot_maze.mjs.   maze_compare.py A.png B.png [--flip]
--flip mirrors B left to right first. Prints one JSON line: psnr (null = identical), mean of A, share of A that is pure black."""
import json
import sys

import numpy as np
from PIL import Image

a = np.asarray(Image.open(sys.argv[1]).convert("RGB"), np.float64)
b = np.asarray(Image.open(sys.argv[2]).convert("RGB"), np.float64)
if "--flip" in sys.argv:
    b = b[:, ::-1]
mse = float(((a - b) ** 2).mean())
print(json.dumps({"psnr": None if mse == 0 else round(10 * np.log10(65025 / mse), 2), "mean": round(float(a.mean()), 2), "black": round(float((a.sum(2) == 0).mean()), 4)}))
