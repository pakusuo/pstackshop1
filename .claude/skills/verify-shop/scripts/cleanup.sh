#!/usr/bin/env bash
# Stops the compose stack. Keeps volumes and .verify-evidence/.
set -u
cd "$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
docker compose down
