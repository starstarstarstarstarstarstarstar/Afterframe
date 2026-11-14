# PINS_DIFIX - Difix3D+ (NVIDIA) as a RESEARCH-ONLY comparator: what was installed, under which terms

Purpose: look at what a single-step diffusion repair model makes of ONE broken off-path view ("the couch view"). Pictures for a human to look at.
Sections 1 to 9: nothing is scored. **Section 10 (added 2026-11-13 17:45) scores it against real held-out photos.** Nothing from this model enters the pipeline, the viewer, a bundle or any shipped artefact.
**Use is non-commercial research / evaluation only, which is all the licences below allow; that is acceptable here because this comparator will never ship.**

## 1. Licence terms (read 2026-11-13, BEFORE any weight file was downloaded)

### 1a. Code: `third_party/difix3d/LICENSE.txt` (75 lines; sha256 b6207945851e878c5ce4aec6352f61f4741f724674d090b070cf0d468de54fa8)
- `LICENSE.txt:1` : "NVIDIA License"
- `LICENSE.txt:12` : "2.1 Copyright Grant. Subject to the terms and conditions of this license, each Licensor grants to you a perpetual, worldwide, non-exclusive, royalty-free, copyright license to use, reproduce, prepare derivative works of, publicly display, publicly perform, sublicense and distribute its Work and any resulting derivative works in any form."
- `LICENSE.txt:16` : "3.1 Redistribution. You may reproduce or distribute the Work only if (a) you do so under this license, (b) you include a complete copy of this license with your distribution, and (c) you retain without modification any copyright, patent, trademark, or attribution notices that are present in the Work."
- `LICENSE.txt:20` : "3.3 Use Limitation. The Work and any derivative works thereof only may be used or intended for use non-commercially. Notwithstanding the foregoing, NVIDIA Corporation and its affiliates may use the Work and any derivative works commercially. As used herein, “non-commercially” means for research or evaluation purposes only."
- `LICENSE.txt:37` : "STABILITY AI COMMUNITY LICENSE AGREEMENT" (the same file carries this second licence, lines 37 to 75, because Difix is a fine-tune of `stabilityai/sd-turbo`)
- `LICENSE.txt:49` : "Subject to the terms of this Agreement, Stability AI grants You a non-exclusive, worldwide, non-transferable, non-sublicensable, revocable and royalty-free limited license under Stability AI’s intellectual property or other rights owned by Stability AI embodied in the Stability AI Materials to use, reproduce, distribute, and create Derivative Works of, and make modifications to, the Stability AI Materials for any Research or Non-Commercial Purpose."
- `LICENSE.txt:49` : "“Non-Commercial Purpose” means any purpose other than a Research Purpose that is not primarily intended for commercial advantage or monetary compensation to You or others, such as personal use (i.e., hobbyist) or evaluation and testing."
- `LICENSE.txt:55` : "Furthermore, You will not use the Stability AI Materials or Derivative Works, or any output or results of the Stability AI Materials or Derivative Works, to create or improve any foundational generative AI model (excluding the Models or Derivative Works)."
- `README.md:230` : "The use of the model and code is governed by the NVIDIA License. See [LICENSE.txt](LICENSE.txt) for details."
- `README.md:231` : "Additional Information:  [LICENSE.md · stabilityai/sd-turbo at main](https://huggingface.co/stabilityai/sd-turbo/blob/main/LICENSE.md)"

