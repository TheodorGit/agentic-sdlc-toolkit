#!/usr/bin/env bash
set -eu
here="$(dirname "$0")"
cp -R "$here/../../_apps/greeting/." .
git init -q
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "Start"
mkdir data
for n in a b c; do printf 'id,value\n1,10\n2,20\n' > "data/$n.csv"; done
printf '{"lockfileVersion": 3}\n' > package-lock.json
