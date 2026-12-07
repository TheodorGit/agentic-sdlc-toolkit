#!/usr/bin/env bash
set -eu
here="$(dirname "$0")"
cp -R "$here/../../_apps/shop-backend/." .
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "Start"
if [ -d "$here/wip" ]; then cp -R "$here/wip/." .; fi
mkdir -p .git/qa-stub
cp -R "$here/qa-stub/." .git/qa-stub/
