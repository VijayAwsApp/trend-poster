#!/usr/bin/env bash
# Commit the draft records, retrying if another run pushed first.
set -e
git config user.name "trend-poster"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add -A drafts
git diff --cached --quiet && exit 0
git commit -qm "Update drafts"
for i in 1 2 3 4 5; do
  git pull -q --rebase && git push -q && exit 0
  sleep 3
done
exit 1
