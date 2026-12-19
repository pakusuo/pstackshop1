# DB migrations

Alembic applies the schema to the compose postgres. The api container runs `alembic upgrade head` on every start, and the async `env.py` reads the URL from `app.settings.Settings`.

## Sub-features

- `migrate-head` makes `alembic upgrade head` exit 0 and re-running it a no-op.
- `migrate-current` makes `alembic current` show the head revision, or nothing while there are no revisions.

## How to get to it (user POV)

- A developer runs `docker compose exec -T api alembic upgrade head`.

## Driving it with docker compose exec

Preconditions:

- Postgres is `healthy` and api is `running`.

- **Upgrade.** Run `docker compose exec -T api alembic upgrade head`. Exit 0, and the log shows `Context impl PostgresqlImpl.`
- **Current.** Run `docker compose exec -T api alembic current`. Exit 0. It prints the head revision id, or no revision line while `migrations/versions/` is empty.
- **Side effect.** Run `docker compose exec -T postgres psql -U app -d app -c '\dt'`. The listed tables match the models.

## Gotchas

- There are no revisions yet. Until the first one lands, `alembic current` prints no revision and `\dt` shows at most `alembic_version`. That is the expected state.
- The api image is built from `apps/api`. A new revision file needs `--build`, or the container runs the old set.