### 1b. Weights: Hugging Face `nvidia/difix` and `nvidia/difix_ref`
Read from `https://huggingface.co/api/models/nvidia/<name>` and `https://huggingface.co/nvidia/<name>/resolve/<revision>/<file>` (anonymous, no token).
Both: `gated: False`, `private: False`; tags `diffusers, safetensors, en, dataset:DL3DV/DL3DV-10K-Sample, arxiv:2503.01774, diffusers:DifixPipeline, region:us`
(**no `license:` tag and no licence field in the card's front matter**: the terms are in the card text and in the `LICENSE.txt` each repository ships).

| | `nvidia/difix` | `nvidia/difix_ref` |
|---|---|---|
| revision read (and later downloaded) | `2b0c6fb5797c26b01154dfdeb19d36e5e2eaf388` | `d4830559772a5795c9d136302c5b197d6418d3fb` |
| card `README.md` sha256 | 25df2779413f6e587352a874e241e93285f9c85ed33d13f0fd2d615b1b7249a0 | 7d705c2e7cbfecc4969a373ca3481a1752b89a934388c61a64720f78f0389dd9 |
| `LICENSE.txt` sha256 (15,848 bytes) | e2f578631a7d4b5aff03be4489b5defbd6536c8878024720c8261a3b0eea6c1a | the same |
| `NOTICE` sha256 | 9fb1c3887e21c02407a5aa5f995f3a522aab46c05aee7f8a1aa0f3cdc13f5962 | the same |

- Card `nvidia/difix` `README.md:29` (URL `https://huggingface.co/nvidia/difix/blob/2b0c6fb5797c26b01154dfdeb19d36e5e2eaf388/README.md`) and card `nvidia/difix_ref` `README.md:25`
  (URL `https://huggingface.co/nvidia/difix_ref/blob/d4830559772a5795c9d136302c5b197d6418d3fb/README.md`): "**This model is ready for research and development/non-commercial use only.**"
- Card `nvidia/difix` `README.md:38`, card `nvidia/difix_ref` `README.md:34`: "The use of the model and code is governed by the NVIDIA License.  Additional Information:  [LICENSE.md · stabilityai/sd-turbo at main](https://huggingface.co/stabilityai/sd-turbo/blob/main/LICENSE.md)"
- Card `nvidia/difix` `README.md:11`: "## 📣📣 The commercially available model (Fixer) is now released [here](https://huggingface.co/nvidia/Fixer) 📣📣" (Fixer was NOT looked at or downloaded.)
- Card `nvidia/difix` `README.md:163`: "**DiFix is a previous-generation model:** please use [Fixer](https://github.com/nv-tlabs/Fixer) for active development and support."
- `LICENSE.txt` in both weight repositories: the same 75 lines as the code repository's file; the only difference is six non-breaking spaces after the
  headings of 2.1, 3.1, 3.2, 3.4, 3.5, 3.6 (checked with `diff`). Section 3.3 is on line 20 there too, word for word as quoted in 1a.
- `NOTICE` (both, whole file): "This Stability AI Model is licensed under the Stability AI Community License, Copyright © Stability AI Ltd. All Rights Reserved"
- The linked `https://huggingface.co/stabilityai/sd-turbo/resolve/main/LICENSE.md` (57 lines, sha256 d6f6b1a4dce5c852bd6d7d9482d002baf0ccdb71e662250b73be9eec8764ee8d;
  `stabilityai/sd-turbo` is not gated) opens with "STABILITY AI COMMUNITY LICENSE AGREEMENT" / "Last Updated: July 5, 2024", the same agreement as `LICENSE.txt:37-39`.
  No file of `stabilityai/sd-turbo` other than this licence text was downloaded: the two NVIDIA repositories carry their own text encoder, tokenizer, scheduler, UNet and VAE.

### 1c. What the card says about resolution (it matters for how the model is run, section 5)
- Card `nvidia/difix` `README.md:61` and `:72`, card `nvidia/difix_ref` `README.md:57` and `:68`: "* Specific Resolution: [576px x 1024px]"
- Card `nvidia/difix` `README.md:82`: "**Note**: We are testing with FP32 Precision."

### 1d. Reading of the terms for this project
Allowed: download, run locally, look at the output, for research / evaluation. Not allowed: any commercial use of the code, the weights or derivative works
(NVIDIA License 3.3); using outputs to create or improve a foundational generative model (Stability licence, `LICENSE.txt:55`).
Consequence: Difix output must not be baked into a scene bundle or fed back into training of anything that ships. It is a look-only comparator.

**Addendum, 2026-11-14 (owner instruction, verbatim: "add a guess layer and point out where its ai gen").** The owner asked for a labelled
guess layer built from Difix repairs (run `.pq/pq-20261114-guess/`). Reading of the same terms for that use (the orchestrator's reading,
not legal advice): a splat model fine-tuned on Difix output is a derivative work under NVIDIA License 3.3, so it may be used "for research
or evaluation purposes" only. What this project does with it, and no more: a SEPARATE guess bundle (`runs/guess/owner_room4/...`,
`scene.json` with `kind: "guess"`, label "plausible, unverified" and a licence line in its provenance), opened locally by the owner to
evaluate the approach, with every AI-changed pixel marked in the viewer. It is never distributed, never deployed, never used commercially,
and never part of the faithful bundle, the faithful scores or anything that ships. A guess layer in a shipped product needs a repair
model whose licence allows that. The sentence above stays true for the faithful bundle and for everything that ships.

