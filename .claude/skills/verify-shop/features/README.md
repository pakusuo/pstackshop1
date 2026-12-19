# Shop verification map

This directory is the maintained source for verifying the user-facing behavior of pstack-shop1. Read this index before driving the app, then use the matching feature file as the recipe.

## Baseline preconditions

- The stack is up through `scripts/verify.sh` step 1, or `docker compose up -d --build --wait`.
- `scripts/doctor.sh` exits 0, both health codes are 200, and no foreign process owns the ports.
- No seed data exists. The schema has no tables yet beyond `alembic_version`.

## Driving conventions

- API through `curl` on `localhost:8000`, web through Playwright on `localhost:3000`.
- Prefer ARIA roles and accessible names over CSS classes. The shadcn classes change between versions.
- Save artifacts under `.verify-evidence/<RUN_ID>/`.

## Proof and skip reporting

- HTTP proof is the command, the status code and the body.
- UI proof is the Playwright result line and a screenshot.
- Report an unreachable path with the attempted command and the unmet precondition. Do not count it as verified through another path.

## Features

- [API health](./api-health.md): `GET /health` liveness.
- [Web home](./web-home.md): the `/` page with the shadcn Button.
- [DB migrations](./db-migrations.md): Alembic against the compose postgres.
