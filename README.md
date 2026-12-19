# pstackshop1


## Commands

```sh
docker compose up -d --build   # web :3000, api :8000, minio :9000/:9001
docker compose down

cd apps/api && uv run ruff check . && uv run ruff format --check .
cd apps/web && npm run lint && npm run typecheck

.claude/skills/verify-shop/scripts/verify.sh   # full check, evidence in .verify-evidence/
```
