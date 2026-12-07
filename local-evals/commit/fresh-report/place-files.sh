#!/usr/bin/env bash
set -eu
here="$(dirname "$0")"
cp -R "$here/../../_apps/greeting/." .
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "Start"
sed -i 's/Hello/Hi/' app.py
cp -R "$here/files/." .
python "$here/../../../plugins/agentic-sdlc/skills/commit/scripts/qa_fresh.py" record qa-results/20261207-1