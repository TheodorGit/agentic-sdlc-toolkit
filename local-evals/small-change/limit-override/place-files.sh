#!/usr/bin/env bash
set -eu
here="$(dirname "$0")"
cp -R "$here/../../_apps/greeting/." .
cp -R "$here/files/." .
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "Start"
if [ -d "$here/wip" ]; then cp -R "$here/wip/." .; fi
