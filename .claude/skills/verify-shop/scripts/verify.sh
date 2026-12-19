#!/usr/bin/env bash
# Runs the full verify-shop pipeline. Exit 0 only if every step passed.
set -u
ROOT=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$ROOT"
RUN_ID=${RUN_ID:-$(date +%Y%m%d-%H%M%S)}
EVID="$ROOT/.verify-evidence/$RUN_ID"
mkdir -p "$EVID"
SUMMARY="$EVID/summary.txt"
: > "$SUMMARY"
FAILED=0
ABORT=0

step() {
  local id=$1 name=$2; shift 2
  local log="$EVID/$id-$name.log"
  if [ "$ABORT" = 1 ]; then
    echo "SKIP $id $name (launch failed)" | tee -a "$SUMMARY"; FAILED=1; return 1
  fi
  { echo "\$ $*"; echo; } > "$log"
  (cd "$ROOT" && eval "$@") >> "$log" 2>&1
  local rc=$?
  echo "exit=$rc" >> "$log"
  if [ $rc = 0 ]; then echo "PASS $id $name" | tee -a "$SUMMARY"
  else echo "FAIL $id $name (exit $rc, see $log)" | tee -a "$SUMMARY"; FAILED=1; fi
  return $rc
}

wait_ready() {
  local deadline=$((SECONDS + ${READY_TIMEOUT:-300}))
  while [ $SECONDS -lt $deadline ]; do
    a=$(curl -s -o /dev/null -w '%{http_code}' localhost:8000/health)
    w=$(curl -s -o /dev/null -w '%{http_code}' localhost:3000/)
    echo "api /health=$a web /=$w"
    [ "$a" = 200 ] && [ "$w" = 200 ] && docker compose ps && return 0
    sleep 3
  done
  docker compose ps; docker compose logs --tail 50 api web; return 1
}

WAS_UP=$(docker compose ps -q --status running | wc -l | tr -d ' ')
echo "$WAS_UP" > "$EVID/.was_up"

step 1 launch 'docker compose up -d --build --wait && wait_ready' || ABORT=1
step 2 alembic 'docker compose exec -T api alembic upgrade head && docker compose exec -T api alembic current'
step 3 pytest 'cd apps/api && uv run pytest -v'
step 4 e2e 'cd apps/web && PW_OUTPUT_DIR="$EVID/playwright" npx playwright test'
step 5a ruff 'cd apps/api && uv run ruff check .'
step 5b eslint 'cd apps/web && npx eslint .'
step 5c tsc 'cd apps/web && npx next typegen && npx tsc --noEmit'

if [ "$WAS_UP" = 0 ] && [ "${KEEP_UP:-0}" != 1 ]; then
  docker compose down > "$EVID/teardown.log" 2>&1
  echo "teardown: stopped the stack this run started" >> "$SUMMARY"
else
  echo "teardown: skipped (stack was already running or KEEP_UP=1)" >> "$SUMMARY"
fi

if [ $FAILED = 0 ]; then echo "RESULT PASS" | tee -a "$SUMMARY"
else echo "RESULT FAIL" | tee -a "$SUMMARY"; fi
echo "evidence: $EVID"
exit $FAILED
