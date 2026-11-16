# PINS_SEG - UperNet-ConvNeXt-base (ADE20K) as a LABELS-ONLY segmenter for X30

Written 2026-11-15 16:55 EST by the X30 phase-1 builder. Purpose: say WHICH pixels of a training photo are "ceiling" (and wall / floor, for pictures to look at).
Nothing it outputs is pixel content: only a label per pixel. It sees training photos only. It is a learned prior (ADE20K, 150 classes) and is named as such wherever its output is used.

## 1. Model
- Hub id `openmmlab/upernet-convnext-base`, revision **13a9c410ff779f25236a8d24802d2742e4694e9c**, not gated, no token used (`token=False`, `HF_TOKEN` unset, `HF_HUB_DISABLE_TELEMETRY=1`).
- Licence line: model card front matter `license: mit` (read on the hub's raw README on 2026-11-15 16:39 EST by the lead, recorded in `docs/research/LOG.md` "## X30"; not re-read here).
- Three files only (`allow_patterns`), all safetensors / json; `pytorch_model.bin` (a pickle) was NOT downloaded and is never loaded (`use_safetensors=True`):

| file | bytes | sha256 |
|---|---|---|
| `model.safetensors` | 488,514,240 | f6df328bee3434ec3ed0ea14dc2288290e641173423c05682f2b923f9f2bb8cb |
| `config.json` | 8,758 | e08957c1ce488bf54771f7f96aff15cf96bd42aee27b888034c4cbc5817c61aa |
| `preprocessor_config.json` | 372 | 6073ac6a37530ed2a19443d6a748f5579887b3ae48f6730073954b0b38cf3fd6 |

(`runs/investigate/26-ceiling-pixels/known/model_files.json`; recomputed after the download.) Cache: `third_party/cache/hf/hub/models--openmmlab--upernet-convnext-base/` (466 MB; git-ignored).
Label table: the model's own `config.id2label`, 150 labels; `5 = ceiling`, `0 = wall`, `3 = floor` (checked by name, not assumed).
Preprocessing is the model's own `AutoImageProcessor` (SegformerImageProcessor: resize to 512 x 512, ImageNet mean / std); logits are resized bilinearly to 957 x 537 (half the photo) before the argmax.

## 2. Environment `third_party/envs/seg` (git-ignored; its own; `.venv` untouched)
Python 3.11.15 (`/usr/bin/python3.11`, the same as `.venv`), torch 2.14.1+cu130, torchvision 0.29.1+cu130 (the same versions `.venv` has; wheels from the project's uv cache / the cu130 index),
transformers **5.23.0**, safetensors 0.8.0, huggingface-hub 2.4.0, tokenizers 0.23.3, pillow 13.0.0, numpy 2.4.6. Full freeze (59 lines): `runs/investigate/26-ceiling-pixels/known/requirements.seg.lock.txt`
(sha256 742bd599584514ab0bb835efd5ca3a9fe2716424058538f2a6e9c6f7fdbfd735). `from transformers import UperNetForSemanticSegmentation, AutoImageProcessor` imports and loads the weights.
Commands (every cache inside the project; `runs/investigate/26-ceiling-pixels/env.sh` sets them):
```
. runs/investigate/26-ceiling-pixels/env.sh     # HF_HOME UV_CACHE_DIR PIP_CACHE_DIR XDG_CACHE_HOME TORCH_HOME TMPDIR -> third_party/cache/...; no token; telemetry off
uv venv --python /usr/bin/python3.11 third_party/envs/seg
uv pip install --python third_party/envs/seg/bin/python torch==2.14.1+cu130 torchvision==0.29.1+cu130 --index-url https://download.pytorch.org/whl/cu130
uv pip install --python third_party/envs/seg/bin/python transformers safetensors huggingface_hub pillow numpy
third_party/envs/seg/bin/python -I runs/investigate/26-ceiling-pixels/scripts/fetch_model.py     # snapshot_download(revision=..., allow_patterns=[3 files], token=False)
```
After the download everything runs with `HF_HUB_OFFLINE=1`. Installed size 5.5 GB. Network use: PyPI / the PyTorch wheel index for packages, the Hugging Face hub for the three files. Nothing local was sent anywhere.

## 3. Use
Run once over the 1,200 showcase training photos (`runs/make/owner_room4/prepared_full/lists/train_all3.txt`) as one queue job; the 8-bit label maps are `runs/investigate/26-ceiling-pixels/masks/showcase/<photo stem>.png`.
The segmenter is never run on a test photo.
