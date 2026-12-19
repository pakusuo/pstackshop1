# Shop verification map

This directory is the maintained source for verifying the user-facing behavior of pstack-shop1. Read this index before driving the app, then use the matching feature file as the recipe.

## Baseline preconditions

- The stack is up through `scripts/verify.sh` step 1, or `docker compose up -d --build --wait`.
- `scripts/doctor.sh` exits 0, both health codes are 200, and no foreign process owns the ports.
- No seed data exists. The schema has `users`, `categories`, `products`, `product_images` (head revision `0002_catalog`) and `alembic_version`. Tests create their own users, categories and products with random emails and slugs.
- MinIO is healthy (`mc ready local` healthcheck) and the api created the `app` bucket at startup. `docker compose exec -T api python -m app.cli promote-admin <email>` works, so `docker` and `docker compose` must be on the PATH of whoever runs pytest.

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
- [Auth](./auth.md): register, login, refresh, logout, CSRF, through the web's `/api` rewrite.
- [Catalog](./catalog.md): admin category/product CRUD, the admin guard (403), presigned-POST image upload to MinIO, public product page.
