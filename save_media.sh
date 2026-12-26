#!/usr/bin/env bash
# Put images and reels on a separate "media" branch that keeps only the last
# 3 days and has no history, so the repository never grows large.
set -e
[ -d media ] && [ -n "$(ls -A media)" ] || exit 0
new=$(mktemp -d) && mv media/* "$new"/
export GIT_INDEX_FILE="$new.index"
export GIT_AUTHOR_NAME=trend-poster GIT_AUTHOR_EMAIL=bot@users.noreply.github.com
export GIT_COMMITTER_NAME=$GIT_AUTHOR_NAME GIT_COMMITTER_EMAIL=$GIT_AUTHOR_EMAIL
cutoff=$(date -u -d "3 days ago" +%Y%m%d)

for try in 1 2 3 4 5; do
  rm -rf media "$GIT_INDEX_FILE" && mkdir media
  old=$(git ls-remote origin refs/heads/media | cut -f1)
  if [ -n "$old" ]; then
    git fetch -q --depth 1 origin media
    old=$(git rev-parse FETCH_HEAD)
    git --work-tree=media checkout -q FETCH_HEAD -- .
  fi
  for f in media/*; do
    if [ -e "$f" ] && [[ "${f##*/}" < "$cutoff" ]]; then rm "$f"; fi
  done
  cp "$new"/* media/
  rm -f "$GIT_INDEX_FILE"
  git --work-tree=media add -A -f .
  commit=$(git commit-tree "$(git write-tree)" -m "Latest media")
  # The lease refuses to overwrite files another run added in the meantime.
  git push -q --force-with-lease="refs/heads/media:$old" origin "$commit:refs/heads/media" && exit 0
  sleep 3
done
exit 1
