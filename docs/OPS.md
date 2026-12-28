# Operations guide / offline runbook

## Local SQLite pilot (fully executed here)

```bash
cd mizan-os
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python scripts/migrate.py
.venv/bin/python scripts/seed.py
.venv/bin/python scripts/serve.py --port 8000
curl -s http://127.0.0.1:8000/api/health
```

Identity in dev mode: `-H 'X-Mizan-Dev-User: dev-greffier'`.

## Compose stack (artifact provided, NOT executed here)

Docker is unavailable in the delivery environment, so the following commands are
documented, not verified. All images and apt/pip packages must be mirrored internally.

```bash
cd mizan-os
printf '%s' 'change-me-from-secret-manager' > secrets/mizan_db_password.txt
cp .env.example .env        # set MIZAN_AUTH_MODE=oidc, DB URL, OIDC PEM or offline JWKS path
docker compose config       # validate syntax
docker compose up -d --build
docker compose ps
docker compose logs -f api
curl -fsS http://127.0.0.1:8000/api/health
curl -fsS -H 'X-Mizan-Dev-User: dev-auditor' http://127.0.0.1:8000/api/audit/verify
docker compose down
```

The `migrate` one-shot service applies SQL migrations and seeds synthetic fixtures;
the API waits for it and for the DB health check. The Compose network is `internal`,
so no service needs or can use the public internet.

## Health and verification

- `GET /api/health` → `status`, `version`, `status_label`, `sovereign_mode`,
  `database`, `identity_mode`, `dataset=synthetic-only`, `migration_from_v0_2_0=pending`.
- `GET /api/audit/verify` (auditor) → chain validity, checked count, head hash.
- `python scripts/verify_audit.py [--anchor]` for an offline check and anchor.
- `GET /api/stats` → aggregate counters; never a per-magistrate ranking.

## Backup and restore (executed for SQLite)

```bash
scripts/backup.sh backups                       # DB + uploads + anchor + migrations + SHA256SUMS
scripts/restore.sh backups/mizan-<stamp> var/restored.sqlite
```

Restore refuses to overwrite an existing target, checks every SHA-256 and the
SQLite `integrity_check` before restoring. Optional at-rest encryption is
controlled by `MIZAN_BACKUP_ENCRYPTION=off|optional|required` with
`MIZAN_BACKUP_KEY_FILE` outside the repo (AES-256-CBC + PBKDF2 + HMAC-SHA256;
required mode refuses to write an unencrypted backup, wrong key fails closed).
PostgreSQL backups use `pg_dump` and must be restored by the DSI with
`pg_restore` against an empty database.

## Retention purge (fail-closed; legal schedule still BLOCKED)

```bash
MIZAN_RETENTION_CASE_DAYS=0 python scripts/purge.py --dry-run  # refuses, zero writes
# Only after an approved legal schedule and DPIA/CNDP sign-off (B-14):
MIZAN_RETENTION_CASE_DAYS=<approved> python scripts/purge.py --dry-run
MIZAN_RETENTION_CASE_DAYS=<approved> python scripts/purge.py --apply
```

`audit_events`, `legal_sources`, `legal_versions` and `users` are never purged;
the hash chain is verified before and after. `GET /api/retention/status` reports
the effective schedule and warnings; `POST /api/retention/purge` enforces
`retention.purge` (admin_tech only).

## Monitoring contract (configuration only; stack not bundled)

No Prometheus/Grafana stack or alert receiver is included in this scaffold — the DSI
must supply them. These are the metrics and log fields the application is designed to
expose; thresholds marked `TBD` must be agreed with the DSI before any pilot.

