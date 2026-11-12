# PINS_ANYSPLAT - the separate environment for candidate A4 (AnySplat, step 61)

Repository: `https://github.com/InternRobotics/AnySplat`, ONE `git clone` on 2026-11-11 into `third_party/anysplat`, commit
**5f5e208a7dd57d52e43ea0d553a95eab526e8775** (commit date Mon Dec 22 14:12:51 2025 +0800). No later pull. Code licence: MIT (`LICENSE:1`).
No other repository was cloned (no git-URL dependency is installed; see the list in docs/A4.md, D2).
Environment: `third_party/envs/anysplat` (git-ignored; Python 3.11.15, torch 2.14.1+cu130, torchvision 0.29.1+cu130, numpy 2.4.6, gsplat 1.5.3).
`.venv`, `.venv-da3`, `third_party/envs/mapanything` were not touched: `uv pip freeze` sha256 sums before / after in `runs/a4/k8_before/` and `runs/a4/k8_after/`.
Every cache is inside the project: `third_party/cache/{uv,hf,torch,xdg,tmp,pip,torch_extensions}` (`runs/a4/env.sh`).

## Install lines (exact; PyPI and download.pytorch.org only). The clone has no setup.py / pyproject.toml: it is imported from its folder.
```
. runs/a4/env.sh        # exports the cache variables above, HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1, unsets HF_TOKEN
git clone https://github.com/InternRobotics/AnySplat third_party/anysplat
uv venv --python 3.11 third_party/envs/anysplat
uv pip install --python third_party/envs/anysplat/bin/python torch torchvision --index-url https://download.pytorch.org/whl/cu130
uv pip install --python third_party/envs/anysplat/bin/python numpy einops jaxtyping omegaconf huggingface_hub safetensors plyfile scipy pillow opencv-python-headless gsplat==1.5.3 setuptools packaging ninja
uv pip install --python third_party/envs/anysplat/bin/python dacite e3nn timm matplotlib colorspacious scikit-image imageio tabulate colorama beartype hydra-core
uv pip install --python third_party/envs/anysplat/bin/python lightning     # imported by src/model/model_wrapper.py (pulled in by the model package's import chain)
```
NOT installed (the authors' `requirements.txt` pins them): `numpy==1.25.0`, `xformers==0.0.24`, `torch_scatter==2.1.2`, `moviepy==1.0.3`, `scikit-video`, `wandb`,
`open3d`, `gradio`, `git+https://github.com/facebookresearch/pytorch3d.git` (loss code only), the gsplat 1.4.0 / cu121 / cp310 wheel URL. `xformers`, `torch_scatter` and `skvideo`
are replaced inside `ff_anysplat.py` by small stand-ins (attention = torch SDPA, scatter on dim 0 = index_add_ / scatter_reduce_); no file of the clone or of a package is edited, no patch file exists.
Full freeze of the environment (93 lines): `runs/a4/freeze_anysplat.txt`.

## Checkpoint (MIT card; anonymous download by `huggingface_hub.snapshot_download`, revision pinned)
Revision `d2e8c343672646041ad4ea518184968f94362f01` of `lhjiang/anysplat` (tags: safetensors, image-to-3d, arxiv:2505.23716, license:mit; not gated).
| file | bytes | sha256 |
|---|---|---|
| config.json | 1675 | ba107adeec53fab595b9942f52d8ea1ec5891e2018efe100b66610c005b91095 |
| model.safetensors | 2944896024 | 1c4de2ba5a29c540b899af901bf02107395b5f0617655d347e262f814b4c0c7c |
| README.md (card) | 2447 | ab0aa5fff75632749e142417dedf13d4cc22b7831790adb891dacaa1eab46517 |
| LICENSE | 1084 | 47eea7b4b6404bdb0b281d33ba1d4cb31d1a869b4fcdcf0d14c353342b2accc3 |
The file holds 1405 tensors: `encoder.aggregator` 1210, `encoder.camera_head` 69, `encoder.gaussian_param_head` 64, `encoder.depth_head` 62. Loaded with `strict=True`: "All keys matched".
NOT downloaded, not to be: `facebook/VGGT-1B` (the package asks for it at `src/model/encoder/anysplat.py:133`; its tensors are already inside the AnySplat file; non-commercial card per docs/LANDSCAPE.md, card not re-read).

K8 (other environments untouched): `uv pip freeze` sha256 after: `.venv` 66cdbeda… (same as before), `.venv-da3` eddce0fa… (step 60's value), mapanything 4517963f… (the "before" file holds c035b545…, taken in another form: unreconciled). No file in the three environments is newer than the step start. See `runs/a4/k8_after/`.
