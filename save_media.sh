#!/usr/bin/env bash
# Put images and reels on a separate "media" branch that keeps only the last
# 3 days and has no history, so the repository never grows large.
set -e
[ -d media ] || exit 0
mkdir -p /tmp/new_media && mv media/* /tmp/new_media/
export GIT_INDEX_FILE=/tmp/media.index
rm -f "$GIT_INDEX_FILE"
if git ls-remote --exit-code origin refs/heads/media >/dev/null; then
  git fetch -q --depth 1 origin media
  git --work-tree=media checkout -q FETCH_HEAD -- .
fi
cutoff=$(date -u -d "3 days ago" +%Y%m%d)
for f in media/*; do
  [ -e "$f" ] && [[ "${f##*/}" < "$cutoff" ]] && rm "$f"
done
mv /tmp/new_media/* media/
rm -f "$GIT_INDEX_FILE"
git --work-tree=media add -A -f .
export GIT_AUTHOR_NAME=trend-poster GIT_AUTHOR_EMAIL=bot@users.noreply.github.com
export GIT_COMMITTER_NAME=$GIT_AUTHOR_NAME GIT_COMMITTER_EMAIL=$GIT_AUTHOR_EMAIL
commit=$(git commit-tree "$(git write-tree)" -m "Latest media")
git push -qf origin "$commit:refs/heads/media"
