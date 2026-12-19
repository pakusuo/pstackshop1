# API health

`GET /health` tells a client the API process is up. It does not touch the database.

## Sub-features

- `health-ok` returns 200 with `{"status":"ok"}`.

## How to get to it (user POV)

- Request `http://localhost:8000/health`.

## Driving it with curl

Preconditions:

- The api service is `running` in `docker compose ps`.

- **Request.** Run `curl -s -w ' %{http_code}' localhost:8000/health`. The output is `{"status":"ok"} 200`.
- **Unit check.** Run `cd apps/api && uv run pytest -v`. The output has `tests/test_health.py::test_health_returns_ok PASSED`.

## Gotchas

- 200 here does not prove postgres is reachable. The DB check is the compose healthcheck plus step 2 (alembic).
- During the first build the port refuses connections for several minutes. Code `000` means not up yet, not a 500.
