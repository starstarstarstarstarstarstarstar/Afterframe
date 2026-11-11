"""Hash before score. `renders.sha256` = one line `<sha256>  <path relative to the run folder>` per render file, sorted;
its own sha256 goes to the ledger (kind `sealed_manifest`) BEFORE any scoring. `verify` is called by the scoring stage and
refuses (exit 21 / 22 / 23) when the manifest is absent, its hash is not in the ledger, or any render differs, is missing
or has been added. Comment lines start with '#'."""
from __future__ import annotations

import os
from pathlib import Path

from afterframe.sealed.gates import ledger_append, read_ledger, sha256_file

CODES = {"absent": 21, "unrecorded": 22, "mismatch": 23}
NAME = "renders.sha256"


class ManifestRefusal(Exception):
    def __init__(self, kind: str, line: str):
        self.code, self.line = CODES[kind], f"REFUSED manifest: {line}"
        super().__init__(self.line)


def render_files(run) -> list[str]:
    run = Path(run)
    out = []
    for p in sorted((run / "scenes").glob("*/renders/**/*")) if (run / "scenes").exists() else []:
        if p.is_file():
            out.append(p.relative_to(run).as_posix())
    return sorted(out)


def build(run, header: str = "# renders.sha256") -> str:
    run = Path(run)
    lines = [f"{sha256_file(run / r)}  {r}" for r in render_files(run)]
    return header.rstrip("\n") + "\n" + "\n".join(lines) + ("\n" if lines else "")


def parse(path) -> dict[str, str]:
    out = {}
    for ln in Path(path).read_text().splitlines():
        if not ln.strip() or ln.startswith("#"):
            continue
        h, _, rel = ln.partition("  ")
        out[rel] = h
    return out


def write(run, repo, header: str = "# renders.sha256") -> str:
    """Write the manifest atomically, then append its sha256 to the ledger. Returns the sha256. Refuses to replace one."""
    run = Path(run)
    p = run / NAME
    if p.exists():
        raise ManifestRefusal("mismatch", f"{p} exists already (a manifest is written once)")
    tmp = run / (NAME + ".tmp")
    tmp.write_text(build(run, header))
    os.replace(tmp, p)
    sha = sha256_file(p)
    ledger_append(repo, {"kind": "sealed_manifest", "run": run.name, "sha256": sha, "n": len(parse(p))})
    return sha


def verify(run, repo) -> str:
    """Raises ManifestRefusal; returns the manifest sha256 when everything matches."""
    run = Path(run)
    p = run / NAME
    if not p.exists():
        raise ManifestRefusal("absent", f"{p} does not exist: nothing may be scored before the renders are hashed")
    sha = sha256_file(p)
    if not any(r.get("kind") == "sealed_manifest" and r.get("sha256") == sha and r.get("run") == run.name for r in read_ledger(repo)):
        raise ManifestRefusal("unrecorded", f"manifest sha256 {sha[:16]}... is not in the ledger for run {run.name}")
    want, have = parse(p), render_files(run)
    for rel, h in want.items():
        f = run / rel
        if not f.is_file():
            raise ManifestRefusal("mismatch", f"render {rel} is missing")
        if sha256_file(f) != h:
            raise ManifestRefusal("mismatch", f"render {rel} differs from its line in {NAME}")
    for rel in have:
        if rel not in want:
            raise ManifestRefusal("mismatch", f"render {rel} is not in {NAME} (added after the hashing)")
    return sha
