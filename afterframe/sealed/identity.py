"""Which world is this repository in: the real one, or a made-up rehearsal?

The answer comes from evidence in the repository, never from a flag: the root commit of the project's own history.
A made-up repository (the rehearsal builder, a test) has a different root commit, so it is always a "rehearsal" world and
nothing may be downloaded through the TEST door from it.

Limit, stated plainly: this is evidence, not a lock. A process with the owner's file permissions could build a repository
whose history has this root commit. docs/PLAN.md "Known risks" says the same.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

# git rev-list --max-parents=0 HEAD of the real repository (re-derived when this file was written).
REAL_ROOT = "57d62f0514e6e1893ea289f3c54cef94d371c0d8"


def root_commits(repo) -> list[str]:
    r = subprocess.run(["git", "-C", str(Path(repo)), "rev-list", "--max-parents=0", "HEAD"], capture_output=True, text=True)
    return r.stdout.split() if r.returncode == 0 else []


def world_kind(repo) -> str:
    """"real" only if the repository has exactly one root commit and it is REAL_ROOT; otherwise "rehearsal"."""
    roots = root_commits(repo)
    return "real" if len(roots) == 1 and roots[0] == REAL_ROOT else "rehearsal"
