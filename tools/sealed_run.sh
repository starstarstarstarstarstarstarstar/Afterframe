#!/usr/bin/env bash
# The ONE command the owner launches after the freeze:   tools/sealed_run.sh SEED [--rerun "reason"] [--resume]
# Rehearsal on made-up data (DEV names, a temporary repository):   tools/sealed_run.sh --rehearsal POOLFILE SEED
# Exit codes: 11 G1 not frozen . 12 G2 PREREG changed . 13 G3 tag/tree . 14 G4 seed . 15 G5 pool data on disk . 16 G6 earlier run
#             21/22/23 manifest absent / not in ledger / render differs . 20 pool mismatch . 30 stage . 31 recipe not wired . 2 usage
# Reads docs/SEALED_RUN.md. Gates run before anything is created or fetched.
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO" || exit 2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$REPO"
exec nice -n 10 "$REPO/.venv/bin/python" -m afterframe.sealed.driver "$@"
