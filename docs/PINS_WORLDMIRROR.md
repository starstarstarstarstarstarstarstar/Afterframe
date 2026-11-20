# PINS_WORLDMIRROR - the separate environment for X45 (WorldMirror 2.0, the reconstruction model of Tencent HY-World 2.0)

Repository: `https://github.com/Tencent-Hunyuan/HY-World-2.0`, ONE `git clone` on 2026-11-20 into `third_party/HY-World-2.0` (674 MB),
commit **df9988efb87bfc0f4947eb3889411cf957478b06** (commit date 13 Aug 2026 00:15:11 +0800). No later pull. Its submodule (recastnavigation,
for the generation half) was NOT fetched. Only `hyworld2/worldrecon/hyworldmirror/models/**` is imported; the generation half, the panorama
models, the pipeline class, its savers, sky masks and video code are not.
Environment: `third_party/envs/worldmirror` (git-ignored, 5.6 GB). `.venv` and the other environments were not touched. Caches inside the project
(`third_party/cache/{uv,hf,torch,xdg,tmp,pip}`).

## Licence (read before the download; the owner stated on 2026-11-20 that they are in the United States)
`License.txt` (16,858 bytes, sha256 26a9f951..., the same file in the repository and on the model host): "TENCENT HY-WORLD 2.0 COMMUNITY LICENSE
AGREEMENT". Lines that bind this project:
- "THIS LICENSE AGREEMENT DOES NOT APPLY IN THE EUROPEAN UNION, UNITED KINGDOM AND SOUTH KOREA AND IS EXPRESSLY LIMITED TO THE TERRITORY";
  "Territory" = "the worldwide territory, excluding the territory of the European Union, United Kingdom and South Korea".
- "You must not use the Tencent HY-WORLD 2.0 Works or any Output or results of the Tencent HY-WORLD 2.0 Works to improve any other AI model".
  **Open question, not settled here:** whether training this project's splat model on WorldMirror's depth counts as that. Until it is, the
  model's output is a MEASUREMENT here (floor, planes, readings), not a training input of anything that ships.
- "You must not use, reproduce, modify, distribute, or display the ... Works, Output or results ... outside the Territory."
- A product or service built on it must name the model's origin to its users (section 3 e); above 1 million monthly users a separate licence.
Model host tag: `license:other`, not gated. NOT a commercial-clean entrant: comparator and measuring instrument only until the owner decides.

## Install lines (exact; PyPI and download.pytorch.org only)
```
AF=/home/star/Projects/Afterframe
export UV_CACHE_DIR=$AF/third_party/cache/uv HF_HOME=$AF/third_party/cache/hf TORCH_HOME=$AF/third_party/cache/torch XDG_CACHE_HOME=$AF/third_party/cache/xdg
export TMPDIR=$AF/third_party/cache/tmp PIP_CACHE_DIR=$AF/third_party/cache/pip HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1; unset HF_TOKEN HUGGING_FACE_HUB_TOKEN
git clone https://github.com/Tencent-Hunyuan/HY-World-2.0 third_party/HY-World-2.0
uv venv --python 3.11 third_party/envs/worldmirror
uv pip install --python third_party/envs/worldmirror/bin/python torch torchvision --index-url https://download.pytorch.org/whl/cu130
uv pip install --python third_party/envs/worldmirror/bin/python "gsplat==1.5.3" einops safetensors huggingface_hub omegaconf "numpy<2.5" pillow opencv-python-headless packaging setuptools
```
torch 2.14.1+cu130, torchvision 0.29.1+cu130, numpy 2.4.6, gsplat 1.5.3, einops 0.8.2, safetensors 0.8.0, huggingface-hub 2.4.0, pillow 13.0.0.
Full freeze (56 lines): `runs/investigate/35-worldmirror/setup/freeze.txt`. No dependency given as a git URL; nothing built from a clone.
**Not the repository's recipe** (its `requirements.txt` pins torch 2.7.1 and 40 packages for the generation half; `requirements_git.txt` builds
five repositories from source): none of that was installed.

## Checkpoint (anonymous `huggingface_hub.snapshot_download`, `allow_patterns` = `HY-WorldMirror-2.0/*`, `License.txt`; 37 s)
`tencent/HY-World-2.0`, revision **d78a16c91c7a56488894a1c8de4f5c7cc28aa8b0**.
| file | bytes | sha256 |
|---|---|---|
| HY-WorldMirror-2.0/model.safetensors | 5,053,553,272 | 9fff06539d3d9e85338d7de1ffb5afffb7739fa5bf4d62b4b7c319b5ecdde54f (= the host's listed value; checked at every load) |
| HY-WorldMirror-2.0/config.json | 842 | 5e40150577ef7d38e24d8d079a7126568a0ec9816dbfc61ebc99c67faf430ed9 |
NOT downloaded, not to be without a new note: the other 76 files of that model repository (panorama and world-generation models).
Load report: 0 unexpected keys; 48 missing keys, ALL `...rope.periods` (buffers the constructor computes); 1,263,337,068 parameters with every
head, 1,197,710,905 with the point and splat heads removed (the X45 runs).

## Deviations from the repository, with their checks
1. `models/layers/attention.py` imports `flash_attn` with no fallback. A stand-in with the same call sits at
   `runs/investigate/35-worldmirror/shim/flash_attn/` (through `torch.nn.functional.scaled_dot_product_attention`). Check K1: equal to explicit
   softmax attention to 1e-15 on random input; the control (attention without the 1 / sqrt(dim) scale) differs by 4.4. Every load asserts that
   the stand-in, not a real package, is the one in use.
2. The model is called directly (`WorldMirror(**config)(views=..., cond_flags=..., is_inference=True)` under bf16 autocast), not through
   `WorldMirrorPipeline`: no ONNX sky-mask download, no video code, no savers. The pose step of `_run_inference` (poses relative to the first
   view) is repeated as written; photos resized to 518 x 294 with PIL bicubic as `prepare_images_to_tensor` does.

## Code fetched at run time
None. Every job runs with `HF_HUB_OFFLINE=1` and a socket guard that counts attempts: 0 connects, 0 name lookups in every X45 job.

## Measured on this machine (RTX 4090, 24 GB)
115 photos at 518 x 294, point and splat heads off: 8.4 to 9.8 s, peak 12,118 MiB; load 15 s. 115 photos at 952 x 532: out of memory
(21.1 GB in use when it failed). Two runs of the same chunk: identical depth (0.0 difference).
