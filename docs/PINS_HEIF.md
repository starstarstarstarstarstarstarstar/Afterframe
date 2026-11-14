# HEIC photo helper (optional)

`tools/afterframe make` reads a folder of photos (`afterframe/ingest/sources.py`). JPEG and PNG need nothing extra. iPhone photos
are HEIC by default; they are read through a **separate, tiny environment** so the project's pinned `.venv` is not changed.

- Made 2026-11-12: `UV_CACHE_DIR=$PWD/third_party/cache/uv uv venv third_party/envs/heif --python .venv/bin/python` then
  `UV_CACHE_DIR=$PWD/third_party/cache/uv uv pip install --python third_party/envs/heif/bin/python pillow-heif`
- Installed: `pillow-heif==1.8.1`, `pillow==13.0.0` (wheels from PyPI; nothing built, nothing downloaded besides the two wheels).
- Licence: pillow-heif is BSD-3-Clause; its wheel bundles libheif (LGPL-3.0) and its codecs. Used locally only.
- Check: `tests/test_ingest_sources.py::test_heic_photo_comes_out_upright_exactly_once` (skipped when the folder is absent).
  A HEIC stored turned comes out upright once (pillow-heif applies the file's own turn and resets the EXIF tag).
- Without the helper a HEIC photo is refused with one sentence (set the iPhone to "Most Compatible", or export as JPEG).
  ffmpeg 7.1.4 is NOT used as a fallback: it decoded the synthetic turned file without applying the turn.
- Not tested: a real iPhone HEIC (none on this machine). The synthetic files come from the helper's own encoder.