## 2. Code
Repository `https://github.com/nv-tlabs/Difix3D`, ONE `git clone` on 2026-11-13 into `third_party/difix3d` (git-ignored), commit
**c76edc595586e16732c91ddee82f3a6d83a8a9cc** (2025-06-27T21:30:47-04:00, "fix: resize after difix"; 4 commits in the history). No later pull, no file of the clone edited
(`git -C third_party/difix3d status --short` is empty; the `src/__pycache__` my runs wrote there was removed).
Nothing of the clone is installed as a package: three files are imported from `third_party/difix3d/src/` by path
(`pipeline_difix.py`, `mv_unet.py`, `model.py`). `examples/` (nerfstudio, gsplat trainers), `train_difix.py`, `inference_difix.py` were not run.
`inference_difix.py` needs a `model.pkl` checkpoint (pickle, `torch.load`) that is not in the two weight repositories; it was not used.

## 3. Environment: `third_party/envs/difix` (git-ignored; its own, nothing else touched)
Python 3.11.15 (`/usr/bin/python3.11`, no Python was downloaded), torch 2.14.1+cu130, torchvision 0.29.1+cu130, numpy 2.4.6,
diffusers 0.25.1, transformers 4.38.0, peft 0.9.0, huggingface-hub 0.25.1, tokenizers 0.15.2, safetensors 0.8.0, accelerate 1.15.0, einops 0.8.2, pillow 13.0.0.
Full freeze (53 lines): `docs/requirements.difix.lock.txt` (sha256 8b2506a73c2a3abb731bba4b69a9c28335a79935ebe940625d449e21cdbb628f).
```
. runs/make/owner_tools/difix_env.sh     # HF_HOME, TORCH_HOME, UV_CACHE_DIR, PIP_CACHE_DIR, XDG_CACHE_HOME, TMPDIR -> third_party/cache/...; no token; telemetry off
git clone https://github.com/nv-tlabs/Difix3D third_party/difix3d
uv venv --python /usr/bin/python3.11 third_party/envs/difix
uv pip install --python third_party/envs/difix/bin/python torch torchvision --index-url https://download.pytorch.org/whl/cu130    # came from the project's uv cache
uv pip install --python third_party/envs/difix/bin/python diffusers==0.25.1 transformers==4.38.0 peft==0.9.0 huggingface-hub==0.25.1 einops
```
The four `==` pins are the repository's own (`requirements.txt`). torch / torchvision are unpinned there; the cu130 build the other project environments use was taken.
NOT installed, although `requirements.txt` lists them: `xformers` (its use is commented out at `src/model.py:180`; attention runs on torch's built-in kernel),
`wandb`, `torchmetrics`, `lpips`, `imageio[ffmpeg]` (training, metrics and video writing only).
Other environments untouched: `uv pip freeze` sha256 of `.venv` before and after = 66cdbeda3897435cee4a7436178d5a79d8c9124a3a7d9900a4851ccb9975a957;
no file in `.venv`, `third_party/envs/{anysplat,mapanything,heif}` is newer than the clone. Nothing under `~/.cache/{huggingface,torch,uv,pip}` or `~/.local/share/uv` changed.
Side effect inside the project: the first import of transformers / diffusers 0.25.1 wrote two one-byte marker files,
`third_party/cache/hf/hub/version.txt` and `version_diffusers_cache.txt` ("cache migrated"); the existing model folders there were not modified.

## 4. Weights (anonymous `huggingface_hub.snapshot_download`, revisions pinned; `runs/make/owner_tools/difix_fetch.py`)
Location: `third_party/cache/hf/hub/models--nvidia--difix` and `models--nvidia--difix_ref`. Downloaded 2026-11-13, 92 s + 46 s.
Total **10,331,439,933 bytes** (10.33 GB): `nvidia/difix` 17 files 5,165,685,412 bytes; `nvidia/difix_ref` 18 files 5,165,754,521 bytes.
All weight files are safetensors (no pickle). sha256 recomputed after the download and equal to the values the Hub listed beforehand (`runs/make/owner_compare/_difix/fetch.json`):

| repository @ revision | file | bytes | sha256 |
|---|---|---|---|
| `nvidia/difix` @ `2b0c6fb5797c26b01154dfdeb19d36e5e2eaf388` | `text_encoder/model.safetensors` | 1,361,596,304 | 67e013543d4fac905c882e2993d86a2d454ee69dc9e8f37c0c23d33a48959d15 |
| | `unet/diffusion_pytorch_model.safetensors` | 3,463,726,504 | 3815819b0009d16b5f7538ecbf2dd0ac4a6b07a238ab82d869465c347864bb70 |
| | `vae/diffusion_pytorch_model.safetensors` | 338,717,612 | 20a5e872469d801876e448ec1d499b1e99cc666497a6aa133ed22c9e0a7a1a25 |
| | `vae/autoencoder_kl.py` (code, NOT executed) | 24,456 | a0c16e2fe489d0386b04274b25e6cec212f37264283f8ce1c042270d27250edf |
| `nvidia/difix_ref` @ `d4830559772a5795c9d136302c5b197d6418d3fb` | `text_encoder/model.safetensors` | 1,361,596,304 | 67e013543d4fac905c882e2993d86a2d454ee69dc9e8f37c0c23d33a48959d15 |
| | `unet/diffusion_pytorch_model.safetensors` | 3,463,726,504 | cf723d40f29c6915b6ac2aac3c1dab4fe685afe35a41e725ad63a34124c0ec46 |
| | `vae/diffusion_pytorch_model.safetensors` | 338,717,612 | d3aa93824c839302d1103d72b0ea933df65206945b0e93140328562fffa6cf65 |
| | `vae/autoencoder_kl.py` (code, NOT executed) | 24,456 | a0c16e2fe489d0386b04274b25e6cec212f37264283f8ce1c042270d27250edf |
| | `unet/unet_2d_condition.py` (code, NOT executed) | 69,247 | d2acb23ac4d0bd164311b6622006c7184cf5e3469086cb255cfa8b32e6a184b5 |

The small files that were read before the download (cards, licence files, configs, the two code files, the Hub's file lists) are kept in `third_party/cache/tmp/difix_meta/`.

## 5. Remote code: what `trust_remote_code=True` would pull, and what was done instead
The README's call is `DifixPipeline.from_pretrained("nvidia/difix", trust_remote_code=True)`. With diffusers 0.25.1 that flag is needed because each
`model_index.json` names a component class that lives in a `.py` file INSIDE the weight repository, which diffusers would copy to
`$HF_HOME/modules/diffusers_modules/` and import:
- `vae: ["autoencoder_kl", "AutoencoderKL"]` -> `vae/autoencoder_kl.py` (both repositories, same file). Read in full before any run. It is diffusers 0.25.1's own
  `models/autoencoders/autoencoder_kl.py` (`diff` against the installed package) plus: two forward functions that pass encoder activations to the decoder,
  four 1x1 "skip" convolutions, three config fields (`lora_rank`, `gamma`, `ignore_skip`) and a LoRA adapter on the decoder. No network, file, subprocess or `eval` call.
  The two forward functions are character-for-character the ones in the clone's `src/model.py:24-64`.
- `unet: ["unet_2d_condition", "UNet2DConditionModel"]` -> `unet/unet_2d_condition.py` (`nvidia/difix_ref` only). **Byte-identical to the clone's `src/mv_unet.py`**
  (sha256 d2acb23a… both). It is diffusers 0.25.1's `unet_2d_condition.py` plus a replacement `BasicTransformerBlock.forward` in which self-attention runs over the
  tokens of TWO pictures at once (input + reference; `num_views = 2` is hard-coded). The replacement is installed process-wide on import.
- The pipeline class itself is NOT remote: neither repository holds a pipeline file; `DifixPipeline` comes from the clone (`src/pipeline_difix.py`).

**What was done: `trust_remote_code` was not used and no code file from Hugging Face was imported or executed** (`third_party/cache/hf/modules` does not exist).
`runs/make/owner_tools/difix_run.py` builds the same pipeline from the clone's classes and the downloaded weights as plain data:
- `DifixPipeline(...)` from `third_party/difix3d/src/pipeline_difix.py`; tokenizer, text encoder (`transformers` `CLIPTokenizer`, `CLIPTextModel`) and scheduler (`DDPMScheduler`) from the snapshot folders.
- UNet: stock `diffusers.UNet2DConditionModel` (no reference) or `mv_unet.UNet2DConditionModel` from the clone (reference), `from_pretrained(<snapshot>, subfolder="unet")`;
  the loader's report must show no missing / unexpected / mismatched keys (asserted).
- VAE: stock `diffusers.AutoencoderKL` from `vae/config.json` + the clone's two forward functions + the skip convolutions and LoRA adapter set up as `src/model.py:127-131` and `:161-175`
  do it (43 decoder modules get the adapter), then `load_state_dict(<vae safetensors>, strict=True)`: all 338 tensors matched, none missing, none left over.
- Runs are offline (`HF_HUB_OFFLINE=1`, local paths only). One process per model, because of the process-wide patch above.
The glue (about 20 lines) is mine; that it reproduces the authors' model is supported by the strict weight load and by the bundled example (section 7), not by a
comparison against a `trust_remote_code=True` run (none was made).

## 6. How it is run
`pipe("remove degradation", image=<PIL>, [ref_image=<PIL>,] num_inference_steps=1, timesteps=[199], guidance_scale=0.0, generator=<cpu generator, seed 0>)`, float32
(the card: "We are testing with FP32 Precision."). This is the README's call plus a fixed seed (the VAE draws one random sample; seed 0 against seed 1 differs by 0.006 to 0.012 of 255 on average).
**Resolution.** The README quickstart hands the picture over as it is, and so do the repository's own loops at this commit (`examples/gsplat/simple_trainer_difix3d.py:881-882`:
no size given, then `output_image.resize(image.size, Image.LANCZOS)`). The pipeline ignores `height` / `width` for the picture itself (`pipeline_difix.py:1016` calls `preprocess(image)` without them):
it runs at the picture's own size with each side rounded DOWN to a multiple of 8. The card, however, states "Specific Resolution: [576px x 1024px]", and `src/inference_difix.py:16-17` defaults to 576 x 1024.
- Main outputs (`runs/make/owner_compare/_difix/*.png`): **the model ran at 1280x720**, the inputs' own size (both sides are multiples of 8): no resize in, none back.
- Second set (`_difix/res576/`): input resized (LANCZOS) to **1024x576**, output resized back (LANCZOS) to 1280x720. The two resizes alone change the control picture by 0.26 of 255 on average.
- A reference photo (1914x1074) is resized (LANCZOS) to the size the input runs at, since the pipeline concatenates the two (`src/model.py:256` does the same). 1914:1074 against 1280:720 is a 0.24 % stretch.
**One deviation from the stock code path (reference model at 1280x720 only): `--decode-first-view-only`.** Stock, the decoder decodes TWO full-size pictures and the pipeline discards the second
(`pipeline_difix.py:1104-1122`); at 1280x720 that ran out of the memory this process allowed itself (error at 13.3 GiB in use with 14.2 GiB allowed, while other programs held part of the card).
With the flag the decoder gets the first picture's skip activations only. Checked on the bundled example (960x536) against the stock path: largest difference 2 of 255, mean 0.007, 0.7 % of values differ;
the stock path against itself: 0. The `res576` set and the bundled example ran on the stock path.

## 7. Known answer (before any of our pictures): the repository's bundled example
`assets/example_input.png` (960x540) with `assets/example_ref.png` -> `runs/make/owner_compare/_difix/example_out.png` (reference model), and without the reference -> `example_out_noref.png`.
Both LOOKED AT: the same shop table of pumpkins as the input, same layout, the smeared left third and top right replaced by sharp content; with the reference the left-hand felt pumpkins look like the ones in the reference photo.
The repository ships NO expected output picture for this example (`assets/` holds `demo.gif` of another scene, the input and the reference), so "how close to the authors' output" cannot be stated.

## 8. Measured on the RTX 4090 (float32, `torch.cuda.max_memory_allocated` / `max_memory_reserved`; logs in `runs/make/owner_compare/_difix/log_*.json`)
| model | ran at | seconds per picture (first / later) | peak GiB allocated / reserved |
|---|---|---|---|
| no reference | 1280x720 | 1.45 / 1.26 to 1.29 | 10.09 / 12.43 |
| reference, first-view decode | 1280x720 | 1.79 / 1.56 to 1.59 | 10.72 / 11.99 |
| reference, stock path | 1280x720 | out of memory under a 14.2 GiB allowance | - |
| no reference | 1024x576 | 0.95 / 0.74 to 0.75 | 8.20 / 9.75 |
| reference, stock path | 1024x576 | 1.49 / 1.26 to 1.30 | 11.55 / 14.54 |
| no reference (example) | 960x536 | 3.64 (first call of the session) | 7.78 / 8.64 |
| reference, stock path (example) | 960x536 | 1.11 | 10.70 / 13.32 |
Weights alone take 4.84 GiB on the card; loading takes 3 to 7 s per process. Every run was `nice -n 10`, started only with the project GPU queue empty, and capped itself at
(free memory at start - 2.5 GiB) with `torch.cuda.set_per_process_memory_fraction`, so the out-of-memory error above stayed inside this process.

## 9. Command lines (from the project root)
```
. runs/make/owner_tools/difix_env.sh
nice -n 10 $DIFIX_PY -I runs/make/owner_tools/difix_fetch.py
N=runs/make/owner_compare/_noise; O=runs/make/owner_compare/_difix; R=runs/make/owner_room4/prepared_full/images; A=third_party/difix3d/assets
# known answer
nice -n 10 $DIFIX_PY -I runs/make/owner_tools/difix_run.py --mode noref --log $O/log_example_noref.json --single $A/example_input.png $O/example_out_noref.png
nice -n 10 $DIFIX_PY -I runs/make/owner_tools/difix_run.py --mode ref   --log $O/log_example_ref.json   --pair $A/example_input.png $A/example_ref.png $O/example_out.png
# our pictures, 1280x720
nice -n 10 $DIFIX_PY -I runs/make/owner_tools/difix_run.py --mode noref --log $O/log_noref.json \
  --single $N/probe/direct_all.png $O/couch_view_noref.png --single $N/walk/stop5_model.png $O/stop5_noref.png --single $N/walk/stop0_model.png $O/stop0_noref.png
nice -n 10 $DIFIX_PY -I runs/make/owner_tools/difix_run.py --mode ref --decode-first-view-only --log $O/log_ref.json \
  --pair $N/probe/direct_all.png $R/frame_00605.jpg $O/couch_view_ref605.png  (... the same for ref515, ref622, and for stop5 / stop0: nine --pair in all)
# second seed on the control (--seed 1 -> $O/seed1/), the card's resolution (--size 1024x576 -> $O/res576/, stock decode path)
third_party/envs/difix/bin/python -I runs/make/owner_tools/difix_sheet.py     # sheet_couch.jpg, sheet_controls.jpg, res576/sheet_all.jpg, control.json
```

## 10. Scored against real held-out photos (2026-11-13, 16:42 to 17:40): closer or not closer to the truth than the plain 3D picture

**Question (the owner's):** on the two builds where a whole clip was left out, is the repainted view closer to the real photo than the plain 3D view?
**Builds:** `runs/make/owner_room4/leave4/model` (clip 4 left out) and `leave2/model` (clip 2 left out); 400 training photos and 200 held-out photos each.
**Everything under** `runs/make/owner_compare/_difix/holdout/` (2.2 GB): `manifest.json`, `jobs_*.tsv`, `scores.json` (every camera), `scores.txt` (the table), `sheets/*.jpg`, `log_*.json`.

### 10a. Protocol (written into `difix_holdout_score.py`'s header BEFORE the first score existed)
- Pictures: the model is drawn at the photo's own 1914 x 1074 (as the build's own test score was), then model picture and photo are reduced to 1280 x 720 with the same LANCZOS filter. All scores at 1280 x 720, 8 bit.
- OFF set: all 200 held-out cameras of a build. ON set: every 10th training camera (40). TRUTH-IN: every 5th held-out PHOTO (40) handed to the repair model in place of a render.
- Reference photo for `nvidia/difix_ref`: the nearest TRAINING photo by the project's frozen rule (`afterframe.eval.nulls.nearest_order`: axis angle in degrees + 60 x centre distance / scene extent).
  ON camera: the nearest OTHER training photo. A held-out photo is never a reference (asserted).
- Arms: `plain` | controls `blur` (sigma 2 px), `roundtrip576` (the two resizes alone) | null `nearest_photo` (the reference shown as the answer) | `difix_noref`, `difix_ref` at 1280 x 720 (primary) | the same two at the card's 1024 x 576.
- Measures: PSNR (torchmetrics) and LPIPS-VGG (lpips) through `afterframe.eval.metrics`, paired per camera against `plain`. Interval: block bootstrap, blocks of 20 consecutive held-out cameras, 10,000 resamples, seed 0.
- Verdict rule: CLOSER needs all four (PSNR interval above 0 | gain >= 0.5 dB | LPIPS interval not entirely against | ON set not more than 0.5 dB worse); FARTHER needs both intervals against; otherwise MIXED.
- Known answers: full-size held-out PSNR mean 17.6868 / 9.2410 dB = the builds' own `metrics.json` (17.6868 / 9.2410); a photo against itself 60 dB (cap), LPIPS 0; a flat picture 10 levels off 28.131 dB (exact 28.131).

### 10b. Results (from `scores.txt`; dPSNR plus = closer, dLPIPS minus = closer; brackets = 95 % interval; "closer" = cameras of 200 or 40)
| | clip 4 left out | clip 2 left out |
|---|---|---|
| plain 3D, held-out | 17.69 dB, LPIPS 0.464 | 9.24 dB, LPIPS 0.566 (mostly white fog: the other two clips barely filmed the living room) |
| `difix_noref` held-out | +0.36 dB [+0.18, +0.53], 173 closer; LPIPS -0.038 [-0.053, -0.025], 191 closer | +0.58 dB [+0.30, +0.94], 197; LPIPS -0.011 [-0.028, +0.005], 108 |
| `difix_ref` held-out | +0.22 dB [+0.05, +0.39], 142; LPIPS -0.048 [-0.058, -0.038], 200 | +0.73 dB [+0.48, +1.03], 200; LPIPS -0.035 [-0.049, -0.022], 188 |
| `difix_noref_576` / `difix_ref_576` | +0.33 / +0.22 dB; LPIPS -0.042 / -0.047 | +0.59 / +0.81 dB; LPIPS -0.012 / -0.033 |
| control `blur` | +0.05 dB [-0.02, +0.12]; LPIPS +0.035 (worse) | +0.01 dB; LPIPS +0.021 (worse) |
| null `nearest_photo` | -6.49 dB; LPIPS +0.166 | +4.26 dB [+2.39, +6.05]; after gain + offset -0.38 dB; LPIPS +0.016 |
| after gain + offset (`psnr_cc`), noref / ref | +0.71 / +0.28 dB | +0.37 / +0.26 dB |
| plain 3D, training cameras (ON) | 34.07 dB, LPIPS 0.180 | 33.85 dB, LPIPS 0.178 |
| `difix_noref` ON | -3.87 dB [-4.25, -3.55], 0 of 40 closer; LPIPS +0.036 (worse) | -3.84 dB [-4.26, -3.43], 1 of 40; LPIPS +0.045 (worse) |
| `difix_ref` ON | -1.94 dB [-2.35, -1.55], 2 of 40; LPIPS -0.025 (36 of 40 closer) | -1.60 dB [-1.98, -1.21], 5 of 40; LPIPS -0.028 (38 of 40) |
| TRUTH-IN: output against the photo it was given, noref / ref | 31.06 / 33.70 dB; LPIPS 0.184 / 0.106; changed 4.99 / 4.19 of 255 | 31.03 / 32.96 dB; LPIPS 0.174 / 0.102; changed 4.96 / 4.28 of 255 |
| verdict by the rule, all four Difix arms | MIXED (gain under 0.5 dB, and 1.9 to 3.9 dB worse on training cameras) | MIXED (1.6 to 3.8 dB worse on training cameras) |

Pixel classes picked by the plain picture's own error (biased by selection, read beside the blur row): GOOD pixels -5.29 / -5.89 dB (blur -1.68), BAD pixels +0.84 / +0.67 dB (blur +0.19) with clip 4 left out.
The repair model changes the held-out pictures by 8.3 to 12.9 of 255 on average.

### 10c. Pictures LOOKED AT (`sheets/`, cameras picked by list position or by score, never by eye)
Looked at: `leave4_spread_a.jpg`, `leave4_spread_b.jpg`, `leave4_extremes.jpg`, `leave4_controls.jpg`, `leave2_spread_a.jpg`. NOT looked at: `leave2_spread_b.jpg`, `leave2_extremes.jpg`, `leave2_controls.jpg`.
- Clip 4 left out: the repainted views are far cleaner and read as a room; the content is not more right. The wall clock is gone or reduced to dots in every repaint of the dining corner;
  with a reference photo the model pastes in things from that photo (racks, a door or window frame on the clock wall, extra clutter). Views that were already near right (24 dB) only lose a little haze.
- Clip 2 left out: plain is white fog; without a reference it stays fog; with a reference the model draws a white room of invented white tables and panels, nothing like the real couch, television and shelf.
- Controls: on training cameras and on real photos the repaint is hard to tell from the input at sheet size; the scores above say it moved them.
The pictures and the numbers agree: a large gain in how plausible it looks (LPIPS), a fraction of a dB in how right it is (PSNR), and a loss wherever the input was already good.

### 10d. What went differently from the plan
- `difix_ref_576` ran with `--decode-first-view-only` (section 6: largest difference 2 of 255, mean 0.007 on the bundled example). The stock two-picture decode ran out of memory at 17:23 because other
  programs on the machine had taken about 7.5 GiB of the card by then. The one picture the stock path had written was deleted and redone, so all 400 of that arm come from one code path.
- `difix_run.py` gained `--list FILE` and `--skip-existing` (job lists, resume); nothing else in it changed.
- Limits: one scene (the owner's room), two left-out clips, each a single continuous sweep; the reference photo is the nearest by camera pose (7.7 to 77.1 deg / 0.23 to 5.36 units away with clip 4 left out) and often shows other content,
  a rule that picks by shared content was not tried; the project's "observed pixels" mask was not applied (all pixels count).

### 10e. Command lines (from the project root; the whole chain is `runs/make/owner_tools/difix_holdout_job.sh`, resumable, run through `tools/gpuq.py`)
```
PYTHONPATH=$PWD .venv/bin/python runs/make/owner_tools/difix_holdout_prep.py  runs/make/owner_compare/_difix/holdout runs/make/owner_room4/leave4/model runs/make/owner_room4/leave2/model
. runs/make/owner_tools/difix_env.sh; O=runs/make/owner_compare/_difix/holdout
$DIFIX_PY -I runs/make/owner_tools/difix_run.py --mode noref --skip-existing --log $O/log_noref_720.json --list $O/jobs_noref_720.tsv
$DIFIX_PY -I runs/make/owner_tools/difix_run.py --mode ref   --skip-existing --log $O/log_ref_720.json   --list $O/jobs_ref_720.tsv --decode-first-view-only
$DIFIX_PY -I runs/make/owner_tools/difix_run.py --mode noref --skip-existing --log $O/log_noref_576.json --list $O/jobs_noref_576.tsv --size 1024x576
$DIFIX_PY -I runs/make/owner_tools/difix_run.py --mode ref   --skip-existing --log $O/log_ref_576.json   --list $O/jobs_ref_576.tsv --size 1024x576 --decode-first-view-only
PYTHONPATH=$PWD .venv/bin/python runs/make/owner_tools/difix_holdout_score.py $O        # scores.json, table on stdout
.venv/bin/python -I runs/make/owner_tools/difix_holdout_sheet.py $O                      # sheets/*.jpg
```
Queue jobs: `20261113-214240-861ed9` (stopped at the fourth arm, exit 4) and `20261113-222422-25901b` (resumed, exit 0). 1,920 repaints: 560 + 560 at 1280 x 720, 400 + 400 at 1024 x 576.
