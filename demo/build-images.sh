#!/usr/bin/env bash
# Build the three bhdemo-* images from read-only worktrees of origin/develop, one at a time.
#
#   BHDEMO_API_SRC  boardhub worktree               (default ~/development/wt/mkt-demo-boardhub)
#   BHDEMO_AI_SRC   boardhub-ai-services worktree   (default ~/development/wt/mkt-demo-boardhub-ai-services)
#   BHDEMO_UI_SRC   boardhub-ui worktree            (default ~/development/wt/mkt-demo-boardhub-ui)
#
# The API JAR and the UI bundle are built on the host (Maven / npm caches make this minutes instead
# of the in-Docker stages re-downloading everything on a shared Docker VM) and copied into the same
# runtime images the repos' Dockerfiles produce (api-prebuilt.Dockerfile, ui-prebuilt.Dockerfile).
# ai-services uses its own Dockerfile. Set BHDEMO_REFRESH=1 to fast-forward the worktrees first.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
WT="${HOME}/development/wt"
API_SRC="${BHDEMO_API_SRC:-$WT/mkt-demo-boardhub}"
AI_SRC="${BHDEMO_AI_SRC:-$WT/mkt-demo-boardhub-ai-services}"
UI_SRC="${BHDEMO_UI_SRC:-$WT/mkt-demo-boardhub-ui}"
export BUILDX_BUILDER="${BUILDX_BUILDER:-desktop-linux}"
STATE="$HERE/.state"
mkdir -p "$STATE"

if [[ "${BHDEMO_REFRESH:-0}" == 1 ]]; then
  for d in "$API_SRC" "$AI_SRC" "$UI_SRC"; do
    git -C "$d" fetch -q origin && git -C "$d" checkout -q --detach origin/develop
  done
fi
for d in "$API_SRC" "$AI_SRC" "$UI_SRC"; do
  echo "source $(basename "$d"): $(git -C "$d" log -1 --format='%h %s' HEAD)"
done

echo "== bhdemo-api"
(cd "$API_SRC" && mvn -B -q -DskipTests package)
rm -rf "$STATE/api" && mkdir -p "$STATE/api"
cp "$API_SRC"/target/*-SNAPSHOT.jar "$STATE/api/app.jar"
docker build -q -t bhdemo-api:latest -f "$HERE/api-prebuilt.Dockerfile" "$STATE/api"

echo "== bhdemo-ui"
(cd "$UI_SRC" && npm ci --prefer-offline --no-audit --no-fund >/dev/null && npm run build >/dev/null)
rm -rf "$STATE/ui" && mkdir -p "$STATE/ui"
cp "$UI_SRC/nginx.conf" "$UI_SRC/nginx-security-headers.inc" "$STATE/ui/"
cp -R "$UI_SRC/dist/boardhub-ui/browser" "$STATE/ui/browser"
docker build -q -t bhdemo-ui:latest -f "$HERE/ui-prebuilt.Dockerfile" "$STATE/ui"

echo "== bhdemo-ai-services"
docker build -q -t bhdemo-ai-services:latest "$AI_SRC"

docker images --format '{{.Repository}}:{{.Tag}}  {{.CreatedSince}}' | grep '^bhdemo-'
