#!/usr/bin/env bash
# Reset the BoardHub marketing demo: tear down the bhdemo stack AND its volumes, start it again,
# and seed the fictional "afaq" tenant through the API.
#
#   demo/reset.sh            wipe, start, seed (images must exist: demo/build-images.sh)
#   demo/reset.sh --build    build the images first
#   demo/reset.sh --seed     keep data, only (re)run the idempotent seed
#
# Touches only the compose project "bhdemo" (containers bhdemo-*, volumes bhdemo_*). The developer
# stack (project "boardhub") is never stopped, restarted or read.
#
# Provider keys (OPENROUTER_API_KEY, …) are read by reference from boardhub-infra/.env through
# --env-file and never copied. Override the path with BHDEMO_PROVIDER_ENV=/path/to/.env.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
cd "$HERE"

# boardhub-infra/.env of the main checkout (this may be a worktree: use the common git dir).
COMMON="$(git -C "$HERE" rev-parse --path-format=absolute --git-common-dir)"
PROVIDER_ENV="${BHDEMO_PROVIDER_ENV:-$(dirname "$COMMON")/.env}"
[[ -f "$PROVIDER_ENV" ]] || { echo "provider env not found: $PROVIDER_ENV (set BHDEMO_PROVIDER_ENV)"; exit 1; }

# Demo-only values (a JWT secret for this stack), generated once, git-ignored.
mkdir -p .state
if [[ ! -f .state/demo.env ]]; then
  umask 077
  printf 'BHDEMO_JWT_SECRET=%s\n' "$(openssl rand -base64 48 | tr -d '\n')" > .state/demo.env
fi

DC=(docker compose -p bhdemo --env-file "$PROVIDER_ENV" --env-file .state/demo.env -f compose.demo.yml)

MODE="${1:-}"
if [[ "$MODE" == "--build" ]]; then "$HERE/build-images.sh"; fi

if [[ "$MODE" != "--seed" ]]; then
  echo "== tearing down bhdemo (containers + volumes)"
  "${DC[@]}" down -v --remove-orphans
  # ai-services logs in as the ai-service account at start-up and backs off for an hour if that user
  # does not exist yet, so it starts only after the seed has created it (below).
  echo "== starting bhdemo (without ai-services)"
  "${DC[@]}" up -d --no-build postgres redis minio mailhog opensearch api ui
fi

echo "== waiting for the API"
for i in $(seq 1 90); do
  [[ "$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:18080/api/actuator/health)" == 200 ]] && break
  sleep 5
done

[[ -f seed/docs/ar/01_invitation_BOD-04-2026_ar.pdf ]] || python3 seed/make_docs.py --out seed/docs \
  --font-dir "${BHDEMO_API_SRC:-$HOME/development/wt/mkt-demo-boardhub}/src/main/resources/fonts"

echo "== seeding afaq"
(cd seed && python3 seed.py --skip-ai)

echo "== starting ai-services (the ai-service login exists now)"
"${DC[@]}" up -d --no-build --force-recreate ai-services
for i in $(seq 1 60); do
  [[ "$(docker inspect -f '{{.State.Health.Status}}' bhdemo-ai-services 2>/dev/null)" == healthy ]] && break
  sleep 5
done

echo "== AI ingest (fails unless at least 30 sources are indexed)"
(cd seed && python3 seed.py --ingest-only --min-sources 30)
"${DC[@]}" ps
