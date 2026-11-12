"""The six refusals of the sealed run, each ONE line and its own exit code, all checked before any fetch code can run.

  G1 11  docs/PREREG.md status line is not `FROZEN <date>`
  G2 12  its sha256 differs from the freeze record in runs/ledger.jsonl (record: {"kind":"freeze","sha256","commit","tag","time"})
  G3 13  the recorded tag is missing / points elsewhere / HEAD is not that commit / tracked files have uncommitted changes
  G4 14  the seed is not a plain integer
  G5 15  data of a pool scene is already on this disk (a broken seal; the path is named, nothing is fetched)
  G6 16  a sealed run was already made: needs --rerun "reason" (or --resume of an unfinished run of the same seed)

`freeze-record` (sub-command) writes the record. It is never run on the real tree by this step.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

CODES = {"G1": 11, "G2": 12, "G3": 13, "G4": 14, "G5": 15, "G6": 16}
STATUS_RE = re.compile(r"^\*\*Status:\s*FROZEN (\d{4}-\d{2}-\d{2})\b", re.M)


class Refusal(Exception):
    def __init__(self, gate: str, line: str):
        self.gate, self.code, self.line = gate, CODES[gate], f"REFUSED {gate}: {line}"
        super().__init__(self.line)


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def ledger_path(repo) -> Path:
    return Path(repo) / "runs" / "ledger.jsonl"


def read_ledger(repo) -> list[dict]:
    p = ledger_path(repo)
    out = []
    if p.exists():
        for ln in p.read_text().splitlines():
            try:
                out.append(json.loads(ln))
            except ValueError:
                pass
    return out


def ledger_append(repo, obj: dict) -> None:
    p = ledger_path(repo)
    p.parent.mkdir(parents=True, exist_ok=True)
    line = (json.dumps({"ts": round(time.time(), 3), **obj}) + "\n").encode()
    fd = os.open(p, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
    try:
        os.write(fd, line)
    finally:
        os.close(fd)


def git(repo, *args) -> tuple[int, str]:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def prereg(repo) -> Path:
    return Path(repo) / "docs" / "PREREG.md"


def freeze_record(repo) -> dict | None:
    """The LAST ledger line of kind `freeze` (an amended freeze is a later line)."""
    recs = [r for r in read_ledger(repo) if r.get("kind") == "freeze"]
    return recs[-1] if recs else None


# ----------------------------------------------------------------------------------------------------- the gates
def g1(repo):
    p = prereg(repo)
    if not p.exists() or not STATUS_RE.search(p.read_text()):
        raise Refusal("G1", "docs/PREREG.md status line is not 'FROZEN <date>' (it is not frozen); the sealed run needs the freeze")


def g2(repo):
    rec = freeze_record(repo)
    if rec is None:
        raise Refusal("G2", "runs/ledger.jsonl has no freeze record (kind 'freeze'); run the freeze-record sub-command at the freeze")
    got = sha256_file(prereg(repo))
    if got != rec.get("sha256"):
        raise Refusal("G2", f"docs/PREREG.md sha256 {got[:16]}... differs from the freeze record {str(rec.get('sha256'))[:16]}...")
    return rec


def own_toplevel(repo):
    """The folder must be the top level of ITS OWN git repository. Afterframe sits inside an unrelated repository: a folder with
    no `.git` of its own answers every git command with the parent's history, so tag, HEAD and status would be the parent's."""
    p = Path(repo)
    rc, top = git(p, "rev-parse", "--show-toplevel")
    if rc != 0 or not top or Path(top).resolve() != p.resolve():
        raise Refusal("G3", f"{p} is not the top level of its own git repository (git says {top or 'no repository'})")


def run_name(seed: int, rerun: int = 0) -> str:
    """The folder name of a sealed run: seed7, then seed7_rerun1 ... The driver and the door both derive it from here."""
    return f"seed{seed}" if not rerun else f"seed{seed}_rerun{rerun}"


def g3(repo, rec, tag_repo=None, strict=False):
    """tag_repo: where the tag is looked up (default `repo`); strict: an untracked, non-ignored file is also a failure."""
    own_toplevel(repo)
    tag, commit = rec.get("tag"), rec.get("commit")
    rc, tagc = git(tag_repo if tag_repo is not None else repo, "rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}")
    if rc != 0 or not tag:
        raise Refusal("G3", f"the tag {tag!r} named in the freeze record does not exist")
    if tagc != commit:
        raise Refusal("G3", f"tag {tag} points at {tagc[:12]}, the freeze record says {str(commit)[:12]}")
    rc, head = git(repo, "rev-parse", "HEAD")
    if head != commit:
        raise Refusal("G3", f"HEAD {head[:12]} is not the frozen commit {commit[:12]}")
    rc, st = git(repo, "status", "--porcelain", "--untracked-files=" + ("all" if strict else "no"))
    if st:
        raise Refusal("G3", f"files differ from the frozen commit ({st.splitlines()[0].strip()}; {len(st.splitlines())} in all)")
    rc, un = git(repo, "status", "--porcelain", "--untracked-files=all")
    stray = [ln[3:] for ln in un.splitlines() if ln.startswith("?? ") and ln[3:].rstrip('"').endswith((".py", ".pth"))]
    if stray:                      # the driver and the finish run from this checkout with it on the import path
        raise Refusal("G3", f"untracked code the freeze never covered: {stray[0]} ({len(stray)} .py/.pth file(s) in all)")


def g4(seed_text):
    if not isinstance(seed_text, str) or not re.fullmatch(r"0|[1-9][0-9]*", seed_text):
        raise Refusal("G4", f"seed {seed_text!r} is not a plain integer (digits only, no sign, no leading zero)")


def pool_paths(repo, pair) -> list[Path]:
    """Where a pool scene's data would sit on this disk (existence is the only thing ever tested)."""
    d, s = pair
    base = Path(repo) / "data"
    return [base / d / s, base / d / f"{s}.zip", base / d / f"{s}_dslr_undistorted.7z", base / d / "nerfbusters-dataset" / s,
            base / d / "360_extra_scenes.zip", base / "mipnerf360" / "360_extra_scenes.zip"] if d == "mipnerf360_extra" else \
           [base / d / s, base / d / f"{s}.zip", base / d / f"{s}_dslr_undistorted.7z", base / d / "nerfbusters-dataset" / s]


