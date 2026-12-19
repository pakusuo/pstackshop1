#!/usr/bin/env bash
# Read-only: is this machine's shop stack worth driving?
set -u
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
ok=1
docker info >/dev/null 2>&1 && echo "ok   docker daemon" || { echo "FAIL docker daemon not running (open -a Docker)"; exit 1; }
for svc in postgres redis minio api web; do
  st=$(docker compose ps --format '{{.State}} {{.Health}}' "$svc" 2>/dev/null)
  echo "${st:+ok  } ${st:-down} $svc"
done
for p in 3000 8000 9000; do
  owner=$(docker compose ps --format '{{.Publishers}}' 2>/dev/null | grep -c ":$p->")
  listen=$(lsof -nP -iTCP:$p -sTCP:LISTEN 2>/dev/null | tail -n +2 | wc -l | tr -d ' ')
  if [ "$listen" != 0 ] && [ "$owner" = 0 ]; then echo "FAIL port $p held by a process outside this compose project"; ok=0; fi
done
a=$(curl -s -o /dev/null -w '%{http_code}' localhost:8000/health)
w=$(curl -s -o /dev/null -w '%{http_code}' localhost:3000/)
echo "api /health: $a"
echo "web /:       $w"
[ "$a" = 200 ] && [ "$w" = 200 ] || { echo "FAIL stack not ready (run scripts/verify.sh or docker compose up -d --build --wait)"; ok=0; }
[ $ok = 1 ]