| Metric / signal | Source | Alert condition (to agree with DSI) |
|---|---|---|
| `mizan_http_requests_total{endpoint,status}` | API access log / reverse proxy | 401/403 spike (unauthorized attempts) |
| `mizan_http_request_duration_seconds{endpoint}` | API timing | p95/p99 > TBD; compare against `benchmark.json` baseline |
| `mizan_jobs_total{status,backend}` | `jobs` table | `failed` or `attempts >= max_attempts` > 0 |
| `mizan_documents_ocr_low_conf` / `ocr_failed` | `documents.status` | any `ocr_failed`; `ocr_low_conf` rate > TBD |
| `mizan_audit_verify_valid` | `scripts/verify_audit.py` or `/api/audit/verify` | `false` → freeze writes immediately |
| `mizan_citation_status_total{status}` | `drafts.claims_json` | `ABSTAIN_MISSING_SOURCE` / `REVIEW_REQUIRED` rate (quality signal, not an error) |
| `mizan_storage_bytes` | DB + upload dir + backups | free space < TBD |
| `mizan_egress_denied_total` | sovereign guard | any denied external host is a security event |

Log discipline: structured UTC timestamps, actor id, action, resource type/id, status
and duration only. Never log document text, OCR spans, quotes, claims, secrets or
audit details containing content. `/api/stats` returns aggregate counters and
explicitly disclaims individual magistrate ranking.

Degradation under load: bound `/api/jobs/run` by `MIZAN_MAX_JOBS_PER_RUN`; never
disable authorization, citation verification, approval or audit checks to shed load.
Isolate corrupt documents and display partial coverage rather than silent success.

## Incident runbook (skeleton)

1. Suspect data leak: stop the API, preserve DB/uploads/audit anchor, consult DSI.
2. Audit verify fails: freeze writes, compute head hash and anchor, investigate the
   first error; do not edit the chain in place.
3. OCR fails: check local binary/languages, job error and document status; do not
   switch to an external service in sovereign mode.
4. Unauthorized access: check `/api/me` attributes, auth mode and sealed grants;
   revoke the provisioned identity with the IdP owner.
5. Restore only from a checksum-verified backup into a fresh target.

## Offline installation constraints

- Stage base images, Debian packages (including Tesseract `fra,ara`), pip wheels and
  npm packages in an internal mirror; no runtime or build-time public network.
- Provision secrets via the secret manager / Docker secrets, never in this repo.
- Set `MIZAN_AUTH_MODE=oidc|saml` and remove all dev identities before any real use.
- Keep `MIZAN_SOVEREIGN=1`; allow only internal hosts in `MIZAN_ALLOWED_EGRESS_HOSTS`.

### Documented staging path (to be executed by the DSI; NOT executed here)

On a connected staging host, populate the internal mirror (versions pinned by
`requirements.txt`, `web/package-lock.json` and the Dockerfile base image):

```bash
# Python wheels
.venv/bin/pip download -r requirements.txt --dest /mirror/offline/wheels

# Frontend npm cache / tarballs
cd web && npm ci --cache /mirror/offline/npm-cache && cd ..

# Debian OCR packages and language data (AR + FR)
apt-get download tesseract-ocr tesseract-ocr-fra tesseract-ocr-ara \
  libtesseract5 libleptonica-dev
```

On the sovereign host (no public network), install from the mirror only:

```bash
.venv/bin/pip install --no-index --find-links=/mirror/offline/wheels -r requirements.txt
cd web && npm ci --offline --cache /mirror/offline/npm-cache && npm run build && cd ..
sudo dpkg -i /mirror/offline/*.deb
tesseract --list-langs            # must show fra and ara
```

Then set `MIZAN_OCR_BACKEND=tesseract`, `MIZAN_OCR_COMMAND=tesseract`,
`MIZAN_OCR_LANGS=fra,ara`, `MIZAN_ALLOW_SYNTHETIC_OCR=0`, and run a real scan
through the upload + OCR review workflow. If the binary or either language is
missing, the job fails visibly with `ocr_failed` and the real error — it never
invents text (`docs/TESTING.md`). Model versions and licences must be recorded in
the DSI inventory before G3.
