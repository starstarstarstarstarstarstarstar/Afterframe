# PINS_MAPANYTHING - the separate environment for candidate A3m (step 60)

Repository: `https://github.com/facebookresearch/map-anything`, ONE `git clone` on 2026-11-11 into `third_party/map-anything`,
commit **3d10cf7a3016fc0f9bb13a071ee66c47b10be0d9** (commit date Fri Aug 7 15:34:31 2026 -0400), package `mapanything` 1.1.4. No later pull.
Environment: `third_party/envs/mapanything` (git-ignored). `.venv` and `.venv-da3` were not touched (no file in either is newer than the step start).
Every cache is inside the project: `third_party/cache/{uv,hf,torch,xdg,tmp,pip}`.

## Install lines (exact; PyPI and download.pytorch.org only)
```
export AF=/home/star/Projects/Afterframe UV_CACHE_DIR=$AF/third_party/cache/uv HF_HOME=$AF/third_party/cache/hf TORCH_HOME=$AF/third_party/cache/torch
export XDG_CACHE_HOME=$AF/third_party/cache/xdg TMPDIR=$AF/third_party/cache/tmp PIP_CACHE_DIR=$AF/third_party/cache/pip HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1; unset HF_TOKEN
git clone https://github.com/facebookresearch/map-anything third_party/map-anything
uv venv --python 3.11 third_party/envs/mapanything
uv pip install --python third_party/envs/mapanything/bin/python torch torchvision --index-url https://download.pytorch.org/whl/cu130   # torch 2.14.1+cu130
uv pip install --python third_party/envs/mapanything/bin/python -e third_party/map-anything                                       # base dependencies only, no extras
```
Python 3.11.15, torch 2.14.1+cu130, torchvision 0.29.1+cu130, numpy 2.4.6, uniception 0.1.7 (PyPI), rerun-sdk 0.24.1, opencv-python-headless 4.10.0.84.
Dependencies given as a git URL: NONE in the base list. All of them sit in extras that were NOT installed: colmap (lightglue), anycalib, dust3r (croco, dust3r),
mast3r, must3r, pi3, pow3r, vggt-omega, depth-anything-3, rmvd, gradio, data, dev, radio. Build hooks: none (plain setuptools `setup()`; `pyproject.toml`
build-backend setuptools.build_meta). Full freeze: `uv pip freeze` of the environment, 99 lines, saved at `runs/a3m/freeze.txt`.

## Checkpoint (Apache-2.0 card; anonymous download by `huggingface_hub.snapshot_download`, allow_patterns config.json + model.safetensors)
| file | bytes | sha256 |
|---|---|---|
| facebook/map-anything-apache config.json | 5776 | 65701d09d99ed37a21d295f0d138978b3d584ab3bccdbcb4a2853da212b676c5 |
| facebook/map-anything-apache model.safetensors | 4914062480 | fa06c0fdccefc5048e072c85935d5789b1e36b307f3859033c17f9dcb9fd5201 |
Snapshot revision 00f9c245bbcb60522d1ed7f9e9d88462c6e3f38a. NOT downloaded, not to be: `facebook/map-anything` (CC-BY-NC), the `-v1` variants.

## Code fetched at run time by the package, not by us (UNREQUESTED; recorded)
The model constructor (`uniception/models/encoders/dinov2.py:88-95`) calls `torch.hub.load('facebookresearch/dinov2', 'dinov2_vitg14', pretrained=False)`.
On the first queued job this downloaded the repository ZIP of `github.com/facebookresearch/dinov2` at branch `main` (no commit pin) into
`third_party/cache/torch/hub/facebookresearch_dinov2_main` (228 files, 4.6 MB; sha256 over the sorted per-file sha256 sums
1a57f7eb55acfe05cde347ae71bae290dc9e08c1e5db883c10da1b523eea8246). It is Python source that was imported and run. No weights came from it
(`pretrained=False`; the weights are the MapAnything checkpoint's). Later runs use this cache (no re-download).
