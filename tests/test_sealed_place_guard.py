"""Step 52d, D4: no code builds a folder from a scene name outside the ONE folder rule (registry.place / registry._where).

The scan reads every afterframe/**/*.py (tokens, so comments and docstrings are never hits) and tools/*.sh.  A hit is a path glued
from a bare scene-name variable:   `<root> / name`  /  `<root> / scene`  /  an f-string path holding {name} or {scene}  /
`runs/.../$SCENE` in a script.  Every hit must be in registry.py, sealed/context.py, or in ALLOW below (one reason per group, at most
8 groups).  An ALLOW line that is no longer a hit fails the test too (a dead allowance hides a future hole)."""
import io
import re
import tokenize
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXEMPT = {"afterframe/ingest/registry.py", "afterframe/sealed/context.py"}
NAMES = {"name", "scene", "scene_name"}
F_PATH = re.compile(r"\{(name|scene|scene_name)(![rs])?\}")
SH_PATH = re.compile(r"(runs|data|ingest|sfm|refgeom)[A-Za-z0-9_./${}-]*/\$\{?(NAME|SCENE|name|scene|S)\b")
MESSAGE_START = re.compile(r"^(raise|assert|print\(|f[\"'])")


def py_hits(path: Path):
    src = path.read_text()
    lines = src.splitlines()
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    hit = set()
    for i, t in enumerate(toks[:-2]):
        if t.type == tokenize.OP and t.string == "/" and toks[i + 1].type == tokenize.NAME and toks[i + 1].string in NAMES \
                and toks[i + 2].string not in (".", "(", "["):
            hit.add(t.start[0])
        if t.type == tokenize.STRING and re.match(r"^[rRbB]*[fF]", t.string) and F_PATH.search(t.string) and "/" in t.string and not re.search(r"\s", t.string[2:-1]):
            hit.add(t.start[0])
    return {lines[n - 1].strip() for n in hit if not MESSAGE_START.match(lines[n - 1].strip())}


def sh_hits(path: Path):
    return {ln.strip() for ln in path.read_text().splitlines() if not ln.strip().startswith("#") and SH_PATH.search(ln)}


def all_hits():
    out = {}
    for p in sorted((ROOT / "afterframe").rglob("*.py")):
        rel = p.relative_to(ROOT).as_posix()
        if rel not in EXEMPT and (h := py_hits(p)):
            out[rel] = h
    for p in sorted((ROOT / "tools").glob("*.sh")):
        if h := sh_hits(p):
            out[p.relative_to(ROOT).as_posix()] = h
    return out


