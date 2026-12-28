# Test guide and recorded results

Sections 1–7 below record the historical 2026-12-19 run in the delivery directory
`mizan-os/`; results are copied from the actual terminal output. For the current
2026-12-24 technically-done results (50 Python tests, 5 frontend tests, source model
and edge cases, refreshed benchmark), see **Current verification (2026-12-24)** at
the end and `docs/evidence/TECHNICAL_DONE_EVIDENCE.md`.

## Backend unit / integration / e2e (pytest)

```bash
cd mizan-os
PYTHONPATH=src:. .venv/bin/python -m pytest tests/ --tb=short
```
Result: **39 passed in 10.05s** (37 unit/integration plus 2 live-socket E2E).

Coverage by file:

- `test_normalization.py` — Arabic folding with original offsets, diacritics/tatweel,
  FR/AR token offsets, query/full-text normalization, source-text snippets.
- `test_retrieval.py` — exact reference, FR/AR full text, jurisdiction and sealed
  filtering, injection string treated as data.
- `test_temporal.py` — effective intervals, repeal, overlapping candidates,
  transitional/open-ended uncertainty, no candidate on an early date, invalid date.
- `test_workflows.py` — structural citation verification, missing source abstention,
  hash mismatch, unsupported quote, temporal uncertainty, untrusted content,
  approval/separation-of-duties/export gate, sealed isolation.
- `test_jobs_ocr.py` — upload → OCR → search, idempotency, invalid uploads,
  missing OCR binary visible failure, low-confidence flag.
- `test_security.py` — deny-by-default, dev identity refusal in SSO mode, local
  RS256 OIDC, SAML fail-closed, audit tamper detection, sovereign egress block.
- `test_api_integration.py` — health/stats, idempotent migrations and seed,
  corpus approval gate, audit detail minimization.
- `test_e2e_live.py` — real uvicorn server on a TCP socket driven by `httpx`:
  case creation + duplicate 409, upload → OCR → spans, search/temporal endpoints,
  verified citation, review/approval/export gates, audit verification, sealed and
  role isolation, 401 without identity, and static workbench assets over HTTP.

## Frontend (Vitest + Testing Library)

```bash
cd mizan-os/web
npm install --no-audit --no-fund
npm run test
```
Result: **4 passed** (`tests/App.test.tsx`, 568ms). They check the three panes,
real RTL switch to Arabic, a workflow call through the API, search-hit navigation,
keyboard shortcut and absence of an export button before approval.

```bash
npm run build
```
Result: TypeScript check + Vite build succeeded, `dist/assets` emitted in 984ms.

## Operational scripts (actually executed)

```bash
cd mizan-os
.venv/bin/python scripts/migrate.py
.venv/bin/python scripts/seed.py
.venv/bin/python scripts/verify_audit.py
.venv/bin/python scripts/export_openapi.py docs/openapi.json
scripts/backup.sh backups
scripts/restore.sh backups/mizan-20261219T201052Z var/restored.sqlite
```

Results: migration `applied=['0001_initial']`; seed `{'seeded': True, 'cases': 4,
'documents': 3, 'legal_sources': 3, 'legal_versions': 6}`; audit
`{'valid': True, 'checked': 1}`; OpenAPI `paths=29 | operations=33`; backup with all
SHA-256 checks `OK` and SQLite integrity `ok`; restore recreated 4 cases / 3
documents / 1 audit event.

## Benchmark (actually executed)

```bash
cd mizan-os
.venv/bin/python scripts/benchmark.py --cases 50000 --queries 200 \
  --report docs/evidence/benchmark.json
```
Result: 50,000 synthetic cases generated in 10.313s; 200 queries; p50 101.84 ms,
p95 110.514 ms, p99 112.493 ms; **0 failures**. Full hardware and method in
`docs/evidence/benchmark.json`. This is a single local SQLite run on the delivery
host, not a capacity guarantee.

## G1 pilot baseline (legacy repository, reproduced unchanged)

```bash
cd moroccan-justice-assistant
python3 -m unittest discover -s tests -v
python3 scripts/eval.py scripts/eval_questions.sample.json
python3 scripts/verify_sources.py
python3 scripts/ingest_sources.py --check
python3 scripts/validate_corpus.py
```
Results: `Ran 8 tests ... OK`; `14/14 passed`; `OK: 5 source(s) verified.`;
`READY: extraction can run.`; `documents: 14`.

## Current verification (2026-12-26; historical 2026-12-24 run in `TECHNICAL_DONE_EVIDENCE.md`)

```bash
PYTHONPATH=src:. .venv/bin/python -m pytest tests/ --tb=short -rN  # 81 passed in 29.60s
(cd web && npm run test)                                          # 6 passed
(cd web && npm run build)                                         # built in 1.10s
.venv/bin/python scripts/migrate.py                               # applied=[] recorded=['0001_initial']
.venv/bin/python scripts/seed.py                                  # already seeded
.venv/bin/python scripts/verify_audit.py                          # valid=True, checked=1
.venv/bin/python scripts/export_openapi.py docs/openapi.json      # paths=37 | operations=41
scripts/backup.sh backups                                         # BACKUP_OK backups/mizan-20261224T203319Z
(cd backups/mizan-20261224T203319Z && sha256sum -c SHA256SUMS)    # all OK
scripts/restore.sh backups/mizan-20261224T203319Z var/restored2.sqlite
.venv/bin/python scripts/purge.py --dry-run                       # refuses while case_days <= 0 (fail closed)
.venv/bin/python scripts/sbom.py docs/evidence/SBOM.json          # 10 pinned components
.venv/bin/python scripts/benchmark.py --cases 50000 --queries 200 --report docs/evidence/benchmark.json
```

Result: **81 passed** (incl. `test_sources.py`, `test_edge_cases.py`, 2 live-socket E2E,
`test_jwks.py`, `test_retention.py`, `test_backup_encryption.py`, `test_sbom.py`,
`test_assistant.py`), **6 frontend passed**, production build OK, audit `valid=True`,
all backup checksums `OK`, benchmark 50,000 cases / 200 queries: p50 **103.858 ms**,
p95 **113.532 ms**, p99 **116.57 ms**, **0 failures** (recorded 2026-12-24 in
`docs/evidence/benchmark.json`). Full command log: `docs/evidence/TECHNICAL_DONE_EVIDENCE.md`.

## Not run here

- `docker compose ...` — no Docker daemon/CLI in this environment (`docs/evidence/COMPOSE.md`).
- PostgreSQL runtime and `pg_dump`/`pg_restore` — no server or client here.
- Tesseract `fra,ara` OCR on real scans — no models staged; synthetic backend only.
- Institutional OIDC/SAML against a live IdP — no metadata or credentials.
- CNDP/DPIA, SSI/homologation and DAJ/CSPJ sign-offs — external.
