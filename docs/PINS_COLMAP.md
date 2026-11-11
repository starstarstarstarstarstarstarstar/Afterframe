# COLMAP with CUDA (second depth source) — pins

Installed 2026-11-11 for step 11 (evaluator-side multi-view-stereo depth; methods never see it).

- Command: `conda create -y -p third_party/conda-colmap -c conda-forge "colmap=4.2.1=cuda_129hc6f42aa_6"` (conda 24.11.3, no mamba).
- Package: conda-forge `colmap` 4.2.1, build `cuda_129hc6f42aa_6` (uploaded 2026-10-29, 141 MB); `cuda-version` 12.9 h4f385c5_3. 257 packages in the prefix.
  Chosen from `https://api.anaconda.org/package/conda-forge/colmap/files` (linux-64): the non-`gpl`, non-`lgpl` cuda_129 builds _0.._6; `cuda_134*` needs CUDA 13.4 (driver here is 580.159.03 = CUDA 13.0), the `gpl` variant (build 406) was not used.
- Wrapper: `tools/colmap_env.sh <colmap args>`. `tools/colmap_env.sh -h` prints `COLMAP 4.2.1 (Commit Unknown on Unknown with CUDA, std hash maps)`.
- Prefix is git-ignored (`third_party/`). Rebuild = rerun the command above.
- Depth-map binary layout: https://colmap.github.io/format.html ("Depth and Normal Maps": ASCII `width&height&channels&` then row-major float32). `afterframe/eval/depth_mvs.py` reads it; confirmed on a real file (garden DSC07956, rendered and looked at).
