#!/usr/bin/env bash
# Run the conda-forge COLMAP (CUDA 12.9 build) installed under third_party/conda-colmap.
P="$(cd "$(dirname "$0")/.." && pwd)/third_party/conda-colmap"
export PATH="$P/bin:$PATH" LD_LIBRARY_PATH="$P/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$P/bin/colmap" "$@"
