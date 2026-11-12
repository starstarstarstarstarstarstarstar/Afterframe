# SEALED_FETCH: how each pool set reaches the run folder (step 52g)

Every sealed scene arrives through ONE tool, `tools/fetch_data.py DATASET SCENE [SCENE ...]`. It asks the door first
(`sealed_plan`, `check_allowed`), refuses a rehearsal world, and writes only under `<run>/data/<dataset>` with its cache in `<run>/cache`.

| Pool set | Fetched with | Layout known before the day? |
|---|---|---|
| eth3d | `sources()`: three per-scene 7z archives | yes (step 06) |
| tanksandtemples | `sources()`: one per-scene zip | yes |
| nerfbusters (7 pool scenes) | `fetch_nerfbusters`: byte ranges of `nerfbusters-dataset/<scene>/` in one 12.6 GB zip | yes (step 15 read the index) |
| mipnerf360_extra (`flowers`, `treehill`) | `fetch_mipnerf360_extra`: byte ranges of the drawn scenes' folders in one 4.49 GB zip | NO |

## What changed
- D1 `tools/fetch_partial_zip.py` has no command line: `main()` prints one REFUSED line and exits 2 whatever the arguments are.
  It is a library for `fetch_data.py` (`Reader`, `HttpReader`, `read_index`, `plan`, `fetch`, `seal_check`, `extract`, `run`, `run_scenes`).
- D2 `scene_prefixes(members, scenes, max_depth=1)`: a pure function. A scene's folder is a path whose LAST component is exactly the scene
  name with at most one component before it. Exactly one candidate or a BLOCKED line (none, or "<n> folders of that name"). No refusal
  text names an unwanted member.
- D3 `run_scenes(...)`: index, `scene_prefixes`, then the same plan / cap / fetch / seal check / extract as `run`; each folder is moved to
  `target/<scene>` with the wrapper stripped. Refused before any member data is requested: a target that exists, a plan over the cap.
  After extraction each scene needs `images/` directly under it with at least 20 files ending .jpg / .jpeg / .png (any case), else
  `BLOCKED: scene <S>: images/ holds <n> photos, fewer than 20` and nothing is left at `target/<S>`. The temporary `_extract` folder is always removed.
- D4 `fetch_mipnerf360_extra(scenes, roles, max_gb, ...)`: the role check of every scene comes first, then the reader, then `run_scenes`.
  `MIPNERF360_EXTRA_URL` is the URL string of the DATA_SPLIT rows. The function takes no reader and no URL argument.

## What stays unknown until the day
- The inner layout of `360_extra_scenes.zip` (wrapper folder or not, the scene folder names, whether each scene has `images/`).
  The reader finds a folder by name and refuses a missing, doubled or deeper one; it was tested on made-up zips only.
- Whether the real scenes hold at least 20 photos in `images/`: 20 was fixed before any archive was read.
- What `afterframe/ingest` does with the unpacked folder: `registry.scene_dir` and `normalise` still say "the 360-extra layout was never read".
  Step 52f has to wire that; until then a drawn extra scene is fetched but not scored.
