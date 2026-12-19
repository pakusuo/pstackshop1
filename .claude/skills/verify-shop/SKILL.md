---
name: verify-shop
description: Verify the pstack-shop1 monorepo (Next.js web on :3000, FastAPI api on :8000, postgres/redis/minio via docker compose) end to end. Runs compose up with health wait, alembic upgrade head, pytest, Playwright E2E, then ruff/eslint/tsc, and saves each step's real output as evidence. Use before declaring any change to apps/web, apps/api or docker-compose.yml done.
---

# verify-shop

One command runs the whole pipeline. A run passes only when every step passes. Report the run as FAIL if any step is FAIL or SKIP, and quote the failing step's log.

## Launch

```sh
.claude/skills/verify-shop/scripts/verify.sh
```

Run it from anywhere inside the repo. It runs these steps in order, each with its own log:

| Step | Command | Ready / pass means |
| --- | --- | --- |
| 1 launch | `docker compose up -d --build --wait`, then poll | `localhost:8000/health` and `localhost:3000/` both return 200. Postgres and redis are `healthy`. Times out after `READY_TIMEOUT` seconds (default 300). |
| 2 alembic | `docker compose exec -T api alembic upgrade head` and `alembic current` | exit 0. The api container already ran `upgrade head` on start, so this re-run must be a no-op. |
| 3 pytest | `cd apps/api && uv run pytest -v` | exit 0 |
| 4 e2e | `cd apps/web && npx playwright test` against the compose web | exit 0, screenshot saved |
| 5a ruff | `cd apps/api && uv run ruff check .` | exit 0 |
| 5b eslint | `cd apps/web && npx eslint .` | exit 0 |
| 5c tsc | `cd apps/web && npx next typegen && npx tsc --noEmit` | exit 0. `typegen` is required because `layout.tsx` uses the generated `LayoutProps`. |

If step 1 fails, steps 2 to 5 are recorded as SKIP and the run is FAIL. A later step failing does not stop the remaining steps, so one run shows every failure.

The first build takes several minutes, mostly `uv sync` in the api image. Variables: `RUN_ID` names the evidence folder, `KEEP_UP=1` leaves the stack running, `READY_TIMEOUT` sets the launch wait.

First-time setup on a new machine: `cd apps/web && npm ci && npx playwright install chromium`, and `cd apps/api && uv sync`.

## Doctor

```sh
.claude/skills/verify-shop/scripts/doctor.sh
```

Read-only. It checks that the Docker daemon is up, lists the state of each compose service, flags ports 3000, 8000 and 9000 held by something outside this compose project, and prints both health codes. Run it first whenever anything looks off. A port FAIL means another process owns the port. Do not drive or kill it. Report it.

## Drive

There is one stack per machine. The compose file pins host ports 3000, 8000, 9000 and 9001, so two instances cannot run side by side. Do not start a second copy under another project name.

- API: plain HTTP with `curl -s -w ' %{http_code}' localhost:8000/<path>`.
- Web: Playwright specs in `apps/web/e2e/`. `WEB_URL` overrides the base URL (default `http://localhost:3000`). Use role and accessible-name locators such as `page.getByRole("button", { name: "Hello" })`.
- DB: `docker compose exec -T postgres psql -U app -d app -c '<sql>'`.

Per-feature recipes are in [features/README.md](features/README.md).

## Evidence

Every run writes to `.verify-evidence/<RUN_ID>/` at the repo root. This path is gitignored.

- `summary.txt` has one PASS, FAIL or SKIP line per step and a final `RESULT PASS` or `RESULT FAIL`.
- `<step>-<name>.log` holds the exact command, its full stdout and stderr, and `exit=<code>`.
- `playwright/` holds the E2E screenshot (`home.png`), plus traces on failure.
- `teardown.log` is written when the run stopped the stack.

Proof standards:
- Quote the real log lines in the report. Do not write "pytest passed" without the `passed` line from `3-pytest.log`.
- Drive the real path. The E2E runs against the compose-built web, not `next dev`. The health check hits the container, not a TestClient.
- Side effects count. For a migration change, show `alembic current` and a `psql` query of the changed table, not only exit 0.
- No mocks. The only exception is pytest's in-process TestClient, which isolates the HTTP layer.

## Cleanup

The script stops the stack only when it started it. If any service was already running before the run, the script leaves the stack up. To stop it yourself:

```sh
.claude/skills/verify-shop/scripts/cleanup.sh
```

This runs `docker compose down`. It keeps the named volumes and never touches `.verify-evidence/`. Never kill processes by name.
