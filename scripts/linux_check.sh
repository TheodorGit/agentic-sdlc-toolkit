#!/bin/bash
# Runs ruff and pytest on Linux, like CI, on a copy of the working tree.
# From Windows: wsl -d Ubuntu -- bash scripts/linux_check.sh
# WSL clears /tmp when it stops, so the venv is rebuilt when missing. No sudo needed:
# Ubuntu ships python3 without pip or ensurepip, so pip comes from get-pip.py.
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
# Each run gets its own copy, so runs started at the same time do not delete each other's.
WORK="$(mktemp -d /tmp/agentic-sdlc-linux-check.XXXXXX)"
trap 'rm -rf "$WORK"' EXIT
VENV=/tmp/agentic-sdlc-linux-venv

tar -C "$SRC" --exclude=.venv --exclude=.git --exclude=.pytest_cache --exclude=.ruff_cache \
    --exclude=__pycache__ -cf - . | tar -C "$WORK" -xf -
cd "$WORK"

# The venv is shared, so one run at a time builds or updates it.
exec 9>/tmp/agentic-sdlc-linux-venv.lock
flock 9
if [ ! -x "$VENV/bin/pip" ]; then
    rm -rf "$VENV"
    python3 -m venv --without-pip "$VENV"
    curl -sSf https://bootstrap.pypa.io/get-pip.py -o "$VENV/get-pip.py"
    "$VENV/bin/python" "$VENV/get-pip.py" -q
fi
"$VENV/bin/pip" install -q -r requirements-dev.txt
flock -u 9
# The hook tests look for ruff on PATH and skip without it.
export PATH="$VENV/bin:/usr/bin:/bin"

git init -q
echo "=== ruff check ."
ruff check .
echo "=== pytest"
pytest -rfEs -p no:cacheprovider
echo "=== Linux check passed"
