# Compose / PostgreSQL verification status

**Artifact provided, NOT executed in this environment.**

`command -v docker` → `docker: unavailable`.
`command -v pg_dump` → no output (client not installed).

Therefore the following were **not run** and are **not claimed as verified**:

- `docker compose config`
- `docker compose up -d --build`
- container health checks
- PostgreSQL migrations via the `migrate` service
- PostgreSQL seed, tsvector search and backup/restore (`pg_dump`/`pg_restore`)

What was verified locally instead:

- SQLite migration `0001_initial` applied and re-applied idempotently.
- Synthetic seed idempotency (second call returns `seeded: False`).
- SQLite FTS5 exact and full-text retrieval through the API.
- Backup/restore with checksum and integrity checks on SQLite.
- OpenAPI generation from the app without a bound network port.

The Compose file uses `postgres:16`, an internal-only network, a one-shot
`migrate` service (`scripts/migrate.py` + `scripts/seed.py`), a file-based secret
and health checks for DB and API. The multi-stage Dockerfile compiles the React app
and serves the bundle through the API. Both files must be validated by the DSI in an
environment with Docker and an internal image/package mirror.

No PostgreSQL result is fabricated in this package.