def earlier_scenes(repo) -> set[tuple[str, str]]:
    """Scenes an earlier sealed run legitimately fetched (its draw and its replacements, from the ledger)."""
    out = set()
    for r in read_ledger(repo):
        if r.get("kind") == "sealed_draw":
            out |= {tuple(x) for x in r.get("scenes", [])}
        elif r.get("kind") == "sealed_replace" and r.get("replacement"):
            out.add(tuple(r["replacement"]))
    return out


def g5(repo, pool):
    ok = earlier_scenes(repo)
    for pair in pool:
        if tuple(pair) in ok:
            continue
        for p in pool_paths(repo, pair):
            if p.exists():
                raise Refusal("G5", f"seal broken: pool data already on disk at {p} (nothing fetched)")


def sealed_starts(repo) -> list[dict]:
    return [r for r in read_ledger(repo) if r.get("kind") == "sealed_start"]


def unfinished(repo, seed: int):
    """The latest sealed_start of this seed that has no sealed_done after it, else None."""
    done = {r.get("folder") for r in read_ledger(repo) if r.get("kind") == "sealed_done"}
    c = [r for r in sealed_starts(repo) if r.get("seed") == seed and r.get("folder") not in done]
    return c[-1] if c else None


def g6(repo, seed: int, rerun: str | None, resume: bool) -> int:
    """Returns the rerun number of this run (0 = the first)."""
    starts = sealed_starts(repo)
    if not starts:
        if rerun or resume:
            raise Refusal("G6", "--rerun / --resume given but no sealed run was made yet")
        return 0
    if resume and not rerun:
        u = unfinished(repo, seed)
        if u is None:
            raise Refusal("G6", f"--resume: no unfinished sealed run of seed {seed} in the ledger")
        return int(u.get("rerun", 0))
    if rerun is None or not str(rerun).strip():
        raise Refusal("G6", f'a sealed run was already made (seed {starts[-1].get("seed")}); another needs --rerun "reason" (the reason is written to the ledger)')
    return max(int(r.get("rerun", 0)) for r in starts) + 1


def check_all(repo, seed_text, pool, rerun=None, resume=False) -> dict:
    """G1 .. G6 in order; the first that fails raises Refusal. Touches nothing and fetches nothing."""
    g1(repo)
    rec = g2(repo)
    g3(repo, rec)
    g4(seed_text)
    g5(repo, pool)
    n = g6(repo, int(seed_text), rerun, resume)
    return {"freeze": rec, "rerun": n}


# -------------------------------------------------------------------------------------------- freeze-record
def write_freeze_record(repo, tag: str) -> dict:
    """Append the freeze record. Needs the FROZEN status line and `tag` on HEAD. Never run on the real tree by step 29."""
    g1(repo)
    rc, head = git(repo, "rev-parse", "HEAD")
    rc2, tagc = git(repo, "rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}")
    if rc2 != 0 or tagc != head:
        raise SystemExit(f"freeze-record: tag {tag!r} must exist and point at HEAD {head[:12]}")
    rec = {"kind": "freeze", "sha256": sha256_file(prereg(repo)), "commit": head, "tag": tag,
           "time": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    ledger_append(repo, rec)
    return rec


def main(argv=None) -> int:
    a = list(sys.argv[1:] if argv is None else argv)
    if a and a[0] == "freeze-record" and len(a) == 5 and a[1] == "--repo" and a[3] == "--tag":
        print(json.dumps(write_freeze_record(a[2], a[4])))
        return 0
    print("usage: python -m afterframe.sealed.gates freeze-record --repo DIR --tag TAG", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