# (reason, {file: [exact stripped lines]}) -- one group per reason, at most 8 groups
ALLOW = [
    ("DEV-only default: a bare scene name under INGEST_DIR / a caller's root; a TEST id never gets here because tnt_scene passes "
     "d.parents[1] as the root (GAP: checks.py is outside the step 52d file list; it should call registry._where itself)",
     {"afterframe/ingest/checks.py": [
         "n_disk = len(list((INGEST_DIR / name / IMAGES_R).iterdir()))", "d = INGEST_DIR / name / IMAGES_R",
         "sc = load_colmap_scene(INGEST_DIR / name, images=IMAGES_R)",
         "img = (cv2.imread(str(INGEST_DIR / name / IMAGES_R / scene.names[i])) * 0.55).astype(np.uint8)",
         'cv2.imwrite(str(INGEST_DIR / name / "laser_overlay.jpg"), img, [cv2.IMWRITE_JPEG_QUALITY, 90])',
         "imgs_dir = imgs_dir or INGEST_DIR / name / IMAGES_R",
         'meta = json.loads((root / name / "scene_meta.json").read_text())',
         "scene = load_colmap_scene(root / name, images=IMAGES_R)",
         '(root / name / "checks.json").write_text(json.dumps(dict(rec), indent=1))']}),
    ("DEV-only: compare() opens with registry.dev_only(scene, ...), so a qualified id never reaches these three lines",
     {"afterframe/eval/depth_mvs.py": ["rt = Path(root) / scene", "sc = load_colmap_scene(Path(data) / scene, images)",
                                       'photo = np.asarray(Image.open(Path(data) / scene / images / n).convert("RGB"))']}),
    ("the bare branch only: a qualified id takes registry._where on the line before / after",
     {"afterframe/ingest/normalise.py": ['out = registry._where(name, "ingest", None) if registry.is_sealed_id(name) else out_root / name'],
      "afterframe/ingest/tnt_scene.py": ["return Path(root) / name", "out = _sfm_all(name, (Path(out_root) / name) if out_root else None)"]}),
    ("tnt_scene.py: source-archive lookup of a bare TNT name beside the raw download, never an output folder",
     {"afterframe/ingest/tnt_scene.py": ["return src / name if (src / name).is_dir() else src"]}),
    ("moving lane (measurement-only, runs/moving): its scenes are DEV recordings, there is no TEST scene in it",
     {"afterframe/moving/analyse.py": ['Image.fromarray(to_u8(np.concatenate(tiles, 0))).resize((4 * 360 // 2 * 1, 3 * 480 // 2)).save(LANE / name / f"mask_cam{cam}.jpg", quality=90)',
                                        '(LANE / name / "prep.json").write_text(json.dumps(res, indent=1))'],
      "afterframe/moving/score.py": ['p = LANE / scene / "still" / "render" / f"{name}.png"',
                                     'bgs = {c: np.load(LANE / scene / f"bg_cam{c}.npy", allow_pickle=False) for c in (1, 2)}',
                                     '(LANE / scene / f"scores_{m}{out_suffix}.json").write_text(json.dumps(part))',
                                     'prep = json.loads((LANE / scene / "prep.json").read_text())',
                                     'p = LANE / scene / f"scores_{m}{suf}.json"']}),
    ("not a folder of a scene at all: `name` is an image or participant file name inside an already-chosen folder, or the string is a "
     "`<scene>/<method>` LABEL inside a refusal message of the sealed table (step 59b), never a path",
     {"afterframe/eval/capped_ref_check.py": ["return M.load_image(Path(scene_dir) / images / name)"],
      "afterframe/eval/honesty2.py": ["photo = M.load_image(scene.image_dir / name).numpy()           # the evaluator side: reads a test photo only to score",
                                      "photo = M.load_image(scene.image_dir / name)"],
      "afterframe/study/server.py": ["f = self.private / name", "self.reg[pid] = folder / name", "f = d / name"],
      "afterframe/sealed/table.py": ['_check_block(ent, f"{scene}/{m}")']}),
    ("DEV-only script, refuses a '/' id and every name while a sealed run is named, before its first path",
     {"tools/cand_scene.sh": ["D=runs/$C/$SCENE; mkdir -p \"$D\"", "if [ \"$C\" = a3 ]; then OUT=runs/a3/$SCENE/$LEAF/seed0; else OUT=runs/$C/$SCENE/$VAR/$LEAF/seed0; fi",
                              "LEGACY=0; [ -f \"runs/a1/$SCENE/jobs.tsv\" ] && LEGACY=1"]}),
    ("DEV-only scripts NOT guarded in step 52d (not on its list; GAP, they take a bare name and write under runs/)",
     {"tools/bundle_budget.sh": ['if [ "$NAME" = garden ]; then DEFRUN=runs/dev/garden/ref_O_s0; else DEFRUN=runs/a1/$NAME/sector/seed0/model; fi',
                                 "OUT=runs/bundle_budget/$NAME"],
      "tools/ref_capped_chain.sh": ["O=runs/dev/$name/ref_capped_s0; R=runs/refgeom_capped",
                                    "train_capped \"$SDIR\" \"$IMG\" \"$O\" runs/dev/$name/lists/all.txt runs/dev/$name/lists/none.txt || exit $?"]}),
]


def test_allow_list_has_at_most_eight_groups():
    assert len(ALLOW) <= 8


def test_every_glued_folder_is_the_one_rule_or_listed_and_no_listing_is_dead():
    hits = all_hits()
    allowed = {}
    for _, files in ALLOW:
        for f, lines in files.items():
            allowed.setdefault(f, set()).update(lines)
    unlisted = {f: sorted(h - allowed.get(f, set())) for f, h in hits.items() if h - allowed.get(f, set())}
    dead = {f: sorted(a - hits.get(f, set())) for f, a in allowed.items() if a - hits.get(f, set())}
    assert not unlisted, f"folders glued from a scene name, not through registry.place / _where and not listed: {unlisted}"
    assert not dead, f"allow-list lines that are no longer a hit (delete them): {dead}"


def test_the_scan_sees_what_it_should(tmp_path):
    p = tmp_path / "m.py"
    p.write_text('"""doc: root / name"""\n# root / name\nx = root / name\ny = f"runs/{name}/z"\nz = (root / name.lower())\nraise ValueError(f"runs/{name}")\n')
    assert py_hits(p) == {"x = root / name", 'y = f"runs/{name}/z"'}
    s = tmp_path / "s.sh"
    s.write_text("# runs/x/$SCENE\nD=runs/a/$SCENE\nE=other/$SCENE\n")
    assert sh_hits(s) == {"D=runs/a/$SCENE"}
