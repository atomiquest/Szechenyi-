#!/bin/bash
# Copies the current state of the working tree into this repository: the page, and the scripts that build it.
#
#   tools/sync.sh            everything
#   tools/sync.sh site       only the page
#   tools/sync.sh build      only the build scripts and the test tools
#
# Only files that the page really loads are taken, and paths in the scripts become relative to this repository. The rules are
# in sync.py. Nothing is committed. Afterwards look at `git status` and run `python3 tools/verify.py`.
set -euo pipefail

WORK=${WORK:-/home/claude/work}      # working tree
SITE=${SITE:-$WORK/site}             # its page (SITE=$WORK/stage1 takes the first version)
BUILD=${BUILD:-$WORK/build}          # its build scripts
REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

case "${1:-all}" in all|site|build) ;; *) sed -n '2,10p' "$0"; exit 2 ;; esac
python3 "$REPO/tools/sync.py" "${1:-all}" --work "$WORK" --site "$SITE" --build "$BUILD" --repo "$REPO"
python3 "$REPO/tools/check.py"
